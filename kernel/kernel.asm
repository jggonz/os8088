; =============================================================================
; os8088 1.0 - kernel
;
; A Macintosh-style GUI for the 8086: VGA or EGA (modes 12h and 10h, not on
; kern_small), Hercules or CGA, picked at boot (SPEC.md 39); pre-emptive round-robin multitasking
; off the PIT; a serial mouse on COM1 or COM2, a PS/2 mouse or a pointing
; driver (SPEC.md 9). Four kernels build from this file - the split below.
;
; Runs in real mode, near model: CS = DS = KERNEL_SEG for all kernel code and
; every task, SS = LOW_SEG, ES scratch. Calls inside `.text` are near; `.cold`
; (COLD_SEG), the boot blob ([spl_fseg]) and the boot overlay's window half
; (`.ovl`, FAT_SEG) are segments of their own, reached by far calls through
; fixed shims (SPEC.md 2.5, 2.6, 33). The module contracts (register use,
; data layouts, concurrency rules) live in SPEC.md; that document is binding.
;
; Two fixed entry points and three fixed words, at KERNEL_SEG (0x0060 - see
; the ladder below):
;   0060:0000  cold entry (the boot sector jumps here)
;   0060:0004  boot_cylrun - the loader's head-crossing finding (18.93.1);
;              0060:0008..000B are free (stage 2 calls the splash NEAR,
;              SPEC.md 2.9.4); 0060:000C boot_ticks (15.4) and 0060:000E the
;              debug registry (57) are fixed words, not entry points
;   0060:0010  os8088 API jump table (SPEC.md 20.3): 8-byte SLOTs, 6-byte
;              rare cells and inline cells at pinned offsets, far-called by
;              loaded packages
; =============================================================================

cpu 8086
bits 16
org 0x0000

; --- global constants (SPEC.md 3) -------------------------------------------
KERNEL_SEG  equ 0x0060          ; linear 0x00600 - the first paragraph above
                                ; the BIOS data area, and the base of the ONE
                                ; 64KB region the whole kernel lives in
                                ; (docs/KERNEL-MEMORY.md). The boot sector no
                                ; longer floors it: boot/boot.asm relocates
                                ; itself out of the landing zone before it
                                ; reads a single sector
VGA_SEG     equ 0xA000          ; mode 12h planar framebuffer
SCREEN_W    equ 640
SCREEN_H    equ 480
ROW_BYTES   equ 80
MBAR_H      equ 20              ; menu bar height, px
TITLE_H     equ 18              ; window title bar height, px

CBLACK      equ 0
CWHITE      equ 15
CLGRAY      equ 7
CDGRAY      equ 8
CBLUE       equ 1               ; 0,0,170 - the Color theme's ACTIVE title bar
CTEAL       equ 3               ; 0,170,170 - ...and its desktop (SPEC.md
                                ; 76.12). Both are VGA-only by construction:
                                ; SPEC.md 39.4 reduces every index outside
                                ; {0, 15} to black, white or the 50% dither,
                                ; so a Color theme on a 1bpp adapter would be
                                ; Bright with extra steps - which is why the
                                ; theme is refused there rather than reduced

; --- the clip region (SPEC.md 11.3) ------------------------------------------
; wm.inc builds it; vga12.inc, font.inc and icons.inc consume it. The layout
; is therefore a cross-module contract and lives here rather than in wm.inc,
; which NASM only reaches five includes later.
WM_CLIP_MAX equ 16              ; rects; more than this and the frame is
                                ; skipped instead, which is exactly what the
                                ; wm_obscured veto used to do
WCR_X1  equ 0                   ; one clip rect, 8 bytes, inclusive corners
WCR_Y1  equ 2
WCR_X2  equ 4
WCR_Y2  equ 6
WCR_SZ  equ 8

GLS_X   equ 0                   ; SPEC.md 5.6.7's resumable walk state, owned
GLS_Y   equ 2                   ; by the CALLER: current point, the Bresenham
GLS_ERR equ 4                   ; error, and the four constants of the line
GLS_DX  equ 6
GLS_DY  equ 8
GLS_SX  equ 10                  ; +1 / -1
GLS_SY  equ 12
GLS_SZ  equ 14

; loadable programs (SPEC.md 20) - a package's region is a HEAP CLAIM
APP_MAX_SIZE equ 0xFE00         ; the biggest single package: 63.5KB, and
                                ; the ceiling is the SEGMENT rather than a
                                ; pool - a package links at org 0 and
                                ; addresses itself with 16-bit offsets, so
                                ; image + bss cannot reach 64KB whatever the
                                ; heap has free. 0xFE00 and not 0xFFFF
                                ; because the region is roundup512(image +
                                ; bss) in a word (SPEC.md 20.1.1); it was
                                ; 0xF000, the retired pool's size. Mirrored
                                ; in apps/os88api.inc and tools/os88pkg.py
PKG_FILE_HI  equ 512            ; the HIGH word of the biggest FILE the mount
                                ; will type as a package (SPEC.md 19.1): the
                                ; file must be under 32MB. It is deliberately
                                ; NOT APP_MAX_SIZE - that bounds the primary
                                ; segment's image+bss, which is all it ever
                                ; meant, and it stopped bounding the FILE the
                                ; moment a package could carry parts beyond
                                ; its own segment. 32MB is the DERIVATION:
                                ; READ_AT's div by 512 needs the high word
                                ; under 512 (a part's own `off` is a word of
                                ; PARAGRAPHS, SPEC.md 20.12.2.1, so every part
                                ; starts in the file's first 1MB) -
                                ; 1MB, the decision it was, became the one
                                ; limit left on kern_mega
%if PKG_FILE_HI & 0FFh
%error PKG_FILE_HI is compared as DH (disk.inc, loader.inc): a multiple of 256
%endif
PKG_DISP     equ 12             ; the dispatcher's fixed offset INSIDE the
                                ; .o88 header (SPEC.md 20.2): three bytes,
                                ; `call bp / retf`. Every kernel-to-package
                                ; call lands here with BP = the real target,
                                ; which is what lets every package callback
                                ; stay a near proc with a near `ret`

; =============================================================================
; The memory map (SPEC.md 2). ONE ladder, bottom to top, every rung derived
; from the one below it, and NO growth room anywhere in it: each rung is the
; measured size of what it holds, so the heap starts wherever this build's
; kernel happens to end and moves when the kernel does.
;
;   0x00000  IVT + BIOS data area                    (theirs, 1,536 B)
;   0x00600  KERNEL_SEG  .text + .bss                KIMG_PARA (derived)
;            FAT_SEG     mount-time FAT snapshot     FAT_PARA
;            LOW_SEG     .lowbss + task 0's stack    LOW_PARA
;            (VGA_RAM)   `.vga`, kern_big only       VGA_PARA
;            COLD_RAM    `.cold`                     COLD_PARA
;            (MEGA_RAM)  `.mega`, kern_mega only     MEGA_PARA
;            VGABUF_RAM  `.vgabuf`                   VGABUF_PARA
;            HEAP_SEG    the claim heap              up to int 12h's top
;            (the top)   the boot sector + its stack 2,560 B, until handoff
;
;   (the ROM_COLD order, which every shipped kernel builds; NO_ROM_COLD=1
;   puts `.cold` between KERNEL_SEG and FAT_SEG - the ladder below is exact)
;
; That last rung is not the kernel's and is not reserved: boot/boot.asm
; relocates itself to the last 512 bytes the machine has and runs there while
; the kernel lands (SPEC.md 2.7), so those bytes are live during the boot and
; ordinary heap the instant kmain sets its own stack. The heap hands regions
; out from the top down, so the first package loaded sits exactly where the
; sector was.
;
; **There is no package pool.** It was a fixed 60KB reservation between the
; kernel and the heap - unavailable to anything else whether or not a package
; was loaded - and a package's region is an ordinary heap claim now (SPEC.md
; 20.1/50), taken from the TOP of the heap downward while data claims grow
; up from the bottom. That returned 60KB to every machine: 510KB -> 570KB of
; heap on a 640KB one, and it is the whole reason a 128KB machine can run
; this at all (the pool's own top used to sit above 128KB, so such a machine
; had no heap and could load nothing).
;
; **Everything from KERNEL_SEG to the end of task 0's stack is the kernel**,
; and the KERN_BUDGET guard holds that whole span to a budget just above the
; BIOS data area (100KB of machine on kern_big and kern_emu, 64KB on
; kern_small; on kern_mega 68KB held against MEGA_RESIDENT, the span less the
; rungs that go above 1MB - rule 4 below). Code, data, scratch, the FAT
; snapshot, the disk buffers and every task stack are inside it. The one
; deliberate exception is the menu
; save-under, which is a heap claim (SPEC.md 12.4/50) because it is 20KB that
; only exists while a menu is down.
;
; The two guards are NAMED, not numbered, and the names are the whole point:
; KERN_BUDGET is the FOOTPRINT (this whole span, RAM taken from the machine)
; and KERN_CODE_MAX is the SEGMENT (.text + .bss inside one 64KB window,
; because offsets are 16 bits). They bind different things and are relieved
; by different mechanisms - the boot overlay and the cold segment buy
; KERN_CODE_MAX room and buy KERN_BUDGET nothing at all - and the numbering
; they used to carry said none of that.
;
; The sizes are measured, not guessed. With a 0xCC fill in every byte of the
; stack region and the machine driven hard - Timer, two Bounces, About, the
; Control Panel on both its pages, the Task Manager with a window drag, a Disk
; window, the Fractal with its worker task, and Paint saving a GIF into a
; folder it created from the file dialog - the deepest mark left was 246 bytes
; on task 0's stack and 150 on a background task's.
; =============================================================================
; --- the split (docs/history/KERN-SPLIT-PLAN.md) -------------------------------------
; KERN_BIG and KERN_SMALL are two builds off this one tree, and the knob is
; `make KERN_SMALL=1` (`make small`); with no knob the Makefile sends
; -DKERN_BIG. The reason is written out in docs/KERNEL-MEMORY.md: a
; 128KB machine and a 640KB machine stop wanting the same feature set long
; before they stop fitting the same image, so each build has a budget of its
; own (KERN_BUDGET below).
;
; EXACTLY ONE of KERN_BIG / KERN_SMALL is in force. The Makefile always sends
; one explicitly, the default being KERN_BIG; both are positive so that no site
; has to read `%ifndef` to mean "the other build", which on the one conditional
; whose whole job is "which build is this" is where a reader gets it backwards.
;
; BOTH is an error, because it is genuinely ambiguous. NEITHER is not: it
; defaults to KERN_BIG, the same answer the Makefile gives, and that is a fix
; rather than laxity. It was an error for about an hour, and what that broke
; was tools/os88sym.py - which assembles a TEMPORARY COPY of this file to read
; the symbol map out of it and has no business knowing which product is being
; measured. The failure surfaced in a mouse script, three layers from the
; cause. Anything that assembles this file to look at it gets the shipped
; kernel, which is the only answer it can have wanted.
%ifdef KERN_BIG
 %ifdef KERN_SMALL
%error "KERN_BIG and KERN_SMALL are both defined - pick one"
 %endif
%elifndef KERN_SMALL
%define KERN_BIG
%endif

; --- the THIRD build: kern_emu (SPEC.md 9.11.7) ------------------------------
; KERN_EMU is not a fourth tier beside those two - it is KERN_BIG WITH ONE
; FEATURE ADDED, and it is written as an addition rather than as a tier for a
; reason that is structural rather than stylistic: a third exclusive name would
; fall outside every `%ifdef KERN_BIG` already in this tree, so kern_emu would
; lose the RAM disk, the extended store, the loadable drivers and the whole
; feature set it is meant to be a superset of. It is therefore ADDITIVE, and
; kernel.asm defines KERN_BIG for it here so that no site below has to spell
; `%ifdef KERN_BIG` or `%ifdef KERN_EMU` to mean "the big feature set".
;
; WHAT IT BUYS is SPEC.md 9.11's absolute pointer and nothing else. The
; backdoor protocol is 32-bit and the target machine is an 8088, so the whole
; feature is dead weight on every machine this project is calibrated against -
; which is the same argument SPEC.md 41.12 made for XMEM.DRV, one level up:
; XMEM moved the BODY out and kept a resident sniff because an 8086 can ask
; whether there is memory above 1MB. Here even the PROBE is 386 code, so there
; is nothing an XT can usefully keep, and the honest resident cost on that
; machine is ZERO rather than a small one.
;
; SO kern_big AND kern_small PAY NOTHING - not a byte of image, not a cluster
; of floppy. VMMOUSE.DRV is off their disks too ($(DRIVERS) in the Makefile),
; because a driver no resident code can name is 521 bytes of a 360KB floppy
; that had 17 clusters left.
;
; NEITHER IS AN ERROR: KERN_EMU with KERN_SMALL would be a 128KB machine
; running a 386 protocol, which is not a product, so it is refused here rather
; than left to fail somewhere below as a missing symbol.
%ifdef KERN_EMU
 %ifdef KERN_SMALL
%error "KERN_EMU and KERN_SMALL are both defined - the emulator build is big"
 %endif
 %ifndef KERN_BIG
  %define KERN_BIG
 %endif
%endif

; --- kern_mega (docs/plans/KERN-MEGA-PLAN.md) ----------------------------------
; kern_big, booted in real mode exactly as it is, then switched into 286
; PROTECTED MODE at the end of kmain (KERN-MEGA-PLAN 10, wave M1). ADDITIVE for
; KERN_EMU's reason above: it implies KERN_BIG, so the big feature set is the
; feature set. Refused with KERN_SMALL (a 128KB machine has no extended memory
; to hold the descriptor tables) and with KERN_EMU (two additive builds are a
; product nobody has asked for).
%ifdef KERN_MEGA
 %ifdef KERN_SMALL
%error "KERN_MEGA and KERN_SMALL are both defined - kern_mega is big"
 %endif
 %ifdef KERN_EMU
%error "KERN_MEGA and KERN_EMU are both defined - pick one"
 %endif
 %ifndef KERN_BIG
  %define KERN_BIG
 %endif
%endif
%include "clu.inc"              ; OS88_FAT32 and the CLU_* macros (SPEC.md
                                ; 19.12.3): kern_mega's FAT32, named by
                                ; instance.inc and others before disk.inc
; --- KHP_* - kernel hot-paths pass 1's optimisations, ONE KNOB A GROUP ------
; (docs/plans/khp1/LOG.md section L.2, docs/plans/LAST-DROP-PERF.md section 7.)
; Each knob selects the rewritten body of a hot path; undefined, the source
; assembles to the body it replaced, byte for byte. kern_mega carries the
; first ten: it runs on a 286 or 386, almost always with VGA or EGA, its
; `.cold` lives above 1MB, and its conventional budget had room. kern_big (and
; kern_emu, which is kern_big) carries KHP_LZ and the four VGA knobs, at the
; owner's word: the decoders' saving is CPU, the same on every medium, and on
; a hard disk it is most of a launch; the VGA four are `.vga` bytes, which
; only a VGA or EGA machine keeps. kern_small carries none; it assembles no
; planar body at all.
; Enabling another for kern_big is a %define below and a re-measure.
; tools/os88knob.py is how a rewrite is put behind a knob (and checked);
; docs/plans/khp1/patches/tools/equivalence/ holds each knob's harness.
;
;   KHP_VGASAVE   the planar save/restore by words and the VGA cursor's own
;                 walks (vga-1, pointer-2): ~70% of a VGA raise
;   KHP_VGAFILL   the planar solid and grey fill interiors by words (vga-2)
;   KHP_VGAEDGE   vga_solid_rect's edge columns two rows a pass (vga-3)
;   KHP_VGABLITP  gfx_blitp's wide rows by words (vga-5)
;   KHP_FRAME     gfx_frame's clip questions once a frame (gfxcall-3)
;   KHP_FPG       fpg_finish's unarmed unlock answered first (gfxcall-4)
;   KHP_CAPTION   the title bar's caption: no gap fill on an inactive bar,
;                 one font_run_x when unclipped (wm-2, wm-3)
;   KHP_DMGSTALE  a vacated strip under another window draws nothing (wm-6)
;   KHP_RAISEOL   a partial raise's outline only where covered (wm-7)
;   KHP_LZ        the lz4 and LZB decoders' inline paths (disk-1, disk-2)
;
; ...and seven BUILT AND OFF ON EVERY KERNEL, kept as knobs so they outlive
; the branch they were measured on (kernel-hotpaths). Their gains are the
; 1bpp adapters' (CGA, Hercules), which kern_mega's machines rarely have, or
; they wait on a decision (LOG O4, O5). tests/unit/t_khpknobs.py assembles
; kern_big and kern_small with every knob on, so they cannot rot unseen.
;
;   KHP_MONORECT   the 1bpp rect walked a bank at a time, and its XOR column
;                  kernel two rows a loop (mono-1, mono-5; kern_big only)
;   KHP_MONOSCROLL the 1bpp gfx_scroll walked a bank at a time (mono-3)
;   KHP_MONOPAT    the 1bpp pattern fill's rows inline (mono-4)
;   KHP_ICONWORD   the 1bpp icon pass a word at a time (files-3; turns the
;                  glyphcost row red, LOG O5)
;   KHP_STRRUN     font_str_run, a transparent string in one pass (text-6)
;   KHP_LAZYEND    cur_lazyend's early "not moved" (pointer-6; pays with O4)
;
; ...and one ON IN kern_big, kern_emu and kern_mega, a fix to the scheduler
; rather than a trade (SPEC.md 53.2.4) - and OFF on kern_small, whose heap
; rung is LOCKED (guard 1b) and was met exactly when this landed: its 34
; bytes crossed it. kern_small refuses FSXF_RATE, so its brackets see the
; 18.2 Hz tick alone and the path saves the least there:
;
;   KHP_FSXSOLO    an IRQ0 inside an fsx bracket with one eligible task
;                  resumes it without sch_switch (+40 .text; ~400 cycles
;                  off every IRQ0 of a full-screen game with no kept worker)
%ifndef KERN_SMALL
 %define KHP_FSXSOLO
%endif
%ifdef KERN_MEGA
 %define KHP_FRAME
 %define KHP_FPG
 %define KHP_CAPTION
 %define KHP_DMGSTALE
 %define KHP_RAISEOL
%endif
%ifdef KERN_BIG                 ; kern_big, kern_emu and kern_mega
 %define KHP_LZ                 ; (+190 .cold: LAST-DROP-PERF.md 7.1 row 1)
 %define KHP_VGASAVE            ; the four VGA items, at the owner's word
 %define KHP_VGAFILL            ; (2026-11-10, "size pass it as well"): all
 %define KHP_VGAEDGE            ; in the `.vga` rung, which a CGA, Hercules
 %define KHP_VGABLITP           ; or MDA machine slides `.cold` over (7.1
%endif                          ; rows 3, 6, 8, 9; LOG L.6)
; MEGA_DIAG (MEGADIAG=1) is kern_mega's FIELD READINGS on the menu bar - the
; NMI, the 286 reset's floppy bytes, the 765 resets, the IRQ reflections' rate,
; the PicoMEM's queue, the DOS trip's times, the native floppy's fallbacks and
; the handoff record's hex (KERN-MEGA-PLAN 14.65). A shipped kern_mega shows
; none of them; it names kern_mega's data, so it means nothing without it.
%ifdef MEGA_DIAG
 %ifndef KERN_MEGA
%error "MEGA_DIAG (MEGADIAG=1) is kern_mega's alone - build it with KERN_MEGA=1"
 %endif
%endif
; MEGA_E9 - kern_mega's lines on the DEBUG PORT (E9h: Bochs's port_e9_hack).
; A SHIPPED kern_mega writes nothing there: the switch, a fault's dump, a
; package closed, a park, an image moved above 1MB, the native floppy's
; verdicts are each a developer's reading, and the harness reads the same
; facts out of guest STATE instead (mega_on; mega_infault and mega_fbuf;
; mega_fkn and mega_fkmsg - tools/os88bochs.py). MEGADIAG=1 puts them back,
; and so does MEGATRAP=1, whose census is read in their context.
%ifdef MEGA_DIAG
 %define MEGA_E9
%endif
%ifdef MEGA_TRAPLOG
 %define MEGA_E9
%endif

; TOAST_MAX / TOASTSTR / TOASTRUN..TOASTEND - the toast's cap, and the ONLY
; ways to write a fixed toast message (SPEC.md 59.10). toast_show copies at
; most TOAST_MAX characters and drops the rest SILENTLY, and the cap is
; geometry, not a budget (toast.inc says why it is 24). So:
;
;   TOASTSTR label, 'text'      emits exactly `label: db 'text', 0`
;   TOASTRUN label ... TOASTEND  a RUN of db lines (inner labels for the
;                                fields poked at run time) whose bytes before
;                                the LAST NUL must fit
;
; and an over-length message FAILS TO ASSEMBLE AT THE LINE THAT WROTE IT,
; naming its length. tests/unit/t_toast.py proves every toast argument is one
; of these or a registered run-time buffer. HERE, above every %include,
; because a macro is known only below its definition. apps/os88api.inc holds
; the SDK's copy, which t_toast.py holds identical to this one, and
; t_mirror.py holds the two TOAST_MAX equal.
; ---- BEGIN TOAST MACROS (t_toast.py compares this block with os88api.inc's)
TOAST_MAX   equ 24
%macro TOASTSTR 1-2+
%1:
%if %0 > 1
    db %2
%endif
%%end: db 0
%assign %%n %%end - %1
%assign %%cap TOAST_MAX
%if %%n > TOAST_MAX
  %error TOASTSTR %1 is %[%%n] characters and a toast shows TOAST_MAX = %[%%cap] (SPEC.md 59.10) - shorten it
%endif
%endmacro
%macro TOASTRUN 1
%push toastrun
%define %$at %1
%1:
%endmacro
%macro TOASTEND 0
%ifnctx toastrun
  %error TOASTEND without a TOASTRUN above it
%else
%assign %%n $ - %$at - 1
%assign %%cap TOAST_MAX
%if %%n > TOAST_MAX
  %error TOASTRUN %$at holds %[%%n] characters before its last NUL and a toast shows TOAST_MAX = %[%%cap] (SPEC.md 59.10) - shorten it
%endif
%pop
%endif
%endmacro
; ---- END TOAST MACROS

; KDS / KES - "DS (ES) = the kernel's data", from code running in .text.
; In real mode that is `push cs / pop ds`, and on every build but kern_mega it
; still is, byte for byte. In 286 protected mode CS is 0x0060 as READABLE CODE
; and a store through a register loaded from it faults, so kern_mega reads the
; selector out of [cs:k_dsel] instead - KERNEL_SEG until mega_enter switches,
; the data alias after, so the one spelling is right in both modes
; (docs/plans/KERN-MEGA-PLAN.md 2.4). Neither form touches FLAGS. ONLY from
; .text: in .cold, a module or the blob, CS is something else.
%macro KDS 0
 %ifnidni __?SECT?__, [section .text]
  %ifnidni __?SECT?__, [section .vga] ; (the VGA rung is KERNEL_SEG's too)
   %error "KDS outside .text: CS is not the kernel's there"
  %endif
 %endif
 %ifdef KERN_MEGA
    mov ds, [cs:k_dsel]
 %else
    push cs
    pop ds
 %endif
%endmacro
; KSEGR reg / KDATAR reg - "reg = the kernel's DATA segment", the two other
; spellings KDS/KES replace: `mov reg, cs` from .text and `mov reg, KERNEL_SEG`.
; Byte for byte today's instruction on every build but kern_mega, which reads
; the data selector instead (k_dsel, below the API table). .text only, for
; KDS's reason; .cold has KDATAR_C, which reads a .lowbss flag instead.
%macro KSEGR 1
 %ifnidni __?SECT?__, [section .text]
  %ifnidni __?SECT?__, [section .vga] ; (the VGA rung is KERNEL_SEG's too)
   %error "KSEGR outside .text: CS is not the kernel's there"
  %endif
 %endif
 %ifdef KERN_MEGA
    mov %1, [cs:k_dsel]
 %else
    mov %1, cs
 %endif
%endmacro
%macro KDATAR 1
 %ifnidni __?SECT?__, [section .text]
  %ifnidni __?SECT?__, [section .vga]
   %error "KDATAR outside .text: use KDATAR_C in .cold"
  %endif
 %endif
 %ifdef KERN_MEGA
    mov %1, [cs:k_dsel]
 %else
    mov %1, KERNEL_SEG
 %endif
%endmacro
%macro KDATAR_C 1
 %ifnidni __?SECT?__, [section .cold]
  %error "KDATAR_C outside .cold"
 %endif
    mov %1, KERNEL_SEG
 %ifdef KERN_MEGA               ; .cold may name neither CS nor its own data
    cmp byte [ss:mega_pm], 0    ; (os88ovlchk), so the bimodal fact is a
    je %%rm                     ; .lowbss byte, and a zeroed one is the right
    mov %1, MEGA_SEL_KDATA      ; answer for every moment before mega_enter.
%%rm:                           ; CLOBBERS FLAGS on kern_mega - every caller
 %endif                         ; is checked for that (KERN-MEGA-PLAN 10.1)
%endmacro
; PUSH_KCODE - the KERNEL'S CODE SEGMENT onto the stack, from a module whose
; DS is the kernel's: the far frame the modules' `*_go` trampolines build to
; reach KERNEL_SEG:target (extmod, stikmenu, winmod). `push ds` is that
; segment on every build but kern_mega, where DS is the data alias and the
; frame wants 0x0060's code selector - the constant, read from k_kcode
; through that DS: kern_mega boots on an 8088 too and stays in real mode
; there, where a 286's `push imm` is not an instruction (kern_mega size pass
; 3, fix8088: D2). `.boot3` is real mode only (mem_unblob gives it back
; before mega_enter), so DS there IS KERNEL_SEG and `push ds` stands.
; MEGA_SEG0 ds|es - kern_mega: the segment register for LOW MEMORY (the IVT and
; the BIOS data area, by segment 0 and a linear offset). In protected mode 0 is
; the NULL selector: loading it is legal and the first access through it is
; #GP(0) - which is what the keyboard pointer's shift-state read did on the
; Victory 286, the first machine to run it with no mouse plugged in. So the
; register is loaded from a word mega_enter sets to MEGA_SEL_LOW0 (base 0,
; limit 4FFh) and the boot leaves 0: [cs:k_seg0] in .text, where SS may be
; anything an ISR interrupted, and .lowbss's copy elsewhere. Every site keeps
; the zero it computed for its other uses; only the segment load changes.
%macro MEGA_SEG0 1
 %ifidni __?SECT?__, [section .text]
    mov %1, [cs:k_seg0]
 %else
    mov %1, [ss:mega_seg0]
 %endif
%endmacro
; VSEG reg, seg - a FRAME BUFFER's or a ROM's segment, for a segment register:
; the constant itself on every kernel but kern_mega, which reads it from the
; word mega_vfixall sets at the switch to the selector it made over that
; segment - the GDT stops mapping every segment to itself (KERN-MEGA-MEMORY-
; PLAN MC7.4), and A000h is GDT entry 1400h. THROUGH CS, and the words are the
; image's own: the splash draws from IRQ0 inside the ROM's int 13h, on the
; ROM's stack, so neither SS nor a `.lowbss` word set by kmain can be trusted
; there. `.text` and `.vga` only, which share the kernel's segment. Two bytes
; more a site on kern_mega and none anywhere else. Every register but reg kept
%macro VSEG 2
%ifdef KERN_MEGA
 %ifnidni __?SECT?__, [section .text]
  %ifnidni __?SECT?__, [section .vga]
   %error "VSEG outside .text and .vga"
  %endif
 %endif
 %if (%2) == 0xA000
    mov %1, [cs:k_vsa]
 %elif (%2) == 0xB000
    mov %1, [cs:k_vsb]
 %elif (%2) == 0xB800
    mov %1, [cs:k_vsc]
 %elif (%2) == 0xF000
    mov %1, [cs:k_vsf]
 %else
    mov %1, %2                  ; (a HERCSEG= test build's heap segment)
 %endif
%else
    mov %1, %2
%endif
%endmacro
; KSEG sreg, src, slot - load sreg with the REAL paragraph src (a register
; other than DI, or memory): on kern_mega through the scratch selector slot
; (MEGA_SEL_K0..K5, mega_kaimf) - one slot per stream the code keeps live -
; and a plain `mov` everywhere else. KPARA - AX = the real paragraph of the
; segment in AX (a K scratch's base on kern_mega, AX itself elsewhere), for
; arithmetic on a register KSEG loaded (KERN-MEGA-MEMORY-PLAN MC7.6)
; IN DISKOPS.DRV (`.modl`, fifty of the tree's fifty-four sites) the slot and
; the segment-register load are a NEAR helper's, ksg_<sreg>_<slot> at the
; image's head (compress.inc): the site is `push ax / mov ax, src / call`,
; seven bytes or so against seventeen, and the helper keeps DI and FLAGS as
; the inline form does (kern_mega size pass 1) and gives the site its AX back
; OFF THE STACK - it reloads AX from the word the site pushed and drops it,
; `ret 2`, so no site spends a `pop ax` (kern_mega size pass 3). A
; combination no helper exists for is an undefined label at assembly - add
; its row there
; KSG_ROW sreg, slot - one of those helpers' bodies: DI = the slot, then
; the register's tail (compress.inc emits them, below DISKOPS.DRV's scratch
; tail, each under its own label written out, where tools/stkbalance.py
; reads the `STKBALANCE-NET: -1` its `ret 2` owes)
%macro KSG_ROW 2
    push di
    mov di, %2
    jmp short ksg_%1_MEGA_SEL_K5.go
%endmacro
%macro KSEG 3
%ifdef KERN_MEGA
 %ifidni __?SECT?__, [section .modl]
    push ax
  %ifnidni %2, ax
    mov ax, %2
  %endif
    call ksg_ %+ %1 %+ _ %+ %3   ; (AX back: the helper's `ret 2`)
 %else
    push ax
    push di
    mov ax, %2
    mov di, %3
    KCOLD mega_kaimf
    mov %1, ax
    pop di
    pop ax
 %endif
%else
    mov %1, %2
%endif
%endmacro
%macro KPARA 0
%ifdef KERN_MEGA
    KCOLD mega_s2segc           ; (kern_mega: the far body - kern_mega size
%endif                          ; pass 2)
%endmacro
; KCOLD target - a far call to a `.cold` body from a macro that expands in
; any section: COLDCALL (`push cs` + a near call, a byte under `call
; COLD_SEG:` and no descriptor load on a protected-mode call) where the site
; is itself in `.cold`, the far call everywhere else (kern_mega size pass 3)
%macro KCOLD 1
 %ifidni __?SECT?__, [section .cold]
    COLDCALL %1
 %else
    call COLD_SEG:%1
 %endif
%endmacro

; DSKW_LD sreg, mem - a file door's segment word ([dskw_seg], [dskw_wseg])
; into a segment register: the selector itself on the selector arm, and on
; the segment arm a selector over that paragraph through the doors' own
; scratch, MEGA_SEL_FD (mega_kaimf: the paragraph itself in real mode) -
; never the identity GDT, which step 6 of KERN-MEGA-MEMORY-PLAN MC7 cut. Its
; own scratch and not MEGA_SEL_ODD, which the decoder and the loader re-aim
; inside a transfer. kern_mega only; every register but sreg kept, FLAGS
; included. DSKW_WSEG sreg - DSKW_LD of [dskw_wseg]
%macro DSKW_LD 2
    push ax
    pushf
    mov ax, %2
    cmp byte [dskw_hi], 0
    jne %%sel
    push di
    mov di, MEGA_SEL_FD
    KCOLD mega_kaimf
    pop di
%%sel:
    popf
    mov %1, ax
    pop ax
%endmacro
%macro DSKW_WSEG 1
    DSKW_LD %1, [dskw_wseg]
%endmacro
; MEGA_ISHI reg - CF = 0 when the value in reg (not AX) is a POOL SELECTOR -
; an allocator LDT selector whose descriptor's base is at or above 1MB - and
; CF = 1 for anything else, including every value in real mode. It replaces
; `test xl, 4` as "above 1MB": once every conventional claim is a selector
; too (KERN-MEGA-MEMORY-PLAN MC7.4) the TI bit says nothing about where the
; memory is. DS = the kernel's. Every register kept
%macro MEGA_ISHI 1
    push ax
    mov ax, %1
    cmp byte [mega_on], 0
    stc
    je %%n
    call MEGA_SEL_CODE:mega_ishif
%%n:
    pop ax
%endmacro
; PUSH_CSDATA / CSDO / CSEG - an on-demand MODULE (or the boot overlay) using
; its OWN image as data, which real mode spells through CS: `push cs / pop es`
; for the image's buffer, `mov [cs:var], reg` for its variables. In kern_mega's
; protected mode CS is the image's LDT CODE alias, (S >> 2) | 4, which is
; read-only, so PUSH_CSDATA pushes the DATA segment S = (CS & ~7) << 2 instead,
; and `CSDO <instruction with [CSEG x]>` runs that one instruction with DS = S.
; Both keep the caller's FLAGS (a `dec [CSEG x] / jnz` still works), and both
; are exactly `push cs` and the bare instruction with `cs:` on every other
; build. Before mega_enter (the boot) a module's CS is its segment and nothing
; is converted. NOT for .text or .cold, whose CS is the kernel's own selector.
%ifdef KERN_MEGA
 %define CSEG ds:               ; DS named outright: a [bp+x] must not fall to SS
%else
 %define CSEG cs:
%endif
%macro PUSH_CSDATA 0
 %ifidni __?SECT?__, [section .text]
  %error "PUSH_CSDATA in .text: the kernel's CS is not an image's"
 %endif
 %ifidni __?SECT?__, [section .cold]
  %error "PUSH_CSDATA in .cold: the kernel's CS is not an image's"
 %endif
 %ifidni __?SECT?__, [section .vga]
  %error "PUSH_CSDATA in .vga: the kernel's CS is not an image's"
 %endif
    push cs
 %ifdef KERN_MEGA
    call KERNEL_SEG:mega_csdata ; ...made the image's DATA segment (mega.inc)
 %endif
%endmacro
; CP_ESIMG - ES = the image's data segment, in CTRL.DRV: `PUSH_CSDATA / pop
; es`, the same two bytes, on every build but kern_mega, where it is `call
; cp_esimg` (ctrl.inc, in the settings core so that either load has it) -
; three bytes against seven, every register and FLAGS kept. The settings
; core's sites are what it is for: that core is read PLAIN, a sector at a
; time, on every desktop gesture (SPEC.md 2.8.7)
%macro CP_ESIMG 0
 %ifdef KERN_MEGA
    call cp_esimg
 %else
    PUSH_CSDATA
    pop es
 %endif
%endmacro
%macro CSDO 1+
 %ifdef CSDO_OPEN
  %error "CSDO inside CSDO_ON: DS is the image's already - drop the CSDO"
 %endif
 %ifdef KERN_MEGA
    CSDO_ENTER                  ; DS = the image's data segment (mega.inc)
    %1
    pop ds
 %else
    %1
 %endif
%endmacro
; CSDOF insn - CSDO with the far call INLINE, never the image's door: for a
; site on a per-byte or per-position path, where the door's near call and
; return would be a cycle cost (kern_mega size pass 2)
%macro CSDOF 1+
 %ifdef CSDO_OPEN
  %error "CSDOF inside CSDO_ON: DS is the image's already - drop the CSDOF"
 %endif
 %ifdef KERN_MEGA
    push ds
    call KERNEL_SEG:mega_dsimg
    %1
    pop ds
 %else
    %1
 %endif
%endmacro
; CSDO_ON ... CSDO_OFF - CSDO for a RUN of instructions: DS = the image ONCE
; for all of them, and the caller's DS back at the end - one `push ds`, one
; mega_dsimg and one `pop ds` where a CSDO a line spends them per line, seven
; bytes and a far call each (kern_mega size pass 2). Nothing at all on every
; other build, where `[CSEG x]` is `[cs:x]` and needs no DS. Between the two,
; on kern_mega, DS is the IMAGE: so the run is entered only at its CSDO_ON
; and left only at its CSDO_OFF (a loop inside it is fine; no call, return,
; int, string instruction or unbalanced push/pop) and every memory operand
; must name its segment - [CSEG x], [cs:x], [es:x], [ss:x] or a BP base -
; which tests/unit/t_cswrite.py checks, because a plain `[x]` in the run
; assembles cleanly on every build and is wrong only on kern_mega. FLAGS are
; kept across both ends, CSDO's promise; SP is one word lower inside, so a
; `mov [CSEG x], sp` in a run is CSDO_SP's trap (below). Not nestable
%macro CSDO_ON 0
 %ifdef CSDO_OPEN
  %error "CSDO_ON inside CSDO_ON"
 %endif
 %define CSDO_OPEN
 %ifdef KERN_MEGA
    CSDO_ENTER
 %endif
%endmacro
%macro CSDO_OFF 0
 %ifndef CSDO_OPEN
  %error "CSDO_OFF with no CSDO_ON"
 %endif
 %undef CSDO_OPEN
 %ifdef KERN_MEGA
    pop ds
 %endif
%endmacro
; CSDO_ENTER - `push ds` and DS = the calling image's data segment
; (mega_dsimg): the head of CSDO and CSDO_ON on kern_mega. In CTRL.DRV
; (`.modc`, and `.modu`, which follows it in the one CS) it is `call
; csd_modc`, THREE bytes against six: a SWAP door (CSDO_SDOOR, 22 bytes, in
; the settings core so that either load has it) pushes DS UNDER its own
; return, so the `pop ds` after the instruction finds it, then sets DS through
; mega_dsimg, which reads the CS off the door's far call - the image's own -
; exactly as off a site's. Everywhere else it is `push ds / call
; KERNEL_SEG:mega_dsimg`, as before. Every register and FLAGS kept; the door
; is two bytes deeper on the stack than the inline form.
; WHY ONLY CTRL.DRV (kern_mega size pass 2, measured): CTRL.DRV is the one
; image shipped UNPACKED (the settings core is a partial read). Every other
; module is a packed file, where the six bytes the far call spends are the
; SAME six at every site and cost the packer next to nothing, while a near
; call's displacement differs at every site and does not pack at all - doors
; took DISKOPS.DRV's image 11,323 -> 11,074 and its FILE 9,575 -> 9,771,
; STIKMENU.DRV's 15,308 -> 15,103 and 4,255 -> 4,377. Runs (CSDO_ON) shrink
; both, so they are the lever there
%macro CSDO_ENTER 0
 %ifidni __?SECT?__, [section .modc]
    call csd_modc
 %elifidni __?SECT?__, [section .modu]
    call csd_modc               ; (.modu follows .modc in CTRL.DRV's one CS,
                                ; and the door is in the SETTINGS CORE, which
                                ; is loaded on either load - SPEC.md 2.8.7)
 %else
    push ds
    call KERNEL_SEG:mega_dsimg
 %endif
%endmacro
%macro CSDO_SDOOR 1
 %ifdef KERN_MEGA
%1:                             ; SS:SP -> the site's return
    push ds
    push bp
    mov bp, sp                  ; [bp+2] = DS, [bp+4] = the return...
    push ax
    mov ax, [bp+4]
    xchg ax, [bp+2]
    mov [bp+4], ax              ; ...swapped: the return, then DS under it
    pop ax                      ; (mov and xchg write no flag)
    pop bp
    call KERNEL_SEG:mega_dsimg
    ret
 %endif
%endmacro
; CSDO_SP var - bank SP in the image's variable VAR: `CSDO mov [CSEG var], sp`
; is WRONG on kern_mega, because CSDO's own `push ds` is under SP when the store
; runs, so VAR is two below the frame - and a `mov sp, [cs:var]` unwind then
; `ret`s into the call that was made after the bank, which on a join's refusal
; looped toasting for ever (KERN-MEGA-PLAN 14.84). Flags kept, CSDO's promise.
%macro CSDO_SP 1
    CSDO_ON
    mov [CSEG %1], sp           ; kern_mega: SP - 2, CSDO_ON's push under it...
 %ifdef KERN_MEGA
    pushf
    add word [CSEG %1], 2       ; ...so the frame is two above
    popf
 %endif
    CSDO_OFF
%endmacro
; KDATAR_M reg - KDATAR_C's twin for an on-demand MODULE (.mod*): the kernel's
; DATA segment, KERNEL_SEG in real mode and the data alias once mega_enter has
; run. Clobbers FLAGS on kern_mega.
%macro KDATAR_M 1
    mov %1, KERNEL_SEG
 %ifdef KERN_MEGA
    cmp byte [ss:mega_pm], 0
    je %%rm
    mov %1, MEGA_SEL_KDATA
%%rm:
 %endif
%endmacro
%macro PUSH_KCODE 0
 %ifdef KERN_MEGA
  %ifidni __?SECT?__, [section .boot3]
    push ds
  %else
    push word [k_kcode]
  %endif
 %else
    push ds
 %endif
%endmacro
; MEGA_ICW var, reg - the body of a five-byte INLINE cell that stores one
; register (OSAPI_ICELL). In real mode it is `mov [cs:var], reg`, the store
; through CS the cell was written as; kern_mega cannot store through CS, so
; the cell jumps to a stub that does it through the data alias (MEGA_ICW_STUB
; in kernel/mega.inc) and spends the last byte on a NOP.
%macro MEGA_ICW 2
 %ifdef KERN_MEGA
    jmp strict near mega_icw_%1
    nop
 %else
    mov [cs:%1], %2
 %endif
%endmacro
; MEGA_CSELTOP - kern_mega: the word on top of the stack, an image's DATA
; selector (a pair's data half), becomes its CODE half, the selector 8 below
; it (KERN-MEGA-MEMORY-PLAN MC7.4); a GDT selector, and any segment in real
; mode, is left alone. Every register and FLAGS preserved.
%macro MEGA_CSELTOP 0
    push bp
    mov bp, sp
    pushf
 %ifidni __?SECT?__, [section .text]
    cmp word [cs:k_dsel], KERNEL_SEG    ; REAL MODE - the boot, before
 %elifidni __?SECT?__, [section .cold]
    push ax                     ; (.cold names no CS data, and SS may be a
    db 0x0F, 0x01, 0xE0         ;   program's own stack in an IRQ: `smsw ax`,
    test al, 1                  ;   its PE bit, is the fact - SPEC.md 20.18.2)
    pop ax
 %else
  %error "MEGA_CSELTOP outside .text and .cold"
 %endif
    je %%rm                     ; mega_enter, calls drivers and AUTOSTART
    test byte [bp+2], 4         ; packages too, and a segment is its own
    jz %%rm                     ; code segment there. Every image is a PAIR
    sub word [bp+2], 8          ; (KERN-MEGA-MEMORY-PLAN MC7.4): its DATA
                                ; half's code half is the entry below. A GDT
                                ; selector is no image's and is left alone.
                                ; ([bp+2] is SS's by default: the ss: prefix
                                ; each once carried went - kern_mega size
                                ; pass 3, -2 a site and 4 cycles faster)
%%rm:
    popf
    pop bp
%endmacro
; MEGA_PCALL off, seg - kern_mega's `call far` to {off, seg} where seg is a
; package's, a driver's or a module's DATA segment: in protected mode the far
; call needs the CODE alias, so the frame is built on the stack and entered by
; a retf. Every register and FLAGS reach the callee as they would have.
; `push cs / call` IS the far return - the near call pushes the very next
; offset - and mega_pcallw (wm.inc) builds the rest, the same frame for both
; sites: each names the record as SI, which it reads through CS (wm_pkgcall's
; ES and sch_rhook's CS are the same bytes). It was `push word %%back`, a
; 286's push - POP CS's neighbour on the 8088 kern_mega also boots on - and
; 37 bytes a site (kern_mega size pass 3, fix8088: D3)
%macro MEGA_PCALL 2
 %ifnidni %1, [es:si+W_DISP]
  %ifnidni %1, [cs:si+W_DISP]
   %error "MEGA_PCALL: mega_pcallw reads the record at SI, [cs:si+W_DISP] and [cs:si+W_SEG]"
  %endif
 %endif
    push cs
    call mega_pcallw
%endmacro
; MEGA_PCALLC frame / MEGA_PCFRAME off, seg - MEGA_PCALL for a `.cold`
; site, whose CSELTOP is the near mem_cselc (memory.inc) rather than
; twenty-five bytes inline (kern_mega size pass 2). The same frame and the
; same registers reach the callee. TWO HALVES since fix8088 (D3b): the far
; return's offset was a 286's `push imm`, which an 8088 - where kern_mega
; boots and stays in real mode - does not have, so it is pushed by a near
; CALL instead, and that is the offset just past the call: ld_start's
; ..@mega_pcret_l, which mega_fkill's catch compares. The CALL half goes at
; the site; the FRAME half (`frame:` MEGA_PCFRAME) where execution never
; falls - past the routine's own unconditional exit - so nothing jumps over
; it: the site's bytes as before (4 + 14 against 1 + 3 + 14), and a near
; call (7+m on a 286) where the push was (3)
%macro MEGA_PCALLC 1
 %ifnidni __?SECT?__, [section .cold]
  %error "MEGA_PCALLC outside .cold"
 %endif
    push cs                     ; STKBALANCE-OK: a far frame, spent by the
    call %1                     ; callee's retf (MEGA_PCFRAME's body enters it)
%endmacro
%macro MEGA_PCFRAME 2
 %ifnidni __?SECT?__, [section .cold]
  %error "MEGA_PCFRAME outside .cold"
 %endif
    push word %2                ; STKBALANCE-OK: a far frame built by hand,
    call mem_cselc              ; its two slots spent by the retf below
    push word %1
    retf
%endmacro
; (MEGA_ICWB and MEGA_ICWBW, the handler setters' inline bodies, went with
; the setters in kernel size pass 19: SPEC.md 11.104)
%macro KES 0
 %ifnidni __?SECT?__, [section .text]
  %ifnidni __?SECT?__, [section .vga] ; (the VGA rung is KERNEL_SEG's too)
   %error "KES outside .text: CS is not the kernel's there"
  %endif
 %endif
 %ifdef KERN_MEGA
    mov es, [cs:k_dsel]
 %else
    push cs
    pop es
 %endif
%endmacro

; --- VID_EXT: the external renderer hook (SPEC.md 120.3) ----------------------
; kern_big's by default: one compare per planar drawing body, a far pointer
; and a block of pointers (kernel/vidext.inc), so VESA.DRV can draw a fifth
; adapter kind. `make NOVIDEXT=1` is the A/B that assembles the kernel before
; it existed; kern_small never has it - no driver layer (SPEC.md 51.0), no
; planar renderer (39.27), nothing for a hook to hook. kern_mega HAS it, as
; kern_big does (SPEC.md 120.3.4, KERN-MEGA-PLAN 14.115): the boot attaches in
; real mode, and at the switch mega_vxpm hands VESA.DRV its selectors and
; re-points [vx_ep] at its pair's code half.
%ifdef KERN_BIG
 %ifndef NOVIDEXT
  %define VID_EXT 1
 %endif
%endif

; OS88_FSCK - the disk checker and defragmenter's kernel half (SPEC.md
; 118.14): OSAPI_VOL_CHECK's stub, the per-volume write generation
; [dsk_wgen] that disk_write_x bumps, and FSCHECK.DRV's image, which the
; PACKAGE loads (it is no mod_tab row). Every kern_big build carries the image
; so the module map is the same shape on kern_big, kern_emu and kern_mega.
; kern_mega runs it through the claim's CODE selector (fsck.inc's stub).
%ifdef KERN_BIG                 ; kern_big, kern_emu and kern_mega
 %define OS88_FSCKIMG 1         ; the image...
 %define OS88_FSCK 1            ; ...and the cell, its stub and [dsk_wgen]
%endif

; BANDCOMP - the 1bpp band composer (SPEC.md 5.9), and since SPEC.md 5.9.6 it
; is a KNOB again rather than kern_big's default. `make BAND=1` compiles it in
; and puts wm_draw_title's interior on ONE composed blit; the default build
; draws the bar with the fifteen primitive calls it always did.
;
; NOTHING ABOUT THE MEASUREMENTS MOVED WITH THE DEFAULT. The composed bar is
; still the faster bar on both 1bpp adapters and it still writes no pixel
; twice where the fifteen calls write the caption's own rows four times
; (SPEC.md 5.9.1, PERFORMANCE.md Sets 88-93). What sent it back to a knob is
; the byte price - 1,634 of them, .text +322, .bss +34, .cold +1,278, on a
; kernel that has to be efficient with size everywhere (CLAUDE.md's rung
; rule). KERN_SIZE follows the sum: 121,344 -> 120,320, 1,024 bytes of every
; machine's RAM handed back.
;
; The composer IS gfx_blit1 and nothing else, and gfx_blit1_x is KERN_BIG only
; (SPEC.md 5.4.2), so on kern_small this assembles to NOTHING rather than to
; two undefined symbols - kern_small keeps the fifteen calls and always did.
; `make KERN_SMALL=1 BAND=1` is therefore a small kernel with no composer in
; it, which is the answer that build can have, and the KERN_BIG test here is
; what makes it that rather than a link error.
;
; IT IS UP HERE, above kmain, because nasm's preprocessor is one pass: the
; same three lines sitting beside `%include "band.inc"` defined the symbol
; 500 lines AFTER kmain's `call band_init` had already been skipped by a
; %ifdef that could not see it. The kernel came out three bytes smaller, every
; pixel was still correct because the fallback drew them, and the composer
; simply never ran - which reads exactly like a knob that does nothing. That
; trap is SHARPER now that the composer is the opt-in half: a `BAND=1` build
; whose symbol went undefined is a plain kernel, and the picture cannot tell.
%ifdef BAND
 %ifdef KERN_BIG
%define BANDCOMP
 %endif
%endif

; SPEC.md 11.99's zoom outline is kern_big's and can be compiled out of it
; for the A/B (`make ANIMOFF=1`). ONE symbol decides it, so a call site cannot
; disagree with the body about whether the feature is in this build.
%ifdef KERN_BIG
  %ifndef ANIMOFF
    %define WM_ANIM 1
  %endif
%endif

; SPEC.md 76's THEME is kern_big's too, and for 11.99's reason one level up:
; the small build is the 128KB machine's and stands at one 512-byte step of
; KERN_BUDGET, which the palette's ~155 bytes were enough to spend outright.
; ONE symbol decides it, so a call site cannot disagree with the body - and
; the chrome pens keep their NAMES on both builds, becoming constants there
; (SPEC.md 76.13), so the ~40 sites that call them need no %ifdef at all.
%ifdef KERN_BIG
  %define OS88_THEME 1
  %define OS88_WALL 1           ; ...and the desktop WALLPAPER on its terms
%endif                          ; (SPEC.md 136): it is a third ground for
                                ; thm_desk, so it has no meaning without one

; SPEC.md 54's file ASSOCIATIONS are kern_big's, on OS88_THEME's terms one
; block up. This takes assoc.inc
; and the associco.inc glyph table it pulls in out whole - .text, .cold and
; .bss, 2,520 bytes of them, and 2,560 of KERN_SIZE once the call sites go
; with them. SPEC.md 54.0 is the contract and says what the machine loses.
;
; IT USED TO BE "FOR A BIGGER REASON THAN THE FOOTPRINT", and that reason has
; been RETIRED AT THE SOURCE rather than by this gate. asc_use_x claimed
; ASC_KB under MEM_K_ASC - a kernel TAG and not one of the MEM_P_* purgeable
; classes - and nothing freed it; disk_mount_x calls asc_use_x and the boot
; mount is a mount, so on a machine whose whole heap is ~31KB the association
; cache stood on a bare desktop holding a tenth of it before the user had done
; anything. SPEC.md 54.7.4 made it a FILE BUFFER: the bodies are absorbed into
; 25.9's machine-wide store and asc_drop frees the claim before asc_use
; returns, so kern_big does not pay it either. The footprint is what is left,
; and it is now the whole of the argument.
;
; ONE symbol decides it, so a call site cannot disagree with the body - and
; it is resolved HERE, above every %include, because nasm's preprocessor is
; one pass and a %define beside the include it guards is made too late to
; guard anything (the trap SBDRAG's block below records paying for).
%ifdef KERN_BIG
  %define OS88_ASSOC 1
%endif

; SPEC.md 26.8's desktop SHORTCUTS - an entry dragged out of a Disk window
; onto the desktop, kept in SYSTEM.CFG across a reboot - are kern_big's alone.
; kern_small reads no SYSTEM.CFG at all (SPEC.md 51.5), so there is nothing to
; keep one in, and every site the feature touches is `%ifdef` over the new code
; so the 128KB floor assembles byte for byte what it did before. It leans on
; OS88_ASSOC (a document opens through the association route) and on DOCK_OPT
; (the grid starts at the band's left edge), both kern_big's already.
%ifdef KERN_BIG
  %define OS88_SHORTCUTS 1
%endif

; SPEC.md 51's LOADABLE DRIVERS are kern_big's too (SPEC.md 51.0). It is the
; largest single item in docs/plans/retired/KERN-SMALL-CUT-PLAN.md's hardware group and the
; only one there that is not a device - it is the ABILITY to load one - so it
; is the one that needed a product decision rather than a measurement. The
; decision is the owner's, in their words: *"remove the drivers from the OS
; disk builds for small; we don't need to take up disk space with files we'll
; never use."* A 128KB machine has no heap to host a driver in, so the
; mechanism was closer to unusable there than merely unused, and the disk and
; the kernel now agree: $(SMALLDRIVERS) is the on-demand kernel MODULES and
; nothing else.
;
; drvvol.inc is what could not go with it - four routines that live in
; driver.inc for historical reasons and are not driver code. Resolved HERE
; for OS88_ASSOC's reason.
%ifdef KERN_BIG
  %define OS88_DRIVERS 1
%endif

; A PICOMEM 2's DISK, ONE SECTOR A CALL WITH IRQ0 MASKED (SPEC.md 18.91.7):
; drv_sniff finds the card's first unit, dsk_xfer reads it so. kern_big and
; kern_emu; not kern_mega, whose int 13h is its bracket's
%ifdef KERN_BIG
 %ifndef KERN_MEGA
  %define DSK_PMHD 1
 %endif
%endif

; ...and with them go the sound layer's CARD tiers (SPEC.md 34.0). This is
; the half of docs/plans/retired/KERN-SMALL-CUT-PLAN.md's A1 that OS88_DRIVERS has already
; made unreachable rather than merely unwanted: every route to an OPL2 or a
; Sound Blaster is a `[drv_svc + DSV_*]` read, and on a build that can load no
; driver that table is zero for the life of the machine. The PC SPEAKER is
; untouched and stays on both kernels - tones and beeps still play - because
; it is resident code that needs no driver at all. (PCM CLIPS are kern_big's
; since kernel size pass 8: their one caller reads its clip out of a driver's
; grant, SPEC.md 34.4.1.)
;
; A SEPARATE symbol from OS88_DRIVERS, and not `%ifdef OS88_DRIVERS` reused,
; because the two are different claims: this one says "there is no card to
; send a tone to", and a fork that wanted a driverless kernel WITH a built-in
; OPL2 would turn exactly one of them on. Resolved here for OS88_ASSOC's
; reason.
%ifdef KERN_BIG
  %define OS88_SNDCARD 1
%endif

; ...and SPEC.md 62.9's REDIRECTOR - a volume whose files come from a DRIVER
; rather than from sectors. This one is not a trade at all, which is why it
; is resolved here with the others rather than argued about at the sites: on
; a kernel with no loadable drivers such a volume CANNOT EXIST.
;
; The chain is short and every link is already in the tree. A row is stamped
; DVK_FILE only by `dsk_vol_add`; the only caller that can pass that kind is
; `osapi_vol_add`, behind `osapi_vol_fence`; and that fence walks the
; PUBLISHED CLASSES with `drv_cls_fp`, whose whole body on this build is
; `xor di, di / stc / ret` - no class is published, ever, because nothing can
; attach. So `[dsk_vkind]` is DVK_BIOS for the life of the machine and every
; redirected arm in `disk.inc`, `diskw.inc` and `loader.inc` is code the
; instruction pointer cannot reach.
;
; A SEPARATE symbol from OS88_DRIVERS for OS88_SNDCARD's reason, and the two
; are not the same claim: that one says "no .DRV can be loaded", this one says
; "no volume can be a redirected one". A fork that gave kern_small a BUILT-IN
; redirector - the parallel cable soldered in, the RAM disk resident - would
; turn exactly one of them on.
%ifdef KERN_BIG
  %define OS88_REDIR 1
%endif

; ...and SPEC.md 18.101's MOUNTED IMAGES - a volume whose sectors are a FILE's
; sectors on another volume. kern_big alone, and that one is a decision rather
; than an impossibility: the arm is 164-odd resident bytes and kern_small is
; on a diet (SPEC.md 39.27.4), so the owner kept it off the 128KB machine
; ENTIRELY - not even the dispatch test. It rides OS88_DRIVERS's `.drv` arm in
; dsk_xfer, which kern_small does not assemble at all.
%ifdef KERN_BIG
  %define OS88_IMG 1
%endif

; ...and SPEC.md 18.5.3's DIRECTORY MUTATIONS. Rename, New Folder and folder
; removal are RESIDENT (diskw.inc) on every kernel but one, so a package - DOS
; under a full-screen arena above all - reaches OSAPI_FILE_RENAME, _MKDIR and
; _RMDIR without a module load (the owner, 2026-11-26). kern_small keeps them
; in DISKOPS.DRV (diskmut.inc) because its heap rung is LOCKED (guard 1b) and
; the bodies are +468 bytes of `.cold` there against 136 left in the rung.
%ifdef KERN_SMALL
  %define DSKW_DIRMOD 1
%endif

; ...and SPEC.md 138's ZIP DRIVE - the class DRVC_ZIP, its drv_tab row, its
; port pin and the two disk-layer arms (06h shuts the mount gate on the driver
; arm; a Zip volume is removable). kern_big and kern_mega. NOT kern_emu, by
; the owner's decision (SPEC.md 138.1): no emulator it targets has a
; parallel-port Zip, and its rung had 16 bytes left - so kern_emu assembles
; byte for byte as it did before. kern_small has no driver layer at all.
%ifdef KERN_BIG
  %ifndef KERN_EMU
    %define OS88_ZIP 1
  %endif
%endif

; ...and SPEC.md 9.17's CGA LIGHT PEN - LIGHTPEN.DRV's drv_tab row and its
; arms in osapi_mouse and osapi_mouse_feed. kern_big and kern_emu. NOT
; kern_mega, by the owner's decision: drv_boot_x runs before mega_enter, and a
; pen ticked in SYSTEM.CFG would leave its worker alive across the switch,
; which mega_enterf refuses - a 286 with a CGA card would boot in real mode.
; Bit 15 stays the pen's there, unused
%ifdef KERN_BIG
  %ifndef KERN_MEGA
    %define DRV_PEN 1
  %endif
%endif

; ...and SPEC.md 9.18's INPORT BUS MOUSE - INPORT.DRV's drv_tab row. kern_big
; and kern_mega (it has no worker, so the pen's reason above does not reach
; it). NOT kern_emu: no browser or hypervisor that kernel is for presents an
; InPort, and its SYSTEM.CFG bit 5 is the absolute mouse's, which is this
; row's bit here
%ifdef KERN_BIG
  %ifndef KERN_EMU
    %define DRV_INP 1
  %endif
%endif

; ...and SPEC.md 37.90's RTC LADDER, for a reason that is about the HARDWARE
; and not about the bytes (SPEC.md 37.0.1). All four rungs are chips a 128KB
; machine cannot have:
;
;   rung 1  MC146818 - arrived WITH THE AT, so not in an XT at all
;   rung 2  MM58167  - an add-on card, and the card everyone means is the AST
;                      SixPakPlus, which IS A RAM EXPANSION: a machine with
;                      one in it does not have 128KB any more
;   rung 3  RP5C01   - the first machine that shipped with one shipped with
;                      256KB
;   rung 4  int 1Ah AH=02h - "an XT BIOS implements AH=00h/01h and nothing
;                      else" (SPEC.md 37.90), so it answers nothing here
;
; So the ladder is not merely unlikely on this build, it is unreachable, and
; tier 0 - the PIT tick and a clock the user sets for the session - is what a
; 128KB XT actually has. Resolved here for OS88_ASSOC's reason.
%ifdef KERN_BIG
  %define OS88_RTC 1
%endif

; SPEC.md 66's HEAP COMPACTOR is kern_big's (SPEC.md 66.0). The 128KB machine
; keeps PURGING and gives up MOVING, which is a trade this tree measured both
; halves of rather than assumed:
;
;   what it costs there is small and getting smaller. Its two biggest
;   customers - a driver IMAGE and a driver's DONATED claim (SPEC.md
;   66.6.3/66.5.10.2) - cannot exist on a kernel OS88_DRIVERS gates out, the
;   association cache went with SPEC.md 54.0, and hibernate is kern_big's; so
;   of the kernel's own claims only the menu save-under is left movable there,
;   and it is 3.0KB alive for one menu;
;
;   and what made the case for keeping it - two 2KB Disk-window listing caches
;   stranding 21.5KB of a 48.5KB arena between them - was answered at the
;   CLAIM instead (SPEC.md 50.6.5): a cache that can be shed does not need to
;   be moved, and shedding reaches 48.5KB where compacting reached 44.5.
;
; What goes with it is the whole feature and not the call: mem_can_move and
; its five predicates, the seventeen mem_cp_* routines, mem_reloc_call,
; mem_region_reloc's table walk, OSAPI_MEM_MOVABLE's body, the WORKER PARK
; (SPEC.md 66.5) and sch_wk_restart. THE API SLOTS STAY - a small-built
; package calls the same table at the same offsets (SPEC.md 24.5) - and
; refuse, which is gfx_blit1's precedent on this kernel (SPEC.md 5.4.2.5).
;
; Resolved here for OS88_ASSOC's reason.
%ifdef KERN_BIG
  %define OS88_COMPACT 1
%endif

; MOD_CACHE - a DROPPED module stays in memory as a purgeable claim, and the
; next mod_need for it is a hit with no disk read (SPEC.md 2.8.3). kern_big,
; kern_emu and kern_mega - and kern_small, below (owner decision O5 settled
; 2026-11-12, on top of SPEC.md 50.6.13). ON kern_mega IN PROTECTED MODE THE
; IMAGE IS KEPT WHEREVER IT IS (SPEC.md 2.8.3.3): above 1MB the pool pair
; mod_hi copied it to, its block a purgeable kernel cache (MX_FPURGE,
; mega_modkeepf) that mx_alloc's shed takes back through the same mem_pg_own
; row; below 1MB (a pool that refused it) the mem_tab claim every other
; kernel keeps, whose pair moves with it. In real mode it is freed.
; Resolved here for OS88_ASSOC's reason: memory.inc, above mod.inc, names the
; tag's row
%ifdef KERN_BIG
    %define MOD_CACHE 1
    %define MODC_KEEP 1         ; ...CTRL.DRV's kept copy with it: its scratch
%endif                          ; tail is `.modcb`, which is OS88_DRIVERS's
; ...AND kern_small, since SPEC.md 50.6.13 made a kept image unable to wall
; anything (owner decisions O5, A + C, 2026-11-12): a pinned claim that wants
; its room EVICTS it, so keeping it costs nothing but the rank it sheds at.
; PURGEABLE ONLY - nothing moves on this kernel (SPEC.md 66.0), so mod_drop
; declares no relocation proc there - and only the images that name a scratch
; tail are kept: FDLG.DRV and FILECP.DRV (their whole bss), FORMAT.DRV,
; DISKOPS.DRV and SERIAL.DRV (theirs, as on kern_big) - and CTRL.DRV, whose
; scratch tail `.modcb` is kern_small's too since SPEC.md 2.8.3.4.1: the
; Floppy page's two bytes and the shutdown question's, with no cpc_buf
%ifdef KERN_SMALL
    %define MOD_CACHE 1
    %define MODC_KEEP 1
%endif

; MEM_EVICT - a claim that is not itself a cache PLACES as if every cache it
; outranks were free, and evicts the ones its block lands on (SPEC.md
; 50.6.13). kern_small only: with no compactor (SPEC.md 66.0) a pinned claim
; placed AROUND a cache is a wall the shed cannot take down - the cache goes
; and its room stays split - so there the cache must lose its PLACE, not
; only its bytes. kern_big, kern_emu and kern_mega dissolve such a barrier
; under pressure instead (SPEC.md 66.10). Resolved here for OS88_ASSOC's
; reason: memory.inc reads it
%ifdef KERN_SMALL
    %define MEM_EVICT 1
%endif
; SCR_B / SCR_W - one byte or word of a module's SCRATCH (SPEC.md 2.8.3):
; under MOD_CACHE it is declared in the image's nobits bss tail (`res*`),
; which a KEPT image's drop zeroes, so the next use finds it as a load
; would; elsewhere it is a zero `db`/`dw` where it always was
%ifdef MODC_KEEP
  %define SCR_B resb 1
  %define SCR_W resw 1
%else
  %define SCR_B db 0
  %define SCR_W dw 0
%endif

; SPEC.md 22.3-22.5's Cut/Copy/Paste is an ON-DEMAND MODULE on kern_small
; (SPEC.md 2.8, docs/plans/completed/KERN-SMALL-MODULE-SPLIT.md 9.2 wave 1) and stays resident
; `.cold` on kern_big, which keeps its speed and its one contiguous boot read:
; a module is CUT OUT of kernel.bin by tools/os88mod.py and MODC_START is
; exactly where the image ends, so nothing about big's read changes.
;
; It is the FIRST feature through the seam because it needs nothing new:
; five entry points, and every caller is a user
; gesture in files.inc. ONE symbol decides it, resolved here above every
; %include for OS88_ASSOC's reason.
%ifdef KERN_SMALL
  %define FCP_MOD 1
%endif

; SPEC.md 38's Standard File dialog, on FCP_MOD's terms one block up and
; through the same seam (SPEC.md 38.0, docs/plans/completed/KERN-SMALL-MODULE-SPLIT.md 9.2
; wave 2). FIVE entries (FD_NENT, SPEC.md 38.0): `fdlg_onup` stays resident,
; and the old dialog's paint, key and click callbacks went with its window.
%ifdef KERN_SMALL
  %define FDLG_MOD 1
%endif

; ROM_COLD - the kernel that FINDS its `.cold` in ROM and uses it
; (docs/plans/ROM-PLAN.md 3.4, wave 2). An IBM 5150's five spare sockets,
; U28-U32, hold `.cold` at F400; a kernel built with this boots the same off
; any disk with or without that ROM, and a ROM cut from a different build is
; ignored. What it changes, all of it under this one symbol:
;   - the ladder: `.cold`'s RAM rung moves from under FAT_SEG to just under
;     `.vgabuf`, so on a ROM machine the rung is the bottom of the heap rather
;     than a hole in the middle of the kernel (3.4.2);
;   - the file: `.cold` is the last thing in KERNEL.SYS before the modules;
;   - stage 2 asks F400 for the ROM after the expand, and the ROM itself
;     checks it is this kernel's and re-points every far reference (3.4.3);
;   - mem_floor_ax drops the floor by the cold rung when `.cold` is in ROM,
;     and mod_need has the ROM re-point a module it loads (3.4.4).
; Every kernel since wave 3: kern_small's `.cold` fits the window with room
; for its modules (3.7), kern_big's with ~2KB (3.6). NO_ROM_COLD builds the
; layout before it - the A/B, and nothing else.
%ifndef NO_ROM_COLD
  %define ROM_COLD 1
%endif
; ROM_ADOPT - the half of ROM_COLD that lets a ROM or COLDHMA.SYS ADOPT this
; kernel: stage 2's doorbell at F400, the module door [rom_mfp] and its three
; askers in mod_need, and the hibernation head's "where `.cold` runs" byte.
; kern_mega keeps ROM_COLD's LADDER - `.cold` on the top rung is what lets
; mega_coldup drop the heap floor straight onto the dead rung once `.cold`
; runs above 1MB - and carries none of the adoption: its `.cold` has a home
; of its own at MEGA_COLD_LIN, no ROM or HMA image is ever cut from it, and a
; kern_big ROM at F400 could only ever refuse it (KERN-MEGA-PLAN 10.3 item 35)
%ifdef ROM_COLD
  %ifndef KERN_MEGA
    %define ROM_ADOPT 1
  %endif
%endif
; COLD_SLIDE - the kernel moves `.cold` BY ITSELF (docs/plans/MOVABLE-COLD-
; PLAN.md): down over the VGA rung on a machine with neither a VGA nor an EGA,
; which can never use it. It needs the kernel's own list of the words that
; name `.cold`'s segment - cfx_tab, which tools/os88cfx.py stamps into
; `.boot3` (boot3.inc) after the assembly - and ROM_ADOPT's mod_cfix for the
; modules. kern_big alone: kern_small drives no VGA at all (MONO-RECLAIM-PLAN 2), so it has no
; rung to slide over. NO_COLD_SLIDE is the A/B
%ifdef ROM_ADOPT
  %ifdef KERN_BIG
    %ifndef NO_COLD_SLIDE
      %define COLD_SLIDE 1
    %endif
  %endif
%endif
; `.boot3` - EVERY KERNEL has the third boot-only home (SPEC.md 2.9.15,
; docs/plans/completed/BOOT3-PLAN.md): the file's last section, landing under the blob,
; dropped at mem_unblob. kernel/boot3.inc is its frame and B3SECT / B3CALL /
; B2CALL (beside BLOBCALL) its macros. kern_big and kern_emu took it over from
; `.cfx` in wave 0; kern_small, kern_mega and the NO_COLD_SLIDE / NO_ROM_COLD
; knobs switched it on in wave 1, and with that the macros' fallback arms went:
; a B3SECT body is in `.boot3` on every kernel (the owner's "same boot ladder")
; LADDER_PACK - the TOP of the ladder in paragraphs, not 512-byte rungs
; (docs/plans/MOVABLE-COLD-PLAN.md 5). Guard 6 names every base an int 13h
; transfer can land on - KERNEL_SEG, FAT_SEG, LOW_SEG, HEAP_SEG and the claims
; - and COLD_RAM and VGABUF_RAM are not among them: `.cold` arrives inside
; stage 2's one read of the file and `.vgabuf` is CPU scratch. So LOW's top,
; `.cold` and `.vgabuf` round to the PARAGRAPH (a segment is all either needs)
; and KERN_END alone rounds to 512, once, where it was three roundings to
; make one number aligned - and every heap floor rounds up at run time
; (mem_floor_ax). Since kernel size pass 19 the image does not round to 512
; either (KIMG_PARA below), so on these kernels KERN_END is the ONLY rounding. kern_mega keeps its rungs - COLD_SEG is a selector
; there, a multiple of 8 paragraphs. NO_LADDER_PACK is the A/B
%ifdef ROM_ADOPT
  %ifndef NO_LADDER_PACK
    %define LADDER_PACK 1
  %endif
%endif
%ifdef KERN_BIG                 ; ...and kern_big's HMA holds more than `.cold`
  %ifdef ROM_COLD               ; when COLDHMA.SYS put it there: drivers and
    %ifndef NO_HMA_DRV          ; their buffers, in the pool under it, through
     %ifndef KERN_MEGA          ; (not kern_mega: the HMA is its own)
      %define HMA_DRV 1         ; the same tail (docs/plans/HMA-PLAN.md 5).
     %endif
    %endif                      ; NO_HMA_DRV is the A/B its bytes are priced
  %endif                        ; against, and nothing else
%endif
%ifdef KERN_SMALL               ; ...and a PACKAGE in it, kern_small's alone:
  %ifdef ROM_COLD               ; its window has the room (ROM-PLAN 3.7) and
    %ifndef NO_ROM_PKG          ; kern_big's has ~1.6KB (SPEC.md 2.10.5).
      %define ROM_PKG 1         ; NO_ROM_PKG is its A/B, NO_ROM_COLD's shape
    %endif
  %endif
%endif
ROM_SEG     equ 0xF400          ; U28's base: the window's header paragraph
ROM_COLDSEG equ ROM_SEG - (COLD_VSTART - 0x10) / 16 ; ...and the segment
                                ; `.cold` runs at there: its first byte is the
                                ; paragraph after the header (F4010), whatever
                                ; offset its section starts at
ROM_FMT     equ 2               ; the header's +8, as tools/os88rom.py writes
ROM_KIND_KERNEL equ 2           ; ...and its +9: boot/osrom.asm's kinds
; ...and what AL asks [rom_mfp], the ROM's one door after adoption
; (SPEC.md 2.10.4, 2.10.5). BX = a mod_tab ROW for SIZE, COPY and FIX.
; FIX IS THE LAST OF THE FOUR ON PURPOSE: rom_none, the door a kernel whose
; `.cold` stayed in RAM has, is `cmp al, ROMF_FIX` / `retf`, so it refuses
; the three that ask the ROM for something and passes the one that only
; re-points what the ROM would have to - which is what lets every caller ask
; the door without asking [api_coldseg] first (kernel size pass 12)
ROMF_SIZE   equ 0               ; out CF=0 AX = the image's bytes, if it has it
ROMF_COPY   equ 1               ; ES:0 <- its first CX bytes; AX = CX, DX = 0
ROMF_PKG    equ 2               ; DS:SI = a package's 8.3 name -> CF=0 and
                                ; ES:DI = its image, DX:CX = its length
ROMF_FIX    equ 3               ; re-point the module at ES (CX bytes long)
; ...and the HMA image's, under `.cold` (docs/plans/HMA-PLAN.md 5) - asked
; only once [api_coldseg] is HMA_SEG (drv_hma_door). Each clobbers AX
ROMF_HPLACE equ 4               ; ES = a checked driver image (the tail knows
                                ; its image + bss by its hash) -> CF=0 AX =
                                ; the segment it now runs at
ROMF_HCLAIM equ 5               ; CX = bytes, BX = owner -> DX = seg, AX = org;
                                ; CX = 0: DX = a block's segment, BX = its
                                ; owner - given back (6 was that, as HFREE)
ROMF_HDROP  equ 7               ; DX = an owner: every block it holds;
                                ; CF = 0 when DX is itself a segment in the
                                ; pool - an image that ran there
ROMF_HRESET equ 8               ; every block (a resume with no pool to restore)
ROMF_HTAB   equ 9               ; -> DX:AX = the block table, CX = its bytes
                                ; (a hibernate's copy, SPEC.md 87.4 step 3b)
ROMF_HWALK  equ 10              ; ES:DI = room for CX OSAPI_XMEM_WALK records
                                ; -> AX = the HMA's, DI and CX past them.
                                ; XMEM.DRV's to ask, never the kernel's: its
                                ; XMV_WALK with BX = XMW_FIXED (SPEC.md 28.4.13)
HMA_SEG     equ 0xFFFF          ; [api_coldseg] when `.cold` is in the HMA
DRV_HMA_ORG equ 0xC000          ; a block in the HMA is SEG:DRV_HMA_ORG, never
                                ; SEG:0 - nothing above 1MB has an offset 0 -
                                ; so a driver placed there runs from a copy
                                ; assembled at this origin (the Makefile's
                                ; DRV_HMA_ORG, which tools/os88rom.py checks)
                                ; and its dispatcher is here + PKG_DISP. Every
                                ; such segment is F400-F9FF, and nothing else
                                ; that names a driver or a window is ever at or
                                ; above DRV_HMA_SEG
DRV_HMA_SEG equ 0xF000

; MOU_IN_BLOB - WHICH HALF of the boot overlay mouse_init's serial probe is
; assembled into (SPEC.md 2.5.3.2, 2.5.3.3): its three blocks in mouse.inc and
; OVBCALL's arm for it below both read this ONE symbol, so the section a body
; is in and the entry that reaches it cannot disagree.
;
; kern_big puts the probe in the WINDOW half and kern_small in `.boot3` (the
; BLOB half until BOOT3-PLAN wave 1; the name stayed), like the other OVBCALL
; bodies - EXCEPT on a kern_small KNOB build, which
; takes kern_big's arrangement for the probe alone. That is how a diagnostic
; arm gets room without a shipped kernel paying for it. The blob is
; BOOT2_SECS sectors on every build, because the boot canary rests on there
; being ONE blob length (SPEC.md 18.93.1), and a shipped kern_small fills it
; to within ~40 bytes; BOOTMARK=1 alone adds ~220 of MARKW sites to kmain_o.
; A knob build already has 1,024 bytes of window no shipped build has
; (DSK_OVLPAD, dskwin.inc: "the room a knob build needs is room a knob build
; can pay for"), and the probe - 648 bytes, the largest OVBCALL body - is
; what moves into it. It is the probe and not all six bodies because all six
; are ~1,340 bytes and overflow even the padded window; the probe alone
; clears the worst knob combination in both halves (SPEC.md 2.5.3.3 has the
; figures).
%ifdef KERN_SMALL
%ifndef KERN_KNOB
  %define MOU_IN_BLOB 1
%endif
%endif

; HB_EARLY - the hibernation probe runs BEFORE the drivers and the mouse
; (SPEC.md 87.5, docs/plans/HIBER-RESUME-PLAN.md B2): kern_big and kern_emu.
; kmain_o probes right after the last `.ovl` call (P1), then sets the mouse up,
; loads drv_boot's PASS 1 (the classes a hibernate keeps, HB_KEEPSET), probes
; again (P2) if P1 could not settle it, and only then loads pass 2 - so a boot
; that resumes never runs mouse_init's waits or loads a driver the image would
; only shut down. kern_mega keeps the late probe: its protected-mode images
; are judged after mega_enter (87.9). kern_small has no hibernate.
;
; IT TAKES mouse_init OUT OF `.ovl` ON THOSE KERNELS: the probe mounts, the
; mount takes the FAT window `.ovl` was read onto (SPEC.md 2.5.3), and the
; mouse now runs after it - so its body is `.boot3`'s there, kern_small's
; arrangement (MOU_IN_BLOB). `.ovl` sheds ~0.8KB and `.boot3` gains it: both
; transient, neither resident.
%ifdef KERN_BIG
 %ifndef KERN_MEGA
  %define HB_EARLY 1
  %define MOU_IN_BLOB 1
 %endif
%endif

; SPEC.md 30.5-30.6's Dock PLACEMENT and AUTO-HIDE - the left and right
; edges, the hidden strip, the Control Panel's Dock page, SYSTEM.CFG's 'DK'
; key and the DOCK.DRV module that carries the advanced half - are kern_big's
; alone. kern_small keeps the bottom Dock exactly as it was before the
; feature: every site the feature touched is `%ifdef DOCK_OPT` over the new
; code with the old code in its `%else`, so the 128KB floor pays nothing.
%ifdef KERN_BIG
  %define DOCK_OPT 1
%endif

; SPEC.md 13.10.5's thumb DRAG is kern_big's and SHIPS - `make SBDRAGOFF=1`
; compiles it out, which is WM_ANIM's shape one section up and exists to be
; diffed against rather than because anybody should build it.
;
; The symbol is resolved HERE rather than beside the %include that pulls
; os88ui.inc in - which is fdlg.inc, and fdlg.inc is included AFTER files.inc.
; A %ifdef is a PREPROCESSOR test and is answered in file order, so a define
; made down there is not made yet up here: the element assembled, the Disk
; window's whole wiring vanished, and the only tell was that adding 17 bytes
; to files.inc moved .cold by zero. It cost nothing to build and would have
; cost a session to explain from the screen.
%ifdef KERN_BIG
  %ifndef SBDRAGOFF
    %define OS88UI_SBDRAG 1
  %endif
%endif

; SPEC.md 22.27's MULTI-SELECT in the Disk window is kern_big's and SHIPS -
; `make MSELOFF=1` compiles it out, SBDRAGOFF's shape one block up and for the
; same file-order reason: files.inc and filecp.inc both test it, and the symbol
; is made here, above every %include. kern_small has none of it: there the
; copy engine is FILECP.DRV, so every operation on a set would ask for the
; system disk anyway (SPEC.md 22.26 drew the same line for the arrows).
%ifdef KERN_BIG
  %ifndef MSELOFF
    %define FM_MSEL 1
  %endif
%endif

; TOAST_Q and FPG_OPS are kern_big's, for the same file-order reason (loader,
; filecp and fprog all test them). TOAST_Q: a toast from a different raiser
; QUEUES behind the one up (SPEC.md 59) instead of replacing it. FPG_OPS: an
; OPERATION scale for the file-progress widget, so a copy is one bar and not
; one per chunk (SPEC.md 12.8). kern_small has neither: it is the machine with
; the fewest raisers and the smallest files, and both arms assemble it
; byte for byte as before (docs/reports/TOAST-QUEUE-OP-PROGRESS-COST-2026-10-31.md)
%ifdef KERN_BIG
  %define TOAST_Q 1
  %define FPG_OPS 1
  %define FPG_PARK 1             ; ...and a PACKAGE'S operation, which
  %define FPG_FEEDS 1            ; (and its owner's feed between phases and
                                 ; its OSAPI_DECOMPs' reports, SPEC.md 12.8.12)
%endif                            ; outlives a lock hold (OSAPI_FS_OP). Take
                                  ; this line out for the unparked variant
; FPG_ARMED - "is the widget ARMED?", ZF = 0 yes. A parked widget (FPG_PARK)
; keeps its FPG_SHOWN and FPG_OP bits with bit 0 clear, so the test is the
; bit; without parking every set bit implies bit 0, and the byte compare is
; what has always been assembled
%ifdef FPG_PARK
  %define FPG_ARMED test byte [fpg_on], 1
%else
  %define FPG_ARMED cmp byte [fpg_on], 0
%endif

; KBD_I15 - SPEC.md 9.7.2: the scancode from the AT BIOS's own int 15h AH=4Fh
; intercept, where the ROM's configuration table says its int 09h calls it,
; instead of kbm_isr peeking port 60h. kern_big's (and so kern_emu's and
; kern_mega's): the floor build is an 8088's, whose 8255 the peek is provably
; free on and whose ROM has no 4Fh to offer, so it pays nothing for a door
; its machine cannot open (9.7.2 says what it would cost)
%ifdef KERN_BIG
  %define KBD_I15 1
%endif

; GFX_VGA - does this build drive a VGA at all? (docs/plans/MONO-RECLAIM-PLAN.md 2)
;
; kern_big does. kern_small DOES NOT, and that is a product decision rather
; than a size trim that happened to fit: a 128KB machine has no business with
; a VGA card in it, so the small build carries no planar renderer, no mode 12h
; and none of the Graphics Controller code that serves them. Where the other
; kern_big-only symbols here buy a FEATURE, this one removes an ADAPTER.
;
; WHAT A kern_small MACHINE WITH A VGA CARD DOES, because that is the first
; question anybody asks: it runs the card as a CGA at 640x200, and gracefully.
; vid_detect's VGA and EGA probes are gated out with everything else, so the
; walk falls through to int 11h's equipment word - which a VGA in colour mode
; answers 10b, VID_CGA - and the CGA arm sets BIOS mode 6, which every VGA
; BIOS serves because a VGA is a CGA superset. Measured on MartyPC's
; os8088_xt_vga: mode 'Mode6HiResGraphics', a structural desktop at 640x200,
; 59.6% of the screen lit. Nothing refuses and nothing goes black.
;
; IT IS NOT A KNOB. There is no `make NOVGA=1` for kern_big, because the
; bodies this gates are the ones kern_big exists to run; the A/B that matters
; is `make small`, which test-full's buildmatrix row already builds.
%ifdef KERN_BIG
  %define GFX_VGA 1
%endif

; SPEC.md 5.4.1.3's planar row decoder, on the same terms as 39.3.1's row
; table: kern_big gets it and kern_small does not, because KERN_SMALL_BUDGET
; is the figure that has to be defended and this is 1,536 bytes of it. A
; 128-256KB machine keeps vga_blit_span for every row, which is what every
; machine had before this and is still the right writer for flat art.
; NOPLANE=1 takes it out of kern_big too - that is the A/B, not a tier.
%ifdef KERN_BIG
  %ifndef NOPLANE
    %define GFX_PLANE 1
  %endif
%endif

; SPEC.md 39.25's whole-column store in sw_col, on 5.4.1.3's terms one block
; up: kern_big gets it, kern_small does not, because that build is under a cut
; (39.27.4) and this is 24 bytes of speed rather than of correctness. NOCOLFAST=1
; takes it out of kern_big too - that is the A/B, and it is the only thing that
; exercises the general body on an ordinary build, because a chrome fill is
; byte-aligned (11.94) and never reaches it.
%ifdef KHP_MONORECT
%ifdef KERN_BIG
  %ifndef NOCOLFAST
    %define GFX_COLFAST 1
  %endif
%endif

; SPEC.md 39.31's bank walk replaces sw_plane_op/sw_col on kern_big. It rides
; the same knob: NOCOLFAST=1 builds the old column-major body (with no
; whole-column store), which is what keeps tests/swcolsame.py an A/B of two
; different bodies drawing the same pixels.
%ifdef GFX_COLFAST
  %define SW_BANKWALK 1
%endif
%else
%ifdef KERN_BIG
  %ifndef NOCOLFAST
    %define GFX_COLFAST 1
  %endif
%endif
%endif

; ...AND THE DECODER IS A VGA THING, so it may not outlive the card. Its three
; bodies (vga_p4build, vga_blit_prow, vga_prow_emit) sit inside `%ifdef
; GFX_PLANE` alone rather than inside both gates, which is correct only while
; GFX_PLANE implies GFX_VGA. Stated rather than assumed: the two are set by
; separate blocks and nothing else would notice them parting.
%ifdef GFX_PLANE
 %ifndef GFX_VGA
%error "GFX_PLANE without GFX_VGA - the planar row decoder is VGA-only code (SPEC.md 5.4.1.3); see docs/plans/MONO-RECLAIM-PLAN.md 2"
 %endif
%endif

; THE BUDGETS. Three rules, each a different quantity, and kern_mega's own
; (rule 4, below) (docs/KERNEL-MEMORY.md):
;
;   1. kern_big fully RESIDES in KERN_RESIDENT_KB (100KB) once it is at the
;      desktop - every non-purgeable byte, no drivers, no XMS, on VGA. Guard 1
;      below is the static half, this span; tests/kernresident.py is the half
;      an assembler cannot see, a claim made at boot and never given back.
;   2. kern_small fully RESIDES in KERN_SMALL_RESIDENT_KB (64KB). Guard 1 is
;      the static half, this span; tests/small128.py is the rest - no pinned
;      claim stands on its bare desktop but the kernel's own, the keyboard
;      mouse's one 512-byte granule on a mouseless machine (SPEC.md 2.8.8),
;      which it charges at its size: KERN_END + 512 must fit too.
;   3. BOTH BOOT on 128KB - guard 5, MIN_RAM_KB below. Booting and residing
;      are separate questions: overlays and the boot order are what a 128KB
;      boot exercises, and they have broken it at a resident size well under
;      the ceiling.
;
; A BUDGET IS MET EXACTLY AT AN UPSTREAM MERGE OR A RELEASE. Branch and
; integration work may run up to KERN_GRACE over it, because features land
; whole and are size-passed after; past the grace this file refuses to
; assemble. Over a budget at a merge or a release is a conversation with the
; owner and a rework of the budgets - never a quiet raise, and never a build
; fix. `make budget-check` is that gate (tools/kernsize.py --release).
;
; Both figures are DERIVED: the span starts at KERNEL_SEG and the rule says
; where it ends, so there is nothing to choose but the KB. How the previous
; figures (129,536 and 107,520) moved, thirty-five times, is
; docs/history/KERN-BUDGET-LEDGER.md.
;
;   4. kern_mega fully RESIDES in KERN_MEGA_RESIDENT_KB (68KB) of CONVENTIONAL
;      memory once it has switched - KERN_SIZE less the `.cold` and `.mega`
;      rungs, which go above 1MB at the switch and are given to the heap
;      (MEGA_RESIDENT below, kernsize's `resident` figure). It is a SHIPPED-
;      SHAPE build with a budget of its own and not a KERN_KNOB build any more
;      (kern_mega size pass 1, docs/plans/completed/msp1/megabudget.md): the
;      owner made it "a normal build with its own budget", a step towards a
;      release, which came on 2026-11-07 (MEGA-RELEASE-PLAN 8 and 9).
;      KERN_SIZE at boot is NOT what it is held to - that transient is guard
;      5's mega arm, the conventional memory of the 1MB floor machine. Sized
;      at the 64,512 bytes it measured with
;      kern_big's own headroom, 3,584 (seven steps).
KERN_RESIDENT_KB       equ 100  ; rule 1
KERN_SMALL_RESIDENT_KB equ 64   ; rule 2
KERN_MEGA_RESIDENT_KB  equ 68   ; rule 4
KERN_GRACE             equ 2048 ; branch and integration headroom over either
%ifdef KERN_MEGA
KERN_BUDGET equ KERN_MEGA_RESIDENT_KB*1024 - KERNEL_SEG*16
                                ; = 68,096, against MEGA_RESIDENT and not
                                ; KERN_SIZE (guard 1)
%elifdef KERN_BIG
KERN_BUDGET equ KERN_RESIDENT_KB*1024 - KERNEL_SEG*16
                                ; = 100,864
%else
KERN_BUDGET equ KERN_SMALL_RESIDENT_KB*1024 - KERNEL_SEG*16
                                ; = 64,000
%endif
KERN_SMALL_BUDGET equ KERN_SMALL_RESIDENT_KB*1024 - KERNEL_SEG*16
                                ; named on BOTH builds, so a kern_big report
                                ; can quote the figure the small one lives
                                ; under without assembling it

KERN_CODE_MAX equ 65536         ; the kernel's own SEGMENT: .text + .bss are
                                ; both addressed through KERNEL_SEG, so they
                                ; must fit one 64KB window. Unlike KERN_BUDGET
                                ; this is NOT a policy figure and cannot be
                                ; raised by anybody - a 16-bit offset reaches
                                ; 65,535 and that is the end of it. The boot
                                ; overlay (SPEC.md 2.5) and the cold segment
                                ; (SPEC.md 2.6) are the two ways to buy room
                                ; against it, and neither buys a single byte
                                ; against KERN_BUDGET: overlay code is still
                                ; read off the disk into the FAT window, cold
                                ; code is still resident. Confusing the two is
                                ; why they are named rather than numbered

; The relocated boot sector (boot/boot.asm). The kernel lands at 0x00600 and
; runs up through 0x7C00, where the BIOS put the sector that is reading it -
; so the sector copies ITSELF out of the way first, keeping its own offset so
; every label in it still resolves at org 0x7C00, and its stack grows down
; from its new base.
;
; **Where it goes is computed, not fixed** (SPEC.md 2.7): int 12h, the top of
; conventional RAM, the last 512 bytes the machine has. There is no
; BOOT_RELOC here any more and nothing to keep in step - KERNEL_SEG is the
; only constant the two files still share. What that changes is guard 5. A
; fixed low address made the kernel's footprint a hostage to where the sector
; happened to sit, and moves 6 through 9 of KERN_BUDGET below ate the whole
; of the gap it left; at the ceiling the two can only meet on a machine too
; small to run the OS, so what the guard asserts now is which machines those
; are. The sector refuses a machine that cannot hold stage 2's blob at
; HEAP_SEG under its own 2,560 bytes (SPEC.md 2.7.1), which is the same
; question asked of the machine actually in front of it rather than of the
; smallest one we support.
BOOT_SECT   equ 512             ; the sector itself, sitting at the very top
BOOT_STACK  equ 2048            ; ...and its stack, growing down from there
; MIN_RAM_KB - THE MACHINE BOTH KERNELS BOOT ON (rule 3 at KERN_BUDGET).
; Guard 5 below asks whether stage 1 can put its sector and its stack at the
; top of that machine and still read the kernel AND its stage-2 blob in
; underneath. It is a different question from residing - KERN_BUDGET's - and
; kernsize prints both lines so that neither is steered by alone.
; tests/small128.py and tests/kernresident.py boot each kernel on the 128KB
; machine, which is the half an assembler cannot answer.
MIN_RAM_KB  equ 128
%ifdef KERN_MEGA                ; ...and kern_mega's, which is not 128KB
MEGA_MIN_RAM_KB equ 1024        ; (guard 5's mega arm): the machine,
MEGA_BOOT_KB    equ 640         ; conventional and extended, and the
%endif                          ; conventional half stage 1 reads into

%ifdef KERN_SMALL
DSK_FAT_SECS equ 2              ; TWO on kern_small: 1,024 bytes of FAT_SEG
                                ; instead of 4,608, and the largest volume it
                                ; will mount is a 360KB floppy
                                ; (docs/plans/retired/KERN-SMALL-CUT-PLAN.md D2).
                                ;
                                ; It is an ACCEPTANCE threshold like the value
                                ; below, so this is not a buffer that might
                                ; pinch - a volume declaring more FAT sectors
                                ; is refused at mount rule 10 before a byte of
                                ; it is read. tools/os88disk.py --fatcap is
                                ; what keeps every GEOMETRY available anyway:
                                ; a 1.44MB floppy formatted with 4KB clusters
                                ; declares a 2-sector FAT, so the disk is
                                ; still 1.44MB and still a standard FAT12
                                ; volume any host mounts.
                                ;
                                ; IT COULD NOT HAVE BEEN TAKEN BEFORE SPEC.md
                                ; 37.0.1. docs/plans/retired/KERN-SMALL-CUT-PLAN.md 7 is the
                                ; floor: `.ovl` is loaded ONTO this window and
                                ; spills through the mount buffers, so it has
                                ; to fit FAT_PARA*16 + DSK_WIN_BYTES. At 2
                                ; sectors that region is 4,352, and `.ovl`
                                ; rounded to whole sectors was 4,608 - short by
                                ; 256. Gating the RTC ladder took `.ovl` from
                                ; 4,328 to 2,789, which rounds to 3,072, and
                                ; the cap fits with 1,280 to spare. The clock
                                ; was 40% of that overlay and this is what it
                                ; was really worth.
                                ;
                                ; **AND THIS NUMBER IS THE ONE HALF OF THE
                                ; REGION THAT CANNOT MOVE.** The other half is
                                ; DSK_WIN_BYTES, which SPEC.md 22.6.3 has
                                ; since cut all the way to 512 - the listing
                                ; left `.lowbss` altogether and what is left
                                ; is the sector buffer; this one is at its
                                ; floor already, because the SMALLEST geometry
                                ; this OS boots - a 360KB floppy - declares a
                                ; 2-sector FAT, and rule 10 is an ACCEPTANCE
                                ; threshold rather than a buffer, so 1 would
                                ; refuse every volume rather than merely list
                                ; less of one. Region 1,024 + 512 = 1,536,
                                ; and the `.ovl` guard is what holds it -
                                ; `.ovl` being 1,412 here (pass 4), so this
                                ; kernel has 124 bytes of slack where kern_big
                                ; has none.
%else
DSK_FAT_SECS equ 9              ; resident FAT cap, sectors (4,608 bytes).
                                ; Exactly what the largest geometry this OS
                                ; boots or builds declares: 1.44MB = 9, 1.2MB
                                ; = 7, 720KB = 3, 360KB = 2. It is an
                                ; ACCEPTANCE threshold for a FLOPPY (SPEC.md
                                ; 18.2 rule 10): a floppy claiming more is
                                ; refused before a byte of it is read, and
                                ; every FAT16 floppy by this number alone (a
                                ; FAT is only FAT16 with >= 4,085 clusters,
                                ; i.e. >= 16 FAT sectors). A FIXED volume's
                                ; FAT has no cap: this is the size of its
                                ; window (SPEC.md 18.8)
%endif
FAT_PARA    equ DSK_FAT_SECS * 32     ; 512 bytes = 32 paragraphs

STK0_SIZE   equ 512             ; task 0's stack - the UI task's, and so the
                                ; one every window callback, every menu track
                                ; and every file-dialog interaction runs on.
                                ; 2.08x a measured high-water mark, and the
                                ; measurement is `tests/stk0water.py` now
                                ; rather than a hand edit run once: it fills
                                ; everything below task 0's SAVED SP with
                                ; 0xCC, drives the machine, and reads the
                                ; deepest byte back. It reads 238 against
                                ; SPEC.md 2.1's 246, whose drive is heavier,
                                ; so 246 is the number to divide by.
                                ;
                                ; 2.08x SPEC.md 2.1's 246, and that is
                                ; GENEROUS by the standard this tree actually
                                ; holds: docs/plans/completed/STACK-SLOTS-PLAN.md 12 has Frotz
                                ; at 1.26x - a 22-level chain reading 240 of a
                                ; 384 slice - as the thinnest margin in the
                                ; tree, and it is accepted because a slice's
                                ; depth is now DETERMINISTIC. SPEC.md 9.10 put
                                ; both mouse ISRs on a private stack and 8.5
                                ; the ROM's int 08h chain, so what lands on a
                                ; task stack is that task's own call chain and
                                ; nothing arriving from outside it. The margin
                                ; used to be covering variance that no longer
                                ; exists.
                                ;
                                ; It is also GUARDED, which two earlier
                                ; readings of this got wrong in both
                                ; directions: SPEC.md 8.7's sch_stkbase holds
                                ; STK0_BOT at slot 0, sched_init seeds it with
                                ; SCH_MAGIC, and sch_switch compares it on
                                ; EVERY switch like every other slot's - so an
                                ; overrun here reaches sch_stkdie rather than
                                ; going quiet. tests/stk0water.py found that by
                                ; dying the moment its fill reached the magic
                                ; word.
                                ;
                                ; Guard 3 below refuses anything under 512, so
                                ; this is the floor the design allows and the
                                ; next 256 would need that guard revisited
                                ; rather than just a probe.
                                ; It is a CONSTANT now: it used to be "whatever
                                ; is left between .lowbss and the kernel", so
                                ; every byte saved anywhere below simply made
                                ; this bigger and freed nothing at all

; the file manager's per-window view cache (SPEC.md 2.3/22.1) - a heap claim
; per open Disk window now, not four pinned 4KB slots reserved from boot.
; What it buys is unchanged: a background file-manager window paints from
; memory, so wm_paint_all (no clip rect, on every window move) costs no
; floppy I/O. What changed is that a machine with no Disk window open pays
; nothing for it, and the Task Manager can bill the 3KB to the window.
VIEW_SLOTS  equ 4               ; max Disk windows = the kind's KD_CAP
%ifndef KERN_SMALL
VIEW_KB     equ 1               ; kern_big/kern_mega: the FLOOR of a listing
                                ; claim sized to its folder (SPEC.md 22.6.4) -
                                ; 1KB holds 32 entries, which is every folder
                                ; on every shipped disk. kern_small's fixed
                                ; cache, below, is unchanged
%else
VIEW_KB     equ 2               ; each cache: 1,536 bytes of entries and 64 of
%endif
                                ; ...(kern_small's, the paragraph above)
                                ; reference bytes - 1,600 of 2,048, for the
                                ; SIXTY-FOUR entries SPEC.md 19 lists now. It
                                ; was 832 of 1,024 at 32 entries, and 3KB
                                ; of entries and ICONS, and SPEC.md 25.9 put
                                ; the bodies in one machine-wide store: the
                                ; window carries a BYTE an entry where it
                                ; carried 64, so three windows open now cost
                                ; less heap than one did
; --- the derived ladder -------------------------------------------------------
; Every base below is the one before it plus the MEASURED size of what it
; holds. KIMG_PARA and LOW_PARA forward-reference the section sizes at the end
; of this file, which is legal because a segment VALUE never changes an
; instruction's length - `mov ax, imm16` is `mov ax, imm16` whatever the
; immediate turns out to be, so NASM converges on the second pass.
; The image rounds to the PARAGRAPH (kernel size pass 19), and the two rungs
; above it - the FAT window and LOW_SEG, whose first 512 bytes are dsk_secbuf -
; therefore start wherever the image happens to end. That is safe because
; what int 13h refuses is a transfer that STRADDLES a 64KB physical page
; (error 09h), and a 512-byte base is only one way to rule that out: the way
; for a base nobody knows until run time, such as a heap claim (guard 6 keeps
; HEAP_SEG and every claim on it). These two bases are ASSEMBLY-TIME
; CONSTANTS, so guard 6 proves the stronger fact directly - neither window
; crosses a page - and the 0-511-byte pad a 512-byte image rung carried is
; gone, with KERNEL_SEG where it always was and no ABI moved (ABI-BREAK-LIST
; L1's saving, without its flag day: docs/plans/completed/ksp19/l1.md). It used to round
; to 512, and before THAT every base in the map was a round constant like
; 0x0300 or 0x2A00 and nothing said why that mattered. kern_mega still rounds
; to 512: its ladder is unpacked, so the heap base above it would otherwise
; lose guard 6's alignment (docs/plans/completed/ksp19/l1.md).
%ifdef KERN_MEGA
KIMG_PARA   equ ((KTEXT_SIZE + KBSS_SIZE + 511) / 512) * 32   ; image + scratch,
                                ; still to 512 on kern_mega: its ladder is not
                                ; packed (LADDER_PACK), so the rungs above the
                                ; image - and HEAP_SEG, which guard 6 holds to
                                ; 512 - inherit this rounding. A 128-byte
                                ; granule here broke guard 6 the first time
                                ; .bss moved by a non-multiple of 512 (the
                                ; drvtab merge, kernel size pass 19)
%else
KIMG_PARA   equ (KTEXT_SIZE + KBSS_SIZE + 15) / 16           ; image + scratch,
                                ; to the PARAGRAPH (kernel size pass 19)
%endif
%ifdef ROM_COLD
%ifdef COLD_SLIDE
; THE VGA RUNG (docs/plans/MOVABLE-COLD-PLAN.md 2): `.vga`, the code only a
; VGA or an EGA runs, between LOW and `.cold`. It is INSIDE KERNEL_SEG's 64KB
; window - its labels are KERNEL_SEG offsets (vstart) - so `.text` reaches it
; with plain near calls and its data is DS-near, exactly as if it were still
; in `.text`. On a machine with neither card kmain_o slides `.cold` down over
; it (cfx_slide) and the heap floor falls by the rung; on a machine with
; either, nothing moves at all. The window guard is at `vga_end`.
VGA_RAM     equ LOW_SEG + LOW_PARA
VGA_VSTART  equ (VGA_RAM - KERNEL_SEG) * 16
VGA_START   equ BOOT2_PAD + VGA_VSTART   ; in the file, after the zero gap
%ifdef LADDER_PACK
VGA_PARA    equ (VGA_SIZE + 15) / 16      ; to the paragraph (MOVABLE-COLD-PLAN 5)
%else
VGA_PARA    equ ((VGA_SIZE + 511) / 512) * 32 ; ...or a rung like the others
%endif
COLD_RAM    equ VGA_RAM + VGA_PARA
%else
COLD_RAM    equ LOW_SEG + LOW_PARA      ; ROM_COLD: the cold rung sits UNDER
                                ; `.vgabuf`, so a machine whose `.cold` is in
                                ; ROM drops the heap floor straight onto it
                                ; (docs/plans/ROM-PLAN.md 3.4.2). The file
                                ; follows: `.cold` is read after the zero gap
                                ; the FAT window and `.lowbss` leave, which
                                ; LZ4 packs to nothing
%endif
%else
COLD_RAM    equ KERNEL_SEG + KIMG_PARA
%endif
%ifdef KERN_BIG
%ifdef KERN_KNOB
HMA_COLD_AT equ 0x4000          ; A KNOB KERNEL's `.cold` is bigger by its knob
                                ; (BAND=1 alone is +1,278), and against 0x6000
                                ; a BOOTPROF+MOUDIAG pair ran 56 bytes past
                                ; FFFF, so COLDHMA.SYS could not be built and
                                ; neither could any disk that carries it. 8KB
                                ; lower is ~8.4KB of headroom; what it costs is
                                ; the pool, 16,368 bytes - the three drivers
                                ; still fit and SOUND.DRV's double buffer takes
                                ; its heap fallback. Nobody ships one, and
                                ; tools/os88rom.py reads this line for a
                                ; variant carrying KERN_KNOB
%else
HMA_COLD_AT equ 0x6000          ; kern_big's `.cold` starts at this OFFSET, in
                                ; RAM, in ROM and in the HMA alike - because in
                                ; the HMA it is the top of FFFF:0010-FFFF, and
                                ; what sits UNDER it there is the drivers
                                ; (docs/plans/HMA-PLAN.md 5). A driver in the
                                ; HMA runs at a segment of F200-F7FF; above
                                ; `.cold`, every segment would be FBxx-FFxx,
                                ; which is the heap's owner TAGS, and a claim
                                ; such a driver made would read as purgeable.
                                ; So it is a BUDGET: everything from here to
                                ; FFFF is `.cold` plus COLDHMA.SYS's tail, and
                                ; tools/os88rom.py refuses a pair that does not
                                ; fit. Lowering it gives the drivers' room to
                                ; `.cold`; no encoding depends on it
%endif
%ifdef KERN_MEGA
COLD_VSTART equ 0x80            ; kern_mega's `.cold` is never cut into a ROM
                                ; or an HMA image (KERN-MEGA-PLAN 10.3 item
                                ; 35), so HMA_COLD_AT's budget is not its own:
                                ; from 0x80 it may reach 65,152 bytes before
                                ; the FF00 guard, where 0x4000 stopped it at
                                ; 48,896 (KERN-MEGA-SEGMENTS-PLAN W4, KERN-MEGA-
                                ; PLAN 14.45). NOT 0x10, which the plan named:
                                ; COLD_SEG is a GDT SELECTOR here (the identity
                                ; entry mega_enter makes code), so it is a
                                ; multiple of 8 paragraphs - mega.inc's guard -
                                ; and COLD_RAM less 8 is the slack above task
                                ; 0's stack, at the top of the LOW rung, where
                                ; no claim can start
%else
COLD_VSTART equ HMA_COLD_AT
%endif
%else
COLD_VSTART equ 0x10            ; kern_small has no HMA: the sixteen bytes
%endif                          ; under it are the ROM's header
COLD_HOME   equ COLD_RAM - COLD_VSTART / 16
%ifdef COLD_CS                  ; THE TOOLS' HOOK, and nothing else's: every
COLD_SEG    equ COLD_CS         ; word that moves when this does is a word that
%else                           ; names `.cold`'s segment, so assembling twice
COLD_SEG    equ COLD_HOME       ; at two values and diffing finds them all.
%endif                          ; tools/os88cfx.py (the kernel's own list,
                                ; MOVABLE-COLD-PLAN 4), os88rom.py and
                                ; os88romfix.py all do. It was spliced into a
                                ; temporary copy of this file; written here it
                                ; costs nothing and needs no copy of kernel/
                                ; ^ the segment `.cold` EXECUTES in, baked as
                                ; its RAM rung LESS COLD_VSTART, because the
                                ; section's offsets start there (`vstart=`
                                ; below): COLD_SEG:COLD_VSTART is COLD_RAM:0000,
                                ; the same byte. It is what lets the one
                                ; segment that reaches above 1MB run it -
                                ; FFFF:x is linear 0xFFFF0 + x, so offsets from
                                ; 0x10 are the HMA and FFFF:0000-000F is the
                                ; BIOS's own ROM (docs/plans/HMA-PLAN.md) - and
                                ; it costs no byte: no `.cold` encoding depends
                                ; on where its offsets start. A ROM_COLD kernel that
                                ; finds its `.cold` in ROM or in the HMA has
                                ; every far reference to it re-pointed (ROM-
                                ; PLAN 3.4.3), and [api_coldseg] is then the
                                ; one place that says which it is.
                                ; COLD_HOME is the same number under a name
                                ; tools/os88romfix.py never moves: a compare
                                ; of [api_coldseg] against it asks "is `.cold`
                                ; still where it was built?", and writing it
                                ; as COLD_SEG would make `.cold` name its own
                                ; segment.
                                ; Below: cold code (SPEC.md 2.6): resident
                                ; for the whole session, but in a segment of
                                ; its own, so none of it counts against the
                                ; kernel's 64KB window. Same contract as the
                                ; boot overlay - CS here, DS still KERNEL_SEG -
                                ; and it rides the same contiguous boot read,
                                ; which is why it sits between the image and
                                ; the FAT window rather than above the stacks:
                                ; anywhere else would need the loader to skip
                                ; over .lowbss, which is nobits and not in the
                                ; file at all
%ifdef LADDER_PACK
COLD_PARA   equ (COLD_SIZE + 15) / 16   ; to the paragraph (MOVABLE-COLD-PLAN 5)
%else
COLD_PARA   equ ((COLD_SIZE + 511) / 512) * 32
%endif
%ifdef ROM_COLD
; ...and the HIGH BYTE alone says where `.cold` runs: COLD_HOME's, the ROM's
; (ROM_COLDSEG) and the HMA's (FF) are three different bytes, which is what
; hbm_ptrfix_set already stores and what lets mem_floor_ax and osapi_sys_kb
; ask a byte compare - a byte shorter than the word's (kernel size pass 12)
COLD_HOME_HI equ (COLD_HOME >> 8) & 0xFF
%if COLD_HOME_HI == 0xFF || COLD_HOME_HI == ((ROM_COLDSEG >> 8) & 0xFF)
  %error "COLD_HOME's high byte is the ROM's or the HMA's: [api_coldseg + 1] no longer says where `.cold` runs"
%endif
FAT_SEG     equ KERNEL_SEG + KIMG_PARA ; mount-time FAT snapshot
%else
FAT_SEG     equ COLD_RAM + COLD_PARA   ; mount-time FAT snapshot
%endif
                                ; (SPEC.md 2.1/18), reached via ES ONLY,
                                ; never DS; dsk_next_clus is the one reader
LOW_SEG     equ FAT_SEG + FAT_PARA    ; .lowbss (task stacks + disk buffers)
                                ; and, on top of it, task 0's own stack
%ifdef LADDER_PACK
LOW_PARA    equ (KLOW_SIZE + STK0_SIZE + 15) / 16 ; LOW_SEG is aligned and its
                                ; TOP need not be: only COLD_RAM sits on it
%else
LOW_PARA    equ ((KLOW_SIZE + STK0_SIZE + 511) / 512) * 32
%endif
STK0_TOP    equ KLOW_SIZE + STK0_SIZE - 2   ; task 0's stack top, growing down
STK0_BOT    equ KLOW_SIZE       ; ...and the floor it grows down ONTO, which is
                                ; the top of .lowbss - the other tasks' slices,
                                ; the glyph table and the disk buffers. Slot 0
                                ; of sch_stkbase holds this address, sched_init
                                ; seeds SCH_MAGIC here on every build, and
                                ; sch_switch checks it on every switch like
                                ; any other slot's (SPEC.md 8.6.1), so an
                                ; overrun reaches sch_stkdie rather than
                                ; going quiet; guard 3 proves the two cannot
                                ; meet
%ifdef ROM_COLD
%ifdef KERN_MEGA
MEGA_RAM    equ COLD_RAM + COLD_PARA ; kern_mega's OWN SEGMENT, `.mega`: the
                                ; rung over `.cold`'s, copied above 1MB with
                                ; it at the switch and given back to the heap
                                ; with it (docs/plans/completed/KERN-MEGA-SEGMENTS-PLAN.md
                                ; 3.3). In the file it is the section after
                                ; `.cold`, so stage 2's one read lands it here
MEGA_PARA   equ ((MEGA_SCR_OFF + MPS_SIZE + 511) / 512) * 32 ; ...with the
                                ; park's scratch on its tail (megados.inc)
VGABUF_RAM  equ MEGA_RAM + MEGA_PARA ; THE PLANAR DECODER'S BUFFERS
%else
VGABUF_RAM  equ COLD_RAM + COLD_PARA ; THE PLANAR DECODER'S BUFFERS
%endif
%else
VGABUF_RAM  equ LOW_SEG + LOW_PARA   ; THE PLANAR DECODER'S BUFFERS
%endif
VGABUF_SEG  equ VGABUF_RAM
                                ; ^ the RUNG and, as baked, the segment the
                                ; decoder loads (vga12.inc, one instruction).
                                ; A machine whose `.cold` the ROM adopted has
                                ; that one word re-pointed at COLD_RAM - the
                                ; bottom of the dead cold rung - so the heap
                                ; floor falls past both rungs and the buffers
                                ; stay below it (docs/plans/ROM-PLAN.md 3.4.2).
                                ; Below, the rung: SPEC.md 5.4.1.3's
                                ; buffers, in a rung of their own because
                                ; they are the one part of the kernel a
                                ; machine with no VGA has no use for
                                ; (SPEC.md 39.22).
                                ;
                                ; THE TOPMOST RUNG, and that is the whole
                                ; design: `.lowbss` is the last thing under
                                ; the heap, so a byte that leaves it lowers
                                ; the heap FLOOR directly - there is nothing
                                ; above it to relocate. mem_init seeds
                                ; [mem_base] under this rung when
                                ; [vid_avail] & VID_A_VGA is clear, which is
                                ; a conditional and not a ladder that slides:
                                ; the floor was ALREADY a runtime word and
                                ; HEAP_SEG is only what it is seeded with.
                                ;
                                ; NOT A HEAP CLAIM, which was the first shape
                                ; proposed and the wrong one. These bytes ARE
                                ; system memory; a claim would make SPEC.md
                                ; 28's RAM view call them a program's, spend
                                ; one of MEM_MAX's 32 records, and buy a
                                ; refusal path that cannot fire - the claim
                                ; would be made at boot, so the only machine
                                ; that could miss is one with under 1KB of
                                ; heap, which is a machine that does not run.
%ifdef LADDER_PACK
 %ifdef GFX_PLANE
VGABUF_PARA equ (KVGABUF_SIZE + 15) / 16 ; to the paragraph: the floor rounds
 %else                          ; itself up now (MOVABLE-COLD-PLAN 5)
VGABUF_PARA equ 0
 %endif
%elifdef GFX_PLANE
VGABUF_PARA equ 32              ; 512 bytes, and A MULTIPLE OF 32
                                ; PARAGRAPHS on purpose: the mono floor is
                                ; HEAP_SEG - VGABUF_PARA, so 32-alignment
                                ; holds in BOTH cases by construction and
                                ; guard 6 keeps proving it. Guard 2d checks
                                ; the multiple rather than trusting this
                                ; comment, and checks the buffers fit.
%else
VGABUF_PARA equ 0               ; NO PLANAR DECODER, NO RUNG. GFX_PLANE is
                                ; kern_big's (SPEC.md 5.4.1.3), so kern_small
                                ; and every NOPLANE build declare nothing here
                                ; and must not pay 1,024 bytes of footprint
                                ; for an empty reservation. Zero is a multiple
                                ; of 32, so guard 2d still passes and
                                ; mem_init's conditional folds to nothing.
%endif
%ifdef LADDER_PACK
KERN_END    equ ((VGABUF_RAM + VGABUF_PARA + 31) / 32) * 32 ; ...and there the
                                ; kernel stops, on the ONE rounding the top of
                                ; the ladder still has (MOVABLE-COLD-PLAN 5)
%else
KERN_END    equ VGABUF_RAM + VGABUF_PARA   ; ...and there the kernel stops
%endif
KERN_SIZE   equ (KERN_END - KERNEL_SEG) * 16   ; what KERN_BUDGET measures
%ifdef KERN_MEGA
MEGA_RESIDENT equ KERN_SIZE - (COLD_PARA + MEGA_PARA) * 16 ; ...and on
                                ; kern_mega what it measures INSTEAD: the
                                ; conventional memory the kernel holds once
                                ; `.cold` and `.mega` are above 1MB and their
                                ; two rungs are heap (rule 4, guard 1). The
                                ; VGABUF rung stays, above the hole they leave
%endif

HEAP_SEG    equ KERN_END        ; the claim heap (SPEC.md 50) starts where
                                ; the kernel ACTUALLY ends, not where a
                                ; budget said it might, and runs to whatever
                                ; int 12h reports. Package regions and data
                                ; claims share it from opposite ends
                                ; (SPEC.md 50.3); nothing up here has a fixed
                                ; address any more

; BLOB_SEG_AT - where the boot sectors read stage 2's blob, and so where it runs
; for the whole boot (SPEC.md 2.9.5). The heap floor, PLUS a lift on a ROM_COLD
; kernel (docs/plans/ROM-PLAN.md 3.4): the packed kernel's tail is read in
; whole sectors from a sector-aligned R, so the read ends up to KZ_MARGIN + 1,022
; bytes past the image - and ROM_COLD makes `.cold`, which IS in the file, the
; top rung, where `.lowbss` (which is not) used to sit between the image's end
; and the blob and soak that overshoot up. Measured on the first build: 512
; bytes into stage 2, which ran its own expanded tail and died at 0000:0068.
; THREE SECTORS, so the blob stays 512-aligned (it is a read target). Nothing
; is lost: mem_init raises [mem_base] over the blob wherever [spl_fseg] says it
; is, and mem_unblob drops the floor back under it, lift and all. The guard
; below `kz_all` proves the read clears it on every build.
; ...AND ON A KERNEL WITH A `.boot3` THE LIFT IS DERIVED (SPEC.md 2.9.15.3,
; BOOT3-PLAN 3.3), because that section is the file's last and lands under the
; blob: every term in bytes of linear address, the result in paragraphs, and
; the larger of three - the floor of 96 (what every kernel had, so a `.boot3`
; that fits under it moves nothing), the read's end (the section's end plus
; KZ_MARGIN plus R's sector rounding and the tail's own, 511 each, rounded to a
; sector because the blob is a read target) and the nobits scratch's end.
; HEAP_SEG is already a multiple of 32 paragraphs. `%if` cannot choose on a
; forward reference, so the max is arithmetic: a relational operator is 0 or 1
; in an ordinary NASM expression. BLOB_SEG_AT reaches the code only as an
; immediate (DSK_HCYLSEG, B2CALL), whose size does not depend on its value, so
; the forward reference creates no size cycle. boot2.asm's KZIP guard stays the
; EXACT check - a last block that GROWS adds to R past this bound
KZ_MARGIN_K equ 64              ; boot2.asm's KZ_MARGIN (boot3.inc's guard)
B3_END      equ B3_RAM * 16 + B3_EXT + B3_RES ; (B3_EXT: `.boot3` and
B3_LIFT_RD  equ ((B3_RAM * 16 + B3_EXT + KZ_MARGIN_K + 1022 + 511) & ~511) / 16 - HEAP_SEG
                                ; `.boot3m` after it, boot3.inc)
B3_LIFT_RS  equ ((B3_END + 511) & ~511) / 16 - HEAP_SEG
; ...AND STAGE 2'S DMA BOUNCE (SPEC.md 2.9.13.7): a run the 64KB page would cut
; is read whole to that page's start P and copied down, so up to B2_BMAXSEC
; sectors from the HIGHEST page boundary the read crosses are written - past
; the read's own end when the last page falls near it. The blob may not be
; there. This term is that bounce's end, from the same estimate of the read's
; end as B3_LIFT_RD and only when the read crosses a page at all; it is 0 on
; kern_big, kern_emu and kern_small at this build (their bounce, if any, ends
; far inside the read) and lifts kern_mega's blob, whose read ends 14,848
; bytes past 0x20000 - inside MEGA_BOOT_KB. boot2.asm's guard is the exact
; check, on the read's real numbers.
B2_BMAXSEC  equ 36              ; the longest run read_run can make: the
                                ; largest CYLINDER a system disk is built in,
                                ; 1.44MB's 18 x 2 (bound 1). t_canary holds
                                ; every shipped disk's BPB to it
B3_RD_END   equ (B3_RAM * 16 + B3_EXT + KZ_MARGIN_K + 1022 + 511) & ~511
B3_PG_HI    equ ((B3_RD_END - 1) >> 16) << 16
B3_LIFT_BN  equ ((B3_PG_HI + B2_BMAXSEC * 512) / 16 - HEAP_SEG) * (B3_PG_HI > KERNEL_SEG * 16)
B3_LIFT_F   equ 96 + (B3_LIFT_RD - 96) * (B3_LIFT_RD > 96)
B3_LIFT_F2  equ B3_LIFT_F + (B3_LIFT_BN - B3_LIFT_F) * (B3_LIFT_BN > B3_LIFT_F)
B3_LIFT_0   equ B3_LIFT_F2 + (B3_LIFT_RS - B3_LIFT_F2) * (B3_LIFT_RS > B3_LIFT_F2)
; ...AND OFF THE 64KB DMA PAGE (BOOT3-PLAN 3.3's page term, wave 4). Stage 1
; bounds every run at the destination's page (boot.asm's second bound), so a
; blob that straddles one costs an int 13h call BEFORE THE BAR for nothing: a
; 7-sector blob at kern_small's 0xF800 was read 4 + 2 + 1 where 6 + 1 does it
; (tests/unit/t_blobruns.py, which walks that bound). So when
; [blob, blob + BOOT2_PAD) would cross a page, the lift rounds the blob UP to
; it - at most BOOT2_PAD of boot RAM, 0 resident, and only on the kernel
; whose blob lands there: kern_small at this build (0xF800 -> 0x10000, guard
; 5's 128KB headroom ~2KB less); kern_big's, kern_emu's and kern_mega's
; blobs cross no page and this term is 0 there
B3_BLOB0    equ (HEAP_SEG + B3_LIFT_0) * 16
B3_PGX      equ ((B3_BLOB0 >> 16) != ((B3_BLOB0 + BOOT2_PAD - 1) >> 16))
BLOB_LIFT   equ B3_LIFT_0 + ((((B3_BLOB0 + 0xFFFF) >> 16) << 12) - HEAP_SEG - B3_LIFT_0) * B3_PGX
BLOB_SEG_AT equ HEAP_SEG + BLOB_LIFT


; --- CPU tiers and memory above 1MB (SPEC.md 41) -----------------------------
; None of this exists on tier 0, which is the target machine: an 8088 has no
; A20 line, nothing above linear 0x0FFFFF, and every routine keyed off these
; constants returns having touched no port. The tier is INFORMATION, not
; permission - kernel code branches on the verified feature bits and packages
; branch on the KB figure from osapi_xmem_caps (SPEC.md 41.1/41.8).
CPU_8086    equ 0               ; tier 0: 8086/8088. No A20, no HMA, no store.
                                ; The default [cpu_tier] and the fallback.
CPU_286     equ 1               ; tier 1: A20 gate + HMA, int 15h AH=88h
                                ; sizing and AH=87h block move (SPEC.md 41.5)
CPU_386     equ 2               ; tier 2: all of tier 1, plus unreal mode -
                                ; a 4GB data limit on FS/GS (SPEC.md 41.4)
XM_MAX_BLKS equ 8               ; the pool's fixed block table, entries: a
                                ; bulk store for a handful of large claims,
                                ; not a malloc (SPEC.md 41.5). It is here and
                                ; not only in the overlay because BOTH builds'
                                ; xm_caps report it as the free-entry count -
                                ; a table with nothing in it, above a pool
                                ; with nothing in it
;
; HMA_SEG, HMA_MIN_OFF, HMA_BYTES and XM_HMA_KB LIVED HERE AND ARE THE
; OVERLAY'S NOW (SPEC.md 41.12, drivers/xmem/xmem.asm). The kernel does not
; open the A20 gate, claim the HMA or size the pool any more, so it has no use
; for the addresses of a window it cannot reach - and a constant mirrored in
; two files that only one of them reads is the shape that drifts. What the
; kernel keeps is the TIER above, which is a fact about the CPU that ten
; readers across the tree branch on and which has nothing to do with the
; store.

; =============================================================================
; Section layout (SPEC.md 2.1) - declared here, once, with attributes; every
; module afterwards switches with a bare `section .text` / `.bss` / `.lowbss`.
; NASM's -f bin resolves the attributes at layout time, so a forward reference
; to .text below is fine.
;
;   .text     the kernel image, org 0, KERNEL_SEG. ALL of it: there is no
;             .fartext any more. Cold modules used to be copied down to a
;             second segment below the kernel to buy window space, and the
;             reserve that mechanism needed was 10,752 bytes of low memory for
;             a 5,455-byte blob - so it cost more RAM than it saved the moment
;             the kernel stopped being the thing that was short (SPEC.md 33).
;   .bss      kernel scratch, KERNEL_SEG, vfollows=.text.
;   .lowbss   task stacks and the disk buffers, in LOW_SEG (SPEC.md 2.1) -
;             above the kernel image now, not below it. vstart=0, addressed
;             through SS or ES, never DS.
; =============================================================================
; --- STAGE 2, THE LOADER (SPEC.md 2.9) ---------------------------------------
; The first BOOT2_SECS sectors of KERNEL.SYS are not the kernel at all: they
; are the rest of the boot loader, which the 512-byte sector reads to a scratch
; segment and jumps to. Everything the sector cannot afford lives here - the
; int 1Eh parameter table, read_run's four bounds, the 286 head-cross gate,
; SPEC.md 18.93.1's canary and its shorten-and-reload.
;
; It is at file offset 0 because it must be aboard FIRST and the sector reads
; forward from the file's first sector; `.text` therefore starts at BOOT2_PAD
; and every file offset below it is shifted by the same amount. THE MEMORY
; LADDER IS NOT: KIMG_PARA and everything under it are computed from section
; SIZES, and stage 2 reads the kernel's remainder to KERNEL_SEG:0000, so
; `cold_entry` lands where it always did.
;
; ITS SIZE IS A RUNG, not a measurement: the boot sector has to know how many
; sectors to read before anything has told it, so the number is a constant
; both ends share and an assertion at the bottom of this file is what keeps
; them honest. (SPL_RESIDENT used to be the same kind of constant; since the
; big review's boot-4 it is derived at the foot of this file.)
; THE BLOB IS ONE SECTION (SPEC.md 2.9.14). `.boot2` is the loader, the loading
; screen AND the boot overlay's blob half - every boot-only body that has to
; outlive drv_boot's first mount. The overlay used to be a section of its own
; at a hand-set `OVL_AT` inside the blob, with the same segment, the same
; lifetime, the same read and the same checksum as the loader: the only thing
; the split did was hold 359 bytes idle below it while the half above it ran
; out. One section is one pool, measured against one guard at the foot of this
; file, and stage 2's entry stays at offset 0 because the jump to boot2_entry
; that splash.inc already needed is emitted where the section is declared.
;
; ONE RUNG, hand-set and asserted at the foot of this file: BOOT2_SECS is how
; long the blob is. Stage 1 has to know it before anything has told it, and
; the Makefile reads it out of this file with one `sed` so the two cannot
; disagree.
; THERE WAS ONE BLOB LENGTH, AND UNTIL boot-10 THAT IS WHAT KSIG_OFF RESTED ON.
; `BOOT2_SECS_STARS equ 9` stood here, with a second `sed` in the Makefile to
; find it, because SPLSTARS' twinkle wanted 4,193 bytes of a 4,096-byte blob -
; over by 97, WHEREVER OVL_AT fell, so moving the split alone could not pay for
; it (SPEC.md 15.3.8.5). The splash's own size pass took that arm's `.boot2`
; from 2,768 to 2,568 and the blob to 3,993, and the sector went back.
;
; WHAT IT WAS COSTING WAS NOT THE SECTOR. The boot canary (SPEC.md 18.93.1) is
; a word at a fixed MEMORY offset whose FILE sector has to cross a head on
; every shipped geometry, and the file sector is this constant further in - so
; an offset legal for a 4,096-byte blob and an offset legal for a 4,608-byte
; one had to be the SAME offset. That intersection is four sectors wide and
; all four sit at the top of `.text`; the single-length band is seven wide and
; reaches memory 6,656. A second blob length pinned the canary to the part of
; `.text` a size pass eats first, which is how it came to have thirty bytes of
; headroom left. The other end of this is no longer a Makefile constant:
; since the big review's boot-10 (2026-11-08) tools/os88ksig.py CHOOSES
; KSIG_OFF per build arm into $(BUILD)/ksig.inc, walking the runs stage 2 cuts
; on that arm's own system disks (the Makefile's KSIGGEOM) at the blob length
; that arm HAS, and fails the build if no sector crosses a head on all of them.
; The whole blob is freed before the desktop, so its length is no term of
; KERN_BUDGET. kern_small's is BOOT2_SMALLSEC shorter and a knob's BOOT2_KNOBSEC
; longer, and the canary's FILE sector is whatever each arm's band gives: at
; the 2026-11-08 build 57 on kern_big, kern_emu, kern_mega and a knob, 33 on
; kern_small (KSIG_OFF 22528, 22016, 22016, 22016 and 11264). The paragraphs
; below that move KSIG_OFF by hand are the history of that constant.
; ELEVEN since SPEC.md 26.10.5: the eleventh is AUTOSTART's walk, which was
; CTRL.DRV's and cost a machine with an empty \AUTOSTRT 1.2 s of module load on
; every boot. It is free for stage 1 on every geometry and costs stage 2 one
; int 13h on 720KB (213 ms measured, tests/unit/t_blobruns.py's 720 row), and
; KSIG_OFF moved one memory sector down again (5632 -> 5120), file sector 21.
; TEN since SPEC.md 6.0.1: the tenth sector is `.boot2`'s, for the timed font
; pick (font_init in the blob on both kernels, then - BOOT3-PLAN wave 1 - in
; `.boot3`, the sector left as slack, and since BOOT3-PLAN 16.16 in the blob
; again, inside wave 4's seven sectors), and KSIG_OFF moved one memory
; sector down with it (6144 -> 5632) so the FILE sector is still 21. It sits
; inside the same int 13h run on all four geometries (tests/unit/t_blobruns.py).
; ELEVEN ON A KNOB BUILD (SPEC.md 2.5.3.3): a knob kernel ships nowhere, so its
; blob may grow where a shipped one may not - the extra sector is overlay room
; for diagnostics (BOOTMARK=1's MARKW sites) that SPEC.md 39.28's 'VC' key left
; 9 bytes short. The literal stays FIRST on the line: the Makefile, os88layout,
; t_blobruns and kzboot all read the shipped figure off it, and the Makefile
; adds the knob's sector in the same block that defines KERN_KNOB, so the two
; cannot disagree. KSIG_OFF used to be derived from the total there by hand;
; os88ksig.py now chooses it for whichever length the arm has (see above).
; ...AND ELEVEN ON kern_emu (SPEC.md 9.11.2.1), for the knob's reason one step
; along: it is a shipped kernel, but only an emulator boots it - its probe is
; 386 code - so its stage 1 reading one sector more costs no period machine
; anything. What it buys is vmm_boot_x in the blob instead of resident `.cold`.
; The Makefile adds the sector for KERN_EMU in the same block as for a knob.
; TWELVE since kernel size pass 13 (docs/plans/completed/ksp13/dispsw.md): the
; twelfth is the boot's copy of the adapter switch and the Dock setting's
; apply, which are CTRL.DRV's at run time (KSW_SECT) - drv_boot and kmain_o
; are the one caller they have outside the panel. KSIG_OFF moved one memory
; sector down again (5120 -> 4608), file sector 21; t_blobruns priced the
; sector at no int 13h on any geometry. kern_small has no such copy - no
; drv_boot, no second display - so it STAYS at eleven: BOOT2_SMALLSEC takes
; the sector back off. (Its KSIG_OFF stayed at 5120 then, by a matching hand
; adjustment in the Makefile; os88ksig.py chooses it since boot-10.) The
; literal stays kern_big's.
; THIRTEEN since kernel size pass 14 (docs/plans/completed/ksp14/vesa.md): the
; thirteenth is VESA.DRV's attach (vx_boot_x) and the block of kernel pointers
; it hands over (vx_blk), which were resident `.cold` and `.text` for want of
; blob room - the vmm_boot_x story again. kern_emu's extra sector went with it:
; its blob was a sector longer for vmm_boot_x alone, and both fit thirteen. So
; it is kern_big's length now, and only a knob build takes the extra sector.
; kern_small still has neither, so it stays at ELEVEN (BOOT2_SMALLSEC is two),
; and t_blobruns priced the thirteenth at no int 13h on any geometry - it puts
; stage 2's kernel read on 360KB and 720KB back to the eleven calls its
; ratchet names, from the twelve the base had grown to.
; ...and kern_emu took its extra sector BACK in the same pass (ksp14/reach.md:
; vid_apply and wm_refit's callees moved into the blob, and kern_big's
; thirteen hold them with 61 bytes to spare - vmm_boot_x is ~100). The Makefile
; adds it in the knob's block, as before.
; ...and kern_mega takes it on kern_emu's terms (kern_mega size pass 1,
; docs/plans/completed/msp1/megabudget.md): it was a KERN_KNOB build and took
; the knob's sector that way, and since it stopped being one it keeps the
; sector by name - it boots only on a 286 or better, so stage 1 reading one
; sector more costs no period 8088 anything, and its blob is the knob length
; it always was (byte-identical kernel, the Makefile's KERN_MEGA block).
; SEVEN, ON EVERY KERNEL, since BOOT3-PLAN wave 4 (2026-11-08; SPEC.md 2.9.14):
; `.boot2` went back to its original purpose - the loader, the loading
; screen, the first tick's adapter probe and the status line - and every
; other body in it (kmain_o, the boot's adapter switch, xm_boot_x, vx_boot_x,
; vmm_boot_x, the Dock geometry, kern_small's desk grid) moved to `.boot3`,
; KERNEL.SYS's last section, which rides the packed read AFTER the bar is
; up. kern_big's thirteen, kern_emu's and kern_mega's fourteen and
; kern_small's eleven all became seven, and with them BOOT2_SMALLSEC and
; kern_emu's and kern_mega's extra sector went: what is left fits seven on
; all four (tests/blobbodies.txt is the ratchet that keeps it so). Only a
; KNOB build keeps a sector more, for the reason above. The paragraphs above
; are the history of how it grew; tests/unit/t_blobruns.py prices the seven.
%ifdef KERN_KNOB
  %define BOOT2_KNOBSEC 1
%else
  %define BOOT2_KNOBSEC 0
%endif
BOOT2_SECS  equ 7 + BOOT2_KNOBSEC ; sectors stage 1 reads before it jumps - the
                                ; loader, its screen and the blob half of
                                ; the boot overlay, one section to BOOT2_PAD.
                                ; THE TOTAL IS THIS, so
                                ; read those two rather than a number written
                                ; out in prose: this comment used to say
                                ; "NINETEEN: five for the loader, FOURTEEN for
                                ; the overlay. It was THIRTEEN" against a
                                ; constant that is 8, and SPEC.md 2.9.12 and
                                ; 15.3.8.5 still carry the same stale count
                                ; (2.5.3's table is the one that is right).
                                ; Before either, it was 4 with the overlay in
                                ; the image; the disk is unchanged every time,
                                ; the sectors having left there.
                                ;
                                ; What a sector more or less costs, per
                                ; geometry, is tests/unit/t_blobruns.py's
                                ; table, measured off the images - not this
                                ; comment, which argued 18, 19 and 22 here for
                                ; a blob length long since retired

BOOT2_PAD   equ BOOT2_SECS * 512

section .boot2   start=0 vstart=0
; --- `.boot2` OPENS HERE, and that is not a formality (SPEC.md 2.9) ---------
; Stage 1 jumps to STAGE2_SEG:0000, so offset 0 of this section has to be the
; loader's entry. `-f bin` fills a section in the order the assembler MEETS its
; blocks, and the boot overlay's blob half (the `section .boot2` blocks in the
; modules) and splash.inc are both met long before boot2.asm, which is
; %included at the FOOT - so without these three bytes offset 0 is whatever
; label the first of them starts with, and stage 1 lands in the middle of it.
; It did once, with splash.inc: the guest ran off into its own segment with SP
; intact and CS:IP wandering, which is what executing the wrong offset looks
; like from outside. They are at the declaration and not beside the splash's
; %include because since SPEC.md 2.9.14 the overlay's blocks come first.
    jmp boot2_entry
section .vgabuf  nobits vstart=0
section .lowbss  nobits vstart=0
section .bss     nobits vfollows=.text valign=1
section .text    start=BOOT2_PAD vstart=0
section .cold    start=COLD_START vstart=COLD_VSTART
section .boot3   start=B3_START vstart=0 ; the third boot-only home, the
                                ; file's last section on every kernel (SPEC.md
                                ; 2.9.15), which holds the slide's own list
                                ; where there is a slide (MOVABLE-COLD-PLAN 4)
%include "boot3.inc"            ; ...as its FIRST bytes: the head - where it
                                ; is, the slide and its list - opens the
                                ; section here, for `.boot2`'s `jmp
                                ; boot2_entry` reason; the foot is at the foot
section .boot3m  start=B3M_START vstart=0 ; ...the keyboard mouse's
                                ; pointer half after it, a MODULE IMAGE that
                                ; is copied into a claim and never run where
                                ; it lies (SPEC.md 2.8.8, 9.6.7; mouse.inc)
%ifdef B3B_ON                   ; ...and its NOBITS SCRATCH (SPEC.md 2.9.15.1,
section .boot3b  nobits vstart=B3B_AT ; BOOT3-PLAN wave 2): SYSTEM.CFG's file
%endif                          ; buffer, ovc_buf, past `.boot3m`'s last byte
                                ; on the next LINEAR 512-byte boundary (it is
                                ; a disk-read destination) - B3_SEG-relative,
                                ; because its readers are `.boot3` bodies that
                                ; reach it through CS (boot3.inc)
%ifdef COLD_SLIDE
section .vga     start=VGA_START vstart=VGA_VSTART ; ...and the VGA rung (2)
%endif
%ifdef KERN_MEGA                ; kern_mega's own segment: protected-mode code
section .mega    start=MEGA_START vstart=0 ; under MEGA_SEL_CODE and nothing
%endif                          ; else (KERN-MEGA-SEGMENTS-PLAN 3.1, mega.inc)
; --- .ovl: THE BOOT OVERLAY'S OTHER HALF (SPEC.md 2.5.3) --------------------
; `.boot2` is dead at spl_finish, when mem_unblob gives the blob back. `.ovl` is
; dead EARLIER - at drv_boot's first mount, which is what takes the FAT window
; and the mount-owned buffers above it (SPEC.md 2.1.2). So a body whose every
; caller runs before the mount costs no blob byte at all: it rides the kernel's
; own contiguous read, lands on FAT_SEG, and is forfeit where it lies.
;
; `start=` is a FILE offset - the FAT window's, which is the image rung plus
; the cold rung - so NASM emits the cold rung's padding as zeros and stage 2's
; single read puts this exactly where the ladder says FAT_SEG is. That is
; SPEC.md 2.5's original trick, which 2.5.1 gave up for LIFETIME and not for
; room; the split is what buys the lifetime back for the half that needs it.
OVL_START equ BOOT2_PAD + (FAT_SEG - KERNEL_SEG) * 16
section .ovl    start=OVL_START vstart=0
; --- on-demand kernel modules (SPEC.md 2.8, docs/plans/completed/ONDEMAND-PLAN.md) -----------
; Code that is NOT in KERNEL.SYS at all. Each of these is assembled here, with
; this kernel's data addresses, and then SPLIT OUT of the binary by
; tools/os88mod.py into a file of its own; the kernel loads one into a heap
; claim when the feature is asked for and frees it when the feature is done.
;
; They are `.cold` in every respect that matters - vstart=0, CS of their own,
; DS still KERNEL_SEG, out through the cw_* shims - which is exactly why they
; can leave: cold code was already position-independent at paragraph
; granularity and nothing but the constant in its inbound thunk tied it to
; COLD_SEG. Being part of THIS assembly is the whole trick, and it is what
; keeps a module's view of kernel data from being a second opinion.
;
; They are LAST in the file and unpadded, so truncating at MODC_START yields
; byte for byte the kernel.bin that would have been emitted without them.
section .modc    start=MODC_START vstart=0
section .modu    follows=.modc vfollows=.modc align=1 valign=1
                                ; ...CTRL.DRV's SECOND half, the panel's UI,
                                ; straight after the first in the file and in
                                ; the address space (SPEC.md 2.8.7). `.modc`
                                ; is the header and the SETTINGS CORE - what a
                                ; desktop gesture needs to write SYSTEM.CFG -
                                ; so MOD_SETS reads the file's first MODS_SIZE
                                ; bytes and stops. `.modu` may name anything
                                ; in `.modc`; `.modc` may name NOTHING in
                                ; `.modu` (tools/os88ovlchk.py), because on a
                                ; core-only load it is not there
%ifdef MODC_KEEP
section .modcb   nobits vstart=MODC_IMG ; CTRL.DRV's own scratch: the
                                ; SYSTEM.CFG writer's file buffer (driver.inc,
                                ; CFG_DATA cpc), at the image's end and NOT
                                ; vfollows: the image ENDS in zeros of this
                                ; section's length (MODB_TAIL, far below), so
                                ; its end is past them (MODULE-SELFCONTAIN-PLAN
                                ; 3.5)
%endif
section .modf    start=MODF_START vstart=0
section .modl    start=MODL_START vstart=0
%ifdef KERN_BIG
section .modh    start=MODH_START vstart=0
section .modhb   nobits vstart=MODH_IMG ; HIBER.DRV's own scratch: the DOS
                                ; handoff's record copy and the pointer file's
                                ; buffer (hiber.inc)
%endif
%ifdef FCP_MOD
section .modp    start=MODP_START vstart=0
; ...AND ITS OWN BSS (docs/plans/MODULE-SELFCONTAIN-PLAN.md 3.1, 3.5). A
; module's scratch lives in the module's own heap claim rather than in the
; kernel's `.bss`, where it would be resident whether the feature has ever
; been opened or not - and what puts it in the claim is the FILE: each image
; ENDS in zeros exactly as long as its bss (MODB_TAIL, below the module
; sizes), so the directory size is image + bss, mod_need claims that to the
; granule like any other file, and the read itself delivers the zeros on
; every load. The kernel carries no bss figure, no zeroing and no rounding
; argument; the module packs ('CZ', SPEC.md 20.13.5) to a handful of bytes
; for them.
;
; `nobits` with `vstart=` the image's own length, so its labels are the
; offsets of THOSE zeros - the same claim base the image's are, reached by
; `[cs:x]`. Not `vfollows`, which would start it after the zeros instead.
; What may live here is SCRATCH and not PENDING state
; (MODULE-SELFCONTAIN-PLAN 3.4): anything that has to outlive mod_drop - the
; clipboard's own selection - stays in the kernel.
section .modpb   nobits vstart=MODP_IMG
%endif
%ifdef FDLG_MOD
section .modd    start=MODD_START vstart=0
section .moddb   nobits vstart=MODD_IMG ; FDLG.DRV's own scratch: one dialog's
                                ; state (fdlg.inc), zeros in the file
                                ; (kernel size pass 13)
%endif
%ifdef DOCK_OPT
section .modk    start=MODK_START vstart=0
%endif
%ifdef KERN_BIG
section .modx    start=MODX_START vstart=0
section .modw    start=MODW_START vstart=0
section .modj    start=MODJ_START vstart=0  ; DESK.DRV (SPEC.md 11.103.10)
section .modwb   nobits vstart=MODW_IMG ; WIN95.DRV's own scratch: one
                                ; title bar's band and caption, the sticky
                                ; menu's last pointer (winmod.inc, kernel size
                                ; pass 12)
section .modn    start=MODN_START vstart=0  ; STIKMENU.DRV (SPEC.md 110.12)
%endif
section .mods    start=MODSER_START vstart=0 ; SERIAL.DRV (SPEC.md 115)
section .modq    start=MODQ_START vstart=0   ; KEYBOARD.DRV (SPEC.md 9.16)
section .modqb   nobits vstart=MODQ_IMG
%ifdef KERN_BIG
section .modv    start=MODV_START vstart=0   ; CPWIDE.DRV (SPEC.md 135.2)
section .modvb   nobits vstart=MODV_IMG ; ...its scratch: the data view's
                                ; name and the working area (cpwide.inc)
section .modg    start=MODG_START vstart=0   ; WALL.DRV (SPEC.md 136)
section .modgb   nobits vstart=MODG_IMG ; ...its tile, planes and file buffer
%endif
%ifdef OS88_FSCKIMG
section .modfs   start=MODFS_START vstart=0 ; FSCHECK.DRV (SPEC.md 118.14)
%endif
section .modmap  start=MODMAP_START vstart=0
section .text

; =============================================================================
; The boot overlay (SPEC.md 2.5): code that runs ONCE, from kmain, and is
; never reachable again.
;
; Its blob half is assembled into `.boot2` - INSIDE THE BLOB (SPEC.md 2.9.6,
; 2.9.14) - in the same section as the loader and the splash, because the blob
; is one segment and every label in it is an offset from [spl_fseg]. Stage 1
; reads the whole blob straight to the heap's floor before it jumps (SPEC.md
; 2.9.5) - nothing copies it - so the overlay is resident from the first
; instruction of the boot and stays until kmain gives the blob back after
; spl_finish. It costs no RAM after that
; at all, and - this is the point - none of it counts against KERN_CODE_MAX.
; Its OTHER half, `.ovl`, is the bodies dead at the first mount (below).
;
; **It used to ride the kernel's own read into the FAT window** and be copied
; out of it into a high heap claim (`ovl_relocate`, `MEM_K_OVL`) before the
; first `disk_mount` could overwrite it. That claim was a 4KB transient at the
; TOP of the heap, which is the one place a transient strands what it leaves
; behind - the freed run sat above drivers that can never move and
; mem_compact packs downward, so it rejoined nothing. Riding the blob instead
; costs the same disk, the same lifetime, and no claim.
;
; NASM emits the gap between the blob's end and BOOT2_PAD as zeros, which is
; why stage 1 can read a flat rung.
;
; The contract, and all of it matters:
;   CS = the blob's segment ([spl_fseg]), DS = KERNEL_SEG, SS = LOW_SEG.
; DS is the kernel's, so every reference to kernel data - [cpu_tier], [xm_kb],
; the eighteen snd_* words - assembles and runs exactly as it did in .text.
; That is what makes this nearly free: nothing to marshal, no es: prefixes,
; nothing rewritten. The price is the mirror image: the overlay may NOT reach
; its own labels through DS. It has no data of its own today; anything added
; needs a cs: override, and NASM will not warn about it.
;
; Calls out of the overlay into resident code must be FAR, so a resident
; routine an overlay entry needs gets a four-byte call/retf shim (ovw_*).
; Calls the other way come through the stubs below, which is what lets every
; routine that moved keep its near `ret` and change in no other way.
; =============================================================================
section .boot2
; THE FIVE SHIMS THAT USED TO BE HERE ARE GONE (SPEC.md 2.6.1, 2.5.2). Each was
; `call <body> / retf` for a body that is ALSO in the blob, in cpudet.inc,
; xmem.inc, desk.inc, snd.inc and clock.inc - four bytes apiece to own a far
; return the body can own itself, which is the deletion 2.6.1 made eighty-four
; times over on the `.cold` side and had never been made here. kmain names each
; body directly now and nothing near-calls any of them, which is what
; os88ovlchk's return-kind and blob-entry rules check.
;
; `ovl_base` went with them; nothing in the tree ever named it.

section .text

; The debug registry's tags (SPEC.md 57). Two ASCII characters, and each one
; is ALSO the first word of the block it names, so a reader can check that the
; offset it followed landed where it meant to.
DBG_TAG_MOUSE equ 0x4F4D          ; 'MO' - SPEC.md 9.4.2
DBG_TAG_DISK  equ 0x4444          ; 'DD' - SPEC.md 18.94
DBG_TAG_CLOCK equ 0x4B43          ; 'CK' - SPEC.md 37.92
DBG_TAG_VIDEO equ 0x4456          ; 'VD' - SPEC.md 57.4
DBG_TAG_FDD   equ 0x4446          ; 'FD' - SPEC.md 57.5
DBG_TAG_BUILD equ 0x4449          ; 'ID' - SPEC.md 57.6
DBG_TAG_BPROF equ 0x5042          ; 'BP' - SPEC.md 15.5, BOOTPROF=1
DBG_TAG_STKD  equ 0x4453          ; 'SD' - docs/plans/completed/STACK-SLOTS-PLAN.md, STKDIAG=1

; =============================================================================
; Fixed entry points
; =============================================================================
cold_entry:
    jmp kmain

    times 0x04 - ($ - $$) db 0
boot_cylrun:                    ; 0060:0004 - THE BOOT SECTOR'S FINDING about
    dw 0                        ; this machine's FDC (SPEC.md 18.93.1): NON-ZERO
                                ; means a transfer run crossed a head and came
                                ; back RIGHT, so dsk_xfer may do the same. The
                                ; loader writes it on that one path and on no
                                ; other, so ZERO - the image's own value - is
                                ; every other case at once: it fell back, it was
                                ; too small to have crossed, it was built
                                ; TRACKRUN=1, the machine is not an XT, or the
                                ; boot sector predates the canary. All of them
                                ; want the cautious answer and all of them get
                                ; it. **Do not turn this back into a compare
                                ; against a volume's spt** - the loader loaded
                                ; from ONE volume and the kernel mounts others.
                                ;
                                ; 0x06..0x07 stay free: the mouse instrument
                                ; used to have a fixed word at 0x0006 and is
                                ; now an entry in the registry at 0x000E (57)
    times 0x08 - ($ - $$) db 0
                                ; 0x08..0x0B ARE FREE AGAIN. `jmp near
                                ; spl_tick` answered here for the boot sector,
                                ; which had to name a kernel symbol and had no
                                ; other way to. Stage 2 draws the splash and
                                ; calls it NEAR, in its own segment, so the
                                ; pinned entry has no caller left (SPEC.md 2.9.4)

    times 0x0C - ($ - $$) db 0
boot_ticks:                     ; 0060:000C - the boot timer (SPEC.md 15.4).
    dw 0xFFFF                   ; The BOOT SECTOR writes the BIOS tick it read
                                ; before it loaded anything; kmain replaces it
                                ; IN PLACE with the elapsed count once the
                                ; first desktop frame is on the glass, and
                                ; nothing can read it in between. 0xFFFF is
                                ; "never stamped" - an image whose boot sector
                                ; predates the timer, which must report
                                ; unknown rather than a plausible wrong
                                ; number. The offset is fixed because the boot
                                ; sector has no other way to name it, exactly
                                ; like the cold entry above and the table below.

    times 0x0E - ($ - $$) db 0
dbg_reg_at:                     ; 0060:000E - THE DEBUG REGISTRY (SPEC.md 57)
    dw dbg_reg                  ; A fixed word for boot_ticks' reason: a TEST
                                ; package has to find kernel state without an
                                ; API slot, and a slot that exists in one
                                ; build and not another is an ABI that depends
                                ; on a knob (SPEC.md 20.8). There was one word
                                ; per instrument until the first paragraph
                                ; filled up at two; this is the indirection
                                ; that stops the third having nowhere to go.

    times 0x10 - ($ - $$) db 0  ; the table must land exactly at 0x0010

; =============================================================================
; os8088 API jump table (SPEC.md 20.3)
;
; Loaded programs FAR-call these absolute offsets, starting at 0x0010. Since
; kernel size pass 4 there are TWO cell sizes (SPEC.md 20.3): a HOT cell -
; one some package calls per frame, per draw or per event - keeps the 8-byte
; OSAPI_SLOT (or the 7-byte OSAPI_XCELL), the fastest segment switch there
; is; every other cell is the 6-byte rare form, `push bp / call api_r<kind> /
; dw target`, which trades ~18 us a call for two bytes. A third shape, the
; INLINE cell (OSAPI_ICELL, below the macros), is a routine that was one
; `mov` and a `ret` with no other caller, and IS that routine - shorter and
; faster than either size. The offsets are therefore NOT 0x0010 + 8n:
; apps/os88api.inc is the address map, and tests/unit/t_api_abi.py decodes
; this table by cell length and checks every published name against it. The order below IS the ABI for as long as it
; stands; renumbering it is a flag day that rebuilds every package in the
; tree (SPEC.md 20.8 rule 4).
;
; Why 8 bytes and a DS switch. Since SPEC.md 20.1 a package lives in its OWN
; segment, so CS and DS are the package's on the way in and must be the
; KERNEL's while kernel code runs. `push cs / pop ds` is the two-byte way to
; say that (the table is .text, so CS is KERNEL_SEG here), and it clobbers no
; register - which matters, because every register in this ABI is an argument
; to something. The cell is exactly:
;
;       push ds / push cs / pop ds / call near target / pop ds / retf
;
; POP and RETF touch no flags, so a routine's CF answer survives the return
; (menu_win_set and inst_pkg_alive contractually preserve the FLAGS word).
;
; Some cells need more than that and reach a shared body below instead -
; two of the shapes (SPEC.md 20.3 lists every one):
;   X  the caller's DS must reach the kernel routine (a package pointer it
;      has to dereference) - the stub puts it in ES
;   N  the caller passes a NUL name at DS:SI while ES:BX is already spoken
;      for by a data buffer - the stub STAGES the name into kernel scratch,
;      the dsk_get_dir idiom of SPEC.md 2.1
; =============================================================================
%ifndef KERN_MEGA
%macro OSAPI_SLOT 1                 ; 8 bytes exactly (a hot cell)
    push ds
    push cs
    pop ds
    call %1
    pop ds
    retf
%endmacro
%else
; kern_mega's hot cell (docs/plans/KERN-MEGA-PLAN.md 2.4): `push cs / pop ds`
; would hand the routine a READ-ONLY DS, and the selector load that replaces
; it is five bytes, which does not fit eight. So the cell calls a per-cell stub
; that loads DS and jumps on - the routine's near `ret` comes back here, and
; BP, every register and FLAGS reach it as the caller left them, exactly as
; the real-mode cell does. The stubs are emitted after the table
; (MEGA_SLOT_STUBS, kernel/mega.inc).
%assign mega_nslot 0
%macro OSAPI_SLOT 1                 ; 8 bytes exactly (a hot cell)
    push ds
    call near mega_sl_%[mega_nslot]
    pop ds
    retf
    nop                             ; never reached: the length is the ABI
    nop
    %xdefine mega_slt_%[mega_nslot] %1
    %assign mega_nslot mega_nslot + 1
%endmacro
%endif

%macro OSAPI_XCELL 1                ; 7 bytes: %1 is a .text routine (hot)
    push bp                         ; 55        the CALLER's, under the frame
    mov bp, %1                      ; BD lo hi
    jmp strict near api_x           ; E9 lo hi
%endmacro

; **A CELL WHOSE ROUTINE IS `.cold` NAMES THE COLD BODY** (SPEC.md 20.3.2).
; It used to name a resident thunk - `foo: call COLD_SEG:foo_x / ret`, six
; bytes of .text - and forty of those thunks were reached by NOTHING but their
; own cell. The door's cold kinds (RCS, RCX, RN - SPEC.md 20.3.4) and the
; NCELL reach the cold body through `api_far` instead, one trampoline that builds COLD_SEG:BP
; on the caller's stack the way drv_pkg_disp builds a driver's far call: the
; body's own `retf` returns through the far frame the `call KERNEL_SEG:
; api_far` pushed. `push` and `retf` touch no flags, so a CF answer still
; survives. No hot cell's routine is `.cold`, so there is no 8-byte cold
; shape any more. OSAPI_FCELL is the one cell with nothing to do but cross:
; lz_decomp_x takes the caller's own DS:SI and ES:DI, so the far call IS the
; whole cell. tests/unit/t_api_abi.py decodes every one of these shapes out
; of kernel.bin.

; **`apic_*` NAMES A CELL, for a caller inside the kernel**
; (docs/plans/MODULE-SELFCONTAIN-PLAN.md 5). An on-demand module runs from a
; heap claim with a CS of its own, so it reaches kernel code through a far
; call - and where a cell ALREADY publishes the routine it wants, that cell is
; the door and the private `cw_*` shim below is a second one. A new cell is at
; least six bytes (the rare form) and a shim is four, so this is only ever
; worth doing where the cell exists already: publishing a routine in order to
; delete its shim spends 6 to save 4 and commits the SDK for ever.
;
; The label is what makes it safe to say. A `%define` of the slot NUMBER would
; be that number written down twice - tests/unit/t_mirror.py's whole subject -
; where a label is DERIVED and follows the cell if the table is ever renumbered.
; It emits nothing.
;
; `OSAPI_SLOT` is `push ds / push cs / pop ds / call / pop ds / retf`, which
; for a caller whose DS is already KERNEL_SEG is the shim's semantics exactly,
; plus four instructions; `pop` and `retf` touch no flags, so a CF answer still
; survives. `OSAPI_XCELL` additionally sets ES = the caller's DS and restores
; it, which for a module is ES = KERNEL_SEG - what a kernel-owned template
; wants, and what the one XCELL caller here used to do by hand.
; ---- the RARE cells (SPEC.md 20.3.4) live behind the door, rd_tab below ------
; (kernel size pass 19's T5: the six-byte `push bp / call api_r<kind> / dw
; target` cells and their five bodies are gone. A cell the real-mode FSX
; bracket keeps is a table cell of a hot shape instead - OSAPI_XMEM_CAPS,
; OSAPI_FSX_SPK and OSAPI_SEG XCELLs, OSAPI_FILE_READ_SEQ the NCELL below.)
%macro OSAPI_NCELL 1                ; 7 bytes: the XCELL's shape, jumping to
    push bp                         ; the N body's cell entry (api_nc): %1 is
    mov bp, %1                      ; a .cold file door whose name crosses at
    jmp strict near api_nc          ; DS:SI (SPEC.md 20.3, OSAPI_FILE_READ_SEQ)
%endmacro
%macro OSAPI_JCELL 1
    jmp strict near %1
%endmacro
%macro OSAPI_FCELL 1
    call COLD_SEG:%1
    retf
%endmacro
%ifndef KERN_MEGA
%macro OSAPI_FJCELL 1               ; 8 bytes: OSAPI_SLOT's DS switch, and a
    push ds                         ; FAR JUMP where the SLOT has its call -
    push cs                         ; the .cold body %1 pops the DS pushed
    pop ds                          ; here and retf's for the cell (OSAPI_THM_SET
    jmp COLD_SEG:%1                 ; at 0x046D, kernel size pass 13): no
%endmacro                           ; resident thunk between the two
%else
; kern_mega: `push cs / pop ds` is a READ-ONLY DS (OSAPI_SLOT's arm above), so
; the cell jumps to a per-cell stub that loads the kernel's data selector and
; makes the far jump (MEGA_FJ_STUBS, kernel/mega.inc). The body sees the same
; stack: the caller's DS on top of the cell's return address.
%assign mega_nfj 0
%macro OSAPI_FJCELL 1               ; 8 bytes
    push ds
    jmp near mega_fj_%[mega_nfj]
    nop                             ; never reached: the length is the ABI
    nop
    nop
    nop
    %xdefine mega_fjt_%[mega_nfj] %1
    %assign mega_nfj mega_nfj + 1
%endmacro
%endif

; ---- the INLINE cells (SPEC.md 20.3): THE CELL IS THE ROUTINE ---------------
; Fifteen routines were ONE memory access and a `ret` when this shape was made
; (t_api_abi.py's INLINE ledger holds today's twenty) - a getter, a setter or
; a window-record word - with no caller anywhere but their own cell. The cell
; runs with CS = KERNEL_SEG (the table is .text and every caller far-calls
; KERNEL_SEG:cell), so `mov ax, [cs:ticks] / retf` IS the whole call: no DS
; switch, no near call, no body. It honours the SLOT contract exactly - DS,
; ES, BP and every register but the documented output come back untouched,
; because none of them is touched, and a `mov` and a `retf` write no flags -
; and it is SHORTER and FASTER than either sized cell: OSAPI_SET_COLOR
; measures 52-57 cycles inline on MartyPC's 4.77 MHz 8088 against 159-162
; as the hot SLOT it was, and a rare cell is ~85 dearer than a hot one.
;
; THE LENGTH IS ABI. An inline cell is as long as its instructions, and one
; SDK serves every build (kern_big, kern_small, kern_emu and every knob), so
; a cell whose body is %ifdef'd must come out the SAME LENGTH on each or every
; slot after it answers at a different address on one kernel. OSAPI_ICELL
; declares the length and OSAPI_IEND refuses to assemble a cell that is not
; exactly that long - the whole table's addresses are the sum of these.
; tests/unit/t_api_abi.py decodes the one memory operand and checks it names
; the variable (or record field) the published name promises.
%macro OSAPI_ICELL 1                ; %1 = the cell's length, retf included
    %push osapi_icell
    %assign %$len %1
%$start:
%endmacro
%macro OSAPI_IEND 0
    retf
    ; THE LENGTH CHECK. NASM's %if cannot read a context-local label, so the
    ; two TIMES below are the assertion: each is zero exactly when the cell is
    ; its declared length, and one of them goes NEGATIVE - "TIMES value -n is
    ; negative", an error - when it is not, on whichever build it is not.
    times ($ - %$start) - %$len db 0
    times %$len - ($ - %$start) db 0
    %pop
%endmacro
%macro OSAPI_IENDJ 0             ; ...for a cell that ENDS IN A JUMP and so
    times ($ - %$start) - %$len db 0    ; has no `retf` of its own (0x046D,
    times %$len - ($ - %$start) db 0    ; SPEC.md 20.3): the same two
    %pop                                ; assertions, nothing emitted
%endmacro
; OSAPI_XREFUSE - kern_mega's protected-mode cells answered on every other
; kernel, INLINE: AX = 1, CF = 1, every other register kept - the refusal
; OSAPI_XMEM_SEL (a door cell) and OSAPI_XMEM_RUN (a door cell) publish for "no
; protected mode here". It was a six-byte .text body behind two rare cells;
; the cell IS that body now, and is faster for it (kernel size pass 14).
; Six bytes: `cmp al, 2` borrows exactly as `stc` sets CF, and is the length
; the cell already has. tests/unit/t_api_abi.py's FIXED ledger holds the bytes.
%macro OSAPI_XREFUSE 0
    OSAPI_ICELL 6
    mov ax, 1
    cmp al, 2
    OSAPI_IEND
%endmacro

; ---- THE RARE DOOR (SPEC.md 20.3.4) -----------------------------------------
; A call through the door is `int OS88_RARE` and the INDEX byte after it -
; three bytes where a far call is five - and the kernel keeps a two-byte word
; per index (rd_tab, below the includes, with the door itself). KDOOR is the
; kernel's own spelling: `KDOOR app_launch` reaches the routine rd_tab
; declares as `RDENT RDK_RS, app_launch`. The index is the symbol rix_<name>
; the RDENT makes, so a site naming a routine with no RDENT fails to assemble
; rather than far-calling a wild offset. OS88_RARE is mirrored in
; apps/os88api.inc (tests/unit/t_mirror.py pairs the two).
OS88_RARE   equ 0x81            ; SPEC.md 20.3.4: 81h-85h are BASIC's
                                ; reserved block, which nothing else uses
%macro KDOOR 1
    int OS88_RARE
    db (rix_%1 - RD_P) & 0xFF   ; the door adds RD_P back (rd_tab's two blocks)
%endmacro

; ---- CLC_OR_STC .label: THE CF-RETURN TAIL IN TWO BYTES (size pass 9) -------
; The tree's commonest exit is
;       clc / jmp short .out / .no: stc / .out:      4 bytes, 2 + 15 cycles
; and this is the same exit as
;       CLC_OR_STC .no / .out:                       2 bytes, 4 cycles
; It emits `db 0xA8` and then `.no: stc`: falling in executes `test al, 0xF9`
; (A8 F9 - the stc is its immediate), which CLEARS CF and touches no
; register, while a jump to .no executes the `stc`. One macro rather than a
; bare `db` so the swallowed byte is always the stc it was written for.
; THE ONE DIFFERENCE FROM `clc`: `test` also writes ZF, SF, PF and OF, where
; `clc` writes CF alone - so this goes only where the routine answers in CF
; and nothing reads another flag at the return (each site was checked).
%macro CLC_OR_STC 1
    db 0xA8                     ; test al, imm8 - the imm8 is the stc below
%1: stc
%endmacro

; THE SKIP BYTES (kernel size pass 15): an opcode whose immediate IS the next
; instruction, in place of a two-byte `jmp short` over it - CLC_OR_STC's trick
; for any short instruction. CODE, not data: they are macros so that
; os88ovlchk's rule 1 (no `db` in .cold) keeps meaning what it says. Each
; names what it writes, which the site must have proved dead:
%macro SKIPF1 0                 ; test al, imm8 over ONE byte: writes the
    db 0xA8                     ; flags (CF = 0), nothing else
%endmacro
%macro SKIPF2 0                 ; test ax, imm16 over TWO bytes: the same
    db 0xA9
%endmacro
%macro SKIPAL1 0                ; mov al, imm8 over one byte: AL, NO flag
    db 0xB0
%endmacro
%macro SKIPDL1 0                ; mov dl, imm8 over one byte: DL, no flag
    db 0xB2
%endmacro
%macro SKIPCX2 0                ; mov cx, imm16 over two bytes: CX, no flag
    db 0xB9
%endmacro
%macro SKIPBL1 0                ; mov bl, imm8 over one byte: BL, no flag
    db 0xB3                     ; (kernel size pass 16)
%endmacro
%macro SKIPAX2 0                ; mov ax, imm16 over two bytes: AX, no flag
    db 0xB8
%endmacro
%macro SKIPCY1 0                ; jnc rel8 over ONE byte, and only where
    db 0x73                     ; CF = 1 is PROVED: never taken, so it writes
%endmacro                       ; no register and NO flag (kernel size pass 20)

osapi_table:
apic_gfx_lock:
    OSAPI_SLOT gfx_lock           ; 0x0010
apic_gfx_unlock:
    OSAPI_SLOT gfx_unlock         ; 0x0018
    OSAPI_SLOT gfx_pixel_n        ; 0x0020 - the three LINE cells enter their
apic_gfx_hline:                   ; non-preserving shims (SPEC.md 5.7.3): a
    OSAPI_SLOT gfx_hline_n        ; 0x0028   package's line clobbers AX..DX,
apic_gfx_vline:                   ; and the kernel's own callers keep the
    OSAPI_SLOT gfx_vline_n        ; 0x0030   preserving gfx_hline/gfx_vline
apic_gfx_fill:
    OSAPI_SLOT gfx_fill           ; 0x0038
    OSAPI_SLOT gfx_frame          ; 0x0040
apic_gfx_fill_gray:
    OSAPI_SLOT gfx_fill_gray      ; 0x0048
    OSAPI_SLOT gfx_xor_rect       ; 0x0050
apic_gfx_xor_fill:
    OSAPI_SLOT gfx_xor_fill       ; 0x0058
    OSAPI_SLOT font_char          ; 0x0060
apic_font_str:
    OSAPI_XCELL font_str_x      ; 0x0068  X: the string is package data
    OSAPI_XCELL font_width_x    ; 0x006F  X

apic_wm_content:                  ; cw_wm_content's door (kernel size pass 13)
rmk_1:            ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_SLOT wm_content         ; 0x0076
rmk_1e:           ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_SLOT wm_obscured        ; 0x007E
apic_task_yield:
%ifdef KERN_EMU
    OSAPI_SLOT task_yield         ; 0x0086 - kern_emu keeps the SLOT: its
                                  ;          task_yield polls the VMware
                                  ;          pointer BEFORE the frame (9.11.3)
%else
    ; 0x009E - THE CELL ENTERS THE YIELD ITSELF (ABI-BREAK-LIST V2, kernel
    ; size pass 19). It builds task_yield's int 08h frame UNDER the caller's
    ; far return - pushf / cli / push cs / call .save - so the scheduler's
    ; iret resumes at the `retf` below and goes straight back to the package.
    ; The SLOT it was paid push ds / push cs / pop ds, a near call and ret
    ; and a pop ds round the same frame: .save banks the caller's DS on the
    ; frame and KDS loads the kernel's, so none of that bought anything.
    ; ~95 clocks a yield (PREDICTED). Seven bytes of eight: the length is
    ; the ABI, so the eighth is a nop nothing reaches. kern_mega too - the
    ; frame is the near task_yield's own, which its scheduler already irets.
    ; STKBALANCE-OK: the int 08h frame task_yield fabricates, as there
    pushf                         ; FLAGS slot - carries the caller's IF
    cli
    push cs                       ; CS slot
    call task_yield.save          ; IP slot: the iret resumes at the retf
    retf
    nop
%endif
    OSAPI_SLOT task_sleep         ; 0x008E
rmk_2:            ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_ICELL 5                 ; 0x0096
    mov ax, [cs:ticks]
    OSAPI_IEND
apic_osapi_set_color:
    OSAPI_ICELL 5                 ; 0x009B
    MEGA_ICW gfx_color, al
    OSAPI_IEND
    OSAPI_SLOT osapi_mouse        ; 0x00A0
rmk_2e:           ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_ICELL 5                 ; 0x00A8
    MEGA_ICW osapi_seed, ax
    OSAPI_IEND
    OSAPI_SLOT osapi_rand         ; 0x00AD
apic_osapi_snd_tone:
    OSAPI_SLOT osapi_snd_tone     ; 0x00B5   speaker can do, a tone, and a
    OSAPI_SLOT osapi_snd_play     ; 0x00BD   clip out of the caller's buffer
    OSAPI_XCELL osapi_snd_fm_x        ; 0x00C5 - FM verbs (SPEC.md 34.2). X: a
                                  ;          patch-load's 11 bytes are the
                                  ;          caller's, and only live while a
                                  ;          sound DRIVER is loaded (51.4)
rmk_sstr:          ; (a real-mode bracket's twin: fsx_rkeepm)
    OSAPI_XCELL osapi_snd_stream    ; 0x00CC - PCM_BG streams (SPEC.md 34.5),
                                  ;          likewise the driver's. Both
                                  ;          answer CF=1 with no driver, which
                                  ;          is the same thing the held cells
                                  ;          they replaced did (SPEC.md 34.5/
                                  ;          34.6). The two numbers are held
                                  ;          rather than reused, which is what
                                  ;          fixes every slot below them
    OSAPI_JCELL api_file_rename   ; 0x00D3   (two names, this one)
    OSAPI_JCELL api_fdlg_open     ; 0x00D6 - the Standard File dialog
                                  ;          (SPEC.md 38.6): N, for the
                                  ;          default name
rmk_4:            ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_SLOT osapi_video        ; 0x00D9 - runtime screen geometry (39.2)
rmk_4e:           ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_SLOT inst_pkg_alive     ; 0x00E1
    OSAPI_SLOT wm_clip_set        ; 0x00E9 - the clip region (SPEC.md 11.3)
apic_wm_clip_clear:
    OSAPI_SLOT wm_clip_clear      ; 0x00F1
apic_wm_clip_test:
    OSAPI_SLOT wm_clip_test       ; 0x00F9
rmk_5:            ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_ICELL 5                 ; 0x0101 - CPU tiers and memory above 1MB
    mov ax, [cs:cpu_tier]
    OSAPI_IEND
apic_xm_caps:
rmk_5e:           ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_XCELL xm_caps            ; 0x0106   (SPEC.md 41): each body already
apic_xm_copy:
    OSAPI_SLOT xm_copy            ; 0x010D   straight at them - and xm_copy's
                                  ;          ES:SI is the caller's own choice,
                                  ;          so no X stub is involved either
    OSAPI_SLOT wm_geom            ; 0x0115 - content size + visibility
                                  ;          (SPEC.md 11): content size
                                  ;          without touching the record
; --- the v3 arena's three cells were WITHDRAWN (SPEC.md 20.3.1) -------------
;     They were 0x01B8..0x01C8, wrappers over the claim heap. Kernel size
;     pass 4 deleted them and moved every later cell down, as 20.3.1 now
;     requires of a withdrawn cell; the (dropped) lines below are their
;     record, not live cells.
    ; (dropped) OSAPI_CXCELL osapi_cm_alloc_x   ; 0x01B8 - the v3 arena (SPEC.md 20.8):
                                  ;          AX = PARAGRAPHS -> AX = segment.
                                  ;          X - the owner fence needs the
                                  ;          caller's segment
    ; (dropped) OSAPI_CXCELL osapi_cm_free_x    ; 0x01C0 - AX = a base segment you own; X
    ; (dropped) OSAPI_CSLOT osapi_cm_caps_x   ; 0x01C8 - AX/DX = largest/total free
                                  ;          PARAGRAPHS, BL = free records
api_gfx_blit4:                    ; (named: SPEC.md 5.4.1.5's walk far-calls it)
    OSAPI_SLOT gfx_blit4          ; 0x011D - packed 4bpp block (SPEC.md 5.4):
                                  ;          ES:SI = source, BP = stride,
                                  ;          AX/BX = dest, CX/DX = w/h. ES is
                                  ;          the caller's own choice here, so
                                  ;          no stub is needed
    OSAPI_SLOT gfx_scroll         ; 0x0125 - vertical scroll blit (SPEC.md
                                  ;          5.5): AX/BX/CX/DX = the rect,
                                  ;          SI = signed dy. The vacated rows
                                  ;          are the caller's to repaint
; --- and from here on, the slots added since ----------------------------------
apic_font_run:                    ; (named: CPWIDE.DRV draws its own strings
                                  ; through it, SPEC.md 135.5)
    OSAPI_XCELL font_run_x      ; 0x012D - one OPAQUE text run (SPEC.md 6.1):
                                  ;          CX = x, DX = y, SI = ASCIIZ,
                                  ;          AL = ink, AH = background. Draws
                                  ;          the cells' background AND their
                                  ;          glyphs in one pass, so the two
                                  ;          cannot disagree about the clip
                                  ;          (11.3's granularity rule) and, on
                                  ;          a 1bpp adapter at a byte-aligned
                                  ;          x, a cell row is one store. X:
                                  ;          the string is package data.
                                  ;          APPENDED after the cm_* trio
                                  ;          rather than kept at 0x0240 - the
                                  ;          three arena cells that had
                                  ;          been held empty are filled now
                                  ;          (SPEC.md 20.8), and everything
                                  ;          above them moved 24 bytes up
    ; (dropped) OSAPI_CSLOT osapi_vol_paint_x ; 0x0288 - repaint the desktop's drive zones
                                  ;          (SPEC.md 26). A driver that has
                                  ;          just added or dropped a volume
                                  ;          owes the screen this; it takes
                                  ;          the gfx lock itself, so it must
                                  ;          NOT be called from a callback
                                  ;          that already holds it - post it
                                  ;          the way a page click posts a
                                  ;          repaint
    OSAPI_XCELL osapi_gfx_fill_pat  ; 0x0134 - a patterned fill (SPEC.md 5):
                                  ;          AX/BX/CX/DX = the rect, SI = 8
                                  ;          row bytes. X, because those eight
                                  ;          bytes are the caller's and
                                  ;          gfx_pat_stage reads them through
                                  ;          DS
    OSAPI_ICELL 6                 ; 0x013B - out BX = the window owning the
                                  ;          menu bar, 0 = Locator. "Am I the
                                  ;          ACTIVE APPLICATION?" - which
                                  ;          wm_top above cannot answer,
                                  ;          because clicking the bare desktop
                                  ;          hands the bar to Locator and
                                  ;          moves nothing in wm_zord. Takes
                                  ;          no lock: a worker may ask
    mov bx, [cs:menu_win]
    OSAPI_IEND
rmk_7:            ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_SLOT fsx_wait           ; 0x0141 - frame clock (SPEC.md
                                  ;          53.5): AL = 0 tick / 1 retrace / 2 frame
    ; (dropped) OSAPI_SLOT gfx_line           ; 0x02E0 - RETIRED (SPEC.md 5.12.7). The
                                  ;          cell stays - a slot number is a
                                  ;          published constant (20.3) - and
                                  ;          the body answers CF = 1. The line
                                  ;          is apps/os88gfx.inc's GFXE_LINE
                                  ;          now, committed through gfx_blit1
rmk_7e:           ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_ICELL 5                 ; 0x0149 - how long this machine took to
                                  ;          boot, in system ticks (SPEC.md
                                  ;          15.4): the boot sector's first
                                  ;          instruction to the first desktop
                                  ;          frame. 0xFFFF = unknown
    mov ax, [cs:boot_ticks]
    OSAPI_IEND
    ; (dropped) OSAPI_XCELL gfx_lstep     ; 0x0308  RETIRED (SPEC.md 5.12.7): stc/ret.
                                  ;          gfxe_wstep draws the walk's next
                                  ;          CX pixels into the package's band
apic_gfx_pen_cf:
    OSAPI_SLOT gfx_pen_cf         ; 0x014E - CF = 0 live / 1 disabled, and it
                                  ;          sets [gfx_color] AND [gfx_dis]
                                  ;          together (SPEC.md 47 rule 3), so
                                  ;          a package's disabled TEXT
                                  ;          dithers on mono like the
                                  ;          kernel's. The cell is
                                  ;          push/pop/call/retf and touches
                                  ;          no flag, so CF crosses it
                                  ;          unchanged - which is why this
                                  ;          needs no stub and no AL
                                  ;          argument
    ; (dropped) OSAPI_XCELL gfx_lstepv    ; 0x0318  RETIRED (SPEC.md 5.12.7): stc/ret.
                                  ;          gfxe_wstepv is the batch form and
                                  ;          gfx_points (0x0538) is what a
                                  ;          package commits a point set with
    OSAPI_ICELL 6                 ; 0x0156 - out AX = events still queued.
                                  ;          "Is there another one of these
                                  ;          right behind me?", so a handler
                                  ;          can drop a redraw it is about to
                                  ;          be asked to do again (SPEC.md
                                  ;          13.4)
    mov al, [cs:evq_count]
    cbw
    OSAPI_IEND
    OSAPI_JCELL api_file_write_sys ; 0x015C - N, and the ONE cell in this table
                                  ;          a package may not call: dskw_write
                                  ;          for a file that belongs to the
                                  ;          KERNEL (SPEC.md 19.6.1). Fenced on
                                  ;          the caller being a loaded DRIVER,
                                  ;          so 19.6's rule - a package cannot
                                  ;          make a file the user can neither
                                  ;          see nor delete - stands unchanged
    OSAPI_JCELL api_file_find     ; 0x015F  X: ES:DI is the caller's buffer.
                                  ;         List the current directory by
                                  ;         ORDINAL (SPEC.md 19.7.1) - the
                                  ;         one file operation the API had no
                                  ;         way to express, so a package could
                                  ;         read a file by name and never find
                                  ;         out what was there
    OSAPI_SLOT wm_damage          ; 0x0162 - BX = your window, inside your own
                                  ;          W_PAINT. CF=1 = draw the whole
                                  ;          content (AX/BX/CX/DX = it); CF=0 =
                                  ;          draw AX/BX/CX/DX only, absolute and
                                  ;          inclusive, possibly EMPTY meaning
                                  ;          draw nothing (SPEC.md 11.90.2).
                                  ;          Answers "whole" unless WF_OWNBG is
                                  ;          set, because without it the kernel
                                  ;          has already whitened the content
rmk_8:            ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_SLOT kbd_down           ; 0x016A - AL = a make scancode. out CF = 1
                                  ;          that key is DOWN right now, CF = 0
                                  ;          it is up; every register kept.
                                  ;          int 16h answers what was TYPED,
                                  ;          which has no key-up in it and
                                  ;          cannot tell a typematic repeat
                                  ;          from a press, so a real-time app
                                  ;          inferring a hold from the interval
                                  ;          goes blind for the whole typematic
                                  ;          DELAY and loses the key entirely
                                  ;          when a second one is pressed
                                  ;          (SPEC.md 9.7). No lock and no
                                  ;          port: legal from a worker.
                                  ;          ASKING ARMS IT - a machine whose
                                  ;          software never asks never reads
                                  ;          port 60h - so the first answer
                                  ;          after the first call is always
                                  ;          "up", and a key already held when
                                  ;          it arms is not seen until it is
                                  ;          pressed again
    OSAPI_SLOT fsx_surf           ; 0x0172 - no arguments. Bracket-only. out
                                  ;          CF=0 with AX = x, BX = y, CX = w,
                                  ;          DX = h: THE RECT THIS BRACKET
                                  ;          OWNS, in the coordinates the
                                  ;          drawing slots take (SPEC.md 53.7.1).
                                  ;          CF=1 outside a bracket. (0,0,w,h)
                                  ;          on every one-display machine and
                                  ;          after any fsx_mode call, so it is
                                  ;          what a same-mode bracket used to
                                  ;          hard-code - and the second
                                  ;          display's own origin when the
                                  ;          bracket is over there
rmk_8e:           ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_SLOT inst_task_park     ; 0x017A - a DRIVER's worker parks here for
                                  ;          a heap compaction (SPEC.md
                                  ;          66.5.5), the way a package's
                                  ;          parks at OSAPI_TASK_ALIVE. Call
                                  ;          it once per outer loop, at a
                                  ;          point where you hold no pointer
                                  ;          derived from a claim of the
                                  ;          driver's. Every register and the
                                  ;          flags are preserved, and it costs
                                  ;          one compare when nothing is
                                  ;          asking. Without it NO claim your
                                  ;          driver owns can ever be
                                  ;          compacted, because the kernel
                                  ;          cannot tell a running service
                                  ;          task from an idle one
    OSAPI_SLOT gfx_blit1          ; 0x0182 - ES:SI = a 1bpp band in the
                                  ;          framebuffer's own bit order,
                                  ;          BP = its stride, AX = x and
                                  ;          CX = width, BOTH multiples of 8,
                                  ;          BX = y, DX = rows 1..255. Puts a
                                  ;          composed run of proportional text
                                  ;          down in ONE drawing call
                                  ;          (SPEC.md 5.4.2). out CF=1 =
                                  ;          refused and nothing drawn, which
                                  ;          is also every kern_small
    OSAPI_ICELL 6                 ; 0x018A - out BL = the volume the machine
                                  ;          BOOTED from, which is where its
                                  ;          system resources live (SPEC.md
                                  ;          19.7). No disk I/O; every other
                                  ;          register preserved. What it is
                                  ;          FOR: OSAPI_FILE_GOTO takes a
                                  ;          VOLUME and a cluster, and until
                                  ;          this cell a package had no way to
                                  ;          name the system disk at all - it
                                  ;          could stand in its own folder, or
                                  ;          in one a dialog had given it, and
                                  ;          nowhere else
    mov bl, [cs:dsk_bootvol]
    OSAPI_IEND
apic_wm_timer_c:
    OSAPI_SLOT wm_timer_c         ; 0x0190 - BX = window, AX = TICKS from now
                                  ;          (0 cancels). Arms the one-shot
                                  ;          timer (SPEC.md 13.9); W_ONTIMER
                                  ;          runs when it expires and the
                                  ;          timer disarms itself FIRST, so a
                                  ;          handler wanting a repeat re-arms
                                  ;          inside itself. 18.2 ticks a second
apic_drv_pkg_call:
    OSAPI_XCELL drv_pkg_call_x      ; 0x0198 - a PACKAGE calls a DRIVER (SPEC.md
                                  ;          20.11). BH = the DRVC_* class, BL
                                  ;          = a verb THAT DRIVER defines, and
                                  ;          the kernel knows nothing about
                                  ;          either. X, because the buffer a
                                  ;          verb is handed is the package's:
                                  ;          this is the one driver entry point
                                  ;          where ES is not KERNEL_SEG.
                                  ;          CF=1 with AX=0 when no driver of
                                  ;          that class is published or it
                                  ;          published no DSV_PKGCALL - which
                                  ;          is THE FENCE, and is why an .O88
                                  ;          cannot name DRVC_DISK and arrive
                                  ;          at a raw sector write.
                                  ;
                                  ;          **IT WAS 0x0428 AND MOVED HERE IN
                                  ;          A MERGE**, because the integration
                                  ;          branch had appended OSAPI_DRV_DLG
                                  ;          at that number at the same time.
                                  ;          The two sides added different
                                  ;          NAMES, so apps/os88api.inc merged
                                  ;          CLEAN with both cells pointing at
                                  ;          one address and nothing would have
                                  ;          said so until a package called one
                                  ;          and got the other (docs/UPSTREAM.md
                                  ;          Rule 0's sibling: sort the
                                  ;          %defines by address after every
                                  ;          merge and look for a duplicate)
apic_wm_wake:                     ; mem_cpq_run_x's door to the wake (SPEC.md
                                  ; 66.4.3): the cell IS the shim, so no cw_
rmk_9:            ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_SLOT wm_wake            ; 0x019F - BX = a window of yours: post an
                                  ;          EVT_WAKE for it (SPEC.md 74.1).
                                  ;          Any context - ISR- and worker-
                                  ;          safe. out CF=0 a wake is queued
                                  ;          (now, or one was already waiting:
                                  ;          one per window at a time), CF=1
                                  ;          the ring was full and nothing was
                                  ;          posted. The UI task pops it and
                                  ;          calls the handler below WITHOUT
                                  ;          the gfx lock
rmk_9e:           ; (a real-mode bracket keeps it: fsx_rkeep)
apic_drv_call_at:                 ; (OSAPI_DRV_USE's DRVU_CALL, SPEC.md 117.3)
    OSAPI_SLOT drv_pkg_call_x     ; 0x01A7 - OSAPI_DRV_CALL WITH ES LEFT ALONE
                                  ;          (SPEC.md 20.11.2). The same
                                  ;          routine behind the same fence: the
                                  ;          only difference is the stub. The
                                  ;          ordinary SLOT does not touch ES,
                                  ;          where the X stub overwrites it
                                  ;          with the caller's DS - so a buffer
                                  ;          in a heap claim is reachable and a
                                  ;          package stops having to grow its
                                  ;          own segment to feed a driver
    OSAPI_ICELL 5                 ; 0x01AF - AL = ink (what a SET bit in the
                                  ;          next gfx_blit1's band becomes),
                                  ;          AH = paper (a CLEAR one). SPEC.md
                                  ;          5.4.2.2. Dies with the gfx lock,
                                  ;          exactly as [gfx_dis] does, so a
                                  ;          site that forgets to reset it
                                  ;          cannot tint what draws next. NOT
                                  ;          READ on a 1bpp adapter: a band on
                                  ;          one plane already means lit and
                                  ;          unlit.
                                  ;
                                  ;          FIVE BYTES ON EVERY BUILD, which
                                  ;          is the one inline cell whose body
                                  ;          differs by build: the pen is
                                  ;          VGA's and so kern_big's alone
                                  ;          (vga12.inc), the one word store
                                  ;          works because the pair is
                                  ;          adjacent (the %error there), and
                                  ;          BAND=1's polarity byte makes a
                                  ;          third store that does not fit -
                                  ;          so the knob build jumps to a
                                  ;          body that does it all, and
                                  ;          kern_small, which has no pen,
                                  ;          spends the length as NOPs
%ifdef KERN_BIG
 %ifdef BANDCOMP
    jmp strict near gfx_blit1_pen   ; 3 bytes; the body is retf-ended
    nop                             ; ...and these two are never reached
 %else
    MEGA_ICW gfx_b1ink, ax          ; AL -> ink, AH -> paper
 %endif
%else
    nop                             ; kern_small: no pen to set, and the
    nop                             ; cell is five bytes on every kernel
    nop
    nop
%endif
    OSAPI_IEND
    OSAPI_ICELL 5                 ; 0x01B4 - AL = the colour the NEXT
                                  ;          OSAPI_ICON_DRAW's MASK rows lay
                                  ;          down, AH = the colour its DATA
                                  ;          rows draw over them. ONE-SHOT:
                                  ;          the draw puts CWHITE/CBLACK back,
                                  ;          so a site that forgets cannot
                                  ;          tint the next icon (SPEC.md 25.6)
    MEGA_ICW ico_c1, ax
    OSAPI_IEND
    OSAPI_XCELL icon_draw_x     ; 0x01B9 - CX = x, DX = y, SI -> a masked
                                  ;          1bpp record in YOUR segment: a
                                  ;          two-byte header (words a row,
                                  ;          rows), then that many mask words
                                  ;          and that many data words, bit 15
                                  ;          leftmost. The mask says which
                                  ;          pixels are yours; everything
                                  ;          outside it is left alone, and x
                                  ;          may be ANYTHING - which is what
                                  ;          OSAPI_GFX_BLIT1 cannot do
                                  ;          (SPEC.md 5.4.2 refuses an x off
                                  ;          the byte grid). out CF = 1
                                  ;          refused: it stages one word a row
                                  ;          and sixteen rows at the outside
                                  ;          (SPEC.md 25.6.1)
api_gfx_blitp:                    ; (named: SPEC.md 5.4.3.6's walk far-calls it)
    OSAPI_SLOT gfx_blitp          ; 0x01C0 - ES:SI = plane 0's first row of a
                                  ;          block that is ALREADY FRAMEBUFFER
                                  ;          BYTES, DI = the step to the next
                                  ;          plane, BP = the row stride inside
                                  ;          one, AX/BX = x (A MULTIPLE OF 8)
                                  ;          and y, CX/DX = width in pixels and
                                  ;          rows. out CF = 1 REFUSED and a
                                  ;          caller must read it: a 1bpp
                                  ;          adapter, an x off the byte grid, a
                                  ;          block off the screen sideways, an
                                  ;          armed clip region, two displays
                                  ;          straddled, or a kernel built
                                  ;          without the planes at all - and
                                  ;          the answer to every one of them is
                                  ;          OSAPI_GFX_BLIT4, which still works
                                  ;          (SPEC.md 5.4.3)
    OSAPI_XCELL gfx_spans     ; 0x01C8 - X: AX = the first row, ES:SI = CX
                                  ;          records of {x1, x2} - ONE INTERVAL
                                  ;          A ROW, on CONSECUTIVE rows, x1 > x2
                                  ;          being an empty one. Fills them all
                                  ;          in [gfx_color] with ONE row base
                                  ;          computed and one clip (SPEC.md
                                  ;          5.10). out CF = 1 REFUSED and a
                                  ;          caller must read it: an armed clip
                                  ;          region, two displays, or
                                  ;          kern_small - and the answer to all
                                  ;          three is a GFX_FILL a row, which
                                  ;          draws the identical pixels
rmk_10:           ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_SLOT fsx_page           ; 0x01CF - AL = a page index; shows it, and
                                  ;          waits for the retrace that latches
                                  ;          it. Bracket-only, exclusive task
                                  ;          only, graphics modes with more
                                  ;          than one page only (SPEC.md 53.10).
                                  ;          FSI_PAGES has been published since
                                  ;          53.4 with no supported way to act
                                  ;          on it: Mode X moves the CRTC start
                                  ;          address, a Hercules flips a bit in
                                  ;          3B8h that does nothing until 3BFh
                                  ;          allows it, and neither is
                                  ;          derivable from the info block
rmk_10e:          ; (a real-mode bracket keeps it: fsx_rkeep)
%ifdef FPG_FEEDS
    OSAPI_FCELL lzf_decompc     ; 0x01D7 - expand a compressed block (the
%else                           ; cell's own entry: SPEC.md 12.8.12)
    OSAPI_FCELL lzf_decomp      ; 0x01D7 - expand a compressed block
%endif
                                  ;          (docs/plans/O88-COMPRESSION-PLAN.md
                                  ;          12.1). A JSLOT and not an X or N
                                  ;          cell: BOTH segment registers are
                                  ;          the caller's here, because the
                                  ;          decompressor reads no kernel data
                                  ;          at all and so needs no stub to
                                  ;          reach the caller's segment - it
                                  ;          needs the OPPOSITE, to be left
                                  ;          alone. OSAPI_GFX_BLIT4 is the
                                  ;          precedent for a cell taking a
                                  ;          caller far pointer this way.
                                  ;          IN BOTH KERNELS and never
                                  ;          %ifdef'd (SPEC.md 20.8 rule 4):
                                  ;          COMPRESS= decides which FORMATS
                                  ;          answer, not whether the cell is
                                  ;          there, and a format this build
                                  ;          lacks is refused with CF
    OSAPI_JCELL api_file_find_raw ; 0x01DD - OSAPI_FILE_FIND, answering what
                                  ;          the file OCCUPIES rather than
                                  ;          what it expands to (SPEC.md
                                  ;          20.14.3). The cell a COPIER wants:
                                  ;          OSAPI_FILE_READ_AT is already raw,
                                  ;          and this is the size to go with it
    OSAPI_SLOT api_gfx_save       ; 0x01E0 - AX/BX/CX/DX = an inclusive rect,
                                  ;          ES:DI = your buffer. Bank the
                                  ;          pixels under a thing you are about
                                  ;          to draw over (SPEC.md 5.3), so
                                  ;          taking it down is a write-back
                                  ;          instead of a repaint. CF = 1
                                  ;          REFUSED - the rect straddles two
                                  ;          displays - and nothing is written
    OSAPI_SLOT api_gfx_rest       ; 0x01E8 - ...and put it back: same rect,
                                  ;          ES:SI = the buffer the save filled
apic_gfx_points:                  ; os88ui_gring's corners from CTRL.DRV
    OSAPI_XCELL gfx_points        ; 0x01F0 - X: draw a set of pixels the CALLER
                                  ;          computed (SPEC.md 5.6.9). ES:SI =
                                  ;          CX records of two words each, x
                                  ;          then y; CX = how many, 0 legal.
                                  ;          [gfx_color] is the ink and the
                                  ;          lock is held. Preserves every
                                  ;          register; a point outside every
                                  ;          clip rect is SKIPPED, not refused
    OSAPI_SLOT cur_busy        ; 0x01F7 - I AM ABOUT TO GO QUIET FOR A WHILE
                                  ;          (SPEC.md 7.5). No argument. The
                                  ;          pointer becomes a CLOCK for
                                  ;          the rest of the gfx-lock hold the
                                  ;          caller is inside, and gfx_unlock
                                  ;          puts the old one back - so there
                                  ;          is no "off" to forget and no way
                                  ;          to leave one on the screen.
                                  ;          out NOTHING, flags included: it
                                  ;          refuses on its own - no hold of
                                  ;          the caller's own, a clip region
                                  ;          armed, an fsx bracket, a pointer
                                  ;          something else is holding down -
                                  ;          and a refusal costs the caller
                                  ;          nothing but the picture, so there
                                  ;          is nothing for it to act on
    ; (dropped) OSAPI_SLOT gfx_line           ; 0x0568 - RETIRED (SPEC.md 50.6.6.1): it was
                                  ;          OSAPI_MEM_CLAIM_LVL, a claim with
                                  ;          the floor as an argument, and the
                                  ;          floor above made it one cell and
                                  ;          sixty bytes of body for nothing.
                                  ;          stc/ret, and the ONE package that
                                  ;          ever called it is in this tree
    OSAPI_XCELL osapi_mouse_feed  ; 0x01FF - X: ONE RELATIVE REPORT from a
                                  ;          pointing device the kernel does
                                  ;          not drive itself (SPEC.md 9.12):
                                  ;          AX = dx, BX = dy (positive is
                                  ;          down), CL = buttons. DRIVERS ONLY
                                  ;          - the fence is ES == the segment
                                  ;          published in DRVC_POINT, which is
                                  ;          why it is an X cell. out CF=1
                                  ;          refused. THE CELL IS IN BOTH
                                  ;          KERNELS (SPEC.md 20.8 rule 4); on
                                  ;          kern_small the body refuses.
                                  ;          CLOBBERS AX, BX, CX, DX, SI and
                                  ;          DI: mou_apply spends all six and
                                  ;          the six pushes that hid that were
                                  ;          twelve resident bytes bought for
                                  ;          a caller that wanted none of them
                                  ;          (SPEC.md 9.12.5). It came
                                  ;          from main at 0x0550, which this
                                  ;          tree had already spent, and took
                                  ;          the tail cell the size pass freed
                                  ;          (OSAPI_MEM_COMPACT_WAKE's)
rmk_rseq:         ; (a real-mode bracket's twin: fsx_rkeepm)
    OSAPI_NCELL dwf_dskw_read_seq ; 0x0206  N: A STREAMING READ (SPEC.md
                                  ;          18.4.8): SI = name, DX:BX = the
                                  ;          buffer, CX = capacity (clusters),
                                  ;          ES:DI = the caller's 16-byte
                                  ;          cursor - zero it and set +12 to
                                  ;          start or seek. READ_AT without
                                  ;          the per-call walk: the cursor is
                                  ;          trusted under the mount
                                  ;          generation it was seeded in and
                                  ;          re-seeded from the name when
                                  ;          anything remounted or wrote.
                                  ;          kern_big; the small door refuses
rmk_spk:           ; (a real-mode bracket's twin: fsx_rkeepm)
    OSAPI_XCELL osapi_fsx_spk     ; 0x020D - THE SPEAKER AT A SAMPLE RATE
                                  ;          (SPEC.md 34.11), inside your own
                                  ;          FSXF_RATE bracket: AL = 0 open
                                  ;          (DX = N, SI = your sample ISR),
                                  ;          out AX = K, DX:BX = the chain;
                                  ;          AL = 1 close. kern_big; the
                                  ;          small body refuses AX = 1
    OSAPI_ICELL 8                  ; 0x0214 - AL = THM_BRIGHT/DARK/COLOR/WIN
                                   ; (SPEC.md 76, 76.14.14): adopts it as the
                                   ; theme, repaints the chrome and owes the
                                   ; settings write. An unknown value, or
                                   ; COLOR on an adapter with no colour, is
                                   ; Bright (76.12.1); WIN reads WIN95.DRV,
                                   ; and CF = 1 says it could not (76.14.1).
                                   ; The UI TASK only - a worker may not
                                   ; touch a file (20.6). OSAPI_SLOT's
                                   ; 8-byte DS switch with a FAR JUMP for its
                                   ; call (20.3, kernel size pass 13): the
                                   ; body is .cold and pops the DS pushed
                                   ; here itself, so no resident thunk stands
                                   ; between them. kern_small has no theme to
                                   ; set at all (76.13) and spends the length
                                   ; as NOPs, gfx_blit1_pen's own precedent
                                   ; (0x0393 above)
%ifdef KERN_BIG
    OSAPI_FJCELL api_thm_set_x
    OSAPI_IENDJ
%else
    nop
    nop
    nop
    nop
    nop
    nop
    nop
    OSAPI_IEND
%endif
apic_thm_desk:                    ; (cw_thm_desk's door, size pass 13)
%ifdef OS88_THEME                 ; (vga12.inc's %define of thm_desk on a
    OSAPI_SLOT thm_desk           ; build with no themes comes later than this)
%else
    OSAPI_SLOT gfx_fill_gray
%endif                            ; 0x021C - THE DESKTOP'S GROUND over AX,BX
                                  ;          .. CX,DX, lock held (SPEC.md
                                  ;          11.103.9, 76.2): the theme's, per
                                  ;          display; [gfx_color] is the theme's
                                  ;          after on Dark/Color/Windows. kern_small's
                                  ;          thm_desk IS gfx_fill_gray
api_gfx_blitd:                    ; (named: SPEC.md 120.11.3's clip walk far-calls it)
    OSAPI_SLOT gfx_blitd          ; 0x0224 - A PACKAGE'S BLOCK AT THE DISPLAY'S
                                  ;          DEPTH (SPEC.md 120.7): ES:SI the
                                  ;          pixels as the mode packs them, BP
                                  ;          the stride, AX/BX x/y, CX/DX w/h;
                                  ;          CX = 0 loads DAC entries AX..
                                  ;          AX+DX-1 from DX triples. ES is the
                                  ;          caller's, as OSAPI_GFX_BLIT4's.
                                  ;          CF = 1 on anything but a packed
                                  ;          display (VID_VESA): the sixteen
                                  ;          colours through BLIT4 are the
                                  ;          fallback
; (OSAPI_XMEM_SEL, OSAPI_MEM_CODESEL and OSAPI_XMEM_RUN are behind the
; rare door since kernel size pass 19's T5 - rd_tab, below the includes)
rmk_seg:          ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_XCELL api_seg           ; 0x022C - BL = a SEG_* verb: a segment's or
                                  ;          selector's linear base, its real
                                  ;          segment, a window over physical
                                  ;          memory, a selector inside a claim
                                  ;          (KERN-MEGA-MEMORY-PLAN MC7). Every
                                  ;          real-mode kernel answers what the
                                  ;          caller's own arithmetic would
; (OSAPI_FS_OP and OSAPI_VOL_CHECK too - each kernel that has no body for
; one answers its index with a refusal entry, SPEC.md 20.3.4)
    OSAPI_JCELL api_file_find_seq ; 0x0233 - OSAPI_FILE_FIND by TOKEN (SPEC.md
                                  ;          19.7.1.1): CX resumes the walk at
                                  ;          the slot after the last answer,
                                  ;          so a listing is linear, not
                                  ;          N(N+1)/2; AL = 1 the raw size
    OSAPI_JCELL osapi_mouse_rel   ; 0x0236 - RELATIVE MOTION (SPEC.md 9.14):
                                  ;          out CX/DX = the mickeys since the
                                  ;          last call, then zeroed; AL = the
                                  ;          buttons
rmk_11:           ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_JCELL osapi_key_map     ; 0x0239 - THE WHOLE KEY-STATE MAP (SPEC.md
                                  ;          9.7.3): DS:DI = 16 bytes, filled
                                  ;          with the held keys' bits; CF = 0
rmk_11e:          ; (a real-mode bracket keeps it: fsx_rkeep)
    OSAPI_SLOT osapi_keyboard     ; 0x023C - optional native input (9.16)
    OSAPI_JCELL osapi_wm_dorigin  ; 0x0244 - OSAPI_WM_DORIGIN: the ORIGIN of
                                  ;          the display a window is on, in
                                  ;          virtual coordinates (39.16.4.3)
osapi_table_end:                  ; 0x0247 today (0x0244 before WM_DORIGIN;
                                  ; 0x0239 before KEY_MAP;
                                  ; 0x0236 before MOUSE_REL;
                                  ; 0x0233 before FIND_SEQ;
                                  ; 0x046D before kernel size
                                  ; pass 19's withdrawals, 0x04F5 before
                                  ; OSAPI_VOL_CHECK,
                                  ; 0x04EF before OSAPI_FS_OP,
                                  ; 0x04E9 before OSAPI_MEM_P,
                                  ; 0x04E3 before OSAPI_SEG,
                                  ; 0x04DD before OSAPI_ARG_TEXT,
                                  ; 0x04D7 before OSAPI_IMG_NAME,
                                  ; 0x04D1 before OSAPI_MEM_SUBSEG,
                                  ; 0x04CB before OSAPI_XMEM_RUN,
                                  ; 0x04C5 before OSAPI_MEM_HUGE,
                                  ; 0x04BF before OSAPI_XMEM_WALK,
                                  ; 0x04B3 before OSAPI_XMEM_SEL
                                  ; and OSAPI_MEM_CODESEL, which moved up
                                  ; past main's OSAPI_GFX_BLITD at the
                                  ; second main -> elendilon merge, as
                                  ; past main's two at the first,
                                  ; KERN-MEGA-PLAN 14.67;
                                  ; 0x04AB before the depth blit;
                                  ; 0x04A5 before the drivers' door;
                                  ; 0x049F before serial;
                                  ; 0x0499 before the wheel;
                                  ; 0x0493 before the ASSOC.DAT
                                  ; flush; 0x0487 before the HMA and
                                  ; quiet cells, appended after main's at the
                                  ; elendilon -> main merge; 0x0475 before the
                                  ; Sticky App's
                                  ; three cells, 0x046D before OSAPI_THM_SET,
                                  ; 0x0467 before OSAPI_FERR_TEXT, 0x05A8
                                  ; before pass 4's renumber). TWO cells
                                  ; came off the tail in
                                  ; the size pass: OSAPI_MEM_COMPACT_WAKE
                                  ; (0x0598) is 0x0590's MEMC_POST verb
                                  ; now (SPEC.md 66.4.3), and the DOS
                                  ; handoff (0x05A0, one cycle) is verb 2
                                  ; of 0x0550 (51.11, 96.40). The table
                                  ; shrank rather than holing, so the
                                  ; free list (20.3.1) stays empty - and
                                  ; 0x0598 went straight back out to
                                  ; OSAPI_MOUSE_FEED above

; build-time assertions: the table's start and span are ABI, prove them here
OSAPI_TABLE_OFF equ osapi_table - $$
OSAPI_TABLE_LEN equ osapi_table_end - osapi_table
%if OSAPI_TABLE_OFF != 0x0010
%error "os8088 API jump table must start at offset 0x0010"
%endif
%if OSAPI_TABLE_LEN != 46*8 + 15*7 + 9*3 + 6 + 7*5 + 3*6 + 8
%error "os8088 API jump table must be exactly 0x0237 bytes: 46 SLOT (8, the yield's YSLOT among them), 15 XCELL (7, OSAPI_FILE_READ_SEQ's NCELL among them), 9 JCELL (3, OSAPI_WM_DORIGIN the last), 1 FCELL (6), 11 ICELL (7 of 5, 3 of 6, 1 of 8 - OSAPI_THM_SET, SPEC.md 76.14.14). Kernel size pass 19's T5 moved every RARE cell behind the door (SPEC.md 20.3.4) - the table holds no six-byte cell any more - and promoted OSAPI_GFX_DESK to a SLOT (V7)"
%endif
                                ; (THE PARITY PAD kernel size pass 19 left
                                ; here went with OSAPI_FILE_FIND_SEQ's three
                                ; bytes, SPEC.md 19.7.1.1: the flag day's
                                ; withdrawals took 142 bytes out of the table
                                ; on kern_big, and an ODD shift in front of
                                ; every hot routine costs a 16-bit bus a
                                ; second cycle on each of their word operands
                                ; - tests/unit/t_hotpar.py. The table is EVEN
                                ; again with the cell and without the pad)
                                ; ...IT CAME BACK, one byte, for
                                ; OSAPI_MOUSE_REL's three (SPEC.md 9.14), and
                                ; went again with OSAPI_KEY_MAP's (9.7.3): the
                                ; table is EVEN with both cells and no pad.
                                ; The next three-byte cell brings it back
    nop                         ; ...and it is back, for OSAPI_WM_DORIGIN's
                                ; three (SPEC.md 39.16.4.3): PARITY, never
                                ; executed - nothing falls through the table

%ifdef KERN_MEGA
; kern_mega's DATA SEGMENT WORD (KDS/KES above, kernel/mega.inc), and it is
; HERE, beside the API table, and not with the rest of mega.inc's state on
; purpose: the boot splash calls vid_apply out of `.text` while the rest of
; the kernel image is still on its way in, and vid_apply's KES reads this
; word. Placed at the end of mega.inc it read 0 at that moment - ES became
; segment 0 and the video block was copied over the API table at 0x600+0x179,
; which then took the first package launch down. The front of `.text` is
; the part the early boot already depends on being there.
k_dsel      dw KERNEL_SEG
k_seg0      dw 0                ; low memory's segment: 0, MEGA_SEL_LOW0 in
                                ; protected mode (MEGA_SEG0)
%endif

; =============================================================================
; The debug registry (SPEC.md 57)
;
; How a TEST package reads kernel state that is not an API slot: one word at
; the fixed offset 0060:000E names this list, and each entry is a (tag,
; offset) pair naming a published block in KERNEL_SEG. Tag 0 ends it.
;
; It exists because the fixed-word mechanism does not scale. boot_ticks took
; 0x000C, the mouse instrument took 0x0006 and the disk instrument 0x000E, and
; at that point the first paragraph was full and the fourth had nowhere to go
; - while the alternative, an API slot, is worse: half of these are knob-built
; (`make DISKCNT=1`), and a slot that exists in one build and not another is
; an ABI that depends on a knob (SPEC.md 20.8 rule 4).
;
; The TAG IS THE BLOCK'S OWN FIRST WORD, two ASCII characters, so a reader can
; check that the offset it followed lands on what it asked for - and so a
; human reading `xp` output over QMP can see 'MO' and 'DK' rather than count
; words. Everything past that first word belongs to the section that owns the
; block; this list says only where to look.
;
; A kernel that publishes nothing still has the word, reading 0. Anything a
; reader cannot find, it reports and skips (tests/sysbench does both).
; =============================================================================
dbg_reg:
    dw DBG_TAG_MOUSE, mou_dbg_blk   ; SPEC.md 9.4.2 - unconditional: the port
                                    ; contest is a question about a REAL card,
                                    ; so it has to be in the build the field
                                    ; machine is actually sent
%ifdef STK_DIAG
    dw DBG_TAG_STKD, sd_dbg_blk     ; docs/plans/completed/STACK-SLOTS-PLAN.md - `make
                                    ; STKDIAG=1`, knob-built under 57.2's rule
                                    ; for bprof's reason: it COUNTS
%endif
%ifdef BOOT_PROFILE
    dw DBG_TAG_BPROF, bprof_dbg_blk  ; SPEC.md 15.5 - `make BOOTPROF=1`, and
                                    ; knob-built under SPEC.md 57.2's rule: it
                                    ; COUNTS, which is work a kernel has no
                                    ; other reason to do
%endif
    dw DBG_TAG_CLOCK, clk_dbg_blk   ; SPEC.md 37.92 - unconditional for the
                                    ; same reason: an RTC ladder is a question
                                    ; about silicon nobody here has, and the
                                    ; one machine that has it is sent a
                                    ; knob-free kernel by handover rule
    dw DBG_TAG_VIDEO, vid_dbg_blk   ; SPEC.md 57.4 - and unconditional for the
                                    ; THIRD time for the same reason: whether
                                    ; a second monitor is plugged into a
                                    ; second card is the one question in
                                    ; SPEC.md 39 no emulator can be asked
    dw DBG_TAG_BUILD, kbld_dbg_blk  ; SPEC.md 57.6 - WHICH KERNEL IS THIS. A
                                    ; report that cannot name its own build is
                                    ; a report somebody has to take on trust,
                                    ; and this session lost a day to exactly
                                    ; that: three field disks whose KERNEL.SYS
                                    ; is 88,134 bytes apiece, because the image
                                    ; rounds to a 512-byte rung, so not one row
                                    ; in the report could tell them apart
    dw DBG_TAG_FDD, fdd_dbg_blk     ; SPEC.md 57.5 - and the FOURTH, more
                                    ; plainly than any of them: this block
                                    ; exists BECAUSE no emulator here can be
                                    ; trusted about what a 765 reports for a
                                    ; drive that is not there, so its two raw
                                    ; status bytes have to be in the build the
                                    ; field machine is actually sent
%ifdef DISK_COUNTERS
    dw DBG_TAG_DISK, dsk_dbg_blk    ; SPEC.md 18.94 - `make DISKCNT=1` only
%endif
    dw 0                            ; end of list

; The three snapshot cells above (0x01F8..0x0204) each fill a buffer the
; CALLER owns, and their layouts are ABI like the slot numbers themselves.
; They are declared with the tables they copy - SS_*/SSI_* in instance.inc,
; CLS_* and SK_* in memory.inc - because every one of those layouts is
; derived from MAX_TASKS, INST_MAX or MEM_MAX, and a constant belongs beside
; the table it measures. All of them are mirrored in apps/os88api.inc.
;
; =============================================================================
; The stubs the X, N and cold-SLOT cells reach (SPEC.md 20.3). Each ends in
; retf and restores every segment register it borrowed.
; =============================================================================

; X: ES = the caller's DS, so the kernel routine can reach package data.
; ONE body for every XCELL, entered with BP = the routine to call and the
; caller's BP under the far return (the cell's `push bp`).
api_x:
    push ds                     ; the caller's DS...
    push es                     ; ...and its ES
    push ds
    pop es                      ; ES = the caller's DS
    KDS
                                ; DS = KERNEL_SEG
    call bp
.done:
    pop es
    pop ds
    pop bp                      ; ...and the BP the cell pushed for us. POP
    retf                        ; and RETF touch no flags, so the routine's
                                ; CF answer still survives the return

; api_seg - OSAPI_SEG's XCELL target (kernel size pass 19's T5): osapi_seg
; is a `.cold` body that wants api_x's frame - DS = KERNEL, ES = the caller's
; DS - which was the rare RCX cell's, and the cell stays in the table because
; kern_mega's real-mode bracket writes its twin over it (fsx_rkeep). Eight
; bytes here against the sixteen of the RCX body it was the last user of.
api_seg:  ; STKBALANCE-OK: `push cs / call api_far` is ONE far call - the cold body's retf takes both words
    mov bp, osapi_seg
    push cs                     ; COLD_SEG:BP, the far frame as the door's
    call api_far
    ret

; THE DOOR'S REFUSAL ENTRIES (SPEC.md 20.3.4): a published cell a kernel has
; no body for still holds its index in rd_tab, answering what OSAPI_XREFUSE
; answered in the table - CF = 1, AX = 1, every other register kept - so
; one package binary reaches the same index on every kernel. kern_small's
; xm_copy is those bytes already; kern_small's one RCS refusal
; (OSAPI_VOL_CHECK) needs a `.cold` copy, the kind's far return.
%ifndef KERN_MEGA
 %ifdef KERN_SMALL
api_refuse  equ xm_copy         ; mov ax, 1 / stc / ret (xmem.inc's kern_small)
section .cold
api_refusec:
    mov ax, 1                   ; `cmp al, 2` borrows as `stc` sets CF, and
    cmp al, 2                   ; is the byte that keeps `.cold`'s hot dsk_*
    retf                        ; routines after it at their parity (t_hotpar)
section .text
 %else
api_refuse:                     ; OSAPI_XMEM_SEL's and _XMEM_RUN's index here
    mov ax, 1
    stc
    ret
                                ; ...and OSAPI_FILE_PLACE's, an RN cell whose
                                ; body is kern_mega's alone (SPEC.md 19.12.8):
                                ; its refusal is OSAPI_VOL_STAT's no-volume
                                ; exit, which is `mov ax, FERR_NODISK / stc /
                                ; retf` by that cell's published contract
                                ; (CF = 1, AX = FERR_NODISK = 1) and writes no
                                ; other register - the six `.cold` bytes this
                                ; spelled out again (kernel size pass 21)
api_refusec equ dwf_dskw_vstat.bad ; (FERR_NODISK = 1 asserted below)
 %endif
%ifndef FPG_PARK
osapi_fs_op equ api_refuse      ; kern_small: OSAPI_FS_OP refused, and DISKOPS's
%endif                          ; and the cloner's KDOOR sites answered so
osapi_mem_codesel:              ; ...and OSAPI_MEM_CODESEL's real-mode answer:
    mov ax, dx                  ; the segment is its own code selector; CF iff
    cmp ax, 1                   ; DX = 0 (the INLINE cell it was until kernel
    ret                         ; size pass 19's T5)
%endif

; api_far - the far call to COLD_SEG:BP, built on the CALLER'S stack the way
; driver.inc's drv_pkg_disp builds a driver's (SPEC.md 20.3.2). The 8086 has
; no `call far reg`, so the caller far-calls THIS, which pushes the target
; under that frame and retf's into it; the cold body's own retf then returns
; through the caller's frame, to the instruction after its call. Nothing here
; touches the flags. A TOP-LEVEL label reached by a real far call, for
; drv_pkg_disp's reason: os88ovlchk judges a routine by the returns in its
; extent, and this one's is {retf} - far-called, so consistent.
;
; It wants DS = KERNEL_SEG, which all three callers set first; the `dw` is
; .text data because COLD_SEG is an equate and the 8086 cannot push an
; immediate. Peak stack is four bytes deeper than a plain `call far` for the
; length of the two pushes, and two bytes SHALLOWER than the thunk it
; replaces from the cold body onwards - the thunk's own near return is gone.
api_far:                        ; ovlchk: builds its own far frame - its
                                ; retf is a jump to COLD_SEG:BP, and the BODY's
                                ; retf takes the frame the caller made with
                                ; `push cs / call api_far` (kernel size pass 17)
    push word [api_coldseg]     ; kern_mega too: it boots on an 8088 and stays
    push bp                     ; in real mode there, where a 286's `push imm`
    retf                        ; is not an instruction (kern_mega size pass 3,
                                ; fix8088: D1). `.cold`'s selector is the same
                                ; constant in both of its modes
%ifdef ROM_ADOPT
rom_none:                       ; rom_mfp's seed (below), here so that it
    cmp al, ROMF_FIX            ; extends api_far's code span rather than
    retf                        ; cutting the ROM's `.text` hash into two:
%endif                          ; CF = 1 below FIX, CF = 0 at it
api_coldseg: dw COLD_SEG
%ifdef KERN_MEGA
k_kcode:    dw KERNEL_SEG       ; PUSH_KCODE's word (the code selector 0x0060
                                ; in protected mode, the segment in real)
            db 0                ; PARITY PAD, never executed: api_far grew a
%endif                          ; byte, and gfx_blit4..kbm_isr keep an EVEN
                                ; shift (fix8088; the pads in kbm_isr's and
                                ; sch_rhook's tails are its two partners)
%ifdef ROM_ADOPT
; THE ROM'S MODULE DOOR (docs/plans/ROM-PLAN.md 3.4.4), written by the ROM
; itself when it adopts this kernel at boot (and by the HMA image's, HMA-PLAN).
; `.text` and not `.bss` for api_name's reason: it is written before anything
; could clear `.bss`, by code that is not ours. ITS SEED IS A DOOR TOO:
; rom_none answers the way a ROM that holds nothing would - SIZE, COPY and PKG
; refused, FIX done because there is nothing to re-point - so mod_need and
; ui_sys_open call it unconditionally instead of asking [api_coldseg] first
; (kernel size pass 12: three 8-byte tests for one 3-byte door). The HMA's
; functions are never asked of it: each caller tests HMA_SEG first.
rom_mfp:    dw rom_none, KERNEL_SEG
%endif
%ifdef ROM_COLD
; ...and the word that says how far the heap floor fell (mem_floor_ax): one
; that names the `.vgabuf` rung, so it reads VGABUF_RAM as built and COLD_RAM
; once a ROM or the HMA has adopted the kernel - rp_walk moves every such word
; to the bottom of the dead cold rung - and VGABUF_RAM - COLD_RAM is exactly
; COLD_PARA. kern_big HAS one already, vga12.inc's planar decoder loading DS,
; and its immediate is read in place; a kernel with no decoder has this
; (kernel size pass 12: 4 bytes for the 10 of a compare and a subtraction)
%if VGABUF_PARA
 %ifdef COLD_SLIDE                ; ...and when the decoder is in the VGA rung
rom_vgabw0: dw VGABUF_SEG       ; (MOVABLE-COLD-PLAN 2) the word is `.text`'s
rom_vgabw   equ rom_vgabw0      ; own, which the decoder loads: mem_floor_ax
 %elifdef KERN_MEGA               ; reads it on a machine that dropped the rung
rom_vgabw0: dw VGABUF_SEG       ; kern_mega: the floor's word alone, the
rom_vgabw   equ rom_vgabw0      ; decoder loading [mega_vbsel] (mega.inc)
 %else
rom_vgabw   equ vga_pr_bufw
 %endif
%else
rom_vgabw0: dw VGABUF_SEG       ; (a name of its own: tools/os88rom.py reads
rom_vgabw   equ rom_vgabw0      ; data labels off the source, both arms, and
%endif                          ; kern_big's word is code it must hash)
%endif

; N: the name at the caller's DS:SI is staged into kernel scratch first,
; because ES:BX belongs to the caller's data buffer and cannot carry it.
; ONE body for every N cell, entered with BP = the routine to call - and
; every N target is a file door in a cold module, so this body far-calls it
; through api_far and there is no near N body at all.
;
; inst_vol_enter - "resolve this in the CALLING INSTANCE's directory"
; (SPEC.md 19.2.1) - used to be a per-cell argument, and all seven cells
; passed 1. It is what an N cell IS, so it is unconditional here.
; api_fdlg_open is NOT one of these cells - see the stub below it, and the
; reason there is why this body cannot serve it: every one of these names is
; MANDATORY, so the stage is unconditional too.
; The caller's DS and SI stay banked across the far call, IN THAT ORDER:
; dwsf_dskw_write_seq reads the DS there for WSEQF_SYS's fence (18.4.9), at
; API_RN_DSOFF past its own BP once it has pushed BX and BP - the frame is
; BP, BX, api_far's IP and CS, the caller's SI, the caller's DS. The rare
; door's RN body (rd_k4) builds the same frame, so one number serves both
; (abi-4, kernel size pass 19).
API_RN_DSOFF equ 10
api_nc:                         ; THE NCELL's entry (OSAPI_FILE_READ_SEQ, the
    call api_nb                 ; one N cell a real-mode bracket keeps): BP =
    pop bp                      ; the .cold door, the caller's BP under the
    retf                        ; far return; the door's RN kind calls api_nb
api_nb:  ; STKBALANCE-OK: `push cs / call api_far` is ONE far call - the cold body's retf takes both words (the door's RN kind and api_nc call this, so the frame above is one frame)
    push ds
    push si
    call api_cpname             ; caller DS:SI -> KERNEL:api_name, <= 13 bytes;
                                ; the caller's ES (the buffer) and DI (which
                                ; the callee may need) come back from it
    KDS
                                ; DS = KERNEL
    call inst_vol_enter         ; this instance's own folder (SPEC.md 19.2.1);
    mov si, api_name            ; preserves every register and the flags
    push cs                     ; COLD_SEG:BP, the cold file door (the far
    call api_far                ; frame as api_seg's)
    pop si
    pop ds
    ret

; -----------------------------------------------------------------------------
; api_fdlg_open - slot 0x00D6. The N stub's shape with ONE difference, and it
; is why this cannot be an N cell (api_nb): every other N cell's name is an
; argument the operation cannot run without, and THIS one's is optional -
; SPEC.md 38.6 publishes SI as "a default name, or 0", and fdlg_open_x tests
; it (`or si, si / jnz .setname`) to choose between the caller's default and
; SPEC.md 38.10's "the name this application last picked".
;
; Staged unconditionally, that 0 became `api_name` - a kernel address, never
; zero - holding whatever the copy found at the CALLER's offset 0, which for a
; package is its own 32-byte header (SPEC.md 20.2). So an app that asked for
; no default got `O8` and the version bytes in the name box, and fdlg_open_x's
; remembered-name arm (fdlg_hidx) was unreachable from any package: the
; branch that calls it cannot be taken through a stub that never leaves SI
; zero. Four of the six packages that use
; the dialog ask for no default - Tracker, Frotz (twice) and ModPlug (twice,
; Open and PlayList > Add...) - so this was every one of them.
;
; It takes no V for the reason the macro's header gives: fdlg_open_x's .seed
; decides where a DIALOG opens, and a volume switch underneath it would
; pre-empt that.
; -----------------------------------------------------------------------------
api_fdlg_open:
    push ds
    push si
    or si, si
    jz .nodef                   ; "no default": the ZERO is the argument, so it
    call api_cpname             ; must reach fdlg_open unstaged and unchanged -
                                ; and the caller's ES (the buffer) and DI (an
                                ; input: the completion proc's offset) come
                                ; back from it
    mov si, api_name            ; a kernel offset, so it survives the DS switch
.nodef:                         ; (SI is 0 already on the `jz` that brings it
.go:                            ; here - kernel size pass 15, -4)
    KDS
                                ; DS = KERNEL
    call COLD_SEG:fdf_fdlg_open
    jmp short api_ff_go.tail    ; ...and api_ff_go's `pop si / pop ds / retf`,
                                ; this stub's own three bytes (kernel size
                                ; pass 21, -1: a dialog's open, not a listing)

; -----------------------------------------------------------------------------
; api_gfx_save / api_gfx_rest - slots 0x0508 / 0x0510 (SPEC.md 5.3)
;
; gfx_save and gfx_restore have been in this kernel since the menu save-under
; and are on BOTH builds - unlike gfx_blit1, which is kern_big only - so what a
; package was missing was the CELL and not the code. The one thing it was also
; missing is the test the kernel's own callers owe them: GFXDENTERR puts the
; whole shape on the display holding the top-left (SPEC.md 39.14.6), so a
; straddling rect banks one display's half and, on the way back, leaves the
; other display's half STALE. wm_su_take asks vid_span_one for exactly this
; reason; a package has no published way to ask, so the cell asks for it.
;
; Refusing is the whole answer rather than a shortcoming: a caller that gets
; CF = 1 repaints, which is what it did before it had this cell at all
; (SPEC.md 12.4's [menu_sseg] = 0 rule, one layer out).
;
; vid_span_one takes AX/BX/CX/DX inclusive - the same four registers these two
; take - so the guard needs no frame, and gfx_save/gfx_restore preserve all
; four, so the caller's rect survives for the restore.
; -----------------------------------------------------------------------------
api_gfx_save:
%ifdef KERN_BIG
    call vid_span_one           ; ...and only kern_big HAS a second display to
    jc .no                      ; straddle: vid_span_one is inside that build's
%endif                          ; guard because the extended desktop is, so on
    call gfx_save               ; the small kernel the question cannot arise
    clc                         ; and the cell is five bytes lighter
.no:                            ; (vid_span_one's CF = 1 is the refusal as it
    ret                         ; stands: no `stc` of its own)

api_gfx_rest:
%ifdef KERN_BIG
    call vid_span_one           ; symmetric with the save on purpose: a
    jc .no                      ; contract that refuses on one side and not
%endif                          ; the other is the kind that costs somebody a
    call gfx_restore            ; day
    clc
.no:
    ret

; -----------------------------------------------------------------------------
; api_file_find - slot 0x015F (X). in CX = ordinal, ES:DI = a DSK_FIND_SZ
; buffer; out CF=0 with it filled and CX = the next ordinal (SPEC.md 19.7.1)
;
; An X stub because the buffer is the caller's, and it is the same fence as
; api_file_write_sys below in its OTHER direction: a driver may SEE hidden and
; system entries, a package may not. The two together are one boundary rather
; than two rules - a package can neither find a system file here nor create
; one there - which is what keeps SPEC.md 19.6 true as a sentence and not
; merely as a list of blocked entry points.
;
; It resolves in the CALLING INSTANCE's directory (SPEC.md 19.2.1), like every
; other name-taking cell: "list the current directory" has to mean the same
; directory that OSAPI_FILE_READ would resolve a name in, or a package would
; enumerate one folder and open files from another.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; api_file_find_raw - slot 0x01DD, and api_file_find's twin in one respect
;
; **THE SIZE, AND NOTHING ELSE.** A compressed file has two of them (SPEC.md
; 20.14.3): what it occupies and what it expands to. `api_file_find` answers
; the second, because an application sizes its claim from +18 and then reads
; the file with OSAPI_FILE_READ, which expands it. A COPIER wants the first -
; OSAPI_FILE_READ_AT delivers the packed bytes, so the packed length is the
; number that describes what it is about to move.
;
; It exists because the record has nowhere to put both. `OSAPI_FIND_SZ` is 24
; and published, so a caller's buffer is 24 bytes wide and growing it would
; write past one; and asking per file with a second call would put a directory
; walk on every entry of every listing. A second CELL over the same walk costs
; a slot and nothing per entry.
;
; **Bit 0 of +22 still means COMPRESSED**, on both cells, because that is a
; fact about the FILE rather than about which number was reported - and a
; caller knows which it got from which cell it called.
;
; The fence is unchanged: hidden and system entries go to a DRIVER and not to
; a package, on this cell exactly as on the other one (SPEC.md 19.6.1).
; -----------------------------------------------------------------------------
api_file_find_raw:
    mov ax, 1                   ; AL is not an input here (CX and ES:DI are)
    jmp short api_ff_go         ; and the fence below spends it anyway, so it
                                ; carries the raw flag across the one prologue;
                                ; AH = 0 the ORDINAL walk
api_file_find_seq:              ; SPEC.md 19.7.1.1: AL is the CALLER's raw
    mov ah, 1                   ; choice, AH = 1 the TOKEN walk - dsk_find_x
    db 0xA9                     ; reads it, the fence leaves AH alone. `test
                                ; ax, imm16` over the `xor` below
api_file_find:
    xor ax, ax                  ; AL = 0 the expanded size, AH = 0 by ordinal
api_ff_go:
    push ds
    push si
    push bx
    mov bx, ds                  ; the caller's segment, for the fence
    KDS
                                ; DS = KERNEL
    mov [dsk_fdraw], al
    call inst_vol_enter         ; this instance's own folder; preserves
                                ; everything including the flags
%ifndef OS88_DRIVERS
    xor al, al                  ; kern_small: no segment is a driver's, so no
%else                           ; caller may see them (kernel size pass 11)
    call COLD_SEG:dvf_drv_owns_seg ; CF = 0: a loaded driver, so it may see the
    sbb al, al                  ; system files it is going to have to copy.
    inc al                      ; CF straight into AL without a branch: `sbb
                                ; al,al` is 0 for CF=0 and 0xFF for CF=1
                                ; whatever AL held, and `inc al` makes that 1
                                ; and 0 - the same answer, two bytes shorter
                                ; and with no jump. AL is not an input here
                                ; (CX and ES:DI are), and CF SURVIVES: on the
                                ; 8086 AL-AL-CF borrows exactly when CF was
                                ; set, so `sbb al,al` gives CF back unchanged
                                ; and `inc` does not touch it - which matters
                                ; only in that it is dsk_find_x's OUTPUT below
                                ; and never its input.
%endif
    pop bx
    call COLD_SEG:dsk_find_x
.tail:                          ; THE SHARED `pop si / pop ds / retf` of the
    pop si                      ; name stubs - api_fdlg_open's, kern_big's
    pop ds                      ; api_file_write_sys and api_file_rename jump
    retf                        ; here; FILE_FIND, the per-entry one, falls in

; -----------------------------------------------------------------------------
; api_file_path - a door cell (X). in ES:DI = the caller's buffer, CX = its
; size; out CF=0 with the path written and CX its length, else AX = FERR_*
;
; An X cell (not a JSLOT like api_file_find, which does its own segment work):
; api_x has already put the caller's DS in ES and KERNEL in DS, and reaches
; here with a NEAR call - so this stub is inst_vol_enter, the walk, and a near
; `ret`. It begins with inst_vol_enter so the walk starts from where THIS
; instance believes it is standing rather than from wherever the volume was
; last dragged (SPEC.md 19.2.1). **That call is the ONE "is this the same
; disk?" in the whole operation**: dsk_path walks with dsk_dirw_start/get,
; which take a cluster and stand nowhere, so no level of the walk mounts and
; none re-reads LBA 0 (SPEC.md 19.2.4).
;
; There is no driver fence on this cell. The other two file cells have one
; because they can NAME a hidden or system file; a path names directories the
; caller is already standing inside, and a package that could not see its own
; folder's name could not have been launched from it.
; -----------------------------------------------------------------------------
%ifndef KERN_SMALL
api_file_path:
    call inst_vol_enter         ; preserves everything, including the flags
    call COLD_SEG:dsk_path_x    ; ...and this banks every register it does
                                ; not answer in, so the stub banks none
    ret                         ; NEAR. api_x reaches every X cell with
                                ; `call bp` and does the segment work itself -
                                ; ES = the caller's DS, DS = KERNEL - so a
                                ; stub here neither loads a segment nor
                                ; returns far. A `retf` popped one word too
                                ; many and returned into nothing, which
                                ; presented as a second window whose title
                                ; read as machine code
%else
api_file_path equ xm_copy       ; kern_small carries the cell and no walker
                                ; (SPEC.md 19.2.4.3): no package on its disks
                                ; calls this, and every caller tests CF. Its
                                ; answer, AX = FERR_NODISK (1) and CF = 1 from
                                ; a near `ret`, IS xm_copy's bytes, so it is
                                ; that routine rather than a second copy of it
                                ; (api_refuse's precedent; -5 on kern_small).
                                ; Its parity pad went in kernel size pass 21
                                ; with vid_reboot's (vidsel.inc), the other odd
                                ; byte ahead of the hot routines: -2, an even
                                ; shift for everything after both
%endif

; -----------------------------------------------------------------------------
; api_file_write_sys - slot 0x015C, and the ONE fenced cell (SPEC.md 19.6.1)
;
; dskw_write for a file that belongs to the KERNEL: hidden, system and (bar
; SYSTEM.CFG) read-only, which is what makes an installed volume a SYSTEM
; volume rather than a folder with the same bytes in it.
;
; SPEC.md 19.6 says this entry point must never get an API slot, and the
; reason it gives is the test to apply: "a package cannot make a file the
; user can neither see nor delete". That is a statement about PACKAGES, and
; it still holds - the fence below refuses one. A DRIVER is the other species
; (SPEC.md 51): drv_tab is a fixed kernel-side table of known files, a .DRV
; carries header version DRV_VER which ld_check_hdr refuses for an application, and
; disk_mount types only *.O88 as launchable - so the set of things that can
; ever be a driver is decided when this kernel is built and a user cannot add
; to it. That is a real boundary rather than an honour system, which is why
; 19.6's rule is narrowed here rather than dropped.
;
; The fence is drv_owns_seg, and the precedent is SPEC.md 51.7's spawn fence:
; ES is the caller's DS stamped by the stub convention (SPEC.md 20.3), and a
; package's DS is its own segment, which is never a drv_tab row. It is an
; IDENTITY test, not a containment one.
;
; BX is banked across it because BX is the caller's DATA BUFFER offset here -
; the fence needs a register and that one is live.
;
; Its other half, OSAPI_FILE_APPEND_SYS, was the SAME cell with a different
; tail - a far pointer in .text, [api_sysfp], naming which dskw_ verb ran - and
; it had no caller left: HDD.DRV's installer appends through
; OSAPI_FILE_WRITE_SEQ with WSEQF_SYS, behind this same fence (SPEC.md
; 18.4.9). Kernel size pass 19 withdrew it (SPEC.md 20.3.1), and with one verb
; there is no pointer to choose it: the tail is a direct far call.
; -----------------------------------------------------------------------------
%ifndef OS88_DRIVERS
api_file_write_sys:             ; kern_small: the fence refuses EVERY caller,
    mov ax, FERR_PROT           ; no segment being a driver's - so the cell
    stc                         ; is .refuse's answer and nothing else, every
    retf                        ; register .refuse gave back untouched
%else                           ; (kernel size pass 11)
api_file_write_sys:
    push ds
    push si
    call api_cpname             ; caller DS:SI -> KERNEL:api_name, <= 13 bytes
                                ; (ES - the buffer - and DI kept). FIRST, as
                                ; api_nb (the N body) does it: the copy reads
                                ; the name through the caller's DS, so it runs
                                ; BEFORE anything touches DS. The first
                                ; version of this stub switched for the fence
                                ; and never switched back - so it staged 13
                                ; bytes of KERNEL image as the file name -
                                ; and the fix was a `push ds / pop ds` round
                                ; the fence and a second KDS, which staging
                                ; first does not need (kernel size pass 21,
                                ; -4; a refused caller's name is staged and
                                ; dropped, which no file call can see: they
                                ; are all the UI task's, SPEC.md 20.6 rule 7)
    push bx                     ; the caller's buffer offset: live, and
    mov bx, ds                  ; drv_owns_seg wants a register
    KDS                         ; DS = KERNEL: the fence reaches drv_tab
    call COLD_SEG:dvf_drv_owns_seg
    pop bx
    jc .refuse
                                ; NO V (SPEC.md 19.2.1): the installer names
                                ; the volume it is building and must not have
                                ; its own instance's folder put underneath it
    mov si, api_name
    call COLD_SEG:dwf_dskw_write_sys
    jmp short api_ff_go.tail    ; the name stubs' one `pop si / pop ds / retf`
                                ; (kernel size pass 21, -1)
.refuse:                        ; DS is already KERNEL; unwind what is left
    mov ax, FERR_PROT           ; the same answer DSKW_PROT gives a package
    stc                         ; that names a system file: it is protected,
    jmp short api_ff_go.tail    ; and from out there that is the whole truth
%endif                          ; OS88_DRIVERS

; ...and the two-name case, which needs DI as well and so is written out
api_file_rename:
    push ds
    push si
    push di
    push es
    push di                     ; bank the new-name pointer across the first
    call api_cpname0            ; copy, which needs DI itself - the old name,
                                ; and ES = KERNEL for the second from here
    pop si                      ; SI = the caller's DI = the new name
    push di                     ; ...and it lands where the old one's NUL
    call api_copyname           ; left DI: at most 13 + 13 bytes, which is
    pop di                      ; api_name and api_name2 (kernel size pass
    pop es                      ; 21, -4: the two `mov di, api_name2`)
    KDS
                                ; DS = KERNEL
    call inst_vol_enter         ; V, as the three above (SPEC.md 19.2.1):
                                ; BOTH names resolve in the calling
                                ; instance's directory, which is the only
                                ; reading of a rename that makes sense
    mov si, api_name            ; DI = the staged new name, from the pop
    call COLD_SEG:dwf_dskw_rename
    pop di
    jmp short api_ff_go.tail    ; ...and the name stubs' shared three (-1)

; -----------------------------------------------------------------------------
; api_copyname - stage a NUL 8.3 name across the segment boundary
; in:  DS:SI = the caller's name, ES:DI = kernel scratch (13 bytes)
; out: nothing; the copy is NUL-terminated even if the source was not - a
;      package cannot make this run on
; clobbers: SI and DI, which the copy spends and does NOT put back. AX and CX
;      come back the caller's, because both are still ARGUMENTS at every one
;      of the four call sites; SI and DI are dead at all four - each
;      overwrites both on the instruction after the call, and each banked the
;      caller's pair in its own prologue. A FIFTH call site has to read this.

; --- resident shims the overlay far-calls (see the contract above) ----------
; Four bytes each. A routine gets one only because an overlay entry needs it
; and it has to stay resident for its own reasons. (It used to name
; dsk_vol_slot here, "because every zone painter calls it on every repaint" -
; but the painters near-call dsk_vol_slot_x in `.cold`, and the `.text` thunk
; had desk_init as its only caller; it is gone.) (This sentence used to open with
; `xm_arm`, which moved into XMEM.DRV with SPEC.md 41.12 and has had no shim
; below - and no existence in kernel/ - since.)
%ifdef BOOT_MARK
ovw_mark_stamp:     call mark_stamp     ; SPEC.md 15.5's marker, reached from
                    retf                ; the OVERLAY (37.95). The MARK macro
                                        ; itself cannot go there: it puts the
                                        ; index byte in the instruction stream
                                        ; and mark_here reads it `cs:`, which
                                        ; is the KERNEL's segment inside
                                        ; mark_here and the BLOB's at the call
%endif
                                ; (ovw_desk_rowcalc, `call desk_rowcalc /
                                ; retf`, stood here: desk.inc's overlay
                                ; caller far-calls desk_rowcalc_x itself now,
                                ; as kmain_o does - that body already ends in
                                ; a far return. Size pass 9, -4 resident)
%ifdef BOOT_PROFILE
ovw_bprof_mark:     call bprof_mark
                    retf
%endif
%ifdef SCH_QUANTUM
ovw_sch_fast_on:    call sch_fast_on
                    retf
%endif
%ifdef BANDCOMP
ovw_band_init:      call band_init
                    retf
%endif
; (ovw_dock_geom went in kernel size pass 13: vid_init, in the blob, reaches
; dock_geom through spw_near with the BP it already banks)
; ...and the MOUSE's (SPEC.md 9.4.7). mouse_init's boot half is in the
; overlay (`.boot3` on kern_small, kern_big and kern_emu - HIBER-RESUME-PLAN B2) and everything mou_hotplug or mouse_unhook can reach stayed resident,
; so the port writers the probe uses and the round counter it resets are edges
; that cross. They had five shims here; they go through viddet.inc's spw_near
; now, from overlay-side stubs in mouse.inc (kernel size pass 8), and what is
; left is the two knob builds' own.
%ifdef MOU_DIAG
ovw_mdb_rxb:        call mdb_rxb        ; SPEC.md 9.4.6.5's wire counter, which
                    retf                ; mou_idbyte reaches from the overlay.
                                        ; Knob-only, so it costs a shipped
                                        ; kernel nothing at all
%endif
%ifdef KERN_BIG                 ; the PS/2 half is kern_small's absent one
%ifdef KERN_EMU
ovw_mou_lockon:     call mou_lockon     ; ...and one for SPEC.md 9.11:
                    retf                ; vmm_boot_x settles the contest on the
                                        ; backdoor and has to retire the UARTs
                                        ; from `.boot2`, where it and mouse_init
                                        ; both are. The five that stood above were
                                        ; mouse_init's; THIS ONE IS
                                        ; kern_emu's, because vmm_boot_x is its
                                        ; only caller and that routine does not
                                        ; exist on the other builds (SPEC.md
                                        ; 9.11.7). A wrapper whose callee is
                                        ; compiled out is 4 bytes of overlay
                                        ; nothing can reach
%endif
%endif
; (ovw_font_run_x went in kernel size pass 13 too: spl_mdraw, its one caller,
; reaches font_run_x - the ES:SI entry, since SPEC.md 15.6's status line is
; composed into the OVERLAY and reached ES:CS - through spw_near)

; ...AND THE CLOCK'S FIVE ARE DOWN TO TWO (SPEC.md 37.94). The five were port
; helpers that the READ path (overlay) and the WRITE path shared, and the
; write path was resident. It is not any more - it is in CTRL.DRV - so three
; of the five lost their last near caller in `.text` along with it, and their
; bodies simply end in `retf` now and are far-called by name (SPEC.md 2.6.1).
; That is not a saving of twelve bytes so much as a statement the BUILD makes:
; os88ovlchk refuses a near call to a retf body, so "resident only because two
; other address spaces need me" is checked rather than commented.
;
; What is left is the two that clk_ns_stamp - itself one of the survivors -
; NEAR-calls, so neither can say it that way. They are `cw_` and not `ovw_`
; because `ovw_` names the overlay and the overlay is no longer the caller
; that matters: CTRL.DRV reaches these all session, the overlay for one boot.
; (cw_clk_ns_put and cw_clk_tobcd went with them in kernel size pass 9: the
; port helpers are a copy in each image now, near-called - SPEC.md 37.94.)
; -----------------------------------------------------------------------------
api_cpname:                     ; ...the same into KERNEL:api_name, and the
    push es                     ; caller's ES and DI KEPT: three of the four
    push di                     ; callers banked both around the call and put
    call api_cpname0            ; them back on the next instruction, so the
    pop di                      ; bank is here once (kernel size pass 16, -6).
    pop es                      ; The fourth, the rename, wants ES = KERNEL
    ret                         ; and DI spent for its second copy: cpname0
api_cpname0:                    ; ...what that one wants, and the
    KES                         ; three instructions it would write out ahead
    mov di, api_name            ; of it (ES = KERNEL on the way out)
api_copyname:
    push ax                     ; AX and CX ONLY, and both are arguments the
    push cx                     ; caller is still carrying: AX is DX:AX's low
    cld                         ; half for READ_AT and AL for RMDIR, CX the
                                ; byte count for WRITE/READ/APPEND. SI and DI
                                ; are SPENT - api_cpname banks DI for three of
                                ; the four callers, and every one of them has
                                ; banked SI in its own prologue
    mov cx, 13
.c:
    lodsb
    stosb
    or al, al
    jz .done
    loop .c
    mov byte [es:di-1], 0
.done:
    pop cx
    pop ax
    ret

api_name:                       ; ...and the STACK-OVERFLOW PANEL's two
sch_dpcol:  dw 0                ; words (SPEC.md 8.8): the pen x and one hex
sch_dphc:   db 0, 0             ; digit as a string. The panel ends in `hlt`
            times 13 - 4 db 0   ; with nothing after it to stage a name, so
                                ; they live here and not in .bss (kernel size
                                ; pass 20, -4). Staged names (.text, not .bss: the file
api_name2:  times 13 db 0       ; slots are not reached before kmain, and
                                ; by then .bss is zero as well). The rename's
                                ; second name follows the first's NUL, so
                                ; this is api_name's second 13 bytes
%if api_name2 - api_name != 13
  %error "api_file_rename stages two names of up to 13 bytes into api_name's 26"
%endif
; THE BLOB'S FAR POINTER, and there is exactly one of it (SPEC.md 2.9.6). The
; loading screen and the boot overlay are two sections of one image at one
; address - stage 2 copies the whole rung to HEAP_SEG and publishes the segment
; here - so `SPLCALL splf_step` and `SPLCALL ovl_clk_init` are the same
; instruction pair through the same dword, and the two macros differ only in
; which half of the blob they read well at. The overlay used to have a pair of
; its own seeded FAT_SEG, because it lived in the FAT window until MARK 12.
;
; ONE DWORD AND A MACRO rather than a dword per entry: the segment half is
; written once, by stage 2, and the offset half per call - four bytes of .text
; for the pointer instead of four per site. It is .text and not .bss because stage 2
; writes the segment half BEFORE kz_all, into the plain head kz_all leaves
; alone: a .bss word would be expanded over (SPEC.md 2.9.13).
;
; ZERO IS "NO BLOB", and it is the seed and the retirement value both. Every
; far call through this pair is behind that test - SPLCALL, OVLCALL(C),
; and sch_isr's copy - and BLOBCALL is the only call that skips it,
; from inside the blob, where the blob is aboard by construction. That guard is
; what makes a kernel started some other way survive a spl_step; the pointer's
; seed never was. It used to be COLD_SEG:mod_gone, tested with `jbe` - which
; was right only because `.cold` sits BELOW every heap segment, and is wrong
; the moment `.cold` is found in ROM above it (docs/plans/ROM-PLAN.md 3.3).
; Zero names no segment at all, so the test is the same in `.text`, the blob
; and `.cold`, and `cmp word [m], 0` is a byte shorter than an imm16 compare.
spl_fp:     dw mod_gone
spl_fseg:   dw 0

; ...AND AN INTERRUPT MAY NOT BORROW THAT WORD (SPEC.md 15.3.8.3). SPLCALL
; stages its target in [spl_fp] and does the `call far` two instructions later,
; so IRQ0 landing in that window with a SPLCALL of its own sends the MAIN
; LINE's call to the interrupt's target instead. The window is a couple of
; microseconds of every SPLCALL and a boot makes about two hundred of them, so
; it is roughly one boot in fifty - which lands dsk_xfer's per-sector notch on
; the loading screen's animation, silently, and never twice in the same place.
;
; sch_isr therefore stages its own, and copies the segment at call time rather
; than mirroring it: [spl_fseg] is written once when stage 2 publishes the blob
; and once when kmain gives it back, and the copy is two instructions.
spl_ifp:    dw mod_gone
spl_ifseg:  dw 0


; =============================================================================
; Boot (SPEC.md 15)
; =============================================================================

; BPMARK - one phase boundary of the boot profile (SPEC.md 15.5). Nothing at
; all without `make BOOTPROF=1`, which is what lets the marks sit in kmain's
; own line-by-line order instead of in a table somewhere else that has to be
; kept in step with it. bprof_mark preserves the flags as well as every
; register, so a mark may go between any two calls here without changing what
; either of them did.

; BLOBMARK - MARK's twin for a body that lives in the BLOB (SPEC.md 9.4.7)
;
; MARK puts the index BYTE IN THE INSTRUCTION STREAM and mark_here reads it
; `cs:` - which is KERNEL_SEG inside mark_here and the BLOB's segment at an
; overlay call site, so the plain macro reads the wrong memory from `.boot2` and
; then returns to the wrong place. The index goes in AL here and mark_stamp is
; reached through ovw_mark_stamp, which is a far shim.
;
; It lived in clock.inc while clk_init was its only user. mouse_init's eight
; sites joined it, and mouse.inc is %included first - so it is here, beside the
; macro it is the twin of, which is where it should have been anyway.
;
; NOTHING WITHOUT `make BOOTMARK=1`, like every other MARK - and it carries
; BOOTHALT's arm too, which it did not while it had one user: markers 40-47 are
; mouse_init's, and a machine that hangs in the mouse probe is exactly what
; BOOTHALT= is reached for.
%ifdef BOOT_MARK
%macro BLOBMARK 1
    push ax
%if ((%1) % 5) == 0
    mov al, (%1) | 0x80         ; every fifth block is the tall one
%else
    mov al, (%1)
%endif
    call KERNEL_SEG:ovw_mark_stamp
    pop ax
%ifdef BOOT_HALT
%if (%1) == BOOT_HALT
    cli                         ; `make BOOTHALT=n`, exactly as MARK below
%%hlt:
    hlt
    jmp short %%hlt
%endif
%endif
%endmacro
%else
%macro BLOBMARK 1
%endmacro
%endif

%macro MARK 1
%ifdef BOOT_MARK
    call mark_here              ; **FOUR BYTES A SITE, NOT FIVE.** The index
%if ((%1) % 5) == 0             ; used to ride in AL - `mov al, imm8` and a
    db (%1) | 0x80              ; `call`, five bytes forty-two times over - and
%else                           ; it rides in the instruction stream instead:
    db (%1)                     ; mark_here reads the byte its own return
%endif                          ; address points at and steps past it. 42 bytes
                                ; back for 20 spent, and it was worth doing
                                ; because THIS build has the smallest ceiling
                                ; in the tree (SPEC.md 15.1.1) - so it is the
                                ; one that decides whether a feature fits
%ifdef BOOT_HALT
%if (%1) == BOOT_HALT
    cli                         ; `make BOOTHALT=n`: STOP here, so a machine
%%hlt:                          ; that would otherwise reset or loop cannot -
    hlt                         ; the screen stays up to be read, and a boot
    jmp short %%hlt             ; that still goes round proves this was never
%endif                          ; reached
%endif
%endif
%endmacro


%macro BPMARK 1
%ifdef BOOT_PROFILE
    mov al, %1
    call bprof_mark
%endif
%endmacro

; SPLCALL - one entry into the blob, wherever stage 2 put it (SPEC.md 2.9.6).
; It reaches the loading screen and the boot overlay's blob half alike: since
; SPEC.md 2.9.14 those are one section, and the blob's old OVLCALL/OVLGATE/
; OVLGATE1 names - the same instructions under a second name - went with the
; split (OVLCALL is the WINDOW half's entry now, below). There is no ordering
; rule left to get wrong - the overlay used to be at FAT_SEG until MARK 12 and
; reached by an immediate `call FAT_SEG:` before it, which was silent in both
; directions.
;
; **THE GUARD IS THE KERNEL'S, AND IT HAS TO BE** (SPEC.md 2.9.5.1). Every entry
; in the blob already tests [spl_live] as its first instruction - but that test
; is inside the blob, and since kmain gives the blob back to the heap after
; spl_finish those instructions are somebody else's memory. So the test moves to
; this side of the far call.
;
; Retiring the POINTER instead does not work, and the way it fails is the reason
; this comment is long. `mov word [spl_fp], %1` writes the OFFSET half only, so
; a pair aimed at a resident `retf` survives exactly until the next call site
; overwrites the offset with a blob one - and the call then lands at
; KERNEL_SEG:3, which is `cold_entry`'s padding. disk.inc's per-sector
; `SPLCALL splf_step` runs for the life of the machine, so that was every disk
; access after the first desktop frame.
;
; **TWENTY bytes a site** (pushf 1 + cmp word 6 + jbe 2 + mov word 6 + call far
; 4 + popf 1), and the flags are banked across them because the
; busiest caller is inside dsk_xfer's run loop with its own CF in flight.
; Nothing in here is a CODE reference - only DS-relative data - so it drops into
; `.text`, `.cold` and `.boot2` unchanged, and those three are three
; address spaces (SPEC.md 2.6). It is the portable form and the expensive one.
;
; SPLGATE / SPLGATE1 / SPLSTUB AND THE GATE THEY SHARED ARE GONE (BOOT3-PLAN
; wave 4): `.text`'s one shared copy of this test, `spl_gate`, 3 bytes a site
; plus a stub per shared target, which kmain's eleven boot calls once used.
; Its last two sites were kmain's `SPLGATE1 kmain_o` and dkb_geom's, and both
; are `call B3_SEG:` now - kmain_o and ovl_dock_geom are `.boot3`'s, at a
; constant segment, so there is no pointer to stage and kmain needs no test
; (dkb_geom keeps its own). 9 bytes a site became 5, and the 14-byte gate went.
%macro SPLCALL 1
    pushf
    cmp word [spl_fseg], 0
    je %%dead
    mov word [spl_fp], %1
    call far [spl_fp]
%%dead:
    popf
%endmacro

; SPLCALLC - the CF-RETURNING form, and the one entry that needs it (SPEC.md
; 2.9.5.4). The macro above BANKS THE FLAGS, so a blob entry that
; answers in CF has its answer thrown away at the `popf` and every `jc` after
; one reads the caller's own carry instead. `drv_boot`'s `ovl_cfg_load` is the
; only such entry in the tree.
;
; It is a second name rather than a change to SPLCALL because the banking is
; load-bearing where it is: the busiest caller is `dsk_xfer`'s per-sector
; `SPLCALL splf_step`, inside a run loop with its own CF in flight. **This form
; must never go there.**
%macro SPLCALLC 1
    cmp word [spl_fseg], 0      ; the blob's sentinel is 0 (SPEC.md 2.9.5.1,
    je %%dead                   ; ROM-PLAN 3.3)
    mov word [spl_fp], %1
    call far [spl_fp]
    jmp short %%done
%%dead:
    stc                         ; a retired blob means "the defaults stand",
%%done:                         ; never "a record was read"
%endmacro


; OVLCALL - into the WINDOW half, `.ovl` (SPEC.md 2.5.3; it was OVWCALL and
; `.ovlw` until SPEC.md 2.9.14 gave the name back). A plain far call, where the
; blob half needs a pointer pair: `.ovl` lands on FAT_SEG, which is a CONSTANT
; this assembly knows, so there is nothing to publish and nothing to retire.
; There is no liveness guard either, and that is the trade - the blob half can
; refuse a late call through [spl_fseg] (SPEC.md 2.9.5.1) and this half cannot,
; because the bytes are simply forfeit. tests/ovlrefs.txt is what stands in for
; it: every reference into either half is registered with the reason it runs in
; time, and os88ovlchk asks the two halves different questions.
%macro OVLCALL 1
    call FAT_SEG:%1
%endmacro

; OVBCALL - into whichever half THIS BUILD put the body in (SPEC.md 2.5.3.2).
; A boot-only body that finishes before the first mount may live in EITHER
; half, and the two kernels answer differently: kern_big puts the OVBCALL
; bodies in `.ovl`, kern_small in `.boot3` (the blob until BOOT3-PLAN wave 1;
; there were six until wave 3 sent mem_init_x to `.boot3` on every kernel),
; because the region `.ovl` lands on is what stops kern_small's mount buffers
; shedding (the `.ovl` guard at the foot of this file, and DSK_NENT in
; dskwin.inc).
;
; **IT IS NOT A NEW KIND OF ENTRY** - it expands to OVLCALL or to B3CALL and
; nothing else, so there is nothing new at the site to get wrong. What it
; buys is that the arms are written ONCE, here, rather than at every call
; site. Every site is in kmain_o, in `.boot3` since BOOT3-PLAN wave 4 (the
; blob's before it), and costs no resident byte (it was SPLGATE1 from `.text`,
; four resident bytes a site, until SPEC.md 2.5.3.3; then BLOBCALL, a byte
; shorter than B3CALL, until wave 1).
; mouse_init's arm reads MOU_IN_BLOB rather than KERN_SMALL, for the knob
; builds' reason given where that symbol is defined.
;
; tools/os88ovlchk.py knows this name (MACHALF) and holds it to the `.boot3`
; arm, which is the kern_small model that every build-conditional `section`
; in the tree is written to - so an OVBCALL aimed at a body that did NOT move
; fails rule 2d exactly as a mismatched SPLGATE1 would, and an OVLCALL aimed
; at one that DID fails it the other way.
%macro OVBCALL 1
%ifidn %1, mouse_init           ; ...the probe follows MOU_IN_BLOB (above
%ifdef MOU_IN_BLOB              ; the %includes), which is KERN_SMALL minus
    B3CALL %1                   ; the knob builds
%else
    OVLCALL %1
%endif
%elifdef KERN_SMALL
    B3CALL %1                   ; `.boot3` since BOOT3-PLAN wave 1 (the blob
%else                           ; before it, BLOBCALL from kmain_o)
    OVLCALL %1
%endif
%endmacro

; OVSCALL - OVBCALL'S MIRROR: a body in `.ovl` on kern_small and in `.boot3`
; on every other kernel (SPEC.md 2.5.3.2). It was the BLOB there, for wm_init
; alone (SPEC.md 9.9.8 bought its `.ovl` bytes on kern_big for the PS/2
; wheel's knock), until BOOT3-PLAN wave 3 relieved `.ovl` by moving the clock
; ladder and sch_idle_start out of it on every kernel but kern_small - the
; same build choice, so the same macro, and wm_init went with it. Its bodies
; write `%ifndef KERN_SMALL` / B3SECT / `%else` / `section .ovl`, the kern_small
; arm LAST, and tools/os88ovlchk.py holds OVSCALL to `.ovl`, the kern_small
; model, by the same rule that holds OVBCALL to `.boot3`. Both arms are 5 bytes.
%macro OVSCALL 1
%ifdef KERN_SMALL
    OVLCALL %1
%else
    B3CALL %1
%endif
%endmacro


; BLOBCALL - a blob entry, spelled for a caller that is itself IN THE BLOB
; (since BOOT3-PLAN wave 4 the shipped kernels' only sites are splash.inc's
; and viddet.inc's vid_detect calls, plus EXTD.DRV's extmod.inc, where the
; same two instructions reach a far entry inside the module's own image; from
; `.boot3`, where kmain_o now is, the way into the blob is B2CALL). The blob is
; one segment, so a blob entry is `push cs` + a near call - the far frame its
; `retf` wants - with no pointer and no liveness guard: the caller is
; executing in the blob, so the blob is aboard by construction.
%macro BLOBCALL 1
    push cs
    call %1
%endmacro

; B3SECT / B3CALL / B2CALL - `.boot3`, the third boot-only home (SPEC.md
; 2.9.15.2, docs/plans/completed/BOOT3-PLAN.md 4), which every kernel has. A body marked
; B3SECT is in `.boot3`; its callers reach it with B3CALL, which is
; `call B3_SEG:x` (5 bytes; OVLCALL's shape - a constant segment, nothing
; published, nothing retired) or, inside `.boot3`, `push cs` + a near call.
; Until wave 1 these had fallback arms for a kernel without the section, each
; body and each call naming its old home; every kernel switched on in wave 1
; and the arms, and the words, went with them. A body whose home is still
; BUILD-CONDITIONAL is OVBCALL's (below the boot overlay's macros), which now
; names `.boot3` on kern_small where it named the blob.
; B2CALL is the way back INTO THE BLOB from `.boot3`: `call BLOB_SEG_AT:x`, the
; very constant stage 1 (HEAP_PARA) and boothd (BLOB_SEG) are built with - a
; new assumption that the blob is where it was read (the owner's choice over
; SPLCALL's 19 bytes a site, BOOT3-PLAN 15 q9), fenced by tests/unit/
; t_bootfloor.py --fence on every build. Its target must end in `retf`.
%macro B3SECT 0
section .boot3
%endmacro
%macro B3CALL 1
 %ifidn __?SECT?__, [section .boot3]
    push cs
    call %1
 %else
    call B3_SEG:%1
 %endif
%endmacro
%macro B2CALL 1
 %ifnidn __?SECT?__, [section .boot3]
  %error "B2CALL outside .boot3 - from the blob itself it is BLOBCALL"
 %endif
    call BLOB_SEG_AT:%1
%endmacro

; COLDCALL / COLDSEG_TO - `.cold` reaching its OWN segment without NAMING it
; (docs/plans/ROM-PLAN.md 3.2). A far entry in `.cold` called from `.cold` is
; BLOBCALL's shape - `push cs` + a near call builds the far frame its `retf`
; wants - and a far pointer back into `.cold` takes the segment from CS. Either
; spelling of `COLD_SEG` would be a fixup INSIDE `.cold`, and `.cold` with none
; is one image that runs at whatever segment it is found at - in RAM or in ROM.
; It is also a byte shorter a call and two a store.
;
; The one place `.cold` may take a segment from CS, and only through these two:
; tools/os88ovlchk.py's rule 2 still refuses a bare `push cs` or `mov x, cs`
; there, and the macros refuse to assemble anywhere but `.cold` - which the
; preprocessor knows exactly, %ifdef arms included, where a source scan cannot.
%macro COLDCALL 1
%ifnidn __?SECT?__, [section .cold]
  %error "COLDCALL outside .cold - CS is not COLD_SEG here; use call COLD_SEG:"
%endif
    push cs
    call %1
%endmacro
; TEXTCALL - the same two instructions in `.text`, for a FAR entry there
; called from `.text` (kernel size pass 16): CS is KERNEL_SEG (kern_mega's
; code selector in protected mode, which is what its retf wants back), and
; `push cs` + a near call is a byte under `call KERNEL_SEG:`
%macro TEXTCALL 1
%ifnidn __?SECT?__, [section .text]
  %error "TEXTCALL outside .text - CS is not KERNEL_SEG here"
%endif
    push cs
    call %1
%endmacro
%macro COLDSEG_TO 1
%ifnidn __?SECT?__, [section .cold]
  %error "COLDSEG_TO outside .cold - CS is not COLD_SEG here"
%endif
    mov %1, cs
%endmacro
; MARKW / BPMARKW - MARK and BPMARK spelled for kmain_o, a caller outside
; `.text` (in `.boot3` since BOOT3-PLAN wave 4, the blob's before it)
%macro MARKW 1
%ifdef BOOT_MARK
    call kmo_mark               ; MARK's own four-byte shape: the index rides
%if ((%1) % 5) == 0             ; in the instruction stream, read `cs:` by a
    db (%1) | 0x80              ; stub in `.boot3` beside kmain_o (the blob's
                                ; until BOOT3-PLAN wave 4)
%else
    db (%1)
%endif
%ifdef BOOT_HALT
%if (%1) == BOOT_HALT
    cli
%%hlt:
    hlt
    jmp short %%hlt
%endif
%endif
%endif
%endmacro
%macro BPMARKW 1
%ifdef BOOT_PROFILE
    mov al, %1
    call KERNEL_SEG:ovw_bprof_mark
%endif
%endmacro



; =============================================================================
; kmain_o - kmain's BOOT HALF, in `.boot3` (SPEC.md 2.5.3.3, 2.9.15)
;
; Everything kmain does from its first far call to as_boot: it runs once, and
; it is given back with the rest of `.boot3` and the blob by the mem_unblob_x
; kmain makes on its return. kmain enters it only after kz_all has expanded
; `.boot3` (stage 2 jumps to the kernel only then), and returns from it before
; mem_unblob_x - so the section is live for the whole body by construction.
;
; IT WAS THE BLOB'S UNTIL BOOT3-PLAN WAVE 4, which took it - and every other
; body that is not the loader, the splash, the first tick's probe or the
; status line - out of `.boot2` on every kernel, so that the blob stage 1
; reads before the bar shows is no bigger than its purpose (SPEC.md 2.9.14).
; A `.boot3` body is reached with B3CALL (`push cs` + a near call here); what
; stayed in the blob with B2CALL (`call BLOB_SEG_AT:`, its target ending in
; `retf`). Everything resident is reached FAR - OVLCALL for the window half
; until drv_boot_x's mount (os88ovlchk rule 2e scans THIS body for that
; line), `call KERNEL_SEG:`/`COLD_SEG:` shims for `.text` and `.cold`. MARK
; and BPMARK are MARKW and BPMARKW here, the same numbers spelled for a
; caller outside `.text`; MARKW's landing kmo_mark moved with this body,
; because it reads the index byte through CS.
; =============================================================================
B3SECT
kmain_o:
%ifdef KERN_MEGA
    and word [ss:mega_seg0], 0  ; low memory is segment 0 (MEGA_SEG0)
                                ; (`and`, flags dead: a byte under `mov`)
    mov byte [ss:mega_pm], 0    ; real mode, for .cold's KDATAR_C (mega.inc):
                                ; nothing promises .lowbss is zero at boot.
                                ; HERE, in `.boot3`, before any `.cold` runs,
                                ; and not in kmain's resident head (vsp1):
                                ; kmain reads neither before this call
%endif
    OVLCALL  dsk_boot_from_x    ; WHICH VOLUME DID WE COME OFF? (SPEC.md
                                ; 52.10.3) DL and BX:CX are the boot sector's
                                ; handoff and nothing above touches them - the
                                ; segment loads spend AX alone - so this is
                                ; the first instruction that may. On a floppy
                                ; boot DL is the unit (0..3) and BX:CX are
                                ; whatever stage 2 left - unread - and all
                                ; this does is store the byte drv_mounted used
                                ; to hardcode. On a hard disk it claims the
                                ; boot partition as a DVK_BIOS row, which is
                                ; what lets the kernel read SYSTEM.CFG and
                                ; load HDD.DRV off the volume that driver
                                ; would otherwise have been needed to reach
%ifdef ROM_ADOPT
    ; THE ROM'S DOORBELL (docs/plans/ROM-PLAN.md 3.4.3, SPEC.md 2.10.4): an
    ; os8088 kernel ROM at F4000 in this header format, handed the kernel
    ; before a byte of `.cold` has run and before anything mounts. This is
    ; only the doorbell - everything that decides whether the ROM is THIS
    ; kernel's (`.cold` byte for byte, a hash over `.text`'s code, every far
    ; reference checked before any is changed) is in the ROM beside the lists
    ; only it carries, and rom_patch keeps every register and reads the blob's
    ; segment out of [spl_fseg] itself. A ROM that says no leaves the kernel
    ; as it was expanded: a wrong ROM is no ROM.
    ; INLINE IN THE BLOB, its fourth home: the window half (`.ovl`) that held
    ; it as a near-called routine has 18 bytes spare on kern_big since
    ; SPEC.md 2.9.14, the blob 52 - and inline saves the call and the ret.
    ; BX is NOT banked: nothing in kmain_o, nor kmain after it, reads BX
    ; before writing it, and nothing before the gate sets it (-2, which is
    ; what let main's Color presets, 34 bytes of SYSTEM.CFG tables, fit the
    ; blob at the elendilon -> main merge)
    push ds
    mov bx, ROM_SEG
    mov ds, bx
    cmp word [6], 'OS'          ; an os8088 ROM at F4000 (the BIOS has
    jne .romno                  ; already proved it is an option ROM: 55 AA
    cmp word [8], ROM_FMT | (ROM_KIND_KERNEL << 8)  ; and a checksum), in this
    jne .romno                  ; format, carrying a kernel
    call far [10]               ; rom_patch; CF = 1: not ours, nothing touched
.romno:
    pop ds
%endif
    MARKW 1

%ifdef KERN_BIG                 ; the store above 1MB is kern_big's alone
                                ; (SPEC.md 41.11). kern_small is the
                                ; 128KB-floor product and neither sniffs nor
                                ; loads. The tier is still detected in both
                                ; builds: it is a fact about the CPU that
                                ; packages read
                                ;
                                ; ONE CROSSING, NOT TWO. xm_sniff's first
                                ; instruction reads [cpu_tier], so it runs
                                ; cpu_detect itself - two adjacent OVLCALLs
                                ; were 5 resident bytes each and one of them
                                ; buys nothing that a far call from inside the
                                ; overlay, into the segment it is already
                                ; running in, does not. The ORDER is unchanged:
                                ; the tier is published before the sniff reads
                                ; it, and both still run before sched_init
    OVLCALL  xm_sniff        ; ...and CPU_DETECT FIRST. IS there memory
                                ; above 1MB? ONE int 15h
                                ; AH=88h, and on tier 0 one compare (SPEC.md
                                ; 41.12.1). The gate, the sizing, the
                                ; allocator and both transports are XMEM.DRV
                                ; now, read off the disk by xm_boot below and
                                ; only on a machine that answered yes.
                                ;
                                ; The probe is EXACT rather than heuristic -
                                ; it is the same call the overlay sizes the
                                ; store with, so it has no false negatives by
                                ; construction - and asking it BEFORE the A20
                                ; gate is a strict improvement on what stood
                                ; here: a 286 with exactly 1MB used to poke
                                ; port 0x92 and race the keyboard controller
                                ; for D1h/DFh to be told there was nothing up
                                ; there. AH=88h reads CMOS and needs no gate
    MARKW 2
%else
    OVLCALL  cpu_detect         ; kern_small has no sniff to hang it off, so
                                ; the tier probe is its own crossing here
    MARKW 2
%endif
    MARKW 3

    OVLCALL  dsk_dpt_init_x     ; int 1Eh becomes ours (SPEC.md 18.92) before
                                ; any transfer: the ROM's EOT is 8, and every
                                ; multi-sector read past it silently returns
                                ; the OTHER HEAD's sectors
    MARKW 4
    OVBCALL   sched_init         ; pre-emption live from here on. IN THE BLOB
                                ; (docs/plans/LAST-DROP-BYTES.md row 3) - one
                                ; caller, and this is it
    MARKW 5
%ifdef SCH_QUANTUM
    mov al, SCH_QUANTUM         ; `make QUANTUM=` - SPEC.md 53.2.1's sub-tick,
    call KERNEL_SEG:ovw_sch_fast_on            ; armed system-wide instead of per bracket
%endif                          ; (docs/FIELD-NOTES.md 27.4). OFF by default
    BPMARKW 0                    ; SPEC.md 15.5: the PIT clock is ours from
                                ; here, and this also closes the ticks-only
                                ; era - the boot sector's load and the three
                                ; calls above it
    OVSCALL  sch_idle_start     ; PROBE (docs/plans/completed/SCHED-IDLE-PLAN.md 6.2): the idle
                                ; task. Inert while ui_task never sleeps - the
                                ; scan skips its slot, so it is reached only
                                ; where sch_switch used to resume the outgoing
                                ; task. AFTER sched_init, which sets
                                ; sch_idleslot to 0xFF, and after the task
                                ; table is cleared
    ; (no evq_init: the ring's three .bss indices arrive zeroed - events.inc)
    MARKW 6
    OVSCALL  clk_init           ; system clock (SPEC.md 37): probe the RTC,
                                ; or fall back to the fixed date - before the
                                ; mode set, so the very first menu bar paint
                                ; already carries a valid clock
    MARKW 7
    B2CALL   vid_init           ; video adapter (SPEC.md 39): probe, publish
                                ; the runtime geometry. Re-runs what the
                                ; splash already did, EXCEPT the mode set -
                                ; the loading screen stays up and keeps
                                ; ticking until spl_finish below (15.3)
    MARKW 8
%ifdef KERN_BIG
    B3CALL   vid_ctx_init       ; ...and bank that geometry as display 0's
                                ; (SPEC.md 39.12). AFTER vid_apply and never
                                ; FROM it: vid_apply runs from the splash while
                                ; the rest of the kernel is still coming off
                                ; the floppy, and a call from there into
                                ; vidsel.inc executes what has not loaded yet
%endif
    MARKW 9
    OVBCALL   vid_probe_avail    ; ...and which OTHER adapters this machine has
                                ; (SPEC.md 39.11.1). AFTER the mode is set, and
                                ; that is the whole correctness argument: a VGA
                                ; in mode 12h decodes A000 only, so B000 and
                                ; B800 are free for a second card to answer at.
                                ; Probed before the mode set, a VGA whose BIOS
                                ; came up in mono text answers at B000 as
                                ; ITSELF and reports a Hercules that is not
                                ; there
    MARKW 10
%ifdef KERN_BIG
    call bvs_disp_init          ; (the boot's own, driver.inc: KSW_SECT)
                                ; ...and if it has BOTH mono cards, programme
                                ; the second one too (SPEC.md 39.13). Here
                                ; because [vid_avail] is what decides, so this
                                ; is the earliest it can run; it claims nothing
                                ; and draws nothing, so the second monitor comes
                                ; up scanning our raster and black
%endif
%ifdef COLD_SLIDE
    ; THE SLIDE (docs/plans/MOVABLE-COLD-PLAN.md 2): a machine with neither a
    ; VGA nor an EGA can never run the VGA rung - [vid_avail] is fixed for the
    ; life of the machine, and is known as of vid_probe_avail above - so
    ; `.cold` moves down over it and the heap floor (mem_init_x, next) falls
    ; by the rung. Only from home: a ROM that adopted the kernel has taken
    ; `.cold` out of RAM already, and its floor falls past both rungs anyway.
    ; HERE because nothing has stored `.cold`'s segment yet that the kernel's
    ; own list does not hold (mod_fp is filled below, from a listed word), and
    ; nothing claims the RAM `.boot3` landed on until mem_unblob
    test byte [vid_avail], VID_A_VGA | VID_A_EGA
    jnz .noslide
    cmp word [api_coldseg], COLD_HOME
    jne .noslide
    B3CALL cfx_slide            ; (in `.boot3`, beside its list: transient)
.noslide:
%endif
    MARKW 11
    B3CALL    mem_init_x         ; the claim heap (SPEC.md 50): int 12h, the
                                ; empty map. FIRST of the memory users -
                                ; every claim below goes through it
    MARKW 12
    BPMARKW 1                    ; ...the clock, the adapter and the heap
%ifdef DIRTYRAM
    ; --- DIAGNOSTIC ONLY (make DIRTYRAM=1): fill the heap with a pattern -----
    ; QEMU hands the guest zeroed RAM and a real machine does not, so a read
    ; of a claim nothing has written yet is INVISIBLE here and is whatever
    ; the last thing to use that memory left behind out in the field. This
    ; makes that difference reproducible: every heap byte starts 0xAA, so a
    ; claim used before it is filled draws, counts or points somewhere
    ; obviously wrong instead of somewhere accidentally right.
    push ax
    push bx
    push cx
    push dx
    push di
    push es
    mov bx, [mem_base]
    mov dx, [mem_top]
.dirty:
    cmp bx, dx
    jae .dirtied
    mov es, bx
    xor di, di
    mov cx, 512                 ; 1KB per pass, as words
    mov ax, 0xAAAA
    cld
    rep stosw
    add bx, 64
    jmp short .dirty
.dirtied:
    pop es
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
%endif
    mov di, mod_fp              ; mod_init, WRITTEN OUT IN THE BOOT (kernel
    mov cx, MOD_NSLOT           ; size pass 13 on kern_small, pass 14 on
.modinit:                       ; kern_big once its blob had the room: 10
    mov word [di], mod_gone     ; resident bytes of `.cold` for 15 of blob;
    mov word [di+2], COLD_SEG   ; `.boot3`'s with kmain_o since BOOT3-PLAN
    add di, 4                   ; wave 4). The segment is the cold one by NAME
                                ; - a `.boot3` word tools/os88rom.py moves
                                ; with it (rt_b3) - where
    loop .modinit               ; mod_disarm, running in `.cold`, takes it
                                ; from CS
                                ; on-demand modules (SPEC.md 2.8): point every
                                ; entry slot at mod_gone. `.bss` arrives as
                                ; the file's zero gap (nothing asserts it -
                                ; SPEC.md 2.5), so until this runs those slots
                                ; hold 0000:0000, the IVT - and they are
                                ; far-call targets. It is here rather than
                                ; lower down because it needs nothing but the
                                ; table itself, and the rule for a thing that
                                ; makes a jump target safe is that it cannot
                                ; be after anything that could jump
    MARKW 13
    BPMARKW 2                    ; ...the claim heap and the module table
%ifdef BAKED_FONT
    OVBCALL  ovl_font_init  ; the typeface this BUILD carries (SPEC.md
                                ; 6.2), out of the overlay - so it needs no
                                ; int 10h and no F000:FA6E, and the machine's
                                ; own ROM font is not consulted at all
%else
    B3CALL    font_init          ; needs int 10h, so after the mode is set;
                                ; `.boot3` on every kernel (SPEC.md 6.0.1,
                                ; 2.9.14.2), before spl_finish
%endif
    MARKW 14
    BPMARKW 3                    ; ...the typeface
    OVSCALL  wm_init            ; `.boot3`, and `.ovl` on kern_small
    MARKW 15
%ifdef BANDCOMP
    call KERNEL_SEG:ovw_band_init              ; SPEC.md 5.9.2: the composer's 2KB, before the
                                ; first title bar and after the heap exists.
                                ; A refusal is survivable - wm_draw_title's
                                ; fifteen-call path is what runs then
%endif
    OVLCALL  menu_init          ; menu bar owner (SPEC.md 12): Locator, so
                                ; the first wm_paint_all already has a bar
    MARKW 16
    OVLCALL  inst_init          ; instance table (SPEC.md 29) - clean boot:
                                ; no app instances exist until launched
    MARKW 17
    BPMARKW 4                    ; ...the window manager, the bar, the table
    B2CALL   splf_step          ; a notch: the mode set and the font are done.
                                ; ON A HARD DISK THIS IS THE FRAME THAT PUTS
                                ; THE SCREEN UP, at 0 of SPL_POST (SPEC.md
                                ; 2.9.9.1) - so the line below is the first
                                ; thing written under a bar that is about to
                                ; sit still for over a second
%ifdef MOU_DIAG
    mov ax, [ticks]             ; SPEC.md 9.4.6.1: the bar's own 0%% frame
    mov [mdg_n0], ax
%endif
    MARKW 18
%ifndef HB_EARLY                ; (kern_big and kern_emu set the mouse up after
                                ; the hibernation probe, below)
    B2CALL   ovl_spl_msg_mouse  ; ...and SAY SO (SPEC.md 15.6.4). AFTER the
                                ; notch, which is what raises [spl_live]:
                                ; composed before it, the line is never drawn
    OVBCALL   mouse_init         ; IRQ4 live; cursor stays hidden until shown.
                                ; OVBCALL, not OVLCALL: the serial probe is in
                                ; `.boot2` on kern_small (SPEC.md 2.5.3.2)
    MARKW 19
    BPMARKW 5                    ; ...and SPEC.md 9.4.1's two waits, which are
                                ; the largest phase of a boot that is not
                                ; the disk
    B2CALL   splf_step          ; ...and another: the serial reset holds
                                ; DTR/RTS low for MOU_RSTLOW ticks (~165ms),
                                ; which is the only non-I/O phase up here
                                ; long enough to see (SPEC.md 15.3)
%ifdef MOU_DIAG
    mov ax, [ticks]             ; SPEC.md 9.4.6.1: the bar's own 6%% frame
    mov [mdg_n1], ax
%endif
%endif                          ; HB_EARLY
    MARKW 20
    B2CALL   ovl_spl_msg_fdd    ; ...and the SECOND stall the hard disk exposed
                                ; (SPEC.md 15.6.4): desk_init asks SPEC.md
                                ; 18.97's TRACK 0 question about unit 1, and a
                                ; drive heading for the absent verdict costs
                                ; FDD_MOTORW + FDD_SEEKW - 32 ticks, 1.76 s,
                                ; the longest single wait in the whole boot
    OVLCALL  desk_init  ; volume zones for the desktop (SPEC.md 26.1)
    call bvw_rowcalc            ; ...and the grid's shape and its first
                                ; reflow, desk_init's last step until kernel
                                ; size pass 15 (desk.inc's DESK_ROWCALC)
    MARKW 21
    OVLCALL  dock_init          ; dock strip scratch (SPEC.md 30)
    MARKW 22
    OVLCALL  files_init_x       ; Disk module state (no window at boot)
    MARKW 23
                                ; NO loader_init: all four of the loader's
                                ; resting values ARE zero (LD_OK is 0) and
                                ; .bss is zero at boot (SPEC.md 2.5), so the
                                ; routine wrote zero over zero. The MARK stays
                                ; where it is - they are counted, not named,
                                ; so renumbering would move every BOOTHALT
                                ; number after it for nothing
    MARKW 24
    OVLCALL  drv_init_x         ; the driver table (SPEC.md 51) - BEFORE
                                ; snd_init, whose tone route reads the
                                ; published service table on its first tick
    MARKW 25
    OVLCALL  drv_sniff          ; is there an FM chip at 388h, or a hard
                                ; disk the BIOS knows? (SPEC.md 51.3.1,
                                ; 51.3.2) If so, that row becomes WANTED by
                                ; DEFAULT - the machine's choice, which a
                                ; SYSTEM.CFG overrides only for a row the
                                ; user has answered (51.5.4). HERE and not inside drv_boot,
                                ; because the overlay this lives in is dead by
                                ; then: drv_boot's own mount writes over it
    MARKW 26
    OVBCALL   snd_init   ; sound layer (SPEC.md 34.7): saves the 61h
                                ; boot bits, stores its .bss state, publishes
                                ; snd_live LAST - snd_tick has been running
                                ; gated since sched_init hooked int 08h
    MARKW 27
    BPMARKW 6                    ; ...the desktop, the dock, the driver table

    B2CALL   splf_step          ; a notch, and the last one kmain spends by
                                ; hand: everything below is sectors, and
                                ; dsk_xfer ticks the bar itself (SPEC 15.3)
%ifdef MOU_DIAG
    mov ax, [ticks]             ; SPEC.md 9.4.6.1: the bar's own 12%% frame
    mov [mdg_n2], ax
%endif
    MARKW 28
%ifdef HB_EARLY
    ; --- P1: IS THERE A HIBERNATION TO RESUME, BEFORE ANY OF THE REST? -------
    ; (SPEC.md 87.5) The last `.ovl` call is above, so the mount this makes is
    ; allowed (os88ovlchk rule 2e's first mount is here now). On a hard-disk
    ; boot the boot partition IS the volume a hibernate writes to, and a valid
    ; image is resumed from inside this call - no mouse waits, no driver, no
    ; paint. Anything it cannot judge yet (`.cold` in the HMA, an adapter
    ; SYSTEM.CFG switches to) is DEFERRED to P2, never deleted; a floppy boot
    ; has no fixed volume here and pays eight compares
    B3CALL   hb_probe_x
    B2CALL   ovl_spl_msg_mouse  ; ...the mouse, AFTER the probe (SPEC.md 9.4,
                                ; 15.6.4): its two waits are the largest phase
                                ; of a boot that is not the disk, and a resume
                                ; re-arms the IMAGE's mouse (96.45.2)
    B3CALL   mouse_init         ; `.boot3` here (MOU_IN_BLOB): `.ovl` is dead
    MARKW 19
    BPMARKW 5
    B2CALL   splf_step
%ifdef MOU_DIAG
    mov ax, [ticks]             ; SPEC.md 9.4.6.1 (after the 12%% frame here)
    mov [mdg_n1], ax
%endif
%endif

%ifdef KERN_MEGA
    B3CALL   mega_wrprobe       ; a DOS session the machine was RESET out of
                                ; comes back (W7, kernel/megados.inc): before
                                ; the drivers, which it would replace anyway,
                                ; and before anything writes above 1MB
%endif
    B3CALL   drv_boot_x         ; ...and load what SYSTEM.CFG asks for (in
                                ; `.boot3` on every kernel: kern_big's since
                                ; BOOT3-PLAN wave 2, kern_small's one-byte
                                ; `retf` rung since wave 4)
%ifdef HB_EARLY                 ; ...which was PASS 1 here, the keep-set
    B3CALL   hb_probe_x         ; P2: only if P1 did not settle it - a floppy
                                ; boot with the image on HDD.DRV's volume, or
                                ; one P1 deferred - with XMEM.DRV and the disk
                                ; drivers now attached (SPEC.md 87.5)
    B3CALL   drv_boot2_x        ; ...and PASS 2, the rest (SPEC.md 51.3.4)
%endif
%ifdef KERN_EMU
    B3CALL   vmm_boot_x         ; ...one of which may be SPEC.md 9.11's
                                ; absolute pointer, which is DRVC_OVL and so
                                ; stops at drv_check with nothing called: the
                                ; kernel is its owner and this is where it
                                ; attaches it. AFTER drv_boot_x because that
                                ; is what read it, and after mouse_init above
                                ; because settling the contest a second time
                                ; is what winning it looks like from here
%endif
%ifndef KERN_SMALL
    mov byte [desk_ready], 1    ; from here on the desktop places things...
%endif
    call bvw_rowcalc            ; every volume the boot added and every
                                ; shortcut and placed drive SYSTEM.CFG put
                                ; back, into their cells in one pass - and
                                ; rowcalc, not the bare reflow, because the
                                ; file is HOSTILE: a cell this screen does not
                                ; have is dropped before the reflow places it
                                ; anew (SPEC.md 26.9)
                                ; (SPEC.md 51.3). Before the first paint, so
                                ; a machine whose sound driver loads has
                                ; sound from the first frame; nothing here
                                ; can stop the boot. NOTHING loads that the
                                ; settings file did not ask for - a driver is
                                ; several seconds of floppy on this machine
    MARKW 29
%ifdef KERN_MEGA
    B3CALL   hb_probe_x         ; ...and is there a hibernation to resume?
                                ; (SPEC.md 87.5, 87.9) kern_mega's LATE probe:
                                ; after drv_boot, so a driver volume is
                                ; mounted to be looked at, and posting the
                                ; check for ui_task's first pass after
                                ; mega_enter, where a protected-mode image can
                                ; be judged. kern_big and kern_emu probe at
                                ; P1 and P2 above (HB_EARLY)
%endif
    call     kbm_adopt          ; ...and NO POINTER HAS SPOKEN: the keyboard
                                ; mouse's pointer half out of `.boot3m` into a
                                ; claim (SPEC.md 9.6.7, 2.8.8). After every
                                ; probe that could prove one - mouse_init, the
                                ; PS/2 reset, drv_boot_x's USBMOUSE.DRV,
                                ; vmm_boot_x - and before as_boot launches
                                ; anything, so the claim is the heap's top

    ; --- the WINDOW half is dead from here (SPEC.md 2.5.3) -------------------
    ; drv_boot's mount has taken the FAT window `.ovl` was read onto, so
    ; nothing below may OVLCALL (os88ovlchk rule 2e scans this body). The BLOB
    ; half - this code included - lives on until kmain's mem_unblob_x, after
    ; spl_finish below, so there is no claim to free and no pointer to retire
    ; here. What used to be here was a 4KB mem_free at the TOP of the heap and
    ; a second far pointer to neutralise.
    BPMARKW 7                    ; ...SYSTEM.CFG and whatever it asked for

                                ; (the store above 1MB, XMEM.DRV, attached
                                ; INSIDE drv_boot_x - straight after its mount
                                ; and before the first driver, so a driver can
                                ; follow `.cold` into the HMA - HMA-PLAN 5.
                                ; Still no drv_tab row and nothing for a user
                                ; to decide, and a failure is silent by design,
                                ; SPEC.md 41.12.4)
    MARKW 30

%ifdef OS88_THEME
    mov al, [thm_kind]          ; RESOLVE THE PALETTE FROM THE KIND, once, before
    call COLD_SEG:thm_set       ; anything is drawn (SPEC.md 76.12.1). Two
                                ; things need it and only one of them has run:
                                ; drv_cfg_unpack calls thm_set when SYSTEM.CFG
                                ; carried a theme, and a machine with no
                                ; settings file at all - a fresh image, or the
                                ; THEMEDARK knob - would otherwise boot with
                                ; [thm_kind] and the eight live bytes
                                ; disagreeing. It is also where the ADAPTER
                                ; refusal lands for a settings disk carried
                                ; from a VGA machine to this one, [vid_kind]
                                ; being long since probed
%endif
%ifdef OS88_WALL
    cmp byte [drv_cfg+CFG_WP], 0 ; ...and the WALLPAPER over that ground
    je .nowall                  ; (SPEC.md 136.4): 'WP' asks for WALL.DRV,
    mov al, MOD_WALL            ; whose boot verb reads the active copy,
    call b3_cgo                 ; DESKWALL.WAL. ANY refusal - no module, no
    dw mod_need                 ; heap, no file, a bad one - drops it again
    jc .nowall                  ; and boots on the theme's ground without a
    mov al, WLV_BOOT            ; word; 'WP' stays as it was (a floppy
    clc                         ; swapped is not a choice the user made)
    call far [WLFP]
    jnc .nowall
    mov al, MOD_WALL
    call b3_cgo
    dw mod_drop
.nowall:
%endif
    MARKW 31

    B2CALL   spl_finish         ; the bar to 100% and the screen handed back:
                                ; the paint kmain makes on return covers every
                                ; pixel of it, so the loading screen needs no
                                ; erase. The LAST call of the body but one:
                                ; kmain releases the blob as soon as this
                                ; returns
%ifdef VID_EXT
    B3CALL   vx_boot_x          ; ...and VESA.DRV, if SYSTEM.CFG asked for it
                                ; (SPEC.md 120.4): a DRVC_OVL row drv_boot_x
                                ; read and stopped at, attached here and the
                                ; desktop switched onto it through the blob's
                                ; own vid_switch - which is why this sits in
                                ; kmain_o, after the loading screen is down
                                ; (the mode change wipes nothing the first
                                ; paint is not about to cover) and BEFORE the
                                ; autostart below: a package it launches must
                                ; find the display it will live on, not the
                                ; VGA a switch is about to take away (PiXEL
                                ; built its tables for the wrong depth when
                                ; this ran after kmain_o)
%endif
%ifdef OS88_SHORTCUTS
%ifndef KERN_MEGA               ; (kern_mega walks it after mega_enter: kmain)
    B3CALL   as_boot            ; ...AUTOSTART, the one thing after it (SPEC.md
                                ; 26.10.5): it LAUNCHES, and a launch must not
                                ; race the loading screen's IRQ0 frames, which
                                ; spl_finish has just stopped. `.boot3`'s,
                                ; so no resident byte (and no blob byte)
%endif
%endif
%ifdef KERN_MEGA
    B3CALL   mega_gateb         ; ...and the half of kmain's mega_enter that
                                ; has no side effect (kern_mega size pass 2):
                                ; the tier and where the tables go, asked
                                ; here so the code that asks is given back
                                ; with `.boot3` (the blob's until BOOT3-PLAN
                                ; wave 1). LAST, as near the switch as kmain_o
                                ; reaches
%endif

    retf
%ifdef BOOT_MARK
kmo_mark:                       ; MARKW's landing - mark_here's shape, one
    pushf                       ; segment along: the byte is read through
    push bp                     ; `.boot3`'s CS, which is where it is
    mov bp, sp
    push bx
    mov bx, [bp+4]              ; the return address (flags and bp above it)
    mov al, [cs:bx]
    inc word [bp+4]             ; ...and the `ret` below steps past it
    pop bx
    pop bp
    popf
    call KERNEL_SEG:ovw_mark_stamp
    ret
%endif

section .text

kmain:
    cli
%ifdef BOOT_MARK
    call mark_beacon            ; BEFORE anything: no state of ours is needed
%endif
    push cs                     ; the boot sector jumped here with its own
    pop ds                      ; segments, and setting ours up is our job:
    push cs                     ; its far jump was to KERNEL_SEG:0000
    pop es                      ; (cold_entry), so CS IS the kernel's data
                                ; segment - on kern_mega too, whose [k_dsel]
                                ; is KERNEL_SEG until mega_enter at kmain's
                                ; foot. KDS's own spelling, a byte under
                                ; `mov ax, KERNEL_SEG` and the two moves, and
                                ; AX is loaded below (kernel size pass 21, -3)
%ifdef BOOT_MARK
    MARK 50                    ; ...and the first one down the ORDINARY path,
                                ; while SS is still the boot sector's. A corner
                                ; with no 50 beside it means the drawing helpers
                                ; are what is broken, not the boot
%endif
    mov ax, LOW_SEG             ; SS is NOT KERNEL_SEG (SPEC.md 2.1): the task
    mov ss, ax                  ; stacks sit in their own segment just above
    mov sp, STK0_TOP            ; the image, so a stack offset stays small and
    sti                         ; the kernel's own 64KB window stays for code
    cld                         ; (kern_mega's two .lowbss words: kmain_o's
                                ; first lines, `.boot3`'s - vsp1, -12 `.text`)

%ifdef BOOT_MARK
    call mark_prev              ; what the PREVIOUS boot reached, if this machine
                                ; went round rather than stopping...
    call mark_hook              ; ...and take the fault vectors, so the next one
                                ; stops with its number up instead of resetting
%endif
    MARK 0
    call B3_SEG:kmain_o         ; ...the whole boot, from `.boot3`, up to and
                                ; including spl_finish (SPEC.md 2.5.3.3). MARK
                                ; 1-31 are in there, as MARKW. A CONSTANT
                                ; segment since BOOT3-PLAN wave 4, and so no
                                ; [spl_fseg] test: SPLGATE1's guarded a kernel
                                ; entered without stage 2, which skipped its
                                ; whole boot and could not have run anyway
                                ; (SPEC.md 2.9.5.3). 5 bytes for 9

    ; --- ...AND STAGE 2 GOES BACK TO THE HEAP (SPEC.md 2.9.5, 50.6.3) -------
    ; The line above is the last thing that ever wants the loading screen, so
    ; this is where its BOOT2_PAD bytes stop being reserved. They are not a
    ; claim and there is nothing to free: the loader is at the heap's floor
    ; and mem_init simply started the arena above it. mem_unblob puts
    ; [mem_base] back on the floor and compacts, which is what turns the
    ; release into part of the long run instead of a hole under kern:FATW.
    ;
    ; ONE WORD RETIRES IT, and it is the one the macro's guard asks (SPEC.md
    ; 2.9.5.3). Pointing `spl_fp` at a resident `retf` was tried and lasted
    ; exactly until the next SPLCALL, which writes the OFFSET half alone
    ; (2.9.5.1); the guard then asked [spl_live], which is a different fact
    ; and cost a hard-disk boot its whole boot overlay (2.9.9). 0 is the
    ; image's own default for this word (spl_fp's comment), so putting it back
    ; is putting it back, not inventing a sentinel. Through AX, which is
    ; dead here (mem_unblob keeps it, wm_paint_all takes nothing): a byte
    ; under the immediate store (kernel size pass 12)
    xor ax, ax
    mov [spl_fseg], ax
    call COLD_SEG:mem_unblob_x
    MARK 32
    BPMARK 8                    ; ...the store above 1MB, the palette, the bar

    mov bp, wm_paint_all
    call ui_lcall
    BPMARK 9                    ; ...and the first desktop frame

    ; --- stop the boot timer (SPEC.md 15.4) ----------------------------------
    ; HERE, not after cursor_show: the question is when the first desktop
    ; FRAME is finished, and gfx_unlock is what puts it on the glass. The
    ; cursor is not the desktop.
    mov ax, [boot_ticks]        ; unstamped (0FFFFh): leave it saying unknown
    inc ax                      ; - AX is dead on both arms (kernel size pass
    jz .nobt                    ; 18: the `cmp word` immediate was a byte more)
    push ds
    xor ax, ax
    mov ds, ax
    mov ax, [0x046C]            ; the same BIOS tick the boot sector read. Our
    pop ds                      ; own int 08h hook chains it, so it never
    sub ax, [boot_ticks]        ; stopped ticking. One word: 65,536 ticks is
    mov [boot_ticks], ax        ; an hour, and a boot is not
.nobt:

    call cursor_show

    mov ax, [ticks]             ; TIME THE HOT-PLUG POLLER FROM THE DESKTOP
    mov [mou_hpt], ax           ; (SPEC.md 9.4.8). [mou_hpt] is the poll
                                ; interval's base and starts at 0, and [ticks]
                                ; started at sched_init, so the poller's first
                                ; DTR drop fired the instant [ticks] passed
                                ; MOU_REPOLL - which on a boot that reaches the
                                ; desktop past tick 55 (a hard disk, or any
                                ; driver) is the FIRST UI pass, dropping the
                                ; mouse's power under the user's hand. Based
                                ; here, the ~3s interval is measured from when
                                ; the pointer first exists: a user who moves
                                ; inside it settles the port and the poller
                                ; never drops. "The poller fired" is read off
                                ; [mou_hpst] >= 1 instead (SPEC.md 9.4.2). AX
                                ; is dead - the boot timer above stored its
                                ; count

    call COLD_SEG:drv_notice_x  ; ...and only NOW say what did not load: a
                                ; window needs a screen that has been painted
    BPMARK 10                   ; ...the cursor and the driver notice

%ifdef MOU_DIAG
    call mdg_show               ; SPEC.md 9.4.6: what mouse_init's identify
%endif                          ; window saw. NEAR - moudiag is `.text`
%ifdef BOOT_PROFILE
    call COLD_SEG:bpf_bprof_show ; SPEC.md 15.5: the table on the glass, LAST,
                                ; so nothing above paints over it. It draws on
                                ; the DESKTOP rather than into a window - a
                                ; window is wm state the user then has to
                                ; close, and this should go on the first repaint
%endif

%ifdef STK_DIAG
    call sd_start               ; docs/plans/completed/STACK-SLOTS-PLAN.md: the diagnostic task
                                ; and its panel. AFTER the desktop, so the
                                ; first paint has somewhere to land, and after
                                ; BOOT_PROFILE's table so the two knobs do not
                                ; fight over the same pixels
%endif

%ifdef KERN_MEGA
    mov al, 0                   ; THE SOUND TICK OFF ACROSS THE SWITCH
    xchg al, [snd_live]         ; (KERN-MEGA-PLAN 14.111): mega_pmtail `sti`s
    push ax                     ; in protected mode while every claim holder
                                ; - drv_fseg among them - still names its
                                ; block by PARAGRAPH, and snd_tick far-calls a
                                ; sound driver's DSV_TICK through that word
                                ; from IRQ0: `mov ds, 9D40h` is a #GP there,
                                ; taken with IF = 0, and the machine stops
    call mega_enter             ; 286 protected mode from here on, or - on a
                                ; machine M1 cannot drive - real mode exactly
                                ; as it is (docs/plans/KERN-MEGA-PLAN.md 10),
                                ; every claim named by its SELECTOR from here
                                ; on (mega_xlat, KERN-MEGA-MEMORY-PLAN MC7.4)
    pop ax
    mov [snd_live], al          ; ...after which the tick may run again
    call COLD_SEG:kmain_hic     ; ...and the rest, one far call to .cold
%endif
    jmp ui_task                 ; task 0 becomes the UI task; never returns
%ifdef KERN_MEGA
    db 0                        ; PARITY PAD, never executed (ui_task never
%endif                          ; returns): mem_xlatf's 5-byte call went into
                                ; mega_enter (kern_mega size pass 3)

%ifdef KERN_MEGA
; kmain_hic - kern_mega's boot tail after mega_enter, FAR: four far calls that
; were kmain's in .text (kern_mega size pass 1)
section .cold
kmain_hic:
    cmp byte [mega_on], 0       ; ...the boot's drivers, their claims and its
    je .rm                      ; modules above 1MB, now that there is a pool,
    call MEGA_SEL_CODE:mega_hiboot ; and its caches (items 82-84, 14.47: the
.rm:                            ; init tail's, megainit.inc)...
    call COLD_SEG:kl_boot_x     ; optional keyboard after font promotion
                                ; (a far call and not COLDCALL: its byte is
                                ; the parity of gfx_blit1_x and dsk_* after
                                ; this - kern_mega size pass 3)
%ifdef OS88_SHORTCUTS
    call stik_boot              ; ...the Sticky Apps, bound in the mode they
                                ; run in (KERN-MEGA-PLAN 14.78; drv_notice_x
                                ; does it before the switch elsewhere)...
    jmp as_bootc                ; ...and AUTOSTART last (its retf is ours), so
                                ; a package it opens is placed as one opened
                                ; by hand would be - above 1MB when it says
                                ; OS88_HIGH (KERN-MEGA-MEMORY-PLAN MC8)
%else
    retf
%endif
section .text
%endif

; =============================================================================
; osapi helpers (SPEC.md 20.4) - tiny accessors for loaded programs, reached
; only through the jump table. Each preserves all registers except its
; documented outputs.
; =============================================================================

; OSAPI_BOOT_TICKS, OSAPI_GET_TICKS, OSAPI_SET_COLOR, OSAPI_SRAND and
; OSAPI_VOL_SYS had bodies here that were one `mov` and a `ret`: they are
; INLINE cells now (SPEC.md 20.3), and the table is where each one lives.
; The boot timer is system ticks, 18.2065 Hz, from the boot sector's first
; instruction to the first desktop frame, 0xFFFF = never stamped (15.4).

; osapi_mouse lives in kernel/mouse.inc beside the IRQ it re-arms (SPEC.md 9.13).

; ---- osapi_xmem_sel - a door cell (KERN-MEGA-PLAN 12.2) ----------------
; in:  DX:AX = a linear address inside an OSAPI_XMEM_ALLOC block YOU own,
;      CX = the window's bytes (0 = 65,536)
; out: CF = 0, AX = a DATA selector whose descriptor covers exactly that
;      window - one per block, re-aimed by a second call, freed with the
;      block; CF = 1, AX = 1 not available here (no protected mode: every
;      kernel but kern_mega, and kern_mega in real mode) or no selector free,
;      2 the window is not inside a block you own
; THE PROTECTED-MODE ROUTE TO ADDRESS EXTENDED MEMORY IN PLACE, where real
; mode has LOADALL (apps/os88la.inc) and unreal mode (apps/os88ub.inc). Ask
; OSAPI_CPU_INFO's CPU_F_PM first and take whichever route the bit names.
; EVERY KERNEL BUT kern_mega answers it IN THE CELL (OSAPI_XREFUSE, kernel
; size pass 14), so the body below is kern_mega's alone.
%ifdef KERN_MEGA
osapi_xmem_sel:                 ; (xmem_run's shape: the [mega_on] test and
    push bx                     ; the refusal are .cold's, osapi_xmem_selc -
    call xm_ownbl               ; kern_mega size pass 1. xm_ownbl is a pure
    call COLD_SEG:osapi_xmem_selc ; query, so it may run in real mode too)
    pop bx
    ret
section .cold
osapi_xmem_walkc:               ; OSAPI_XMEM_WALK's body (its door is below):
    cmp byte [mega_on], 0       ; HERE, so the refusal it shares is a short
    je osapi_xmem_selc.no       ; jump (kern_mega size pass 3, -3)
    call MEGA_SEL_CODE:mega_xmwalkf ; (`.mega`: KERN-MEGA-SEGMENTS-PLAN)
    retf                        ; (a call, not a far tail jump: this body has
                                ; no retf of its own to prove it far to
                                ; os88ovlchk - its refusal is selc's)
osapi_xmem_selc:
    cmp byte [mega_on], 0
    je .no
    jmp MEGA_SEL_CODE:mega_xmself ; BL = who is asking. (A FAR TAIL JUMP: its
.no:                            ; retf is this one's - kern_mega size pass 3,
    mov ax, 1                   ; with the stc that was a `cmp al, 2` kept for
    stc                         ; the parity the jump's byte now keeps: -2)
    retf                        ; CF = 1, AX = 1: not available here
section .text
%endif

; ---- osapi_xmem_run - a door cell (KERN-MEGA-PLAN 14.16) ----------------
; in:  DX:AX = the token of an OSAPI_XMEM_ALLOC block YOU own (its base)
; out: CF = 0, DX = the first of a RUN of DATA selectors and CX = the step
;      between them (8): selector k is the 64KB window from 32KB x k into the
;      block (cut at its end), so any 32KB of the block is wholly inside the
;      window at (offset >> 15), at (offset & 7FFFh). Freed with the block.
;      CF = 1, AX = 1 not available (every kernel but kern_mega in protected
;      mode) or no run of LDT entries free, 2 not a block of yours, or one
;      with a selector already (OSAPI_XMEM_SEL's or a run). UI-task context
; THE IN-PLACE READ OF A STORE OF RECORDS, where OSAPI_XMEM_SEL's one window
; re-aimed per read cannot serve an ISR and OSAPI_MEM_HUGE's 64KB windows cut
; a record that straddles one in two (the Video Player's hold and bank)
%ifdef KERN_MEGA                ; (every other kernel: OSAPI_XREFUSE, the cell)
osapi_xmem_run:                 ; (eleven bytes of .text: the segment binds
    push bx                     ; on kern_mega, so the [mega_on] test and the
    call xm_ownbl               ; rest are .cold's)
    call COLD_SEG:mega_xmrunf
    pop bx
    ret
%endif

; ---- osapi_mem_subseg - a door cell (KERN-MEGA-PLAN 14.44) -------------
; in:  AX = a paragraph offset into the CALLER's own region (the X cell's ES =
;      its DS), BL bit 0 = it will be far-called, BL bit 1 = CX is the
;      window's length in paragraphs (0 = to the end)
; out: CF = 0, DX = a DATA selector whose base is that paragraph and whose
;      limit runs to the region's end or 64KB, whichever is first (or CX
;      paragraphs, under bit 1), its CODE twin at DX - 8 when bit 0 asked
;      for one; the same selector again for
;      the same paragraph, freed with the region and moved with it. CF = 1,
;      every register kept: your segment + AX is the answer - every kernel
;      but kern_mega, and kern_mega in real mode, for an offset past the
;      region, or no LDT entry (a conventional region is a selector too in
;      protected mode, KERN-MEGA-MEMORY-PLAN MC7.4)
; THE ONE PIECE OF SEGMENT ARITHMETIC A RE-HOMED PROGRAM CANNOT DO ITSELF: a
; selector names its base, so "my segment + N" has no meaning above 1MB.
; Clear Skies' cs_xpand is the first caller (SPEC.md 88), Pixelstein's GEN
; and BT parts the next (KERN-MEGA-PLAN 14.38.4 S6)
%ifdef KERN_MEGA
section .cold
osapi_mem_subseg:               ; (the door's RCX kind's far body: DS = KDATA)
    cmp byte [mega_on], 0
    je .no
    jmp MEGA_SEL_CODE:mega_subsegf ; (`.mega`: KERN-MEGA-SEGMENTS-PLAN. A far
.no:                            ; tail jump, its retf this one's - kern_mega
                                ; size pass 3, -1)
    stc
    retf
section .text
%else
osapi_mem_subseg equ mod_gone   ; `stc / retf`: CF = 1, every register kept
%endif
%ifndef OS88_SHORTCUTS
osapi_arg_text_x equ mod_gone   ; no links on kern_small, so no parameter
%endif                          ; (SPEC.md 26.10.7): CF = 1

; ---- osapi_seg - API slot 0x022C (KERN-MEGA-MEMORY-PLAN MC7) ----------------
; BL = the verb, the X cell's ES = the caller's DS (SPEC.md 50.6.11):
;   SEG_LIN  DX = a segment or selector -> DX:AX = its linear base
;   SEG_REAL DX = a segment or selector -> DX = a real-mode segment with the
;            same base; CF = 1 there is none (above 1MB, off the 16-byte grid)
;   SEG_WIN  DX = a physical PARAGRAPH, CX = bytes (0 = 64KB), AX = a window
;            of yours to re-aim or 0 -> DX = a data selector over it, yours
;            until SEG_FREE or your end
;   SEG_SUB  DX = a segment or selector of yours, AX = a paragraph offset,
;            CX = paragraphs (0 = to its end, 64KB at most) -> DX = a data
;            selector based there
;   SEG_FREE DX = a window or a selector SEG_SUB made -> freed
;   SEG_SUBC as SEG_SUB, a CODE/DATA pair: DX = the data half, the code half
;            DX - 8 (KERN-MEGA-MEMORY-PLAN 8.1, RealDMG's recompiler)
;   SEG_BWIN DX = a selector of yours based in a block (a claim, a pool
;            block) -> DX = a BOUND window over that block, re-aimed by:
;   SEG_AIM  DX = a bound window, CX:AX = a byte offset into its block ->
;            DX = the window re-aimed there, AX = 0, the offset to use in
;            it. Legal in an FSXF_RATE hook (KERN-MEGA-MEMORY-PLAN 9.1, the
;            Video Player's BIGSP). CF = 1 on a real-mode kernel, where the
;            caller's own sum is the answer
;   SEG_AT   DX = a segment or selector, AX = a paragraph offset, CX = a
;            window of yours to re-aim or 0 -> DX = that window aimed at DX's
;            base + AX paragraphs, 64KB, CF = 0 - and DX = 0, CF = 0 when no
;            LDT entry is free. CF = 1 on a real-mode kernel, every register
;            kept: DX + AX is the answer there (the parts standard's op_at,
;            KERN-MEGA-MEMORY-PLAN MC7)
;   SEG_WINL DX:AX = a LINEAR base, CX = bytes (0 = 64KB), SI = a window of
;            yours to re-aim or 0 -> DX = a data selector over it, as
;            SEG_WIN; above 1MB too. CF = 1 on a real-mode kernel, which has
;            nothing above 1MB to window (SPEC.md 124.31.3)
; THE REAL-MODE ANSWER IS THE CALLER'S OWN ARITHMETIC - DX x 16, DX, DX + AX
; - so a package converted to these verbs runs unchanged on every kernel
; and needs no CPU_F_PM test; only kern_mega in protected mode, where a
; segment value is a selector and names a descriptor, does more
SEG_LIN     equ 0               ; OSAPI_SEG's verbs - apps/os88api.inc's
SEG_REAL    equ 1               ; mirror (tests/unit/t_mirror.py holds the
SEG_WIN     equ 2               ; two together)
SEG_SUB     equ 3
SEG_FREE    equ 4
SEG_SUBC    equ 5
SEG_BWIN    equ 6
SEG_AIM     equ 7
SEG_AT      equ 8               ; (refused below: protected mode's alone)
SEG_TILE    equ 9               ; (refused below too: SPEC.md 124.31.2)
SEG_WINL    equ 10              ; (and refused below: SPEC.md 124.31.3)
SEG_LEND    equ 11              ; kern_mega's lent stack (124.31.2), refused below too
SEG_HND     equ 12              ; kern_mega's handle descriptor (124.31.3), and too
SEG_TYPE    equ 13              ; kern_mega's code/data retype of a window (124.31.6), and too
SEG_LOW     equ 14              ; kern_mega's own region down to conventional memory (50.6.11), and too
SEG_FLAT32  equ 15              ; kern_mega 386+ 32-bit flat LDT pair (50.6.11, 141.2), refused below
SEG_CALL32  equ 16              ; kern_mega 386+ 32-bit flat call + IDT/IRQ bridge (50.6.11, 141.2)
section .cold
osapi_seg:                      ; (the door's RCX kind's far body: DS = KDATA)
%ifdef KERN_MEGA
    cmp byte [mega_on], 0
    je .rm
    call MEGA_SEL_CODE:mega_segf ; (`.mega`: KERN-MEGA-SEGMENTS-PLAN)
    retf                        ; (a call and not a far tail jump: this retf
.rm:                            ; is what proves the body far to os88ovlchk,
                                ; whose real-mode arm is a jump too)
    jmp KERNEL_SEG:osapi_segr   ; real mode's answers are `.text`'s on
section .text                   ; kern_mega: they are the TWIN a real-mode
                                ; bracket's table jumps to (SPEC.md 53.2.3),
                                ; and `.cold` is above 1MB there. Registers
                                ; alone - no DS is read - so the far frame
                                ; either caller built is the one its retf
                                ; returns through
osapi_segr:
%endif
    cmp bl, SEG_SUB
    je .sub
    cmp bl, SEG_SUBC
    je .sub                     ; ...a pair's data half: the same sum
    cmp bl, SEG_BWIN
    ja .no                      ; SEG_AIM is protected mode's alone - a real-
%if SEG_LIN != 0
  %error "osapi_seg tests SEG_LIN as BL = 0"
%endif
    test bl, bl                 ; mode caller's own sum is its answer - and
                                ; an unknown verb is refused. SEG_LIN is 0,
                                ; so a test (kernel size pass 20, -1; on
                                ; kern_big and kern_emu too since kern_mega
                                ; size pass 3, whose mul below took seven
                                ; bytes and so the parity this was)
    jne .ok                     ; SEG_REAL, SEG_WIN, SEG_BWIN: the value is
    mov ax, 16                  ; the answer, and SEG_FREE has nothing to free
    mul dx                      ; DX:AX = DX x 16: one mul where two shift
                                ; pairs and a CX bank were (kernel size pass
                                ; 3 of kern_mega, -7: xm_copy's shape)
    SKIPF2                      ; (every kernel since kernel size pass 20:
.sub:                           ; kern_small's old shape was its parity pad,
    add dx, ax                  ; and the test above is the other byte)
.ok:                            ; test ax, imm16 over .sub's add: flags only,
%if %isdef(KERN_SMALL) || %isdef(KERN_MEGA) ; and the clc below is the answer
    CLC_OR_STC .no              ; (kernel size pass 15: one `clc / retf` for
%else                           ; both). kern_small and kern_mega: the clc is
    clc                         ; CLC_OR_STC's `test al`, -1 - the byte that
    retf                        ; puts their hot routines after this back at
.no:                            ; their parity once the mul above took seven
    stc                         ; (kern_mega size pass 3). kern_big and
%endif                          ; kern_emu took the test bl, bl for that
    retf                        ; (an EVEN body: dsk_xfer, dsk_runcap,
                                ; dsk_next_clus_x and gfx_blit1_x after it
                                ; in `.cold` keep their measured parity)
section .text

; ---- osapi_img_name - a door cell (KERN-MEGA-PLAN 14.70.3) -------------
; in:  AX = the segment a driver's or module's image is loaded at - what the
;      claim table gives as the base of a MEM_K_DRV or MEM_K_MOD claim - with
;      BX = 0; or, BX = 1, a block's XMW_OFF in the pool above 1MB
;      (OSAPI_XMEM_WALK), where kern_mega puts both. ES:DI = 13 bytes
; out: CF = 0, the image's 8.3 file name at ES:DI, NUL-terminated, and AL = 0
;      a driver / 1 a module; CF = 1 no driver or module of the kernel's is
;      there (AX kept). Every other register kept
; WHICH IMAGE IS WHICH, for the Task Manager: a class-less driver (XMEM, the
; saver) shares its class with every other, and a module's header carries no
; name at all - the names are drv_tab's DRVR_FILE and mod_tab's MODR_FILE, and
; nothing reached them. A driver another module loaded on its own record
; (THMPAL, HDDTOOL) is in neither table and answers CF = 1; its header's own
; name at +16 is the caller's fallback. kern_small refuses (mod_gone): it
; ships no memory view to ask
%ifdef KERN_BIG
section .cold
osapi_img_name:                 ; (the door's RCS kind's far body: DS = KDATA)
    push cx
    push si
    or bx, bx
%ifdef KERN_MEGA
    jnz .hi
%else
    jnz .no                     ; BX = 1 names kern_mega's pool, and only it
%endif
    or ax, ax                   ; a row not loaded holds segment 0
    jz .no
    mov si, drv_tab + DRVR_SEG
    mov cx, DRV_MAX
.d:
    cmp [si], ax
    je .drv
    add si, DRVR_SIZE
    loop .d
    mov si, ss_row + DRVR_SEG   ; ...the saver's record, not in drv_tab
    cmp [si], ax
    je .drv
%ifndef KERN_MEGA
    mov si, xm_row + DRVR_SEG   ; ...and XMEM.DRV's
    cmp [si], ax
    je .drv
%endif
    mov si, mod_tab + MODR_SEG
    mov cx, (mod_tab_end - mod_tab) / MODR_SIZE ; (a count: a byte under the
.m:                             ; end compare - kernel size pass 14)
    cmp [si], ax
    je .mod
    add si, MODR_SIZE
    loop .m
.no:
    stc
    jmp short .out
%ifdef KERN_MEGA
.hi:
    cmp byte [mega_on], 0
    je .no
    call MEGA_SEL_CODE:mega_imgnf   ; SI = the row's segment word, CH = 0/1
    jnc .name                   ; (CF = 1: AX kept - mega_imgnf's, so no
    jmp short .no               ; bank here, and CH is .drv/.mod's answer:
%endif                          ; kern_mega size pass 3, -9)
.mod:                           ; SI is the row's segment word either way, and
    mov ch, 1                   ; the name's pointer is the word after it in a
    SKIPF2                      ; drv_tab row and a mod_tab row alike (asserted
                                ; - and test ax, imm16 over the mov below keeps
                                ; CH; the `or` in .c writes CF - pass 15)
.drv:                           ; below), so one load serves both
    mov ch, 0                   ; THE ANSWER IN CH, banked CX's high half, so
.name:                          ; the copy is lodsb/stosb through AL (kernel
    mov si, [si+DRVR_FILE-DRVR_SEG] ; size pass 16, -2)
    push di
    cld
.c:
    lodsb
    stosb
    or al, al
    jnz .c
    pop di                      ; (or: CF = 0, and mov keeps it)
    mov al, ch
.out:
    pop si
    pop cx
    retf
section .text
%else
osapi_img_name equ mod_gone     ; `stc / retf`: CF = 1, every register kept
%endif

; ---- osapi_xmem_walk - a door cell (KERN-MEGA-PLAN 13.6) ---------------
; in:  ES:DI = room for CX records of XMW_SIZE (6) bytes; BX = XMW_FIXED asks
;      kern_mega for the fixed areas under the pool too (below)
; out: CF = 0, AX = records written: every block the extended pool holds,
;      each {dw its offset from the pool's base in KB, dw its KB, db its
;      owner, db its class}. The owner byte is the pool's: an instance slot
;      for an OSAPI_XMEM_ALLOC block, 80h | slot for a package's REGION
;      placed above 1MB, 0A0h | slot for a CLAIM an OS88_HIGHMEM package took
;      there, 0C0h | row for a driver's claim, FDh a driver's image, FEh for
;      the kernel's own (the read-ahead store, module pairs), FFh for a cell
;      called outside any instance. The class byte is 0 but for a driver's
;      block on kern_mega, where it is the driver's DRVC_* (KERN-MEGA-PLAN
;      14.70.2). With BX = XMW_FIXED kern_mega first writes a record per
;      fixed area at the top of RAM - owner XMW_GDT..XMW_KCODE, offset past
;      the pool's KB (SPEC.md 50.6.9). BX = XMW_LONG is that with every
;      record EIGHT bytes, a kernel cache's whole tag at +6 (KERN-MEGA-PLAN
;      14.92). On kern_big the pool is XMEM.DRV's
;      and the walk is its table's (xmem.inc, SPEC.md 28.4.8): owner a slot
;      or FFh, XMW_LONG refused (CF = 1, AX = 2, nothing written), XMW_FIXED
;      putting the HMA's contents first when the tail is installed (SPEC.md
;      28.4.13), any other BX ignored. CF = 1, AX = 1 no pool: kern_small,
;      kern_mega in real mode, and a kern_big machine with no store
; THE TASK MANAGER'S "RAM IS RAM" (KERN-MEGA-PLAN 13.6): what is above 1MB, and
; whose, so a package's memory is one figure wherever it was placed.
%ifdef KERN_MEGA
osapi_xmem_walk:                ; (the body is .cold's: kern_mega size pass 1)
    call COLD_SEG:osapi_xmem_walkc
    ret
                                ; (its `.cold` body is beside
                                ; osapi_xmem_selc's, whose refusal it shares)
%elifndef KERN_BIG
osapi_xmem_walk equ xm_copy     ; kern_small: no extended memory, and its
                                ; xm_copy is AX = 1, CF = 1 with every other
                                ; register kept - this refusal to the byte, as
                                ; osapi_fsx_spk already borrows it (snd.inc)
%endif                          ; (kern_big's is XMEM.DRV's table, xmem.inc)

; ---- osapi_mem_codesel - a door cell (KERN-MEGA-PLAN 12.2, 10.3 item 51)
; in:  DX = the segment (or selector) a claim of yours is named by
; out: CF = 0, AX = the selector to FAR CALL code in it: DX itself on a
;      real-mode kernel, its LDT code alias on kern_mega (and a pair's code
;      half above 1MB); CF = 1 it has none (DX = 0, or a segment off the
;      512-byte grid or a data-only selector in protected mode)
; apps/os88api.inc's OS88_CODESEL is this slot's fast path for a claim below
; 1MB; a claim that may be anywhere asks the slot.
; Every kernel but kern_mega answers it IN THE CELL - `mov ax, dx / cmp ax, 1`
; (kernel size pass 14) - so the body is kern_mega's alone.
%ifdef KERN_MEGA
osapi_mem_codesel:              ; (the body is .cold's: kern_mega size
    call COLD_SEG:osapi_mem_codeselc ; pass 1)
    ret
section .cold
osapi_mem_codeselc:
    cmp byte [mega_on], 0
    je .rm
    jmp MEGA_SEL_CODE:mega_codeself ; (`.mega`: KERN-MEGA-SEGMENTS-PLAN. A
.rm:                            ; far tail jump, its retf this one's -
                                ; kern_mega size pass 3, -1)
    mov ax, dx
    cmp ax, 1                   ; CF = 1 iff DX = 0
    retf
section .text
%endif

; ---- osapi_rand - seed = seed*25173 + 13849; out: AX = new seed --------------
osapi_rand:
    push dx                     ; mul clobbers DX; only AX is an output
    mov ax, [osapi_seed]
    mov dx, 25173
    mul dx                      ; DX:AX = seed * 25173; keep the low word
    add ax, 13849
    mov [osapi_seed], ax
    pop dx
    ret

; ---- osapi_font_glyphs - the kernel's own 8x8 font (SPEC.md 6/20.3) ---------
; out: DX:SI = the glyph table, AL = FONT_FIRST, AH = FONT_LAST, CX = 8 bytes
;      per glyph, row 0 first, bit 7 leftmost.
;
; DX is an AMENDMENT to a shipped slot, which SPEC.md 20.8 rule 4 otherwise
; forbids: the cell used to answer with SI alone and the table was an offset
; in KERNEL_SEG. It moved to LOW_SEG to give KERN_CODE_MAX back 760 bytes - the
; largest single object the kernel's own segment was carrying - and an offset
; without a segment cannot say where it went. Recorded as a one-time exception
; on the same terms as slots 0x0120/0x0128: exactly ONE package reads this
; cell (apps/paint's text tool), it is in this tree, and `make` rebuilds it.
; A package that ignores DX now reads the wrong segment, so this invalidates
; every .o88 the same way a renumbering would.
;
; For an app that draws text into its OWN pixels rather than onto the screen
; (apps/paint's text tool). Before this it re-probed the ROM font through
; int 10h and carried the kernel's F000:FA6E fallback - 40 lines to arrive
; at a table the kernel already had.
osapi_font_glyphs:
    pushf
    cli                         ; snapshot before a module can be disabled
%ifdef KERN_MEGA
    mov si, [font_base]
    mov dx, [font_seg]
    cmp byte [font_last], FONT_LAST
    jbe .table
    push es
    mov es, [KLFP + KL_CMD + 2] ; readable image+BSS code alias, also on mega
    mov si, [es:klf_saved_base] ; old clients always borrow the stable ASCII
    mov dx, [es:klf_saved_seg]  ; face, never the optional provider's storage
    pop es
.table:
%else
    ; Both pairs are the SEGMENT word and then the OFFSET (font.inc's, and
    ; keyfont.inc's bank of them - asserted below the includes), so one
    ; `les dx` reads either into DX and ES, and `mov si, es` finishes the
    ; pair. ES is only a scratch word here, which a real-mode kernel may load
    ; with anything; kern_mega may not (an offset is no selector), so it
    ; keeps the four loads (kernel size pass 21, -7).
    push es
    les dx, [font_seg]          ; DX = the segment, ES = the offset
    cmp byte [font_last], FONT_LAST
    jbe .ascii                  ; (not `.table`: the two arms are one source
                                ; to tools/stkbalance.py, at two depths)
    mov es, [KLFP + KL_CMD + 2] ; readable image+BSS code alias
    les dx, [es:klf_saved_seg]  ; old clients always borrow the stable ASCII
.ascii:                         ; face, never the optional provider's storage
    mov si, es
    pop es
%endif
    popf
    mov ax, FONT_FIRST | (FONT_LAST << 8)
    mov cx, 8
    ret

; ---- osapi_file_dfree - free space where this app's writes will land -------
; The same V as the three name cells (SPEC.md 19.2.1), and for a sharper
; reason than symmetry: an app asks this to find out whether its save will
; fit, so an answer about a volume other than the one the save is going to
; is not merely stale, it is about the wrong disk.
osapi_file_dfree:
    call inst_vol_enter
    call COLD_SEG:dwf_dskw_dfree    ; its outputs and CF are ours. DIRECTLY,
    ret                             ; not through a dskw_dfree shim: this was
                                    ; the one cold shim in the kernel whose
                                    ; only reference was a call - every other
                                    ; one is an API cell or a kind template,
                                    ; where the near entry is the contract

; ---- osapi_vol_stat - the volume this app stands on, in four registers ------
; osapi_file_dfree's V and for its reason (SPEC.md 19.2.1): an app asks this
; about the disk its writes are going to, so an answer about the machine's
; idea of "current" would be about the wrong one.
%ifndef KERN_SMALL
osapi_vol_stat:
    call inst_vol_enter
    call COLD_SEG:dwf_dskw_vstat    ; AX/BX/CX/DX and CF are ours
    ret
%else
osapi_vol_stat equ osapi_snd_fm     ; a refusal on this kernel (SPEC.md
                                    ; 18.4.7.4): DOS is not on the small disks,
                                    ; and every other caller tests CF - the
                                    ; open of os88wseq.inc's stream then
                                    ; fails. The cell refuses with snd.inc's
                                    ; kern_small FM body, the same `stc` / `ret`
%endif

; ---- osapi_file_here / osapi_file_goto - the volume's location (SPEC.md 19.2)
;
; **These two answer for the CALLING INSTANCE now** (SPEC.md 19.2.1), not for
; the machine, and the change is worth reading because it turns this pair
; from a requirement into a convenience.
;
; What it used to say here was: the file API resolves every name in the
; volume's current directory, that is one global word shared by every window,
; so an app that means "where I saved last time" has to bank the pair and put
; it back - and four packages duly did (Note Pad, Tracker, Paint, ArtfulType),
; each with its own copy of the same six lines, each of them a bug waiting for
; the fifth package not to write them. The instance owns its directory now, so
; the kernel does that banking underneath every file cell (inst_vol_enter) and
; no package has to do it at all.
;
;   osapi_file_here   out DX = the calling instance's current directory (0 =
;                     the root), BL = its drive (0 = A:, 1 = B:). No disk I/O.
;   osapi_file_goto   in  DX = a cluster from osapi_file_here, BL = its drive;
;                     MOVES that instance there, and the machine with it.
;                     out CF=1 the volume could not be listed there and is
;                     back at the root with the write gate shut. This is a
;                     REMOUNT (SPEC.md 19.2) - real floppy I/O, UI-task
;                     context only, exactly like the other file slots.
;
; The four existing callers keep working unchanged: `here` still answers the
; folder the dialog just committed to (fdlg_reap_x's commit records it into the
; instance through fdlg_home_dir before the completion callback runs), and
; their `goto` back to it is now a compare that finds the volume already
; there. Redundant, not wrong -
; which is the only way to retire a duty a published slot handed to apps.
;
; A caller with no instance behind it - the kernel, a driver - gets the
; machine's own position, exactly as before.
;
; **A DRIVER only gets that because drv_call and drv_cp_call arrange it**
; (SPEC.md 51.2.3), and this sentence was a statement of intent until they
; did. A driver is not an instance, but inst_caller answers with the
; DISPATCHED CALLBACK's stamp, and the kernel enters a driver from inside
; one - ticking its row on the Drivers page is a Control Panel click. So this
; cell reported where the PANEL was standing, the hard-disk driver banked that
; as the system volume at DRVV_READY (SPEC.md 52.11), and Install then said
; "Need the system disk" with the system disk in the drive. The two entry
; points clear the stamp for the length of the call; the other two,
; drv_svc_call and drv_blk_call, deliberately do not and cannot reach here.
; -----------------------------------------------------------------------------
; DX and BL are the outputs; SPEC.md 1 makes everything else this routine's
; to preserve, BH and AX included.
osapi_file_here:
%ifdef OS88_FAT32
    call COLD_SEG:dsk_here16f   ; kern_mega: the 0FFFFh rule (SPEC.md 19.12.8),
    ret                         ; in `.cold`, which this segment is short of
%else
    push ax                     ; the reading is instance.inc's inst_where (DL
    call inst_where             ; = drive, AX = directory, the machine's own for
    mov bl, dl                  ; no instance), which banks BX - so BH is still
    xchg ax, dx                 ; the caller's here - and spends only DH, an
    pop ax                      ; output. (`xchg`, a byte under `mov dx, ax`:
    ret                         ; AX is the pushed one - kernel size pass 16)
%endif

; OSAPI_VOL_SYS (out BL = [dsk_bootvol], nothing else touched, flags
; included) is an INLINE cell (SPEC.md 20.3). [dsk_bootvol] is A: on a floppy
; machine and the installed PARTITION on one that boots from its hard disk
; (SPEC.md 52.10.3); the cell hands that fact OUT, so a package can reach the
; system disk's own folders - SYSTEM/FONTS is the first (SPEC.md 19.8) -
; without guessing a drive letter or walking every volume looking for one.

osapi_file_goto:
    push ax
    mov ax, dx
    mov dl, bl
%ifdef OS88_FAT32
    call COLD_SEG:dkf_dsk_chdir16   ; (0FFFFh refused, 19.12.8)
%else
    call COLD_SEG:dkf_dsk_chdir ; CF = the mount failed; it has already put
%endif
    jc .out                     ; the volume back at the root
    call inst_vol_mark          ; ...and the instance follows the machine:
                                ; this is a deliberate move, so it is where
                                ; that app now believes it is standing
.out:
    pop ax
    ret

; ---- osapi_file_goto_q - stand here to READ OR WRITE, not to list ------------
; in:  DX = the folder's first cluster (0 = the root), BL = the volume
; out: CF=0 moved; CF=1 and AX = FERR_*
;
; SPEC.md 19.2.2. The same two quiet paths dsk_goto has had since SPEC.md
; 22.5, published because a COPY ENGINE OUTSIDE THE KERNEL needs them just as
; much as the one inside it - the hard-disk installer was paying a full
; dsk_chdir per file and per chunk, twice, and a full chdir is the BPB, the
; FAT window, the directory scan, the sort and one icon harvest per file.
;
;   * A move INSIDE the current volume is a word. Nothing a caller can do
;     between two of these reads the LISTING: dskw_* resolve names by walking
;     [dsk_cwd]'s raw directory sectors, and so does dsk_find (SPEC.md
;     19.7.1). The FAT window and every derived geometry belong to the
;     VOLUME, which has not changed.
;   * Crossing to another volume is dsk_chdir_q (SPEC.md 18.9), which keeps
;     the BPB and the FAT window and skips the scan, the sort and the
;     harvest - and SPEC.md 18.8.2's banked window means the FAT usually is
;     not re-read at all.
;
; The cluster is range-checked HERE because the quiet path skips
; disk_mount's own .cwd_lost validation - dsk_goto's reason, and the same
; two compares.
;
; NOT a replacement for OSAPI_FILE_GOTO: this leaves the global listing empty
; and [dsk_lstale] raised, so a caller that is going to SHOW a folder wants
; the other one. The instance's folder is deliberately NOT moved either
; (no inst_vol_mark): this is where the caller is standing to do a job, not
; where the application now believes it lives.
; **THIS WAS A SECOND TRANSCRIPTION OF `dsk_goto`**, and SPEC.md 19.2.2 says
; so in as many words: the slot is "dsk_goto's two paths, which the kernel's
; own copy engine has had since 22.5, published because a copy engine outside
; the kernel needs them just as much". Two bodies, in the scarce section, and
; they had DRIFTED APART in both directions - this one had the [dsk_mntok]
; gate and dsk_goto did not; dsk_goto had the DVK_FILE / FSV_CHDIR arm and
; this one did not. The second of those was a BUG here (SPEC.md 62.9.1): on a
; redirected volume this wrote [dsk_cwd] behind the driver's back, and every
; name the caller then asked about was looked up in the folder it came FROM.
; Merging fixes it and gives dsk_goto the gate; the argument shuffle is four
; instructions and `pop` does not disturb CF, so .out returns dsk_goto's flag.
osapi_file_goto_q:
    push bx
    push dx
    mov al, bl                  ; dsk_goto takes AL = drive, BX = cluster
    mov bx, dx
%ifdef OS88_FAT32
    call COLD_SEG:dskf_dsk_goto16   ; (0FFFFh refused, 19.12.8)
%else
    call COLD_SEG:dskf_dsk_goto ; ...already published for DISKOPS.DRV (18.99.8)
%endif
    jc .out
    xor ax, ax                  ; the documented AX = 0, and it clears CF with
.out:                           ; it; on the CF=1 arm AX is dsk_goto's FERR_*
    pop dx
    pop bx
.ret:                           ; (GOTO_QM's refusal returns here too)
    ret

; ---- osapi_file_goto_qm - the quiet stand that MOVES THE INSTANCE (74.1) -----
; in:  DX = the folder's first cluster (0 = the root), BL = the volume
; out: CF=0 moved and marked; CF=1 and AX = FERR_* (nothing marked)
;
; osapi_file_goto_q and then inst_vol_mark, which is the one line the two
; differ by. GOTO_Q deliberately leaves the instance's own folder alone, and
; every package file cell first re-stands the machine there (inst_vol_enter,
; SPEC.md 19.2.1) - so a package that WORKS in a folder that is not its own
; (RunCPM's CP/M drives are folders, SPEC.md 74.3, and every BDOS call may
; change one) was undone by its very next read. This is the quiet move that
; sticks: no listing, no sort, no icon harvest, and the instance follows.
; It is what OSAPI_FILE_GOTO does minus the dsk_chdir, and inst_vol_mark
; preserves the flags, so GOTO_Q's CF answer is the answer.
osapi_file_goto_qm:
    call osapi_file_goto_q
    jc osapi_file_goto_q.ret    ; (a `ret` of its own was one more byte -
    jmp inst_vol_mark           ; kernel size pass 14)

; ---- osapi_video - the screen the program actually got (SPEC.md 39.2) --------
; out: AX = width, BX = height, CX = first row the dock owns (so the usable
;      desktop is rows MBAR_H..CX-1), DL = 0 VGA / 1 Hercules / 2 CGA,
;      DH = bits per pixel, 4 or 1
; -----------------------------------------------------------------------------
; osapi_vol_kind_x - what KIND of volume is this? (SPEC.md 18.7.2, a door cell)
; in:  AL = a volume index (0 = A:, 1 = B:, ...)
; out: CF=1 = no such volume; CF=0 with AL = VK_* and AH = VT_*
; clobbers: AX (the output), flags
;
; The first thing a package can ask about a volume other than by using it, and
; it exists because sysbench could not: its hard-disk block probes volume
; index 2 with a FILE_GOTO and assumed a hard disk, which SPEC.md 18.98's
; external floppies made false. OSAPI_VOL_* are the DRIVER's and refuse a
; package (SPEC.md 51), so there was no way to ask at all.
;
; TWO answers because they are two questions: a package wanting "is this a
; hard disk" wants the MEDIUM, and one wanting "will this go through a driver"
; wants the TRANSPORT. Conflating them is the bug this section exists for.
; -----------------------------------------------------------------------------
;
; COLD, and the cell names it (SPEC.md 20.3.2): a package asks this once, and
; the body's far return replaces a resident body plus the `.text` thunk it
; called into the cold half through (size pass 9, -6 resident). The body is
; with the ct_ trampolines below the %includes, because `.cold`'s first byte
; is vga12.inc's and this file's top half comes before it.

osapi_video:
    mov ax, [vid_pw]            ; THE PRIMARY, NOT THE DESKTOP UNION (39.2.1).
    mov bx, [vid_ph]            ; [vid_w]/[vid_h] are the whole virtual
                                ; desktop once a second display is extended,
                                ; and a package has no use for that number:
                                ; windows open on the primary, wm_fit confines
                                ; a frame to one display, and everything a
                                ; package draws is window-relative. Answering
                                ; the union made Arkanoid lay itself out for a
                                ; 1360px screen and then draw 115px of that
                                ; layout onto the OTHER MONITOR.
                                ;
                                ; The slot was already answering the primary
                                ; for CX below - the dock is chrome and chrome
                                ; is the primary's - so it was mixing the two
                                ; and could not have been right either way.
                                ; Identical on every one-display machine, where
                                ; [vid_pw] IS [vid_w]. ([vid_pw]/[vid_ph] and
                                ; not [vid_pwm1]+1/[vid_phm1]+1: vid_apply
                                ; writes all four in ONE copy from vid_w..
                                ; vid_hm1, and nothing else writes them, so
                                ; they are the same two numbers - kernel size
                                ; pass 18, -2)
    mov cx, [vid_dock_y0]
    mov dl, [vid_kind]
    mov dh, [vid_planes]        ; the bpp IS the plane count: 4 on a planar
    ret                         ; adapter, 1 where [vid_mono] = 1 - the one
                                ; fact vid_depth_set stores as a word, so the
                                ; two cannot disagree (kernel size pass 13: it
                                ; was a compare on [vid_mono] and two moves)
                                ; (NO PARITY PAD: kern_big's, here since
                                ; kernel size pass 13, went when pass 14 shared
                                ; GOTO_QM's `ret` above - and kern_small's odd
                                ; byte from the same `ret` cancels viddet.inc's
                                ; kern_small pad, which went with it. gfx_blit4,
                                ; font_run, the ISRs and the scheduler stay at
                                ; the parity t_hotpar pins, on both kernels)

osapi_seed:  dw 0                ; PRNG state (inline data: .bss takes no init)

; =============================================================================
; KFZ - the kernel breadcrumb (make KFZ=1; ships nowhere)
;
; For a reported hard freeze on ANY key ModPlug takes, on a machine with a
; hard disk mounted, that no emulator in this container reproduces. The
; package-side instrument (MPPDBG, apps/modplug) came back reading ZERO, so
; W_ONKEY is never reaching the package and the stall is in ui_task's own
; `.keys` branch - between int 16h and wm_pkgcall.
;
; ONE BYTE STORE, and it draws nothing. It painted raw framebuffer cells at
; x = 0 once, and lost that ground to the heartbeat, which needs the width;
; what it does now is set the byte the heartbeat paints AS ITS THIRD CELL, so
; a photograph of a stopped machine carries the mark as well as everything
; else. That also removes what made the first version delicate - three of the
; sites it marks run before gfx_lock is taken and one of them IS gfx_lock, so
; anything that drew through the gfx_* slots could deadlock on exactly the
; routine under suspicion.
;
; A later mark overwrites an earlier one, so the value is the HIGHEST step the
; last keystroke reached. It preserves every register and the flags - CF is
; live across blk_wake and kbm_key - which `mov` gives for free, and CS = DS
; in the kernel's near model so the store needs no segment setup.
; =============================================================================
; DDG - DRVDIAG=1's step mark (Makefile, sched.inc's ddg_paint): which step
; of loading a driver the boot is in. A plain store, flags untouched.
%macro DDG 1
%ifdef DRV_DIAG
    mov byte [ddg_step], %1
%endif
%endmacro
%ifdef DRV_DIAG                 ; ...and the knob is kern_big's alone: what it
 %ifndef OS88_DRIVERS           ; watches is drv_boot, which kern_small has not
  %error "DRVDIAG=1 is kern_big only: kern_small has no drv_boot and no drv_tab"
 %endif
%endif

%macro KFZ 1
%ifdef KFZTRACE
    mov byte [khb_kfz], %1
%endif
%endmacro

; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; CURUNLAZY - spend gfx_lock's deferred cursor hide (SPEC.md 7.1.4), with the
;             test that answers "already spent" INLINE.
;
; [cur_lazy] is one-way within a lock hold: the first drawing call clears it
; and every call after it finds nothing to do. cur_unlazy's body is 67 cycles
; measured and the call frame around it is most of what a NOT-owed hide cost -
; and NINETEEN sites in the drawing layer pay it, on every fill, line, glyph
; run, blit and scroll in the machine.
;
; Seven bytes a site to stop paying a near call and a return to be told no.
; The routine stays: this is its guard hoisted out, not a second copy of it,
; and the one .cold caller still reaches it through KERNEL_SEG:cw_cur_unlazy.
; -----------------------------------------------------------------------------
%macro CURUNLAZY 0
    cmp byte [cur_lazy], 0
    je %%spent
    call cur_unlazy
%%spent:
%endmacro

; -----------------------------------------------------------------------------
; THE TRAMPOLINES A BUILD DOES NOT PAY FOR (SPEC.md 2.6.2, kernel size pass 13)
; A `ct_` trampoline (below the includes) is 6 bytes that save 2 a CALL site,
; so at 2 sites it costs 2 and at 3 it is a wash - and the count is per BUILD.
; Where a target has 2 call sites on one kernel and more on the other, that
; kernel names the far call straight through the trampoline's own name:
; `call ct_x` is `call KERNEL_SEG:x` there, and no site changes. CALL sites
; only - a tail `jmp ct_x` would become a far jump to a `retf` body, so a
; target with one cannot go on this list. Counted off the assembled listing
; (the calls and jumps whose target is the trampoline's address), not the
; source: FDK and os88ui.inc's UI_* macros reach these too.
; -----------------------------------------------------------------------------
%ifdef KERN_BIG
  %define ct_cw_wm_clip_test KERNEL_SEG:cw_wm_clip_test ; 2 sites (small: 3)
%endif
%define ct_cw_font_run KERNEL_SEG:cw_font_run ; 1 site, os88ui's UI_RUN, on
                                ; kern_big and none on kern_small: fm_brun,
                                ; its tail, makes the far call (pass 21, -1)

; -----------------------------------------------------------------------------
; KSW_SECT / KSWK - THE ADAPTER SWITCH IS CTRL.DRV's (SPEC.md 39.11.2, kernel
; size pass 13). Setting a new PRIMARY is the Display page's alone at run time,
; so vid_switch and the routines only it reaches are assembled into the
; panel's image, `.modu`, on every kernel, and what they reach in the kernel
; they reach through the panel's CPXK hop (ctrl.inc's cp_kgo).
;
; kern_small went first: there vid_switch's one caller is the Display page -
; no drv_boot, no second display - and the walk out of it reaches vid_equip
; and wm_su_drop_all as well, which are KSW_SECT (`.modu` there, `.text` on
; kern_big, where EXTD.DRV's fsx restore and OSAPI_THM_SET reach them). The
; section is a NAME for those two so that tools/os88ovlchk.py, which reads
; source and evaluates no %if, files them as the `.text` they are on kern_big.
;
; kern_big followed (docs/plans/completed/ksp13/dispsw.md): vid_switch,
; vid_blank, vid_avail_test, vid_disp_init and vid_disp_other also run at
; boot. The display switch macros have a second expansion in .boot3
; (driver.inc, bvs_), reaching the kernel through
; BSWK/BSWC: the same hop, `.boot3`'s KGO_PAIR b3 (b3_kgo/b3_cgo). It was the
; blob's, with a pair of its own (KGO_PAIR bvs), until BOOT3-PLAN wave 4; only
; bvs_apply, the splash's first tick's, stays there. DRV_ATTACH's
; trade (SPEC.md 51): copies in images that come and go, against one in a
; segment every machine pays for.
; -----------------------------------------------------------------------------
%ifdef KERN_SMALL
  %define KSW_SECT .modu
%endif
%define KSW_GO cp_kgo           ; (a NAME too: the scan reads macro bodies,
%define KSW_CGO cp_cgo          ; and on kern_big's reading this is .text
%macro KSWK 1                   ; calling the image's hop)
    call KSW_GO
    dw %1
%endmacro
%macro KSWC 1                   ; ...the same into a near `.cold` routine
    call KSW_CGO
    dw %1
%endmacro
%macro KSWN 1                   ; ...and a plain near call to a routine that is
    call %1                     ; in the image on kern_small and resident on
%endmacro                       ; kern_big (vid_equip, wm_su_drop_all): the
                                ; scan does not read `call %1`
; (BSWK/BSWC, the boot's pair through b3_kgo/b3_cgo - `.boot3`'s since
; BOOT3-PLAN wave 4, the blob's bvs_kgo/bvs_cgo before it - are driver.inc's,
; beside the boot's expansions: a name of a boot-only label written here
; would be a reference into it from `.text` - tests/ovlrefs.txt)

; KGO_PAIR - %1_cgo / %1_kgo: CPXC's and CPXK's far hop, built by hand, for an
; image whose CS is not the kernel's: the call left the address of `dw target`
; on the stack, and this turns that word into a far return to just past it,
; with the TARGET SEGMENT's own `retf` (cw_kretf in .text, cold_kretf in .cold)
; as the near return on top - then RETFs into the target, whose near `ret`
; lands on that retf and comes back here. Every register and the flags are
; preserved both ways (MOV, LEA, PUSH, POP and RETF write none), so the kernel
; routine sees exactly what the site handed it. ONE tail for both: they differ
; in the segment slot and the retf. DS must be KERNEL_SEG at the site - the
; kernel half's segment slot is PUSHED from it. Expanded once an image: `cp`
; in CTRL.DRV (ctrl.inc), `hbg` in HIBER.DRV (hiber.inc), and the boot's in
; `.boot3` - `b3` (driver.inc) and kern_small's `bvw` (desk.inc); the blob's
; `bvs` went in BOOT3-PLAN wave 4. The CS it
; stores is the far return's, on the stack, spent before the hop returns - not
; a published segment, which is what os88ovlchk's CS rule is about.
%macro HBGC 1                   ; HIBER.DRV's CPXC (hiber.inc): its own far hop
    call hbg_cgo                ; into the near .cold routine %1 (kernel size
    dw %1                       ; pass 15)
%endmacro
%macro KGO_PAIR 1
%1 %+ _cgo:                     ; ovlchk: builds its own far frame
    push ax                     ; STKBALANCE-OK: a far frame built by hand, its
    push ax                     ; four slots spent by the RETF below and by the
%ifdef ROM_ADOPT                ; target's own return through cold_kretf. The
    push word [api_coldseg]     ; SEGMENT slot, [bp+4], is pushed WHERE `.cold`
%else                           ; RUNS NOW and not COLD_SEG: CTRL.DRV and
    push ax                     ; HIBER.DRV expand this, and a module names
%endif                          ; `.cold` only through a far call's segment,
    push ax                     ; which mod_cfix finds (MOVABLE-COLD-PLAN 4) -
    push bp                     ; straight into its slot, where a push and a
    mov bp, sp                  ; pop put it (kern_mega size pass 3, -4)
    push bx                     ; [bp+2] offset, [bp+4] segment, [bp+6] the
%ifndef ROM_ADOPT               ; near return, [bp+8] the far return's offset
    mov word [bp+4], COLD_SEG   ; and [bp+10] the call's own return, which
%endif                          ; becomes the far return's CS
    mov bx, cold_kretf
    jmp short %%t
%1 %+ _kgo:                     ; ovlchk: builds its own far frame
    push ax                     ; STKBALANCE-OK: the same frame, its target's
    push ax                     ; return through cw_kretf. The segment slot is
    PUSH_KCODE                  ; PUSHED: DS is KERNEL_SEG at every site - and
                                ; on kern_mega the DATA alias, which a RETF
                                ; refuses as #GP(0010): the Victory 286's Force
                                ; Color click, CTRL.DRV's retf below
    push ax
    push bp
    mov bp, sp
    push bx
    mov bx, cw_kretf
%%t:
    mov [bp+6], bx
    mov bx, [bp+10]
    mov [bp+10], cs
    lea bx, [bx+2]              ; past the `dw`
    mov [bp+8], bx
    mov bx, [cs:bx-2]           ; ...which names the target
    mov [bp+2], bx
    pop bx
    pop bp
    retf
%endmacro

%include "dskwin.inc"           ; THE FIRST INCLUDE, and that is the whole of
                                ; the mechanism (SPEC.md 2.1.2): `.lowbss` is
                                ; laid out in the order its contributors
                                ; appear, so the mount-owned buffers are its
                                ; first bytes only while this line is first.
                                ; tests/unit/t_lowwin.py is what notices if a
                                ; new include ever lands above it

%include "viddet.inc"           ; video adapters (SPEC.md 39): the splash
                                ; probes and sets the mode on its first tick,
                                ; so this must be resident with it

%include "splash.inc"           ; SPEC.md 2.9.4: the loading screen is STAGE
                                ; 2's now - it is drawn from the loader that
                                ; draws it, and its 967 bytes have left .text
                                ; entirely. The module opens `.boot2` and
                                ; hands .text back ITSELF, which is the shape
                                ; every other module out of .text has and the
                                ; one tools/kernsize.py can read: its
                                ; per-module markers give each %include the
                                ; section they end in, so a `section` wrapped
                                ; round this one here put splash back in the
                                ; image and the whole per-module pass refused
                                ; itself. What stays behind is [spl_live]
                                ; and four shims. This used to say "must be
                                ; resident within the image's opening
                                ; SPL_RESIDENT sectors (SPEC.md 15)
%ifdef KERN_BIG
; EXTD.DRV's entries (SPEC.md 39.19.6, kernel/extmod.inc). EXTCALL is the
; whole dispatch: a far call straight at the slot mod_need armed, with no
; thunk, because a slot at rest is mod_gone (CF = 1, registers kept) and
; every caller either sits behind a [vid_ndisp] > 1 test - which cannot be
; true without the image - or takes that refusal as the one-display answer.
; Here and not in extmod.inc because vidsel.inc, wm.inc, ui.inc and fsx.inc
; all call it and every one of them is %included first.
EXT_EXTEND  equ 0               ; vid_disp_init's Extend arm; CF = 1 Single
EXT_LAND    equ 1               ; ui_drag_size, CF INVERTED (1 = not moved)
EXT_STRADS  equ 2               ; wm_strads: CF = 1 not straddling. CF = 1
                                ; IN asks wm_strad_fit after it too (it was
                                ; EXT_APPLY, slot 3); mod_gone's CF = 1 out
                                ; answers both callers (kernel size pass 21)
EXT_DEAD    equ 3               ; ui_drag_dead, UNGATED: registers kept - the
                                ; last entry, moved into EXT_APPLY's slot
EXT_FITBOX  equ 4               ; wm_fit_box: registers kept = the primary
EXT_KINDNOW equ 5               ; wm_kind_now's arm: AL kept = the primary's
EXT_FSX     equ 6               ; fsx.inc's second-display arms, by AH:
EXTF_ENTER  equ 0               ;   vid_fsx_enter (AL = the display)
EXTF_LEAVE  equ 1               ;   vid_fsx_leave
EXTF_UNBLANK equ 2              ;   vid_fsx_unblank
EXTF_KIND   equ 3               ;   fsx_mode: BL = [fsx_wdisp]'s kind
EXTF_CAPS   equ 4               ;   fsx_caps: DL = window BX's display's kind
EXT_DISPLAY equ 7               ; wm_display's secondary arm, behind its gate
EXT_SPAN    equ 8               ; wm_disp_span: registers kept = the primary
EXT_FSRECT  equ 9               ; wm_fs_setrect's arm: CF = 1 one display
EXT_PHASE   equ 10              ; ui_drag_phase's arm, UNGATED: registers kept
                                ; (10 was EXT_DESK, retired with its one caller
                                ; - SPEC.md 11.91.7 - and EXT_PHASE, the last
                                ; entry, took its slot: the slot block is 4
                                ; bytes of .bss an entry - kernel size pass 20)
EXT_YLOW    equ 11              ; ui_ylow's arm, behind its caller's gate
                                ; (12 and 13 are the seam cuts, font.inc and
                                ; vga12.inc: the last two entries)
EXT_FRAME   equ 16              ; CGA window fringe or a clipped save-under
EXT_MENU    equ 17              ; menu_popup's clamp (CF = 1 in) and
                                ; menu_item_xor's highlight (CF = 0 in) on
                                ; the display under the menu (SPEC.md 12.4)
%macro EXTCALL 1
    call far [EXFP + %1*4]
%endmacro
%endif
%include "vidsel.inc"           ; which adapters the machine HAS, and moving
                                ; between them at run time (SPEC.md 39.11).
                                ; AFTER splash.inc and not beside viddet.inc,
                                ; because nothing here is reachable from the
                                ; splash and everything above it eats that
                                ; module's residency budget
%include "cpudet.inc"           ; CPU tiers + the A20 line (SPEC.md 41.1-41.3)
%include "xmem.inc"             ; the kernel's HALF of the store above 1MB
                                ; (SPEC.md 41.12): four cells, a boot sniff
                                ; and the dispatch. The gate itself, the
                                ; sizing, the allocator and both transports
                                ; are drivers/xmem/xmem.asm.
                                ;
                                ; It reads driver.inc's drv_load_at, drv_call,
                                ; drv_release and DRVR_/DRVC_ vocabulary, all
                                ; of which are BELOW it - NASM resolves the
                                ; labels and the equs across passes, and the
                                ; position is kept where it was so that
                                ; kern_small comes out byte-identical rather
                                ; than merely the same size (docs/
                                ; KERN-SPLIT-PLAN.md 1.1: a divergence that
                                ; hides in the rung's padding is still real)
%include "vidext.inc"           ; the external renderer hook (SPEC.md 120.3):
                                ; its macros are used in vga12.inc, font.inc,
                                ; icons.inc and mouse.inc, so it goes first
%include "vga12.inc"
%include "softgfx.inc"

; --- SPEC.md 39.27.5: A NO-VGA ARM THAT IS FALLEN INTO MUST EMIT CODE --------
; Here and not at the foot of vga12.inc, which is where it belongs and where
; the sw_* names are not defined yet - softgfx.inc is the include above.
;
; Four entries in vga12.inc are reached by FALL-THROUGH, from a GFXDISP that
; expands to nothing on kern_small or from a plain label. Writing the no-VGA
; arm as `equ sw_x` is the obvious thing and is wrong: an `equ` emits no code,
; so the entry falls past it into the next routine. It assembles, it boots, and
; gfx_fill_gray runs osapi_gfx_fill_pat's body - which is how it shipped, and
; PERFORMANCE.md Set 113c is what found it, a bench row rather than a gate.
;
; vga12.inc's NOVGA_ARM macro carries an assertion of its own and it CANNOT
; catch this: writing `equ` instead of the macro does not invoke the macro, so
; the assertion goes with it. This is the check that survives that, and putting
; the `equ` back is what tests it.
%ifndef GFX_VGA
 %if gfx_fill_gray_raw == sw_fill_gray
  %error "gfx_fill_gray_raw is an `equ` - the entry above FALLS THROUGH to it and an equ emits no code (SPEC.md 39.27.5)"
 %endif
 %if gfx_fill_pat_raw == sw_fill_pat
  %error "gfx_fill_pat_raw is an `equ` - see SPEC.md 39.27.5"
 %endif
 %if vga_save_vram == sw_save
  %error "vga_save_vram is an `equ` - see SPEC.md 39.27.5"
 %endif
 %if vga_restore_vram == sw_restore
  %error "vga_restore_vram is an `equ` - see SPEC.md 39.27.5"
 %endif
%endif
%include "font.inc"
%include "band.inc"             ; the 1bpp band composer (SPEC.md 5.9), which
                                ; is a KNOB again since 5.9.6 (`make BAND=1`)
                                ; and assembles to nothing without it: after
                                ; font.inc for font_glyphs and FONT_FIRST, and
                                ; after vga12.inc for gfx_blit1_x - it calls
                                ; both and defines neither
%include "mouproto.inc"        ; the serial packet's arithmetic, shared as SOURCE
                              ; with kerndos/kdmouse.inc (SPEC.md 96.45)
%include "mouse.inc"
%include "vmmouse.inc"          ; the VMware absolute pointer (SPEC.md 9.11) -
                                ; a row, a gate and a pump; the protocol and
                                ; its 386 island are VMMOUSE.DRV. AFTER
                                ; mouse.inc, which defines mou_apply_abs and
                                ; MOUPRIV_ENTER, and BEFORE sched.inc and
                                ; ui.inc, which use the VMM_POLL macro
%include "bootprof.inc"       ; the boot phase table (SPEC.md 15.5), BOOTPROF=1
%include "stkdiag.inc"        ; what an interrupt costs a task stack
                              ; (docs/plans/completed/STACK-SLOTS-PLAN.md), STKDIAG=1
%include "kbddiag.inc"        ; what the keyboard sent (SPEC.md 9.8.1),
                              ; KBDDIAG=1
%include "moudiag.inc"        ; ...and what the identify window saw (SPEC.md
                                ; 9.4.6), MOUDIAG=1. Both are knob-only and
                                ; both draw on the finished desktop, because
                                ; the machines they answer questions about are
                                ; the ones with no debugger
                              ; only: after sched.inc, whose PIT programming its
                              ; clock depends on, and before nothing - kmain
                              ; forward-references bprof_mark through the macro
%include "sched.inc"
%include "mega.inc"             ; kern_mega's protected mode, after the API
                                ; table its slot stubs are emitted for
%include "events.inc"
%include "clock.inc"            ; the system clock (SPEC.md 37): after
                                ; sched.inc, whose [ticks] it advances from
%include "blank.inc"            ; the idle screen blanker (SPEC.md 64): after
                                ; sched.inc for [ticks], events.inc for the
                                ; evq_pop/wm_wake_eaten drain that spends the
                                ; wake press (SPEC.md 74.1.1 - it was an
                                ; evq_init, a reset that ate the wakes, and
                                ; that routine no longer exists at all), and
                                ; vidsel.inc for the vid_blank_kind pair -
                                ; which is every module it reads, so this is
                                ; the first place it can go with none of its
                                ; dependencies still ahead of it
%include "wm.inc"
%include "memory.inc"           ; the claim heap (SPEC.md 50): after
                                ; instance.inc, whose records own the claims
%include "clip.inc"             ; the system clipboard (SPEC.md 55): after
                                ; memory.inc, whose heap the text lives in
%include "instance.inc"
%include "menu.inc"
%include "fprog.inc"          ; the file-operation progress widget (SPEC.md
                              ; 12.8): after menu.inc, whose bar geometry it
                              ; sits beside and whose menu_draw_bar gives the
                              ; borrowed pixels back; before disk.inc, which
                              ; steps it per sector
%include "toast.inc"          ; the transient one-line message (SPEC.md 59):
                              ; the bar's other tenant, beside fprog.inc for
                              ; the same reason. It sits in the CLOCK's field
                              ; (SPEC.md 59.8), so it no longer defers to that
                              ; widget and the order here is subject, not need
%include "ui.inc"
%include "apps.inc"
%include "assoc.inc"          ; file type associations (SPEC.md 54): the
                              ; tables and the icon composition. BEFORE
                              ; disk.inc, whose harvest calls into it.
                              ;
                              ; INCLUDED UNCONDITIONALLY AND GATED INSIDE
                              ; (SPEC.md 54.0), which is band.inc's idiom and
                              ; not a style choice: tools/kernsize.py brackets
                              ; every module with markers it inserts AT the
                              ; %include line, in Python, over kernel.asm's
                              ; raw text - so a %ifdef around this line puts
                              ; the OPENING marker inside the gate and the
                              ; closing one outside it, and the per-module
                              ; pass stops assembling with an undefined
                              ; KSMn_boot2. On a kern_small build the file
                              ; contributes zero bytes and reports as a zero
                              ; row, which is what band.inc already does
%include "mod.inc"            ; on-demand kernel modules (SPEC.md 2.8): the
                              ; loader and the far-pointer table. BEFORE
                              ; every module it serves, because a module's
                              ; own section carries the header that names
                              ; MOD_*
%include "lz.inc"             ; decompression (docs/plans/O88-COMPRESSION-PLAN.md):
                                ; BEFORE every loader that calls it, and it
                                ; calls nothing itself - no kernel data, no
                                ; kernel routine, just the caller's two
                                ; segments and a four-byte stack frame
%include "disk.inc"
%include "diskw.inc"          ; the FAT write path (SPEC.md 18.4): after
                                ; disk.inc, whose constants and layout it uses
%include "ascw.inc"           ; the ASSOC.DAT flush (SPEC.md 54.7.6), into
                                ; FORMAT.DRV's image: after assoc.inc, disk.inc
                                ; and diskw.inc, all three of whose names it uses
%include "diskops.inc"        ; DISKOPS.DRV, the disk operations - the
                                ; cloner (SPEC.md 18.99) first: after
                                ; diskw.inc, whose FERR_* neighbours its own
                                ; CERR_*, and before files.inc, which arms it
%include "compress.inc"       ; ...and the one thing that COMPRESSES (SPEC.md
                                ; 20.15), which rides in the CLONER'S image:
                                ; this file emits `.modl` after diskops.inc's
                                ; header and not one byte of `.text`, and
                                ; modl_end below both is where the image ends
%include "loader.inc"
%include "files.inc"
%include "filecp.inc"        ; Cut/Copy/Paste and the recursive paste
                                ; engine (SPEC.md 22.3) - after files.inc,
                                ; whose fm_* it reads
%include "fdlg.inc"             ; the Standard File dialog (SPEC.md 38)
%include "icons.inc"
%include "desk.inc"
%include "dock.inc"
%include "dockmod.inc"            ; empty unless DOCK_OPT (kern_big)
%include "extmod.inc"             ; EXTD.DRV, the extended desktop
%include "winmod.inc"             ; WIN95.DRV, the Windows theme (SPEC.md 76.14)
%include "deskmod.inc"            ; DESK.DRV, the desk layer (SPEC.md 11.103.10)
%include "stikmenu.inc"           ; STIKMENU.DRV, the Sticky Apps menu (110.12)
                                  ; (SPEC.md 39.19.6) - kern_big only
%include "serial.inc"             ; SERIAL.DRV, desktop UART lease (115)
%include "keyboard.inc"           ; KEYBOARD.DRV and narrow lifetime glue
%include "fsck.inc"               ; FSCHECK.DRV, the disk checker and
                                  ; defragmenter System Check loads (118.14)
%include "ctrl.inc"
%include "desksc.inc"           ; desktop shortcuts (SPEC.md 26.8): empty
                                ; unless OS88_SHORTCUTS (kern_big). AFTER
                                ; ctrl.inc, because it emits into CTRL.DRV's
                                ; .modc and that image's HEADER must be first
%include "hiber.inc"            ; hibernate and resume (SPEC.md 87): the
                                ; resident thunks, the probe, and HIBER.DRV.
                                ; After mod.inc for MOD_*, a size here
%include "cpwide.inc"           ; CPWIDE.DRV, the wide Control Panel's face
                                ; (SPEC.md 135) - after ctrl.inc, whose
                                ; numbers it reads; kern_big only
%include "wallmod.inc"          ; WALL.DRV, the desktop wallpaper (SPEC.md
                                ; 136) - kern_big only

; --- the modules' far-pointer slots (SPEC.md 2.8.1): ONE BLOCK PER MODULE,
; --- EXACTLY AS LONG AS THAT MODULE'S OWN X_NENT. Here, below every module's
; --- %include, because RESB wants a constant it has already seen. MODFP emits
; --- the .bss block AND its mod_fpt word together, and refuses an id out of
; --- MOD_* order or a count below one - mod_fpr's CX of 0 would make
; --- mod_disarm's `loop` run 65,536 times. The blocks are contiguous, so the
; --- sentinel word is the end of the last one and mod_init_x clears the whole
; --- run in one pass.
%assign MODFP_I 0
%macro MODFP 3                  ; label, MOD_ id, entry count
  %if %2 != MODFP_I
    %error "MODFP: %1 is module id %2 but is block MODFP_I - mod_fpt is indexed by id, so the blocks must be declared in MOD_* order"
  %endif
  %if %3 < 1
    %error "MODFP: %1 declares no entries; mod_disarm would loop 65,536 times"
  %endif
section .bss
%1: resb %3*4
section .text
    dw %1
  %assign MODFP_I MODFP_I+1
%endmacro
section .bss
mod_fp:
section .text
mod_fpt:
    MODFP CPFP, MOD_CTRL, CP_NENT
    MODFP FMFP, MOD_FMT, FM_NENT
    MODFP CLFP, MOD_DISKOPS, CLO_NENT
%ifdef KERN_BIG
    MODFP HBFP, MOD_HIBER, HB_NENT
%endif
%ifdef FCP_MOD
    MODFP FCPFP, MOD_FCP, FCP_NENT
    MODFP FDFP, MOD_FDLG, FD_NENT
%endif
%ifdef DOCK_OPT
    MODFP DKFP, MOD_DOCK, DK_NENT
%endif
%ifdef KERN_BIG
    MODFP EXFP, MOD_EXT, EXT_NENT
    MODFP WNFP, MOD_WIN, WN_NENT
    MODFP DKDFP, MOD_DESK, DKD_NENT
    MODFP SMNFP, MOD_STIKM, SMN_NENT
%endif
    MODFP SERFP, MOD_SER, SER_NENT
    MODFP KLFP, MOD_KEYBOARD, KL_NENT
%ifdef KERN_BIG
    MODFP CPWFP, MOD_CPW, CPW_NENT ; the wide panel's one entry (SPEC.md 135.4)
    MODFP WLFP, MOD_WALL, WL_NENT ; the wallpaper's one: thm_desk's door
%endif                          ; (SPEC.md 136.5)
%ifdef OS88_SHORTCUTS
    MODFP SETFP, MOD_SETS, 1    ; the settings core's ONE slot, CPE_SC (2.8.7)
%endif
    MODFP KBFP, MOD_KBM, KBM_NENT ; the keyboard mouse's pointer half (2.8.8):
                                ; its slots are the gate, an empty one being
                                ; mod_gone's CF = 1, "not mine" (9.6.7)
%if MODFP_I != MOD_MAX
  %error "MODFP: MODFP_I blocks against MOD_MAX rows"
%endif
    dw mod_fp_end
section .bss
mod_fp_end:
section .text
MOD_NSLOT equ (mod_fp_end - mod_fp) / 4
%include "driver.inc"           ; loadable drivers (SPEC.md 51): after
                                ; diskw (it reads and writes the system disk)
                                ; and memory (a driver image is a claim)
%include "snd.inc"              ; the sound layer (SPEC.md 34): PC speaker
%include "fsx.inc"              ; fullscreen exclusive (SPEC.md 53): after
                                ; sched.inc (the freeze bytes), instance.inc
                                ; (the fence), snd.inc (the release walk)
                                ; and viddet.inc (the mode leaves)

; (SPLGATE's landing pads and spl_gate were here, SPEC.md 2.9.5.2: gone with
; their last two sites in BOOT3-PLAN wave 4 - see SPLCALL's note above.)

; =============================================================================
; BOOTMARK=1's blocks (see the MARK macro above)
;
; DOWN HERE for the shims' reason, which the block below spells out: this is
; .text, and .text above the %includes pushes splash.inc out of the image's
; first SPL_RESIDENT sectors. Putting it here cost one build to learn and the
; error names splash rather than this.
; =============================================================================
%ifdef BOOT_MARK
; -----------------------------------------------------------------------------
; MARK / mark_stamp - `make BOOTMARK=1`: stamp one block into the bottom of the
;                     screen for a call in kmain that RETURNED
;
; in:  AL = the block's index, bit 7 set for a tall one
; out: nothing - every register and the flags preserved, for BPMARK's reason:
;      a mark may go between any two calls below without changing what either
;      of them did
;
; It is for ONE question, and it is the question no other instrument here can
; answer: a machine that reaches the loading screen and then STOPS. The splash
; bar cannot say where - it is one number, and kmain only moves it three times
; - BOOTPROF's phase table needs a boot that reaches a desktop to print it on,
; and 86Box has no debugger to attach to the machine that shows the fault.
;
; Nothing in here reads state the boot could already have broken: the geometry
; is the SPLASH's, published before the handoff and known good because the bar
; is on screen, and the fill is spl_bar's own routine. A marker that needed a
; working kernel would not survive the boot it exists to diagnose.
;
; The blocks are COUNTED, not read: N blocks means N calls returned, so the
; freeze is in call N+1 of the table in the commit message.
; -----------------------------------------------------------------------------
MARK_X0     equ 4               ; the first block's byte column - 32 pixels in,
                                ; which clears the dialog on every adapter
MARK_UP     equ 14              ; rows up from the bottom of WHATEVER screen we
                                ; got: 466 on VGA, 334 on Hercules, and the
                                ; loading screen draws on neither
MARK_H      equ 6               ; a block...
MARK_H5     equ 12              ; ...and every fifth, so thirty of them are
                                ; countable without a ruler
MARK_PREVUP equ MARK_UP + 10     ; ...and ten rows above that, the mark the
                                ; PREVIOUS boot reached - the row that answers a
                                ; machine which RESETS instead of stopping
MARK_MAXIDX equ 67              ; the largest index any MARK uses
MARK_SLOT   equ 0x0590          ; 0000:0590 - beside the boot sector's own DPT
                                ; copy at 0x0580 and inside the same page it
                                ; already argues is free (boot/boot.asm), which
                                ; is below the kernel and above the BIOS data
                                ; area, so nothing here or in the BIOS owns it
MARK_MAGIC  equ 0x8088          ; ...and a signature, because a BIOS that
                                ; cleared RAM on the way round must read as NO
                                ; answer rather than as marker zero

; -----------------------------------------------------------------------------
; mark_here - stamp the index that FOLLOWS the call (SPEC.md 15.1.1)
; in:  the byte at the return address
; out: AL = that byte - which is what `mov al, N` left there before, so it is
;      what callers already tolerate. Every other register and the flags are
;      preserved.
;
; `[bp+2]` is the return address and BP addresses SS, which is where a stack
; is: the one place in this kernel where SPEC.md 2.1's SS != DS is being USED
; rather than worked around. The byte is read `cs:` because CS is the segment
; that is EXECUTING and DS is not KERNEL_SEG at every MARK site - the first of
; them runs before the kernel has a data segment at all.
;
; AX is deliberately not saved. `MARK n` has always ended with AL = n (the old
; macro wrote it and mark_stamp handed back what it was given), so nothing can
; be relying on AL across a mark, and two bytes here are two bytes.
; -----------------------------------------------------------------------------
mark_here:
    push bp
    mov bp, sp
    pushf
    push bx
    mov bx, [bp+2]              ; ...the return address
    mov al, [cs:bx]             ; ...the index byte sitting at it
    inc word [bp+2]             ; ...and the `ret` below steps past it
    call mark_stamp
    pop bx
    popf
    pop bp
    ret

mark_stamp:
    pushf
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov bx, MARK_H
    test al, 0x80               ; bit 7: one of the tall every-fifth ones
    jz .plain
    mov bx, MARK_H5
.plain:
    and ax, 0x007F              ; ...and the rest of it is the index
    mov si, ax                  ; banked: gfx_rowbase spends AX, CX and DX
    mov es, [vid_seg]
    mov ax, [vid_h]             ; the LIVE height (SPEC.md 39), never a
    sub ax, MARK_UP             ; reference constant - this runs on all three
    call gfx_rowbase            ; adapters and two of them are not 640x480
    add ax, si
    add ax, MARK_X0
    mov di, ax
    mov cx, 1                   ; one byte = eight pixels
    mov al, 0xFF
    cld
    call mark_fill
    call mark_note              ; SI is still the index: nothing above spends it
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; mark_note - bank the index in SI where a RESET cannot reach it
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; mark_fill - one block, ES:DI, CX bytes wide, BX rows tall, AL = the ink
;
; THE MARKER MAY NOT BORROW THE SPLASH'S FILL, and that is what it used to do:
; `SPLCALL splf_fill` into `.boot2`. The blob is given back to the heap after
; spl_finish (SPEC.md 2.9.5), so every mark from 32 on drew through a pointer
; the macro's own guard now refuses - which is a marker that goes quiet exactly
; where kmain stops being about the boot and starts being about the desktop,
; the half a boot diagnostic is least able to spare. FIELD-REPORTED as a run of
; blocks ending at 31 on a machine that was frozen somewhere past it.
;
; It is nine instructions and it owes nothing to anything: gfx_nextrow inlined,
; the same three words spl_fill reads, through DS - which is KERNEL_SEG at
; every mark site by the time this can run.
; -----------------------------------------------------------------------------
mark_fill:
    push bx
    push cx
    push di
.row:
    push cx
    push di
    rep stosb
    pop di
    pop cx
    add di, [vid_rowadd]
    test di, [vid_wrapbit]
    jz .next
    add di, [vid_wrapfix]
.next:
    dec bx
    jnz .row
    pop di
    pop cx
    pop bx
    ret

mark_note:
    push ax
    push es
    xor ax, ax
    mov es, ax
    mov word [es:MARK_SLOT], MARK_MAGIC
    mov [es:MARK_SLOT+2], si
    pop es
    pop ax
    ret

; -----------------------------------------------------------------------------
; mark_prev - stamp what the previous boot reached, one row above this one
;
; A machine that RESETS rather than stops erases the whole band on its way
; round, so the run of blocks says nothing: every cycle starts from none. This
; is the one block that survives it, and in a boot LOOP it is the answer -
; it settles on the same column every cycle, and that column is the call.
; -----------------------------------------------------------------------------
mark_prev:
    pushf
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    xor ax, ax
    mov es, ax
    cmp word [es:MARK_SLOT], MARK_MAGIC
    jne .out                    ; never written, or a POST that cleared it
    mov ax, [es:MARK_SLOT+2]
    cmp ax, MARK_MAXIDX
    ja .out
    mov si, ax
    mov es, [vid_seg]
    mov ax, [vid_h]
    sub ax, MARK_PREVUP
    call gfx_rowbase
    add ax, si
    add ax, MARK_X0
    mov di, ax
    mov cx, 1
    mov bx, MARK_H5             ; always tall: there is only ever one of these
    mov al, 0xFF
    cld
    call mark_fill
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; mark_hook / mark_faulted - take the CPU's own exception vectors, so a fault
;                            STOPS with its number on screen instead of
;                            cascading to a shutdown and resetting the machine
;
; A 286 answers a fault it cannot deliver with a shutdown cycle, and the board
; wires that to RESET - so the defect erases its own evidence. These stubs stop
; instead, and the block they leave in the 60..67 band names the vector.
;
; NOT vector 2: that is NMI and a parity report is not ours to swallow. Not 8
; upwards either - on a PC those are the remapped IRQs, so the machine's timer
; and its sound card own them, not the CPU.
; -----------------------------------------------------------------------------
%macro MARKFSTUB 1
    mov al, (%1) | 0x80
    jmp short mark_faulted
%endmacro

mark_fstubs:                    ; FOUR BYTES each, indexed by vector number -
    MARKFSTUB 60                ; which is the IVT's stride too, so the same
    MARKFSTUB 61                ; multiply lands in both tables
    MARKFSTUB 62
    MARKFSTUB 63
    MARKFSTUB 64
    MARKFSTUB 65
    MARKFSTUB 66
    MARKFSTUB 67

; -----------------------------------------------------------------------------
; mark_beacon - the crudest "we got here" this machine can be asked for
;
; It depends on NOTHING: not DS, not [vid_seg], not [vid_h], not gfx_rowbase,
; not spl_fill, not a mode set. Four bytes at offset 0 of all three framebuffer
; segments, so whichever one this adapter answers at gets a short white run in
; the TOP-LEFT CORNER and the other two write to RAM nobody reads.
;
; It exists because the band at the bottom said nothing, and a marker that says
; nothing has two readings - the code never ran, or the marker never drew. This
; separates them: corner AND band = both work; corner ALONE = kmain is running
; and the drawing path is what is broken; NEITHER = kmain was never entered and
; the fault is above it, in the loader's tail or the far jump itself.
;
; Needs a stack for the call, and at the top of kmain that is still the BOOT
; SECTOR's - which the loader has been running on all along, so it is known
; good at exactly the moment this is asked.
; -----------------------------------------------------------------------------
mark_beacon:
    push ax
    push cx
    push di
    push es
    mov ax, 0xA000              ; VGA planar FIRST, and the order is the point:
    call .one                   ; a VGA in mode 12h decodes A000 alone, so the
    mov ax, 0xB000              ; other two are writes onto a bus with nothing
    call .one                   ; on it. Harmless on every machine seen here -
    mov ax, 0xB800              ; but if one of them ever is not, the corner is
    call .one                   ; already drawn by the time we find out
    pop es
    pop di
    pop cx
    pop ax
    ret
.one:
    mov es, ax
    xor di, di
    mov cx, 4
    mov al, 0xFF
    cld
    rep stosb
    ret

mark_faulted:
    cli
    KDS
    call mark_stamp
.h:
    hlt                         ; and STAY here: the screen is the report
    jmp short .h

mark_hook:
    pushf
    cli
    push ax
    push bx
    push cx
    push si
    push di
    push es
    xor ax, ax
    mov es, ax
    mov si, mark_fvec
    mov cx, MARK_FNVEC
.v:
    lodsb                       ; AL = the vector to take
    xor ah, ah
    mov di, ax
    shl di, 1
    shl di, 1                   ; DI = vector * 4: the IVT slot...
    mov bx, di
    add bx, mark_fstubs         ; ...and its stub, at the same stride
    mov [es:di], bx
    mov [es:di+2], cs
    loop .v
    pop es
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    popf
    ret

mark_fvec   db 0, 1, 3, 4, 5, 6, 7
MARK_FNVEC  equ $ - mark_fvec
%endif

; =============================================================================
; The cold segment's shims (SPEC.md 2.6)
;
; This block is BELOW every %include on purpose, and it is the one thing about
; it that is not obvious. It used to sit up with the API stubs, which is above
; splash.inc - and splash.inc has to end inside the image's first SPL_RESIDENT
; sectors (SPEC.md 15), because the boot sector ticks the bar while the rest of
; the kernel is still arriving. The shims were 140 bytes then and fitted; the
; file modules (below) took them past 500 and pushed the splash out of its
; sectors, which fails the build with an error naming splash and nothing else.
; Anywhere in .text is correct for a shim. Here is the only place that stays
; correct as the list grows.
;
; Two directions, four and six bytes each:
;
;   cw_*  what COLD code calls OUT to. Cold code runs with CS = COLD_SEG, so a
;         near call to resident code would be a displacement computed between
;         two address spaces - it assembles clean and runs wrong, which is what
;         tools/os88ovlchk.py exists to refuse.
;
;   the named thunks, what the kernel calls IN. A cold routine keeps its
;         ordinary near `ret` and the thunk owns the far call, so the PUBLIC
;         name is the thunk and the body is the same name with _x. Every
;         caller outside is unchanged, including the OSAPI_SLOT/OSAPI_NSTUB
;         cells - which matters, because a macro ARGUMENT is a call site that
;         os88ovlchk.py cannot see (the `call` is in the macro body, as
;         `call %1`), so nothing would have reported those.
;
; A SHIM IS NOT OWED (SPEC.md 2.6.1). When the body has no near caller of its
; own it can simply end in `retf` and the far call can land on it - 84 of them
; went that way, 340 bytes, and `.text`'s rung slack went 88 bytes to 162.
; FOUR MORE WENT IN SIZE PASS 2 and the census above had drifted: font_width,
; inst_park_req and sched_mode_get each had exactly ONE reference in the whole
; tree - their own shim - and wm_su_stale is the "one that tail-jumps" this
; paragraph named as impossible.  It is merely dearer: wm_su_drop has three
; other NEAR callers and must keep its near `ret`, so the jump became
; `call wm_su_drop / retf` and that row is worth 2 bytes rather than 4.
; What is left here is what still could not: a body with a near caller, one
; that near-calls a LOCAL helper (that helper's `ret` is inside the same
; extent and has to stay near), and one whose thunk is named by a dispatch
; table rather than by a call. os88ovlchk.py gates the
; distinction in both directions, because `ret` pops two bytes and `retf` pops
; four and the wrong one does not fault - shown to fire here by putting
; sched_mode_get's near `ret` back, which named all four of its far call
; sites and refused.
;
; **AND WHERE A CELL ALREADY PUBLISHES THE ROUTINE, THE CELL IS THE DOOR**
; (size pass 9; MODULE-SELFCONTAIN-PLAN 5's apic_ rule taken the whole way).
; Twenty-one shims below (kern_big's count) are `cw_X equ apic_X`: the name
; stays, so not one far call site changed, and it lands on the routine's own
; OSAPI cell, which for a caller whose DS is already KERNEL_SEG IS the shim's
; semantics - the cell's push/pop of DS and its `retf` touch no flag and no
; other register. Four bytes each. What it costs is the cell's DS switch, ~50
; cycles a call on an 8088 for a SLOT cell (a rare cell's alias is a KDOOR
; site since kernel size pass 19's T5),
; and two or four bytes more of stack - so it is taken only where every
; caller is a dialog, a window being built, the Control Panel or a hibernate
; step, and NOT for the drawing shims a repaint calls by the dozen
; (gfx_fill/frame/fill_pat, font_run - the lock pair took its cell in size
; pass 13, a lock being per OPERATION), nor - until SPEC.md 14.8 made Bounce
; a package - for anything a built-in WORKER called from its 128-byte slice
; (task_sleep, task_yield, wm_clip_set, wm_content: the Bounce task's). No
; kind has a task now.
; =============================================================================
%ifdef KERN_SMALL
cw_kretf:           retf                ; (kern_small's is still a byte of its own,
%endif                                  ; below: the door's parity there)
cw_clk_snapshot:        call clk_snapshot
%ifdef KERN_SMALL
                    retf
%else
cw_kretf:           retf                ; THE .text `retf` an image's hand-built
%endif
                                        ; far hop lands a near `ret` on: DOCK.DRV's
                                        ; dkk_* stubs, EXTD.DRV's exk_go and
                                        ; CTRL.DRV's cp_kgo. It was the tail of
                                        ; cw_app_close_win until that shim went
                                        ; behind the rare door (kernel size pass
                                        ; 19, P4 - SPEC.md 20.3.4), a byte of its
                                        ; own after that, and is the tail of
                                        ; cw_clk_snapshot now on the big kernels
                                        ; (kernel size pass 23, -1: their .text
                                        ; change is even with it, and the door
                                        ; keeps its parity)

; (...and the six the Date/Time page's editor reached here - cw_clk_mlen,
; _put_mon, _put2, _put4, _h12h, _ampm - went in kernel size pass 13: CTRL.DRV
; reaches the near bodies through its own CPXK hop, ctrl.inc's cp_kgo, so the
; 24 bytes SPEC.md 37.93 paid for them are back and there is still one copy
; of clk_mlen, the leap-year rule)
%ifdef KERN_SMALL
cw_cur_unlazy:          call cur_unlazy     ; gfx_blit1_x's (SPEC.md 5.4.2), on
                    retf                    ; kern_small; kern_big's one caller
%endif                                      ; is DOCK.DRV, through spw_near
%ifdef KERN_BIG
cw_cur_lazyrect:        call cur_lazyrect   ; ...and SPEC.md 7.1.4.5's rect
                    retf                    ; form, which is the one a BAND asks
; ...and the REFCOUNTED pair (SPEC.md 7.1), which the screen saver's cold half
; brackets a session with: the arrow has to be off the glass for as long as
; something is drawing over it, and every gfx_lock/gfx_unlock inside a frame
; then nests underneath and draws nothing (SPEC.md 79.6). kern_big's, like the
; saver itself. (Both are behind the rare door since kernel size pass 19.)
%endif
cw_font_run:            call font_run
                    retf
%ifdef KERN_BIG                 ; ...and gfx_disp_enter is dual display's
cw_gfx_disp_enter:      call gfx_disp_enter
                    retf
%endif
cw_gfx_fill:            call gfx_fill
                    retf
cw_gfx_fill_gray equ apic_gfx_fill_gray ; THE CELL IS THE DOOR (size pass 9)
;(cw_gfx_fill_pat and cw_vga_xor_rect_vram went in kernel size pass 21: their
; one site each, files.inc's fm_more_mark and fm_dgxor, bank BP and go through
; cw_mem_disp's `call bp`)
%ifdef OS88_THEME              ; (kern_small: vga12.inc aliases it)
cw_thm_desk equ apic_thm_desk   ; THE CELL IS THE DOOR (size pass 13): the
                                ; desktop's ground, once per damaged zone
%endif
%ifdef DOCK_OPT
; (cw_dock_band went in kernel size pass 14: its three callers - DOCK_GEOM's
; blob and CTRL.DRV copies and EXTD.DRV's fullscreen restore - reach
; dock_band through their image's own hop)
cw_gfx_clip_query:      call gfx_clip_query ; CLIPQF: shared region query
                    retf                    ; from .cold (SPEC.md 30.6.1)
%endif
; THE SCREEN SAVER'S WAY BACK (SPEC.md 79.6), and it is THREE calls behind one
; shim rather than three shims, because the image rung it comes out of has
; single-figure bytes left in it (docs/KERNEL-MEMORY.md). wm_paint_all deliberately forces NEITHER
; the bar nor the strip - the dither it lays starts at MBAR_H and stops above
; the dock, so nothing in it has ever been able to touch either (SPEC.md 12.9,
; 30.3.2) - and a saver session has drawn over both. fsx_restore is the other
; caller that has to say so, and for the identical reason: an app that owned
; the whole screen really did overdraw them. (Behind the rare door since
; kernel size pass 19 - rd_tab, below.)
cw_gfx_frame:           call gfx_frame
                    retf
cw_gfx_hline equ apic_gfx_hline ; THE CELL IS THE DOOR (size pass 9)
cw_gfx_lock equ apic_gfx_lock   ; THE CELL IS THE DOOR (size pass 13): a lock
                                ; is per OPERATION, so the cell's DS bank is
                                ; ~50 cycles a lock and the shim was 4 bytes
cw_gfx_pen_cf equ apic_gfx_pen_cf ; THE CELL IS THE DOOR (size pass 9)
cw_gfx_rowbase:         call gfx_rowbase
                    retf
cw_gfx_unlock equ apic_gfx_unlock ; THE CELL IS THE DOOR (size pass 13)
cw_gfx_xor_fill equ apic_gfx_xor_fill ; THE CELL IS THE DOOR (size pass 9)
cw_icon_draw:           call icon_draw
                    retf
cw_icon_draw_ix:        call icon_draw_ix   ; the INDEXED kind (SPEC.md 25.7),
                    retf                    ; desk.inc's volume icons and no
                                            ; other caller in the tree
cw_icon_draw16:         call icon_draw16
                    retf
; (...and the instance store's went behind the rare door in kernel size pass
; 19 - rd_tab, below. apps.inc's three kinds had three more here -
; cw_inst_of_win, cw_task_sleep and cw_inst_task_die - until Timer and Bounce
; became packages, SPEC.md 14.8; About reaches nothing in the store.)
cw_mem_disp equ spw_near        ; `call bp` / `retf` - viddet.inc's splash door
                                ; is the same three bytes, and it stays where
                                ; SPL_RESIDENT needs it (size pass 10)
; (the menu's five - menu_activate, menu_draw_bar, menu_popup and
; menu_kbnav's two - are behind the rare door since kernel size pass 19. And
; the BOOT OVERLAY's: menu_init's one outbound call, cw_menu_relayout, is
; spw_near's `call bp` since kernel size pass 13 - and dock_init has none,
; what it asked cw_dock_force for being two words it writes itself)
%ifdef KERN_BIG                 ; its callers are kern_big only
cw_task_exit equ task_exit      ; NEVER RETURNS - cw_inst_task_die's reason
%endif
cw_task_yield equ apic_task_yield ; THE CELL IS THE DOOR (size pass 13)
%ifdef KERN_BIG
; (cw_ui_svc_open, the service zone's double-click, is ui.inc's own far body
; since kernel size pass 13 - SPEC.md 26.7)
cw_drv_pkg_call equ apic_drv_pkg_call ; ...and its PAINT, which is the same
                                ; door a package reaches a driver by (SPEC.md
                                ; 20.11) - and since size pass 13 the door IS
                                ; that cell: its X stub sets ES to the caller's
                                ; DS, which desk.inc's one caller has just
                                ; made ES itself
%endif
; (cw_vid_disp_init went in kernel size pass 13: its two callers are boot-only
; and run the boot's own expansion, bvs_disp_init (driver.inc) - kmain_o and
; drv_boot_x, both near and all three `.boot3`'s since BOOT3-PLAN wave 4)
%ifdef KERN_BIG
; vidsel.inc's whole dual-display half is inside one %ifdef KERN_BIG, so these
; bodies do not exist in the small build.
; (cw_vid_ctx_capture went in kernel size pass 14: vid_ctx_init in the boot
; overlay reaches vid_ctx_capture through spw_near's `call bp`, as it already
; reached vid_ctx_ptr, and EXTD.DRV's Extend through its own EXK hop)
; ...and EXTD.DRV's one hop that is on OSAPI_WM_DISPLAY's path (wm_disp_now's
; one-display arm, SPEC.md 39.19.6.2). Four bytes here where the image carried
; a twelve-byte stub of its own, and a near call + RETF where the stub built
; the frame by hand and returned through cw_kretf - behind the rare door
; since kernel size pass 19
%endif
cw_wm_clip_clear equ apic_wm_clip_clear ; THE CELL IS THE DOOR (size pass 9)
cw_wm_clip_rows:        call wm_clip_rows
                    retf
cw_wm_clip_test equ apic_wm_clip_test ; THE CELL IS THE DOOR (size pass 9)
cw_wm_content equ apic_wm_content ; THE CELL IS THE DOOR (kernel size pass
                                ; 13): it was a shim of its own because
                                ; app_ball_wipe and app_ball_fill reached it
                                ; on the Bounce WORKER's 128-byte slice, and
                                ; Bounce is a package (SPEC.md 14.8). What is
                                ; left is the UI task's - the Disk window's
                                ; layout, its self-repaint fill and its click
                                ; conversion, the Control Panel and the
                                ; hibernate card - once an operation each
%ifdef KERN_BIG
cw_wm_timer equ apic_wm_timer_c ; SPEC.md 13.10.5.4.2's PAUSE commit: the
                                ; kernel ARMS the same one-shot a package
                                ; does, through the same cell since size pass
                                ; 13 (it answers CF = 0, which fm_ondrag_x
                                ; does not read). Only the arm needs a door -
                                ; it sets [wm_tarm] and [ui_post] - where the
                                ; install (wm_ontimer) and the cancel are each
                                ; one store, made in place
; ...and HIBER.DRV's seven needs go through cw_mem_disp (`call bp / retf`)
%endif
cw_wm_dmg_zadd:          push si             ; desk_dmg_zones grows the
                         mov si, wm_dmg_zb   ; ZONES' box, not the damage
                         call wm_runion      ; (SPEC.md 11.91)
                         pop si
                         retf
cw_wm_dmg_hit:           call wm_dmg_hit
                     retf
%ifdef KERN_SMALL
cw_wm_zone_r:            call wm_zone_r      ; is any of a zone revealed?
                     retf                    ; (SPEC.md 11.91.6)
%endif
%ifndef KERN_SMALL
cw_wm_pkgcall:          call wm_pkgcall
                    retf
%endif

; =============================================================================
; THE RARE DOOR (SPEC.md 20.3.4, kernel size pass 19)
;
; A rare call is `int OS88_RARE` and the INDEX byte after it: three bytes at
; the site where a far call is five, and a two-byte word here where a rare
; cell is six. The `int` pushes FLAGS, CS and an IP that names the index
; byte, and clears IF and TF. The door then
;
;   1. puts the caller's FLAGS back (`push [bp+6]`, then a `popf` in each
;      kind after its last compare) - IF as the caller had it, and the flags
;      a body that preserves them returns (kernel size pass 19's T5: P4's
;      door restored them at the top and its compares then wrote CF and ZF,
;      which no kernel-private caller read and OSAPI_MENU_SET's did). Rare cells ARE called with IF = 0: OSAPI_FSX_SPK inside
;      os88spk.inc's pushf/cli window, OSAPI_MEM_COMPACT and OSAPI_MEM_P in
;      the Task Manager's one-moment snapshot, and the kernel's own
;      drv_task_x spawn (SPEC.md 20.3.4's audit), so the lean door's `sti`
;      would open three critical sections. Four bytes against its one;
;   2. reads the index through the caller's CS:IP and steps the stacked IP
;      past it, so the `retf 2` lands on the instruction after the site;
;   3. refuses an index this kernel has no word for: CF = 1 and AX = 1,
;      everything else kept - OSAPI_XREFUSE's answer (SPEC.md 20.3.4);
;   4. loads BP with the index's word and enters the BODY of the index's
;      KIND, which the index's RANGE names: rd_tab is written in kind order
;      (RDENT refuses anything else), so no kind byte is stored anywhere.
;
; The bodies are the five the six-byte rare cells reached (api_rs, _rsc,
; _rx, _rxc, _rn - deleted with the last such cell, kernel size pass 19's
; T5) past their `pop bp / mov bp, [cs:bp]` heads, with the caller's BP
; under the frame, and each ends in `retf 2`: the FLAGS slot is dropped
; and the BODY's flags - its CF answer - are what the caller gets. Only the
; kinds rd_tab has entries for are assembled.
;
; CYCLES (8088 clocks, each instruction at max(its clocks, 4 x its bytes),
; PREDICTED; docs/plans/completed/ksp19/door.md has the table): the RS path is 420
; clocks around the routine - `int`, the door, the body's DS bank and
; `call bp`, its tail and `retf 2` - against 227 for the six-byte rare cell
; it replaces (+193, 40 us at 4.77 MHz) and 93 for a far call to a `cw_`
; shim (+327, 69 us). Each kind the index's range passes on the way costs
; one more compare and branch, +20. T5's `add bl, rd_p` (the published
; block's offset, rd_tab below) is three more bytes fetched: +12, so a
; package's RS call is 432 - +205 over the rare cell it replaced.
; =============================================================================
%define RDK_RS  0               ; DS = KERNEL, a .text routine
%define RDK_RCS 1               ; ...a .cold routine, through api_far
%define RDK_RX  2               ; and ES = the caller's DS, .text
%define RDK_RCX 3               ; ...a .cold routine
%define RDK_RN  4               ; the name at DS:SI staged, .cold (api_nb)
%assign rd_n 0
%assign rd_k 0
%assign rd_c0 0
%assign rd_c1 0
%assign rd_c2 0
%assign rd_c3 0
%assign rd_c4 0
%macro RDENT0 2                 ; one word, in KIND order (no name)
 %assign rd_kk %1
 %if rd_kk < rd_k
  %error "rd_tab: an entry out of KIND order - the door names the kind by the index's range (SPEC.md 20.3.4)"
 %endif
 %assign rd_k rd_kk
    dw %2
 %assign rd_n rd_n + 1
 %assign rd_c%[rd_kk] rd_c%[rd_kk] + 1
%endmacro
%macro RDENT 2                  ; %1 = RDK_*, %2 = the routine: its index is
rix_%2 equ rd_n                 ; rix_<routine>, which KDOOR names
    RDENT0 %1, %2
%endmacro
%macro RDPUB 3                  ; ...a PUBLISHED cell: %3 is its SDK name less
rdp_%3 equ rd_n - rd_p          ; OSAPI_, and rdp_<name> the index a package's
    RDENT %1, %2                ; site carries (tools/os88cells.py writes the
%endmacro                       ; SDK's from these, never a hand)
%macro RDREF 3                  ; ...a published cell THIS kernel refuses: a
rdp_%3 equ rd_n - rd_p          ; refusal routine several share, so no rix_
    RDENT0 %1, %2
%endmacro

; THE TABLE. Two blocks, in this order on every kernel:
;
;   1. THE KERNEL'S OWN (P4, kernel size pass 19): the `cw_` shims' routines
;      that only kernel code reaches, by KDOOR. They differ per kernel - and
;      they come FIRST, at absolute indices 0 .. RD_P - 1, so that
;   2. THE PUBLISHED CELLS (T5) have the same index on every kernel: a site
;      carries the cell's index less RD_P, and the door adds RD_P back before
;      anything else (SPEC.md 20.3.4). A cell a kernel has no body for holds
;      its index with a refusal entry (RDREF), so the next cell's does not
;      move. Within the block the kinds run RS, RCS, RX, RCX, RN.
;
; Kernel size pass 19 (P4) put the kernel's own `cw_` shims here - the
; rehearsal of T5 on traffic nothing outside the kernel sees: a shim was
; `call X / retf`, four bytes, and its every far call site five. The ones
; left as shims above are the drawing doors a repaint calls by the dozen
; (gfx_fill, gfx_frame, font_run, the icons, the clip rows ...), where the
; door's ~69 us a call would be paid per primitive; one that takes BP as an
; input (wm_pkgcall), which the door cannot carry; and clk_snapshot, which
; kern_dos's disk layer reaches with a stub of its own.
rd_tab:
    RDENT RDK_RS, app_launch
%ifndef KERN_SMALL
    RDENT RDK_RS, app_close_win
    RDENT RDK_RS, inst_fhome_idx
    RDENT RDK_RS, menu_activate
    RDENT RDK_RS, menu_draw_bar
    RDENT RDK_RS, task_spawn
%endif
%ifdef KERN_BIG
    RDENT RDK_RS, cursor_hide
    RDENT RDK_RS, cursor_show
    RDENT RDK_RS, blk_relit
    RDENT RDK_RS, inst_ptr
%endif
%ifdef WM_ANIM
    RDENT RDK_RS, inst_unmin
%endif
    RDENT RDK_RS, evq_mup
    RDENT RDK_RS, inst_find_kind
    RDENT RDK_RS, inst_win_owner
    RDENT RDK_RS, menu_item_dis
    RDENT RDK_RS, menu_popup
    RDENT RDK_RS, mou_clamp
    RDENT RDK_RS, snd_beep
    RDENT RDK_RS, snd_disp_set
    RDENT RDK_RS, wm_dmg_wins
    RDENT RDK_RS, wm_hit
    RDENT RDK_RS, wm_idx2ptr
%ifndef KERN_BIG                ; (kern_big's one site, HIBER.DRV's, takes the
    RDENT RDK_RS, wm_paint_all  ; image's own hop: kernel size pass 21)
%endif
    RDENT RDK_RS, wm_paint_dmg
    RDENT RDK_RS, wm_rect_empty     ; fm_paste_res's union (kernel size pass
    RDENT RDK_RS, wm_runion         ; 20: its own seed and compares were 30)
    RDENT RDK_RS, inst_rel_rec
    RDENT RDK_RS, wm_win_rect
%assign rd_p rd_n
RD_P        equ rd_p            ; the published block's first index (the
                                ; door's `add`, KDOOR's subtraction)
; ---- RS: DS = KERNEL, a .text routine. THE FIRST THREE ARE THE REAL-MODE
; BRACKET'S (SPEC.md 53.2.3): kern_mega's fsx_rdownf bounds the door at
; RD_P + RD_RK, so these and nothing after them answer inside it
    RDPUB RDK_RS, osapi_snd_caps, SND_CAPS ; sound (SPEC.md 34): what the PC
    RDPUB RDK_RS, osapi_font_glyphs, FONT_GLYPHS ; the kernel's 8x8 glyph table
                                  ;          (SPEC.md 6): out DX:SI = the
                                  ;          table (it lives in LOW_SEG now -
                                  ;          the one-time amendment at the
                                  ;          body below), AL = first code,
                                  ;          AH = last, CX = bytes per glyph
    RDPUB RDK_RS, fsx_mode, FSX_MODE ; a foreign mode + its FSI info
                                  ;          block (SPEC.md 53.4): AL = FSXM
                                  ;          id, ES:DI = the caller's buffer
RD_RK       equ 3               ; (fsx_rdownf's bound, past the private block)
    RDPUB RDK_RS, wm_show, WM_SHOW ; 
    RDPUB RDK_RS, wm_hide, WM_HIDE ; 
    RDPUB RDK_RS, wm_front, WM_FRONT ; 
    RDPUB RDK_RS, wm_flag, WM_FLAG ; BX = window, AH = a W_FLAGS bit NUMBER (WFB_*), AL = 0 clear / non-zero set (SPEC.md 11.104.3)
    RDPUB RDK_RS, wm_fullscreen, FULLSCREEN ; fullscreen (SPEC.md 11.2)
    RDPUB RDK_RS, wm_grow_paint, WM_GROW ; grow-box restore (SPEC.md 11.1)
    RDPUB RDK_RS, osapi_file_dfree, FILE_DFREE ; free space on the CALLING
                                  ;          INSTANCE's volume (SPEC.md
                                  ;          19.2.1), which is the only
                                  ;          volume its writes can reach
    RDPUB RDK_RS, menu_win_set, MENU_SET ; app menus (SPEC.md 12.2): the
                                  ;          set's segment comes from the
                                  ;          window, so no stub is needed
    RDPUB RDK_RS, xm_alloc, XMEM_ALLOC ; answers its SPEC.md 20.3 contract
    RDPUB RDK_RS, xm_free, XMEM_FREE ; exactly, so the slots call
    RDPUB RDK_RS, osapi_wm_resize, WM_RESIZE ; resize a window (SPEC.md 11.1):
                                  ;          BX = win, CX = w, DX = h; lock
                                  ;          held or not (11.1.2). Retires the last liberty
                                  ;          in docs/plans/completed/PAINT-NOTES.md - an app
                                  ;          writing W_W/W_H itself
    RDPUB RDK_RS, osapi_file_here, FILE_HERE ; where the file API's names
                                  ;          resolve (SPEC.md 18.4/19.2)
    RDPUB RDK_RS, osapi_file_goto, FILE_GOTO ; ...and how to put it back
    RDPUB RDK_RS, wm_title_set, WM_TITLE ; retitle a window and redraw ONLY
                                  ;          its caption (SPEC.md 11.92): BX =
                                  ;          win, AX = the new string (0 = the
                                  ;          bytes W_TITLE names changed in
                                  ;          place). Not an X cell: the string
                                  ;          is read through W_SEG, which is
                                  ;          already the caller's segment
    RDPUB RDK_RS, wm_top, WM_TOP ; out BX = the frontmost VISIBLE
                                  ;          window, 0 if none. The one thing
                                  ;          a package could not find out: it
                                  ;          learns it HAS focus (W_ONCLICK)
                                  ;          and never that it LOST it, so a
                                  ;          real-time app had no way to pause
                                  ;          when another window came forward
                                  ;          (SPEC.md 44.8). Compare against
                                  ;          your own window ptr; W_FLAGS bit1
                                  ;          only says VISIBLE, which a wholly
                                  ;          covered window still is
    RDPUB RDK_RS, fsx_caps, FSX_CAPS ; fullscreen exclusive (SPEC.md
                                  ;          53): AX = the FSXM bitmask the
                                  ;          display of window BX (BX = 1..15:
                                  ;          display BX-1) can set, DL = its kind.
                                  ;          Any context - it is how an app
                                  ;          greys its mode menu (SPEC.md 47)
    RDPUB RDK_RS, clip_put, CLIP_PUT ; the system clipboard (SPEC.md
                                  ;          55): ES:SI = text, CX = bytes
                                  ;          (0 = empty it); out CF=1 refused.
                                  ;          ES:SI and not the caller's DS
                                  ;          because a document is usually a
                                  ;          heap claim of its own, not the
                                  ;          package's image
    RDPUB RDK_RS, clip_get, CLIP_GET ; ES:DI = the caller's buffer, CX =
                                  ;          its capacity; out CF=1 empty,
                                  ;          else AX = the whole length and
                                  ;          CX = the bytes copied
    RDPUB RDK_RS, clip_size, CLIP_SIZE ; out CF=1 and AX=0 when empty,
                                  ;          else AX = the length. What a
                                  ;          paste asks BEFORE it makes room
    RDPUB RDK_RS, ui_reboot_post, REBOOT ; AL = 0 flush the Control Panel's
                                  ;         settings on the way out / non-0 do
                                  ;         not go near a disk at all. No
                                  ;         answer: POST a restart, which
                                  ;         ui_task spends with no lock held
                                  ;         (SPEC.md 20.10). The System menu's
                                  ;         Restart, reachable from a callback
                                  ;         - which cannot do it inline,
                                  ;         because that path takes the gfx
                                  ;         lock the caller is holding and
                                  ;         waits on workers that need to be
                                  ;         scheduled. AL non-0 is for a caller
                                  ;         that has just asked the user to
                                  ;         take the floppy OUT
    RDPUB RDK_RS, osapi_file_goto_q, FILE_GOTO_Q ; DX = folder cluster, BL = volume.
                                  ;         GOTO's quiet twin (SPEC.md 19.2.2):
                                  ;         same volume = a word, another one =
                                  ;         a quiet mount. For a caller about to
                                  ;         read or write BY NAME rather than to
                                  ;         list - which is every copy loop
    RDPUB RDK_RS, toast_show, TOAST ; ES:SI = a NUL line, CX = ticks to
                                  ;          live (0 = ~3s). Says it in the
                                  ;          menu bar and takes it down on its
                                  ;          own (SPEC.md 59). An EMPTY string
                                  ;          retires whatever is up. ES:SI for
                                  ;          clip_put's reason: the text is
                                  ;          often not in the caller's image
    RDPUB RDK_RS, wm_destroy, WM_DESTROY ; BX = a window of YOURS; the gfx lock
                                  ;         is HELD - unlike OSAPI_WM_HIDE,
                                  ;         which takes it itself. Frees the RECORD, where
                                  ;         hide only takes the pixels down.
                                  ;
                                  ;         For the unowned species (SPEC.md
                                  ;         38.1) - a driver's windows, and a
                                  ;         package's second one - because
                                  ;         those have no instance teardown to
                                  ;         free the slot for them. Closing one
                                  ;         is a hide, so the record survives
                                  ;         holding a W_SEG, and an image that
                                  ;         is then unloaded leaves that record
                                  ;         naming memory the next claim takes
                                  ;         (SPEC.md 52.11.3)
    RDPUB RDK_RS, wm_band, WM_BAND ; BX = window, AL = edge (0 left,
                                  ;          1 right, 2 top, 3 bottom), CX = the
                                  ;          band's extent in pixels 0..255, 0
                                  ;          retires that edge. One call per
                                  ;          edge and all four may be named.
                                  ;          "Cache THESE of my content and
                                  ;          tell me about the rest" (SPEC.md
                                  ;          11.96.11). CF = 0 taken, CF = 1
                                  ;          refused - and an app MUST read it,
                                  ;          because the reason to name a band
                                  ;          is that a cache over the whole
                                  ;          content is unaffordable, so a
                                  ;          caller that promises WF_SAVEU
                                  ;          anyway has promised the thing it
                                  ;          was trying to avoid
    RDPUB RDK_RS, fpg_stepb, FS_PROG ; AX = bytes moved SINCE YOUR LAST
                                  ;          REPORT, and a DRVC_FILE driver's
                                  ;          (SPEC.md 12.8.1/62.9.1): step
                                  ;          SPEC.md 12.8's file-activity bar
                                  ;          from inside FSV_READ/FSV_WRITE.
                                  ;          The kernel armed it from
                                  ;          FSV_STAT's size and is one far
                                  ;          call deep and blind until the verb
                                  ;          returns, so only you can move it.
                                  ;          Unarmed it is a compare and a
                                  ;          return, so call it
                                  ;          unconditionally; it DRAWS, so the
                                  ;          gfx lock must already be held -
                                  ;          which it is, inside a file
                                  ;          operation (SPEC.md 18)
    RDPUB RDK_RS, wm_cursor, WM_CURSOR ; BX = window, AL = OSAPI_CUR_*.
                                  ;          The picture the pointer wears over
                                  ;          THIS window's content, and nowhere
                                  ;          else (SPEC.md 7.2). Takes effect on
                                  ;          the next UI pass rather than now:
                                  ;          the pointer may not be over you,
                                  ;          and only the kernel knows. Chrome -
                                  ;          the title bar and its boxes - stays
                                  ;          the arrow, because it is the
                                  ;          kernel's to draw and to click
    RDPUB RDK_RS, osapi_file_goto_qm, FILE_GOTO_QM ; DX = folder cluster, BL = volume:
                                  ;          OSAPI_FILE_GOTO_Q's quiet stand
                                  ;          AND THEN inst_vol_mark, so the
                                  ;          calling instance now believes it
                                  ;          lives there and the next file
                                  ;          cell's inst_vol_enter does not
                                  ;          undo the move (SPEC.md 74.1,
                                  ;          19.2.2). Same answers as GOTO_Q
                                  ;
                                  ;          **THESE THREE WERE 0x0428/0x0430/
                                  ;          0x0438 AND MOVED HERE IN A MERGE**,
                                  ;          the same way api_drv_call moved
                                  ;          above and for the same reason: both
                                  ;          trees appended to one tail in one
                                  ;          round, so main's wm_wake met this
                                  ;          branch's OSAPI_DRV_DLG, wm_onwake
                                  ;          met WM_ONDRAG and file_goto_qm met
                                  ;          WM_TIMER. TWO OF THE THREE MERGED
                                  ;          WITH NO CONFLICT MARKER AT ALL -
                                  ;          different names, one address - and
                                  ;          nothing would have said so until a
                                  ;          package called one and got the
                                  ;          other. Sort the %defines by address
                                  ;          after every merge from main
    RDPUB RDK_RS, wm_close_req, WM_CLOSE ; BX = a window of yours: close it
                                  ;          (SPEC.md 75.2). DEFERRED to the
                                  ;          next UI pass, because the caller
                                  ;          is standing in the segment the
                                  ;          close is about to free - so this
                                  ;          RETURNS, and your window is gone a
                                  ;          moment later. It does NOT ask your
                                  ;          negotiator again: this is the
                                  ;          answer to the question it asked
    RDPUB RDK_RS, wm_prefer, WM_PREFER ; BX = window, SI = the offset IN
                                  ;          THIS WINDOW'S OWN SEGMENT of a
                                  ;          12-byte table: three (w, h) frame
                                  ;          sizes in VID_VGA / VID_HERC /
                                  ;          VID_CGA order, so the adapter kind
                                  ;          indexes it. SI = 0 withdraws it, a
                                  ;          (0,0) pair means "nothing to say
                                  ;          about that adapter". Registers AND
                                  ;          applies, FLAGS PRESERVED
                                  ;          (SPEC.md 11.100.1)
    RDPUB RDK_RS, wm_minsize, WM_MINSIZE ; BX = window, CX = minimum outer
                                  ;          width, DX = minimum outer height;
                                  ;          0/0 withdraws. The floor every
                                  ;          path that REDUCES a size honours,
                                  ;          itself capped at the display's own
                                  ;          extent so it can never cost a
                                  ;          window its title bar. Registers AND
                                  ;          applies, FLAGS PRESERVED
                                  ;          (SPEC.md 11.100.2)
    RDPUB RDK_RS, wm_display, WM_DISPLAY ; BX = window; out AX = width, BX =
                                  ;   height, CX = the first row the DOCK owns,
                                  ;   SI = the first usable row, DL = kind, DH =
                                  ;   bpp - OSAPI_VIDEO for the display THIS
                                  ;   WINDOW is on (SPEC.md 39.16.4)
    RDPUB RDK_RS, wm_ownseg, WM_OWNSEG ; AL = a window SLOT; out CF = 1 no
                                  ;          live window there, else DX = the
                                  ;          segment that owns it (KERNEL_SEG
                                  ;          for a window the kernel made).
                                  ;          SPEC.md 11.96.3.1: the only way to
                                  ;          read back the slot a raise cache's
                                  ;          owner tag carries. IT ASKED FOR
                                  ;          0x04D8 AND SO DID gfx_spans, on
                                  ;          another branch, in the same cycle
                                  ;          - the collision CLAUDE.md asks to
                                  ;          be checked by hand, caught by the
                                  ;          merge and then by t_api_abi
    RDPUB RDK_RS, inst_minimize, WM_MINIMIZE ; SEND MY OWN WINDOW TO THE DOCK
                                  ;          (SPEC.md 29.6). BX = a window of
                                  ;          yours, the gfx lock held - the
                                  ;          minimize box's own environment,
                                  ;          which is W_ONCLICK's. The tile
                                  ;          inverts, the window hides, and a
                                  ;          click on the tile brings it back.
                                  ;          OSAPI_WM_HIDE IS NOT THIS and is
                                  ;          a trap in its place: a plain hide
                                  ;          leaves I_FLAGS bit0 clear, so the
                                  ;          tile is drawn LIVE, dock_click
                                  ;          takes its wm_front arm, and
                                  ;          wm_front never sets the visible
                                  ;          bit on an invisible window - a
                                  ;          tile that does nothing and an
                                  ;          instance with no way back.
                                  ;          A FULLSCREEN window may call it:
                                  ;          wm_hide drops the latch and
                                  ;          restores the windowed geometry
                                  ;          (SPEC.md 11.2), so the app must
                                  ;          fix up its OWN idea of being
                                  ;          fullscreen first, and neither zoom
                                  ;          is drawn (SPEC.md 11.99.5).
                                  ;          Preserves every register
    RDPUB RDK_RS, osapi_vol_stat, VOL_STAT ; THE VOLUME YOU ARE STANDING ON,
                                  ;          in four registers (SPEC.md
                                  ;          18.4.6): out CF=0 with AX =
                                  ;          sectors per cluster, BX = free
                                  ;          clusters, CX = bytes per sector,
                                  ;          DX = total clusters; CF=1 with
                                  ;          AX = FERR_NODISK. DOS AH=36h's own
                                  ;          shape, DOS.O88 being its one
                                  ;          caller - it was a 12-byte record
                                  ;          until the size pass found no
                                  ;          caller read more than these four
    RDPUB RDK_RS, osapi_ferr_text, FERR_TEXT ; AX = a FERR_*, out ES:SI = the
                                  ;          kernel's own NUL text for it -
                                  ;          the Disk window's status-line
                                  ;          table, so a package toasts a
                                  ;          refusal without carrying the
                                  ;          words (SPEC.md 18.4.11). 0x0467
                                  ;          was OSAPI_VOL_TAKE for one cycle
                                  ;          and never shipped (52.1.1)
    RDPUB RDK_RS, osapi_xmem_walk, XMEM_WALK ; ES:DI = CX records of 6 bytes ->
                                  ;          AX = the extended pool's blocks
                                  ;          written, each {KB offset, KB,
                                  ;          owner, 0} (KERN-MEGA-PLAN 13.6).
                                  ;          kern_mega in protected mode and
                                  ;          kern_big with a store; CF=1, AX = 1
                                  ;          with no pool
; ...and the cells only some kernels answer with a body: every kernel holds
; the index, a refusal entry where it has no body (SPEC.md 20.3.4), so one
; package binary reaches the same entry on all four
%ifdef KERN_MEGA
    RDPUB RDK_RS, osapi_xmem_sel, XMEM_SEL ; DX:AX = an address inside an
                                  ;          OSAPI_XMEM_ALLOC block you own, CX
                                  ;          = bytes (0 = 64KB) -> AX = a DATA
                                  ;          selector over exactly that window
                                  ;          (KERN-MEGA-PLAN 12.2). kern_mega in
                                  ;          protected mode only
    RDPUB RDK_RS, osapi_mem_codesel, MEM_CODESEL ; DX = a claim's segment (or
                                  ;          selector) -> AX = the selector to
                                  ;          far call code in it: the segment
                                  ;          itself in real mode, its LDT code
                                  ;          alias on kern_mega. CF=1 = none
    RDPUB RDK_RS, osapi_xmem_run, XMEM_RUN ; DX:AX = an OSAPI_XMEM_ALLOC block
                                  ;          of yours -> DX = a run of DATA
                                  ;          selectors (KERN-MEGA-PLAN 14.16)
%else
    RDREF RDK_RS, api_refuse, XMEM_SEL ; CF=1, AX = 1 off kern_mega
    RDPUB RDK_RS, osapi_mem_codesel, MEM_CODESEL ; AX = DX, CF iff DX = 0
    RDREF RDK_RS, api_refuse, XMEM_RUN ; CF=1, AX = 1 off kern_mega
%endif
%ifdef FPG_PARK
    RDPUB RDK_RS, osapi_fs_op, FS_OP ; DX:CX = the bytes ONE operation
                                  ;          of yours will move, every chunk
                                  ;          and every lock hold of it; 0 =
                                  ;          it is over. CF=1 refused (another
                                  ;          package holds the widget, or it
                                  ;          could not arm). SPEC.md 12.8.
%else
    RDPUB RDK_RS, osapi_fs_op, FS_OP ; refused here (kern_small): api_refuse,
                                  ;          named for the kernel's KDOOR sites
%endif
; ---- RCS: DS = KERNEL, a .cold routine through api_far
    RDPUB RDK_RCS, osapi_vol_kind_x, VOL_KIND ; AL = a volume index. CF=1 = there
                                  ;          is no such volume; CF=0 with AL =
                                  ;          VK_REMOVABLE / VK_FIXED and AH =
                                  ;          VT_BIOS / VT_DRIVER (SPEC.md
                                  ;          18.7.2). The MEDIUM and the
                                  ;          TRANSPORT are two questions, and
                                  ;          a package asking "is this a hard
                                  ;          disk" wants the first.
                                  ;          WAS readbig (SPEC.md 18.4.1),
                                  ;          retired when dskw_read lost its
                                  ;          64KB ceiling - SPEC.md 20.3.1's
                                  ;          free list, and taking it cost the
                                  ;          table nothing where an append
                                  ;          would have been eight bytes
    RDPUB RDK_RCS, osapi_sys_snapshot_x, SYS_SNAPSHOT ; the scheduler AND the instance
                                  ;          table, in ONE cli window
                                  ;          (SPEC.md 28.2). in ES:DI = a
                                  ;          SYS_SNAPSHOT_SIZE buffer; out BX =
                                  ;          INST_MAX, AX clobbered. ES:DI
                                  ;          is the caller's own choice, so
                                  ;          no X stub is involved. It is one
                                  ;          call and not two because
                                  ;          task_exit frees an instance
                                  ;          record atomically with its task
                                  ;          slot (SPEC.md 8): read in two
                                  ;          windows, a slot can be gone from
                                  ;          one half and live in the other,
                                  ;          and the cycle diffs that CPU% is
                                  ;          built from go quietly wrong
    RDPUB RDK_RCS, mmf_osapi_claim_snapshot, CLAIM_SNAPSHOT ; the claim table (SPEC.md 50.5),
                                  ;          all MEM_MAX records into ES:DI
                                  ;          as CLS_RECSZ triples; every
                                  ;          register kept. WHOLE-TABLE rather than
                                  ;          per record, and it steps mem_tab
                                  ;          itself: the memory map walks
                                  ;          every record to draw it and
                                  ;          hashes every record to decide
                                  ;          whether to
    RDPUB RDK_RCS, osapi_sys_kb_x, SYS_KB ; what the KERNEL occupies and what
                                  ;          the heap holds, in KB, into ES:DI
                                  ;          (SK_* below). Every term used to
                                  ;          be an assembly-time constant of
                                  ;          the kernel's own, which is
                                  ;          exactly what a package cannot
                                  ;          have: the kernel's footprint
                                  ;          moves with every build
    RDPUB RDK_RCS, osapi_arg_file_x, ARG_FILE ; the document this instance was
                                  ;          launched to open (SPEC.md 54.5):
                                  ;          out CF=1 none; CF=0 with SI = its
                                  ;          NUL 8.3 name in KERNEL_SEG (read
                                  ;          it through ES), DX = its directory
                                  ;          cluster and BL = its volume, the
                                  ;          pair OSAPI_FILE_GOTO takes.
                                  ;          READ-AND-CLEAR: a second instance
                                  ;          cannot inherit it
    RDPUB RDK_RCS, osapi_dsk_cache_x, DSK_CACHE ; COMMAND THE READ-AHEAD CACHE'S
                                  ;          WIDTH (SPEC.md 18.95.8), for a
                                  ;          program about to take the arena.
                                  ;          AL = 0 hold nothing / 1..7 hold
                                  ;          at most that many 4.5KB chunks /
                                  ;          DSK_RAH_AUTO (0xFF) no ceiling of
                                  ;          mine. Out CF=0 with AX = the
                                  ;          width held now, 0 = none; CF=1 =
                                  ;          AL was neither.
                                  ;          **A REUSED CELL** - this was
                                  ;          OSAPI_GFX_LINIT, retired by
                                  ;          5.12.7 with the rest of the walk,
                                  ;          and 0x0580 went the same way this
                                  ;          cycle. The table does not grow,
                                  ;          and the SDK name that is gone was
                                  ;          gone already: a retired cell
                                  ;          answers CF=1 and every caller of
                                  ;          one has to test CF, so there is
                                  ;          no program that reaches this
                                  ;          number and would notice
    RDPUB RDK_RCS, dkf_dsk_batch_begin, BATCH_BEGIN ; no arguments, no answer. "The
                                  ;         interface is frozen and the disk is
                                  ;         the same disk" (SPEC.md 18.9.3), so
                                  ;         a floppy may reuse its banked BPB
                                  ;         instead of re-reading LBA 0 at every
                                  ;         volume switch. Nests
    RDPUB RDK_RCS, dsk_batch_end_x, BATCH_END ; ...and the other end. Optional: any
                                  ;         gfx_unlock ends the batch anyway,
                                  ;         which is what makes an unclosed one
                                  ;         impossible rather than merely rare
    RDPUB RDK_RCS, osapi_vol_at_x, VOL_AT ; DL = an int 13h drive number,
                                  ;          BX:CX = a partition's 32-bit base
                                  ;          LBA. out CF=0 and AL = the volume
                                  ;          index already covering it, CF=1 =
                                  ;          none is (SPEC.md 52.10.3). What a
                                  ;          DRVC_DISK driver asks BEFORE
                                  ;          osapi_vol_add, because on an
                                  ;          installed machine the kernel has
                                  ;          already adopted the partition it
                                  ;          booted from and the driver cannot
                                  ;          see that from its own table.
                                  ;          Answers about BIOS-transport rows
                                  ;          alone: a driver's own rows are
                                  ;          the driver's to recognise
    RDPUB RDK_RCS, mmf_osapi_mem_floor, MEM_FLOOR ; "COMPACT THE DISK CACHE, DO NOT
                                  ;          DESTROY IT" (SPEC.md 50.6.6). AL =
                                  ;          a purge level, and it is THIS
                                  ;          TASK's floor from here on: every
                                  ;          claim it makes sheds and drops only
                                  ;          caches strictly BELOW it, and
                                  ;          OSAPI_MEM_AVAIL answers net of the
                                  ;          same rule. MEM_LVL_TOP lifts it,
                                  ;          and so does the instance's own
                                  ;          teardown. Preserves every register
                                  ;          AND the flags, so it can sit
                                  ;          between a claim and its `jnc`
    RDPUB RDK_RCS, osapi_drv_classk_x, DRV_CLASSK ; WHAT ONE DRIVER CLASS HOLDS
                                  ;          (SPEC.md 51.12). AL = a DRVC_*.
                                  ;          Out CF=0 with AX = the KB its
                                  ;          LOADED rows hold - bit 15 =
                                  ;          DRVM_PLUS, "and a store the user
                                  ;          sizes" - and CX = how many
                                  ;          answered; CF=1 with AX=0 CX=0,
                                  ;          nothing of that class is loaded.
                                  ;          One walk answers both halves a
                                  ;          caller needs: CF greys the
                                  ;          checkbox and AX is the figure
                                  ;          beside it (SPEC.md 47 rule 5).
                                  ;          A SLOT - no caller segment is
                                  ;          involved - and it took the
                                  ;          RETIRED cell that stood here,
                                  ;          OSAPI_FILE_MOVE's, so the table
                                  ;          gains no byte and 20.3.1's free
                                  ;          list is empty again
    RDPUB RDK_RCS, osapi_clk_get_x, CLK_GET ; THE DATE AND TIME (SPEC.md
                                  ;          37.96): out CX = year, DH:DL =
                                  ;          month:day, BH:BL = hour:minute,
                                  ;          AH = second, AL = bit 0 RTC
                                  ;          found / bit 1 12-hour; the live
                                  ;          fields under cli. Both kernels
    RDPUB RDK_RCS, osapi_wm_desk_x, WM_DESK ; THE DESK LAYER (SPEC.md 11.103.9):
                                  ;          AL = 0 QUERY, 1 MAKE BX = a hidden
                                  ;          window, 2 DRAG (W2), 3 RELEASE
                                  ;          the bar. CF = 1 refused, and every
                                  ;          verb refuses on kern_small
    RDPUB RDK_RCS, osapi_assoc_flush_x, ASSOC_FLUSH ; DL = a volume, AL = 0
                                  ;          incremental / 1 full: bring its
                                  ;          ASSOC.DAT up to date with the
                                  ;          packages on it (SPEC.md 54.5,
                                  ;          54.7.6). Out CF=0 = it describes
                                  ;          them now; CF=1, AX = FERR_* = it
                                  ;          could not. Synchronous; a worker
                                  ;          may not. kern_small refuses
    RDPUB RDK_RCS, osapi_drv_use_x, DRV_USE ; THE DRIVERS PAGE'S TICK, AS A
                                  ;          DOOR (SPEC.md 117.3). AH = 0 UP
                                  ;          (AL = a DRVC_*): load and attach
                                  ;          that class's driver with
                                  ;          CTRL.DRV's own cdl_load, record
                                  ;          nothing; AH = 1 DONE: the panel
                                  ;          close's notifier, unless a
                                  ;          Control Panel is open; AH = 2
                                  ;          CALL: OSAPI_DRV_CALL_AT asked as
                                  ;          the MACHINE (51.2.3). kern_small
                                  ;          refuses
    RDPUB RDK_RCS, osapi_img_name, IMG_NAME ; AX = a driver's or module's image
                                  ;          segment (BX = 0), or a pool
                                  ;          block's KB offset above 1MB (BX =
                                  ;          1, kern_mega) -> CF=0 and its 8.3
                                  ;          file name at ES:DI, AL = 0 a
                                  ;          driver / 1 a module (KERN-MEGA-
                                  ;          PLAN 14.70.3). kern_small refuses
    RDPUB RDK_RCS, osapi_arg_text_x, ARG_TEXT ; a link's parameter for the program
                                  ;          it started (SPEC.md 26.10.7): out
                                  ;          CF=1 none; CF=0 with DX:SI the NUL
                                  ;          text, valid in the entry proc.
                                  ;          kern_small refuses
%ifdef OS88_FSCK
    RDPUB RDK_RCS, osapi_vol_check, VOL_CHECK ; CHECK, REPAIR OR DEFRAGMENT the
                                  ;          volume you stand on (SPEC.md
                                  ;          118.14.2): AL = FSK_* verb, ES =
                                  ;          FSCHECK.DRV's image as YOU loaded
                                  ;          it, DX = your workspace claim
%else
    RDREF RDK_RCS, api_refusec, VOL_CHECK ; refused here (kern_small)
%endif
; ---- RX: ES = the caller's DS, a .text routine
    RDPUB RDK_RX, wm_create, WM_CREATE ; X: so is the template
    RDPUB RDK_RX, inst_pkg_spawn, TASK_SPAWN ; worker tasks (SPEC.md 20.6): X,
                                  ;          the ownership fence needs to
                                  ;          know which segment is calling
    RDPUB RDK_RX, fsx_run, FSX_RUN ; the bracket (SPEC.md 53.1): AX =
                                  ;          near entry, BX = own window, CX =
                                  ;          flags. X - the ownership fence is
                                  ;          inst_pkg_spawn's identity test on
                                  ;          the caller's DS. Does NOT return
                                  ;          until the app's proc does
    RDPUB RDK_RX, inst_parksafe_set, MEM_PARKSAFE ; X: AL = 1 declare / 0 withdraw.
                                  ;          out CF = 1 = you are not a live
                                  ;          package instance.
                                  ;          "THE KERNEL MAY PARK ME WHILE I
                                  ;          AM BLOCKED IN IT" (SPEC.md
                                  ;          66.5.4), which today means while
                                  ;          a worker of yours is waiting on
                                  ;          the gfx lock. Without it a worker
                                  ;          parks only at OSAPI_TASK_ALIVE -
                                  ;          and a worker that DRAWS is
                                  ;          usually blocked on the lock
                                  ;          exactly when a compaction wants
                                  ;          it, so its claims never move.
                                  ;          WHAT YOU ARE ASSERTING is that no
                                  ;          register or stack slot of yours
                                  ;          holds a pointer DERIVED from one
                                  ;          of your movable claims across a
                                  ;          call that can yield. Re-read your
                                  ;          base after any such call and this
                                  ;          is true by construction.
                                  ;          The default is NOT declared, and
                                  ;          forgetting costs a missed
                                  ;          compaction and never memory
    RDPUB RDK_RX, inst_restart_set, TASK_RESTARTABLE ; X: AX = a near offset in YOUR own
                                  ;          image, 0 to withdraw. out CF = 1 =
                                  ;          you are not a live package
                                  ;          instance.
                                  ;          "IF YOU HAVE TO MOVE MY REGION,
                                  ;          THROW MY WORKER'S STACK AWAY AND
                                  ;          RE-ENTER IT HERE" (SPEC.md
                                  ;          66.6.2). The one way past 66.6.1's
                                  ;          limit - a worker's stack carries
                                  ;          its own segment at depths nothing
                                  ;          can find, so the answer is not to
                                  ;          find them but to arrange for the
                                  ;          stack not to matter.
                                  ;          IT IS A WINDOW, NOT A PROPERTY,
                                  ;          and the asymmetry against
                                  ;          OSAPI_MEM_PARKSAFE is the thing to
                                  ;          weigh: parksafe declared wrongly
                                  ;          costs a missed optimisation, this
                                  ;          costs a lost loop iteration - and
                                  ;          if the worker was holding
                                  ;          something, correctness
    RDPUB RDK_RX, api_file_path, FILE_PATH ; WHERE AM I STANDING? (SPEC.md
                                  ;          19.2.4). ES:DI = your buffer,
                                  ;          CX = its size; out CF=0 with a
                                  ;          NUL `\DIR\DIR` in it and CX its
                                  ;          length, else AX = FERR_*. X
                                  ;          because the buffer is the
                                  ;          CALLER's - and a slot at all
                                  ;          because dsk_find drops the dot
                                  ;          links, so no package can walk up
    RDPUB RDK_RX, osapi_serial, SERIAL ; desktop serial lease (SPEC.md 115)
; ---- RCX: ...and a .cold routine
    RDPUB RDK_RCX, mmf_osapi_mem_free, MEM_FREE ; X, same fence as the spawn
    RDPUB RDK_RCX, drv_task_x, DRV_TASK ; a DRIVER's worker task (SPEC.md
                                  ;          51.7): AX = a near entry in its
                                  ;          own segment, or 0 = "this IS the
                                  ;          worker, and it is exiting". X,
                                  ;          because the fence is an identity
                                  ;          test on the caller's segment
    RDPUB RDK_RCX, osapi_vol_add_x, VOL_ADD ; X: a DRVC_DISK driver registers
                                  ;          one mounted volume (SPEC.md
                                  ;          18.7/51.8). in AL = its own
                                  ;          volume handle, CX = the volume's
                                  ;          sector count, DX = a listing
                                  ;          claim's segment (0 = the .lowbss
                                  ;          floor and a 32-entry listing),
                                  ;          SI = a NUL desktop label in the
                                  ;          CALLER's segment (0 = derive
                                  ;          'Disk X'). out CF=0 and AL = the
                                  ;          volume index, CF=1 = no free row.
                                  ;          The desktop zone and the drive
                                  ;          letter both fall out of the index
    RDPUB RDK_RCX, osapi_vol_del_x, VOL_DEL ; X: in AL = a volume index this
                                  ;          driver registered. Drops the
                                  ;          zone, and if that volume was the
                                  ;          mounted one falls back to A: with
                                  ;          the write gate shut. Cannot fail
    RDPUB RDK_RCX, osapi_vol_mount_x, VOL_MOUNT ; X: in AL = a volume index; mount it
                                  ;          and list it (SPEC.md 18.3), which
                                  ;          is what a driver's Mount button
                                  ;          does after osapi_vol_add. out
                                  ;          CF=1 = it is not a readable
                                  ;          FAT12/16 volume. UI-task context
                                  ;          only, like every other file slot
    RDPUB RDK_RCX, osapi_drv_cfg_x, DRV_CFG ; X: the driver's own settings blob
                                  ;          inside SYSTEM.CFG (SPEC.md 51.9).
                                  ;          in AL = 0 read / 1 write / 2 write
                                  ;          and flush now, ES:SI = the driver's
                                  ;          buffer, CX = bytes. out CF=1 = not
                                  ;          a published driver, or a write past
                                  ;          DRV_BLOB_SZ. The kernel carries the
                                  ;          bytes and never reads them, so a
                                  ;          never-written blob reads back as
                                  ;          zeroes and the driver's own version
                                  ;          byte is what recognises it
    RDPUB RDK_RCX, osapi_assoc_set_x, ASSOC_SET ; X: claim an extension for a
                                  ;          program (SPEC.md 54.5). ES:SI =
                                  ;          3 extension bytes then 8 stem
                                  ;          bytes, both space-padded; out
                                  ;          CF=1 = the tables are full.
                                  ;          Repoints an extension somebody
                                  ;          else claimed - that is the ask,
                                  ;          not an oversight - and marks it
                                  ;          sticky so a header declaration
                                  ;          cannot take it back
    RDPUB RDK_RCX, osapi_fs_ent_x, FS_ENT ; X: a DRVC_FILE driver appends ONE
                                  ;          entry to the listing being built
                                  ;          (SPEC.md 62.9.1). ES:SI -> a
                                  ;          DSK_DE_SIZE-byte staged SPEC.md
                                  ;          19.1 entry in YOUR segment: name
                                  ;          at 0 (NUL-terminated 8.3), type at
                                  ;          16 (0 file / 1 package / 2 folder,
                                  ;          never 3 - the parent link is the
                                  ;          kernel's), YOUR OPAQUE HANDLE at
                                  ;          18, size at 20. out CF=0 and AX =
                                  ;          the index it landed at; CF=1 = the
                                  ;          listing is full.
                                  ;          LEGAL ONLY FROM INSIDE FSV_LIST -
                                  ;          the kernel raises the gate around
                                  ;          that call and lowers it after, and
                                  ;          it still SORTS (19.4) and still
                                  ;          synthesizes '..' (19.5), so do
                                  ;          neither
    RDPUB RDK_RCX, osapi_mem_movable_x, MEM_MOVABLE ; X: DX = a claim of yours, AX = a
                                  ;          near proc in YOUR segment (0 pins
                                  ;          it again). out CF = 1 = no such
                                  ;          claim, or not yours.
                                  ;          DECLARES THE CLAIM RELOCATABLE
                                  ;          (SPEC.md 66.2): the heap compactor
                                  ;          may then slide it down to close a
                                  ;          hole, and calls your proc through
                                  ;          your own dispatcher afterwards
                                  ;          with BX = the old base segment and
                                  ;          DX = the new one, the bytes having
                                  ;          already moved. An ordinary near
                                  ;          proc with a near `ret`, like
                                  ;          W_PAINT.
                                  ;          THE DEFAULT IS PINNED, so a claim
                                  ;          nobody declares behaves exactly as
                                  ;          every claim did before this
                                  ;          existed - which is what lets a
                                  ;          package adopt it one buffer at a
                                  ;          time. Your proc must put right
                                  ;          EVERY pointer you derived from the
                                  ;          base, not just the word you keep
                                  ;          it in, and must not claim, free or
                                  ;          resize anything (SPEC.md 66.3)
    RDPUB RDK_RCX, osapi_drv_dlg_x, DRV_DLG ; X: the Standard File dialog, for a
                                  ;          DRIVER's Control Panel page
                                  ;          (SPEC.md 51.10). AL = FDLG_OPEN /
                                  ;          FDLG_SAVE, ES:SI = a default name
                                  ;          or 0, DI = your own near
                                  ;          completion proc. out CF=1 refused.
                                  ;          fdlg_open fences on a live
                                  ;          INSTANCE owning the window it is
                                  ;          handed (SPEC.md 38.1) and a driver
                                  ;          has neither, so this borrows the
                                  ;          panel's - which is the window the
                                  ;          page is drawn in anyway
    RDPUB RDK_RCX, osapi_desk_item_x, DESK_ITEM ; X: put an ITEM on the
                                  ;          desktop, or take one off
                                  ;          (SPEC.md 26.9). in AL = 1 add /
                                  ;          0 remove, ES:SI = a record in
                                  ;          the caller's own segment: a
                                  ;          DRIVER's is the 40-byte service
                                  ;          record (26.7), a PACKAGE's a
                                  ;          128-byte link (26.8.1), and each
                                  ;          names the cell it would like.
                                  ;          out CF=0 AL = the zone. It was
                                  ;          OSAPI_DESK_SVC, a driver's door
                                  ;          only. kern_small's body refuses
                                  ;          (SPEC.md 20.8 rule 4: the cell
                                  ;          is in both kernels)
    RDPUB RDK_RCX, osapi_pkg_rehome_x, PKG_REHOME ; X: a LOADER hands its identity to
                                  ;          one of its own parts (SPEC.md
                                  ;          20.12.10). in DX = the segment the
                                  ;          program's image starts at, CX =
                                  ;          the paragraphs it keeps there.
                                  ;          out CF=1 refused - not the entry
                                  ;          proc of the launch in flight, a
                                  ;          second call, or DX = 0.
                                  ;          IT ONLY RECORDS: the loader is
                                  ;          still running in the region this
                                  ;          frees, so the work is ld_start's
                                  ;          step 8a, one instruction after
                                  ;          this returns
    RDPUB RDK_RCX, drv_suspend_x, DRV_SUSPEND ; THE MACHINE, OUT OF MY WAY
                                  ;          (SPEC.md 51.11): AL = 1 suspend
                                  ;          the hardware drivers, ES:DI = a
                                  ;          DQ_SIZE-record buffer or DI = 0,
                                  ;          out CX = records written; AL = 0
                                  ;          put them back; AL = 2 hand the
                                  ;          WHOLE machine to kern_dos, ES:SI
                                  ;          = a KDH_* record (96.40). X
                                  ;          because the buffer and the record
                                  ;          are the CALLER's. The bodies are
                                  ;          HIBER.DRV's - the same sweep the
                                  ;          hibernate detaches with - and the
                                  ;          resident part is the thunk
    RDPUB RDK_RCX, osapi_mem_compact_x, MEM_COMPACT ; X: MY OWN REGION IN THE PASS
                                  ;          (SPEC.md 66.4.3): one door, the
                                  ;          verb in AH. AH=0 THE WHAT-IF:
                                  ;          OSAPI_MEM_AVAIL_LVL's answer (AL =
                                  ;          the level, out AX/BX) planned as
                                  ;          if YOUR OWN REGION moved too. A
                                  ;          MEASUREMENT AND NOT A PROMISE:
                                  ;          claiming it refuses, because you
                                  ;          really are standing in your
                                  ;          region. AH=1 THE POST: "compact
                                  ;          everything you can, INCLUDING MY
                                  ;          REGION, then wake me" - BX = a
                                  ;          window of yours, AL = the shed
                                  ;          rank the pass is to respect. Out
                                  ;          CF=0 posted - return from your
                                  ;          callback and claim in your wake
                                  ;          handler, where plain OSAPI_MEM_AVAIL
                                  ;          has become the what-if; CF=1 a
                                  ;          post is already standing.
                                  ;          OSAPI_PKG_REHOME's shape: it only
                                  ;          RECORDS, because you are executing
                                  ;          in the region it is going to move.
                                  ;          X because the what-if excuses the
                                  ;          caller's segment and the stub
                                  ;          already puts it in ES. On
                                  ;          kern_small the what-if IS the
                                  ;          plain answer and the post refuses
                                  ;          (SPEC.md 66.0)
    RDPUB RDK_RCX, osapi_mem_hma_x, MEM_HMA ; X: A DRIVER'S BUFFER IN THE HMA
                                  ;          (SPEC.md 2.10.8): AX = bytes ->
                                  ;          DX = segment, AX = its first
                                  ;          offset; AX = 0, DX = a block ->
                                  ;          given back. kern_big with the HMA
                                  ;          holding `.cold`; refuses elsewhere
    RDPUB RDK_RCX, mmf_osapi_mem_huge, MEM_HUGE ; AX = KB -> DX = the claim's
                                  ;          first segment or selector, CX =
                                  ;          the step to its next 64KB (1000h
                                  ;          conventional, 8 a run above 1MB on
                                  ;          kern_mega, KERN-MEGA-PLAN 14.1)
    RDPUB RDK_RCX, osapi_mem_subseg, MEM_SUBSEG ; AX = a PARAGRAPH offset into
                                  ;          your own region, BL bit 0 = you
                                  ;          will far-call it -> CF=0, DX = a
                                  ;          DATA selector based there (its
                                  ;          CODE twin DX - 8), freed with the
                                  ;          region (KERN-MEGA-PLAN 14.44).
                                  ;          CF=1, every register kept = use
                                  ;          your segment + AX: every kernel
                                  ;          but kern_mega, and kern_mega for
                                  ;          a region below 1MB
    RDPUB RDK_RCX, osapi_mem_p, MEM_P ; X: BL = a MEMP_* verb: the
                                  ;          claim heap in PARAGRAPHS (SPEC.md
                                  ;          50.3.7) - a claim either way up,
                                  ;          a regrow and the free figures,
                                  ;          each answering what was
                                  ;          granted; MEMP_CONV a verb bit
; ---- RN: the name at the caller's DS:SI staged first, a .cold file door
    RDPUB RDK_RN, dwf_dskw_write, FILE_WRITE ; files (SPEC.md 18.4/20.3): N,
    RDPUB RDK_RN, dwf_dskw_read, FILE_READ ; because ES:BX is the data buffer
                                  ;          - and DX:CX its 32-bit count, so
                                  ;          these two are the WHOLE read/write
                                  ;          surface (SPEC.md 18.4.1). DX is
                                  ;          an argument to both and an output
                                  ;          of the read, and the N stub keeps
                                  ;          its hands off it
    RDPUB RDK_RN, dwf_dskw_delete, FILE_DELETE ; and the name still has to cross
    RDPUB RDK_RN, dwf_dskw_read_at, FILE_READ_AT ; N: ...and the read half. DX:AX =
                                  ;         the byte offset, CX = capacity;
                                  ;         out DX:AX = bytes delivered, 0 at
                                  ;         the end. Stateless, so a copy loop
                                  ;         may write between two reads
    RDPUB RDK_RN, dwf_dskw_mkdir, FILE_MKDIR ; N: SI = name. Create a folder in
                                  ;         the current directory (SPEC.md
                                  ;         18.5). The routine is the file
                                  ;         manager's own - its three callers
                                  ;         were all cold-segment, so it had
                                  ;         never needed a .text thunk, which
                                  ;         is the whole reason it looked
                                  ;         unpublished
    RDPUB RDK_RN, dwf_dskw_rmany, FILE_RMDIR ; N: SI = a NUL 8.3 name, AL = 0 an
                                  ;         EMPTY folder only / non-zero the
                                  ;         whole tree under it (SPEC.md 18.6).
                                  ;         The AL survives the N stub because
                                  ;         api_copyname banks AX
    RDPUB RDK_RN, ldf_ld_pkg_start, PKG_START ; N: START THE PACKAGE CALLED NAME
                                  ;         (SPEC.md 21.5). SI = a NUL 8.3
                                  ;         name in YOUR segment, resolved in
                                  ;         the folder you are standing in.
                                  ;         DX:CX = the length of an image you
                                  ;         are HOLDING at ES:DI, or ZERO
                                  ;         meaning you hold none and the
                                  ;         kernel is to READ THE FILE. Out
                                  ;         CF=0 AL=0 running; CF=1 AL=LD_*.
                                  ;         ONE DOOR: it was two for a cycle -
                                  ;         this taking an image and 0x05A0 a
                                  ;         name - which is the successor slot
                                  ;         beside a no-consumer path that
                                  ;         SPEC.md 20.8 rule 4 names as the
                                  ;         worse spec. 0x05A0 is WITHDRAWN.
                                  ;         N, and it is the N stub that makes
                                  ;         the merge cheap: it stages the
                                  ;         name AND hands the body the
                                  ;         caller's ES and DI untouched, so
                                  ;         one contract carries both forms.
                                  ;         The PARTS refusal lives on the
                                  ;         image arm, where it is true: with
                                  ;         no file there is nothing for
                                  ;         op_load to read a part out of
    RDPUB RDK_RN, fcpf_fcp_door, FILE_COPY ; COPY OR MOVE ONE ENTRY, source
                                  ;          folder to destination (SPEC.md
                                  ;          22.24). SI = its 8.3 name, AL =
                                  ;          the verb (OSAPI_FCP_COPY or
                                  ;          OSAPI_FCP_MOVE), BL/DX the source
                                  ;          drive and folder cluster, BH/CX
                                  ;          the destination's - the pair
                                  ;          OSAPI_FILE_HERE answers. Out CF=0
                                  ;          AX=0, else AX = FERR_*. N, because
                                  ;          the name is package data and the
                                  ;          stage is what api_n does. It is
                                  ;          the file manager's OWN engine
                                  ;          entered where a Paste enters it:
                                  ;          a move is a Cut - re-linked on
                                  ;          one volume, copied and deleted
                                  ;          where the re-link declines - and
                                  ;          a copy streams through a buffer
                                  ;          the engine claims and undoes a
                                  ;          partial destination on failure
    RDPUB RDK_RN, dwf_dskw_write_at, FILE_WRITE_AT ; N: SI = name, ES:BX = bytes, CX =
    RDPUB RDK_RN, dwsf_dskw_write_seq, FILE_WRITE_SEQ ; N: A STREAMING APPEND (SPEC.md
                                  ;          18.4.9): SI = name, DX:BX = the
                                  ;          bytes, CX = the count (0 closes),
                                  ;          ES:DI = the caller's 16-byte
                                  ;          cursor, +3 bit 0 = HELD. APPEND
                                  ;          without the lookup and the walk;
                                  ;          HELD commits the FAT and the
                                  ;          size once, at the close or when
                                  ;          the UI unlocks. kern_big; the
                                  ;          small door refuses
%ifdef OS88_FAT32
    RDPUB RDK_RN, dsk_fpl_door, FILE_PLACE ; N: A FOLDER IN 32 BITS (SPEC.md
                                  ;          19.12.8): AL = FPL_* verb, a
                                  ;          folder DX = low, CX = high, BL =
                                  ;          the volume; SI = FPL_STAT's name.
                                  ;          kern_mega; every other kernel
                                  ;          refuses (CF=1, AX=1) - its 16-bit
                                  ;          doors are already complete
%elifndef KERN_SMALL
    RDREF RDK_RN, api_refusec, FILE_PLACE
%endif                            ; kern_small: NO ENTRY. Its heap rung is
                                  ; locked (guard 1b) and this is the
                                  ; table's LAST cell, so its index is past
                                  ; small's RD_N and .lim's `jae .ref` gives
                                  ; RDREF's own answer for no bytes (20.3.4)
%if rd_n > 128
 %error "rd_tab: the door compares index x 2 in one byte, so 128 entries at most"
%endif
RD_N        equ rd_n            ; os88_door.lim's immediate (fsx_rupf puts it back)
%assign rd_b1 rd_c0             ; each kind's first index
%assign rd_b2 rd_b1 + rd_c1
%assign rd_b3 rd_b2 + rd_c2
%assign rd_b4 rd_b3 + rd_c3
RD_B1       equ rd_b1           ; ...and as equates, for the decoders that
RD_B2       equ rd_b2           ; read a kernel's map (tests/unit/t_api_abi.py,
RD_B3       equ rd_b3           ; tools/os88cells.py): absolute index < RD_B1
RD_B4       equ rd_b4           ; is RS, < RD_B2 RCS, < RD_B3 RX, < RD_B4 RCX,
                                ; < RD_N RN

os88_door:  ; STKBALANCE-OK: entered by `int`, not by a call - FLAGS, CS and IP are the frame, the door banks DS and BX over the BP it pushes and each kind pops what it needs before a body that ends in `retf 2`
    push bp                     ; the caller's BP, under the frame: every
    mov bp, sp                  ; body's tail pops it
    push ds
    push bx
    lds bx, [bp+2]              ; DS:BX = the index byte
    inc word [bp+2]             ; ...and the return steps past it
    mov bl, [bx]
    add bl, rd_p                ; the published block starts at RD_P (KDOOR's
    mov bh, 0                   ; private indices wrap round to below it)
    push word [bp+6]            ; [bp+2] IP, [bp+4] CS, [bp+6] FLAGS: the
                                ; caller's, which every kind POPS after its
                                ; last compare (step 1 above) - IF as the
                                ; caller had it, and the FLAGS a body that
                                ; preserves them hands back (OSAPI_MENU_SET,
                                ; OSAPI_WM_PREFER, ... SPEC.md 20.3)
.lim:                         ; kern_mega's real-mode FSX bracket writes
    cmp bl, rd_n                ; RD_P + RD_RK over this immediate
    jae .ref                  ; (fsx_rdownf), SPEC.md 53.2.3
.in:
    add bx, bx
%ifdef RARE_COUNTERS            ; `make RARECNT=1` (kernel size pass 19, V7):
    add word [ss:bx+rd_clo], 1  ; one 32-bit count an index
    adc word [ss:bx+rd_chi], 0
%endif
    mov bp, [cs:bx+rd_tab]      ; BP = the routine
%if rd_c0
 %if rd_n > rd_b1
    cmp bl, rd_b1 * 2
    jae .k1
 %endif
    popf
    pop bx                      ; RS: the caller's DS is already where the
    KDS                         ; body's `push ds` would put it
    call bp
%endif
.tail:
    pop ds
    pop bp
    retf 2
.ref:
%ifdef KERN_MEGA
    popf
    pop bx
    pop ds
    pop bp
    mov ax, 1                   ; OSAPI_XREFUSE's answer
    stc
    retf 2
%else
    mov bl, RD_P + rdp_XMEM_SEL ; ...AS THE REFUSED CELL ITS INDEX IS ON
    jmp short .in               ; EVERY KERNEL BUT kern_mega: api_refuse's
                                ; RS entry answers OSAPI_XREFUSE's CF = 1,
                                ; AX = 1, every other register and DS kept -
                                ; the exit this spelled out a second time
                                ; (kernel size pass 20, -7). Off the hot
                                ; path: `jae` is still not taken there
%if RD_P + rdp_XMEM_SEL >= rd_c0
  %error "the door's .ref borrows XMEM_SEL's index, which must be an RS entry"
%endif
%endif
.k1:
%if rd_c1                       ; RCS: COLD_SEG:BP through api_far
 %if rd_n > rd_b2
    cmp bl, rd_b2 * 2
    jae .k2
 %endif
    popf
    pop bx
    KDS
    push cs
    call api_far
    jmp short .tail
%endif
.k2:
%if rd_c2                       ; RX: ES = the caller's DS
 %if rd_n > rd_b3
    cmp bl, rd_b3 * 2
    jae .k3
 %endif
    popf
    pop bx
    pop ds
    push ds
    push es
    push ds
    pop es
    KDS
    call bp
.xtail:
    pop es
    pop ds
    pop bp
    retf 2
%endif
.k3:
%if rd_c3                       ; RCX: ...and the routine .cold
 %if rd_n > rd_b4
    cmp bl, rd_b4 * 2
    jae .k4
 %endif
    popf
    pop bx
    pop ds
    push ds
    push es
    push ds
    pop es
    KDS
    push cs
    call api_far
 %if rd_c2
    jmp short .xtail
 %else
    pop es
    pop ds
    pop bp
    retf 2
 %endif
%endif
.k4:
%if rd_c4                       ; RN: api_nb, the frame API_RN_DSOFF names -
    popf                        ; the NCELL's body too (api_nc)
    pop bx
    pop ds
    call api_nb
    pop bp
    retf 2
%endif
%ifdef RARE_COUNTERS
section .lowbss
rd_clo: resw 128                ; low and high words of each index's count,
rd_chi: resw 128                ; read off LOW_SEG by the V7 reading
section .text
%endif

; --- COLD-SIDE TRAMPOLINES (SPEC.md 2.6.2) -----------------------------------
; A call out of `.cold` into `.text` is five bytes (`call KERNEL_SEG:x`) where
; a near call is three, and the targets below have enough `.cold` call sites
; that one six-byte `call KERNEL_SEG:x / ret` here, near-called from each of
; them, is smaller than the far calls it replaces: 2N - 6 bytes for N sites.
; Nothing a caller can see changes - a near call and its `ret` touch no
; register and no flag, and BP (cw_mem_disp's input) passes straight through -
; except two bytes of stack, for the near return address, during the call.
;
; `.cold` CALLERS ONLY. An on-demand module (`.modc`/`.modd`/...) and the boot
; overlay run at another CS and keep the far call; fdlg.inc, which is `.cold`
; on kern_big and FDLG.DRV on kern_small, reaches these through its FDK macro.
; The sites-per-target figures are kern_big's / kern_small's, calls and tail
; jumps both, re-measured off the listing at kernel size pass 13; a target
; whose CALL count falls to 2 is paying for its trampoline and goes back to
; the plain far call (3 is a wash) - on that build alone, through the
; %define block above the includes. ct_cw_font_run went the same way: its
; one tail, fm_brun, makes the far call itself (kernel size pass 20 on
; kern_small, 21 on kern_big), which left kern_big one call site.
section .cold
osapi_vol_kind_x:               ; (see osapi_vol_kind's header above)
    push bx
    mov bl, al
    call dsk_vol_fixed_x        ; ...which answers BOTH, so this cell is the
    pop bx                      ; index-to-BL and nothing else (a pop leaves
    retf                        ; CF alone)

ct_cw_gfx_fill:     call KERNEL_SEG:cw_gfx_fill
                    ret                     ; 13 / 14 sites
ct_cw_gfx_unlock:   call KERNEL_SEG:cw_gfx_unlock
                    ret                     ; 11 / 8 sites
ct_cw_gfx_lock:     call KERNEL_SEG:cw_gfx_lock
                    ret                     ; 12 / 8 sites
ct_cw_wm_content:   call KERNEL_SEG:cw_wm_content
                    ret                     ; 3 / 3 sites
ct_cw_mem_disp:     call KERNEL_SEG:cw_mem_disp
                    ret                     ; 10 / 8 sites
ct_toast_say:       call KERNEL_SEG:toast_say
                    ret                     ; 4 / 4 sites
ct_cw_gfx_frame:    call KERNEL_SEG:cw_gfx_frame
                    ret                     ; 5 / 7 sites
ct_font_width:      call KERNEL_SEG:font_width
                    ret                     ; 3 / 4 sites
ct_fpg_begin:       call KERNEL_SEG:fpg_begin
                    ret                     ; 4 / 3 sites
ct_cw_gfx_xor_fill: call KERNEL_SEG:cw_gfx_xor_fill
                    ret                     ; 3 / 3 sites
%ifndef KERN_BIG                ; (kern_big: the far call itself - above)
ct_cw_wm_clip_test: call KERNEL_SEG:cw_wm_clip_test
                    ret                     ; - / 3 sites
%endif                          ; (ct_cw_snd_beep and ct_cw_inst_win_owner
                                ; went in kernel size pass 19: a near call
                                ; is the 3 bytes the rare door's site is)
ct_fpg_end:         call KERNEL_SEG:fpg_end
                    ret                     ; 3 / 3 sites
; (ct_cw_task_yield went in kernel size pass 13: 3 / 2 sites, a wash on
; kern_big and 2 bytes on kern_small - and the three far calls skip a near
; call and a ret each, on loops that yield every pass)
ct_cw_gfx_pen_cf:   call KERNEL_SEG:cw_gfx_pen_cf
                    ret                     ; 7 / 7 sites
ct_cw_gfx_hline:    call KERNEL_SEG:cw_gfx_hline
                    ret                     ; 4 / 4 sites
section .text

; ...and the other direction: what the kernel calls IN the Control Panel.
; NOTHING, any more, for its window: cp_tpl and cp_kinit name the cold
; cpf_ entries themselves, because a kernel window's callbacks are dispatched
; into `.cold` by wm_pkgcall (SPEC.md 2.6.3) and need no resident thunk.
; ...and NOT cp_flush either. It has no thunk on purpose: with no way into it
; from .text, "the panel's teardown is the only thing that writes SYSTEM.CFG"
; (SPEC.md 31.8) is something the build enforces rather than something every
; new page has to be told

%ifdef KERN_BIG
; --- ...and wm.inc's two chrome-box helpers (SPEC.md 13.8.1), which are cold
; for the ordinary reason - .text's rung had 204 bytes left and the down state
; wanted 232 - and whose thunks are not quite the plain shape above.
;
; wm_chrome_relit's GUARD IS HERE rather than in the body, and that is the
; point of writing it out: wm_draw_title calls it on every title draw in the
; system and the answer is almost always "nothing is held down". Resident, that
; costs a compare and a near ret; in the body it would cost a far call, a
; compare, and a far ret, on a path that runs whenever any window is raised.
wm_chrome_relit:      cmp byte [ui_armlit], 0
                  jne .go
                  ret
.go:              call COLD_SEG:wmz_wm_chrome_relit
                  ret
%endif                          ; KERN_BIG - kern_small draws no down state

; --- ...and vga12.inc's band blit (SPEC.md 5.4.2). The PUBLIC name is the
; thunk and the body is the same name with _x, so the OSAPI_SLOT cell below
; names gfx_blit1 and knows nothing about which segment it lives in.
gfx_blit1:            call COLD_SEG:gbz_gfx_blit1
                  ret                   ; a near ret over a far one, neither
                                        ; of which touches the flags - and CF
                                        ; is this routine's whole answer.
                                        ; ON BOTH BUILDS since SPEC.md
                                        ; 5.4.2.5's refusal was reversed:
                                        ; kern_small carried the SLOT and not
                                        ; the body, so Paint expanded a row at
                                        ; a time there at 24x the cost
                                        ; (SPEC.md 42.23.4)

; --- ...and SPEC.md 13.8.2/13.9's three, which are kern_big's ALONE. The CELL
; is in both tables - a slot number that exists in one build and not another
; is an ABI that depends on a knob (SPEC.md 20.8 rule 4) and would shift every
; number above it - and the small build answers CF = 1, gfx_blit1's precedent
; exactly. A package tests CF and does without: no tracking, no timer, and its
; down state is the static one 13.8.2 describes. The big build STATES CF = 0
; rather than letting it fall out of the body, or the test is not a test on the
; kernel that has the feature.
;
; They are named _c rather than being the routines themselves so that the
; kern_big side is a plain jump to code that knows nothing about the split,
; and so that the refusal is one place to read rather than three %ifdefs
; inside three routines.
; kern_big's 0x0334 and 0x0342 are INLINE cells - the store and the `clc` -
; since kernel size pass 14, so their shims are kern_mega's alone; 0x033A's
; routine is more than a store and keeps its shim on both big builds.
%ifdef KERN_BIG
wm_timer_c equ wm_timer         ; ...and the timer's states its CF = 0 itself
                                ; (wm.inc; kernel size pass 18, -4)
%else
wm_timer_c:           stc       ; kern_small has no timer (SPEC.md 13.9): the
                  ret             ; one refusal left of three (kernel size
                                ; pass 19: the two installers went with R14)
%endif

; --- ...and the file modules': loader.inc, diskw.inc, files.inc (SPEC.md 2.6).
; filecp.inc needs none - every caller of an fcp_ routine is files.inc, which
; is cold too, so those calls stayed near. diskw.inc's eight file doors and
; loader.inc's package start need none EITHER, since SPEC.md 20.3.2: each was
; reached by nothing but its N cell, and the cell names the dwf_/ldf_ far
; entry itself now. What is left here is what a NEAR caller in .text names
; and a window's dispatch does not reach - the Disk window's KD_INIT. Its
; template, its menu handler, its two edges and its image dialog's completion
; name the cold bodies, and so does the file dialog's template: a kernel
; window's callbacks are dispatched into `.cold` by wm_pkgcall (SPEC.md 2.6.3).
fm_kinit:             call COLD_SEG:fm_kinit_x
                    ret
; SPEC.md 38.1.1 - THE GUARD IS ON THE CALLER'S SIDE, and the caller is
; ui.inc's ladder, which far-calls fdlg_reap_x itself. There used to be a
; resident `fdlg_reap` here that asked the same question a second time between
; the ladder's compare and the body's.


; --- apps.inc's (SPEC.md 14): the built-in kinds. They joined the cold set on
; CADENCE, which is SPEC.md 2.6's test and not size: a launch, a click and a
; repaint are human-scale - so a far call is microseconds against a frame
; whose two gfx_fills alone are ~1.5ms on the target machine (PERFORMANCE.md
; Part 2). The DATA stayed resident: rule 1, and every reader of the
; templates, titles and strings addresses DS.
;
; The kinds' entries here were the KD_INIT and KD_TASK words in inst_kinds,
; which inst_launch and task_spawn reach NEAR in KERNEL_SEG.
; The three templates' paint and click words and the two edges app_tmr_kinit
; installs name the cold bodies: they land on wm_pkgcall, which dispatches a
; kernel window into `.cold` (SPEC.md 2.6.3). So did app_about_center, whose
; one caller - the notice's paint - is cold now too.
;
; The two TASKS never return: task_spawn seeds the frame with the entry as a
; near address in KERNEL_SEG, so the thunk has to be resident, and the `ret`
; below it is unreachable. It is written anyway rather than as a far `jmp`,
; because a thunk that is not shaped like every other thunk here is one a
; future reader has to stop and check.
; (app_tmr_kinit, app_bounce_kinit and app_bounce_task stood here - the two
; KD_INIT words and the one KD_TASK word of the kinds that became the TIMER
; and BOUNCE packages, SPEC.md 14.8. About has neither, so apps.inc has no
; thunk left in this block.)

; --- ...and assoc.inc's (SPEC.md 54). It joined the cold set because nothing
; in it runs faster than a double-click, and because its heaviest callees were
; already there: the calls to ld_run_name, files_refresh and
; dskw_stat were a DOUBLE crossing (out through a cw_ shim, in through a
; resident thunk) and are near calls now - SPEC.md 2.6's "growing the set makes
; the ones already in it cheaper". Its two slots name the cold bodies from
; their cells (SPEC.md 20.3.2), so nothing of it is resident on kern_big...
%ifndef OS88_ASSOC
; ...and kern_small has no associations (SPEC.md 54.0), so both slots keep
; their CELLS - the ABI is parity, one .o88 serves both kernels - and share
; ONE refusing body, which is SPEC.md 13.9's idiom for exactly this. It is
; COLD because the cells reach a cold body: the same two bytes, one segment
; along.
;
; NO PACKAGE NEEDS CHANGING, and that is a property of the two contracts
; rather than luck. OSAPI_ARG_FILE's CF=1 is documented as "launched empty,
; the ordinary case" - the answer it already gives on every launch that was
; not a document open - and OSAPI_ASSOC_SET's is "the tables are full and
; nothing was stored". Both slots already require the caller to test CF.
section .cold
osapi_arg_file_x:
osapi_assoc_flush_x:            ; ...and the ASSOC.DAT flush (SPEC.md 54.7.6):
osapi_assoc_set_x:    stc       ; kern_small has no cache to bring up to date
                    retf
section .text
%endif

; --- ...and disk.inc's (SPEC.md 18-19). The FAT read path, mount, and the
; volume table: everything here is bounded by a floppy, where SPEC.md 2.6's
; far call is ~6us against a sector's ~24ms. dsk_xfer's per-sector spl_step
; goes out through a cw_ shim and stays flag-transparent, which it must be
; (SPEC.md 15.3) - call and retf touch no flags.
dsk_chdir_q:      call COLD_SEG:dkf_dsk_chdir_q
              ret

                                            ; The batch bracket, the five
                                            ; volume slots, fs_ent and
                                            ; desk_svc have NO thunk: their
                                            ; cells name the cold body
                                            ; (SPEC.md 20.3.2). Nor do
                                            ; dsk_flop_add and dsk_vol_slot
                                            ; any more: desk_init was their
                                            ; one caller and it is `.ovl`,
                                            ; so it far-calls the window and
                                            ; cold bodies itself (kernel size
                                            ; pass 5, 12 resident bytes)

; --- ...and driver.inc's (SPEC.md 51). Boot-time loading, the Control Panel
; pages and the class dispatch. One entry is reached from an ISR:
; drv_svc_call is called by snd_tick inside IRQ0, so it pays a far call 18.2
; times a second (54.6 under 53.2.1 FSXF_FASTTICK) - ~6us on a tick that has
; a whole 55ms, and it does nothing at all when no driver publishes a stream.
; drv_boot's thunk is GONE (SPEC.md 2.5.2): the body is in `.boot3` and
; kmain_o's one call site reaches it with B3CALL, which is the crossing the
; thunk used to be.
%ifdef OS88_DRIVERS                     ; (kern_small: no caller - snd.inc's
drv_svc_call:  call COLD_SEG:drv_svc_call_x ; are all OS88_DRIVERS's now)
           ret                          ; drv_task, drv_cfg and drv_dlg are
%endif                                  ; their cells' own (SPEC.md 20.3.2)
; ...and the other end of that round trip (SPEC.md 51.10) needs NO thunk:
; fdlg_reap_x's commit half dispatches a kernel window's completion proc
; through wm_pkgcall, which takes a W_SEG 0 window into `.cold` (SPEC.md
; 2.6.3), so the offset handed to fdlg_open is the cold body - drv_dlg_done_x
; here, and fm_img_done_x for the Disk window's image commands (SPEC.md
; 18.99.8).

; --- ...and memory.inc's (SPEC.md 50). The claim heap: every claim and free
; in the machine, none of them on a drawing path. The busiest is the menu
; save-under (12.4), one claim and one free per pull-down, where the far call
; rides a gesture that already costs a heap scan and a screen save.
; Its ONE outbound call, drv_owns_seg, is near now - driver.inc is cold too.
mem_claim:            call COLD_SEG:mmf_mem_claim
                  ret
mem_free:             call COLD_SEG:mmf_mem_free
                  ret
mem_free_rec:         call COLD_SEG:mem_free_rec_x
                  ret
; ...and that is ALL of memory.inc's resident thunks. The nineteen published
; memory and snapshot slots name their cold bodies from the cell (SPEC.md
; 20.3.2) - the last of them, osapi_sys_snapshot, had been a bespoke JSLOT
; stub, then "the ordinary thunk", and is now neither. What remains below is
; kern_small's two refusing bodies, cold because the cells reach a cold body.
%ifndef OS88_COMPACT            ; kern_small MOVES NOTHING (SPEC.md 66.0), so
section .cold                   ; the door is a stub and none of its
osapi_mem_compact_x:            ; machinery is assembled: the what-if IS the
                  or ah, ah     ; plain level door's answer, and a post is
                  jnz .no       ; refused - which is the documented
                  jmp mmf_osapi_mem_avail   ; outcome a caller already carries
.no:              stc           ; on from
                  retf
section .text
%endif
%ifndef KERN_BIG                ; **kern_small HAS NO DRIVER LAYER AND NO
section .cold                   ; HIBERNATE** (SPEC.md 51.11.3), so 0x0419's
drv_suspend_x:    xor cx, cx    ; three verbs answer here. The suspend and the
                  cmp al, 2     ; resume ANSWER SUCCESS with no records -
                  cmc           ; nothing had to get out of the way - because
                  retf          ; a caller does not test CF for a condition
section .text                   ; that is not an error
                                ; (docs/plans/retired/KERN-SMALL-CUT-PLAN.md 10); the
                                ; handoff REFUSES, the published meaning of a
                                ; slot that cannot do what was asked (20.8) -
                                ; dos_mem_whole greys the arm on the part
                                ; table rather than on this, so a kern_small
                                ; machine carrying a parted DOS.O88 would have
                                ; offered the arm and is refused here. `cmp`
                                ; sets CF for AL below 2 and `cmc` turns that
                                ; into the two answers in one byte
%endif

; --- ...and desk.inc's (SPEC.md 26.1). The desktop dither and the drive
; zones. Drawn on a mount, on a volume going away and on a click on bare
; desktop - never in a loop, and the module carries no data at all, so it
; moved whole with no section toggle in it.
; (desk_rowcalc, the `.text` thunk of desk_rowcalc_x, went in kernel size pass
; 13: its two callers, vid_switch and dock_reflow, are CTRL.DRV's and the
; blob's and make the far call themselves - KSW_SECT)

; =============================================================================
; THE SHARED-EPILOGUE LADDER (SPEC.md 15.1.2)
;
; A routine that banks the canonical prologue - `push ax / bx / cx / dx / si /
; di / bp / es`, or any SUFFIX of it - restores it with the mirror-image pop
; run and returns.  That run is the same bytes in every routine that takes it,
; so 150 copies of it are 150 copies of the same six or seven bytes.  Here it
; is written ONCE, entered by `jmp` at the rung that pops first, and every
; converted routine spends 3 bytes on the jump instead of N on the run and its
; `ret`.  Nothing is pushed to get here and nothing is popped that the routine
; did not push: a rung is a suffix of a suffix.
;
; IT COSTS THE CONVERTED ROUTINE A TAKEN NEAR `jmp` (~18-22 clocks) AND SAVES
; IT (N+1)-3 BYTES.  So the eleven exits entered per RUN or per CELL keep their
; own pop runs - `gfx_clip_run`, `gfx_disp_run`, `gfx_blit_run`, `gfx_lstep`,
; `gfx_lstepv`, `gfx_lstep_slow`, `gfx_bank_ok`, `sw_pairbuild`,
; `font_run_scell`, `cur_lazyck`, `cur_shape_pass` - and that spare is what
; separates this from the arm that takes every site for 33 bytes more.
;
; PLACEMENT IS LOAD-BEARING, AND IT IS THE PART THAT WENT WRONG FIRST.  Each
; ladder is inside the section its callers are in and ABOVE that section's own
; `*_end` label: a ladder below the label is real image bytes that KTEXT_SIZE /
; COLD_SIZE do not count, and everything derived from them - KIMG_PARA,
; COLD_START, the KERN_CODE_MAX guard, SPEC.md 57.6's kbld_* - then
; under-reports the image.  The twelve `%if`s at the foot of this file are what
; makes that a build error rather than a silent one.
;
; HOW IT FAILS, AND IT FAILS CLOSED.  Delete the last `jmp` to a rung and that
; rung's label becomes a global nothing jumps to; `tools/stkbalance.py` then
; walks it as an ENTRY, from depth 0, and the build goes red with
; `kret_cx: ret at depth -3`.  That is the right answer - the cure is to delete
; the dead rung label, never to exempt it.  While a rung IS jumped to,
; stkbalance classes it a CONTINUATION: it inherits the arriving depth, so a
; routine that leaks a word still reaches the ladder's `ret` at +1 and is
; reported.  NO RUNG CARRIES stkbalance's skip annotation and no rung may: it
; makes `walk()` stop on arrival, which is the one thing that would genuinely
; blind the gate to all 141 converted routines at once.  (Its name is not
; spelled here either - that pragma is matched as a SUBSTRING of any comment,
; so writing it out in this block would exempt whatever routine owns the line
; and the gate would go from 2 exemptions to 3.  Found by doing it.)
;
; The ORDER half is `tests/unit/t_asmrules.py`'s `crossed_pops`, which reads the
; rung -> pop map out of the ladder below rather than assuming it - so a rung
; label sitting over the wrong `pop` is caught there, and a converted routine
; keeps exactly the coverage its own pop run had.
;
; One known imprecision, left deliberately: stkbalance dedups on
; (path, line, why), so two routines leaking the same amount into the same rung
; report as one line rather than two.  Both are still reported as findings; it
; is the count that collapses, and making it exact costs duplicate lines
; wherever one shared tail is reached from several entries.
; =============================================================================
; --- ...AND ITS PROLOGUE HALF, for `.text` (kernel size pass 10) ----------
; `call kent_bp` IS `push ax / bx / cx / dx / si / di / bp`, and `call kent_di`
; the same without BP: `.cold`'s kentc_bp / kentc_di, written again here
; because a `.text` caller cannot reach those near. The words land exactly
; where the pushes would put them, so the routine's own pops or a rung of the
; ladder below end it unchanged. Stack only, so re-entrant; no flag moves. The
; return address is moved out from under the banked registers by pushing a
; copy and storing AX over the original: every write is at or above SP, so an
; interrupt can land anywhere in here. It peaks one word above the pushes,
; which is where the routine's own next `call` puts its return address anyway.
; (kent_bp was wm.inc's wm_kent_bp, which the wm agent wrote for nine of its
; own prologues; it moved here when it stopped being wm.inc's alone.)
;
; 3 bytes a site against 7 (kent_bp) or 6 (kent_di), for ~95 cycles (~20 us)
; a call - so it is for routines entered per OPERATION, per window, per menu
; or per icon, never per glyph, run, span or pixel, never in the mouse ISR,
; the cursor, the scheduler or the API cell. wm_clip_rows (per glyph cell
; under a clip) and the save-under cache (docs/plans/LAST-DROP-BYTES.md 7.10)
; keep their pushes.
;
; AND NOTHING THE SPLASH CALLS MAY USE THEM: these sit at the END of `.text`,
; and stage 2's loading screen calls vid_apply, vid_setmode and gfx_rowbase
; (viddet.inc's spw_near) while the image is still arriving - SPL_RESIDENT's
; first sectors are aboard and this one is not.
kent_bp:
    ; STKBALANCE-NET: +7 - banks AX..BP on the CALLER's stack; its epilogue pops them
    push bx
    push cx
    push dx
    push si
    push di
    push bp                     ; [bp][di][si][dx][cx][bx][ret]
    mov bp, sp
    push word [bp+12]           ; [ret][bp]...[bx][ret]
    mov [bp+12], ax             ; ...[bx][ax]
    mov bp, [bp]                ; BP back
    ret

kent_di:
    ; STKBALANCE-NET: +6 - banks AX..DI on the CALLER's stack; its epilogue pops them
    push bx
    push cx
    push dx
    push si
    push di                     ; [di][si][dx][cx][bx][ret]
    mov di, sp
    push word [ss:di+10]        ; [ret][di][si][dx][cx][bx][ret]
    mov [ss:di+10], ax          ; ...[bx][ax]
    mov di, [ss:di]             ; DI back
    ret

kret_es:          pop es
kret_bp:          pop bp
kret_di:          pop di
kret_si:          pop si
kret_dx:          pop dx
kret_cx:          pop cx
                  pop bx
                  pop ax
kret_ret:         ret         ; NAMED so a test can breakpoint the RETURN.
                              ; A label is zero bytes and it retires a whole
                              ; class of stale address: tests/blitcut.py
                              ; breakpointed `gfx_blit4.pops + 7` - seven bytes
                              ; of `pop` and then the `ret`, counted by hand -
                              ; and this ladder replaced that run with a
                              ; three-byte `jmp` here. The offset then landed
                              ; on unrelated code, the breakpoint never fired,
                              ; and the row waited out 240s and reported that
                              ; no canvas blit had arrived: a sentence about
                              ; the kernel for a fault in one host-side line.
                              ; Every routine that leaves through this ladder
                              ; returns HERE, with sp back at its own entry
                              ; value, which is what a caller matching on sp
                              ; needs.

section .cold
; --- THE SHARED-PROLOGUE HELPERS (size pass 4 prototype) -------------------
; `call kentc_di` IS `push ax / bx / cx / dx / si / di`, and `call kentc_bp`
; the same and `push bp`: the words land exactly where the pushes would put
; them, so the routine's own pops and the ladder below end it unchanged. Stack
; only - re-entrant under the pre-emptive scheduler - and no flag moves. The
; return address is moved out from under the banked registers by pushing a copy
; and storing AX over the original: every write is at or above SP, so an
; interrupt can land anywhere in here. apps/word/word.asm's wd_sv6 is the same
; idea, and was first.
kentc_di:
    ; STKBALANCE-NET: +6 - banks AX..DI on the CALLER's stack; its epilogue pops them
    push bx
    push cx
    push dx
    push si
    push di                     ; [di][si][dx][cx][bx][ret]
    mov di, sp
    push word [ss:di+10]        ; [ret][di][si][dx][cx][bx][ret]
    mov [ss:di+10], ax          ; ...[bx][ax]
    mov di, [ss:di]             ; DI back
    ret

kentc_bp:
    ; STKBALANCE-NET: +7 - banks AX..BP on the CALLER's stack; its epilogue pops them
    push bx
    push cx
    push dx
    push si
    push di
    push bp                     ; [bp][di][si][dx][cx][bx][ret]
    mov bp, sp
    push word [bp+12]           ; [ret][bp]...[bx][ret]
    mov [bp+12], ax             ; ...[bx][ax]
    mov bp, [bp]                ; BP back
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

kretfc_es:        pop es
kretfc_bp:        pop bp
kretfc_di:        pop di
                  pop si          ; unlabelled for the same reason as `cx`
kretfc_dx:        pop dx          ; below: app_about_paint_x was its last
                                  ; caller, and it returns near now (SPEC.md
                                  ; 2.6.3)
                  pop cx          ; UNLABELLED, and it is the `dx` rung above
                  pop bx          ; that took its last caller: `kretfc_cx` had
                  pop ax          ; exactly one jump in the tree and desk.inc's
cold_kretf:       retf            ; two paint entries merged onto `dx` instead.
                                  ; A rung nothing jumps to is walked as an
                                  ; ENTRY from depth 0 and goes red - so the
                                  ; label goes, per the rule above.
                                  ; cold_kretf is NOT a rung and nothing
                                  ; jumps to it: it is a COLD_SEG `retf` a
                                  ; module's hand-built far frame names as
                                  ; the near return of a cold body
                                  ; (filecp.inc's fcpx_go, kern_small's
                                  ; FILECP.DRV) - cw_kretf's job, one
                                  ; segment along, for no byte
section .text

; --- WHICH KERNEL IS THIS? (SPEC.md 57.6) ------------------------------------
; Three words that change whenever any section's length does, so a field
; report can name the build that produced it. They are SECTION-END LABELS, so
; they cost the machine no cycles at all, and they are STABLE in a way a
; checksum of the running image could not be - .text here carries
; mutable data on purpose (dsk_vtab, vid_w, fdd_dbg_*, fm_fchk), so a sum of
; it would depend on the adapter the machine booted on and on when it was
; taken.
;
; What it is NOT is a content hash: a byte-neutral edit - two instructions
; swapped - leaves every length alone and every term equal. That is the price
; of costing nothing, and it is the right trade, because the question this
; answers in practice is "is the disk in the drive the one I think it is",
; and an ordinary change moves at least one of these.
;
; Forward references: each label is an offset in a `vstart 0` section, so each
; IS that section's length, and a `dw` is not a critical expression - nasm
; resolves them in a later pass.
kbld_dbg_blk:
    dw DBG_TAG_BUILD                ; 'ID' - the magic, and the block's own
    dw kbld_dbg_span                ; first word (SPEC.md 57)
kbld_dbg_span:
kbld_text: dw kernel_text_end       ; THREE PLAIN WORDS, not one hashed one:
kbld_cold: dw cold_end - COLD_VSTART ; nasm refuses arithmetic between
kbld_blob: dw boot2_entry           ; relocatable symbols ("expression is not
                                    ; simple or relocatable"), and the `equ`s
                                    ; that hold these lengths are defined
                                    ; BELOW - after `kernel_text_end`, which
                                    ; must stay the last thing in .text. Three
                                    ; words is the better answer anyway: a
                                    ; reader gets the sections themselves and
                                    ; can see WHICH one moved, where a hash
                                    ; only says that something did.
                                    ; THE THIRD IS THE BLOB UP TO THE LOADER -
                                    ; the overlay's blob half and the splash -
                                    ; and NOT boot2_end (SPEC.md 2.9.14): the
                                    ; loader is the last thing in `.boot2` and
                                    ; its size moves with the -DKZ_* numbers
                                    ; pass 2 hands it, so a word in `.text`
                                    ; naming the blob's END would make the two
                                    ; packings differ (SPEC.md 2.9.13.4)
KBLD_DBG_SPAN equ ($ - kbld_dbg_span)
%if KBLD_DBG_SPAN != 6
  %error "kernel: SPEC.md 57.6 block - the published span is not 6 bytes"
%endif

; =============================================================================
; Size guards (SPEC.md 15.1). Same-section label differences bound via equ -
; a bare label in %if is a non-scalar and will not assemble, and a difference
; across two sections is not a constant at all, which is why each section
; measures itself against its own $$.
;
; kernel_text_end MUST be the last thing in .text: it is simultaneously the
; size of the image and the base of .bss (see the section layout at the top of
; this file), and through KIMG_PARA it is where the FAT snapshot begins.
; =============================================================================
kernel_text_end:
KTEXT_SIZE equ kernel_text_end - $$
%if KTEXT_SIZE + WM_KCLS_BIAS > 0x10000 ; every kernel window's class is
  %error "a kernel class's W_CLASS is its offset from segment 0 (wm_hnd, SPEC.md 11.104.1): .text must end below 64KB of linear memory"
%endif                          ; .text, and its W_CLASS a 16-bit linear offset

; ...AND THE ONE SPEC.md 15 SAYS IS "on spw_resident_end", WHICH HAD NO CODE.
; The label was defined in viddet.inc and referenced by nothing in the tree -
; grep answered one line - so a constant three sections and two documents call
; binding was measuring nothing at all. It is here rather than beside the label
; because SPL_RESIDENT is splash.inc's and splash.inc is included after
; viddet.inc; by the foot of the file both are settled.
;
; WHAT IT GUARDS. Stage 2 ticks the loading screen once the image's first
; SPL_RESIDENT sectors are aboard, and the first tick PROBES THE ADAPTER -
; vid_detect, vid_apply, vid_setmode, gfx_rowbase - the first in the blob
; itself since SPEC.md 2.5.3.3, the other three through the far shims that end
; at this label. Everything the first tick can reach has to be
; below the line, and a call that leaves it is a call into sectors the floppy
; has not delivered yet: no fault, no message, whatever the machine left in
; that memory.
;
; It is also what refused the tempting shape here for a while: routing
; spw_vid_detect into the boot overlay through spl_gate (a `.text` gate that
; BOOT3-PLAN wave 4 deleted). `.boot2` is aboard before stage 1 jumps and
; vid_detect would be too, which reads as free - but spl_gate was at the far
; end of `.text`, so the PATH was not aboard even though the destination was. docs/plans/LAST-DROP-BYTES.md rows 10 and 22 were refused
; on this. SPEC.md 2.5.3.3 took them anyway by changing the PATH: spl_chrome
; is `.boot2`, the same segment as `.boot2`, so it reaches vid_detect with a
; BLOBCALL (`push cs` / near call) and no `.text` byte in between.
SPL_RES_SIZE equ spw_resident_end - $$
;
; AND SPL_RESIDENT IS DERIVED FROM IT NOW (the big review's boot-4, BR-153).
; It was typed in splash.inc and checked here, and the check was the only
; thing tying the number to what it measured - so it moved only when the %if
; fired, and the last raise left it at 9 against a need of 5. The label is
; past the four bytes the ticks store and read (viddet.inc), so this is the
; whole of the CODE window by construction. What it does not count is DATA
; further up `.text` that tick code names: tests/unit/t_resident.py walks for
; that, and the one store that must survive the first tick is counted in by
; name just below. It reaches only an immediate in `.boot2` (the NOKZIP arm's
; tick gate), the plain head's length (tools/os88ksig.py head) and the %ifs
; below, so no byte of `.text` can move with it.
;
; vid_setmode's one store that is NOT re-made before anything reads it: the
; CGA's 3D8h shadow, banked on the first tick (vidsel.inc). It is past
; spw_resident_end - vidsel.inc is included after viddet.inc - so the label
; does not cover it, and SPL_RESIDENT is derived from WHICHEVER ENDS LATER.
; It was a %if of its own against the label's window until a knob tripped it
; (`make BOOTPROF=1`, BOOT3-PLAN 16.14): vid_cgamode sits 0xC3 bytes past
; spw_resident_end on kern_big, so the check held only while the label landed
; at least that far short of a sector boundary - 27 bytes of rung slack on the
; shipped kernel, and BOOTPROF's 28 bytes ahead of the label spent them.
; A guard whose answer is where padding falls is the banner's wrong question;
; counting the byte in is the derivation finishing its job. On every shipped
; kernel the answer is the same sector count as the label's (5 / 5 / 5 / 6 on
; kern_big / kern_small / kern_emu / kern_mega), so nothing shipped moves; a
; knob that pushes the byte over gets the sector it needs.
SPL_RES_TICK equ vid_cgamode + 1 - $$
SPL_RESIDENT equ ((SPL_RES_SIZE > SPL_RES_TICK ? SPL_RES_SIZE : SPL_RES_TICK) + 511) / 512
;
; ...and the line that keeps the derivation honest about it: an edit to the two
; equs above that drops vid_cgamode out of the window fails here rather than as
; a CGA that comes back from its first fsx bracket in 80x25 text with blink on.
%if vid_cgamode - $$ >= SPL_RESIDENT * 512
%error "vid_cgamode is past the resident window: the first tick's store into it would land in a sector stage 2 has not read (or the packed tail), and the CGA's 3D8h shadow would be lost - SPL_RESIDENT must be derived over it as well as over spw_resident_end (SPEC.md 15, 2.9.4)"
%endif
;
; ...AND THE PLAIN HEAD MUST HOLD IT (SPEC.md 2.9.13.1). Under KZIP the first
; tick runs the moment the KZ_HEADSEC plain sectors are in (BOOT3-PLAN item
; E), so the head is at least the window; it may be LONGER, and on kern_big
; is: the Makefile's KZ_HEADMIN says why its length is a call-count decision
; of its own and not this number.
%ifdef KZIP
 %if KZ_SECS && KZ_HEADSEC < SPL_RESIDENT  ; (pass 1's KZ_HEADSEC is a 0 placeholder)
  %error "KZ_HEADSEC is shorter than SPL_RESIDENT: the splash's first tick would run code the packed tail has not expanded yet - the head is max(SPL_RESIDENT, KZ_HEADMIN) off pass 1's map, so a pass 2 handed another number is the Makefile's mistake (SPEC.md 2.9.13.1, 15)"
 %endif
%endif

section .lowbss
resb ($-$$) % 2                 ; TASK 0's STACK SITS ON THIS END (STK0_BOT =
                                ; KLOW_SIZE), so the end is kept EVEN: an odd
                                ; .lowbss put every push of the UI task on an
                                ; odd address - two bus cycles a word on a
                                ; 16-bit bus, and a canary at STK0_BOT that
                                ; straddles. kern_mega's was 0x15C1 for its
                                ; whole life. `alignb` spelled out, as
                                ; sch_stacks' and mou_pstack's are
kernel_low_end:
KLOW_SIZE equ kernel_low_end - $$

section .vgabuf
kernel_vgabuf_end:
KVGABUF_SIZE equ kernel_vgabuf_end - $$

section .bss
; modules declared their own .bss blocks; NASM accumulates them in order,
; so this lands last
kernel_bss_end:
KBSS_SIZE equ kernel_bss_end - $$

; `.cold`'s file position IS the image rung, which is what makes stage 2's
; single contiguous read land it on COLD_SEG. It cannot be expressed as padding
; inside .text - that would grow KTEXT_SIZE, which grows KIMG_PARA, which grows
; the padding, and there is no fixed point - but as a SECTION start it is not
; circular at all.
;
; The boot overlay used to follow it at the next rung, which is what put it
; in the FAT window. Its blob half is part of `.boot2` now (SPEC.md 2.9.6,
; 2.9.14), so it is not on this ladder at all and the image ends where `.cold`
; does.
%ifdef ROM_COLD
COLD_START equ BOOT2_PAD + (COLD_RAM - KERNEL_SEG) * 16 ; after the gap
%else
COLD_START equ BOOT2_PAD + ((KTEXT_SIZE + KBSS_SIZE + 511) / 512) * 512
%endif

%ifdef KERN_BIG                 ; osapi_img_name: one load names a driver
%if DRVR_FILE - DRVR_SEG != MODR_FILE - MODR_SEG || (mod_tab_end - mod_tab) % MODR_SIZE
  %error "osapi_img_name: one load names a driver row's file and a module row's, and mod_tab is whole rows"
%endif                          ; row's file and a module row's (size pass 14)
%endif
VX_LAYOUT_ASSERT                ; vidext.inc's adjacency claims (SPEC.md 120.3.2),
                                ; here because every cell they name is declared
                                ; by now

section .boot2
%include "../boot/boot2.asm"    ; STAGE 2 (SPEC.md 2.9), here at the FOOT of
                                ; the file because B2_KSECS is derived from
                                ; MODC_START and every other size constant is
                                ; settled by now. `-f bin` places the section
                                ; at file offset 0 whatever the source order
boot2_end:
BOOT2_SIZE equ boot2_end - $$   ; THE WHOLE BLOB: the loader, the splash and
                                ; the boot overlay's blob half, one section
                                ; (SPEC.md 2.9.14) and so one ceiling. There
                                ; was a second guard here, the loader against
                                ; a hand-set OVL_AT, and a third for the
                                ; overlay above it - two budgets cut out of one
                                ; pool by a line nothing needed
%if BOOT2_SIZE > BOOT2_PAD
%error "the boot blob (loader, splash and the overlay's blob half) does not fit BOOT2_SECS sectors - move a body that is dead before the first mount to `.ovl`, or raise BOOT2_SECS in this file after tests/unit/t_blobruns.py says what it costs (SPEC.md 2.9.6, 2.9.14)"
%endif

section .cold
cold_end:
COLD_SIZE equ cold_end - $$
%ifdef COLD_SLIDE
section .vga
vga_end:
VGA_SIZE equ vga_end - $$
; THE RUNG MUST STAY IN KERNEL_SEG'S WINDOW: `.text` near-calls it and its
; data is DS-near, so its last byte has to be a 16-bit offset. It is the
; binding form of KERN_CODE_MAX now - `.text`, `.bss`, the FAT window and LOW
; all sit under it (MOVABLE-COLD-PLAN 3)
%if VGA_VSTART + VGA_SIZE > 0x10000
  %error "the VGA rung runs past KERNEL_SEG's 64KB window - it is reached by near calls (MOVABLE-COLD-PLAN 2)"
%endif
%if COLD_START < VGA_START + VGA_SIZE
  %error "`.vga` and `.cold` overlap in the file"
%endif
section .cold
%endif
; --- `.boot3`, THE THIRD BOOT-ONLY HOME (SPEC.md 2.9.15): the file's last
; section, its frame - the slide's own list among it - in a file of its own
; so that `ls kernel/` finds it beside boot2's loader (BOOT3-PLAN 1)
%define B3_FOOT                 ; (the head opened the section where it was
%include "boot3.inc"            ; declared: BOOT3-PLAN wave 1)
section .cold
%if COLD_VSTART + COLD_SIZE > 0xFF00
  %error "`.cold` runs past FF00 at COLD_VSTART - lower HMA_COLD_AT (an offset past FFFF wraps, in RAM as in the HMA)"
%endif
%include "megainit.inc"         ; THE INIT TAIL, `.mega`'s LAST bytes, under
%ifdef KERN_MEGA                ; the park's scratch (kern_mega size pass 3);
section .mega                   ; the file guards itself, as mega.inc does
mega_end:
MEGA_ALL  equ mega_end - $$     ; all of `.mega`: what the copy up moves
MEGA_SIZE equ mega_itail - $$   ; ...and what persists: the tail is the
                                ; scratch's from the first trip on
 %if MEGA_ALL > MEGA_SCR_OFF + MPS_SIZE   ; (a KNOB kernel's scratch starts
  %error "kern_mega: the init tail (megainit.inc) is longer than the park's scratch laid over it - MEGA_PARA and MEGA_CODE_KB count the scratch alone"
 %endif                         ; past a tail that outgrows it: mega.inc)
 %if MEGA_ALL > 0xFFF0
  %error "kern_mega: `.mega` has outgrown its 64KB segment - it is time for a second one (KERN-MEGA-SEGMENTS-PLAN 2 C)"
 %endif
 %if DRVR_SIZE != 16
  %error "kern_mega: mega_xmcls shifts a drv_tab row index by 4"
 %endif
 %if MEGA_XPOOL & 0xFFFF
  %error "kern_mega: the pool's base must have a low word of 0 - every `add dx, MEGA_XPOOL >> 16` rests on it"
 %endif
 %if MEGA_CODE_KB > 255
  %error "kern_mega: mega_xmwalk writes the code's KB in a byte (AL) - `.cold`, `.mega` and the park's scratch have passed 255KB"
 %endif
 %if MEGA_FKINST != INST_MAX || MEGA_FKMSG != TOAST_MAX + 1
  %error "mega.inc's MEGA_FKINST / MEGA_FKMSG mirror INST_MAX / TOAST_MAX + 1 (KERN-MEGA-PLAN 14.42)"
 %endif
%endif

section .ovl
ovl_end:
OVL_SIZE equ ovl_end - $$     ; `$$` is 0 here: `.ovl` has a vstart of its
                                ; own and is addressed with CS = FAT_SEG

; ...AND THE WINDOW HALF HAS A CEILING OF ITS OWN (SPEC.md 2.5.3), which is the
; whole of what is dead at the first mount: the FAT window, and the mount-owned
; buffers stage B put at the bottom of `.lowbss` immediately above it (SPEC.md
; 2.1.2). One contiguous region, and `.ovl` may fill it and no more - a byte
; past it is `vid_rowtab`, which vid_init wrote at MARK 7 and the overlay is
; still using.
; **The overlay ARRIVES BY SECTOR**, so the ceiling is the region rounded DOWN
; to a whole sector and the payload rounded UP to one. That was the same
; number while the region was 8,192 - the mount window being 7 x 512 exactly -
; and it stopped being when SPEC.md 19.1's staged listing narrowed to
; DSK_DE_STRIDE and took `disk_dir` from 1,024 to 768. Comparing against the
; raw region would pass an overlay whose LAST sector lands on vid_rowtab.
;
; Since LISTING-HOME-PLAN 13 took the listing out of the region it is the
; FAT window plus dsk_secbuf, and both builds are measured (kernel size pass 4):
;
;   kern_big    region 5,120 (4,608 + 512), `.ovl` 4,968 -> 5,120 rounded.
;               152 bytes of payload spare, NO whole sector (kernel size
;               pass 8's close, after font_init moved into the blob).
;   kern_small  region 1,536 (1,024 + 512), `.ovl` 1,497 -> 1,536 rounded.
;               39 bytes of payload spare.
;
; So KERN_BIG binds this guard. The blob is the other home for a boot body:
; since SPEC.md 2.5.3.3 put kmain's boot half in it, `.boot2` leaves 308 bytes
; of it on kern_big and 415 on kern_small at ten sectors (kernel size pass 8
; grew it from nine for SPEC.md 6.0.1's timed font pick), so the window half
; binds kern_big again. A KNOB
; build has DSK_OVLPAD's 1,024 more here, and 2.5.3.3.1 is what spends it.
%ifdef KERN_BIG
%ifndef MOU_P2KNK_CS            ; (kern_mega and the HB_EARLY kernels read it
                                ; through CS instead: mouse.inc)
%if (FAT_SEG - KERNEL_SEG) * 16 + OVL_SIZE > 0x10000
  %error "mou_p2knock (mouse.inc) reads its table through DS = KERNEL_SEG as MOU_P2KNK_DS, so the boot overlay must lie inside KERNEL_SEG's 64K (SPEC.md 9.9.8)"
%endif
%endif
%endif
%if ((OVL_SIZE + 511) / 512) * 512 > FAT_PARA * 16 + DSK_WIN_BYTES
%ifdef KERN_MEGA
%error "kern_mega: the boot overlay's window half has outgrown the FAT window plus dsk_secbuf - a diagnostic knob that grows `.ovl` wants its define in kernel/dskwin.inc's kern_mega DSK_OVLPAD test; otherwise see SPEC.md 2.1.2 and 2.5.3"
%endif
%error "the boot overlay's window half has outgrown the FAT window plus dsk_secbuf - see SPEC.md 2.1.2 and 2.5.3. Move a body to the blob (`.ovl`, SPEC.md 2.5.3.2) or out of the boot path"
%endif

; --- the on-demand modules' file positions (SPEC.md 2.8) ---------------------
; UNPADDED, unlike COLD_START, and that is the point: a module is extracted
; into a file of its own rather than read at an address, so nothing needs it
; aligned - and MODC_START is then exactly where the kernel image ends, so
; `truncate to MODC_START` reproduces the pre-module kernel.bin byte for byte.
; tools/os88mod.py proves that rather than trusting it.
; The image ends where `.ovl` does, not where `.cold` does: the window half of
; the boot overlay is the last thing stage 2 reads (SPEC.md 2.5.3).
%ifdef KERN_MEGA
MEGA_START   equ COLD_START + COLD_PARA * 16 ; `.mega` on its rung, over the
%endif                                  ; cold one
MODC_START   equ B3_START + B3_EXT ; `.boot3` - and `.boot3m` after it, the
                                    ; keyboard mouse's image (BOOT3-PLAN wave
                                    ; 5) - are the file's last sections on
                                    ; every kernel (these guards hold them past
                                    ; `.cold`, `.ovl`, `.vga` and `.mega`)
%if B3_START < COLD_START + COLD_SIZE || B3_START < OVL_START + OVL_SIZE
  %error "`.boot3` is not past `.cold` and `.ovl` in the file - MODC_START would cut into them"
%endif
%ifdef COLD_SLIDE
 %if B3_START < VGA_START + VGA_SIZE
  %error "`.boot3` is not past `.vga` in the file"
 %endif
%endif
%ifdef KERN_MEGA
 %if B3_START < MEGA_START + MEGA_ALL
  %error "`.boot3` is not past `.mega` in the file - it is the file's last section"
 %endif
%endif
%ifndef KZIP                    ; ...and NOKZIP's plain read clears the blob,
 %if KERNEL_SEG * 16 + ((MODC_START - BOOT2_PAD + 511) & ~511) > BLOB_SEG_AT * 16
  %error "NOKZIP: stage 2's flat read of KERNEL.SYS (B2_KSECS, whole sectors to MODC_START) runs into the blob - the derived BLOB_LIFT should have prevented this (BOOT3-PLAN 13)"
 %endif                         ; rounded as the read rounds it - the whole
%endif                          ; file past the blob, not `.boot3` alone
MODF_START   equ MODC_START + MODC_SIZE
MODL_START   equ MODF_START + MODF_SIZE
%ifdef KERN_BIG
MODH_START   equ MODL_START + MODL_SIZE   ; hibernate, kern_big's alone
MODK_START   equ MODH_START + MODH_SIZE
%else
MODP_START   equ MODL_START + MODL_SIZE   ; Cut/Copy/Paste, kern_small's alone
MODD_START   equ MODP_START + MODP_SIZE   ; ...and the file dialog after it
MODSER_START equ MODD_START + MODD_SIZE   ; serial follows small's file dialog
%endif                                    ; The
                                          ; compressor has no image of its
                                          ; own: it rides in the cloner's
                                          ; (SPEC.md 20.15.3)

%ifdef DOCK_OPT                           ; DOCK_OPT is KERN_BIG, so
MODX_START   equ MODK_START + MODK_SIZE   ; EXTD.DRV (SPEC.md 39.19.6),
MODW_START   equ MODX_START + MODX_SIZE   ; WIN95.DRV (SPEC.md 76.14) and
MODJ_START   equ MODW_START + MODW_SIZE   ; DESK.DRV (SPEC.md 11.103.10) and
MODN_START   equ MODJ_START + MODJ_SIZE   ; STIKMENU.DRV (SPEC.md 110.12) are
MODSER_START equ MODN_START + MODN_SIZE   ; serial follows the big desktop modules
%endif
MODQ_START   equ MODSER_START + SER_IMAGE_SIZE
%ifdef KERN_BIG
MODV_START   equ MODQ_START + MODQ_SIZE ; CPWIDE.DRV (SPEC.md 135.2), MOD_CPW
MODG_START   equ MODV_START + MODV_SIZE ; WALL.DRV (SPEC.md 136), MOD_WALL
MODQ_NEXT    equ MODG_START + MODG_SIZE ; ...and what follows them
%else
MODQ_NEXT    equ MODQ_START + MODQ_SIZE
%endif
%ifdef OS88_FSCKIMG
MODFS_START  equ MODQ_NEXT              ; FSCHECK.DRV: an image and NO
MODMAP_START equ MODFS_START + MODFS_SIZE      ; mod_tab row (SPEC.md 118.14.1)
%else
MODMAP_START equ MODQ_NEXT
%endif

; MODB_TAIL img, bss - A MODULE'S BSS IS ZEROS IN ITS OWN FILE
; (MODULE-SELFCONTAIN-PLAN 3.5). Emitted as the image's LAST bytes: `img` is
; the image's length before them, which is the `vstart=` its nobits bss
; section was declared with at the top of the file, so every bss label is
; the offset of one of these zeros; `bss` is that section's length, measured
; ABOVE this line because `times` wants its count known when it is read.
; The image's end label then follows, so MOD_H_IMG, the module map's size and
; the directory size are all image + bss - and mod_need's claim, the FILE to
; the granule, holds the bss with no figure of its own in the kernel, and no
; rounding argument to make. It replaces a nobits tail that lived in the KB
; rounding of a claim sized from the image alone: an image that grew to
; within its bss of a KB boundary had no room left (the dead-zone pads
; this deleted), and a 512-byte granule halved the slack outright.
%macro MODB_TAIL 2
%1 equ $ - $$
    times %2 db 0
%endmacro

%ifdef KERN_BIG
section .modx
    EXT_SCRATCH                 ; its scratch tail, LAST (extmod.inc)
modx_end:
MODX_SIZE equ modx_end - $$
section .modwb
modwb_end:
MODW_BSS equ modwb_end - $$
section .modw
    MODB_TAIL MODW_IMG, MODW_BSS
modw_end:
MODW_SIZE equ modw_end - $$
%if MODW_SIZE > MOD_MAX_KB*1024
  %error "WIN95.DRV exceeds its maximum claim"
%endif
section .modj
modj_end:
MODJ_SIZE equ modj_end - $$
%if MODJ_SIZE > MOD_MAX_KB*1024
  %error "DESK.DRV exceeds its maximum claim"
%endif
section .modn
modn_end:
MODN_SIZE equ modn_end - $$
%if MODN_SIZE > MOD_MAX_KB*1024
  %error "STIKMENU.DRV exceeds its maximum claim"
%endif
%endif
%ifdef DOCK_OPT
section .modk
    DOCK_SCRATCH                ; its scratch tail, LAST (dockmod.inc)
modk_end:
MODK_SIZE equ modk_end - $$
%if MODK_SIZE > MOD_MAX_KB*1024
  %error "Dock module exceeds its maximum claim"
%endif
%endif

%ifdef MODC_KEEP                ; (kern_big's OS88_DRIVERS implies it)
section .modcb
; CTRL.DRV'S SCRATCH TAIL (SPEC.md 2.8.3), at the head of its bss: every byte
; the core and the panel write in their own image that a later use could read
; - the core's gesture state and the Floppy page's two bytes (cps_scr ..
; cps_scre, which the core's own entry zeroes too, modc_e_sc, because a
; core-only read stops short of this tail), then the shutdown question's.
; MOD_H_SCR is the WHOLE bss, cpc_buf with it, so a kept copy of EITHER row
; is zeroed back to the file's own at its drop
cps_scr:
%ifmacro SC_SCRATCH             ; (OS88_SHORTCUTS's: not on kern_small)
    SC_SCRATCH
%endif
%ifmacro CPC_SCRATCH            ; (OS88_DRIVERS's: not on kern_small)
    CPC_SCRATCH
%endif
cps_scre:
    SD_SCRATCH
modcb_end:
MODC_BSS equ modcb_end - $$
%endif
%if sd_down - sd_arm != 1
%error "shutdown: sd_arm and sd_down are cleared and set with one word store"
%endif
%ifndef KERN_MEGA
 %if font_base - font_seg != 2 || klf_saved_base - klf_saved_seg != 2
  %error "osapi_font_glyphs reads each glyph table's segment and offset with one les"
 %endif
 %ifndef KERN_SMALL
  %if FERR_NODISK != 1
   %error "api_refusec is OSAPI_VOL_STAT's refusal, which answers AX = FERR_NODISK: it must be OSAPI_XREFUSE's AX = 1"
  %endif
 %endif
%endif

section .modc
    CSDO_SDOOR csd_modc          ; (the settings core's: .modu's sites use it)
mods_end:
MODS_SIZE equ mods_end - $$     ; the settings core: CTRL.DRV's first bytes
section .modu
%ifdef MODC_KEEP
MODC_IMG equ MODS_SIZE + ($ - $$) ; MODB_TAIL's shape BY HAND: `.modu`
    times MODC_BSS db 0         ; vfollows the core, so the image's length is
%endif                          ; both halves and not this section's own $$.
                                ; The settings core's claim is MODC_SIZE, so
                                ; cpc_buf is inside it on that load too
                                ; (SPEC.md 2.8.7), though the read stops short
modc_end:
MODU_SIZE equ modc_end - $$     ; ...the panel behind it...
%ifdef MODC_KEEP                ; ...and CTRL.DRV's MOD_H_SCR, on the disk:
MODC_SCR equ MODC_BSS           ; its whole bss tail, for both rows
%else
MODC_SCR equ 0
%endif
MODC_SIZE equ MODS_SIZE + MODU_SIZE ; ...and the WHOLE image: align=1 on both
                                ; ends of `.modu`, so there is no pad between

section .modf
%ifndef OS88_ASSOC
modf_scr:   db 0                ; FORMAT.DRV's scratch tail where it has no
%endif                          ; ascw (SPEC.md 2.8.3.4.1): one zero, so a
                                ; dropped image is KEPT
modf_end:
MODF_SIZE equ modf_end - $$

section .modl                   ; (kern_mega's KSEG helpers are compress.inc's,
                                ; BELOW the scratch tail: a kept image's drop
                                ; zeroes everything from cmz_ovl on, SPEC.md
                                ; 2.8.3.3)
modl_end:
MODL_SIZE equ modl_end - $$

%ifdef KERN_BIG
section .modhb
modhb_end:
MODH_BSS equ modhb_end - $$
section .modh
    MODB_TAIL MODH_IMG, MODH_BSS
modh_end:
MODH_SIZE equ modh_end - $$
%endif

%ifdef FCP_MOD
section .modpb
modpb_end:
MODP_BSS equ modpb_end - $$
section .modp
    MODB_TAIL MODP_IMG, MODP_BSS
modp_end:
MODP_SIZE equ modp_end - $$
%endif

%ifdef FDLG_MOD
section .moddb
moddb_end:
MODD_BSS equ moddb_end - $$
section .modd
    MODB_TAIL MODD_IMG, MODD_BSS
modd_end:
MODD_SIZE equ modd_end - $$
%endif

section .modqb
modqb_end:
MODQ_BSS equ modqb_end - $$
section .modq
    MODB_TAIL MODQ_IMG, MODQ_BSS
modq_end:
MODQ_SIZE equ modq_end - $$
%if MODQ_SIZE > MOD_MAX_KB*1024
%error "the keyboard module is over MOD_MAX_KB"
%endif
%ifdef KERN_BIG
section .modvb
modvb_end:
MODV_BSS equ modvb_end - $$
section .modv
    MODB_TAIL MODV_IMG, MODV_BSS
modv_end:
MODV_SIZE equ modv_end - $$
%if MODV_SIZE > MOD_MAX_KB*1024
%error "CPWIDE.DRV is over MOD_MAX_KB - mod_need would refuse it at run time"
%endif
%if CPD_ROWS + DRV_MAX > CPW_W_PAGE + CPW_W_PAGEN
  %error "cpwide: the Drivers page's rows outgrew the page's working bytes"
%endif
section .modgb
modgb_end:
MODG_BSS equ modgb_end - $$
section .modg
    align 16, db 0              ; the bss on a PARAGRAPH: a packed file (every
    MODB_TAIL MODG_IMG, MODG_BSS ; built-in .WAL) expands only to one (lz
modg_end:                       ; wants DI = 0, diskw.inc; cpwide.inc's rule)
MODG_SIZE equ modg_end - $$
%if MODG_SIZE > 8192
%error "WALL.DRV is over its 8KB budget, image and bss (SPEC.md 136.10)"
%endif
%endif

; ...and each of them has to fit the claim mod_need makes for it. MOD_MAX_KB
; (mod.inc) is a RUN-TIME test - a module over it is refused cleanly, the
; feature simply does not open - so nothing would say a word at build time
; about an image that has grown past the only claim there is to put it in.
; This is where that gets said, while the number is still a constant.
%if MODC_SIZE > MOD_MAX_KB*1024
%error "the ctrl module is over MOD_MAX_KB - mod_need would refuse it at run time"
%endif
%if MODF_SIZE > MOD_MAX_KB*1024
%error "the format module is over MOD_MAX_KB - mod_need would refuse it at run time"
%endif
%if MODL_SIZE > MOD_MAX_KB*1024
%error "the clone module is over MOD_MAX_KB - mod_need would refuse it at run time"
%endif
%ifdef KERN_BIG
 %if MODH_SIZE > MOD_MAX_KB*1024
%error "the hibernate module is over MOD_MAX_KB - mod_need would refuse it at run time"
 %endif
%endif
%ifdef FCP_MOD
 %if MODP_SIZE > MOD_MAX_KB*1024
%error "the Cut/Copy/Paste module is over MOD_MAX_KB - mod_need would refuse it at run time"
 %endif
%endif
%ifdef FDLG_MOD
 %if MODD_SIZE > MOD_MAX_KB*1024
%error "the file dialog module is over MOD_MAX_KB - mod_need would refuse it at run time"
 %endif
%endif

; --- the split table, which is HOST-SIDE ONLY --------------------------------
; os88mod.py has to know where each module starts and how long it is, and the
; only thing that can answer without a second opinion is this assembly. So it
; says so, in a trailer: the file's last two bytes are the magic and the two
; before them point back at the table. The whole of it - modules and trailer -
; is stripped from kernel.bin, so not one byte of this reaches a machine.
;
; The alternative was assembling the kernel a second time under -DKERNSIZE and
; parsing the `ks:` line, which is what tools/kernsize.py does. It works and it
; costs an assembly; this costs 18 bytes of a file that is about to be cut up.
section .modmap
mod_map:
    db 'O8MM'
    db MOD_NIMG + MOD_NFSCK     ; rows below - IMAGES, so MOD_SETS (CTRL.DRV's
                                ; own first bytes, SPEC.md 2.8.7) is not one
    db 0
    dd MODC_START, MODC_SIZE
    dw CP_NENT                  ; ...and each row the KERNEL's entry count
                                ; DWORDS: a file offset past 64KB is the
                                ; ordinary case here, the kernel being ~100KB
                                ; before a module is added, and a `dw` of it
                                ; assembles as a silent truncation under any
                                ; flags but this tree's -w+error
    dd MODF_START, MODF_SIZE
    dw FM_NENT
    dd MODL_START, MODL_SIZE
    dw CLO_NENT
%ifdef KERN_BIG
    dd MODH_START, MODH_SIZE    ; ...and kern_big's fourth: hibernate (87)
    dw HB_NENT
%else
    dd MODP_START, MODP_SIZE    ; ...or kern_small's fourth (SPEC.md 22.3)
    dw FCP_NENT
    dd MODD_START, MODD_SIZE    ; ...and its fifth (SPEC.md 38.0)
    dw FD_NENT
%endif
%ifdef DOCK_OPT
    dd MODK_START, MODK_SIZE    ; optional advanced Dock (kern_big)
    dw DK_NENT
%endif
%ifdef KERN_BIG
    dd MODX_START, MODX_SIZE    ; the extended desktop (SPEC.md 39.19.6)
    dw EXT_NENT
    dd MODW_START, MODW_SIZE    ; the Windows theme's chrome (SPEC.md 76.14)
    dw WN_NENT
    dd MODJ_START, MODJ_SIZE    ; the desk layer (SPEC.md 11.103.10)
    dw DKD_NENT
    dd MODN_START, MODN_SIZE    ; the Sticky Apps menu (SPEC.md 110.12)
    dw SMN_NENT
%endif
    dd MODSER_START, SER_IMAGE_SIZE
    dw SER_NENT
    dd MODQ_START, MODQ_SIZE
    dw KL_NENT
%ifdef KERN_BIG
    dd MODV_START, MODV_SIZE    ; the wide Control Panel (SPEC.md 135.2)
    dw CPW_NENT
    dd MODG_START, MODG_SIZE    ; the desktop wallpaper (SPEC.md 136)
    dw WL_NENT
%endif
%ifdef OS88_FSCKIMG
    dd MODFS_START, MODFS_SIZE  ; FSCHECK.DRV, LAST: the package loads it, so
    dw FSK_NENT                 ; its id is past every mod_tab row's (118.14.1)
%endif
    dd MODMAP_START             ; ...where the table began, and
    dw 0x384F                   ; the last two bytes of the file
modmap_end:
MODMAP_SIZE equ modmap_end - $$

; What the Task Manager's RAM view reports (SPEC.md 28), in KB rounded up:
; the whole kernel, buffers and stacks included, because since SPEC.md 2 that
; is one contiguous span and there is nothing of the kernel outside it.
KERN_KB    equ (KERN_SIZE + 1023) / 1024

; --- osapi_sys_kb's five footprint terms, in BYTES (SPEC.md 20.9) ------------
; One per row of the memory view, and every one of them a span this ladder
; actually declares. They are here rather than in memory.inc because they are
; ladder arithmetic and KLOW_SIZE is not known until the foot of this file;
; the block's FIELD OFFSETS stay with the routine that fills it (SPEC.md 4).
;
; SKB_IMG IS THE ONLY ONE THAT IS "THE REST", and unlike the residual it
; replaces it is the honest name for what it holds: the image, `.bss`, the
; cold segment (SPEC.md 2.6), the planar decoder's rung (39.22) and the
; kernel's own TABLES in `.lowbss` - the glyph table, the row table, the pair
; tables, the claim map, the event ring, the menu bar, the built-in state
; pools and the rung's own padding. Every one of those is `.bss`-class data
; that sits in LOW_SEG to buy back KERN_CODE_MAX and for no other reason
; (docs/KERNEL-MEMORY.md, "Moving data out of the segment"), so `Code+data`
; was always its label - it just used to be billed to `Disk bufs`, which read
; 6 KB for 3.5 KB of buffer.
;
; ...AND THE MOUNT'S OWN WINDOW IS INSIDE IT NOW, WHICH IS WHY THERE ARE FOUR
; TERMS AND NOT FIVE. SKB_DSK was DSK_WIN_BYTES - the three mount-owned
; buffers of SPEC.md 2.1.2 - and two changes emptied it: 25.9 took the icon
; bodies to one machine-wide store, and docs/plans/LISTING-HOME-PLAN.md 13
; took the entries and their reference index into the store the CALLER
; supplies. What is left is `dsk_secbuf`, 512 bytes of int 13h scratch, and
; half a kilobyte cannot be a row here: under the cumulative rounding below
; it read `-` on kern_big and 1 KB on kern_small - THE SAME BUFFER, reported
; as two different sizes, because a half-kilobyte part is decided by where
; the running boundary happens to fall. A row that reports the arithmetic
; rather than the machine is not a row, so the 512 bytes accumulate into
; SKB_IMG with the rest of `.lowbss`, which is the class they were always in.
; The guard below still checks the window is only that sector buffer - what
; went away is the ROW, not the fact.
SKB_FAT    equ FAT_PARA * 16              ; the mount-time FAT snapshot (18.8)
SKB_STK    equ SCH_STK_TOTAL              ; the background slices
SKB_STK0   equ STK0_SIZE                  ; ...and task 0's
SKB_IMG    equ KERN_SIZE - SKB_FAT - SKB_STK - SKB_STK0

; --- ...and in KB, rounded CUMULATIVELY so that they still sum --------------
; Every rung is a whole number of 512-byte sectors, so half of them are an odd
; half-kilobyte: SKB_FAT is 4.5 KB on kern_big and SKB_STK 2.75, and parts
; rounded one at a time gain kilobytes against a total that rounds once. The
; old answer was a residual to dump the error in, which is how a row came to
; be 2,944 bytes out with nothing bounding it.
;
; So nothing is rounded per part. Each running BOUNDARY is rounded to the
; nearest kilobyte and each part is the DIFFERENCE of two rounded boundaries,
; which telescopes: the parts sum to SK_R of the last boundary whatever they
; are individually. That boundary is KERN_SIZE, a multiple of 512, where
; nearest and up agree - so the sum is KERN_KB exactly, and no part is a whole
; kilobyte from its true size because each boundary moves by at most half of
; one. Guard 7 proves both.
;
; SKB_IMG IS ACCUMULATED LAST, AND THAT IS THE WHOLE OF THE ORDERING RULE.
; The other three are fixed facts about the build - SCH_PARTITION's slices,
; STK0_SIZE, DSK_FAT_SECS sectors - each a constant of its own configuration
; and none of them a remainder of anything. Put the image first and they
; become one: its half-kilobyte lands in the running total, so every boundary
; after it moves with the build and a buffer that never changed size rounds
; one way on one configuration and the other way on the next. Last, the image
; takes the build's own remainder, which is the one row it belongs to -
; SKB_IMG is the only term here that moves at all.
;
; THAT LAST SENTENCE IS NOT HYPOTHETICAL AND IT IS WHAT RETIRED SKB_DSK: 512
; bytes of sector buffer read `-` on kern_big and 1 KB on kern_small, from
; the same ladder and the same buffer. A part this small is the rounding's
; answer and not the machine's, which is the whole argument for folding it
; into the term that is a remainder anyway.
;
; What is left is the tie the ladder genuinely cannot break: on kern_big the
; FAT window is 4.5 KB and the stacks 3.25, and which way each falls is
; decided by the running boundary rather than by a rule about buffers.
%define SK_R(b)  (((b) + 512) / 1024)     ; bytes -> KB, nearest, ties up
SK_CUM1    equ SKB_STK
SK_CUM2    equ SK_CUM1 + SKB_STK0
SK_CUM3    equ SK_CUM2 + SKB_FAT
SK_CUM4    equ SK_CUM3 + SKB_IMG          ; == KERN_SIZE, by construction
SK_STK_KB  equ SK_R(SK_CUM1)
SK_STK0_KB equ SK_R(SK_CUM2) - SK_R(SK_CUM1)
SK_FAT_KB  equ SK_R(SK_CUM3) - SK_R(SK_CUM2)
SK_IMG_KB  equ SK_R(SK_CUM4) - SK_R(SK_CUM3)

; SK_BUF, the part of the kernel that is scratch rather than program - and the
; BAND SPEC.md 28's map draws over the kernel's own gray. It is the three
; terms above telescoping to their own last boundary, so it is the two buffer
; ROWS added up and cannot disagree with them: 8 KB on kern_big and 2 on
; kern_small, and no knob moves either.
;
; It follows the ROWS and not the FAT+LOW rungs, which is a change: the rungs
; are bigger, and what is in them and not in a row is the tables the list
; bills to Code+data - and, since SKB_DSK was retired, `dsk_secbuf` with
; them. Drawn the old way the band would claim territory no row under it
; admits to, and a legend square keying a row to a band it is not in is worse
; than no square at all (SPEC.md 28).
KBUF_KB    equ SK_R(SK_CUM3)
%if KERN_KB > 255 || SK_FAT_KB > 255 || SK_STK_KB > 255 || SK_STK0_KB > 255 || KBUF_KB > 255
  %error "osapi_sys_kb_x (memory.inc) loads SK_FAT/STK/STK0/BUF into AL alone, AH being the image row's high byte: every one must stay under 256 KB"
%endif
; ...and what a machine with NO VGA gives back, taken off SK_KERN and SK_IMG
; together so the parts go on summing (SPEC.md 39.22). Derived from the same
; rounding as the rows rather than written out as a KB constant of its own:
; VGABUF_PARA is only guaranteed to be a multiple of 32 PARAGRAPHS, so a rung
; of 1.5 KB would move the boundary by one kilobyte and a hand-rounded 2 would
; make the column stop totalling on mono alone. It comes off the LAST boundary
; because that is the one the rung is inside - it is part of SKB_IMG.
SK_VGAB_KB equ SK_R(SK_CUM4) - SK_R(SK_CUM4 - VGABUF_PARA * 16)
; ...and what a machine whose `.cold` the ROM adopted gives back: the cold
; rung, from the same boundary for the same reason (docs/plans/ROM-PLAN.md
; 3.4.2). On VGA the decoder's buffers move into it, so the `.vgabuf` rung is
; what stays reserved - the two subtractions are independent.
SK_COLD_KB equ SK_R(SK_CUM4) - SK_R(SK_CUM4 - COLD_PARA * 16)
%ifdef COLD_SLIDE
; ...and what a machine with NEITHER a VGA NOR an EGA gives back: the VGA rung
; and `.vgabuf`, from the same boundary, to mem_floor_ax's answer for it with
; `.cold` slid down (MOVABLE-COLD-PLAN 2)
MONO_FLOOR equ ((VGA_RAM + COLD_PARA + 31) / 32) * 32
SK_MONO_KB equ SK_R(SK_CUM4) - SK_R(SK_CUM4 - (KERN_END - MONO_FLOOR) * 16)
%endif
%ifdef KERN_MEGA                ; kern_mega gives back `.cold`'s and `.mega`'s
SK_HIK_KB  equ SK_R(SK_CUM4) - SK_R(SK_CUM4 - (COLD_PARA + MEGA_PARA) * 16)
SK_MEGA_KB equ SK_R(SK_CUM4) - SK_R(SK_CUM4 - MEGA_PARA * 16) ; rungs when they
%endif                          ; run above 1MB, and `.mega`'s alone when it
                                ; refused protected mode (mega.inc)

; --- the size report, for tools/kernsize.py (docs/KERNEL-MEMORY.md) ----------
; Every figure in the ladder, published in one line, so that measuring the
; kernel is a command rather than a bisect. It is a knob and not an
; unconditional %warning because -w+error is deliberately strict here: relax
; the `user` class for every build and a %warning somebody adds as a real
; alarm stops failing. `make` runs it with -DKERNSIZE -w-error=user, which
; changes not one byte of the code being measured.
;
; %assign is what makes this work: it defines a single-line macro that
; expands to the EVALUATED number, and %warning macro-expands its argument.
; The line is tagged `ks:` and not `KERNSIZE` for the same reason: -D defines
; that name as the empty string, so %warning expanded the tag to nothing.
%ifdef KERNSIZE
  %assign KS_TEXT   KTEXT_SIZE
  %assign KS_BSS    KBSS_SIZE
  %assign KS_COLD   COLD_SIZE
  %assign KS_LOW    KLOW_SIZE
  %assign KS_VGAB   KVGABUF_SIZE
  %assign KS_OVL   OVL_SIZE    ; the window half (SPEC.md 2.5.3)
  %assign KS_BOOT2  BOOT2_SIZE   ; THE WHOLE BLOB (SPEC.md 2.9.14): the
                                 ; loader, splash.inc and the overlay's blob
                                 ; half. Not a rung anybody spends into - it
                                 ; is padded to BOOT2_PAD and given back at
                                 ; spl_finish - but it has a ceiling, and the
                                 ; per-module table reads splash.inc's bytes
                                 ; out of it
  %assign KS_STK0   STK0_SIZE
  %assign KS_IMGP   KIMG_PARA
  %assign KS_COLDP  COLD_PARA
  %assign KS_FATP   FAT_PARA
  %assign KS_LOWP   LOW_PARA
  %assign KS_VGABP  VGABUF_PARA
 %ifdef LADDER_PACK              ; ...and ONE rung over LOW_SEG where the top
  %assign KS_TOPP   KERN_END - LOW_SEG ; is packed (MOVABLE-COLD-PLAN 5)
 %else
  %assign KS_TOPP   0
 %endif
 %ifdef COLD_SLIDE                ; ...and the VGA rung in it (2)
  %assign KS_VGA    VGA_SIZE
  %assign KS_VGARS  VGA_RAM
 %else
  %assign KS_VGA    0
  %assign KS_VGARS  0
 %endif
  %assign KS_SIZE   KERN_SIZE
  %assign KS_BUDGET KERN_BUDGET
  %assign KS_GRACE  KERN_GRACE
  %assign KS_CODEM  KERN_CODE_MAX
  %assign KS_END    KERN_END
  %assign KS_KSEG   KERNEL_SEG
  %assign KS_COLDS  COLD_RAM     ; the four bases themselves, so the report
  %assign KS_FATS   FAT_SEG      ; prints the ladder the kernel HAS rather
  %assign KS_LOWS   LOW_SEG      ; than re-deriving one order of it in
  %assign KS_VGAS   VGABUF_RAM   ; Python (ROM_COLD reorders it)
  %assign KS_BLOB   BLOB_SEG_AT  ; where the boot sectors put the blob
 %ifdef KERN_MEGA                ; (kern_mega's guard 5 is its own arm)
  %assign KS_MINRAM MEGA_BOOT_KB
 %else
  %assign KS_MINRAM MIN_RAM_KB   ; ...and guard 5's ceiling, because a report
 %endif
  %assign KS_BOOTMX KS_MINRAM*1024 - BOOT_SECT - BOOT_STACK - KERNEL_SEG*16 - BLOB_LIFT*16 - BOOT2_PAD
                                 ; (the LIFT counted, as guard 5 counts it:
                                 ; the KERN_SIZE that puts the blob's end at
                                 ; the ceiling, BOOT3-PLAN wave 0)
                                 ; that names one guard teaches everybody to
                                 ; steer by it, and for a while the one it
                                 ; named was the looser of the two
  %assign KS_BLIFT  BLOB_LIFT    ; ...and the third boot-only home (SPEC.md
  %assign KS_B3     B3_EXT       ; 2.9.15): its size, segment and scratch, and
  %assign KS_B3M    B3M_SIZE     ; (B3_EXT counts `.boot3m`, wave 5's image,
                                 ; which is also printed alone)
  %assign KS_B3RAM  B3_RAM       ; the blob's nobits floor, which is what a
  %assign KS_B3RES  B3_RES       ; 128KB machine's boot arena is measured
                                 ; from (kernsize's boot3 and boot lines)
  %assign KS_B2RES  BOOT2_PAD    ; (mem_init_x's floor: the blob alone on
                                 ; every kernel since BOOT3-PLAN wave 2 took
                                 ; ovc_buf from past it into `.boot3b`)
  %warning ksb: boot3=KS_B3 b3m=KS_B3M b3ram=KS_B3RAM b3res=KS_B3RES b2res=KS_B2RES blift=KS_BLIFT
  %warning ks: text=KS_TEXT bss=KS_BSS cold=KS_COLD lowbss=KS_LOW vgabuf=KS_VGAB ovl=KS_OVL boot2=KS_BOOT2 stk0=KS_STK0 imgpara=KS_IMGP coldpara=KS_COLDP fatpara=KS_FATP lowpara=KS_LOWP vgabufpara=KS_VGABP ksize=KS_SIZE budget=KS_BUDGET codemax=KS_CODEM kend=KS_END kseg=KS_KSEG colds=KS_COLDS fats=KS_FATS lows=KS_LOWS vgas=KS_VGAS blobseg=KS_BLOB minramkb=KS_MINRAM bootmax=KS_BOOTMX grace=KS_GRACE toppara=KS_TOPP vga=KS_VGA vgars=KS_VGARS
  %ifdef KERN_MEGA              ; ...and kern_mega's own rung, on a line of
    %assign KS_MEGA  MEGA_SIZE  ; its own (tools/kernsize.py's `mega`
    %assign KS_MSCR  MEGA_SCR_OFF + MPS_SIZE - MEGA_SIZE ; variant): `.mega`,
    %assign KS_MEGAP MEGA_PARA  ; the park's scratch on its tail, the rung
    %assign KS_MEGAS MEGA_RAM   ; and its base (KERN-MEGA-PLAN 14.45)
    %assign KS_MRES  MEGA_RESIDENT ; ...and what guard 1 holds it to
    %warning ksm: mega=KS_MEGA mscr=KS_MSCR megapara=KS_MEGAP megas=KS_MEGAS mres=KS_MRES
  %endif
%endif

; 1. KERN_BUDGET - the FOOTPRINT. The whole kernel - image, scratch, FAT
;    snapshot, disk buffers and every task stack - is one span starting at
;    KERNEL_SEG, and it fits KERN_BUDGET (100,864 on kern_big, 64,000 on
;    kern_small, and 68,096 on kern_mega against what it keeps in conventional
;    memory after the switch) just above the BIOS data area, with KERN_GRACE over it
;    allowed in branch and integration work. The exact figure is checked by
;    `make budget-check` at an upstream merge or a release; raising a budget
;    is a decision with the owner, not a build fix (docs/KERNEL-MEMORY.md).
;
;    **A KNOB KERNEL IS NOT THE SHIPPED KERNEL, AND KERN_BUDGET DOES NOT
;    BIND IT.** Guard 2 below does, and nothing else does: a build with any
;    knob on it exists to answer a question about a machine, it is not what
;    anybody boots, and the RAM it takes is a fact about that session rather
;    than about the product. `-DKERN_KNOB` is how it knows - the Makefile
;    passes it whenever $(KNOBS) holds anything but KERN_SMALL, KERN_EMU or
;    KERN_MEGA (and the package-only knobs), each a configuration with a
;    budget of its own that stays bound by it.
;    docs/history/KERN-BUDGET-LEDGER.md has the five knobs that taught this.
;
;    What bounds a knob kernel is guard 2 (one 64KB segment, which nobody can raise) and
;    guard 5 (MIN_RAM_KB, which is about a machine rather than a policy) -
;    and, for a FIELD kernel specifically, tools/fieldsize.py, which reports
;    whether it shares a KIMG_PARA rung with the shipped one so that "bigger"
;    stays known about rather than silent.
;
;    **kern_mega IS BOUND, on what it keeps in conventional memory**
;    (rule 4): MEGA_RESIDENT, KERN_SIZE less the `.cold` and `.mega` rungs
;    that leave for above 1MB at the switch. It was a KERN_KNOB build until
;    kern_mega size pass 1 and skipped this guard entirely; its knob arms
;    (MEGATRAP, MEGADIAG, MEGAFDMASK, PICLOSE and every other knob built
;    with KERN_MEGA=1) still carry KERN_KNOB and still skip it.
%ifndef KERN_KNOB
%ifdef KERN_MEGA
%if MEGA_RESIDENT > KERN_BUDGET + KERN_GRACE
%error "kern_mega too big: what it keeps in conventional memory after the switch is past KERN_BUDGET's branch grace - see docs/KERNEL-MEMORY.md"
%endif
%elif KERN_SIZE > KERN_BUDGET + KERN_GRACE
%error "kernel too big: past KERN_BUDGET's branch grace - see docs/KERNEL-MEMORY.md"
%endif
%endif
; 1b. kern_small's HEAP RUNG - LOCKED (the owner, 2026-11-15). The 128KB
;    machine's heap is 70.5KB: HEAP_SEG at or under 0x0E60 (57.5KB of kernel
;    below it), and the kernel may not grow past that line, with NO branch
;    grace. KERN_BUDGET (64,000) cannot see it - there were 6KB "spare" there
;    while the heap had already lost 512 bytes: OSAPI_MOUSE_REL's ten bytes
;    and OSAPI_KEY_MAP's 34 took .text past a rung that had 3 to spare, the
;    heap base rounded up to 0x0E80, and the read-ahead Paint's launch moves
;    stopped fitting its hole (tests/smallfrag.py's dirwmove/dirwserve, red
;    from 37071f2a until both were taken off kern_small). A knob kernel is
;    exempt, for guard 1's reason.
KERN_SMALL_HEAP_SEG equ 0x0E60  ; 128KB - 70.5KB = 57.5KB = 0x0E60 paragraphs
%ifndef KERN_KNOB
%ifdef KERN_SMALL
%if FERR_NODISK != 1             ; (api_file_path IS xm_copy there, which
 %error "api_file_path is xm_copy on kern_small only while FERR_NODISK is 1"
%endif                          ; answers AX = 1)
%if HEAP_SEG > KERN_SMALL_HEAP_SEG
%error "kern_small's heap rung is LOCKED at 70.5KB on 128KB (HEAP_SEG <= 0x0E60, guard 1b): .text+.bss+.cold grew past it - take the bytes back, do not move the line (the owner, 2026-11-15)"
%endif
%endif
%endif
; 2. KERN_CODE_MAX - the SEGMENT. The kernel's own segment is 64KB like any
;    other, and .text + .bss are both addressed through it, so they have to
;    fit one whether or not the budget above is ever raised. Nobody can raise
;    this one: it is what a 16-bit offset reaches.
%if KTEXT_SIZE + KBSS_SIZE > KERN_CODE_MAX
%error "kernel image + bss overflows KERN_CODE_MAX - one 64KB segment"
%endif
; 2d. THE DECODER'S BUFFER RUNG (SPEC.md 39.22). Two things, and the first is
;    what keeps guard 6 a proof rather than a hope: the mono heap floor is
;    HEAP_SEG - VGABUF_PARA, so unless the rung is a whole number of 32-
;    paragraph steps a mono machine's heap starts unaligned and int 13h
;    answers a straddling transfer with error 09h - "Disk error" on a large
;    save, on mono only. The second is the ordinary one: what is declared has
;    to fit what was reserved.
%ifndef LADDER_PACK             ; (packed, mem_floor_ax rounds the floor up)
%if VGABUF_PARA % 32
%error "VGABUF_PARA must be a multiple of 32 paragraphs or the mono heap floor loses its 512-byte alignment - see guard 6"
%endif
%endif
%if KVGABUF_SIZE > VGABUF_PARA * 16
%error "the planar decoder's buffers overflow VGABUF_PARA - raise it by 32 paragraphs at a time"
%endif
; 3. task 0's stack grows DOWN from STK0_TOP onto the top of .lowbss, and
;    both live in LOW_SEG. STK0_SIZE is the whole of the gap between them,
;    so this proves the constant is actually a stack and not a rounding
;    error - and that a LOW_SEG offset still fits a 16-bit register.
%if STK0_SIZE < 512
%error "STK0_SIZE is too small to be a stack"
%endif
%if KLOW_SIZE + STK0_SIZE > 65536
%error "lowbss + task 0's stack overflows one 64KB segment"
%endif
%ifdef OS88_SHORTCUTS
%if SC_MAX * SC_REC > STK0_BOT
%error "sc_walk tells a shortcut-table offset (below SC_MAX * SC_REC) from a link's record on task 0's stack (above STK0_BOT) by comparing it with SP - the table must end below the stack (SPEC.md 26.10.2)"
%endif
%endif
; 3b. menu_bar is a LITERAL byte count (.bss may not forward-reference), so
;    nothing makes it follow MENU_BARMAX. It gained a cell the day the app
;    name became a pull-down (SPEC.md 12.2); this is what catches the next one.
%if MENU_BARMAX * MB_ENTSZ > 84
%error "menu_bar is too small for MENU_BARMAX cells - raise the resb in menu.inc"
%endif
; 4. the menu save-under (SPEC.md 2.2/12.4) must fit MENU_SAVE_KB. gfx_save
;    costs planes x rows x (byte span + 1); the two clamps in menu.inc bound
;    both factors, and this is where they are checked. The claim itself is
;    menu_save_kb, sized from the RECT ACTUALLY DROPPED - so this is now the
;    ceiling that arithmetic can never exceed rather than the figure claimed,
;    and what it really proves is that menu_save_kb's multiplies stay inside
;    16 bits. The save-under is the ONE kernel buffer outside the budget
;    above, deliberately: it exists only while a menu is down (SPEC.md 50).
%if 4 * (MENU_POPMAX*MENU_ITEM_H + 2) * (MENU_MAXW/8 + 2) > MENU_SAVE_KB*1024
%error "menu save-under can overflow its claim - lower MENU_POPMAX/MENU_MAXW"
%endif
; 6. no int 13h transfer can straddle a 64KB DMA page, which fails with error
;    09h (SPEC.md 2.1.1). A base known only at run time - KERNEL_SEG's boot
;    reads, HEAP_SEG and every claim on it - is 512-byte aligned (a multiple
;    of 32 paragraphs), the one way to rule it out for a sector at any
;    address. The two FIXED windows, the FAT snapshot and dsk_secbuf, are
;    proved directly instead: each lies inside one page (see KIMG_PARA above,
;    kernel size pass 19). If the image ever grows far enough to push one
;    across 0x10000, round FAT_SEG up to the page rather than the image to 512.
%if KERNEL_SEG % 32
%error "KERNEL_SEG is not 512-byte aligned - the boot reads land on it"
%endif
%if (FAT_SEG * 16) >> 16 != (FAT_SEG * 16 + FAT_PARA * 16 - 1) >> 16
%error "the FAT window straddles a 64KB DMA page - see KIMG_PARA (SPEC.md 2.1.1)"
%endif
%if (LOW_SEG * 16) >> 16 != (LOW_SEG * 16 + DSK_WIN_BYTES - 1) >> 16
%error "dsk_secbuf straddles a 64KB DMA page - see KIMG_PARA (SPEC.md 2.1.1)"
%endif
%if HEAP_SEG % 32
%error "the heap base is not 512-byte aligned - see KIMG_PARA"
%endif
; 7. osapi_sys_kb's parts (SPEC.md 20.9) SUM TO THE WHOLE, and none of them
;    is more than a kilobyte from what it really measures. Those are two
;    different properties and a residual only ever had the first: the row
;    labelled `Disk bufs` totalled correctly at 6 KB while the buffers it
;    named were 3,584 bytes, because everything the other rows did not claim
;    was landing in it. The bound is the half of this that could not have
;    been asserted before. That same row is what proved the bound is not the
;    whole story either: 512 bytes is WITHIN a kilobyte of what it measures
;    on both shipped kernels and still reads `-` on one and 1 KB on the
;    other, which is why it was folded into SKB_IMG rather than left here
;    reporting the rounding (SPEC.md 20.9).
;
;    The sum is telescoping and holds by construction, so what this really
;    checks is that KERN_SIZE is still a whole number of kilobytes' worth of
;    512-byte rungs - i.e. that SK_R's round-to-nearest and KERN_KB's round-up
;    still agree on the last boundary. Break the ladder's 512-alignment and
;    the column stops totalling; guard 6 would catch it first, and this says
;    what the second symptom would have been.
%if SK_IMG_KB + SK_STK_KB + SK_STK0_KB + SK_FAT_KB != KERN_KB
%error "osapi_sys_kb's parts no longer sum to KERN_KB - the memory view's column will not total (SPEC.md 20.9)"
%endif
%ifdef KERN_MEGA
%if VGABUF_PARA && KERN_KB > 255
%error "osapi_sys_kb widens vga_skkern from a byte: KERN_KB must be under 256 (vga12.inc)"
%endif
%elif VGABUF_PARA && KERN_KB > 127
%error "osapi_sys_kb widens vga_skkern with cbw: KERN_KB must be under 128 (vga12.inc)"
%endif
%if SK_IMG_KB*1024 - SKB_IMG >= 1024 || SKB_IMG - SK_IMG_KB*1024 >= 1024
%error "sys_kb: the Code+data row is a kilobyte or more from what it measures (SPEC.md 20.9)"
%endif
%if SK_STK_KB*1024 - SKB_STK >= 1024 || SKB_STK - SK_STK_KB*1024 >= 1024
%error "sys_kb: the background-stack term is a kilobyte or more from what it measures (SPEC.md 20.9)"
%endif
%if SK_STK0_KB*1024 - SKB_STK0 >= 1024 || SKB_STK0 - SK_STK0_KB*1024 >= 1024
%error "sys_kb: task 0's stack term is a kilobyte or more from what it measures (SPEC.md 20.9)"
%endif
%if SK_FAT_KB*1024 - SKB_FAT >= 1024 || SKB_FAT - SK_FAT_KB*1024 >= 1024
%error "sys_kb: the FAT snap row is a kilobyte or more from what it measures (SPEC.md 20.9)"
%endif
;    ...and the same for the machine with no VGA, where SK_KERN and SK_IMG are
;    both taken down by SK_VGAB_KB. The subtractions cancel in the sum for any
;    value at all, so what is worth checking is that the one they use is the
;    right rounding of the rung - a hand-written constant here is how a mono
;    column would come to be a kilobyte out with every VGA machine fine.
%if VGABUF_PARA && (SK_VGAB_KB*1024 - VGABUF_PARA*16 >= 1024 || VGABUF_PARA*16 - SK_VGAB_KB*1024 >= 1024)
%error "sys_kb: SK_VGAB_KB is a kilobyte or more from the planar rung it gives back (SPEC.md 39.22)"
%endif
;    THE MOUNT-OWNED WINDOW HAS NO ROW OF ITS OWN ANY MORE, WHICH MAKES THIS
;    GUARD MATTER MORE RATHER THAN LESS. SKB_DSK was a term and `Disk bufs`
;    was a row, and the row's job was to name the window so that it could not
;    drift back into meaning "the rest of .lowbss". Both are gone: what is
;    left of the window is `dsk_secbuf` alone, 512 bytes, and it accumulates
;    into SKB_IMG with the rest of `.lowbss` (see the SKB_ block above).
;    Folding is honest for 512 bytes and dishonest for 3,584, and the ONLY
;    thing standing between the two is this line - with the row gone there is
;    nothing on the screen that would show a fourth buffer arriving, so a
;    window that grew would be billed to `Code+data` in silence.
;
;    IT IS COMPARED AGAINST AN INDEPENDENT RECOMPUTATION, and not against a
;    symbol derived from the same declaration. This read `%if SKB_DSK !=
;    DSK_WIN_BYTES` for the life of the tree while the SKB_ block defined
;    SKB_DSK as `equ DSK_WIN_BYTES` - so it was `X != X` and no edit could
;    make it true. The exact drift it was written for went straight through
;    it: a fourth `resb` between dsk_win_base and dsk_win_end grows
;    DSK_WIN_BYTES, SKB_DSK followed it, and both sides moved together. A
;    guard that cannot fail is not a weak guard, it is an absent one that
;    reads as present. DSK_WIN_BYTES is the DECLARED span (dsk_win_end -
;    dsk_win_base) and `DSK_OVLPAD + 512` is what the window is supposed to
;    hold, written out from the other end.
;    THE 512 IS A LITERAL ON PURPOSE: spelling it as a symbol that also sizes
;    dsk_secbuf puts the same tautology back one level down.
;    WHAT IT CATCHES (each broken on purpose): a fourth buffer inside the
;    window, a resized dsk_secbuf, a buffer moved out of it, and padding
;    inserted between two of them.
;    WHAT IT STILL MISSES, said rather than assumed: a SAME-SIZE substitution
;    - one buffer swapped for another of the same length - which used to
;    leave the row's arithmetic right and its LABEL wrong, and now leaves
;    `Code+data` right and this comment wrong.
;
;    HOW IT GOT TO ONE SECTOR, because the history is what makes the fold
;    defensible: SPEC.md 25.8 pooled the icon bodies on kern_small, 25.9 took
;    them out of the listing on BOTH kernels into one machine-wide store, and
;    docs/plans/LISTING-HOME-PLAN.md 13 took the ENTRIES and their reference
;    index out too - a listing is written into the store its CALLER keeps, a
;    Disk window's own claim or the Standard File dialog's. So the only thing
;    left in `.lowbss` that belongs to the mount is the SECTOR BUFFER.
;    `DSK_OVLPAD` is the one term here that was never about listing anything:
;    it is the boot overlay's landing ground, 0 on every SHIPPED kernel -
;    kern_big, kern_small and kern_emu alike - and non-zero only under
;    `KERN_KNOB`, where a diagnostic has joined `.ovl` and kern_big's
;    region, which the abolished floor listing left fitting to the byte,
;    needs a rung to spill into (kernel/dskwin.inc). Spelling kern_big's arm
;    as a bare 512 made THIS guard fire on a build whose overlay guard had
;    just been satisfied, which reads as the fix not working rather than as a
;    second place holding the same number.
%if DSK_WIN_BYTES != DSK_OVLPAD + 512
%error "sys_kb: the mount's own scratch is no longer one sector (SPEC.md 2.1.2, 20.9, docs/plans/LISTING-HOME-PLAN.md 13). It is dsk_secbuf, plus dsk_ovlpad where the boot overlay needs a floor - the entries and their reference index live in the caller's store and the icon bodies in the machine-wide one. There is no `Disk bufs` row any more: these bytes are billed to `Code+data`, which is honest for one sector and not for a window that has grown, so give it a term and a row again rather than raising this number"
%endif
;
; 6b. ...and so is every claim in it, which is what a package region rides
;     on now that it is a claim rather than a pool slot: mem_claim rounds
;     every size to MEM_GRAN paragraphs (SPEC.md 50.2.1), so every base it
;     hands out is the floor, the top or a claim edge - HEAP_SEG + n*MEM_GRAN
;     paragraphs. If the granule ever stopped being a multiple of 32 an int
;     13h read of a package image could straddle a 64KB DMA boundary and the
;     symptom would be "Disk error" on the LARGE packages only. A finer
;     granule needs SPEC.md 50.2.1's DISK class first, which aligns the base
;     itself rather than inheriting it from the size
%ifndef MEM_ALIGN_CLASS
 %if MEM_GRAN % 32
 %error "a heap claim is not 512-byte aligned - a package image is read into one"
 %endif
%elif MEM_GRAN & (MEM_GRAN - 1)
 %error "MEM_GRAN must be a power of two: the granule mask is `and ax, -MEM_GRAN`"
%endif
; 4b. (retired, SPEC.md 2.9.14) the boot overlay had to EXIST, because an
;    empty `.ovl` sent every blob call OVL_AT bytes into the padding between
;    two sections. The overlay's blob half is part of `.boot2` now, so there is
;    no second section to be empty and no split to land beside.
; 5. the boot sector relocates itself to the TOP OF CONVENTIONAL RAM before
;    it reads a sector, and its stack grows down from there (SPEC.md 2.7), so
;    on any given machine the kernel has to end below both. That address is
;    computed from int 12h and is therefore not a constant this file can
;    check - what it CAN check is the machine we claim to support: at
;    MIN_RAM_KB the sector and its stack occupy the top 2,560 bytes, and
;    everything below that is the kernel's to spend.
;
;    This is a POLICY guard, like guard 1 and unlike guard 2 - which is the
;    whole reason the constant it reads is named for the machine rather than
;    for an address. Both kernels answer to 128KB here, and separately from
;    guard 1, because BOOTING on a machine and RESIDING in one are different
;    questions.
;
;    **A KNOB KERNEL IS EXEMPT, for guard 1's reason and not a new one.** It
;    is not what anybody boots; it exists to answer a question about a machine,
;    and every machine this project tests on has 640KB or could have. That does
;    not make a RAM-constrained test impossible - it makes the test state its
;    own constraint instead of borrowing the shipped kernel's.
%ifndef KERN_KNOB
%ifndef KERN_MEGA
%if BLOB_SEG_AT*16 + BOOT2_PAD > MIN_RAM_KB*1024 - BOOT_SECT - BOOT_STACK
%error "the kernel cannot BOOT on MIN_RAM_KB - see docs/KERNEL-MEMORY.md"
%endif
%endif
%endif
;    **kern_mega's floor is a 1MB machine, and it is guard 5 there.** It is
;    not held to the 128KB line above, and it never was: a 286 with less than
;    1MB has no pool above it to be worth entering protected mode for - kern_big
;    is the kernel for it - and kern_mega is MEANT to grow, its limits being
;    64KB a segment and `.mega` for new code (KERN-MEGA-MEMORY-PLAN, the
;    owner's word). Stage 1 still loads the whole image into CONVENTIONAL
;    memory, so the question is the 1MB machine's 640KB of it, not 1MB's -
;    MEGA_BOOT_KB, which kernsize's `boot` line reads as the ceiling. It binds
;    the knob arms as well (unlike the 128KB line, which is a policy a knob is
;    excused from, this is the only memory the machine HAS below 1MB). What
;    kern_mega really boots in is far less - KERNEL_SEG*16 + KERN_SIZE +
;    BOOT2_PAD + BOOT_SECT + BOOT_STACK, ~139KB at kern_mega size pass 1 -
;    and whether to hold it to a smaller machine (a 256KB IBM 5170) is the
;    owner's (docs/plans/completed/msp1/megabudget.md)
%ifdef KERN_MEGA
%if BLOB_SEG_AT*16 + BOOT2_PAD > MEGA_BOOT_KB*1024 - BOOT_SECT - BOOT_STACK
%error "kern_mega cannot BOOT on its 1MB floor machine's 640KB - see docs/KERNEL-MEMORY.md"
%endif
%endif
; 5a. ...and the blob crosses no 64KB DMA page (BLOB_LIFT's page term,
;    BOOT3-PLAN wave 4): stage 1 would split its read there for nothing
%if (BLOB_SEG_AT*16 >> 16) != ((BLOB_SEG_AT*16 + BOOT2_PAD - 1) >> 16)
%error "stage 2's blob straddles a 64KB DMA page - stage 1 splits its read there (boot.asm's second bound); BLOB_LIFT's page term should have prevented this"
%endif
; 5b. ...and BOOT2_PAD is in that sum because STAGE 2 SITS ON THE HEAP'S FLOOR
;    (SPEC.md 2.9.5), which is the kernel's own last paragraph - LIFTED by
;    BLOB_LIFT on every ROM_COLD kernel (SPEC.md 2.10.3), and derived from
;    `.boot3` where there is one (2.9.15.3). The sum is the blob's own end,
;    BLOB_SEG_AT*16 + BOOT2_PAD, on every kernel: it was KERNEL_SEG*16 +
;    KERN_SIZE + BOOT2_PAD, which is HEAP_SEG's and missed the lift's 1,536
;    bytes (BR-154 / boot-18 of the 2026-11-08 review, BOOT3-PLAN wave 0). It is given
;    back at spl_finish and the arena is compacted onto it, so it is not
;    footprint in KERN_BUDGET's sense - but it IS occupied at the same moment
;    the boot sector and its stack are, which is exactly what guard 5 asks
;    about. docs/plans/completed/SETTINGS-COST.md 7.2 is the same shape: a transient the
;    minimum machine still has to be able to hold.
;
; 5c. RETIRED, BECAUSE STAGE 1 NOW ASKS THE QUESTION ITSELF (SPEC.md 2.7.1).
;    It asserted that the blob fits under stage 1's refusal - that a machine
;    stage 1 ACCEPTED has room for stage 2 at HEAP_SEG, or the copy runs off
;    the end of RAM and the symptom is a boot that stops with a half-drawn
;    splash. Stage 1's bound was
;
;      int12h_paragraphs >= KERNEL_SEG + KERNEL_SECTORS*32 + BOOT_STACK/16
;                                      + RELOC_ADJ
;
;    which mentions neither HEAP_SEG nor the blob, so the two had to be
;    reconciled here. That is what made this a real check, and it is also what
;    made it 31KB looser than it needed to be: RELOC_ADJ is stage 1's own
;    addressing offset, not a reservation, and carrying it in the bound
;    refused machines the kernel fits on.
;
;    Stage 1 is now told HEAP_PARA and tests
;
;      int12h_paragraphs >= HEAP_PARA
;                            + ceil((2*BOOT2_PAD + BOOT_SECT + BOOT_STACK
;                                    - B2_TAIL) / 16)
;
;    whose first two terms ARE the left-hand side of this guard, so the guard
;    can only ever pass. An assertion that cannot fail is worse than no
;    assertion: it reads like cover. (The second BOOT2_PAD is stage 2's copy
;    surviving itself - SPEC.md 2.7.1 - which is the part this guard never
;    asked about and the old bound met by accident.)
;
;    THE WORRY IN ITS LAST PARAGRAPH IS THE ONE THING GENUINELY FIXED HERE.
;    It said the slack could be spent by `.lowbss` growing, "the one rung the
;    file does not carry and stage 1 therefore cannot see" - and stage 1 could
;    not, because KERNEL_SECTORS is a FILE size and `.lowbss` is nobits.
;    HEAP_PARA is the ladder's top, so that rung is now in the number stage 1
;    compares against, exactly and by construction.
;
;    What replaces it is a HOST-SIDE row, because what can still go wrong is
;    not arithmetic this file can do: the injected HEAP_PARA going stale
;    against the kernel actually on the disk, or being measured with the wrong
;    knobs (the bug $(BOOTHEAP_DEFS) in the Makefile carries $(VIDDEF) for).
;    Nothing inside this assembly can see the sector's immediate.
;    tests/unit/t_bootfloor.py reads it back out of the built sector and
;    compares it against this ladder.

; =============================================================================
; NOTHING MAY LAND BELOW A SECTION'S OWN END LABEL (SPEC.md 15.1.2).
;
; Every *_SIZE above is `<section>_end - $$`, so a byte emitted into that
; section AFTER its end label is a real byte of the image that the constant
; does not count. That is not a build error anywhere else in this tree:
; `-f bin` places it, `.bss` is `nobits vfollows=.text` so nothing is aliased,
; and os88ovlchk walks SECTIONS and cannot see a same-section, wrong-side-of-
; the-label byte. What under-reports instead is the arithmetic - KTEXT_SIZE,
; KIMG_PARA (the FAT snapshot base), COLD_START, KERN_SIZE, the KERN_CODE_MAX
; guard and SPEC.md 57.6's published kbld_text/kbld_cold - and for `.modc`,
; `.modf` and `.modl` the consequence is worse than arithmetic: os88mod.py cuts
; the module file at <sec>_end, so a byte below it is CUT OFF THE MODULE and a
; call into it lands in unclaimed heap.
;
; Found during kernel size pass 2, where a transform appended a shared epilogue
; ladder to the foot of this file: 9 bytes in `.text` and 9 in `.cold` that
; every size constant missed, with 434 bytes of slack standing between that and
; `.cold` being laid over the tail of `.bss`. Costs nothing: each %if is
; assembly-time and emits no code.
;
; THIS BLOCK MUST STAY THE LAST THING IN THE FILE, and that is a real limit
; rather than tidiness: a `%if` measures the section where it SITS, so anything
; emitted BELOW here is past the check as well as past the label and is not
; seen at all. Measured, batch 7: the same ladder appended after this block
; assembles clean, `stkbalance` stays green at 0 findings, and `.text` and
; `.cold` under-report by 9 and 18 bytes with nothing said. Appended ABOVE it,
; both errors below fire by name. So: add a new section's rung to the list -
; never a line of anything else after the last %endif.
;
; TWENTY LABELS AND NOT TWO. The `.text`/`.cold` pair is where the defect was
; actually found, and it is the cheap half; `.modc` is the one that decides
; the shape of this block, because the same mis-placement there is machine-
; breaking rather than merely under-reported - and a `.modc` ladder is one
; command line away, the section prefix already being in the transform's list.
; =============================================================================
section .text
%if ($ - $$) != KTEXT_SIZE
  %error "something landed in .text below kernel_text_end - KTEXT_SIZE, KIMG_PARA, COLD_START, the KERN_CODE_MAX guard and kbld_text all under-report it"
%endif
section .lowbss
%if ($ - $$) != KLOW_SIZE
  %error "something landed in .lowbss below kernel_low_end - KLOW_SIZE and LOW_PARA under-report it"
%endif
%if (STK0_BOT % 2) || (STK0_TOP % 2) || (STK0_SIZE % 2)
  %error "task 0's stack must be WORD-aligned (STK0_BOT, STK0_TOP and STK0_SIZE all even): the UI task pushes words there and a word canary is seeded at STK0_BOT. The pad before kernel_low_end is what keeps it so - do not delete it"
%endif
section .vgabuf
%if ($ - $$) != KVGABUF_SIZE
  %error "something landed in .vgabuf below kernel_vgabuf_end - KVGABUF_SIZE under-reports it"
%endif
section .bss
%if ($ - $$) != KBSS_SIZE
  %error "something landed in .bss below kernel_bss_end - KBSS_SIZE and COLD_START under-report it"
%endif
section .boot2
%if ($ - $$) != BOOT2_SIZE
  %error "something landed in .boot2 below boot2_end - BOOT2_SIZE under-reports it and the blob guard is blind to it"
%endif
section .cold
%if ($ - $$) != COLD_SIZE
  %error "something landed in .cold below cold_end - COLD_SIZE, COLD_PARA and kbld_cold under-report it"
%endif
%ifdef KERN_MEGA
section .mega
%if ($ - $$) != MEGA_ALL
  %error "something landed in .mega below mega_end - MEGA_ALL and MEGA_PARA under-report it"
%endif
%endif
section .ovl
%if ($ - $$) != OVL_SIZE
  %error "something landed in .ovl below ovl_end - OVL_SIZE under-reports it and MODC_START with it"
%endif
section .modc
%if ($ - $$) != MODS_SIZE
  %error "something landed in .modc below mods_end - MOD_SETS would read the settings core short of it and a call into it lands in unclaimed heap"
%endif
section .modu
%if ($ - $$) != MODU_SIZE
  %error "something landed in .modu below modc_end - os88mod.py would CUT CTRL.DRV short of it and a call into it lands in unclaimed heap"
%endif
section .modf
%if ($ - $$) != MODF_SIZE
  %error "something landed in .modf below modf_end - os88mod.py would CUT the format module short of it"
%endif
%ifdef FCP_MOD
section .modp
%if ($ - $$) != MODP_SIZE
  %error "something landed in .modp below modp_end - os88mod.py would CUT the Cut/Copy/Paste module short of it"
%endif
%endif
%ifdef FDLG_MOD
section .modd
%if ($ - $$) != MODD_SIZE
  %error "something landed in .modd below modd_end - os88mod.py would CUT the file dialog module short of it"
%endif
%endif
section .modl
%if ($ - $$) != MODL_SIZE
  %error "something landed in .modl below modl_end - os88mod.py would CUT the clone module short of it"
%endif
%ifdef KERN_BIG
section .modh
%if ($ - $$) != MODH_SIZE
  %error "something landed in .modh below modh_end - os88mod.py would CUT the hibernate module short of it"
%endif
%endif
%ifdef DOCK_OPT
section .modk
%if $ != modk_end
  %error "something landed in .modk after modk_end"
%endif
section .modw
%if $ != modw_end
  %error "something landed in .modw after modw_end"
%endif
section .modj
%if $ != modj_end
  %error "something landed in .modj after modj_end"
%endif
section .modn
%if $ != modn_end
  %error "something landed in .modn after modn_end"
%endif
%endif
section .modmap
%if ($ - $$) != MODMAP_SIZE
  %error "something landed in .modmap below modmap_end - the split trailer is no longer the last two bytes of the file"
%endif
section .text
