; =============================================================================
; os8088 - clock.inc
;
; The system clock (SPEC.md 37): one date + time of day for the whole
; system, seeded from the hardware RTC when the machine has one and advanced
; from the PIT afterwards. Prefix clk_ - the built-in Clock APP (SPEC.md 14)
; is unrelated and keeps its own app_clk_ names and its own per-instance
; stopwatch state.
;
; ONLY THE UI TASK writes the fields - clk_tick from its loop, clk_fld_adj
; from a Control Panel click, both on task 0. Readers are not so confined:
; menu_draw_bar reaches clk_fmt from wm_paint_all, which a DYING BACKGROUND
; TASK runs inside wm_destroy (SPEC.md 29.4), so a reader can be pre-empted
; mid-format while the UI task carries a second. Hence the two rules of
; SPEC.md 37: every write that carries (clk_inc_sec, clk_fld_adj) mutates
; under pushf/cli, and every reader takes a clk_snapshot copy under the same
; guard and formats from that. Nothing in an ISR touches any of it - the
; clock is derived from [ticks], which the PIT hook already owns (SPEC.md 8).
;
; The one BIOS caller is clk_rtc_write, and it is NOT IN THIS FILE and does
; NOT run outside the gfx lock. SPEC.md 37.94 moved it into CTRL.DRV
; (kernel/clockw.inc) and its only caller is cp_flush_close_x, which runs WITH
; the lock held; ui.inc no longer drains [clk_dirty] at all. The byte itself
; stays resident: clk_fld_adj sets it and cp_flush_close_x spends it at the
; panel's close. clockw.inc's own banner has the live version -
; "BIOS FROM HERE IS FINE" - and states the reason: SPEC.md 31.1's "must not
; call BIOS" binds cp_paint and cp_onclick, which are page callbacks, and
; teardown is not one. (Three sentences describing the replaced design stood
; here for several releases, contradicted by the file that replaced them.)
;
; THE RTC IS A LADDER (SPEC.md 37.90). int 1Ah AH=02h..05h is the LAST rung,
; not the only one: an XT BIOS implements AH=00h/01h and nothing else, so on
; a 5150 with a clock card the BIOS knows nothing about a clock that is
; sitting right there - and a BIOS that implements the two READ functions
; may still iret out of the two WRITE ones, which is a clock you can read
; and never set. So clk_probe walks four rungs and clk_rtc_write dispatches
; on which one answered.
; =============================================================================

; --- THE SIX PORT HELPERS, ASSEMBLED TWICE (SPEC.md 37.94) -----------------
; The boot overlay READS the clock and CTRL.DRV WRITES it, and these six are the
; port helpers both halves share. They were resident for that, far-called from
; both address spaces - 110 bytes of every machine's RAM, for code that runs at
; boot and while the Control Panel closes. They are a copy in each image now:
; `clk_*` below in `.ovl`, `clkw_*` in clockw.inc, near-called in both (kernel
; size pass 9; LAST-DROP-BYTES 7.7.3, which priced it). The BODIES are these
; macros and only the bodies: each copy writes its own LABEL in its own file,
; so tools/os88ovlchk.py's label map sees both, and its near/far checks cover
; them as they cover any other `.ovl` or `.modu` routine.
;
; clk_at_get: AL = CMOS index 00h..3Fh, IF = 0 already -> AL = the byte; every
;   other register preserved. Index write and data read back to back, bit 7 set
;   (NMI masked) - SPEC.md 37.90's pairing rule.
%macro CLK_AT_GET_BODY 0
    or al, 0x80
    out CLK_AT_IDX, al          ; E6 70 - the immediate port form: no DX
    jmp short $+2               ; I/O settling
    in al, CLK_AT_DAT
    ret
%endmacro
; clk_at_done: park the index at 0Dh (read-only) with NMI back on; preserves all
%macro CLK_AT_DONE_BODY 0
    push ax
    pushf
    cli
    mov al, 0x0D                ; read-only, and bit 7 clear = NMI enabled
    out CLK_AT_IDX, al
    jmp short $+2
    in al, CLK_AT_DAT           ; a write to 70h must always be followed by
    popf                        ; an access of 71h, and soon (PS/2 TR)
    pop ax
    ret
%endmacro
; clk_ns_put: AL = MM58167 register 00h..1Fh, AH = the value; preserves all.
; The base whole, the index into DL: AL <= 1Fh, so DL <= 0DFh and no carry.
; On CLK_T_NSX the register number goes to the latch at the base and the
; value through base + 1 (SPEC.md 37.90.2) - ASTCLOCK's indexed type.
%macro CLK_NS_PUT_BODY 0
    push ax
    push dx
    mov dx, CLK_XT_BASE
    cmp byte [clk_tier], CLK_T_NSX
    je %%ix
    add dl, al
    jmp short %%put
%%ix:
    out dx, al                  ; the register number into the latch...
    inc dx                      ; ...and the value through the data port
%%put:
    mov al, ah
    out dx, al
    pop dx
    pop ax
    ret
%endmacro
; clk_rp_get: AL = RP5C01 port 00h..0Fh -> AL = the digit (D0-D3; the rest
; floats). Preserves every other register. On CLK_T_RPX the register number,
; bit 7 set as ASTCLOCK sets it, goes to the latch at the base and the digit
; comes back through base + 1 (SPEC.md 37.90.2)
%macro CLK_RP_GET_BODY 0
    push dx
    mov dx, CLK_XT_BASE
    cmp byte [clk_tier], CLK_T_RPX
    jne %%d
    or al, 0x80
    out dx, al
    inc dx
    jmp short %%in
%%d:
    add dl, al
%%in:
    in al, dx
    and al, 0x0F
    pop dx
    ret
%endmacro
; clk_tobcd: AL = 0..99 -> AL = packed BCD; clobbers AH
%macro CLK_TOBCD_BODY 0
    push cx
    aam                         ; AH = tens, AL = ones
    mov cl, 4
    shl ah, cl
    or al, ah
    pop cx
    ret
%endmacro
; clk_ns_stamp: AX = the year, DL = the month -> the two year bytes (0Ah is
; ASTCLOCK's, 0Eh 86Box's), the month shadow and 0Bh's magic written back to
; the card; preserves all. %1 = this copy's ns_put. THE MONTH SHADOW IS
; BINARY, as ASTCLOCK writes it (SPEC.md 37.90.1): GLaTICK writes BCD, but
; binary 0Ah..0Ch sorts below BCD 10h..12h, so its "saved > current" test
; stays right either way - whereas a BCD 10h..12h is 16..18 to ASTCLOCK and
; costs that machine a year at its next boot. The year is
; SUBTRACTED FIRST, THEN CLAMPED: the borrow is the "before CLK_YMIN" test and
; is exact for any 16-bit input, and the clamp happens before the card is
; written. AH carries the year byte into BOTH writes because ns_put banks AX.
%macro CLK_NS_STAMP_BODY 1
    push ax
    push dx
    pushf
    cli                         ; every other 2C0h burst runs guarded
    sub ax, CLK_YMIN
    jnc %%ylo
    xor ax, ax
%%ylo:
    cmp ax, CLK_YMAX - CLK_YMIN
    jbe %%yok
    mov al, CLK_YMAX - CLK_YMIN
%%yok:
    mov ah, al
    mov al, CLK_NS_YRA
    call %1
    mov al, CLK_NS_YRB
    call %1
    mov ah, dl                  ; binary, not BCD - see the banner
    mov al, CLK_NS_LMON
    call %1
    mov ax, (CLK_NS_MAGIC << 8) | CLK_NS_OK     ; one store, not two
    call %1
    popf
    pop dx
    pop ax
    ret
%endmacro

; --- the no-RTC fallback: 4 July 2026, 00:00:00 (SPEC.md 37) ----------------
CLK_DEF_Y   equ 2026
CLK_DEF_M   equ 7
CLK_DEF_D   equ 4

CLK_YMIN    equ 1980            ; the year range the Date/Time page allows;
CLK_YMAX    equ 2099            ; also the range the leap rule below is exact
                                ; over (see clk_mlen)
CLK_TMUL    equ 1167            ; clk_tick's tick-to-second ratio: CLK_TDIV /
CLK_TDIV    equ 21247           ; CLK_TMUL = 18.206512 against the PIT's
                                ; 18.206482 Hz (SPEC.md 37, Advancing)

; --- month names (data, .text) ----------------------------------------------
; One 3-char cell per month, indexed by (month-1)*3. The same table serves
; clk_fmt and the Date/Time page's month field.
;
; THE MONTH LENGTHS ARE NOT A TABLE any more: a `clk_mdays db 31,28,...`
; used to sit here with exactly one reader, and clk_mlen derives the eleven
; non-February answers from the month's parity about August instead (kernel
; size pass 17, at the routine). February was always the branch and still is.
clk_mnames: db 'JanFebMarAprMayJunJulAugSepOctNovDec'


; --- the RTC ladder (SPEC.md 37.90): which chip answered, and where ----------
CLK_T_NONE  equ 0               ; no clock at all: the PIT and the fallback
CLK_T_AT    equ 1               ; MC146818 / DS12885 at 70h/71h
CLK_T_NS    equ 2               ; National MM58167 at CLK_XT_BASE
CLK_T_RP    equ 3               ; Ricoh RP5C01 / Toshiba TC8521 at CLK_XT_BASE
CLK_T_BIOS  equ 4               ; int 1Ah AH=02h..05h, and nothing better
CLK_T_NSX   equ 5               ; the MM58167 behind an index LATCH: register
                                ; number OUT to 2C0h, data through 2C1h - the
                                ; later SixPakPlus (SPEC.md 37.90.2). The NS
                                ; accessors read [clk_tier] to pick the mode
CLK_T_RPX   equ 6               ; the Ricoh RP5C15 behind the same latch, with
                                ; index bit 7 set - ASTCLOCK's type 2, the
                                ; other chip the later boards shipped with
                                ; (AST TB-0143; SPEC.md 37.90.2)

CLK_AT_IDX  equ 0x70            ; index; WRITE ONLY, and bit 7 masks NMI
CLK_AT_DAT  equ 0x71            ; data. Both are below 100h, so every access
                                ; here uses the IMMEDIATE port form and DX is
                                ; never spent on either (this constant had no
                                ; reader at all while the code said
                                ; `mov dx, CLK_AT_IDX / inc dx`)
; BLOBMARK - SPEC.md 15.5's boot marker, from inside the boot overlay (37.95)
;
; The RTC LADDER IS THE ONE THING NO EMULATOR IN THIS TREE CAN EXERCISE
; (CLAUDE.md's testing list): a 5150 has no real-time clock, MartyPC models no
; XT clock card, and QEMU has an MC146818 that makes rung 1 win before any
; other rung runs. So the rungs that matter run only in the field, and the only
; instrument the field has is a row of blocks near the bottom of the screen.
;
; `MARK n` cannot be used here. It puts the index byte in the instruction
; stream after the `call`, and mark_here reads that byte `cs:` - which is
; KERNEL_SEG inside mark_here and the BLOB's segment at an overlay call site.
; So the index goes in AL and mark_stamp is reached through a far shim.
;
; NOTHING WITHOUT `make BOOTMARK=1`, like every other MARK.
; **THE MACRO ITSELF HAS MOVED to kernel.asm, beside MARK** (SPEC.md 9.4.7).
; It was here because clk_init was its only user; mouse_init joined it in the
; overlay, and mouse.inc is %included BEFORE this file - so a macro defined
; here would not exist at its sites. Nothing else changed and no byte moved.

CLK_XT_BASE equ 0x2C0           ; where an XT add-on clock lives - BOTH chips
CLK_UIP_MAX equ 4000            ; bounded UIP poll: never spin on a stuck bit.
                                ; UIP is high for at most 2.228 ms per second,
                                ; and two ISA accesses cost ~2 us even on a
                                ; 386 - so this covers the window with an
                                ; order of magnitude to spare on every target
CLK_RETRY   equ 10              ; bounded coherent-read retries

; RTC= in the Makefile forces one rung instead of walking the ladder, the
; way VIDEO= forces the adapter (SPEC.md 39.1) - QEMU has an MC146818 and
; nothing else, so rung 1 always wins there and rungs 2/3/4 would otherwise
; be unreachable under the QMP harness.
%ifndef CLK_FORCE
%define CLK_FORCE 0
%endif
%ifdef OS88_RTC
%define CLK_TRY(n) (CLK_FORCE == 0 || CLK_FORCE == n)
%else
%define CLK_TRY(n) 0            ; SPEC.md 37.0.1: no rung is reachable on this
%endif                          ; build, so clk_probe walks nothing and every
                                ; rung's body is out of the assembly too
%ifndef KERN_SMALL
B3SECT                          ; THE CLOCK LADDER, WHOLE - clk_init to clk_bcd,
                                ; every rung's probe and read - is boot-only:
                                ; `.boot3` (SPEC.md 2.9.15) since BOOT3-PLAN
                                ; wave 3, which took it out of `.ovl` to give
                                ; the window half its room back. kmain_o is
                                ; its one caller (OVSCALL clk_init, MARK 6),
                                ; before the mount and long before the drop.
                                ; Its tables are read through CS here as they
                                ; were there, and the RTC's WRITE half is
                                ; CTRL.DRV's own copy (clockw.inc), which names
                                ; nothing below
%else
section .ovl                    ; ...and kern_small keeps it in the window half
                                ; (BOOT3-PLAN 5.1: that `.ovl` has room and no
                                ; want named). Written LAST: tools/os88ovlchk.py
                                ; models kern_small (SPEC.md 2.5.3.2)
%endif


; -----------------------------------------------------------------------------
; clk_init - fallback date first, then probe the hardware RTC
; in:  nothing (kmain, right after sch_idle_start - SPEC.md 15)
; out: nothing (all registers preserved)
;
; The fallback is stored BEFORE the probe, so a probe that fails - at any of
; its four gates - leaves a sane clock behind rather than a half-written one.
; -----------------------------------------------------------------------------
clk_init:
    push ax
    push cx
    push di
    push es
    push ds
    pop es
    xor ax, ax                  ; clk_sec .. clk_acc are ONE run of .bss (the
    mov di, clk_sec             ; %if under it), and every byte of it but the
    mov cx, (clk_acc + 2 - clk_sec) / 2 ; date and clk_last starts at 0: the
    cld                         ; time, [clk_rtc], [clk_dirty], the display
    rep stosw                   ; settings (24-hour, no seconds - SPEC.md 37),
                                ; [clk_barq] and [clk_acc]. Eleven immediate
                                ; stores were 68 bytes of the boot overlay
                                ; (kernel size pass 9)
    pop es
    pop di
    pop cx
    mov word [clk_year], CLK_DEF_Y
    mov word [clk_day], (CLK_DEF_M << 8) | CLK_DEF_D    ; day, then month
    mov ax, [ticks]
    mov [clk_last], ax
    call clk_probe              ; CF = 1: no usable RTC, keep the fallback
    jc .out
    mov byte [clk_rtc], 1
.out:
    BLOBMARK 48                  ; 48: ...and the ladder is behind us either
                                ; way. NOT 40 - mouse.inc owns 40..47, and two
                                ; marks in one column is a row nobody can read
    pop ax
    retf                        ; FAR, and the shim that used to own this
                                ; return is deleted (SPEC.md 2.6.1, 2.5.2):
                                ; kmain names this body directly through
                                ; SPLGATE1 and nothing near-calls it

; -----------------------------------------------------------------------------
; clk_probe - walk the RTC ladder, and seed the clock from whatever answers
; in:  nothing (clk_init, boot)
; out: CF = 0 and the fields updated, [clk_tier] naming the rung that
;      answered; CF = 1 and nothing written. Preserves all registers.
;
; ORDER IS THE WHOLE DESIGN, and it is chosen so that no rung ever writes to
; a chip a later rung might have identified differently.
;
; TWO NUMBERINGS EXIST AND THIS IS THE PLACE THEY BOTH APPEAR. The list below
; is the WALK ORDER, 1..5, in which int 1Ah appears twice - once as the
; reference (step 2) and once as a rung of last resort (step 5). The OTHER
; numbering is the CLK_T_* enum, which is what [clk_tier] holds and what
; clockw.inc's section headers and ctrl.inc's cp_rtcnam are indexed by: AT 1,
; NS 2, RP 3, BIOS 4. So the BIOS rung is "5" in the walk and "4" in the enum,
; and every comment in these two files that names a number says which it
; means. A comment that does not is a bug waiting to be copied.
;
;   1. The AT clock at 70h/71h. Read-only probe, and on an XT 70h-7Fh is
;      simply unused - reads float to FFh and the structural test rejects
;      that. An AT-class machine stops here and never looks at 2C0h, which
;      matters because 2B0h-2DFh is the alternate-EGA range on an AT.
;   2. int 1Ah, which is not itself a rung yet: it is the REFERENCE the next
;      one is checked against.
;   3. The Ricoh RP5C01 / Toshiba TC8521 at 2C0h - sixteen direct-mapped
;      4-bit ports. Claimed ONLY when the digits it holds decode to the same
;      hour, day, month and year the BIOS just reported. That single test
;      confirms the chip, the base, the addressing mode and the page at once,
;      with no writes; a machine whose BIOS cannot read the clock cannot pass
;      it, which is exactly the guard that keeps this rung off a SixPakPlus.
;   4. The National MM58167 at 2C0h - the AST SixPakPlus and its clones. Its
;      probe has two writes (scratch nibbles, restored), which is why it runs
;      after rung 3 has had its read-only look at the same address. A chip
;      that passes is claimed even when its counters hold no date
;      (SPEC.md 37.90.1).
;   5. int 1Ah after all, for a machine whose BIOS is the only thing that
;      knows where its clock is. Reads work; writes may silently do nothing,
;      and there is no way to find out from here.
; -----------------------------------------------------------------------------
clk_probe:
    BLOBMARK 33                  ; ...and SPEC.md 37.95's trace through it
    push ax
    mov byte [clk_tier], CLK_T_NONE
    mov byte [clk_cent], 0
    mov byte [clk_ref], 0

%if CLK_TRY(CLK_T_AT)
    call clk_at_probe
    jc .no_at
    call clk_at_read
    jc .no_at
    mov al, CLK_T_AT            ; the rung that answered, CARRIED in AL rather
    jmp .found                  ; than stored here and re-read at .found
.no_at:
%endif

%ifdef OS88_RTC                 ; SPEC.md 37.0.1: the REFERENCE read is int 1Ah,
    BLOBMARK 34                  ; 34: the AT rung is behind us
    call clk_bios_read          ; the reference, and WALK step 5's own answer
    jc .no_bios
    mov byte [clk_ref], 1
    mov byte [clk_dbg_ref], 1   ; SPEC.md 37.92
    mov al, [clk_tb_h]          ; parked, because every rung below writes
    mov [clk_rf_h], al          ; its own answer into the same scratch
    mov al, [clk_tb_d]
    mov [clk_rf_d], al
    mov al, [clk_tb_mo]
    mov [clk_rf_mo], al
    mov ax, [clk_tb_y]
    mov [clk_rf_y], ax
.no_bios:
    BLOBMARK 35                  ; 35: int 1Ah answered or refused, and did not
                                ; take the machine with it

%endif

%if CLK_TRY(CLK_T_RP)
    cmp byte [clk_ref], 0
    je .no_rp                   ; nothing to check the chip against, and an
    BLOBMARK 36                  ; 36: ...and it answered, so rung 3 RUNS
    call clk_rp_probe           ; unidentified chip is not one we may write
    jc .no_rp
    BLOBMARK 37                  ; 37: rung 3 CLAIMED the chip at 2C0h
    call clk_bios_read          ; the two agreed, so either source will do
    jc .no_rp
    mov al, CLK_T_RP
    jmp short .found
.no_rp:
%endif

%if CLK_TRY(CLK_T_NS)
    BLOBMARK 38                  ; 38: WALK step 4 runs (CLK_T_NS)
    mov al, CLK_T_NS
    call clk_ns_probe           ; direct-mapped first, as ever: the original
    jnc .ns_ok                  ; card, and nothing it reads is a write
    call clk_ns_latch           ; ...then, only if 2C0h DRIVES FFh, the later
    jc .no_ns                   ; boards' latch (SPEC.md 37.90.2)
    call clk_ast_ident          ; TB-0143 FIRST: which chip, before any gate
    jc .rpx                     ; of ours writes and restores
    mov byte [clk_tier], CLK_T_NSX  ; the accessors read the tier, so this
    call clk_ns_probe           ; is the whole switch: the same seven gates
    mov al, CLK_T_NSX           ; through the latch
    jnc .ns_ok
    or byte [clk_dbg_step], 0x10    ; 11h..17h: the latched pass refused
.unlatch:
    mov byte [clk_tier], CLK_T_NONE ; ...and back, so no later rung or the
    jmp short .no_ns            ; panel sees a mode nobody claimed
.rpx:
    mov byte [clk_tier], CLK_T_RPX
    mov byte [clk_dbg_step], 0x21   ; 21h: not thirteen digits
    call clk_rpx_shape
    jc .unlatch
    mov byte [clk_dbg_step], 0xFF
    mov byte [clk_rpep], 1      ; ASTCLOCK's year: the digits are year - 1980
    mov al, CLK_T_RPX
    call clk_rp_fields          ; rung 3's own read, through the latch now
    jc .nodate
    call clk_rp_year
    jmp short .found
.ns_ok:
    call clk_ns_read            ; AL survives: both bank AX
    jnc .found
.nodate:
    mov byte [clk_dbg_step], 0xFE   ; SPEC.md 37.90.1: the chip, but no date in
    jmp short .claim            ; it - claim it on the fallback date, so the
                                ; Date/Time page has a clock to write to
.no_ns:
%endif

%if CLK_TRY(CLK_T_BIOS)
    cmp byte [clk_ref], 0
    je .none
    BLOBMARK 49                  ; 49: WALK step 5 RAN - which is what tells NS
    call clk_bios_read          ; apart from BIOS when block 39 lights
    jc .none
    mov al, CLK_T_BIOS
    jmp short .found
%endif
.none:
    pop ax
    stc
    ret
.found:
    call clk_commit             ; ...and the claim WITHOUT a commit: clk_init
.claim:                         ; already stored the fallback date
    BLOBMARK 39                  ; 39: SOME rung claimed a clock, and AL says
    mov [clk_tier], al          ; which - four `mov byte [abs], imm8` at 5
                                ; bytes each became four `mov al, imm8` at 2,
    mov [clk_dbg_tier], al      ; and this one store. clk_commit banks AX, so
                                ; AL is still the tier for SPEC.md 37.92's
                                ; publication. `.none` never arrives here and
                                ; keeps its own CLK_T_NONE store at the top,
                                ; which only restates the zero .bss boots with
    pop ax
    clc
    ret

; -----------------------------------------------------------------------------
; clk_commit - adopt the scratch values as the live clock (internal)
; in:  clk_tb_* filled and validated by a rung's read
; out: nothing (all registers preserved)
;
; The commit is ONE place for the same reason SPEC.md 37 always gave: a read
; that fails halfway can never leave a half-RTC, half-fallback clock, and
; with four rungs there are now four ways to fail halfway.
; -----------------------------------------------------------------------------
clk_commit:
    push ax
    mov ax, [clk_tb_y]          ; the year is the one field a rung may have
    cmp ax, CLK_YMIN            ; reconstructed rather than read (SPEC.md
    jae .ylo                    ; 37.1: the XT chips carry no year at all),
    mov ax, CLK_YMIN            ; so it is clamped here rather than trusted
.ylo:
    cmp ax, CLK_YMAX
    jbe .yok
    mov ax, CLK_YMAX
.yok:
    mov [clk_year], ax
    mov al, [clk_tb_h]
    mov [clk_hour], al
    mov al, [clk_tb_mi]
    mov [clk_min], al
    mov al, [clk_tb_s]
    mov [clk_sec], al
    mov al, [clk_tb_mo]
    mov [clk_mon], al
    mov al, [clk_tb_d]
    mov [clk_day], al
    pop ax
    ret
%ifdef OS88_RTC                 ; SPEC.md 37.0.1: the four RTC rungs, whole.
                                ; Everything above is the ladder's dispatch
                                ; and everything below is the SOFTWARE clock -
                                ; the tick, the snapshot and the bar's
                                ; formatter - which both builds keep

; =============================================================================
; Tier CLK_T_AT (1): the MC146818 at 70h/71h (SPEC.md 37.90)
; =============================================================================
; Every access is an index write to 70h followed IMMEDIATELY by 71h, and the
; pair is global mutable state shared with the BIOS: anything that lands
; between the halves and itself touches CMOS leaves the index somewhere else
; and our `in al, 71h` silently returns a different register. In THIS kernel
; that is not theoretical - the int 08h hook pre-empts every 55 ms and swaps
; SP into another task (SPEC.md 7). So every pair runs with IF = 0, and every
; index write carries bit 7 (NMI masked), which is the only defence against
; an NMI splitting the pair - the CPU cannot mask that one.
;
; Port 70h is WRITE ONLY: the NMI bit cannot be read back, so the choice is
; made explicitly at every write rather than inherited. clk_at_done ends each
; burst by parking the index at 0Dh - read-only, so a stray later write to
; 71h cannot corrupt anything - with the NMI bit CLEAR, which is the state
; the BIOS leaves after POST.
clk_at_get:                     ; the overlay's copy (CLK_AT_GET_BODY above)
    CLK_AT_GET_BODY


; -----------------------------------------------------------------------------
; clk_at_lock - one guarded read, for callers not already inside a burst
; in:  AL = index; out: AL = the byte; preserves every other register
; -----------------------------------------------------------------------------
clk_at_lock:
    pushf
    cli
    call clk_at_get
    popf
    ret
clk_at_done:                    ; the overlay's copy (CLK_AT_DONE_BODY above)
    CLK_AT_DONE_BODY


; -----------------------------------------------------------------------------
; clk_at_probe - is there an MC146818 at 70h/71h?
; out: CF = 0 present; preserves all registers
;
; Two structural tests, no writes, both bounded:
;
;  - Register A's divider bits must read 010 - the ONLY pattern that runs the
;    oscillator, and what every BIOS leaves there. This is the cheap early-out,
;    and it has to be a structural test rather than "is it 0FFh", because an
;    absent chip does not reliably float: an unclaimed IN returns the last
;    byte DRIVEN on the bus, and one instruction earlier we drove the index
;    ourselves. So a bare 70h/71h pair on a 5150 answers 8Ah, not 0FFh, and an
;    0FFh test would never fire while the UIP poll below burned its whole
;    budget on a machine that has no clock at all. 0FFh gives 0x70 and the
;    held index gives 0x00; neither is 0x20.
;  - UIP must be observed LOW. On a live chip it is high for at most 2.228 ms
;    per second; on an absent one it appears stuck forever. This is the test
;    modern Linux settled on, after the "Register D bits 6..0 must be zero"
;    one turned out to be too tight on later chipsets - which is why that
;    test is not here.
;
; The poll is bounded by a plain counter, not by [ticks]: clk_init runs
; before the PIT hook has done anything (SPEC.md 15). And it takes the guard
; PER ACCESS rather than around the loop - up to 2.3 ms with interrupts off
; would be 40 times the tick period.
; -----------------------------------------------------------------------------
clk_at_probe:
    push ax
    push cx
    mov al, 0x0A
    call clk_at_lock
    and al, 0x70
    cmp al, 0x20
    jne .no
    mov cx, CLK_UIP_MAX
.uip:
    mov al, 0x0A
    call clk_at_lock
    test al, 0x80
    jz .yes
    loop .uip
.no:
    call clk_at_done
    pop cx
    pop ax
    stc
    ret
.yes:
    call clk_at_done
    pop cx
    pop ax
    clc
    ret

; -----------------------------------------------------------------------------
; clk_at_read - read the AT clock into clk_tb_*
; out: CF = 0 and the scratch filled; preserves all registers
;
; The hybrid guard, which is what Linux converged on after years of bug
; reports: the payload is bracketed BOTH by the hardware's own UIP bit and by
; a seconds comparison. The seconds value is stashed BEFORE the first UIP
; test on purpose - an NMI that lands just after that test could otherwise
; hide a whole update cycle - and both are re-checked afterwards, because
; "UIP is low" only promises 244 us and an NMI can outlast it. Either guard
; alone has a hole; together they do not.
; -----------------------------------------------------------------------------
clk_at_regs: db 0x02, 0x04, 0x07, 0x08, 0x09, 0x32
                                ; the six CMOS registers the burst below reads
                                ; back to back, in order, into clk_rr+1..+6:
                                ; minute, hour, day, month, year, century. IT
                                ; IS THE LADDER'S DATA, so it is read
                                ; CS-RELATIVE - the ladder runs at B3_SEG
                                ; (FAT_SEG on kern_small) and DS is
                                ; KERNEL_SEG, so `[si]` would read six bytes of
                                ; the kernel image instead (SPEC.md 2.5, and
                                ; the idiom drvp_sbbase already uses)
clk_at_read:
    push ax
    push bx
    push cx
    push dx
    mov dl, CLK_RETRY           ; DL, NOT CX: CX is the register walk's counter
.try:
    pushf
    cli
    xor al, al
    call clk_at_get
    mov bh, al                  ; the seconds, stashed before the UIP test
    mov al, 0x0A
    call clk_at_get
    test al, 0x80
    jnz .again                  ; an update is imminent or running
    xor al, al
    call clk_at_get
    cmp al, bh
    jne .again                  ; one happened between the two reads
    mov [clk_rr+0], al
    push si                     ; --- the six-register burst, as a WALK -----
    push di                     ; six repetitions of `mov al,imm8 / call far /
    mov si, clk_at_regs         ; mov [abs],al` were 10 bytes each. The read
    mov di, clk_rr+1            ; ORDER is preserved exactly, which matters:
    mov cx, 6                   ; the hour's raw bit 7 is PM and the century
    cld                         ; byte is only meaningful beside the year
.rd:
    cs lodsb                    ; AL = the next register index, through CS
    call clk_at_get
    mov [di], al
    inc di
    loop .rd
    pop di
    pop si
    mov al, 0x0B
    call clk_at_get
    mov [clk_rb], al            ; Register B: DM and 24/12 live here, and
    mov al, 0x0A                ; reading it here reads it under the guard
    call clk_at_get
    test al, 0x80
    jnz .again                  ; an update started under the burst
    xor al, al
    call clk_at_get
    cmp al, bh
    jne .again
    popf
    call clk_at_done
    mov al, [clk_rb]
    and al, 0x04                ; DM: 0 = BCD, 1 = binary
    call clk_at_dec
    jnc .ok
    mov al, [clk_rb]            ; a DM bit that lies is a known failure mode
    and al, 0x04                ; on PC hardware - Linux ignores it outright
    xor al, 0x04                ; and always decodes BCD. Try the other way
    call clk_at_dec             ; round rather than throw the clock away
    jnc .ok
    jmp short .fail
.again:
    popf
    dec dl                      ; not `loop`, and not CX: the walk above owns
    jnz .try                    ; CX (kern_mega size pass 3, x286: `jz .fail /
                                ; jmp .try` was two jumps; .try is in reach, -2)
.fail:
    call clk_at_done
    pop dx
    pop cx
    pop bx
    pop ax
    stc
    ret
.ok:
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret

; -----------------------------------------------------------------------------
; clk_at_num - one raw register byte to binary, in the mode [clk_rbin] says
; in:  AL = the byte; out: AL = the value, CF = 1 = not a legal encoding
; -----------------------------------------------------------------------------
clk_at_num:
    cmp byte [clk_rbin], 0
    jne .bin
    jmp clk_bcd                 ; packed BCD, and it validates both nibbles -
                                ; a tail call, and clk_bcd is `.ovl` like this
.bin:
    clc
    ret

; clk_at_dcno - the refusal trampoline the first four of clk_at_dec's range
; tests share - one near jump where four inverted Jcc/jmp pairs would stand,
; and a global because the tests reach it from outside a `.local`'s scope: -9.
; Cold by construction - a field out of range means the byte did not decode in
; the mode Register B claims, and clk_at_read then tries the other mode once
; and gives the tier up.
; -----------------------------------------------------------------------------
clk_at_dcno:
    jmp clk_at_dec.no

; -----------------------------------------------------------------------------
; clk_at_dec - decode clk_rr[] into clk_tb_*
; in:  AL = 0 for BCD, 4 for binary (Register B's DM bit, in place)
; out: CF = 1 = some field is out of range; preserves all registers
; -----------------------------------------------------------------------------
clk_at_dec:
    push ax
    push bx                     ; ...and NOT CX: this body never names it, and
                                ; neither does anything it calls -
                                ; clk_at_num tail-jumps clk_bcd, which banks
                                ; CX, and clk_yr_join banks it too
    mov [clk_rbin], al
    mov al, [clk_rr+0]
    call clk_at_num
    jc clk_at_dcno
    cmp al, 59
    ja clk_at_dcno
    mov [clk_tb_s], al
    mov al, [clk_rr+1]
    call clk_at_num
    jc clk_at_dcno
    cmp al, 59
    ja clk_at_dcno
    mov [clk_tb_mi], al

    ; --- the hour: strip the PM bit BEFORE decoding. 1 PM in 12-hour BCD
    ; --- is 81h, which is legal BCD for 81 and then fails a <= 23 test
    mov al, [clk_rr+2]
    mov bl, al
    and bl, 0x80
    and al, 0x7F
    call clk_at_num
    jc .no
    test byte [clk_rb], 0x02
    jnz .h24                    ; 24/12 = 1 means the value is already 0..23
    or al, al
    jz .no                      ; 12-hour hours run 1..12
    cmp al, 12
    ja .no
    jne .h12
    xor al, al                  ; 12 AM is 0 and 12 PM is 12: the conversion
.h12:                           ; is (h mod 12), never a bare +12
    or bl, bl
    jz .hok
    add al, 12
    jmp short .hok
.h24:
    cmp al, 23
    ja .no
.hok:
    mov [clk_tb_h], al

    mov al, [clk_rr+3]
    call clk_at_num
    jc .no
    or al, al
    jz .no
    cmp al, 31
    ja .no
    mov [clk_tb_d], al
    mov al, [clk_rr+4]
    call clk_at_num
    jc .no
    or al, al
    jz .no
    cmp al, 12
    ja .no
    mov [clk_tb_mo], al
    mov al, [clk_rr+5]
    call clk_at_num
    jc .no
    cmp al, 99
    ja .no
    mov bl, al                  ; BL = the two-digit year

    ; --- the century. CMOS 32h is BIOS-maintained RAM, not a register, so
    ; --- it is BCD whatever DM says - and many BIOSes never write it back.
    ; --- Believe it only if it decodes to 19 or 20; clk_yr_join then has the
    ; --- second half of the test, and windows the two digits if it fails.
    mov al, [clk_rr+6]
    call clk_bcd
    jc .win
    cmp al, 19
    jb .win
    cmp al, 20
    ja .win
    mov [clk_cent], al          ; remembered: clk_at_write puts it back, which
    jmp short .year             ; is what CORRECTS a stale one on the next Set
.win:
    mov byte [clk_cent], 0
    xor al, al                  ; no century byte: window the two digits
.year:
    call clk_yr_join            ; in AL = century (0 = none), BL = 0..99
    mov [clk_tb_y], ax
    pop bx
    pop ax
    clc
    ret
.no:
    pop bx
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; clk_yr_join - a century byte and a two-digit year into a full year
; in:  AL = the century, 0 = this machine has no century byte at all
;      BL = the year within it, 0..99
; out: AX = CLK_YMIN..CLK_YMAX, always inside SPEC.md 37's own range
; clobbers: AH
;
; Shared by the AT rung and by the BIOS rung, which get their century from
; the same place: CMOS 32h, either read directly or read for us by int 1Ah
; AH=04h. Two ways it can be useless, and only the first one is obvious:
;
;  - THE BYTE IS ABSENT. Many BIOSes never maintain 32h, so it reads 0FFh or
;    plain setup data. The caller's own 19-or-20 test catches that and hands
;    us a 0.
;  - THE BYTE IS STALE, which looks exactly like a good one. An AT whose CMOS
;    was defaulted holds the century its BIOS defaulted to - 19, beside the
;    1980 that goes with it - and NOTHING rewrites 32h afterwards except a
;    trip through the BIOS setup screen's date field. Set the clock from the
;    outside (86Box syncing the emulated RTC to the host, a DOS `date`
;    against a BIOS that only writes register 09h) and the two digits move to
;    26 while the century byte stays 19. That composes to 1926.
;
; So the test is not "does the byte look like a century" but "does the year
; it composes exist": this OS runs 1980..2099 (CLK_YMIN/CLK_YMAX, the range
; the leap rule and the Date/Time page are both exact over), so 1926 is not
; a date we mis-read - it is a byte that is not describing this clock. Window
; the two digits instead, which is what the absent case already did.
;
; The window itself cannot fail: it answers 1980..1999 for 80..99 and
; 2000..2079 below that, so every path out of here is in range and the clamp
; in clk_commit stays what it was written to be - the guard for the two XT
; chips, which carry no year at all and RECONSTRUCT one (SPEC.md 37.90).
;
; [clk_cent] is deliberately not cleared for the stale case: it means "this
; machine HAS a century byte", the byte plainly does, and leaving it set is
; what lets clk_at_write put 20 back into 32h the first time the user sets
; the clock - fixing the CMOS for DOS as well as for us.
; -----------------------------------------------------------------------------
clk_yr_join:
    push cx
    or al, al
    jz .win                     ; no century byte at all
    mov ah, 100
    mul ah                      ; AX = century * 100
    mov cl, bl
    xor ch, ch
    add ax, cx
    cmp ax, CLK_YMIN
    jb .win                     ; composed a year this OS does not have: the
    cmp ax, CLK_YMAX            ; byte is stale, not a century
    jbe .out
.win:
    mov al, 20
    cmp bl, 80
    jb .wj
    mov al, 19
.wj:
    mov ah, 100
    mul ah
    mov cl, bl
    xor ch, ch
    add ax, cx
.out:
    pop cx
    ret

; =============================================================================
; Tier CLK_T_NS (2): the National MM58167 at 2C0h - AST SixPakPlus and clones
; (probed FOURTH; the tier numbers are the CLK_T_* enum, not the probe order,
; because ctrl.inc's cp_rtcnam is indexed by [clk_tier])
; =============================================================================
CLK_NS_MS   equ 0x00            ; counter: milliseconds, HIGH nibble only
CLK_NS_SEC  equ 0x02
CLK_NS_MIN  equ 0x03
CLK_NS_HR   equ 0x04            ; 24-hour always; this chip has no AM/PM bit
CLK_NS_DOW  equ 0x05            ; 1..7, three bits wide
CLK_NS_DOM  equ 0x06
CLK_NS_MON  equ 0x07
CLK_NS_RMS  equ 0x08            ; RAM: no LOW nibble - the second signature
CLK_NS_LMON equ 0x09            ; RAM: the month we last wrote, BINARY
CLK_NS_YRA  equ 0x0A            ; RAM: year - 1980, the ASTCLOCK convention
CLK_NS_OK   equ 0x0B            ; RAM: the magic below = those bytes are ours
CLK_NS_SIG  equ 0x0D            ; RAM: no HIGH nibble - the first signature
CLK_NS_YRB  equ 0x0E            ; RAM: year - 1980, what 86Box's cards use
CLK_NS_STAT equ 0x14            ; D0 = a counter rolled during the read
CLK_NS_MAGIC equ 222


; -----------------------------------------------------------------------------
; clk_xt_charge - drive all-ones onto the ISA data bus before a 2C0h probe
; out: nothing (all registers preserved)
;
; An IN from an unimplemented port does not reliably float to FFh on a real
; XT: the bus holds whatever was last driven, which is the byte our own
; previous OUT put there. Every probe below is built on "an absent card
; reads FFh", so the value has to be made true first. Port 80h is the POST
; diagnostic port - an unused DMA page register slot, written by every BIOS
; on the planet as an I/O delay, and harmless on both bus generations. NOT
; GLaTICK's 0BFh: that address is inside the AT's slave-PIC window.
; -----------------------------------------------------------------------------
clk_xt_charge:
    push ax
    mov al, 0xFF
    out 0x80, al
    pop ax
    ret

; -----------------------------------------------------------------------------
; clk_ns_latch - is 2C0h an index LATCH rather than nothing? (SPEC.md 37.90.2)
; out: CF = 0 when 2C0h reads FFh twice with 00h left on the bus; preserves
;      all registers
;
; The later SixPakPlus puts its MM58167 behind a write-only register-number
; latch at 2C0h, data at 2C1h, and its buffer answers FFh on 2C0h..2C7h -
; while an empty slot echoes the last byte driven (00h here: clk_xt_charge's
; trick turned inside out). A Ricoh or Toshiba part at 2C0h can never read
; FFh there - port 0 is a 0..9 digit - so it is never written by the
; indexed pass. A bus that floats HIGH passes this too and costs only two
; register numbers written into an empty port before gate 1 refuses.
; -----------------------------------------------------------------------------
clk_ns_latch:
    push ax
    push cx
    push dx
    mov dx, CLK_XT_BASE
    mov cx, 2
.l: xor al, al
    out 0x80, al                ; 00h on the bus, then the read must DRIVE FFh
    in al, dx
    cmp al, 0xFF
    jne .no
    loop .l
    clc
    jmp short .out
.no:
    stc
.out:
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; clk_ast_ident - which chip is behind the latch? AST TB-0143's own test
; out: CF = 0 National MM58167 (RAM 0Dh put back); CF = 1 Ricoh RP5C15 (MODE
;      left at 08h - page 0, timer running, ASTCLOCK's resting state).
;      [clk_dbg_sig] = what came back. Preserves all registers
;
; It runs BEFORE any of clk_ns_probe's write-and-restore gates, and that is
; the point: TB-0143 says this board's Ricoh reads 0 at 0Dh, its MODE
; register, so gate 6's "restore the byte we read" would write MODE = 0 and
; STOP a battery-backed clock. ASTCLOCK writes 8Ah through index 8Dh and
; reads bit 1 back: RAM keeps it (National), MODE does not (Ricoh). This is
; that sequence, byte for byte. An empty socket reads back the index byte
; left on the bus, 8Dh, which says Ricoh - and clk_rpx_shape refuses it.
; -----------------------------------------------------------------------------
clk_ast_ident:
    push ax
    push bx
    push dx
    mov dx, CLK_XT_BASE
    mov al, 0x80 | CLK_NS_SIG
    out dx, al                  ; index 0Dh, bit 7 as ASTCLOCK sets it
    inc dx
    in al, dx
    mov bl, al                  ; National: the RAM nibble to put back
    mov al, 0x8A
    out dx, al
    dec dx
    mov al, 0x80 | CLK_NS_SIG
    out dx, al
    inc dx
    in al, dx
    mov [clk_dbg_sig], al       ; SPEC.md 37.92: TB-0143's answer
    test al, 0x02
    jz .ricoh
    mov al, bl                  ; the index is still 0Dh
    out dx, al
    clc
    jmp short .out
.ricoh:
    mov al, 0x08                ; MODE: page 0, timer RUNNING, alarm off -
    out dx, al                  ; the 8Ah above was page 2
    stc
.out:
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; clk_rpx_shape - are the thirteen page-0 registers digits? (tier 6's gate)
; in:  [clk_tier] = CLK_T_RPX, so clk_rp_get goes through the latch
; out: CF = 1 = a nibble above 9; preserves all registers
;
; Identity, not contents (SPEC.md 37.90.1): a Ricoh whose date is nonsense is
; still the clock. An empty socket echoes the index byte, whose low nibble is
; the register number, and fails at 0Ah.
; -----------------------------------------------------------------------------
clk_rpx_shape:
    push ax
    push cx
    xor cl, cl
.l: mov al, cl
    call clk_rp_get
    cmp al, 9
    ja .no
    inc cx
    cmp cl, 0x0D
    jb .l
    clc
    jmp short .out
.no:
    stc
.out:
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; clk_ns_get / clk_ns_put - one register, direct-mapped at base + N, or on
;   CLK_T_NSX through the latch: N OUT to the base, the byte at base + 1
; in:  AL = register 00h..1Fh (clk_ns_put: AH = the value)
; out: clk_ns_get: AL = the byte. Preserves every other register.
; -----------------------------------------------------------------------------
clk_ns_get:
    push dx
    mov dx, CLK_XT_BASE
    cmp byte [clk_tier], CLK_T_NSX
    jne .direct
    out dx, al                  ; the register number into the latch
    inc dx
    in al, dx                   ; ...and its byte back through 2C1h
    pop dx
    ret
.direct:                        ; THE BASE WHOLE, THEN THE INDEX INTO DL - not
    add dl, al                  ; a widen and a 16-bit add. AL is 00h..1Fh by
                                ; this pair's own contract above, and
                                ; CLK_XT_BASE is 0x2C0, so DL runs 0xC0..0xDF
                                ; and the add cannot carry into DH. A caller
                                ; passing >= 0x40 would silently address the
                                ; wrong port; the "00h..1Fh" banner is the
                                ; guard, and every real argument is a CLK_NS_*
                                ; whose largest is CLK_NS_STAT = 0x14
    in al, dx
    pop dx
    ret
clk_ns_put:                     ; the overlay's copy (CLK_NS_PUT_BODY above)
    CLK_NS_PUT_BODY


; -----------------------------------------------------------------------------
; clk_ns_fields - the five date and time counters into clk_tb_*
; out: CF = 1 = something is not a plausible date; preserves all registers
;
; FIVE NEAR-IDENTICAL BLOCKS - read a register, BCD-decode it, range-check it,
; store it - differing only in the register, the bounds and the destination.
; They are a table and a walker here. The REFUSAL ORDER changes from "the
; textually first failure" to "the table's order", which is the same order,
; and the observable answer (CF = 1, nothing usable) is identical either way.
;
; THE TABLE IS THE LADDER'S DATA AND IS READ CS-RELATIVE. The ladder runs at
; B3_SEG (FAT_SEG on kern_small) while DS is KERNEL_SEG, so a plain `[si]`
; would read five rows out of
; the kernel image instead - the trap SPEC.md 2.5 names and drvp_sbbase's own
; comment repeats. NASM will not warn about it.
; -----------------------------------------------------------------------------
clk_ns_ftab:                    ; register, min, max, destination
    db CLK_NS_SEC, 0, 59, clk_tb_s  - clk_tb_h
    db CLK_NS_MIN, 0, 59, clk_tb_mi - clk_tb_h
    db CLK_NS_HR,  0, 23, clk_tb_h  - clk_tb_h
                                    ; NO DAY-OF-WEEK ROW (SPEC.md 37.90.1):
                                    ; nothing keeps it, and ASTCLOCK never
                                    ; writes it, so a card only ASTCLOCK has
                                    ; set holds whatever it powered up with
    db CLK_NS_DOM, 1, 31, clk_tb_d  - clk_tb_h
    db CLK_NS_MON, 1, 12, clk_tb_mo - clk_tb_h

clk_ns_fields:
    push ax
    push bx
    push cx
    push dx
    push si
    mov si, clk_ns_ftab
    mov cx, 5
    cld
.f:
    cs lodsb                    ; the register...
    call clk_ns_get             ; ...and its raw byte
    mov bl, al
    cs lodsw                    ; AL = min, AH = max
    mov dx, ax
    cs lodsb                    ; AL = the destination code
    mov bh, al
    mov al, bl
    call clk_bcd
    jc .no
    cmp al, dl
    jb .no
    cmp al, dh
    ja .no
    mov bl, bh
    xor bh, bh
    mov [clk_tb_h+bx], al       ; DS-relative, and clk_tb_h is the base every
                                ; destination in the table is an offset from
    loop .f
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret
.no:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; clk_ns_probe - is there an MM58167 at 2C0h?
; out: CF = 0 present; preserves all registers
;
; Two half-registers physically do not exist on this part - register 00h has
; no units digit and RAM register 0Dh has no high nibble ("No RAM Exists" in
; the datasheet's own table) - and that is what every driver since ASTCLOCK
; has used to recognise it. AST's technical bulletin describes the same test.
;
; The read-only halves run FIRST and the counters have to read as BCD
; digits before either write happens, because 2C0h is a contested address: the
; Toshiba's TC8521 puts its MODE register at 2CDh, and blindly writing AAh
; there would move a stranger's chip onto its NVRAM page. Rung 3 has already
; had its read-only look by the time this runs.
;
; The SECOND write test is what makes the discrimination deterministic rather
; than merely likely. RAM 08h has no LOW nibble on this part, so FFh must read
; back with its low nibble clear; on a TC8521 that same port is the 10-day
; counter, two bits wide, and FFh reads back as 3. Both bytes are saved and
; restored whatever the verdict.
;
; IDENTITY, NOT CONTENTS (SPEC.md 37.90.1). Every gate here asks "is this an
; MM58167?" and none asks "does it hold a good date?" - a card with a flat
; battery or one nobody ever set is still the clock, and refusing it left the
; Date/Time page with nothing to write to, so the user could never fix it.
; ASTCLOCK v1.21 claims the chip on one bit and lets the user set it; we keep
; the identity gates and take that half of its trust model. clk_probe is
; where a chip that passes but holds no date is claimed anyway.
; -----------------------------------------------------------------------------
clk_ns_probe:
    push ax                     ; ...and NOT BX: this body never names it, and
                                ; every callee banks or ignores it -
                                ; clk_xt_charge banks AX, clk_ns_get touches
                                ; AL and DX
    call clk_xt_charge
    mov al, CLK_NS_MS
    call clk_ns_get
    mov [clk_dbg_r00], al       ; SPEC.md 37.92: the raw byte, whatever the
    mov byte [clk_dbg_step], 1  ; verdict - FF here means no card answered
    test al, 0x0F               ; no units digit exists at all...
    jnz .no
    mov byte [clk_dbg_step], 2
    cmp al, 0x90                ; ...and the tens digit is a BCD 0..9
    ja .no
    mov al, CLK_NS_RMS
    call clk_ns_get
    mov [clk_dbg_r08], al
    mov byte [clk_dbg_step], 3
    test al, 0x0F               ; RAM 08h likewise has no low nibble
    jnz .no
    ; --- and a veto against the 4-bit part, before ANY write ---------------
    ; Rung 3 having looked is not the same as rung 3 having claimed: it is
    ; skipped outright when the BIOS could not read the clock, and refused
    ; whenever the digits disagree with it. In both of those cases control
    ; arrives here, and the two writes below would land on a TC8521's MODE
    ; register and its 10-day counter. So the veto is structural: if the
    ; ports read as a plausible RP5C01 page 0, this is not our chip.
    ;
    ; It is a veto and not a proof, and it deliberately does NOT include
    ; rung 3's MODE-page-0 test. On an MM58167 that same port is RAM 0Dh -
    ; arbitrary battery-backed bytes - so "the low two bits are not zero"
    ; would refuse a genuine SixPakPlus three boots in four. A chip parked
    ; off page 0 is therefore left to the two half-register gates above and
    ; to the restore, which is where the residual risk sits.
    mov byte [clk_dbg_step], 4
    call clk_rp_fields
    jnc .no
    mov byte [clk_dbg_step], 5
    call clk_ns_shape           ; the counters are DIGITS - not that they are
    jc .no                      ; a date, which is clk_ns_read's question and
                                ; no longer a reason to refuse the chip
    ; --- 0Dh has no HIGH nibble, so AAh must read back exactly 0Ah --------
    ; IF THE USER'S SIXPAKPLUS IS NEVER DETECTED, THIS IS THE FIRST LINE TO
    ; SUSPECT. The datasheet says unused bits "are held at a logical zero
    ; during a read", 86Box masks reg 0Dh with 0Fh, and GLaTICK's code
    ; requires exactly 0Ah - but GLaTICK's own COMMENT says "if 0FAh or 0AAh,
    ; then likely NS", i.e. its author expected real silicon to float the
    ; absent nibble to ones. Three sources say 0Ah and one comment says
    ; maybe not. Relaxing this to "the low nibble is A" would then let a
    ; 4-bit part through here, and the whole 4-bit rejection would rest on
    ; the 08h test below - which has the same unused-nibble question in
    ; mirror image. So: strict, and documented, rather than quietly loose.
    mov al, CLK_NS_SIG
    mov ah, 0xAA
    call clk_ns_half
    mov [clk_dbg_sig], al       ; SPEC.md 37.92: the byte the comment above
    mov byte [clk_dbg_step], 6  ; names as the first thing to suspect
    cmp al, 0x0A
    jne .no
    mov al, CLK_NS_RMS          ; 08h: no LOW nibble, so FFh reads back F0h.
    mov ah, 0xFF                ; A 4-bit part at the same address stores the
    call clk_ns_half            ; low nibble instead and fails here
    mov [clk_dbg_r08w], al
    mov byte [clk_dbg_step], 7
    test al, 0x0F
    jnz .no
    mov byte [clk_dbg_step], 0xFF   ; every gate passed
    pop ax
    ret
.no:
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; clk_ns_shape - do the six counters 02h..07h read as BCD digits? (step 5)
; out: CF = 1 = a nibble above 9 on every one of CLK_RETRY sweeps; preserves
;      all registers
;
; The weakest test that still keeps the two scratch writes off a stranger:
; what used to stand here was clk_ns_scan, a whole valid DATE, and that
; refused a genuine card whose battery had scrambled its counters. A BCD
; counter cannot hold a nibble above 9 however it was left, so this passes
; any MM58167 that ever counted - and every sweep is retried because a
; ripple caught mid-carry is not "no card". No range test and no status bit.
; -----------------------------------------------------------------------------
clk_ns_shape:
    push ax
    push bx
    push cx
    mov cx, CLK_RETRY
.try:
    mov bl, CLK_NS_SEC
.f:
    mov al, bl
    call clk_ns_get
    mov bh, al
    and al, 0x0F
    cmp al, 9
    ja .bad
    cmp bh, 0xA0
    jae .bad
    inc bx                      ; BL only: it never passes 08h, so no carry
    cmp bl, CLK_NS_MON + 1
    jb .f
    clc
    jmp short .out
.bad:
    loop .try
    stc
.out:
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; clk_ns_half - write AH to register AL, read it back, put the original back
; in:  AL = register, AH = the pattern
; out: AL = what it read back; clobbers AH; preserves every other register
;
; The restore is on the ONE path out, so no verdict can skip it.
; -----------------------------------------------------------------------------
clk_ns_half:
    push bx
    push cx
    mov cl, al
    mov ch, ah
    call clk_ns_get
    mov bl, al                  ; the original
    mov al, cl
    mov ah, ch
    call clk_ns_put
    mov al, cl
    call clk_ns_get
    mov bh, al                  ; what it answered
    mov al, cl
    mov ah, bl
    call clk_ns_put
    mov al, bh
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; clk_ns_read - read the MM58167 into clk_tb_*
; out: CF = 0 and the scratch filled; preserves all registers
;
; This is a ripple counter with no read latch and no update-in-progress gate.
; What it has instead is a status bit at 14h that is set when a rollover
; rippled through during a read and CLEARED BY THE READ of 14h itself - so
; the sequence is read-14h-to-clear, read the fields, read 14h again, and a
; set bit means throw the whole set away. Bounded: the loop sits inside a
; critical section, so an unbounded one on a card that is not there would
; hang the machine outright rather than merely spin.
; -----------------------------------------------------------------------------
clk_ns_read:
    push ax
    push dx
    call clk_ns_scan
    jc .out
    call clk_ns_year
    cmp byte [clk_nsrol], 0
    je .clean
    mov ax, [clk_tb_y]
    mov dl, [clk_tb_mo]
    call clk_ns_stamp           ; the roll fired: put the corrected year and
.clean:                         ; a fresh month shadow BACK on the card, or
    clc                         ; the same single +1 applies again next year
.out:                           ; and the date drifts one year low per year
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; clk_ns_scan - the five counters, guarded (internal; clk_ns_read's)
; out: CF = 1 = no coherent read; preserves all registers
; -----------------------------------------------------------------------------
clk_ns_scan:
    push ax
    push bx
    push cx
    mov cx, CLK_RETRY
.try:
    pushf
    cli
    mov al, CLK_NS_STAT
    call clk_ns_get             ; read-and-clear, so a stale flag from some
    call clk_ns_fields          ; earlier rollover does not burn a retry
    mov bl, 0
    jnc .clean
    mov bl, 1
.clean:
    mov al, CLK_NS_STAT
    call clk_ns_get
    popf
    and al, 1
    or al, bl
    jz .good
    loop .try
    or bl, bl                   ; the last sweep's fields WERE a date and only
    jz .good                    ; the status bit never cleared: take it, as
                                ; ASTCLOCK does after 8 (SPEC.md 37.90.1) -
                                ; at worst one carry stale, for one boot
    pop cx
    pop bx
    pop ax
    stc
    ret
.good:
    pop cx
    pop bx
    pop ax
    clc
    ret

; -----------------------------------------------------------------------------
; clk_ns_year - reconstruct the year, which this chip does not have
; out: [clk_tb_y]; preserves all registers
;
; The MM58167 counts milliseconds up to months and stops. Every vendor put
; the year in one of the eight alarm-compare RAM bytes and none of them
; agreed: ASTCLOCK and GLaTICK use 0Ah, 86Box's own cards use 0Eh, others use
; 09h in BCD. Both of the two that matter are read here and clk_ns_write
; stamps BOTH, so a card we have written reads correctly under either.
;
; 0Bh = 222 is GLaTICK's "these bytes are ours" magic. Only when it is
; present is the last-month shadow at 09h believed - that is what lets a
; machine that was switched off over New Year come back with the right year.
; -----------------------------------------------------------------------------
clk_ns_year:
    push ax
    mov byte [clk_nsrol], 0
    mov al, CLK_NS_OK
    call clk_ns_get
    cmp al, CLK_NS_MAGIC
    jne .other
    mov al, CLK_NS_YRA
    call clk_ns_get
    cmp al, CLK_YMAX - CLK_YMIN + 1
    jae .other
    call clk_ns_yset
    call clk_ns_roll
    jmp short .out
.other:
    mov al, CLK_NS_YRB
    call clk_ns_get
    cmp al, CLK_YMAX - CLK_YMIN + 1
    jae .none
    call clk_ns_yset
    jmp short .out
.none:
    mov ax, CLK_DEF_Y           ; nobody has ever told this card a year. Keep
    mov [clk_tb_y], ax          ; the date and time it does have, and take
.out:                           ; SPEC.md 37's fallback year for the rest
    pop ax
    ret

; -----------------------------------------------------------------------------
; clk_ns_yset - AL = year - CLK_YMIN, into [clk_tb_y] (internal)
; -----------------------------------------------------------------------------
clk_ns_yset:
    push ax
    xor ah, ah
    add ax, CLK_YMIN
    mov [clk_tb_y], ax
    pop ax
    ret

; -----------------------------------------------------------------------------
; clk_ns_roll - a month that went backwards means a New Year passed
; out: [clk_tb_y] possibly incremented; preserves all registers
; -----------------------------------------------------------------------------
clk_ns_roll:
    push ax
    mov al, CLK_NS_LMON
    call clk_ns_get
    cmp al, 0x10                ; binary 1..12 is ASTCLOCK's and ours; BCD
    jb .bin                     ; 10h..12h is GLaTICK's and an older os8088's,
    sub al, 6                   ; and never a binary month - so 10h..12h ->
.bin:                           ; 0Ah..0Ch, and anything else lands > 12
    or al, al
    jz .out
    cmp al, 12
    ja .out
    cmp al, [clk_tb_mo]
    jbe .out
    inc word [clk_tb_y]         ; clk_commit clamps the result
    mov byte [clk_nsrol], 1
.out:
    pop ax
    ret
clk_ns_stamp:                   ; the overlay's copy (CLK_NS_STAMP_BODY above);
    CLK_NS_STAMP_BODY clk_ns_put ; clk_ns_read's roll correction. Its clk_tobcd
                                ; went with the BCD month shadow (37.90.1)

; =============================================================================
; Tier CLK_T_RP (3): the Ricoh RP5C01 / Toshiba TC8521 at 2C0h (probed THIRD)
; =============================================================================
; A 4-bit part on an 8-bit bus: sixteen direct-mapped ports, ONE BCD DIGIT
; per port, and the upper nibble of every read is undefined - so every read
; is masked. MODE at 0Dh selects one of four pages for ports 00h..0Ch, which
; is why nothing here may be believed until the page is known to be 0.
CLK_RP_MODE equ 0x0D            ; b3 timer enable, b2 alarm enable, b1-b0 page
CLK_RP_DOW  equ 0x06            ; 0-based on this chip, unlike the MM58167
CLK_RP_24   equ 0x0A            ; page 1: 1 = 24-hour
CLK_RP_LEAP equ 0x0B            ; page 1: the leap counter, year mod 4

clk_rp_get:                     ; the overlay's copy (CLK_RP_GET_BODY above)
    CLK_RP_GET_BODY


; -----------------------------------------------------------------------------
; clk_rp_digit - one digit, range-checked
; in:  AL = port offset, AH = the largest legal digit
; out: AL = 0..AH, CF = 1 = out of range; preserves every other register
; -----------------------------------------------------------------------------
clk_rp_digit:
    push bx
    mov bl, ah
    call clk_rp_get
    cmp al, bl
    ja .no
    pop bx
    clc
    ret
.no:
    pop bx
    stc
    ret

; -----------------------------------------------------------------------------
; clk_rp_pair2 - one TENS/UNITS digit pair, joined and range-checked
; in:  AL = the TENS port, AH = the largest legal tens digit
; out: AL = tens*10 + units, CF = 1 = either digit is out of range
; clobbers: AH, BL (both scratch inside clk_rp_digits, which banks BX)
;
; SIX OF THE SEVEN FIELDS ON PAGE 0 ARE A PAIR, and in every one of them the
; units digit is at `tens port - 1` with a maximum of 9 - which is the chip's
; layout and not a coincidence. Written out, each site was two nine-byte digit
; reads, a `mov bl, al` and a join: nineteen bytes plus two refusals, six times
; over. Here it is seven bytes plus one refusal.
;
; THE READ ORDER IS PRESERVED EXACTLY - tens, then units, per pair - which
; matters because clk_rp_fields brackets the whole sweep with the 1-second
; digit as its rollover guard.
;
; (A clk_rp_dgno trampoline used to sit here: `.no` was 200 bytes past the top
; of the routine, so an 8086's missing near conditional made the first five
; refusals `Jcc $+5 / jmp near`. The routine is short enough now that every
; `jc .no` in it is a two-byte short jump, so the trampoline is gone with the
; length that forced it.)
; -----------------------------------------------------------------------------
clk_rp_pair2:
    push cx
    mov cl, al                  ; park the tens port: clk_rp_digit answers in
                                ; AL and we need port-1 afterwards
    call clk_rp_digit
    jc .no
    mov bl, al                  ; the tens digit, for clk_rp_join
    mov al, cl
    dec al                      ; the units port is always one below
    mov ah, 9                   ; ...and always a full 0..9
    call clk_rp_digit
    jc .no
    call clk_rp_join            ; AL = BL*10 + AL; the sum is < 100, so it
    pop cx                      ; carries nothing - the clc is the CONTRACT
    clc                         ; rather than a fix-up, and pop writes no flags
    ret
.no:
    pop cx
    stc
    ret

; -----------------------------------------------------------------------------
; clk_rp_digits - the thirteen page-0 digits into clk_tb_*
; out: CF = 1 = a digit is outside its range; preserves all registers
;
; The hour tens are allowed the chip's full 0..3 and the joined hour is NOT
; range-checked, which looks lax and is deliberate. In 12-hour mode bit 1 of
; that register is the PM flag, so an afternoon reading gives tens of 2 or 3
; and joins to 20..39; reading the 12/24 bit to tell would mean switching to
; page 1, and a page switch is a WRITE, which this routine may not do before
; the chip is identified. Rung 3's real gate is the BIOS comparison, and no
; joined hour above 23 can ever equal a BIOS hour - so nothing is let
; through. What the wider range buys is rung 2: it uses this routine as its
; "could this be a 4-bit part?" veto, and a range check that rejected every
; PM reading would switch that veto off for nine hours a day.
; -----------------------------------------------------------------------------
clk_rp_digits:
    push ax
    push bx                     ; ...and NOT CX: this body never names it, and
                                ; clk_rp_pair2 banks its own
    mov al, 0x01                ; 10-second
    mov ah, 5
    call clk_rp_pair2
    jc .no
    mov [clk_tb_s], al
    mov al, 0x03                ; 10-minute
    mov ah, 5
    call clk_rp_pair2
    jc .no
    mov [clk_tb_mi], al
    mov al, 0x05                ; 10-hour: the chip's full 0..3, PM bit and
    mov ah, 3                   ; all (see the note above)
    call clk_rp_pair2
    jc .no
    mov [clk_tb_h], al
    mov al, CLK_RP_DOW          ; 0..6, and 0 IS legal here (Sunday) - the one
    mov ah, 6                   ; field on page 0 that is a single digit, so it
    call clk_rp_digit           ; keeps its own read, in its own place in the
    jc .no                      ; sweep order
    mov al, 0x08                ; 10-day
    mov ah, 3
    call clk_rp_pair2
    jc .no
    or al, al
    jz .no
    cmp al, 31
    ja .no
    mov [clk_tb_d], al
    mov al, 0x0A                ; 10-month
    mov ah, 1
    call clk_rp_pair2
    jc .no
    or al, al
    jz .no
    cmp al, 12
    ja .no
    mov [clk_tb_mo], al
    mov al, 0x0C                ; 10-year
    mov ah, 9
    call clk_rp_pair2
    jc .no
    mov [clk_rpyy], al          ; the two digits; clk_rp_probe decides what
    xor ah, ah                  ; they mean (see clk_rp_year)
    mov [clk_tb_y], ax
    pop bx
    pop ax
    ret
.no:
    pop bx
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; clk_rp_join - AL = BL*10 + AL (internal); clobbers AX
; -----------------------------------------------------------------------------
clk_rp_join:
    push bx
    push dx
    mov dl, al
    mov al, bl
    mov bl, 10
    mul bl
    add al, dl
    pop dx
    pop bx
    ret

; -----------------------------------------------------------------------------
; clk_rp_fields - clk_rp_digits with a rollover guard
; out: CF = 1 = unusable; preserves all registers
;
; There is no update-in-progress bit on this chip either, and no rollover
; status bit like the MM58167's - so the guard is the 1-second digit read
; before and after the sweep. A digit that is simply out of range will not
; improve on a retry, so that case gives up at once.
; -----------------------------------------------------------------------------
clk_rp_fields:
    push ax
    push bx
    push cx
    mov cx, CLK_RETRY
.try:
    pushf
    cli
    xor al, al
    call clk_rp_get
    mov bh, al
    call clk_rp_digits
    mov bl, 0
    jnc .clean
    mov bl, 1
.clean:
    xor al, al
    call clk_rp_get
    popf
    or bl, bl
    jnz .no                     ; a bad digit, not a torn read
    cmp al, bh
    je .ok
    loop .try
.no:
    pop cx
    pop bx
    pop ax
    stc
    ret
.ok:
    pop cx
    pop bx
    pop ax
    clc
    ret

; -----------------------------------------------------------------------------
; clk_rp_probe - is the chip at 2C0h an RP5C01, and is it OUR clock?
; out: CF = 0 present and identified; preserves all registers
;
; **The whole gate is agreement with the BIOS**, and that is what makes this
; rung safe on a machine whose 2C0h holds something else entirely. Matching
; the hour, the day, the month AND the year confirms the chip, the base
; address, the direct (rather than latched) addressing mode and the page in
; one test, without writing a single byte. Seconds and minutes are left out
; because they can legitimately tick between the two reads.
;
; A chip parked on any page but 0 is refused rather than moved: moving it is
; a write, and this runs before we know what we are talking to.
;
; The two year digits are a SOFTWARE convention, not silicon - the chip has
; no century - so both of the conventions in the wild are tried and the one
; that agrees is remembered in [clk_rpep], because clk_rp_write has to store
; the year back the same way the machine's own ROM reads it.
; -----------------------------------------------------------------------------
clk_rp_probe:
    push ax
    call clk_xt_charge
    mov al, CLK_RP_MODE
    call clk_rp_get
    test al, 0x03
    jnz .no
    call clk_rp_fields
    jc .no
    mov al, [clk_tb_h]
    cmp al, [clk_rf_h]
    jne .no
    mov al, [clk_tb_d]
    cmp al, [clk_rf_d]
    jne .no
    mov al, [clk_tb_mo]
    cmp al, [clk_rf_mo]
    jne .no
    mov byte [clk_rpep], 0      ; convention A: the digits are year mod 100,
    call clk_rp_year            ; and the century is the reference's
    mov ax, [clk_tb_y]
    cmp ax, [clk_rf_y]
    je .yes
    mov byte [clk_rpep], 1      ; convention B: the digits are year - 1980,
    call clk_rp_year            ; which is what the one documented model of
    mov ax, [clk_tb_y]          ; a sibling Toshiba machine uses
    cmp ax, [clk_rf_y]
    jne .no
.yes:
    pop ax
    clc
    ret
.no:
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; clk_rp_year - [clk_tb_y] from [clk_rpyy] under convention [clk_rpep]
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
clk_rp_year:
    push ax
    push bx
    push dx
    mov al, [clk_rpyy]
    xor ah, ah
    cmp byte [clk_rpep], 0
    jne .e80
    mov bx, ax
    mov ax, [clk_rf_y]
    mov dl, 100
    div dl                      ; AL = the reference century
    xor ah, ah
    mul dl
    add ax, bx
    jmp short .out
.e80:
    add ax, CLK_YMIN
.out:
    mov [clk_tb_y], ax
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; clk_bios_dnone - the refusal trampoline the first four of clk_bios_read's
; validations share (clk_at_dcno's shape, above): -9.  Cold by construction -
; a BIOS that answers int 1Ah at all passes every one of them, and one that
; does not costs the tier, not a redraw.
; -----------------------------------------------------------------------------
clk_bios_dnone:
    jmp clk_bios_read.none


; =============================================================================
; Tier CLK_T_BIOS (4): int 1Ah, the BIOS - probed for its answer SECOND
; (rung 3 is checked against it) and adopted as a tier LAST
; =============================================================================
; -----------------------------------------------------------------------------
; clk_bios_read - read the BIOS clock into clk_tb_*
; in:  nothing
; out: CF = 0 and the scratch filled; CF = 1 and the scratch is PARTLY
;      written - the fields validated before the failing one are already in
;      it. That is harmless and deliberate: clk_tb_* is module-private and
;      clk_commit is its only reader, and clk_commit runs only after a CF = 0
;      read. The "nothing written" guarantee belongs to the LIVE clock, not
;      to this buffer.
; clobbers: nothing else (flags)
;
; Deliberately paranoid (SPEC.md 37): the machines this OS targets are
; exactly the ones that may have no CMOS clock at all, and a BIOS that does
; not implement an int 1Ah function may simply iret, leaving CF and the
; registers as it found them. So CX/DX are poisoned and CF is set before
; each call, and every byte must be valid packed BCD and in range.
; -----------------------------------------------------------------------------
clk_bios_read:
    push ax
    push bx
    push cx
    push dx

    ; --- time: AH=02h, CH/CL/DH = hour/min/sec BCD ---------------------------
    mov cx, 0xFFFF
    mov dx, 0xFFFF
    mov ah, 0x02
    stc
    int 0x1a
    jc clk_bios_dnone           ; "clock not operating"
    cmp cx, 0xFFFF
    je clk_bios_dnone           ; poison survived: the call did nothing
    mov al, ch
    call clk_bcd
    jc clk_bios_dnone
    cmp al, 23
    ja clk_bios_dnone
    mov [clk_tb_h], al
    mov al, cl
    call clk_bcd
    jc .none
    cmp al, 59
    ja .none
    mov [clk_tb_mi], al
    mov al, dh
    call clk_bcd
    jc .none
    cmp al, 59
    ja .none
    mov [clk_tb_s], al

    ; --- date: AH=04h, CH/CL = century/year BCD, DH/DL = month/day ----------
    mov cx, 0xFFFF
    mov dx, 0xFFFF
    mov ah, 0x04
    stc
    int 0x1a
    jc .none
    cmp cx, 0xFFFF
    je .none
    mov bl, 0                   ; the century, if this BIOS keeps one. A byte
    mov al, ch                  ; that does not decode is NOT fatal - some
    call clk_bcd                ; BIOSes simply do not maintain it, and
    jc .cwin                    ; clk_yr_join's window covers SPEC.md 37's own
    cmp al, 19                  ; 1980..2099 range without it. This is CMOS 32h
    jb .cwin                    ; again, read for us instead of by us, so it
    cmp al, 20                  ; goes stale in exactly the same way
    ja .cwin
    mov bl, al
.cwin:
    mov al, cl                  ; year within the century
    call clk_bcd
    jc .none
    cmp al, 99
    ja .none
    mov bh, al
    mov al, dh                  ; month
    call clk_bcd
    jc .none
    or al, al
    jz .none
    cmp al, 12
    ja .none
    mov [clk_tb_mo], al
    mov al, dl                  ; day
    call clk_bcd
    jc .none
    or al, al
    jz .none
    cmp al, 31
    ja .none
    mov [clk_tb_d], al
    mov al, bl                  ; AL = the century (0 = none), BL = the two
    mov bl, bh                  ; digits: clk_yr_join's argument pair
    call clk_yr_join
    mov [clk_tb_y], ax
    clc
    jmp .out
.none:
    stc
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%endif                          ; OS88_RTC


; -----------------------------------------------------------------------------
; clk_bcd - packed BCD byte to binary
; in:  AL = BCD
; out: AL = value, CF = 1 if either nibble is not a decimal digit
; clobbers: nothing else
; -----------------------------------------------------------------------------
clk_bcd:
    push cx
    mov ch, al
    and al, 0x0F
    cmp al, 10
    jae .bad
    mov cl, 4
    shr ch, cl
    cmp ch, 10
    jae .bad
    mov cl, ch                  ; AL += CH * 10
    add ch, ch
    add ch, ch
    add ch, ch                  ; CH * 8
    add ch, cl
    add ch, cl                  ; + CH * 2
    add al, ch
    clc
    jmp .out
.bad:
    stc
.out:
    pop cx
    ret
section .text

; -----------------------------------------------------------------------------
; The RTC WRITE half is not here (SPEC.md 37.94). clk_rtc_write and the four
; rungs' writers are in kernel/clockw.inc, %included from ctrl.inc's `.modc`,
; so they ship in CTRL.DRV and are in RAM only while the Control Panel is
; open - which is the only thing that has ever asked for a clock to be set.
; What stayed is above and below: the tick, the snapshot, the bar's formatter,
; and the six port helpers the BOOT OVERLAY needs as well as that module.
; -----------------------------------------------------------------------------

; -----------------------------------------------------------------------------
; clk_tick - advance the clock from the PIT tick counter
; in:  nothing (UI task only)
; out: AL = change mask (SPEC.md 37): bit0 = a second was added,
;      bit1 = the MENU BAR'S TEXT changed and may be redrawn - and ZF = 1
;      exactly when AL = 0, which ui_task's one call reads instead of an
;      `or al, al`: the `or al, ah` at .pend is the last flag-writer, and
;      nothing that writes a flag may be put between it and the `ret`
; clobbers: AX only
;
; The SPEC.md 14 accumulator idiom, which is what makes the PIT's tick add
; up to real seconds: delta ticks (wrap-safe subtraction) times CLK_TMUL,
; kept as a 32-bit value because one long gfx_lock starvation - a held-open
; menu - can owe more than 65535 units, then DIV CLK_TDIV for whole seconds
; owed and the new remainder. The tick is 1,193,182 / 65,536 = 18.206482 Hz
; and 21,247 / 1,167 = 18.206512 is the closest ratio with a 16-bit divisor
; (0.0001 s a day); the old 182 / 10 gained 31 s a day. Worst case delta =
; 65535 (the subtraction's own range) and remainder 21,246: 76,500,591 /
; 21,247 = 3,600, so the DIV cannot fault.
;
; The two bits are separate because that IS the seconds setting: with the
; seconds hidden the bar's text is unchanged 59 seconds out of 60, and
; ui_task must not take the gfx lock for them - the cursor blink that comes
; with the lock is exactly the flicker the setting removes (SPEC.md 13).
; -----------------------------------------------------------------------------
clk_tick:
    push cx
    push dx                     ; ...and NOT BX. THE MASK LIVES IN AL and the
                                ; parked minute in AH, so every `or` and the
                                ; `test` are the 2-byte accumulator forms
                                ; where the BL ones were 3, and BX is never
                                ; written at all
    mov ax, [ticks]
    sub ax, [clk_last]          ; delta, safe across the 65536 wrap
    add [clk_last], ax          ; clk_last += delta IS clk_last = ticks, in
                                ; wrapping 16-bit arithmetic, and it cannot
                                ; tear: IRQ0 writes [ticks] and never this,
                                ; and both writers of [clk_last] are UI-task
    mov dx, CLK_TMUL
    mul dx                      ; DX:AX = delta * CLK_TMUL
    add ax, [clk_acc]
    adc dx, 0
    mov cx, CLK_TDIV
    div cx                      ; AX = whole seconds owed, DX = leftover
    mov [clk_acc], dx
    xchg cx, ax                 ; CX = the seconds (one byte: AX is zeroed
    xor ax, ax                  ; next anyway - kernel size pass 18, -1);
                                ; AL = the mask being built, AH = the minute
    jcxz .pend
    inc ax                      ; a second passed (AX was 0: `inc ax` is the
                                ; `or al, 1` in one byte, kernel size pass 18)
    mov ah, [clk_min]           ; the minute to compare against afterwards
    cmp cx, 60
    jb .adv
    or al, 2                    ; a whole minute or more owed in one go: the
                                ; minute VALUE may land where it started
                                ; (an hour of held-open menu), so decide now
.adv:                           ; ONE SECOND, carried through the whole
                                ; date: clk_inc_sec, written in this loop -
                                ; its one caller - since kernel size pass 21
                                ; (-4: the call and the `ret`). One whole
                                ; carry chain per critical section (SPEC.md
                                ; 37): a reader may only ever see the clock
                                ; before or after a second, never halfway
                                ; through one - and the window is EACH
                                ; second's, never the catch-up loop's, so it
                                ; stays short when an hour of held-open menu
                                ; is owed. AX banked: both halves survive
    push ax
    push bx
    pushf
    cli
    mov bx, clk_sec             ; THREE ADJACENT BYTES, walked rather than
                                ; named: sec, min and hour are declared in
                                ; that order and clk_snapshot already reads
                                ; sec+min and hour+day as WORDS and says so,
                                ; so this is a second reader of an invariant
                                ; the file already has rather than a new one.
                                ; `[bx]` addresses DS, which IS KERNEL_SEG
                                ; here - this is .text and not a BP form.
    mov ax, 0x0200 + 60         ; the SECONDS and the MINUTES are one loop:
.sm:                            ; AL = their bound, AH = how many of them
    inc byte [bx]
    cmp [bx], al
    jb .secd
    mov byte [bx], 0
    inc bx
    dec ah
    jnz .sm                     ; ...and BX = clk_hour after both
    inc byte [bx]
    cmp byte [bx], 24
    jb .secd
    mov byte [bx], 0            ; ...the hour wrapped, so carry the DAY - and
                                ; carry it OFF THE SAME BX. day, month, rtc,
                                ; dirty and year are the five fields declared
                                ; after clk_hour, which is the invariant
                                ; clk_snapshot already reads sec+min and
                                ; hour+day as words on; this is a second
                                ; reader of it, not a new one. clk_inc_day
                                ; used to be a separate routine that named all
                                ; three absolutely - 4 bytes for an
                                ; `inc byte [abs]`, 5 for a `cmp`, 5 for a
                                ; `mov` - and was called from here and from
                                ; nowhere else in the tree
    inc byte [bx+1]             ; clk_day
    mov al, [bx+2]              ; clk_mon
    call clk_mlen               ; AL = this month's length; banks BX, and its
                                ; AH is the caller's either way
    cmp [bx+1], al
    jbe .secd
    mov byte [bx+1], 1
    inc byte [bx+2]
    cmp byte [bx+2], 12
    jbe .secd
    mov byte [bx+2], 1
    inc word [bx+5]             ; clk_year - hour+5 since the pad above it
                                ; went (see the .bss declarations)
.secd:
    popf
    pop bx
    pop ax
    loop .adv
                                ; (no `test al, 2 / jnz .pend` for "already
                                ; decided": each arm below either sets the bit
                                ; again or leaves it, so the mask is the same
                                ; without the test - kernel size pass 21, -4)
    cmp ah, [clk_min]
    jne .barchg                 ; the minute (or something above it) rolled
    cmp byte [clk_secs], 0
    je .pend                    ; seconds hidden: the bar reads the same
.barchg:
    or al, 2
.pend:
    xor ah, ah                  ; TEST AND CLEAR IN ONE INSTRUCTION: the
    xchg ah, [clk_barq]         ; pending request comes back in AH and the
    add ah, ah                  ; flag is left 0. The DOUBLE is what puts it
    or al, ah                   ; in bit 1 - which is why [clk_barq]'s domain
                                ; is {0,1} and its declaration says so
                                ; (SPEC.md 37). `xchg r8,m8` asserts LOCK on
                                ; an 8086: harmless, there is no other bus
                                ; master, and the byte is UI-task-only anyway
    pop dx
    pop cx
    ret                         ; AL = the mask, per the contract. AH is left
                                ; 0 or 2 rather than always 0 - inside "Out:
                                ; AL ... clobbers AX only", and the one caller
                                ; reads AL alone

; -----------------------------------------------------------------------------
; clk_mlen - days in a month of the CURRENT year
; in:  AL = month, 1..12
; out: AL = 28..31
; clobbers: nothing else (flags)
; The leap rule is `year AND 3`, which is exact over CLK_YMIN..CLK_YMAX: the
; only century year in the range is 2000, and it is a leap year.
; -----------------------------------------------------------------------------
clk_mlen:
    cmp al, 2                   ; February is the BRANCH, and it is first now
    jne .mask                   ; so the arithmetic below may spend AL
    test byte [clk_year], 3     ; low byte carries bits 0..1 - and `mov`
    mov al, 28                  ; writes no flag, so the test still decides
    jnz .out
    inc al
.out:
    ret
.mask:                          ; THE ELEVEN OTHERS AS A PARITY, NOT A MASK
    cmp al, 8                   ; (kernel size pass 17, -10). A month has 31
    adc al, 0                   ; days when it is ODD below August and EVEN
    and al, 1                   ; from August on (Jan Mar May Jul | Aug Oct
    xor al, 31                  ; Dec), so add the borrow of `cmp al, 8` - 1
    ret                         ; below August - and the low bit is 0 exactly
                                ; for a 31-day month: 31 XOR it is 31 or 30.
                                ; Twelve `db`s became an immediate mask (pass
                                ; 3) and the mask became this, and
                                ; tests/unit/t_mlen.py still reads the twelve
                                ; numbers back out of build/kernel.bin.
                                ;
                                ; AL ALONE, AND THAT IS LOAD-BEARING: AH is
                                ; LIVE across both calls from ctrl.inc's
                                ; clk_fld_adj, where it carries the +1/-1
                                ; step that clk_step adds, and BX is
                                ; clk_inc_sec's row pointer. The mask needed
                                ; a 16-bit register to shift, which is why it
                                ; banked BX and CX; this needs none. A month
                                ; outside 1..12 never arrives (every rung and
                                ; the carry keep it in range); 0 and 13 give
                                ; 30 as the mask did

; -----------------------------------------------------------------------------
; clk_snapshot - take a consistent copy of the clock for the formatters
; in:  nothing
; out: nothing (clk_sn_* updated)
; clobbers: nothing (flags only)
;
; The reader half of SPEC.md 37's ownership rule. Everything a formatter
; reads comes out of this copy, taken in one pushf/cli window, so a reader
; pre-empted mid-format can never mix a pre-carry field with a post-carry
; one. The pairs are copied as words because the fields are laid out
; adjacent for exactly that reason.
; -----------------------------------------------------------------------------
clk_snapshot:
    push ax
    pushf
    cli
    mov ax, [clk_sec]           ; sec + min
    mov [clk_sn_sec], ax
    mov ax, [clk_hour]          ; hour + day
    mov [clk_sn_hour], ax
    mov al, [clk_mon]
    mov [clk_sn_mon], al
    mov ax, [clk_year]
    mov [clk_sn_year], ax
    popf
    pop ax
    ret

; -----------------------------------------------------------------------------
; clk_fmt - format the whole clock for the menu bar (SPEC.md 12.1)
; in:  nothing
; out: SI = clk_str, CX = its length; 18..24 glyphs + NUL, in the live form:
;      'Mmm DD YYYY  HH:MM', plus ':SS' if [clk_secs], and in 12-hour mode
;      the hour 1..12 with NO leading zero and a trailing ' AM'/' PM'
; clobbers: nothing else
; Snapshots first, so the whole line is one instant. The width varies, which
; is why menu_bar_clock right-aligns it in a fixed cell (SPEC.md 12.1).
; -----------------------------------------------------------------------------
clk_fmt:
    push ax
    push bx                     ; ...and NOT DX: it is never named in this
                                ; routine and none of the six callees writes
                                ; it. (CX is not banked either - the length is
                                ; an OUTPUT now)
    call clk_snapshot
    mov bx, clk_str             ; SI is an OUTPUT, loaded at .end: clk_put_mon
                                ; spends it, and so needs no bank of its own
                                ; (kernel size pass 18, -1 net)
    mov al, [clk_sn_mon]
    call clk_put_mon
    mov byte [bx], ' '
    inc bx
    mov al, [clk_sn_day]
    call clk_put2
    mov byte [bx], ' '
    inc bx
    mov ax, [clk_sn_year]
    call clk_put4
    mov ah, [clk_h12]           ; READ ONCE, HERE, and here for a reason:
                                ; clk_put4 above is the only instruction in
                                ; the routine that loads a full AX, and every
                                ; callee below either banks AX (clk_put2,
                                ; clk_colon2, clk_put_mon) or touches AL alone
                                ; (clk_h12h, clk_ampm). Two 5-byte
                                ; `cmp byte [clk_h12],0` become two 2-byte
                                ; `or ah,ah`
    mov word [bx], '  '         ; the double gap, one store: clk_str is a byte
    inc bx                      ; buffer and the 8086 needs no alignment for a
    inc bx                      ; word store, so BX being odd here is fine.
                                ; Two `inc bx` are 2 bytes; `add bx,2` is 3

    mov al, [clk_sn_hour]       ; --- the hour, in the live form ---
    or ah, ah
    je .h24
    call clk_h12h               ; AL = 1..12
    cmp al, 10
    jae .h24                    ; two digits: the padded path writes it
    add al, '0'                 ; one digit, and NO leading zero: prose, not
    mov [bx], al                ; a fixed-width field (SPEC.md 37)
    inc bx
    jmp .min
.h24:
    call clk_put2
.min:
    mov al, [clk_sn_min]
    call clk_colon2             ; ':' then the pair, in one call

    cmp byte [clk_secs], 0      ; --- seconds, only if the setting says so ---
    je .mer
    mov al, [clk_sn_sec]
    call clk_colon2

.mer:                           ; --- ' AM' / ' PM' in 12-hour mode ---
    or ah, ah
    je .end
    mov byte [bx], ' '
    inc bx
    mov al, [clk_sn_hour]
    call clk_ampm               ; AL = 'A' or 'P'
    mov ah, 'M'                 ; ...and the 'M' beside it in ONE word store:
    mov [bx], ax                ; AH's [clk_h12] has been read for the last
    inc bx                      ; time two lines up (-1)
    inc bx
.end:
    mov byte [bx], 0
    mov cx, bx                  ; ...and the LENGTH, which is free here: BX is
    mov si, clk_str             ; the pointer the NUL just went through, and
    sub cx, si                  ; both callers walked the string again for it
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; The FIELD EDITOR is not here (SPEC.md 37.93). clk_fld_str, clk_fld_adj and
; clk_step are still SPEC.md 37's and still called clk_*, but they are
; assembled into ctrl.inc's `.modc` and ship in CTRL.DRV: the Date/Time page
; is their only caller, and `.modc`'s offset 0 has to be that module's header
; - which a block in THIS file, %included first, would sit in front of.
;
; What stayed is what the MENU BAR also needs: clk_mlen and the five
; formatters below, reached from the module through the cw_clk_* thunks in
; kernel.asm.
; -----------------------------------------------------------------------------

; -----------------------------------------------------------------------------
; clk_h12h - a 0..23 hour as it reads on a 12-hour clock
; in:  AL = 0..23
; out: AL = 1..12 (midnight and noon both read 12)
; clobbers: nothing else (flags)
; -----------------------------------------------------------------------------
clk_h12h:
    sub al, 12                  ; 13..23 -> 1..11, and ABOVE is done (kernel
    ja .out                     ; size pass 21, -2: it was a compare, a jump
    add al, 12                  ; and an `or`). 0..12 come back as they were,
    jnz .out                    ; and 1..12 read as they are
    mov al, 12                  ; 00:xx is 12 AM, 12:xx is 12 PM
.out:
    ret

; -----------------------------------------------------------------------------
; clk_ampm - which half of the day an hour is in
; in:  AL = 0..23
; out: AL = 'A' or 'P' (the caller appends the 'M')
; clobbers: nothing else (flags)
; -----------------------------------------------------------------------------
clk_ampm:
    cmp al, 12
    mov al, 'A'
    jb .out
    mov al, 'P'
.out:
    ret

; -----------------------------------------------------------------------------
; clk_put_mon - write a 3-char month name at DS:BX, advancing BX
; in:  AL = month 1..12, BX = destination
; out: BX advanced by 3
; clobbers: AX (kernel size pass 17: neither caller reads it after -
;           clk_fmt loads AL afresh and clk_fld_str pops its own) and SI
;           (pass 18: clk_fmt loads its SI output afterwards and CTRL.DRV's
;           clk_fld_str reloads its at .done - the bank was nobody's)
; -----------------------------------------------------------------------------
clk_put_mon:
    mov ah, 3                   ; ONE CONSTANT, TWICE: the multiply's and the
    mul ah                      ; loop count's. AX = month * 3 (AH = 0, the
    xchg si, ax                 ; month being 1..12) - one cell PAST the one
    mov ah, 3                   ; we want, which the -3 below pays for; and AH
.c:                             ; counts where CX did (kernel size pass 17, -5)
    mov al, [clk_mnames-3+si]   ; THE TABLE BASE FOLDS INTO THE LOAD'S OWN
    mov [bx], al                ; DISPLACEMENT: a `dec al` and an
    inc si                      ; `add si, clk_mnames` outside the loop were 6
    inc bx                      ; bytes for what one 4-byte load does. NASM
    dec ah                      ; folds `clk_mnames-3` at assembly time; the
    jnz .c                      ; address is only ever formed with SI >= 3,
                                ; and a month of 0 reads the same three bytes
                                ; before the table that the old `dec al` did
    ret

; -----------------------------------------------------------------------------
; clk_colon2 - a ':' and then a zero-padded pair at DS:BX (SPEC.md 12.1's time
;              separator), advancing BX by 3
; in:  AL = value 0..99, BX = destination
; clobbers: nothing else - it is clk_put2's contract from here down
;
; NOTHING MAY BE INSERTED BETWEEN THIS AND clk_put2. The fall-through IS the
; saving, and an edit that puts an instruction here prints a stray colon
; rather than failing to assemble - the same shape, and the same warning, as
; osapi_gfx_fill_pat and gfx_line already carry.
; -----------------------------------------------------------------------------
clk_colon2:
    mov byte [bx], ':'
    inc bx
; -----------------------------------------------------------------------------
; clk_put2 - write a 2-digit zero-padded number at DS:BX, advancing BX
; in:  AL = value 0..99, BX = destination
; out: BX advanced by 2
; clobbers: nothing else
; -----------------------------------------------------------------------------
clk_put2:
    push ax
    aam                         ; AH = tens, AL = ones
    add ax, 0x3030              ; both to ASCII, leading zero for free
    mov [bx], ah
    inc bx
    mov [bx], al
    inc bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; clk_put4 - write a 4-digit zero-padded number at DS:BX, advancing BX
; in:  AX = value 0..9999, BX = destination
; out: BX advanced by 4
; clobbers: CX (kernel size pass 17, -2: clk_fmt's CX is an OUTPUT it sets
;           after this, and ctrl.inc's clk_fld_str, the other caller, banks it
;           round the call in the module, where a byte is not resident)
; -----------------------------------------------------------------------------
clk_put4:
    push ax
    mov cl, 100
    div cl                      ; AL = hundreds, AH = remainder
    call clk_put2               ; the century pair - and no bank around it:
    mov al, ah                  ; clk_put2 pushes AX itself ("clobbers:
    call clk_put2               ; nothing else"), so AH is still the remainder
    pop ax
    ret


; =============================================================================
; The block a test package reads (registry tag 'CK', SPEC.md 37.92)
;
; The ladder walks four rungs against silicon that is not in this container
; and not in either emulator the project uses: QEMU has an MC146818 and
; nothing else, and RTC=ns exercises only the REJECTION of an absent chip.
; So when the 5150's SixPakPlus stops being detected there is no instrument
; anywhere but the machine, and the symptom - the fallback date - is the same
; one byte whichever of seven gates refused.
;
; It is unconditional and not knob-built, for SPEC.md 9.4.2's reason exactly:
; the field machine is sent a kernel with no knob set, so behind a knob this
; would be absent from every disk that matters. Eleven bytes.
;
; All of it is written from the boot overlay, whose DS is KERNEL_SEG, so these
; are ordinary DS-relative stores; and all of it is in .text with real
; initialisers, because -f bin zeroes nothing and 'the probe never ran' has
; to be distinguishable from 'gate 0 refused'.
; -----------------------------------------------------------------------------
clk_dbg_blk:
    dw DBG_TAG_CLOCK            ; 'CK' - the magic, and the block's own first
    dw clk_dbg_span             ; word, so a reader can check where it landed

clk_dbg_span:
clk_dbg_tier db 0               ; CLK_T_*: the rung that answered. 0 = none,
                                ; and the machine is on the fallback date
clk_dbg_ref  db 0               ; int 1Ah answered, so rung 3 was eligible and
                                ; the BIOS rung has an answer. 0 on an XT
clk_dbg_step db 0               ; how far clk_ns_probe got: 0 = it never ran
                                ; (an earlier rung claimed), 1..7 = the gate
                                ; that refused, FF = it passed
clk_dbg_r00  db 0               ; register 00h as found: the MM58167 has no
                                ; units digit there, so the low nibble is 0
clk_dbg_r08  db 0               ; RAM 08h as found: likewise no low nibble
clk_dbg_sig  db 0               ; what 0Dh answered to AAh. 0A is the part;
                                ; AA is GLaTICK's author's doubt come true
clk_dbg_r08w db 0               ; what 08h answered to FFh. F0 is the part; a
                                ; 4-bit chip stores the low nibble instead
CLK_DBG_SPAN equ ($ - clk_dbg_span)
%if CLK_DBG_SPAN != 7
  %error "clock: SPEC.md 37.92 block - the published span is not 7 bytes"
%endif

; -----------------------------------------------------------------------------
section .bss

clk_sec:    resb 1              ; 0..59      \ the live clock; only the UI
clk_min:    resb 1              ; 0..59       | task writes any of it
clk_hour:   resb 1              ; 0..23       |
clk_day:    resb 1              ; 1..31       |
clk_mon:    resb 1              ; 1..12       |
%if clk_min - clk_sec != 1 || clk_hour - clk_sec != 2 || clk_day - clk_sec != 3 || clk_mon - clk_sec != 4
%error "clock: ctrl.inc's clk_fld_adj finds field f at (4 or 5) - f past clk_sec, and osapi_clk_get_x reads min+hour and day+month as words (and AH = clk_sec off a word at clk_sec - 1)"
%endif
clk_rtc:    resb 1              ; 1 = a usable hardware RTC was found
clk_dirty:  resb 1              ; 1 = the clock was set; write the RTC
clk_year:   resw 1              ; CLK_YMIN..CLK_YMAX. NO PAD ABOVE IT: the one
                                ; that used to sit here "kept the words below
                                ; even-aligned", which buys nothing on the
                                ; target - the 8088's external bus is 8 bits
                                ; wide, so every word access is two bus cycles
                                ; at ANY address (the penalty people remember
                                ; is the 8086's). It had no reader, no writer
                                ; and no %if, and no neighbour's word store
                                ; covered it: the widest access anywhere near
                                ; is clk_snapshot's `[clk_hour]`, which is
                                ; hour+day and stops three bytes short

; --- display settings (SPEC.md 37): boot defaults in clk_init; on kern_big
; --- SYSTEM.CFG's 'CH' and 'CS' records persist them (SPEC.md 51.5)
clk_h12:    resb 1              ; 0 = 24-hour, 1 = 12-hour + AM/PM
clk_secs:   resb 1              ; 0 = the menu bar hides seconds, 1 = shows
clk_barq:   resb 1              ; sticky: the bar's text is stale (an edit or a
                                ; settings toggle), folded into the next
                                ; clk_tick's change mask and cleared there.
                                ;
                                ; ITS DOMAIN IS {0, 1} AND NOTHING ELSE.
                                ; clk_tick drains it with `xor ah,ah / xchg
                                ; ah,[clk_barq] / add ah,ah` - a test-and-clear
                                ; in one instruction that DOUBLES the byte into
                                ; mask bit 1. A 2 stored here would set bit 2
                                ; instead, and 0x80 would double to 0 and lose
                                ; the request silently, with no fault and no
                                ; wrong pixel - just a menu bar that stops
                                ; following an edit. Every writer in the tree
                                ; stores 0 or 1 (clock.inc's clk_init,
                                ; ctrl.inc twice); a new one must too, or it
                                ; owes clk_tick a compare instead
                                ;
                                ; (A clk_bpad byte used to follow, "keeping the
                                ; words below even-aligned" - see clk_year)
clk_last:   resw 1              ; last [ticks] sample
clk_acc:    resw 1              ; tick remainder, in 1/CLK_TMUL ticks
%if clk_mon - clk_day != 1 || (clk_acc + 2 - clk_sec) & 1 || clk_rtc < clk_sec || clk_rtc > clk_acc || clk_dirty < clk_sec || clk_dirty > clk_acc || clk_year < clk_sec || clk_year > clk_acc || clk_h12 < clk_sec || clk_h12 > clk_acc || clk_secs < clk_sec || clk_secs > clk_acc || clk_barq < clk_sec || clk_barq > clk_acc || clk_last < clk_sec
  %error "clock: clk_init zeroes clk_sec..clk_acc as one even run of words and stores day+month as one word"
%endif

clk_sn_sec:  resb 1             ; clk_snapshot's copy - the ONLY thing the
clk_sn_min:  resb 1             ; formatters read. Same order and adjacency
clk_sn_hour: resb 1             ; as the live fields above: the snapshot
clk_sn_day:  resb 1             ; copies sec+min and hour+day as words
clk_sn_mon:  resb 1
clk_sn_year: resw 1             ; ...and no pad above this one either
%if clk_sn_min - clk_sn_sec != 1 || clk_sn_hour - clk_sn_sec != 2 || clk_sn_day - clk_sn_sec != 3 || clk_sn_mon - clk_sn_sec != 4
%error "clock: ctrl.inc's clk_fld_str finds field f at (4 or 5) - f past clk_sn_sec"
%endif

; --- the RTC ladder (SPEC.md 37.90) ------------------------------------------
clk_tier:   resb 1              ; CLK_T_*: which rung answered. [clk_rtc] is
                                ; still the yes/no every caller tests
clk_cent:   resb 1              ; the AT chip's century byte at CMOS 32h if
                                ; this BIOS keeps one, 0 if it does not -
                                ; clk_at_write must not invent one
%ifdef OS88_RTC                 ; (the four rungs' own state: kern_small has
                                ; no rung to keep it for - kernel size pass 13)
clk_rb:     resb 1              ; the AT chip's Register B, as we found it:
                                ; DM and 24/12 are read and obeyed, never set
clk_rbin:   resb 1              ; 0 = decode the raw bytes as BCD, else binary
clk_rpep:   resb 1              ; the RP5C01 has no century, so 0 = its two raw
                                ; year digits are year mod 100 and 1 = they are
                                ; year - CLK_YMIN. Which one is a software
                                ; convention, and clk_rp_probe settles it by
                                ; asking which one agrees. (The digits
                                ; themselves, [clk_rpyy], are probe-lifetime
                                ; and are overlaid below)
clk_rp24:   resb 1              ; ...and bit 0 = the chip is running 24-hour,
                                ; read at write time by clk_rp_hour. (A
                                ; clk_rp_pd byte used to follow, carrying THAT
                                ; sentence as its own comment while having no
                                ; reader, no writer and no %if of its own)
%endif

CLK_STR_LEN equ 25
clk_str:    resb CLK_STR_LEN    ; the bar's line, longest form 24 glyphs + NUL
                                ; (drawn under the gfx lock, UI task only).
                                ; 24 is counted off clk_fmt itself: 'Mmm' 3 +
                                ; ' ' 1 + DD 2 + ' ' 1 + YYYY 4 + '  ' 2 +
                                ; hour <= 2 + ':' 1 + MM 2 + ':SS' 3 if
                                ; [clk_secs] + ' AM' 3 if [clk_h12]
clk_fbuf:   resb 5              ; one field's text, same ownership. The widest
                                ; field is the year: cw_clk_put4's four
                                ; characters and clk_fld_str's NUL

; --- THE RTC PROBE'S SCRATCH, OVERLAID ON clk_str ----------------------------
; Twenty-four bytes that exist only while clk_probe runs, declared into the
; menu bar's line rather than beside it. The two lifetimes cannot meet, and
; the proof is in BOTH directions rather than one:
;
; (a) NOTHING WRITES clk_str BEFORE THE PROBE HAS RETURNED. clk_str is named
;     at exactly two places in the tree, both inside clk_fmt (.text), and
;     clk_fmt at three, menu.inc's menu_bar_text and menu_sound and
;     toast.inc's toast_place. kmain is a straight line: OVLCALL clk_init is at MARK 6,
;     menu_init a hundred lines later, and the first wm_paint_all after MARK
;     32. The loading screen is splash.inc's and names no clk_ symbol.
;
; (b) NOTHING READS THE PROBE BLOCK AFTER IT. Every reference to every name
;     below is in this file's .ovl - checked by section, not by eye - and
;     .ovl is dead at drv_boot's first mount, itself before MARK 32. No host
;     tool names one either: tests/ reads clk_dirty, clk_tier, clk_h12,
;     clk_fbuf and clk_sn_sec by symbol and nothing else here.
;
; Not one instruction changes: every access was already an absolute
; DS-relative [clk_tb_x] and still is. clk_tb_p and clk_rf_p - two alignment
; pads with no reader - simply stop existing, which is why the live span is 22
; where the declarations were 24.
; -----------------------------------------------------------------------------
clk_tb_h    equ clk_str + 0     ; every rung's read lands here first, and
clk_tb_mi   equ clk_str + 1     ; clk_commit is the only thing that adopts it
clk_tb_s    equ clk_str + 2
clk_tb_mo   equ clk_str + 3
clk_tb_d    equ clk_str + 4
clk_tb_y    equ clk_str + 5     ; a word, and at an odd offset if clk_str
                                ; lands even - which costs the 8088 nothing:
                                ; its bus is 8 bits wide, so a word is two
                                ; cycles wherever it sits
clk_rr      equ clk_str + 7     ; 7 bytes: the AT read burst's raw sec, min,
                                ; hour, day, month, year, century
clk_rf_h    equ clk_str + 14    ; the int 1Ah reference the RP5C01 probe has
clk_rf_d    equ clk_str + 15    ; to agree with, parked because every rung
clk_rf_mo   equ clk_str + 16    ; writes its own answer into clk_tb_*
clk_rf_y    equ clk_str + 17    ; a word
clk_ref     equ clk_str + 19    ; 1 = int 1Ah gave a usable answer, so the
                                ; RP5C01 gate has something to check
clk_nsrol   equ clk_str + 20    ; 1 = the MM58167's month went backwards, so
                                ; the year just corrected must go BACK on the
                                ; card or the correction repeats forever
clk_rpyy    equ clk_str + 21    ; the RP5C01's two year digits, raw

CLK_PROBE_SPAN equ 22
%if CLK_PROBE_SPAN > CLK_STR_LEN
  %error "clock: the probe scratch no longer fits clk_str"
%endif

; -----------------------------------------------------------------------------
section .cold
; -----------------------------------------------------------------------------
; osapi_clk_get - OSAPI_CLK_GET, the date and time a package may read
;                 (SPEC.md 37.96); far, DS = KERNEL_SEG (the door's RCS kind)
; out: CX = year, DH = month, DL = day, BH = hour, BL = minute, AH = second,
;      AL = bit 0 a hardware RTC was found, bit 1 12-hour display; CF = 0
;
; THE LIVE FIELDS, under cli, and NOT clk_snapshot: the clk_sn_* copy is the
; menu bar's formatters', and a package refreshing it would race their next
; format. The UI task is the clock's only writer, so from the UI task this is
; consistent - and from a worker too: every writer carries a whole second or a
; whole edit under cli, so a worker is at worst a catch-up behind. Two word reads
; ride the field order the first assertion beside the fields pins.
; -----------------------------------------------------------------------------
osapi_clk_get_x:
    pushf
    cli
    mov cx, [clk_year]
    mov dx, [clk_day]           ; DL = day, DH = month
    mov bx, [clk_min]           ; BL = minute, BH = hour
    mov ax, [clk_sec - 1]       ; AH = second: a word read is the 3-byte
    popf                        ; accumulator form where `mov ah` is 4, and
                                ; AL is overwritten below. The two settings
                                ; are read after the popf: neither is a field
                                ; a rollover can tear
    mov al, [clk_h12]           ; 0 or 1 - but SYSTEM.CFG's CFG_H12 is a
    and al, 1                   ; file's byte, so bit 0 only. clk_rtc is
    shl al, 1                   ; only ever stored as 1, by clk_init
    or al, [clk_rtc]            ; ...and the OR is the CF = 0: no `clc`
    retf                        ; (kernel size pass 13, -2)

section .text
