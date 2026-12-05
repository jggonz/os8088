; =============================================================================
; kerndos/kdshim.inc - what the kernel's disk layer NAMES and this root answers
;
; docs/plans/KERN-DOS-PLAN.md 5 is the question this file is the answer to, and
; its size is wave 3's headline: a shim near the size of a purpose-written FAT
; reader means the reuse is not paying.
;
; FOUR KINDS OF ENTRY, and they are kept apart on purpose because only the
; third is real work:
;
;   1 CONSTANTS the kernel's other files define and these three read.
;   2 MACROS whose bodies are about a machine kern_dos does not have - the
;     pointer, the progress widget, the busy bar.
;   3 STUBS: a `ret` where the behaviour belongs to a layer that is not here.
;     Each one is a DECISION and carries the § that made it.
;   4 STATE: the .bss bytes those files read and write.
; =============================================================================

; --- 2: the macros ----------------------------------------------------------
; There is no ARROW here - nothing of kern_dos draws on the screen at all, the
; program owns every pixel - so every cursor bracket compiles away exactly as
; `NOCURDISK` makes it in the kernel. **THE POINTER ITSELF IS NOT MISSING and
; this comment used to say it was carried from `mouse.inc`, which was never
; true**: INT 33h is served by `kerndos/kdmouse.inc` off the port os8088
; settled on (SPEC.md 96.45), and `mouse.inc` is not included by this root.
%macro CURXFER_ON 0
%endmacro
%macro CURXFER_OFF 0
%endmacro
%macro CURBAR_ON 0
%endmacro
%macro CURBAR_OFF 0
%endmacro

; kernel.asm's skip bytes and CLC_OR_STC (kernel size pass 15): disk.inc and
; diskw.inc are this root's too, and four of their refusal tails are an opcode
; whose immediate is the next instruction. The same bytes as the kernel's.
%macro CLC_OR_STC 1
    db 0xA8                     ; test al, imm8 - the imm8 is the stc below
%1: stc
%endmacro
%macro SKIPF1 0
    db 0xA8
%endmacro
%macro SKIPF2 0
    db 0xA9
%endmacro
%macro SKIPAL1 0
    db 0xB0
%endmacro
%macro SKIPDL1 0
    db 0xB2
%endmacro
%macro SKIPCX2 0
    db 0xB9
%endmacro
%macro SKIPBL1 0
    db 0xB3
%endmacro
%macro SKIPAX2 0
    db 0xB8
%endmacro

; The loading screen is stage 2's and there is none here: kern_dos is JUMPED
; INTO by SPEC.md 87.5's stub, not booted (KERN-DOS-PLAN 4.2), so every
; progress call the mount makes compiles away.
%macro SPLCALL 1
%endmacro
; (There was an empty OVLCALL here too, for the blob entry's second name. That
; name is the WINDOW half's entry since SPEC.md 2.9.14 and nothing in the disk
; layer uses it, so a stub would only turn a future window call into nothing.)

; --- 1: the constants -------------------------------------------------------
; Each is a number kernel/memory.inc, mod.inc or files.inc defines and the
; disk layer reads. They cost nothing and are here rather than %included
; because pulling those three files in is exactly what this root is avoiding.
MEM_P_FATW_N equ 8              ; one FAT window per volume (SPEC.md 18.8.4)
FM_NENT      equ 3              ; diskw.inc's format module's entry count

; ...and the rest, LIFTED VERBATIM from the files that own them rather than
; re-derived, because a constant re-typed is a constant that drifts - which is
; tests/unit/t_mirror.py's whole subject one layer along. Every one is a
; number the disk layer reads and no other file here defines.
; --- from kernel/driver.inc ---
DRVC_DISK   equ 2
DRVC_FILE   equ 5
DRVC_MAX    equ 5
DSV_BLK     equ 16
FSV_APPEND  equ 10
FSV_CHDIR   equ 2
FSV_DELETE  equ 14
FSV_DFREE   equ 22
FSV_ENUM    equ 24
FSV_LIST    equ 0
FSV_MKDIR   equ 18
FSV_READ    equ 6
FSV_READAT  equ 12
FSV_RENAME  equ 16
FSV_RMDIR   equ 20
FSV_RMTREE  equ 28
FSV_STAT    equ 4
FSV_WRITE   equ 8
; --- from kernel/kernel.asm ---
DBG_TAG_FDD   equ 0x4446
; **NINE, AND IT IS kern_big's FIGURE ON PURPOSE** (SPEC.md 96.40.5).
; `dsk_bpb_check` rule 10 refuses a FLOPPY whose FATSz16 is over this, and a
; FAT12 floppy's FAT is 2 sectors at 360KB, 3 at 720KB, 7 at 1.2MB and NINE at
; 1.44MB - so kern_small's 2 let kern_dos mount 360KB disks and nothing else.
; It shipped that way and the field found it in a day: a 286 with a 5.25" A:
; and a 3.5" B: could not run a program off B: whatever disk was in it, and
; the refusal said only "the disk could not be mounted".
;
; IT COSTS THE DOS PROGRAM 3 KB, which is the honest price of reading the
; media people have: FAT_SEG is DSK_FAT_SECS * 512 and LOW_SEG sits on it, so
; 2 -> 9 moves the arena's floor 1,024 -> 4,608 bytes and the handed figure
; 589 -> 586 KB, MEASURED (tests/kdhand.py). A DOS that cannot read a 1.44MB
; floppy is not a DOS.
DSK_FAT_SECS equ 9
PKG_FILE_HI  equ 512
; --- from kernel/lz.inc ---
LZ_LZB      equ 1
; --- from kernel/memory.inc ---
MEM_PG_HIGH equ 0xFE
MEM_PG_MED  equ 0xFD
MEM_P_DIRW  equ MEM_PG_HIGH<<8 | 0x02
MEM_P_FATW  equ MEM_PG_MED<<8 | 0x20
; --- from kernel/mod.inc ---
MOD_FMT     equ 1
MOD_STAMP   equ 0               ; SPEC.md 2.8's build stamp: kern_dos builds
                                ; no module, so there is nothing to stamp
MOD_VER     equ 5

BUILD_NUM    equ 0              ; the About box's, which there is no About box
                                ; for; SPEC.md 14.2 makes it the commit count

; --- 3: the stubs -----------------------------------------------------------
; A `ret` here is a DECISION and each carries the § that made it.  None of
; them is a shortcut: every one is a layer kern_dos does not have, and the
; disk layer calls into it from paths that are about the DESKTOP rather than
; about the file.
section .text

; **A STUB'S RETURN KIND IS PART OF ITS CONTRACT, and getting it wrong
; assembles perfectly.** The kernel's disk layer reaches these across a
; SEGMENT - `call KERNEL_SEG:fpg_busy`, `call COLD_SEG:desk_zones_paint_x` -
; because in the kernel they live in another one; here they are all in the
; one image and the call is still FAR, so the stub owes a `retf`. A near
; `ret` leaves the pushed CS on the stack, and what that looks like from
; outside is a mount that prints its first message, runs, and lands back at
; the image's own offset 0 some dozens of instructions later. It cost a
; morning; SPEC.md 20's "a package author never writes retf" is the same
; hazard one layer along.
;
; The FAR group - the nine the disk layer reaches through a segment.
; The progress widget (SPEC.md 12.8) draws, and there is nothing to draw on:
; the DOS program owns the screen, which is what the whole feature is for.
fpg_begin:
fpg_busy:
fpg_end:
; The gfx lock guards a framebuffer nothing here touches (KERN-DOS-PLAN 4.2:
; no drawing layer), and the display shim answers which screen a rect is on.
cw_gfx_lock:
cw_gfx_unlock:
cw_mem_disp:
; ...and the desktop's volume zones (SPEC.md 26.1) and the Disk window's
; number formatter, both reached from `.cold` through COLD_SEG.
desk_zones_paint_x:
fmf_fm_utoa:
kd_nothing_far:
    retf

; The NEAR group.
fpg_step:
; ...and SPEC.md 2.6.2's cold-side trampolines, which the disk layer's `.cold`
; sites NEAR-call in front of three of the far stubs above. In the kernel each
; is `call KERNEL_SEG:<target> / ret`; here the target does nothing, so the
; trampoline does nothing either and owes the near `ret` its callers push.
ct_fpg_begin:
ct_fpg_end:
ct_cw_mem_disp:
fmv_gneed:
fmv_mark:
kd_nothing:
    ret

; --- the refusals, which are not the same thing as the stubs above ----------
; A stub returns having done nothing because there was nothing to do.  These
; RETURN A REFUSAL, because the caller asked a question this machine cannot
; answer and a silent success would be a wrong answer.
;
; The driver layer is the big one and it is KERN-DOS-PLAN 6.1 lever 4 in code:
; ONE VOLUME CLASS, BIOS floppies and the boot partition, so DVK_DRV volumes
; and the whole DSV_FS file-system-in-a-driver path (SPEC.md 51.8) refuse at
; the fence rather than being carried.
drv_blk_call_x:
drv_cls_fp_x:
drv_cls_svc_x:
drv_fs_call:
; On-demand kernel modules (SPEC.md 2.8) need a boot volume to read from and a
; heap to put them in, and are how the kernel gets FORMAT and CLONE off its
; own footprint.  kern_dos has no feature that wants one.
mod_need:
mod_drop:
; Decompression (SPEC.md 20.13) is for packages, drivers and the kernel's own
; modules.  A DOS program's file is bytes on a disk.
lz_decomp_x:
lz_decomp_big:
kd_refuse:
    stc
    ret

; --- the clock, WHICH WAS A STUB UNDER A COMMENT SAYING IT WAS NOT ----------
; It read *"the one stub that is NOT a stub ... the ROM has the answer and
; kern_dos asks it directly"*, and the body under it was a bare `retf`
; (SPEC.md 96.49.5).  Two readers believed it: SPEC.md 18.6's FAT timestamp,
; so every file this machine created carried 1980-01-01, and - far worse -
; `kd_resume`, which staged these six fields over the kernel's own clock and
; brought a whole session home at 00:00:00 on 00/00/0000.
;
; **THE ROM IS NOT THE ANSWER AND THAT IS WHY IT WAS NEVER WRITTEN.**  A 5150
; has no RTC at all - the MC146818 arrived with the AT - so `int 1Ah AH=02h`
; answers nothing on the machine this project is calibrated against, and
; there is no clock ladder here (SPEC.md 37) to fall back down.
;
; The launch block has the answer instead: `KDL_CLK` is the kernel's own ten
; bytes as of the handover, carried because two of them are `clk_rtc` and
; `clk_dirty`.  A file created here is then stamped with the moment the
; program was LAUNCHED - late by its own runtime, and a real date.  The
; RESUMED clock is not fixed here and must not be: that one needs the elapsed
; time as well, which `kd_resume` stages as a tick and `hbm_wake` applies.
cw_clk_snapshot:
    push ax
    push si
%ifndef KD_GATE                 ; **AND W3's GATE HAS NO BLOCK EITHER, WHICH
                                ; IS A BUILD FACT AND NOT A RUNTIME ONE.**
                                ; `kd_lbp` is defined by `kerndos/kdos.asm` and
                                ; `KDL_CLK` by `kerndos/kdlaunch.inc`, and
                                ; `kerndos/kerndos.asm` - the KD_GATE root -
                                ; includes neither: it is ENTERED at
                                ; `kd_gate_entry` with no stub in front of it,
                                ; so there is no launch block to point at and
                                ; no list to index. Assembling the read there
                                ; asked for two symbols that do not exist in
                                ; that build, which is what `tests/kerndos.py`
                                ; reported. The answer is the one the `jz`
                                ; below already gives: 1980. Pulling
                                ; `kdlaunch.inc` in instead does NOT work -
                                ; its `KDL_VMAX equ DVOL_CAP` needs
                                ; `apps/dos/doscall.inc`, which is not even on
                                ; the gate's include path
    mov si, [kd_lbp]
    or si, si
    jz .out                     ; no block: the W4 gate's case, and 1980 is
    add si, KDL_CLK             ; then still the honest answer
    mov al, [si+0]
    mov [clk_sn_sec], al
    mov al, [si+1]
    mov [clk_sn_min], al
    mov al, [si+2]
    mov [clk_sn_hour], al
    mov al, [si+3]
    mov [clk_sn_day], al
    mov al, [si+4]
    mov [clk_sn_mon], al
    mov ax, [si+7]              ; ...and the YEAR at 7, because 5 and 6 are
    mov [clk_sn_year], ax       ; clk_rtc/clk_dirty (kernel/clock.inc)
.out:
%endif                          ; KD_GATE
    pop si
    pop ax
    retf                        ; FAR, like the rest of the cw_ shims

; --- 4: the state ------------------------------------------------------------
section .bss
; sched.inc's, and the two the disk layer really uses: [sch_lock] is inc/dec'd
; around every int 13h and nothing reads it here (one task), and [ticks] is
; a word the disk layer names and nothing here advances: fdd_wait, which
; times out against it, is outside KD_BUILD, and DSK_VOLID only mixes it
; into a volume serial.
sch_lock:     resb 1
ticks:        resw 1
; clock.inc's snapshot, which cw_clk_snapshot above fills and diskw.inc reads
; into a directory entry (SPEC.md 18.6).
clk_sn_sec:   resb 1
clk_sn_min:   resb 1
clk_sn_hour:  resb 1
clk_sn_day:   resb 1
clk_sn_mon:   resb 1
clk_sn_year:  resw 1
; ...and one word each for the layers above: the driver class the block calls
; would go to, the Disk window's three, the loader's in-flight flag and the
; module table's file pointer.  Every one is READ by the disk layer on a path
; that is about telling somebody else what happened.
drv_blkcls:   resw 1
fm_fmtrow:    resw 1
fm_ldrv:      resw 1
fm_lmok:      resb 1
ld_pending:   resb 1
mod_fp:       resw 1
FMFP          equ mod_fp        ; diskw.inc's format stubs name their slot block
; **A WORD, BECAUSE THE READER READS A WORD** (SPEC.md 96.44.14). In the
; kernel this name is `dw 0` at 0060:0004, a word the LOADER writes after its
; canary has proved the FDC crossed a head and came back right; here nothing
; writes it at all, and 0 - track-bounded - is the only honest answer kern_dos
; can give, having neither a loader nor a canary. `dsk_geom_check` asks
; `cmp word [boot_cylrun], 0`, so a `resb 1` handed it this byte AND THE ONE
; AFTER IT, which is `kd_top` - the bump allocator's ceiling, 0x9DC0 once the
; read-ahead has been claimed. The word read 0xC000, the compare failed, and
; kern_dos turned head crossing ON on every machine, uncanaried.
boot_cylrun:  resw 1

; --- the strings nothing here shows -----------------------------------------
; Five messages the kernel's own UI puts on the glass when a mount goes wrong.
; kern_dos has no glass; the DOS program gets a DOS error code.
section .text
cp_s_dsdrv:
cp_s_nodrv:
drv_e1_l:
fm_s_swapnd:
ui_s_nodisk_l:
    db 0

; --- 3b: the two pieces of REAL WORK ----------------------------------------
section .cold
; kernel.asm's shared epilogue ladder:
; a proc jumps into it at the rung matching how much it pushed. It is entered
; by a near JUMP and not a call, so it costs no stack - which is why the size
; pass could factor it at all.
kentc_di:
    ; STKBALANCE-NET: +6 - banks AX..DI on the CALLER's stack; its epilogue pops them
    push bx
    push cx
    push dx
    push si
    push di
    mov di, sp
    push word [ss:di+10]
    mov [ss:di+10], ax
    mov di, [ss:di]
    ret
kentc_bp:
    ; STKBALANCE-NET: +7 - banks AX..BP on the CALLER's stack; its epilogue pops them
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov bp, sp
    push word [bp+12]
    mov [bp+12], ax
    mov bp, [bp]
    ret
kretc_es:         pop es
kretc_bp:         pop bp
kretc_di:         pop di
kretc_si:         pop si
kretc_dx:         pop dx
kretc_cx:         pop cx
                  pop bx
                  pop ax
                  ret

; --- the allocator ----------------------------------------------------------
; **A BUMP ALLOCATOR, DOWNWARD FROM THE TOP OF THE MACHINE**, and that shape
; is KERN-DOS-PLAN 6.2 rather than laziness: the only claims the disk layer
; makes here are the FAT window and the directory read-ahead, both caches, and
; the design has them GIVEN BACK the moment the DOS program's own AH=48h wants
; the memory. Claiming downward from the ceiling is what makes that a decrement
; of one word instead of a compaction.
;
; It is NOT kernel/memory.inc: no records, no owners, no purge ranks, no
; compaction, no two ends. mem_free_x accepts any segment and returns no room
; at all: room comes back only through kd_shed, which is all a stack of two
; caches needs.
section .bss
kd_top:           resw 1        ; the ceiling, in paragraphs: the first
                                ; paragraph NOT ours
kd_floor:         resw 1        ; ...and where the DOS program's memory starts
; ...UNDER THE NAMES `disk.inc` KNOWS THEM BY (SPEC.md 18.95.5.2): the
; read-ahead's solve bounds its width by the WHOLE ARENA and not only by what
; is free, and it names the kernel's two words for that. They are the same two
; quantities here, so this is an alias rather than a shim - and it keeps
; `disk.inc` ONE FILE across both hosts, which is 96.37's whole point.
;
; It changes nothing over here: `mem_avail_lvl_x` already answers the whole
; arena, so the share term is `arena / 18` against a free-run term of
; `arena / 9`, and both are past `DSK_RAH_RUNS` for any arena a DOS program
; would run in. `kd_giveback` then sheds to the width the launch block asked
; for, exactly as before.
mem_top           equ kd_top
mem_base          equ kd_floor
kd_spent:         resb 1        ; **AND WHETHER THE ARENA IS STILL OURS TO
                                ; SPEND** (SPEC.md 96.44.11.3). `kd_giveback`
                                ; sheds the last rung, `kd_arena` publishes
                                ; `[dos_apara]` and `[dos_wseg]` off the raised
                                ; `[kd_top]`, and from that instant every
                                ; paragraph below the ceiling belongs to the
                                ; PROGRAM or to its file window - so a later
                                ; claim does not take free memory, it takes
                                ; theirs

section .text
; in: AX = PARAGRAPHS, BX = owner (ignored); out CF=0 and DX = the segment
; (disk.inc's caches and kdgate's buffer - SPEC.md 50.2.1). There is no KB
; entry: its shift trusted CF, which holds only the last bit out, so 1025KB
; claimed 1KB (BR-105's kern_dos twin) - kernel size pass 19 moved its one
; caller to paragraphs and deleted it.
;
; **A CLAIM AFTER THE HANDOVER IS A CLAIM ON THE PROGRAM** (SPEC.md
; 96.44.11.3). This allocator hands out `[kd_top] - size` and lowers the
; ceiling, and `kd_arena` carves the arena and the file window off that same
; ceiling - so the two are the same word and there is nothing left over.
; Before the handover that is the point; after it, `[kd_top]` is the window's
; TOP rather than a frontier, and lowering it again re-sells memory the
; program is already using. mem_claimp_lo_x is the kernel's CONVENTIONAL
; door (SPEC.md 50.6.14), and everything here is conventional
mem_claimp_lo_x:
mem_claimp_x:
    push ax
    add ax, 31                  ; ...a whole number of 512-byte granules, as
    and ax, -32                 ; the kernel's own allocator rounds (SPEC.md
    jz .no                      ; 50.2.1): a base off [kd_top] stays 512-
                                ; aligned, which the read-ahead's int 13h needs
    cmp byte [kd_spent], 0
    jne .no
    mov dx, [kd_top]
    sub dx, ax
    jc .no
    cmp dx, [kd_floor]
    jb .no
    mov [kd_top], dx
    pop ax
    clc
    ret
.no:
    pop ax
    stc
    ret

; in: DX = the segment, BX = the owner; out nothing
mem_free_x:
    cmp dx, [kd_top]
    jne .keep                   ; not the most recent: the room stays spent,
    ret                         ; which for a stack of two caches cannot arise
.keep:
    ret

; out: AX = KB claimable. There is one level here (KERN-DOS-PLAN 6.1 lever 4),
; so AL's level argument is read and discarded.
mem_avail_lvl_x:
    xor ax, ax                  ; NOTHING, once the program owns the arena
    cmp byte [kd_spent], 0      ; (SPEC.md 96.44.11.3): `mem_claim_x` refuses
    jne .out                    ; there too, and this is the same answer given
    mov ax, [kd_top]            ; one question earlier, so `dsk_rah_want` is
    sub ax, [kd_floor]          ; told the arena is spent instead of solving a
    mov cl, 6                   ; width against it and being turned away
    shr ax, cl                  ; holding one.
.out:
    ret                         ; **THIS USED TO CARRY A SECOND REASON AND THE
                                ; SECOND REASON IS GONE** (SPEC.md 18.95.9):
                                ; it said the 0 kept `dsk_rah_want` off its own
                                ; floor test, because that routine stored
                                ; `[dsk_rah_runs]` BEFORE it claimed and a
                                ; refusal below would leave the word describing
                                ; a cache that did not exist. It stores the
                                ; width only once `mem_claim_x` has answered,
                                ; so the window is not avoided here any more -
                                ; it does not exist. What is left is the line
                                ; above, which is about the PROGRAM's memory
                                ; and is this file's own

; SPEC.md 66.2's opt-in. Nothing compacts here, so a claim is as movable as it
; is ever going to be and the declaration is a no-op rather than a refusal.
mem_movable_x:
    ret

; --- THE READ-AHEAD'S LADDER (SPEC.md 96.44.11) ------------------------------
; The one claim this allocator ever holds is `disk.inc`'s directory read-ahead,
; and it takes **31.5 KB** - the `DSK_RAH_RUNS` ceiling, because it solves its
; width from `mem_avail_lvl_x`, which here answers the whole arena. That is
; memory the DOS program is going to want, so it is given back a RUNG AT A
; TIME rather than all at once, and the rungs are widths the cache is still
; useful at.
;
; `runs * 288` is the PARAGRAPHS a width costs - `dsk_rah_want`'s own
; arithmetic (it claims through `mem_claimp_x`), mirrored here because the two
; have to agree to the byte or the base moves somewhere the slots do not
; follow. A KB mirror rounds an odd width up by 512 bytes and did exactly that.
%ifndef KD_RAH_KEEP
KD_RAH_KEEP equ 2               ; **WHAT THE PROGRAM DOES NOT GET** (SPEC.md
%endif                          ; 96.44.11.4): the width `kd_giveback` stops
                                ; at instead of shedding to nothing. 0 is the
                                ; design as written - `dos_build_psp` hands a
                                ; program everything - and it is measured, not
                                ; assumed: see 96.44.11.4 for what each rung
                                ; costs the program and buys the drive
KD_RAH_L1   equ 4               ; 7 runs = 31.5 KB, and the rungs below it:
KD_RAH_L2   equ 2               ; 4 = 18 KB, 2 = 9 KB, 0 = gone. Two is under
                                ; `DSK_RAH_MIN`'s "worth having" floor on
                                ; purpose: by the time this rung is reached the
                                ; program has asked for the memory, and a cache
                                ; that is not worth having beats one that is
                                ; not there
%if KD_RAH_L2 < 2 || KD_RAH_L1 < 2
  %error "kd_shed may narrow the read-ahead to 0 or to a width of at least two, never one: dsk_rah_fill's page-straddle skip (SPEC.md 18.95.7.1) takes the NEXT slot, and at width one there is none"
%endif

; kd_rahpara - what a width costs, in paragraphs
; in:  AX = runs; out: AX = paragraphs; clobbers AX (the output)
kd_rahpara:
    push bx
    mov bx, ax
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, bx                  ; n*9 (a chunk is DSK_RAH_SECS = 9 sectors)
    shl ax, 1
    shl ax, 1
    shl ax, 1
    shl ax, 1
    shl ax, 1                   ; ...and n * 288 paragraphs, no CL so CX lives
    pop bx
    ret

; kd_shed - give the program ONE rung of the cache back
; in:  nothing
; out: CF=0 with AX = the paragraphs released; CF=1 = there was nothing left
; clobbers: AX (the output), flags
;
; **THE BASE MOVES UP, NOT DOWN.** A claim here is `[kd_top] -= size`, so the
; cache occupies `[kd_top, kd_top + size)` and the rung nearest the program is
; the BOTTOM one. Releasing it raises both `[kd_top]` and `[dsk_rah_seg]` by
; the same amount, and what is left is the TOP of the old claim - which is
; where the surviving slots already are, slot i living at `i * 4,608` bytes
; from the base (18.95.5).
;
; THREE STORES MAKE IT SAFE and `dsk_rah_want` does the same three for the same
; reasons: `dsk_rah_flush` clears ALL `DSK_RAH_RUNS` records, so none names a
; chunk at an offset the shrunk claim no longer covers; `[dsk_rah_next]` goes
; back to 0, **which is the one that would be silent** - it is the round-robin
; cursor and `dsk_rah_fill` spends its CURRENT value before bounding the next,
; so a cursor left past the new width fills a slot no memory backs; and
; `[dsk_rah_runs]` is the bound every other loop reads.
kd_shed:
    push bx
    push cx
    push dx
    mov ax, [dsk_rah_seg]       ; **AND ONLY IF THE CACHE IS THE LOWEST CLAIM.**
    or ax, ax                   ; All this routine does is RAISE `[kd_top]`, so
    jz .none                    ; the span it hands over is whatever sits at the
    cmp ax, [kd_top]            ; bottom - which is the cache only while nothing
    jne .none                   ; was claimed after it. On the launch mount
                                ; nothing is: `dsk_rah_want` runs first and
                                ; `dsk_fatw_want` then takes the PINNED
                                ; `FAT_SEG` rather than the heap (18.8.3), so
                                ; the two agree to the paragraph. That is an
                                ; ordering in someone else's file, though, and
                                ; the failure if it ever changes is a program
                                ; handed a live FAT window as free memory - so
                                ; it is CHECKED, and a shed that cannot prove
                                ; it simply keeps the cache
    mov ax, [dsk_rah_runs]
    call kd_rahpara
    mov cx, ax                  ; CX = the paragraphs we hold
    mov ax, [dsk_rah_runs]
    xor dx, dx                  ; DX = the width we are going to
    cmp ax, KD_RAH_L1
    jbe .under1
    mov dx, KD_RAH_L1
    jmp short .have
.under1:
    cmp ax, KD_RAH_L2
    jbe .have                   ; at or below the last rung: the step is to 0
    mov dx, KD_RAH_L2
.have:
    mov ax, dx
    call kd_rahpara
    sub cx, ax                  ; CX = the paragraphs this rung releases
    jbe .none                   ; a ladder whose rungs cost the same would spin
    push cx                     ; **dsk_rah_flush CLOBBERS CX** since kernel
    call dsk_rah_flush          ; size pass 21 (its `loop` leaves 0), and CX
    pop cx                      ; is what this rung gives back: a ladder that
                                ; released nothing loaded no BIG.EXE (kdbigexe)
                                ; no record may name a chunk we are giving away
    mov word [dsk_rah_next], 0  ; ...and no cursor may point past the new width
    mov [dsk_rah_runs], dx
    mov ax, cx                  ; at most 7 * 288 = 2,016, a word
    add [kd_top], ax
    or dx, dx
    jz .gone
    mov bx, [kd_top]
    mov [dsk_rah_seg], bx       ; what survives is the TOP of the old claim
    jmp short .out
.gone:
    mov word [dsk_rah_seg], 0   ; and 0 is how every reader spells "no cache"
.out:
    pop dx
    pop cx
    pop bx
    clc
    ret
.none:
    pop dx
    pop cx
    pop bx
    xor ax, ax
    stc
    ret
