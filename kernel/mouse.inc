; =============================================================================
; os8088 - mouse.inc
;
; Serial Microsoft mouse on COM1 OR COM2 (SPEC.md 9.5) plus the arrow cursor
; with save-under. The ISR decodes the 3-byte Microsoft packet, keeps
; mouse_x/mouse_y/mouse_btn fresh, queues EVT_MDOWN/EVT_MUP on left-button
; changes and EVT_RDOWN on the right button's PRESS edge, and moves the
; cursor itself only when nothing can be drawing under it - the gfx lock
; free and no progress widget armed (SPEC.md 7, 12.8.4), or its holder parked
; in int 13h (SPEC.md 7.4) - and the cursor refcount-visible; otherwise the
; next cursor_show or cur_lazyend catches up from the position.
;
; Which port the mouse is on is not asked and not configured: both are probed
; for a UART, every one that answers is programmed, hooked and listened to at
; once, and the first port to deliver a complete packet WINS - the rest are
; retired on the UI task's next pass. On a machine with one serial card that
; degenerates to exactly the single-port code this replaced.
;
; cursor_show/cursor_hide are refcounted via cur_level (-1 = hidden at boot,
; classic Show/HideCursor style) and guard their draw/restore sections with
; pushf/cli ... popf so the ISR never sees a half-drawn cursor. gfx_lock
; calls neither: the hide is reached through cur_unlazy (its deferred hide,
; SPEC.md 7.1.4) and the show from gfx_unlock - and both from the lock-free
; owners of the glass too (fprog's bar, the screen saver, the busy clock).
;
; The hot spot is the shape's own (SPEC.md 7.2.2): cur_geom places the cell
; off it, clamped at the display's top and left edges and clipped at its
; right and bottom; mouse_x/mouse_y themselves range over the live screen,
; 0..[vid_wm1] / 0..[vid_hm1] - or both displays' union on a two-display
; kern_big (mou_clamp, SPEC.md 39.15.4).
; =============================================================================

; UART register offsets from a port's base: +1 IER, +2 IIR, +3 LCR, +4 MCR,
; +5 LSR (and with LCR's DLAB set, +0 DLL and +1 DLM).
MOU_NPORT   equ 2               ; COM1 and COM2 (SPEC.md 9.5)
MOU_PEND    equ MOU_NPORT*2     ; ...as the end of a word-indexed table walk

MOU_LOCKN   equ 8               ; CLEAN packets in a row from ONE port before
                                ; it is declared the mouse's. Not 1: a modem's
                                ; 'O','K',CR,LF is a bit-6 header and two
                                ; bit-6-clear bytes, which IS a well-formed
                                ; Microsoft packet, and one of those would
                                ; have handed the mouse's slot to the modem.
                                ; Clean, because what really separates a mouse
                                ; from ASCII is that every byte is consumed -
                                ; see mou_byte and SPEC.md 9.5. Eight costs
                                ; a fifth of a second of the first movement
                                ; and nothing else: the packets before it are
                                ; decoded and acted on like any other

; --- SPEC.md 7.4: the arrow tracks the hand inside int 13h -------------------
; disk.inc brackets each `int 0x13` with these, so the ISR below may move the
; pointer through a transfer that would otherwise freeze it. They are macros
; rather than a call because a call is 11us and this is two stores of an
; immediate - and because the bracket has to sit tight against the one
; instruction it is making a claim about (SPEC.md 7.4.1).
;
; `mov` touches no flag, which is what lets CURXFER_OFF sit between the `int
; 0x13` and the `jnc` that reads its CF.
%ifndef NOCURDISK
  %macro CURXFER_ON 0
    mov byte [cur_inxfer], 1
  %endmacro
  %macro CURXFER_OFF 0
    mov byte [cur_inxfer], 0
  %endmacro
%else
  %macro CURXFER_ON 0
  %endmacro
  %macro CURXFER_OFF 0
  %endmacro
%endif

; ...and SPEC.md 7.4.3's, which fprog brackets its own drawing with. A macro
; for CURROM's reasons: two stores, and the NOCURDISK arm has to compile them
; away to nothing so the knob reproduces the old kernel byte for byte.
%ifndef NOCURDISK
  %macro CURBAR_ON 0            ; TASK-SCOPED: the byte names the task whose
    push ax                     ; painter is confined to the bar (its slot +
    mov al, [sch_cur]           ; 1, so 0 stays "nobody"), because fpg_busy
    inc al                      ; sets it with the gfx lock FREE and IF=1 -
    mov [cur_barok], al         ; a tick can switch to a worker whose own
    pop ax                      ; unclipped painter would otherwise read the
  %endmacro                     ; flag as its own and skip the hide (7.1.4's
                                ; permanent smear, on a one-shot painter)
  %macro CURBAR_OFF 0
    mov byte [cur_barok], 0
  %endmacro
%else
  %macro CURBAR_ON 0
  %endmacro
  %macro CURBAR_OFF 0
  %endmacro
%endif

MOU_RSTLOW  equ 3               ; ticks DTR/RTS are held LOW in a reset
                                ; (~165ms; a serial mouse wants >=100ms
                                ; unpowered to guarantee its power-on reset)
MOU_REPOLL  equ 55              ; ticks between hot-plug reset attempts
                                ; (~3s) while no packet has ever arrived
MOU_DRAINT  equ 18              ; the CEILING (~1.0s): the longest the ISR
                                ; discards RX after a hot-plug raise (SPEC.md
                                ; 9.4.8). The burst is bit-6-set bytes the
                                ; resync rule would read as packet headers -
                                ; phantom clicks - and a verbose PnP string
                                ; drains for its whole length up to here.
                                ; Continuous motion begun at the raise is
                                ; bounded by this exactly as the old fixed
                                ; window was, so the quiet close below has no
                                ; worst case the fixed one did not
MOU_DRAINQ  equ 3               ; ...and the QUIET gap (~165ms): the window
                                ; closes this long after the LAST drained byte,
                                ; whichever comes first. A period mouse's
                                ; one-byte burst is quiet at once, so the
                                ; user's first real motion closes the window
                                ; and is read - the 0.5s a quiet port used to
                                ; wait is gone (SPEC.md 9.4.8). Wider than the
                                ; sub-tick gaps within a 1200-baud burst, so it
                                ; cannot close mid-burst and read a header

; --- the identify burst (SPEC.md 9.4.1) --------------------------------------
; mouse_init's reset edge makes a serial mouse announce itself, and the window
; that drains that burst is the ONE moment this kernel owns a port outright:
; IER = 0, both IRQs still masked, and the edge provoking it was ours. So the
; burst is READ as well as discarded, and a port that answers like a mouse is
; not power-cycled for the rest of the session.
MOU_IDWIN   equ 19              ; ticks the burst is drained for (~1s at
                                ; 18.2Hz - ample for 'M3' at 1200 7N1, where
                                ; a byte is 10 bits and so ~8.3ms)
MOU_IDBYTE  equ 'M'             ; the Microsoft mouse ID byte (0x4D), which
                                ; every MS-compatible serial mouse answers a
                                ; DTR/RTS raise with. NO standard Hayes result
                                ; code contains it - not OK, RING, NO CARRIER,
                                ; CONNECT, ERROR, BUSY, NO DIALTONE or NO
                                ; ANSWER - and every one of those IS a
                                ; well-formed Microsoft packet (SPEC.md 9.5.1)
MOU_IDMAX   equ 128             ; ...and at most this many bytes in all. It
                                ; was 8, and docs/FIELD-NOTES.md 44 is what
                                ; that cost: a COMBO PS/2-or-serial mouse
                                ; answers the raise with 'M' and then a PnP
                                ; identifier - MEASURED at 69 bytes on the
                                ; field machine - so rule 3 threw out a mouse
                                ; that had passed rule 2, and the poller
                                ; power-cycled it every MOU_REPOLL for the
                                ; whole session. Rule 3 is there to reject a
                                ; STREAM, and what distinguishes a stream is
                                ; rule 4 (it never goes quiet) rather than a
                                ; byte count; 128 is ~1s of 1200 7N1 line
                                ; time, which is what MOU_DRAINT now covers
MOU_IDSTRICT equ 3              ; ...and THIS many to lower [mou_need], which
                                ; is a tighter bar on purpose (SPEC.md 9.4.1).
                                ; The two consequences are not symmetrical: a
                                ; wrong stand-down costs a later hot-plug its
                                ; reset edges, a wrong threshold lets one
                                ; 'OK' CR LF claim the port and mask the real
                                ; mouse off for the session - 9.5.1's original
                                ; bug. 3 is 'M', 'M3' and 'MZ@' and nothing
                                ; with room for a banner in it
MOU_IDFLOOR equ 8               ; SPEC.md 9.4.5: the earliest
                                ; tick the window may close, ~440ms. It is a
                                ; floor on the DRAIN and not on the identify:
                                ; a modem answers the same DTR/RTS raise the
                                ; mouse does, so anything that is going to talk
                                ; at all has started by here - and a port that
                                ; has started keeps the window open on its own
                                ; through MOU_IDQUIET below
MOU_IDQUIET equ 4               ; ...and nothing for the last ~220ms of the
                                ; window. This is the test that separates a
                                ; burst from a stream, and MOU_IDMAX alone
                                ; cannot: a banner that happens to be short is
                                ; still arriving when the window closes

; --- the PS/2 mouse (SPEC.md 9.9) --------------------------------------------
; The 8042 keyboard controller's AUXILIARY device port, on IRQ12, which is
; where every machine above an XT puts its mouse. Probed AFTER both serial
; ports - that is SPEC.md 9.9's order, and it is an order rather than a
; preference because the serial half has no probe at all and its identify
; window is a whole second of mouse_init.
MOU_P2DAT   equ 0x60            ; the 8042's data port...
MOU_P2CMD   equ 0x64            ; ...and its status (read) / command (write)
MOU_P2ROW   equ 4               ; [mou_port] once the PS/2 mouse has won: ONE
                                ; PAST the last serial row, so every `cmp bl,
                                ; [mou_port]` in the serial decoder fails and
                                ; mou_lockon retires both UARTs (SPEC.md 9.9.4)
MOU_P2LINE  equ 0xFF            ; ...and [mou_line]'s value then. NOT a master
                                ; 8259 bit, so 9.5.2.1's "never mask the line
                                ; the winning packets came in on" guard masks
                                ; both serial lines and neither of the two
                                ; wires this mouse is actually on
MOU_P2KIRQ  equ 0x02            ; IRQ1's bit in the MASTER 8259's OCW1 (0x21),
                                ; masked for the length of the probe. NOT
                                ; tidiness and NOT covered by 0xAD: the
                                ; keyboard interface being off stops the
                                ; KEYBOARD putting scancodes in the output
                                ; buffer, and IRQ1 is tied to OBF and gated by
                                ; the command byte's bit 0 - so the
                                ; CONTROLLER'S OWN REPLIES raise it too, and a
                                ; BIOS int 09h that reads 60h takes them
                                ; (SPEC.md 9.9.1)
MOU_P2SL    equ 0x10            ; IRQ12's bit in the SLAVE 8259's OCW1 (0xA1)
MOU_P2CASC  equ 0x04            ; ...and IRQ2's in the master's: the CASCADE,
                                ; without which the slave's line reaches
                                ; nothing, and the symptom is a mouse that
                                ; passes every step of the probe and is silent
MOU_P2VEC   equ 0x74*4          ; int 74h's IVT offset
MOU_P2KOFF  equ 0x10            ; the command byte's bit 4: THE KEYBOARD
                                ; INTERFACE DISABLED, which is what 0xAD sets
                                ; and what every command byte written inside
                                ; the probe window has to keep set (SPEC.md
                                ; 9.9.1). It is not the same bit as MOU_P2SL
                                ; and shares its value by coincidence - one is
                                ; the 8042's command byte and the other the
                                ; slave 8259's mask, so they are named apart

MOU_P2TMO   equ 5               ; ticks one handshake step may take (~275ms).
                                ; TICKS AND NOT A SPIN COUNT: a count sized on
                                ; a 286 is some fifty times too short on a 486
                                ; and one sized on a 486 is minutes on a 286,
                                ; while [ticks] is the same quantity on both.
                                ; It was 2 (55-110 ms, by where in a tick the
                                ; wait began) until an STPC board's controller
                                ; answered an unanswered D4 FF with its own FE
                                ; just PAST it (SPEC.md 9.9.1.1): the reply
                                ; was then nobody's, and the keyboard with it.
                                ; It bounds a wait and is spent only when a
                                ; step FAILS - a mouse that answers is not
                                ; slowed by a tick
MOU_P2BAT   equ 2               ; ...and the reset's self-test, which the part
                                ; is allowed half a second for, is that short
                                ; wait RETRIED this many times rather than a
                                ; second timeout to size: 2 x 5 ticks, the
                                ; ~550 ms 5 x 2 gave before
MOU_P2QUIET equ 3               ; ticks the output buffer must stay EMPTY
                                ; before a failed probe hands the keyboard
                                ; back (mou_p2drain, SPEC.md 9.9.1.1)...
MOU_P2DMAX  equ 18              ; ...and the most that drain may take, ~1 s:
                                ; a controller that never goes quiet must not
                                ; hold the boot

; The arrow (SPEC.md 7.1) is 8 pixels wide and 12 rows tall. The tables used
; to be 16 rows of 16 bits because that is the classic cell, and for years
; every save, every restore and both draw passes walked the whole 16x16 - a
; quarter of the rows and a third of the bytes per row of work on empty bits,
; on every gfx_lock and every gfx_unlock in the machine.
;
; Both bounds are ASSERTED against the tables at the bottom of this file rather
; than trusted, so a redrawn arrow that outgrows either one fails the build
; instead of quietly losing its right-hand column. The width is what retires
; the cell's THIRD byte: a 16-bit row whose low byte is zero cannot reach one
; however far it is shifted, so `row << (8-shift)` was a byte that was always 0
; and a branch that was never taken, once per row per pass.
;
; ...and it is now what retires the row's SECOND byte from the TABLE as well.
; The assertion forbids a low-byte bit, so there is nothing there to store: a
; row is one byte and the three readers widen it with `xor ax,ax / mov ah,[si]`.
; The pictures below are still written as 16-bit words - CUR_ROW takes the top
; byte - so nothing about reading them changed.
CUR_MVGRACE equ 6               ; ticks since the last movement packet within
                                ; which the pointer counts as MOVING (SPEC.md
                                ; 7.1.4.3). ~330ms, and it is MEASURED rather
                                ; than reasoned: a report is 3 bytes at 1200
                                ; baud and the 8250 has no FIFO, so a hold
                                ; that delays IRQ4 loses one and the decoder
                                ; waits for the next - gaps of 3 and 4 ticks
                                ; are ordinary DURING a steady sweep. At 2 the
                                ; gate called those gaps "stopped" and the
                                ; stutter came back in 16 of 56 lock holds.
                                ; The cost of the larger value is that the
                                ; arrow keeps blinking for a third of a second
                                ; after the hand stops, which is a third of a
                                ; second of the behaviour that shipped for
                                ; years before 7.1.4
CUR_GW      equ 8               ; the arrow's own width, px...
CUR_GH      equ 12              ; ...and height, rows
CUR_SPAN    equ 2               ; ...and the framebuffer bytes it spans once
                                ; shifted by x & 7, which CUR_GW <= 8 bounds
CUR_TABSZ   equ CUR_GH          ; one BYTE a row, CUR_GH rows: cur_data is
                                ; exactly one table past cur_and, so one SI
                                ; walks both (asserted below)
%ifdef GFX_VGA
CUR_SAVE_SZ equ CUR_SPAN * CUR_GH * 4       ; ...x four planes, for VGA
%else
CUR_SAVE_SZ equ CUR_SPAN * CUR_GH           ; one plane: no VGA in this build
%endif

; --- the shapes (SPEC.md 7.2) ------------------------------------------------
; A window names one of these and the pointer wears it over that window and
; nowhere else. They all share the cell above, which is the whole reason a
; shape costs 64 bytes of .text and not one instruction anywhere in the draw:
; every walk here is bounded by CUR_GW/CUR_GH/CUR_SPAN, so a shape needing a
; bigger cell would hand back SPEC.md 7.1's savings on every lock hold in the
; machine rather than only over the window that asked for it.
CUR_ARROWSH equ 0               ; the Mac arrow, hot spot (0,0) - the default,
                                ; and 0 for the reason W_FLAGS' spare byte
                                ; arrives 0 (SPEC.md 7.2.1)
CUR_CROSSSH equ 1               ; the aiming crosshair, hot spot at its centre
CUR_BUSYSH  equ 2               ; the clock (SPEC.md 7.5) - THE MACHINE IS
                                ; BUSY AND YOUR HAND CHANGES NOTHING. It is
                                ; the one shape no window OWNS: cur_shape_pass
                                ; never picks it, because it belongs to a
                                ; gfx-lock HOLD and not to a window, and it is
                                ; put on and taken off inside that hold
CUR_NSHAPE  equ 3
CUR_NWSHAPE equ CUR_BUSYSH      ; ...of which this many may be named by a
                                ; WINDOW, and it is not the same number. The
                                ; clock is the hold's and not the record's
                                ; (SPEC.md 7.5), so wm_cursor's fence and
                                ; wm.inc's WF_HIBITS assertion are both cut
                                ; from THIS - which is what keeps the field one
                                ; bit wide. WF_USRSZ is bit 9 of W_FLAGS, so
                                ; bit 1 of that byte is spoken for and a third
                                ; window-nameable shape would need the flag
                                ; word rearranged before it needed a picture
%if CUR_NWSHAPE > CUR_NSHAPE
  %error "mouse: a window may not name a shape that does not exist"
%endif
CUR_XHX     equ 3               ; the crosshair's hot spot inside the cell...
CUR_XHY     equ 5               ; ...which is the only reason 7.2.2 exists
CUR_BHX     equ 3               ; ...and the clock's, which is the pixel its
CUR_BHY     equ 4               ; two hands MEET at - the centre of an 8x8 face
                                ; and not the 8x11 cross's row 5, so the
                                ; picture does not JUMP when the shape changes
                                ; under a pointer that has not moved

; -----------------------------------------------------------------------------
; The port table (SPEC.md 9.5)
;
; One row per candidate serial port, walked with BX as a WORD index (0, 2, ...
; MOU_PEND) so [bx+table] is a plain DS-relative fetch. [bx+mou_bases] is the
; only cell that changes at run time: mouse_init's probe ZEROES it where no
; UART answers, and every routine below reads that as "this port does not
; exist" - which is what keeps a one-serial-card machine on exactly the code
; path it had before COM2 was a possibility.
;
; The base decides the IRQ, because that is what the BIOS, DOS and every mouse
; driver ever written assume: 3F8 is IRQ4 and 2F8 is IRQ3. A card whose jumper
; disagrees with its base is still serviced where both rows are live - any
; hooked line services every live port (SPEC.md 9.5.2, 9.5.2.1) - but a lone
; card jumpered to the other line is not: only a live row's line is hooked.
; -----------------------------------------------------------------------------
MOU_L4      equ 0x10            ; IRQ4's bit in the master 8259's OCW1 (0x21)
MOU_L3      equ 0x08            ; ...and IRQ3's. Named because the ISR entries
                                ; carry them too (SPEC.md 9.5.2.1) and a table
                                ; and a stub that disagree about which bit is
                                ; which line would mask the mouse's own

mou_bases   dw 0x3F8, 0x2F8     ; UART base per port; 0 = nothing answered
mou_ivecs   dw 0x30, 0x2C       ; ...its IVT offset: int 0x0C, int 0x0B
mou_masks   dw MOU_L4, MOU_L3   ; ...the line its base says it drives, which is
                                ; what to HOOK and never what to retire. READ
                                ; AS BYTES ONLY: mou_b1 lives in the high bytes
mou_isrs    dw mou_isr, mou_isr3    ; ...and the stub that vector points at
MOU_ERRQ    equ 36              ; ~2 s: a port with a line error this recently
                                ; may not add to its run (SPEC.md 9.5.6)
mou_errt    dw -MOU_ERRQ, -MOU_ERRQ ; ...[ticks] at each port's last framing
                                ; error or break; born "long ago"


; -----------------------------------------------------------------------------
; MOUPRIV_ENTER / MOUPRIV_LEAVE - the mouse ISR on a stack of its own
;                                 (SPEC.md 9.10, docs/plans/completed/STACK-SLOTS-PLAN.md 4.2)
;
; THE DEFAULT SINCE SPEC.md 9.10; `NOMOUPRIV=1` is the A/B and the only thing
; keeping the un-swapped path assembling.
;
; The whole ISR runs on a private stack, so what it costs the TASK it
; interrupted is the six bytes the CPU pushed before we had control, and
; nothing else. That is ~48 bytes off every task slice - and a slice pays it
; seven times over, where the code below costs .text once.
;
; IT IS THE ADAPTER THAT SETS THE DEPTH, not the mouse: 54 bytes on a planar
; card (QEMU VGA 54, an 86Box EGA 54, a Packard Bell 286's VGA with a PS/2
; mouse 52), against 30 on Hercules and 23 on CGA, because cur_move's 1bpp path
; is the shallow one. So the size below is cut from the planar figure.
;
; IT NEEDS NO RE-ENTRANCY GUARD, and that is a property of this ISR rather than
; an assumption: `mou_isr` runs with IF=0 from the CPU's own gate to the `iret`
; and never `sti`s (SPEC.md 7/9), so it cannot interrupt itself, and IRQ3 and
; IRQ4 cannot interrupt each other either. The tick's chain needs a busy flag
; because a real BIOS `sti`s inside it; this one does not.
;
; NO REGISTER IS AVAILABLE at entry - every one of them is the interrupted
; task's - so the swap is written to need none: `mov [cs:x], sp` and
; `mov sp, imm16` both work with nothing to spare. CS is KERNEL_SEG at an ISR
; gate, so the save slot is reached through it before DS is ours; SS is already
; LOW_SEG for every task (SPEC.md 1/2.1), so the stack itself has to live in
; .lowbss and the swap is SP alone.
;
; THE ENTRY IS DUPLICATED because there are two vectors and the swap has to
; happen before the first `push`. Four bytes of .text against ~58 bytes of
; every task stack in the machine is the trade, and it is not close.
; -----------------------------------------------------------------------------
%ifndef NO_MOUPRIV
MOU_PSTK    equ 128             ; 2.4x the 54 the chain measures on the deepest
                                ; adapter - and WITH the external renderer too,
                                ; though there the driver draws the arrow from
                                ; this stack and a VBE window switch is an
                                ; `int 10h`, whose BIOS frame the 54-byte chain
                                ; never had to hold (SPEC.md 120.3.3). It was
                                ; 256 under VID_EXT for that, 128 bytes of
                                ; .lowbss on every kern_big; since kernel size
                                ; pass 14 vid_rowtab lies directly under it,
                                ; and the row table is read by nothing while
                                ; the display is packed - every body that
                                ; would use a row is hooked - so a packed
                                ; display's arrow may run on into those 696
                                ; bytes, which vid_apply rebuilds whole when
                                ; the desktop leaves VID_VESA (AFTER
                                ; vid_depth_set has put [vid_planes] back to 4
                                ; or 1, so no deep ISR can follow it).
                                ; Every other kind stays inside the 128. Nothing can interrupt this stack -
                                ; the ISR holds IF=0 throughout - so 54 is the
                                ; whole answer and not a sample, and the margin
                                ; is against a future cur_move rather than
                                ; against an unknown

mou_lowss   dw LOW_SEG          ; `mov ss` takes memory and no register
%macro MOUPRIV_BANKM 0           ; kern_mega's half of ENTER under the data
    mov [mou_psave], sp         ; alias: the SP banked is the one from BEFORE
    add word [mou_psave], 2     ; its `push ds`, which is what LEAVE must
    mov [mou_pss], ss           ; restore. `add` writes FLAGS, and at an ISR's
%endmacro                       ; first instructions nobody's FLAGS are live
%macro MOUPRIV_SWAP 0           ; ...and SS:SP become LOW_SEG:mou_pstack
    mov ss, [cs:mou_lowss]
    mov sp, mou_pstack + MOU_PSTK
%endmacro
%macro MOUPRIV_ENTER 0
 %ifdef KERN_MEGA                ; kern_mega: code is read-only, so through the
    push ds                     ; data alias (mou_isr and mou_isr3 split
    mov ds, [cs:k_dsel]         ; this: they stamp through the alias first
    MOUPRIV_BANKM               ; and enter at MOUPRIV_BANKM - size pass vsp1)
    pop ds
    MOUPRIV_SWAP
 %else
    mov [cs:mou_psave], sp      ; the interrupted SS:SP, banked with no
    mov [cs:mou_pss], ss        ; register (SPEC.md 9.10.1)...
    mov ss, [cs:mou_lowss]      ; ...and SS:SP become LOW_SEG:mou_pstack,
    mov sp, mou_pstack + MOU_PSTK   ; whatever SS was. It is LOW_SEG for every
 %endif
%endmacro                       ; os8088 context (SPEC.md 1/2.1) - but not
                                ; inside a ROM service that switched stacks,
                                ; and the kernel calls two with IF=1: int 13h
                                ; (which SPEC.md 7.4 makes the DESIGNED case
                                ; for this ISR) and int 16h on every ui_task
                                ; pass. SeaBIOS (QEMU, Bochs) serves both on an
                                ; internal stack in a segment of its own. The
                                ; body reaches .lowbss through SS - gfx_rowbase's
                                ; vid_rowtab, evq_push's queue - so a body left
                                ; on that stack read and wrote the ROM's
                                ; segment. SS is set rather than tested, which
                                ; is one byte more at each entry and no compare
                                ; (KERN-MEGA-PLAN 14.39). The IBM ROMs do not
                                ; hop, so the target machine was never affected
%macro MOUPRIV_LEAVE 0
    mov ss, [cs:mou_pss]        ; IF = 0, and `mov ss` holds off even an NMI
    mov sp, [cs:mou_psave]      ; for the next instruction
%endmacro
%else
%macro MOUPRIV_ENTER 0
%endmacro
%macro MOUPRIV_BANKM 0
%endmacro
%macro MOUPRIV_SWAP 0
%endmacro
%macro MOUPRIV_LEAVE 0
%endmacro
%endif

; -----------------------------------------------------------------------------
; mou_pout - AL out to [port BX's base + AH]
;
; A port the probe rejected is a NO-OP, and that is the point: every caller
; below writes UART registers without a presence test of its own, and a
; machine with one serial card runs the identical sequence it always did with
; one dead call per step.
; ins:  BX = port row, AH = register offset, AL = value
; outs: none (all registers preserved)
; -----------------------------------------------------------------------------
mou_pout:
    push dx
    cmp bx, [ser_row]           ; the leased UART belongs to SERIAL.DRV
    je .out
    mov dx, [bx+mou_bases]
    or  dx, dx
    jz .out
    add dl, ah                  ; A BYTE ADD, and it cannot carry: both bases
                                ; are 8-aligned (0x3F8, 0x2F8 - mou_bases is
                                ; the only place either is named, and the
                                ; probe only ever ZEROES a row) and a UART has
                                ; eight registers, so AH is 0..7 and DL's F8
                                ; tops out at FF. It was `mov cl, ah / xor
                                ; ch, ch / add dx, cx` and a CX bank, 6 bytes
                                ; more (kernel size pass 10)
    out dx, al
.out:
    pop dx
    ret

; -----------------------------------------------------------------------------
; mou_pall - mou_pout on every port. Both ports are reset, powered and drained
;            TOGETHER, because until a packet arrives there is no way to know
;            which one the mouse is on and no reason to prefer either.
; ins:  AH = register offset, AL = value
; outs: none (all registers preserved)
; -----------------------------------------------------------------------------
%if MOU_PEND != 4
  %error "mou_pall calls mou_pout for rows 0 and 2 by name: MOU_NPORT is 2"
%endif
mou_pall:
    push bx
    xor bx, bx                  ; TWO PORTS, TWO CALLS (kernel size pass 17,
    call mou_pout               ; -2): the loop's `inc/inc/cmp/jb` was longer
    mov bl, 2                   ; than its second iteration written out
    call mou_pout
    pop bx
    ret

; =============================================================================
; THE MOUSE'S BOOT HALF, IN THE OVERLAY (SPEC.md 2.5.2, 9.4.7,
; docs/plans/LAST-DROP-BYTES.md; the partition is $SCRATCH/OVL-MOUSE.md's)
;
; Five bodies run to mou_idjudge below, and three more in the PS/2 half further
; down: mouse_init and everything it alone reaches. 1,024 bytes that stop
; costing RAM when kmain gives the blob back at spl_finish.
;
; WHAT IS **NOT** HERE IS THE POINT OF THE SPLIT. Everything mou_hotplug or
; mouse_unhook can reach stays resident - mou_pall, mou_pout, mou_newround,
; mou_lockon, mouse_unhook itself and the four PS/2 writers - because those run
; for the life of the machine: a mouse unplugged and plugged back in, and Chip
; -> Restart. The rule is a LIFETIME rule and not a "looks like setup" one, and
; the edges that decide it are named per body in tests/ovlrefs.txt.
;
; Three consequences, all of which bit before they were written down:
;
;   * THE VECTOR INSTALLS MAY NOT STORE CS. In here CS is the blob's, and the
;     blob is about to be somebody's heap claim. All three sites name
;     KERNEL_SEG now and os88ovlchk rule 2b refuses the other spelling.
;   * MARK becomes BLOBMARK. `MARK n` is a NEAR call to mark_here with the index
;     in the instruction stream, and mark_here reads that index `cs:` - which
;     is the kernel's segment inside it and the blob's at the site. BLOBMARK
;     puts the index in AL and goes through a far shim.
;   * SPLGATE becomes SPLCALL. The gate form is a near call to a `.text` stub;
;     the inline form is DS-relative data and an indirect far call, so it drops
;     into any section. It costs 17 bytes a site, twice.
; =============================================================================
%ifndef MOU_IN_BLOB             ; kern_big, AND a kern_small knob build (kernel.asm)
section .ovl                   ; kern_big: the WINDOW half (SPEC.md 2.5.3) -
                                ; forfeit at the first mount, and this build's
                                ; window has room to spare
%else
B3SECT                          ; ...and kern_small: `.boot3` (BOOT3-PLAN wave 1;
                                ; it was the BLOB half until then)
                                ; (SPEC.md 2.5.3.2). The deadline is the same
                                ; either way - kmain runs the whole probe ~60
                                ; lines above drv_boot - so the choice is only
                                ; about WHOSE bytes: on this kernel `.ovl` is
                                ; what sizes the FAT window plus the mount
                                ; buffers, and those bytes are the listing's.
                                ; `.boot3` (the blob until BOOT3-PLAN wave 1)
                                ; is already read and has room, so the body
                                ; goes there and the region sheds.
                                ; `B3SECT` is written LAST on purpose:
                                ; tools/os88ovlchk.py reads SOURCE and cannot
                                ; evaluate the %ifdef, so it files this block
                                ; by the arm below - which is the build the
                                ; check exists to protect
%endif

; -----------------------------------------------------------------------------
; THE PROBE'S DOORS INTO THE RESIDENT WRITERS (kernel size pass 8). This block
; runs from the boot overlay and the writers are `.text`, so each call is a far
; one - and it used to reach its target through a four-byte `call`/`retf` shim
; per routine in kernel.asm's `.text`, resident for the life of the machine for
; a probe that runs once. It goes through viddet.inc's ONE door now, spw_near,
; with BP naming the routine; these stubs are the overlay's side of it, one per
; routine, sharing the far call and the BP bank. All registers and the flags
; pass through both ways (CF is mou_p2cw's answer).
; -----------------------------------------------------------------------------
mou_ov_pall:
    push bp
    mov bp, mou_pall
    jmp short mou_ov_go
%ifdef KERN_BIG
mou_ov_p2cw:
    push bp
    mov bp, mou_p2cw
    jmp short mou_ov_go
mou_ov_p2dw:
    push bp
    mov bp, mou_p2dw
    jmp short mou_ov_go
mou_ov_p2wcmd:
    push bp
    mov bp, mou_p2wcmd
    jmp short mou_ov_go
%endif
mou_ov_newround:
    push bp
    mov bp, mou_newround
mou_ov_go:
    call KERNEL_SEG:spw_near
    pop bp
    ret

; -----------------------------------------------------------------------------
; mou_uart - is there an 8250 at port BX's base? (SPEC.md 9.5)
;
; The DIVISOR LATCH is the test. With LCR's DLAB set, base+0 is an ordinary
; read/write register, so writing two distinct values and reading each back
; proves a latch is there to hold them; an unpopulated ISA address answers
; 0FFh to both. Every 8250 variant has it - unlike the scratch register at
; +7, which the original 8250 on a period serial card does not.
;
; Two values and not one, because a bus that happens to float to the first
; would otherwise pass. The probe leaves DLAB set and the divisor scrambled,
; which costs nothing: the caller programs both immediately afterwards.
;
; This is the ONLY reason an IRQ is ever unmasked here. Unmasking IRQ3 on a
; machine with no COM2 card would arm a line nothing drives.
; ins:  BX = port row
; outs: CF = 1 if a UART answered (all registers preserved)
; -----------------------------------------------------------------------------
mou_uart:
    push ax
    push dx
    mov dx, [bx+mou_bases]
    add dx, 3                   ; LCR: DLAB = 1, so base+0 is the latch
    mov al, 0x80
    out dx, al
    sub dx, 3
    mov al, 0xAA
    out dx, al
    jmp short $+2               ; I/O settling (kernel/clock.inc's idiom)
    in  al, dx
    cmp al, 0xAA
    jne .no
    mov al, 0x55
    out dx, al
    jmp short $+2
    in  al, dx
    cmp al, 0x55
    jne .no
    stc
    jmp short .out
.no:
    clc
.out:
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; mouse_init - probe both ports, hook the vector of each one that answers,
;              program its UART (1200 baud 7N1, RX interrupt, DTR|RTS|OUT2 so
;              the mouse powers up), flush stale RX/LSR/IIR, unmask its IRQ.
; ins:  none
; outs: none (all registers preserved)
; -----------------------------------------------------------------------------
mouse_init:
    push ax
    push bx
    push cx
    push dx
    push si
    push es

    BLOBMARK 40
    ; --- which ports are actually there? (SPEC.md 9.5) -----------------------
    ; ...COUNTED AS THEY ARE FOUND (CX), which used to be a second walk of
    ; mou_bases below: fifteen bytes of `.ovl` that SPEC.md 9.7.2's int 15h
    ; hook needed, and the same count - a row is live exactly when mou_uart
    ; answered for it, and mou_uart preserves CX
    xor bx, bx
    xor cx, cx
.probe:
    call mou_uart
    jc .live
    mov word [bx+mou_bases], 0  ; nothing answered: retire the row, and every
    dec cx                      ; routine below skips it from here on
.live:
    inc cx
    inc bx
    inc bx
    cmp bx, MOU_PEND
    jb .probe

    ; --- one port is not a contest -------------------------------------------
    ; With a single serial card there is nothing that could steal the mouse's
    ; slot and nothing to weigh against, so the first packet settles it and is
    ; acted on - which is this kernel's behaviour byte for byte before COM2
    ; was a possibility. Only a machine with two live ports pays MOU_LOCKN.
    mov al, 1
    cmp cx, 2
    jb .one
    mov al, MOU_LOCKN
.one:
    mov [mou_need], al          ; per port (SPEC.md 9.4.1): the identify burst
    mov [mou_need+2], al        ; below may lower ONE of them again

    BLOBMARK 41
%ifdef KBD_I15
    ; --- does this ROM's int 09h hand its byte to int 15h AH=4Fh? ------------
    ; SPEC.md 9.7.2: the configuration table's feature byte 1, bit 4, into DL
    ; (10h yes, 0 no) for the int 09h block below, which is the only reader -
    ; DX is untouched between here and there. Asked BEFORE either vector is
    ; ours, so this is the ROM answering. An XT-class ROM has no such service
    ; and answers CF = 1 (the 5150's cassette code, AH = 80h; an XT's, 86h);
    ; IBM's contract for a table is CF = 0 AND AH = 0. ES and BX are the block
    ; below's to load, so neither needs keeping. Save FLAGS across the whole
    ; answer: the Pravetz 16S ROM rejects this with `stc / mov ah,86h /
    ; retf 2`, leaving IF clear. Consume its CF before restoring ours, or
    ; the timer stops and the serial reset's tick wait never finishes.
    pushf
    mov ah, 0xC0
    stc
    int 0x15
    mov dl, 0                   ; (a mov leaves CF alone)
    jc .no4f
    or ah, ah
    jnz .no4f
    mov dl, [es:bx+5]
    and dl, 0x10
.no4f:
    popf
%endif
    ; --- save each present port's old vector, install ours -------------------
    xor ax, ax
    mov es, ax
    xor bx, bx
.hook:
    cmp word [bx+mou_bases], 0
    je .nohook
    mov si, [bx+mou_ivecs]
    pushf
    cli
    mov ax, [es:si]
    mov [bx+mou_old_off], ax
    mov ax, [es:si+2]
    mov [bx+mou_old_seg], ax
    mov ax, [bx+mou_isrs]
    mov [es:si], ax
    mov ax, KERNEL_SEG          ; ...and NOT `cs`, which is what this said until
    mov [es:si+2], ax           ; the body moved into the boot overlay: CS is
                                ; the BLOB's there, and the blob becomes
                                ; somebody's heap claim at spl_finish, so the
                                ; vector would point into it. AX is dead here -
                                ; the value it carried went into [es:si] on the
                                ; line above. os88ovlchk rule 2b refuses the
                                ; other spelling now (SPEC.md 2.5.2)
    popf
.nohook:
    inc bx
    inc bx
    cmp bx, MOU_PEND
    jb .hook

    ; --- int 09h, for the one button key some BIOSes discard (SPEC.md 9.6.4) -
    ; EVERY TIER, which is a change from the first version and is what the
    ; guard in kbm_btn buys: the hook is a FALLBACK for a BIOS that throws
    ; keypad 5 away, and on one that delivers it int 16h wins and this claims
    ; nothing. The peek reads port 60h without acknowledging it, which is the
    ; same access DOS's own keyboard code makes.
    ;
    ; ES IS STILL 0 from the serial vectors above, which nothing in that loop
    ; touches (four bytes of `.ovl`, spent on the int 15h half below).
    pushf
    cli
%ifndef KBD_I15
    mov ax, [es:0x24]           ; int 09h's vector, saved for the chain
    mov [kbm_old9], ax
    mov ax, [es:0x26]
    mov [kbm_old9+2], ax
%else
    ; ...OR INT 15h, FOR AH=4Fh (SPEC.md 9.7.2): ONE of the two is hooked,
    ; and the one it is goes in [kbm_ivec] and its old vector in kbm_old9,
    ; which is the chain both entries end in. int 15h where the ROM said its
    ; int 09h calls 4Fh (DL above), so the ROM's own read is the only read and
    ; kbm_isr is not in that chain at all; int 09h everywhere else - the peek,
    ; exactly as it was, so an XT's IVT is the kernel before 9.7.2's
    mov si, 0x24
    mov ax, kbm_isr
    or dl, dl
    jz .hook9
    mov si, 0x54
    mov ax, kbm_i15
    mov [kbm_ivec], si
.hook9:
    mov cx, [es:si]             ; the vector found, saved for the chain - and
    mov [kbm_old9], cx          ; for mouse_unhook, which puts back
    mov cx, [es:si+2]           ; [kbm_ivec] from it
    mov [kbm_old9+2], cx
    mov [es:si], ax
    mov word [es:si+2], KERNEL_SEG ; not `cs` - see the int 0Ch/0Bh hook above
%endif
%ifndef KBD_I15
    mov word [es:0x24], kbm_isr
    mov ax, KERNEL_SEG          ; not `cs` - see the int 0Ch/0Bh hook above
    mov [es:0x26], ax
%endif
    popf


    BLOBMARK 42
    ; --- UART: 1200 baud, 7 data bits, no parity, 1 stop ---------------------
    mov ax, 0x0382              ; LCR: DLAB=1 + 7N1 bits
    call mou_ov_pall
    mov ax, 0x0060              ; divisor low = 96 (115200/96 = 1200)
    call mou_ov_pall
    mov ax, 0x0100              ; divisor high = 0
    call mou_ov_pall
    mov ax, 0x0302              ; LCR: DLAB=0, 7N1
    call mou_ov_pall

    BLOBMARK 43
    ; --- reset the mouse: DTR/RTS LOW, hold, then raise ----------------------
    ; A serial mouse is POWERED by DTR/RTS and resets itself on the RISING
    ; edge. Writing the final MCR value straight away only makes that edge on
    ; a cold boot, where the lines start low; on a Ctrl-Alt-Del warm boot
    ; they are still high from the previous session, the rewrite is no edge
    ; at all, and a mouse that was wedged (hot-plugged onto live lines, say)
    ; STAYS wedged until the user finds the power switch - which is exactly
    ; how this was found on a real 5150. Hold low for ~150ms (the parts want
    ; >=100ms unpowered to guarantee a reset), then raise: every boot now
    ; hands the mouse the same clean power-on a cold start does.
    mov ax, 0x0408              ; MCR: OUT2 only - DTR and RTS low. OUT2
    call mou_ov_pall            ; stays up throughout so the IRQ gate never
                                ; glitches the bus
    mov bx, [ticks]
    mov byte [mou_splt], 0      ; SPEC.md 15.3.3: the bar moves THROUGH this
.rstlow:                        ; wait now instead of over it
    mov ax, [ticks]
    sub ax, bx
    cmp al, [mou_splt]          ; a notch a tick, and nothing to lose by it:
    je .rstheld                 ; the mouse has no power during these three
    mov [mou_splt], al
    SPLCALL spl_stepq
.rstheld:
    cmp ax, MOU_RSTLOW
    jb .rstlow
    mov ax, 0x040B              ; MCR: DTR|RTS|OUT2 - powers the mouse and
    call mou_ov_pall            ; gates the IRQ onto the bus; this rising
                                ; edge is the mouse's reset
%ifdef MOU_DIAG
    mov ax, [ticks]             ; SPEC.md 9.4.6.5: the edge mdb_dt is measured
    mov [mdb_rt], ax            ; from. DATA in .text, which DS reaches from
%endif                          ; the overlay - only CODE addresses differ here

    BLOBMARK 44
    ; --- drain the identify burst (IER still 0, the IRQs still masked) -------
    ; The DTR/RTS edge makes a real Microsoft mouse announce itself: 'M',
    ; maybe '3', maybe a whole PnP string - bytes with bit 6 set that the
    ; ISR's resync rule would misread as packet headers (phantom clicks,
    ; cursor jumps). So they are discarded here, before RX interrupts are
    ; enabled; sched_init already runs, so [ticks] is live.
    ;
    ; They are also RECORDED (SPEC.md 9.4.1). This window is the one moment
    ; the kernel owns a port outright - IER 0, both IRQs masked, and the edge
    ; that provoked the burst was ours at a moment we chose - so what arrives
    ; in it is far better evidence than the packet contest can ever get, and
    ; throwing it away is what left a plugged-in mouse being power-cycled
    ; every MOU_REPOLL ticks for the whole session.
    mov cx, [ticks]
    mov byte [mou_splt], 0      ; ...and through this one, which is the long
%ifdef MOU_DIAG                 ; half (SPEC.md 15.3.3)
    mov [mdg_open], cx          ; SPEC.md 9.4.6: the window's own t=0, which is
%endif                          ; what makes mou_idlast a readable number
.settle:
    xor bx, bx
.sport:
    mov dx, [bx+mou_bases]
    or  dx, dx
    jz .snext
    add dx, 5                   ; LSR: RX data ready?
    in  al, dx
    test al, 0x01
    jz .snext
    sub dx, 5
    in  al, dx                  ; the identify byte: banked, then discarded
    call mou_idbyte
.snext:
    inc bx
    inc bx
    cmp bx, MOU_PEND
    jb .sport
    mov ax, [ticks]
    sub ax, cx
    cmp al, [mou_splt]          ; SPEC.md 15.3.3: a notch a tick, up to the
    je .idheld                  ; GUESS and no further - a machine with no
    mov [mou_splt], al          ; mouse spends MOU_IDWIN and holds for the
    cmp al, MOU_IDFLOOR         ; difference rather than jumping at the end.
    ja .idheld                  ; splf_stepq and not splf_step: 3.7 ms against
    SPLCALL spl_stepq          ; 32.4, and a 1200-baud 7N1 byte is 7.5 ms of
.idheld:                        ; line time (15.3.3.1)
%ifndef MOU_ID_SLOW
    cmp ax, MOU_IDWIN           ; the ceiling is unchanged: nothing waits longer
    jae .settled                ; than the window always did (SPEC.md 9.4.5)
    cmp ax, MOU_IDFLOOR         ; ...below the floor, never close early
    jb .settle
    call mou_idquiet            ; ...above it, CF = 1 means every port that has
    jnc .settle                 ; spoken has finished and one of them sounded
.settled:                       ; like a mouse
%else
    cmp ax, MOU_IDWIN           ; MOUIDSLOW=1: always spend the whole window.
    jb .settle                  ; The two arms are written out in full rather
%endif                          ; than sharing the compare, so this one emits
                                ; the same two instructions the pre-9.4.5
                                ; kernel did - a 2-byte drift here moves every
                                ; address in .text after it

%ifdef MOU_DIAG
    mov ax, [ticks]             ; SPEC.md 9.4.6: ticks SPENT, and the one fact
    sub ax, [mdg_open]          ; nothing else keeps - AX is dead here, the
    mov [mdg_used], ax          ; judge taking no argument
%endif
    call mou_idjudge            ; ...and who sounded like a mouse?

    mov ax, 0x0101              ; IER: RX data available only
    call mou_ov_pall
    call mou_ov_newround        ; ...before anything is unmasked, or the store
                                ; could land on a packet already in progress

    BLOBMARK 45
    ; --- flush whatever is stale, then unmask (in that order, per port) ------
    xor bx, bx
.flush:
    mov dx, [bx+mou_bases]
    or  dx, dx
    jz .fnext
    in  al, dx                  ; RX
    add dx, 5
    in  al, dx                  ; LSR
    sub dx, 3
    in  al, dx                  ; IIR
    mov cl, [bx+mou_masks]      ; ...and unmask this port's IRQ, which the
    not cl                      ; probe is what licenses: nothing is armed
    in  al, 0x21                ; on a line no card drives
    and al, cl
    out 0x21, al
.fnext:
    inc bx
    inc bx
    cmp bx, MOU_PEND
    jb .flush

    BLOBMARK 46
    ; --- ...and ONLY NOW the other socket (SPEC.md 9.9) ----------------------
    ; Serial first, then PS/2. It is an order rather than a preference: the
    ; serial half has no probe at all - only the identify burst and a contest -
    ; and the burst alone is MOU_IDWIN of this routine, so it runs to
    ; completion and this runs after it. Where both mice exist both end up
    ; live, and SPEC.md 9.5's contest settles it exactly as it settles two
%ifdef KERN_BIG
%ifndef NO_PS2
    call mou_p2_init
%endif
%endif
    BLOBMARK 47

    pop es
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    retf                        ; FAR: kmain reaches this through SPLGATE1

; -----------------------------------------------------------------------------
; mou_idbyte - bank one byte of port BX's identify burst (SPEC.md 9.4.1)
;
; Three facts per port, and they are the three the judgement below needs: the
; FIRST byte after our rising edge, how many arrived in all, and when the last
; one did. Nothing here decides anything - mouse_init is still mid-window and
; a burst that has only got as far as 'M' is indistinguishable from a stream
; that begins with one.
;
; ins:  BX = port row, AL = the byte just read
; outs: none (all registers preserved)
; -----------------------------------------------------------------------------
mou_idbyte:
%ifdef MOU_DIAG
    call KERNEL_SEG:ovw_mdb_rxb ; SPEC.md 9.4.6.5: the identify window's bytes
%endif                          ; are wire bytes too, and a mouse that answers
                                ; ONLY at boot is a reading of its own
    push ax
    push dx
    mov dl, [bx+mou_idn]
    or  dl, dl
    jne .notfirst
    mov [bx+mou_idb0], al       ; the first byte is the whole of rule 2
.notfirst:
    cmp dl, 0xFF                ; saturate: a stream must not wrap the count
    je  .stamp                  ; back down through MOU_IDMAX and pass rule 3
    inc byte [bx+mou_idn]
.stamp:
    mov ax, [ticks]
    mov [bx+mou_idlast], ax
    pop dx
    pop ax
    ret

%ifndef MOU_ID_SLOW
; -----------------------------------------------------------------------------
; mou_idquiet - may the identify window close now? (SPEC.md 9.4.5)
;
; THE DEFAULT since SPEC.md 9.4.5 shipped it - `make MOUIDSLOW=1` is the knob
; now, and it brings back the FULL window, not this. (The paragraph that stood
; here said the opposite - "MOUIDFAST=1 ONLY... it ships OFF" - the polarity
; of a knob that no longer exists, kept long enough to mislead.) The window
; has TWO jobs and this shortens only one of them safely. The identify half
; is finished the moment a port has said its piece and gone quiet -
; mou_idjudge's rules 3 and 4 are exactly that question, and asking them
; early asks nothing new. The DRAIN half is what protects a machine with a
; modem on the other port: bytes still in flight when IER goes on are
; bit-6-set and the ISR's resync rule reads them as packet headers, which is
; phantom clicks (SPEC.md 9.5.1). So the early close is bounded from BELOW by
; MOU_IDFLOOR as well as gated on quiet, and MOU_IDWIN remains the ceiling: a
; port that is still talking holds the window exactly as long as it ever did.
;
; The A/B is `make MOUIDSLOW=1` against the default, on the field machine -
; MartyPC has one serial mouse and no modem, and SPEC.md 9.5's awkward cases
; are the QEMU list (docs/TESTING.md).
;
; ins:  none (the test is per port, against each port's own last byte)
; outs: CF = 1 if the window may close; all registers preserved
; -----------------------------------------------------------------------------
mou_idquiet:
    push ax
    push bx
    push cx
    push dx
    mov dx, [ticks]
    xor cx, cx                  ; CL = has a port answered LIKE A MOUSE and
    xor bx, bx                  ; finished? CH is spare
.port:
    cmp word [bx+mou_bases], 0
    je  .next                   ; a port the probe rejected cannot answer
    mov al, [bx+mou_idn]
    or  al, al
    jz  .next                   ; silent so far - MOU_IDFLOOR covers this one,
                                ; and mou_idjudge's rule 1 refuses it anyway
    mov ax, dx
    sub ax, [bx+mou_idlast]     ; wrap-safe, like every other elapsed here
    cmp ax, MOU_IDQUIET
    jb  .talking                ; STILL ARRIVING on this port: hold the window
                                ; open, exactly as long as today would
    cmp byte [bx+mou_idb0], MOU_IDBYTE
    jne .next                   ; it spoke and stopped, but not like a mouse -
    mov al, [bx+mou_idn]        ; a short modem banner lands here, and gets the
    cmp al, MOU_IDMAX           ; FULL window rather than an early close
    ja  .next
    mov cl, 1                   ; mou_idjudge's rules 1-3, asked early. Rule 4
.next:                          ; is the quiet test above, and it is the same
    inc bx                      ; comparison against the same word
    inc bx
    cmp bx, MOU_PEND
    jb  .port
    or  cl, cl                  ; no mouse yet: there is nothing to close the
    jz  .talking                ; window FOR, so wait for the ceiling
    stc
    jmp short .out
.talking:
    clc
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

%endif
; -----------------------------------------------------------------------------
; mou_idjudge - which ports answered like a mouse? (SPEC.md 9.4.1)
;
; Four rules, all four required: something arrived, the first byte was 'M',
; no more than MOU_IDMAX arrived in all, and the port was quiet for the last
; MOU_IDQUIET ticks of the window. The last two are the ones that separate a
; mouse's burst from a modem's banner, and MOU_IDMAX alone cannot - a banner
; that happens to be short is still ARRIVING when the window closes.
;
; Then two consequences, deliberately unequal (SPEC.md 9.4.1):
;
;   [mou_idany]  the recovery cycle stands down. The safe half: a false
;                positive costs only the reset edges a LATER hot-plug would
;                have got, and no identify can claim a port, move the cursor
;                or queue a click.
;   [mou_need]   drops to 1, and only where EXACTLY ONE port identified -
;                which is SPEC.md 9.5's "one port is not a contest" with the
;                burst answering which port that is. Both identifying is
;                ambiguous and leaves both thresholds alone.
;
; Called once, from mouse_init, with the window just closed.
; ins:  none
; outs: none (all registers preserved)
; -----------------------------------------------------------------------------
mou_idjudge:
    push ax
    push bx
    push cx
    push dx
    mov dx, [ticks]             ; the window's closing tick, for rule 4
    xor cx, cx                  ; CL = how many identified, CH = the last one's
    xor bx, bx                  ; row (meaningful only where CL ends up 1)
.port:
    cmp word [bx+mou_bases], 0
    je  .next                   ; a port the probe rejected cannot answer
    mov al, [bx+mou_idn]
    or  al, al
    jz  .next                   ; rule 1: nothing arrived
    cmp al, MOU_IDMAX
    ja  .next                   ; rule 3: too many - this is a stream
    cmp byte [bx+mou_idb0], MOU_IDBYTE
    jne .next                   ; rule 2: it did not start with 'M'
    mov ax, dx
    sub ax, [bx+mou_idlast]     ; wrap-safe, like every other elapsed here
    cmp ax, MOU_IDQUIET
    jb  .next                   ; rule 4: still talking as the window closed
    mov byte [bx+mou_ident], 1
    mov byte [mou_idany], 1
    cmp byte [bx+mou_idn], MOU_IDSTRICT  ; ...and the tighter bar the THRESHOLD
    ja  .next                   ; wants (it is still counted as an identify
                                ; above: the stand-down is the cheap
                                ; consequence). Re-read rather than kept in AL,
                                ; which rule 4's `mov ax, dx` above spends -
                                ; held there it compared the low byte of the
                                ; ELAPSED TICKS and no port ever qualified
    inc cl
    mov ch, bl
.next:
    inc bx
    inc bx
    cmp bx, MOU_PEND
    jb  .port

    cmp cl, 1                   ; exactly one, or the burst has not told us
    jne .out                    ; which port is not a contest
    mov bl, ch
    xor bh, bh
    mov byte [bx+mou_need], 1
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

section .text                   ; ...and the overlay's serial five end here

; -----------------------------------------------------------------------------
; mou_settle - THE CONTEST IS OVER AND THIS BACKEND WON (SPEC.md 9.5.1)
;
; The five state bytes, written in ONE place, because there are four backends
; that can win one machine's contest - the serial run (mou_byte's .pkt), the aux
; port (mou_p2_isr), a pointing DRIVER (osapi_mouse_feed, SPEC.md 9.12) and
; kern_emu's backdoor (vmm_boot_x, SPEC.md 9.11.2) - and four copies of a
; five-store sequence is four places for one of the stores to be left out.
; Three of the four had already diverged when this was factored: the serial
; arm set no [mou_idany], the PS/2 arm set neither that nor [mou_line]'s
; constant, and only the driver's set all five. mou_apply carries the
; identical argument one layer down (a second copy of the both-buttons
; fall-through "would be got wrong"), and this is the same argument about the
; layer above it.
;
; THREE OF THE FOUR, and vmm_boot_x KEEPS ITS OWN COPY deliberately: it is
; blob code (`.boot2`), whose bytes the machine takes back at the end of kmain,
; so converting it would spend a four-byte `.text` thunk (the `ovw_mou_lockon`
; shape - the blob cannot near-call `.text`) to delete twenty-five bytes that
; are not resident in the first place. +4 to save 0. (It was `.cold` - and so
; resident - until SPEC.md 9.11.2.1, and this paragraph said `.ovl` then too.)
;
; [mou_idany] rides with [mou_seen] because the two are ADJACENT bytes - the
; SPEC.md 9.4.2 layout assertion at the foot of this file is what keeps them
; so - and the pair is then one word store rather than two byte stores.
; Setting it on every backend is free of consequence, not merely harmless:
; its one reader is mou_hotplug's state-0 arm, which is reached only while
; [mou_seen] is still 0, so no path can observe the difference.
;
; NOTHING HERE RETIRES THE LOSERS. mou_hotplug's `.have` arm does that on the
; UI task's next pass, and it does it in the right ORDER - power back up on
; every port FIRST, then mou_lockon - which a backend calling mou_lockon from
; its own settle skips. The serial and PS/2 arms have always relied on that
; pass; SPEC.md 9.12's driver now does too.
;
; IT IS A MACRO PLUS A ROUTINE, AND THE SPLIT IS THE 128KB KERNEL'S. The
; STORES are the thing that must exist once and they are MOU_SETTLE_STORES,
; sixteen bytes with no test and no return. The routine around them is the
; form a SECOND caller wants - the test and the `ret` - and kern_small has no
; second caller, because mou_p2_isr is KERN_BIG's and so is the driver
; (SPEC.md 51.0). Factoring for one caller there was MEASURED at +10 `.text`
; and it crossed a 512-byte image rung on a kernel that had three bytes left
; in one; kern_small takes the macro inline in mou_byte instead, where the
; `cmp byte [mou_seen], 0` the routine would do is already two instructions
; above it, and pays +1 for the [mou_idany] that arm never used to set.
;
; ins:  AH = the winning row (a mou_bases index, MOU_P2ROW, or MOU_FEEDROW);
;       AL = the 8259 bit its packets arrived on, or MOU_P2LINE for a backend
;       that is on no serial line at all
; outs: none. Clobbers AX; every other register preserved
; -----------------------------------------------------------------------------
%macro MOU_SETTLE_STORES 0
    mov [mou_port], ah
    mov [mou_line], al          ; the LINE, not the base (SPEC.md 9.5.2.1)
    mov ax, 0x0101
    mov [mou_idany], ax         ; [mou_idany] and [mou_seen], one word - the
                                ; %error at the foot of this file is what
                                ; keeps the two adjacent
    mov [mou_ptr], al           ; ...and the machine HAS a pointer, which is
                                ; the OTHER question (SPEC.md 9.6.6): the
                                ; keyboard mouse asks this one and not
                                ; "who won the serial contest"
%endmacro

%ifdef KERN_BIG
mou_settle:
    cmp byte [mou_seen], 0
    jne .out                    ; settled, and never revisited
    MOU_SETTLE_STORES
.out:
    ret
%endif

; (mou_claim - one more complete packet on port BX, SPEC.md 9.5 - is written
; in mou_byte's .pkt arm, its one caller, since kernel size pass 17: the
; account of the RUN it keeps is there too.)

; -----------------------------------------------------------------------------
; mou_newround - forget every port's part-built packet and part-built run
;
; A reset edge is a fresh contest and nothing may be carried across one. That
; is not tidiness: without it a modem accumulated a run out of result codes
; SECONDS apart - 'OK' then 'RING' then 'NO CARRIER', one packet each - which
; is indistinguishable, to a counter that never decays, from a mouse being
; moved.
; ins:  none
; outs: none (all registers preserved; the flags are not)
; -----------------------------------------------------------------------------
mou_newround:
    push ax                     ; four ACCUMULATOR stores, three bytes apiece,
    xor ax, ax                  ; where four immediate ones were six (size
    mov [mou_phase], ax         ; pass 9). The flags are not preserved, and no
    mov [mou_phase+2], ax       ; caller reads them across this
    mov [mou_run], ax
    mov [mou_run+2], ax
    pop ax
.ret:                           ; (mou_hotplug's settled exit lands here, a
    ret                         ; ret within short reach - kernel size pass 17)

; -----------------------------------------------------------------------------
; mou_lockon - the mouse has spoken on port [mou_port]: retire the others
;
; IER = 0 so the UART stops interrupting, and its IRQ masked at the 8259. The
; base is deliberately LEFT in place, because mouse_unhook still owes that
; port its original vector back.
;
; A second serial device is somebody else's - a modem, a printer, a terminal -
; and once the mouse is found its bytes can only cost interrupts and, through
; the ISR's shared packet state, corrupt real packets.
;
; THE MASK IS TAKEN FROM THE LINE, NOT FROM THE BASE (SPEC.md 9.5.2.1). 9.5.2
; fixed the ISR and left this behind: a loser's row says it is on IRQ4 because
; its base is 3F8, and on a Compaq Portable III the MOUSE is the thing on IRQ4
; - so retiring the loser masked the winner's own line. One movement settled
; the port, this ran on the UI task's next pass, and the mouse was dead for
; the session. IER = 0 is what actually silences a loser; the mask is the half
; that needed to know which wire, and only the ISR can say.
; ins:  none (reads [mou_port] and [mou_line])
; outs: none; CLOBBERS AX, BX, CX and the flags. NO BANK OF ITS OWN (kernel
;       size pass 18, -5): both callers own those three already -
;       mou_hotplug's .have banks AX..DX and leaves by kret_dx, and
;       vmmouse.inc's vmm_boot_x banks all eight and reloads the one it reads
; -----------------------------------------------------------------------------
mou_lockon:
    xor bx, bx
.port:
    cmp bl, [mou_port]
    je .next
    cmp bx, [ser_row]           ; a port LEASED before the contest settled is
    je .next                    ; SERIAL.DRV's until it is released: srl_close
                                ; retires it then (SPEC.md 115.2). With no
                                ; lease [ser_row] is FFFFh and never matches
    cmp word [bx+mou_bases], 0
    je .next
    mov ax, 0x0100              ; IER = 0 - and THIS is what silences the
    call mou_pout               ; loser, whatever line it turns out to drive
    mov cl, [bx+mou_masks]      ; the line its BASE says it is on...
    mov al, [mou_line]          ; ...against the one the mouse's packets
    or  al, al                  ; actually arrived on. Unknown (impossible:
    jz .next                    ; the settle sets it with [mou_seen]) masks
    cmp cl, al                  ; nothing, because the failure is silent
    je .next                    ; and permanent
    in  al, 0x21
    or  al, cl
    out 0x21, al
.next:
    inc bx
    inc bx
    cmp bx, MOU_PEND
    jb .port
%ifdef KERN_BIG
    cmp byte [mou_port], MOU_P2ROW  ; ...and the same question asked of the
    je mou_newround.ret             ; OTHER SOCKET: a serial port winning makes
    jmp mou_p2_off                  ; the PS/2 mouse the loser, and a loser is
                                    ; silenced (SPEC.md 9.9.4). Row 4 is no
                                    ; port, so when IT won the loop above has
                                    ; just retired both UARTs on its behalf.
                                    ; A TAIL jump, and the keep's `ret` is
                                    ; mou_newround's just above (pass 21, -1)
%else
    ret
%endif

; -----------------------------------------------------------------------------
; mou_hotplug - keep offering a hot-plugged mouse its reset (SPEC.md 9.4)
; in:  nothing; UI task, every pass, no lock needed (port I/O + .bss only)
; out: nothing (all registers preserved)
;
; mouse_init runs blind - there is no probe, and a machine with no mouse at
; boot is indistinguishable from one whose mouse has not spoken yet. So while
; NO packet has ever arrived ([mou_seen]), this re-runs init's reset edge
; every MOU_REPOLL ticks: drop DTR/RTS (the mouse's power), hold MOU_RSTLOW,
; raise - and a mouse plugged in at any point since the last attempt gets the
; same clean power-on a cold boot with it attached does. The identify burst
; the raise provokes arrives through the ISR this time (IER is live), so the
; raise arms [mou_drain] and the ISR discards RX for MOU_DRAINT.
;
; The cycle runs on EVERY present port at once (mou_pall), for the same
; reason mouse_init does: until a packet arrives there is nothing to say
; which port the mouse is on.
;
; The first complete packet sets [mou_seen] and this becomes one cmp per
; pass, forever. Until then the cost of being wrong is nil: with no serial
; card the port was never probed into existence, and with a healthy-but-idle
; mouse a cycle re-identifies it and the drain eats the burst. The one
; visible seam is that motion STARTED inside a drain window is eaten with it
; - up to ~1 s (MOU_DRAINT), self-healing on the next packet - the price
; of never mistaking a PnP string for a click.
; -----------------------------------------------------------------------------
mou_hotplug:
    cmp byte [mou_hpst], 2      ; TERMINAL: the mouse exists and its ports are
    je mou_newround.ret         ; settled (.have, below). ONE compare a pass
    push ax                     ; for the rest of the session - and state 2 is
    push bx                     ; reached only through .have, so it implies
    push cx                     ; [mou_seen], which nothing ever clears
    push dx
    cmp byte [mou_seen], 0
    jne .have                   ; the mouse exists: stand down - but see .have
    mov bx, [ticks]
    mov ax, bx
    sub ax, [mou_hpt]           ; the ONE stamp both wait states measure from
                                ; (SPEC.md 9.4.8): kmain's desktop tick, then
                                ; each drop and each raise. Wrap-safe
    cmp byte [mou_hpst], 1      ; state 1 (DTR held low), states 0/3 (waiting
    je .low                     ; out the interval)
%ifdef KERN_BIG
    cmp byte [mou_p2], 0        ; a PS/2 MOUSE answered its own reset (SPEC.md
    jne .done                   ; 9.9.4), which is the same statement as the
                                ; one below and a stronger one: there IS a
                                ; mouse on this machine, so stop offering the
                                ; serial ports power cycles under the user's
                                ; hand. Beside [mou_idany] and in state 0 ONLY,
                                ; for the reason spelled out there
%endif
%ifdef MOU_ROUND
    cmp byte [mdb_hold], 0      ; SPEC.md 9.4.6.5: the round has pinned DTR/RTS
    jne .done                   ; high. Beside [mou_idany] and in state 0 only,
%endif                          ; for the reason spelled out there
    cmp byte [mou_idany], 0     ; a port answered our reset edge like a mouse
    jne .done                   ; (SPEC.md 9.4.1), so there IS one and it must
                                ; not be power-cycled under the user's hand.
                                ; Tested in state 0 ONLY - from state 1 this
                                ; would strand DTR low and leave the mouse
                                ; unpowered for the session, which is 9.4's
                                ; own trap in the shape a new caller meets it.
                                ; Nothing is retired here: an identify moves
                                ; the prior, it does not settle the contest
    cmp ax, MOU_REPOLL          ; state 0/3: waiting out the poll interval,
                                ; measured from the desktop (kmain's stamp) or
                                ; from the last raise
    jb .done
    mov ax, 0x0408              ; drop DTR/RTS - power the mouse down. OUT2
    call mou_pall               ; stays up so the IRQ gate never glitches
    mov [mou_hpt], bx           ; THE DROP STAMP, which state 1 counts from
    mov byte [mou_hpst], 1
    jmp short .done
.low:
%ifdef MOU_ROUND
    cmp ax, [mdb_low]           ; SPEC.md 9.4.6.5: phase C substitutes a ~1.1 s
%else                           ; hold for MOU_RSTLOW's ~165 ms
    cmp ax, MOU_RSTLOW          ; state 1: low held since the DROP, whose tick
%endif                          ; [mou_hpt] carries - held low long enough?
    jb .done
    mov ax, 0x040B              ; the rising edge a serial mouse resets on
    call mou_pall
%ifdef MOU_DIAG
    mov [mdb_rt], bx            ; SPEC.md 9.4.6.5: mdb_dt's reference, and a
    inc word [mdb_cyc]          ; count of the edges the user's mouse has been
    mov word [mdb_dt], 0xFFFF   ; offered - which on a mouse that never answers
    mov word [mdb_dt+2], 0xFFFF ; is the only sign the poller is running at all
%endif
    mov [mou_hpt], bx           ; re-base the next interval from the raise -
    mov byte [mou_hpst], 3      ; and state 3 is state 0 that HAS dropped, which
                                ; is 9.4.2's "the poller fired" reading in a
                                ; byte the block already publishes
    mov [mou_dstamp], bx        ; the burst comes through the ISR now: arm the
    mov byte [mou_drain], 1     ; discard window - [mou_dstamp] is the quiet
                                ; test's last-byte tick (init to now) and
                                ; [mou_hpt], set one line above, is the
                                ; ceiling's raise tick (SPEC.md 9.4.8)
    call mou_newround           ; ...and a fresh reset edge is a fresh contest
.done:
    jmp kret_dx

.have:                          ; proof can arrive at an awkward moment: a
    mov ax, 0x040B              ; byte the UART latched before a drop can
    call mou_pall               ; complete a packet while DTR is LOW, and
                                ; standing down right there would leave the
                                ; mouse UNPOWERED forever - deader than the
                                ; bug this exists to fix. So put the power
                                ; back up on every port FIRST...
    call mou_lockon             ; ...and only then retire the ports the mouse
                                ; did not speak on.
.kbmwait:
    call task_yield             ; THE KEYBOARD MOUSE'S POINTER HALF GOES BACK
    cmp byte [kbm_in], 0        ; (SPEC.md 9.6.7) - but first EVERY task out
    jne .kbmwait                ; of it: OSAPI_MOUSE is worker-legal (20.6),
.kbmdrop:                       ; so a worker can be inside the image,
    call COLD_SEG:kbm_dropf     ; preempted, as [mou_ptr] lands, and one round
                                ; of the round-robin (SPEC.md 8) may give it
                                ; only the rest of a tick - so kbm_poll0
                                ; counts who is in, and task 0 yields until
                                ; none is. Its path makes no blocking call, so
                                ; the wait is a slice or two. A machine that
                                ; never adopted pays the yield and an empty
                                ; drop, once. `.kbmdrop` is tests/kbmadopt.py's
                                ; red arm, and its keep for the two rows that
                                ; fake a mouseless machine on one with a mouse
    mov byte [mou_hpst], 2      ; State 2 is terminal: this
    jmp short .done             ; is one compare per UI pass from here on
                                ; (the settled exit is mou_newround's ret on
                                ; BOTH kernels since kernel size pass 18: its
                                ; -1 evens mou_lockon's -5 on kern_small, as
                                ; it evened mou_claim's move on kern_big in 17)
kbm_in      db 0                ; tasks inside the pointer half's image now
                                ; (kbm_poll0's count) - HERE, never executed,
                                ; as the PARITY PAD the wait above's 7 bytes
                                ; need: mou_p2_isr and kbm_isr keep the parity
                                ; they were measured at (t_hotpar.py)

; -----------------------------------------------------------------------------
; mouse_unhook - silence every UART we programmed (IER=0), mask its IRQ again,
;                restore its old vector. Used before reboot.
;
; This walks the ports the PROBE found, not the one the mouse turned out to be
; on, which is why mou_lockon leaves a retired port's base in place: a vector
; still pointing into KERNEL_SEG after the handoff is a vector nobody owns.
; ins:  none
; outs: none (all registers preserved)
; -----------------------------------------------------------------------------
mouse_unhook:
    call kent_di                ; (kernel size pass 15: kent_di and ES, popped
    push es                     ; ahead of kret_di)

    mov al, 0xff
    call ser_release_inst      ; close UART lease before restoring IRQ vectors

    mov ax, 0x0100              ; IER = 0: no more UART interrupts
    call mou_pall

    xor bx, bx
%ifdef KERN_MEGA
    MEGA_SEG0 es                  ; segment 0 is the NULL selector
%else
    mov es, bx                  ; ES = 0 out of BX's zero: AX is written before
%endif                          ; it is read (kernel size pass 21: -2)
.port:
    cmp word [bx+mou_bases], 0
    je .next
    in  al, 0x21                ; mask this port's IRQ, straight out of the
    or  al, [bx+mou_masks]      ; table (size pass 10: 2 bytes)...
    out 0x21, al
    mov si, [bx+mou_ivecs]      ; ...and put its vector back
    mov ax, [bx+mou_old_off]
    mov cx, [bx+mou_old_seg]
    call mou_vset
.next:
    inc bx
    inc bx
    cmp bx, MOU_PEND
    jb .port

    ; --- ...and the AUXILIARY PORT, if a mouse ever answered on it (9.9.4) ---
    ; mou_p2_off is a no-op unless the PS/2 mouse is live - it may already have
    ; lost the contest and been retired - but the VECTOR is owed back either
    ; way, which is why [mou_p2st] and not [mou_p2] is what gates it: 8 is the
    ; step that installed it, and mou_p2_off clears [mou_p2] without touching
    ; int 74h. It is int 09h's trap below, on the other line.
%ifdef KERN_BIG
    call mou_p2_off
    cmp byte [mou_p2st], 8
    jb .nop2
    mov si, MOU_P2VEC
%ifdef KBD_I15
    mov bx, mou_p2old           ; (mou_vsetm: SPEC.md 9.7.2's size pass)
    call mou_vsetm
%else
    mov ax, [mou_p2old]
    mov cx, [mou_p2old+2]
    call mou_vset
%endif
.nop2:
%endif

    ; --- AND INT 09h, WHICH NOTHING PUT BACK (SPEC.md 9.6.5) -----------------
    ; mouse_init hooks int 09h for keypad 5 and this is the only place that
    ; can undo it. It went missing because the loop above walks mou_ivecs and
    ; the keyboard is not a UART, so the one vector installed outside that
    ; table was the one vector nothing restored - and the cost of that is not
    ; a leak, it is a HARD FREEZE ON THE NEXT KEYSTROKE.
    ;
    ; The only caller is sched_unhook, and the only caller of THAT is the
    ; Chip menu's Restart, which ends in int 19h. int 19h is the bootstrap
    ; loader and not POST: it does not reset the interrupt vector table. So
    ; int 09h survived the restart pointing at KERNEL_SEG:kbm_isr, the boot
    ; sector read a fresh kernel over that same segment, and mouse_init then
    ; saved the vector it found - its own predecessor, at its own offset -
    ; into kbm_old9. kbm_isr's `jmp far [cs:kbm_old9]` was a jump to itself.
    ;
    ; It does not grow the stack, so nothing overruns and nothing faults: it
    ; is a tight loop inside an interrupt gate, so IF is 0, IRQ1 is in service
    ; with no EOI coming, and the machine stops dead with the picture it had.
    ; The first key pressed after a soft restart ended the session.
%ifndef KBD_I15
    mov si, 0x24
    mov ax, [kbm_old9]
    mov cx, [kbm_old9+2]
    call mou_vset
%else
    ; ...OR INT 15h, THE SAME RULE FOR THE SAME REASON (SPEC.md 9.7.2):
    ; whichever mouse_init hooked, [kbm_ivec] names it. kbm_i15 is a
    ; KERNEL_SEG offset too, so a vector left behind is the next owner's code:
    ; kern_dos at the DOS handoff (whose own int 15h filter banks what it finds
    ; there), the fresh kernel after int 19h. On kern_mega in protected mode
    ; it is int 09h's again (mega_enter), as it always was there
    mov si, [kbm_ivec]
    mov bx, kbm_old9
    call mou_vsetm
%endif

    pop es
    jmp kret_di
                                ; (no PARITY pad: serial's five bytes above
                                ; are evened by mou_claim's -1, kernel size
                                ; pass 14)

%ifdef KBD_I15
; mou_vsetm - mou_vset with the vector's new value at DS:BX rather than in
; CX:AX: two of mouse_unhook's restores are a saved dword, and four bytes of
; load at each site is a call's worth of bytes (SPEC.md 9.7.2's size pass).
; Falls into mou_vset; AX and CX are lost
mou_vsetm:
    mov ax, [bx]
    mov cx, [bx+2]
%endif
; mou_vset - ES:SI = CX:AX, the one IVT write the three restores above share,
; under pushf/cli so no interrupt can take the vector half-written.
; in: ES:SI = the vector, CX:AX = segment:offset.  preserves everything
mou_vset:
    pushf
    cli
    mov [es:si], ax
    mov [es:si+2], cx
    popf
    ret

; -----------------------------------------------------------------------------
; osapi_mouse - out: CX = [mouse_x], DX = [mouse_y], AL = [mouse_btn]
;
; A package's tracking loop spins on this and does not return until the button
; comes up, exactly as menu_track / ui_drag / ui_grow do - so on a machine with
; no mouse it is a loop the keyboard has to be serviced from, or the button the
; keyboard latched can never be released and the UI task never comes back
; (SPEC.md 9.6.1). One compare on every machine that has a mouse.
;
; kern_big: A PROGRAM MAY TAKE THE MOUSE'S IRQ, AND THIS TAKES IT BACK (SPEC.md
; 9.13). Inside an fsx bracket a program owns the machine and may have hooked
; the mouse's vector out from under us; this is the call DOS's own
; DHK_MOUSE makes on every INT 33h read and every key poll - the same choke
; point kd_mou_read is for kern_dos - so the recovery needs no new slot.
;
; **KERN_BIG ONLY, AND THAT IS A FACT ABOUT THE DISK** rather than a judgement:
; `DOS.O88` is on no kern_small floppy, so that machine has nothing that can
; do this and pays nothing for it.
;
; It was a routine of its own (mouse_rearm) called from here; folded in (size
; pass 5) it shares this slot's [mou_ptr] test instead of repeating it, has no
; call/ret, and spends CX - an OUTPUT, dead until .live - where it pushed AX.
;
; **THE SEGMENT IS THE WHOLE TEST.** A DOS program's CS is never KERNEL_SEG, so
; the segment word alone says whether the vector is still ours - and a vector
; pointing INTO the kernel at some other offset is neither a theft this could
; distinguish nor one the machine would survive.
;
; `[mou_port]` IS the word tables' byte offset already - 0 or 2, and
; MOU_P2ROW = 4 which is no serial row - so it indexes them with no shift.
; Shifting it is the bug this routine was written with: row 2 indexed four
; bytes in, off the end of a two-port table, and a machine whose mouse is on
; COM1 never notices. It indexes mou_pout's base and NOTHING ELSE here: the
; vector and its stub are the LINE's row (SPEC.md 9.5.2.1, kd_mou_vec), since
; a 2F8 card jumpered to IRQ4 speaks on int 0Ch, which is row 0's.
; -----------------------------------------------------------------------------
osapi_mouse:
    cmp byte [mou_ptr], 0           ; nothing has proven itself a pointer: poll
%ifdef KERN_BIG                     ; the keyboard mouse, and there is no port
    je .poll                        ; of OURS to defend either
    cmp byte [fsx_task], 0xFF       ; no bracket up, so nothing can have taken
    je .live                        ; the IRQ: every ordinary caller stops here
    push ax
    push bx
    push di                         ; (no SI bank: DI becomes the vector's
    push es                         ; pointer below - kernel size pass 20)
    mov bl, [mou_port]
    cmp bl, MOU_PEND                ; the PS/2 row (and the driver row) are not
    jae .done                       ; a UART and index no serial table
    xor bh, bh                      ; BX = the PORT's row, for mou_pout
%ifdef DRV_PEN
    cmp [mou_seen], bh              ; ...and NO port at all when only a held
    je .done                        ; light pen set [mou_ptr] (SPEC.md 9.17)
%endif
    xor di, di                      ; DI = the LINE's row: IRQ4 is row 0's
%ifndef KERN_MEGA
    mov es, di                      ; ES = 0, the IVT, while DI is still 0
%endif                              ; (kernel size pass 21: -2)
    cmp byte [mou_line], MOU_L4     ; int 0Ch and mou_isr, IRQ3 row 2's -
    je .row                         ; whichever base the card answered at
    inc di                          ; (two `inc`s, not `mov di, 2`: a byte
    inc di                          ; less and no slower on an 8088, kernel
.row:                               ; size pass 18 - the re-hook arm only)
    mov dx, [di+mou_isrs]           ; DX = our ISR and DI = the vector, the row
    mov di, [di+mou_ivecs]          ; index spent: DX and CX are this call's
                                    ; outputs, loaded at .live, so neither needs
                                    ; a bank and SI's push and pop went (kernel
                                    ; size pass 20, -2 and ~10 clocks a pass)
%ifdef KERN_MEGA
    MEGA_SEG0 es                  ; segment 0 is the NULL selector (AX is
%endif                          ; popped or reloaded below: no zero kept)
    mov cx, cs
    cmp [es:di+2], cx               ; still ours? ONE compare, which is what
    je .done                        ; every pass but a theft pays
    pushf                           ; ...and one critical section over the
    cli                             ; vector AND the mask, not two
    mov [es:di+2], cx
    mov [es:di], dx
    mov ax, 0x040B                  ; MCR: DTR|RTS|OUT2 - a program that took
    call mou_pout                   ; the vector took the UART with it, and
    mov ax, 0x0101                  ; Battle Chess leaves MCR = 08h, which is a
    call mou_pout                   ; Microsoft mouse with no power. IER = 1 is
    in  al, 0x21                    ; the one thing mouse_init alone wrote
    mov ah, [mou_line]              ; (SPEC.md 96.45.2), so it is written here
    not ah
    and al, ah
    out 0x21, al
    popf
.done:
    pop es
    pop di
    pop bx
    pop ax
    jmp short .live
.poll:
%ifdef KERN_MEGA
    cmp byte [fsx_rmode], 0         ; a REAL-MODE bracket (SPEC.md 53.2.3):
    jne .live                       ; the keyboard pointer's menu path is
%endif                              ; `.cold`, above 1MB - the words alone
%else
    jne .live
%endif
    call kbm_poll
.live:
    mov cx, [mouse_x]
    mov dx, [mouse_y]
    mov al, [mouse_btn]
    ret

%ifndef KERN_SMALL
; osapi_mouse_rel - OSAPI_MOUSE_REL (0x0236, SPEC.md 9.14), a JUMP cell: the
; caller's far call lands here with its own DS. Out CX = dx, DX = dy, the raw
; mickeys since the last call, each taken and zeroed by one xchg; AL =
; mouse_btn. Flags and every other register kept (popf restores the caller's).
; NO cli: a report landing between the two xchgs has its dy answered by the
; next call instead of this one - delayed a frame, never lost.
;
; THROUGH CS, not a DS bank, on the real-mode kernels (kernel size pass 21):
; CS is KERNEL_SEG in .text, so three `cs:` prefixes replace `push ds` /
; KDS / `pop ds` - 21 bytes for 22, and ~35 clocks a call faster on an 8088
; (three 2-clock prefixes against two pushes, two pops). kern_mega's CS is a
; read-only code selector in protected mode, so it keeps the bank. The odd
; byte pairs with the PARITY nop after mou_p2_off, which goes
; (tests/unit/t_hotpar.py)
osapi_mouse_rel:
%ifdef KERN_MEGA
    push ds
    KDS
    pushf
    xor cx, cx
    xchg cx, [mou_rx]
    xor dx, dx
    xchg dx, [mou_ry]
    mov al, [mouse_btn]
    popf
    pop ds
%else
    pushf
    xor cx, cx
    xchg cx, [cs:mou_rx]
    xor dx, dx
    xchg dx, [cs:mou_ry]
    mov al, [cs:mouse_btn]
    popf
%endif
    retf
%else
; kern_small: OSAPI_MOUSE_REL AND OSAPI_KEY_MAP REFUSE (SPEC.md 9.14, 9.7.3) -
; the owner gated both off the 128KB machine, which is locked under its
; 70.5KB heap rung. Both cells stay where every kernel has them and land
; HERE: AX = 1, CF = 1, api_refuse's answer (xm_copy's three instructions,
; called near), every other register kept. Four bytes, EVEN, for t_hotpar
osapi_mouse_rel:
osapi_key_map:
    call xm_copy
    retf
%endif

%ifdef KERN_BIG
; =============================================================================
; The PS/2 mouse (SPEC.md 9.9)
;
; KERN_BIG ONLY, and that is SPEC.md 62.9.15's split used the way it is meant
; to be: kern_small is the 128-256KB machine's kernel, every one of which is an
; XT whose keyboard is an 8255 and whose [cpu_tier] would refuse all of this at
; run time anyway. So it is compiled out there rather than carried as ~700
; bytes that provably cannot execute - the STATE below stays in both builds, so
; that SPEC.md 9.4.2's published block is the same shape whatever kernel a test
; package is reading.
;
; The 8042 keyboard controller's AUXILIARY device port, on IRQ12 / int 74h,
; which is where every machine above an XT puts its mouse.
;
; UNLIKE A SERIAL MOUSE, THIS ONE ANSWERS. SPEC.md 9.4 opens with "there is no
; probe - a machine with no mouse is indistinguishable from one whose mouse has
; not spoken yet", and that is a fact about a serial mouse and false here: a
; reset the device acknowledges with 0xFA and completes with 0xAA is a probe in
; exactly the sense the serial side has never had. So there is no run threshold
; on this side and nothing to weigh against - the aux port carries ONE device -
; and the first complete packet settles [mou_port] and is acted on, which is
; SPEC.md 9.5's "one port is not a contest" reached by a stronger road.
;
; NOTHING HERE RUNS ON THE TARGET MACHINE. An 8088's keyboard is an 8255 PPI at
; 60h-63h, 64h is not decoded at all, and what a write there reaches is a
; question about one machine's address decoding that nobody should have to
; answer to boot a desktop. The whole module is behind [cpu_tier], so on an XT
; mou_p2_init is one compare and a ret (SPEC.md 9.9.2).
; =============================================================================

; -----------------------------------------------------------------------------
; mou_p2wr - wait until the 8042's input buffer is empty, so a write is safe
; ins:  none
; outs: CF = 1 on timeout (all registers preserved)
; -----------------------------------------------------------------------------
mou_p2wr:
    push ax
    push cx
    push dx
    mov dx, [ticks]
.w:
    in  al, MOU_P2CMD
    test al, 0x02               ; IBF: the controller has not taken the last
    jz .out                     ; byte yet. (`test` CLEARS CF, so the ready
                                ; exit is already the CF = 0 answer - size
                                ; pass 9; vid_dual_ok's header is the warning
                                ; about the same fact read the other way)
    mov cx, [ticks]
    sub cx, dx                  ; wrap-safe: elapsed since the wait began
    cmp cx, MOU_P2TMO
    jb .w
    stc                         ; timed out
.out:
    pop dx                      ; a pop does not touch the flags, so CF is the
    pop cx                      ; answer all the way out
    pop ax
    ret

%ifndef MOU_IN_BLOB             ; kern_big, AND a kern_small knob build (kernel.asm)
section .ovl
%else
B3SECT                          ; ...SPLIT WITH mou_uart's BLOCK ABOVE: the
                                ; HB_EARLY kernels' arm (kern_big, kern_emu -
                                ; mouse_init runs after the hibernation
                                ; probe's mount, so from `.boot3`; kernel.asm's
                                ; HB_EARLY block). mouse_init near-calls
                                ; mou_p2_init, so the two blocks land in ONE
                                ; section on every build
%endif
                                ; ...and the PS/2 half's first (see the block
                                ; above mou_uart). mou_p2rd is read-only on the
                                ; 8042 and mou_p2_init and mou_p2dev are its
                                ; only callers; mou_p2_off, which is the runtime
                                ; one, reads nothing (its own header says so)
; -----------------------------------------------------------------------------
; mou_p2rd - take the next byte the 8042 offers
; ins:  none
; outs: AL = the byte, CF = 1 on timeout. Every other register preserved.
;
; It takes whatever is in that buffer, and that is safe ONLY because every
; caller runs inside mou_p2_init's 0xAD window: with the keyboard interface
; disabled nothing but the auxiliary device can put a byte there. Outside that
; window this would steal keystrokes from int 09h, which is why mou_p2_off
; below - the one PS/2 routine that runs on the UI task - reads nothing.
; -----------------------------------------------------------------------------
mou_p2rd:
    push cx
    push dx
    mov dx, [ticks]
.w:
    in  al, MOU_P2CMD
    test al, 0x01               ; OBF: is there anything to take?
    jnz .got
    mov cx, [ticks]
    sub cx, dx
    cmp cx, MOU_P2TMO
    jb .w
    stc
    jmp short .out
.got:
    in  al, MOU_P2DAT
    clc
.out:
    pop dx
    pop cx
    ret

section .text                   ; ...and the writers below are RESIDENT: they
                                ; are what mou_p2_off uses to retire the mouse
; -----------------------------------------------------------------------------
; mou_p2cw / mou_p2dw - a command byte to 64h / a data byte to 60h
; ins:  AL = the byte
; outs: CF = 1 if the controller never took it (all registers preserved)
; (OUT writes no flag, so a successful write returns mou_p2wr's CF = 0 and
; needs no clc of its own)
; -----------------------------------------------------------------------------
mou_p2cw:
    call mou_p2wr
    jc .out
    out MOU_P2CMD, al
.out:
    ret

; -----------------------------------------------------------------------------
; mou_p2wcmd - write AL as the 8042's COMMAND BYTE (0x60, then the value)
; ins:  AL = the new command byte
; outs: CF = 1 if either half stalled (all registers preserved)
; ...and it FALLS INTO mou_p2dw for the value, which is why it sits between
; the two writers.
; -----------------------------------------------------------------------------
mou_p2wcmd:
    push ax
    mov al, 0x60
    call mou_p2cw
    pop ax
    jc mou_p2cw.out

mou_p2dw:
    call mou_p2wr
    jc .out
    out MOU_P2DAT, al
.out:
    ret

%ifndef MOU_IN_BLOB             ; kern_big, AND a kern_small knob build (kernel.asm)
section .ovl
%else
B3SECT                          ; ...SPLIT WITH mou_uart's BLOCK ABOVE: the
                                ; HB_EARLY kernels' arm (kern_big, kern_emu -
                                ; mouse_init runs after the hibernation
                                ; probe's mount, so from `.boot3`; kernel.asm's
                                ; HB_EARLY block). mouse_init near-calls
                                ; mou_p2_init, so the two blocks land in ONE
                                ; section on every build
%endif
                                ; ...and the overlay's last four: mou_p2dev,
                                ; mou_p2flush, mou_p2drain and mou_p2_init, all of which only
                                ; mouse_init's probe reaches
; -----------------------------------------------------------------------------
; mou_p2dev - send AL to the AUXILIARY DEVICE and collect its acknowledgement
; ins:  AL = the device command
; outs: CF = 1 if the write stalled or the device did not answer 0xFA.
;       AL destroyed; every other register preserved.
; -----------------------------------------------------------------------------
mou_p2dev:
    push ax
    mov al, 0xD4                ; "the next data byte is for the aux device"
    call mou_ov_p2cw
    pop ax
    jc .out
    call mou_ov_p2dw
    jc .out
    call mou_p2rd
    jc .out
    cmp al, 0xFA                ; ACK, and nothing else will do: 0xFE is a
    je .out                     ; resend and 0xFF is a device that is not there
    stc
.out:
    ret

; -----------------------------------------------------------------------------
; mou_p2flush - empty the 8042's output buffer
; ins:  none
; outs: none (all registers preserved)
; -----------------------------------------------------------------------------
mou_p2flush:
    push ax
    push cx
    mov cx, 16                  ; BOUNDED: a controller wedged with OBF stuck
.f:                             ; set must not hang the boot
    in  al, MOU_P2CMD
    test al, 0x01
    jz .out
    in  al, MOU_P2DAT
    loop .f
.out:
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; mou_p2drain - empty the 8042's output buffer UNTIL IT STAYS EMPTY
; ins:  none
; outs: none (all registers preserved)
;
; mou_p2flush empties what is there NOW. That is not enough after a step that
; timed out: the controller may still answer it, and on the STPC board of
; SPEC.md 9.9.1.1 it did - its own FE to an unanswered D4 FF arrived just past
; MOU_P2TMO, as an AUX byte. With IRQ12 masked (as .fail leaves it) nobody
; ever reads that byte, the 8042's one output buffer stays full, and the
; KEYBOARD can deliver nothing for the session: no key, no LED ACK. So the
; failure path waits for MOU_P2QUIET ticks with nothing arriving, taking
; whatever does arrive, at most MOU_P2DMAX ticks in all. Runs with the
; keyboard interface still disabled, so nothing it takes is a keystroke.
; -----------------------------------------------------------------------------
mou_p2drain:
    push ax
    push cx
    push dx
    mov dx, [ticks]             ; DX = when the drain began
    mov cx, dx                  ; CX = when it was last busy
.w:
    in  al, MOU_P2CMD
    test al, 0x01
    jz .idle
    in  al, MOU_P2DAT           ; a late byte: taken, and the quiet restarts
    mov cx, [ticks]
.idle:
    mov ax, [ticks]
    sub ax, dx                  ; wrap-safe, as mou_p2wr
    cmp ax, MOU_P2DMAX
    jae .out                    ; the cap: never hold the boot
    mov ax, [ticks]
    sub ax, cx
    cmp ax, MOU_P2QUIET
    jb .w
.out:
    pop dx
    pop cx
    pop ax
    ret

%ifndef KERN_MEGA
; -----------------------------------------------------------------------------
; mou_p2bi - the IBM PS/2 Model 25 and Model 30 (8086): the pointing device
;            through the machine's own BIOS (SPEC.md 9.9.10)
;
; These are the 8086 machines with a PS/2 mouse socket, and they have NO 8042:
; the keyboard and the mouse are two serial interfaces in the system board's
; gate array (data at 67h/68h), BOTH ON IRQ1, which the ROM's int 09h demuxes
; and hands a pointing-device packet to the handler `int 15h C207` names. Port
; 64h is not there at all, so 9.9.1's probe cannot be the road and the tier
; gate stays. The model byte FAh at F000:FFFE is the fact this asks: those
; two machines and nothing else, so a clone XT's ROM is never handed C2xx.
;
; ins:  none. DS = KERNEL_SEG, IF = 1 (the ROM's C2xx calls wait on IRQ1)
; outs: none (all registers preserved). [mou_p2bio] = 1 if the mouse is live,
;       else 0 (not this machine), 80h (POST found no pointing device) or
;       81h-83h (the call that failed, its AH in [mou_p2bah])
; -----------------------------------------------------------------------------
mou_p2bi:
    push ax
    push bx
    push es
    mov ax, 0xF000
    mov es, ax
    cmp byte [es:0xFFFE], 0xFA  ; the Model 25 or 30 (8086), by its ROM
    jne .out
    mov byte [mou_p2bio], 0x80
    int 0x11                    ; ...and did ITS POST find a pointing device?
    test al, 0x04               ; Bit 2. Without it C205 costs the ROM's own
    jz .out                     ; timeout on every mouseless boot
    mov byte [mou_p2bio], 0x81
    mov ax, 0xC205              ; initialise: three-byte packets, which
    mov bh, 3                   ; resets the device as well
    int 0x15
    jc .fail
    inc byte [mou_p2bio]        ; 82h
    mov ax, KERNEL_SEG
    mov es, ax
    mov bx, mou_p2_cb           ; ES:BX = the handler the ROM far-calls
    mov ax, 0xC207
    int 0x15
    jc .fail
    inc byte [mou_p2bio]        ; 83h
    mov ax, 0xC200              ; enable
    mov bh, 1
    int 0x15
    jc .fail
    mov byte [mou_p2bio], 1     ; live
    jmp short .out
.fail:
    mov [mou_p2bah], ah
.out:
    pop es
    pop bx
    pop ax
    ret
%endif

; -----------------------------------------------------------------------------
; mou_p2_init - probe the auxiliary port and, if a mouse answers, commit to it
;
; The five steps of SPEC.md 9.9.1, each a QUESTION whose wrong answer abandons
; the whole thing and puts the controller back exactly as it was found, and
; then the commitment - which nothing reaches until a device has answered
; 0xFA 0xAA to a reset edge this kernel made.
;
; ins:  none
; outs: none (all registers preserved). [mou_p2] = 1 if the mouse is live and
;       [mou_p2st] = how far the handshake got either way (SPEC.md 9.4.4).
; -----------------------------------------------------------------------------
mou_p2_init:
    cmp byte [cpu_tier], CPU_8086
%ifdef KERN_MEGA
    je .none                    ; an XT has no 8042 - and this is the whole of
%else                           ; what it costs there (SPEC.md 9.9.2). NOTHING
    je mou_p2bi                 ; below has run, so nothing has been written.
%endif                          ; An 8086 PS/2 has none either, and its own
                                ; ROM's road (9.9.10) is the one it gets
    push ax
    push bx
    push si
    push es

    in  al, 0x21                ; IRQ1 MASKED FOR THE LENGTH OF THE PROBE, and
    mov [mou_p2m1], al          ; its old state banked so .quit puts back what
    or  al, MOU_P2KIRQ          ; it found. This is the same argument as the
    out 0x21, al                ; IRQ12 mask below and it was MISSED, because
                                ; 0xAD looks like it covers it and does not:
                                ; disabling the keyboard interface stops the
                                ; KEYBOARD reaching the output buffer, while
                                ; IRQ1 is tied to OBF and gated by the command
                                ; byte's bit 0 - so every reply the CONTROLLER
                                ; makes raises it, the BIOS's int 09h reads
                                ; 60h, and our byte is gone. It is a RACE, so
                                ; it reads as a controller that answers
                                ; sometimes: the same build read the command
                                ; byte on one boot and timed out on the next.
                                ; The byte stays in the buffer for us while the
                                ; line is masked, and a keystroke that arrives
                                ; is still pending when it is unmasked

    in  al, 0xA1                ; IRQ12 MASKED BEFORE ANYTHING IS ASKED. The
    or  al, MOU_P2SL            ; machine's BIOS may have left the line armed
    out 0xA1, al                ; with a handler of its own, and that handler
                                ; reading 60h takes the replies below out from
                                ; under this routine - which reads exactly like
                                ; a controller that stopped answering. It stays
                                ; masked to the last instruction, so nothing
                                ; here is ever racing an interrupt

    mov al, 0xAD                ; THE KEYBOARD INTERFACE OFF, and not for
    call mou_ov_p2cw            ; tidiness: the 8042 has ONE output buffer and
    jc .quit                    ; int 09h is live, so a keystroke landing in
                                ; the middle of this raises IRQ1, the BIOS
                                ; reads 60h, and the byte it takes is OUR
                                ; device's reply. The keystroke is delivered
                                ; out of the keyboard's own buffer when 0xAE
                                ; puts the interface back below
    call mou_p2flush

    mov byte [mou_p2st], 1      ; THE COMMAND BYTE, READ ONCE AND READ EARLY.
%ifdef MOU_DIAG                 ; This is the position the read WORKS in on
    in  al, MOU_P2CMD           ; every controller seen so far, and the probe
    mov [mou_p2pre], al         ; now spends it here and asks nothing else of
    mov byte [mou_p2sub], 1     ; the controller before the device reset
%endif
    mov al, 0x20
    call mou_ov_p2cw
    jc .quit                    ; NOT .fail: nothing is banked yet, so there is
    call mou_p2rd               ; no command byte to put back and .fail would
    jc .quit                    ; write a zero over this machine's
%ifdef MOU_DIAG
    mov [mou_p2cm1], al
    mov byte [mou_p2sub], 2
%endif
    mov ah, al                  ; AH = it as the BIOS left it, plus bit 4 from
    and al, 0xEF                ; the 0xAD above
    mov [mou_p2cmdr], al        ; THE RAW BYTE, bit 4 alone cleared - what the
                                ; FAILURE paths put back (SPEC.md 9.9.7). It is
                                ; a second bank because the one below forces
                                ; bit 5, and bit 5 is the AUX CLOCK on a PS/2
                                ; controller and PC MODE on an AT one: writing
                                ; it on the machine that has no aux port stops
                                ; the 8042 translating, and every key on the
                                ; machine comes out as a different character
    or  al, 0x20                ; ...and the doctored one, which mou_p2_off
    mov [mou_p2cmd0], al        ; alone reads now. That path runs only where a
                                ; PS/2 mouse answered its own reset, so bit 5
                                ; there is the aux clock by construction, and
                                ; it wants it off beside its own 0xA7

    mov byte [mou_p2st], 2      ; IS THERE AN AUXILIARY PORT HERE AT ALL?
    test ah, 0x02               ; BIT 1: this machine's own firmware armed
    jnz .haveaux                ; IRQ12 for a device on that port. A BIOS does
                                ; not arm an interrupt for a port its
                                ; controller has not got, so this is the
                                ; evidence the probe was reaching for - and it
                                ; is already in the byte just read, which costs
                                ; the controller no second question
    test ah, 0x20               ; ...or bit 5 already clear, which says the
    jz .haveaux                 ; same thing more directly: the port is CLOCKED
                                ;
                                ; IT IS ALSO WRONG ON AN AT CONTROLLER, where
                                ; bit 5 is PC MODE and not the aux clock - and
                                ; IT STAYS (SPEC.md 9.9.7). Being wrong here
                                ; costs a probe that fails at step 5 and puts
                                ; the controller back; taking it out costs the
                                ; PHOENIX 8042 its mouse, because every machine
                                ; whose BIOS left bit 1 clear would then go
                                ; down the road below, which is the road that
                                ; stopped on that controller. A known machine
                                ; for a hypothetical one is the wrong trade,
                                ; and the misidentification is HARMLESS now
                                ; that .fail restores the byte it found

    ; --- no evidence in the byte: ask 0xA8 and look, the older road ---------
    ; Kept for the controller whose BIOS left both bits saying nothing. It is
    ; the road that does not work on a Phoenix 8042 - enabling the port with
    ; the keyboard interface disabled puts that controller somewhere it will
    ; not answer a second command byte read from - so it is the FALLBACK
    ; rather than the path, and a machine that has to take it is no worse off
    ; than it was.
%ifdef MOU_DIAG
    mov byte [mou_p2sub], 3
%endif
    mov al, 0xA8
    call mou_ov_p2cw
    jc .jfail                   ; (.noaux IS .fail, so its trampoline is too:
    call mou_p2flush            ; three bytes of `.ovl`, SPEC.md 9.7.2)
    mov al, 0x20
    call mou_ov_p2cw
    jc .jfail
    call mou_p2rd
    jc .jfail
%ifdef MOU_DIAG
    mov byte [mou_p2sub], 4
    mov [mou_p2cm1], al
%endif
    test al, 0x20               ; did 0xA8 take?
%ifdef MOU_DIAG
    jz .haveaux
    mov byte [mou_p2aux], 0xE1  ; no: nothing here has an auxiliary port
    jmp .jfail
%else
    jnz .jfail                  ; no: nothing here has an auxiliary port
%endif

.haveaux:
%ifdef MOU_DIAG
    mov byte [mou_p2aux], 0xE0
%endif
    mov al, 0xA8                ; enable it - and NOTHING is read back. Step 3
    call mou_ov_p2cw            ; writes the command byte with bit 5 clear as
    jc .jfail                   ; well, so the port is enabled BOTH ways that
    call mou_p2flush            ; controllers differ about, and the device
                                ; reset below is what actually decides

    mov byte [mou_p2st], 3
    mov al, [mou_p2cmd0]
    and al, 0xDD                ; bit 5 clear: run the aux clock. Bit 1 clear:
    or  al, MOU_P2KOFF          ; IRQ12 stays OFF until the vector is ours
    call mou_ov_p2wcmd          ; ...AND BIT 4 STAYS SET, which is 0xAD's own
    jc .jfail                   ; doing held rather than handed back. The bank
                                ; above deliberately clears it - mou_p2_off
                                ; writes that byte on the UI task and must not
                                ; disable the keyboard - so every write made
                                ; INSIDE this window has to put it back, or
                                ; this one line undoes step 1 for the whole of
                                ; the reset below (SPEC.md 9.9.1)

    mov byte [mou_p2st], 4      ; reset the device...
    mov al, 0xFF
    call mou_p2dev
    jc .jfail
    mov byte [mou_p2st], 5      ; ...and wait out its self-test, which the part
    mov bx, MOU_P2BAT           ; is allowed half a second for. The SHORT wait
.bat:                           ; retried, rather than a second timeout to size
    call mou_p2rd
    jnc .bdone
    dec bx
    jnz .bat
.jfail:
    jmp .fail                   ; NOT `jmp short`: under MOUDIAG=1 the extra
                                ; arms between here and .fail push the target
                                ; past +127 (SPEC.md 9.4.7), and NASM's own
                                ; optimiser emits the two-byte form whenever it
                                ; fits - so every shipped build is unchanged and
                                ; the knob assembles. The knob had NO
                                ; t_buildmatrix row until this move; it does
                                ; now, and this is the break it found on its
                                ; first run
.bdone:
    cmp al, 0xAA                ; BAT passed?
    jne .fail
    mov byte [mou_p2st], 6
    call mou_p2rd               ; the device ID: BANKED AND PUBLISHED, never
    jc .fail                    ; tested - a wheel mouse sitting in its 3-byte
    mov [mou_p2id], al          ; boot mode is exactly the mouse this decoder
                                ; wants, and refusing it would buy nothing

    call mou_p2knock            ; THE WHEEL'S KNOCK (SPEC.md 9.9.8) - a body
                                ; below this routine's ret, out of the span of
                                ; every jump to .fail

    ; --- a mouse answered: from here it is commitment, not probing -----------
    ; THE VECTOR FIRST, and that ordering is not tidiness - it is the defect
    ; this was found with. Arming IRQ12 in the command byte while int 74h still
    ; points at the machine's own BIOS hands the very next byte - the 0xF4
    ; acknowledgement - to a handler that reads 60h and drops it, and the enable
    ; then times out with [mou_p2st] stuck at this step. It looks exactly like
    ; a controller that stopped answering, on a machine where every earlier
    ; step passed.
    mov byte [mou_p2st], 7
    xor ax, ax
    mov es, ax
    mov si, MOU_P2VEC
    pushf
    cli
    mov ax, [es:si]
    mov [mou_p2old], ax
    mov ax, [es:si+2]
    mov [mou_p2old+2], ax
    mov word [es:si], mou_p2_isr
    mov ax, KERNEL_SEG          ; not `cs` - see the int 0Ch/0Bh hook in
    mov [es:si+2], ax           ; mouse_init
    popf
    mov byte [mou_p2st], 8      ; ...and 8 is what says the vector is OURS,
                                ; which is the one thing mouse_unhook has to
                                ; know and [mou_p2] cannot tell it: mou_p2_off
                                ; clears that byte when this mouse loses the
                                ; contest, and the vector is still owed back

    mov al, [mou_p2cmd0]
    and al, 0xDF                ; the aux clock on...
    or  al, 0x02 | MOU_P2KOFF   ; ...and IRQ12 armed AT THE CONTROLLER, still
    call mou_ov_p2wcmd          ; masked at the 8259 and now pointing at us -
    jc .fail                    ; and bit 4 still SET, because the 0xF4 below
                                ; is one more reply to collect and the 0xAE at
                                ; the bottom is what hands the keyboard back
    mov al, 0xF4                ; start data reporting
    call mou_p2dev
    jc .fail
    mov byte [mou_p2st], 9      ; live

    call mou_p2flush            ; before 0xAE, so a keystroke arriving as the
    mov al, 0xAE                ; interface comes back is not flushed away
    call mou_ov_p2cw
    in  al, 0xA1                ; IRQ12 at the SLAVE...
    and al, 0xEF                ; ...clearing MOU_P2SL
    out 0xA1, al
    in  al, 0x21                ; ...and IRQ2 at the master, the CASCADE -
    and al, 0xFB                ; clearing MOU_P2CASC. Without it the slave's
    out 0x21, al                ; line reaches nothing, and the symptom is a
                                ; mouse that passed every step above and is
                                ; then silent for the session
    mov byte [mou_p2], 1
    jmp short .quit

                                ; NO AUXILIARY PORT - 0xA8 did nothing, or the
                                ; read never came - ends HERE TOO: its own arm
                                ; (.noaux) was this body byte for byte, the
                                ; port off and the command byte back, which on
                                ; that road (only 0xAD and 0xA8 sent) is the
                                ; byte the BIOS had either way. 16 bytes of
                                ; `.ovl` with its trampoline, spent on SPEC.md
                                ; 9.7.2's int 15h question
.fail:                          ; put the controller back the way it was found
%ifdef MOU_DIAG
    in  al, MOU_P2CMD           ; ...but FIRST, what 64h said at the moment it
    mov [mou_p2sta], al         ; gave up. IBF, OBF and AUXB in one byte, which
%endif                          ; is the fact no amount of reading this source
                                ; can supply (SPEC.md 9.9.6)
    mov al, 0xA7                ; the auxiliary port off again...
    call mou_ov_p2cw
    call mou_p2drain            ; ...THE LATE ANSWER TAKEN, before anything
                                ; hands the keyboard back (SPEC.md 9.9.1.1):
                                ; a reply that lands after its step's wait is
                                ; an aux byte nobody reads with IRQ12 masked,
                                ; and the keyboard waits behind it for ever
    mov al, [mou_p2cmdr]        ; ...and its command byte EXACTLY as the BIOS
    call mou_ov_p2wcmd          ; had it, bit 4 aside - which is what this
                                ; line SAID it did and did not (SPEC.md 9.9.7).
                                ; It wrote the bank with bit 5 forced set, and
                                ; on an AT controller that bit is PC MODE.
                                ; IRQ12 is deliberately LEFT masked:
                                ; nothing else in this kernel uses that line,
                                ; the port above is now unclocked so nothing
                                ; can drive it, and a probe that failed has no
                                ; business handing the line back to a handler
                                ; whose device it just power-cycled. It
                                ; self-heals - int 19h re-enters mouse_init,
                                ; which unmasks on the path that succeeds
.quit:
    mov al, 0xAE                ; the keyboard interface, ON EVERY PATH - a
    call mou_ov_p2cw            ; boot that leaves it disabled is a machine
    in  al, 0x21                ; ...and IRQ1 back as it was found, which is
    and al, 0xFF & ~MOU_P2KIRQ  ; the bit alone: the success path has just
    mov ah, [mou_p2m1]          ; cleared the cascade in this same byte and
    and ah, MOU_P2KIRQ          ; must not have it put back
    or  al, ah
    out 0x21, al
    pop es                      ; with no keyboard, which is worse than every
    pop si                      ; failure this routine is guarding against
    pop bx
    pop ax
.none:
    ret

; -----------------------------------------------------------------------------
; mou_p2knock - put a wheel mouse in WHEEL mode (SPEC.md 9.9.8)
;
; Sample rate 200, 100, 80, then the ID again: an IntelliMouse answers 3 and
; sends FOUR bytes a packet from here on, and anything else is still the
; three-byte mouse mou_p2_init just reset, so every failure leaves [mou_p2wz]
; 0. Inside mou_p2_init's 0xAD window, so 60h is the device's. Overlay bytes:
; none of it is resident.
; in: nothing; out: AL spent, SI spent (mou_p2_init banks it), the rest kept
;
; WHERE THE TABLE IS READ FROM follows where this body is: `.ovl` at FAT_SEG
; on a kern_small knob build, inside DS's 64K, so DS = KERNEL_SEG reaches it
; at a shifted offset; kern_mega's `.ovl` (past DS's 64K) and the HB_EARLY
; kernels' `.boot3` (kern_big, kern_emu - SPEC.md 87.5, where mouse_init runs
; after the probe's mount) are reached through CS. The DS spelling on a
; `.boot3` body read KERNEL_SEG's bytes as the knock: the wheel stayed off on
; every IntelliMouse (tests/p2hiber.py's precondition, mou_p2wz 0).
; -----------------------------------------------------------------------------
%ifdef KERN_MEGA
 %define MOU_P2KNK_CS 1
%elifdef MOU_IN_BLOB
 %define MOU_P2KNK_CS 1
%endif
mou_p2knock:
    mov si, MOU_P2KNK_DS        ; THE TABLE THROUGH DS, which is KERNEL_SEG:
.knock:                         ; this body runs at CS = FAT_SEG, and lodsb
%ifdef MOU_P2KNK_CS
    cs lodsb                    ; (kern_mega: its overlay is past DS's 64K;
%else                           ; HB_EARLY kernels: this body is `.boot3`'s,
    lodsb                       ; not FAT_SEG's - so the table is read through
%endif                          ; CS instead) with the overlay's own offset
                                ; read the
    call mou_p2dev              ; kernel's bytes there instead - garbage
    jc .out                     ; commands, the knock failing safe to three
    cmp si, MOU_P2KNK_DS + mou_p2knk_n  ; bytes, found by tests/wheelps2.py.
    jb .knock                   ; (`cs lodsb` was the byte .ovl did not have)
    call mou_p2rd               ; the ID, after 0xF2's ACK - and NO jc: a read
    cmp al, 3                   ; that timed out leaves 64h's status in AL,
    jne .out                    ; whose bit 0 is clear, so it is never 3.
    mov [mou_p2wz], al          ; [mou_p2id] keeps the RESET's answer, which is
.out:                           ; what SPEC.md 9.4.4 publishes it as
    ret

mou_p2knk   db 0xF3, 200, 0xF3, 100, 0xF3, 80, 0xF2
mou_p2knk_n equ $ - mou_p2knk
%ifdef MOU_P2KNK_CS
MOU_P2KNK_DS equ mou_p2knk      ; (read through CS: see .knock)
%else
MOU_P2KNK_DS equ mou_p2knk + (FAT_SEG - KERNEL_SEG) * 16 ; the same bytes, as
%endif
                                ; KERNEL_SEG names them: the overlay lands on
                                ; FAT_SEG (SPEC.md 2.5.3), inside DS's 64K
                                ; (asserted beside the `.ovl` guard in
                                ; kernel.asm, where OVL_SIZE is known)

section .text                   ; ...and back: mou_p2_off is mou_lockon's and
                                ; mouse_unhook's, both of which run all session
; -----------------------------------------------------------------------------
; mou_p2_off - retire the PS/2 mouse: a serial port won the contest
;
; The mirror of mou_lockon's IER = 0 (SPEC.md 9.9.4). The vector is deliberately
; LEFT installed, for the reason a retired UART keeps its base: mouse_unhook
; still owes int 74h its own back, and a vector pointing into KERNEL_SEG after
; the handoff is a vector nobody owns.
;
; NOTHING HERE READS 60h. This is the one PS/2 routine that runs on the UI task
; rather than inside mouse_init's 0xAD window, so the keyboard interface is
; live and a read there would take a keystroke away from int 09h. Switching the
; auxiliary port off at the controller is enough: an unclocked device cannot
; report, so there is nothing to acknowledge and nothing to drain.
;
; ins:  none
; outs: none (all registers preserved)
; -----------------------------------------------------------------------------
mou_p2_off:
%ifndef KERN_MEGA
    cmp byte [mou_p2bio], 1     ; the 8086 PS/2's mouse (SPEC.md 9.9.10): its
    je .bios                    ; ROM's own disable, and NOTHING at 64h
%endif
    cmp byte [mou_p2], 0
    je .out
    push ax
    mov byte [mou_p2], 0
    in  al, 0xA1                ; IRQ12 masked at the slave...
    or  al, MOU_P2SL
    out 0xA1, al
    mov al, 0xA7                ; ...the auxiliary port switched off, so the
    call mou_p2cw               ; device is not even clocked...
    mov al, [mou_p2cmd0]        ; ...and the command byte back as the BIOS had
    call mou_p2wcmd             ; it, IRQ12 bit and all - but with bit 5 SET
                                ; (the aux clock off) and bit 4 clear, which
                                ; is what mou_p2cmd0 holds
    pop ax
.out:
    ret
%ifndef KERN_MEGA
.bios:                          ; C200 BH=0: the device stops reporting, so the
    push ax                     ; ROM never calls mou_p2_cb again - which is
    push bx                     ; what a DOS program or the next boot must be
    mov byte [mou_p2bio], 2     ; able to rely on: the handler is KERNEL_SEG's
    mov ax, 0xC200
    mov bh, 0
    int 0x15
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; mou_p2_cb - the 8086 PS/2's packet, from its ROM (SPEC.md 9.9.10)
;
; FAR-called by the ROM's int 09h with four words pushed in this order: the
; status (byte 0 of the packet), X, Y and 0. The handler returns with a plain
; retf and the caller pops them. The packet is complete, so it goes straight to
; mou_p2_byte's last phase - the one decoder, the one mou_apply - with bytes 0
; and 1 staged as if they had arrived.
; -----------------------------------------------------------------------------
mou_p2_cb:
    push bp
    mov bp, sp                  ; [bp+6] 0, [bp+8] Y, [bp+10] X, [bp+12] status
    pushf                       ; - all on SS, which is the ROM's caller's
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push ds
    push es
    cli                         ; mou_apply's ISR contract: IF = 0 throughout,
    KDS                         ; and a ROM may have called this with it set
    cld
    mov al, [bp+12]
    mov [mou_p2b0], al
%ifdef MOU_DIAG
    mov [mou_p2lb0], al         ; MOUDIAG's b0 column, as the byte path sets it
%endif
    mov al, [bp+10]
    mov [mou_p2b1], al
    mov byte [mou_p2ph], 2
    mov al, [bp+8]              ; AL = Y, the last byte
    MOUPRIV_ENTER               ; the same private stack as both mouse ISRs,
    call mou_p2_byte            ; and for their reason: this runs on whatever
    MOUPRIV_LEAVE               ; stack IRQ1 interrupted, below the ROM's frame
    pop es
    pop ds
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    popf
    pop bp
    retf
%endif


%if %isdef(KERN_MEGA) || %isdef(KERN_SMALL)
    nop                         ; PARITY, never executed: follows mou_p2_off's
                                ; return, before the IRQ12/keyboard ISR run.
%endif                          ; (kern_big and kern_emu: osapi_mouse_rel's
                                ; CS form is the odd byte instead - pass 21)

; -----------------------------------------------------------------------------
; mou_p2_isr - IRQ12, int 74h (SPEC.md 9.9.3)
;
; The 8042 has ONE output buffer for two devices, so the first question here is
; whose byte this is: status bit 5 set means the auxiliary device's. A KEYBOARD
; BYTE IS LEFT WHERE IT IS - int 09h owns it, and reading 60h here would make
; it vanish, which is a keystroke lost with nothing to show for it.
;
; IRQ12 is on the SLAVE 8259, so the EOI at the bottom is two of them: the
; slave for the line itself and the master for the cascade.
; Runs with IF = 0 throughout; never sti (SPEC.md 7).
; -----------------------------------------------------------------------------
mou_p2_isr:
    MOUPRIV_ENTER               ; ...and the PS/2 ISR too (SPEC.md 9.9). It was
                                ; MISSED by the first version of MOUPRIV and a
                                ; Packard Bell 286 said so on the glass: "mouse
                                ; ISR, own stack" read 0 there while the mouse
                                ; phase still added 16 bytes to a task slice,
                                ; because a PS/2 mouse arrives on IRQ12 through
                                ; this ISR and never through mou_isr at all.
                                ; Same argument, same safety: IF=0 from the gate
                                ; to the iret, so it cannot nest on itself - and
                                ; it cannot nest with mou_isr either, so the two
                                ; share one private stack
    push bx                     ; mou_isr_body's ORDER, bx before ax: the two
    push ax                     ; leave through one epilogue, mou_eoi
    push cx
    push dx
    push si
    push di
    push bp
    push ds
    push es
    KDS
    cld
%ifdef MOU_DIAG
    inc word [mou_p2irq]        ; COUNTED BEFORE THE TESTS BELOW: "the line
%endif                          ; fires and the buffer is empty" and "the line
                                ; never fires" are different faults and look
                                ; identical from anywhere else (SPEC.md 9.9.6)
    in  al, MOU_P2CMD
    and al, 0x21                ; anything in the buffer at all, and is it
    cmp al, 0x21                ; the AUXILIARY device's? Both bits in one
    jne .eoi                    ; compare (kernel size pass 14: -2, and 4
                                ; clocks faster when a byte is there)
    in  al, MOU_P2DAT           ; ...and THIS read is what drops the request
    call mou_p2_byte
.eoi:
    mov al, 0x20                ; the SLAVE first and then the master: the BIOS
    out 0xA0, al                ; handles IRQ12 for nobody, and a cascaded line
    jmp mou_eoi                 ; owes both controllers an EOI - mou_eoi is the
                                ; master's and the serial ISR's own epilogue,
                                ; so the frame above is pushed in its order
%ifndef NO_MOUPRIV
 %ifndef KERN_MEGA              ; (kern_mega's entry is the size it was)
    nop                         ; PARITY PAD, never executed (KERN-MEGA-PLAN
 %endif                         ; 14.39): MOUPRIV_ENTER grew a byte above
%endif

; -----------------------------------------------------------------------------
; mou_p2_byte - one byte from the auxiliary device
;
;   byte 0    YV XV YS XS  1 MB RB LB
;   byte 1    X movement, 8 bits, sign in byte 0's XS
;   byte 2    Y movement, likewise - AND POSITIVE IS UP
;
; in:  AL = the byte; ISR context, IF = 0
; -----------------------------------------------------------------------------
mou_p2_byte:
    cmp byte [mou_seen], 0
    je .take                    ; nothing has won yet
    cmp byte [mou_port], MOU_P2ROW
    jne .out                    ; a serial port won: this device is on its way
                                ; to being retired and its bytes are nobody's.
                                ; The same instruction mou_byte uses, asked of
                                ; the other socket
.take:
    mov ah, [mou_p2ph]          ; the phase COUNTED DOWN in AH, mou_byte's own
    dec ah                      ; idiom: 0 goes negative, 1 is zero, and 2 and
    jz .b1                      ; 3 - the wheel's Z byte, SPEC.md 9.9.8 - are
    jns .b23                    ; told apart below
    test al, 0x08               ; byte 0's bit 3 is ALWAYS set, and it is the
    jz .out                     ; only sync this protocol offers
    mov [mou_p2b0], al
%ifdef MOU_DIAG
    mov [mou_p2lb0], al
%endif
    mov byte [mou_p2ph], 1
    ret
.b1:
    mov [mou_p2b1], al
    mov byte [mou_p2ph], 2
    ret

.b23:
    dec ah
    jz .b2
    mov byte [mou_p2ph], 0      ; PHASE 3, and the next byte is a header
    jmp mou_whl_add             ; again. The Z byte is a whole signed byte,
                                ; positive TOWARD THE USER

.b2:
    mov ah, [mou_p2wz]          ; 0 for a three-byte mouse, 3 for one the knock
    mov [mou_p2ph], ah          ; put in wheel mode (SPEC.md 9.9.8): a Z byte
                                ; is owed. STORED FIRST, so the overflow drop
                                ; below still consumes the packet's fourth byte
    mov bl, al                  ; BL = the Y magnitude
    mov dh, [mou_p2b0]          ; DH = byte 0, and it stays there to the end
    test dh, 0xC0               ; either overflow bit: the deltas are a LIE, so
    jnz .out                    ; the packet is dropped WHOLE rather than
                                ; clamped. A dropped packet costs one report of
                                ; motion; a believed overflow flag costs a
                                ; pointer that jumps the width of the screen

    mov ax, (MOU_P2ROW << 8) | MOU_P2LINE   ; the FIRST packet settles it and
    call mou_settle             ; is acted on - there is no run threshold on
                                ; this side, [mou_need] existing because a
                                ; Hayes result code is a well-formed Microsoft
                                ; packet and the aux port carries ONE device
                                ; that answered a reset before its interrupt
                                ; was ever armed (SPEC.md 9.9.4). MOU_P2LINE is
                                ; not a master-8259 bit, so mou_lockon masks
                                ; both serial lines and neither of this
                                ; mouse's own. AX is dead here and reloaded at
                                ; .go; DH (byte 0) and BL (the Y magnitude)
                                ; are live and mou_settle preserves both
.go:
%ifdef MOU_DIAG
    inc word [mou_p2pkt]        ; a WHOLE packet, past sync and past overflow
%endif
    ; THE SIGN BITS ARE SHIFTED TO BIT 7 AND `cbw` MAKES AH OF THEM (kernel
    ; size pass 18, -4): an 8086 has no movsx, and cbw on the MAGNITUDE would
    ; take its own top bit for the sign - so it is run on a copy of byte 0
    ; first and the magnitude loaded over AL after. No branch on either axis
    ; where each had a `test / jz / dec ah`: per packet 9 bytes and ~10 clocks
    ; for dy against 11 and 15-25, and 10 bytes and ~38 for dx against 12 and
    ; 23-33 plus a queue flush - no slower on an 8088 by max(clocks, 4 x
    ; bytes). Every register out checked against the old form under unicorn,
    ; 12,288 (byte 0, Y, X) cases
    mov al, dh                  ; --- dy, AND POSITIVE IS UP ON THIS WIRE -----
    shl al, 1                   ; FIRST, so that dx lands in AX and needs no
    shl al, 1                   ; bank (kernel size pass 10). Byte 0's bit 5
    cbw                         ; (Y's sign) to bit 7: AH = the sign
    mov al, bl                  ; AX = dy, 9 bits two's complement
    neg ax                      ; ...so the screen's dy is its negation, and
    xchg ax, bx                 ; this one line is the whole difference.
                                ; Getting it wrong looks exactly like a working
                                ; mouse. AX takes BL's old value and is
                                ; overwritten at once
    mov al, dh                  ; --- dx: 8 bits, sign in byte 0's bit 4 ------
    mov cl, 3                   ; (CL is the buttons' below, and free here)
    shl al, cl                  ; bit 4 to bit 7...
    cbw                         ; ...AH = X's sign
    mov al, [mou_p2b1]          ; AX = dx

    mov cl, dh
    and cl, 0x03                ; bit 0 = left, bit 1 = right: already
                                ; mouse_btn's own order, so the shared back end
                                ; needs no translation. The middle button (bit
                                ; 2) is read and dropped - SPEC.md 10's event
                                ; set has no record for it
    jmp mou_apply
.out:
    ret
%endif                          ; KERN_BIG - the PS/2 mouse (SPEC.md 9.9)


; =============================================================================
; The keyboard mouse (SPEC.md 9.6)
;
; With no mouse on the machine there is no pointer, and with no pointer there
; is nothing to click: the menu bar, the dock, the drive icons and every
; window control are unreachable, so the desktop is a picture of an operating
; system rather than one. The arrow keys become the mouse.
;
; It is gated on [mou_ptr] (SPEC.md 9.6.6), and since BOOT3-PLAN wave 5 it is
; TWO HALVES (SPEC.md 9.6.7): what every machine runs stays here, and the
; pointer half is a module image adopted at the boot's end only when nothing
; has spoken - so a machine with a mouse carries none of it, and its cost
; there is one far call per keystroke to an empty slot.
;
; WHAT IT TAKES FROM APPLICATIONS, which is the part worth deciding rather
; than discovering. An 83/84-key keyboard has no separate cursor pad: the
; arrows ARE the numeric keypad, and which one you get is NumLock. So
;
;   NumLock off   int 16h returns AL = 0 and a scancode. These are the keys
;                 this takes, and an application does not see them.
;   NumLock on    int 16h returns ASCII digits. Untouched, always.
;
; An application that wants arrow keys on a mouseless machine cannot have
; them while this is on, and that is the right default - without a pointer it
; could not have been launched. ScrollLock is one escape hatch: while it is on
; nothing here intercepts anything, so Arkanoid can be played and Note Pad's
; caret moved on a machine with no mouse. It is READ, not watched for - see
; KB_FLAG (below) - and it is the ONLY one, which SPEC.md 9.6.2 records the reason
; for: the way back to typing can never be a key you would want to type, and a
; '.' latch lasted a day for exactly that reason. ScrollLock costs no
; keystroke at all, and on a keyboard with the lamp it shows its own state.
; kbm_ui watches its EDGE and raises the window under the pointer on the way
; in, because keys go to wm_top.
;
; ---------------------------------------------------------------------------
; WHAT THIS COSTS
;
; It was ~456 bytes resident on kern_big (kernel size pass 18) and 520 when it
; landed, two 512-byte steps of KERN_BUDGET bought on the grounds that this is
; the difference between a usable machine and an unusable one at exactly the
; moment the mouse fails - and for years the note here said it was the first
; candidate to remove if footprint ever came first. The owner's answer
; (2026-11-08, docs/reports/big-review-2026-11-08/owner-decisions.md) was to
; keep it and stop paying for it where it is not used: the pointer half - the
; table and 388 bytes of code - is `.boot3m` below, out of the static
; footprint on EVERY kernel, and a heap granule for the session on the one
; machine that needs it (SPEC.md 9.6.7, 2.8.8 for the figures). What stays is
; the KB_FLAG read, mou_clamp, kbm_isr/kbm_i15, the modal polls, mou_evfill and the
; state.
; =============================================================================
KBM_MIN     equ 3               ; px a press moves when the keys are tapped...
KBM_ACC     equ 3               ; ...how much a repeat adds while one is held
KBM_MAX     equ 24              ; ...and the ceiling. A 640px screen is 320
                                ; presses at KBM_MIN, which is not a feature;
                                ; typematic repeat plus this makes it ~40
KBM_GAP     equ 3               ; ticks: presses closer than this are a HOLD.
                                ; Typematic repeat is ~100ms (1-2 ticks) and a
                                ; deliberate tap is 200ms+ (4+), so this is
                                ; where the two separate on an 18.2Hz clock

; THE POINTER HALF - kbm_tab, kbm_key, kbm_btn, kbm_rclick, kbm_move,
; kbm_p5spend, kbm_ui and kbm_post - is NOT HERE. It is the image `.boot3m`
; below kbm_post's old place (SPEC.md 9.6.7, 2.8.8): adopted into a heap claim
; at the boot's end when no pointer has spoken, dropped when one first does, and
; never resident on a machine with a mouse. What stays in `.text` is what every
; machine runs: the KB_FLAG read (kbm_isr's keypad-5 test), mou_clamp, kbm_isr and
; kbm_i15, the modal polls and the state.

; KB_FLAG - the BIOS's shift state (0040:0017)
;
; ScrollLock (bit 4) is read as a LEVEL out of the BIOS data area and not
; watched for as a keystroke, because it is not one: ScrollLock is a shift
; STATE, int 09h swallows it to toggle KB_FLAG, and int 16h never reports a
; key for it. The first version tested for scancode 46h and could not have
; worked - the byte never arrives. The upside of being wrong there is that a
; level needs no state of its own, and on a keyboard with the lamp the machine
; says which mode it is in. NumLock (bit 5) is kbm_isr's half of the same
; byte.
;
; ONE READER PER HALF: the pointer half's two readers (kbm_key's ScrollLock
; test, kbm_ui's level) share `.boot3m`'s kbmi_shf; the resident half has ONE
; reader, KBM_SCAN's keypad-5 test, so the read is written in there rather
; than called (vsp1 r2-big: -4, and a call/ret off IRQ1) - but on kern_mega,
; where the selector load makes it 3 bytes longer and kbm_isr's own branches
; past it then relax, it stays the routine below.
%ifdef KERN_MEGA
kbm_shf:                        ; out: AL = KB_FLAG; AH kept; flags clobbered
    push ds
    MEGA_SEG0 ds                ; segment 0 is the NULL selector
    mov al, [0x417]
    pop ds
    ret
%endif

; -----------------------------------------------------------------------------
; mou_clamp - the nearest legal pointer position (SPEC.md 39.15.4)
;
; in:       AX = x, BX = y, virtual, possibly outside every display
; out:      AX/BX legal
; clobbers: AX, BX, flags. CX and DX SURVIVE - mou_apply still has the
;           buttons in CL and kbm_move its step in DL.
;
; ONE DISPLAY IS THE OLD PER-AXIS CLAMP, unchanged: [vid_wm1]/[vid_hm1] are
; display 0's extent there, and this is the same six compares the two callers
; used to carry inline.
;
; TWO IS NOT A RECTANGLE. The virtual desktop is a union (SPEC.md 39.2.1), so
; clamping each axis independently would walk the pointer into the DEAD ZONE
; and lose it. The rule instead:
;
;     inside SOME display -> take it
;     otherwise           -> clamp into the display the arrow is on
;
; which produces every behaviour the seam needs without naming any of them.
; Off display 0's right edge at a y both cover is inside display 1, so the
; pointer CROSSES. Off display 1's outer edge is inside nothing, so it stops
; there. Down off display 0 beside display 1's left edge is inside nothing
; either, so it stops at display 0's last row rather than vanishing into the
; gap. And back left from display 1 at a y display 0 covers crosses home.
; -----------------------------------------------------------------------------
mou_clamp:
%ifdef KERN_BIG
    cmp byte [vid_ndisp], 1
    ja .multi
%endif
    or ax, ax                   ; x into 0..[vid_wm1]
    jns .xlo
    xor ax, ax
.xlo:
    cmp ax, [vid_wm1]
    jle .xok
    mov ax, [vid_wm1]
.xok:
    or bx, bx                   ; ...and y into 0..[vid_hm1]
    jns .ylo
    xor bx, bx
.ylo:
    cmp bx, [vid_hm1]
    jle .yok
    mov bx, [vid_hm1]
.yok:
    ret
%ifdef KERN_BIG
.multi:
    push cx
    push ax                     ; vid_disp_find answers in AL
    call vid_disp_find
    pop ax
    jnc .mout                   ; inside a display already: nothing to correct
    push bx
    push ax
    mov ax, [mouse_x]           ; the display under the PRE-STEP position,
    mov bx, [mouse_y]           ; which the clamp invariant keeps inside SOME
    call vid_disp_find          ; display - NOT [cur_disp]: that is where the
    mov cl, al                  ; arrow was last DRAWN, and it freezes while
    pop ax                      ; the gfx lock is held, so a seam crossed
    pop bx                      ; during a repaint and then clamped into it
    call vid_pt_clamp           ; dragged the pointer a whole monitor back
.mout:
    pop cx
    ret
%endif

; -----------------------------------------------------------------------------
; kbm_isr - int 09h, because the BIOS will not deliver the keypad's 5
;           (SPEC.md 9.6.4)
;
; Keypad 5 is the one keypad key with NO cursor function, and that is not only
; why 9.6.1 has to match it on its scancode alone - it is why, with NumLock
; OFF, THE BIOS HAS NOTHING TO TRANSLATE IT TO AND THROWS IT AWAY. Measured on
; a period BIOS, pressing it moves the keyboard buffer's head and tail not at
; all, where Ins gives 5200h and Up 4800h. So int 16h can never report it, and
; kbm_key's `cmp ah, 0x4C` can only ever fire with NumLock ON - which is the
; mode where the ASCII gate makes the arrows digits and there is no keyboard
; mouse to press a button for. The key worked only where the feature did not.
;
; That is also why every test of it passed: 9.6.1 verified this key by turning
; NumLock on, which is the one mode in which it arrives. A harness kinder than
; the machine hides exactly the bug it exists to find.
;
; So the kernel reads the SCANCODE rather than the BIOS's translation of it.
; This is the kernel's only int 09h hook (the PS/2 half reaches the same 8042
; through port 64h, SPEC.md 9.9; and on kern_big, where the ROM says its
; int 09h calls int 15h AH=4Fh, kbm_i15 is hooked there instead and this is
; not hooked at all until kern_mega's switch puts it back, SPEC.md 9.7.2),
; and it does the least a hook can do: it
; PEEKS port 60h and chains. On the 8088's 8255 the
; byte is latched in port A until the BIOS acknowledges it with bit 7 of port
; 61h, so reading it early is not consuming it - the real handler below reads
; the same byte and does all the work, including the ack, the shift states and
; the EOI. What this writes is the master 8259's mask around the ROM's call
; (SPEC.md 9.8.3) and, on the self-chain refusal alone, an EOI; it queues no
; key.
;
; WHETHER THE BIOS DISCARDS IT IS A PROPERTY OF THE BIOS, NOT OF THE MACHINE
; CLASS, which is why this is installed on every tier and not only on the
; 8088. Measured: a period 5150 ROM throws keypad 5 away in cursor mode, and
; SeaBIOS DELIVERS it (AL = 0, AH = 4Ch) on the same setting. So the hook is a
; FALLBACK: on a BIOS that delivers the key, int 16h is looked at first,
; kbm_key claims it and clears [kbm_p5], and this claims nothing. Without that
; guard both would fire and one press would open a menu and shut it again.
;
; Three gates around the peek, in cost order: a mouse that has spoken (so a
; machine with one reads the port only if SPEC.md 9.7's map is armed), then
; NumLock - on, int 16h delivers the key on every BIOS tried and kbm_key has
; it - and ScrollLock, which is 9.6.2's hatch and must hand this key back with
; all the others.
;
; THE PEEK IS ALSO SPEC.md 9.7's, and that is why the first gate moved rather
; than went. A key-state map has to see every byte, including on a machine
; with a mouse - so `[kbd_armed]` is a second reason to read the port, and a
; machine where nothing has ever asked for key state still never reads it.
; That is the whole reason the map arms on being ASKED: the 8042 paragraph
; below is a claim no period AT ROM has been put to, and it stays scoped to
; the machines that need it rather than being spent on every machine.
;
; ON THE 8042 THE READ IS NOT ACKNOWLEDGED EITHER, but the reasoning differs
; and is worth stating because the first version gated this to tier 0 over it.
; An 8088's 8255 latches the byte until the BIOS pulses port 61h, so a peek is
; provably free. A 286+ 8042 clears output-buffer-full on the read while the
; data register keeps the byte, so a BIOS that tests OBF before reading would
; find none. No int 09h handler tried does test it - SeaBIOS reads 60h
; directly, and the IBM ROM is already inside the interrupt when it reads -
; and the keyboard is verified alive through this hook on both. It is the one
; claim here that a period AT ROM has not been put to.
;
; The break code (0CCh) matches nothing, and typematic repeats collapse into
; one press because kbm_btn's own KBM_GAP guard is what spends this.
; -----------------------------------------------------------------------------
KBM_5SCAN   equ 0x4C            ; the keypad's centre key, make code
KBM_PC1_L   equ 0x77            ; PC1MOUSE.DRV's two buttons arrive as keys
KBM_PC1_M   equ 0x78            ; middle button is ignored by the OS
KBM_PC1_R   equ 0x79            ; but none of the three may reach the BIOS
KBM_P1EAT   equ 32              ; ...and WHICH three is the driver's to say:
                                ; the byte at this offset of its image is the
                                ; first (77h on the Olivetti PC1, 7Dh on an
                                ; Amstrad PC1512/PC1640, SPEC.md 9.15.1).
                                ; pc1mouse.asm's P1_EATOFF, asserted there

; KBM_SCAN exit[, mem] - ONE SCANCODE, WHEREVER IT CAME FROM: AL = the byte
; the keyboard sent, AH = [kbd_armed] (or, with `mem`, the byte itself is
; tested and AH is not read), DS = KERNEL_SEG; AX and the flags are the
; caller's to lose, and every path leaves at `exit`. One body, expanded once
; per kernel: inline in kbm_isr on kern_small, which only ever peeks, and in
; kbm_isr.scan, where SPEC.md 9.7.2's int 15h AH=4Fh path joins it - so a
; reader of the peek and a reader of the ROM's hand-off cannot disagree
; about what a byte means.
%macro KBM_SCAN 1-2
%ifidn %2, mem
    cmp byte [kbd_armed], 0     ; (kbm_i15 arrives with AH = 4Fh)
    je %%p5
%else
    or ah, ah
    jz %%p5                     ; nobody is tracking keys: keypad 5 only
%endif
    call kbd_track              ; SPEC.md 9.7 - preserves AL
%%p5:
    call far [KLFP+KL_SCAN]     ; original physical byte already tracked
    jnc .kleat
%ifdef OS88_DRIVERS
    ; PC1 button scans must be tested before the early exits below. Otherwise
    ; an ordinary scan (77h/78h/79h included) jumps straight to the BIOS chain
    ; and the filter after KBM_SCAN is unreachable. kbd_track has already
    ; recorded the make/break state, so OSAPI_KEY_DOWN still sees the button.
    ; The shared kern_big scan body uses the `mem` form for both the XT port
    ; peek and the AT ROM hand-off; PC1 can only attach on the XT, but its path
    ; still reaches this same expansion. The gate is DRVR_ENT, not DRVR_SEG:
    ; drv_load arms SEG at the claim, before the read fills it, and the byte
    ; read below is recycled heap until drv_check sets ENT (drv_release
    ; clears ENT before SEG, so ENT set means SEG is the image)
    cmp word [pc1_row+DRVR_ENT], 0
    je %%not_pc1
%if KBM_PC1_M - KBM_PC1_L != 1 || KBM_PC1_R - KBM_PC1_M != 1
  %error "the PC1 button scans are one range test: KBM_PC1_L, _M, _R must be consecutive"
%endif
    ; ONE unsigned range test for three consecutive codes (kernel size pass
    ; 21: fewer clocks than three compares), whose FIRST is the driver's:
    ; KBM_PC1_L on the Olivetti, 7Dh on an Amstrad, whose joystick sends
    ; 77h-7Ch and must keep them (SPEC.md 9.15.1). Bit 7 is masked off, so
    ; the button's BREAK is eaten with its make: the Amstrad ROS queues both
    ; as FFFFh keys. Measured against the fixed range: +10 bytes of .text on
    ; kern_big and kern_emu, +14 on kern_mega (a jump in kbm_isr grows).
    push ds
    mov ds, [pc1_row+DRVR_SEG]  ; the driver's image, org 0
    mov ah, al
    and ah, 0x7F
    sub ah, [KBM_P1EAT]         ; KBM_PC1_L, or the Amstrad's 7Dh
    pop ds
    cmp ah, KBM_PC1_R - KBM_PC1_L
    jbe .pc1eat                 ; AH is free: this is the `mem` form's
%%not_pc1:                      ; expansion, whose AH nothing below reads
%endif
    cmp byte [mou_ptr], 0
    jne %1                      ; a real mouse has spoken: never intercept
    cmp al, KBM_5SCAN
    jne %1
%ifdef KERN_MEGA
    call kbm_shf                ; (kern_mega: written in, kbm_isr's own
                                ; branches past it relax, +3 - so it stays)
%else
    push ds                     ; the BIOS data area's KB_FLAG (AX is the
    xor ax, ax                  ; caller's: it is banked at the gate and the
    mov ds, ax                  ; chain reloads it). Segment 0, LINEAR offset:
    mov al, [0x417]             ; 0040:0017 is 0000:0417 - NOT 0x17 with
    pop ds                      ; segment 0: that reads the vector table
%endif
    test al, 0x30               ; KB_FLAG: NumLock (20h) - int 16h will deliver
    jnz %1                      ; it and kbm_key claims it - or ScrollLock
                                ; (10h), the hatch
    mov byte [kbm_p5], 1        ; ...otherwise it is a press, spent in task
                                ; context by kbm_p5spend
%endmacro

; KBM_EAT - THE TAIL OF A BYTE THE BIOS NEVER SEES, and .selfchain's: the
; module (or the PC1 filter) consumed the scan. On int 15h (9.7.2) the ROM is
; told in the frame's CF; on int 09h the 8255's byte is acknowledged and IRQ1
; ended here. The EOI and the three-instruction exit ARE .selfchain's, so the
; refused self-chain lands inside this tail rather than carrying a copy
; (kernel size pass 21, -7): every path into it is the jump it always was.
; Expanded ONCE per kernel, where that kernel's fall-through wants it: before
; .chain on the OS88_DRIVERS kernels, after the whole chain on kern_small.
%macro KBM_EAT 0
.kleat:
%ifdef KBD_I15
    cmp byte [kbm_ivec], 0x54   ; AT AH=4Fh: refuse in the saved FLAGS frame
    jne .klxt
    push bp
    mov bp, sp
    and word [ss:bp+10], 0xfffe ; BP, DS, AX, IP, CS, FLAGS
    pop bp
    pop ds
    pop ax
    iret
.klxt:
%endif
    ; On the PC1 XT, port 60h is the 8255 latch and reading it does not
    ; acknowledge the byte. Pulse bit 7 of port 61h as the ROM handler does,
    ; preserving the speaker/timer bits, then send IRQ1's EOI ourselves.
    in  al, 0x61
    mov ah, al
    or  al, 0x80
    out 0x61, al
    mov al, ah
    out 0x61, al
.selfchain:
    mov al, 0x20                ; the EOI is the BIOS's job and there is no
    out 0x20, al                ; BIOS below us: without it IRQ1 stays in
    pop ds                      ; service and takes the mouse's IRQ3/IRQ4 down
    pop ax                      ; with it
    iret
%endmacro

kbm_isr:
    push ax
    push ds
    KDS
%ifdef KBD_DIAG
    call kbg_pre                ; KBDDIAG=1 (SPEC.md 9.8.1): the 8042's status
%endif                          ; and the BIOS buffer, before anything reads
%ifdef KERN_MEGA
    cmp byte [mega_on], 0       ; SPEC.md 9.7.2: in protected mode the read
    jne .pm                     ; below is the only one (.pm, at the foot)
%endif
    call sch_wake_ui            ; A KEYSTROKE WAKES THE UI TASK (SPEC.md
                                ; 8.1.2.2). Here at the head and not after the
                                ; chain below, because the chain is a `jmp far`
                                ; and never comes back - and it is safe here,
                                ; because the BIOS handler runs inside THIS
                                ; interrupt and stores the key before any task
                                ; runs again. int 16h is polled once a pass and
                                ; a blocked ui_task has no other reason to
                                ; take one; without this a keystroke waits for
                                ; the tick
    call kbd_ovflow             ; SPEC.md 9.8, and AHEAD of every gate below:
                                ; a BIOS about to find its buffer full is a
                                ; nested beep and a dead machine, and that is
                                ; true on a machine with a mouse and on one
                                ; whose software never asked for key state
%ifdef KBD_I15
    cmp byte [kbd_armed], 0     ; SPEC.md 9.7's key-state map wants every byte
%else                           ; that arrives; the keypad-5 half wants one
    mov ah, [kbd_armed]         ; byte on a mouseless machine. EITHER is a
    or ah, ah                   ; reason to read the port, and neither being
%endif                          ; one is what keeps an idle machine off it
    jnz .peek
    cmp byte [mou_ptr], 0
    jne .chain
%ifdef KERN_MEGA
    jmp short .peek             ; (real mode: the BIOS's own chain, below)
.pm:
    ; ONLY A KEYBOARD BYTE THAT IS THERE (KERN-MEGA-PLAN 14.62.1). mega_k09,
    ; this kernel's ROM half, reads port 60h unconditionally, and an IRQ1
    ; whose byte a POLL already took reads the data register's STALE byte.
    ; The DOS handoff polls with IRQ1 open at the PIC (mega_d8042get's 20h,
    ; hbm_dosrun's drain), Bochs delivered such an IRQ1 once in ~30 launches,
    ; and the stale byte was the command byte, 43h: F9 in 40:1E, so the DOS
    ; program's first key read `4300`. An AUX byte (status bit 5) is no scan
    ; code either. Asked HERE, before the peek below clears OBF; neither case
    ; is a key, so EOI and leave the buffer as it is. PROTECTED MODE ONLY,
    ; where both of those live: in real mode - an 8088's kern_mega - there may
    ; be no 8042 at all, and an XT's 8255 answers port 64h with its port A,
    ; the scan code itself, so every key whose code had bit 0 clear or bit 5
    ; set was thrown away (kern_mega size pass 3, fix8088). The instructions
    ; are the ones protected mode ran before, in the same order, with the
    ; one [mega_on] compare moved up to choose them: no clock added
    in  al, 0x64
    and al, 0x21                ; OBF, and not the AUX device's
    cmp al, 0x01
    jne .selfchain
    call sch_wake_ui
    call kbd_ovflow
%endif
.peek:
%ifdef KERN_BIG
    ; --- ...and on an 8042, is the byte waiting even the KEYBOARD's? --------
    ; SPEC.md 9.6.6. One data register serves both devices and only status
    ; bit 5 says which, so a bare read here can judge a MOUSE byte as a
    ; scancode - which on the key-state map (9.7) sets a bit for a key nobody
    ; touched. Gated on [mou_p2] and not on [cpu_tier]: an XT has an 8255
    ; and no status register at 0x64 at all, so the machine this OS is for
    ; must not read that port, and a machine with no aux device has nothing
    ; the test could ever catch. AL is dead here - it is about to be loaded
    ; from 0x60 - and AH ([kbd_armed]) is what must survive.
    cmp byte [mou_p2], 0
    je .peek60
    in  al, MOU_P2CMD
    test al, 0x20               ; status bit 5: the AUXILIARY device's byte
    jnz .chain                  ; the mouse's, and LEFT for mou_p2_isr to take
.peek60:
%endif
    in al, 0x60                 ; PEEK - see above: the 8255 holds it until the
                                ; BIOS acks, so this consumes nothing
%ifdef KERN_MEGA
    mov [kbm_kbyte], al         ; (protected mode's ROM half reads it here)
%endif
%ifdef KBD_I15
.scan:                          ; ...and kbm_i15 arrives HERE with the ROM's AL
    KBM_SCAN .chain, mem
%else
    KBM_SCAN .chain
%endif
.chain:
    ; A CHAIN TO OURSELVES IS A DEAD MACHINE, so it is refused rather than
    ; taken (SPEC.md 9.6.5). mouse_unhook puts int 09h back now and that is
    ; what stops kbm_old9 ever naming this routine - but the vector outlives
    ; any path that skips the unhook, and the failure it produces is the worst
    ; in the system: a tight loop inside an interrupt gate, IF clear, IRQ1 in
    ; service and no EOI ever sent. Nothing faults, nothing overruns, the
    ; screen keeps whatever it had and every clock in the machine stops.
    ;
    ; No BIOS handler lives in the kernel's segment, so the segment alone is
    ; the whole test. Refusing costs the keystroke and an EOI the BIOS would
    ; otherwise have sent - a keyboard that has stopped working, on a machine
    ; that is still running, in a state this can no longer reach.
%ifdef KERN_MEGA
    mov ax, cs                  ; (a selector in protected mode: asked live)
    cmp [cs:kbm_old9+2], ax
%else
    cmp word [kbm_old9+2], KERNEL_SEG ; DS = CS = KERNEL_SEG here (KDS at the
                                ; head; kbm_i15's head the same), so the
                                ; segment is a constant: two bytes and ~8
                                ; clocks a key under `mov ax, cs` and a
                                ; CS-overridden compare (kernel size pass 18)
%endif
    je .selfchain
%ifdef KBD_DIAG
%ifdef KBD_I15
    cmp byte [kbm_ivec], 0x54   ; hooked at int 15h (9.7.2): the ROM below is
    jne .dcall                  ; called with ITS AX - AH = 4Fh, AL = the byte
    pop ds                      ; - and 4Fh's CF = 1, not with whatever the
    pop ax                      ; scan left in AX
    push ax
    push ds
    stc
.dcall:
%endif
    pushf                       ; KBDDIAG=1 (SPEC.md 9.8.1): CALL the ROM rather
    call far [cs:kbm_old9]      ; than jump to it, so what it did can be read
    KDS                         ; when it returns. Its iret restores OUR flags,
                                ; IF = 0, and the ROM preserves every register
    call kbg_post
    pop ds
    pop ax
    iret
%else
%ifndef KERN_MEGA
    ; THE ROM'S HANDLER RUNS WITH ONLY THE KEYBOARD OPEN (SPEC.md 9.8.3). It
    ; is CALLED where it was jumped to, with every IRQ but IRQ1 masked at the
    ; PIC and the IMR put back as it was after its iret. GLaBIOS sends its EOI
    ; and `sti`s in its first ten instructions and only then reads KB_FLAG
    ; (the IBM ROM `sti`s at once), so a TICK landing in there ran inside it:
    ; ~3,500 cycles of sch_isr, or a switch that parked it with its task. The
    ; next byte arrives a millisecond after the acknowledge regardless, and a
    ; Ctrl make stretched past that let R's handler nest, read KB_FLAG without
    ; Ctrl and store a plain 'r' - and a parked one also left Ctrl stuck on.
    ; Unstretched, a handler is ~2,500 cycles from IRQ1 to its iret, inside
    ; the millisecond on every keyboard (9.8.2). A masked edge is latched in
    ; the IRR and taken at the restore, so nothing is lost: the tick is late
    ; by one handler. IRQ1 stays open for the ROM's Pause, whose loop waits
    ; for the next key to nest; a nested handler saves and restores in turn.
    ; The ROM's iret restores OUR flags (IF = 0). Not int 15h's chain
    ; (9.7.2), whose CF is its answer and which an iret here would throw away
    ; - and not kern_mega's, whose chain is mega_k09 and whose AT-class ROM
    ; shuts the keyboard interface for its handler's length anyway (9.8.2)
%ifdef KBD_I15
    cmp byte [kbm_ivec], 0x54
    je .jmp9
%endif
    pop ds                      ; the interrupted DS: nothing below reads one
    in al, 0x21                 ; (AX is banked: the scan's, spent)
    push ax                     ; the IMR as it was...
    or al, 0xFD                 ; ...and every line but the keyboard's shut
    out 0x21, al
    pushf
    call far [cs:kbm_old9]
    pop ax
    out 0x21, al                ; the IMR back, and with it any edge latched
    pop ax                      ; meanwhile - after our iret, IF being 0
    iret
.jmp9:
%endif
%if %isdef(KBD_I15) || %isdef(KERN_MEGA)
    pop ds                      ; (the only builds that still jump: kern_small
    pop ax                      ; has no other chain, and carries no copy)
.far:                           ; (kbm_i15's chain for every AH but 4Fh too)
    jmp far [cs:kbm_old9]       ; CS, not DS: DS is the interrupted code's again
%endif
%endif
    ; THE EAT TAIL IS AFTER THE CHAIN ON EVERY KERNEL, so nothing FALLS into
    ; it: KBM_SCAN's keypad-5 arm ends by falling through, and what it falls
    ; into must be .chain - the BIOS gets keypad 5 as it gets every key it
    ; does not own (SPEC.md 9.6.4, 9.15). From #371 to kernel size pass 21
    ; the PC1 filter's .pc1eat sat between KBM_SCAN and .chain on the
    ; OS88_DRIVERS kernels, and the keypad-5 press fell into it: acknowledged
    ; and EOI'd on an XT, refused in int 15h's frame on an AT, and never
    ; stored. kern_small had this layout all along. Every way in is a jump.
%ifdef OS88_DRIVERS
.pc1eat:
%ifdef KBD_DIAG
    ; Mark diagnostic rows that actually reached this filter. KBG_X bit 5
    ; distinguishes a matched byte from one merely observed at port 60h.
    push bx
    mov bx, [kbg_cur]
    or byte [bx+KR_X], 0x20
    pop bx
%endif
%endif
    KBM_EAT
%ifdef KERN_MEGA
    db 0                        ; PARITY PAD, never executed: kbm_isr's
%endif                          ; real-mode fix is +5, and mou_isr and
                                ; cur_move behind it keep an EVEN shift
                                ; (kern_mega size pass 3, fix8088)

%ifdef KBD_I15
; -----------------------------------------------------------------------------
; kbm_i15 - int 15h, for AH=4Fh alone: the AT BIOS's keyboard intercept
;           (SPEC.md 9.7.2)
;
; An AT-class ROM's int 09h reads port 60h, then calls int 15h AH=4Fh with
; AL = the byte it read and CF = 1 ("keep it"). Where the ROM's configuration
; table says it makes that call, mouse_init hooks THIS and leaves int 09h the
; ROM's: kbm_isr is not in the chain at all, THE ROM'S READ IS THE ONLY READ,
; and this is told what it got. Everywhere else - every XT, whose ROM has no
; such service - int 09h is kbm_isr's, the peek, free on an 8255, as before.
; It is what an 8042 that loads its next queued byte on every read needs -
; QEMU's, v86's, plausibly an SMM USB-legacy one - because a peek there TAKES
; a byte: a press and its release queued together lost the press, and E0 4B
; (grey Left) reached the ROM as two 4Bs, the prefix eaten and the key stored
; twice.
;
; IT IS kbm_isr WITH THE PORT READ TAKEN OUT: the same frame and head, then a
; jump to kbm_isr.scan, whose tail chains through kbm_old9 - which, hooked
; here, holds the ROM's int 15h (size pass: no second scan body, no second
; saved vector, no second restore).
;
; Every other AH is the ROM's, chained untouched. The flags reach it as the
; compare left them, which is what every int 15h chain does: the ROM answers
; in the frame's flags or in its own. On 4Fh nothing is changed either - AL
; is not translated and CF is not cleared - so the ROM's own answer is the
; one its int 09h acts on, and the keypad-5 path still sets a byte rather
; than swallowing the key (9.6.4: a BIOS that delivers keypad 5 delivers it,
; and kbm_key's guard is what keeps one press from being two).
; IF = 0 throughout (an int gate) unless the ROM below opens it.
; -----------------------------------------------------------------------------
kbm_i15:
    cmp ah, 0x4F
%ifdef KBD_DIAG
    jne .old
%else
    jne kbm_isr.far             ; kbm_old9, untouched: CS-relative, no frame
%endif
    push ax                     ; kbm_isr's own frame and head, so its tail is
    push ds                     ; this one's: the scan, the self-chain test and
    KDS                         ; `jmp far [cs:kbm_old9]`, which on a machine
%ifdef KBD_DIAG                 ; hooked here holds the ROM's int 15h
    call kbg_pre                ; KBDDIAG=1: the 'I' row is written at the
    call kbg_4f                 ; ROM's 4Fh call, with the byte it handed over
%endif
    call sch_wake_ui            ; kbm_isr's two jobs that read no port, which
    call kbd_ovflow             ; on this machine it is not hooked to do: a
                                ; keystroke wakes the UI task (8.1.2.2), and the
                                ; BIOS buffer is kept off full BEFORE the ROM
                                ; below stores into it (9.8) - 4Fh is called
                                ; between the ROM's read and its store
    jmp kbm_isr.scan            ; a NEAR jump since the PC1 filter (SPEC.md
                                ; 9.15), so kbm_i15 is 18 bytes and needs no
                                ; parity pad: what follows it is hot (t_hotpar)
%ifdef KBD_DIAG
.old:
    jmp far [cs:kbm_old9]       ; CS: DS is the caller's
%endif
%endif

; =============================================================================
; The key-state map (SPEC.md 9.7) - IS THIS KEY DOWN RIGHT NOW?
;
; int 16h answers "what was typed", which is a different question, and for a
; real-time app it is the WRONG one: there is no key-up in it and a typematic
; repeat is byte-identical to a fresh press, so "is left held" cannot be asked
; of it at all. Every consumer therefore ended up inferring a hold from the
; INTERVAL between events, and that inference has two failures nothing inside
; it can fix. It cannot see the typematic DELAY - about 9 ticks in which a
; held key produces no evidence whatever, so the app either stops dead in the
; middle of a hold or must move for the whole delay whether the key came up or
; not. And the keyboard repeats the LAST key pressed, so pressing a second key
; (a fire button) silently ends the first key's evidence while the finger is
; still on it. Both are apps/arkanoid's, both were reported off the field
; machine, and neither is an app bug.
;
; The scancodes carry the answer and always did: a make code and its break
; code differ by bit 7, and the kernel is already inside int 09h for SPEC.md
; 9.6.4's keypad 5. So one bit per key, written by that ISR, read by anyone.
;
; It is 128 bits - one per set-1 make code - and E0/E1 are skipped, because
; those are PREFIXES and name no key of their own: the key's own code follows
; the prefix and its break code follows a second one, so an extended arrow and
; the keypad arrow beside it land on the same bit, which is what a caller
; asking "is left down" means.
;
; ASKING IS WHAT ARMS IT (kbd_down), and the first answer after arming is
; always "up". A machine whose software never asks never reads port 60h at
; all - which keeps kbm_isr's unproven 8042 claim scoped to the machines that
; want the feature - and a key already held when the map arms is simply not
; seen until it is pressed again. Nothing latches wrong: a break code clears a
; bit that is already clear.
;
; What it cannot survive is a LOST break code - an interrupt dropped inside a
; long IF=0 window leaves that key reading down until it is pressed and
; released again. That is why this is advice and not an oracle: a consumer
; bounds what it does with the answer (apps/arkanoid clamps at its rails), and
; the state self-heals on the next press of the same key.
; =============================================================================
KBD_MAPSZ   equ 16              ; 128 bits, one per set-1 make code
KSC_ENTER   equ 0x1C            ; ...and the two make codes SPEC.md 9.7.1 has
KSC_ALT     equ 0x38            ; to name. Spelled as apps/os88api.inc spells
                                ; them, which is what tests/unit/t_mirror.py
                                ; compares - a reader and a writer that
                                ; disagreed about a scancode would be a bug
                                ; with no symptom until one key was pressed,
                                ; which is kbd_bit's own argument one level up


; -----------------------------------------------------------------------------
; kbd_bit - where does this scancode live in the map?
; in:  AL = a scancode, make or break
; out: BX = the byte index, AH = the bit's mask; AL and every other register
;      kept. ONE copy of this arithmetic, because a reader and a writer that
;      disagree about which bit a key is would be a bug with no symptom until
;      one particular key was pressed.
; -----------------------------------------------------------------------------
kbd_bit:
    push cx
    mov bl, al
    and bx, 0x7F                ; make and break index the SAME bit - and BH
    mov cl, bl                  ; is cleared by the same `and` (a sign-extended
    and cl, 7                   ; imm8, as short as the byte form: kernel size
    shr bl, 1                   ; pass 20, its `mov bh, 0` went, -2). 8086: no
    shr bl, 1                   ; shr reg, imm - and three of these is smaller
    shr bl, 1                   ; than loading CL to shift by 3
    mov ah, 1
    shl ah, cl
    pop cx
    ret

; -----------------------------------------------------------------------------
; kbd_track - one scancode from kbm_isr into the map
; in:  AL = the byte port 60h just gave; DS = KERNEL_SEG
; out: nothing; preserves every register and the flags are the caller's to
;      ignore. INSIDE AN INTERRUPT, so it touches no port and ends no
;      interrupt: it is four instructions and a store.
; -----------------------------------------------------------------------------
kbd_track:
    push ax
    push bx
    cmp al, 0xE0                ; a prefix names no key: the code that follows
    je .out                     ; it does, and that code's break follows a
    cmp al, 0xE1                ; second prefix
    je .out
    call kbd_bit
    test al, 0x80               ; bit 7 = break
    jnz .up
    cmp al, KSC_ENTER           ; Enter's MAKE with Alt ALREADY held is the one
    jne .set                    ; combination no XT BIOS delivers at all (SPEC.md
                                ; 9.7.1) - so the kernel reads the scancode,
                                ; exactly as 9.6.4 reads keypad 5's. CHEAPEST
                                ; TEST FIRST: every other keystroke in the
                                ; machine leaves on these two bytes
    test [kbd_dnmap+bx], ah     ; ...unless Enter is ALREADY down, which makes
    jnz .set                    ; this the ROM's own ~10Hz typematic repeat and
                                ; not a press. 9.7's opening is that int 16h
                                ; cannot tell the two apart; the map is exactly
                                ; what carries the difference, and without this
                                ; a held Alt+Enter is a toggle firing ten times
                                ; a second
    test byte [kbd_dnmap + (KSC_ALT >> 3)], 1 << (KSC_ALT & 7)
    jz .set
.latch:                         ; (a name and no byte: tests/kbd4f.py stops here)
    mov [kbd_ae], al            ; AL IS KSC_ENTER HERE, so the latch carries the
                                ; SCANCODE rather than a flag - which is what
                                ; lets ui_task spend it into AX without naming
                                ; the key a second time. Spent in TASK context,
                                ; so IRQ1 queues nothing and this needed no new
                                ; rule about what an ISR may call
.set:
    or [kbd_dnmap+bx], ah
    jmp short .out
.up:
    not ah
    and [kbd_dnmap+bx], ah
.out:
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; kbd_down - is this key down right now? (SPEC.md 9.7, slot 0x016A)
; in:  AL = a make scancode (0x4B left, 0x4D right, 0x39 space, ...)
; out: CF = 1 down, CF = 0 up; every register preserved
;
; No lock, no VRAM, no port: legal from a worker task, from a callback, and
; from anywhere else a package can call at all.
; -----------------------------------------------------------------------------
kbd_down:
    push ax
    push bx
    cmp byte [kbd_armed], 0
    je .arm
.go:
    call kbd_bit
    mov al, ah
    and al, [kbd_dnmap+bx]
    add al, 0xFF                ; CF = 1 exactly when the bit was set, and the
    pop bx                      ; pops leave the flags alone
    pop ax
    ret
.arm:
    ; The map starts from "nothing is down" rather than from whatever .bss
    ; happened to hold: a bit stuck ON here is a key an app believes is held
    ; for the rest of the session, which is the one failure worth spending
    ; nine bytes to make impossible.
    mov bx, KBD_MAPSZ
.z:
    dec bx
    mov [kbd_dnmap+bx], bh      ; a store leaves the flags alone, so the jnz
    jnz .z                      ; below is still testing the dec. BH is 0 (BX
                                ; is 15..0): a byte under the immediate (pass 21)
    mov byte [kbd_armed], 1     ; ...and only NOW may the ISR write here
    jmp short .go

; -----------------------------------------------------------------------------
; osapi_key_map - OSAPI_KEY_MAP (0x0239, SPEC.md 9.7.3), a JUMP cell: the
; caller's far call lands here with its own DS.
; in:  DS:DI = KBD_MAPSZ (16) bytes of the caller's
; out: those bytes = the map, bit (s & 7) of byte (s >> 3) set while make
;      scancode s is held; CF = 0; every register kept
;
; ONE far call for every key a frame asks about, where kbd_down is one EACH -
; ~540 clk apiece on the 8088 (SPEC.md 97's table), so a game polling nine
; keys paid ~5,000 a frame. A COPY and not a pointer: the caller's own DS is
; a selector on kern_mega and a real segment again inside a FSXF_REAL
; bracket, right in both, where a pointer into KERNEL_SEG would be a
; different word in each - and a package's stray write through it would land
; in the ISR's own state.
;
; NO cli: one IRQ1 changes ONE bit of ONE byte, and each byte is read whole,
; so a key landing mid-copy is either in the snapshot or not - never a torn
; map. Arms the map on the first call as kbd_down does, THROUGH kbd_down, and
; CF is 0 on both paths: `cmp [..], 0` never borrows, and the arm's first
; answer is always "up". No `cld`: DF = 0 on entry (SPEC.md 1). 32 bytes, 35
; on kern_mega (KDS), EVEN on every real-mode kernel for t_hotpar
;
; NOT ON kern_small (the owner, 2026-11-15): that kernel is locked under its
; 70.5KB heap rung (SPEC.md 24.5.7's 128KB machine), and this body was 32 of
; the 36 bytes that put it over. Its cell refuses there, beside
; OSAPI_MOUSE_REL's (osapi_mouse_rel below)
; -----------------------------------------------------------------------------
%ifndef KERN_SMALL
osapi_key_map:
    push si
    push di
    push cx
    push es
    push ds
    pop es                      ; ES:DI = the caller's 16 bytes
    KDS
    mov si, kbd_dnmap
    cmp byte [si - 1], 0        ; [kbd_armed], the byte below the map: a
    jne .copy                   ; byte shorter than naming it, which keeps
    call kbd_down               ; the body EVEN (t_hotpar). THE ARM (any
.copy:                          ; AL): the map cleared, CF = 0
    mov cx, KBD_MAPSZ / 2
    rep movsw
    push es
    pop ds                      ; the caller's DS back
    pop es
    pop cx
    pop di
    pop si
    retf
%endif

; =============================================================================
; The overrun guard (SPEC.md 9.8) - A FULL BIOS BUFFER IS A HANG, NOT A BEEP
;
; The BIOS beeps when its 16-entry key buffer fills, and on the period IBM ROM
; that beep is `call F000:E8C0`: two `loop $` delays run with INTERRUPTS
; ENABLED. So every IRQ1 arriving inside one nests another int 09h - and
; another beep - on whichever task stack is current, and a worker gets 384
; bytes (SPEC.md 8). Measured on a 5150: seven nested copies of the same
; 26-byte frame and a halt in sch_stkdie, about a second after the first held
; key. It is a stack overrun with no bug anywhere near the stack.
;
; A margin cannot absorb it - a beep is up to ~60ms, LONGER than the ~50ms gap
; between two held keys, so once one starts every following key lands inside
; it. The buffer must never be full when the BIOS goes to write to it, which
; is the whole of the invariant below.
; =============================================================================
KBD_BUFB    equ 0x1E            ; 0040:001E - the BIOS key buffer, and one past
KBD_BUFE    equ 0x3E            ; its end. LITERAL, not 0040:0080/0082: those
                                ; two BDA words do not exist on the earliest
                                ; 5150 ROM, and winding the tail back to what
                                ; happens to be at 40:80 is a keyboard that has
                                ; stopped working (SPEC.md 9.8)
KBD_OVBEEPS equ 3               ; ...and the beeps one overrun burst is worth

; -----------------------------------------------------------------------------
; kbd_ovflow - keep the BIOS buffer off full, from inside int 09h
; in:  DS = KERNEL_SEG
; out: nothing; preserves every register, clobbers the flags (kbm_isr calls
;      this before it loads any of its own)
;
; Full, by the BIOS's own definition, is tail + 2 == head. When it is, the
; NEWEST entry is un-enqueued - the tail winds back one slot - so the handler
; below finds room, stores the arriving key where the previous newest sat, and
; never reaches its beep. What gets dropped is therefore the NEW input: the
; fifteen keys already queued keep their order and reach the application
; untouched, which is the half of the queue the user is still waiting on.
;
; IT PREDICTS NOTHING. An earlier version read the scancode and made room only
; for codes that would actually enqueue - skipping modifiers, prefixes and
; break codes, so a key RELEASE on a full buffer cost nothing. Every such
; filter is a guess with holes in it (Alt released with a pending Alt-numpad
; value enqueues a character from a BREAK code), and a hole here is not a lost
; keystroke, it is the hang above. So on a full buffer any int 09h at all
; costs the newest queued key. That is a real cost, paid knowingly, in a state
; where keys are being dropped regardless.
;
; It reads no port, which is what lets it sit ahead of SPEC.md 9.6.4's gates:
; 9.7 arms the peek on being ASKED, and a guard every machine needs must not
; quietly widen that. Two words of the BIOS data area are the whole input.
; -----------------------------------------------------------------------------
kbd_ovflow:
    push ax
    push bx
    push es
%ifdef KERN_MEGA
    MEGA_SEG0 es                  ; segment 0 is the NULL selector (AX is
%else                           ; loaded below before it is read)
    xor ax, ax                  ; segment 0, LINEAR offsets: 0040:001A is
    mov es, ax                  ; 0000:041A (size pass 9, a byte shorter). The
%endif
    mov ax, [es:0x41A]          ; head - where the reader is - and the
    mov bx, [es:0x41C]          ; tail - where the BIOS is about to write -
                                ; are still 0040-relative VALUES (1Eh..3Dh)
    cmp ax, bx
    je .drained                 ; empty: the reader has caught up, so the next
                                ; burst is a new one and beeps again
    cmp ax, KBD_BUFB            ; a head this arithmetic cannot reason about is
    jb .out                     ; left alone and the old behaviour stands - it
    cmp ax, KBD_BUFE            ; is a BIOS whose buffer is not where every
    jae .out                    ; BIOS this boots on puts it
    test al, 1
    jnz .out
    inc bx                      ; the slot the BIOS is about to fill...
    inc bx
    cmp bx, KBD_BUFE
    jb .nowrap
    mov bx, KBD_BUFB
.nowrap:
    cmp bx, ax
    jne .out                    ; ...is not the head: there is room, and this
                                ; is the path every ordinary keystroke takes
    sub ax, 4                   ; FULL. head - 4 is the slot BEFORE the newest,
    cmp ax, KBD_BUFB            ; which is where the tail belongs once the
    jae .wind                   ; newest is gone
    add ax, KBD_BUFE - KBD_BUFB
.wind:
    mov [es:0x41C], ax
    cmp byte [kbd_ovn], KBD_OVBEEPS
    jae .out                    ; three beeps is the lot: past that the drop is
                                ; silent, so the machine spends the time
                                ; catching up rather than announcing that it
                                ; has not (SPEC.md 9.8)
    inc byte [kbd_ovn]
    mov byte [kbd_ovb], 1       ; THE ISR ONLY EVER SETS A BYTE: snd_beep takes
    inc byte [ui_post]          ; ...and SAY SO once (SPEC.md 13.13)
                                ; a critical section and may reach a loaded
                                ; driver, and stack inside a nested keyboard
                                ; interrupt is the one thing this routine
                                ; exists to stop spending. kbd_ovspend sounds
                                ; it in task context
.out:
    pop es
    pop bx
    pop ax
    ret
.drained:
    mov byte [kbd_ovn], 0
    jmp short .out

; -----------------------------------------------------------------------------
; kbd_ovspend - sound the overrun beep the ISR asked for, in TASK context
;
; Called from the two places that between them cover every state the machine
; can be in: ui_task's deferred ladder (every pass, mouse or no mouse - kbm_ui
; returns early on a machine that has one, so this cannot ride on its tail the
; way kbm_p5spend does) and kbm_poll0, for the modal loops that ladder never
; reaches. A pending beep that waits a pass is a beep slightly late, and the
; overrun it is announcing is still going on.
; out: nothing (all registers preserved, flags clobbered)
; -----------------------------------------------------------------------------
kbd_ovspend:
    push ax
.banked:                        ; kbm_poll0's tail, its own AX bank already
    xor al, al                  ; on the stack: one pop/push pair the fewer
    xchg al, [kbd_ovb]          ; read-and-clear in one, kbm_p5spend's idiom
    or al, al                   ; and for its reason
    jz .out
    call snd_beep               ; SPEC.md 34.3, and a refusal by a higher
.out:                           ; priority owner is fine: something louder than
    pop ax                      ; a full keyboard buffer is already sounding
    ret


; -----------------------------------------------------------------------------
; kbm_poll - service the keyboard from a loop that has taken over the UI task
;
; menu_track, ui_drag and ui_grow spin on a LEVEL poll of mouse_btn and do not
; return to ui_task until it comes up. So a button latched by kbm_hold could
; never be released: the machine would sit inside a menu no key could close.
; This is what those loops call instead, beside the task_yield they already
; make.
;
; The key is PEEKED first, because int 16h has no way to put one back. What
; happens to a key we do NOT claim is the whole of the difference between the
; two entry points, and getting it wrong wedges the machine:
;
;   kbm_pollm   MODAL - eat it. menu_track, ui_drag and ui_grow read no keys
;               of their own, so nothing else is ever going to take it out of
;               the buffer.
;   kbm_poll    PEEK ONLY - leave it. osapi_mouse's callers are packages whose
;               loops poll int 16h themselves (Paint's pt_wait, Missile
;               Command), and eating their keystrokes would be worse than the
;               bug below.
;
; THE BUG, because a peek-only poll in a modal loop is a machine you cannot
; get out of: int 16h AH=01h reports the HEAD of the BIOS buffer. Leave an
; unclaimed key there and every following key queues behind it, invisible -
; so the very button press that would close the menu can never be seen, and
; neither can the next, or ScrollLock, or Escape. ui_task's own poll cannot
; show this because it always removes the key it peeked. It reached the field
; as a Compaq Portable III stuck in a menu with a live machine underneath it
; (BIOS ticks still advancing at 18.3Hz), because keypad 5 is unclaimed there
; - and it reproduces here in three keystrokes: open a menu, press 'a', try
; to close it.
;
; A key typed into a menu or a drag is discarded, which is what modal means.
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
kbm_pollm:
    push ax
    mov al, 1
    jmp short kbm_poll0
kbm_poll:
    push ax                     ; THE BANK FIRST, so the flag is stored from AL
    xor al, al                  ; - three bytes where an immediate store is five,
kbm_poll0:                      ; and kbm_pollm's own bank is the same push
    mov [kbm_eat], al           ; (kernel size pass 18, -2)
    inc byte [kbm_in]           ; IN the image from here (mou_hotplug's drop
    mov ah, 0x01                ; waits for 0: one instruction, so atomic)
    int 0x16
    jz .p5                      ; nothing waiting
    call far [KBFP + KBM_E_KEY] ; the pointer half's kbm_key (SPEC.md 9.6.7)
    jnc .take                   ; CF = 0: ours, and acted on - take it out. An
                                ; empty slot (a mouse, or the half dropped) is
                                ; mod_gone's CF = 1: not ours
    cmp byte [kbm_eat], 0
    je .p5                      ; not ours, and somebody else will read it
.take:
    mov ah, 0x00
    int 0x16
.p5:
    call far [KBFP + KBM_E_P5]  ; LAST, so int 16h gets first refusal: on a
                                ; BIOS that delivers keypad 5 the call above
                                ; has already claimed it and cleared the flag
                                ; (SPEC.md 9.6.4), and this finds nothing
    dec byte [kbm_in]           ; ...and out of it - and a modal loop is
    jmp kbd_ovspend.banked      ; exactly where the buffer overruns unheard
                                ; otherwise: ui_task's ladder is not running
                                ; (SPEC.md 9.8). A TAIL JUMP (size pass 10)
                                ; past kbd_ovspend's `push ax`, whose `pop ax`
                                ; is this bank's (kernel size pass 21, -1)


; mou_evfill - stamp an event record at DS:SI and queue it
; in:  AX = EVT_*, SI -> an 8-byte record in DS, PRIVATE TO THE CALLER
; out: nothing (evq_push's contract); AX clobbered, SI unmoved
;
; The same nine instructions stood in kbm_post and in mou_isr's .fill. THE TWO
; BUFFERS STAY TWO and that is the point: kbm_ev is filled from the UI task
; and mou_evrec from the serial mouse ISR, and only evq_push itself runs under
; cli - so one shared buffer would let the ISR corrupt a half-filled record.
; It is the RECORD that is shared here, not the storage.
;
; It ends `jmp evq_push` - a tail call, replacing the `call evq_push` each
; site had, so the mouse ISR's peak stack depth does not move (SPEC.md 9.10's
; 128-byte private stack is unchanged). Not hot: mou_isr reaches .fill only on
; a button transition EDGE, and kbm_post's three callers are keyboard-mouse
; key handlers.
mou_evfill:
    mov [si], ax
    mov ax, [mouse_x]
    mov [si+2], ax
    mov ax, [mouse_y]
    mov [si+4], ax
    mov ax, [ticks]             ; birth time: two of these close together are
    mov [si+6], ax              ; a double-click, exactly as a real one is
    jmp evq_push                ; ...which preserves everything

; =============================================================================
; THE POINTER HALF - `.boot3m`, a module image with no file (SPEC.md 9.6.7, 2.8.8,
; docs/plans/completed/BOOT3-PLAN.md wave 5)
;
; What only a machine with NO pointer runs: the direction table, the key test,
; the button, the right button, the step and paint, keypad 5's spend and the
; end-of-pass service. It rides KERNEL.SYS as the section after `.boot3`, is
; COPIED into a heap claim at the boot's end by kbm_adopt (below) when
; [mou_ptr] says nothing has spoken, and is DROPPED by mou_hotplug's `.have`
; the first time a pointer does. A machine with a mouse never claims it, and
; on every machine its 390-odd bytes are out of the resident footprint.
;
; THE OWNER'S SHAPE, preferred over a KBMOUSE.DRV module: no disk read, no
; file on any disk, no system-disk dependency - the bytes come out of the very
; assembly that is running, so mod_need's disk, ROM door and build checks have
; nothing to do and kbm_adopt claims and arms the row itself.
;
; ITS CONTRACT IS A MODULE'S (kernel/mod.inc): vstart 0, CS of its own, DS =
; KERNEL_SEG (every caller's), the STATE stays in DS - kbm_ev because
; mou_evfill takes it as DS:SI, and the step, the stamps and the ScrollLock
; level because a kern_mega code half above 1MB cannot be written - and the
; table is read through CS. THREE ENTRIES, far, through MODFP KBFP's slots.
; NO RELOCATION OF ANY KIND: `.cold` is reached through api_far and `.text`
; through its cells and spw_near, so no word in here names a segment that
; moves, and cfx_slide, the ROM, the HMA image and mod_cfix have nothing to do.
; B9 (tools/os88ovlchk.py) refuses any transfer into it from outside it.
; =============================================================================
KBM_NENT    equ 3               ; the image's entries, in MODFP KBFP's order:
KBM_E_KEY   equ 0               ; kbm_key (ui_task, kbm_poll0)
KBM_E_P5    equ 4               ; kbm_p5spend (kbm_poll0)
KBM_E_UI    equ 8               ; kbm_ui (ui_task's ladder)
section .boot3m
kbmi_hdr:                       ; the module header (MOD_H_*, SPEC.md 2.8.2):
    dw 0x384F                   ; mod_hiboot reads its MOD_H_IMG, and a RAM
    db MOD_VER, MOD_KBM         ; reader finds a module where it looks
    dw MOD_BNUM, MOD_STAMP      ; (BUILD_NUM as an equ: mod.inc)
    dw kbmi_end, KBM_NENT
    dw 0                        ; MOD_H_SCR: no file to come back from
    dw kbm_key, kbm_p5spend, kbm_ui
%if KBM_E_P5 != 4 * 1 || KBM_E_UI != 4 * 2
  %error "KBM_E_* are the header's entry order, four bytes a slot"
%endif

; scancode, dx, dy - the eight directions of the keypad
kbm_tab     db 0x47, -1, -1     ; Home  up-left
            db 0x48,  0, -1     ; Up
            db 0x49,  1, -1     ; PgUp  up-right
            db 0x4B, -1,  0     ; Left
            db 0x4D,  1,  0     ; Right
            db 0x4F, -1,  1     ; End   down-left
            db 0x50,  0,  1     ; Down
            db 0x51,  1,  1     ; PgDn  down-right
KBM_NDIR    equ 8

; -----------------------------------------------------------------------------
; kbm_key - the UI task's keystroke, before anything else sees it
; in:  AL = ascii, AH = scan (as int 16h returned them)
; out: CF = 0 if this key was the mouse and must not be dispatched - and then
;      AX is spent (kbm_move, kbm_btn, kbm_rclick: ui_task dispatches nothing
;      after it and kbm_poll0 banks it); CF = 1, all registers preserved
;
; THE CARRY IS INVERTED against what it was in `.text`, and that is the whole
; of the gate (SPEC.md 9.6.7): FAR-entered through the slot [KBFP], and a slot
; nothing armed - a machine with a mouse, or this image dropped - answers
; mod_gone's CF = 1 with every register kept, which is exactly "not mine". So
; the two callers, ui_task and kbm_poll0, call the slot and read CF = 0 as
; spent, and need no row test and no resident stub.
; -----------------------------------------------------------------------------
kbm_key:
    cmp byte [mou_ptr], 0
    jne kbm_pass                ; a real mouse has spoken: never intercept
    push ax
    call kbmi_shf               ; ...or ScrollLock is on and the user has asked
    test al, 0x10               ; for the keys back (KB_FLAG bit 4 - see
    pop ax                      ; kbmi_shf; `pop` leaves the flags alone)
    jnz kbm_pass
    cmp al, ' '                 ; Space: the button, for a hand already on the
    je kbm_btn                  ; arrows. Tested above the ASCII gate because it
                                ; carries a byte - and it is the one printable
                                ; key this takes, which is what makes the hatch
                                ; below have to be a key that carries none
    cmp ah, 0x4C                ; the keypad's centre 5: the button, and tested
    je kbm_btn                  ; ABOVE the gate as well because it is the one
                                ; keypad key with NO cursor function - so what
                                ; a BIOS puts in AL for it is that BIOS's
                                ; business. SeaBIOS says 0 and the field
                                ; machine says otherwise, and testing AL is
                                ; what made this key dead there while every
                                ; test here passed (SPEC.md 9.6.1)
    or al, al
    jnz kbm_pass                ; ASCII - NumLock is on and these are digits,
                                ; which belong to whatever is running
    cmp ah, 0x52                ; the keypad's 0 (Ins)...
    je kbm_btn
    cmp ah, 0x53                ; Del: the right button (SPEC.md 12.4)
    je kbm_rclick

    push bx
    push cx
    push dx
    push bp                     ; ...and BP, which kbm_move's two far doors
                                ; (api_far, spw_near) take their target in
    mov bx, kbm_tab
    mov cx, KBM_NDIR
.find:
    cmp ah, [cs:bx]             ; the table is the IMAGE'S (+1 a read)
    je kbm_move
    add bx, 3
    loop .find
    pop bp
    pop dx
    pop cx
    pop bx
kbm_pass:
    stc                         ; NOT MINE - the answer an empty slot gives too
    retf

; kbmi_shf - the image's own reader of KB_FLAG (AL, 0040:0017), for kbm_key's
; ScrollLock test and kbm_ui's level: a near call where a resident one would
; be a far door (kbm_isr reads it in KBM_SCAN itself, SPEC.md 9.6.7).
; Clobbers AX (kern_mega: AL); the flags
kbmi_shf:
    push ds
%ifdef KERN_MEGA
    MEGA_SEG0 ds                ; (`.boot3m` is not `.text`: [ss:mega_seg0])
%else
    xor ax, ax
    mov ds, ax
%endif
    mov al, [0x417]
    pop ds
    ret

; --- the button: press = down, press again = up ------------------------------
; ONE key action, and there used to be two - a click (Ins) that pressed and
; released together, and a hold (keypad 5) that latched. They were the wrong
; pair. Nothing tracks a click, so the click key could never open a menu:
; menu_track drew the pull-down and its very next instruction polled a button
; that was already up, which is a menu that flashes and will not stay open -
; reported off a Compaq Portable III, and the same for a window drag and the
; grow box. The hold key opened them and read as broken everywhere else,
; because a button that stays down is not what an icon or a close box wants.
;
; So: a press LATCHES mouse_btn and posts EVT_MDOWN, and kbm_relax releases it
; the moment the ui_task pass that dispatched that down is over. Anything that
; dispatches and returns therefore gets a CLICK - the release lands before
; anything can poll a level. menu_track, ui_drag, ui_grow and a package's own
; tracking loop do NOT return until the button comes up, so for those the same
; press holds, and the next press releases it: press-drag-release on a
; keyboard (SPEC.md 9.6.1).
;
; A REPEAT IS NOT A PRESS. Typematic arrives ~1.8 ticks apart and a deliberate
; second press is 4+ - the same split KBM_GAP already makes for the ramp - so
; without this a press held a moment too long opened a menu and closed it
; again on its own repeat, which is the other way the Compaq's symptom is
; produced. The stamp moves on an ignored repeat too, so a key held down stays
; held rather than firing again once the repeats have drifted KBM_GAP apart.
kbm_btn:
    mov byte [kbm_p5], 0        ; WHICHEVER ROUTE GOT HERE, one press (9.6.4):
                                ; whether this BIOS discards keypad 5 or
                                ; delivers it is a property of the BIOS, so on
                                ; one that delivers it BOTH kbm_isr and this
                                ; would claim the same keystroke - the menu
                                ; opening and shutting in one press. int 16h
                                ; is always looked at first, so cancelling the
                                ; pending scancode here is what makes the hook
                                ; a FALLBACK rather than a second opinion.
                                ; NO AX BANK (kernel size pass 18, -2): AX is
                                ; spent on CF = 0, which is kbm_move's contract
                                ; already, and every caller owns it - ui_task
                                ; dispatches nothing after a CF = 0 (spent)
                                ; key, kbm_poll0 banks it itself, and
                                ; kbm_p5spend's two callers have it dead
    mov ax, [ticks]
    sub ax, [kbm_btick]         ; wrap-safe, like every other tick compare here
    cmp ax, KBM_GAP
    jb .held
    xor byte [mouse_btn], 0x01  ; ONE read-modify-write: mou_apply stores
    mov al, [mouse_btn]         ; this byte from an ISR and the USB worker
    and ax, 0x01                ; 1 = now DOWN, which IS EVT_MDOWN: the event
    jnz .post                   ; codes are published ABI (events.inc, every
    mov al, EVT_MUP             ; package's os88api.inc), so 1 cannot move.
.post:                          ; AH is already 0 for the up event
    call kbm_post
.held:
    mov ax, [ticks]
    mov [kbm_btick], ax
    clc                         ; spent (kbm_key's inverted carry). FAR: kbm_key
    retf                        ; and kbm_p5spend both JUMP here (BOOT3-PLAN 16.11,
                                ; deviation 4: a push cs/near call failed the
                                ; return-kind gate), so this retf is theirs

; kbm_rclick - the keypad's Del as the RIGHT button. It lives HERE, beside
; kbm_btn and in short reach of kbm_key's dispatch, for kbm_btn's reason: a
; jcc to a routine more than 127 bytes away assembles as FIVE bytes, and
; kbm_key has four of them (kernel size pass 8). mou_clamp, which used to
; stand here, went below kbm_move to make the room.
kbm_rclick:                     ; latches too - menu_popup ends on a level poll
                                ; of bit 1 exactly as menu_track does on bit 0
                                ; (and spends AX on CF = 0 as kbm_btn does)
    xor byte [mouse_btn], 0x02
    test byte [mouse_btn], 0x02
    jz .out                     ; a release queues nothing (SPEC.md 9)
    mov ax, EVT_RDOWN
    call kbm_post
.out:
    clc
    retf

; --- a direction: step, clamp, and move the arrow ----------------------------
; A DROPPED MENU IS A LIST, and gets asked first (SPEC.md 9.6.3): a press with
; a vertical component there moves one ITEM rather than KBM_MIN pixels, and
; menu_kbnav has already placed the pointer when it answers CF = 0. Asking it
; ABOVE the step ramp is what keeps the two mechanisms apart - a placed press never
; stamps [kbm_last], so the first arrow AFTER the menu closes sees a large tick
; gap and starts fresh at KBM_MIN, which is what it should do anyway.
kbm_move:
    mov al, [cs:bx+2]           ; dy: the axis a menu is a list along
    mov bp, menu_kbnav          ; FAR: it is cold (SPEC.md 12.10) - and through
    call KERNEL_SEG:api_far     ; api_far, which pushes where `.cold` RUNS: this
                                ; image names no segment of `.cold`'s, so the
                                ; slide, the ROM and the HMA have nothing in it
                                ; to re-point (SPEC.md 2.8.8). BP is kbm_key's
                                ; bank
    jnc .paint                  ; placed - the repaint below is all that is left
    ; --- DL = how far this press moves the pointer (it was kbm_accel, with
    ; this one caller, until kernel size pass 17 wrote it here: AX and CX are
    ; dead at this point - kbm_key's frame puts CX back, and AX is about to
    ; be the step's product - so its three banks, its call and its jump to
    ; the ladder went). A fixed step cannot be right: small enough to aim
    ; with is too small to cross the screen with. Presses arriving closer
    ; together than KBM_GAP are a held key (typematic repeat), and the step
    ; grows while that lasts.
    mov ax, [ticks]
    mov dx, ax
    xchg dx, [kbm_last]         ; the tick of THIS press banked, the last one's
    sub ax, dx                  ; in DX: wrap-safe, like every other tick
    mov dl, KBM_MIN             ; compare here
    mov cl, [cs:bx]             ; the direction this press is (the row's scan)
    cmp ax, KBM_GAP
    jae .set                    ; a fresh tap starts slow again...
    cmp cl, [kbm_lastk]
    jne .set                    ; ...and so does a CHANGE OF DIRECTION, which
                                ; is what a person does the instant they
                                ; overshoot. Without it the correction is
                                ; travelling at full speed too, and a menu item
                                ; sits unreachable between two 24px strides -
                                ; which is exactly how this first failed to
                                ; pick one
    mov dl, [kbm_step]
    add dl, KBM_ACC
    cmp dl, KBM_MAX
    jbe .set
    mov dl, KBM_MAX
.set:
    mov dh, cl                  ; the step and the direction in ONE word store:
    mov [kbm_step], dx          ; the pair is adjacent (the %if at kbm_step),
                                ; DH was the old tick's high byte and dead, and
                                ; imul below writes no DX (kernel size pass 18,
                                ; -2)
    mov al, [cs:bx+1]           ; DL is the step, and imul does not disturb
                                ; it, so it serves both axes
    imul dl                     ; dx (-1, 0, +1) x the step -> AX, signed
    add ax, [mouse_x]
    push ax                     ; banked on OUR stack until y is ready, for
                                ; mou_clamp's 2-D reason (SPEC.md 39.15.4).
                                ; NOT in a shared word: when the ISR staged
                                ; its x in one ([mou_nx], gone since size
                                ; pass 9), a serial byte landing between our
                                ; store and read-back paired its x with our y
    mov al, [cs:bx+2]           ; dy, the same way
    imul dl
    add ax, [mouse_y]
    mov bx, ax
    pop ax
    KDOOR mou_clamp
    mov [mouse_x], ax
    mov [mouse_y], bx
    mov byte [cur_shchk], 1     ; THE POINTER MOVED (SPEC.md 7.2.1.1)
    inc byte [ui_post]          ; ...and SAY SO once (SPEC.md 13.13)
    mov bp, sch_wake_ui         ; ...and WAKE the UI task (SPEC.md 8.1.2.2),
    call KERNEL_SEG:spw_near    ; through spw_near's `call bp`: no shim of its own
.paint:
    ; --- put the arrow where mouse_x/mouse_y now say: the ISR's own .move
    ; rules (SPEC.md 7) - draw only with the gfx lock free and the cursor
    ; refcount-visible, otherwise leave it to the next unlock. IF is 0 across
    ; the move because cur_move is not re-entrant against the ISR - and on a
    ; machine with a modem on the other port that ISR is still live. SI/DI/BP/
    ; ES are saved round cur_move, which clobbers all four (SPEC.md 7.1.4.1):
    ; osapi_mouse reaches this through kbm_poll from inside a package's own
    ; tracking loop. It was kbm_paint, written here now (kernel size pass 12,
    ; -8): AX and BX were its own bank, and here BX is kbm_key's and AX was
    ; spent on the step above - kbm_poll and ui_task bank it themselves
    pushf
    cli
    mov al, 1                   ; [cur_dirty]'s answer unless the draw below
    cmp byte [gfx_lock_flag], 0 ; happens: ONE store at the foot where each
    jne .pset                   ; arm carried its own immediate one (kernel
    cmp byte [cur_level], 0     ; size pass 10: 5 bytes)
    jl .pset
    push si
    push di
    push es                     ; (BP is kbm_key's bank already)
    mov ax, [mouse_x]
    mov bx, [mouse_y]
    mov bp, cur_move
    call KERNEL_SEG:spw_near
    pop es
    pop di
    pop si
    mov al, 0
.pset:
    mov [cur_dirty], al
    popf
    pop bp
    pop dx
    pop cx
    pop bx
    clc                         ; spent
    retf

; -----------------------------------------------------------------------------
; kbm_p5spend - turn a keypad-5 press the ISR saw into the button press
;
; The ISR only ever sets a byte: everything else the button does - the event,
; the latch, the repeat guard - is kbm_btn's, and kbm_btn runs in TASK context
; where every other button key already reaches it. So IRQ1 pushes nothing onto
; the event queue and this needed no new rule about what an ISR may call.
;
; Called from the two places the keyboard mouse is serviced from, which
; between them cover every state the machine can be in: kbm_poll0 (the modal
; loops and a package's own tracking loop) and the end of kbm_ui (an ordinary
; ui_task pass). In kbm_ui it must come AFTER .relax, or the press is released
; by the same pass that made it - 9.6.1's flashing menu from a third direction.
; out: nothing; AX and the flags clobbered - both callers have AX dead here
;      (kbm_poll0 pops its own bank next, kbm_ui CLOBBERS EVERYTHING), which
;      is what lets the press be a TAIL JUMP into kbm_btn, whose retf is this
;      one's: no AX bank and no second contract for kbm_btn. FAR, slot 1
;      (KBM_E_P5): an empty slot's mod_gone is the same nothing
; -----------------------------------------------------------------------------
kbm_p5spend:
    xor al, al
    xchg al, [kbm_p5]           ; read-and-clear in one, so a press arriving
    or al, al                   ; between the test and the store cannot be lost
    jnz kbm_btn                 ; (fr_restart's idiom, and for its reason): the
    retf                        ; same one action Ins and Space take

; -----------------------------------------------------------------------------
; kbm_ui - the end of a ui_task pass: the ScrollLock edge, then the click latch
;
; Called once from ui_task's deferred ladder, where no lock is held. Two jobs,
; both of which have to happen HERE rather than where the key was seen:
;
;   the raise   ScrollLock is a LEVEL and there is no keystroke to hang this
;               off (see KB_FLAG above), so the edge is found by remembering it.
;               And wm_front takes the gfx lock, which kbm_poll's callers
;               hold - so even a keystroke could not have done it in place.
;   the release kbm_btn latches the button so that menu_track, ui_drag,
;               ui_grow and a package's tracking loop - none of which return
;               to ui_task until it comes up - can see it held. Whatever
;               consumed the mouse-down has finished by the time this runs, so
;               a press that opened no tracking loop becomes a plain click.
;
; The release is gated on the pass having popped THAT mouse-down, because a
; press arriving while an older event is still queued is dispatched a pass
; later - and releasing the latch in between is the flashing menu again, from
; the other end. An empty pop leaves [ui_ev] stale, which cannot matter: a
; live latch always has its own EVT_MDOWN in the queue or already dispatched.
;
; out: nothing. CLOBBERS EVERYTHING on the raise path - wm_hit and wm_front
;      spend AX/SI/DI/BP/ES - which is the contract every other step of that
;      ladder already has (fdlg_reap, app_launch, loader_run, ui_cmd), and is
;      stated rather than tightened because SPEC.md 7.1.4.1 is what a routine
;      promising more than it keeps costs here.
; -----------------------------------------------------------------------------
kbm_ui:                         ; FAR, slot 2 (KBM_E_UI). ui_task tests
                                ; [mou_ptr] before calling
                                ; (kernel size pass 16: the second compare
                                ; that was here went, -8): a machine with a
                                ; mouse pays that compare and not the call
    call kbmi_shf               ; AL = the ScrollLock level, 0 or 10h: the bit
    and al, 0x10                ; itself, which is all [kbm_slast] is compared
                                ; with (AX is this routine's to spend)
    cmp al, [kbm_slast]
    je .relax                   ; unchanged, which is nearly every pass
    mov [kbm_slast], al         ; banked whichever way it went, so the next
    or al, al                   ; pass sees no edge
    jz .relax                   ; the FALLING edge raises nothing - the pointer
                                ; is simply live again
    call KERNEL_SEG:cw_gfx_lock ; (the cells are the doors, SPEC.md 2.8.8)
    mov cx, [mouse_x]
    mov dx, [mouse_y]
    KDOOR wm_hit                ; BX = the window under the pointer, 0 = none
    or bx, bx
    jz .unlock
    KDOOR wm_front                ; ...which activates it too, so the menu bar
.unlock:                        ; and the keyboard end up on the same window
    call KERNEL_SEG:cw_gfx_unlock
.relax:
    cmp word [ui_ev + EV_TYPE], EVT_MDOWN
    jne .p5                     ; .p5, the spend: nothing to release is the
    test byte [mouse_btn], 0x01 ; commonest pass there is, and it is exactly
    jz .p5                      ; the pass a fresh keypad-5 press arrives in
    and byte [mouse_btn], 0xFE  ; bit 1 is the right button's own latch, and is
    mov ax, EVT_MUP             ; released by its own key (SPEC.md 12.4)
    call kbm_post               ; (AX is not banked: the header's contract is
.p5:                            ; CLOBBERS EVERYTHING, AL was already spent at
                                ; the top, and kbm_p5spend keeps its own AX -
                                ; size pass 9)
    jmp kbm_p5spend             ; LAST, and after .relax: a press spent above
                                ; the release would be taken back by the very
                                ; pass that made it (SPEC.md 9.6.4). A tail
                                ; jump, for kbm_poll0's reason

; kbm_post - AX = event type, at the pointer, stamped now
kbm_post:                       ; (near: the image's own three callers)
    push si
    push bp                     ; kbm_btn's and kbm_rclick's callers keep BP
    mov si, kbm_ev              ; kbm_ev stays in DS (SPEC.md 9.6.7)
    mov bp, mou_evfill
    call KERNEL_SEG:spw_near
    pop bp
    pop si
    ret

kbmi_end:
KBMI_SIZE   equ kbmi_end - $$
%if KBMI_SIZE > 512
  %error "the keyboard mouse's image is past ONE 512-byte granule (MEM_GRAN, SPEC.md 50.2.1): a mouseless machine would hold two for the session - a decision, not a drift (BOOT3-PLAN R17)"
%endif
B3M_SIZE    equ KBMI_SIZE       ; ...and it is all of `.boot3m` (boot3.inc)

; -----------------------------------------------------------------------------
; kbm_adopt - `.boot3`, near, from kmain_o's end: the image into a claim, when
;             no pointer has spoken (SPEC.md 9.6.7, 2.8.8)
; in:  DS = KERNEL_SEG, after every boot-time probe that can prove a pointer
;      (mouse_init, the PS/2 reset, drv_boot_x's USBMOUSE.DRV, kern_emu's
;      vmm_boot_x) and before as_boot launches anything
; out: nothing; clobbers AX, BX, CX, DX, SI, DI, ES and the flags (kmain_o
;      keeps nothing live across it)
;
; mod_need's claim and arm, without what is about a FILE: no system disk, no
; ROM door, no header compare against another build's bytes - the image is
; this assembly's, in RAM since kz_all. A refusal (no heap) leaves the row 0
; and the slots on mod_gone: every key then passes through, which is the safe
; direction. [mou_ptr] and not [mou_idany]: a mouse that answered identify
; but never sent a packet still needs the arrows (SPEC.md 9.6.6).
; -----------------------------------------------------------------------------
B3SECT
kbm_adopt:
    cmp byte [mou_seen], 0
    jne .out                    ; a pointer: nothing claimed, ever
    mov ax, (KBMI_SIZE + 15) / 16 ; paragraphs; the door rounds to the granule
    mov bx, MEM_K_MOD
    call b3_cgo                 ; top down and pinned, like every module image:
    dw mem_claimp_hi_x          ; its base IS its CS
    jc .out
    mov [mod_r_kbm + MODR_SEG], dx
    mov es, dx
    push ds
    mov ax, B3M_SEG             ; `.boot3m` where kz_all left it (boot3.inc)
    mov ds, ax
    xor si, si
    xor di, di
    mov cx, (KBMI_SIZE + 1) / 2
    cld
    rep movsw
    pop ds
    mov bx, KBFP                ; ...and the three slots, armed as mod_check
    mov word [bx + KBM_E_KEY], kbm_key ; arms them (kern_mega: a real-mode
    mov [bx + KBM_E_KEY + 2], dx ; segment, which mega_mods_fix converts and
    mov word [bx + KBM_E_P5], kbm_p5spend ; mod_hiboot moves above 1MB at the
    mov [bx + KBM_E_P5 + 2], dx ; switch)
    mov word [bx + KBM_E_UI], kbm_ui
    mov [bx + KBM_E_UI + 2], dx
.out:
    ret

; kbm_dropf - `.cold`, far: the pointer half's claim back (SPEC.md 9.6.7). From
; mou_hotplug's `.have` alone, on the UI task, after its task_yield; an empty
; row is mod_free_row's no-op. Clobbers AL
section .cold
kbm_dropf:
    mov al, MOD_KBM
    call mod_drop
    retf
section .text


kbm_old9    dd 0                ; the BIOS's int 09h, chained by kbm_isr
                                ; (SPEC.md 9.6.4). .text with a real
                                ; initialiser: -f bin zeroes nothing, and the
                                ; ISR reads this through CS
%ifdef KBD_I15
kbm_ivec    dw 0x24             ; SPEC.md 9.7.2: WHICH vector kbm_old9 is the
                                ; old value of - int 09h's (24h, kbm_isr), or
                                ; int 15h's (54h, kbm_i15) on a ROM whose int
                                ; 09h calls AH=4Fh. mouse_unhook puts back the
                                ; one it names
%endif
%ifdef KERN_MEGA
kbm_kbyte   db 0                ; ...and kern_mega's protected mode: the byte
                                ; kbm_isr read, which mega_k09 takes instead of
                                ; reading port 60h a second time (9.7.2)
%endif
kbm_p5      db 0                ; ...and a keypad-5 press it saw, not yet spent
kbm_step    db KBM_MIN          ; px the current run of repeats is worth
kbm_lastk   db 0                ; ...and which direction it is a run OF
%if kbm_lastk - kbm_step != 1
  %error "the keyboard mouse's step store writes kbm_step and kbm_lastk as one word"
%endif
kbm_last    dw 0                ; tick of the last movement key
kbm_btick   dw 0                ; ...and of the last button key, for the repeat
kbm_slast   db 0                ; the ScrollLock level kbm_ui last saw (9.6.2)
kbm_eat     db 0                ; kbm_pollm: eat a key we did not claim
kbm_ev      times 8 db 0        ; the record kbm_post fills for evq_push
kbd_ae      db 0                ; SPEC.md 9.7.1: an Alt+Enter the ISR saw and
                                ; ui_task has not spent yet, held as the
                                ; SCANCODE (KSC_ENTER) rather than a flag - so
                                ; the spend is one xchg into AH and the AX a
                                ; W_ONKEY sees is built without naming the key
                                ; twice. .text with a real initialiser for
                                ; kbd_armed's OWN reason below - kbd_track
                                ; writes it from inside int 09h, so it must
                                ; read 0 from the machine's first keystroke and
                                ; not from whatever padding the boot read lands
                                ; on a .bss byte (SPEC.md 12.8.5.1). Cleared
                                ; again by fsx_restore: a bracket that owned
                                ; the screen owned this too
kbd_armed   db 0                ; SPEC.md 9.7: has anything ever ASKED for key
                                ; state? Until it has, kbm_isr does not read
                                ; the port for it. .text with a real
                                ; initialiser for kbm_old9's reason - the ISR
                                ; reads it on the machine's first keystroke,
                                ; and a 1 here would let it write a map
                                ; kbd_down has not cleared yet
kbd_dnmap   times KBD_MAPSZ db 0 ; ...and the bit per key. Zeroed again at the
                                ; arm, so this initialiser is belt and braces
%if kbd_dnmap - kbd_armed != 1
  %error "osapi_key_map reads [kbd_armed] as the byte below kbd_dnmap"
%endif
kbd_ovn     db 0                ; SPEC.md 9.8: beeps this overrun burst has
                                ; already spent, reset when the buffer next
                                ; reads empty
                                ; (...and kbd_ovb, the one the ISR has asked
                                ; for and no pass has sounded yet, is in
                                ; ui.inc after ui_task: kernel size pass 16
                                ; moved the byte to keep every hot routine
                                ; between here and there at its parity.)
                                ; .text with a real initialiser for
                                ; kbd_armed's reason - the ISR reads it on
                                ; the machine's first keystroke
                                ; (The PARITY nop that sat here went with
                                ; kbm_isr's shared EOI tail, kernel size pass
                                ; 21: -7 there and -9 on kern_small, so the
                                ; hot ISRs below are back at their parity.)

; -----------------------------------------------------------------------------

; mou_isr / mou_isr3 - IRQ4 and IRQ3. Microsoft
;           protocol: byte 0 has bit 6 set: 1 LB RB Y7 Y6 X7 X6; bytes 1/2
;           have bit 6 clear: low 6 bits of X then Y. Any bit-6 byte restarts
;           the packet (resync). Runs with IF=0 throughout; never sti (SPEC 7).
;
; The two vectors share one body, because WHICH LINE FIRED SAYS NOTHING ABOUT
; WHICH PORT HAS THE BYTE (SPEC.md 9.5.2). Both land on the MASTER 8259, so
; the EOI at the bottom is the same non-specific one it always was.
;
; The body scans every live port for a waiting byte and hands each one to
; mou_byte, where BX is the port row all the way through - because every port
; decodes INDEPENDENTLY: phase, b0, b1 and the run are per-row arrays, not one
; shared set. Sharing them was tried and is wrong in both directions - a
; modem's byte resynced the MOUSE's half-built packet, and a modem's protocol
; violation reset the MOUSE's run, so a chattering modem on the other port
; could starve the real mouse out of ever being found (SPEC.md 9.5).
; -----------------------------------------------------------------------------
mou_isr:                        ; IRQ4, and...
%ifdef KERN_MEGA
    push ds                     ; kern_mega: through the data alias, which
    mov ds, [cs:k_dsel]         ; MOUPRIV_BANKM goes on using - loaded
    mov byte [mou_lfired], MOU_L4 ; ONCE an IRQ, not twice (size pass vsp1:
%else                           ; -8, and a `pop ds`/`push ds`/`mov ds` fewer
    mov byte [cs:mou_lfired], MOU_L4 ; on both doors). ...the ONE thing the
%endif                          ; two entries disagree about: which LINE
    jmp short mou_isr_body      ; fired. Not which PORT has the byte - that
mou_isr3:                       ; is scanned for below - but nothing else
%ifdef KERN_MEGA                ; can tell mou_lockon that
    push ds
    mov ds, [cs:k_dsel]
    mov byte [mou_lfired], MOU_L3
%else
    mov byte [cs:mou_lfired], MOU_L3
%endif
                                ; STAMPED FIRST, through CS
                                ; and with no register, so the private-stack
                                ; switch below is ONE copy for both doors
mou_isr_body:                   ; (kern_mega: DS = the alias, pushed, here)
%ifdef KERN_MEGA
    MOUPRIV_BANKM               ; MOUPRIV_ENTER past its own `push ds` and
    pop ds                      ; alias load, which both doors above made
    MOUPRIV_SWAP
%else
    MOUPRIV_ENTER               ; docs/plans/completed/STACK-SLOTS-PLAN.md 4.2:
%endif
.priv:
    push bx                     ; onto a private stack, before anything is
    push ax                     ; pushed
    push cx
    push dx
    push si
    push di
    push bp
    push ds
    push es
    KDS
    cld

    ; --- whoever is holding a byte, take it ---------------------------------
    ; Not "the port this vector belongs to": there is no such thing. A card at
    ; 2F8 jumpered to IRQ4 raises the COM1 vector, and reading COM1's receive
    ; register there finds nothing, leaves the byte at 2F8 sitting in its own,
    ; and leaves that UART asserting its line - after which the line never
    ; makes another EDGE and the mouse is silent for the rest of the session.
    ; Measured on a Compaq Portable III (docs/FIELD-MACHINES.md): a perfect
    ; mouse, 81 packets and no protocol violations to a POLLED reader, and the
    ; kernel never saw one byte of it.
    ;
    ; So every hooked line services every live port. It costs one LSR read per
    ; live port per interrupt - two IN instructions on a two-port machine, at
    ; ~120 interrupts a second - and it makes the base-to-IRQ mapping stop
    ; being an assumption the hardware has to honour.
    xor bx, bx
.scan:
    mov dx, [bx+mou_bases]
    or  dx, dx
    jz .next                    ; the probe rejected this row
    cmp bx, [ser_row]           ; the leased UART is SERIAL.DRV's: out of
    je mou_isr_ser              ; line, so a mouse port falls through
    add dx, 5
    in  al, dx                  ; LSR: is anything waiting here?
%ifdef MOU_DIAG
    push ax                     ; SPEC.md 9.4.6.5: ...and the error bits, which
    and al, 0x1E                ; are kept here (9.5.6 stamps them just below)
    or  [bx+mdb_err], al        ; - a mouse at the wrong line rate is framing
    pop ax                      ; errors and no packets, and looks from every
%endif                          ; other counter exactly like silence
    test al, 0x18               ; framing error or break (SPEC.md 9.5.6):
    jz .clean                   ; a byte at the WRONG RATE - a null-modem
    mov cx, [ticks]             ; peer's 2400 into our 1200 - and no mouse,
    mov [bx+mou_errt], cx       ; which at its own rate makes none. CX is
.clean:                         ; free here (mou_byte spends it anyway).
                                ; mou_byte's run will not count this port until
                                ; it has been clean for MOU_ERRQ. 12 bytes,
                                ; EVEN, so the hot code after it keeps its
                                ; parity (tests/unit/t_hotpar.py)
    test al, 0x01
    jz .next
    sub dx, 5
    in  al, dx                  ; ...and THIS read is what drops the request
    push bx                     ; ...which clobbers BX - the decode spends it
    call mou_byte               ; on the packet's own bytes - and BX is this
    pop bx                      ; loop's index
.next:
    inc bx
    inc bx
    cmp bx, MOU_PEND
    jb .scan
                                ; ...and on into mou_eoi, which is HERE so
                                ; that the serial ISR's exit is a fall and
                                ; not a jump (kernel size pass 14: -3, and
                                ; 15 clocks off every IRQ3/IRQ4)
mou_eoi:
    mov al, 0x20                ; EOI - the BIOS handles neither IRQ4 nor
    out 0x20, al                ; IRQ3 for us, and both are on the master
                                ; (mou_p2_isr joins here too, IRQ12's slave
                                ; EOI already sent, with the frame in this
                                ; order)
    pop es
    pop ds
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop ax
    pop bx
    MOUPRIV_LEAVE               ; ...and back to the task's, whose only cost
    iret                        ; was the CPU's own six bytes

mou_isr_ser:                    ; mou_isr_body's leased row, out of line:
    call far [SERFP+SER_IRQ]    ; capture before any mouse read of this UART;
    jmp short mou_isr_body.next ; BX, the index, comes back (srl_irq)
%ifdef KERN_MEGA
 %ifndef NO_MOUPRIV
    nop                         ; PARITY PAD, never executed (kern_mega's
 %endif                         ; ENTER is the size it was, so its arm is
%endif                          ; the odd one here)

; -----------------------------------------------------------------------------
; mou_byte - one received byte, from port BX
; in:  AL = the byte, BX = the port row; ISR context, IF = 0
; -----------------------------------------------------------------------------
mou_byte:
%ifdef MOU_DIAG
    call mdb_rxb                ; SPEC.md 9.4.6.5: before any decision, so the
%endif                          ; count is of the WIRE and not of what survived
    cmp byte [mou_seen], 0      ; is the mouse's port settled?
    je .drain
    cmp bl, [mou_port]          ; then every other port belongs to somebody
    jne .jbout                  ; else's device and is dropped unheard. This
                                ; also closes the window between the latch
                                ; below and mou_lockon masking the loser
.drain:
    cmp byte [mou_drain], 0     ; a hot-plug raise just happened (below):
    je .live                    ; this is the identify/PnP burst, and its
                                ; bit-6 bytes would resync as headers. DX and
                                ; CX are free here (the base has been read);
                                ; BX is NOT - it is the port row every array
                                ; below is indexed on, and AL is the byte
    mov dx, [ticks]
    mov cx, dx                  ; bank [ticks]: both the ceiling and the quiet
    sub dx, [mou_hpt]           ; test measure from it. [mou_hpt] IS the raise
                                ; tick for the whole window (SPEC.md 9.4.8)
    cmp dx, MOU_DRAINT          ; MOU_DRAINT since the RAISE? the ceiling,
    jae .drainover              ; which bounds a burst that never goes quiet
    mov dx, cx                  ; ...or MOU_DRAINQ since the LAST byte? the
    sub dx, [mou_dstamp]        ; burst has gone quiet, so this byte is the
    cmp dx, MOU_DRAINQ          ; user's first real motion and must be read
    jae .drainover
    mov [mou_dstamp], cx        ; still arriving: push the window's close out
    ret                         ; to MOU_DRAINQ past THIS byte, and drop it
.drainover:
    dec byte [mou_drain]        ; window over: this byte is live. The flag is
                                ; 1 here - .drain read it non-zero and every
                                ; writer stores 1 - so DEC is the clear, a
                                ; byte under the immediate store (pass 21)
.live:
    mov ah, [bx+mou_phase]      ; the phase ONCE, into the free half of AX: the
                                ; five compares below are register ones (4
                                ; clocks and 3 bytes where a memory compare is
                                ; ~19 and 5 - size pass 9, and an ISR)
    test al, 0x40               ; bit 6 set -> first byte of a packet
    jz .cont
    or ah, ah                   ; ...but MID-PACKET it is a resync, and a real
    je .b0                      ; mouse never causes one. Break the run of
    cmp ah, 3                   ; clean packets (SPEC.md 9.5) - EXCEPT out of
    je .b0                      ; phase 3, which is a complete packet whose
    mov byte [bx+mou_run], 0    ; optional fourth byte simply never came
.b0:                            ; (SPEC.md 9.5.4)
    mov [bx+mou_b0], al
    mov byte [bx+mou_phase], 1
.jbout:
    ret

.cont:
    dec ah                      ; phase 1? THE PHASE IS COUNTED DOWN in AH,
    jnz .chk2                   ; which nothing below reads as the phase again
                                ; (the decode takes DH/DL/BL): `dec ah` is 2
                                ; bytes and 3 clocks against `cmp ah, n`'s 3
                                ; and 4, three times (kernel size pass 10)
    mov [bx+mou_b1], al         ; second byte: X low 6 bits
    mov byte [bx+mou_phase], 2
    ret

.chk2:
    dec ah                      ; phase 2? anything else is a stray byte - drop
    jz .pkt                     ; it, and break the run for the same reason: a
    dec ah                      ; byte with bit 6 clear arriving between packets
    jnz .stray                  ; is a thing the protocol cannot produce...
    mov [bx+mou_phase], ah      ; ...UNLESS it is the FOURTH byte of a wheel
                                ; mouse's packet, which is exactly a bit-6-clear
                                ; byte in exactly this position (SPEC.md 9.5.4).
                                ; AH IS 0 here, so the store is phase 0 a byte
                                ; shorter than the immediate. Consumed, and the run is NOT broken - that
                                ; break is what made a wheel mouse unable to
                                ; win the contest at all (docs/FIELD-NOTES.md 44)
%ifdef KERN_BIG
    ; ...AND ITS LOW NIBBLE IS THE WHEEL (SPEC.md 9.5.5), -8..+7 and POSITIVE
    ; TOWARD THE USER. Bit 4 is the middle button, which SPEC.md 10 has no
    ; record for. A Logitech M3's fourth byte is only ever 0x20 or 0x00, so
    ; its nibble is 0 and it can never scroll. An UNSETTLED port's bytes must
    ; not scroll for .pkt's reason - a modem's text has bit 6 clear too - and
    ; AH is still the 0 the store above wrote, which makes that test a
    ; register compare
    cmp [mou_seen], ah
    je .jbout
    and al, 0x0F
    xor al, 8                   ; sign-extend a NIBBLE: (n ^ 8) - 8 maps 0..7
    sub al, 8                   ; to 0..7 and 8..15 to -8..-1
    jmp mou_whl_add
%else
    ret
%endif
.stray:
    mov byte [bx+mou_run], 0
    ret
.pkt:
    mov byte [bx+mou_phase], 3  ; third byte: Y low 6 bits, packet complete -
                                ; and phase 3 rather than 0, so the wheel byte
                                ; that MAY follow is recognised by position
    ; --- ...and a RUN of them is PROOF OF MOUSE (it was mou_claim, with this
    ; one call, until kernel size pass 17: the call and its ret went, and a
    ; SETTLED port - every packet of the session after the first few - now
    ; skips the whole arm on one compare where it paid a call, a bank and
    ; two compares of the same byte). [mou_need] of them IN A ROW on one port
    ; settles [mou_port] and sets [mou_seen]; the run is per port, like the
    ; decoder that feeds it, so the two ports race independently and
    ; whichever gets there first is the mouse. A run, and not the first
    ; packet, because a modem's 'OK'+CRLF is a well-formed packet; the ISR
    ; breaks the run on either protocol violation (a resync, a stray), and
    ; mou_hotplug's reset edge clears it too. Nothing the OTHER port does can
    ; break this port's run: a device that cannot win must not be able to
    ; stop the one that should (SPEC.md 9.5).
    cmp byte [mou_seen], 0
    jne .settled                ; settled, and never revisited
    push ax                     ; AL is the packet's third byte
    mov ax, [ticks]             ; a line error on this port in the last
    sub ax, [bx+mou_errt]       ; MOU_ERRQ ticks (SPEC.md 9.5.6): a cable's
    cmp ax, MOU_ERRQ            ; stream at another baud rate decodes as
    jae .ccount                  ; packets now and then - on a ONE-port
    mov byte [bx+mou_run], -1   ; machine, where one packet settles, within
                                ; its first frame. Wrap-safe, like [ticks].
                                ; -1, so the `inc` below makes the run 0 and
                                ; the compare after it - [mou_need] is never
                                ; 0 - leaves by .cout: the zeroing and the exit
                                ; in one store (kernel size pass 14, -1; 17
                                ; bytes, and mouse_unhook's pad went with it)
.ccount:
    inc byte [bx+mou_run]
    mov al, [bx+mou_need]       ; 1 where the probe found one port, MOU_LOCKN
    cmp byte [bx+mou_run], al   ; where it found two - and 1 again on a port
                                ; whose identify burst already named it the
                                ; only mouse-shaped one (SPEC.md 9.4.1)
    jb .cout
    mov ah, bl                  ; settled. mou_hotplug's next pass retires
    mov al, [mou_lfired]        ; every other port - and THIS is the line those
%ifdef KERN_BIG                 ; packets came in on, which the base cannot say
    call mou_settle             ; (SPEC.md 9.5.2.1). The [mou_seen] test the
%else                           ; routine repeats is four lines above, so on
    MOU_SETTLE_STORES           ; the build where this is the ONLY settle site
%endif                          ; the stores go in without one
.cout:
    pop ax
    cmp byte [mou_seen], 0      ; still unsettled? then this packet COUNTS and
    je .jbout                    ; does nothing else. A device on its way to
                                ; losing the contest must not move the cursor
                                ; or queue a click while it loses - a modem's
                                ; 'no carrier' is lowercase, and bit 5 of a
                                ; lowercase letter is the LEFT BUTTON. The
                                ; packet that SETTLES the port is acted on, so
                                ; a one-port machine loses nothing at all
.settled:
    mov dh, [bx+mou_b0]         ; stage the packet out of this port's slot: BX
    mov dl, [bx+mou_b1]         ; belongs to the decode from here on
    mov bl, al                  ; BL = Y low bits, decoded below

    ; --- and the packet, which kern_dos decodes too (SPEC.md 96.45) ----------
    ; The arithmetic is `kernel/mouproto.inc` and it is SHARED AS SOURCE with
    ; `kerndos/kdmouse.inc`, for `apps/dos/doscall.inc`'s reason one device
    ; along: two hosts, one protocol, and neither can call the other. What
    ; stays HERE is everything above - the phase machine on this port's own
    ; arrays, the contest and the drain - because that is the half that
    ; differs. A macro and not a call: this is an ISR reached by fall-through,
    ; and a return address here lands on the stack SPEC.md 9.10 keeps shallow.
    MOU_DECODE_MS               ; DH/DL/BL -> AX = dx, BX = dy, CL = buttons
    jmp mou_apply               ; ...which ends in the ret this needs

; -----------------------------------------------------------------------------
; osapi_mouse_feed - slot 0x01FF: one relative report from a DRIVER (SPEC.md
;                    9.12.1)
;
; in:  AX = dx, BX = dy, signed, POSITIVE dy IS DOWN; CL = the buttons in
;      mouse_btn's own two bits. ES = the caller's DS (an X cell). Task
;      context - the CH375 mouse's worker
; out: CF = 0 applied; CF = 1 refused. CLOBBERS AX, BX, CX, DX, SI AND DI -
;      mou_apply spends all six, and the six pushes that used to hide that
;      were twelve resident bytes bought for NOBODY: both call sites in
;      USBMOUSE.DRV return the instruction after, so the driver pays nothing
;      to save what it needs and the kernel stops paying for what it does not
;      (SPEC.md 9.12.5). BP, DS and ES come back the caller's, as every X cell
;      leaves them
;
; vmm_poll's relative arm, taken out of a pump and put behind a fence: the
; driver brings its own context (a TF_SERVICE worker), so the shipped kernel
; carries no poll site and no task switch pays a compare for a chip almost no
; machine has (SPEC.md 9.12.1).
;
; THE FENCE IS ONE CLASS'S SLOT. A driver's DS is its own segment, so
; ES == [drv_fseg6] is an identity test - and it is DRVC_POINT's word alone,
; not osapi_vol_fence's walk of all six, because that walk stores [dsk_vcls]
; as it goes and a worker must not write that behind a volume add in flight on
; the UI task. A zero ES is refused first: [drv_fseg6] is 0 whenever no pointer
; driver is published, and a zero must never match a zero.
;
; THE WHOLE BODY IS ON mou_pstack, the contest settle included, because
; mou_apply's cur_move chain is exactly what SPEC.md 9.10 moved OFF task
; stacks and the worker's is SCH_DRV_STK = 192. The swap is inside the cli for
; vmm_poll's reason (SP is what sch_switch banks), and borrowing the stack is
; safe for SPEC.md 9.10's: both mouse ISRs are IF=0 from gate to iret, so no
; task runs while one is inside MOUPRIV_ENTER, and nothing here re-enables
; interrupts.
;
; IT SWAPS SP ALONE where MOUPRIV_ENTER banks and loads SS as well (SPEC.md
; 9.10.1). The macro's SS half exists because a ROM service the kernel calls
; with IF=1 may have switched stacks under an ISR (SPEC.md 7.4's int 13h). The
; feed assumes SS = LOW_SEG, as in every os8088 task context by SPEC.md 1 -
; true of a CH375 report from the worker, but NOT guaranteed on USBMOUSE.DRV's
; PicoMEM path, which calls in from inside the card's IRQ handler and so
; inherits whatever SS that interrupted. Nor does either store need the
; macro's cs: override: an X cell arrives with DS = KERNEL_SEG.
; -----------------------------------------------------------------------------
MOU_FEEDROW equ 8               ; [mou_port] once a DRIVER has won. Past
                                ; MOU_P2ROW and distinct from kern_emu's
                                ; MOU_VMROW (6), so a dump says which backend
                                ; it was; reachable by no device, so every
                                ; serial compare fails and mou_lockon retires
                                ; both UARTs and the aux port
%ifdef OS88_DRIVERS
osapi_mouse_feed:
    mov dx, es
    or dx, dx
    jz .no
    cmp dx, [drv_fseg6]         ; the segment published in DRVC_POINT
    jne .no
    pushf
    cli
%ifndef NO_MOUPRIV
    mov [mou_psave], sp         ; MOUPRIV_ENTER's two useful instructions, and
    mov sp, mou_pstack + MOU_PSTK   ; only those - see the header
%endif                          ; ...and GATED, because under NOMOUPRIV=1 there
                                ; is no private stack to swap to: mou_pstack
                                ; and mou_psave are inside the same
                                ; `%ifndef NO_MOUPRIV` the macros are, so
                                ; naming them unconditionally is an
                                ; undefined-symbol error in an arm no ordinary
                                ; build compiles. Skipping the swap is also the
                                ; RIGHT behaviour rather than merely the
                                ; buildable one: the whole of what that knob
                                ; means is that the mouse path runs on the
                                ; interrupted stack (SPEC.md 9.10), so a feed
                                ; that swapped anyway would be measuring
                                ; something the knob exists to remove
    push ax                     ; preserve the X delta for mou_apply_w
%ifdef DRV_PEN
    cmp dx, [pen_row+DRVR_SEG]
    jne .primary
    mov al, cl                  ; only the pen's left level can hold off the
    and al, 1                   ; keyboard mouse's automatic button release
    or al, [mou_seen]           ; retain any permanent winner on pen-up
    mov [mou_ptr], al
    pop ax                      ; THE PEN'S AX, BX ARE A POSITION (SPEC.md
    sub ax, [mouse_x]           ; 9.17), made a delta here under the cli: its
    sub bx, [mouse_y]           ; worker never reads one through OSAPI_MOUSE,
    jmp short .apply            ; which polls the keyboard mouse on its stack
.primary:
%endif
    mov ax, (MOU_FEEDROW << 8) | MOU_P2LINE
    call mou_settle             ; ONE settle for four backends (SPEC.md 9.5.1),
    pop ax                      ; and it is a no-op on every report after the
                                ; first. No mou_lockon here: mou_hotplug's
                                ; .have arm retires the losers on the UI task's
                                ; next pass - which mou_apply below has just
                                ; woken - and it does it in the order that
                                ; works, powering every port back up first
.apply:
    call mou_apply_w            ; (a driver's CL may carry a wheel)
%ifndef NO_MOUPRIV
    mov sp, [mou_psave]         ; ...and the restore is gated with it
%endif
    popf
    clc
    ret
.no:
    stc
    ret
%else
osapi_mouse_feed:               ; kern_small: no driver can be published, so
    stc                         ; nobody could pass the fence (SPEC.md 51.0)
    ret
%endif

%ifdef KERN_EMU
; -----------------------------------------------------------------------------
; mou_apply_abs - an ABSOLUTE report (SPEC.md 9.11)
;
; The VMware backdoor knows where the pointer IS, not how far it moved. From
; the clamp on nothing is protocol-specific, so this shares mou_apply's tail
; rather than carrying a second copy of the event rules - the binding
; both-buttons fall-through (SPEC.md 9) is the one that would be got wrong
; twice.
;
; ins:  AX = x, BX = y - already scaled to the live screen; CL = the buttons
;       in mouse_btn's own two bits. IF = 0 and ON mou_pstack: vmm_poll swaps
;       to the mouse's private stack around this call, because .tail's
;       cur_move chain is exactly what SPEC.md 9.10 moved OFF task stacks and
;       vmm_poll runs on every task's. The contest was settled at boot by
;       vmm_boot_x (SPEC.md 9.11.2).
; outs: none
; -----------------------------------------------------------------------------
mou_apply_abs:
    mov byte [blk_act], 1       ; a report IS user input (SPEC.md 64.1) - the
                                ; contest is long settled, so unlike mou_apply
                                ; there is no losing device to keep the screen
                                ; awake
    call mou_clamp              ; bounds, and 2-D on a two-display machine
                                ; (SPEC.md 39.15.4). Preserves CX
    mov [mouse_x], ax
    mov [mouse_y], bx
    call mou_whl_cl             ; ...and the report's wheel (mou_apply_w's)
    jmp mou_apply.tail
%endif

; -----------------------------------------------------------------------------
; mou_apply - one decoded report, whatever hardware carried it (SPEC.md 9.9.3)
;
; From the moment a packet is a signed dx, a signed dy and two button bits,
; NOTHING about it is protocol-specific - so both mice end here: the staged
; candidate, mou_clamp's 2-D answer (SPEC.md 39.15.4), the event rules
; including the binding fall-through that makes a both-buttons packet queue the
; LEFT event only (SPEC.md 9), [blk_act] (SPEC.md 64.1), [cur_mvt] (SPEC.md
; 7.1.4.3) and SPEC.md 7's draw-or-defer decision.
;
; A second copy of this would be a second place for that fall-through to be got
; wrong, and it would be got wrong.
;
; ins:  AX = dx signed, BX = dy signed (POSITIVE IS DOWN - the PS/2 decoder
;       negates its own), CL = the buttons (bit 0 left, bit 1 right).
;       ISR context, IF = 0; the caller has already settled the contest.
; outs: none
; -----------------------------------------------------------------------------

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; mou_whl_cl - a REPORT's wheel: CL's top six bits, signed (SPEC.md 9.12.8),
;              into the level below, and CL left as the two buttons
; mou_whl_add - AL = signed notches, added to the wheel's level (SPEC.md 10.4)
; ISR or cli context; out: AX spent, everything else preserved
;
; Only a DRIVER's report and the VMware backdoor's carry wheel bits in CL -
; every driver built before 9.12.8 masked CL to the two buttons, so an old
; binary reports no wheel rather than a wrong one. The serial and PS/2
; decoders hand mou_apply two clean bits and carry their wheels themselves
; (the fourth byte), so they enter mou_apply directly and never pay for this
; or for its second wake (kernel hot-paths pass 1: ~240 cycles a packet; it
; was inline in mou_apply, which every packet runs).
; -----------------------------------------------------------------------------
mou_whl_cl:
    mov al, cl
    sar al, 1
    sar al, 1
    and cl, 0x03
mou_whl_add:
    cbw
    add [mou_whl], ax
    jmp sch_wake_ui             ; ...and the UI task has work

mou_p2wz    db 0                ; 3 when the knock put the PS/2 device in WHEEL
                                ; mode (SPEC.md 9.9.8) - the phase .b2 hands on,
                                ; so a fourth byte is owed - and 0 for a
                                ; three-byte mouse. hbm_wake knocks again and
                                ; clears it if the device stopped answering 3.
                                ; HERE, among the code, for PARITY: in the PS/2
                                ; block below cur_move it was one odd byte in
                                ; front of sch_isr (t_hotpar)

mou_apply_w:                    ; mou_apply for a report whose CL may carry a
    push ax                     ; wheel: osapi_mouse_feed and the VMware
    call mou_whl_cl             ; pointer's relative arm. AX is the report's dx
    pop ax                      ; here - the decode spends it
%endif

mou_apply:
    mov byte [blk_act], 1       ; a packet on a SETTLED port IS user input
                                ; (SPEC.md 64.1), and only a settled one: both
                                ; callers do the contest before they get here,
                                ; so a modem losing it cannot keep the screen
                                ; awake all night. One store, no register - the
                                ; UI task spends it, so nothing in an ISR
                                ; touches a video port or reads a clock
%ifndef KERN_SMALL
    add [mou_rx], ax            ; THE MICKEYS, before the clamp can eat them
    add [mou_ry], bx            ; (SPEC.md 9.14): OSAPI_MOUSE_REL's two words.
%endif                          ; kern_big and kern_mega: the owner gated
                                ; kern_small out (its 64KB budget), whose cell
                                ; refuses
    add ax, [mouse_x]           ; STAGED, not stored: the clamp is 2-D on a
    add bx, [mouse_y]           ; machine with two displays (SPEC.md 39.15.4)
                                ; and cannot answer about x until y is known -
                                ; and the candidates stay in the two registers
                                ; they arrived in. (They went through a [mou_nx]
                                ; word until size pass 9, because y was summed
                                ; in AX: 12 bytes and an ISR store/load pair)
    call mou_clamp              ; ...and CX is untouched by it, which the
    mov [mouse_x], ax           ; button decode below relies on
    mov [mouse_y], bx
.tail:                          ; mou_apply_abs (SPEC.md 9.11) joins here: from
                                ; the clamp on, a report is protocol-agnostic
    mov byte [cur_shchk], 1     ; THE POINTER MOVED, so the window under it
    inc byte [ui_post]          ; ...and SAY SO once (SPEC.md 13.13)
                                ; (INC, a byte shorter than the store: it
                                ; wraps to 0 only after 256 posts with no UI
                                ; pass between, and ui_task's tick sweep bounds
                                ; even that to 55 ms - SPEC.md 13.13)
    call sch_wake_ui            ; ...and WAKE the UI task (SPEC.md 8.1.2.2)
                                ; may have changed (SPEC.md 7.2.1.1). One byte
                                ; in the report path is what lets
                                ; cur_shape_pass be one compare, not three
%ifdef CURFIX
    mov ax, [ticks]             ; THE HAND IS MOVING (SPEC.md 7.1.4.3), which
    mov [cur_mvt], ax           ; is what decides whether the deferred hide is
                                ; worth keeping. AX is dead here - the clamped
                                ; x is already stored - and CL is NOT: it is
                                ; still the buttons. Gated with its reader, so
                                ; a DEFAULT build is the pre-7.1.4.2 ISR too
                                ; and not that one with a dead store in it - an
                                ; A/B disk carrying half of what it is testing
                                ; is not an A/B
%endif

    mov bl, cl                  ; the buttons, in mouse_btn's own two bits
                                ; (a report's wheel, if it has one, was taken
                                ; at mou_apply_w)
    mov bh, [mouse_btn]
    mov [mouse_btn], bl
    xor bh, bl                  ; changed bits
    test bh, 0x01               ; left button changed?
    jz .rbtn

    mov al, bl                  ; queue EVT_MDOWN / EVT_MUP, a=x b=y (SPEC 10)
    and ax, 0x01                ; 1 = now DOWN, which IS EVT_MDOWN - kbm_btn's
    jnz .fill                   ; own shape, and the numbering events.inc pins
    mov al, EVT_MUP             ; ...and AH is 0 from the AND (kernel size pass
    jmp short .fill             ; 10: 2 bytes, and one immediate load fewer)

    ; The right button is tested on the LEFT test's fall-through, and that
    ; ordering is binding (SPEC.md 9): a packet reporting both buttons
    ; changed queues the left event ONLY, so a chord can never steal a left
    ; press from the drag loop or the double-click detector. Only the press
    ; edge is queued - the context menu it opens lives on a level poll of
    ; mouse_btn bit 1 (SPEC.md 12.4), so an EVT_RUP would be a record
    ; nobody ever pops.
.rbtn:
    and bh, bl                  ; right button changed AND now down - a right
    test bh, 0x02               ; RELEASE queues nothing. One AND is both tests
    jz .move                    ; (kernel size pass 10: 3 bytes): BH is spent
    mov ax, EVT_RDOWN           ; here, its left bit already having been read

.fill:
    mov si, mou_evrec           ; c = birth time: double-click detection must
    call mou_evfill             ; not use processing time - clicks queued
                                ; behind a slow disk mount would collapse into
                                ; one instant and read as double-clicks. The
                                ; helper ends in evq_push, which guards
                                ; internally with pushf/cli; IF stays 0

.move:
    ; --- cursor: draw only if the lock is free AND cur_level >= 0 (SPEC 7) ---
%ifndef NOCURDISK
    cmp byte [cur_inxfer], 0     ; **...OR THE CPU IS INSIDE AN int 13h**
    je .gates                   ; (SPEC.md 7.4). The flag says THIS task is
                                ; parked in the ROM; the three tests below are
                                ; what say the SCREEN is safe, and each one
                                ; closes a hole rather than being belt and
                                ; braces (SPEC.md 7.4.2)
    cmp byte [gfx_lock_flag], 0
    je .lvl                     ; **FREE IS SAFE HERE, AND THIS IS THE CASE A
                                ; PACKAGE LAUNCH TAKES** (SPEC.md 7.4.2.1). A
                                ; task-level burst is wrapped in gfx_lock, so a
                                ; free lock means no task is inside a primitive
                                ; - and the one painter in the machine that
                                ; draws UNLOCKED is fprog (SPEC.md 12.8.4,
                                ; measured: nothing else does), which draws
                                ; only from the disk path, on the task that is
                                ; in the transfer. That task is HERE, inside
                                ; int 13h, so it is not inside an fprog fill;
                                ; and dsk_xfer holds [sch_lock] throughout, so
                                ; no other task is running to be in one either.
                                ;
                                ; This arm read `je .gates` and refused, on the
                                ; reasoning that stepping around [fpg_on] with
                                ; the lock free IS 12.8.4's defect. The
                                ; reasoning was right about the danger and
                                ; wrong about the case: 12.8.4 is about a
                                ; painter running while the ISR draws, and the
                                ; only candidate is provably not running. What
                                ; it cost was every package launch and every
                                ; assoc open - the whole freeze, pointer dead -
                                ; because those do their reading with the lock
                                ; free and [fpg_on] set, which is precisely the
                                ; state `.gates` refuses.
                                ;
                                ; No [wm_clip_n] test on this arm: gfx_unlock
                                ; clears the region, so a free lock has none
    mov al, [sch_cur]           ; HELD BY US is the file-operation freeze: a
    cmp al, [gfx_lock_own]      ; task can only draw while holding the lock, so
    jne .dirty                  ; our holding it while we sit in the ROM proves
                                ; no task is inside a primitive. Held by
                                ; ANOTHER task proves the opposite - it was
                                ; pre-empted mid-fill and its vga_rect_setup
                                ; scratch and GC state are live
    cmp word [wm_clip_n], 0     ; ...and a painter that armed a region already
    jne .dirty                  ; asked cur_lazyck whether the arrow was in
                                ; reach and was told no (SPEC.md 7.1.4). That
                                ; answer was given BEFORE this read and is
                                ; spent AFTER it, so an arrow that walked into
                                ; the region meanwhile would be drawn over and
                                ; its save-under would be wrong for the rest of
                                ; the session. Unclipped painters need no test:
                                ; they call cur_unlazy, and [cur_level] < 0
                                ; below already defers
    jmp short .lvl
.gates:
%endif
    cmp byte [gfx_lock_flag], 0
    jne .dirty
    FPG_ARMED                   ; ...OR AN UNLOCKED PAINTER IS UP (SPEC.md
                                ; 12.8.4). The progress widget is the one
                                ; painter in the machine that draws with the
                                ; lock FREE, and free is the one state this ISR
                                ; draws in - so without this compare a fill and
                                ; IRQ4 share gfx_rect_setup's module scratch,
                                ; the Graphics Controller's state and the glass
                                ; itself, and what that leaves behind is an
                                ; arrow written into somebody's window content
                                ; for good (docs/FIELD-NOTES.md 34)
%ifdef GFXAUDIT
    jne .fpgd                   ; ...counted under the audit knob; the two arms
%else                           ; are otherwise the same instruction
    jne .dirty
%endif
.lvl:
    mov al, [cur_level]
    or  al, al
    js .dirty

    mov ax, [mouse_x]           ; hotspot = drawn position; the cell is
    mov bx, [mouse_y]           ; clipped at the screen edges in cur_draw
    cmp ax, [cur_drawn_x]       ; button-only packet: nothing to redraw
    jne .redraw
    cmp bx, [cur_drawn_y]
    je .out
.redraw:
%ifdef GFXAUDIT
    inc word [gfx_aud_mv]       ; the control: how many draws there were AT ALL
    FPG_ARMED                   ; **THE GATE** (SPEC.md 12.8.4): a draw here
    je .nogate                  ; with the widget up is the defect itself -
                                ; unreachable on a kernel that has the compare
                                ; above, and one per packet on one that does not
%ifndef NOCURDISK
    cmp byte [cur_inxfer], 0     ; ...EXCEPT SPEC.md 7.4's, which is deliberate
    jne .nogate                 ; and bounded by the widget test below. Without
                                ; this the counter stops meaning "the defect"
                                ; and starts meaning "a file operation happened"
%endif
    inc word [gfx_aud_gate]
.nogate:
    cmp byte [gfx_aud_dep], 0   ; ...and the COLLISION: a rect primitive in
    je .norace                  ; flight in the task we interrupted, which is
    inc word [gfx_aud_race]     ; the same defect caught in the act rather than
.norace:                        ; at the door
%endif
%ifndef NOCURDISK
    FPG_ARMED                   ; **AND IT MAY NOT LAND ON THE WIDGET** (SPEC.md
    je .go                      ; 7.4.2). Reachable only from the int 13h path
                                ; above - the ordinary gates already sent an
                                ; armed widget to .dirty - and it replaces that
                                ; blanket refusal with the narrower question
                                ; fpg_arm already asks: everything fprog draws
                                ; is inside the bar's rows, so only an arrow
                                ; that could reach them has to stand still
    cmp bx, MBAR_H + CUR_GH     ; fpg_arm's own compare and its own constant
    jb .dirty                   ; (SPEC.md 7.4.3) - unsigned, and conservative
                                ; by a cell because the hot spot can be as low
                                ; as CUR_GH (SPEC.md 7.2.2). Being wrong this
                                ; way costs a pointer that stalls at the bar's
                                ; edge until gfx_unlock; being wrong the other
                                ; way is 7.1.4's permanent smear
.go:
%endif
    call cur_move               ; SPEC.md 7.1.2: erase-old and draw-new as one
    mov byte [cur_dirty], 0
    ret

%ifdef GFXAUDIT
.fpgd:                          ; the deferral the gate above bought, counted -
    inc word [gfx_aud_def]      ; the control for [gfx_aud_gate] being 0, which
                                ; a session that never armed the widget would
                                ; also manage
%endif
.dirty:
    mov byte [cur_dirty], 1     ; cursor_show catches up later
.out:
    ret

                                ; (The PARITY pad that stood here for mou_eoi's
                                ; move went with mou_byte's odd -1, kernel
                                ; size pass 21.)

%ifdef GFXAUDIT
; cur_logput - one log entry: the tag, the refcount, and where the pixels are
; in:  AL = tag;  clobbers: AX, SI (the macro banks them)
cur_logput:
    pushf
    mov si, [ss:cur_log_i]
    cmp si, CURLOG_N*CURLOG_SZ
    jae .out                    ; **IT STOPS WHEN FULL** rather than wrapping,
                                ; and the harness re-arms it by storing 0 in
                                ; [cur_log_i]: the question is always "what
                                ; happened NEXT", and a ring answers "what
                                ; happened last", which on an idle desktop is
                                ; the clock
    mov [ss:cur_log + si], al
    mov al, [cur_level]
    mov [ss:cur_log + si + 1], al
    mov ax, [cur_drawn_x]
    mov [ss:cur_log + si + 2], ax
    mov ax, [cur_drawn_y]
    mov [ss:cur_log + si + 4], ax
    add si, CURLOG_SZ
    mov [ss:cur_log_i], si
.out:
    popf
    ret
%endif

; -----------------------------------------------------------------------------
; cursor_show - increment cur_level; on the -1 -> 0 transition, save under and
;               draw the cursor at the latest mouse position (clipped) and
;               clear cur_dirty.
; cursor_hide - decrement cur_level; on the 0 -> -1 transition, restore the
;               save-under (the buffer is only valid while the cursor is
;               drawn).
; Interrupt-safe: the critical section runs under pushf/cli so the ISR never
; sees a half-drawn state.
; ins:  none
; outs: none (all registers preserved, and the flags: popf)
;
; ONE BODY FOR THE PAIR. They shared the frame, the critical section and the
; epilogue already, and on kern_big the display bracket (SPEC.md 39.15.2) was
; two macro expansions in two wrappers, cur_put and cur_get, that nothing but
; these two called. AH carries the direction in from the two short doors and
; the saved AX gives it back, so no flag is spent on it - the caller's flags
; are exactly what popf restores. cur_move_multi calls cur_put_1/cur_get_1
; under its own bracket, as it always did.
; -----------------------------------------------------------------------------
cursor_hide:
    push ax
    mov ah, -1
    jmp short cur_vis
cursor_show:
    push ax
    mov ah, 1
cur_vis:
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    pushf
    cli
    or ah, ah
    js .hide
    inc byte [cur_level]
    jnz .done                   ; only the -1 -> 0 edge draws

    mov ax, [mouse_x]           ; hotspot = drawn position; the cell is
    mov bx, [mouse_y]           ; clipped at the screen edges in cur_draw
    mov [cur_drawn_x], ax
    mov [cur_drawn_y], bx
%ifdef KERN_BIG
    call vid_disp_of            ; ...and WHICH display that is (SPEC.md
    mov [cur_disp], al          ; 39.15.2) - the one place besides cur_move's
%endif                          ; jump where the arrow can change display
    mov byte [cur_dirty], 0
    CURLOG 'S'                  ; DRAWN, at the position just stored
%ifdef KERN_BIG
    mov si, cur_put_1
    jmp short .draw
%else
    call cur_put_1
    jmp short .done
%endif
.hide:
    sub byte [cur_level], 1     ; CF = a borrow out of 0: exactly the 0 -> -1
    jnc .done                   ; edge, the only one that erases
    CURLOG 'H'                  ; ERASED, from where the pixels are
%ifdef KERN_BIG
    mov si, cur_get_1
; --- the display bracket (SPEC.md 39.15.2) -----------------------------------
; The cursor owns this itself rather than inheriting it, because a hide is
; reached from gfx_lock's deferred hide AND from the lock-free owners of the
; glass (fprog, the saver) - none of which is inside a 39.14 drawing hook, so
; the display live at any of those moments is whatever the last primitive
; left. The outgoing display is banked on the
; stack for the length of the one call.
.draw:
    mov al, [vid_cur]
    push ax
    mov al, [cur_disp]
    call vid_ctx_act
    call si                     ; cur_put_1 or cur_get_1 (clobbers: ax, bx,
    pop ax                      ; cx, dx, si, di, bp, es - all banked above)
    call vid_ctx_act
%else
    call cur_get_1
%endif
.done:
    popf
    jmp kret_es

; -----------------------------------------------------------------------------
; cur_put_1 / cur_get_1 - draw the cursor over what it covers, and put that
; back, on the CURRENT display (cur_vis and cur_move_multi own the bracket)
;
; The pair is the whole of what gfx_lock and gfx_unlock cost (SPEC.md 7.1):
; the mutex itself is one flag and six instructions, and everything else in
; those two routines is here. A field log of Missile Command put the pair at
; 21.8% of a session with no pixel of the game in it (PERFORMANCE.md Part 9
; Set 4), which is what this shape is for.
;
; Both dispatch on the adapter, and the two sides are NOT symmetrical:
;
;   1bpp   cur_put_mono / cur_get_mono, below. The framebuffer IS the
;          renderer's target (SPEC.md 39.5), so the byte under the cursor can
;          be read, banked, painted and written back in ONE pass - where the
;          old path made three, through the generic rect machinery, twice.
;   VGA    cur_saveu + cur_draw / cur_restoreu, unchanged in shape: the save
;          is four planes through Read Map Select and the draw is one masked
;          store through the Bit Mask, so there is no single byte to fuse.
;
; Internal; the caller guarantees IF = 0 or the gfx lock.
; clobbers: ax, bx, cx, dx, si, di, bp, es
; -----------------------------------------------------------------------------
cur_put_1:
%ifdef GFX_VGA                  ; ...AND ONLY A KERNEL WITH A VGA HAS A SIDE TO
    VIDEXTM VX_CURPUT, cur_put_mono ; DISPATCH TO: kern_small's [vid_kind] is
                                ; a CGA or a Hercules for the life of the
                                ; machine. A packed display: the driver's whole
                                ; cycle (SPEC.md 120.3.3) - save under and draw
    call cur_geom               ; (SPEC.md 39.27.1), so [vid_mono] is 1 before
    call cur_saveu              ; the first arrow is drawn and the planar half
    jmp cur_draw                ; was never reached there. The label FALLS
%endif                          ; INTO cur_put_mono on that build (a label,
                                ; never an `equ`: SPEC.md 39.27.5), and the
                                ; ISR's put pays no compare (kernel size pass
                                ; 13, with the get, the move and the four
                                ; planar bodies below)

; -----------------------------------------------------------------------------
; cur_put_mono - save the cell under the cursor and draw the arrow into it, in
;                ONE pass (SPEC.md 7.1)
;
; The three passes this replaces - vga_save_vram's row loop, then cur_pass_mono
; for the white outline, then cur_pass_mono again for the black body - read the
; same framebuffer byte three times and wrote it twice, each time through its
; own row walk, its own gfx_nextrow call and, for the save, the whole of
; gfx_rect_setup's generic clipping. They are the same bytes in the same order,
; and the two masks compose: (under | white) & ~black is what drawing one pass
; on top of the other always produced. So the byte is read once, banked once,
; painted once and written once.
;
; The row advance is gfx_nextrow INLINED, which is PERFORMANCE.md Part 9 Set
; 3's rule: at two framebuffer bytes a row, a near call and a ret are most of
; the loop.
;
; in:       cur_drawn_x/y; IF = 0 or the gfx lock held
; clobbers: ax, bx, cx, dx, si, di, bp, es
; -----------------------------------------------------------------------------
cur_put_mono:
    call cur_geom               ; DI = the cell's first byte, CL = its shift
    mov ch, [cur_rows]
    or ch, ch
    jz .out                     ; wholly off the bottom: nothing to bank
    mov es, [vid_seg]
    mov si, [cur_tabp]
    mov bx, [cur_sptr]          ; the live save buffer (SPEC.md 7.1.2)
    mov bp, [cs:vid_rowadd]     ; gfx_nextrow's step, in a register
.row:
    mov ax, [es:di]             ; ONE read of both bytes under the arrow...
    mov [bx], ax                ; ...banked. Both, whatever the clip said: a
                                ; read writes nothing, and a column-1 byte the
                                ; clip dropped is never drawn or put back
    mov dl, [si]                ; the white row, rotated so DL is column 0's
    xor dh, dh                  ; bits and DH column 1's - the word's own
    ror dx, cl                  ; order, so no byte is swapped (kernel
    or ax, dx                   ; hot-paths pass 1, cur_move_mono's draw)
    mov dl, [si+CUR_TABSZ]      ; ...and the black body over it, one table
    xor dh, dh                  ; along
    ror dx, cl
    not dx
    and ax, dx
    inc si
    inc bx
    inc bx                      ; CUR_SPAN a row, so cur_get_mono's walk
                                ; needs no clip of its own
    mov [es:di], al             ; ...and ONE write a byte
    cmp byte [cur_b1ok], 0      ; the second, unless the screen edge is
    je .adv                     ; between them
    mov [es:di+1], ah
.adv:
    add di, bp                  ; gfx_nextrow, inlined (SPEC.md 39.3)
    test di, [cs:vid_wrapbit]
    jz .nowrap
    add di, [cs:vid_wrapfix]
.nowrap:
    dec ch
    jnz .row
.out:
    ret

cur_get_1:
%ifdef GFX_VGA                  ; cur_put_1's reason: the planar half and its
    VIDEXTM VX_CURGET, cur_get_mono ; dispatch are a VGA kernel's alone, and
                                ; on kern_small this falls into cur_get_mono.
                                ; A packed display: the driver puts back what
                                ; its own put banked (SPEC.md 120.3.3)
%ifdef COLD_SLIDE
    jmp cur_restoreu            ; THE PLANAR HALF IS THE VGA RUNG'S (MOVABLE-
section .vga                    ; COLD-PLAN 2): VIDEXTM above is the door, and
%else                           ; a planar get is one taken jump dearer
    ; fall through to cur_restoreu
%endif

; -----------------------------------------------------------------------------
%ifdef KHP_VGASAVE
; cur_restoreu - write cur_save back under the cell cur_geom banked, four
;                planes. VRAM-direct (SPEC.md 32) - the cursor lives on the
;                screen only, and this runs from the ISR where the bb dispatch
;                must not apply.
;
; THE CELL'S OWN WALK, not vga_restore_vram's (kernel hot-paths pass 1). That
; one is a whole rect primitive - gfx_rect_setup's generic clip, a row loop of
; `rep movsb` per plane, the sub-rect and one-plane arms - and it cost 7,600
; cycles a restore on the XT's VGA, a third of every planar mouse packet. The
; cell is already clipped: [cur_rows] and the byte span (cur_vspan) are
; exactly the rect gfx_rect_setup derived from the same cell, and the buffer
; layout is the one vga_save_vram wrote - plane-major, the span's bytes a row
; - so the bytes on the glass are identical. Neither [vga_pn] nor [gfx_sub_*]
; is read or written here: the arrow is always four planes (SPEC.md 11.96.17)
; and never a sub-rect, which is what cur_rect's banking of the pair existed
; to force on the shared routine.
; in:       [cur_off], [cur_rows], [cur_cellx], [cur_b1ok] - the drawn cell's,
;           as cur_geom banked them; the GC/Sequencer in their default state
; clobbers: ax, bx, cx, dx, si, di, bp, es
%else
; cur_restoreu - write cur_save back under (cur_drawn_x, cur_drawn_y).
;                VRAM-direct (SPEC.md 32) - the cursor lives on the screen
;                only, and this runs from the ISR
;                where the bb dispatch must not apply.
; clobbers: ax, bx, cx, dx, si
%endif
; -----------------------------------------------------------------------------
cur_restoreu:
%ifdef KHP_VGASAVE
    call cur_vspan              ; BL = second byte?, BP = the row step, CH =
    jz .out                     ; the rows - none: wholly off the bottom,
                                ; nothing was saved
                                ; ES IS SPENT, NOT BANKED (kernel size pass
                                ; 20, -2 here and -2 in cur_saveu, and a push
                                ; and a pop off every planar packet): every
                                ; caller's contract already clobbers it -
                                ; cur_put_1 and cur_move_1 load it again in
                                ; cur_draw, cur_vis banks it, cur_move_mono
                                ; spends it on the 1bpp arm of the same
                                ; doors - and nothing between reads it
%else
    push es
%endif
%ifdef KHP_VGASAVE
    mov si, cur_save
    mov di, [cur_off]
    VSEG ax, VGA_SEG
    mov es, ax                  ; movsb dest = VRAM
    mov dx, VGA_SEQ
    mov ax, 0x0102              ; SEQ2: Map Mask = plane 0
.plane:
    out dx, ax
    push di
    mov cl, ch
.row:
    movsb
    or bl, bl
    jz .one
    movsb
.one:
    add di, bp
    dec cl
    jnz .row
    pop di
    shl ah, 1                   ; next plane bit
    cmp ah, 0x10
    jb .plane
    mov ah, 0x0F                ; SEQ2: Map Mask back to all planes (AL is
    out dx, ax                  ; still 2: one byte shorter than the word)
%else
    push word [vga_pn]          ; **AND THE POINTER IS ALWAYS FOUR PLANES**
    call cur_rect               ; (SPEC.md 11.96.17, 32 - cur_rect disarms the
                                ; one-plane arm, see there). vga_pn/vga_pm's own
                                ; header says an arm "cannot leak onto the
                                ; pointer, which reaches vga_restore_vram
                                ; DIRECTLY out of IRQ4, below the two routines
                                ; that disarm" - and gfx_save/gfx_restore call
                                ; cur_unlazy FIRST, above their own disarm, so
                                ; a window that promised OSAPI_SAVEU_1BPP hid
                                ; the arrow with the one-plane arm still up.
                                ; A restore seeded 0Fh does ONE pass with the
                                ; Map Mask on all four planes, so plane 0 of a
                                ; four-plane cur_save is broadcast into all of
                                ; them and the cell under the arrow comes back
                                ; black or white. Two words, at the one point
                                ; both cursor paths pass through; the mono
                                ; branch is inside vga_restore_vram, below this
    call vga_restore_vram
    pop word [vga_pn]           ; ...and the caller's arm is its own again
    pop es
%endif
%ifdef KHP_VGASAVE
.out:
%endif
    ret
section .text
%endif                          ; GFX_VGA: cur_get_1's dispatch and the restore

; -----------------------------------------------------------------------------
; cur_get_mono - put cur_put_mono's bytes back, replaying its geometry
;
; [cur_off], [cur_rows] and [cur_b1ok] are not recomputed: the
; cursor cannot have moved between the two, because every caller that moves it
; (the ISR's .redraw path) erases at the OLD position before it writes the new
; one. Recomputing would be a second answer to a question that already has one.
; clobbers: ax, cx, si, di, es
; -----------------------------------------------------------------------------
cur_get_mono:
    mov ch, [cur_rows]
    or ch, ch
    jz .out
    mov es, [vid_seg]
    mov di, [cur_off]
    mov si, [cur_sptr]
    mov bp, [cs:vid_rowadd]     ; gfx_nextrow's three words, held in the
    mov dx, [cs:vid_wrapbit]    ; registers this walk does not otherwise use
    mov bx, [cs:vid_wrapfix]    ; (kernel hot-paths pass 1)
.row:
    lodsw                       ; both bytes are always CONSUMED - the stride
    mov [es:di], al             ; is CUR_SPAN whatever the clip said - and only
    cmp byte [cur_b1ok], 0      ; the second one is conditionally written
    je .adv
    mov [es:di+1], ah
.adv:
    add di, bp                  ; gfx_nextrow, inlined
    test di, dx
    jz .nowrap
    add di, bx
.nowrap:
    dec ch
    jnz .row
.out:
    ret

%ifdef GFX_VGA                  ; the planar save and its rect: a VGA kernel's
%ifdef COLD_SLIDE                ; (and the VGA rung's, MOVABLE-COLD-PLAN 2:
section .vga                    ; cur_put_1 and cur_move_1 reach them through
%endif                          ; VIDEXTM's planar arm alone)
; -----------------------------------------------------------------------------
%ifdef KHP_VGASAVE
; cur_saveu - copy the cell cur_geom just banked into cur_save, four planes
;             through Read Map Select: cur_restoreu's twin, and its own walk
;             for the same reason (vga_save_vram's rect machinery was 5,800
;             cycles a save on the XT's VGA). The buffer is the layout
;             vga_save_vram wrote and cur_restoreu reads.
; clobbers: ax, bx, cx, dx, si, di, bp, es
%else
; cur_saveu - copy the cell under (cur_drawn_x, cur_drawn_y) into cur_save via
;             vga_save_vram. vga_save_vram clips the rect at the screen edges
;             the same way vga_restore_vram does, so partial cells stay
;             coherent - which is the whole reason these two share cur_rect.
; clobbers: ax, bx, cx, dx, di
%endif
; -----------------------------------------------------------------------------
cur_saveu:
%ifdef KHP_VGASAVE
    call cur_vspan              ; (CH = the rows, ZF = none)
    jz .out                     ; (ES spent, not banked: cur_restoreu's reason)
%else
    push es
%endif
%ifdef KHP_VGASAVE
    push ds
    pop es
    mov di, cur_save            ; movsb dest = the buffer, in kernel .bss
    mov si, [cur_off]
    push ds
    VSEG ax, VGA_SEG
    mov ds, ax                  ; movsb source = VRAM
    mov dx, VGA_GC
    mov ax, 0x0004              ; GC4: Read Map Select = plane 0
.plane:
    out dx, ax
    push si
    mov cl, ch
.row:
    movsb
    or bl, bl
    jz .one
    movsb
.one:
    add si, bp
    dec cl
    jnz .row
    pop si
    inc ah
    cmp ah, al                  ; four planes: AL is GC4's index, 4
    jb .plane
    mov ah, 0                   ; GC4 back to plane 0 (default); AL is
    out dx, ax                  ; still 4
    pop ds
%else
    push word [vga_pn]          ; four planes, cur_restoreu's reason exactly -
    call cur_rect               ; and it has to be BOTH halves or the save and
                                ; the restore disagree about the buffer
    call vga_save_vram
    pop word [vga_pn]
    pop es
%endif
%ifdef KHP_VGASAVE
.out:
%endif
    ret

%ifdef KHP_VGASAVE
; cur_vspan - how many bytes of each row the planar cell covers: the rect
; gfx_rect_setup cut from x = [cur_cellx] .. +CUR_GW-1, which is one byte when
; the cell is byte-aligned and two otherwise - unless the screen's right edge
; took the second, which is cur_geom's [cur_b1ok] answer for the same cell.
; One place for the save and the restore, because the two disagreeing by a
; byte smears the arrow (cur_rect's reason, before it).
; out: BX = 1 two bytes / 0 one, BP = ROW_BYTES less the bytes taken,
;      CH = [cur_rows] and ZF = it is 0 (wholly off the bottom: nothing to
;      walk) - the test both callers made first, written once here (the size
;      pass that turned KHP_VGASAVE on for kern_big, -6 bytes; a cell off the
;      bottom now pays the span too, which no on-screen packet does);
;      BH = 0. Preserves AX
%if CUR_GW != 8
  %error "cur_vspan assumes an 8px cell: one byte aligned, two otherwise"
%endif
cur_vspan:
    xor bx, bx                  ; BH = 0 for the subtract below: BX is the
    test byte [cur_cellx], 7    ; flag as a word, where AL/cbw made one (-3)
    jz .one                     ; aligned: x2 lands in the same byte
    mov bl, [cur_b1ok]          ; (0 or 1: cur_geom's sbb/inc)
.one:
    mov bp, ROW_BYTES - 1
    sub bp, bx
    mov ch, [cur_rows]
    or ch, ch
%else
; cur_rect - the cell the two above save and restore, as a rect. ONE place,
; because a save and a restore that disagree about it by a byte smear the
; cursor across the screen. CUR_GW/CUR_GH bound it, and the tables are cut to
; the same 8x12 - there is no larger cell left to walk by accident.
; out: AX/BX/CX/DX = x1/y1/x2/y2, ES = DS, SI = DI = cur_save, and the
;      one-plane arm DOWN ([vga_pn] = 4 planes) - EVERYTHING the save and the
;      restore set up besides banking ES and the arm, in the one routine both
;      already call (size pass 9: gfx_1bpp_off's call and the buffer setup were
;      written twice, once each side)
cur_rect:
    mov word [vga_pn], VGA_PN_FOUR  ; gfx_1bpp_off, inline (vga12.inc)
    push ds                     ; the buffer lives in kernel .bss
    pop es
    mov si, cur_save            ; the restore's source...
    mov di, si                  ; ...and the save's destination
    mov ax, [cur_cellx]         ; the CELL as cur_geom banked it: the drawn
    mov bx, [cur_celly]         ; point in the ACTIVE display's coordinates
                                ; (SPEC.md 39.15.1), off the HOT SPOT and
                                ; clamped at the display origin (7.2.2). Every
                                ; planar draw runs cur_geom first now (cur_put_1,
                                ; cur_move_1), so for a restore this is the cell
                                ; that was DRAWN - with the hot spot it was drawn
                                ; with - and for a save the one about to be.
                                ; Size pass 9: it re-derived both, twice a move
    mov cx, ax
    add cx, CUR_GW-1
    mov dx, bx
    add dx, CUR_GH-1
%endif
    ret
section .text
%endif                          ; GFX_VGA

; -----------------------------------------------------------------------------
; cur_geom - where the cursor cell is, and how much of it is on the screen
;
; out:      DI = framebuffer offset of the cell's top-left byte, CL = x & 7,
;           [cur_rows] = rows on screen (0..CUR_GH), [cur_b1ok] = may the byte
;           at DI+1 be written. The offset is BANKED in [cur_off] as well,
;           because cur_get_mono has to put back exactly the bytes
;           cur_put_mono took and re-deriving them is a second place that can
;           disagree - which, for a save-under, means the cursor smeared
;           across the screen rather than a pixel out of place.
; clobbers: AX, BX, DX, DI, CL
; -----------------------------------------------------------------------------
cur_geom:
    mov ax, [cur_drawn_y]       ; DI = rowbase(y) + x/8
%ifdef KERN_BIG
    sub ax, [vid_oy]            ; into the ACTIVE display's coordinates: this
%endif                          ; is the ONLY place a position becomes an
%ifdef KHP_VGASAVE
                                ; ADDRESS (SPEC.md 39.15.1) - the planar save
                                ; and restore read the banked cell below
                                ; rather than re-deriving
%else
                                ; ADDRESS (SPEC.md 39.15.1) - cur_rect reads
                                ; the banked cell below rather than re-deriving
%endif
    sub ax, [cur_hy]            ; ...and off the hot spot, clamped at the
    jns .yok                    ; origin, or a centred shape near the top edge
    xor ax, ax                  ; addresses the row above the framebuffer
.yok:
    mov [cur_celly], ax         ; BANKED: the bottom clip below and
                                ; cur_move_mono's row test both want the
                                ; CELL's top row, which is no longer the
                                ; pointer's y (SPEC.md 7.2.2)
    call gfx_rowbase
    mov di, ax
    mov bx, [cur_drawn_x]
%ifdef KERN_BIG
    sub bx, [vid_ox]
%endif
    sub bx, [cur_hx]
    jns .xok
    xor bx, bx
.xok:
    mov [cur_cellx], bx         ; ...and its left column, for cur_move_mono
    mov ax, bx
    mov cl, 3
    shr ax, cl
    add di, ax                  ; AX = the byte column, for the clip below
    mov cl, bl
    and cl, 7                   ; CL = shift (x & 7)

    ; --- clip the cell at the right and bottom screen edges ------------------
    ; bytes-in-row = stride - column; skip the DI+1 write that would otherwise
    ; wrap onto the next scan line. There is no DI+2: an 8px arrow spans two
    ; bytes however far it is shifted (CUR_SPAN).
    mov dx, [vid_stride]
    sub dx, ax                  ; DX = bytes available in this row (>= 1)
    cmp dx, 2                   ; CF = 1: one byte left, no DI+1 write
    sbb al, al                  ; 0FFh / 0
    inc al                      ; 0 / 1, and AX is reloaded on the next line -
    mov [cur_b1ok], al          ; no branch and one store where there were two
                                ; (kernel size pass 10: 5 bytes, and ~12 clocks
                                ; off every cursor draw)
    mov ax, [vid_ch]            ; UNSIGNED - vid_apply homes the cursor into
    sub ax, [cur_celly]         ; the new screen precisely so this cannot
                                ; borrow. rows on screen at this y (>= 1).
                                ; [cur_celly] is already this DISPLAY's and
                                ; already hot-spot-relative, so the two
                                ; corrections that used to be spelled out
                                ; here are spent above, once
    cmp ax, CUR_GH
    jbe .rows_set
    mov ax, CUR_GH
.rows_set:
    mov [cur_rows], al
    mov [cur_off], di
    ret

; -----------------------------------------------------------------------------
; The DEFERRED hide (SPEC.md 7.1.4)
;
; gfx_lock used to erase the cursor unconditionally, so the pointer was absent
; for the whole of every lock hold - and a hold that repaints a window takes a
; visible amount of time on a 4.77MHz machine. With the mouse sitting still
; that reads as the cursor blinking off and on, once per refresh, forever.
;
; So gfx_lock only PROMISES the hide, in [cur_lazy], and something has to spend
; it before any pixel is written where the cursor is. Two things do:
;
;   cur_unlazy   take it now, unconditionally. Every path that can draw
;                ANYWHERE calls this: the unclipped branch of GFXCLIP, the
;                primitives SPEC.md 11.3 keeps off the clip list, the flush,
;                the save-under, a mode change and the fsx bracket.
;   cur_lazyck   take it only if the cursor could be reached. wm_clip_set
;                calls this, because once a region is armed the clipped
;                primitives are CONFINED to it - so a cursor outside the
;                window's frame is provably safe and the hide is not owed.
;
; The default is therefore "hide", and the win is the exception: a background
; painter that arms a region away from the pointer. That is the twelve
; wm_clip_set callers - the Task Manager's refresh, the menu bar clock,
; Fractal, Bounce, every package worker - and they get it without asking.
;
; [cur_lazy] is meaningful ONLY inside a lock hold: gfx_lock sets it, gfx_unlock
; clears it, and cursor_show is owed exactly when it was spent.
; -----------------------------------------------------------------------------
cur_unlazy:
    cmp byte [cur_lazy], 0      ; one-way within a hold, so the common case
    je .out                     ; after the first call is three instructions
%ifndef NOCURDISK
    push ax                     ; **...UNLESS THIS PAINTER CANNOT REACH THE
    mov al, [sch_cur]           ; ARROW** (SPEC.md 7.4.3) - cur_lazyck's trick.
    inc al                      ; The flag is the SETTING task's slot + 1, and
    cmp al, [cur_barok]         ; it is only this painter's promise to keep if
    pop ax                      ; this is that task: another task's painter
    jne .spend                  ; (a worker's, after a tick) owes the hide
    cmp word [cur_drawn_y], MBAR_H + CUR_GH
    jae .out                    ; confined to the bar and the arrow is below
                                ; it: the promise is not owed, so the pointer
                                ; stays on the glass and the ISR goes on moving
                                ; it through the transfer. fpg_arm's own
                                ; compare and its own constant - the arrow's
                                ; cell top is [cur_drawn_y] - [cur_hy] and the
                                ; hot spot can be as low as CUR_GH (SPEC.md
                                ; 7.2.2), so this bound puts the WHOLE cell at
                                ; or below MBAR_H. Conservative costs a
                                ; redundant hide; the other way is 7.1.4's
                                ; permanent smear
.spend:
%endif
    mov byte [cur_lazy], 0
    jmp cursor_hide
.out:
    ret

; cur_lazyck - spend the deferred hide unless the ARMED REGION provably cannot
;              reach the cursor.
;
; UNDER CURFIX=1 (SPEC.md 7.1.4.4) - a default build tests the window's FRAME
; instead, through cur_lazyrect's test, the behaviour that shipped for years.
;
; THE TEST IS THE REGION, NOT THE WINDOW'S FRAME, and that distinction is the
; whole of SPEC.md 7.1.4.2. The frame is the cheaper question and it answers a
; different one: the region is the content rect minus every window ON TOP,
; so a pointer resting on the window in FRONT of the painter is outside every
; fragment while sitting squarely inside the frame. The frame test called that
; reachable and spent the hide - so a Task Manager refreshing twice a second
; behind a Control Panel blinked the arrow forever, which is 7.1.4's own
; reported defect seen one window along.
;
; The walk is not the sixteen rect tests the frame test was chosen to avoid,
; either. A background painter with nothing on top of it - the ordinary case,
; and the one the frame test was measured on - arms exactly ONE fragment, so
; this is four compares against that rect's four words where the frame test
; was four compares against a rect wm_win_rect had to build first. It costs
; more only when the region is genuinely fragmented, which is exactly when
; some of those fragments are somebody else's window and the answer is worth
; having.
;
; in:  the region is armed in wm_clip_tab / [wm_clip_n]
; out: nothing (all registers preserved)
cur_lazyck:
    cmp byte [cur_lazy], 0
    je .out
%ifdef CURFIX
    push ax                     ; IS THE HAND MOVING? (SPEC.md 7.1.4.3) If it
    mov ax, [ticks]             ; is, keeping the arrow lit is the WRONG trade:
    sub ax, [cur_mvt]           ; the ISR cannot move it under the lock either
    cmp ax, CUR_MVGRACE         ; way, so lit means the pointer sits still
    pop ax                      ; while the hand moves and then teleports -
    jbe cur_unlazy              ; which is what the region test was reported
                                ; as. Hidden, the same freeze is a blink the
                                ; eye does not track. Modular subtraction, so
                                ; the wrap is a 2-tick false "moving" per hour
                                ; and its cost is one redundant hide. `pop`
                                ; leaves the flags the `cmp` set
%endif
%ifndef CURFIX
    push ax
    push bx
    push cx
    push dx
    push si
    mov si, [wm_clipwin]
    call wm_win_rect            ; AX/BX/CX/DX = the frame, drop shadow included
%ifdef KERN_BIG
    jmp short cur_lazyrect.test ; ...and THE FRAME IS A RECTANGLE, so the test
                                ; is cur_lazyrect's, entered past its own
                                ; pushes: the frame above is the same five
                                ; words, so its pops and its tail to
                                ; cur_unlazy are this routine's too. One body
                                ; for two questions (size pass 9: +15 cycles
                                ; here for the jump, -27 there for the DI it
                                ; no longer banks)
%else
    mov si, [cur_drawn_x]       ; separated on x?  cell is [x, x+CUR_GW-1]
    sub si, [cur_hx]
    cmp si, cx
    jg .clear                   ; ...wholly right of the frame
    add si, CUR_GW-1
    cmp si, ax
    jl .clear                   ; ...wholly left of it
    mov si, [cur_drawn_y]       ; ...and the same on y
    sub si, [cur_hy]
    cmp si, dx
    jg .clear
    add si, CUR_GH-1
    cmp si, bx
    jl .clear
    pop si                      ; they overlap: the hide is owed after all
    pop dx
    pop cx
    pop bx
    pop ax
    jmp short cur_unlazy
.clear:
    jmp kret_si                 ; the same five pops and the `ret` (kernel
                                ; size pass 20, -2; a jump, ~15 clocks, on a
                                ; wm_clip_set whose region misses the arrow -
                                ; once a window paint, never per rect)
%endif
%else
    cmp word [wm_clip_n], 0
    je cur_unlazy               ; NOTHING ARMED BOUNDS NOTHING, so the hide is
                                ; owed - the safe direction, and the same
                                ; answer every unarmed painter already gets
                                ; from its own cur_unlazy. wm_clip_set only
                                ; reaches here with a region built, so this is
                                ; the contract stated rather than a live path
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov ax, [cur_drawn_x]       ; the cell, as x1/y1/x2/y2 in AX/BX/CX/DX
    sub ax, [cur_hx]            ; ...off the HOT SPOT, and deliberately NOT
                                ; clamped (SPEC.md 7.2.2): unclamped is a
                                ; superset of where the cell really is, so the
                                ; error can only ever be a redundant hide.
                                ; Forgetting it entirely is the other
                                ; direction and does not show up for weeks -
                                ; a painter told the cursor was out of reach
                                ; draws through the part of the cell that
                                ; reaches further left than this test does,
                                ; and 7.1.4's smear is permanent
    mov bx, [cur_drawn_y]
    sub bx, [cur_hy]
    mov cx, ax
    add cx, CUR_GW-1
    mov dx, bx
    add dx, CUR_GH-1
    mov si, wm_clip_tab         ; VIRTUAL rects (SPEC.md 39.14.9), and so is
    mov di, [wm_clip_n]         ; [cur_drawn_x] - the display subtraction
                                ; happens where a position becomes an ADDRESS
%ifdef KHP_VGASAVE
                                ; (cur_geom) and nowhere else, so
%else
                                ; (cur_rect, cur_geom) and nowhere else, so
%endif
                                ; the two are already in one space
.frag:                          ; OVERLAP, not containment: wm_clip_test asks
    cmp ax, [si+WCR_X2]         ; whether a whole shape fits one fragment and
    jg .next                    ; this asks whether any pixel of the cell
    cmp cx, [si+WCR_X1]         ; could be written at all
    jl .next
    cmp bx, [si+WCR_Y2]
    jg .next
    cmp dx, [si+WCR_Y1]
    jge .hit
.next:
    add si, WCR_SZ
    dec di
    jnz .frag
    pop di                      ; outside every fragment: the region cannot
    pop si                      ; reach the arrow, so it stays on screen
    pop dx
    pop cx
    pop bx
    pop ax
    ret
.hit:
    pop di                      ; a fragment covers part of the cell: owed
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    jmp cur_unlazy              ; NEAR: SPEC.md 7.4's `.lit` block put the
%endif                          ; target past short range, and this arm is
.out:                           ; CURFIX=1's, which no tier assembled
    ret

%ifdef KERN_BIG
; cur_lazyrect - spend the deferred hide unless THIS RECTANGLE provably cannot
;                reach the cursor (SPEC.md 7.1.4.5).
;
; cur_lazyck above asks the same question of the armed REGION, which is the
; right question for a painter about to draw an unknown amount somewhere inside
; its window. A BAND BLIT IS NOT THAT. gfx_blit1's caller has already decided
; every bit, so the routine knows exactly which pixels it is about to write -
; and a real-time package puts up five bands a frame, each a couple of tiles
; wide, inside a content rect that is the whole board. Asked about the region,
; the answer is "reachable" for a pointer resting anywhere on the window; asked
; about the band, it is "no" for all but the few frames the arrow is genuinely
; in the way.
;
; What that is worth is the HIDE AND THE SHOW BOTH: gfx_unlock redraws the
; arrow only when the hide was spent, and cursor_show through a planar VGA is
; 3.2 ms - 6.5% of a Dot Delirium frame, paid every frame with the pointer
; parked on the desktop, well outside the window
; (docs/reports/DOTDEL-FRAME-PROFILE-2026-09-09.md).
;
; in:  AX/BX = x1/y1 and CX/DX = x2/y2, INCLUSIVE, in the VIRTUAL coordinates
;      [cur_drawn_x] is already in (SPEC.md 39.14.9)
; out: nothing; every register preserved, which its one caller's own contract
;      ("clobbers: NOTHING") requires
;
; A SUPERSET IS THE SAFE ERROR, exactly as in cur_lazyck: the cell is taken off
; the hot spot unclamped (SPEC.md 7.2.2), so this can only ever ask about more
; screen than the arrow occupies, and the mistake it can make is a redundant
; hide. The other direction is 7.1.4's permanent smear.
cur_lazyrect:
    cmp byte [cur_lazy], 0
    je .out
    push ax                     ; AX..DX are only READ here: they are banked so
    push bx                     ; that this frame is cur_lazyck's, which joins
    push cx                     ; at .test with the window's frame in AX..DX
    push dx                     ; and owes them back. SI alone is the scratch
    push si                     ; (DI was a second one until size pass 9)
.test:
    mov si, [cur_drawn_x]
    sub si, [cur_hx]            ; SI = the cell's x1
    cmp cx, si                  ; SIGNED throughout: gfx_blit1 takes a signed
    jl .clear                   ; x and y, and the unclamped cell can be
    add si, CUR_GW-1            ; negative at the screen's top left
    cmp ax, si
    jg .clear
    mov si, [cur_drawn_y]
    sub si, [cur_hy]
    cmp dx, si
    jl .clear
    add si, CUR_GH-1
    cmp bx, si
    jg .clear
    pop si                      ; they overlap: the hide is owed after all
    pop dx
    pop cx
    pop bx
    pop ax
    jmp cur_unlazy
.clear:
    pop si                      ; the band cannot reach the arrow, so it stays
    pop dx                      ; on the glass - and gfx_unlock then owes no
    pop cx                      ; show either
    pop bx
    pop ax
.out:
    ret
%endif

; cur_lazyend - gfx_unlock, when the hide was never spent. The cursor is still
;               on screen and cursor_show must NOT run (it would bank the
;               drawn arrow as background), but the ISR refused to move it all
;               through the hold, so any motion is owed here.
;
; It saves EVERYTHING, like cursor_show and cursor_hide either side of it, and
; for the same reason (SPEC.md 7.1.4.1): it is reached from gfx_unlock, whose
; contract is "clobbers: flags" and whose callers hold long-lived state in
; registers across the call - a background task keeps its instance record in BP
; and its state block in SI for the LIFE of the task (SPEC.md 14). cur_move
; clobbers ax, bx, cx, dx, si, di, bp and es, and this pushed only the first
; two, so one mouse packet landing inside a hold whose promise SURVIVED - the
; pointer parked away from the window, which is the case the promise exists to
; serve - silently destroyed the caller's world. Bounce read [ds:bp+I_WIN] out
; of a wrecked BP, got a window record whose visible bit was clear, and took
; the blind branch for the rest of the session: the ball stepped invisibly
; while the last-drawn square sat on screen forever, and the Timer stopped
; counting the same way. Nothing faulted, nothing froze, and the task table
; showed both tasks sleeping and waking on schedule - which is what made it
; read as "a worker is broken" rather than as a register bug.
%ifdef KHP_LAZYEND
;
; THE COMMON ANSWER IS "NOT MOVED", AND IT IS ASKED BEFORE THE FRAME (kernel
; hot-paths pass 1, found by gfxcall: 498 -> ~170 cycles an unlock). None of
; the three reads needs the cli. [cur_lazy] and [cur_level] are TASK state -
; no ISR reads the one or writes the other (the ISR reads [cur_level]; only
; cursor_show/cursor_hide write it, on the task, under the lock this task
; still holds). The position compare can race a packet, and the race is the
; one the old body already had: the gfx lock is held until gfx_unlock's .rel
; store, so a packet landing after ANY check - this one, or the old one under
; cli, which ended at its popf - is refused by mou_apply and leaves the arrow
; where it is until the next packet. A packet BETWEEN the two reads below
; makes the y compare see it and takes the move. The move itself reloads the
; position under cli, so it draws the latest one.
%endif
cur_lazyend:
%ifdef KHP_LAZYEND
    mov byte [cur_lazy], 0
    cmp byte [cur_level], 0
    jl .ret                     ; hidden by refcount: nothing is on screen
    push ax                     ; the frame's first word, and the compare's
    mov ax, [mouse_x]           ; register
    cmp ax, [cur_drawn_x]
    jne .move
    mov ax, [mouse_y]
    cmp ax, [cur_drawn_y]
    jne .move
    pop ax
.ret:
    ret
.move:
%else
    push ax
%endif
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    pushf
    cli
%ifndef KHP_LAZYEND
    mov byte [cur_lazy], 0
    cmp byte [cur_level], 0
    jl .out                     ; hidden by refcount: nothing is on screen
%endif
    mov ax, [mouse_x]
    mov bx, [mouse_y]
%ifndef KHP_LAZYEND
    cmp ax, [cur_drawn_x]
    jne .move
    cmp bx, [cur_drawn_y]
    je .out
.move:
%endif
    call cur_move
    mov byte [cur_dirty], 0
%ifndef KHP_LAZYEND
.out:
%endif
    popf
    jmp kret_es

; -----------------------------------------------------------------------------
; The SHAPE (SPEC.md 7.2)
;
; A window names one of CUR_NSHAPE built-in pictures and the pointer wears it
; over that window and nowhere else. Three things make it as cheap as it is:
;
;   - every shape shares the 8x12 cell, so nothing in the draw loops changed
;     but `mov si, cur_and` becoming `mov si, [cur_tabp]` in three places;
;   - the shape lives in the SPARE HIGH BYTE of W_FLAGS, so no window record
;     grew, no template changed, and wm_create/wm_destroy already zero it -
;     which is the arrow, so the default falls out rather than being arranged;
;   - the question "which window is the pointer over" is asked on the UI TASK,
;     once per pass and only when something moved, never in the ISR.
;
; That last one is not just a cost argument. The UI task is the ONLY mutator
; of wm_zord and the window rects, so wm_hit answers from it without the gfx
; lock and without a race - which is exactly what the ISR could not do.
; -----------------------------------------------------------------------------

; cur_shape_set - wear shape AL from now on.
; in:  AL = CUR_*SH; the gfx lock held by the caller, or the arrow already
;      hidden (cur_busy_on's lock-free LIT arm)
; out: nothing (all registers preserved)
;
; The picture may only change while the cursor is OFF THE GLASS, and
; cur_unlazy is the whole of what that costs. gfx_lock merely PROMISES the
; hide (SPEC.md 7.1.4); a promise that survives would leave the old picture on
; screen with [cur_shape] naming the new one, and the move inside cur_lazyend
; would then take pass 1's background from one shape's save buffer and draw
; pass 2 from another's. Spending it here also hands cur_move_mono its
; standing precondition - within one move the shape, and so the hot spot, is
; fixed - and needs no hide/show pair of its own: gfx_unlock already owes a
; cursor_show for the hide this just took, and that show draws the new shape.
cur_shape_set:
    cmp al, [cur_shape]
    je .out                     ; the common answer, and the reason the UI
                                ; pass may call this every time it looks
    cmp al, CUR_NSHAPE
    jae .out                    ; a shape nobody ships: keep the one we have
                                ; rather than index off the end of the table
    push ax
    push bx
    call cur_unlazy
    mov [cur_shape], al
    cbw                         ; BX = shape * 2, which indexes BOTH tables -
    add ax, ax                  ; cur_shtab is a word a shape and cur_shhot is
    xchg ax, bx                 ; two bytes a shape. AL < CUR_NSHAPE (the jae
                                ; above), so `cbw` is a zero extension, and AX
                                ; is reloaded at once (kernel size pass 10: 2)
    mov ax, [bx + cur_shtab]
    mov [cur_tabp], ax
    mov ax, [bx + cur_shhot]    ; AL = hot x, AH = hot y - and each goes into
    mov [cur_hx], al            ; the LOW byte of its word: the high bytes are
    mov [cur_hy], ah            ; 0 from the initialisers below and nothing
    pop bx                      ; else ever writes either word
    pop ax
.out:
    ret

; -----------------------------------------------------------------------------
; THE CLOCK (SPEC.md 7.5)
;
; The other two shapes belong to a WINDOW and the UI task applies them; this
; one belongs to a gfx-lock HOLD, and the UI task is not running to apply
; anything - it is either the task inside the hold or it is waiting for it. So
; the hold puts the picture on itself and gfx_unlock is what takes it off, for
; fpg_finish's reason one section over (SPEC.md 12.8.3): every way out of a
; locked run of kernel code goes through that one routine, so nothing can leave
; a clock on the screen - not a forgotten bracket, not an early return, not a
; file operation that failed.
;
; The picture may only change while the cursor is OFF THE GLASS (SPEC.md 7.2.2)
; and the pointer is found in three states, not one (SPEC.md 7.5.3). DOWN, the
; swap is free: the show that puts the arrow back for the freeze (SPEC.md
; 7.4.3.1) draws whatever the shape says. LIT, there is no hide/show pair
; already happening to change it inside, so that arm BUYS one - one cell erase
; and one cell draw, once per freeze, against a freeze whose floor is FPG_WARM
; sectors of disk. That is the whole measurable cost of the feature.
; -----------------------------------------------------------------------------

; cur_busy    - slot 0x01F7, the PACKAGE's door: it must hold the lock ITSELF
; cur_busy_on - ...and the KERNEL's, inside fpg_arm, which need not (SPEC.md
;               12.8.4: the one painter in the machine that draws lock-free)
;
; in:  nothing
; out: nothing - every register preserved, and NO ANSWER (SPEC.md 7.5.4): a
;      refusal costs the caller the picture and nothing else, so there is
;      nothing for it to do with one, and Paint never read the flag that used
;      to say so
;
; THE HOLD IS THE ONLY LIFETIME A PACKAGE MAY HANG THIS ON, so the door tests
; for one OF ITS OWN: gfx_unlock is what takes the picture off, so a package
; that asked without a hold would get a clock cleared by the next unlock
; anywhere in the machine; and a package's WORKER asking under the UI task's
; hold would spend a promise that is not its own, hiding the arrow from under
; a painter mid-primitive. ONE COMPARE answers both: gfx_unlock stamps 0xFF
; into [gfx_lock_own] before it drops the flag, and no task slot is 0xFF, so
; "held" and "held by us" are the same test.
cur_busy:
    push ax
    mov al, [sch_cur]
    cmp al, [gfx_lock_own]
    je cur_busy_on.go
cur_busy_no:                    ; ...and every refusal below, and the success
    pop ax                      ; at the foot of cur_busy_on, which falls into
    ret                         ; it - one epilogue, no flag

; The arms are the states the pointer is found in (SPEC.md 7.5.3), measured
; across a mount, a directory walk and a package launch: 2 lock-free with the
; arrow LIT and tracking, 1 with the lock held and the arrow DOWN under a
; spent promise. The DOWN arm is SPEC.md 7.4.3.1 whole - put the arrow back,
; and put the promise back with it - and the clock rides inside its show.
cur_busy_on:
    push ax
.go:
    mov ax, [cur_shape]         ; AL = the shape, AH = [cur_level]: the pair
    cmp al, CUR_BUSYSH          ; is adjacent (the %error at the declaration)
    je .wornh                   ; already wearing it: .wornh, below
    mov [cur_shprev], al        ; BANK what the clock replaces (SPEC.md 7.5.2),
                                ; HERE and before the refusals: a refusal
                                ; leaves [cur_shape] alone, and [cur_shprev]
                                ; is read only while the clock IS the shape, so
                                ; a bank nothing follows is never seen. It is
                                ; the arrow, or the crosshair of the window
                                ; the pointer was over - and gfx_unlock puts
                                ; THAT back, with no pass in between to
                                ; correct it
.fresh:
    cmp byte [fsx_task], 0xFF
    jne cur_busy_no             ; an exclusive app owns every pixel of its own
                                ; raster (SPEC.md 53.6)
%ifdef KERN_BIG
    cmp byte [blk_sv], 0        ; A SAVER SESSION OWNS THE GLASS (SPEC.md
    jne cur_busy_no             ; 79.6.1) - wm_clip_set's test, for the same
%endif                          ; reason: its hide is repaid by ss_set_x
    cmp word [wm_clip_n], 0
    jne cur_busy_no             ; a clipped painter already asked cur_lazyck and
                                ; was told the pointer was out of reach, and it
                                ; would draw straight through one put up behind
                                ; its back (SPEC.md 7.1.4/7.4.2)
    cmp word [mouse_y], MBAR_H + CUR_GH
    jb cur_busy_no              ; the menu bar's own rows, which is where the
                                ; progress widget is about to draw (SPEC.md
                                ; 7.4.3) - and [mouse_y], not [cur_drawn_y],
                                ; because cursor_show draws at the live one.
                                ; NOT a corner case: picking the FIRST item of
                                ; a menu leaves the hand exactly here, and a
                                ; clock shown there would be hidden again by
                                ; fpg_arm's own bar composition an instant
                                ; later - a flash, for PERFORMANCE.md rule 2
    call cur_unlazy             ; **SPEND gfx_lock's PROMISE HERE**, above the
                                ; arm test and not inside cur_shape_set: with
                                ; the arrow still lit, the LIT arm's own hide
                                ; would be the first of TWO and the refcount
                                ; would settle at -2 - a pointer gone for the
                                ; rest of the hold and a clock that never
                                ; appears. Three instructions when there is no
                                ; promise outstanding, which is every lock-free
                                ; arm; and it decides WHICH arm is taken, which
                                ; is why the read of [cur_level] is under it
    mov al, [cur_level]
    or al, al
    jz .lit
    inc al
    jnz cur_busy_no             ; hidden MORE than once: a refcount we did not
                                ; take is not ours to undo
    cmp byte [gfx_lock_flag], 0
    je cur_busy_no              ; ...NOR ONE NOBODY OWES A SHOW FOR (SPEC.md
                                ; 7.5.3). A FREE lock means this -1 is not a
                                ; spent promise but fpg_arm's own bar-row hide
                                ; (12.8.4, repaid by fpg_finish) or a saver
                                ; session's (79.6.1, repaid by ss_set_x), and
                                ; a show here settles that debt TWICE: the
                                ; refcount ends at +1 for good and the ISR
                                ; draws over every painter from then on -
                                ; 7.1.4's permanent smear
    mov ah, 1                   ; --- DOWN: the promise goes BACK with the show
    jmp short .swap             ; (SPEC.md 7.4.3.1). "Lit and owed a hide" is
                                ; exactly what [cur_lazy] means, so every
                                ; consumer takes over unchanged. It is stored
                                ; BELOW cur_shape_set, whose own cur_unlazy
                                ; would otherwise spend it on the way past
.wornh:                         ; ALREADY WEARING IT: a package asked before it
    inc ah                      ; touched a file, or the chrome armed earlier
    jnz .yes                    ; in this hold - four instructions - UNLESS it
    jmp short .fresh            ; is WORN AND DOWN (SPEC.md 7.5.3.2): a painter
                                ; since the arm spent gfx_lock's promise, and
                                ; the disk work after it froze the clock on
                                ; the glass. That one goes back up below
                                ; exactly as a DOWN arrow does, with nothing
                                ; banked - what it replaced is banked already
.lit:
    call cursor_hide            ; --- LIT, and the arm that costs something: the
    xor ah, ah                  ; erase here and the draw below are the only
                                ; pixels this feature adds anywhere. AH = 0
                                ; leaves [cur_lazy] AS IT IS - which under
                                ; CURBAR_ON is a promise cur_unlazy KEPT, for
                                ; an arrow the bar cannot reach (SPEC.md 7.4.3)
.swap:
    mov al, CUR_BUSYSH          ; (worn and down, this is the shape it has, and
    call cur_shape_set          ; cur_shape_set's first compare returns)
    or [cur_lazy], ah
    call cursor_show
.yes:
    pop ax
    ret

; cur_shape_pass - the UI task's end-of-pass service: which window is the
;                  pointer over, and does it want a different picture?
; in:  nothing; NO lock held (this is a .yield-tail caller)
; out: nothing; every register preserved but BP, which ui_lcall spends on a
;      shape change (the one caller, ui_task's .chk_curs, loads BP itself
;      one step above and keeps nothing in it)
;
; One compare per pass when nothing moved, which is toast_pass's discipline
; and for toast_pass's reason: this runs as fast as the scheduler lets ui_task
; go round, and wm_hit is a z-order walk with a multiply per candidate.
; [cur_shchk] covers the case the position compare cannot see - the pointer
; standing still while the window under it is raised, hidden, closed or
; dragged out from under it.
; (WRITTEN IN ui_task's .chk_curs, its one call, by kernel size pass 16:
; there AX..DX are dead, so the four banks went with the call and the ret,
; and the "nothing moved" compare above the frame was the caller's too - 19
; bytes, and a cheaper pass. The banner above and the comments in ui_task's
; copy are the routine's.)

; -----------------------------------------------------------------------------
; cur_move - move the cursor to (AX, BX), writing every byte EXACTLY ONCE
;
; SPEC.md 7.1.2. A move used to be `cur_get` then `cur_put`: two walks, and
; every framebuffer byte where the old and new cells overlap was written twice
; - once with the background, once with the arrow. The glass can catch the
; value in between, and on a real Hercules that reads as the whole arrow
; washing out to white while the mouse moves (docs/FIELD-NOTES.md 6). It is
; ~6.5% of every frame, on every mouse packet.
;
; The fix is not a union walk and does NOT need a gate on how far the cursor
; moved: the two passes still walk the OLD cell and the NEW cell exactly as
; before, and each byte is written once because
;
;   pass 1 SKIPS the bytes pass 2 is going to write, and
;   pass 2 takes their background from the SAVE BUFFER rather than the screen.
;
; Cells that do not overlap degenerate to the old behaviour on their own - the
; skip never fires and the background always comes from the screen - so there
; is nothing to bound and nothing to get wrong at the extremes.
;
; Which bytes those are is decided ONCE, before either walk, from the byte-
; column difference d = newcol - oldcol and the row difference e = newtop -
; oldtop: the columns meet only for |d| <= 1, and then the rows that meet are
; one contiguous RUN, so no walk asks a per-row question (kernel hot-paths
; pass 1). And the walks carry no per-byte test: the new cell's background is
; banked straight off the screen first, pass 1 patches the run's rows of that
; bank from the old save while it restores the rest, and the draw composes
; from the bank - 19,400 -> 12,000 cycles a move on the 5150's CGA (SPEC.md
; 7.1.2 has the measurement and the proof).
;
; in:       AX = new x, BX = new y; [cur_drawn_x/y] and the banked geometry
;           still describe where the cursor IS. IF = 0 (ISR, or the gfx lock).
; clobbers: ax, bx, cx, dx, si, di, bp, es
; -----------------------------------------------------------------------------
%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; cur_move_multi - the same move, on a machine with more than one display
;
; in:       AX = new x, BX = new y, VIRTUAL; [cur_disp] and [cur_drawn_x/y]
;           still describe where the arrow IS. IF = 0.
; out:      as cur_move
; clobbers: as cur_move
;
; SPEC.md 39.15.3. cur_move_mono writes every framebuffer byte exactly once by
; walking the old cell and the new one together and taking the overlap's
; background from the save buffer (7.1.2) - and a cell straddling the seam
; would span two cards with two strides and two segments, and would need that
; loop rewritten. So it does not straddle: the arrow leaves the old display
; WHOLE and arrives on the new one WHOLE, one cell in flight at a time.
;
; Same display, which is nearly every packet, is the fused pass unchanged -
; made current first, because the display live when the ISR fires is whatever
; the last primitive left (39.15.2).
; -----------------------------------------------------------------------------
cur_move_multi:
    push cx
    push dx
    mov dh, [vid_cur]           ; the display to come back to...
    mov dl, [cur_disp]          ; ...and the one the arrow is on - in DL, so
    mov [cur_dprev], dh         ; that an `xchg ax, dx` hands it to
    push ax                     ; vid_ctx_act below (kernel size pass 20)
    call vid_disp_of            ; AL = the display the NEW position is on
    mov cl, al
    pop ax
    cmp cl, dl
    jne .jump

    xchg ax, dx                 ; --- same display: the fused pass ----------
    call vid_ctx_act            ; AL = the arrow's display, and AX back after
    xchg ax, dx                 ; (vid_ctx_act keeps both): -2, and a push
    call cur_move_1             ; and a pop fewer a packet
    jmp short .out

.jump:                          ; --- erase whole, then draw whole ----------
    mov [cur_drawn_x], ax       ; the new position FIRST: cur_get_1 reads the
    mov [cur_drawn_y], bx       ; OLD cell out of cur_geom's bank, not these
    push cx                     ; (size pass 9: AX/BX need no banking)
    mov al, dl
    call vid_ctx_act
    call cur_get_1              ; the arrow leaves the display it was on...
    pop cx
    mov [cur_disp], cl
    mov al, cl
    call vid_ctx_act
    call cur_put_1              ; ...and arrives on the one it crossed onto
.out:
    mov al, [cur_dprev]
    call vid_ctx_act
    pop dx
    pop cx
    ret
%endif

cur_move:
%ifdef KERN_BIG
    cmp byte [vid_ndisp], 1
    ja cur_move_multi           ; SPEC.md 39.15.3: it does not straddle
%endif
cur_move_1:
    CURLOG 'm'                  ; ...from HERE (cur_drawn is still the old one)
%ifdef GFX_VGA                  ; cur_put_1's reason: kern_small falls straight
    VIDEXTM VX_CURMOVE, cur_move_mono, pad ; into cur_move_mono, every move a
                                ; compare and a taken jump cheaper. A packed
                                ; display: AX/BX = the new position, the
                                ; driver restores, stores, saves and draws
    mov [cur_drawn_x], ax       ; planar: the save is four planes through Read
    mov [cur_drawn_y], bx       ; Map Select and cannot take a background from
    call cur_restoreu           ; a buffer, so it stays erase-then-draw. The
                                ; NEW position is stored first: the restore
                                ; reads the OLD cell out of cur_geom's bank
                                ; ([cur_cellx/y]), not out of these, so AX/BX
                                ; need no banking across it (size pass 9)
    CURLOG 'M'                  ; ...to HERE
    call cur_geom               ; ...and the new cell's geometry, which the
    call cur_saveu              ; save and the draw both read (see cur_put_1)
    jmp cur_draw
%endif

cur_move_mono:
    mov [cur_drawn_x], ax       ; the NEW position, FIRST: nothing below reads
    mov [cur_drawn_y], bx       ; these before cur_geom does, and AX/BX then
                                ; need no bank across the one below (kernel
                                ; size pass 18: a push and a pop each fewer,
                                ; -4 bytes and ~30 clocks a packet)
    ; --- bank the OLD geometry, which cur_geom is about to overwrite ---------
    ; [cur_cellx]/[cur_celly] and NOT [cur_drawn_x/y]: with a hot spot the two
    ; differ, and everything below is about where the CELL is (SPEC.md 7.2.2).
    ; A shape may only change while the cursor is hidden, so both cells here
    ; are the same shape's and the row test stays an honest subtraction.
    push ds                     ; cur_off, cur_rows, cur_b1ok, cur_cellx and
    pop es                      ; cur_celly -> mv_ooff..mv_oy, one block (the
    mov si, cur_off             ; %error beside mv_ooff pins the layout). DF
    mov di, mv_ooff             ; is clear on every path here - the ISR's own
    mov cx, 4                   ; cld, and this file's other string reads
    rep movsw                   ; already assume it from task code
    mov ax, [cur_sptr]          ; the buffer holding the OLD background...
    mov [mv_osave], ax
    neg ax                      ; ...and the other one takes the new, so the
    add ax, cur_save            ; old can be read while the new is filled.
    add ax, cur_savex           ; [cur_sptr] is only ever one of the two, so
    mov [mv_nsave], ax          ; the other is their sum less it: no compare
    mov [cur_sptr], ax          ; and no branch
    call cur_geom               ; DI = the new cell's first byte, CL = its
                                ; shift, and [cur_off], [cur_rows],
                                ; [cur_b1ok], [cur_cellx/y] - all NEW now
    push cx                     ; the shift, for the draw at the bottom

    ; --- the new cell's background, off the screen ---------------------------
    ; Every byte under the new cell is its background already EXCEPT where the
    ; old arrow still stands, and those bytes are exactly the overlap, whose
    ; background is in the old save: pass 1 below patches them in as it walks
    ; the old cell. So this walk tests nothing. Both bytes of a row are read
    ; and banked whatever the clip said: a read writes nothing, and a
    ; column-1 byte the clip dropped is never drawn or put back (cur_b1ok
    ; gates both).
    mov es, [vid_seg]
    mov bp, [cs:vid_rowadd]     ; gfx_nextrow's step, held in a register
    mov ch, [cur_rows]
    or ch, ch
    jz .meet                    ; wholly off the bottom: nothing to bank
    mov bx, [mv_nsave]
    mov dx, [cs:vid_wrapbit]    ; this walk has the registers to hold all
    mov si, [cs:vid_wrapfix]    ; three of the row step's words
.bgrow:
    mov ax, [es:di]
    mov [bx], ax
    inc bx
    inc bx
    add di, bp                  ; gfx_nextrow, inlined (SPEC.md 39.3)
    test di, dx
    jz .bgnw
    add di, si
.bgnw:
    dec ch
    jnz .bgrow

    ; --- WHERE THE TWO CELLS MEET, decided once for the whole move -----------
    ; Two numbers say it: d = newcol - oldcol in bytes, and e = newtop - oldtop
    ; in rows. The columns meet only for d = -1, 0 or +1 (an 8px arrow spans
    ; two bytes, CUR_SPAN), and then the rows that meet are ONE CONTIGUOUS
    ; RUN, old rows [i_lo, i_lo + n) - so "is this row covered" is a range
    ; and never a per-row search.
    ;
    ; BH carries pass 1's answers. Bits 2-3: what an old row the new cell
    ; does not reach writes - column 0, and column 1 if the old clip kept it.
    ; Bits 0-1: what a covered row writes. There old column j IS new column
    ; j-d, which the draw writes, so it is skipped exactly when that new
    ; column exists. Bits 4-5 say how a covered row's saved bytes become the
    ; new background: 01 both (d = 0), 00 old column 0 as new column 1
    ; (d = -1), 11 old column 1 as new column 0 (d = +1) - two bits so that
    ; one  and its PARITY flag tell the three apart.
.meet:
    mov ax, [cur_cellx]         ; d = newcol - oldcol
    mov dx, [mv_d]              ; (the OLD cell x, as banked above)
    mov cl, 3
    shr ax, cl
    shr dx, cl
    sub ax, dx
    mov bl, [mv_ob1ok]          ; 0 or 1: the old cell's column 1 on screen
    shl bl, 1                   ; ...as bit 1
    mov bh, bl
    inc bh                      ; an uncovered old row, into bits 2-3 (`inc`:
                                ; BL is even, so it is the `or 1` it was, a
                                ; byte and a clock less - kernel size pass 18)
    shl bh, 1
    shl bh, 1
    inc ax                      ; d + 1: 0, 1 or 2 for the three that meet,
    cmp ax, 2                   ; and anything else - a negative d included,
    ja .nocov                   ; unsigned - is columns that never do
    dec al
    jz .kzero
    jns .kplus
    mov al, [cur_b1ok]          ; d = -1: old column 0 is new column 1, drawn
    xor al, 1                   ; only if the new clip kept it; old column 1
    or bl, al                   ; is new column 2, never drawn
    or bh, bl
    jmp short .krow
.kplus:
    or bl, bl                   ; d = +1: old column 1 is new column 0 - and if
    jz .nocov                   ; the old clip dropped it there is no overlap
    or bh, 0x21                 ; at all; old column 0 is new column -1. Bits
                                ; 4-5 = 11 with .kzero's 0x10, which it falls
.kzero:                         ; into
    or bh, 0x10                 ; d = 0: both columns, and a covered row
.krow:                          ; writes neither
    mov si, [cur_celly]         ; e = newtop - oldtop, the NEW cell's top row
    sub si, [mv_oy]             ; and not the pointer's y (SPEC.md 7.2.2)
    xor dx, dx                  ; r_lo = max(0, -e), in NEW rows...
    mov ax, si
    neg ax
    jle .rlo
    xchg ax, dx
.rlo:
    mov al, [mv_orows]          ; ...and r_hi = min(new rows, old rows - e),
    cbw                         ; signed: a cell far below is a negative
    sub ax, si                  ; reach and an empty run
    mov cl, [cur_rows]          ; CX = the new rows: CH is ALREADY 0, the
                                ; background walk's count run out (or never
                                ; started, `or ch, ch` having said 0) and
                                ; nothing since writing it (kernel size pass
                                ; 18: its `xor ch, ch` went, -2)
    cmp ax, cx
    jle .rhi
    xchg ax, cx
.rhi:
    sub ax, dx                  ; n = r_hi - r_lo
    jg .cov
.nocov:
    xor ax, ax                  ; no run: the skip never fires, nothing is
.cov:                           ; patched, the screen was the background
    add dx, si                  ; DH:DL = i_lo (r_lo + e, the run in OLD rows)
    mov dh, dl                  ; and n
    mov dl, al
    mov ax, [mv_nsave]          ; BP = the NEW save's row for old row i, which
    sub ax, si                  ; is i - e: nsave - 2e at i = 0. Out of range
    sub ax, si                  ; except inside the run, the only place it is
    xchg ax, bp                 ; used (the walk below steps by [vid_rowadd])

    ; --- pass 1: the old background back, except where the draw will write --
    mov ch, [mv_orows]
    or ch, ch
    jz .draw
    mov di, [mv_ooff]
    mov si, [mv_osave]
    xor bl, bl                  ; BL = the old row
.p1row:
    lodsw                       ; AL/AH = the two saved bytes; the stride is
                                ; CUR_SPAN whatever the clip said
    mov cl, bl
    sub cl, dh                  ; unsigned: a row above the run is huge
    cmp cl, dl
    mov cl, bh                  ; (MOV writes no flag)
    jae .p1unc
    test cl, 0x30               ; --- covered: the patch ---
    jz .pminus
    jpe .pplus                  ; both of bits 4-5 (even parity): d = +1
    mov [ds:bp], ax             ; d = 0: both saved bytes
    jmp short .p1w
.pplus:
    mov [ds:bp], ah             ; d = +1: old column 1 is new column 0
    jmp short .p1w
.pminus:
    mov [ds:bp+1], al           ; d = -1: old column 0 is new column 1
    jmp short .p1w
.p1unc:
    shr cl, 1
    shr cl, 1                   ; not covered: bits 2-3
.p1w:
    shr cl, 1
    jnc .p1b
    mov [es:di], al
.p1b:
    shr cl, 1
    jnc .p1n
    mov [es:di+1], ah
.p1n:
    inc bx                      ; the old row (BL never carries: <= CUR_GH)
    inc bp
    inc bp
    add di, [cs:vid_rowadd]     ; gfx_nextrow, inlined (SPEC.md 39.3)
    test di, [cs:vid_wrapbit]
    jz .p1nw
    add di, [cs:vid_wrapfix]
.p1nw:
    dec ch
    jnz .p1row

    ; --- the draw: the arrow over the banked background, ONE write a byte ----
.draw:
    pop cx                      ; CL = the shift
    mov ch, [cur_rows]
    or ch, ch
    jz .out
    mov bp, [cs:vid_rowadd]
    mov di, [cur_off]
    mov si, [cur_tabp]
    mov bx, [mv_nsave]
.drow:
    mov dl, [si]                ; the white row...
    xor dh, dh
    ror dx, cl                  ; ...rotated: DL = column 0's bits, DH = column
                                ; 1's - little-endian, the order the word
                                ; below is in, so no byte swap anywhere
    mov ax, [bx]                ; the background, both bytes
    or ax, dx                   ; white outline...
    mov dl, [si+CUR_TABSZ]      ; ...and the black body, one table along
    xor dh, dh
    ror dx, cl
    not dx
    and ax, dx                  ; ...over it
    inc si
    inc bx
    inc bx
    mov [es:di], al             ; ONE write a byte
    cmp byte [cur_b1ok], 0      ; the second, unless the screen edge is
    je .dadv                    ; between them
    mov [es:di+1], ah
.dadv:
    add di, bp
    test di, [cs:vid_wrapbit]
    jz .dnw
    add di, [cs:vid_wrapfix]
.dnw:
    dec ch
    jnz .drow
.out:
    ret

%ifdef GFX_VGA                  ; ...and the PLANAR draw, whose only callers are
                                ; the two planar arms above (kernel size pass 13)
%ifdef COLD_SLIDE                ; - so it is the VGA rung's (MOVABLE-COLD-PLAN 2)
section .vga
%endif
; -----------------------------------------------------------------------------
; cur_draw - paint the arrow at (cur_drawn_x, cur_drawn_y) on a PLANAR screen:
;            ONE masked store a byte. The Bit Mask carries the live shape's
;            white row, shifted across the cell's two VRAM bytes, and the CPU
;            data is white & ~black with Set/Reset off, so outline pixels land
;            15 and body pixels 0; a read of each target byte loads the
;            latches before the masked write. Leaves the GC in the default
;            state (SPEC 1 rule 7).
;            Internal; caller guarantees IF=0 and default GC state on entry.
; clobbers: ax, bx, cx, dx, si, di, bp, es
; -----------------------------------------------------------------------------
cur_draw:
    mov di, [cur_off]           ; DI = the top-left byte, CL = shift - cur_geom
    mov cl, [cur_cellx]         ; ran before the save (cur_put_1, cur_move_1),
    and cl, 7                   ; which spent both registers - and
    mov ch, [cur_rows]          ; [cur_rows]/[cur_b1ok] = how much is on screen
    or ch, ch
    jz .done                    ; wholly off the bottom
    mov es, [vid_seg]
    mov si, [cur_tabp]
    mov dx, VGA_GC              ; the INDEX port: index and data go as one word
.row:
    xor ax, ax                  ; AX = white: every pixel the arrow touches,
    mov ah, [si]                ; widened from the byte the table stores...
    xor bx, bx                  ; ...and BX = the black body inside it
    mov bh, [si+CUR_TABSZ]
    inc si
    not bx
    and bx, ax                  ; BX = white & ~black = the pixels that go WHITE
    shr ax, cl                  ; AX = the Bit Mask, shifted into place
    shr bx, cl                  ; BX = the plane data, likewise
    mov bp, ax                  ; bank it: AX is the port register

    or ah, ah                   ; --- byte 0 ---
    jz .b1
    mov al, 8                   ; GC8 = Bit Mask = this byte's arrow bits
    out dx, ax
    mov al, [es:di]             ; the READ is the latch load; its value is
    mov al, bh                  ; discarded, and the byte written in its place
    mov [es:di], al             ; carries BOTH colours at once
.b1:
    mov ax, bp
    or al, al                   ; --- byte 1 ---
    jz .next
    cmp byte [cur_b1ok], 0      ; clipped off the right screen edge?
    je .next
    mov ah, al
    mov al, 8
    out dx, ax
    mov al, [es:di+1]           ; latch load, as above
    mov al, bl
    mov [es:di+1], al
.next:
    add di, ROW_BYTES
    dec ch
    jnz .row
    mov ax, 0xFF08              ; GC8 back to all bits (SPEC.md 1 rule 7)
    out dx, ax
.done:
    ret
section .text
%ifdef COLD_SLIDE
    nop                         ; PARITY, never executed (it follows the `ret`
%endif                          ; above cur_draw): kern_small's reason below,
                                ; the body having left `.text` for the rung
%else
    nop                         ; PARITY, never executed (kernel size pass 13):
                                ; cur_draw's odd 105 would put sch_isr and
                                ; sch_switch at an odd shift on kern_small
%endif                          ; GFX_VGA: cur_draw

; -----------------------------------------------------------------------------
; cursor bitmap - classic Mac arrow, hot spot (0,0), black body 11 rows tall
; with a 1px white outline. cur_and is the white mask (outline + fill),
; cur_data the black body inside it. MSB = leftmost pixel.
;
; ONE list, expanded TWICE. Both tables come out of CUR_ARROW, which carries
; each row's white and black words side by side and emits whichever the pass
; wants - because the invariant the drawing code now depends on is a statement
; about the PAIR, and a pair split across two tables thirty lines apart is a
; pair nobody checks. Three facts are accumulated and asserted below: the
; widest bit set anywhere (CUR_GW), the last row that sets one (CUR_GH), and
; that every black bit is also a white one. All three fail silently otherwise
; - a wider arrow loses its right-hand column on the two mono adapters, a
; taller one leaves its bottom rows on screen for the rest of the session, and
; an escaped black bit simply does not get drawn on VGA - and none of them
; shows up anywhere but on the glass.
;
; cur_bits and cur_hi are accumulated from the WHITE rows alone, which the
; subset assertion is what licenses: a black bit can neither be wider nor
; lower than the white bit that must accompany it.
; -----------------------------------------------------------------------------
%assign cur_bits 0              ; every bit any WHITE row sets, ORed together
%assign cur_hi   0              ; ...and one past the last one that sets any
%macro CUR_ROW 2                ; white row, black row
  %if cur_tab == 0
    db (%1) >> 8                ; the low byte is what CUR_SHAPE_END forbids
    %assign cur_bits cur_bits | (%1)
    %if (%1) != 0
      %if cur_row_i + 1 > cur_hi
        %assign cur_hi cur_row_i + 1
      %endif
    %endif
    ; ...and the third fact, which only the PLANAR draw needs: every black bit
    ; must also be a white one. cur_draw writes both colours in ONE masked
    ; store now - Bit Mask = the white row, plane data = white & ~black - so a
    ; black pixel outside its white row would be masked off and simply not
    ; drawn, where the old two-pass draw painted it in a pass of its own.
    ; It is checked HERE because here is the only place both rows are in view.
    %if ((%2) & ~(%1)) & 0xFFFF
      %error "mouse: a black cursor row escapes its white row - cur_draw's fused write would drop those pixels"
    %endif
  %else
    db (%2) >> 8
  %endif
  %assign cur_row_i cur_row_i + 1
%endmacro

; white (outline + fill)        black (the body)
%macro CUR_ARROW 0
    CUR_ROW 0xE000,             0x8000      ; ***.....  #.......
    CUR_ROW 0xF000,             0xC000      ; ****....  ##......
    CUR_ROW 0xF800,             0xE000      ; *****...  ###.....
    CUR_ROW 0xFC00,             0xF000      ; ******..  ####....
    CUR_ROW 0xFE00,             0xF800      ; *******.  #####...
    CUR_ROW 0xFF00,             0xFC00      ; ********  ######..
    CUR_ROW 0xFF00,             0xFE00      ; ********  #######.
    CUR_ROW 0xFF00,             0xF800      ; ********  #####...
    CUR_ROW 0xFE00,             0xD800      ; *******.  ##.##...
    CUR_ROW 0xFE00,             0x8C00      ; *******.  #...##..
    CUR_ROW 0xDE00,             0x0C00      ; **.****.  ....##..
    CUR_ROW 0x1E00,             0x0000      ; ...****.  ........
%endmacro

; The crosshair (SPEC.md 7.2), hot spot at its centre. A 1px cross dilated by
; a pixel is a 3px white bar with the black cross inside it - the same
; outline-and-body construction the arrow uses, and the only one that reads on
; both a white desktop and a black sky. It is 8x11 inside the arrow's own
; 8x12 cell, which is the whole reason it costs the drawing code nothing:
; CUR_GW/CUR_GH/CUR_SPAN are what every walk in this file is bounded by, and a
; shape that needed a bigger cell would give SPEC.md 7.1's third-byte and
; row-count savings back on EVERY lock hold in the machine, for every app.
; The gap in the horizontal stroke must fall on the SAME column as the
; vertical one - both are the hot spot, (CUR_XHX, CUR_XHY), and drawn a column
; apart the cross reads as broken rather than as aiming at anything. Nothing
; can assert that: it is a statement about which column means the hot spot,
; and the tables do not know. Look at it.
%macro CUR_CROSS 0
    CUR_ROW 0x3800,             0x1000      ; ..***...  ...#....
    CUR_ROW 0x3800,             0x1000
    CUR_ROW 0x3800,             0x1000
    CUR_ROW 0x3800,             0x1000
    CUR_ROW 0xFF00,             0x0000      ; ********  ........
    CUR_ROW 0xFF00,             0xEF00      ; ********  ###.####
    CUR_ROW 0xFF00,             0x0000      ; ********  ........
    CUR_ROW 0x3800,             0x1000
    CUR_ROW 0x3800,             0x1000
    CUR_ROW 0x3800,             0x1000
    CUR_ROW 0x3800,             0x1000
    CUR_ROW 0x0000,             0x0000      ; CUR_GH is 12 and the cross is 11
%endmacro

; The clock (SPEC.md 7.5), hot spot at the hands' own pivot. THE MACHINE IS
; BUSY, and the picture is a WATCH FACE rather than an hourglass: a round
; silhouette with a black bezel, a white face inside it, and NOTHING WRITTEN
; OUTSIDE THE CIRCLE. That last clause is the whole point. An hourglass's
; widest rows are its CAPS, which span the cell, so a white rim around one is
; a solid tile by construction - and a tile stamps a white square onto the 50%
; dither desktop that reads as a hole punched in it wherever the pointer
; stops. A circle has no corners to stamp.
;
; It is SELF-CONTRASTING, which is what replaces the rim the other two shapes
; are built with: on a white window the bezel and the hands read, and on a
; dark one the bezel disappears into the ground and the white FACE reads - the
; same clock either way, and no ground it can vanish into. The twelve pixels
; round the dial's corners are left transparent - with the four empty rows
; below it, forty-four of the cell's ninety-six - and the table is still 24
; bytes.
;
; It is also CHEAPER TO DRAW than the arrow, where the tile it replaces was
; dearer: cur_draw skips a framebuffer byte whose shifted white row is empty,
; and a sparse mask has more of them - 13.50 bytes a draw against the arrow's
; 19.75 and the old tile's 20.62 (SPEC.md 7.5.4).
;
; THE HANDS MUST MEET. The vertical stroke and the horizontal one share the
; pixel at (CUR_BHX, CUR_BHY), which is the pivot and the hot spot both;
; drawn a pixel apart they read as two scratches rather than as a clock.
; Nothing can assert that - it is a statement about which pixel means the
; centre, and the table does not know. Look at it.
;
; It is DELIBERATELY STILL. SPEC.md 7.1.4.3 refuses a lit-but-frozen ARROW and
; the field called that one a stutter - but the reason is that a still arrow
; is a LIE about responsiveness, and a clock that is not counting is the truth
; this shape exists to tell. That is the whole of why it may sit where the
; arrow may not.
%macro CUR_BUSY 0                  ; DIAL - A clock face - round silhouette, so there are no corners at all
    CUR_ROW 0x3C00,             0x3C00      ; ..####..  the bezel
    CUR_ROW 0x7E00,             0x4200      ; .#****#.
    CUR_ROW 0xFF00,             0x9100      ; #**#***#  the minute hand
    CUR_ROW 0xFF00,             0x9100      ; #**#***#
    CUR_ROW 0xFF00,             0x9D00      ; #**###*#  the hour hand
    CUR_ROW 0xFF00,             0x8100      ; #******#
    CUR_ROW 0x7E00,             0x4200      ; .#****#.
    CUR_ROW 0x3C00,             0x3C00      ; ..####..  the bezel
    CUR_ROW 0x0000,             0x0000      ; ........
    CUR_ROW 0x0000,             0x0000      ; ........
    CUR_ROW 0x0000,             0x0000      ; ........
    CUR_ROW 0x0000,             0x0000      ; ........
%endmacro

; --- the shape table (SPEC.md 7.2) -------------------------------------------
; One entry per shape, each a white table immediately followed by its black
; one, so [cur_tabp] points at the white table and [si+CUR_TABSZ] still reads
; the black row - the idiom every draw loop here already uses, unchanged.
;
; CUR_SHAPE_END asserts the SAME three facts per shape that the arrow alone
; used to assert: the widest bit set, the last row that sets one, and that
; every black bit is also a white one (that last inside CUR_ROW). All three
; fail silently - a wider shape loses its right-hand column on the two mono
; adapters, a taller one leaves its bottom rows on screen for the rest of the
; session, and an escaped black bit is simply not drawn on VGA - so a shape
; added here is checked at assembly time or it is not checked at all.
%macro CUR_SHAPE_END 1
  %if cur_hi > CUR_GH
    %error %strcat("mouse: cursor shape ", %1, " is taller than CUR_GH")
  %endif
  %if (cur_bits & ((1 << (16 - CUR_GW)) - 1)) != 0
    %error %strcat("mouse: cursor shape ", %1, " is wider than CUR_GW")
  %endif
%endmacro

%assign cur_bits 0
%assign cur_hi   0
%assign cur_tab   0
%assign cur_row_i 0
cur_shapes:
cur_and:                        ; white: the body dilated by 1px, right and down
    CUR_ARROW
%assign cur_tab   1
%assign cur_row_i 0
cur_data:                       ; black: the arrow body itself
    CUR_ARROW
cur_tabend:
CUR_SHAPE_END "arrow"

%assign cur_bits 0
%assign cur_hi   0
%assign cur_tab   0
%assign cur_row_i 0
cur_cross_and:
    CUR_CROSS
%assign cur_tab   1
%assign cur_row_i 0
cur_cross_data:
    CUR_CROSS
CUR_SHAPE_END "crosshair"

%assign cur_bits 0
%assign cur_hi   0
%assign cur_tab   0
%assign cur_row_i 0
cur_busy_and:
    CUR_BUSY
%assign cur_tab   1
%assign cur_row_i 0
cur_busy_data:
    CUR_BUSY
CUR_SHAPE_END "clock"

; --- the hot spot per shape, in the same order (SPEC.md 7.2) -----------------
; Two bytes a shape: the pixel inside the cell that sits under the pointer.
; The arrow's is (0,0), which is what every walk in this file assumed for
%ifdef KHP_VGASAVE
; years - cur_geom subtracts it now, and clamps the result at the
%else
; years - cur_geom and cur_rect subtract it now, and clamp the result at the
%endif
; screen origin rather than clipping the cell (SPEC.md 7.2.2).
cur_shtab   dw cur_and,       cur_cross_and,   cur_busy_and
cur_shhot   db 0, 0,          CUR_XHX, CUR_XHY, CUR_BHX, CUR_BHY

; --- what the drawing code above claims about those tables -------------------
%if cur_data - cur_and != CUR_TABSZ
  %error "mouse: cur_data must sit exactly one table past cur_and - cur_put_mono reads the black row at [si+CUR_TABSZ]"
%endif
%if cur_tabend - cur_data != CUR_TABSZ
  %error "mouse: a cursor table is not CUR_GH rows of one byte"
%endif
%if cur_cross_data - cur_cross_and != CUR_TABSZ
  %error "mouse: a shape's black table must sit exactly one table past its white one"
%endif
%if cur_busy_data - cur_busy_and != CUR_TABSZ
  %error "mouse: a shape's black table must sit exactly one table past its white one"
%endif
%if (cur_shhot - cur_shtab) != CUR_NSHAPE * 2
  %error "mouse: cur_shtab does not carry one entry per CUR_NSHAPE"
%endif

; -----------------------------------------------------------------------------
; module state (small - stays inline)
; -----------------------------------------------------------------------------
mouse_x     dw SCREEN_W/2       ; public: cursor position, 0..[vid_wm1]
mouse_y     dw SCREEN_H/2       ; public: 0..[vid_hm1]
mouse_btn   db 0                ; public: bit 0 = left, bit 1 = right
%if mouse_y - mouse_x != 2
  %error "mouse_x and mouse_y are no longer an adjacent pair - viddet.inc's vid_apply homes the pointer with one stosw pair over both"
%endif

%ifdef CURFIX
cur_mvt     dw 0                ; [ticks] at the last movement packet (SPEC.md
                                ; 7.1.4.3). In .text with a real initialiser
                                ; for cur_sptr's reason below - and 0 is the
                                ; right one either way: it reads as "moved at
                                ; tick 0", so a machine that has never seen a
                                ; packet is STILL, which is what it is
%endif

cur_sptr    dw cur_save         ; -> whichever save buffer is live. In .text
                                ; with a REAL initialiser, not .bss: .bss
                                ; arrives zeroed (kernel.asm - NASM pads the
                                ; gap to OVL_START), and 0 here is a pointer
                                ; at the API jump table
cur_tabp    dw cur_and          ; -> the live shape's white table (SPEC.md
                                ; 7.2). In .text with a real initialiser, for
                                ; cur_sptr's reason above: -f bin zeroes
                                ; nothing and 0 here is the API jump table.
                                ; The three draw loops read it instead of
                                ; naming cur_and, and that is the WHOLE of
                                ; what changing the picture costs
cur_hx      dw 0                ; ...and its hot spot: the pixel inside the
cur_hy      dw 0                ; cell that sits under the pointer. WORDS
                                ; rather than the bytes the table stores,
                                ; because all three readers subtract them from
                                ; a position and the two that matter have no
                                ; scratch register left to widen a byte in
cur_shape   db CUR_ARROWSH      ; which shape that is - compared per UI pass,
                                ; so the swap is what is rare, not the check
cur_level   db -1               ; refcount; < 0 = hidden (boot state)
%if cur_level - cur_shape != 1
  %error "cur_shape/cur_level must stay adjacent: cur_busy_on reads the pair as ONE word (AL = shape, AH = level)"
%endif
cur_shprev  db CUR_ARROWSH      ; ...and what it was before the clock went
                                ; on (SPEC.md 7.5) - MEANINGFUL ONLY WHILE
                                ; [cur_shape] IS THE CLOCK: cur_busy_on banks
                                ; it before deciding whether to put the clock
                                ; up at all. ONE BYTE rather than
                                ; letting gfx_unlock restore the arrow and
                                ; posting [cur_shchk] for the UI pass to
                                ; correct: over a window that named a shape
                                ; that is arrow-then-crosshair one pass later,
                                ; which is PERFORMANCE.md Part 1 rule 2 with
                                ; the pointer itself as the double draw
cur_shchk   db 0                ; "the window under the pointer may have
                                ; changed without the pointer moving": a
                                ; raise, a hide, a destroy or a drag. One
                                ; byte, the [fm_fchk] shape (SPEC.md 22.8)
%ifdef KERN_BIG
cur_hovw    dw 0                ; the window the HOVER EDGE last answered
                                ; (SPEC.md 11.103.7), 0 = none or a chooser
                                ; up. Only ever compared and passed through
                                ; dkd_hover's tests, never trusted, so a
                                ; record that died since is harmless
%endif
%ifndef NOCURDISK
cur_barok   db 0                ; **THE PAINTER ON TASK (this - 1) IS CONFINED
                                ; TO THE MENU BAR** (SPEC.md 7.4.3): the
                                ; setting task's slot + 1, 0 = nobody, because
                                ; fpg_busy sets it with the lock free and a
                                ; tick can hand the glass to a worker whose
                                ; painter is NOT confined. fprog sets it
                                ; across every one of its own draws, because
                                ; everything that module draws is inside the
                                ; bar's rows - and the composition it starts
                                ; with, menu_draw_bar, is what actually took
                                ; the arrow off the glass: it is unclipped, so
                                ; GFXCLIP's cur_unlazy hid the pointer for the
                                ; whole freeze before fpg_paint was even
                                ; reached. .text with a real initialiser, for
                                ; cur_inxfer's reason below
cur_inxfer   db 0                ; **THE CPU IS INSIDE AN int 13h** (SPEC.md
                                ; 7.4): dsk_xfer brackets the instruction
                                ; itself with this, so the ISR may move the
                                ; arrow through a disk transfer that would
                                ; otherwise freeze it. .text with a real
                                ; initialiser, like cur_disp below and for its
                                ; reason - IRQ4 reads it from the moment the
                                ; mouse is hooked, so its 0 is stated where it
                                ; is read (a .bss byte would be the load's 0 too)
%endif
cur_dirty   db 0                ; set when the ISR could not move the cursor
cur_drawn_x dw 0                ; where the cursor pixels actually are, in
cur_drawn_y dw 0                ; VIRTUAL coordinates (SPEC.md 39.15) - the
                                ; same space as mouse_x/mouse_y, so every
                                ; comparison in this file is between two
%ifdef KHP_VGASAVE
                                ; positions of the same kind. cur_geom is
                                ; the only place that turns one into an
                                ; ADDRESS, and the only one that subtracts a
                                ; display's origin.
%else
                                ; positions of the same kind. cur_rect and
                                ; cur_geom are the only two places that turn
                                ; one into an ADDRESS, and the only two that
                                ; subtract a display's origin.
%endif
                                ; (valid only while cur_level >= 0)
%ifdef KERN_BIG
cur_disp    db 0                ; which display the arrow is ON, and cur_dprev
cur_dprev   db 0                ; the one to put back afterwards (39.15.2).
                                ; .text with real initialisers, like cur_sptr
                                ; above and for its reason: -f bin zeroes
                                ; nothing, and a garbage display index indexes
                                ; past vid_ctx
%endif

mou_old_off dw 0, 0             ; the vectors we displaced, per port row
mou_old_seg dw 0, 0
; The decoder, PER PORT ROW (stride 2, so [bx+...] indexes it directly - the
; odd byte of each pair holds that row's mou_b0, below). The two ports
; decode independently, which is what stops either one corrupting the other's
; packets or resetting the other's run (SPEC.md 9.5).
mou_phase   db 0,0,0,0          ; packet state: 0 idle, 1 got b0, 2 got b1,
                                ; 3 packet complete and a wheel mouse's
                                ; optional FOURTH byte may follow (SPEC.md
                                ; 9.5.4). 3 behaves as 0 for every other
                                ; purpose - mou_newround still zeroes it
mou_b0      equ mou_phase + 1   ; packet byte 0: 1 LB RB Y7 Y6 X7 X6. These
                                ; arrays are indexed by the port's WORD row
                                ; (BX = 0 or 2), so a byte array uses bytes 0
                                ; and 2 and leaves 1 and 3 idle: b0 lives in
                                ; mou_phase's (size pass 9). mou_newround's
                                ; zeroing of mou_phase clears it too, which is
                                ; harmless - b0 means nothing below phase 1
mou_b1      equ mou_masks + 1   ; packet byte 1: X low 6 bits - in the HIGH
                                ; bytes of mou_masks' words, which every
                                ; reader takes as a BYTE (`mov cl, [bx +
                                ; mou_masks]`) and so never sees: the same
                                ; word-row trick as mou_b0, one table along
                                ; (size pass 9)
mou_evrec   times 8 db 0        ; scratch event record for evq_push (ISR only).
                                ; ABOVE the published block on purpose - it is
                                ; scratch, not state, and it used to sit in
                                ; the middle of what SPEC.md 9.4.2 publishes

; --- the published diagnostic block (SPEC.md 9.4.2) --------------------------
; Everything from mou_run to mou_dstamp is one contiguous span that a test
; package finds through the debug registry at 0060:000E (DBG_TAG_MOUSE,
; SPEC.md 57). The offsets are asserted at the bottom of this file, because a
; reordering here would silently republish the block as a different thing and
; the reader has no way to notice.
mou_dbg_blk:
    dw 0x4F4D                   ; 'MO' - the magic, dsk_dbg_blk's 0x4444 idiom
    dw mou_bases                ; -> the probed bases, 2 words, 0 = no UART
    dw mou_run                  ; -> the state span below
mou_dbg_cur:
    dw mouse_x                  ; -> the CURSOR: mouse_x, mouse_y, mouse_btn.
                                ; APPENDED, so every offset above is unmoved
                                ; and an older reader is unaffected.
                                ;
                                ; It is here for the HARNESS rather than for
                                ; the field (SPEC.md 9.4.3): MartyPC's mouse is
                                ; relative, so a scripted click can only be
                                ; aimed by dead reckoning from an edge clamp,
                                ; and every accumulated packet that the guest
                                ; rounded or dropped moves the target. Reading
                                ; where the cursor ACTUALLY is closes the loop:
                                ; the driver reads, computes the exact delta,
                                ; sends it and re-reads.
                                ;
                                ; This is deliberately NOT a way to place the
                                ; cursor. Nothing here is writable by the
                                ; harness in any meaningful sense - a poke to
                                ; mouse_x would skip the UART, mou_isr and the
                                ; packet decoder, which is exactly the path a
                                ; scripted test exists to exercise. The packet
                                ; still does all the work; this only says where
                                ; it landed
mou_dbg_p2:
    dw mou_p2                   ; -> the PS/2 mouse's 7-byte span (SPEC.md
                                ; 9.4.4). APPENDED, and APPENDED MEANS LAST:
                                ; the first draft of this put it in front of
                                ; the word above, which moved the one thing in
                                ; the block that a HOST tool reads by a
                                ; hard-coded offset - tools/os88mouse.py's
                                ; blk+6 - and turned every scripted click into
                                ; a read of two unrelated bytes. The two %errors
                                ; below are what stops that being found again
                                ; by a harness that has quietly stopped working

; --- ...and the WORD POSITIONS, which are as readable-by-offset as the span --
%if mou_dbg_cur - mou_dbg_blk != 6
  %error "mouse: SPEC.md 9.4.3 block - the cursor word moved (os88mouse.py)"
%endif
%if mou_dbg_p2 - mou_dbg_blk != 8
  %error "mouse: SPEC.md 9.4.4 block - the PS/2 word is not the fifth"
%endif

mou_run     db 0,0,0,0          ; clean packets in a row on this port

mou_port    db 0                ; the mouse's row, settled by [mou_need] clean
                                ; packets and never moved again (SPEC.md 9.5).
                                ; A row index (0, 2), not a COM number - or
                                ; MOU_P2ROW = 4, which is no serial row at all
                                ; and means the PS/2 mouse won (SPEC.md 9.9.4)
mou_need    db 1,0,1,0          ; the run a port must manage to be believed:
                                ; 1 where the probe found one port, MOU_LOCKN
                                ; where it found two - and 1 again on the one
                                ; port whose identify burst named it the only
                                ; mouse-shaped one (SPEC.md 9.4.1). PER PORT,
                                ; stride 2 like the decoder state above

; --- the identify burst, per port (SPEC.md 9.4.1) ----------------------------
; Banked by mou_idbyte inside mouse_init's drain window and spent once by
; mou_idjudge. All of it is dead for the life of the machine afterwards.
mou_idn     db 0,0,0,0          ; bytes seen in the window (saturating at 0FFh:
                                ; a wrap would let a stream pass MOU_IDMAX)
mou_idb0    db 0,0,0,0          ; the FIRST of them - rule 2 is this byte
mou_idlast  dw 0, 0             ; [ticks] at the last one, for the quiet test
mou_ident   db 0,0,0,0          ; this port answered like a mouse. DIAGNOSTIC,
                                ; and deliberately kept: nothing reads it, the
                                ; two consequences hanging off [mou_idany] and
                                ; mou_idjudge's own CL/CH instead - but this
                                ; feature can only be confirmed on real iron
                                ; (QEMU's msmouse ignores DTR entirely), and
                                ; per-port "who answered" is the one thing a
                                ; field peek needs that the rest cannot say
mou_idany   db 0                ; ...and at least one did, which is what the
                                ; recovery cycle stands down on
mou_seen    db 0                ; a complete packet has arrived this session;
                                ; set by the ISR, read by mou_hotplug, and
                                ; never cleared - proof the mouse exists
mou_hpst    db 0                ; hot-plug poller state: 0 waiting out the
                                ; interval, 1 DTR/RTS held low, 2 stood down
                                ; for good (the ports lost their contest),
                                ; 3 waiting like 0 and HAS dropped at least
                                ; once - so >=1 is "the poller fired", which is
                                ; 9.4.2's field reading in one peek
mou_hpt     dw 0                ; the ONE tick stamp the poller measures from:
                                ; kmain's desktop frame, then each drop and
                                ; each raise. The raise tick is also the drain
                                ; ceiling's reference (SPEC.md 9.4.8)
mou_drain   db 0                ; ISR discards RX while set (armed by a
mou_dstamp  dw 0                ; hot-plug raise; expires MOU_DRAINT later)
mou_line    db 0                ; the 8259 bit of the line the WINNING packets
                                ; came in on, banked by MOU_SETTLE_STORES beside
                                ; [mou_seen]. 0x10 = IRQ4, 0x08 = IRQ3, 0 =
                                ; not settled. Published because a machine
                                ; whose mouse is at 2F8 on IRQ4 (SPEC.md
                                ; 9.5.2.1) is otherwise indistinguishable from
                                ; an ordinary one, and only on real iron
; --- ...and here the published span ENDS. Scratch below it ------------------
mou_splt    db 0                ; the elapsed tick the loading screen was last
                                ; notched at, in whichever of mouse_init's two
                                ; waits is running (SPEC.md 15.3.3). Scratch,
                                ; and deliberately below the published span:
                                ; a byte inside it moves 9.4.2's offsets and
                                ; the four %errors there are what say so
mou_lfired  db 0                ; the line CURRENTLY being serviced, stamped by
                                ; the ISR entry. Live for the length of one
                                ; interrupt, meaningless outside it, and so not
                                ; state anyone off-machine should read
mou_ptr     db 0                ; A POINTING DEVICE HAS PROVEN ITSELF, whichever
                                ; backend it was (SPEC.md 9.6.6). NOT the same
                                ; question as [mou_seen], which is "the serial
                                ; CONTEST is settled and this is the winning
                                ; port" - a distinction with no difference for
                                ; as long as serial was the only backend, and
                                ; the reason the keyboard mouse stayed switched
                                ; on next to a working PS/2 one. Set beside
                                ; [mou_seen] by MOU_SETTLE_STORES (every
                                ; backend's settle) and by vmm_boot_x's copy;
                                ; never cleared. BELOW
                                ; the published span on purpose: 9.4.2's block
                                ; is read by offset off a floppy and nothing
                                ; may be inserted into it

; --- the PS/2 mouse, and the span SPEC.md 9.4.4 publishes --------------------
mou_p2      db 0                ; a PS/2 mouse answered and is LIVE. Cleared
                                ; again by mou_p2_off if a serial port wins
mou_p2st    db 0                ; ...and how far mou_p2_init's handshake got,
                                ; which is what separates "this machine has no
                                ; auxiliary port" from "it has one with nothing
                                ; plugged in": 0 the tier or the 8042 refused
                                ; it outright, 2 no aux port, 4/5/6 the device
                                ; did not answer its reset, 8 int 74h is ours,
                                ; 9 live (SPEC.md 9.9.1). It is the STEP and
                                ; not a flag: mou_p2_off clears [mou_p2] and
                                ; leaves this alone, because the vector is
                                ; still owed back
mou_p2id    db 0                ; the device ID it answered the reset with - 0
                                ; is a plain mouse. Banked and published, never
                                ; tested: a wheel mouse in its 3-byte boot mode
                                ; is exactly the mouse this decoder wants
mou_p2ph    db 0                ; packet state: 0 idle, 1 got b0, 2 got b1,
                                ; 3 a wheel mouse's Z byte owed (SPEC.md 9.9.8)
mou_p2b0    db 0                ; byte 0: YV XV YS XS 1 MB RB LB
mou_p2b1    db 0                ; byte 1: the X magnitude
mou_p2cmd0  db 0                ; the 8042's command byte as the BIOS left it,
                                ; bit 4 clear and bit 5 (the aux clock) forced
                                ; SET: what mou_p2_off puts back. The failure
                                ; paths put back mou_p2cmdr below instead. The
                                ; BIOS's own value is what
                                ; which no reading of this source can supply
; --- ...and here THAT span ends. Scratch below it ---------------------------
mou_p2cmdr  db 0                ; ...and the RAW one, bit 4 alone cleared: what
                                ; the FAILURE paths put back (SPEC.md 9.9.7).
                                ; Below the guarded span on purpose - 9.4.4's
                                ; block is an ABI sysbench reads
%ifdef KERN_BIG                 ; ...and this one really is the code's, so it
mou_p2old   dw 0, 0             ; goes with it: int 74h's old vector, restored
mou_p2m1    db 0                ; ...as is the master 8259's mask as
                                ; mou_p2_init found it, so .quit can put IRQ1
                                ; back without disturbing the cascade bit the
                                ; success path clears in the same byte.
                                ; INPUTCHK reads it at mou_p2 + 12 on a disk
                                ; in the field (apps/inputchk/kbd.inc's
                                ; KBO_P2M1, tests/unit/t_inputchk.py), so
                                ; nothing goes between it and mou_p2cmdr
%ifndef KERN_MEGA
mou_p2bio   db 0                ; the 8086 PS/2's mouse, through its ROM -
                                ; and [mou_p2bah] FOLLOWS IT: MOUDIAG reads
                                ; the pair as one word
                                ; (SPEC.md 9.9.10): 0 not this machine, 1
                                ; live, 2 retired by mou_p2_off, 80h no
                                ; pointing device in the equipment word,
                                ; 81h-83h the C205/C207/C200 call that
                                ; failed...
mou_p2bah   db 0                ; ...and the AH it failed with. Below
                                ; mou_p2m1, never above it (see there)
%endif
%endif
                                ; (mouse_unhook restores the vector)


%ifdef MOU_DIAG                 ; --- MOUDIAG=1 only (SPEC.md 9.9.6) ----------
                                ; BELOW the published span deliberately: a knob
                                ; kernel is bound by the segment alone, so
                                ; these cost a shipped machine nothing, and
                                ; putting them above would move every offset
                                ; SPEC.md 9.4.2 asserts and silently misread
                                ; tests/sysbench on the one build that has them
mou_p2aux   db 0xEE             ; what step 2 concluded: E0 is "0xA8 took, so
                                ; there is an auxiliary port", E1 is "it did
                                ; not", and EE - the initial value - is "the
                                ; command byte never came back", so the
                                ; question was never put at all (SPEC.md
                                ; 9.9.1). 0xA9 is NOT asked: this controller
                                ; would not answer it, and bit 5 says the same
                                ; thing off a read that had to happen anyway
mou_p2irq   dw 0                ; times int 74h has been entered AT ALL - the
                                ; one fact that separates a handshake that
                                ; failed from a line that never fires
mou_p2pkt   dw 0                ; ...and complete three-byte packets decoded
mou_p2sub   db 0                ; WHICH CALL of step 2 was in flight: 1 the
                                ; 0xA8 write, 2 the 0xA9 write, 3 its read, 4
                                ; the command-byte re-read's write, 5 its read,
                                ; 6 past it. [mou_p2st] says which STEP and
                                ; four of step 2's calls fail the same way
mou_p2sta   db 0                ; ...and the 8042 status at the moment .fail
                                ; was taken
mou_p2pre   db 0                ; the status before 0xA8...
mou_p2cm1   db 0                ; the command byte re-read in the fallback
mou_p2lb0   db 0                ; the last byte 0 accepted, so a stream that
                                ; arrives but never syncs is visible as bytes
%endif                          ; with bit 3 clear rather than as silence

; --- what SPEC.md 9.4.2 says the published block IS --------------------------
; A test package reads these by offset, off a floppy, on a machine with no
; debugger. Every one of them is a number some reader will print as a
; different quantity if it moves, and NASM cannot see any of that - so the
; layout is asserted here rather than trusted to declaration order.
%define MOUDBG(x) ((x) - mou_run)
%if MOUDBG(mou_port)   != 4  || MOUDBG(mou_need)   != 5
  %error "mouse: SPEC.md 9.4.2 block - mou_port/mou_need moved"
%endif
%if MOUDBG(mou_idn)    != 9  || MOUDBG(mou_idb0)   != 13
  %error "mouse: SPEC.md 9.4.2 block - mou_idn/mou_idb0 moved"
%endif
%if MOUDBG(mou_idlast) != 17 || MOUDBG(mou_ident)  != 21
  %error "mouse: SPEC.md 9.4.2 block - mou_idlast/mou_ident moved"
%endif
%if MOUDBG(mou_idany)  != 25 || MOUDBG(mou_seen)   != 26
  %error "mouse: SPEC.md 9.4.2 block - mou_idany/mou_seen moved (and mou_settle writes the PAIR as one word, SPEC.md 9.5.1)"
%endif
%if MOUDBG(mou_hpst)   != 27 || MOUDBG(mou_hpt)    != 28
  %error "mouse: SPEC.md 9.4.2 block - mou_hpst/mou_hpt moved"
%endif
%if MOUDBG(mou_drain)  != 30 || MOUDBG(mou_dstamp) != 31
  %error "mouse: SPEC.md 9.4.2 block - mou_drain/mou_dstamp moved"
%endif
%if MOUDBG(mou_line)   != 33
  %error "mouse: SPEC.md 9.4.2 block - mou_line moved"
%endif

%ifdef MOU_DIAG
; SPEC.md 9.4.6's two words, and the ONLY state that knob adds: everything else
; on its table is already banked per port by mou_idbyte and is dead for the life
; of the machine (9.4.1). [ticks] at the close is what nothing keeps.
;
; BELOW the assertions, and that is where the first draft did NOT put them: a
; knob's two words inside 9.4.2's contiguous span shifted mou_idany and every
; member after it, and all four %errors fired at once. Which is the assertions
; doing exactly what their own comment promises - a reordering here republishes
; the block as a different thing and the reader is a program on a floppy.
mdg_open    dw 0                ; [ticks] when the identify window opened
mdg_used    dw 0                ; ...and how many it spent, against MOU_IDWIN
mdg_nlive   dw 0                ; [ticks] when spl_step RAISED the screen - only
                                ; a loader-less boot has one, and n0 minus this
                                ; is the chrome the hard-disk path draws INSIDE
                                ; the frame the bar first shows (SPEC.md 9.4.6.2)
mdg_n0      dw 0                ; ...and kmain's three notches (SPEC.md 9.4.6.1):
mdg_n1      dw 0                ; [ticks] at the frame the bar shows 0%, at 6%
mdg_n2      dw 0                ; and at 12%. n1-n0 IS mouse_init and n2-n1 is
                                ; desk_init's floppy probe, so one screenshot
                                ; says whether a stall is the phase we think
%endif

; --- ...and what SPEC.md 9.4.4 says the PS/2 span is ------------------------
; Seven bytes, read by the same reader through the fifth word of the block
; above, and asserted here for the identical reason: nothing in NASM notices a
; member that moved, and the program that reads it is on a floppy.
%define MOUP2(x) ((x) - mou_p2)
%if MOUP2(mou_p2st) != 1 || MOUP2(mou_p2id)   != 2
  %error "mouse: SPEC.md 9.4.4 block - mou_p2st/mou_p2id moved"
%endif
%if MOUP2(mou_p2ph) != 3 || MOUP2(mou_p2b0)   != 4
  %error "mouse: SPEC.md 9.4.4 block - mou_p2ph/mou_p2b0 moved"
%endif
%if MOUP2(mou_p2b1) != 5 || MOUP2(mou_p2cmd0) != 6
  %error "mouse: SPEC.md 9.4.4 block - mou_p2b1/mou_p2cmd0 moved"
%endif

section .bss
cur_save    resb CUR_SAVE_SZ    ; save-under: CUR_SPAN bytes x CUR_GH rows,
                                ; x four planes on VGA
%ifndef GFX_VGA
cur_savex   resb CUR_SPAN * CUR_GH  ; ...and its twin. A MOVE reads one while
                                ; it fills the other (SPEC.md 7.1.2); 24 bytes,
                                ; and the pointer swap means nothing is copied
%else
cur_savex   equ cur_save + CUR_SPAN * CUR_GH    ; ...and on a build WITH a VGA
                                ; renderer the twin is the SECOND plane's
                                ; quarter of cur_save itself. Only the 1bpp
                                ; path ever names cur_savex (cur_move_mono's
                                ; flip), and a 1bpp save is one plane - 24 of
                                ; the 96 bytes - so the other 72 lie idle on
                                ; every mono display. The planar path uses all
                                ; 96 only while the arrow is ON a planar
                                ; display, and the two never overlap in time:
                                ; cur_move_multi takes the arrow off the old
                                ; display (restoring from its save) before it
                                ; draws it on the new one (saving into its
                                ; own). Size pass 9: 24 bytes of .bss
%if CUR_SAVE_SZ < 2 * CUR_SPAN * CUR_GH
  %error "cur_savex is carved out of cur_save on a VGA build - cur_save must hold two 1bpp saves"
%endif
%endif
%ifdef GFXAUDIT
CURLOG_N    equ 64              ; a log that STOPS when full, for the
CURLOG_SZ   equ 6               ; sessions where the question is "which draw
                                ; had no erase".
                                ;
                                ; IN .lowbss AND NOT HERE, which is the second
                                ; half of the sentence this used to carry. A
                                ; knob kernel is not bound by KERN_BUDGET
                                ; (kernel.asm guard 1) - true, and it says
                                ; nothing about guard 2, the 64KB SEGMENT,
                                ; which nobody can raise and which .bss spends.
                                ; 386 bytes of log is a third of what the
                                ; shipped kernel has left there, and adding it
                                ; to .text+.bss is what put `make GFXAUDIT=1`
                                ; 189 bytes over the segment. .lowbss costs the
                                ; segment nothing (SPEC.md 2.1), is not zeroed
                                ; either way so the log behaves identically,
                                ; and os88sym.linear already answers LOW_SEG
                                ; for it, so tools/os88snap.py and the CURLOG
                                ; readers need no change.
section .lowbss
cur_log_i   resw 1              ; write cursor, in BYTES
cur_log     resb CURLOG_N*CURLOG_SZ
section .bss
%endif
%ifndef NO_MOUPRIV
section .lowbss
resb (2 - (($-$$) % 2)) % 2     ; even, so SP is even across the swap. `alignb`
                                ; spelled out - NASM refuses the macro form
                                ; against this nobits section (sch_stacks'
                                ; declaration carries the same note)
%ifdef VID_ROWTAB_MOU
vid_rowtab  resw VID_ROWTAB     ; viddet.inc's row table, declared HERE so the
                                ; stack below runs on into it on a packed
                                ; display (MOU_PSTK's note)
%endif
mou_pstack  resb MOU_PSTK       ; the mouse ISR's own stack (MOUPRIV_ENTER).
                                ; .lowbss and not .bss: SS is LOW_SEG for every
                                ; task and the swap moves SP alone
%if ((mou_pstack - $$) % 2) || (MOU_PSTK % 2)
  %error "mou_pstack must be WORD-aligned with an EVEN size: the ISR runs on it with SP = mou_pstack + MOU_PSTK, so either odd puts every push on an odd address. The pad above is what guarantees it"
%endif
%ifdef VID_ROWTAB_MOU
%if mou_pstack - vid_rowtab != VID_ROWTAB * 2
  %error "vid_rowtab must lie directly under mou_pstack: a packed display's arrow runs on into it (SPEC.md 120.3.3)"
%endif
%endif
section .bss
mou_psave   resw 1              ; the task's SP across it, reached through CS at
                                ; entry because DS is not ours yet
mou_pss     resw 1              ; ...and its SS (SPEC.md 9.10.1)
%endif
%ifdef KERN_BIG
mou_whl     resw 1              ; the WHEEL, notches owed, signed, positive
                                ; toward the user (SPEC.md 10.4): a LEVEL that
                                ; every backend ADDS to and ui_task takes with
                                ; one xchg, so a spin is one scroll however fast
                                ; it comes and can never flood the event ring
%endif
%ifndef KERN_SMALL
mou_rx      resw 1              ; raw dx and dy summed since the last
mou_ry      resw 1              ; OSAPI_MOUSE_REL (SPEC.md 9.14): signed,
                                ; unclamped, unscaled, wrapping at 16 bits
%endif
cur_lazy    resb 1              ; gfx_lock deferred the hide (SPEC.md 7.1.4):
                                ; the arrow is still on screen this hold
cur_off     resw 1              ; cur_geom's answers, banked for cur_get_mono:
cur_rows    resb 1              ; the cell's top-left framebuffer byte, the
cur_b1ok    resb 1              ; rows of it on screen, and whether the DI+1
                                ; byte of each row is still inside the row
cur_cellx   resw 1              ; ...and where the CELL is, display-local and
cur_celly   resw 1              ; hot-spot-relative (SPEC.md 7.2.2). Banked
                                ; for the same reason the three above are:
                                ; cur_move_mono asks about it three times and
                                ; two derivations of a save-under's geometry
                                ; are two chances to disagree by a byte

absolute gfx_u                  ; ...and cur_move_mono's working set is a
                                ; member of vga12.inc's PRIMITIVE UNION (size
                                ; pass 9). cur_move runs from the mouse ISR and
                                ; kbm_move only with the gfx lock FREE (or, in
                                ; the ISR, held by the task parked in int 13h,
                                ; SPEC.md 7.4), and
                                ; from gfx_unlock's cur_lazyend after every
                                ; primitive of the hold has returned - so it is
                                ; never inside one of the union's five, which is
                                ; the invariant the cursor ALREADY leans on for
                                ; the rect block (cur_saveu -> vga_save_vram ->
                                ; gfx_rect_setup). Every member below is written
                                ; at the top of each move before it is read
mv_ooff     resw 1              ; cur_move's banked OLD geometry: framebuffer
mv_orows    resb 1              ; offset, rows, right-byte clip, cell column
mv_ob1ok    resb 1              ; (then the delta - see mv_d) and top row. THE
mv_d        resw 1              ; ORDER IS cur_off..cur_celly's, word for word:
mv_oy       resw 1              ; cur_move_mono banks all five with one rep
                                ; movsw (size pass 9). mv_d is the old CELL x
                                ; as copied, which the move shifts down to its
                                ; byte column beside the new one's to get d
%if mv_orows - mv_ooff != cur_rows - cur_off || mv_ob1ok - mv_ooff != cur_b1ok - cur_off || mv_d - mv_ooff != cur_cellx - cur_off || mv_oy - mv_ooff != cur_celly - cur_off || mv_oy - mv_ooff != 6
  %error "mv_ooff..mv_oy must mirror cur_off..cur_celly exactly: cur_move_mono banks them with one 4-word rep movsw"
%endif
mv_osave    resw 1              ; -> the buffer holding the old background...
mv_nsave    resw 1              ; ...and the one taking the new
gfx_u_mv:
%if gfx_u_mv - gfx_u > gfx_u_end - gfx_u
  %error "cur_move_mono's working set no longer fits the primitive union - raise GFX_U_FLOOR in vga12.inc"
%endif
section .text
