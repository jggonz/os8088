; =============================================================================
; os8088 - instance.inc
;
; The instance table (SPEC.md 29): one record per running application
; instance, built-in kind or loaded package. The table is the single source
; of truth for "what is running" - the dock renders from it, the Task
; Manager names tasks through it. (A package region is a heap claim owned by
; its record's slot, SPEC.md 20.1/50.3 - nothing derives occupancy from here.)
;
; Concurrency (SPEC.md 29.2, binding): records publish with an I_STATE=1
; byte store as the LAST write (task_spawn precedent); task-less instances
; are freed by the UI task under the gfx lock; task-owned instances are
; freed by task_exit's release byte, atomically with the task slot.
; Lock-held readers only dereference records read as I_STATE=1 during the
; same hold; the Task Manager snapshots under pushf/cli. Only the UI task
; allocates records, and only the UI task destroys an instance's window -
; for a task-owned one it hides it and sets the die flag, and destroys it
; once the worker has left (SPEC.md 20.6).
;
; A package instance can be on EITHER side of that split since SPEC.md 20.6:
; it is born task-less, and a window callback may claim it one worker task
; through inst_pkg_spawn. Once it has one, nothing frees it until the worker
; has left (inst_task_die: I_TASK = 0xFF and a posted close, then task_exit
; with no release byte); the UI task's close pass then frees the region and
; the record on its own stack, as for a task-less close.
; =============================================================================

; --- instance record, 32 bytes (SPEC.md 29.1) ---------------------------------
I_STATE  equ 0                  ; byte: 0 free, 1 live, 2 dying
I_FLAGS  equ 1                  ; byte: bit0 = minimized, bit1 = IF_FSMIN, bit2 = IF_DESK
IF_MIN   equ 1                  ; I_FLAGS bit0: minimized (window hidden, tile
                                ; in the dock inverted)
IF_FSMIN equ 2                  ; I_FLAGS bit1: ...and it went down from
                                ; FULLSCREEN, so the restore does not zoom
                                ; (SPEC.md 11.99.5). The outward zoom is
                                ; already suppressed without this - wm_an_ok
                                ; asks wm_fs_vis, which is true of the very
                                ; window being hidden - and the inward one is
                                ; not, because by then the latch is dropped
                                ; and the record carries the WINDOWED rect
                                ; again. An outline flying from the tile to a
                                ; splash card the user is never going to see
                                ; is a promise about where the window is
                                ; going that is not kept
IF_RAWKBD equ 8                ; I_FLAGS bit3: owner uses BIOS/guest input
IF_DESK  equ 4                  ; I_FLAGS bit2: this instance's window is a
                                ; DESK window (SPEC.md 11.103), so it has NO
                                ; dock tile (SPEC.md 30). Set by ld_alloc for an
                                ; OS88_F_DESK launch while the record is still
                                ; unpublished, then set or cleared by the
                                ; loader's step 9 off the window the entry proc
                                ; returned (desk_drop_x clears it), and zeroed
                                ; with the record by inst_alloc
I_KIND   equ 2                  ; byte: KIND_*; bit 7 = package
I_TASK   equ 3                  ; byte: task slot (SPEC.md 8), 0xFF = none
I_WIN    equ 4                  ; word: window record ptr
I_SPTR   equ 6                  ; word: builtin state ptr / package base
I_SIZE   equ 8                  ; word: package region bytes; 0 for builtins,
                                ; at most APP_MAX_SIZE = 0xFE00 (SPEC.md 20.1.1)
I_ICO_PKG equ 1                 ; the I_ICON value meaning "in this
                                ; instance's own region, at LD_HDR_SIZE": 1
                                ; can never be a real .text body pointer, the
                                ; kernel image starting well above it
I_ICON   equ 10                 ; word: 16x16 icon body ptr, 0 = generic,
                                ; I_ICO_PKG = "in this instance's own region"
                                ; - reached through inst_icon_ptr, never
                                ; dereferenced directly
I_NAME   equ 12                 ; 16 bytes: NUL-terminated copy (<= 15 chars)
I_CYC    equ 28                 ; dword: CPU cycles billed to this instance's
                                ; window callbacks (SPEC.md 8.1), zeroed at
                                ; alloc; lo word first
I_RECSZ  equ 32                 ; power of two: index<<5 via CL
%ifdef KERN_SMALL
INST_MAX equ 6                  ; SIX running instances on kern_small
                                ; (SPEC.md 11.102). The SDK's copy STAYS AT
                                ; 12, on MAX_TASKS' and MEM_MAX's rule: it is
                                ; SYS_SNAPSHOT_SIZE's input, taskmgr allocates
                                ; that buffer and osapi_sys_snapshot_x fills
                                ; it bounded by the KERNEL's figure, so a
                                ; package built at 12 reading a 6-record
                                ; snapshot OVER-allocates - which is safe -
                                ; where shrinking the SDK to match would
                                ; overflow that buffer on kern_big. One .o88
                                ; runs on both kernels (SPEC.md 24)
%else
INST_MAX equ 12                 ; mirrored in apps/os88api.inc (SPEC.md 20.9
                                ; buffer sizing) - change together, rebuild
                                ; every .o88
%endif

INST_FNSZ equ 13                ; the per-instance Standard File name below:
                                ; fdlg.inc's FD_NAMEMAX (12) plus the NUL, and
                                ; asserted against it there rather than here,
                                ; because this file is included first

; THE INDEX IS THE TABLE POSITION and nothing else - inst_launch multiplies
; it by KD_SIZE - so these are not free-floating ids that may drift from the
; rows below. The numbering has closed up twice: Note Pad (kind 1) became the
; NOTEPAD package (SPEC.md 27), the Task Manager (kind 4) the TASKMGR package
; (SPEC.md 28), and the Timer and Bounce (kinds 1 and 2, kern_big's alone
; since SPEC.md 14.6) the TIMER and BOUNCE packages (SPEC.md 14.8, 111, 112)
; - so both kernels number the same way now. **NOT AN ABI CHANGE**: the SDK
; publishes only KIND_PKG, bit 7 of SSI_KIND (apps/os88api.inc), and every
; kernel use of a kind is by NAME, so no package and no shipped .o88 can see
; a renumbering.
KIND_ABOUT   equ 0
KIND_FILES   equ 1
KIND_CTRL    equ 2
%ifdef KERN_BIG
KIND_HIBER   equ 3              ; the Hibernate window (SPEC.md 87.1): the
                                ; confirmation, and the boot-time question.
                                ; kern_big only
%endif
KIND_PKG     equ 0x80           ; bit 7: package instance

; --- osapi_sys_snapshot's buffer, a door cell (SPEC.md 20.9) ------------------
; A scheduler header, then one record per instance. Both halves are copied in
; one cli window, which is the whole reason this is a snapshot rather than a
; getter - see the routine at the foot of this file. ABI: mirrored in
; apps/os88api.inc, and every offset here is derived from MAX_TASKS (sched)
; or INST_MAX (above), so the layout follows the tables it measures.
SS_TICKS   equ 0                ; word: [ticks] at the moment of the snapshot
SS_CUR     equ 2                ; byte: the running task slot ([sch_cur])
SS_COOP    equ 3                ; byte: 0 pre-emptive, 1 cooperative (8.2)
SS_NTASK   equ 4                ; byte: MAX_TASKS, the same figure AX answers
SS_NINST   equ 5                ; byte: INST_MAX, likewise BX
SS_TSTATE  equ 6                ; MAX_TASKS bytes: T_STATE per slot
SS_TMAX    equ 16               ; the LAYOUT's ceiling on MAX_TASKS, so the
                                ; offsets below stop moving with the count:
                                ; 8 -> 14 moved SS_INST by 30 bytes, and a
                                ; TASKMGR built against the old SDK was
                                ; written past its own buffer by exactly that
SS_TCYC    equ SS_TSTATE + SS_TMAX         ; SS_TMAX dwords: MAX_TASKS dwords: sch_cycles
SS_INST    equ SS_TCYC + SS_TMAX * 4       ; ...then the instance records
%if MAX_TASKS > SS_TMAX
  %error "MAX_TASKS has outgrown the snapshot's layout: raise SS_TMAX in BOTH kernel/instance.inc and apps/os88api.inc, and every package built against the old SDK overruns its buffer"
%endif
; **THE SNAPSHOT RECORD IS THE INSTANCE RECORD** (SPEC.md 29.1.2). Every field
; below sits at its I_* offset and the stride is I_RECSZ, so the whole table
; copies with ONE `rep movsw` instead of a per-field transcription that read
; eight fields out of one layout and wrote them into another. The `%if` ladder
; underneath is what keeps the two agreeing: move an I_* field and the build
; stops here rather than in a package.
;
; Two fields exist because the record does, and neither is a promise: SSI_FLAGS
; is I_FLAGS (it was a pad byte) and SSI_WIN is the kernel's own window-record
; OFFSET, opaque to a package - read it as a "has a window" flag or not at all.
; The one field that is NOT the record's is SSI_KB, which lands on I_ICON: an
; icon pointer means nothing outside the kernel, and the KB figure is computed
; after the cli window closes, so the copy's value there is always overwritten.
SSI_STATE  equ 0                ; byte: 0 free, 1 live, 2 dying
SSI_FLAGS  equ 1                ; byte: bit 0 = minimized (it was a pad)
SSI_KIND   equ 2                ; byte: bit 7 (KIND_PKG) = package
SSI_TASK   equ 3                ; byte: the task slot, 0xFF = none
SSI_WIN    equ 4                ; word: OPAQUE - the kernel's own window record
SSI_SEG    equ 6                ; word: the region's base segment
SSI_SIZE   equ 8                ; word: region BYTES, 0 for a built-in
                                ; and at most 0xFE00 (SPEC.md 20.1.1)
SSI_KB     equ 10               ; word: KB this instance holds off the heap -
                                ; the ONE field filled outside the cli window,
                                ; and the one that is not the record's own
SSI_NAME   equ 12               ; 16 bytes, NUL-terminated
SSI_CYC    equ 28               ; dword: cycles billed to this row
SSI_RECSZ  equ 32
SYS_SNAPSHOT_SIZE equ SS_INST + INST_MAX * SSI_RECSZ
; ...and THESE are the literals apps/os88api.inc mirrors (tests/unit/t_mirror.py
; compares the two files as TEXT, so neither may be written as `equ I_STATE`).
; This is the ladder that keeps them equal to the record they copy:
%if SSI_STATE != I_STATE || SSI_FLAGS != I_FLAGS || SSI_KIND != I_KIND || \
    SSI_TASK != I_TASK || SSI_WIN != I_WIN || SSI_SEG != I_SPTR || \
    SSI_SIZE != I_SIZE || SSI_KB != I_ICON || SSI_NAME != I_NAME || \
    SSI_CYC != I_CYC || SSI_RECSZ != I_RECSZ
  %error "the snapshot record IS the instance record (SPEC.md 29.1.2) and \
osapi_sys_snapshot copies the table with one rep movsw: an I_* field has \
moved, so the copy now lands in the wrong place AND apps/os88api.inc's mirror \
is wrong. Put it back, or renumber BOTH files and rebuild every package"
%endif

; --- kind descriptor table (SPEC.md 29.3) -------------------------------------
KD_TPL   equ 0                  ; word: wm_create template ptr
KD_POOL  equ 2                  ; word: state pool base, 0 = stateless
KD_SSIZE equ 4                  ; word: pool stride, bytes per instance
KD_INIT  equ 6                  ; word: init proc or 0 - in: BX = window,
                                ; DI = state ptr (0 if stateless), SI =
                                ; record; preserves all; UI task, no lock,
                                ; window not yet visible
KD_NAME  equ 8                  ; word: NUL name string (copied to I_NAME)
KD_ICON  equ 10                 ; word: 16x16 icon body ptr, 0 = generic
KD_CAP   equ 12                 ; byte: max simultaneous instances
KD_SIZE  equ 13                 ; stride (13 since kernel size pass 19: the
                                ; KD_WFLAG byte that was 13 is the kind's
                                ; class's style word now, SPEC.md 11.104). NOT A POWER OF TWO since kernel size
                                ; pass 13: the word after KD_TPL was KD_TASK,
                                ; a built-in kind's task entry, until Bounce
                                ; (the last kind with one) became a package
                                ; (SPEC.md 14.8), and then KD_PAD, a zero kept
                                ; only so the stride stayed 16. app_launch's
                                ; `mul` is the same eleven bytes as the shift
                                ; it replaced, so the pad was a word a row

inst_kinds:                     ; indexed by KIND_* * KD_SIZE; caps are binding
    dw app_tpl_about,  0,             0,   0,                app_ttl_about
    dw inst_ico_about
    db 1                        ; About: stateless singleton
    dw fm_tpl,         fm_pool,       FS_SIZE,  fm_kinit,     fm_ttl
    dw inst_ico_disk
    db VIEW_SLOTS+1             ; Disk: FOUR of the user's windows, each with
                                ; its own FS_SIZE-byte state block and its own
                                ; claimed listing cache; resizable (its
                                ; class's style, SPEC.md 22/22.1) - PLUS ONE, the Standard File
                                ; chooser's (SPEC.md 38.1), which fm_count
                                ; does not count. The cap and fm_pool's size
                                ; are one number (files.inc's FM_NSLOT)
    dw cp_tpl,         0,             0,   cp_kinit,         cp_sname
    dw inst_ico_ctrl
    db 1                        ; Control Panel: stateless task-less singleton
%ifdef KERN_BIG
    dw hb_tpl,         0,             0,   hb_kinit,         hb_ttl
    dw 0                        ; the generic icon: it is never in the dock
    db 1                        ; Hibernate: stateless task-less singleton
                                ; (SPEC.md 87.1), painted by its module
%endif

; --- the built-in kinds' icons (SPEC.md 25/29.3) -----------------------------
; 16 mask words then 16 data words, bit 15 leftmost - icon_draw16's layout,
; the same one a package embeds in its header (SPEC.md 20.2). They show in
; the dock (SPEC.md 30). KD_ICON 0 still means "the generic icon" and still
; works; nothing in the tree uses it now except a package that ships without
; one, which apps/hello does deliberately.
; inst_ico_pool - the row VALUES the three icons below are RUNS over (size pass 4):
; each icon is bytes of (count-1) << 6 | index into this table, 32 rows in all
; (16 mask then 16 data, icon_draw16's layout), and inst_icon_ptr expands one
; into inst_icobuf - the slot a PACKAGE icon is already staged through. The
; Timer's and Bounce's rows left with their kinds (SPEC.md 14.8): the two
; packages carry the same two pictures in their headers (apps/timer,
; apps/bounce), as every package does.
inst_ico_pool:
    dw 0x0000, 0x3FFC, 0xFFFF, 0x1E78, 0x7FFE, 0x1FF8, 0xFF00, 0x7E00
    dw 0x43FE, 0x4002, 0x5FFA, 0x4C02, 0x4032, 0x4182

; inst_ico_about - the os8088 DIP chip, the same logo the System menu
; carries (menu_logo_bmp) at icon size
;   ................
;   ................
;   ...####oo####...
;   .##############.
;   ...##########...
;   .##############.
;   ...##########...
;   .##############.
;   ...##########...
;   .##############.
;   ...##########...
;   .##############.
;   ...##########...
;   ................
;   ................
;   ................
inst_ico_about:
    db 0x00, 0x01, 0xC2, 0xC2, 0x82, 0x01, 0xC0, 0x03, 0x04, 0x05
    db 0x04, 0x05, 0x04, 0x05, 0x04, 0x05, 0x04, 0x05, 0x80

; inst_ico_disk - a folder: the Disk window browses a volume, so it is
; the browser that gets an icon here, not the drive - desk.inc
; already draws the floppy on the desktop
;   ................
;   .######.........
;   .#oooo#########.
;   .#oooooooooooo#.
;   .#oooooooooooo#.
;   .#oooooooooooo#.
;   .#oooooooooooo#.
;   .#oooooooooooo#.
;   .#oooooooooooo#.
;   .#oooooooooooo#.
;   .#oooooooooooo#.
;   .#oooooooooooo#.
;   .#oooooooooooo#.
;   .##############.
;   ................
;   ................
inst_ico_disk:
    db 0x06, 0xC2, 0xC2, 0xC2, 0x42, 0x40, 0x07, 0x08, 0xC9, 0xC9
    db 0x49, 0x04, 0x40

; inst_ico_ctrl - a panel of three sliders, each knob somewhere else
;   ................
;   .##############.
;   .#oooooooooooo#.
;   .#o##########o#.
;   .#oo##oooooooo#.
;   .#oooooooooooo#.
;   .#o##########o#.
;   .#oooooooo##oo#.
;   .#oooooooooooo#.
;   .#o##########o#.
;   .#ooooo##ooooo#.
;   .#oooooooooooo#.
;   .##############.
;   ................
;   ................
;   ................
inst_ico_ctrl:
    db 0xC2, 0xC2, 0xC2, 0x42, 0x80, 0x04, 0x09, 0x0A, 0x0B, 0x09
    db 0x0A, 0x0C, 0x09, 0x0A, 0x0D, 0x09, 0x04, 0x80

; -----------------------------------------------------------------------------
; inst_init - clear the instance table and the deferred-launch byte
; in:  nothing
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
; IN THE BOOT OVERLAY (SPEC.md 2.5.2, docs/plans/LAST-DROP-BYTES.md row 18). One
; caller, kmain:4302, and zero outbound.
section .ovl
inst_init:
    push ax
    push cx
    push di
    push es
    push ds
    pop es
    xor ax, ax
    mov di, inst_tab
    mov cx, INST_MAX * I_RECSZ
    rep stosb
    mov [inst_launch], al       ; AL is still the 0 the table was cleared with
    pop es
    pop di
    pop cx
    pop ax
    retf                        ; FAR: kmain reaches this through SPLGATE1
section .text

; -----------------------------------------------------------------------------
; inst_next - THE INSTANCE TABLE'S ONE WALK (SPEC.md 29.1.1)
; in:  DI = the record just visited, or `inst_tab - I_RECSZ` to start
; out: CF = 0 and DI = the next record with I_STATE != 0 (live or dying);
;      CF = 1 and DI = one past the table - there are no more
; clobbers: DI (the output) and the flags. NOTHING ELSE, CX INCLUDED.
;
; Five walkers wrote the same five instructions - `mov di, inst_tab /
; mov cx, INST_MAX / cmp byte [di+I_STATE], 0 / je .next / add di, I_RECSZ /
; loop .scan` - around five different bodies: inst_of_seg, inst_find_kind,
; inst_park_all and app_launch's two. Written once, entered by a `call` at the
; top of each loop, it costs a site 6 bytes (`call` + the `jc`) where the frame
; cost 17.
;
; **THE BOUND IS THE POINTER AND NOT A COUNT**, which is what makes it free at
; the call sites rather than merely shorter: three of the five banked CX purely
; to hold the count, and app_launch's `.count` was reduced to counting DOWN in
; DX because CL was already the answer it was accumulating. Comparing DI
; against the table's end needs no register at all, so CX comes back to every
; one of them.
;
; A FREE record is not a walk (inst_alloc's is the one scan that wants one),
; and `I_STATE != 0` rather than `== 1` is deliberate: every converted caller
; that cares about DYING records tests I_STATE itself, which is one byte more
; in the two places that ask and nothing in the three that do not.
; -----------------------------------------------------------------------------
inst_next:
    add di, I_RECSZ
    cmp di, inst_tab + INST_MAX * I_RECSZ
    cmc                         ; CF = 1 once DI is past the last record
    jc .end
    cmp byte [di+I_STATE], 0    ; CF = 0: no unsigned byte is below 0
    je inst_next                ; a free row: keep going, no body runs
.end:
    ret

; -----------------------------------------------------------------------------
; inst_of_seg - which live package instance is running at this segment?
; in:  BX = a segment
; out: CF = 0, DI = the first KIND_PKG record, live or dying, whose I_SPTR
;      matches;
;      CF = 1 = none does (DI = one past the table)
; clobbers: DI (the output), flags - and nothing else.
;
; Two routines asked this - inst_parksafe_set of the caller's own ES, and
; inst_seg_parked of a candidate block - and neither could say it directly.
;
; IT IS THE COMPACTOR'S AGAIN. It sat above the OS88_COMPACT gate for a cycle
; because mem_own's second arm (SPEC.md 50.3.4) asked it on both kernels - the
; arm that answered for a RE-HOMED package, whose segment was not its claim's
; base. The re-home TRIMS the carve to the program now (20.12.10.5), so the
; ordinary claim-base test answers for it and that arm is gone; every caller
; left - inst_parksafe_set, inst_seg_parked, mem_region_reloc - is inside the
; gate, so this goes back inside it and kern_small gives up the 34 bytes 50.3.4
; measured it paying.
; -----------------------------------------------------------------------------
%ifdef OS88_COMPACT
inst_of_seg:
    mov di, inst_tab - I_RECSZ
.scan:
    call inst_next
    jc .out                     ; CF is already the answer this gives
    test byte [di+I_KIND], KIND_PKG
    jz .scan
    cmp [di+I_SPTR], bx
    jne .scan                   ; ...and equal is CF = 0, the answer
.out:
    ret
%endif


%ifdef OS88_COMPACT             ; THE WORKER PARK (SPEC.md 66.5) IS THE
                                ; COMPACTOR'S, and on kern_small there is no
                                ; compactor to park FOR (SPEC.md 66.0). Thirteen
                                ; routines go with it; the three API slots
                                ; below it are re-declared as refusals, because
                                ; a small-built package calls the same table at
                                ; the same offsets
; -----------------------------------------------------------------------------
; inst_park_wait - hold this worker still while the heap is compacted
; in:  DI = the calling worker's own instance record
; out: nothing (all registers and the flags preserved)
;
; SPEC.md 66.5. Sets this instance's parked byte, spins on task_yield until
; the compactor withdraws the request, and clears it again. It runs with
; [sch_lock] CLEAR by construction - mem_compact drops the lock before asking
; and takes it back after - which is what lets the yield here make progress.
;
; It cannot deadlock the machine: the request is withdrawn unconditionally on
; every path out of mem_compact, including the one where the plan turned out
; not to be worth executing. A worker that never arrives here - asleep,
; blocked on the gfx lock, or built against an SDK that predates this - simply
; keeps its claims for that pass, which is the outcome the compactor already
; has to handle.
; -----------------------------------------------------------------------------
; inst_park_hold - mark the RUNNING TASK parked, spin until the request is
;                  withdrawn, and unmark it
; in:  nothing
; out: nothing; clobbers BX and the flags, which both callers already bank
;
; PER TASK and not per instance (SPEC.md 66.5.5): a driver's worker has
; T_INST = 0xFF and no record to be parked in at all. The two callers differ
; only in the guard they ask BEFORE this - inst_pkg_alive validates DI as a
; record, inst_task_park tests [inst_parkreq] - and each keeps its own.
; -----------------------------------------------------------------------------
inst_park_hold:
    mov bl, [sch_cur]
    xor bh, bh
    mov byte [bx+sch_parked], 1
.spin:
    cmp byte [inst_parkreq], 0
    je .done
    call task_yield
    jmp short .spin
.done:
    mov byte [bx+sch_parked], 0
    ret

; (inst_park_wait, inst_park_hold's other caller, is INLINE in inst_pkg_alive
; since size pass 9 - that was its one caller, and that routine already banks
; the flags. Its notes are there.)
; -----------------------------------------------------------------------------
; inst_park_lk / inst_park_unlk - park while BLOCKED ON THE GFX LOCK (66.5.4)
; in:  nothing (the running task's own instance)
; out: nothing (all registers and the flags preserved)
;
; THE LIMIT THIS EXISTS TO LIFT. A worker parks at OSAPI_TASK_ALIVE; a worker
; that DRAWS takes the gfx lock once a pass; and a claim that triggers
; compaction almost always comes from a window callback holding that same
; lock. So the worker blocks in gfx_lock, never reaches ALIVE, never parks,
; and mem_can_move refuses every claim its instance owns. Measured before this
; existed: Tracker's 114KB module sat still with 38KB free directly beneath it
; (SPEC.md 66.5.3).
;
; A task spinning in gfx_lock is not executing package code, so parking it
; there is safe IF its stack holds no pointer derived from a movable claim -
; and that is the package's business, not the kernel's. So it is DECLARED:
; only an instance that called OSAPI_MEM_PARKSAFE is marked here, and the
; default is not to be. A package that forgets pays a missed optimisation;
; there is no direction in which forgetting costs memory.
;
; The mark is set immediately before the yield and cleared immediately after,
; so it is set exactly across the window in which this task is descheduled
; inside gfx_lock. The few instructions either side are inside gfx_lock's own
; retry loop, which is the state being asserted about. A compactor sampling
; the mark in that gap simply waits another tick - inst_park_req's walk is a poll -
; and one sampling it late refuses the move, which is the safe direction.
; -----------------------------------------------------------------------------
; The two differ by one immediate, so they are two doors into one body. The
; pushf comes BEFORE the mov, which is what keeps "all registers and the flags
; preserved" true of both entries; AX is banked here rather than left to the
; caller because gfx_lock - which is where both of these are called from - is
; itself documented "clobbers: flags".
inst_park_lk:
    pushf
    push ax
    mov al, 1
    jmp short inst_park_mk
inst_park_unlk:
    pushf
    push ax
    mov al, 0
inst_park_mk:
    push bx                     ; AL = the value to mark, kept in AL across the
                                ; test. (The test was inst_park_me, a routine
                                ; with this one caller - inline since size pass
                                ; 9.) NO push cx: sch_currec clobbers BX only
    call sch_currec             ; BX = the running task's record offset, and
    mov bl, [bx+sch_tasks+T_INST] ; BH = 0 (the %if below): the instance is
    cmp bl, INST_MAX            ; read straight into BL, so BX is its index
    jae .no                     ; the UI task, or a task with no record (it
                                ; went through AH until kernel size pass 21:
                                ; -4, the `mov bl, ah` and the `xor bh, bh`)
%if MAX_TASKS * T_SIZE > 256
  %error "the park mark reads the instance into BL over the running task's record offset: it needs that offset's BH to be 0"
%endif
    cmp byte [bx+inst_parksafe], 0
    je .no                      ; never declared: park it at ALIVE and nowhere
                                ; else (SPEC.md 66.5.4)
    mov bl, [sch_cur]           ; ...and the MARK is the running task's (BH
    mov [bx+sch_parked], al     ; is still the 0 above: kernel size pass 17)
.no:
    pop bx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; inst_parksafe_set - a door cell: "you may park me while I am blocked in
;                     the kernel" (SPEC.md 66.5.4)
; in:  AL = 1 declare / 0 withdraw, ES = the caller's segment (the X stub's)
; out: CF = 0 recorded; CF = 1 the caller is not a live package instance
; clobbers: flags
; -----------------------------------------------------------------------------
inst_parksafe_set:
    push bx                     ; ...and NOT AX: nothing here writes it, and
    push di                     ; inst_es_slot keeps it (inst_of_seg walks DI,
    call inst_es_slot           ; inst_fhome_idx banks AX round inst_idx) -
    jc .no                      ; kernel size pass 18, -2 for the pair
    mov [bx+inst_parksafe], al  ; ...and CF is still inst_es_slot's 0
.no:                            ; ...and the CF=1 arm arrives carrying its own
    pop di
    pop bx
    ret

; -----------------------------------------------------------------------------
; inst_restart_set - a door cell: "if you have to move my region, throw my
;                    worker's stack away and re-enter it here" (SPEC.md 66.6.2)
; in:  AX = a near offset in the caller's own image, 0 to withdraw;
;      ES = the caller's segment (the X stub's)
; out: CF = 0 recorded; CF = 1 the caller is not a live package instance
; clobbers: flags
;
; inst_parksafe_set's shape exactly, and deliberately: the two are the same
; kind of promise one step apart. That one says "you may STOP me here"; this
; one says "you may DISCARD what I am standing on and start me again there".
;
; NO VALIDATION OF THE OFFSET, and that is not an oversight. Every offset in a
; package's own image is legal to it, the kernel has no map of what is code,
; and a wrong one is a package that crashes ITSELF - which is what a wrong
; W_PAINT does too (SPEC.md 20.2). What the kernel does check is the one thing
; it can: that the caller owns the instance whose worker it is arming.
; -----------------------------------------------------------------------------
inst_restart_set:
    push bx                     ; (AX read, never written: as above)
    push di
    call inst_es_slot
    jc .no
    shl bx, 1                   ; doubled here alone, this being the only WORD
    mov [bx+inst_restart], ax   ; table among them - and CF = 0 is the shl's:
.no:                            ; BX < INST_MAX has a clear top bit
    jmp short inst_parksafe_set.no  ; the same two pops, one routine up

; -----------------------------------------------------------------------------
; inst_park_req - ask every package worker to stand still, and wait for them
; in:  nothing
; out: nothing (all registers and the flags preserved)
;
; Bounded by INST_PARKW ticks and NOT by the workers agreeing: whoever has
; parked by the deadline gets its claims compacted and whoever has not keeps
; them. That asymmetry is the whole safety property - the compactor asks and
; never assumes, so a worker that cannot answer costs a missed optimisation
; rather than a moved block under a running mixer.
;
; It returns as soon as every worker has parked, which on an idle machine is
; the very next tick.
; -----------------------------------------------------------------------------
INST_PARKW equ 4                ; ticks: ~220ms, long enough for a worker that
                                ; sleeps a tick between passes and short
                                ; enough not to be felt inside a claim that is
                                ; already going to pause the machine

inst_park_req:                  ; FAR-ENTERED (SPEC.md 2.6.1): no near caller
%ifdef NOPARK                   ; of its own, so BOTH exits are retf
    retf                        ; make HEAPPARK=0: nobody is ever asked, so
                                ; nobody ever parks and inst_seg_parked keeps
                                ; refusing - the A/B for SPEC.md 66.5 alone,
                                ; with the compactor itself left in place
%else
    pushf
    push ax
    push dx                     ; and NOT CX: this body never writes it, and
    push di                     ; task_yield banks it through the whole frame
    mov byte [inst_parkreq], 1
    mov dx, [ticks]             ; DX = the deadline, built in DX itself (AX
    add dx, INST_PARKW          ; is not read before .wait's reload: kernel
                                ; size pass 18, -1)
.wait:
    ; HAS EVERY LIVE PACKAGE WORKER PARKED? (this walk was inst_park_all, a
    ; routine with this one caller - inline since size pass 9). Off the end
    ; of the table is yes, or there were none.
    mov di, inst_tab - I_RECSZ
.scan:
    call inst_next
    jc .out                     ; everybody who has a worker has parked
    cmp byte [di+I_TASK], 0xFF  ; no worker: nothing to wait for - and a
    je .scan                    ; BUILT-IN never has one: only inst_pkg_spawn
                                ; writes a task slot there, behind
                                ; inst_pkg_fence's KIND_PKG test, so the
                                ; kind test that stood here was always
                                ; answered by this one (kernel size pass 21,
                                ; -6)
    call inst_wk_parked
    jne .scan
    mov ax, [ticks]             ; ...somebody is still running
    sub ax, dx
    jns .out                    ; SPEC.md 45.15's rule: two free-running
                                ; counters compare by the SIGN of the
                                ; difference, never with jg
    call task_yield
    jmp short .wait
.out:
    pop di
    pop dx
    pop ax
    popf
    retf
%endif

; (inst_park_end - withdraw the request - is one store, and its one caller,
; mem_compact's .end, makes it itself since size pass 9.)

; inst_wk_parked - ZF = 0 when record DI's worker (its I_TASK, which the caller
; has seen is not 0xFF) has parked; preserves every register. One copy of the
; sch_parked lookup inst_park_req's walk and inst_seg_parked both make.
inst_wk_parked:
    push bx
    mov bl, [di+I_TASK]         ; the worker's OWN task slot
    xor bh, bh
    cmp byte [bx+sch_parked], 0
    pop bx
    ret

; -----------------------------------------------------------------------------
; inst_seg_parked - is the package running at segment BX standing still?
; in:  BX = a package's region segment
; out: CF = 0 it is parked (or owns no worker), CF = 1 it may be running
; clobbers: flags
;
; mem_can_move's question, asked of instance.inc because inst_tab is this
; module's (SPEC.md 29). A segment that matches no instance is a driver's
; image, and answers for the driver's TF_SERVICE tasks: CF = 0 only once every
; one of them has parked (the .drv arm below), all or nothing, since a task
; cannot say which driver it runs in.
;
; Like inst_park_req's walk above, it keeps "clobbers: flags" by writing only
; DI and BX, both banked: the [mem_cp_pl] arm's arithmetic and its exhaust
; path, inst_svc_parked's walk (inline in .drv since size pass 9), both work
; in the DI the entry pushes once inst_of_seg has answered.
; -----------------------------------------------------------------------------
inst_seg_parked:
    push di
    push bx                     ; ONE bank for both arms: the .drv walk and the
    call inst_of_seg            ; [mem_cp_pl] arm's arithmetic both write BX, and
    jc .drv                     ; the two answers below were .drv's tail anyway
    cmp byte [di+I_TASK], 0xFF
    je .svcok                   ; no worker at all
    call inst_wk_parked
    jne .svcok                  ; parked: it is standing at the top of its own
                                ; loop and holds nothing derived
    cmp byte [mem_cp_pl], 0     ; ...OR mem_avail IS PLANNING (SPEC.md 66.4.3.5):
    je .svcbusy                 ; the claim it answers for parks every package
                                ; worker before it moves anything (mem_compact
                                ; .nowt, inst_park_req), so a worker merely
                                ; RUNNING now is one that claim will find
                                ; standing. Never true inside mem_compact's
                                ; own plan, whose answer is followed by moves. A
                                ; driver's task is not asked about here
                                ; ...and NOT AX: DI is spent once the slot is
    mov bl, [di+I_TASK]         ; read, so the arithmetic below takes it
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1                   ; T_SIZE = 8: BX = the worker's task record
    mov di, [bx+sch_tasks+T_WAKE]
    sub di, [ticks]
    sub di, INST_PARKW          ; SPEC.md 45.15: by the SIGN of the difference
    js .svcok                   ; due before the park's deadline (or stale)
    cmp byte [bx+sch_tasks+T_STATE], 2
    je .svcbusy                 ; ASLEEP PAST INST_PARKW (ArtfulType's caret
                                ; worker sleeps 9): inst_park_req wakes nobody,
                                ; so the claim will find it where it is now
    jmp short .svcok            ; ...not asleep: it reaches ALIVE in the park.
                                ; Every answer is .drv's own tail below, which
                                ; pops the BX the entry banked (size pass 10;
                                ; the instance arm's own .free/.busy pair and
                                ; its second `push bx` went in kernel size pass
                                ; 18, -5)
.drv:
    ; NO INSTANCE OWNS IT, so it is a DRIVER image (SPEC.md 51.3) - and a
    ; driver's workers are the TF_SERVICE tasks (SPEC.md 66.5.5). Has every
    ; one of them parked? (This was inst_svc_parked, whose header is below; it
    ; had this one caller and is inline since size pass 9, walking the record
    ; and the sch_parked byte side by side instead of re-deriving one from a
    ; slot count. The byte walks in DI, which inst_of_seg's refusal left as
    ; nothing and the `pop di` below puts back. BX was banked at the entry.)
%ifdef OS88_COMPACT
    cmp byte [wm_tcnt], 0       ; A PACKAGE WORKER INSIDE A DRIVER VERB (K9):
    jne .svcbusy                ; ETHER.DRV's run on FTPD's, Telnet's and the
%endif                          ; Browser's workers, which hold its pool in ES
    mov bx, sch_tasks           ; mid-copy - and are no TF_SERVICE task
    mov di, sch_parked
.svc:
    cmp byte [bx+T_STATE], 0
    je .svcnext                 ; a free slot
    test byte [bx+T_FLAGS], TF_SERVICE
    jz .svcnext
    cmp byte [di], 0
    je .svcbusy                 ; a driver worker still running
.svcnext:
    inc di
    add bx, T_SIZE
    cmp bx, sch_tasks + MAX_TASKS * T_SIZE
    jb .svc
.svcok:
    CLC_OR_STC .svcbusy         ; CF = 0 all parked, or (.svcbusy) CF = 1
    pop bx
    pop di
    retf
%ifdef KERN_MEGA
    nop                         ; PARITY PAD, never executed: K9's test above
%endif                          ; is 7 bytes and the routines below keep an
                                ; EVEN shift (t_hotpar.py) - on kern_mega; the
                                ; other compacting kernels are back even by
                                ; mem_rr_tab's four new rows less menu_reloc
                                ; (kernel size pass 14)
; -----------------------------------------------------------------------------
; inst_svc_parked - has every DRIVER worker parked? (SPEC.md 66.5.5) - INLINE,
; in inst_seg_parked's .drv arm above (size pass 9)
; out: CF = 0 yes (or there are none), CF = 1 somebody is still running
; clobbers: flags
;
; A driver has no instance record, so drv_task stamps its worker T_INST = 0xFF
; and marks it TF_SERVICE - which is the only handle the kernel has on "a task
; running inside a driver". It cannot say WHICH driver, so this is deliberately
; all-or-nothing: no driver-owned claim moves while any service task is
; running. Conservative, and the conservative direction is a claim that stays
; where it is.
; -----------------------------------------------------------------------------

; -----------------------------------------------------------------------------
; inst_task_park - API slot 0x017A: a DRIVER's worker parks here (SPEC.md
;                  66.5.5), the way a package's parks at OSAPI_TASK_ALIVE
; in:  nothing
; out: nothing (all registers and the flags preserved)
;
; Its own slot rather than a branch of ALIVE, for drv_task's reason: ALIVE's
; whole body is a chain of tests on an INSTANCE RECORD and a driver has none.
; It costs one compare when nothing is asking.
; -----------------------------------------------------------------------------
inst_task_park:
    pushf
    push bx
    cmp byte [inst_parkreq], 0
    je .out
    call inst_park_hold
.out:
    pop bx
    popf
    ret



%else
; -----------------------------------------------------------------------------
; THE PARK'S API SLOTS, on a kernel with nothing to park for (SPEC.md 66.0)
;
; The slots stay and the bodies do not. Each is a promise a package may make
; and this kernel has no use for, so each is a `ret` that keeps the slot's
; register contract - and every caller in the tree already treats all three as
; advisory: `crt0.asm` calls OSAPI_MEM_MOVABLE and throws the answer away in as
; many words, and SPEC.md 66.5.1's declaration is a WIDENING of what the
; compactor may do rather than something a package needs to work.
; -----------------------------------------------------------------------------
inst_parksafe_set:              ; 0x0408 - AL = 1 declare / 0 withdraw
inst_restart_set:               ; 0x0518 - AX = a near offset in your own code
inst_task_park:                 ; 0x0410 - a driver worker's park point
    ret                         ; ONE body for the three: all three promise
                                ; every register and the flags back, and
                                ; nothing here is asked for an answer
%endif                          ; OS88_COMPACT

inst_ptr:
    push ax
    push cx
    cbw                         ; AH = 0: an index is 0..INST_MAX-1 (a byte
                                ; under `mov ah, 0`, size pass 10)
    mov di, ax
    mov cl, 5
    shl di, cl
    add di, inst_tab
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; inst_idx - inst_ptr's inverse (SPEC.md 29.4)
; in:  DI = record ptr
; out: AX = the instance index, AH = 0
; clobbers: nothing else - CX INCLUDED, because five of the sites this
;           replaces banked CX only for the shift count
;
; I_RECSZ is a power of two by construction and this is where that is spelled.
; Six routines in five files wrote the same four instructions out - and three
; of them carried the same `; I_RECSZ = 32` comment, which is a duplicate
; asking to be one.
;
; THE SWEEP IS FINISHED NOW, and there are exactly TWO bodies left because
; there have to be: this one, and loader.inc's `ld_slot`, which is the same
; arithmetic into BX in `.cold` - the two sections are different address
; spaces (SPEC.md 2.6) and a shim between them costs 5 `.text` bytes against
; ld_slot's 13. `inst_fhome_idx` below is this body with a different output
; register and nothing else. Every hand-rolled copy is gone - app_launch's,
; inst_pkg_spawn's, loader.inc's `.abort`, files.inc's two - so
; `grep 'sub .*inst_tab' kernel/` answers with the two bodies and nothing
; else. KEEP IT THAT WAY: add a third and the grep stops being the check.
; -----------------------------------------------------------------------------
inst_idx:
    push cx
    mov ax, di
    sub ax, inst_tab
    mov cl, 5
    shr ax, cl
    pop cx
    ret

; -----------------------------------------------------------------------------
; inst_rel_rec - free every grant a live/reserved instance holds, BY RECORD (SPEC.md 29.4)
;
; in:  DI = instance record ptr
; out: nothing
; clobbers: nothing (flags)
;
; Live close paths and the loader's unpublished-entry abort sweep share this
; release order: sound, optional keyboard glyph client, serial, then extended
; grants. Entry callbacks already carry a valid slot stamp before I_STATE is
; published, so an abort must release that slot's holds before it is reused.
; inst_idx preserves CX and kl_release_inst preserves the slot in AL.
; The tail jump keeps the extended-memory sweep at its existing stack depth.
; -----------------------------------------------------------------------------
inst_rel_rec:
    push ax
    call inst_idx               ; AL = the instance slot, once for the pair
    call snd_release_inst       ; "clobbers: nothing", so AL survives it
    call kl_release_inst        ; also for an unpublished entry that aborts
    call ser_release_inst       ; no IRQ may retain the soon-to-be-freed region
    pop ax
%ifdef KERN_BIG
    jmp xm_release_rec          ; ...and every extended-memory block with it
%else                           ; (kern_small has no store above 1MB and its
    ret                         ; xm_release_rec is a bare `ret`: this IS it)
%endif

; -----------------------------------------------------------------------------
; inst_of_win - find the instance owning a window
; in:  BX = window ptr (record-aligned)
; out: CF = 0, DI = instance record ptr; CF = 1 if the window is unowned
;      (DI undefined). BX preserved.
; clobbers: nothing else
; -----------------------------------------------------------------------------
inst_of_win:
    push ax
    push si
    call wm_ptr2idx             ; AL = window index, AH = 0
    xchg si, ax                 ; (AX is banked and reloaded next; inst_ptr
    mov al, [wm_owner+si]       ; reads AL alone) owning instance, 0xFF = none
    cmp al, 0xFF
    je .none
    call inst_ptr               ; DI = record (and CF = 0 off its `add`)
    CLC_OR_STC .none            ; CF = 0 owned, or (.none) CF = 1
    pop si
    pop ax
    ret

; -----------------------------------------------------------------------------
; inst_find_kind - first LIVE instance of a kind
; in:  AL = kind byte (exact match, bit 7 included)
; out: CF = 0, DI = first record with I_STATE = 1 and I_KIND = AL;
;      CF = 1 if none
; clobbers: nothing else
; -----------------------------------------------------------------------------
inst_find_kind:
    mov di, inst_tab - I_RECSZ
.scan:
    call inst_next              ; ...which stops on a DYING record too, so the
    jc .out                     ; `I_STATE = 1` half is asked here
    cmp byte [di+I_STATE], 1
    jne .scan
    cmp [di+I_KIND], al
    jne .scan                   ; ...and falling out of it is EQUAL, CF = 0
.out:
    ret

; -----------------------------------------------------------------------------
; inst_alloc - claim a free record (UI task only; does NOT publish)
; in:  nothing
; out: CF = 0, DI = a record WHOLLY ZEROED - I_NAME, I_WIN and I_TASK included,
;      which the six hand-written stores left to the caller - and the slot's
;      inst_parksafe byte with it; CF = 1 table full
; clobbers: nothing else. DF is left CLEAR: both callers are kernel UI-task
;      code (app_launch below, and loader.inc through cw_inst_alloc) where
;      DF = 0 is already the invariant every string op here rests on, so the
;      cld re-establishes it rather than changing it - wm_create's precedent.
;
; I_TASK momentarily reads 0 (task slot 0 is the UI task) where it used to hold
; whatever the last tenant left. Nothing can see it: I_STATE is 0 across the
; whole gap and every walker - inst_find_kind, inst_park_all, inst_of_seg,
; dock_paint, the snapshot - skips a free row, and both callers write
; I_TASK = 0xFF before the record publishes.
; -----------------------------------------------------------------------------
inst_alloc:
    push cx
    mov di, inst_tab
    mov cx, INST_MAX
.scan:
    cmp byte [di+I_STATE], 0
    je inst_alloc.hit
    add di, I_RECSZ
    loop .scan
    stc
    pop cx                      ; (.out's two, written here: the tail below
    ret                         ; is inst_alloc_di's scope from its label on)
%ifdef KERN_BIG
; inst_alloc_di - inst_alloc's zeroing tail on a record the CALLER chose
; in: DI = a FREE record (I_STATE = 0); out: inst_alloc's, CF = 0
; The loader's top-down pick for a package with header flag OS88_F_DESK
; (SPEC.md 11.103.9, 30): the widget takes the LAST free slot, so its empty
; tile position is at the strip's far end. ONE byte: the scan is the caller's,
; and everything a reused record must lose is this tail's, which it FALLS INTO
; - it sits between the scan's refusal and the tail, where its `jmp short
; inst_alloc.hit` was two bytes (kernel size pass 18, -2). The tail's label
; is spelled in full because this global ends inst_alloc's scope.
inst_alloc_di:
    push cx
%endif
inst_alloc.hit:
    push ax                     ; a reused record never inherits a dead
    push bx                     ; instance's CPU tally (SPEC.md 8.1), nor
    push si                     ; anything else it left: the whole 32 bytes
    push di                     ; go, not the six fields somebody remembered
    push es
    push ds
    pop es
    mov cx, I_RECSZ / 2         ; CX is already banked by the push above
    xor ax, ax
    cld
    rep stosw                   ; ...and leaves AX = 0 and CX = 0, which the
    pop es                      ; side tables below are cleared with
    pop di
    call inst_fhome_idx         ; BX = the slot (AX survives it)
    mov [inst_fpick+bx], al     ; ...nor its Standard File location (38.10):
                                ; the drive is not one the user has CHOSEN
%ifdef OS88_COMPACT
    mov [bx+inst_parksafe], al  ; ...nor a dead instance's PARKSAFE (66.5.4):
    shl bx, 1                   ; a package that never declared it must not be
    mov [bx+inst_restart], ax   ; parked in gfx_lock because the last tenant of
    shr bx, 1                   ; its slot said so - and the restart point with
%endif                          ; it (SPEC.md 66.6.2): a reused slot inheriting
                                ; a dead package's offset would re-enter a new
                                ; one at it. Neither table exists on kern_small
    mov al, bl                  ; ...and the NAME row goes while BX is still
    mov cl, INST_FNSZ           ; the plain slot (this, and the drive above
    mul cl                      ; and the folder below, were inst_fhome_clr -
    mov si, ax                  ; its notes are below - inline since size pass
    mov [inst_fname+si], ch     ; 9). AL is 0..11, so AX = slot * INST_FNSZ;
                                ; CH is still the rep's 0
    call inst_fhome_here        ; ...then SEED the drive and the folder, in the
    pop si                      ; body inst_vol_mark shares
    pop bx
    pop ax
    clc
    pop cx
    ret

; -----------------------------------------------------------------------------
; inst_caller - which instance is asking? (SPEC.md 34.3's rule, generalised)
; out:      DH = the requesting instance slot: the dispatched callback's stamp
;           ([snd_inst], set at the I_CYC billing sites), else the running
;           task's T_INST. 0xFF = the kernel itself.
; clobbers: DH (the output), flags
;
; This body was snd_req_inst and is instance.inc's now, because the question
; it answers - who is the kernel doing this on behalf of? - stopped being the
; sound tier's alone when the file API needed it (SPEC.md 19.2.1).
; snd_req_inst is a second name for it - a label on the same instruction and
; not a jump (size pass 5) - so SPEC.md 34.3's contract is untouched.
;
; The stamp is only the answer for a caller running INSIDE that callback, and
; the callback runs on one task. A worker that pre-empts it is a different
; task, and honouring the stamp there would attribute its work to whichever
; app happened to be dispatching. So the stamp carries the task that wrote it
; and is spent only by that task; everyone else falls through to their own
; T_INST.
;
; THE PACKAGE ENTRY PROC IS A STAMPED DISPATCH TOO (SPEC.md 41.5.1), and for
; a while it was the one that was not. It runs on the UI task, whose T_INST is
; 0xFF, so before loader_run step 8 bracketed it this routine answered KERNEL
; for everything an app asked while starting up - a sound grant that was never
; released, a block above 1MB stranded for the session, a toast that outlived
; its app, and the file API answering with the machine's directory instead of
; the instance's. It is the FIRST thing a package runs and the natural place
; to size itself, which is what made it worth the four instructions.
; -----------------------------------------------------------------------------
snd_req_inst:                   ; SPEC.md 34.3's name for the same question
inst_caller:
    push bx
    mov bx, [snd_inst]          ; BL = the stamped instance, BH = the task
    cmp bh, [sch_cur]           ; that stamped it. A DIFFERENT task is running
    jne .task                   ; now, so it pre-empted that callback and the
    mov dh, bl                  ; callback's instance is not its to spend
    inc bl                      ; 0xFF (no stamp) is the one value `inc` takes
    jnz .out                    ; to 0 - a byte under the compare, and BL is
                                ; the banked BX's to lose
.task:
    call sch_currec             ; not our callback: the running task's
    mov dh, [bx+sch_tasks+T_INST] ; instance (0xFF for the UI task)
.out:
    pop bx
    ret

; inst_caller_bx - inst_caller, and the answer as an INDEX: BX = DH zero-
; extended, and the flags of `cmp bl, INST_MAX` (CF = 1: an instance slot,
; CF = 0: the kernel itself). inst_where's and inst_vol_mark's common head,
; written out in each until kernel size pass 21 (-3)
; clobbers: BX, DH (the outputs), flags
inst_caller_bx:
    call inst_caller
    mov bl, dh
    xor bh, bh
    cmp bl, INST_MAX
    ret

; -----------------------------------------------------------------------------
; inst_vol_enter - stand the machine in the CALLING instance's directory
;                  (SPEC.md 19.2.1)
; in:  nothing; UI-task context, no gfx lock held (the file API's own terms)
; out: nothing at all - not even CF. All registers and the flags are
;      preserved, because this sits underneath every file API entry and none
;      of them has a register to spare
;
; The file API resolves a name in the current directory (SPEC.md 19.2), and
; that is ONE pair of words for the whole machine. This is what stops that
; being the same thing as "wherever the user last dragged a Disk window":
; before an instance's file operation runs, the volume is put where THAT
; instance believes it is standing.
;
; **The compare is what makes it free.** A machine with one app doing file
; work never moves, so banked == current on every call and the cost is six
; compares. A mount is paid only when something really did move the volume
; underneath this app - which is exactly the case that used to write the
; file into the wrong folder in silence.
;
; QUIET (SPEC.md 18.9), because a file operation reads no listing: the scan,
; the sort and one icon-harvest read per file are all bought for nothing
; here. The [dsk_lstale] debt it leaves is deliberately never collected, on
; the same terms as drv_vol_back's and assoc_back's - every reader of the
; global snapshot consults that flag, and the one that cannot (the modal
; file dialog, SPEC.md 38.2) does a full dsk_chdir of its own on the way in
; and on every navigation.
;
; A failure needs no reporting and gets none: dsk_chdir_q's failure path
; leaves the volume at a root with [dsk_mntok] shut, so the operation about
; to run refuses with FERR_NODISK - which is the truth, and is what the
; caller would have been told anyway.
; -----------------------------------------------------------------------------
inst_vol_enter:
    pushf                       ; ...and only AX, DX and the flags need the
    push ax                     ; bank: inst_where spends AX and DX (it keeps
    push dx                     ; BX), and dsk_chdir_q clobbers the flags and
                                ; nothing else - disk_mount_x banks the rest
                                ; itself. Five more pairs stood here until
                                ; size pass 10
%ifdef OS88_FAT32
    push word [dsk_ch]          ; ...and AX's high word (SPEC.md 19.12.3)
%endif
    call inst_where             ; DL:AX = where the instance behind this call
                                ; is standing - dsk_chdir's arguments, loaded
                                ; before the compare because they ARE the
                                ; compare. The kernel or a driver, which has no
                                ; folder of its own, gets the machine's, and the
                                ; compare then finds it already there
    cmp dl, [disk_drive]
    jne .go
    cmp ax, [dsk_cwd]
%ifdef OS88_FAT32
    jne .go
    push ax
    mov ax, [dsk_ch]
    cmp ax, [dsk_cwd+2]
    pop ax
%endif
    je .out                     ; already standing there: nothing to undo,
.go:                            ; and the remount is the whole cost
    call dsk_chdir_q
.out:
%ifdef OS88_FAT32
    pop word [dsk_ch]
%endif
    pop dx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; inst_where - where the CALLING instance believes it is standing (19.2.1)
; in:  nothing
; out: DL = its drive, AX = its directory cluster (0 = the root; [dsk_ch] its
;      high word on kern_mega, SPEC.md 19.12.3) - or, with no
;      instance behind the call (the kernel, a driver), the machine's own
;      [disk_drive] and [dsk_cwd]
; clobbers: DH, flags (BX is banked)
;
; inst_vol_enter's question and osapi_file_here's answer, which were two
; copies of the side-table read until size pass 10.
; -----------------------------------------------------------------------------
inst_where:
    push bx
    call inst_caller_bx         ; DH = the instance behind this call, BX it
    mov dl, [disk_drive]        ; ...the machine's, until it says otherwise
    CLU_LD dsk_cwd              ; (a `mov` and CLU_LD write no flag, so the
    jae .out                    ; compare inst_caller_bx made is still read)                    ; 0xFF: nobody's
    mov dl, [inst_fdrv+bx]
    shl bx, 1
%ifdef OS88_FAT32
    mov ax, [inst_fcwh+bx]      ; the high word first, through AX (a byte
    mov [dsk_ch], ax            ; under a push / pop - kern_mega size pass 3)
%endif
    mov ax, [inst_fcwd+bx]
.out:
    pop bx
    ret

; -----------------------------------------------------------------------------
; inst_vol_mark - record where the calling instance is now standing (19.2.1)
; in:  the volume is where that instance should be left
; out: nothing (all registers and the flags preserved)
;
; The other direction, for the two paths that MOVE an instance on purpose:
; OSAPI_FILE_GOTO, and the dialog's own fdlg_home_dir. Everything else leaves
; the volume where it found it, so nothing else has to call this.
; -----------------------------------------------------------------------------
inst_vol_mark:
    pushf
    push ax
    push bx
    push dx
    call inst_caller_bx         ; BX = the caller's slot...
    jae .out                    ; ...or the kernel, which has no row
    call inst_fhome_here        ; the drive and the folder, into this slot's two
.out:                           ; side-table rows - the body inst_fhome_clr
    pop dx                      ; writes too
    pop bx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; inst_fhome_here - THIS SLOT'S FILE HOME IS WHERE THE MACHINE IS STANDING
; in:  BX = the slot index
; out: nothing; BX is left SHIFTED (the word row) and AX spent - both callers
;      are done with them
; clobbers: AX, BX, flags
;
; Two routines wrote the same five instructions into the same two side tables:
; inst_vol_mark, when an instance moves (SPEC.md 38.10), and inst_fhome_clr,
; when a slot is reused. The byte row is indexed by the plain slot and the word
; row by twice it, which is why the shift sits in the middle rather than at
; either end.
; -----------------------------------------------------------------------------
inst_fhome_here:
    mov al, [disk_drive]
    mov [inst_fdrv+bx], al
    shl bx, 1
    mov ax, [dsk_cwd]
    mov [inst_fcwd+bx], ax
%ifdef OS88_FAT32
    mov ax, [dsk_cwd+2]         ; (AX is spent: the header - kern_mega size
    mov [inst_fcwh+bx], ax      ; pass 3, -1 on the push / pop pair)
%endif
    ret

; -----------------------------------------------------------------------------
; inst_fhome_idx - a record pointer to its per-instance file-home index
; in:  DI = a record inside inst_tab
; out: BX = the slot index (0..INST_MAX-1), CF = 0 (DI being a record)
; clobbers: BX (the output), flags. AX is banked, so this is inst_idx with a
;           different output register and nothing else.
;
; The one place the side table's indexing lives, so instance.inc and fdlg.inc
; cannot come to disagree about which row belongs to which record.
; -----------------------------------------------------------------------------
%ifdef OS88_COMPACT
; inst_es_slot - inst_parksafe_set's and inst_restart_set's common head: the
; live package instance at ES (the X stub's caller), as its slot
; out: CF = 0 with BX = the slot and DI = the record; CF = 1 not a live package
; clobbers: BX, DI, flags (kernel size pass 17: their two copies, and the
;           `clc` each spelt after inst_fhome_idx, which answers CF = 0)
inst_es_slot:
    mov bx, es
    call inst_of_seg
    jc inst_fhome_idx.ret
%endif
inst_fhome_idx:
    push ax
    call inst_idx               ; the same (DI - inst_tab) >> 5, said once
    mov bx, ax                  ; (inst_idx banks CX itself - SPEC.md 29.4)
    pop ax                      ; ...and CF = 0: the shr's last bit out is
.ret:                           ; bit 4 of a record's offset, and records are
    ret                         ; 32 bytes apart (inst_es_slot reads it)

; -----------------------------------------------------------------------------
; inst_fhome_clr - seed a slot's own current directory (SPEC.md 19.2.1) - INLINE
; in inst_alloc, its one caller, since size pass 9
; in:  DI = the record being (re)allocated
; out: nothing (all registers preserved, flags included)
;
; Called from inst_alloc for I_CYC's reason: a reused record must not inherit
; a dead instance's folder, or the first Save from a freshly launched app
; would open somewhere the user never took IT.
;
; It SEEDS rather than blanks, and that is the whole difference between a
; per-app folder and a per-app MEMORY of one: the new instance starts
; standing where it was launched from, which for a package is the folder its
; own file came out of. So there is no "this instance has no folder" state
; for inst_vol_enter to have a policy about. Whether the USER has since
; chosen one is the separate question [inst_fpick] answers, and only the
; dialog's default (SPEC.md 38.10) reads it.
; -----------------------------------------------------------------------------


; -----------------------------------------------------------------------------
; inst_set_name - copy a name into a record's I_NAME field. GONE as a routine
; (size pass 9): app_launch, its one caller, sets ES = DS itself and calls
; inst_set_name_x below, whose contract this was:
; in:  DI = record, SI = source: NUL-terminated OR NUL-padded (a package
;      header's 16-byte name field is safe); at most 15 chars are taken
; out: nothing (all registers preserved); byte I_NAME+15 is always 0, written
;      after the copy rather than by a zero-fill before it
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; inst_set_name_x - inst_set_name with the source at ES:SI (SPEC.md 20.1)
; in:  DI = record, ES:SI = the name; at most 15 chars are taken
; out: nothing (all registers preserved)
;
; The loader's copy of a package's header name crosses a segment boundary
; now that a package owns its segment, and this is the one place that has to
; know it.
; -----------------------------------------------------------------------------
inst_set_name_x:
    call kent_di                ; (kernel size pass 15)
    add di, I_NAME
    mov cx, 15                  ; 15 characters, and the terminator after them
.copy:                          ; ONE loop rather than a zero-fill
    mov al, [es:si]             ; and a copy: once AL reads 0 the source stops
    or al, al                   ; advancing and the same loop NUL-pads the
    jz .pad                     ; tail. It always runs 15 (~95us at launch
    inc si                      ; rate) where the old pair ran 16 + n.
.pad:
    mov [di], al
    inc di
    loop .copy
    mov [di], cl                ; ...I_NAME+15 = 0, so a 16-byte source with no
    jmp kret_di                 ; room for a NUL still terminates: CL is the
                                ; spent `loop` count's 0, a 2-byte store where
                                ; the 4-byte immediate one stood first (kernel
                                ; size pass 18, -2). The record is not
                                ; published yet (I_STATE), so the order of the
                                ; two writes is nobody's to see

; -----------------------------------------------------------------------------
; inst_bind_win - attach a window to a record and claim wm_owner
; in:  DI = record, BX = window ptr
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
inst_bind_win:
    push ax
    push si                     ; and NOT CX: this body never writes it and
                                ; BOTH callees say so in their banners -
                                ; inst_idx "clobbers nothing else - CX
                                ; INCLUDED", wm_ptr2idx "CX AND SI ARE
                                ; PRESERVED and callers rely on it"
    mov [di+I_WIN], bx
    call wm_ptr2idx             ; AL = window index, AH = 0 - FIRST, so its
    xchg si, ax                 ; answer is in SI before inst_idx spends AX
    call inst_idx               ; AX = this record's instance index (it was
    mov [wm_owner+si], al       ; the other order and a bank, size pass 10)
    pop si
    pop ax
    ret

; -----------------------------------------------------------------------------
; inst_icon_ptr - one instance's 16x16 icon body, in the KERNEL segment
; in:  DI = instance record
; out: SI -> 64 bytes of icon body; CF = 1 = this instance has no icon of its
;      own and the caller should use the generic one
; clobbers: SI (the output), flags
;
; I_ICON is either 0 (none), a plain pointer into .text (a built-in kind's,
; out of its KD_ICON) or I_ICO_PKG - "the icon is in this instance's own
; region, at the fixed offset every package header puts it at".
;
; **That third case is why there is no icon table any more.** There used to be
; 768 bytes of kernel .bss holding a per-slot COPY of each package's embedded
; body, made at load time - and the original was in the package's region the
; whole time, alive for exactly as long as the instance that owns it. The copy
; was pure duplication: a dock tile is drawn when the dock changes, so staging
; 64 bytes then costs nothing measurable, and the record's own I_SPTR is the
; segment to stage them from. A dying instance draws no tile (I_STATE is 2
; before wm_destroy repaints, SPEC.md 29.2), so the region is never freed
; under a draw.
; -----------------------------------------------------------------------------
inst_icon_ptr:
    push ax
    push cx
    push dx
    push di
    mov si, [di+I_ICON]
%if I_ICO_PKG != 1
  %error "inst_icon_ptr's one compare tells 0 (none), 1 (the package's own) and a run pointer apart"
%endif
    cmp si, I_ICO_PKG           ; ONE compare, three answers (kernel size
    jb .none                    ; pass 20, -2): 0 is no icon, 1 the package's
    jne .runs                   ; own, anything else a built-in's RUN record:
                                ; expand it below
    cmp word [di+I_SIZE], 0
    je .none                    ; not a package: I_SPTR is a state block
    mov dx, [di+I_SPTR]         ; the REGION, and byte 32 of it is the body
    mov si, LD_HDR_SIZE
    mov di, inst_icobuf         ; ITS OWN slot, not dsk_ico: this runs out of
    mov cx, DSK_ICO_SIZE        ; dock_draw_tile, which wm_destroy reaches
    mov ax, cs                  ; from inst_task_die ON THE WORKER (until
    call COLD_SEG:dkf_dsk_copy_seg  ; BR-4 posted that teardown to the UI
    jmp short .have             ; task), while task 0 may be inside
                                ; disk_mount_x's icon pass (osapi_file_goto
                                ; takes no lock) - so it was not dsk_ico's
                                ; fifth tenant, and is kept apart still
.runs:                          ; SI -> (count-1) << 6 | pool index, bytes,
    push bx                     ; until 32 rows are down (inst_ico_pool)
    mov di, inst_icobuf
    cld
.run:
    lodsb
    mov bl, al
    and bx, 0x3F
    shl bx, 1
    mov bx, [inst_ico_pool+bx]
    mov cl, 6
    shr al, cl
    cbw
    xchg ax, cx                 ; CX = count - 1
    inc cx
.row:
    mov [di], bx
    inc di
    inc di
    loop .row
    cmp di, inst_icobuf + DSK_ICO_SIZE
    jb .run
    pop bx
.have:
    mov si, inst_icobuf         ; both arms leave the icon there
    CLC_OR_STC .none            ; CF = 0 SI = the icon, or (.none) CF = 1
    pop di
    pop dx
    pop cx
    pop ax
    ret                         ; `pop` writes no flag, so the answer set above
                                ; survives the run - ONE epilogue where the two
                                ; arms each carried a copy

; -----------------------------------------------------------------------------
; inst_win_owner - inst_of_win with the "no owner" case folded into the result
; in:  BX = window ptr (record-aligned)
; out: DI = instance record ptr, or 0 if the window is unowned. BX preserved.
; clobbers: nothing else (flags)
; -----------------------------------------------------------------------------
inst_win_owner:
    call inst_of_win
    jnc .out
    xor di, di
.out:
    ret

; -----------------------------------------------------------------------------
; ui_bill - dispatch a WINDOW CALLBACK, billed (SPEC.md 8.1/34.3)
; in:  SI = window, BP = the handler's offset in that window's segment,
;      AX/BX/CX/DX = whatever that handler's own contract says
; out: nothing; the payload does NOT come back
; clobbers: AX, BX, CX, DX, DI (and whatever the handler clobbers)
;
; W_ONKEY, W_ONCLICK, W_ONMOUSEUP and the app menu's AM_ONCMD have the
; identical ENVIRONMENT - UI task, gfx lock held, billed to the owning
; instance, with the dispatched instance stamped for sound grants
; (SPEC.md 34.3) - and differ only in which registers carry the payload. So
; this is the one body rather than three that have to be kept in step; it was
; ui_ptcall, which was already two of them.
;
; THE PAYLOAD IS BANKED ON THE STACK AND READ BACK THROUGH BP, because
; task_cycles answers in DX:AX and inst_win_owner takes BX. `[bp+n]` addresses
; SS, and SS IS the stack - this is the one place in the kernel where that is
; what is wanted rather than the trap CLAUDE.md warns about. CX survives all
; three calls (inst_win_owner "clobbers nothing else", task_cycles "DX:AX...
; clobbers nothing else", snd_disp_set "clobbers: nothing") and is never
; banked.
;
; The caller checks the handler is non-zero. BP is the offset because that is
; what wm_pkgcall wants and what the record already holds.
;
; Stack: +4 bytes deeper at the moment a package callback runs, against
; STK0_SIZE 512 and SPEC.md 2.1's measured 246-byte watermark - it was +8
; until the start stamp took over the payload's own slots (kernel size pass 10).
; -----------------------------------------------------------------------------
ui_bill:
    push bp                     ; the handler...
    push ax                     ; ...and the three payload registers the stamp
    push bx                     ; shuffle destroys: AX and DX (task_cycles),
    push dx                     ; BX (inst_win_owner's input)
    mov bx, si
    call inst_win_owner         ; DI = the owning record, 0 = unowned window
    push di
    push word [snd_inst]        ; stamp the dispatched instance for sound
    call snd_disp_set           ; grants made inside the handler (SPEC 34.3)
    call task_cycles            ; DX:AX = start stamp
    mov bp, sp
    xchg ax, [bp+8]             ; the payload back, off SS, and the START
    xchg dx, [bp+4]             ; STAMP banked in the two slots it leaves -
    mov bx, [bp+6]              ; lo where AX was, hi where DX was, so it
    mov bp, [bp+10]             ; needs no pushes of its own (kernel size
                                ; pass 10, -4, and 4 bytes shallower)
    call wm_pkgcall             ; SI = window, BP = the handler
    pop word [snd_inst]         ; the outer dispatch's stamp, back
    pop di
    pop dx                      ; the stamp: hi...
    pop ax                      ; (BX's slot, dead)
    pop ax                      ; ...and lo
    pop bp
    or di, di                   ; unowned: inst_win_owner's own `ret`, just
    jz inst_win_owner.out       ; above - and owned, inst_charge just BELOW,
                                ; its one caller written as a fall-through
                                ; (vsp1 r2-big: -4, and ui_bill lives HERE,
                                ; not in ui.inc, so it can)

; -----------------------------------------------------------------------------
; inst_charge - bill a stretch of the running task's CPU time to an instance
;
; in:  DI = instance record (non-zero), DX:AX = stamp from task_cycles
; out: nothing (all registers preserved except flags)
;
; Window callbacks (W_PAINT / W_ONKEY / W_ONCLICK) run on whichever task
; drives the repaint or the event - nearly always the UI task, which owns no
; instance. Without this, every task-less app - About, Disk, and every
; loaded package that owns no worker (SPEC.md 20.6) - would read 0%
; forever while its cost showed up as kernel time. The debit below moves the
; cycles instead of copying them, so instance rows and task rows still add
; up to one total (SPEC.md 8.1/28).
;
; Safe against a concurrent teardown: callbacks only ever run under the gfx
; lock, and a task-owned instance destroys its window (clearing wm_owner)
; under that same lock before its record is freed (SPEC.md 29.2), so the
; record named by wm_owner stays live for the whole charged stretch.
; -----------------------------------------------------------------------------
; THE DEBIT is task_debit's body, written here at its one call (kernel size
; pass 16, -4): close the stamp, return the cycles elapsed since it and REMOVE
; them from the running task's counter. Move, not copy (SPEC.md 8.1): they are
; added to the instance's I_CYC, so the two together still partition one
; total. Nesting works for free - an inner debit lowers the outer pair's end
; reading by exactly the inner amount, so the outer stretch is credited only
; with what it did itself.
;
; A negative difference is forced to 0 and nothing is subtracted: sch_account
; can hand back a slightly backwards timestamp when its pending-IRQ
; disambiguation guesses the wrong side of a counter reload, and an unclamped
; borrow would wrap the caller's 32-bit counter to just under 2^32 (seen in
; practice as a package's tally jumping backwards by ~0.6 tick).
; -----------------------------------------------------------------------------
inst_charge:
    call kent_bp                ; KENT: push ax..bp (kernel size pass 21: -7
                                ; with the ladder's tail below, for ~100
                                ; clocks a CHARGED CALLBACK - a W_PAINT or a
                                ; dispatched event, whose own bracket's two
                                ; sch_account charges are ~1,000 - H3)
    mov bp, ax                  ; BP:DI = the start stamp - sch_account
    mov di, dx                  ; clobbers AX/BX/CX/DX/SI, but not BP/DI
    pushf
    cli
    call sch_account            ; ...which hands back SI = the slot's offset
    mov ax, [si+sch_cycles]
    mov dx, [si+sch_cycles+2]
    sub ax, bp                  ; DX:AX = now - start
    sbb dx, di
    test dx, dx                 ; counter regressed: report nothing and leave
    jns .take                   ; the task's tally alone - by taking ZERO off
    xor ax, ax                  ; it, which is the same store with none of the
    cwd                         ; branches (AX = 0, so DX = 0)
.take:
    sub [si+sch_cycles], ax     ; ...and off the task's tally it comes
    sbb [si+sch_cycles+2], dx
    popf
    pop bp
    pop di                      ; DI = the instance record again
    add [di+I_CYC], ax          ; ...and onto the instance's
    adc [di+I_CYC+2], dx
    jmp kret_si                 ; SI, DX, CX, BX, AX - the ladder's own five

; inst_lkhd - 1 while fdlg_open launches the chooser: app_launch's caller
; holds the gfx lock already (SPEC.md 38.6). In .text with an initialiser,
; though .bss would arrive 0 too (SPEC.md 10); app_launch reads it on every launch.
inst_lkhd:  db 0

; -----------------------------------------------------------------------------
; app_launch - launch (or front) a built-in app kind (SPEC.md 29.4)
; in:  AL = kind (KIND_ABOUT..KIND_CTRL, or KIND_HIBER on kern_big); UI task
;      only, gfx lock NOT held (takes its own) - unless [inst_lkhd] is set,
;      when the caller (fdlg_open) holds it and the show runs under that hold
;      (SPEC.md 38.6)
; out: CF = 1 launch failed (instance or window table full, the kind at its
;      cap, or a singleton with only dying instances), CF = 0 done
; clobbers: nothing else (flags only)
;
; At the kind's cap, "launch" fronts + un-minimizes the existing live
; instance (singleton semantics); if only dying instances exist, it fails -
; the user retries after a task period. Otherwise: allocate a record, pick
; the first free state-pool slot (a slot is held iff a same-kind record
; with I_STATE != 0 points at it), create the window from the kind's
; template cascaded (+16,+16) per pool slot, fill + bind + init, publish
; I_STATE=1 (LAST record write), then show the window. There is no task
; arm since SPEC.md 14.8 (the NO TASK ARM note below).
; -----------------------------------------------------------------------------
app_launch:
    call kent_bp                ; = push ax/bx/cx/dx/si/di/bp
    push es

    mov bl, al                  ; BL = the kind, kept to the pool scan below
    mov ah, KD_SIZE             ; SI = kind descriptor: kind x KD_SIZE, which
    mul ah                      ; is 13 and not a power of two (an 8-bit `mul`
    add ax, inst_kinds          ; writes AX alone), and AL back out of BL,
    xchg si, ax                 ; which nothing writes until the pool scan
    mov al, bl                  ; reads it - and AL stays the kind to .alloc,
                                ; where it is stored (kernel size pass 21: the
                                ; [inst_knd] byte it was banked in, its store,
                                ; its reload and .alloc's own `mov bl, al`, -8).
                                ; AH is dead until then, and CX is zeroed by
                                ; the very next instruction

    ; --- cap check: count records of this kind with I_STATE != 0 ------------
    xor cx, cx                  ; CL = count - and DX is free now, where this
    mov di, inst_tab - I_RECSZ  ; loop used to count DOWN in it because CL was
.count:                         ; already spoken for and `loop` wants CX.
    call inst_next              ; inst_next's bound is the POINTER, so neither
    jc .counted                 ; register is needed to walk (see its banner)
    cmp al, [di+I_KIND]
    jne .count
    inc cl
    jmp short .count
.counted:
    cmp cl, [si+KD_CAP]
    jb .alloc

    ; --- AT THE CAP (SPEC.md 29.4.1) ----------------------------------------
    ; Fronting the existing instance instead of making a new one is SINGLETON
    ; semantics, and only a singleton has them. "Open About" twice means show
    ; me About, and there is one About; "open Bounce" for the eleventh time
    ; means make me another, and fronting one of the ten already there is not
    ; that - it is indistinguishable from nothing happening, which is exactly
    ; how the field reported it. So a cap above one REFUSES, and ui_cmd turns
    ; the CF into snd_beep (SPEC.md 34.3), which is what this file's caller
    ; already believed happened.
    ;
    ; It reaches Timer and Bounce and nothing else: About and the Control
    ; Panel are cap 1, and a Disk window never gets here because fm_choose
    ; counts FM_MAXWIN itself and moves the frontmost window instead
    ; (SPEC.md 22.1) - a documented no-failure path that this must not
    ; disturb.
    cmp byte [si+KD_CAP], 1
    ja .failj

    call inst_find_kind         ; a true singleton: front the live one instead
    jc .failj                   ; only dying ones exist: retry later
    mov bp, inst_restore        ; un-minimize and show, THE one copy of it -
    jmp .lcall                  ; it banks BX, which neither this path nor
                                ; ui_tm_open's reads afterwards (BP is not
                                ; this routine's record until .alloc). The
                                ; show's own ui_lcall, below: [inst_lkhd] is
                                ; 0 on this path - fdlg_open sets it only to
                                ; launch KIND_FILES, whose cap is above 1 and
                                ; so never reaches the singleton front
                                ; (kernel size pass 21, -3: a call and a jmp)

.alloc:
    call inst_alloc
    jc .failj
    mov bp, di                  ; BP = our record for the duration
%if I_TASK != I_KIND + 1
  %error "app_launch writes I_KIND and I_TASK as one word"
%endif
    mov ah, 0xFF                ; I_KIND = the kind (AL: inst_alloc keeps AX)
    mov [di+I_KIND], ax         ; and I_TASK = none, beside it in one store -
                                ; NOW, while the record is unpublished: no
                                ; walker reads an I_STATE = 0 row, and a
                                ; refusal below leaves it free for inst_alloc
                                ; to zero again

    ; --- state-pool slot pick (SPEC.md 29.4) ---------------------------------
    xor dx, dx                  ; DX = the slot, which is also the cascade step
                                ; - and BL = the kind for the scan, from the
                                ; top: inst_next, inst_alloc and the cap test
                                ; all keep BX
    mov ax, [si+KD_POOL]        ; AX = the candidate state ptr, stepped by the
    or ax, ax                   ; stride rather than multiplied out per slot
    jz .tpl                     ; stateless: I_SPTR stays 0
.pslot:
    mov di, inst_tab - I_RECSZ  ; held by any same-kind record in use?
.pscan:
    call inst_next
    jc .pfree
    cmp bl, [di+I_KIND]
    jne .pscan
    cmp ax, [di+I_SPTR]
    jne .pscan
    add ax, [si+KD_SSIZE]       ; taken: the next slot
    inc dx
    cmp dl, [si+KD_CAP]
    jb .pslot
.failj:                         ; ...AND THE REFUSAL TRAMPOLINE, at no cost at
    jmp .fail                   ; all: this `jmp` was already here, and `.fail`
                                ; is past 160 bytes of pool scan, so the three
                                ; `jc .fail` around it were NASM's five-byte
                                ; inverted-short-plus-near-jmp (an 8086 has no
                                ; near `jcc`).  Aimed here they are two bytes
                                ; each and this jump does the rest: -9 with
                                ; nothing added.  Cold by construction - the
                                ; arms are at cap with nothing live, the heap
                                ; refusing, and the window table full

.pfree:
    mov [ds:bp+I_SPTR], ax      ; free candidate found
.tpl:
    ; --- window from the template, cascaded per pool slot --------------------
    push si
    mov si, [si+KD_TPL]
    push ds                     ; ES = ours: the template is kernel data, and
    pop es                      ; wm_create takes a kernel window from ES = CS
    xchg ax, dx                 ; cascade: (+16,+16) per pool slot so
    mov cl, 4                   ; instances don't stack exactly
    shl ax, cl
    xchg ax, cx                 ; ...carried in CX, which wm_create keeps (AL
                                ; is its answer, SPEC.md 11.104 - the push/pop
                                ; of AX round it went, kernel size pass 19)
    add [si], cx                ; x - cascaded IN THE TEMPLATE for this one
    add [si+2], cx              ; call, and put back the moment it returns:
    call wm_create              ; wm_create copies the record's first twelve
    pushf                       ; bytes out before it reads anything else, so
    sub [si], cx                ; nothing ever sees the template moved but it.
    sub [si+2], cx              ; It was copied to a 16-byte inst_tplbuf and
    popf                        ; offset there until kernel size pass 17 (-7
                                ; and -16 of .bss). Every kind's template is
                                ; .text, written by nothing else, and read
                                ; by nothing but this, on the UI task only;
                                ; wm_create preserves CX and SI (its banks)
    pop si                      ; BX = window (hidden), CF = table full
    jc .failj                   ; record was never published: still free
                                ; (the kind's feature bits - the Disk
                                ; window's WF_SIZABLE - are its class's style
                                ; word now, born in wm_create: SPEC.md 11.104)

    ; --- fill + bind + init --------------------------------------------------
    mov ax, [si+KD_ICON]
    mov [ds:bp+I_ICON], ax
    push si
    mov si, [si+KD_NAME]
    mov di, bp                  ; ES = DS already: .tpl set it for the
                                ; template copy and wm_create preserves it
                                ; (kernel size pass 16, -2). The kernel's own
                                ; strings: this was inst_set_name, ES = DS
                                ; around the ES-taking
    call inst_set_name_x        ; body, and app_launch was its one caller.
    pop si                      ; ES is app_launch's to restore (kret_es), and
                                ; the body preserves DI, so it is still BP
    call inst_bind_win          ; I_WIN + wm_owner

    mov ax, [si+KD_INIT]
    or ax, ax
    jz .noinit
    mov di, [ds:bp+I_SPTR]      ; DI = state ptr (0 if stateless)
    push si
    mov si, bp                  ; SI = record (KD_INIT contract)
    call ax
    pop si
.noinit:

    mov byte [ds:bp+I_STATE], 1    ; publish - the LAST record write

    ; NO TASK ARM. A built-in kind's row named a task entry until SPEC.md
    ; 14.8 - Bounce was the last to have one, spawned here on a
    ; SCH_BUILTIN_STK slice, with a .rollback that undid a half-built launch
    ; when the task table was full - and every kind left is task-less, so a
    ; launch that reaches this line has nothing left that can fail. A
    ; PACKAGE's worker is its own to spawn (OSAPI_TASK_SPAWN, SPEC.md 20.6),
    ; after the loader has published it, which is why it is not here either.
    mov bx, [ds:bp+I_WIN]
    mov bp, wm_show             ; BP is spent: the record's last use was above
.lcall:                         ; (the singleton front's way in, BP = restore)
    cmp byte [inst_lkhd], 0     ; the Standard File chooser is launched by a
    jne .held                   ; caller that HOLDS the lock (SPEC.md 38.6),
    call ui_lcall               ; and the lock is not recursive - so lock,
    db 0xB9                     ; show and unlock in ui_lcall's six bytes
.held:                          ; (kernel size pass 13, -4). mov cx, imm16:
    call bp                     ; the imm16 is `call bp`, and CX comes back off
.ok:                            ; the stack at kret_es (kernel size pass 15)
    db 0xA8                     ; test al, imm8 over .fail's stc: CF = 0, the
.fail:                          ; answer every caller reads
    stc
.out:
    jmp kret_es

; -----------------------------------------------------------------------------
; app_close_win - quit the instance owning a window (SPEC.md 29.4)
; in:  BX = window ptr; caller HOLDS the gfx lock; UI task only
; out: nothing (all registers preserved)
;
; Unowned window: plain wm_hide (defensive fallback). Task-less instance:
; synchronous teardown under the held lock - destroy the window, free the
; record. Task-owned instance: set the die flag and hide for instant
; feedback; the task notices at its next wake, gives up I_TASK and posts this
; close again (inst_task_die), and THAT close - the .dying arm - is the
; synchronous teardown, here on the UI task (SPEC.md 20.6). For a PACKAGE
; instance the region goes with the record (SPEC.md 29.2 rule 7) either
; way: mem_free_rec frees it, and every claim, just before the record is
; freed.
; -----------------------------------------------------------------------------
app_close_win:
    call wm_ask_close           ; SPEC.md 75.1: the window may REFUSE, and a
    jc app_close_ret            ; refusal means nothing at all happens - not
                                ; (kern_big's byte-longer `jnc app_close_now`
                                ; / `ret` parity form went with BR-4, whose
                                ; inst_task_die moved ui_task by an odd 13:
                                ; tests/unit/t_hotpar.py)
                                ; even the hide, because a window that is
                                ; asking "save changes?" has to stay on screen
                                ; to be answered. ABOVE the ownership test on
                                ; purpose: an unowned window's close reduces to
                                ; wm_hide, and the kernel's own dialogs read
                                ; that hide AS the cancel (SPEC.md 38.2, 75.3),
                                ; so their negotiator - if one is ever
                                ; installed - has to be able to refuse it too
; app_close_now - the same close, with the window's negotiator NOT asked: the
; answer to a close request (wm_close_req, SPEC.md 75.2) IS its answer, and
; asking again would put the alert up twice. ui_task's request pass is the one
; caller. It used to zero the record's W_ONCL first; a negotiator is a class
; slot now (SPEC.md 11.104), and the class is the package's, not ours to write
app_close_now:
    push di
    call inst_of_win            ; DI = record; CF = unowned
    jc .hide
    cmp byte [di+I_STATE], 1
    ja .dying                   ; 2: dying already - see .dying
    jne .hide                   ; 0: nobody's, re-hide, idempotent
    inc byte [di+I_STATE]       ; 1 -> 2, dying: lock-held readers skip it
                                ; from here (an inc of the 1 just tested, -1:
                                ; kernel size pass 17) -
                                ; and for a TASKED instance it is the die flag
                                ; (SPEC.md 14/29), set ahead of the test so
                                ; both arms share it (kernel size pass 16, -4)
.dying:                         ; ...AND A DYING RECORD WHOSE WORKER HAS LEFT
    cmp byte [di+I_TASK], 0xFF  ; (I_TASK = 0xFF, written by inst_task_die in
    jne .hide                   ; the IF=0 window that ends in its task_exit)
                                ; is torn down HERE, on the UI task's stack,
                                ; by the same tail as a task-less close: the
                                ; worker posted its window's close request
                                ; (SPEC.md 20.6, 75.2) rather than run the
                                ; repaint chain on a 128-byte slice. With a
                                ; worker still in it, the die flag stands and
                                ; this is the re-hide it always was
    call toast_owner_gone       ; ITS OLD MESSAGE GOES FIRST, before anything
                                ; below can raise a NEW one (SPEC.md 59.6).
                                ; cp_flush_close writes SYSTEM.CFG and says
                                ; whether that worked - the panel's last act
                                ; is a report about the panel - so a kill
                                ; ordered after it would take that report
                                ; with it, and the ordering is what makes
                                ; that impossible rather than a claim about
                                ; whose slot inst_caller answers with
%ifdef KERN_BIG
    cmp byte [di+I_KIND], KIND_HIBER
    jne .nohib
    call COLD_SEG:hbf_closed    ; the Hibernate window went by a route its
.nohib:                         ; module did not take - the close box, Close
%endif                          ; Window, the Task Manager - so the image can
                                ; go now (SPEC.md 87.1)
    cmp byte [di+I_KIND], KIND_CTRL
    jne .noflush                ; the Control Panel defers its settings write
%ifdef OS88_DRIVERS             ; (kern_small: there are none to tell)
    call COLD_SEG:drv_cp_closed_x ; ...and tell the drivers, which is where the
                                ; hard disk's tool image goes back (SPEC.md
                                ; 31.9.1). BEFORE the settings write, so a
                                ; driver that stages something on the way out
                                ; is staging it into the blob that is about to
                                ; be written rather than the one after
%endif
                                ; (...and the Customize window, BEFORE the
                                ; write and ungated by it: a close with nothing
                                ; to save is still a close, SPEC.md 76.14.14 -
                                ; drv_cp_closed_x's own tail on kern_big)
    call COLD_SEG:cpf_cp_flush_close ; to here (SPEC.md 31.8): one floppy write per
                                ; session instead of one per click. Only the
                                ; TASK-LESS branch needs it - the panel owns
                                ; no task, so it can never reach
                                ; inst_task_die - and only on CLOSE, because
                                ; minimizing leaves it open
.noflush:
    call inst_rel_rec           ; free every sound grant and every
                                ; extended-memory block before the record goes
                                ; (SPEC.md 29.4/34.3/41.5). It may run BEFORE
                                ; the windows where mem_free_rec may not, and
                                ; the reason is the rule below read exactly: a
                                ; freed REGION makes a survivor's procs a wild
                                ; call, and nothing up there is ever code
                                ; (SPEC.md 20.8 rule 1) or even addressable in
                                ; real mode
    call inst_unwin             ; the window (BX, which owns DI) and then the
                                ; region's others - and the windows go BEFORE
                                ; the claims: the repaint inside a destroy
                                ; far-calls every survivor, and a survivor
                                ; whose procs live in a freed region is a wild
                                ; call
    call mem_free_rec           ; ...then every heap claim (SPEC.md 50.4)
%ifdef KERN_BIG
    call COLD_SEG:desk_drop_x   ; ...and DESK.DRV, if that was the last
%endif                          ; widget (SPEC.md 11.103.10)
    mov byte [di+I_STATE], 0    ; record (and any package region) free
    pop di
.ret:                           ; app_close_ret: app_close_win's refusal,
    ret                         ; nothing pushed (an `equ`, below, so that
.hide:                          ; .hide stays in this routine's scope)
    pop di                      ; instant visual feedback + repaint, as a
    jmp wm_hide                 ; TAIL: wm_hide takes BX and keeps every
                                ; register, so DI is ours to put back first
                                ; and its `ret` is this routine's (kernel
                                ; size pass 21, -1: the `jmp short .out` over
                                ; the call)
app_close_ret equ app_close_now.ret
                                ; (kern_big's parity pad here and menu.inc's
                                ; before menu_popup cancelled, with nothing
                                ; hot between them: kernel size pass 14)

; -----------------------------------------------------------------------------
; inst_minimize - send a window's instance to the dock
; in:  BX = window ptr; caller holds the gfx lock
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
inst_minimize:
    push di
    call inst_of_win
    jc .hide                    ; unowned: plain hide
%ifndef WM_ANIM
    or byte [di+I_FLAGS], IF_MIN
%else
    or byte [di+I_FLAGS], IF_MIN | IF_FSMIN ; minimized, and down from
    test byte [bx+W_FLAGS], WF_FULL   ; fullscreen unless the window says not
    jnz .nofs                         ; (kernel size pass 21, -4: the bit set
    and byte [di+I_FLAGS], ~IF_FSMIN & 0xFF ; with IF_MIN and cleared when it
                                      ; is not, for a clear and a set on the
                                      ; full arm). SPEC.md 11.99.5: going down
                                      ; from fullscreen, so the way back does
                                      ; not zoom. Read off the WINDOW and not off
.nofs:                                ; [wm_fs] - the fact wanted is about THIS
                                      ; window, the latch is wm.inc's, and
                                      ; wm_hide is about to clear both
    call wm_an_ok               ; MAY IT? (SPEC.md 76.11.1) This site called
    jnc .hide                   ; wm_anim DIRECTLY and was the one path that
                                ; did not ask - so the Theme page's switch
                                ; turned the OPEN zoom off and left this one
                                ; running, and WF_NOANIM and the fullscreen
                                ; test were bypassed with it: a minimize while
                                ; an fsx bracket owns the screen drew an XOR
                                ; outline over somebody's borrowed surface,
                                ; which is the hazard 11.99 names
    push ax                     ; SPEC.md 11.99: the window flies to its tile -
    push bx                     ; BEFORE wm_hide, while it is still on the
    push cx                     ; glass. wm_an_d = this record's dock tile:
    push dx                     ; inst_an_tile, written at its one call site
    call inst_tile_rect         ; (size pass 9)
    call rect_put               ; <- AX..DX, four adjacent words
    dw wm_an_d
    pop dx
    pop cx
    pop bx
    pop ax
    push si
    mov si, bx
    mov di, wm_an_s             ; DI is the routine's own to spend from here:
    call wm_an_setw             ; wm_hide reads BX alone and the `pop di` at
    call wm_anim                ; the foot puts the record back
    pop si
%endif
.hide:
    pop di                      ; ...and wm_hide as a TAIL: it reads BX alone
    jmp wm_hide                 ; and keeps every register, so the record is
                                ; ours to put back first (kernel size pass 21,
                                ; -1: app_close_now's shape)

%ifdef WM_ANIM
; -----------------------------------------------------------------------------
; inst_an_tile - fill wm_an_d with this record's dock tile (SPEC.md 11.99)
; in:  DI = the instance record
; out: nothing; every register preserved
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; inst_tile_rect - this record's dock tile, in registers
; in:  DI = the instance record
; out: AX = x1, BX = y1, CX = x2, DX = y2
; clobbers: AX, BX, CX, DX, flags
;
; inst_an_tile had the rect in exactly these four registers one instruction
; before it stored it, and inst_unmin then read the same four words back.
; -----------------------------------------------------------------------------
inst_tile_rect:
    call inst_idx               ; AX = this record's instance index
    mov cx, ax
%ifdef DOCK_OPT
    jmp dock_slot_rect          ; near - dock.inc is .text (SPEC.md 30). The
                                ; SLOT's tile, which a packed side strip puts
                                ; somewhere else (SPEC.md 30.5.1)
%else
    jmp dock_tile_rect          ; near - dock.inc is .text (SPEC.md 30)
%endif

; (inst_minimize's anim arm carries this body since size pass 9.)

; -----------------------------------------------------------------------------
; inst_unmin - clear the minimized bit AND say where the window is coming from
; in:  DI = the instance record; caller holds the gfx lock and calls wm_show
;      itself immediately afterwards
; out: nothing; every register preserved
;
; SPEC.md 11.99.3. All four un-minimize paths used to be a bare
; `and byte [di+I_FLAGS], 0xFE` followed by wm_show, and that is exactly one
; instruction too clever: it throws away the only fact that says the window is
; coming out of the dock rather than opening fresh, and wm_show cannot get it
; back. One routine does both halves so a fifth path cannot forget the second.
; -----------------------------------------------------------------------------
inst_unmin:
    test byte [di+I_FLAGS], 1   ; ...AND ONLY A REAL UN-MINIMIZE ARMS A TILE.
    jz .out                     ; Three of the four callers front an instance
                                ; that need not be minimized at all -
                                ; inst_find_kind and its two siblings match on
                                ; I_STATE and never look at this bit - and an
                                ; arm there flies an outline out of a dock tile
                                ; onto a window that never left the screen
    and byte [di+I_FLAGS], 0xFE
    test byte [di+I_FLAGS], IF_FSMIN
    jz .zoom                    ; SPEC.md 11.99.5: it went down from fullscreen
    and byte [di+I_FLAGS], 0xFD
.out:                           ; (the not-minimized arm's `ret` too: kernel
    ret                         ; size pass 21, -1) ...so nothing is armed and
                                ; wm_show's wm_an_open finds nothing to fly
.zoom:
    push ax
    push bx
    push cx
    push dx
    call inst_tile_rect         ; the tile in AX/BX/CX/DX, ARMED as the next
    call rect_put               ; wm_show's source (wm_an_arm, written here:
    dw wm_an_s                  ; this was its one call - kernel size pass
    mov byte [wm_an_armed], 1   ; 17, -4). It used to go through wm_an_d and
                                ; come straight back out, and that store was
                                ; dead anyway: the wm_show this caller makes
                                ; next reaches wm_an_open, which writes
                                ; wm_an_d itself (wm_an_setw) before wm_anim
                                ; ever reads it
    jmp kret_dx
%endif

; -----------------------------------------------------------------------------
; inst_restore - bring a minimized instance back
; in:  DI = instance record (I_STATE = 1); caller holds the gfx lock
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
inst_restore:
    push bx
%ifdef WM_ANIM
    call inst_unmin             ; the bit, AND where it is flying from (11.99.3)
%else
    and byte [di+I_FLAGS], 0xFE
%endif
    mov bx, [di+I_WIN]
    call wm_show
    pop bx
    ret

; -----------------------------------------------------------------------------
; inst_task_die - a worker leaves its instance (SPEC.md 20.6, 29.4)
; in:  DI = the CURRENT task's instance record; gfx lock NOT held
; out: NEVER RETURNS - ends in task_exit, with no release byte
;
; Reached from inst_pkg_alive below and from kern_mega's fault-kill
; (mega_fkill's .worker, on the stack that faulted). It TEARS NOTHING DOWN:
; it gives up I_TASK and posts its window's close request, and ui_task's
; close pass finishes the close on the UI task's stack (app_close_now's
; .dying arm). Until size pass 19 it ran gfx_lock, inst_unwin, desk_drop_x
; and mem_free_rec right here, on the worker's own slice - whose repaint can
; reach another package's W_PAINT (BR-4).
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; inst_sweep_seg - destroy the region's OTHER windows, if it has a region
; in:  DI = the instance record; the gfx lock HELD
; out: nothing (all registers preserved)
;
; A package can have made windows it never bound to the record, and they must
; not outlive the region (SPEC.md 20.2): I_SPTR is its segment, and I_SIZE is
; what tells a package's record from a built-in's, whose I_SPTR is a state
; pointer. Three teardowns swept it by hand.
; -----------------------------------------------------------------------------
; inst_unwin - the same, AFTER destroying the record's own window BX (and
;              clearing I_WIN) when BX is not 0. The two teardowns both wrote
;              the destroy, the clear and the sweep out in that order until
;              size pass 10. BX is the caller's I_WIN; kern_mega's
;              mega_fkclose may pass 0 (wm_destroy with BX = 0 would zero
;              the cold-entry jmp at 0800:0000), app_close_win's is never 0.
inst_unwin:
    or bx, bx
    jz inst_sweep_seg
    call wm_destroy             ; frees the wm slot + wm_owner, repaints
    and word [di+I_WIN], 0      ; (the cmp below writes the flags anyway)
inst_sweep_seg:
    cmp word [di+I_SIZE], 0
    je .out
    push ax
    mov ax, [di+I_SPTR]
    call wm_destroy_seg
    pop ax
.out:
    ret


; =============================================================================
; Package worker tasks (SPEC.md 20.6)
;
; The two API-table targets that let a LOADED PACKAGE own exactly one
; background task - the first time package code is pre-empted against
; anything but the UI task. Everything in this pair's design falls out of
; one property: while a worker exists, NOTHING frees its instance record.
; app_close_win reads I_TASK != 0xFF and takes the die-flag path, which
; frees nothing; the teardown that would free the record (and with it the
; package region, SPEC.md 29.2 rule 7) runs only once the worker has
; written I_TASK = 0xFF and posted its close in the IF=0 window that ends
; in its own task_exit (inst_task_die) - and then on the UI task.
; =============================================================================

; -----------------------------------------------------------------------------
; inst_wchk - is BX a plausible window record pointer, owned by a LIVE
;             instance? (module-internal)
;
; in:  BX = a window ptr that came from a PACKAGE (never trusted)
; out: CF = 0 BX is inside wm_wins and record-aligned, and DI = the record of
;      the instance that owns it, which is live (I_STATE 1); CF = 1 it is not
;      a window, or nobody owns it, or its owner is dying. DI undefined then
; clobbers: DI (an output), flags
;
; ...and the owner half is inst_of_win plus the live test, which BOTH callers
; wrote out after the bound until size pass 10 (11 bytes each).
;
; The two routines below are the first API slots that hand a package-supplied
; pointer to inst_of_win, and inst_of_win is not defensive: wm_ptr2idx's
; `div cl` FAULTS (int 0, no handler installed) once BX - wm_wins reaches
; 256*WIN_SIZE, taken unsigned, so a BX below the table faults too (its
; clamp bounds the index it returns, so the `wm_owner+si` load is bounded;
; the fault is not), and a pointer that is in range but not a window names
; the last one. This is that test. The loader does not need
; it on an aborting entry - its abort path never consults BX, sweeping by
; W_SEG instead (SPEC.md 20.2).
; -----------------------------------------------------------------------------
inst_wchk:
    push ax
    push cx
    mov ax, bx
    sub ax, wm_wins             ; BELOW the table wraps high, so the one
    cmp ax, MAX_WIN * WIN_SIZE  ; unsigned compare is both ends - wm_isrec's
    jae .bad                    ; test (kernel size pass 17: a `jc` went)
    mov cl, WIN_SIZE            ; AX <= 239 here, so the 8-bit div is safe
    div cl                      ; AH = offset mod WIN_SIZE
    test ah, ah
    jnz .bad                    ; not record-aligned
    call inst_of_win            ; DI = the record owning BX; CF = unowned
    jc .bad
    cmp byte [di+I_STATE], 1    ; live only - a dying instance owns nothing
    jne .bad                    ; (2 = close requested, 0 = already gone)
    CLC_OR_STC .bad             ; CF = 0 a live window, or (.bad) CF = 1
    pop cx                      ; POP touches no flags: CF survives
    pop ax
    ret

; -----------------------------------------------------------------------------
; inst_pkg_fence - the package ownership fence (SPEC.md 20.6, 53.1)
;
; in:  AX = a near entry offset inside the package image (package input)
;      BX = the package's own window ptr (package input, never trusted)
;      ES = the CALLER's DS, stamped by the API stub (SPEC.md 20.3)
; out: CF = 1 refused, DI undefined.  CF = 0 and DI = the instance record
; clobbers: DX (the ES scratch), DI (an output) and the flags
;
; Written out twice before this existed - inst_pkg_spawn's copy below and
; fsx_run's (fsx.inc), which carried the comment "the fence is
; inst_pkg_spawn's, verbatim".  Both callers write DX immediately after the
; fence, which is why the scratch is DX and costs no bank.
; inst_pkg_spawn keeps its own `cmp byte [di+I_TASK], 0xFF` after this: one
; worker per instance is its rule, not the fence's.
; -----------------------------------------------------------------------------
inst_pkg_fence:
    call inst_wchk              ; a package pointer: bound it before any deref,
    jc .fail                    ; and DI = its live owner's record
    test byte [di+I_KIND], KIND_PKG ; a package instance...
    jz .fail
    mov dx, es                  ; ...whose SEGMENT is the one calling us: ES
    cmp dx, [di+I_SPTR]         ; is the caller's DS and a package's DS is its
    jne .fail                   ; own segment, so this is an identity test
    cmp ax, [di+I_SIZE]         ; ...and an entry inside its own image+bss.
    cmc                         ; CF=1 (below) is the ACCEPT here, so one cmc
    ret                         ; is the whole answer - no clc, no branch
.fail:
    stc
    ret

; -----------------------------------------------------------------------------
; inst_pkg_spawn - give a package instance its one worker task (SPEC.md 20.6)
;
; in:  AX = near entry point inside the package image (a plain offset in the
;           package's own segment - v3 has no relocation, SPEC.md 20.1/20.2)
;      BX = the package's own window ptr (what OSAPI_WM_CREATE returned)
; out: CF = 1 refused, nothing created; CF = 0 and AL = the task slot
; clobbers: AL (an output) and the flags - every other register preserved,
;           AH included
;
; Context (binding): the caller MUST HOLD THE GFX LOCK. Every sanctioned
; site does - W_PAINT / W_ONKEY / W_ONCLICK (SPEC.md 11), an AM_ONCMD menu
; handler (SPEC.md 12.2) and a file-dialog completion proc (SPEC.md 38.6)
; are all dispatched under it. Holding it is not a convenience: it is what
; excludes app_close_win, which also runs under the lock and which would
; otherwise be free to read I_TASK = 0xFF, take its task-less path and free
; the record while the brand-new worker is starting up inside the region.
; Nothing on this path takes a lock or yields, so a held lock is safe.
; (Exclusion against another SPAWNER is task_spawn's own IF=0 window, not
; this lock - W_PAINT is dispatched by whichever task drives the repaint,
; while app_launch spawns lock-free on the UI task. See SPEC.md 8.)
;
; OWNERSHIP FENCE (SPEC.md 20.6). BX is package input, so finding a live
; record is not enough: the record found must be a PACKAGE instance whose
; own region contains the entry point in AX. Without that test a package
; could hand over a stranger's window - a stale pointer, or one harvested
; from wm_wins - and the kernel would write the STRANGER's I_TASK, flipping
; that instance onto the die-flag close path (its close box would then hide
; it forever, waiting on a worker it does not own) while the caller's own
; record stayed task-less and its close took the synchronous path, freeing
; the region its worker is still executing in. Region containment is the
; cheap way to say "this entry belongs to this record": a second instance
; of the same package lives at a different base, so it is refused too.
;
; NOT callable from the package entry proc: the loader publishes I_STATE=1
; and binds wm_owner only AFTER the entry returns (SPEC.md 21 step 9), so
; inst_of_win would find nothing and this would answer CF=1.
; -----------------------------------------------------------------------------
inst_pkg_spawn:
    push bx
    push cx
    push dx
    push di
    call inst_pkg_fence         ; the ownership fence, shared with fsx_run
    jc .fail
    cmp byte [di+I_TASK], 0xFF  ; one worker per instance: I_TASK is a single
    jne .fail                   ; byte and is never cleared once set - this is
                                ; spawn's own rule, so it stays here
    push ax                     ; BANK THE CALLER'S AH on the stack, not in CH:
                                ; since SPEC.md 8.7 CX carries the stack class
                                ; into task_spawn, so both halves are spoken
                                ; for. `pop` writes no flags either, which is
                                ; the property the old `mov ah, ch` was chosen
                                ; for and the reason this substitution is safe
    call inst_fhome_idx         ; DX = instance index = (rec - inst_tab) >> 5,
    mov dx, bx                  ; said in the ONE place that arithmetic lives
                                ; (SPEC.md 29.4). It lands in the worker's DX
                                ; and its DL in T_INST, so the Task Manager
                                ; attributes the task to this instance (SPEC.md
                                ; 8/28). BX is written by the next instruction
                                ; and inst_fhome_idx banks AX itself
    mov es, [di+I_SPTR]         ; the worker runs in the package's segment,
                                ; ...and ITS OWN HEADER says how much stack it
                                ; wants (SPEC.md 8.7). Byte +15, which padded
    mov bl, [es:LD_H_CLASS]     ; the dispatcher and is 0 on every package
    and bx, 0x3F                ; (bits 7 and 6 are OS88_HIGH and OS88_HIGHMEM
                                ; and not the class; BH goes with them)
                                ; built before this - and 0 is "no opinion",
                                ; which gets the largest class, so nothing has
                                ; to be rebuilt to keep working. ES IS NOT PUT
                                ; BACK: the one door in is OSAPI's X cell,
                                ; whose api_x banks and restores ES round this
                                ; whole body, and inst_pkg_fence above was the
                                ; last reader of the stamped value
    xor cx, cx                  ; task_spawn's own spelling of "no opinion"
    dec bx                      ; ...which class 0 IS: it wraps to FFFFh and
                                ; takes the refusal arm (kernel size pass 20:
                                ; sch_clsbytes starts at class 1)
    cmp bx, SCH_NCLASS - 1      ; AN INDEX OUT OF RANGE IS NOT A REFUSAL: a
    jae .havecls                ; package with a byte we do not understand gets
    shl bx, 1                   ; the largest class and launches, where a
    mov cx, [bx+sch_clsbytes]   ; refused launch would be a hostile-input
.havecls:                       ; failure over a field nobody validated
    mov bx, [di+I_SPTR]         ; the segment (kernel size pass 20: read
                                ; twice rather than banked, -1)
    call task_spawn             ; in AX = entry, BX = seg, CX = stack, DX = arg
    pop cx                      ; the banked AX...
    mov ah, ch                  ; ...and the caller's AH out of its high half
    jc .out                     ; task table full: nothing was created
    mov [di+I_TASK], al         ; the record now owns the worker
    CLC_OR_STC .fail            ; CF = 0 spawned, or (.fail) CF = 1
.out:
    pop di
    pop dx
    pop cx
    pop bx
    ret                         ; (the class mask above is one byte longer
                                ; than the bit-7 shift it replaced, and
                                ; serial's teardown call in inst_rel_rec three:
                                ; the two are an even four together, so
                                ; ui_task keeps the parity t_hotpar pins
                                ; without the pad each once carried - kernel
                                ; size pass 14)

; -----------------------------------------------------------------------------
; inst_pkg_alive - the worker's liveness check, and its only way to die
;                  (SPEC.md 20.6)
;
; in:  BX = the package's own window ptr; the gfx lock must NOT be held
; out: returns with EVERY register AND the flags preserved if the instance
;      is still live - otherwise NEVER RETURNS: it leaves through
;      inst_task_die, which gives up I_TASK, posts the window's close and
;      task_exits with no release byte inside one IF=0 window; ui_task's
;      close pass then tears the instance down on its own stack (SPEC.md
;      20.6)
;
; Called by the worker at least once per outer-loop iteration, and never
; with the gfx lock held: the lock is not reentrant and the worker that
; leaves holding it leaves it held (SPEC.md 7, 20.6 rule 4).
;
; The liveness QUESTION is asked of BX, per the ABI. The teardown IDENTITY
; is taken from the running task's T_INST instead, and that split is
; deliberate: BX may name nothing at all (a destroyed window reads as
; wm_owner = 0xFF), and answering "no record" by simply exiting would leave
; I_TASK naming a freed slot with the instance record and the package region
; leaked for the rest of the session - the exact failure this routine exists
; to prevent. T_INST is authoritative: task_spawn stored it from
; inst_pkg_spawn's own DL and nothing else ever writes it.
;
; The one caller T_INST cannot speak for is the UI TASK, whose T_INST is a
; hard 0xFF (sched_init) - so a package calling this from a window callback
; with a stale BX would reach .orphan and task_exit slot 0. The UI task
; never sleeps and never exits: that is the invariant task_exit's own
; "resume the outgoing task" fallback rests on, and killing it takes the
; event ladder, menu tracking and every future gfx_unlock with it. Calling
; ALIVE off the worker is a contract violation; the bounded answer to it is
; to return, which is what the guard at .die does.
; -----------------------------------------------------------------------------
inst_pkg_alive:
    pushf                       ; the contract includes the flags: this call
    push di                     ; sits inside the worker's inner loop
    call inst_wchk              ; DI = the LIVE record owning BX, or CF = 1:
    jc .die                     ; not a window, unowned, or close requested
.live:
%ifdef OS88_COMPACT
%ifndef NOPARK
    cmp byte [inst_parkreq], 0  ; THE COMPACTION PARK (SPEC.md 66.5). This is
    je .out                     ; the one call rule 2 already makes mandatory
                                ; once per outer loop, and therefore the one
                                ; point at which a worker is known to hold no
                                ; pointer derived from any claim of its own
    push ax                     ; --- what was inst_park_wait (size pass 9).
    push bx                     ; And NOT DI: this only READS it, and neither
                                ; callee writes it - inst_idx takes it as its
                                ; input, inst_park_hold touches BX alone, and
                                ; task_yield restores the whole frame
    call inst_idx               ; AX = the index. inst_idx BANKS CX, which is
    cmp ax, INST_MAX            ; why there is no copy of it here: the first
    jae .np                     ; cut wrote CL and then pushed, so the pop
                                ; restored a 5, and OSAPI_TASK_ALIVE - which
                                ; promises every register back - handed a
                                ; worker CL = 5 on exactly the pass a
                                ; compaction was pending. Not a record at
                                ; all: park nothing
    call inst_park_hold
.np:
    pop bx
    pop ax
%endif
%endif
.out:                           ; point at which a worker is known to hold no
    pop di                      ; pointer derived from any claim of its own -
    popf                        ; it is at the top of its own loop
    ret

.die:                           ; NEVER RETURNS - the frame above is abandoned
    cmp byte [sch_cur], 0       ; ...unless we are the UI task, which must
    je .live                    ; never exit (see the banner)
    call sch_currec             ; our OWN record, via the task record's
    mov al, [bx+sch_tasks+T_INST] ; T_INST
    cmp al, INST_MAX
    jae inst_task_die.x         ; no record of ours at all - cannot happen:
                                ; no release byte - the sbl_refill_task
                                ; precedent (SPEC.md 34.5); never returns
    call inst_ptr               ; DI = inst_tab + index*32 - and INTO
                                ; inst_task_die, below: never returns. The
                                ; record is closed whatever BX said, or its
                                ; region, dock tile and tm row leak for the
                                ; session, which is the failure this routine
                                ; exists to prevent. Its I_WIN is never 0: the
                                ; spawn's fence wanted a live bound window,
                                ; and only the teardowns clear it

; -----------------------------------------------------------------------------
; inst_task_die - HERE, under inst_pkg_alive's .die, which falls into it
; (kernel size pass 20: its `jmp` and .orphan's own tail, -8)
inst_task_die:
    cli                         ; ONE IF=0 WINDOW from here to task_exit's
                                ; switch (task_exit opens with its own cli):
                                ; the UI task cannot tear the record down
                                ; while this task still runs, so nothing it
                                ; frees is under a live task
    mov byte [di+I_TASK], 0xFF  ; no worker any more: app_close_now's .dying
                                ; arm may now finish the close
    mov bx, [di+I_WIN]          ; never 0 here: inst_pkg_spawn's fence wants a
    call wm_close_req           ; live BOUND window, and only the teardowns
                                ; clear I_WIN. THE TEARDOWN IS POSTED, not
                                ; run (SPEC.md 20.6, BR-4): its repaint ends
                                ; in wm_dock_under and menu_draw_bar, which
                                ; can far-call ANOTHER package's W_PAINT,
                                ; and a worker slice as small as Bounce's
                                ; has 64 bytes left after the interrupt floor.
                                ; ui_task's close pass runs app_close_now
                                ; on its own stack: toast_owner_gone,
                                ; inst_rel_rec, inst_unwin, mem_free_rec,
                                ; desk_drop_x - in that order, under the lock.
                                ; I_STATE is left as it is: 2 after a close
                                ; or a kern_mega fault-kill (mega_fkill set
                                ; it), 1 when ALIVE was handed a BX that is
                                ; not ours - app_close_now takes both
.x:                             ; (inst_pkg_alive's .orphan too, which has
    xor bx, bx                  ; no record to post: kernel size pass 20)
    jmp task_exit               ; no release byte: the UI task frees the
                                ; record (the .orphan precedent); never
                                ; returns

; -----------------------------------------------------------------------------
; inst_launch_post - post a deferred launch of a DISK WINDOW (SPEC.md 29.4)
; in:  nothing (AL is not read); callable under the gfx lock (one atomic byte
;      store). Drained by ui_task step 3 (SPEC.md 13); rapid posts coalesce.
; out: nothing (all registers preserved, the flags spent)
;
; IT POSTS ONE KIND. It took AL = any kind while the Builtins menu posted the
; Timer and Bounce through it too; since SPEC.md 14.8 its one caller is the
; Disk window's New Window (fm_newwin), so the kind is a constant and the word
; a byte (kernel size pass 13). ui_task's drain still takes it as kind + 1.
; -----------------------------------------------------------------------------
inst_launch_post:
    mov byte [inst_launch], KIND_FILES + 1
    inc byte [ui_post]          ; ...and SAY SO once (SPEC.md 13.13)
    retf

; =============================================================================
; osapi_sys_snapshot_x - a door cell's COLD body: the scheduler and the
;                        instance table, in
;                  ONE cli window (SPEC.md 20.9/28.2)
;
; in:  ES:DI = a SYS_SNAPSHOT_SIZE buffer the caller owns
; out: BX = INST_MAX; the buffer filled; DI unchanged
; clobbers: AX, BX (the output) and the flags
;
; The AX = MAX_TASKS answer was withdrawn at kernel size pass 19 (nogrow):
; nothing read it, and SS_NTASK carries the same figure. -3 bytes.
;
; This is the whole of what a task monitor cannot get any other way, and it
; is ONE call rather than two on purpose. task_exit frees an instance record
; inside the same IF=0 window that frees its task slot (SPEC.md 8), so a
; reader that takes the scheduler half and the instance half separately can
; see a slot live in one and gone in the other. What that costs is not a
; wrong row for one frame: both halves feed a per-interval DIFF of a running
; cycle counter, so a torn pair bills a real slice to the wrong row and the
; error persists in the percentages until something else disturbs them.
;
; The names ride inside the window too. They do not have to - a name is
; written once at inst_alloc and never again - but they are 192 of the 414
; bytes and splitting the copy would put a second loop over the same table
; for no other reason. The whole window is roughly 2.2-2.6 ms at 4.77MHz -
; still the longest IF=0 window in the system, and safe by about 3x: the 8250
; holds one mouse byte and the next is ~8.3 ms behind it at 1200 baud, and the
; PIT is only delayed, never lost. That margin is the reason for the
; twice-a-second caller rule below, and it shrinks if MAX_TASKS or INST_MAX
; ever grow - re-derive it before growing either.
;
; RE-DERIVED when the three copies became string ops, by the same method the
; old 3.5-4 ms figure used (8088 clocks with EA and prefetch, not measured).
; What moved: the 192 name bytes are 12 x `rep movsw` of 8 words, ~209 clocks
; a record against ~700 for the byte loop; the 64 bytes of cycle counters are
; one `rep movsw` of 16 words, ~409 against ~864; the 8 task states are
; `movsb` + a stride, ~312 against ~384. That is about 6,500 clocks - 1.4 ms -
; out of the window, and it is why the margin is a third better rather than
; the same. Everything else in here is unchanged field-at-a-time work.
;
; SSI_KB is the one field filled OUTSIDE it. mem_owned_kb is a scan of the
; claim table, which is not what the window is protecting, and it takes
; INST_MAX scans of MEM_MAX records - four hundred iterations that have no
; business running with interrupts off.
; =============================================================================
section .cold                   ; COLD (SPEC.md 2.6, 29.9.1): 236 bytes of the
                                ; 64KB segment for a slot the Task Manager asks
                                ; about once a second. The API cell above it is
                                ; an OSAPI_JSLOT into a ten-byte `.text` stub
                                ; that owns the DS switch and the far call, so
                                ; the published offset does not move and no
                                ; caller changes. Zero new cw_ shims - and its
                                ; one outbound is NEAR now: it was left as
                                ; `call COLD_SEG:mem_owned_kb_x` when this body
                                ; moved here, which is a far call from COLD_SEG
                                ; to COLD_SEG and a four-byte trampoline in
                                ; memory.inc to receive it
osapi_sys_snapshot_x:
    push cx                     ; (no DX: nothing below writes it - not even
    push si                     ; mem_owned_kb, which banks its own)
    push di                     ; (no BP: the RCSLOT cell's own `push bp` /
                                ; the door's `pop bp` bank it round this body)

    mov bp, di                  ; BP = the buffer base, for life

    pushf
    cli
    cld                         ; the three rep/string copies below need DF=0,
                                ; and it goes AFTER the pushf so the popf at
                                ; the end hands the CALLER its own DF back -
                                ; packages do use std (apps/word, apps/sheet,
                                ; apps/notepad and a dozen more)
%if SS_TICKS != 0 || SS_CUR != 2 || SS_COOP != 3 || SS_NTASK != 4 || \
    SS_NINST != 5 || SS_TSTATE != 6
  %error "osapi_sys_snapshot stores the header as three stosw and lands on SS_TSTATE"
%endif
    mov ax, [ticks]
    stosw                       ; SS_TICKS
    mov ax, [sch_coop]          ; AL = [sch_coop], AH = [sch_cur]: the pair
    xchg al, ah                 ; is adjacent the other way round (sched.inc's
    stosw                       ; %if) - SS_CUR, SS_COOP (kernel size pass
                                ; 21, -2 against two byte loads)
    mov ax, (INST_MAX << 8) | MAX_TASKS
    stosw                       ; SS_NTASK, SS_NINST - and DI is at SS_TSTATE

    mov si, sch_tasks + T_STATE ; T_STATE per slot
    mov cx, MAX_TASKS
.ssnap:
    movsb                       ; DS:SI -> ES:DI, both advanced by one...
    add si, T_SIZE - 1          ; ...so the gather's stride is one less here
    loop .ssnap
    mov bl, [sch_idleslot]      ; ...and the IDLE TASK is named by a state of
    inc bl                      ; its own (SPEC.md 28.7): it is READY like any
    jz .noidle                  ; other ready task and reading it as one makes
    xor bh, bh                  ; the process page charge 97% of the machine
                                ; to a row it cannot explain. A fourth value
                                ; costs no byte of the snapshot, which a slot
                                ; index in the header would have - and every
                                ; field after it moving is an ABI break for
                                ; something the Task Manager alone reads. DI
    mov byte [es:bx+di-MAX_TASKS-1], 3 ; is one past the last state copied,
                                ; and BX the slot PLUS ONE: 0xFF (none) is
                                ; tested as `inc` reaching 0, a byte under
                                ; the compare
.noidle:

    mov si, sch_cycles          ; ...and the cycle counters, MAX_TASKS dwords
    lea di, [bp+SS_TCYC]
    mov cx, MAX_TASKS * 2       ; ...WORDS: MAX_TASKS dwords, contiguous
    rep movsw

    ; --- the instance table, VERBATIM (SPEC.md 29.1.2) ----------------------
    ; The snapshot record IS the instance record - same fields, same offsets,
    ; same stride - so the whole table is one string move. It used to be a
    ; per-field transcription between two layouts: eight reads, eight writes
    ; and a second `rep movsw` for the name, 79 bytes of straight-line code
    ; inside the cli window this routine exists to keep short.
    ;
    ; DS:SI is the kernel's own table and ES:DI the caller's buffer, both
    ; already positioned; `cld` is done above. INST_MAX is the KERNEL's, which
    ; is what SS_NINST reports and what the SDK's own (always 12) over-sizes
    ; the buffer against - so a kern_small snapshot fills six records and says
    ; six, exactly as the per-record loop did.
    mov si, inst_tab
    lea di, [bp+SS_INST]
    mov cx, INST_MAX * I_RECSZ / 2
    rep movsw
    popf

    ; --- and the heap share per instance, with interrupts back on -----------
    ; A package's claims are stamped with the segment it runs in and a
    ; built-in's with its slot (SPEC.md 50.2), so which owner word to ask for
    ; depends on the record we just copied.
    lea di, [bp+SS_INST]
    xor si, si                  ; SI = slot
.claim:
    xor ax, ax
    cmp byte [es:di+SSI_STATE], 0
    je .cstore
    mov bx, si
    test byte [es:di+SSI_KIND], KIND_PKG
    jz .cown
    mov bx, [es:di+SSI_SEG]
.cown:
    call mem_owned_kb           ; in BX = owner word; out AX = KB
.cstore:
    mov [es:di+SSI_KB], ax
    add di, SSI_RECSZ
    inc si
    cmp si, INST_MAX
    jb .claim

    mov bx, INST_MAX
    pop di
    pop si
    pop cx
    retf                        ; FAR: the `.text` thunk is the only entry and
                                ; far-calls (SPEC.md 2.6.1 - the body owns the
                                ; return and there is no thunk in between)
section .text

; -----------------------------------------------------------------------------
section .bss

inst_tab:    resb INST_MAX * I_RECSZ ; both are defined above, so no
                                ; forward reference (12 x 32 on kern_big, 6 x
                                ; 32 on kern_small). It STAYS in
                                ; the kernel's own segment: I_NAME is handed
                                ; out as an ordinary near string pointer - a
                                ; Disk window's W_TITLE aims INTO it
                                ; (files.inc), and the dock, the menu bar and
                                ; the Task Manager all letter it through DS -
                                ; so moving the table to LOW_SEG would need a
                                ; segment beside every one of those pointers,
                                ; which is the MB_SEG trap of SPEC.md 12.2 for
                                ; 384 bytes
inst_icobuf: resb DSK_ICO_SIZE  ; inst_icon_ptr's staging slot: its own, and
                                ; not dsk_ico's, because dock_draw_tile ran
                                ; on a dying package's WORKER (inst_task_die ->
                                ; wm_destroy, until BR-4) while task 0 may be staging into
                                ; dsk_ico inside a mount (assoc_docicon_x's
                                ; tenancy rule) - 64 bytes against a tile
                                ; drawn with another file's icon

; THE INSTANCE'S OWN CURRENT DIRECTORY (SPEC.md 19.2.1), and the name it last
; picked in the Standard File dialog (SPEC.md 38.10).
;
; A side table rather than four more record fields: I_RECSZ is 32, it is
; full (I_CYC's dword ends it), and index<<5 is what makes a record cheap to
; reach - so widening the record to hold 17 bytes would cost every walk in
; the kernel a multiply. These are ordinary DS-relative data, so fdlg.inc
; reaches them from COLD code with no thunk involved.
;
; [disk_drive]/[dsk_cwd] remain the ONE position the hardware is actually at -
; there is one floppy in one drive and one mount snapshot describing it. What
; these words hold is where each instance BELIEVES it is standing, and
; inst_vol_enter is what makes the hardware agree, lazily, at the moment that
; instance does a file operation. So a Disk window taking the volume to C:
; moves the machine and moves nobody's idea of where their documents are.
inst_fdrv:   resb INST_MAX      ; the volume this instance is standing in...
%ifdef OS88_FAT32
inst_fcwh:   resw INST_MAX      ; ...its HIGH word, a FAT32 folder (19.12.3)
%endif
inst_fcwd:   resw INST_MAX      ; ...and the directory inside it. Seeded at
                                ; inst_alloc from wherever the app was
                                ; LAUNCHED from, so an instance has a folder
                                ; from its first breath and there is no "not
                                ; set yet" case for a file operation to meet
inst_fpick:  resb INST_MAX      ; 0 = the user has never chosen a folder for
                                ; this app in a dialog, so the dialog opens on
                                ; the default (MEDIA, SPEC.md 38.10) rather
                                ; than on the launch folder above. A separate
                                ; byte and not a sentinel inside inst_fdrv,
                                ; because that word now always holds a real
                                ; volume - it is the answer a file operation
                                ; resolves against
inst_fname:  resb INST_MAX * INST_FNSZ  ; ...and the name it picked there,
                                ; NUL-terminated; an empty string = none

%ifdef OS88_COMPACT             ; (kern_small has no compactor to ask)
                                ; ([inst_parkreq], the compactor's request,
                                ; is memory.inc's .bss, beside [mem_parked]:
                                ; kernel size pass 21)
inst_parksafe: resb INST_MAX    ; ...and which instances said the kernel may
                                ; park them while they are BLOCKED IN IT, not
                                ; only at OSAPI_TASK_ALIVE (SPEC.md 66.5.4).
                                ; Declared, never assumed: what a task's stack
                                ; holds while it spins in gfx_lock is the
                                ; package's business
inst_restart: resw INST_MAX     ; ...and where to RE-ENTER an instance's worker
                                ; if its region has to move under it (SPEC.md
                                ; 66.6.2): a near offset in the package's own
                                ; image, 0 = never declared and the region
                                ; stays pinned. A side table for
                                ; inst_parksafe's reason - I_RECSZ is full -
                                ; and a WORD because it is an offset and not a
                                ; flag
sch_parked:   resb MAX_TASKS    ; ...and which TASKS have. PER TASK and not per
                                ; instance (SPEC.md 66.5.5): a driver's worker
                                ; has T_INST = 0xFF and no record to be parked
                                ; in, and an instance can have a package worker
                                ; and a driver's stream task at once
%endif                          ; OS88_COMPACT - all three are the park's, and
                                ; sch_parked is here rather than in sched.inc
                                ; because the park is what writes it

inst_launch: resb 1             ; deferred launch: 0 = none, else kind + 1
                                ; (inst_knd, app_launch's banked kind, went
                                ; in kernel size pass 21: AL holds it)
                                ; (the state-pool slot was a word here, and is
                                ; DX across the pick since size pass 9)
                                ; (inst_tplbuf, the cascaded template copy,
                                ; was 16 bytes here until kernel size pass 17:
                                ; app_launch cascades the template in place.
                                ; inst_icon_ptr's staging slot was 64 bytes
                                ; HERE before that, then dsk_ico itself, and
                                ; is inst_icobuf above since the worker-
                                ; teardown race - its declaration says why)


section .text
