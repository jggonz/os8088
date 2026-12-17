; =============================================================================
; kernel/mega.inc - kern_mega's protected mode (docs/plans/KERN-MEGA-PLAN.md)
;
; kern_big boots in real mode exactly as it does on every other machine, and
; at the end of kmain, with the desktop painted and before task 0 becomes the
; UI task, mega_enter switches the CPU into 286 PROTECTED MODE and leaves it
; there. This file is that switch and everything protected mode needs that
; real mode got from the ROM. It began as wave M1 of KERN-MEGA-PLAN 10.
;
; THE MAP (KERN-MEGA-PLAN 3, cut back by KERN-MEGA-MEMORY-PLAN MC7.4):
;
;   GDT entry i, for every i from 8 up to `.cold`'s own (MEGA_GDT_ID - 1), is
;   DATA with base i x 128 and a 64KB limit, so selector N is segment N for
;   every segment the kernel itself loads below COLD_SEG - LOW_SEG, the FAT
;   window, 0x0040. Past it are the per-use scratches (MEGA_SEL_K0 ...).
;
;   The EXCEPTIONS are the kernel's two code segments: entry 12 is KERNEL_SEG
;   (0x0060) as READABLE CODE, because every package far-calls 0x0060:cell,
;   and entry COLD_SEG/8 is `.cold` as code. Entries 1-7 have bases inside the
;   IVT, which nothing loads as a segment, so they carry the kernel's own
;   selectors (MEGA_SEL_*).
;
;   The LDT sits on the GDT's base and its entries from MEGA_LDT_FREE0 are an
;   allocator (mega_ldt_alloc): every claim, region, image, frame buffer and
;   ROM is an LDT selector, an image's a code/data PAIR with data = code + 8.
;   The block under this header is the detail.
;
; The tables and the IDT are one block, at the top of extended memory or, on
; a machine too small for that, in a conventional claim (the block below this
; header). kern_mega owns the memory above 1MB, which is why xm_sniff keeps
; XMEM.DRV out on this build.
;
; THE ROM (KERN-MEGA-PLAN 2.2). A 286 cannot leave protected mode except by
; resetting the CPU, so nothing on a per-event path may go through the BIOS:
;
;   * IRQ0's ROM half (the tick at 40:6C, the floppy motor-off count and the
;     EOI) is mega_t08, and sch_isr reaches it through the [sch_old08] chain
;     it already makes - the ISR itself is unchanged.
;   * IRQ1's ROM half (scancode to the BIOS buffer at 40:1E) is mega_k09, the
;     target of kbm_isr's existing `jmp far [cs:kbm_old9]`.
;   * int 16h is mega_i16, a native reader of that same buffer, so every
;     caller of int 16h - the kernel's and a package's - is unchanged.
;   * every other int 10h-1Fh is REFLECTED (mega_svc): the CPU goes back to
;     real mode, the BIOS's own vectors for the tick and the keyboard are in
;     the IVT, every IRQ that is not the BIOS's own is masked, the call is
;     made, and the CPU comes back. That is the disk, the video mode sets and
;     the equipment queries.
;
; TWO WAYS BACK TO REAL MODE. A 386 clears CR0.PE. A 286 cannot - lmsw only
; sets it - so it resets the CPU: CMOS shutdown code 0Ah sends the BIOS
; straight to 40:67, which mega_r286 owns, with RAM, A20 and every device as
; they were. QEMU CANNOT TEST THE 286's ARM: its CPU is a 386 (so it takes the
; other one), and its reset resets the whole machine, the VGA with it. That
; arm is the Victory 286's to check.
;
; THE FAULT REPORTER. Every exception and every software interrupt nobody
; handles ends in mega_fault. A #GP that is a package's far transfer through a
; data segment, a write through a code segment or a segment-0 access is
; completed (mega_gpfix, mega_gpw, mega_null0 and its mega_db step); a
; package's own fault closes that package (mega_fkill); anything else is
; reported - the vector, error code, CS:IP and SP on one line under the menu
; bar, and the whole frame on port E9h in a MEGA_E9 build - and stops. In
; real mode a wild write corrupts something; here it is a #GP at the
; instruction that did it, and that is only worth having if it is reported.
; =============================================================================

%ifdef KERN_MEGA

; THE TABLES ARE ONE BLOCK, SIZED PER MACHINE (KERN-MEGA-MEMORY-PLAN MC7.4's
; step 6): the GDT at its base, the LDT ON TOP OF IT - the LDT's base is the
; GDT's, so its entries below MEGA_LDT_FREE0 are the GDT's own and its
; allocator starts right after them, wasting no entry - and the IDT after the
; LDT's last entry. [mega_ldtn] is the LDT's entries (the GDT's included) and
; [mega_tblkb] the block's KB, both a pure function of [mega_extkb]
; (mega_layoutf), so every boot of one machine lays it out the same and a
; park's anchor is where the next boot looks. Above 1MB at the TOP of
; extended memory under `.cold` and `.mega` (MC2), or in conventional memory
; on a machine too small for that (mega_tlowf). WHERE is [mega_tbllin].
;
; THE GDT IS THE IDENTITY MAP UP TO `.cold`'s SEGMENT AND NO FURTHER: entry S/8
; has base S x 16 for every segment the kernel itself loads (KERNEL_SEG, the
; FAT window, LOW_SEG, the BDA, COLD_SEG, re-aimed when `.cold` goes above
; 1MB). Every claim, region, image, frame buffer and ROM is an LDT selector
; (MC7.4), so a segment loaded past the GDT's limit is a #GP at the
; instruction - a missed conversion reported where it is, never memory read
; through whatever identity entry happened to sit there.
MEGA_IDT_SIZE   equ 256 * 8
MEGA_HMA_KB     equ 64              ; the HMA, the pool's first 64KB, kept for
                                    ; the DOS trip's real-mode half (2.7)
MEGA_GDT_ID     equ (COLD_SEG >> 3) + 1 ; the identity entries
MEGA_GDT_SCR    equ ((MEGA_GDT_ID + 12) & ~7) + 3 ; the scratches after them,
                                    ; placed so their last LINE (64 bytes) is
                                    ; K5..XB exactly: the DOS park sums the GDT
                                    ; in lines and banks that one apart, XA and
                                    ; XB being the copy's own (megados.inc's
                                    ; mega_dsave); the entries between are 0
MEGA_GDT_N      equ MEGA_GDT_SCR + 13   ; ...and the GDT's limit
MEGA_LDT_FREE0  equ MEGA_GDT_N      ; the LDT's allocator (mega_ldt_alloc): its
                                    ; first entry is the first past the GDT's.
                                    ; Every identity selector is below it, so a
                                    ; TI-and-range test still tells a kernel
                                    ; segment from an allocator selector
MEGA_LDT_BASE   equ 2048            ; allocator entries every machine gets
                                    ; (512 until a WIN16 program - WordPerfect
                                    ; 5.2's ~1,540 selectors - ran it dry,
                                    ; SPEC.md 124.34.4.17)...
MEGA_LDT_PER16  equ 1               ; ...and one more per 16KB of extended
                                    ; memory: OSAPI_MEM_HUGE's finest step over
                                    ; all of it, beside the pairs, SUBs, windows
                                    ; and the video selectors
MEGA_LDT_MAX    equ 8192            ; the CPU's
%if (FAT_SEG & 4) && FAT_SEG >= MEGA_LDT_FREE0 * 8
  %error "FAT_SEG reads as a pool selector: a FAT window above 1MB could equal it (KERN-MEGA-PLAN item 86)"
%endif
%if (MEGA_GDT_SCR + 5) % 8
  %error "the scratches' last line is not K5..XB (mega_dsave)"
%endif
%if FAT_SEG >= COLD_SEG || LOW_SEG >= COLD_SEG
  %error "the identity map stops at COLD_SEG: the FAT window and LOW_SEG must be below it"
%endif
MEGA_SEL_FD     equ (MEGA_GDT_SCR - 1) * 8  ; data, base moved per use: the
                                    ; file doors' segment arm (DSKW_LD) - in
                                    ; the padding before the block, so the
                                    ; park's line stays K5..XB
%if MEGA_GDT_SCR - 1 < MEGA_GDT_ID
  %error "MEGA_SEL_FD has no padding entry to sit in"
%endif
MEGA_SEL_VB     equ (MEGA_GDT_SCR - 2) * 8  ; data: the planar decoder's buffer
                                    ; ([rom_vgabw], vga_blit_prow's DS), which
                                    ; the switch moves to COLD_RAM and MEGA_RAM -
                                    ; rungs past the identity map (mega_vbaimf)
%if MEGA_GDT_SCR - 2 < MEGA_GDT_ID
  %error "MEGA_SEL_VB has no padding entry to sit in"
%endif
MEGA_SEL_K0     equ (MEGA_GDT_SCR + 0) * 8  ; data, base moved per use: SIX
MEGA_SEL_K1     equ (MEGA_GDT_SCR + 1) * 8  ; scratches a kernel MODULE aims at
MEGA_SEL_K2     equ (MEGA_GDT_SCR + 2) * 8  ; the real paragraphs its own
MEGA_SEL_K3     equ (MEGA_GDT_SCR + 3) * 8  ; arithmetic makes - one per stream
MEGA_SEL_K4     equ (MEGA_GDT_SCR + 4) * 8  ; it keeps live, so no stream's aim
MEGA_SEL_K5     equ (MEGA_GDT_SCR + 5) * 8  ; moves another's (KSEG, DISKOPS.DRV;
                                    ; KERN-MEGA-MEMORY-PLAN MC7.6)
MEGA_SEL_BACK   equ (MEGA_GDT_SCR + 6) * 8  ; data, base moved per use: an LZ
                                    ; match's source 64KB behind the output,
                                    ; whose ES is MEGA_SEL_ODD and whose input
                                    ; DS is MEGA_SEL_SLD (mega_backf, lz.inc).
                                    ; K0..BACK ASCEND: mega_slidec slides any
                                    ; of them onto itself by that range
MEGA_SEL_PSCR   equ (MEGA_GDT_SCR + 7) * 8  ; data, 64KB: THE PARK'S SCRATCH,
                                    ; the tail of `.mega`'s rung at
                                    ; MEGA_SCR_OFF (megados.inc's MPS_*;
                                    ; KERN-MEGA-PLAN 14.45), and banked by the
                                    ; park with the rest of its line
MEGA_SEL_CODE   equ (MEGA_GDT_SCR + 8) * 8  ; `.mega`'s CS. NOT the identity of
                                    ; its own rung, as COLD_SEG is of its: that
                                    ; rung is heap after the switch, and a claim
                                    ; based there would be handed a CODE
                                    ; selector (KERN-MEGA-SEGMENTS-PLAN 3.1)
MEGA_SEL_SLD    equ (MEGA_GDT_SCR + 9) * 8  ; data, base moved per use:
                                    ; mega_slidec's scratch
MEGA_SEL_LDTD   equ (MEGA_GDT_SCR + 10) * 8 ; data, base [mega_ldtlin]: the LDT,
                                    ; for the allocator
MEGA_SEL_XA     equ (MEGA_GDT_SCR + 11) * 8 ; scratch: a linear copy's source
MEGA_SEL_XB     equ (MEGA_GDT_SCR + 12) * 8 ; ...and its destination

MEGA_SEL_LOW0   equ 0x08            ; data, base 0: the IVT and the BDA, for
                                    ; code that used ES = 0 (selector 0 is NULL)
MEGA_SEL_KDATA  equ 0x10            ; data, base KERNEL_SEG x 16: the kernel's
                                    ; DS. 0x0060 is CODE (above), so a store
                                    ; through it would fault
MEGA_SEL_LDT    equ 0x18            ; the LDT's own descriptor
MEGA_SEL_WIN    equ 0x20            ; data, a WINDOW whose base is moved to
                                    ; reach a table above 1MB
MEGA_SEL_ODD    equ 0x30            ; data, base moved per use: a selector for
                                    ; a segment OFF the 8-paragraph grid
                                    ; (mega_oddsegc)
MEGA_SEL_IDT    equ 0x38            ; data, base the IDT's: the IDT, for
                                    ; mega_ivt_sync's rebuilt gates
MEGA_SEL_BCODE  equ 0x28            ; code, base COLD_SEG x 16: the
                                    ; BOOTSTRAP's CS between the first lmsw
                                    ; and the far jump into the real tables
                                    ; (mega_enterf is `.cold`'s). Nothing
                                    ; loads it after: the real GDT's copy of
                                    ; it is only banked by the DOS trip

MEGA_PIC_BASE   equ 0x20            ; IRQ0-7 in protected mode. 08h-0Fh are
                                    ; CPU exceptions there (8 is the double
                                    ; fault), so the master 8259 moves
MEGA_BDA        equ 0x0040          ; an identity selector, and the BDA

%if (KERNEL_SEG % 8) || (LOW_SEG % 8) || (COLD_SEG % 8)
 %error "kern_mega's identity map needs KERNEL_SEG, LOW_SEG and COLD_SEG on a multiple of 8 paragraphs (KERN-MEGA-PLAN 3.1)"
%endif
%if (COLD_SEG >> 3) == (KERNEL_SEG >> 3)
 %error "COLD_SEG and KERNEL_SEG share a GDT entry"
%endif

; THE TABLES' TAIL's two macros (its layout is with the pool's code, below:
; mega_ustab .. mx_tab, MEGA_SEL_MXT)
; MXT_ES - ES = the tables' tail. 286 code (`.mega`, and `.cold` that runs in
; protected mode only). Every register but ES kept
%macro MXT_ES 0
    push word MEGA_SEL_MXT
    pop es
%endmacro

; MXT_ESR reg - MXT_ES through a register, for code assembled `cpu 8086`
; (memory.inc's arms): REG spent
%macro MXT_ESR 1
    mov %1, MEGA_SEL_MXT
    mov es, %1
%endmacro

; MXT_ESPOP - just BEFORE the `pop es` of a routine that banked its caller's
; ES and may have FREED that very selector meanwhile (OSAPI_MEM_FREE with ES still on the
; claim - PiXEL's Blur and Sepia): a descriptor no longer readable comes back
; as the NULL selector instead of a #GP at the pop that mega_gpfix's .stale
; arm would turn into the same NULL a trap later (KERN-MEGA-PLAN 14.46).
; Every register and the stack kept, ZF spent (the `pop es` is the caller's
; own line, so the stack balance reads)
%macro MXT_ESPOP 0
    push bp
    mov bp, sp
    verr word [bp+2]                ; (BP: SS, the banked ES)
    jz %%k
    mov word [bp+2], 0
%%k:
    pop bp
%endmacro


section .text
cpu 286

; ---- state, in .text: written only while DS is the kernel's -----------------
                                    ; k_dsel - the kernel's data segment for
                                    ; KDS/KES - lives beside the API table in
                                    ; kernel.asm (its note says why)
mega_on     db 0                    ; 1 = the CPU is in protected mode
mega_bgdt:                          ; THE BOOTSTRAP GDT, six entries. Entry 0
    dw 6*8 - 1                      ; doubles as lgdt's pseudo-descriptor,
                                    ; which the CPU never reads as an entry.
                                    ; Its base is its own, a CONSTANT: lgdt
                                    ; reads it through DS = KERNEL_SEG, where
                                    ; KDATA below is based already (kern_mega
                                    ; size pass 3: mega_enterf stored it)
    dw ((KERNEL_SEG << 4) + (mega_bgdt - $$)) & 0xFFFF
    dw ((KERNEL_SEG << 4) + (mega_bgdt - $$)) >> 16
mega_extkb  dw 0                    ; xm_sniff's int 15h AH=88h answer, in
                                    ; the two bytes lgdt does not read
    dw 0x04FF, 0x0000               ; 0x08 LOW0: data, base 0 - the IVT and
                                    ; the BDA and NOT ONE BYTE MORE, so a store
                                    ; meant for the kernel that arrives with a
                                    ; base of 0 faults instead of landing on
                                    ; the API table at 0x600
    db 0x00, 0x92
    dw 0
    dw 0xFFFF, KERNEL_SEG << 4      ; 0x10 KDATA: data, base 0x600
    db (KERNEL_SEG >> 12), 0x92
    dw 0
mega_ldtd:                          ; 0x18 the LDT's descriptor (its base
    dw 0, 0                         ; and limit: mega_tset), for the real GDT:
    db 0, 0x82                      ; the bootstrap never loads 0x18, so it
    dw 0                            ; can sit in this table
mega_bwin:
    dw 0xFFFF, 0                    ; 0x20 WIN: data, base moved per table -
    db 0, 0x92                      ; the GDT's first (mega_tset)
    dw 0
    dw 0xFFFF, (COLD_SEG << 4) & 0xFFFF ; 0x28 BCODE: code, base COLD_SEG's
    db (COLD_SEG >> 12), 0x9A       ; (mega_enterf runs in `.cold`)
    dw 0
mega_bz8:                           ; 0x30 ODD's: EIGHT ZEROS nothing writes,
    dw 0, 0, 0, 0                   ; past lgdt's limit (ODD is aimed per use,
                                    ; and the 286's null IDT, mega_nullidt,
                                    ; reads six of them)...
mega_idtd   dw 256*8 - 1, 0         ; 0x38 ...and the IDT as DATA, for
            db 0, 0x92              ; mega_ivt_sync (mega_tset). So the real
            dw 0                    ; GDT's 08h-38h are this table's, copied
                                    ; whole (kern_mega size pass 3: the LDT's,
                                    ; ODD's and the IDT's were apart)
mega_gdtr   dw MEGA_GDT_N*8 - 1     ; the real tables, aimed by mega_tset:
            dw 0, 0                 ; at the top of extended memory or in
mega_idtr   dw 256*8 - 1            ; the conventional claim mega_tlowf takes
            dw 0, 0
mega_ldtlin dd 0                    ; the LDT's linear base: the GDT's
mega_ldtn   dw 0                    ; the LDT's entries, the GDT's included,
mega_ldtend dw 0                    ; ...that in bytes (the scans' end), and
mega_tblkb  dw 0                    ; the block's KB - mega_layoutf's (MC7's
                                    ; step 6)
mega_tbllin dd 0                    ; THE TABLES' BLOCK: the GDT's base (MC2)
mega_coldlin dd 0                   ; `.cold` above 1MB, when [mega_codehi]
mega_fixkb  dw 0                    ; KB from 1MB to the lowest fixed byte
                                    ; above it: the pool's whole extent
mega_codehi db 0                    ; 1: `.cold` and `.mega` fit above 1MB
mega_rmidtr dw 0x03FF               ; real mode's: the IVT
            dw 0, 0
mega_nullidt equ mega_bz8          ; the 286's reset: an IDT that holds
                                    ; nothing (limit 0) - six of the
                                    ; bootstrap's constant zeros (kern_mega
                                    ; size pass 3: they were six of their own)
mega_rss    dw 0                    ; the reflection's stack, across a 286 reset
mega_rsp    dw 0                    ;   (its SEGMENT), and mega_up's selector
mega_pss    dw 0                    ;   for it (mega_svc, fsx_rdownf)
mega_old08  dd 0                    ; the BIOS's own int 08h and int 09h, put
mega_old09  dd 0                    ; back in the IVT for every reflection
mega_ses    dw 0                    ; mega_svc's: ES and DS as the caller held
mega_sds    dw 0                    ; them, as the BIOS was given them, the
mega_res    dw 0                    ; vector, the tick it started on and the
mega_rds    dw 0                    ; IMRs it masked
mega_t0     dw 0
%if mega_sds - mega_ses != 2 || mega_rds - mega_res != 2
 %error "mega_svc_back walks ES and DS as +0 and +2 of these pairs"
%endif
mega_vbsel  dw VGABUF_SEG           ; what vga_blit_prow loads for the planar
                                    ; decoder's buffer: [rom_vgabw] in real
                                    ; mode, MEGA_SEL_VB once mega_vbaimf has
                                    ; aimed it (MC7's step 6)
mega_rhval  dw 0                    ; mem_reown_x's answer to a re-home: the
                                    ; trimmed carve's own selector, which the
                                    ; program runs in (loader step 8a, MC7)
mega_rv     db 0
mega_imr1   db 0
mega_imr2   db 0
mega_old15  dd 0                    ; the int 15h mega_r15 chains to

; -----------------------------------------------------------------------------
; mega_r15 - int 15h IN A REFLECTION: the key-state map kept through the BIOS
;            (KERN-MEGA-PLAN 14.119, SPEC.md 9.7.2)
;
; A reflection runs the BIOS in real mode on the IVT, so an IRQ1 taken inside
; one is the ROM's own int 09h - kbm_isr and mega_k09 never see the byte, and
; SPEC.md 9.7's map misses it. On a 286 a reflection is a CPU reset each way,
; and a mode set on a slow card is long, so the break of the Alt+Enter that
; asked for it lands there: the map then holds Alt or Enter DOWN for good,
; os88alt_edge reads a hold that is not there and the game's pad reads Start.
; The ROM's int 09h calls int 15h AH=4Fh with the byte it read (SPEC.md
; 9.7.2's own door), so this is that door for the reflections: the byte to
; kbd_track, nothing translated, and on to the int 15h mega_pmtail found.
; Real mode, CS = KERNEL_SEG; mega_dosgo and mega_hbgor put that int 15h back
; for code that outlives the kernel. Every register and flag is the ROM's
; -----------------------------------------------------------------------------
mega_r15:
    cmp ah, 0x4F
    jne .c
    pushf
    push ds
    push cs
    pop ds
    cmp byte [kbd_armed], 0
    je .n
    call kbd_track                  ; preserves AL and every register
.n:
    cmp word [kl_rfp+2], 0
    je .pass
    call far [kl_rfp]           ; conventional real alias, no second 60h read
    jc .pass
    pop ds
    popf
    push bp
    mov bp, sp
    and word [bp+6], 0xfffe ; saved INT15 carry, not live FLAGS
    pop bp
    iret
.pass:
    pop ds
    popf
.c:
    jmp far [cs:mega_old15]

; -----------------------------------------------------------------------------
; mega_enter - switch to protected mode (KERN-MEGA-PLAN 2.1)
;
; in:       real mode, DS = ES = KERNEL_SEG, SS = LOW_SEG; called from kmain
;           immediately before `jmp ui_task`
; out:      protected mode with DS = ES = MEGA_SEL_KDATA, or - on a CPU or a
;           machine M1 cannot drive - real mode exactly as it came in.
;           EVERY general register is lost, BX and BP included (mega_enterf
;           walks sch_tasks in BX and claims through BP), and the segment
;           registers but SS: kmain keeps nothing across it but the AX it
;           pushes (it said BX was kept, which it never was - KERN-MEGA-PLAN
;           14.135)
; -----------------------------------------------------------------------------
mega_enter:
    call COLD_SEG:mega_enterf       ; the switch itself, the copy up and the
    ret                             ; tail: boot-once code, so `.cold`'s,
                                    ; whose rung the heap takes. A NEAR entry
                                    ; still, for kmain and for the rows that
                                    ; break here and read the return off SS:SP

; mega_enterf - mega_enter's body, FAR (kern_mega size pass 1: it was `.text`,
; conventional memory for ever, for code that runs once). Entered in REAL
; mode from KERNEL_SEG; back in real mode exactly as it came in (a refusal),
; or in PROTECTED mode with the real tables loaded, `.cold` and `.mega` above
; 1MB and mega_pmtail run - the far return then pops CS = 0x0060, GDT entry
; 12, the kernel's identity code selector. The bootstrap's CS,
; MEGA_SEL_BCODE, is based at COLD_SEG for it. The copy up and the tail were
; mega_enter's, in `.text`, behind a door of their own (kern_mega size pass
; 2): mega_coldupf runs in the `.cold` it copies by an argument that covers
; its caller's frame too - the far return into this body pops COLD_SEG,
; whose descriptor it has just re-based, and lands at the same offset of an
; identical copy (mega_coldupf's own note)
section .cold
mega_enterf:
    mov si, [ss:mega_gwhy]          ; whether it can be made at all, as the
    mov dx, si                      ; boot found it (mega_gateb, `.boot3`; every
    cmp si, 1                       ; refusal `.cold`'s - KERN-MEGA-PLAN 14.45)
    ja .refuse

    ; --- every task but the running one the KERNEL'S (no instance, not a
    ; driver's service worker). A package's worker suspended in real mode
    ; holds real-mode code segments in its stack - the frame's CS and every
    ; far return into the package beneath it - and nothing can find those to
    ; convert them, so the switch is refused instead. Only AUTOSTART (SPEC.md
    ; 26.10.5) can launch one before mega_enter, and on kern_mega it runs
    ; after it (kmain_hic)
    mov bx, sch_tasks
    xor cx, cx
    mov dx, mega_ttask
.t:
    cmp byte [bx+T_STATE], 0
    je .n
    cmp cl, [sch_cur]
    je .n
    cmp byte [bx+T_INST], 0xFF
    jne .refuse
    test byte [bx+T_FLAGS], TF_SERVICE
    jnz .refuse
.n:
    add bx, T_SIZE
    inc cx
    cmp cx, MAX_TASKS
    jb .t
    call KERNEL_SEG:mega_a20f       ; A20 open and proved, HERE, at the moment
    mov dx, mega_ta20               ; it is relied on, and before the low
    jc .refuse                      ; tables' claim (asked LAST: a claim made
                                    ; before a refusal would be left behind)
    or si, si                       ; (0: the tables are aimed above 1MB)
    jz .room

    ; --- THE TABLES IN CONVENTIONAL MEMORY, for a machine whose extended
    ; memory cannot hold them (KERN-MEGA-PLAN 14.1 answer 16, 14.17): 24KB,
    ; no minimum beyond FITTING. [mega_tblkb] claimed top-down and pinned
    ; (MEM_K_MTBL), laid out exactly as above 1MB - the GDT at its base, the
    ; LDT on it, the IDT after. No pool and `.cold` stays low: mega_xminit and
    ; mega_coldupf already refuse a machine this small. It was mega_tlowf's,
    ; far-called from the gate (kern_mega size pass 2). BX and BP are not
    ; kept: nothing below reads either before writing it, and mega_enter's
    ; contract loses both (kern_mega size pass 3)
    mov ax, [mega_tblkb]            ; (mega_layoutf sized it, refusing)
    mov bx, MEM_K_MTBL
    mov bp, mem_claim_hi_x          ; TOP-DOWN, pinned
    COLDCALL wm_cbd                 ; DX = the block
    jc .tmem                        ; (no room: nothing changed)
    mov ax, dx                      ; DX:AX = its linear base
    shl ax, 4
    shr dx, 12
    COLDCALL mega_tset
    jmp short .room
.tmem:
    mov dx, mega_tmem
.refuse:                            ; WHY ON THE GLASS (a field run that stays
%ifdef MEGA_E9                      ; in real mode must not look like one that
    mov si, mega_mrm                ; never tried): "kern_mega: " and the
    call KERNEL_SEG:mega_putsf      ; toast's own line - `.mega`'s RUNG's,
    push ds                         ; so through DS = MEGA_RAM for the port
    mov si, MEGA_RAM
    mov ds, si
    mov si, dx
    call KERNEL_SEG:mega_putsf
    pop ds
    mov al, 10
    out 0xE9, al
%endif
    push es
    mov ax, MEGA_RAM                ; the line is in `.mega`'s rung, still
    mov es, ax                      ; below 1MB: toast_show COPIES it, and
    mov si, dx                      ; mega_rung below is what makes it heap
    mov cx, 146
    KDOOR toast_show                ; (which keeps AX: MEGA_RAM still)
    pop es
    mov byte [mega_mfree], 1        ; (KERN-MEGA-SEGMENTS-PLAN 3.3)
    jmp mega_rung                   ; ...and `.mega`'s rung (AX, still) to the
                                    ; heap: real mode can never run what is on
                                    ; it - its retf is ours (nothing reads CF:
                                    ; mega_enter returns)
.room:
    cli
%ifdef MEGA_DIAG
    push es                         ; int 40h as the BIOS left it, for the
    xor ax, ax                      ; floppy sampler's line 8 (14.125)
    mov es, ax
    mov ax, [es:0x40*4]
    mov [mega_fdv40], ax
    mov ax, [es:0x40*4+2]
    mov [mega_fdv40+2], ax
    push ds                         ; ...and the WHOLE IVT, for the sampler's
    push si                         ; lines 9-10: what changed since
    push di
    push cx
    push ds
    push es
    pop ds                          ; DS = 0
    pop es                          ; ES = the kernel's data
    xor si, si
    mov di, mega_ivtboot
    mov cx, 512
    cld
    rep movsw
    pop cx
    pop di
    pop si
    pop ds
    pop es
%endif
    in al, 0x70                     ; NMI off across the switch: a real-mode
    or al, 0x80                     ; IVT is not an IDT
    out 0x70, al
    cld

%ifdef KBD_I15
    ; The BIOS's own handlers are kept for the reflection's IVT (below),
    ; UNLESS mouse_init hooked int 15h AH=4Fh INSTEAD (SPEC.md 9.7.2).
    ; Protected mode needs the int 09h shape whatever the ROM offers: the IDT
    ; is built FROM the IVT (below, mega_idt_gate), so IVT 09h must be kbm_isr or
    ; IRQ1 becomes the EOI stub - a dead keyboard, and an 8042 nobody reads,
    ; which stops the PS/2 mouse too (Bochs, measured) - and a reflection
    ; runs the BIOS's int 09h on the IVT, whose 4Fh must not land in kbm_i15,
    ; whose KDS would load a protected-mode selector. So it becomes that
    ; shape here: the ROM's int 15h back, kbm_isr into int 09h, the ROM's
    ; int 09h into kbm_old9, and [kbm_ivec] int 09h's
    cmp byte [kbm_ivec], 0x54
    jne .k9
    xor ax, ax
    mov es, ax
    mov si, kbm_old9                ; the ROM's int 15h back...
    mov di, 0x15*4
    movsw
    movsw
    mov ax, kbm_isr                 ; ...kbm_isr into int 09h, and what
    xchg ax, [es:0x09*4]            ; that held into kbm_old9
    mov [kbm_old9], ax
    mov ax, ds                      ; (KERNEL_SEG)
    xchg ax, [es:0x09*4+2]
    mov [kbm_old9+2], ax
    mov byte [kbm_ivec], 0x24
.k9:
%endif
    push ds
    pop es
    mov si, sch_old08               ; the BIOS's own handlers, kept for the
    mov di, mega_old08              ; reflection's IVT: int 08h...
    movsw
    movsw
    mov si, kbm_old9                ; ...and the ROM's int 09h, either way,
    movsw                           ; into mega_old09, which follows
    movsw                           ; (megados.inc asserts it)

    ; --- the bootstrap: protected mode on a six-entry GDT ---------------------
    lgdt [mega_bgdt]                ; (its linear base is its own constant)
    smsw ax
    or al, 1
    lmsw ax
    jmp MEGA_SEL_BCODE:.boot        ; (an instruction, not `db 0xEA`: no
                                    ; data in `.cold`, SPEC.md 2.6 rule 1)
.boot:
    push word MEGA_SEL_KDATA
    pop ds
    push word MEGA_SEL_WIN
    pop es

    ; --- the GDT and the LDT, through WIN at [mega_tbllin]: ALL of it zero
    ; first - an access byte of 0 is "not present", which mega_ldt_alloc
    ; looks for in the LDT's allocator straight after the GDT (its base is
    ; the GDT's, MC7.4's step 6), and the padding and the scratches are aimed
    ; per use - then the entries that are not (until kern_mega size pass 3
    ; it went an entry at a time, the zeros copied from a zero entry, and
    ; LDTD was stored by hand after the switch)
    xor ax, ax
    xor di, di
    mov cx, [mega_ldtn]             ; (entries, the GDT's included)
    shl cx, 2                       ; (words)
    rep stosw
    push di                         ; the IDT, after the LDT's last entry
    mov di, 8                       ; 08h-38h: the bootstrap's own, the LDT's
    mov si, mega_bgdt + 8           ; (18h), ODD's zeros (30h) and the IDT's
    mov cx, 7*4                     ; alias (38h)
    rep movsw
    mov bx, (MEGA_SEL_IDT >> 3) + 1 ; DI = its entry
.gid:                               ; IDENTITY, up to `.cold`'s entry: base
    mov ax, 0xFFFF                  ; BX x 128
    stosw
    mov ax, bx
    shl ax, 7
    stosw
    mov ax, bx
    shr ax, 9                       ; base 23:16 (BX < 8192, so < 16)
    mov ah, 0x92
    cmp bx, KERNEL_SEG >> 3
    je .gcode
    cmp bx, COLD_SEG >> 3
    jne .gput
.gcode:
    mov ah, 0x9A                    ; ...but the kernel's code is CODE
.gput:
    stosw
    scasw                           ; (its last word is 0 already)
    inc bx
    cmp bx, MEGA_GDT_ID
    jb .gid
    mov si, mega_ldtd               ; LDTD, the LDT as DATA, for its
    mov di, MEGA_SEL_LDTD           ; allocator: a descriptor of exactly the
    movsw                           ; table (mega_tset's limit and base), so
    movsw                           ; nothing written through it can reach
    movsw                           ; the IDT or `.cold` beyond it
    movsw
    mov byte [es:di-3], 0x92
%if MEGA_SEL_IDT != 7*8 || MEGA_SEL_LDT != 3*8 || MEGA_SEL_ODD != 6*8 || mega_idtd - mega_bgdt != 7*8 || mega_ldtd - mega_bgdt != 3*8
  %error "mega_enterf copies the bootstrap's 08h-38h whole: the LDT's at 18h, ODD's zeros at 30h, the IDT's alias at 38h"
%endif
    pop di

    ; --- the IDT, from the IVT as the boot left it (mega_idt_build was this
    ; loop's alone): 256 gates
    xor bx, bx                      ; BL = the vector
.v:
    call mega_idt_gate
    inc bl
    jnz .v

    ; --- the real tables -------------------------------------------------------
    lgdt [mega_gdtr]
    lidt [mega_idtr]
    mov ax, MEGA_SEL_LDT
    lldt ax
    jmp COLD_SEG:.pm                ; `.cold`'s identity code selector in
                                    ; the real GDT
.pm:
    mov ax, ss                      ; LOW_SEG, an identity selector
    mov ss, ax
    mov ax, MEGA_SEL_KDATA
    mov ds, ax
    mov es, ax
    mov [k_dsel], ax
    mov ax, MEGA_SEL_LOW0           ; low memory's selector (MEGA_SEG0)
    mov [k_seg0], ax
    mov [ss:mega_seg0], ax
    mov al, 1                       ; (AH = 0)
    mov [mega_on], al
    mov [ss:mega_pm], al            ; ...and .cold's copy of the same fact
    dec ax
    mov [ss:mega_hzes], ax          ; no huge read named (.lowbss is not
    mov [ss:mega_hzsf], al          ; zeroed), and no seam held (14.171)
    or byte [cpu_feat], CPU_F_PM | CPU_F_A20 ; OSAPI_CPU_INFO says so
                                    ; (KERN-MEGA-PLAN 12.1), and A20 is
                                    ; VERIFIED open - mega_a20 did, and no
                                    ; XMEM.DRV runs here to say it
    mov ax, [rom_vgabw]             ; the decoder's buffer, wherever it is,
    COLDCALL mega_vbaimf            ; through MEGA_SEL_VB from here on
    COLDCALL mega_coldupf           ; M3: `.cold` and `.mega` above 1MB, their
                                    ; rungs to the heap - FIRST, because
                                    ; everything after it is `.mega`'s (its
                                    ; CF, "nothing moved", was never read)
    call MEGA_SEL_CODE:mega_pmtail  ; (KERN-MEGA-SEGMENTS-PLAN 3.2)
    retf                            ; ...to mega_enter, as 0x0060:IP

; -----------------------------------------------------------------------------
; THE IDT, from the IVT as the boot left it (mega_enterf's loop over
; mega_idt_gate; it was mega_idt_build's, a routine of its own until kern_mega
; size pass 3)
;
; Exceptions 00h-0Fh get the fault reporter; 10h-1Fh are the BIOS's software
; services; 20h-27h are IRQ0-7, taken from IVT 08h-0Fh; everything else is
; taken from the IVT entry of the same number. An IVT entry whose segment is
; the kernel's becomes a gate to the same offset in the same segment (0x0060
; or COLD_SEG are code selectors); a heap image's segment becomes its pair's
; code half; anything else - the ROM - becomes the EOI stub for an IRQ and
; the fault reporter for a software interrupt, which nothing here should make.
; -----------------------------------------------------------------------------
; (`.cold`, kern_mega size pass 1: every caller is in protected mode, where
; `.cold` is reachable from the boot's first real table on, and none is hot)
; the far doors: mega_idt_gatef for `.mega`'s rebuilds (mega_ivt_sync,
; mega_m33go), mega_irqromc for megados.inc's mega_drom_scan
mega_idt_gatef:
    call mega_idt_gate
    retf
mega_irqromc:
    call mega_irqrom
    retf

; mega_idt_gate - one gate: BX = the vector (BH = 0), ES:DI = where it goes
; -> DI past it. DS = KDATA. Clobbers AX, CX, DX, SI. mega_ivt_sync rebuilds
; the IRQ rows with it.
mega_idt_gate:
    mov ax, bx
    mov cx, MEGA_SEL_CODE           ; (`.mega`, as every handler here that
    cmp al, 0x10                    ; runs in protected mode alone is -
    jae .notx                       ; KERN-MEGA-SEGMENTS-PLAN 3.6)
    mov dx, mega_nmi                ; NMI: the BIOS's job, done here
    cmp al, 2
    je .tput
    imul dx, ax, 7                  ; an EXCEPTION: stub BX (mega_xs is
    add dx, mega_xs                 ; SEVEN bytes a stub)
.tput:                              ; (.put is past a short jump's reach:
    jmp .put                        ; the three above and below come through
.notx:                              ; this one - kern_mega size pass 3)
    cmp al, 0x20
    jae .notsvc
    imul dx, ax, 5                  ; a BIOS SERVICE: mega_ss is FIVE bytes
    add dx, mega_ss - 0x10 * 5      ; a stub, from vector 10h
    cmp al, 0x16
    jne .tput
    mov dx, mega_i16                ; ...the keyboard is native
    jmp short .tput
.notsvc:
    mov si, ax                      ; IVT slot to translate
    cmp al, 0x28
    jae .ivt
    sub si, MEGA_PIC_BASE - 8       ; 20h-27h are IRQ0-7: IVT 08h-0Fh
.ivt:
    push ds
    push word MEGA_SEL_LOW0
    pop ds
    shl si, 2
    mov dx, [si]                    ; DX = offset
    mov cx, [si+2]                  ; CX = segment
    pop ds
    cmp cx, KERNEL_SEG
    je .put
    cmp cx, COLD_SEG
    je .put
    cmp ch, 0xA0                    ; the ROM and the option ROMs
    jae .rom
    cmp word [k_dsel], KERNEL_SEG   ; mega_enter's own build, which has no
    je .rom                         ; pairs and no LDTD yet: both below are
                                    ; mega_pmtail's mega_ivt_sync's, once
                                    ; mega_mpall has made them
    test cl, 4                      ; bit 2 clear: a REAL-MODE segment, which a
    jz .seg                         ; heap image's is (512-aligned) at any depth
    cmp cx, MEGA_LDT_FREE0 * 8      ; an image ABOVE 1MB (KERN-MEGA-PLAN items
    jb .rom                         ; 78, 82): the IVT names its pair - the
    push ds                         ; CODE half where its own `mov [..], cs`
    push word MEGA_SEL_LDTD         ; wrote it, the DATA half where the move
    pop ds                          ; re-pointed a vector (mem_region_reloc).
    mov si, cx                      ; NOT in mega_enter's own build: the
    and si, 0xFFF8                  ; bootstrap GDT has no LDTD, and a ROM's
    mov ah, [si+5]                  ; segment can have bit 2 set - the mr286's
    pop ds                          ; does, and loading LDTD there triple-
    or ah, ah                       ; faulted it into a boot loop. AH = the
    jns .rom                        ; access byte: a FREE entry is a real
                                    ; segment that only looks like a pair
    test ah, 0x08                   ; executable?
    jnz .put                        ; the code half: as it is
.code:
    sub cx, 8                       ; the data half: its code twin
    jmp .put
.seg:
    test cl, 31                     ; A HEAP IMAGE: its pair's CODE half
    jnz .rom                        ; (KERN-MEGA-MEMORY-PLAN MC7.4)
    push dx
    mov dx, cx
    call MEGA_SEL_CODE:mega_p2df
    mov cx, dx
    pop dx
    jnc .code
.rom:
    call mega_irqrom                ; an OPTION ROM's IRQ: reflected (DX;
    mov cx, MEGA_SEL_CODE           ; mega_irv is `.mega`'s)
    jc .put
    mov dx, mega_unh                ; a software interrupt: nobody's
    cmp al, 0x28
    jb .irqm
    cmp al, 0x70
    jb .put
    cmp al, 0x78
    jae .put
    mov dx, mega_eoi2               ; IRQ8-15 the ROM owned
    jmp .put
.irqm:
    mov dx, mega_fdisr              ; IRQ6 the ROM owned: the floppy's flag,
    cmp al, 0x26                    ; which the native path waits on
    je .put
    mov dx, mega_eoi1               ; IRQ0-7 the ROM owned
.put:
    xchg ax, dx                     ; an INTERRUPT gate (IF off), DPL 0 (DX
    stosw                           ; and CX are this routine's to clobber)
    xchg ax, cx
    stosw
    mov ax, 0x8600
    stosw
    cbw                             ; (AL = 0: AX = 0)
    stosw
    ret

; -----------------------------------------------------------------------------
; mega_irqrom - is IDT vector AL an IRQ an OPTION ROM owns? CX = the IVT
; segment its handler is in. CF = 1 yes, DX = the reflecting stub; else CF = 0
; and DX kept. CX clobbered (both callers reload it: mega_idt_gate and
; megados.inc's mega_drom_scan), nothing else.
;
; THE PICOMEM'S MULTIPLEXER (SPEC.md 34.10.1) is why: a PicoMEM 1.x has one
; interrupt line, its option ROM owns it, and on it the card has the CPU copy
; each 128-byte "DMA" block and raises its emulated Sound Blaster's IRQ as a
; software int 8+n. Dismissed with an EOI, as every ROM IRQ was, no block was
; ever copied: Tracker on the Victory 286 cycled Buffering / Playing three
; times a second as SOUND.DRV's watchdog ended each stream. So an option ROM's
; IRQ goes to real mode and back (mega_svc, marked as an IRQ). The system
; BIOS's own (F000) stay dismissed - they are its unexpected-interrupt
; handlers - except IRQ9, whose F000 handler is the AT's redirect to int 0Ah,
; when that vector is an option ROM's: a card jumpered to IRQ2.
; -----------------------------------------------------------------------------
mega_irqrom:
    cmp al, 0x26                    ; the floppy is native
    je .no
    cmp al, 0x22
    jb .no
    cmp al, 0x28
    jb .rng
    cmp al, 0x70
    jb .no
    cmp al, 0x78
    jae .no
    cmp al, 0x71
    jne .rng
    cmp ch, 0xF0                    ; IRQ9 at the BIOS's redirect...
    jb .rng
    push es                         ; ...is an option ROM's when int 0Ah is:
    push word MEGA_SEL_LOW0         ; ITS segment takes the test
    pop es
    mov cx, [es:0x0A*4+2]
    pop es
.rng:
    cmp ch, 0xC0                    ; (CX's high byte decides both bounds)
    jb .no
    cmp ch, 0xF0
    jae .no
    push ax                         ; DX = the stub: 0Ah-0Fh for 22h-27h,
    sub al, 0x22                    ; 70h-77h for themselves, 6 bytes apart
    cmp al, 6
    jb .idx
    sub al, 0x70 - 0x22 - 6
.idx:
    mov ah, 6
    mul ah
    add ax, mega_irv
    xchg ax, dx
    pop ax
    stc
    ret
.no:
    clc
    ret

; the reflecting stubs: the REAL-MODE vector, marked (high byte 1) as an IRQ
; for mega_svc - IVT 0Ah-0Fh for IRQ2-7, 70h-77h for IRQ8-15
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
; mega_swv - the software vectors a package may take - 2Fh, 31h, 34h-3Dh -
; read the IVT AT THE INT (SPEC.md 124.31.2, (d1)): a package's own code
; selector there (WIN16's DPMI, its x87 emulator) is entered; anything else
; goes where mega_ivt_sync's gate for it would (mega_idt_gate, asked at the
; int: the path a package's vector never takes). A package's write to the
; IVT does not pass mega_ivt_sync, so a gate rebuilt there would never see
; it. A stub is a near call and its vector: the return address names it, and
; its two bytes are half the far address mega_swc leaves
MEGA_SWVN   equ 12
mega_swv:
%assign mega_q 0
%rep MEGA_SWVN
  %if mega_q == 0
    %assign mega_v 0x2F
  %elif mega_q == 1
    %assign mega_v 0x31
  %else
    %assign mega_v 0x32 + mega_q
  %endif
    call mega_swc                   ; STKBALANCE-OK: mega_swc takes the
    db mega_v                       ;   return as its argument and retf's
  %assign mega_q mega_q + 1
%endrep
%if $ - mega_swv != MEGA_SWVN * 4
  %error "mega_swv: a stub is not a 3-byte call and its vector"
%endif
mega_swc:                           ; ovlchk: builds its own far frame
    ; STKBALANCE-OK: a DISPATCH - the handler's far address goes under the
    ; CPU's own frame, over the stub's return, and a retf enters it
    sub sp, 2
    push bp
    mov bp, sp                      ; [bp+2] and [bp+4]: the far address,
    push ds                         ;   [bp+4] the stub's return till then
    push bx
    push si
    push ax
    mov bx, [bp + 4]                ; the stub's return IS its vector byte
    mov al, [cs:mega_swv + bx - mega_swv] ; AL = the vector: [cs:bx], spelt
                                    ;   with the label os88ovlchk wants named
                                    ;   (size pass 18: it was a `sub` of
                                    ;   mega_swv then a read at +mega_swv, -6)
    mov bx, MEGA_SEL_LOW0           ; (BH = 0 with it)
    mov ds, bx
    mov bl, al
    shl bx, 2
    mov si, [bx + 2]                ; SI:BX = the IVT's
    mov bx, [bx]
    call mega_swok
    jc .sh
.st:
    mov [bp + 2], bx                ; SI:BX, the handler: into the slots
    mov [bp + 4], si
.go:
    pop ax
    pop si
    pop bx
    pop ds
    pop bp
    retf
.sh:
    push cx                         ; the gate mega_ivt_sync would build,
    push dx                         ;   into 8 bytes of this stack
    push es
    push di
    sub sp, 8
    mov di, sp
    push ss
    pop es
    mov bx, MEGA_SEL_KDATA          ; (BH = 0 with it)
    mov ds, bx
    mov bl, al
    call COLD_SEG:mega_idt_gatef    ; (clobbers AX, CX, DX, SI)
    pop bx                          ; the gate's offset...
    pop si                          ; ...and its selector: SI:BX, as above
    add sp, 4                       ; (the gate's other half)
    pop di
    pop es
    pop dx
    pop cx
    jmp short .st                   ; (size pass 18: popped, not read, and
                                    ;   one store pair for both arms: -15)
%if MEGA_SEL_LOW0 > 0xFF || MEGA_SEL_KDATA > 0xFF
 %error "mega_swc takes BH = 0 from the selector it loads into BX"
%endif

; mega_i21 - IDT 21h (SPEC.md 124.31.2, (d1)): IRQ1 when the master PIC has
; it in service or the kernel raised it (mega_kwd); else a package's own
; int 21h, sent to the handler IVT 21h names (a code selector it wrote)
mega_i21:
    ; STKBALANCE-OK: a DISPATCH - the software arm builds the handler's far
    ; address under the CPU's own frame and retf's into it, which irets
    push ax
    mov al, 0x0B                    ; OCW3: the ISR...
    out 0x20, al
    in al, 0x20
    mov ah, al
    mov al, 0x0A                    ; ...and the IRR again
    out 0x20, al
    test ah, 2
    pop ax
    jnz .kbd
    push bp
    mov bp, sp
    test byte [bp+4], 4             ; the interrupted CS: an LDT selector is
    pop bp                          ;   a package's
    jz .kbd
    sub sp, 4
    push bp
    mov bp, sp
    push ds
    push si
    push ax
    mov ax, MEGA_SEL_LOW0
    mov ds, ax
    mov ax, [0x21 * 4]
    mov si, [0x21 * 4 + 2]
    call mega_swok                  ; no package's handler there: the
    jc .none                        ;   keyboard's, as before (d1)
    mov [bp + 2], ax
    mov [bp + 4], si
    pop ax
    pop si
    pop ds
    pop bp
    retf
.none:
    pop ax
    pop si
    pop ds
    pop bp
    add sp, 4
.kbd:
    jmp KERNEL_SEG:kbm_isr

; mega_swok - SI = a selector an IVT cell holds: CF = 0 it is a package's
; code (an LDT selector below A000h, present, executable), CF = 1 not.
; Keeps every register
mega_swok:
    test si, 4
    jz .no
    cmp si, 0xA000
    jae .no
    push ds
    push ax
    push si
    and si, 0xFFF8
    mov ax, MEGA_SEL_LDTD
    mov ds, ax
    mov al, [si + 5]
    and al, 0x98                    ; present, a segment, executable
    cmp al, 0x98
    pop si
    pop ax
    pop ds                          ; (POP writes no flag: the compare's
    je .r                           ;   equal is CF = 0, the answer)
.no:
    stc
.r:
    ret
mega_irv:
%assign mega_q 0x0A
%rep 6
    push word 0x100 | mega_q
    jmp near mega_svc
  %assign mega_q mega_q + 1
%endrep
%assign mega_q 0x70
%rep 8
    push word 0x100 | mega_q
    jmp near mega_svc
  %assign mega_q mega_q + 1
%endrep
%if $ - mega_irv != 14*6
 %error "mega_irv is six bytes a stub"
%endif

; mega_capon / mega_capoff - REAL MODE, DS = KERNEL_SEG, around an IRQ
; reflection: every IVT entry for IRQ2-7 that names kernel or driver code -
; the software vectors 0Ah-0Fh a ROM handler may raise, and the hardware ones
; 22h-27h the PIC delivers to in real mode - is a capture stub for the while,
; because that code is protected-mode code. What it caught is replayed through
; the IDT once we are back (mega_replay)
section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
mega_capon:
    pusha
    push es
    xor ax, ax
    mov es, ax
    mov [mega_irqpend], al
    mov al, [mega_capsw]            ; (AH = 0: BP below is the byte)
    push ax
    mov si, mega_capsave
    xor bp, bp                      ; (every cell a stub)
    mov bx, 0x0A*4                  ; IRQ2's software vector...
    call .pair
    pop bp                          ; ...and its hardware one - a SERVICE's
                                    ; takes only the cells real mode cannot
    mov bl, 0x22*4                  ; reach at all, an LDT selector left by
    call .pair                      ; mega_ivt_sync (KERN-MEGA-PLAN 14.125)
                                    ; (BH = 0: .pair left BX at 0x0A*4 + 24)
    mov ax, [es:0x33*4]             ; ...and int 33h, when it names a driver
    mov dx, [es:0x33*4+2]           ; image (KERN-MEGA-PLAN 14.117): the
    mov [si], ax                    ; PicoMEM's multiplexer hands each USB
    mov [si+2], dx                  ; mouse report to `int 33h AX=0060h`
                                    ; (SI = mega_c33sv: .pair stepped it
                                    ; over the twelve cells, which it follows)
    mov ax, dx                      ; from inside the IRQ this reflection
    dec ax                          ; runs, and USBMOUSE.DRV's handler is
    cmp ax, 0xA000 - 1              ; protected-mode code that calls the
    jae .n33                        ; kernel - so the report is CAUGHT here
                                    ; (a segment of 0, or a ROM's, is not
                                    ; below A000h - 1 less one)
    mov word [es:0x33*4], mega_cap33 ; and handed to it once we are back
    mov [es:0x33*4+2], ds           ; (mega_m33go) - DS = KERNEL_SEG, the
                                    ; header's precondition (-2, SPEC.md
                                    ; 136.10.1's size pass)
.n33:
    pop es
    popa
    ret
.pair:
    mov di, mega_cap2               ; six lines, the floppy's skipped
    mov cx, 6
.e:
    mov ax, [es:bx]
    mov dx, [es:bx+2]
    mov [si], ax
    mov [si+2], dx
    add si, 4
    cmp cx, 2                       ; the floppy, both vectors: IRQ6, the
    je .k                           ; fifth line of six
    mov ax, dx                      ; a ROM's: it runs in real mode as it is
    dec ax                          ; (and a segment of 0: one less is
    cmp ax, 0xA000 - 1              ; FFFFh, past A000h - 1 as a ROM's is)
    jae .k
    or bp, bp                       ; a service's hardware cell: a stub only
    jz .c                           ; for a SELECTOR - the kernel's mouse
    mov al, dl                      ; ISRs and a real segment stay live, and
    and al, 7                       ; a spurious IRQ7 the 8259 delivers past
    cmp al, 4                       ; its mask must not run SOUND.DRV's
    jne .k                          ; selector as a segment
    cmp dx, MEGA_LDT_FREE0 * 8
    jb .k
.c:
    mov word [es:bx], di
    mov [es:bx+2], ds               ; KERNEL_SEG, as above (-2)
.k:
    add bx, 4
    add di, 5
    loop .e
    ret
mega_capoff:                        ; (the BIOS has returned and its FLAGS
    pusha                           ; are in the frame: DF is ours to clear)
    push es
    xor ax, ax
    mov es, ax
    cld
    mov si, mega_capsave            ; the twelve cells as they were...
    mov di, 0x0A*4
    mov cx, 6*2
    rep movsw
    mov di, 0x22*4
    mov cl, 6*2
    rep movsw
    mov di, 0x33*4                  ; ...and int 33h, mega_c33sv being next
    movsw
    movsw
    jmp short mega_capon.n33        ; pop es / popa / ret (-1)
mega_cap2:                          ; five bytes a line: IRQ n -> bit n
%assign mega_q 2
%rep 6
    push ax
    mov al, 1 << mega_q
    jmp short mega_capc             ; (the last is a jump to the next byte:
  %assign mega_q mega_q + 1         ; every line the same length)
%endrep
mega_capc:
    ; STKBALANCE-OK: entered by a jump from a mega_cap2 stub, which pushed the AX popped here
%if mega_capc - mega_cap2 != 6*5
 %error "mega_capon steps mega_cap2 five bytes a line"
%endif
    or [cs:mega_irqpend], al        ; real mode: code is memory
%ifdef MEGA_DIAG
    inc word [cs:mega_fdcapn]       ; (the post-mortem's count, 14.125)
%endif
    pop ax
    iret
; mega_cap33 - int 33h for the length of an IRQ reflection, in REAL mode. AX =
; 0060h is a PicoMEM USB mouse report (DX the buttons, BX dx, CX dy, signed):
; summed into mega_m33* for mega_m33go. Anything else is nobody's here - the
; vector it replaced may be a SELECTOR (a driver hooked it in protected mode),
; which real mode cannot chain to - so it returns untouched
mega_cap33:
    cmp ax, 0x0060
    jne .x
    inc byte [cs:mega_m33n]
    mov [cs:mega_m33b], dx
    add [cs:mega_m33x], bx
    add [cs:mega_m33y], cx
.x:
    iret
mega_capsave times 12 dd 0
mega_c33sv  dw 0, 0                 ; int 33h across a reflection
%if mega_c33sv - mega_capsave != 12*4
 %error "mega_capoff copies mega_capsave and mega_c33sv as one run, and mega_capon finds mega_c33sv at SI"
%endif
mega_m33x   dw 0                    ; ...the reports it caught: dx, dy summed,
mega_m33y   dw 0
mega_m33b   dw 0                    ; the last buttons,
mega_m33n   db 0                    ; and how many (0 = none to deliver)
mega_irqpend db 0
mega_capsw  db 0                    ; 1: a SERVICE reflection's catch - the
                                    ; software vectors, int 33h, and only
                                    ; the hardware cells holding a selector

; mega_replay - PROTECTED MODE, after an IRQ reflection: each line a capture
; stub caught, delivered through its IDT gate, lowest line first
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_replay:
    push ax
    xor al, al
    xchg al, [mega_irqpend]
%ifdef MEGA_DIAG
    or al, al
    jz .none
    inc byte [mega_pmq+5]           ; lines caught and replayed (mega_rfsec)
.none:
%endif
    test al, 1 << 2
    jz .n3
    int 0x22
.n3:
    test al, 1 << 3
    jz .n4
    int 0x23
.n4:
    test al, 1 << 4
    jz .n5
    int 0x24
.n5:
    test al, 1 << 5
    jz .n7
    int 0x25
.n7:
    test al, 1 << 7
    jz .x
    int 0x27
.x:
    cmp byte [mega_m33n], 0         ; ...and a mouse report mega_cap33 caught
    je .x2
    call mega_m33go
.x2:
    pop ax
    ret

; mega_m33go - PROTECTED MODE, IF = 0, DS = KDATA: what mega_cap33 caught,
; delivered as the card would have - `int 33h` with AX = 0060h, DX the
; buttons, BX dx and CX dy - through a gate rebuilt from IVT 33h as it stands
; (the driver's image as a real segment if it hooked before the switch, its
; code selector if after; either moves with the image). Two reports in one
; reflection arrive as one, their sum held to a report's own range. Every
; register kept (KERN-MEGA-PLAN 14.117)
mega_m33go:
    pusha
    push es
    push word MEGA_SEL_IDT
    pop es
    mov bx, 0x33
    mov di, 0x33 * 8
    call COLD_SEG:mega_idt_gatef
    xor ax, ax
    mov [mega_m33n], al
    xchg ax, [mega_m33x]
    call .clamp
    xchg ax, bx
    xor ax, ax
    xchg ax, [mega_m33y]
    call .clamp
    xchg ax, cx
    mov dx, [mega_m33b]
    mov ax, 0x0060
    int 0x33
    pop es
    popa
    ret
.clamp:                             ; AX -> -127..127
    cmp ax, 127
    jle .lo
    mov ax, 127
.lo:
    cmp ax, -127
    jge .ok
    mov ax, -127
.ok:
    ret

; -----------------------------------------------------------------------------
; the PIC to MEGA_PIC_BASE, once at mega_enter and again only if a 286's BIOS
; re-initialised it during a reset (mega_r286). Never per reflection: ICW1
; resets the edge latches (mega_svc). The IMR the 8259 forgets is kept
; -----------------------------------------------------------------------------
; mega_pic_at - the same with AH = the base (megados.inc's mega_dropr could
; put the BIOS's 08h back with it). AL clobbered, AH = the base out - so
; mega_pic_pm returns AH = MEGA_PIC_BASE (no caller holds AH across it)
; -----------------------------------------------------------------------------
section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
mega_pic_pm:
    mov ah, MEGA_PIC_BASE
mega_pic_at:
    in al, 0x21
    push ax
    mov al, 0x11                    ; ICW1: edge, cascade, ICW4
    out 0x20, al
    mov al, ah                      ; ICW2: the base
    out 0x21, al
    mov al, 0x04                    ; ICW3: the slave on IRQ2
    out 0x21, al
    mov al, 0x01                    ; ICW4: 8086 mode
    out 0x21, al
    pop ax
    out 0x21, al
    ret

; mega_kdrain - the 8042's output buffer emptied, RIGHT AFTER an ICW1 (real
; mode or protected; AL clobbered). ICW1 resets the edge sense of every line,
; and the 8042 holds IRQ1/IRQ12 HIGH while a byte waits in its one buffer, so
; a byte that was there makes no new edge: nobody reads it, and the controller
; sends nothing more from the keyboard OR the mouse - both dead, IRQ0 and the
; drawing alive (KERN-MEGA-PLAN 14.62). Read straight after the ICW1 such a
; byte has no request behind it to go spurious, so dropping it is exact: one
; key or one packet byte lost, where leaving it loses both devices for good.
; A byte that comes after makes its edge and is delivered when its line opens
mega_kdrain:
    push cx
    mov cx, 16
.l:
    in al, 0x64
    test al, 1
    jz .x
    in al, 0x60
    loop .l
.x:
    pop cx
    ret

; mega_leds - the keyboard's lock lights from KB_FLAG (DS = the BDA): command
; EDh and the LED byte (bit 0 Scroll, 1 Num, 2 Caps = KB_FLAG bits 4-6), each
; ACK read here - unless the byte waiting is the PS/2 mouse's, which is left
; for IRQ12. 40:97's low bits follow, as the ROM keeps them.
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_leds:
    mov ax, [0x16]                  ; (AH = 40:17, which is all it wants)
    shr ah, 4
    and ah, 7
    and byte [0x97], 0xF8
    or [0x97], ah
    call mm_kbw                     ; (AL is not its input)
    jnz .out
    mov al, 0xED
    out 0x60, al
    call mega_kack
    call mm_kbw
    jnz .out
    mov al, ah
    out 0x60, al
    call mega_kack
.out:
    ret
mega_kack:                          ; wait for the keyboard's ACK and take it
    xor cx, cx
.w:
    in al, 0x64
    test al, 1
    jnz .got
    loop .w
    ret
.got:
    test al, 0x20                   ; the aux port's byte: not ours
    jnz .ret
    in al, 0x60
.ret:
    ret
section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)

; -----------------------------------------------------------------------------
; mega_t08 - the ROM's half of IRQ0, reached through sch_isr's
; `pushf / call far [sch_old08]` exactly as the ROM was: the tick at 40:6C and
; its midnight wrap, the floppy motor-off count at 40:40, the EOI, iret.
; int 1Ch, which the ROM calls from here, is NOT called: nothing in the tree
; hooks it outside DOS, which is real mode (KERN-MEGA-PLAN 2.7).
; -----------------------------------------------------------------------------
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_t08:
    push ax
    push dx
    push ds
    mov ax, MEGA_BDA
    mov ds, ax
    add word [0x6C], 1
    adc word [0x6E], 0
    cmp word [0x6E], 0x18
    jne .day
    cmp word [0x6C], 0xB0
    jne .day
    xor ax, ax
    mov [0x6C], ax
    mov [0x6E], ax
    mov byte [0x70], 1
.day:
    cmp byte [0x40], 0
    je .eoi
    dec byte [0x40]
    jnz .eoi
    and byte [0x3F], 0xF0           ; every motor off, as the ROM does
    mov al, 0x0C
    mov dx, 0x3F2
    out dx, al
.eoi:
    mov ax, MEGA_SEL_KDATA          ; (`.mega` is protected mode only, so the
    mov ds, ax                      ; kernel's data selector is a constant)
%ifdef MEGA_DIAG
    dec byte [mega_rfdiv]           ; once a second: the IRQ reflections' rate
                                    ; and cost, for the menu bar (mega_tell;
                                    ; MEGADIAG=1 only, KERN-MEGA-PLAN 14.65)
    jnz .eoi2
    mov byte [mega_rfdiv], 18
    call mega_rfsec
.eoi2:
%endif
    mov al, 0x20
    out 0x20, al
%ifndef NO_KBDWD
    call mega_kwd                   ; ...and after the EOI, the 8042's lost
%endif                              ; edge (KERN-MEGA-PLAN 14.64)
    pop ds
    pop dx
    pop ax
    iret

%ifndef NO_KBDWD
; -----------------------------------------------------------------------------
; mega_kwd - THE 8042's LOST-EDGE WATCHDOG (KERN-MEGA-PLAN 14.64, SPEC.md
; 96.45.2.5). The controller has ONE output buffer for the keyboard and the
; PS/2 mouse and holds IRQ1 or IRQ12 HIGH while a byte waits in it, sending
; nothing more from either; an ISA line is edge-triggered, so a byte whose
; edge an 8259 initialisation erased is never delivered and both devices are
; dead for the session. On a 286 every BIOS call kern_mega reflects is a CPU
; reset, and a BIOS that re-initialises the 8259 on that path erases whatever
; edge was pending - the Victory's does, and a hand on the mouse while the
; live resume makes its calls is a byte at one of those instants. 14.62's
; drains run at fixed moments; this runs on every tick.
;
; A byte is STRANDED when it is in the buffer, its line is UNMASKED at the
; PIC (IRQ1; or IRQ12 at the slave AND the cascade at the master), the
; master latches no request for it (IRR) and nothing is in service (ISR) -
; on TWO CONSECUTIVE TICKS, because a byte the controller has only just put
; there has OBF set before its pin is raised. A request that IS latched is
; delivered the moment the tick's iret puts IF back, so it cannot still be
; there a tick later. Every polled 8042 sequence on this kernel holds its
; line MASKED (hbm_wake, hbm_dosrun, mega_dwake) or runs with IF = 0 inside
; an ISR (mega_leds), so nothing a poll is waiting for is ever touched.
;
; The byte is RE-DELIVERED rather than dropped: `int` through the line's own
; gate, which is what the lost edge would have done - IRQ1's is kbm_isr on
; this kernel always (mega_ivt_sync rebuilds from 22h and makes gate 21h
; mega_i21, which sends an int from a GDT CS to kbm_isr), IRQ12's is whoever
; owns the vector, mou_p2_isr or a package. Their EOIs are no-ops here, the
; tick's own having gone and nothing else being in service. An AUX byte whose
; vector is the ROM's (its gate only EOIs, or reflects) is read and dropped.
; So a key is not lost and a packet does not desync, and a tick that misjudges
; a byte merely delivers it early: its ISR finds the buffer empty after.
;
; DS = KDATA, IF = 0, AX and DX free (mega_t08's). The common tick is one IN
; -----------------------------------------------------------------------------
mega_kwd:
    in al, 0x64
    test al, 1
    jz .x                           ; nothing waiting: every ordinary tick
    mov ah, al                      ; AH = the status, kept to the end
    mov dl, 0x02                    ; DL = its line at the master: IRQ1...
    test ah, 0x20
    jz .kb
    in al, 0xA1
    test al, 0x10                   ; IRQ12 masked at the slave: a poll's
    jnz .x
    mov dl, 0x04                    ; ...or the cascade, for an AUX byte
.kb:
    in al, 0x21
    test al, dl                     ; masked at the master: a poll's
    jnz .x
    mov al, 0x0A                    ; OCW3: the IRR
    out 0x20, al
    in al, 0x20
    test al, dl                     ; a request latched: its ISR will take
    jnz .x                          ; it at the iret
    mov al, 0x0B                    ; OCW3: the ISR...
    out 0x20, al
    in al, 0x20
    mov dh, al
    mov al, 0x0A                    ; ...and the IRR selected again, as the
    out 0x20, al                    ; 8259 is left everywhere else
    or dh, dh
    jnz .x                          ; something in service: not now
    push es
    mov dx, LOW_SEG
    mov es, dx
    mov dx, [ticks]                 ; [ticks] is the tick BEFORE this one
    dec dx                          ; (sch_isr counts after the chain), so
    cmp dx, [es:mega_kwdt]          ; the last sighting was the tick before
    je .lost                        ; if it is one less
    inc dx
    mov [es:mega_kwdt], dx          ; a first sighting: remembered
    pop es
.x:
    ret
.lost:
    pop es
%ifdef MEGA_E9
    push si
    mov si, mega_mkwd               ; "kern_mega: 8042 edge lost, 64=ss"
    call mm_puts
    mov al, ah
    call mm_hex2
    mov al, 10
    call mm_putc
    pop si
%endif
    test ah, 0x20
    jnz .aux
    int MEGA_PIC_BASE + 1           ; IRQ1's gate: kbm_isr
    ret
.aux:
    push es
    mov dx, MEGA_SEL_LOW0
    mov es, dx
    cmp word [es:0x74*4+2], 0xA000  ; IRQ12 the ROM's: no gate to deliver to
    pop es
    jae .drop
    int 0x74                        ; IRQ12's gate (the slave stays at 70h)
    ret
.drop:
    in al, 0x60
    ret
%ifdef MEGA_E9
mega_mkwd   db "kern_mega: 8042 edge lost, 64=", 0
%endif
%endif

%ifdef MEGA_DIAG                    ; the menu bar's RFL and Q lines (14.65)
; mega_rfsec - the second's IRQ reflections: twenty or more and nothing on the
; bar for fifteen seconds puts "RFL rrrr/s uuuu" up - the count and the
; average microseconds, in hex. A 286 leaves protected mode only by a reset,
; so a reflection is a trip through the BIOS's reset path, and a PicoMEM
; Sound Blaster takes one per 128-byte block: this is what that costs
; (KERN-MEGA-PLAN 10.3). DS = KDATA. Clobbers AX, DX
mega_rfsec:
    push bx
    cmp byte [mega_rfhold], 0
    je .open
    dec byte [mega_rfhold]
    jmp short .clr
.open:
    mov bx, [mega_rfn]
    cmp bx, 20
    jb .clr
    mov ax, [mega_rfsum]
    mov dx, [mega_rfsum+2]
    cmp dx, bx                      ; the quotient must fit a word
    jae .clr
    div bx                          ; AX = PIT counts a reflection
    mov dx, 838                     ; ...x 0.838 us
    mul dx
    mov bx, 1000
    cmp dx, bx
    jae .clr
    div bx
    mov [mega_rfus], ax
    mov ax, [mega_rfn]
    mov [mega_rfr], ax
    or byte [mega_tellq], 8 | 16    ; RFL, and the PicoMEM's line after it
    mov byte [mega_rfhold], 15
    mov ax, [mega_pmq]
    mov [mega_pmqs], ax
    mov ax, [mega_pmq+2]
    mov [mega_pmqs+2], ax
    mov ax, [mega_pmq+4]
    mov [mega_pmqs+4], ax
.clr:
    xor ax, ax
    mov [mega_pmq], ax
    mov [mega_pmq+2], ax
    mov [mega_pmq+4], ax
    mov [mega_rfn], ax
    mov [mega_rfsum], ax
    mov [mega_rfsum+2], ax
    pop bx
    ret

; mega_pmpre / mega_pmpost - an IRQ reflection's PicoMEM state, for the bar.
; The card's multiplexer works off a request list in its shared RAM, at ROM
; segment + 4356h (the firmware's IRQ_VAR_OFFS, 356h, in the 16K the BIOS
; maps after itself): one byte per source, [0] a DMA copy, [1] an audio IRQ
; (its Sound Blaster's), [2]-[5] network, mouse, keyboard, PC command. The
; ROM segment is the IVT handler's. Before: which sources were pending -
; counted [0] copies, [1] audio, [2] other - and the IMR the ROM will see
; [4], since its audio stub raises the SB's IRQ only on an unmasked line.
; After: an audio request that left no SB line caught [3] is the failure.
; DS = KDATA, interrupts off. Preserves everything
section .text                   ; (mega_pmpre runs in REAL mode)
mega_pmpre:
    push ax
    push bx
    push es
    mov byte [mega_pmaud], 0
    xor ax, ax                      ; REAL MODE (the reflection's half that
    mov es, ax                      ; calls the ROM): the IVT at 0:0, and the
    mov bl, [mega_rv]               ; ROM's RAM by its own segment. It was
    xor bh, bh                      ; read in protected mode through the ROM
    shl bx, 2                       ; segment AS A SELECTOR - an identity
                                    ; selector only until MC7 cut the GDT to
    mov ax, [es:bx+2]               ; the kernel's own, and a #GP(C800h) on
    mov word [mega_pmseg], 0        ; a PicoMEM ever since (2026-10-29)
    cmp ax, 0xC000
    jb .x
    cmp ax, 0xF000
    jae .x
    mov [mega_pmseg], ax
    mov es, ax
    cmp byte [es:0x4356], 0         ; a DMA copy
    je .n0
    inc byte [mega_pmq]
.n0:
    cmp byte [es:0x4357], 0         ; an audio IRQ
    je .n1
    inc byte [mega_pmq+1]
    mov byte [mega_pmaud], 1
.n1:
    mov ax, [es:0x4358]             ; anything else
    or ax, [es:0x435A]
    jz .n2
    inc byte [mega_pmq+2]
.n2:
    in al, 0x21
    mov [mega_pmq+4], al
.x:
    pop es
    pop bx
    pop ax
    ret
section .mega
mega_pmpost:
    cmp byte [mega_pmaud], 0
    je .x
    cmp byte [mega_irqpend], 0      ; asked for its SB's IRQ, and nothing
    jne .x                          ; of ours was raised
    inc byte [mega_pmq+3]
.x:
    ret

; mega_pit - AX = PIT channel 0's count, latched. Interrupts must be off
mega_pit:
    xor al, al
    out 0x43, al
    in al, 0x40
    mov ah, al
    in al, 0x40
    xchg al, ah
    ret

%endif

; -----------------------------------------------------------------------------
; mega_k09 - the ROM's half of IRQ1: scancode set 1 (the 8042 translates) to
; the BIOS's own buffer at 40:1E, with the shift state at 40:17, so that
; mega_i16 - and a reflected int 16h, were there ever one - read the same
; thing. Reached through kbm_isr's `jmp far [cs:kbm_old9]`.
; -----------------------------------------------------------------------------
mega_k09:
    pusha
    push ds
    push MEGA_SEL_KDATA             ; NOT port 60h: kbm_isr, the IDT's IRQ1
    pop ds                          ; gate, read it already and left the byte
    mov al, [kbm_kbyte]             ; here (SPEC.md 9.7.2) - one read, so an
    push MEGA_BDA                   ; emulated 8042 that loads its next byte
    pop ds                          ; on a read cannot lose one
    cmp al, 0xE0
    jne .note0
    or byte [0x96], 0x02            ; the ROM's own E0 flag (40:96 bit 1)
    jmp short .eoi
.note0:
    cmp al, 0xE1                    ; Pause is E1 1D 45 E1 9D C5, whose 1D
    jne .note1                      ; and 45 were a CTRL and a NUM LOCK make
    or byte [0x96], 0x01            ; that toggled it. The ROM's E1 flag
    jmp short .eoi                  ; (40:96 bit 0) swallows a 1D / 9D right
.note1:                             ; after an E1, and its pause bit (40:18
    mov ah, al                      ; bit 3) the 45 / C5 right after THAT -
    and ah, 0x7F                    ; each exactly one byte, so a keyboard
    test byte [0x96], 0x01          ; that sends no 45 (86Box's) costs no key
    jz .note15
    and byte [0x96], 0xFE
    cmp ah, 0x1D
    jne .note2
    or byte [0x18], 0x08
    jmp short .eoi
.note15:
    test byte [0x18], 0x08
    jz .note2
    and byte [0x18], 0xF7
    cmp ah, 0x45
    jne .note2
    jmp short .eoi
    ; THE LAYOUT IS FOR THE BRANCHES (kern_mega size pass 3): the shift and
    ; lock keys' arms and the EOI sit here, where the prefixes above and the
    ; ladders below reach them short, and every arm the ladders do not take
    ; follows in the order a key falls through them - a plain key's path
    ; takes no branch it did not, and drops each `jcc` nasm wrote as a short
    ; jump over a near one. The tail is three copies (.eoi, .eoi2, .eoi3)
.shift:                             ; E0 2A / E0 AA are the keyboard's fake
    test ah, 0x02                   ; shifts around a grey key: ignored (CL
    jz .shreal                      ; is 2Ah's 2 and 36h's 1, 1Dh's and
    test cl, 0x03                   ; 38h's 4 and 8)
    jnz .eoi
.shreal:
    test al, 0x80
    jnz .shbreak
    or [0x17], cl
    jmp short .eoi
.shbreak:
    not cl
    and [0x17], cl
    jmp short .eoi
.lock:                              ; a LOCK key, CL its bit in 40:17/18
    test al, 0x80
    jnz .lockup
    test [0x18], cl                 ; held: a repeat, not a press
    jnz .eoi
    or [0x18], cl
    xor [0x17], cl
    call mega_leds                  ; ...and the light, which is the HOST's
    jmp short .eoi                  ; to set: a keyboard never sets its own
.lockup:                            ; its break: no longer held (40:18, which
    not cl                          ; is what stops a typematic repeat
    and [0x18], cl                  ; toggling it again)
.eoi:
    mov al, 0x20
    out 0x20, al
    pop ds
    popa
    iret
.note2:
    mov ah, [0x96]
    and byte [0x96], 0xFD           ; E0 is spent by this code either way
    mov bl, al
    and bl, 0x7F                    ; BL = the key
    mov bh, 0
    ; --- the shift keys, make and break ---
    mov cl, 0x02                    ; left shift
    cmp bl, 0x2A
    je .shift
    mov cl, 0x01                    ; right shift
    cmp bl, 0x36
    je .shift
    mov cl, 0x04                    ; ctrl, either
    cmp bl, 0x1D
    je .shift
    mov cl, 0x08                    ; alt, either
    cmp bl, 0x38
    je .shift
    cmp bl, 0x46                    ; E0 46 / E0 C6 is CTRL+BREAK, not the
    jne .notbrk                     ; scroll lock: swallowed, as the ROM's
    test ah, 0x02                   ; (whose 1Bh nothing here hooks) puts
    jnz .eoi                        ; nothing a reader could see either
.notbrk:
    ; --- the lock keys, make and break: one ladder for both ---
    mov cl, 0x40                    ; caps lock
    cmp bl, 0x3A
    je .lock
    mov cl, 0x20                    ; num lock
    cmp bl, 0x45
    je .lock
    mov cl, 0x10                    ; scroll lock
    cmp bl, 0x46
    je .lock
    test al, 0x80
    jnz .eoi                        ; every other break is nothing
    test ah, 0x02
    jz .plain
    ; --- an E0 key: the grey cluster, keypad Enter and keypad / ---
    mov al, 0xE0
    cmp bl, 0x1C
    jne .e0slash
    mov ax, 0xE00D
    jmp .store
.e0slash:
    cmp bl, 0x35
    jne .e0grey
    mov ax, 0xE02F
    jmp .store
.e0grey:
    mov dh, [0x17]                  ; Ctrl+Alt + the GREY Del is the warm
    and dh, 0x0C                    ; boot as much as the keypad's is - it
    cmp dh, 0x0C                    ; went to the alt arm below and was typed
    jne .e0alt                      ; as A300 (KERN-MEGA-PLAN 14.146)
    cmp bl, 0x53
    je .cad
.e0alt:
    mov ah, bl
    test dh, 0x08                   ; alt + grey = (scan + 50h) << 8 (DH is
    jz .e0ctrl                      ; 40:17's ctrl and alt)
    add ah, 0x50
    xor al, al
    jmp .store
.e0ctrl:
    test dh, 0x04                   ; ctrl + grey: the ROM's 73h-93h codes,
    jnz .e0c                        ; E0 ASCII kept (int 16h AH=00h reads 0)
    jmp .store
.e0c:
    call mega_kctl
    jmp .store
.plain:
    mov dl, [0x17]
    ; Ctrl+Alt+Del: the ROM's warm boot, by the 8042's reset line (the key
    ; first: every other key leaves on one compare, and nothing past here
    ; reads DH before it writes it)
    cmp bl, 0x53
    jne .noreset
    mov dh, dl
    and dh, 0x0C
    cmp dh, 0x0C
    jne .noreset
.cad:
    push ds                         ; (mega_svc's int 19h tail, ES = the
    pop es                          ; BDA: no CMOS shutdown byte here, the
    jmp mega_svc.warm               ; ROM's Ctrl-Alt-Del clears none)
.f1112:                             ; F11, F12 (here, behind the warm boot's
                                    ; jump, so .noreset reaches .chars short)
    add bl, 0x85 - 0x57
    mov ah, bl
    test dl, 0x08
    jz .f1112s
    add ah, 6                       ; alt: 8Bh, 8Ch
    jmp .f1112o
.f1112s:
    test dl, 0x04
    jz .f1112h
    add ah, 4                       ; ctrl: 89h, 8Ah
    jmp .f1112o
.f1112h:
    test dl, 0x03
    jz .f1112o
    add ah, 2                       ; shift: 87h, 88h
.f1112o:
    xor al, al
    jmp .store
.noreset:
    mov si, bx                      ; SI = the key, for the tables
    cmp bl, 0x3B                    ; F1-F10: 3B-44
    jb .chars
    cmp bl, 0x44
    jbe .fkey
    cmp bl, 0x57                    ; F11, F12: 85h, 86h
    jb .pad
    cmp bl, 0x58                    ; ...and past them, nothing: a test made
    jbe .f1112                      ; here, after the warm boot's (53h's),
                                    ; not ahead of it, so a key that is
                                    ; nothing pays for it rather than a
                                    ; character - and it FALLS into the EOI
.eoi2:
    mov al, 0x20
    out 0x20, al
    pop ds
    popa
    iret
.fkey:
    mov ah, bl
    test dl, 0x08
    jz .fctrl
    add ah, 0x68 - 0x3B             ; alt: 68h-71h
    jmp .fout
.fctrl:
    test dl, 0x04
    jz .fshift
    add ah, 0x5E - 0x3B             ; ctrl: 5Eh-67h
    jmp .fout
.fshift:
    test dl, 0x03
    jz .fout
    add ah, 0x54 - 0x3B             ; shift: 54h-5Dh
.fout:
    xor al, al
    jmp .store
.pad:                               ; 47-56: the keypad (45h and 46h, the
    cmp bl, 0x53                    ; locks, never come here: the ladder
    ja .eoi2                        ; above takes both, make and break, and
                                    ; E0 46 before it; 54h-56h have no ASCII
                                    ; and no code)
    mov ah, bl
    xor al, al
    test dl, 0x04                   ; ctrl + keypad: its code, whatever the
    jz .padnc                       ; num lock says - ASCII 0
    call mega_kctl
    jmp .store
.padnc:
    mov dh, dl                      ; num lock...
    test dl, 0x03
    jz .padnl
    xor dh, 0x20                    ; ...xor shift
.padnl:
    test dh, 0x20
    jz .store                       ; a navigation key: ASCII 0
    mov al, [cs:mega_kpad + si - 0x47]
    jmp .store
.chars:                             ; 00h-39h (3Ah, caps lock, never comes
    mov ah, bl                      ; here: the lock ladder took it)
    test dl, 0x08
    jz .ctrl
    cmp bl, 0x1C                    ; ALT+ENTER IS NOT TYPED (14.119): no
    je .eoi2                        ; ROM's AH=00h hands it over, and here
                                    ; it read as KEY_ALTENTER itself, so every
                                    ; typematic repeat was another toggle and
                                    ; a bracket's own drain took it for Enter.
                                    ; kbd_ae's latch, an edge, carries the key
    xor al, al                      ; alt + a key: ASCII 0, the scan code
    cmp bl, 0x02                    ; ...and alt + 1-0, - and = are 78h-83h
    jb .store
    cmp bl, 0x0D
    ja .store
    add ah, 0x78 - 0x02
    jmp .store
.ctrl:
    mov al, [cs:mega_kbase + si]
    test dl, 0x04
    jz .shf
    cmp al, 'a'
    jb .ctrl2
    cmp al, 'z'
    ja .ctrl2
    sub al, 0x60                    ; ctrl + a letter: 1-26
    jmp .store
.ctrl2:
    cmp al, 0x0D
    je .store                       ; ctrl+Enter keeps its CR
    cmp al, 0x08
    jne .ctrl3
    mov al, 0x7F
    jmp .store
.ctrl3:
    ; ...and the rest of the ROM's control codes (KERN-MEGA-PLAN 14.110):
    ; ctrl + [ \ ] are 1Bh 1Ch 1Dh - ^] is Telnet's way into full screen and
    ; out (apps/telnet/tetxt.inc) - ctrl + 6 and - are 1Eh and 1Fh, and Esc
    ; and SPACE keep their ASCII. Every other ctrl key is ASCII 0
    cmp al, '['
    jb .ctrl4
    cmp al, ']'
    ja .ctrl4
    sub al, 0x40
    jmp .store
.ctrl4:
    cmp al, 0x1B
    je .store
    cmp al, ' '
    je .store
    mov ah, 0x1E
    cmp al, '6'
    je .ctrl5
    mov ah, 0x1F
    cmp al, '-'
    je .ctrl5
    mov ah, 0                       ; (AH is the scan code again below)
.ctrl5:
    mov al, ah
    mov ah, bl
    jmp .store
.shf:
    mov dh, dl
    and dh, 0x03                    ; shift...
    cmp al, 'a'
    jb .shf2
    cmp al, 'z'
    ja .shf2
    test dl, 0x40                   ; ...xor caps, for a letter
    jz .shf2
    xor dh, 0x03
.shf2:
    or dh, dh
    jz .store
    mov al, [cs:mega_kshift + si]
.store:
    or ax, ax
    jz .eoi3
    mov bx, [0x1C]                  ; the tail, and the slot after it
    mov si, bx
    inc si
    inc si
    cmp si, [0x82]
    jb .wrap
    mov si, [0x80]
.wrap:
    cmp si, [0x1A]
    je .eoi3                        ; full: the ROM beeps, this drops
    mov [bx], ax
    mov [0x1C], si
.eoi3:
    mov al, 0x20
    out 0x20, al
    pop ds
    popa
    iret

; the unshifted and the shifted ASCII for scan codes 00h-39h (SPACE is 39h),
; and the keypad's digits for 47h-53h. Anything past 39h but the keypad and
; the function keys has no ASCII on the ROM either
mega_kbase:
    db 0, 0x1B, '1234567890-=', 0x08, 0x09
    db 'qwertyuiop[]', 0x0D, 0
    db 'asdfghjkl;', "'", '`', 0, '\'
    db 'zxcvbnm,./', 0, '*', 0, ' '
mega_kshift:
    db 0, 0x1B, '!@#$%^&*()_+', 0x08, 0
    db 'QWERTYUIOP{}', 0x0D, 0
    db 'ASDFGHJKL:"~', 0, '|'
    db 'ZXCVBNM<>?', 0, '*', 0, ' '
mega_kpad:
    db '789-456+1230.'

; mega_kctl - AH = a key 47h-53h (keypad or grey cluster) with CTRL held:
; AH becomes the ROM's ctrl code for it (Ctrl+Left 73h, Ctrl+Right 74h,
; Ctrl+End 75h, Ctrl+PgDn 76h, Ctrl+Home 77h, Ctrl+PgUp 84h, the enhanced
; 8Dh-93h for the rest). Any other AH is kept, and so is every other
; register.
mega_kctl:
    cmp ah, 0x47
    jb .out
    cmp ah, 0x53
    ja .out
    push bx
    mov bl, ah
    mov bh, 0
    mov ah, [cs:mega_kctab + bx - 0x47]
    pop bx
.out:
    ret

mega_kctab:
    db 0x77, 0x8D, 0x84, 0x8E, 0x73, 0x8F, 0x74, 0x90, 0x75, 0x91, 0x76
    db 0x92, 0x93
%if mega_kshift - mega_kbase != 0x3A || mega_kpad - mega_kshift != 0x3A
 %error "mega_k09's tables are one byte a scan code, 00h-39h"
%endif

; -----------------------------------------------------------------------------
; mega_i16 - int 16h, natively, over the buffer mega_k09 fills
; AH = 00h/10h read (waits), 01h/11h peek (ZF = 1 empty), 02h/12h the shift
; state, 05h store CX. Anything else returns with AX unchanged, which is what
; a ROM without the function does.
; -----------------------------------------------------------------------------
mega_i16:
    push bp
    mov bp, sp                      ; [bp+2] IP, [bp+4] CS, [bp+6] FLAGS
    push bx
    push si
    push ds
    mov bx, MEGA_BDA
    mov ds, bx
    mov si, ax                      ; SI's high byte = the function
    mov bl, ah                      ; 00h-02h and their 10h-12h twins as
    and bl, 0xEF                    ; one: bit 4 is the only one they differ
    cmp bl, 0x01                    ; in, and nothing else lands on 0-2
    je .peek
    jb .get
    cmp bl, 0x02
    je .shift
    cmp ah, 0x05                    ; (05h only - 15h is no function here)
    jne .out                        ; (the store falls in, and the readers
                                    ; follow the iret: kern_mega size pass 3)
.put:
    mov bx, [0x1C]
    mov si, bx
    inc si
    inc si
    cmp si, [0x82]
    jb .pw
    mov si, [0x80]
.pw:
    cmp si, [0x1A]
    mov al, 1                       ; AL = 1: full
    je .out
    mov [bx], cx
    mov [0x1C], si
    xor al, al
.out:
    pop ds
    pop si
    pop bx
    pop bp
    iret
.get:
    cli
    mov bx, [0x1A]
    cmp bx, [0x1C]
    jne .have
    sti
    hlt                             ; the tick or the key wakes it
    jmp .get
.have:
    mov ax, [bx]
    inc bx
    inc bx
    cmp bx, [0x82]
    jb .gw
    mov bx, [0x80]
.gw:
    mov [0x1A], bx
    sti
    jmp short .e0
.peek:
    mov bx, [0x1A]
    cmp bx, [0x1C]
    jne .pfull
    or word [bp+6], 0x0040          ; ZF = 1: empty
    jmp .out
.pfull:
    and word [bp+6], ~0x0040
    mov ax, [bx]
.e0:                                ; (both readers: kern_mega size pass 1)
    test si, 0xF000                 ; AH = 00h: an E0 ASCII reads as 0
    jnz .out
    cmp al, 0xE0
    jne .out
    xor al, al
    jmp .out
.shift:
    mov al, [0x17]
    cmp ah, 0x12
    jne .out
    mov ah, [0x18]
    jmp .out

; -----------------------------------------------------------------------------
; the BIOS's software services, 10h-1Fh: sixteen stubs of five bytes, each
; `push imm8 vector / jmp near mega_svc`
; -----------------------------------------------------------------------------
section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_ss:
%assign mega_v 0x10
%rep 16                             ; (five bytes a stub, no padding:
    push byte mega_v                ; kern_mega size pass 1 - it was eight)
    jmp near mega_svc
  %assign mega_v mega_v + 1
%endrep
%if $ - mega_ss != 16*5
 %error "mega_ss is five bytes a stub"
%endif

; the exceptions, 00h-0Fh, seven bytes each (eight until kern_mega size pass 1). 8 and 10-14 arrive with an
; error code under the return address; the rest do not, and their stub pushes
; a 0 in its place, so mega_fault always sees [vector] [error] [IP] [CS] [FLAGS]
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_xs:
%assign mega_v 0
%rep 16
 %if mega_v == 0x0B
    jmp COLD_SEG:mega_npx           ; #NP: O8's reload route first (14.143);
    times 2 nop                     ; five bytes, so the stub's seven hold it
 %elif mega_v == 8 || (mega_v >= 10 && mega_v <= 14)
    push byte mega_v
    jmp near mega_fault
    times 2 nop
 %else
    push byte 0
    push byte mega_v
    jmp near mega_fault
 %endif
  %assign mega_v mega_v + 1
%endrep
%if $ - mega_xs != 16*7
 %error "mega_xs is seven bytes a stub"
%endif

mega_unh:                           ; a software interrupt nothing handles
    push byte 0                     ; (the vector is not known here; the
    push byte -1                    ; reporter prints FF)
    jmp mega_fault

mega_eoi2:                          ; an IRQ the ROM owned and nothing now
    push ax                         ; does: dismissed
    mov al, 0x20
    out 0xA0, al
    out 0x20, al
    pop ax
    iret
mega_eoi1:
    push ax
    mov al, 0x20
    out 0x20, al
    pop ax
    iret

; -----------------------------------------------------------------------------
; mega_nmi - vector 2, which real mode gives the BIOS and this IDT gave the
;            fault reporter: the Victory 286 stopped on it mid-copy, C: to B:
;
; The AT BIOS's handler is the model. Port 61h says which line latched - bit 7
; a parity check, bit 6 an I/O channel check - and neither is a spurious NMI,
; which it dismisses. A latched one it reports, and so does a MEGADIAG=1
; build (KERN-MEGA-PLAN 14.65; the shipped one says nothing): [mega_nmi61] and
; the count go to the menu bar from ui_task (mega_nmitell), where drawing is
; legal, since an NMI can land inside anything. The latch is cleared by
; pulsing the source's disable bit (61h bit 2 parity, bit 3 channel check),
; and after MEGA_NMIMAX of them both stay off - the BIOS's own "shut off NMI"
; answer - so a line held asserted cannot loop us here. Bits 4-7 read status
; and ignore a write; bits 0-1 are the speaker's and are written back as read
; -----------------------------------------------------------------------------
MEGA_NMIMAX equ 8
mega_nmi:
    push ax
    push ds
    mov ax, MEGA_SEL_KDATA          ; (an IDT gate: protected mode only)
    mov ds, ax
    in al, 0x61
    test al, 0xC0
    jz .out                         ; spurious: nothing latched
%ifdef MEGA_DIAG                    ; ([mega_nmi61] is mega_nmitell's alone)
    mov [mega_nmi61], al
    push bp                         ; WHERE it landed, which a parity NMI
    mov bp, sp                      ; reaches a few cycles after the read
    mov ax, [bp+6]                  ; that tripped it: [bp+6] IP, [bp+8] CS
    mov [mega_nmiip], ax
    mov ax, [bp+8]
    mov [mega_nmics], ax
    pop bp
    mov al, [mega_fdbusy]           ; ...and if a native floppy transfer was
    mov [mega_nmifd], al            ; in flight, its DMA: the CPU sits in
    or al, al                       ; mega_fdirq's hlt then, so the read that
    jz .nofd                        ; tripped parity was the 8237's
    mov ax, [mega_fdlin]
    mov [mega_nmilin], ax
    mov al, [mega_fdlin+2]
    mov [mega_nmilin+2], al
    mov al, [mega_fdop]
    mov [mega_nmiop], al
    mov al, [mega_fdn]
    mov [mega_nmisn], al
.nofd:
    or byte [mega_tellq], 1         ; ...and on the menu bar (MEGADIAG=1)
    mov al, [mega_nmi61]
%endif
    inc byte [mega_nmin]
    and al, 0x0F                    ; the writable half, as it reads
    mov ah, al
    or al, 0x0C                     ; both sources off: clears both latches
    out 0x61, al
    cmp byte [mega_nmin], MEGA_NMIMAX
    jae .out                        ; ...and they stay off
    mov al, ah
    out 0x61, al                    ; ...or back as they were
.out:
    pop ds
    pop ax
    iret

; mega_tell - ui_task, with nothing held: what an interrupt or a reset path
; could only note, on the menu bar ([mega_tellq] bit 0 an NMI, bit 1 the
; floppy's BDA bytes moved across a 286 reset; bit 7 is not a request).
; **Bit 6, a package closed for faulting, is the only one a shipped kern_mega
; sets** - the rest are MEGADIAG=1's field readings (KERN-MEGA-PLAN 14.65),
; and a shipped build's mega_tell is two instructions in front of mega_fkdo
; (kern_mega size pass 3)
%ifdef MEGA_DIAG
mega_tell:
    test byte [mega_tellq], 0x40    ; a package that faulted: closed first,
    jz .nofk                        ; and its toast goes over whatever is up
    call mega_fkdo                  ; (KERN-MEGA-PLAN 14.42)
.nofk:
    cmp word [toast_on], 0          ; one line at a time: a toast up (or
    je .go                          ; wanted) keeps the rest queued
    ret
.go:
    test byte [mega_tellq], 1
    jz .nonmi
    and byte [mega_tellq], 0xFE
    jmp mega_nmitell
.nonmi:
    test byte [mega_tellq], 2
    jz .x
    and byte [mega_tellq], 0xFD
    pusha
    push es
    mov di, mega_rsts + 7           ; "RST 3E aa>bb 3F cc>dd"
    mov al, [mega_fdpre]
    call mega_hexb
    inc di
    mov al, [mega_fdpost]
    call mega_hexb
    add di, 4
    mov al, [mega_fdpre+1]
    call mega_hexb
    inc di
    mov al, [mega_fdpost+1]
    call mega_hexb
    mov si, mega_rsts
    jmp mega_nmitell.say
.x:
    test byte [mega_tellq], 8
    jz .x3
    and byte [mega_tellq], 0xF7
    pusha
    push es
    mov di, mega_rfs + 4            ; "RFL rrrr/s uuuu"
    mov al, [mega_rfr+1]
    call mega_hexb
    mov al, [mega_rfr]
    call mega_hexb
    add di, 3
    mov al, [mega_rfus+1]
    call mega_hexb
    mov al, [mega_rfus]
    call mega_hexb
    mov si, mega_rfs
    jmp mega_nmitell.say
.x3:
    test byte [mega_tellq], 16
    jz .x4
    and byte [mega_tellq], 0xEF
    pusha
    push es
    mov di, mega_pms + 2            ; "Q cc ss oo bb vv rr"
    mov si, mega_pmqs
    mov cx, 6
.q:
    lodsb
    push cx
    call mega_hexb
    pop cx
    inc di
    loop .q
    mov si, mega_pms
    jmp mega_nmitell.say
.x4:
    test byte [mega_tellq], 4
    jz .y
    and byte [mega_tellq], 0xFB
    pusha
    push es
    mov di, mega_fdrs + 12          ; "FDC RESET R nn F nn"
    mov al, [mega_fdrst]
    call mega_hexb
    add di, 3
    mov al, [mega_fdrst+1]
    call mega_hexb
    mov si, mega_fdrs
    jmp mega_nmitell.say
.y:
    test byte [mega_tellq], 0x20    ; the DOS park's trip (megados.inc)
    jz .z
    and byte [mega_tellq], 0xDF
    jmp mega_dtell
.z:
    ret
%endif

%ifdef MEGA_DIAG
; mega_nmitell - the NMI on the menu bar, once per batch. "NMI 61h=XX x N"
; - the port says which line; N how many so far
mega_nmitell:
    pusha
    push es
    cmp byte [mega_nmifd], 0
    je .cs
    mov di, mega_nmid + 4           ; "NMI ss W llllll nn": the floppy DMA
    mov al, [mega_nmi61]
    call mega_hexb
    mov al, 'R'
    cmp byte [mega_nmiop], 3
    jne .op
    mov al, 'W'
.op:
    mov [di+1], al
    add di, 3
    mov al, [mega_nmilin+2]
    call mega_hexb
    mov al, [mega_nmilin+1]
    call mega_hexb
    mov al, [mega_nmilin]
    call mega_hexb
    inc di
    mov al, [mega_nmisn]
    call mega_hexb
    mov si, mega_nmid
    jmp short .say
.cs:
    mov di, mega_nmis + 4           ; "NMI ss xnn cccc:iiii"
    mov al, [mega_nmi61]
    call mega_hexb
    add di, 2
    mov al, [mega_nmin]
    call mega_hexb
    inc di
    mov al, [mega_nmics+1]
    call mega_hexb
    mov al, [mega_nmics]
    call mega_hexb
    inc di
    mov al, [mega_nmiip+1]
    call mega_hexb
    mov al, [mega_nmiip]
    call mega_hexb
    mov si, mega_nmis
.say:
    push ds
    pop es
    mov cx, 182                     ; ten seconds: long enough to photograph
    KDOOR toast_show
    call KERNEL_SEG:mega_putsf      ; ...and the debug port (the line is the
                                    ; kernel's DATA, which `.mega`'s CS cannot
                                    ; read: the low writer does), with how many
    mov al, ' '                     ; 286 resets the session has made
    call mm_putc
    mov ax, [mega_rstn]
    call mm_hex4
    mov al, 10
    call mm_putc
    pop es
    popa
    ret

; mega_hexb - AL as two hex digits at [DI], DI past them. Clobbers AX
mega_hexb:
    mov ah, al
    shr al, 4
    call .nib
    mov al, ah
.nib:
    and al, 0x0F
    add al, '0'
    cmp al, '9'
    jbe .put
    add al, 'A' - '9' - 1
.put:
    mov [di], al
    inc di
    ret
section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
TOASTSTR mega_nmis, "NMI ss xnn cccc:iiii"
TOASTSTR mega_nmid, "NMI ss W llllll nn"
TOASTSTR mega_rsts, "RST 3E aa>bb 3F cc>dd"
TOASTSTR mega_fdrs, "FDC RESET R nn F nn"
TOASTSTR mega_rfs, "RFL rrrr/s uuuu"
TOASTSTR mega_pms, "Q cc ss oo bb vv rr"
mega_rfdiv  db 18                   ; ticks to the next mega_rfsec
mega_fdpre  dw 0                    ; 40:3E/3F before a 286 reset...
mega_fdpost dw 0                    ; ...and the first different after one
%endif ; MEGA_DIAG

; -----------------------------------------------------------------------------
; mega_fault - every exception: a #GP or #DB completed (mega_gpfix, mega_db),
; a package's fault closed (mega_fkill), or reported and stopped
; in:       [SP] = vector, [SP+2] = error code (0 where the CPU gives none),
;           then the IP, CS and FLAGS the fault pushed
; -----------------------------------------------------------------------------
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_fault:
    cli
    pusha                           ; [SP] DI SI BP SP BX DX CX AX, then the
    push ds                         ; vector
    push es
    mov bp, sp
    mov ax, MEGA_SEL_KDATA
    mov ds, ax
%ifdef MEGA_TRAPLOG
    cmp byte [bp+20], 0x0D          ; MEGATRAP=1: every #GP to E9 before it is
    jne .nolog                      ; fixed up or reported (mega_tlog)
    call mega_tlog
.nolog:
%endif
    cmp byte [bp+20], 0x0D
    je mega_gpfix                   ; a far transfer to an image's DATA segment
    cmp byte [bp+20], 0x01
    je mega_db                      ; mega_null0's step
mega_report:                        ; is finished there, not reported
    call mega_fkill                 ; a PACKAGE's fault closes the package and
                                    ; does not come back (KERN-MEGA-PLAN 14.42)
%ifdef MEGA_E9                      ; the whole frame to the debug port: a
    mov si, mega_mflt               ; shipped kernel has the glass line below
    call mm_puts
    mov ax, [bp+20]                 ; the vector
    call mm_hex2
    mov si, mega_mfst
    call mm_puts
    mov cx, 16                      ; sixteen words of whatever the CPU left: the
    lea bx, [bp+22]                 ; error code (or IP), IP, CS, FLAGS, ...
.st:
    mov ax, [ss:bx]
    call mm_hex4
    mov al, ' '
    call mm_putc
    inc bx
    inc bx
    loop .st
    mov si, mega_mreg
    call mm_puts
    mov cx, 10                      ; ES DS DI SI BP SP BX DX CX AX
    mov bx, bp
.rg:
    mov ax, [ss:bx]
    call mm_hex4
    mov al, ' '
    call mm_putc
    inc bx
    inc bx
    loop .rg
    mov ax, ss
    call mm_hex4
    mov al, 10
    call mm_putc
%endif
    ; --- ...and on the GLASS: one line under the menu bar, through
    ; font_run, the way KFZTRACE's strip is drawn (sched.inc). Once only: a
    ; fault inside the drawing comes back here, and the second time the
    ; first one's line is what stays (MEGA_E9 builds dump each to E9 too).
    ; [mega_infault] and mega_fbuf are also how the harness learns of it
    ; (tools/os88bochs.py's Box.fault), so both are set before the drawing
    cmp byte [mega_infault], 0
    jne .dead
    mov byte [mega_infault], 1
    push ds
    pop es
    mov di, mega_fbuf + MEGA_FB_V
    mov ax, [bp+20]                 ; the vector
    call mega_bhex2
    mov di, mega_fbuf + MEGA_FB_E
    mov ax, [bp+22]                 ; the error code
    call mega_bhex4
    scasw                           ; DI to MEGA_FB_C: mega_bhex* leave it
    scasw                           ; after their digits, and mega_fbuf's
                                    ; fields stand 8, 5 and 8 apart from
                                    ; MEGA_FB_E (" at ", ":", " sp "; ES =
                                    ; DS: SCASW only reads the buffer)
    mov ax, [bp+26]                 ; CS
    call mega_bhex4
    inc di                          ; MEGA_FB_I
    mov ax, [bp+24]                 ; IP
    call mega_bhex4
    scasw                           ; MEGA_FB_S
    scasw
    mov ax, [bp+10]                 ; SP as pusha saw it
    call mega_bhex4
    mov byte [gfx_lock_flag], 0     ; whatever the fault interrupted, nobody
    mov word [wm_clip_n], 0         ; is drawing now
    mov byte [gfx_dis], 0
    mov cx, 8
    mov dx, MBAR_H + 8
    mov si, mega_fbuf
    mov ax, (CWHITE << 8) | CBLACK
    call KERNEL_SEG:cw_font_run
.dead:
    hlt
    jmp .dead

; -----------------------------------------------------------------------------
; mega_fkill - A FAULT IN A PACKAGE CLOSES THE PACKAGE (KERN-MEGA-PLAN 14.42)
;
; mega_report's first act. Returns when the fault is the kernel's - or nobody's
; it can name - and today's screen follows; never returns when it is a
; package's, which it closes. In: BP = mega_fault's frame (ES DS DI SI BP SP BX
; DX CX AX, vector, error, IP, CS, FLAGS at [ss:bp]).
;
; WHOSE: the faulting CS is a package's code (an LDT alias or a pair's code
; half: mega_cs2ds gives its data segment S), and S is a package instance's
; region, the region being loaded ([ld_base]), or inside a claim an instance
; owns (an overlay, a part). A GDT CS - the kernel, `.cold`, `.mega`, a BIOS -
; is never a package's, and a driver's or a module's image is no instance's.
; A kernel routine faulting on a pointer a package handed it stays FATAL: the
; kernel frame that faulted may hold a lock or be half way through a table,
; and nothing records which.
;
; WHERE TO: the running task's innermost CATCH (mega_pcin_*), which
; wm_pkgcall and the loader's entry call push around every far call into a
; package. The catch must name the same instance and be ABOVE the fault on the
; stack; then the package's frames are dropped and the call returns CF = 1 as
; if the callback had refused - the kernel frames under it are intact, because
; nothing between the catch and the fault is kernel code. With no catch, a
; package's own WORKER is killed outright through inst_task_die. Anything else
; (the UI task outside a callback, the FSXF_RATE hook inside IRQ0, the
; scheduler locked) is fatal.
;
; NO LOOPS: a fault in an instance already being closed is the same incident
; (at most MEGA_FKCAS of them); a fault in ANY package while another is being
; closed, or within MEGA_FKGAP ticks of the last incident's start, is fatal.
; -----------------------------------------------------------------------------
MEGA_FKINST equ 12                  ; INST_MAX and TOAST_MAX + 1, which are
MEGA_FKMSG  equ 25                  ; defined after this file (kernel.asm checks)
MEGA_FKCAS  equ 8                   ; faults one incident may take
MEGA_FKGAP  equ 55                  ; ticks (3 s) before another may begin
MEGA_FKVEC  equ 0x38F9              ; vectors 0 3 4 5 6 7 0B 0C 0D: the ones a
                                    ; program's own instruction raises
mega_fkill:
    push word MEGA_SEL_KDATA
    pop ds
    mov byte [mega_n0], 0           ; a reported fault never finishes a step of
                                    ; mega_null0's: none is pending after it
    push word LOW_SEG               ; ES = .lowbss throughout
    pop es
    mov bx, [bp+20]                 ; --- the vector: a program's own
    cmp bx, 0xFFFF                  ; (FF: a software interrupt nobody
    je .vok                         ; handles, mega_unh)
    cmp bx, 16
    jae .ret
    mov cl, bl
    inc cx                          ; (CL = BL + 1, at most 16: the vector's
    mov ax, MEGA_FKVEC              ; bit is the last one out, into CF)
    shr ax, cl
    jnc .ret
.vok:
    cmp word [sch_rbusy], 0         ; the rate hook in flight, or the
    jne .ret                        ; scheduler locked ([sch_lock], the next)
    mov ax, [bp+26]                 ; --- the code: a package's, by its pair
    call mega_fattr                 ; or its BASE (14.140): DI = the record,
    jc .ret                         ; DX = its region
    ; --- the catch
    mov bl, [sch_cur]
    xor bh, bh
    add bx, bx
    mov si, [es:bx+mega_pcj]
    or si, si
    jz .nocatch
    mov ax, [es:si-4]               ; the far return into the kernel that the
    mov cx, [es:si-2]               ; call pushed just under the catch
    cmp ax, ..@mega_pcret_w
    jne .catl
    cmp cx, KERNEL_SEG
    je .catok
.catl:
    cmp ax, ..@mega_pcret_l
    jne .ret                        ; overwritten: no way home
    cmp cx, COLD_SEG
    jne .ret
.catok:
    mov ax, ss                      ; ...and the fault is above it on the
    cmp ax, LOW_SEG                 ; same stack (a package on a stack of its
    jne .catst                      ; own is unwound all the same)
    cmp bp, si
    jae .ret
.catst:
    mov ax, [es:si+6]               ; the image the catch called into: the
    cmp ax, dx                      ; faulting one's region, or one of its
    je .catme                       ; overlays or parts
    push di
    push dx
    call mega_fown                  ; DX = ITS region
    mov ax, dx
    pop dx
    pop di
    jc .ret                         ; (POP and MOV keep CF)
    cmp ax, dx
    jne .ret
.catme:
    mov cl, 1                       ; CL = 1 unwind
    jmp short .inc
.ret:                               ; (HERE, mid-routine and not at its end:
    push word MEGA_SEL_KDATA        ; every one of the sixteen refusals
    pop ds                          ; reaches it by a SHORT jump, where the
    ret                             ; end cost each a synthesized 5-byte pair
                                    ; - kern_mega size pass 3, -48)
.nocatch:
    mov al, [sch_cur]               ; no catch: only the instance's own
    or al, al                       ; worker may be killed
    jz .ret
    cmp al, [di+I_TASK]
    jne .ret
    mov ax, ss                      ; ...on its own stack
    cmp ax, LOW_SEG
    jne .ret
    xor cl, cl                      ; CL = 0 the worker
    ; --- the incident
.inc:
    mov ax, di
    sub ax, inst_tab
    shr ax, 5
    inc ax                          ; AL = slot + 1
    cmp byte [es:mega_fkslot], 0
    je .new
    cmp al, [es:mega_fkslot]        ; one is being closed: this must be it
    jne .ret
    cmp dx, [es:mega_fks]
    jne .ret
    inc byte [es:mega_fkn]
    cmp byte [es:mega_fkn], MEGA_FKCAS
    ja .ret
    jmp short .go
.new:
    cmp byte [es:mega_fkn], 0       ; the first ever, or long enough after
    je .first                       ; the last
    mov bx, [ticks]
    sub bx, [es:mega_fkt]
    cmp bx, MEGA_FKGAP
    jb .ret
.first:
    mov [es:mega_fkslot], al
    mov [es:mega_fks], dx
    mov bx, [ticks]
    mov [es:mega_fkt], bx
    mov byte [es:mega_fkn], 1
    push cx
    call mega_fkmsg_mk              ; the toast and the E9 line, once
    call COLD_SEG:mega_fkivt        ; ...and the vectors it held, the
    pop cx                          ; machine's again (14.141)
.go:
    or byte [mega_tellq], 0x40      ; ui_task closes it and says so
    cmp byte [di+I_STATE], 1        ; dying from here: its own API calls
    jne .st                         ; refuse, its worker leaves at its next
    mov byte [di+I_STATE], 2        ; OSAPI_TASK_ALIVE
.st:
    or cl, cl
    jz .worker
    cmp word [es:si-4], ..@mega_pcret_l
    je .unwind                      ; the loader aborts the launch itself
    mov bx, di
    sub bx, inst_tab
    shr bx, 4                       ; the slot x 2
    mov [es:bx+mega_fkq], dx        ; a callback: ui_task tears it down
.unwind:
    xor dl, dl                      ; DL = 1: the callback took the gfx lock,
    mov al, [sch_cur]               ; and nothing above will give it back
    cmp byte [gfx_lock_flag], 0
    je .nolk
    cmp al, [gfx_lock_own]
    jne .nolk
    cmp byte [es:si+4], 0           ; held at the call...
    je .lk
    cmp al, [es:si+5]               ; ...by us: the caller's, it stays
    je .nolk
.lk:
    inc dx
.nolk:
    mov bx, [es:si+2]               ; the callback's SI, as it was handed
    mov ax, LOW_SEG
    cli
    mov ss, ax
    lea sp, [si-4]                  ; the far return, on top
    sti
    push bx
    or dl, dl
    jz .ul
    mov bp, gfx_unlock
    call KERNEL_SEG:mega_tcall
.ul:
    pop si
    mov ax, MEGA_SEL_KDATA
    mov ds, ax
    mov es, ax
    xor ax, ax
    xor bx, bx
    xor cx, cx
    xor dx, dx
    xor di, di
    xor bp, bp
    cld
    stc                             ; "refused": an entry proc's abort
    retf
.worker:
    lea ax, [bp+30]                 ; the worker's SP at the fault
    cli
    mov sp, ax
    sti
    mov al, [sch_cur]
    cmp byte [gfx_lock_flag], 0
    je .wnl
    cmp al, [gfx_lock_own]
    jne .wnl
    mov bp, gfx_unlock              ; a lock the dead worker held would
                                    ; wedge every draw (and the close
                                    ; pass inst_task_die posts takes it)
    call KERNEL_SEG:mega_tcall
.wnl:
    push word MEGA_SEL_KDATA
    pop es
    cld
    jmp KERNEL_SEG:inst_task_die    ; DI = the record; never returns. It
                                    ; posts the close and exits: nothing
                                    ; deep runs on the stack that faulted

; mega_fattr - AX = a CODE selector -> DI = the package instance it is the
; code of, DX = that instance's region; CF = 1 nobody's (KERN-MEGA-PLAN
; 14.140): an image's pair (mega_cs2ds, mega_fown), else the instance whose
; memory its base lies in (mega_fbown). A GDT selector is the kernel's.
; mega_fkill's for the faulting CS and mega_fkivt's for a vector. ES =
; .lowbss, DS = the kernel's data. Clobbers AX, BX, CX, SI
mega_fattr:
    test al, 4
    jz mega_fown.no                 ; a GDT selector
    push ax
    call mega_cs2ds                 ; AX = S
    jc .b
    call mega_fown                  ; DI = the record, DX = its region
.b:
    pop ax                          ; (POP keeps CF: either miss is the
    jc mega_fbown                   ;   block walk's to answer)
    ret
mega_fattrf:                        ; (mega_fkivt's, from `.cold`)
    call mega_fattr
    retf

; the cells mega_mxtinit copies into mega_ivts and mega_fkivt puts back: the
; NMI's and the software vectors a package may take (mega_i21's 21h and
; mega_swv's 2Fh, 31h, 34h-3Dh)
MEGA_FKVN   equ 14
; mega_fbown - AX = a CODE selector in the allocator's range that is not an
; image's pair (mega_cs2ds / mega_fown found no owner) -> DI = the package
; instance whose MEMORY its base lies in, DX = that instance's region; CF = 1
; none. KERN-MEGA-PLAN 14.140, mega_bown's rule applied to a fault: above 1MB
; the pool block's MX_OWN (slot, 80h | slot a region, A0h | slot a claim);
; below it mem_tab's MC_OWN. A driver's (C0h|), the kernel's (F0h, FEh, FFh)
; or no block: nobody's, so the fault stays fatal. It only NAMES the
; instance: mega_fkill's catch must still call into that very instance, so a
; program can never get another package closed. Both halves end in
; mega_fown's own walk and slot test (.para, .slot). ES = .lowbss in and out.
; Clobbers AX, BX, CX, SI
mega_fbown:
    cmp ax, MEGA_LDT_FREE0 * 8      ; (the fixed aliases are the GDT's)
    jb mega_fown.no
    call mega_selbase               ; DX:AX = its base
    jc mega_fown.no
    cmp dx, MEGA_XPOOL >> 16
    jb .conv
    call mx_rel                     ; AX = its KB from the pool's base
    jc mega_fown.no
    push es
    MXT_ES
    call mx_inblk                   ; SI = the block (or mx_tab_end: read
    mov al, [es:si+MX_OWN]          ;   before the test, inside the tail's
    pop es                          ;   limit - checked below; MOV and POP
    jc mega_fown.no                 ;   keep CF)
    test al, 0x50                   ; a slot, 80h | slot, A0h | slot: bits 4
    jnz mega_fown.no                ;   and 6 are set in C0h|, F0h, FEh, FFh
    and ax, 0x000F                  ; AX = the slot
    jmp short mega_fown.slot
.conv:
    shr ax, 4
    shl dx, 12
    or ax, dx                       ; AX = its paragraph, any one of a claim
    jmp short mega_fown.para

; mega_fown - AX = a data segment -> DI = the package instance it is part of,
; DX = that instance's region; CF = 1 none. A PUBLISHED record is asked
; first: [ld_base] outlives its launch, and a region the compactor has since
; moved onto that segment belongs to its own record and not to [ld_rec]. Only
; then the region being loaded ([ld_base]'s, whose record is [ld_rec] before
; step 9 publishes it). ES = .lowbss. Clobbers AX, BX, CX
mega_fown:
    mov dx, ax
    call .byseg
    jnc .ok
    mov di, [ld_rec]
    cmp ax, [ld_base]
    jne .scan
    or di, di
    jnz .ok
.scan:
    test al, 7                      ; a paragraph below the ROM: an overlay
    jnz .no                         ; or a part, inside a claim
.para:                              ; (mega_fbown: a code base's paragraph)
    cmp ax, 0xA000
    jae .no
    mov bx, mem_tab
    mov cx, MEM_MAX
.w:
    mov dx, ax
    cmp word [es:bx+MC_SEG], 0
    je .wn
    sub dx, [es:bx+MC_SEG]
    jb .wn
    cmp dx, [es:bx+MC_PARA]
    jb .hit
.wn:
    add bx, MC_SIZE
    loop .w
.no:
    stc
    ret
.hit:
    mov ax, [es:bx+MC_OWN]          ; an instance's slot, or a package's
.slot:                              ; segment (mega_fbown: a pool block's slot)
    cmp ax, INST_MAX
    jae .seg
    shl ax, 5
    add ax, inst_tab
    mov di, ax
    cmp byte [di+I_STATE], 0
    je .no
    test byte [di+I_KIND], KIND_PKG
    jz .no
    mov dx, [di+I_SPTR]
.ok:
    clc
    ret
.seg:
    mov dx, ax
    call .byseg
    jc .no
    ret
.byseg:                             ; DX = a region -> DI its record, CF
    mov di, inst_tab
.l:
    cmp byte [di+I_STATE], 0
    je .n
    test byte [di+I_KIND], KIND_PKG
    jz .n
    cmp [di+I_SPTR], dx
    je .ok
.n:
    add di, I_RECSZ
    cmp di, inst_tab + INST_MAX * I_RECSZ
    jb .l
    stc
    ret

; mega_fkmsg_mk - the toast, "NAME vv at cccc:iiii", into mega_fkmsg, and
; on a MEGA_E9 build the E9 line "kern_mega CLOSED NAME vv at cccc:iiii err
; eeee" (the harness reads mega_fkmsg and [mega_fkn] instead). In: BP = the
; frame, DX = the region (its header's +16 is the name), ES = .lowbss.
; Clobbers AX, BX, CX
mega_fkmsg_mk:
    push si
    push di
    mov di, mega_fkmsg
    push ds
    mov ds, dx
    mov si, 16
    mov cx, 8
.nm:
    lodsb
    cmp al, ' '
    jb .ne
    cmp al, 0x7F
    jae .ne
    stosb
    loop .nm
.ne:
    pop ds
    mov al, ' '
    stosb
    mov ax, [bp+20]
    call mega_bhex2
    mov ax, ' a'
    stosw
    mov ax, 't '
    stosw
    mov ax, [bp+26]
    call mega_bhex4
    mov al, ':'
    stosb
    mov ax, [bp+24]
    call mega_bhex4
    xor al, al
    stosb
    mov byte [es:mega_fktm], 1
%ifdef MEGA_E9
    mov si, mega_mclo
    call mm_puts
    mov si, mega_fkmsg
.e9:
    mov al, [es:si]
    inc si
    or al, al
    jz .e9d
    call mm_putc
    jmp .e9
.e9d:
    mov si, mega_mcle
    call mm_puts
    mov ax, [bp+22]
    call mm_hex4
    mov al, 10
    call mm_putc
%endif
    pop di
    pop si
.r:
    ret
%ifdef MEGA_E9
mega_mclo   db 10, "kern_mega CLOSED ", 0
mega_mcle   db " err ", 0
%endif

; mega_fkdo - ui_task, nothing held ([mega_tellq] bit 6): close what
; mega_fkill unwound out of, say so, and end the incident once its record is
; gone. DS = the kernel's data. Every register kept
%ifndef MEGA_DIAG
mega_tellr:
    retf
mega_tellf:                         ; (the shipped one: bit 6 alone - above.
    test byte [mega_tellq], 0x40    ; FAR, ui_task's call, so mega_fkdo's
    jz mega_tellr                   ; own end is its return and no door
%endif                              ; stands between - kern_mega size pass
mega_fkdo:                          ; 3. A package that faulted: closed, and
                                    ; its toast goes over whatever is up,
                                    ; KERN-MEGA-PLAN 14.42)
    pusha
    push es
    push word LOW_SEG               ; (`.mega`: protected mode only, so a
    pop es                          ; 286's push - size pass 3, -1)
    mov si, mega_fkq
    mov di, inst_tab
.k:
    xor ax, ax
    xchg ax, [es:si]
    or ax, ax
    jz .kn
    cmp byte [di+I_STATE], 0
    je .kn
    test byte [di+I_KIND], KIND_PKG
    jz .kn
    cmp [di+I_SPTR], ax
    jne .kn                         ; (gone, and the slot taken again)
    call mega_fkclose
.kn:
    add si, 2
    add di, I_RECSZ
    cmp di, inst_tab + INST_MAX * I_RECSZ
    jb .k
    cmp byte [es:mega_fktm], 0
    je .nt
    mov byte [es:mega_fktm], 0
    mov si, mega_fkmsg              ; ES:SI
    mov cx, 182                     ; ten seconds, mega_nmitell's
    KDOOR toast_show
.nt:
    mov al, [es:mega_fkslot]
    or al, al
    jz .clr
    xor ah, ah
    dec ax
    shl ax, 5
    add ax, inst_tab
    mov di, ax
    cmp byte [di+I_STATE], 0
    je .shut
    mov ax, [es:mega_fks]
    cmp [di+I_SPTR], ax
    je .keep                        ; not closed yet (its worker, or the
                                    ; close it posted, still to come)
.shut:
    mov byte [es:mega_fkslot], 0
.clr:
    and byte [mega_tellq], 0xBF
.keep:
    pop es
    popa
%ifdef MEGA_DIAG
    ret                             ; (mega_tell's near call)
%else
    retf                            ; (mega_tellf's caller's far call)
%endif

; mega_fkclose - DI = a live package record: what app_close_win does to it,
; without asking it (its code is what faulted). With a worker, the die flag
; and the hide: the worker leaves by itself and posts the close that
; app_close_now's .dying arm finishes (SPEC.md 20.6).
%macro MEGA_TC 1
    mov bp, %1
    call KERNEL_SEG:mega_tcall
%endmacro
mega_fkclose:
    push es
    push word MEGA_SEL_KDATA
    pop es
    mov byte [di+I_STATE], 2
    MEGA_TC gfx_lock
    mov bx, [di+I_WIN]
    cmp byte [di+I_TASK], 0xFF
    jne .tasked
    MEGA_TC toast_owner_gone
    MEGA_TC inst_rel_rec
    mov bx, [di+I_WIN]
    MEGA_TC inst_unwin
    call COLD_SEG:desk_drop_x
    MEGA_TC gfx_unlock
    call COLD_SEG:mem_free_rec_x
    mov byte [di+I_STATE], 0
    pop es
    ret
.tasked:
    or bx, bx
    jz .u
    MEGA_TC wm_hide
.u:
    MEGA_TC gfx_unlock
    pop es
    ret

; -----------------------------------------------------------------------------
; mega_pcin_x / mega_pcin_n - push a CATCH (KERN-MEGA-PLAN 14.42) under the
; far return, and _x also wm_nest_pushd: wm_pkgcall's, and the loader's
; entry call's (_n, which needs no bracket). In: DS = the image about to be
; called, ES = the kernel's data, SI = the callee's SI, SS = LOW_SEG. Every
; register and the flags kept. The frame, at the catch SP and upward: the
; task's previous catch, SI, the gfx lock's flag/owner word at the call, the
; image, the task index x 2 - and the far call that follows puts its return
; just under it, which is where mega_fkill finds the way home. The catch is
; per TASK (mega_pcj, .lowbss): a worker reaches wm_pkgcall too.
; mega_pcout_x / mega_pcout_n - the frame off and the previous catch back
; (_x also wm_nest_pop, DS = the kernel's data). Every register and the flags.
; Both run in real mode as well (an AUTOSTART package's entry), where nothing
; reads the catch.
; -----------------------------------------------------------------------------
section .cold
mega_pcin_x:
    ; STKBALANCE-NET: +5 - mega_pcin_n's frame
    call wm_nest_pushd
mega_pcin_n:
    ; STKBALANCE-NET: +5 - leaves the catch frame on the CALLER's stack; mega_pcout_* takes it off
    push word [es:gfx_lock_flag]    ; frame +4 the gfx lock, +2 SI, and three
    push si                         ; words: the previous catch (frame +0) and
    push ax                         ; the return's two, moved down to them
    push ax
    push ax
    pushf
    push bp
    push bx
    mov bp, sp                      ; +0 BX +2 BP +4 F, +16 IP +18 CS
    mov bx, [bp+16]
    mov [bp+6], bx                  ; the return to the top
    mov bx, [bp+18]
    mov [bp+8], bx
    mov [bp+16], ds                 ; frame +6 the image
    mov bl, [es:sch_cur]
    xor bh, bh
    add bx, bx
    mov [bp+18], bx                 ; frame +8 the task
    push word [ss:bx+mega_pcj]
    pop word [bp+10]                ; frame +0 the previous catch
    add bp, 10                      ; the catch: SP once the retf is done
    mov [ss:bx+mega_pcj], bp        ; (BP and FLAGS come back below)
    pop bx
    pop bp
    popf
    retf

mega_pcout_x:
    ; STKBALANCE-NET: -5 - mega_pcout_n's
    call wm_nest_pop
mega_pcout_n:
    ; STKBALANCE-NET: -5 - takes mega_pcin_*'s catch frame off the caller's stack
    push bp                         ; (nothing here writes FLAGS: mov, push,
    mov bp, sp                      ;   pop and lea, so none is saved)
    push bx                         ; +0 BP +2 IP +4 CS, +6 frame
    mov bx, [bp+14]                 ; the task
    push word [bp+6]
    pop word [ss:bx+mega_pcj]       ; its previous catch back
    mov bx, [bp]                    ; BP, IP and CS up ten bytes, over the
    mov [bp+10], bx                 ; frame
    mov bx, [bp+2]
    mov [bp+12], bx
    mov bx, [bp+4]
    mov [bp+14], bx
    pop bx
    lea sp, [bp+10]
    pop bp
    retf
; mega_fkivt - DI = the record a fault close is closing (mega_fkill, the
; incident's first fault, FAR): each IVT cell mega_ivts holds whose segment
; is a descriptor mega_fattr names as THAT instance gets the machine's value
; back (KERN-MEGA-PLAN 14.141) - WIN16's 21h, 2Fh, 31h and 34h-3Dh or 3Dh
; and 02h, which only its own w16_i21_off gives back and a close never runs.
; The machine's is the switch's copy, but for 21h: IRQ1's cell in real mode
; (the PIC stays at 20h across a reflection), which mega_ivt_sync keeps a
; mirror of IVT 09h. A cell another package holds, or a real-mode address,
; is left as it is. `lar` first: a real-mode segment past the LDT's end
; would fault the fault handler in mega_selbase. In `.cold` for the rung
; (`.mega`'s had 74 bytes). DS = the kernel's data, ES = .lowbss, IF = 0.
; Keeps every register
mega_fkivt:
    pusha
    push ds
    mov bp, di                      ; BP = the record
    mov si, mega_ivts               ; (the rows are past mx_tab, NOT at the
.l:                                 ;   tail's 0: 14.141's first Bochs run)
    push word MEGA_SEL_MXT
    pop ds
    lodsw
    xchg bx, ax                     ; BX = the cell
    lodsw
    push ax                         ; the switch's offset...
    lodsw
    push ax                         ; ...and segment
    push word MEGA_SEL_LOW0
    pop ds
    mov ax, [bx+2]                  ; the segment it holds now
    push word MEGA_SEL_KDATA
    pop ds
    lar cx, ax                      ; a descriptor at all
    jnz .n
    push bx
    push si
    call MEGA_SEL_CODE:mega_fattrf  ; DI = whose code it names
    pop si
    pop bx
    jc .n
    cmp di, bp
    jne .n
    push word MEGA_SEL_LOW0
    pop ds
    pop word [bx+2]
    pop word [bx]
    cmp bx, 0x21 * 4                ; 21h: IRQ1's, as mega_ivt_sync mirrors
    jne .l2                         ; IVT 09h into it
    mov ax, [0x09 * 4]
    mov [bx], ax
    mov ax, [0x09 * 4 + 2]
    mov [bx+2], ax
    jmp short .l2
.n:
    pop ax
    pop ax
.l2:
    cmp si, mega_ivts_end
    jb .l
    pop ds
    popa
    retf
section .text
mega_tcall:                         ; `.mega`'s way into a near .text routine:
    call bp                         ; BP = it (mega_fkill, mega_fkdo)
    retf
section .mega

%ifdef MEGA_TRAPLOG
; -----------------------------------------------------------------------------
; mega_tlog - MEGATRAP=1's census line (KERN-MEGA-PLAN 10.3, track 4): one E9
; line per #GP, whatever mega_gpfix, mega_gpw or mega_null0 then makes of it
;
;   T eeee cccc:iiii dddd ssss NAME
;
; the error code, the faulting CS:IP, DS and ES as the code had them, and the
; name at +16 of the image CS runs in when that image starts with the 'O8'
; magic - a package, a driver or a driver's overlay - else '-'. An error code
; that is not 0 is a far transfer (mega_gpfix); 0 with DS or ES 0 is
; mega_null0's; any other 0 is a write through a code segment (mega_gpw).
; `tools/megatraps.py` ranks the sites. A knob build only: the shipped
; kern_mega carries none of it.
; in:       BP = mega_fault's frame, DS = the kernel's data
; out:      every register as it was
; -----------------------------------------------------------------------------
mega_tlog:
    push ax
    push si
    push es
    mov al, 'T'
    call mm_putc
    mov al, ' '
    call mm_putc
    mov ax, [bp+22]                 ; the error code
    call mm_hex4
    mov al, ' '
    call mm_putc
    mov ax, [bp+26]                 ; CS
    call mm_hex4
    mov al, ':'
    call mm_putc
    mov ax, [bp+24]                 ; IP
    call mm_hex4
    mov al, ' '
    call mm_putc
    mov ax, [bp+2]                  ; DS
    call mm_hex4
    mov al, ' '
    call mm_putc
    mov ax, [bp+0]                  ; ES
    call mm_hex4
    mov al, ' '
    call mm_putc
    mov ax, [bp+26]
    call mega_cs2ds                 ; AX = the image's data segment
    jc .anon
    mov es, ax
    cmp word [es:0], 0x384F         ; 'O8': a package, driver or overlay
    jne .anon
    mov si, 16
.nm:
    mov al, [es:si]
    or al, al
    jz .eol
    call mm_putc
    inc si
    cmp si, 32
    jb .nm
    jmp short .eol
.anon:
    mov al, '-'
    call mm_putc
.eol:
    mov al, 10
    call mm_putc
    pop es
    pop si
    pop ax
    ret
%endif

; -----------------------------------------------------------------------------
; mega_svc - a BIOS service, REFLECTED to real mode (KERN-MEGA-PLAN 2.2)
;
; in:       [SP] = the vector, then the interrupt's IP, CS, FLAGS; every
;           register is the caller's argument to the BIOS
; out:      every register the BIOS's answer, and its CF, ZF and the rest in
;           the FLAGS the iret restores (IF stays the caller's)
;
; DS and ES go to the BIOS as SEGMENTS, each read off its descriptor
; (mega_s2segc): an identity selector is itself, the kernel's data alias
; KERNEL_SEG, LOW0 0, and a base above 1MB FFFFh. Coming back, a register the
; BIOS left alone is given its own selector back, and one it changed - int 13h
; AH=08h's ES:DI, int 10h AX=1130h's ES:BP - is made a selector by mega_rseg
; (the identity map below `.cold`, a claim base's pair, or mega_useg's).
; -----------------------------------------------------------------------------
;
; A CALLER ON A STACK THAT IS NOT LOW_SEG'S (SPEC.md 50.6.11's SEG_LEND,
; 124.31.2): a WIN16 program's own, in a claim above 1MB. Real mode would
; take its SELECTOR as the stack's segment and the BIOS would push wherever
; that paragraph is. The call runs on the stack a package LENT for it
; instead ([mega_rsseg], an identity selector below 1MB), entered with the
; caller's registers under a frame whose iret comes back to mega_svc_fb,
; which puts the caller's stack back. No stack lent: a software int is the
; caller's stack fault (0Ch), and an IRQ the ROM owns is reflected on the
; caller's stack, whose SELECTOR real mode then takes as its segment.
; Never re-entered: on the lent stack already (an IRQ in the window before
; the switch to real mode, or after it) is SS = [mega_rsseg], reflected
; where it is like LOW_SEG's; in real mode the BIOS's own ints and IRQs
; nest on it as on any stack, and no kernel code runs there
; -----------------------------------------------------------------------------
section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
section .mega                   ; the PROTECTED-MODE halves (KERN-MEGA-SEGMENTS-PLAN W3)
mega_svc:
    push ax
    mov ax, ss
    cmp ax, LOW_SEG
    pop ax
    je .low
    push es
    push ds
    push ax
    push bx                         ; BX AX DS ES vector IP CS FLAGS
    mov bx, LOW_SEG
    mov es, bx
    mov bx, ss
    cmp bx, [es:mega_rsseg]
    je .nest                        ; on the lent stack already
    cmp word [es:mega_rsseg], 0
    je .none
                                    ; THE CALLER IS ON A STACK THAT IS NOT
                                    ; LOW_SEG'S AND A STACK IS LENT (SEG_LEND):
                                    ; its frame moved onto the lent stack under
                                    ; one that returns to mega_svc_fb, and the
                                    ; reflection goes on there
    ; STKBALANCE-OK: a STACK SWITCH - the caller's frame is copied onto the stack SEG_LEND lent and mega_svc.low goes on there; mega_svc_fb switches back
    cli
    mov ax, [es:mega_rsseg]
    mov bx, [es:mega_rstop]
    push ss
    pop es                          ; ES:BX = the caller's frame, once
    xchg bx, sp                     ;   SS:SP is the lent stack's top
    mov ss, ax
    push es                         ; under everything: the caller's SS:SP,
    push bx                         ;   for mega_svc_fb
    push word [es:bx + 14]          ; the caller's FLAGS (its IF)
    push MEGA_SEL_CODE
    push mega_svc_fb
    push word [es:bx + 8]           ; the vector
    mov ax, [es:bx + 2]
    mov ds, [es:bx + 4]
    push word [es:bx + 6]
    mov bx, [es:bx]
    pop es
    jmp short .low
.none:
    mov bx, sp
    cmp byte [ss:bx + 9], 0         ; an IRQ the ROM owns (mega_irqrom)
    jne .nest
    pop bx
    pop ax
    pop ds
    pop es
    add sp, 2                       ; the vector: a software int with no
    push byte 0                     ;   stack lent is the caller's stack
    push byte 0x0C                  ;   fault, and closes it
    jmp mega_fault
.nest:
    pop bx
    pop ax
    pop ds
    pop es
.low:
    pusha
    push ds
    push es
    mov bp, sp                      ; +0 ES +2 DS +4..+18 DI..AX +20 vector
    mov ax, MEGA_SEL_KDATA          ; +22 IP +24 CS +26 FLAGS
    mov ds, ax
    cmp byte [bp+20], 0x19          ; int 19h: nothing to come back to - the
    jne .refl                       ; 8042's reset line, with the CMOS
    mov al, 0x0F                    ; shutdown byte cleared so the POST is a
    out 0x70, al                    ; whole one
    xor al, al
    out 0x71, al
    push MEGA_BDA                   ; ...but a WARM one: 1234h at 40:72 skips
    pop es                          ; the RAM test, as Ctrl-Alt-Del does. This
.warm:                              ; is Restart's way out (dsk_fdd_park_x),
    mov word [es:0x72], 0x1234      ; and mega_k09's Ctrl-Alt-Del's
    call mm_kbw
    mov al, 0xFE
    out 0x64, al
.hang:
    hlt
    jmp .hang
.refl:
    cmp byte [bp+20], 0x13          ; a floppy transfer, natively if it can
    jne .refl1                      ; be (mega_fd13)
    call mega_fd13
    jc .refl1
.fdone:                             ; (and the bounce's, below)
    pop es
    pop ds
    popa
    add sp, 2                       ; the vector
    iret
.refl1:
%ifdef MEGA_E9
    cmp byte [bp+20], 0x13          ; a FIXED disk's int 13h, reflected: said
    jne .refl2                      ; once on port E9, because HDD.DRV's rung 1
    test byte [bp+14], 0x80         ; is meant to leave a BIOS-known drive
    jz .refl2                       ; nothing to reflect (SPEC.md 52.1.1) and a
    cmp byte [bp+19], 0x02          ; field run should be able to see which it
    jb .refl2                       ; got. Transfers only (02h/03h), not the
    cmp byte [bp+19], 0x03          ; one-off questions
    ja .refl2
    cmp byte [mega_hdsaid], 0
    jne .refl2
    mov byte [mega_hdsaid], 1
    push si
    mov si, mega_mhd13
    call mm_say
    pop si
%endif
.refl2:
    mov ax, [bp+0]                  ; ES and DS as SEGMENTS
    mov [mega_ses], ax
    call COLD_SEG:mega_s2segc
    mov [bp+0], ax
    mov [mega_res], ax
    cmp ax, 0xFFFF                  ; ES above 1MB: no real-mode address
    jne .esok                       ; reaches it, and a BIOS transfer there
    cmp word [bp+18], 0x0200        ; would land wherever FFFF:BX wraps to.
    jb .esok                        ; A transfer (int 13h 02h/03h) BOUNCES
    cmp word [bp+18], 0x0400        ; through a buffer below 1MB, a run at a
    jae .esok                       ; time (KERN-MEGA-PLAN 14.1 answer 11):
    cmp byte [bp+20], 0x13          ; it used to be refused 09h, as the 8237
    jne .esok                       ; would refuse it
    mov ax, [mega_ses]
    mov [bp+0], ax
    call MEGA_SEL_CODE:mega_hibnc        ; .mega: the segment has no room for it
    jmp short .fdone
.esok:
    mov ax, [bp+2]
    mov [mega_sds], ax
    call COLD_SEG:mega_s2segc
    mov [bp+2], ax
    mov [mega_rds], ax
    mov ax, [bp+20]
    mov [mega_rv], al
    mov [mega_irqr], ah             ; 1: an option ROM's IRQ (mega_irqrom)
%ifdef MEGA_DIAG
    cmp byte [mega_fdbusy], 0       ; ...landing INSIDE a native floppy call:
    je .nofdj                       ; the floppy strip's j and v (14.125)
    inc byte [mega_fdgj]
    mov [mega_fdgv], al
.nofdj:
%endif
%ifdef MEGA_DIAG
    call mega_pit                   ; ...and when it started (mega_rfsec)
    mov [mega_rft0], ax             ; (a PicoMEM's state is read in the real-
%endif                              ; mode half: mega_pmpre)
    push word MEGA_BDA              ; (ES is free from here: the frame holds
    pop es                          ; the caller's, and mega_svc_lo sets its
    mov ax, [es:0x6C]               ; own on both ways down) The tick, so the
    mov [mega_t0], ax               ; ones the BIOS takes while it holds the
                                    ; CPU are credited
    in al, 0x21                     ; every IRQ but the BIOS's own masked:
    mov [mega_imr1], al             ; 0 tick, 1 keyboard, 2 cascade, 6 floppy
    in al, 0xA1                     ; on the master, 14 and 15 (the disks) on
    mov [mega_imr2], al             ; the slave. A kernel ISR running in real
    cmp byte [mega_irqr], 0         ; mode would load a SELECTOR as a segment.
    jne .imrkeep                    ; An IRQ's reflection KEEPS the mask: the
    call MEGA_SEL_CODE:mega_rmaskf       ; BX = B8h/3Fh, less the MOUSE's line
                                    ; when it can run in real mode (14.1
    mov al, [mega_imr1]             ; answer 18), banked for mega_r286.
    or al, bl                       ; PicoMEM raises its SB's IRQ only when
    out 0x21, al                    ; that line is unmasked, and mega_capon
    mov al, [mega_imr2]             ; catches every kernel line instead
    or al, bh
    out 0xA1, al
.imrkeep:
    ; NO re-initialisation of the 8259 for real mode: ICW1 resets its edge
    ; latches, so a byte the serial mouse sent while IRQ4 was masked above
    ; was LOST - and the UART then holds its line high and never makes the
    ; next edge, so the mouse was dead for the rest of the session. The PIC
    ; stays at MEGA_PIC_BASE and real mode finds the BIOS's handlers there
    ; (mega_enter copies IVT 08h-0Fh to 20h-27h); the masked edge is still
    ; latched when the masks come off
    cmp word [spk_seg], 0           ; THE SPEAKER'S SAMPLE ISR IS A GATE
    je .nospk                       ; (34.11.1.1): in real mode IRQ0 is the
    mov al, 0x34                    ; BIOS's, which would count a tick a
    out 0x43, al                    ; sample - so channel 0 runs at the ROM's
    xor al, al                      ; rate while the BIOS has the CPU, and
    out 0x40, al                    ; the play waits for it
    out 0x40, al
.nospk:
%ifdef MEGA_DIAG
    mov byte [mega_fdmko], 0        ; the reflection marks (14.125): a FLOPPY
    cmp byte [bp+20], 0x13          ; int 13h only
    jne .nofdmk
    cmp byte [mega_irqr], 0
    jne .nofdmk
    test byte [bp+14], 0x80
    jnz .nofdmk
    mov byte [mega_fdmko], 1
    mov al, 1
    call KERNEL_SEG:mega_fdmkf
.nofdmk:
%endif
    mov ax, ss                      ; THE STACK BOTH WAYS: the selector for
    mov [mega_pss], ax              ; mega_up and the segment for real mode -
    push word LOW_SEG               ; one value on LOW_SEG, two on a lent
    pop es                          ; stack, whose selector is not on the
    cmp ax, [es:mega_rsseg]         ; identity map
    jne .rssok
    mov ax, [es:mega_rspar]
.rssok:
    mov [mega_rss], ax
    jmp KERNEL_SEG:mega_svc_lo      ; ...and down into the window real mode

; mega_svc_fb - a lent stack's way back (mega_svc): every register the
; BIOS's answer, SP four bytes under the lent stack's top, where the caller's
; SS:SP are. The answer's AX and BP ride in the caller's frame (its BX and AX
; slots, spent), its arithmetic FLAGS go into the caller's, and the caller's
; stack is its own again
mega_svc_fb:
    ; STKBALANCE-OK: a STACK SWITCH - entered by mega_svc's iret on the lent stack, it puts the caller's SS:SP back and irets on the caller's frame
    cli
    push es
    push di
    mov di, sp
    les di, [ss:di + 4]             ; ES:DI = the caller's BX AX DS ES ...
    mov [es:di + 2], ax
    mov [es:di], bp
    pushf
    pop ax
    and ax, 0x08D5
    and word [es:di + 14], ~0x08D5
    or [es:di + 14], ax
    mov bp, di
    mov ax, es
    pop di
    pop es
    mov ss, ax
    mov sp, bp
    pop bp
    pop ax
    add sp, 6                       ; DS ES vector: IP CS FLAGS
    iret
section .text                       ; can reach, which is all that stays low
; mega_svc_lo - mega_svc's REAL-MODE WINDOW: out of protected mode, the call,
; and back in, entered far from `.mega` with the frame on the stack
mega_svc_lo:
    cmp byte [cpu_tier], CPU_386
    jb .r286
    push ds                         ; ES WRITABLE FIRST (Intel SDM 9.9.2): a
    pop es                          ; 386 keeps a segment's ATTRIBUTES across
                                    ; the switch and real mode only reloads
                                    ; its base, so a caller's CODE alias in ES
                                    ; - HIBER.DRV's `push cs / pop es`, found
                                    ; in Bochs (KERN-MEGA-DOS-PLAN 10.3) -
                                    ; made every BIOS store through ES fault,
                                    ; in real mode, for ever. DS is KDATA
    mov al, 0x8D                    ; NMI off across the switch, as mega_enter:
    out 0x70, al                    ; real mode with the PM IDTR (index 0Dh)
cpu 386
    mov eax, cr0                    ; REAL MODE, the 386's way: clear PE
    and al, 0xFE
    mov cr0, eax
cpu 286
    db 0xEA                         ; jmp far KERNEL_SEG:.rm - reloads CS as a
    dw .rm, KERNEL_SEG              ; real-mode segment, the same base
.r286:                              ; REAL MODE, THE 286's WAY: reset the CPU.
    clc                             ; (a reflection's, whose [mega_rss]
    jmp short .r286s                ;   mega_svc set: a lent stack's selector
.r286c:                             ;   is not its segment. megados's
    mov [mega_rss], ss              ;   mega_down enters at .r286c with CF =
.r286s:                             ;   1, on LOW_SEG, where they are one)
    mov [mega_rsp], sp              ; lmsw cannot clear PE, so the BIOS is told
                                    ; where to come back to - 40:67, with CMOS
    push word MEGA_BDA              ; shutdown code 0Ah, "jump there, no POST,
    pop es                          ; no EOI" - and the CPU is triple-faulted.
                                    ; RAM, the A20 gate and every device keep
                                    ; (ES is not kept: the reset loses it, and
                                    ; .go takes the caller's from the frame)
    mov word [es:0x67], mega_r286   ; their state; the CPU loses its registers,
    mov word [es:0x69], KERNEL_SEG  ; GDTR, IDTR and LDTR, which is why the way
%ifdef MEGA_DIAG                    ; back reloads all three. The floppy's
    mov ax, [es:0x3E]               ; 40:3E/3F, for mega_r286 to compare
    mov [mega_fdpre], ax            ; (MEGADIAG=1's RST line)
%endif
    mov al, 0x8F                    ; NMI off, CMOS index 0Fh
    out 0x70, al
    mov al, 0x0A
    out 0x71, al
    lidt [mega_nullidt]             ; an IDT with no room in it, then a fault:
    jc .rdown                       ; (nothing above touches CF)
    int 3                           ; nothing can be delivered, the 286 shuts
.rhang:                             ; down, and the AT's logic resets it
    hlt
    jmp .rhang
.rdown:
    int 3                           ; mega_down's drop: its OWN fault address,
    jmp .rhang                      ; so a reset log tells a drop from a
                                    ; reflection (tests/megarmb286.py)
.rm:
    lidt [mega_rmidtr]              ; (DS: KDATA's cached base, 0x600, on the
                                    ; 386's way; KERNEL_SEG on mega_r286's)
    mov al, 0x0D                    ; ...and on again under the real IVT (the
    out 0x70, al                    ; 286's way has mega_r286's already: twice)
.rmc:
    mov ax, [mega_rss]              ; the stack's SEGMENT (mega_svc): LOW_SEG's
    mov ss, ax                      ; selector is it, a lent stack's is not
    mov ax, KERNEL_SEG
    mov ds, ax
%ifdef MEGA_DIAG
    mov al, 2                       ; mark 2: real mode, the reset came back
    call KERNEL_SEG:mega_fdmkf
    mov ax, KERNEL_SEG
%endif
    mov [k_dsel], ax                ; THE MOUSE ISR RUNS HERE TOO (14.1 answer
                                    ; 18): every KDS in it loads this word,
                                    ; which is the real segment now
%ifdef PIC_LOSE
    ; PICLOSE=1 (Makefile, KERN-MEGA-PLAN 14.64): what the Victory 286's BIOS
    ; is inferred to do on the reset path of every reflection - initialise
    ; both 8259s, which erases every pending edge, and put the masks back as
    ; they were, so mega_r286 sees nothing moved and no drain follows. Here on
    ; BOTH ways down, so a 386 (Bochs) loses edges as the 286 does. The
    ; reset path is long and runs with IF = 0, so a moving mouse has a byte
    ; waiting when the BIOS gets there: that WINDOW is modelled too - up to
    ; 65,536 polls for a byte in the 8042, then 8,192 more so its line has
    ; risen (Bochs raises it on the controller's next timer, not with OBF)
    xor cx, cx
.plw:
    in al, 0x64
    test al, 1
    jnz .plgot
    loop .plw
.plgot:
    mov cx, 8192
.plw2:
    in al, 0x64
    loop .plw2
    in al, 0x21
    mov ah, al
    in al, 0xA1
    xchg al, ah                     ; AL = the master's mask, AH = the slave's
    push ax
    mov al, 0x11                    ; ICW1: edge, cascade, ICW4
    out 0x20, al
    out 0xA0, al
    mov al, MEGA_PIC_BASE           ; ICW2
    out 0x21, al
    mov al, 0x70
    out 0xA1, al
    mov al, 0x04                    ; ICW3: the slave on IRQ2...
    out 0x21, al
    mov al, 0x02                    ; ...and its cascade identity
    out 0xA1, al
    mov al, 0x01                    ; ICW4: 8086 mode
    out 0x21, al
    out 0xA1, al
    pop ax
    out 0x21, al
    mov al, ah
    out 0xA1, al
%endif
    mov al, [mega_rv]               ; real mode: code is memory again
    mov [.intop+1], al
    mov ax, 0xFB01                  ; sti: a service runs with IF on...
    cmp byte [mega_irqr], 0         ; A SERVICE CATCHES TOO (KERN-MEGA-PLAN
    je .svcap                       ; 14.125): mega_rmaskf leaves an option
    mov ax, 0x9000                  ; ROM's line OPEN for the call (14.73),
.svcap:                             ; so a PicoMEM's multiplexer runs in it and
    mov [mega_capsw], al            ; raises its Sound Blaster's IRQ as a
    mov [.stiop], ah                ; software int 8+n - whose IVT entry is
    call mega_capon                 ; SOUND.DRV's protected-mode handler,
%ifdef MEGA_DIAG                    ; which real mode ran as SEGMENT 1254h
    or al, al                       ; and never left. An IRQ: kernel lines
    jnz .go0                        ; caught, not run, and an ISR entered with
    call mega_pmpre                 ; IF off. A service: only the SOFTWARE
.go0:                               ; vectors and int 33h - the hardware ones
%endif                              ; keep the mouse's real-mode ISR live
%ifdef MEGA_DIAG
    mov al, 3                       ; mark 3: into the BIOS
    call KERNEL_SEG:mega_fdmkf
    call mega_fdson                 ; ...and its IRQ0 sampled while it has it
%endif
    jmp short .go                   ; ...and the prefetch queue is flushed
.go:
    pop es
    pop ds
    popa                            ; SP is at the vector word
.stiop:
    sti
.intop:
    int 0x10                        ; (the vector, patched above)
    cli
    pushf                           ; +20 the BIOS's FLAGS, +22 vector, +24 IP
    pusha
    push ds
    push es
    mov bp, sp
    mov ax, KERNEL_SEG
    mov ds, ax
%ifdef MEGA_DIAG
    call mega_fdsoff                ; the sampler off (before the mark: it
    mov al, 4                       ; draws too) - mark 4: the BIOS returned
    call KERNEL_SEG:mega_fdmkf
%endif
    call mega_capoff                ; both kinds caught something now
    call mega_up                    ; protected mode, every table and selector
    jmp MEGA_SEL_CODE:mega_svc_back ; ...and the rest is protected mode's

; mega_up - BACK INTO PROTECTED MODE from real mode, on either CPU: the
; reflection's way back (above) and the real-mode bracket's (fsx_rland,
; SPEC.md 53.2.3). In: real mode, IF = 0, DS = KERNEL_SEG. Out: protected
; mode, DS = ES = KDATA, [k_dsel] = KDATA, SS reloaded, NMI on; clobbers AX.
; A NEAR call across the switch: CS's base is KERNEL_SEG x 16 in both modes,
; so the `ret` lands on the same bytes. It is two bytes of stack under a
; reflection's frame, and AFTER the BIOS returned - never the deep point
mega_up:
    mov al, 0x8D                    ; NMI off until the selectors are back: the
    out 0x70, al                    ; PM IDTR in real mode reads gates as IVT
    lgdt [mega_gdtr]                ; all three again: a 286's reset cleared
    lidt [mega_idtr]                ; them (and a 386's CR0 path kept them,
    smsw ax                         ; which costs it nothing to redo). lmsw
    or al, 1                        ; can SET PE on either CPU
    lmsw ax
    db 0xEA                         ; jmp far 0x0060:.pm - GDT entry 12 now
    dw .pm, KERNEL_SEG
.pm:
    mov ax, MEGA_SEL_LDT
    lldt ax
    mov ax, MEGA_SEL_KDATA
    mov ds, ax
    mov es, ax                      ; ES TOO: it still holds whatever SEGMENT
                                    ; the BIOS returned, which is no selector -
                                    ; the `push es / pop es` below reloaded
                                    ; FFFFh as one and the #GP handler then
                                    ; faulted itself (Redline above 1MB,
                                    ; KERN-MEGA-PLAN 14.14). The caller's ES
                                    ; comes back from the frame at .out
    mov [k_dsel], ax                ; ...and the selector again, IF = 0 since
                                    ; the BIOS returned
    mov ss, [mega_pss]              ; the stack's SELECTOR, as it went down
    mov al, 0x0D                    ; ...and NMI on: every register a gate
    out 0x70, al                    ; needs is a selector again
    ret
section .mega
mega_svc_back:
    ; STKBALANCE-OK: mega_svc's back half - entered by a far jump on the frame its
    ; front half built (es ds pusha vector, the BIOS's FLAGS above it), left by iret
%ifdef MEGA_DIAG
    mov al, 5                       ; mark 5: protected mode again
    call KERNEL_SEG:mega_fdmkf
    mov byte [mega_fdmko], 0
%endif
    call mega_vback                 ; the pointer's frame buffer back to its
                                    ; SELECTORS (mega_vrm), before the mask
                                    ; below opens its line in protected mode:
                                    ; IF is 0 from here to the iret
    mov al, [mega_imr1]
    out 0x21, al
    mov al, [mega_imr2]
    out 0xA1, al
    cmp word [spk_seg], 0           ; ...and back at the sample's count
    je .nospk2
    mov al, 0x34
    out 0x43, al
    mov ax, [spk_n]
    out 0x40, al
    mov al, ah
    out 0x40, al
.nospk2:
%ifdef MEGA_DIAG
    ; THE REFLECTION'S LENGTH, into the running totals (SPEC.md 98.3.22.5):
    ; IN LINE and on NO STACK - an IRQ's reflection runs on whatever it
    ; interrupted, an FSXF_RATE hook's 48 bytes among them (SPEC.md 53.2.2),
    ; and every register used here is the frame's to restore; ES too, which
    ; mega_rfclk sets for itself and the frame's pop es puts back. The
    ; periods the ROM counted at 40:6C (before mega_rfclk fixes it) times
    ; channel 0's divisor, plus the count's own progress: a 50 ms read, past
    ; mega_rfsec's 16-bit sample. Published at 0040:00F0 - IRQs, their time
    ; in 2,048-count units, services, theirs - for a diag package to read
    mov ax, MEGA_BDA
    mov es, ax
    mov cx, [es:0x6C]
    sub cx, [mega_t0]               ; CX = the periods
    xor al, al
    out 0x43, al                    ; (channel 0 latched)
    in al, 0x40
    mov ah, al
    in al, 0x40
    xchg al, ah
    mov bx, [mega_rft0]
    sub bx, ax                      ; BX = the count's progress (signed)
    mov dx, cx                      ; DX:AX = periods x 65536 at the ROM's
    xor ax, ax                      ; rate...
    cmp byte [sch_fast], SCH_RATE
    jne .rq1
    cmp word [spk_seg], 0
    jne .rq1
    mov ax, cx                      ; ...or x the bracket's divisor
    mul word [sch_rdiv]
.rq1:
    mov si, dx
    xchg ax, bx
    cwd
    add bx, ax
    adc si, dx                      ; SI:BX = the length, PIT counts
                                    ; NEGATIVE (adc's SF): channel 0 reloaded and the
    jns .rqok                       ; ROM never counted it - an IRQ's
    inc si                          ; reflection keeps the mask, so its
    cmp byte [sch_fast], SCH_RATE   ; IRQ0s wait for mega_replay - so one
    jne .rqok                       ; period more, 65536 at the ROM's rate
    cmp word [spk_seg], 0           ; or the bracket's divisor. Without it
    jne .rqok                       ; every such reflection SUBTRACTED and
    dec si                          ; the published total read as a small
    add bx, [sch_rdiv]              ; negative: 112.5 s, the word's ceiling
    adc si, 0
.rqok:
    mov di, mega_rqi
    cmp byte [mega_irqr], 0
    jne .rq2
    mov di, mega_rqs
.rq2:
    inc word [di]
    add [di + 2], bx
    adc [di + 4], si
    mov ax, [mega_rqi]
    mov [es:0xF0], ax
    mov ax, [mega_rqi + 2]
    mov dx, [mega_rqi + 4]
    shr ax, 11
    shl dx, 5
    or ax, dx
    mov [es:0xF2], ax
    mov ax, [mega_rqs]
    mov [es:0xF4], ax
    mov ax, [mega_rqs + 2]
    mov dx, [mega_rqs + 4]
    shr ax, 11
    shl dx, 5
    or ax, dx
    mov [es:0xF6], ax
%endif
    call mega_rfclk                 ; the IRQ0s the ROM took meanwhile
    xor si, si                      ; ES, then DS, back: its own selector if
.sr:                                ; the BIOS left it alone, and a selector
    mov ax, [bp+si]                 ; for the real segment it handed back if
    cmp ax, [mega_res+si]           ; it did not (mega_rseg). The frame's ES
    jne .srnew                      ; and DS are +0 and +2, and so are
    mov ax, [mega_ses+si]           ; mega_ses/mega_sds against mega_res/
    jmp short .srput                ; mega_rds
.srnew:
    call mega_rseg
.srput:
    mov [bp+si], ax
    inc si
    inc si
    cmp si, 4
    jb .sr
    cmp byte [mega_irqr], 0         ; an IRQ: the interrupted code's flags
    jne .irqx                       ; are its own, not the ROM's answer
    mov ax, [bp+20]                 ; the BIOS's arithmetic flags into the
    and ax, 0x08D5                  ; caller's FLAGS: OF SF ZF AF PF CF
    and word [bp+28], ~0x08D5
    or [bp+28], ax
    cmp byte [mega_fdpend], 0       ; a native floppy fallback: did the BIOS
    je .rh0                         ; do what it could not? (mega_fdjudge)
    call mega_fdjudge
.rh0:
    call mega_replay                ; what an option ROM raised in the call,
.rh:                                ; delivered through the IDT (14.125)
    cmp word [sch_rpend], 0         ; THE PERIODS THE ROM TOOK, TO THE HOOK
    je .out                         ; NOW (KERN-MEGA-PLAN 14.73): every IRQ0
    cmp byte [sch_fast], SCH_RATE   ; that fell in the call was the ROM's, so
    jne .out                        ; an FSXF_RATE hook (SPEC.md 53.2.2) ran
    pusha                           ; at none of them - where a real-mode
    mov bp, sch_rhook               ; kernel's runs through the same read. A
    call KERNEL_SEG:mega_tcall      ; caller that chained reads back to back
    popa                            ; starved it outright: the next tick fell
.out:                               ; in the next reflection. sch_rhook's
                                    ; own guards (busy, the ROM's chain, a
                                    ; stack not a task's) still decide
    pop es
    pop ds
    popa
    add sp, 4                       ; the BIOS's FLAGS and the vector
    iret
.irqx:
    mov byte [mega_irqr], 0
%ifdef MEGA_DIAG
    call mega_pmpost                ; ...and how its ROM says it ended
    call mega_pit                   ; the PIT counts DOWN: t0 - t1, modulo
    neg ax                          ; its 65536, is the time it took
    add ax, [mega_rft0]
    add [mega_rfsum], ax
    adc word [mega_rfsum+2], 0
    inc word [mega_rfn]
%endif
    call mega_replay                ; what the ROM raised, and what arrived
    jmp short .out                  ; on a kernel line meanwhile

; mega_rfclk - the IRQ0s the ROM took while a reflection held the CPU, given
; to the kernel's clocks. DS = KDATA; clobbers AX BX CX DX SI and ES, which is
; the BDA's after it (mega_svc_back's frame restores every register, and
; nothing after the call there reads ES unset: mega_rseg, mega_fdjudge,
; mega_replay's mega_m33go and sch_rhook load their own, an IRQ replayed
; through the IDT is an ISR's, and a MEGA_DIAG build reached it with ES the
; BDA's already).
;
; The ROM's handler counts each one at 40:6C, so the difference from mega_t0
; is EXACTLY how many periods channel 0 delivered - and outside a bracket, or
; under the speaker's (mega_svc put channel 0 back at the ROM's rate for the
; call), a period is a tick. INSIDE a rate or fast-tick bracket it is not: the
; ROM counted the bracket's periods as ticks, so the time of day ran ahead,
; and the hook that the kernel's own IRQ0 would have paid them to never heard
; of them. A program paced on its hook - the Video Player on its FSXF_RATE -
; then lost every reflected int 13h and every PicoMEM IRQ from its clock and
; PLAYED SLOW WITHOUT EVER STARVING, on a disk the BIOS serves (KERN-MEGA-
; PLAN 14.36). So the periods are paid exactly as sch_isr pays them: owed to
; the hook and folded into the rate accumulator, whose carries are the ticks
; - or, under FASTTICK, counted down [sch_fcnt] - and the BIOS's clock is
; taken back to the ticks they really were.
mega_rfclk:
    push word MEGA_BDA
    pop es
    mov ax, [es:0x6C]
    sub ax, [mega_t0]               ; AX = the periods the ROM took
    jz .out
    mov cl, [sch_fast]
    or cl, cl
    jz .ticks                       ; the ROM's own rate: each is a tick
    cmp word [spk_seg], 0
    jne .ticks                      ; ...and so under the speaker's bracket
    mov si, ax                      ; SI = the periods, for the clock below
    cmp cl, SCH_RATE
    jne .fast
    add [sch_rpend], ax             ; owed to the hook, as sch_isr would
    mul word [sch_rdiv]             ; DX:AX = their PIT counts...
    add [sch_racc], ax
    adc dx, 0                       ; ...and DX the whole 65536s: ticks
    mov bx, dx
    jmp short .fix
.fast:                              ; FASTTICK: N periods a tick
    mov dx, ax
    xor bx, bx
.fl:
    dec byte [sch_fcnt]
    jnz .fn
    mov [sch_fcnt], cl
    inc bx
.fn:
    dec dx
    jnz .fl
.fix:
    sub si, bx                      ; the ROM's surplus: periods it counted
    sub [es:0x6C], si               ; as ticks that were not, off the 32-bit
    sbb word [es:0x6E], 0           ; time of day
    mov ax, bx
.ticks:
    add [ticks], ax
.out:
    ret

section .text
; mega_r286 - where a 286's reset comes back to (40:67, CMOS shutdown 0Ah),
; in real mode with every register undefined and interrupts off. The stack
; the reflection was on is put back, the shutdown code cleared so the next
; reset is a real one, and the reflection carries on at mega_svc's real-mode
; half - which reloads the IDTR (the reset left it at the IVT anyway).
mega_r286:
    cli
    mov ax, KERNEL_SEG
    mov ds, ax
    mov ss, [mega_rss]
    mov sp, [mega_rsp]
%ifdef MEGA_DIAG
    inc word [mega_rstn]
    push es                         ; did the BIOS's way back from the reset
    mov ax, MEGA_BDA                ; touch the floppy - the calibrate bits,
    mov es, ax                      ; the IRQ6 flag a controller reset raises,
    mov ax, [es:0x3E]               ; the motors? The Victory's drive stutters
    cmp byte [es:0x40], 0           ; through a C: copy, and every C: call on
    pop es                          ; a 286 comes through here. The first
    jne .fdcmp                      ; difference of a boot goes on the glass.
    mov ah, [mega_fdpre+1]          ; A tick that ran the motor count out is
.fdcmp:                             ; the ROM's job done, so 3F is not asked
    cmp ax, [mega_fdpre]
    je .fdsame
    test byte [mega_tellq], 0x80
    jnz .fdsame
    mov [mega_fdpost], ax
    or byte [mega_tellq], 0x82      ; 2: say it; 80h: said for this boot
.fdsame:
%endif
    push word MEGA_BDA              ; ...and the controller itself: reset on
    pop es                          ; the way here, with nobody told? (ES is
%ifdef MEGA_DIAG                    ; the reset's undefined value either way:
    mov cl, 0                       ; nothing after this reads it - .go pops
%endif                              ; the frame's, fsx_rland and mega_dropr
    call mega_fdrprobe              ; load their own. CL, mega_fdrst's index,
                                    ; is read by MEGADIAG=1 alone)
    mov al, 0x8F
    out 0x70, al
    xor al, al
    out 0x71, al                    ; shutdown code 0: a normal reset next time
    mov al, 0x0D                    ; ...and NMI back on (index 0Dh, a read-only
    out 0x70, al                    ; register, bit 7 clear), as mega_enter
    mov bx, [mega_rmask]            ; the masks THIS reflection set: a
    cmp byte [mega_irqr], 0         ; service's ORs B8h/3Fh in, an IRQ's
    je .msk                         ; keeps the IMR as it was (mega_svc).
    xor bx, bx                      ; Expecting B8h on an IRQ's read as a
.msk:                               ; BIOS reset every time, re-initialised
    in al, 0x21                     ; the 8259 and MASKED the PicoMEM's SB
    mov ah, [mega_imr1]             ; line - so its multiplexer skipped every
    or ah, bl                       ; block IRQ and Tracker stopped after the
    cmp al, ah                      ; pre-roll, on the 286 and never on a
    je .picok                       ; 386, whose CR0 path does not come here.
    call mega_pic_pm                ; A BIOS that re-initialised the 8259 on
    mov al, [mega_imr1]             ; its way here moved its base back to 08h
    or al, bl                       ; and cleared the masks, and the masks are
    out 0x21, al                    ; what says so: put ours back (mega_svc's
    mov al, [mega_imr2]             ; note on why the 8259 is otherwise left
    or al, bh                       ; alone)
    out 0xA1, al
    call mega_kdrain                ; ...and what the two ICW1s stranded in
.picok:                             ; the 8042 (KERN-MEGA-PLAN 14.62)
    cmp byte [mega_drop], 0         ; THE DOS PARK's way down (megados.inc)
    jne mega_rland                  ; and the real-mode bracket's (fsx.inc):
    jmp mega_svc_lo.rm              ; the same reset, a different landing

; -----------------------------------------------------------------------------
; mega_slidec - FAR: AX = a data selector, DX = paragraphs -> AX = a data
; selector for the same memory DX x 16 bytes on. An identity selector by
; addition; anything else - an LDT window above 1MB, a package placed high -
; through MEGA_SEL_SLD, whose base is moved per use (lz.inc's source slide,
; KERN-MEGA-PLAN 13.3 step 4). MEGA_SEL_ODD's caveat applies: one scratch, so
; a task switch that reloads DS mid-decode on another task's slide would read
; the other base. Flags kept
; -----------------------------------------------------------------------------

; -----------------------------------------------------------------------------
; mega_backf - FAR: AX = a data selector or segment -> AX = one for the same
; memory 64KB BACK (lz_match's source when a match reaches over a 64KB
; boundary of the output): the difference in real mode, and in protected mode
; MEGA_SEL_BACK aimed at the base less 64KB - the output's ES being the ODD
; scratch and the input's DS the SLD one, a match wants a third. Every other
; register and FLAGS kept
; mega_bkaimf - FAR: AX = a data selector -> AX = MEGA_SEL_BACK over the SAME
; memory in protected mode, AX unchanged in real mode: an LZ match whose source
; may slide, or that sits on the ODD scratch the output's bump re-aims, is
; read through a scratch nothing else moves (lz_match). Every other register
; and FLAGS kept
; mega_sldsegf - FAR: AX = a REAL segment -> AX = a data selector over it:
; itself in real mode, MEGA_SEL_SLD in protected mode (the LZ decoder's input
; when the file doors read a packed stream onto the segment arm, whose output
; holds MEGA_SEL_ODD - KERN-MEGA-MEMORY-PLAN MC7.4). Every other register and
; FLAGS kept
; -----------------------------------------------------------------------------
section .cold
mega_slidec:
    pushf
    cmp byte [ss:mega_pm], 0        ; REAL MODE: a segment, and the sum is
    jne .desc                       ; the answer - asked first, since a real
    add ax, dx                      ; segment can carry bit 2. In protected
    popf                            ; mode EVERY selector slides by its
    retf                            ; descriptor, the scratch ones (ODD, SLD)
.desc:                              ; included (KERN-MEGA-MEMORY-PLAN MC7.4)
    push bx
    push cx
    push dx
    push di
    mov di, MEGA_SEL_SLD            ; the scratch it lands on: SLD, but an LZ
    cmp ax, MEGA_SEL_K0             ; MATCH's source slides onto its own, BACK
    jb .sld                         ; - SLD is the decoder's INPUT, which the
    cmp ax, MEGA_SEL_BACK           ; match has on the stack (lz_match) - and
    ja .sld                         ; a module's K scratch onto ITSELF, its
    mov di, ax                      ; stream's own (KSEG)
.sld:
    mov bx, dx                      ; BX = paragraphs, SIGNED: a module steps
    call MEGA_SEL_CODE:mega_selbasef ; back a granule too (DX:AX = the base,
    mov cx, bx                      ; CL spent)
    shl cx, 4
    sar bx, 12
    add ax, cx
    adc dx, bx                      ; DX:AX = the base, slid
    call mega_gdtaim                ; AX = DI aimed there (ES kept by it, and
    pop di                          ; by mega_selbasef)
    pop dx
    pop cx
    pop bx
    popf
    retf

mega_bkaimf:
    pushf
    cmp byte [ss:mega_pm], 0
    je .rm
    push dx
    push di
    call MEGA_SEL_CODE:mega_selbasef ; DX:AX = the base, unmoved
    jmp short mega_backf.aim
.rm:
    popf
    retf
mega_backf:
    pushf
    cmp byte [ss:mega_pm], 0
    jne .pm
    sub ax, 0x1000
    popf
    retf
.pm:
    push dx
    push di
    call MEGA_SEL_CODE:mega_selbasef ; DX:AX = the base
    dec dx                          ; ...64KB back
.aim:
    mov di, MEGA_SEL_BACK
    call mega_gdtaim
    pop di
    pop dx
    popf
    retf
mega_sldsegf:
    push di                         ; mega_kaimf with DI = SLD, which is the
    mov di, MEGA_SEL_SLD            ; whole of it: the same real-mode answer,
    COLDCALL mega_kaimf             ; the same aim, FLAGS and DX kept by it
    pop di                          ; (kernel size pass 15, mega_vbaimf's call)
    retf
; -----------------------------------------------------------------------------
; THE FILE LAYER'S HUGE READ (MEGA-HUGE-PLAN F4, KERN-MEGA-PLAN 14.171): a
; packed file whose expansion passes 64KB into a selector claim - one above
; 1MB, a run of them (OSAPI_MEM_HUGE), a BRIDGE (SPEC.md 50.3.5) - decoded in
; place through the decoder's own three scratches, ODD the output, BACK a
; match's source and SLD the input, each aimed by X, its offset in the
; destination, rather than by base arithmetic: the cut is where X's map
; changes piece, and base + 64KB past it is another program's memory.
; dskw_hzwalk fills the map; lz.inc's decoder calls these when its frame says
; LZ_HZ, BP = the frame. ODD and BACK are 64KB windows at 64KB multiples of
; X, which the walk's grid rule puts inside one piece; SLD is a window at
; every 32KB, and the one that straddles the cut - X = C - 32KB - is aimed at
; THE SEAM, a 64KB copy of X C-32KB..C+32KB taken before the decode
; (dskw_hzfill), since no descriptor can cover two places.
; mega_hzmap: AX = X in 32KB units, DI = the scratch -> DX:AX = its base
; mega_hzaim: the same -> DI aimed there, AX = DI. DX kept
; mega_hzslide: AX = SLD or BACK, DX = paragraphs (800h or 1000h) -> AX
; mega_hzbump: ODD 64KB on -> AX = ODD. mega_hzback: BACK at ODD's X less
; 64KB -> AX = BACK. mega_hzbkaim: AX = ODD or BACK -> BACK over the same X.
; Every other register kept, FLAGS not
; -----------------------------------------------------------------------------
mega_hzmap:
    push bx
    push si
    mov si, mega_hzb0           ; (an SS offset: .lowbss)
    mov bx, [ss:mega_hzcut]
    or bx, bx
    jz .lin                     ; one run: X on from its base
    cmp ax, bx
    jb .pool
    sub ax, bx                  ; past the cut: the conventional piece's
    mov si, mega_hzcb
    jmp short .lin
.pool:
    inc ax
    cmp ax, bx                  ; (`dec` keeps CF)
    dec ax
    jb .lin                     ; X + 64KB at or under the cut: the pool's
    cmp di, MEGA_SEL_SLD        ; THE STRADDLER, which only the input's 32KB
    jne .lin                    ; grid has: the seam, when there is one
    cmp byte [ss:mega_hzsf], 0
    je .lin
    mov ax, [ss:mega_hzsm]
    mov dx, [ss:mega_hzsm + 2]
    jmp short .o
.lin:
    xchg ax, dx                 ; (DX = X; AX, the old DX, zeroed next -
    xor ax, ax                  ; kern_mega size pass 3, -1)
    shr dx, 1                   ; DX:AX = X x 32KB
    rcr ax, 1
    add ax, [ss:si]
    adc dx, [ss:si + 2]
.o:
    pop si
    pop bx
    ret
mega_hzaim:
    push dx
    call mega_hzmap
    call mega_gdtaim
    pop dx
    ret
mega_hzslide:
    push di
    push si
    mov di, MEGA_SEL_SLD
    mov si, mega_hzxs
    cmp ax, MEGA_SEL_BACK
    jne .s
    mov di, ax                  ; a match's source slides on BACK, as
    mov si, mega_hzxb           ; mega_slidec slides it onto itself
.s:
    mov ax, dx
    shr ax, 11                  ; 800h: one 32KB step, 1000h: two
    add ax, [ss:si]
    mov [ss:si], ax
    call mega_hzaim
    pop si
    pop di
    ret
mega_hzbump:
    push di
    mov ax, [ss:mega_hzxo]
    inc ax
    inc ax
    mov [ss:mega_hzxo], ax
    mov di, MEGA_SEL_ODD
    call mega_hzaim
    pop di
    ret
mega_hzback:
    push di
    mov ax, [ss:mega_hzxo]
    dec ax
    dec ax
    jmp short mega_hzbkaim.b
mega_hzbkaim:
    push di
    cmp ax, MEGA_SEL_BACK
    mov ax, [ss:mega_hzxb]
    je .b                       ; BACK again: where it is
    mov ax, [ss:mega_hzxo]      ; ODD: the output's window
.b:
    mov [ss:mega_hzxb], ax
    mov di, MEGA_SEL_BACK
    call mega_hzaim
    pop di
    ret

; mega_gdtaim - DI = a GDT scratch selector, DX:AX = a base -> that entry a
; 64KB data descriptor there, AX = the selector. Clobbers DX
mega_gdtaim:
    push es
    push word MEGA_SEL_WIN          ; the GDT itself, as data (protected
    pop es                          ; mode, so a 286's push)
    pushf                           ; one descriptor, written whole: an ISR
    cli                             ; that reloads this selector mid-write
    cld                             ; (its push/pop of DS) would read half of
    push ax                         ; each base. DF is the caller's again at
    mov ax, 0xFFFF                  ; the popf
    stosw                           ; the limit...
    pop ax
    stosw                           ; ...base 15:0...
    xchg ax, dx
    mov ah, 0x92
    stosw                           ; ...base 23:16, data, present...
    xor ax, ax
    stosw                           ; ...and the 386's word, 0
    popf
    sub di, 8
    mov ax, di
    pop es
    ret
; mega_vbaimf - FAR: AX = the planar decoder's buffer's new PARAGRAPH ->
; [rom_vgabw] = AX (mem_floor_ax's word) and [mega_vbsel] = MEGA_SEL_VB aimed
; there, or AX itself in real mode. Every register and FLAGS kept
mega_vbaimf:
    push ax
    push di
    mov [rom_vgabw], ax
    mov di, MEGA_SEL_VB
    COLDCALL mega_kaimf
    mov [mega_vbsel], ax
    pop di
    pop ax
    retf
; mega_kaimf - FAR: AX = a REAL paragraph, DI = one of MEGA_SEL_K0..K5 -> AX
; = that scratch aimed there in protected mode; AX unchanged in real mode.
; Every other register and FLAGS kept (KSEG, kernel.asm)
mega_kaimf:
    pushf
    cmp byte [ss:mega_pm], 0
    je .rm
    push dx
    mov dx, ax
    shl ax, 4
    shr dx, 12                      ; DX:AX = its base
    call mega_gdtaim
    pop dx
.rm:
    popf
    retf
section .text

; -----------------------------------------------------------------------------
; mega_oddsegc - a selector for ANY paragraph (far; KERN-MEGA-PLAN 3.1)
; in:  AX = a real-mode segment. out: AX = a data selector with that base -
;      itself when it is on the identity grid, MEGA_SEL_ODD with its base
;      moved when it is not. Everything else preserved, FLAGS included. In
;      REAL MODE (before mega_enter) AX comes back as it went in.
; ONE scratch descriptor: a caller holds MEGA_SEL_ODD only until its next
; call here, and nothing that can run in between (an ISR) asks for one.
; The loader's decompressor target is the one off-grid segment in M1 (a
; package's prefix is 64 bytes, so its body starts 4 paragraphs along, and
; lz_decomp_x wants DI = 0).
; -----------------------------------------------------------------------------
section .cold
mega_oddsegc:
    pushf
    cmp byte [ss:mega_pm], 0        ; REAL MODE - the boot, before mega_enter:
    je .grid                        ; a segment is its own answer. The boot
                                    ; expands every compressed driver it loads
                                    ; through here, and the protected-mode arm
                                    ; run in real mode wrote a descriptor into
                                    ; the IVT and handed back 0030h, so the
                                    ; driver landed on the API table
    cmp ax, MEGA_GDT_ID * 8         ; past the GDT's identity map (MC7's step
    jae .odd                        ; 6): no selector of its own
    test al, 7
    jz .grid
.odd:
    push di                         ; mega_kaimf with DI = ODD, as
    mov di, MEGA_SEL_ODD            ; mega_sldsegf is with SLD: the base off
    COLDCALL mega_kaimf             ; the paragraph, the entry written whole,
    pop di                          ; AX = ODD, DX and FLAGS kept
.grid:
    popf
    retf

section .text

; -----------------------------------------------------------------------------
; A NEW TASK'S FRAME (sch_frame) names its segment three times - DS, ES and the
; iret's CS - and in protected mode those want three different selectors for
; one segment: the identity DATA selector, the kernel's data alias for ES, and
; the CODE alias for CS. Both helpers are bimodal: before mega_enter (the idle
; task, a boot worker) they answer the real-mode value, and mega_enter fixes
; the frames those left behind (mega_frames_fix).
; in: BP = the task's segment (KERNEL_SEG for a kernel task). out: AX
; -----------------------------------------------------------------------------
mega_frame_ds:
    mov ax, bp
    cmp ax, KERNEL_SEG
    jne .out
    mov ax, [cs:k_dsel]
.out:
    ret
mega_frame_cs:
    cmp byte [cs:mega_on], 0
    je .out
    cmp ax, KERNEL_SEG
    je .out
    test al, 4
    jz .out                         ; (a GDT selector is no package's)
    sub ax, 8                       ; a package's region: its pair's code half
.out:                               ; (KERN-MEGA-MEMORY-PLAN MC7.4)
    ret

section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
; -----------------------------------------------------------------------------
; mega_gpfix - #GP(S) where S is an image's segment: a FAR TRANSFER through the
; data segment that real mode lets code call, finished through S's code alias
;
; A loaded image - a driver, a module, a package's region - is 512-aligned, so
; its segment S is both an identity DATA selector (GDT entry S/8) and, through
; the LDT, an exact CODE alias (S >> 2) | 4. Kernel code converts at the call
; (MEGA_PCALL), but an image that far-calls ANOTHER image by the segment it was
; handed - HDD.DRV into HDDTOOL.DRV and back through hd_tfar and hd_rdisp, the
; Victory 286's Control Panel Hard Drive page - cannot know it should. Loading
; S into CS is #GP with S as the error code, and nothing else loads a data
; identity selector and faults, so the error code says what happened: this
; decodes the instruction at CS:IP to be sure, and does the transfer itself.
;
; Taken: FF /3 and FF /5 (call/jmp far [mem], any 16-bit modrm, with ES, CS, SS
; or DS overrides), 9A and EA (the immediate forms), CB and CA (retf). Anything
; else, or a target that is not S, goes to the reporter unchanged. The frame
; mega_fault built (ES DS DI SI BP SP BX DX CX AX vector error IP CS FLAGS, at
; [ss:bp]) sits directly below the interrupted stack, so a CALL moves it down
; four bytes to make room for the return address and a RETF moves it up over
; the words the transfer popped. Inline, not called: the frame moves.
; -----------------------------------------------------------------------------
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
    db 0                        ; PARITY PAD, never executed (mega_rfclk
                                ; returns above it): mega_frames_fix went to
                                ; the init tail, and mega_gpfix, mega_gpw and
                                ; mega_null0 stay EVEN (kern_mega size pass 3)
mega_gpfix:
    ; STKBALANCE-OK: rewrites the fault frame in place - SP comes back from BP,
    ; moved by the bytes the emulated CALL pushed or RETF popped
    mov ax, [bp+22]                 ; the error code: S, TI and EXT clear
    or ax, ax
    jz mega_gpw                     ; #GP(0): a WRITE through a code segment
    test al, 0x1F                   ; ...512-aligned (and so TI = EXT = 0)
    jz .gp1                         ; else a pair's selector, or a stale one
.pairq:                             ; A PACKAGE PLACED ABOVE 1MB (KERN-MEGA-
    test al, 3                      ; PLAN 13.3 step 4) far-transferring
    jnz .rep                        ; through its own DS: the error code is
    test al, 4                      ; its pair's DATA selector, and only one
    jz .rep                         ; mega_codesel calls a pair's data half
    mov dx, ax                      ; is taken (DX is spent: .gpok sets it)
    call mega_codesel
    jc .stale
    cmp ax, [bp+22]
    je .rep                         ; a code selector answered as itself
    mov ax, [bp+22]
    jmp short .gpok
.stale:                             ; A FREED SELECTOR POPPED BACK: a claim's
    test al, 4                      ; (an LDT one only - a GDT index read as
    jz .rep                         ; an LDT one ran off its alias and faulted
    push word LOW_SEG               ; in here, KERN-MEGA-PLAN 14.14).
    pop es                          ; LOW_SEG by name, not SS: this #GP may
    cmp ax, [es:mega_ldte]          ;   be on a program's own stack
    jae .rep                        ;   (SPEC.md 20.18.2)
    and ax, 0xFFF8                  ; (OS88_HIGHMEM) or a window's, given back
    cmp ax, MEGA_LDT_FREE0 * 8      ; while DS or ES still held it - which
    jb .rep                         ; real mode lets a program do, the segment
    mov di, ax                      ; being only a number there. A `pop es` or
    push word MEGA_SEL_LDTD         ; `pop ds` of exactly that selector, its
    pop es                          ; entry free, gets the NULL selector
    cmp byte [es:di+5], 0           ; instead: it loads, and a use of it is
    jne .rep                        ; #GP(0) naming the use, not the pop
    mov es, [bp+26]
    mov si, [bp+24]
    mov al, [es:si]
    cmp al, 0x07                    ; pop es
    je .snull
    cmp al, 0x1F                    ; pop ds
    jne .rep
.snull:
    mov ax, [bp+30]                 ; the word the pop is taking
    and ax, 0xFFF8
    cmp ax, di
    jne .rep
    mov word [bp+30], 0
    jmp .resume
.rep:                               ; (the refusals above come through here)
    jmp mega_report
.gp1:
    cmp ax, 0xA000                  ; a heap image, not the ROM or video
    jae .rep
.gpok:
    mov [mega_gps], ax
    mov es, [bp+26]                 ; ES:SI = the faulting instruction (a code
    mov si, [bp+24]                 ; selector is readable)
    mov dx, [bp+2]                  ; DX = its data segment: DS unless told
    xor bx, bx                      ; BL = 1 once a prefix named one
    mov cx, 4                       ; prefixes, at most
.pfx:
    mov al, [es:si]
    mov di, [bp+0]
    cmp al, 0x26                    ; ES:
    je .seg
    mov di, [bp+26]
    cmp al, 0x2E                    ; CS:
    je .seg
    mov di, ss
    cmp al, 0x36                    ; SS:
    je .seg
    mov di, [bp+2]
    cmp al, 0x3E                    ; DS:
    jne .op
.seg:
    mov dx, di
    mov bl, 1
    inc si
    loop .pfx
.repx:                              ; (the refusals below come through here)
    jmp mega_report
.imm:                               ; 9A/EA ptr16:16
    mov cx, [es:si+1]               ; CX = the offset
    mov di, [es:si+3]               ; DI = the segment
    add si, 5                       ; SI = the next instruction
    cmp al, 0x9A
    jmp .target                     ; ZF = 1: a call
.retf:                              ; CB / CA iw: [T] = IP, [T+2] = CS
    mov cx, [bp+30]
    mov di, [bp+32]
    cmp di, [mega_gps]
    jne .repx
    mov dx, 4                       ; DX = the bytes the retf takes away
    cmp al, 0xCA
    jne .rup
    add dx, [es:si+1]
.rup:
    call .alias
    mov [bp+24], cx
    mov [bp+26], ax
    mov si, 28                      ; the frame UP by DX, top word first
.up:
    mov di, [bp+si]
    push si
    add si, dx
    mov [bp+si], di
    pop si
    sub si, 2
    jns .up
    add bp, dx
    jmp .resume
.op:                                ; FF falls through into .ff
    cmp al, 0x9A
    je .imm
    cmp al, 0xEA
    je .imm
    cmp al, 0xCB
    je .retf
    cmp al, 0xCA
    je .retf
    cmp al, 0xFF
    jne .repx
.ff:                                ; FF /3 or /5 [mem]
    mov ah, [es:si+1]               ; AH = modrm
    mov al, ah
    and al, 0x38
    cmp al, 0x18                    ; /3: call far
    je .modrm
    cmp al, 0x28                    ; /5: jmp far
    jne .repx
.modrm:
    mov bh, al                      ; BH = the /reg, for .ea (BL is the flag)
    mov al, ah
    shr al, 6                       ; mod
    cmp al, 3
    je .repx                        ; a register is not a far pointer
    mov cl, ah
    and cl, 7                       ; CL = rm
    xor di, di                      ; DI = the effective address
    cmp al, 0
    jne .base
    cmp cl, 6
    jne .base
    mov di, [es:si+2]               ; mod 0 rm 6: [disp16]
    add si, 4
    jmp short .ea
.base:
    cmp cl, 4
    je .rsi
    cmp cl, 5
    je .rdi
    cmp cl, 7
    je .rbx
    cmp cl, 6
    je .rbp
    test cl, 2                      ; 0,1: BX+..; 2,3: BP+..
    jnz .bp2
    add di, [bp+12]
    jmp short .idx
.bp2:
    add di, [bp+8]
    or bl, bl
    jnz .idx
    mov dx, ss                      ; BP-based: SS, unless overridden
.idx:
    test cl, 1
    jnz .rdi
.rsi:
    add di, [bp+6]
    jmp short .disp
.rdi:
    add di, [bp+4]
    jmp short .disp
.rbx:
    add di, [bp+12]
    jmp short .disp
.rbp:
    add di, [bp+8]
    or bl, bl
    jnz .disp
    mov dx, ss
.disp:
    cmp al, 1
    jne .d16
    mov al, [es:si+2]
    cbw
    add di, ax
    add si, 3
    jmp short .ea
.d16:
    cmp al, 2
    jne .d0
    add di, [es:si+2]
    add si, 4
    jmp short .ea
.d0:
    add si, 2
.ea:
    push ds
    mov ds, dx
    mov cx, [di]                    ; CX = the offset
    mov di, [di+2]                  ; DI = the segment
    pop ds
    cmp bh, 0x18
.target:                            ; ZF = 1 a call, 0 a jmp; CX:DI the target
    pushf
    cmp di, [mega_gps]
    jne .nottarget
    call .alias                     ; AX = the code alias
    popf
    jnz .jmp
    ; --- CALL: the frame down four bytes, the return address above it -----
    mov dx, [bp+26]                 ; the caller's CS
    mov bx, si                      ; BX = the return IP
    xor si, si
    sub sp, 4                       ; SP over the moved frame: an NMI (IF = 0
                                    ; does not stop one) pushes below it
.dn:
    mov di, [bp+si]
    mov [bp+si-4], di
    add si, 2
    cmp si, 30
    jb .dn
    sub bp, 4
    mov [bp+30], bx                 ; the return IP...
    mov [bp+32], dx                 ; ...and CS, where the call put them
.jmp:
    mov [bp+24], cx
    mov [bp+26], ax
.resume:
    mov sp, bp
    pop es
    pop ds
    popa
    add sp, 4                       ; vector and error code
    iret
.nottarget:
    popf
.rep2:
    jmp mega_report
.alias:                             ; AX = DI's code selector: its pair's
    mov ax, di                      ; code half - every image is a pair since
    test al, 4                      ; KERN-MEGA-MEMORY-PLAN MC7.4, and the
    jz .anone                       ; static aliases went with MC7's step 6
    sub ax, 8
    ret
.anone:                             ; a GDT selector: no image's, reported
    mov sp, bp
    jmp short .rep2

; -----------------------------------------------------------------------------
; mega_gpw - #GP(0) from a WRITE through a code segment, done as the code meant
;
; Real mode lets an image use its own segment as data, and on kern_mega that
; segment is read-only. The kernel's own modules are converted at the source
; (PUSH_CSDATA, CSDO); the PACKAGES - some 1,240 such writes and 146
; `push cs / pop` pairs across 37 of them, Pixel alone 594 - run on every
; kernel, so they are met here instead, without a change to any package:
;   * DS or ES is a CODE selector - a package's LDT alias, or the kernel's
;     0x0060 - because the code said `push cs / pop ds`: the register gets the
;     image's DATA segment, which is also the value real mode would have put
;     there, and the instruction runs again;
;   * the instruction carries a CS: prefix: CS cannot be made writable, so the
;     one instruction is copied to mega_tramp with DS: in place of CS:, run
;     there with DS = the image's data segment, and control comes back after
;     it with DS as it was - FLAGS from the instruction, IF as the caller had
;     it. IF is off while it runs, so nothing else reaches the trampoline.
; A fault per write, so a hot loop is slow and right: converting it at the
; source is the fast path. Anything this cannot decode is reported as before.
; -----------------------------------------------------------------------------
mega_gpw:
    ; STKBALANCE-OK: returns by iret from the fault frame, never by ret
    mov ax, [bp+26]                 ; AX = the image's data segment, from CS
    call mega_cs2ds                 ; (.cold's CS has none: DX = 0, and only
    jnc .dsok                       ; the CS: arm needs one)
    xor ax, ax
.dsok:
    mov dx, ax
    mov es, [bp+26]                 ; ES:SI = the instruction
    mov si, [bp+24]
    mov cx, 4                       ; prefixes, at most
    xor bx, bx                      ; BX = the prefixes' count so far
    xor di, di                      ; DI = where the CS: prefix is, +1; 0 none
.pfx:
    mov al, [es:si+bx]
    cmp al, 0x2E
    je .csp
    mov ah, al                      ; 26h, 36h, 3Eh: ES:, SS:, DS: (2Eh is
    and ah, 0xE7                    ;   taken above)
    cmp ah, 0x26
    je .np
    cmp al, 0xF3
    je .np
    cmp al, 0xF2
    je .np
    cmp al, 0xF0
    jne .op
    jmp short .np
.csp:
    lea di, [bx+1]
.np:
    inc bx
    loop .pfx
.rep:                               ; (every refusal below comes through here)
    jmp mega_report
.op:
    or di, di
    jnz .tramp
    ; --- no CS: prefix - a code selector in DS or ES -----------------------
    xor cx, cx                      ; CX = registers fixed
    mov ax, [bp+2]
    call mega_cs2dsw
    jc .es
    mov [bp+2], ax
    inc cx
.es:
    mov ax, [bp+0]
    call mega_cs2dsw
    jc .fixed
    mov [bp+0], ax
    inc cx
    call mega_strfix                ; a MOVS/STOS: the 286 has moved on
.fixed:
    jcxz .noreg
    jmp mega_gpfix.resume           ; the same instruction, again
.noreg:
    jmp mega_null0                  ; ...or segment 0 in DS or ES
.tramp:
    ; --- a CS: write: BX = prefix bytes, AL = the opcode -------------------
    or dx, dx
    jz .rep                         ; a CS: write from .cold
    mov [mega_tcs], di              ; (for the copy, below)
    mov di, bx                      ; DI = the instruction's length so far
    inc di                          ; ...with the opcode
    mov ah, 0                       ; AH = the immediate's bytes
    mov cl, al                      ; ALU r/m,reg: 00-3F with low bits 0/1
    cmp al, 0x40
    jae .grp
    and cl, 0x06
    jnz .rep                        ; (a reg,r/m or AL,imm form: no write)
    jmp short .modrm
.grp:
    cmp al, 0x80
    je .ib
    cmp al, 0x82
    je .ib
    cmp al, 0x83
    je .ib
    cmp al, 0x81
    je .iw
    cmp al, 0xC6
    je .ib
    cmp al, 0xC7
    je .iw
    cmp al, 0xC0
    je .ib
    cmp al, 0xC1
    je .ib
    cmp al, 0x86
    jb .rep3
    cmp al, 0x89
    jbe .modrm                      ; xchg, mov r/m,reg
    cmp al, 0x8C
    je .modrm
    cmp al, 0x8F
    je .modrm
    cmp al, 0xA2                    ; A2/A3: a 16-bit address, no modrm
    je .moffs
    cmp al, 0xA3
    je .moffs
    cmp al, 0xD0
    jb .rep3
    cmp al, 0xD3
    jbe .modrm
    cmp al, 0xFE
    jae .modrm
    cmp al, 0xF6
    je .modrm
    cmp al, 0xF7
    je .modrm
.rep3:
    jmp mega_report
.iw:
    inc ah
.ib:
    inc ah
.modrm:
    mov cl, [es:si+bx+1]            ; the modrm byte, after the opcode
    inc di
    cmp cl, 0xC0
    jae .rep3                       ; a register: no memory written
    cmp cl, 0x80
    jae .d2
    cmp cl, 0x40
    jae .d1
    and cl, 7                       ; mod 0: only rm 6 has a displacement
    cmp cl, 6
    jne .dn
.d2:
    inc di
.d1:
    inc di
.dn:
    cmp al, 0xF6                    ; F6/F7 /0 and /1 (TEST) carry an immediate
    je .test
    cmp al, 0xF7
    jne .len
.test:
    test byte [es:si+bx+1], 0x30
    jnz .len
    mov ah, al                      ; F6: one byte, F7: two
    sub ah, 0xF5
    jmp short .len
.moffs:
    add di, 2                       ; A2/A3: a 16-bit address
.len:
    mov al, ah
    xor ah, ah
    add di, ax                      ; DI = the whole length
    cmp di, MEGA_TRN - 2            ; (- 2: room for 8C's immediate, below)
    ja .rep3
    ; --- copy it, CS: made DS:, NOPs after --------------------------------
    push bx                         ; the opcode's index, for 8C below
    push ds
    pop es                          ; ES = the kernel's data, for the copy
    mov cx, di
    push ds
    mov ds, [bp+26]                 ; DS:SI = the instruction, through CS's
    xor bx, bx                      ; selector (readable)
.cp:
    mov al, [si+bx]
    cmp al, 0x2E
    jne .cp1
    cmp bx, [es:mega_tcs]           ; THE prefix (BX = its index + 1 - 1)
    jae .cp1
    mov al, 0x3E
.cp1:
    mov [es:mega_tramp+bx], al
    inc bx
    loop .cp
    pop ds
    ; --- MOV r/m16, DS or CS (8C /3, 8C /1): the trampoline runs with DS =
    ; the image's data segment and CS = KERNEL_SEG, so either would store the
    ; wrong segment (KERN-MEGA-PLAN 10.3 items 60 and 63). It becomes MOV
    ; r/m16, imm16 (C7 /0, two bytes longer) with the value the code had as
    ; its immediate: the DS it faulted with, or its own CS. ES and SS are
    ; the caller's in the trampoline already.
    pop si                          ; SI = the opcode's index
    cmp byte [mega_tramp+si], 0x8C
    jne .nop
    mov al, [mega_tramp+si+1]       ; the modrm byte
    mov ah, al
    and ah, 0x38                    ; ...its reg field
    mov cx, [bp+2]                  ; reg 3: the caller's DS
    cmp ah, 0x18
    je .sreg
    mov cx, [bp+26]                 ; reg 1: the caller's CS
    cmp ah, 0x08
    jne .nop
.sreg:
    and al, 0xC7                    ; reg 0, the same r/m and displacement
    mov byte [mega_tramp+si], 0xC7
    mov [mega_tramp+si+1], al
    mov [mega_tramp+bx], cx         ; BX = the copied length: the immediate
    inc bx
    inc bx
.nop:
    cmp bx, MEGA_TRN
    jae .copied
    mov byte [mega_tramp+bx], 0x90
    inc bx
    jmp short .nop
.copied:
    mov ax, [bp+24]                 ; back to just past it
    add ax, di
    mov [mega_tret], ax
    mov ax, [bp+26]
    mov [mega_tret+2], ax
    mov ax, [bp+2]                  ; DS as it was, put back after
    mov [mega_tds], ax
    mov [bp+2], dx                  ; ...and the image's for the instruction
    mov byte [mega_tif], 0x90       ; IF: back on after, if it was on
    test byte [bp+29], 0x02
    jz .noif
    mov byte [mega_tif], 0xFB       ; sti
.noif:
    and byte [bp+29], 0xFD          ; ...and off while it runs
    mov word [bp+24], mega_tramp
    mov word [bp+26], KERNEL_SEG
    jmp mega_gpfix.resume

; mega_cs2dsw - mega_cs2ds for a selector a WRITE is about to go through: DS
; or ES in mega_gpw's no-prefix arm (KERN-MEGA-PLAN 10.3 items 59 and 63).
; It walked the claim map once, because the LDT held a code alias for every
; 512-byte base below A000 and a segment built by one-paragraph arithmetic
; loaded as the alias of some other base. Those aliases went with MC7's step
; 6 (KERN-MEGA-MEMORY-PLAN): an LDT selector below the allocator's range is
; the GDT's own entry now, which mega_cs2ds refuses, so the two are one.
mega_cs2dsw equ mega_cs2ds

; AX = a CODE selector -> AX = the DATA selector with its base, CF = 0; CF = 1
; for anything else (a data selector, the null one, .cold's code). An image's
; code selector is the CODE half of its pair, whose data is at + 8
; (KERN-MEGA-MEMORY-PLAN MC7.4); below the allocator's range the LDT is the
; GDT it sits on, and nothing there is an image's (MC7's step 6).
mega_cs2dsf:                        ; ...for a FAR caller (.cold)
    call mega_cs2ds
    retf
mega_cs2ds:
    test al, 4
    jnz .ldt
    cmp ax, KERNEL_SEG
    jne .no
    mov ax, MEGA_SEL_KDATA
    clc
    ret
.ldt:
    and al, 0xF8
    cmp ax, MEGA_LDT_FREE0 * 8      ; the allocator's: the CODE half of a
    jb .no                          ; pair has its data at + 8, and anything
    or al, 4                        ; else there is not an image's
    jmp mega_ldt2ds
.no:
    stc
    ret

; -----------------------------------------------------------------------------
; mega_null0 - SEGMENT 0 in DS or ES (KERN-MEGA-PLAN 10.1 item 17)
;
; Real-mode code reaches the IVT and the BDA through segment 0. In protected
; mode 0 is the NULL selector and the first access through it is #GP(0) - and
; a DRIVER does it to hook its IRQ (SB.DRV, USBMOUSE.DRV) where the kernel's
; own sites take MEGA_SEG0. So the instruction is RUN rather than rewritten:
; the null register becomes LOW0 for exactly one instruction, under the trap
; flag with IF off, and mega_db puts the 0 back and re-reads the IRQ vectors
; into the IDT (mega_ivt_sync), which a hook written after mega_enter would
; otherwise never reach. No decoding: whatever the instruction is, the CPU
; runs it. A REP string op traps after each element and comes back here for
; the next, which is slow and correct.
; -----------------------------------------------------------------------------
mega_null0:
    ; STKBALANCE-OK: returns by iret from the fault frame, never by ret
    xor al, al                      ; AL = what mega_db puts back: 1 DS, 2 ES,
    cmp word [bp+2], 0              ; 4 IF was on
    jne .es
    mov word [bp+2], MEGA_SEL_LOW0
    or al, 1
.es:
    cmp word [bp+0], 0
    jne .any
    mov word [bp+0], MEGA_SEL_LOW0
    or al, 2
    call mega_strfix                ; a STOS/MOVS into segment 0: the same
.any:                               ; 286 restart as mega_gpw's
    or al, al
    jz .no                          ; neither: a #GP(0) of some other kind
    cmp byte [mega_n0], 0
    jne .no                         ; already stepping one: never nests
    test byte [bp+29], 0x02
    jz .noif
    or al, 4
.noif:
    mov [mega_n0], al
    and byte [bp+29], 0xFD          ; IF off for the step...
    or byte [bp+29], 0x01           ; ...and TF on
    jmp mega_gpfix.resume
.no:
    jmp mega_report

; mega_db - #DB, the trap after mega_null0's one instruction. Anything else
; that arrives here is a real debug exception and is reported.
mega_db:
    ; STKBALANCE-OK: returns by iret from the fault frame, never by ret
    mov al, [mega_n0]
    or al, al
    jz mega_null0.no                ; (its `jmp mega_report`, just above)
    mov byte [mega_n0], 0
    test al, 1
    jz .es
    cmp word [bp+2], MEGA_SEL_LOW0    ; ...unless the instruction loaded DS
    jne .es                         ; itself (LDS from the IVT)
    mov word [bp+2], 0
.es:
    test al, 2
    jz .f
    cmp word [bp+0], MEGA_SEL_LOW0
    jne .f
    mov word [bp+0], 0
.f:
    and byte [bp+29], 0xFE          ; TF off
    test al, 4
    jz .sync
    or byte [bp+29], 0x02           ; IF back
.sync:
    call mega_ivt_sync
    jmp mega_gpfix.resume

; -----------------------------------------------------------------------------
; mega_ivt_sync - the IRQ vectors, IVT to IDT, when they have changed
;
; in:   protected mode, DS = KDATA. Every register preserved but FLAGS.
;
; IVT 0Ah-0Fh are IDT 22h-27h and IVT 70h-77h are IDT 70h-77h. They are
; compared against the copy taken at the last sync (64 bytes) and the gates
; rebuilt only on a difference, so the common case is one REPE CMPSW. A
; vector a driver stamped with its own CS holds a PROTECTED-MODE selector -
; its pair's code half - which real mode cannot use and the next reflection
; would jump through, so it is written back as the image's segment (its
; descriptor's base) first, and the gate builder turns that into the pair.
; mega_ivt_syncf is the far door, for a kernel site that writes a vector
; through MEGA_SEG0 (which does not trap).
; -----------------------------------------------------------------------------
section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
mega_ivt_syncf:
    cmp word [cs:k_dsel], KERNEL_SEG
    je .rm                          ; before mega_enter there is no IDT to sync
    push ds
    push word MEGA_SEL_KDATA
    pop ds
    call MEGA_SEL_CODE:mega_ivt_syncm ; (`.mega`'s: KERN-MEGA-SEGMENTS-PLAN)
    pop ds
.rm:
    retf

section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_ivt_sync:
    pushf
    cli                             ; no IRQ through a gate half rebuilt
    pusha
    push es
    push word MEGA_SEL_LOW0
    pop es
    cld
    mov si, 0x08 * 4                ; --- an alias written back as a segment
    call .fixrow
    mov si, 0x70 * 4
    call .fixrow
    mov si, 0x08 * 4                ; --- changed since the last time?
    mov di, mega_ivtsh
    call .cmprow
    jne .build
    mov si, 0x70 * 4
    mov di, mega_ivtsh + 32
    call .cmprow
    je .out
.build:
    push ds                         ; the copy, for next time
    pop es
    push word MEGA_SEL_LOW0
    pop ds
    mov si, 0x08 * 4
    mov di, mega_ivtsh
    mov cx, 16
    rep movsw
    mov si, 0x70 * 4
    mov cx, 16
    rep movsw
    push ds                         ; ...IVT 20h-27h, which is where an IRQ
    pop es                          ; lands in REAL mode too, the PIC staying
    mov si, 0x08 * 4                ; at 20h across a reflection
    mov di, 0x20 * 4
    mov cx, 16
    rep movsw
    push ss                         ; (any data selector but LOW0, for ES -
    pop es                          ; DS is put right from it below)
    push word MEGA_SEL_KDATA
    pop ds
    push word MEGA_SEL_IDT          ; ...and the gates - from IRQ2: IRQ0 and
    pop es                          ; IRQ1 are the kernel's own here (sch_isr,
    mov bx, 0x22                    ; kbm_isr), and their IVT cells hold the
    mov di, 0x22 * 8                ; BIOS's halves FOR A REFLECTION (mega_enter)
.g1:
    call COLD_SEG:mega_idt_gatef
    inc bx
    cmp bx, 0x28
    jb .g1
    mov bx, 0x70
    mov di, 0x70 * 8
.g2:
    call COLD_SEG:mega_idt_gatef
    inc bx
    cmp bx, 0x78
    jb .g2
.out:
    push word MEGA_SEL_IDT          ; gate 21h is mega_i21, IRQ1's or a
    pop es                          ;   package's (SPEC.md 124.31.2, (d1))
    mov word [es:0x21 * 8], mega_i21
    mov word [es:0x21 * 8 + 2], MEGA_SEL_CODE
    xor si, si                      ; ...and 2Fh, 31h, 34h-3Dh: mega_swv
.g4:
    mov bl, [cs:mega_swv + si + 3]
    xor bh, bh
    shl bx, 3
    lea ax, [mega_swv + si]
    mov [es:bx], ax
    mov word [es:bx + 2], MEGA_SEL_CODE
    add si, 4
    cmp si, MEGA_SWVN * 4
    jb .g4
    pop es
    popa
    popf
    ret
.cmprow:                            ; LOW0:SI = 8 IVT cells, KDATA:DI = their
    push ds                         ; copy -> ZF = 1 the same. CMPSW reads
    push es                         ; DS:SI against ES:DI, so the two swap
    pop ds                          ; for it and back
    pop es
    mov cx, 16
    repe cmpsw
    push ds
    push es
    pop ds
    pop es
    ret
.fixrow:                            ; ES:SI = 8 IVT cells
    mov cx, 8
.fx:
    mov ax, [es:si+2]
    mov dx, ax
    and dl, 7
    cmp dl, 4                       ; TI = 1, RPL 0: an LDT selector...
    jne .fn
    cmp ax, MEGA_LDT_FREE0 * 8      ; ...the allocator's - a pair's half a
    jb .fn                          ; driver stamped with its own CS
    call COLD_SEG:mega_s2segc     ; ...whose image is the segment real mode
    cmp ax, 0xFFFF                  ; wants (above 1MB there is none: left
    je .fn                          ; for the gate, the IRQ masked across a
    mov [es:si+2], ax               ; reflection)
.fn:
    add si, 4
    loop .fx
    ret

section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
mega_n0     db 0                    ; mega_null0 -> mega_db: what to put back
mega_ivtsh  times 32 dw 0           ; IVT 08h-0Fh and 70h-77h at the last sync

MEGA_TRN    equ 12                  ; the longest instruction it will copy
mega_tramp:                         ; ...run here, at KERNEL_SEG (written
    times MEGA_TRN nop              ; through the data alias: same bytes)
    mov ds, [cs:mega_tds]
mega_tif:   nop                     ; sti, when the caller's IF was on
    jmp far [cs:mega_tret]
mega_tds    dw 0
mega_tret   dw 0, 0
mega_tcs    dw 0                    ; the CS: prefix's index + 1 (mega_gpw's
                                    ; copy reads it; DI holds it before)

mega_gps    dw 0                    ; mega_gpfix's S

; -----------------------------------------------------------------------------
; THE 286 RESTARTS A FAULTED STRING WRITE ONE ELEMENT LATE (KERN-MEGA-PLAN
; 10.3 item 54.1). mega_gpw and mega_null0 fix a WRITE through a code selector
; or segment 0 by converting the register in the fault frame and running the
; instruction again - which is exact on a 386 (and Bochs) and is NOT on the
; Victory's 80286: a REP MOVSB into HDDTOOL's code alias came back with its
; first byte never written and every later byte in place (`#ERNEL`), so the
; frame's SI and DI had ALREADY moved past the element whose write faulted.
; Nothing was written - ES named a code segment for the whole instruction, so
; the very first write is the one that faults - so the right restart is the
; instruction's own starting registers, and the only question is how far the
; CPU moved them. That is MEASURED rather than assumed: mega_strcal faults a
; REP MOVSB and a plain MOVSB of its own once, at mega_enter, and keeps what
; the frame said (how many elements SI, DI and CX had moved); mega_strfix takes it
; back off every MOVS/STOS restart. A 386 measures 0 and nothing changes.
; -----------------------------------------------------------------------------
mega_sdr    db 0, 0, 0, 0           ; REP MOVS: elements SI, DI, CX moved,
                                    ; then the saved IP's offset into it
mega_sdp    db 0, 0, 0, 0           ; a plain MOVS: the same (CX unused)
            db 0                    ; PARITY PAD, never read: mega_strcal's
                                    ; seven cells went with its #GP handler
                                    ; (kern_mega size pass 3), and mega_fd*
                                    ; and wm_pkgcall stay EVEN
MEGA_SCOFF  equ 0x0100              ; the probe's SI and DI: any offset, the
                                    ; write never happens
MEGA_SCCNT  equ 8                   ; ...and its CX: room for an advance of
                                    ; more than one element to be SEEN

section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
; mega_strfix - a MOVS or STOS whose ES the fault frame has just had
; converted: take the 286's early advance back off SI, DI and CX (mega_strcal's
; figures, DF's direction, the element's size). Anything else returns at
; once. BP = the frame, DS = KDATA. Preserves every register
mega_strfix:
    push ax
    mov al, [mega_sdr]
    or al, [mega_sdr+1]
    or al, [mega_sdr+2]
    or al, [mega_sdp]
    or al, [mega_sdp+1]
    jz .ret0                        ; a CPU that restarts exactly
    push bx
    push cx
    push dx
    push si
    push es
    mov es, [bp+26]                 ; ES:SI = the instruction
    mov si, [bp+24]
    mov bx, mega_sdp                ; BX = the figures: plain, until a REP
    mov cx, 4
.pfx:
    mov al, [es:si]
    cmp al, 0xF3
    je .rep
    cmp al, 0xF2
    je .rep
    mov ah, al                      ; 26h, 2Eh, 36h, 3Eh: a segment's
    and ah, 0xE7
    cmp ah, 0x26
    je .np
    cmp al, 0xF0
    jne .op
    jmp short .np
.rep:
    mov bx, mega_sdr
.np:
    inc si
    loop .pfx
    jmp short .out
.op:                                ; (CH = 0: CX is what the walk left, 1-4)
    mov dx, 1                       ; DX = one element, signed by DF
    test al, 1
    jz .b
    inc dx
.b:
    and al, 0xFE
    cmp al, 0xA4                    ; MOVSB/MOVSW
    je .dir
    cmp al, 0xAA                    ; STOSB/STOSW
    jne .out
.dir:                               ; (AL = A4h MOVS or AAh STOS, to .nodi)
    test byte [bp+29], 0x04         ; DF
    jz .fwd
    neg dx
.fwd:
    mov cl, [bx+1]                  ; DI back, by the elements it moved
    jcxz .nodi
.di:
    sub [bp+4], dx
    loop .di
.nodi:
    cmp al, 0xA4                    ; (STOS: SI is not its)
    jne .nosi
    mov cl, [bx]                    ; SI back, the same
    jcxz .nosi
.si:
    sub [bp+6], dx
    loop .si
.nosi:
    cmp bx, mega_sdr
    jne .out
    mov cl, [bx+2]                  ; ...and CX up by what it was taken down
    add [bp+16], cx                 ; (CH is 0)
.out:
    pop es
    pop si
    pop dx
    pop cx
    pop bx
.ret0:
    pop ax
    ret
section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)

; -----------------------------------------------------------------------------
; mega_dsimg / mega_csdata - an image's own DATA segment, for PUSH_CSDATA and
; CSDO (kernel/kernel.asm). FAR, and called from the image: the CS a far call
; pushes IS the caller's, so it is read off the return address rather than
; passed. In real mode that CS is the segment itself; in protected mode it is
; the CODE half of the image's pair, whose data is + 8 (KERN-MEGA-MEMORY-PLAN
; MC7.4) - or the kernel's own CS, whose data is MEGA_SEL_KDATA. FLAGS and
; every register but the answer preserved.
; -----------------------------------------------------------------------------
mega_dsimg:                         ; out: DS = the caller's image, as data
    push bp
    mov bp, sp
    pushf
    push ax
    mov ax, [ss:bp+4]               ; the caller's CS (the prefix kept: a
                                    ; parity byte for csdata and the .text
                                    ; after it, size pass 3)
    cmp word [cs:k_dsel], KERNEL_SEG
    je .rm
    and al, 0xF8
    cmp ax, MEGA_LDT_FREE0 * 8      ; an image: a CODE/DATA PAIR from the
    jae .pair                       ; allocator, data = code + 8
    mov ax, MEGA_SEL_KDATA - (8 | 4) ; ...or the kernel's own CS: the add
.pair:                              ; below makes it MEGA_SEL_KDATA, so the
    add ax, 8 | 4                   ; two arms share one tail (the wallpaper
.rm:                                ; merge's size pass, SPEC.md 136.10.1:
    mov ds, ax                      ; -6; the add's flags die in the popf)
    pop ax
.tail:                              ; (mega_csdata's tail too, -1)
    popf
    pop bp
    retf

mega_csdata:                        ; the word under the return address - the
    push bp                         ; caller's `push cs` - made its data
    mov bp, sp                      ; segment
    pushf
    cmp word [cs:k_dsel], KERNEL_SEG
    je .rm
    and byte [bp+6], 0xF8
    cmp word [bp+6], MEGA_LDT_FREE0 * 8
    jae .pair                       ; an image: the pair's data half...
    mov word [bp+6], MEGA_SEL_KDATA - (8 | 4)    ; ...or the kernel's own
.pair:                              ; data, through the same add (-3, as
    add word [bp+6], 8 | 4          ; mega_dsimg's)
.rm:
    jmp short mega_dsimg.tail       ; popf / pop bp / retf


section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
    db 0                        ; PARITY PAD, never executed (mega_strfix
                                ; returns above it): mega_mods_fix and
                                ; mega_vfix went to the init tail, and
                                ; mega_fd* stays EVEN (kern_mega size pass 3)
; mega_p2d - DX = a real-mode segment -> DX = the DATA selector of the live
; claim based there, CF = 0; CF = 1 (DX kept) none is. At the switch, for a
; word real mode wrote (KERN-MEGA-MEMORY-PLAN MC7.4). Clobbers nothing else
mega_p2d:
    push bx
    push si
    or dx, dx
    jz .no
    mov si, mem_tab
    mov bx, mem_sel
.l:
    cmp [ss:si+MC_SEG], dx
    je .f
    add si, MC_SIZE
    inc bx
    inc bx
    cmp si, mem_tab + MEM_MAX * MC_SIZE
    jb .l
.no:
    stc
    jmp short .o
.f:
    push es                         ; (the slot: the tables' tail)
    MXT_ES
    mov bx, [es:bx]
    pop es
    or bx, bx
    jz .no
    mov dx, bx                      ; (CF = 0: the `or`)
.o:
    pop si
    pop bx
    ret

section .cold
; mega_s2segc - FAR (`.cold`; every caller names it directly): AX = a selector -> AX = the real-mode segment with the
; same base. READ OFF
; THE DESCRIPTOR rather than assumed: an identity selector's base is N x 16 by
; construction, but GDT entries 1-7 are the kernel's own and MEGA_SEL_ODD's
; base moves, and a DMA transfer handed the wrong segment lands where nothing
; can watch it - it took the API table out once, from a package load whose
; decompressor target was MEGA_SEL_ODD. A base above 1MB has no real-mode
; segment and comes back as 0xFFFF, which no BIOS transfer can land on.
mega_s2segc:
    cmp byte [ss:mega_pm], 0        ; REAL MODE: AX is a segment already
    je .ret                         ; (mega_oddsegc's note)
    or ax, ax
    jz .ret                         ; the null selector: 0, as it was
    push es
    push bx
    mov bx, ax
    mov ax, MEGA_SEL_WIN            ; the GDT, as data...
    test bl, 4
    jz .rd
    mov ax, MEGA_SEL_LDTD           ; ...or an LDT descriptor, through LDTD
.rd:                                ; (the GDT's own entries below the
    and bl, 0xF8                    ; allocator's range, MC7's step 6)
    mov es, ax
    mov ax, [es:bx+3]               ; AX = base 23:8
    mov bl, [es:bx+2]               ; BL = base 7:0
    cmp ah, 0x0F
    ja .high
    shl ax, 4                       ; the base over 16: 23:8 up a nibble,
    shr bl, 4                       ; and 7:4 into the low one
    or al, bl
    jmp short .out
.high:
    mov ax, 0xFFFF
.out:
    pop bx
    pop es
.ret:
    retf

%ifdef MEGA_E9
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_drvsayf:                       ; FAR: ES = a driver image just placed
    push ax                         ; above 1MB (drv_hi_move): its name to E9,
    push si                         ; for a debug port to read (item 82)
    mov si, mega_mdrv
    call mm_puts
    xor si, si
.n:
    mov al, [es:si+16]
    or al, al
    jz .e
    call mm_putc
    inc si
    cmp si, 15
    jb .n
.e:
    mov al, 10
    call mm_putc
    pop si
    pop ax
    retf
section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
; THE DEBUG PORT'S WRITERS, twice from one body: `.text`'s for the code that
; runs in real mode or below the switch, and `.mega`'s (mm_*) for the code that
; lives there - each reads its strings through ITS OWN CS, so a string goes in
; the segment of the code that prints it (KERN-MEGA-SEGMENTS-PLAN 3.6)
%macro MEGA_E9IO 1
%1 %+ say:                              ; SI = a NUL string: to E9 and return
    call %1 %+ puts
    ret
%1 %+ puts:
    push ax
.l:
    mov al, [cs:si]
    inc si
    or al, al
    jz .d
    call %1 %+ putc
    jmp .l
.d:
    pop ax
    ret
%1 %+ putc:
    out 0xE9, al
    ret
%1 %+ hex4:
    push ax
    mov al, ah
    call %1 %+ hex2
    pop ax
%1 %+ hex2:
    push ax
    shr al, 4
    call .n
    pop ax
.n:
    push ax
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe .o
    add al, 7
.o:
    call %1 %+ putc
    pop ax
    ret
%endmacro
    MEGA_E9IO mega_
section .mega                       ; ...and `.mega`'s, with ITS strings
    MEGA_E9IO mm_
%endif ; MEGA_E9 (from mega_drvsayf: a shipped kern_mega has no E9 writer)
section .mega                       ; the 8042's wait (kept beside mega_kbw)
mm_kbw:
    xor cx, cx
.w:
    in al, 0x64
    test al, 2
    loopnz .w
    ret
%ifdef MEGA_E9
mega_mon    db "kern_mega: protected mode", 10, 0
mega_mhd13  db "kern_mega: a fixed-disk transfer went to the BIOS (int 13h reflected)", 10, 0
mega_mdrv   db "kern_mega: above 1MB: ", 0
mega_mfdoff db "kern_mega: native floppy OFF - eight fallbacks in a row", 10, 0
mega_mfdon  db "kern_mega: native floppy ", 0
mega_mfdfb  db "kern_mega: floppy fell back to the BIOS at step ", 0
mega_mflt   db 10, "kern_mega FAULT vector ", 0
mega_mfst   db "  stack: ", 0
mega_mreg   db 10, "  ES DS DI SI BP SP BX DX CX AX SS: ", 0
mega_mscal  db 'kern_mega: string restart r', 0
mega_mscalp db ' p', 0
%endif
section .text

; ---- the API's hot cells' stubs (OSAPI_SLOT's kern_mega arm) --------------
; One per OSAPI_SLOT, in table order: DS = the kernel's data, then on to the
; routine, whose near `ret` goes back to the cell's `pop ds / retf`.
%assign mega_i 0
%rep mega_nslot
mega_sl_%[mega_i]:
    mov ds, [cs:k_dsel]
    jmp mega_slt_%[mega_i]
 %assign mega_i mega_i + 1
%endrep

; ---- ...and OSAPI_FJCELL's: DS = the kernel's data, then the far jump to the
; .cold body, which pops the DS the cell pushed and retf's for it
%assign mega_i 0
%rep mega_nfj
mega_fj_%[mega_i]:
    mov ds, [cs:k_dsel]
    jmp COLD_SEG:mega_fjt_%[mega_i]
 %assign mega_i mega_i + 1
%endrep

; ---- the inline cells that store a register (MEGA_ICW's kern_mega arm) ----
%macro MEGA_ICW_STUB 2
mega_icw_%1:
    push ds
    mov ds, [cs:k_dsel]
    mov [%1], %2
    pop ds
    retf
%endmacro
    MEGA_ICW_STUB gfx_color, al
    MEGA_ICW_STUB osapi_seed, ax
%ifndef BANDCOMP
    MEGA_ICW_STUB gfx_b1ink, ax
%endif
    MEGA_ICW_STUB ico_c1, ax
; (MEGA_ICWB_STUB's six - the handler setters' stores through the data alias
; - went with the setters: a window's handlers are its class's, SPEC.md
; 11.104, kernel size pass 19)

; mega_bhex4 / mega_bhex2 - AX (AL) as 4 (2) hex digits at ES:DI
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_bhex4:
    push ax
    mov al, ah
    call mega_bhex2
    pop ax
mega_bhex2:
    push ax
    shr al, 4
    call .n
    pop ax
.n:
    push ax
    and al, 15
    cmp al, 10                      ; 0-9 -> '0'-'9', 10-15 -> 'A'-'F'
    sbb al, 0x69
    das
    stosb
    pop ax
    ret

; -----------------------------------------------------------------------------
; mega_hibnc - int 13h AH=02h/03h into or out of a buffer ABOVE 1MB, for a
;              caller that is not the file layer (KERN-MEGA-PLAN 14.1 answer
;              11): a run at a time through a buffer below it - the
;              read-ahead's landing, nine page-safe sectors that are scratch
;              between fills, or dsk_secbuf when the landing is shed - each
;              run a NESTED int 13h, which goes native or is reflected like
;              any other. The file layer bounces a fixed disk's own
;              (dsk_xfer's `.bounce`); a FLOPPY run into a pool claim it
;              hands down as it is, for the native path to read in place
;              (dsk_runcap, KERN-MEGA-PLAN 14.156), so it arrives here only
;              when that path hands the call back - as does a program that
;              issues its own int 13h from a high window
; in:  BP = mega_svc's frame (ES restored to the caller's selector), DS = KDATA,
;      IF = 0
; out: the frame's AH = the status, AL = sectors moved, CF in its FLAGS
; clobbers: AX..DI, ES (mega_svc pops the frame). FAR: it is .mega's, because
;           kern_mega's .text + .bss is the one 64KB segment and was within
;           33 bytes of it
;
; A request stays inside one track, as the BIOS's own rule is, so a run
; advances CL's sector number and nothing else. IF stays 0 between runs
; (the gate's), so no task can take the landing between the copy and the
; transfer: dsk_xfer's own fills raise [sch_lock] around theirs
; -----------------------------------------------------------------------------
; mega_rmaskf - FAR: the IRQ lines a service reflection masks (KERN-MEGA-PLAN
; 14.1 answer 18). BX = B8h on the master and 3Fh on the slave, less the
; MOUSE's line where its own ISR can run in real mode: everything on its path
; is 8086 code at KERNEL_SEG, and the one word that names a selector,
; [k_dsel], is KERNEL_SEG for the reflection (mega_svc). So the pointer moves
; through a reflected disk transfer, under SPEC.md 7.4's gates as on kern_big.
; The line stays masked when the mouse has not settled, when a DRIVER feeds
; it (its ISR may be an image above 1MB), when the vector is not the kernel's
; (a thief the theft repair has not been synced from), and for int 10h - the
; arrow must not draw in the middle of a mode set or a font load. A line whose
; real-mode vector is an OPTION ROM's is left open as well, on every service
; (KERN-MEGA-PLAN 14.73): a PicoMEM's multiplexer copies its Sound Blaster's
; blocks there, and its disk is one of those services.
; THE ONE WORD WAS NOT ONE (KERN-MEGA-PLAN 14.75): since MC7.4 the cursor's
; frame buffer is a SELECTOR too - [vid_seg] and VSEG's [k_vsa] - and the
; ISR loaded it as a segment, so every arrow it moved through a reflection
; was drawn into kernel memory at selector x 16 and the one on the glass was
; left there. mega_vrm makes them segments for the call and mega_svc_back
; puts them back; a display it cannot do that for keeps the line shut.
; in: BP = mega_svc's frame, DS = KDATA. out: BX. Clobbers AX
; -----------------------------------------------------------------------------
section .cold
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_rmaskf:
    mov bx, 0x3FB8
    cmp byte [ss:bp+20], 0x10       ; (the prefix kept: a parity byte, size pass 3)
    je .out
.nv:                                ; (far, BX = 3FB8h: the real-mode bracket's
    cmp byte [mou_seen], 0          ; entry, which has no vector - fsx_rdownf)
    je .out
    push es
    mov ax, MEGA_SEL_LOW0
    mov es, ax
    mov al, [mou_port]
    cmp al, MOU_P2ROW
    je .p2
    cmp al, MOU_FEEDROW
    jae .k
    mov al, [mou_line]
    cmp al, MOU_L4
    je .v4
    cmp al, MOU_L3
    jne .k
    cmp word [es:0x23*4+2], KERNEL_SEG  ; IRQ3's vector in real mode (base 20h)
    jmp short .vec
.v4:
    cmp word [es:0x24*4+2], KERNEL_SEG  ; ...or IRQ4's
.vec:
    jne .k
    not al
    and bl, al
    jmp short .k
.p2:
    cmp word [es:0x74*4+2], KERNEL_SEG
    jne .k
    and bh, ~0x10 & 0xFF            ; IRQ12, the slave's bit 4
.k:
    pop es
    cmp bx, 0x3FB8                  ; THE LINE IS OPEN, SO THE ARROW WILL BE
    je .out                         ; DRAWN IN REAL MODE (KERN-MEGA-PLAN
    call mega_vrm                   ; 14.75): the frame buffer's words become
    jnc .out                        ; the SEGMENTS they name - and where they
    mov bx, 0x3FB8                  ; cannot, the line stays shut
.out:
    push es                         ; ...AND EVERY LINE AN OPTION ROM OWNS
    push dx                         ; (KERN-MEGA-PLAN 14.73): its handler is
    push si                         ; real-mode code in a ROM, which runs in
    mov ax, MEGA_SEL_IDT            ; the reflection as it is - and a
    mov es, ax                      ; PicoMEM's multiplexer (SPEC.md 34.10.1)
    mov si, 0x20*8                  ; is how its Sound Blaster's every block
    mov dx, 1                       ; is copied, and how its sample clock's
.rl:                                ; IRQs arrive: masked for a whole
    test bx, dx                     ; reflected int 13h - its own disk's -
    jz .rn                          ; the card played nothing it was not
    cmp word [es:si+2], MEGA_SEL_CODE   ; given and dropped the block IRQs.
    jne .rn                         ; THE KERNEL'S OWN VERDICT, not the
    mov ax, [es:si]                 ; vector's value: an IVT cell can hold
    sub ax, mega_irv                ; a SELECTOR (a driver's ISR, any value
    cmp ax, 14*6                    ; at all), so the test is the line's
    jae .rn                         ; gate - a reflecting stub (mega_irv),
    not dx                          ; which mega_irqrom builds only where the
    and bx, dx                      ; IVT cell named an option ROM. The SB's
    not dx                          ; own line stays masked, and that bit is
.rn:                                ; what the multiplexer reads before it
    add si, 8                       ; raises a software int
    cmp dx, 0x80                    ; (the master's last: the slave's gates
    jne .rs                         ; are at 70h)
    mov si, 0x70*8
.rs:
    shl dx, 1
    jnz .rl
    pop si
    pop dx
    pop es
    mov [mega_rmask], bx
    retf

; mega_vrm - the words the pointer's ISR draws through, made REAL SEGMENTS
; for a service reflection whose mask lets the ISR run (mega_rmaskf;
; KERN-MEGA-PLAN 14.75). cur_move reaches the frame buffer through exactly
; two: [vid_seg] (the 1bpp move and the planar draw) and VSEG's [k_vsa] (the
; planar save and restore) - both selectors since MC7.4, which a real-mode
; `mov es` takes as a paragraph. PROTECTED MODE, DS = KDATA, IF = 0 (the
; gate's, to mega_svc_back), so no protected-mode draw sees them changed.
; out: CF = 0 done, the selectors banked in [mega_vsw] for mega_vback;
;      CF = 1 refused and nothing changed - a PACKED display (its cursor is a
;      driver's far call, VIDEXT, through a selector) or a frame buffer above
;      1MB. Clobbers AX
; TWO DISPLAYS (SPEC.md 7.4.6, the audit's D1): cur_move_multi's vid_ctx_act
; COPIES each display's record into the live block, so each record's own
; [vid_seg] word is made a segment too. The live word is asked first, and
; only it can refuse - an above-1MB frame buffer is no extended display's -
; so a refusal still changes nothing.
; THE PACKED TEST IS THE DESKTOP'S KIND, NOT THE LIVE DEPTH (SPEC.md
; 120.12.3): a VESA primary extends onto a Hercules, and [vid_planes] is the
; display drawn on LAST - the Hercules' 1 while the arrow sits on the packed
; display, whose hook real mode would far-call as a paragraph. [vid_kind] is
; VESA on every arrangement with a packed display in it (a bracket on the
; Hercules moves it to HERC and darks the other), and the same seven bytes.
; ...EXCEPT a Hercules PRIMARY's (SPEC.md 120.22): there the packed display
; is DISPLAY 1 and [vid_kind] is HERC, so display 1's record is asked too
mega_vrm:
    cmp byte [vid_kind], VID_VESA
    je .no
    mov ax, [vid_seg]
    call COLD_SEG:mega_s2segc     ; AX = the segment with its base...
    cmp ax, 0xFFFF                  ; ...or none, above 1MB
    je .no
    cmp byte [vid_ndisp], 1
    jbe .live
    cmp byte [vid_ctx + VID_CTX_SZ + VID_CTX_KIND], VID_VESA
    je .no                          ; ...and a packed DISPLAY 1 (a Hercules
                                    ; primary's, SPEC.md 120.22): the arrow
                                    ; can cross onto it inside the reflection
    push ax                         ; (the live word was asked first and is
    mov ax, [vid_ctx]               ; one of these two: each is a card's
    call COLD_SEG:mega_s2segc     ; aperture, below 1MB, so neither can
    xchg ax, [vid_ctx]              ; refuse once it has passed)
    mov [mega_vsw+4], ax            ; record 0's [vid_seg]...
    mov ax, [vid_ctx + VID_CTX_SZ]
    call COLD_SEG:mega_s2segc
    xchg ax, [vid_ctx + VID_CTX_SZ]
    mov [mega_vsw+6], ax            ; ...and record 1's
    pop ax
.live:
    xchg ax, [vid_seg]
    mov [mega_vsw], ax
    mov ax, VGA_SEG                 ; (mega_vfixall's own source for it)
    xchg ax, [k_vsa]
    mov [mega_vsw+2], ax
    clc
    ret
.no:
    stc
    ret

; mega_vback - mega_vrm undone (SPEC.md 7.4.6): the live [vid_seg] and
; [k_vsa], and on two displays both records' [vid_seg], back to the selectors
; [mega_vsw] banked; nothing when no reflection converted them. Its two
; callers are mega_svc_back and fsx_rdownf, both in .mega, both IF = 0, DS =
; KDATA. Clobbers AX
mega_vback:
    xor ax, ax
    xchg ax, [mega_vsw]
    or ax, ax
    jz .r
    mov [vid_seg], ax
    mov ax, [mega_vsw+2]
    mov [k_vsa], ax
    xor ax, ax
    xchg ax, [mega_vsw+4]
    or ax, ax
    jz .r                           ; one display: the records were not touched
    mov [vid_ctx], ax
    mov ax, [mega_vsw+6]
    mov [vid_ctx + VID_CTX_SZ], ax
.r: ret

mega_hibnc:
    xor bx, bx                      ; ES:BX = the landing: the read-ahead's
    mov di, DSK_BNC_SECS << 8       ; DSK_BNC_SECS sectors (14.167)...
    mov ax, [dsk_rah_bnc]
    or ax, ax
    jnz .have
    mov ax, ss                      ; ...or LOW_SEG's dsk_secbuf, one sector
    mov bx, dsk_secbuf              ; at a time
    mov di, 1 << 8
.have:
    mov es, ax
    mov ax, [bp+18]                 ; DI = the cap (high) and the caller's
    xor ah, ah                      ; sectors left (low)
    or di, ax
    mov si, [bp+12]                 ; SI = where in the caller's buffer
    mov cx, [bp+16]                 ; CX = the CHS the run is asked with
    mov dx, [bp+14]                 ; DL = the drive, DH = the head: a run is
                                    ; carried across heads and cylinders here
                                    ; (.adv). The int 13h is bracketed by
                                    ; pusha/push es, so a ROM that spends
                                    ; any of them costs nothing; .copy keeps
                                    ; them too
.run:
    mov ax, di                      ; AL = left, AH = the cap
    or al, al
    jz .ok
    cmp al, ah
    jbe .n
    mov al, ah
.n:
    mov ah, cl                      ; ...and stops at its TRACK's end: the
    and ah, 0x3F                    ; caller's run may cross a head - a fixed
    neg ah                          ; disk's goes to the cylinder's end
    add ah, [disk_spt]              ; (SPEC.md 18.91.5), a floppy's too
    inc ah                          ; (18.91.1) - and the ROM carried that in
    jle .nk                         ; one call, which a chunk at a time must
    cmp al, ah                      ; do itself. AH = the track's sectors
    jbe .nk                         ; left, by the geometry the caller's CHS
    mov al, ah                      ; was made with ([disk_spt]); a sector
.nk:                                ; past it leaves the old cap alone
    cmp byte [bp+19], 3
    jne .xfer
    call .copy                      ; a write: the caller's run down first
.xfer:
    mov ah, [bp+19]
    push ax                         ; [this run's sectors]
    pusha                           ; the loop's state is in BX CX DX SI DI
    push es                         ; and ES, so they are banked rather than
    int 0x13                        ; trusted to the ROM (14.135); native or
    pop es                          ; reflected, the landing low. CF is read,
    jnc .ixok                       ; and on a failure AH is too: the ROM's
    mov si, sp                      ; status goes into the banked run word,
    mov [ss:si+17], ah              ; under the pusha frame, before popa
                                    ; throws AX away - and SI with it, its
                                    ; own (mov writes no flag)
.ixok:
    popa
    jc .err
    pop ax                          ; AL = this run's sectors, AH = the call
    cmp ah, 2
    jne .adv
    call .copy                      ; a read: the run up after
.adv:
    xor ah, ah
    sub di, ax                      ; (the cap stays: AL <= the sectors left)
    mov ah, cl                      ; THE NEXT CHS: the sector on, and past
    and ah, 0x3F                    ; the track's end (where .n stopped the
    add ah, al                      ; run) sector 1 of the next head, and
    and cl, 0xC0                    ; past the last head the next cylinder -
    cmp ah, [disk_spt]              ; it was `add CL, AL`, which asked a
    jbe .samet                      ; ROM for sector 18 of a 17-sector track
    mov ah, 1                       ; and was the field's "Disk error"
    inc dh                          ; opening a file off the hard disk into
    cmp dh, [disk_heads]            ; a claim above 1MB (KERN-MEGA-PLAN
    jb .samet                       ; 14.20)
    mov dh, 0
    inc ch
    jnz .samet
    add cl, 0x40                    ; (cylinder bits 8-9 in CL's top)
.samet:
    or cl, ah
    mov ah, al
    xor al, al                      ; AX = sectors x 256...
    shl ax, 1                       ; ...x 2 = bytes
    add si, ax
    jmp .run
.ok:
    xor ah, ah
    and byte [bp+26], 0xFE
    jmp short .ans
.err:
    pop ax                          ; AH = the ROM's status (.xfer), AL this
                                    ; run's sectors: not moved
    or byte [bp+26], 1
.ans:
    mov al, [bp+18]                 ; AL = the sectors moved: the caller's
    mov cx, di                      ; less those left
    sub al, cl
    mov [bp+18], ax
    retf
; AL = the run's sectors; [ss:bp+19] = 3 the caller's buffer to the low one,
; else back. Preserves every register
.copy:
    pusha
    push ds
    push es
    mov ch, al                      ; CX = sectors x 256 words
    xor cl, cl
    mov di, bx
    mov dx, es                      ; DX = the landing
    mov bx, [bp+0]                  ; BX = the caller's selector
    cmp byte [bp+19], 3
    jne .back
    mov ds, bx                      ; (ES is the landing already)
    jmp short .mv
.back:
    xchg si, di
    mov es, bx
    mov ds, dx
.mv:
    cld
    rep movsw
    pop es
    pop ds
    popa
    ret

; -----------------------------------------------------------------------------
; mega_claimf - FAR: THE POOL'S ONE CLAIM (SPEC.md 50.6.14). Every claim kern_mega
;              makes above 1MB is this body: one pool block of AX KB and the
;              selectors its SHAPE asks for over it
; in:  AX = KB (1..65535), DS = KDATA
;      DH = the OWNER: 0 the caller ES names (mega_ownerf - an OS88_HIGHMEM
;           package's 0A0h | slot, an OS88_DRV_HICLAIM driver's 0C0h | row;
;           anyone else refused), else that owner byte (MX_KOWN, MX_KDRV,
;           80h | slot)
;      DL = the SHAPE: 0 one selector up to 64KB (past 64KB a run, MX_FHUGE,
;           for a NAMED owner only - an ES owner's plain claim is 64KB at
;           most); MCL_RUN a run at BX's step at any size (OSAPI_MEM_HUGE's);
;           MCL_CODE a code/data PAIR over the block's first CX + 1 bytes;
;           MCL_DMA as 0 with a head of CX KB (1..64) in one 64KB page
;      BX = the ASK: an ES owner's window step (8000h every 32KB, 4000h every
;           16KB, below); MX_KOWN's MEM_* tag (its rank for the shed, and a
;           purgeable one kept: MX_FPURGE, the tag in MX_AUX); 0 otherwise
; out: CF = 0, DX = the selector - the one, the run's first, or the pair's
;      DATA half (its code half DX - 8); CF = 1 nothing taken (not protected
;      mode, an owner the pool refuses, no room after the pool's own pack and
;      shed, no run of LDT entries). Every other register kept, but BX = 0
;      when a window every 32KB or 16KB was asked and given
;
; BX = 8000h (KERN-MEGA-PLAN 14.41): selector k is the 64KB window from 32KB
; x k, cut at the claim's end - OSAPI_XMEM_RUN's shape on a claim that moves,
; so a reader of records of 32KB or less finds ANY of them whole in the window
; at (offset >> 15), at (offset & 7FFFh). MX_FH32 says so; mx_unsel frees
; (KB + 31) / 32 selectors, the regrow refuses it, and a move takes 64KB
; pieces with FSXF_RATE's hook held off throughout (the odd windows cross
; every cut: mx_cpflags, KERN-MEGA-PLAN 14.49) - one step with interrupts
; off only while the package has a sample ISR open
;
; The pieces are contiguous because the block is: a selector's base is the
; block's plus 64KB x its index, and its limit 64KB - 1 but the last's, which
; is the claim's own end. The run is the block's MX_SEL, its first selector,
; MX_FHUGE says so, and mx_unsel frees all of it with the block - at
; OSAPI_MEM_FREE or at the instance's teardown, exactly as a one-selector
; claim is. The block MOVES (mx_compactf): the selectors stay, their bases
; follow it. "No room" is the pool's FREE KB, not its largest run - mx_alloc
; packs every movable block down before it refuses
; -----------------------------------------------------------------------------
section .cold                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
MCL_RUN     equ 1               ; mega_claimf's DL (SPEC.md 50.6.14)
MCL_CODE    equ 2
MCL_DMA     equ 4
; mega_claimkf - FAR: the KERNEL's spelling (SPEC.md 11.96.19, 50.6.14): AX =
; KB, BX = its MEM_* tag -> mega_claimf's answer, DH = MX_KOWN and DL = 0.
; A block of 64KB or less is ONE selector and not MX_FHUGE - exactly the
; block the kernel's pool claims always were, so the regrow (mega_kregrowf's
; .one) and every other reader see no difference; past that it is a run
mega_claimkf:
    mov dx, MX_KOWN << 8
mega_claimf:
    push ax
    push bx
    push si
    push di
    push bp
    push es                         ; (mega_hugebf's six: .o6)
    push cx
    push dx                         ; [ss:sp] = the shape, for after mx_alloc
    cmp byte [mega_on], 0
    je .no
    or ax, ax
    jz .no
    xor si, si                      ; SI = the step: a window every 64KB...
    mov bl, dh
    or bl, bl
    jz .es
    cmp bl, MX_KOWN                 ; A NAMED OWNER. The kernel's tag ranks it:
    jne .top                        ; a cache at its own level...
    cmp bh, MEM_PG_MIN
    jb .top
    cmp bh, MEM_PG_MAX
    jbe .take
.top:
    mov bh, 0                       ; ...anything else above every cache
    jmp short .take
.es:                                ; THE CALLER'S, by ES
    test dl, MCL_RUN
    jz .one
    mov si, bx                      ; ...whose window step the ask is
    jmp short .who
.one:
    cmp ax, 64                      ; one selector: 64KB at most
    ja .no
.who:
    call MEGA_SEL_CODE:mega_ownerf  ; BL = 0A0h | slot (or 0C0h | row)
    jc .no
    test dl, MCL_DMA
    jz .take
    cmp cx, 64                      ; a head of 1..64KB...
    ja .no
    cmp bl, 0xC0                    ; ...and a package's, never a driver's,
    jae .no                         ; whose own 8237 code may not take a base
.take:                              ; that moves
    inc byte [sch_lock]             ; the base is aimed before any other
    mov bp, ax                      ; task can compact it away (14.37)
    test dl, MCL_DMA
    jz .nd
    call mega_dmahset               ; CL = the head, for mx_alloc's walk
.nd:
    call mega_kbc                   ; DX:AX = bytes
    call MEGA_SEL_CODE:mx_allocf    ; DX:AX = the block's base
    jc .nol
    mov di, sp
    test byte [ss:di], MCL_CODE
    jz .win
    mov cx, [ss:di+2]               ; A PAIR: the caller's CX, the limit
    call MEGA_SEL_CODE:mega_ldt_alloc2f ; AX = its code half
    jc .nop                         ; (DX:AX still the base)
    add ax, 8
    xchg ax, dx                     ; DX = the data half; MX_SEL stays 0
    jmp short .out                  ; (CF = 0: the add)
.win:
    mov cx, bp
    call mega_hgcntx                ; CX = the selectors for SI's step
    push word MEGA_SEL_LDTD
    pop es
    pushf
    cli                             ; the scan and the claim are one step
    call mega_hgfree                ; DI = a run of CX free entries
    jc .full
    push bx
    mov bx, bp
    call mega_hgfillx               ; ...filled at SI's step
    pop bx
    popf
    lea bp, [di+4]                  ; BP = the first selector (TI = 1)
    MXT_ES
    call mega_mxat                  ; DI = the block's entry
    mov [es:di+MX_SEL], bp
    mov dx, bp
    mov bp, sp
    xor ax, ax                      ; AL = the flags, ONE store below
    test byte [bp], MCL_RUN
    jnz .run
    cmp word [es:di+MX_KB], 64      ; one selector up to 64KB...
    jbe .kc
.run:
    mov al, MX_FHUGE                ; ...and a run past it, or asked for
    cmp si, 0x8000
    jne .n32
    mov al, MX_FHUGE | MX_FH32
    jmp short .met
.n32:
    cmp si, 0x4000
    jne .kc
    mov al, MX_FHUGE | MX_FH16
.met:
    mov word [bp+12], 0             ; the caller's BX: 0, the ask was met
.kc:
    cmp bl, MX_KOWN                 ; THE KERNEL'S: a purgeable tag kept
    jne .ok
    or bh, bh
    jz .ok
    mov bp, [bp+12]                 ; (the caller's BX: its tag)
    mov [es:di+MX_AUX], bp
    or al, MX_FPURGE
.ok:
    or [es:di+MX_FL], al            ; (CF = 0)
    jmp short .out
.full:
    popf                            ; no run: the block goes back
.nop:
    call MEGA_SEL_CODE:mx_freef
.nol:
    stc
.out:
    dec byte [sch_lock]             ; (dec leaves CF)
    pop bp                          ; (the shape: DX is the answer)
    jmp short .o
.no:
    pop dx
    stc
.o:
    pop cx
.o6:                                ; (mega_hugebf's epilogue: its six)
    pop es
    pop bp
    pop di
    pop si
    pop bx
    pop ax
    retf

; -----------------------------------------------------------------------------
; mega_hugeqf - FAR: OSAPI_MEM_HUGE's QUERY in protected mode (KERN-MEGA-
; MEMORY-PLAN MC5, D6): AX = the largest CONVENTIONAL claim (mem_avail_lvl_x's
; answer), BX = the claim's shape (the caller's BX), ES = the caller -> AX =
; the largest one claim of the cell's can be: the pool alone (mx_maxrun - a
; caller its pool owner rule admits), the conventional heap alone, or the
; BRIDGE - the pool's run cut to whole 64KB windows and then the heap less its
; 64KB reserve (D8). Exact for the pack the claim will make; real mode, AX
; unchanged. Every other register kept
;
; NO BRIDGE FOR BX = 4000h OR 8000h (MEGA-HUGE-PLAN F3): a window every 16KB
; or 32KB is 64KB LONG, so the windows overlap and some window spans every
; 32KB (16KB) boundary of the claim - the cut between a pool piece and a heap
; piece included. One descriptor cannot cover two places, so no shape of that
; claim can straddle a cut, and the guarantee it exists for (any 32KB record
; whole in ONE window) would be lost at the seam even if it could. mega_hugebf
; refuses those claims, and the ask answered the bridge figure for them all
; the same - a promise the claim then broke. Their answer is the better of
; the two ALONE, which is what such a claim is granted
; -----------------------------------------------------------------------------
mega_hugeqf:
    cmp byte [mega_on], 0
    je .r
    push bx
    push cx
    push dx
    mov cx, ax                      ; CX = the heap's
    call MEGA_SEL_CODE:mega_ownerf  ; may it have the pool at all?
    jc .o
    call MEGA_SEL_CODE:mx_maxrunf   ; AX = the pool's
    mov dx, ax
    cmp ax, cx
    jae .b
    mov ax, cx                      ; AX = the better of the two alone
.b:
    mov bx, sp
    mov bx, [ss:bx+4]               ; the caller's BX: the claim's shape
    test bl, HUGE_NOBRIDGE          ; no bridge asked for: the better alone
    jnz .d                          ; (KERN-MEGA-PLAN 14.169)
    cmp bx, 0x4000
    je .d                           ; ...whose overlapping windows never
    cmp bx, 0x8000                  ; bridge (above, and mega_hugebf)
    je .d
    cmp dx, 64
    jb .d
    cmp cx, MEGA_RESKB
    jbe .d
    and dl, 0xC0                    ; whole windows, then the heap above its
    sub cx, MEGA_RESKB              ; reserve
    add dx, cx
    jnc .b2
    mov dx, 0xFFFF
.b2:
    cmp dx, ax
    jbe .d
    mov ax, dx
.d:
    pop dx
    pop cx
    pop bx
.r:
    retf
.o:
    mov ax, cx
    jmp short .d

; -----------------------------------------------------------------------------
; mega_hugebf - FAR: OSAPI_MEM_HUGE's BRIDGE (KERN-MEGA-MEMORY-PLAN MC5, D7),
; tried when neither the pool nor the heap alone could take the claim.
; in:  AX = KB, BX = the ask (a 32KB or 16KB step is never bridged), ES = the
;      caller, DS = KDATA
; out: CF = 0, DX = the first of ONE run of data selectors, a 64KB window
;      each, CX = 8: the first windows over a POOL block of whole 64KB, the
;      rest over a CONVENTIONAL claim of the remainder (whose own pair it
;      keeps), the heap left at least MEGA_RESKB; CF = 1 nothing claimed.
;
; Each piece is the record it would be alone, so it MOVES alone: a pool
; block's descriptors follow it (mx_cpmove), a claim's follow it
; (mega_mpmovef), and each piece's windows are freed with it (mx_unsel for
; the pool's, mega_cdfree for the claim's). The pool record says MX_FBRIDGE
; and names the claim in MX_AUX, so OSAPI_MEM_FREE of DX frees both; the
; instance's teardown frees each as its own. Not regrown (CF = 1)
; -----------------------------------------------------------------------------
mega_hugebf:
    cmp byte [mega_on], 0
    je .no0
    test bl, HUGE_NOBRIDGE          ; the caller refused a bridge (14.169)
    jnz .no0
    cmp bx, 0x4000
    je .no0
    cmp bx, 0x8000
    jne .go
.no0:
    stc
    retf
.go:
    push ax
    push bx
    push si
    push di
    push bp
    push es
    mov bp, ax                      ; BP = KB wanted
    call MEGA_SEL_CODE:mega_ownerf  ; BL = the pool owner
    jc .no
    mov [mega_bfown], bl
    call MEGA_SEL_CODE:mx_maxrunf   ; AX = the pool's best run
    and al, 0xC0                    ; ...in whole 64KB windows
    mov si, bp
    dec si
    and si, 0xFFC0                  ; (less than the whole claim: the pool
    cmp ax, si                      ; alone has been asked and could not)
    jbe .p
    mov ax, si
.p:
    or ax, ax
    jz .no
    mov [mega_bfp], ax              ; P = the pool's piece
    sub bp, ax                      ; BP = C, the heap's
    push bx
    COLDCALL mmf_osapi_mem_avail      ; AX = the heap's largest claim
    pop bx
    sub ax, MEGA_RESKB
    jb .no
    cmp ax, bp
    jb .no                          ; ...less the reserve: short
    mov ax, bp                      ; --- the CONVENTIONAL piece, first: it
                                    ; is the one a compaction may take time
    COLDCALL mmf_mem_claim_ownhi      ; over, and nothing is held yet.
    jc .no                          ; From the TOP (14.169): the heap's end,
                                    ; never the fill point, where what the
                                    ; bottom stack sheds under it would cut
                                    ; the free run in two (14.166's rule)
    mov [mega_bfc], dx              ; (its pair's data selector)
    inc byte [sch_lock]             ; --- the POOL piece, and the run, one step
    mov ax, [mega_bfp]
    call mega_kbc
    mov bl, [mega_bfown]
    call MEGA_SEL_CODE:mx_allocf    ; DX:AX = its base
    jnc .gp
.noc:
    dec byte [sch_lock]
    mov dx, [mega_bfc]              ; the heap's piece back
    mov bp, sp
    mov es, [bp]                    ; (the caller's ES, for its ownership)
    COLDCALL mmf_osapi_mem_free
.no:
    stc
    jmp mega_claimf.o6              ; (its epilogue: the same six pushes)
.gp:
    mov [mega_bfbase], ax
    mov [mega_bfbase + 2], dx
    mov cx, [mega_bfp]
    call mega_hgcnt
    mov si, cx                      ; SI = the pool's windows
    mov cx, bp
    call mega_hgcnt                 ; CX = the heap's
    add cx, si
    push word MEGA_SEL_LDTD
    pop es
    pushf
    cli
    call mega_hgfree                ; DI = a run of CX free entries
    jc .full
    push di
    mov cx, si
    mov bx, [mega_bfp]
    mov ax, [mega_bfbase]
    mov dx, [mega_bfbase + 2]
    call mega_hgfill                ; the pool's windows...
    shl si, 3
    add di, si
    push di
    mov ax, [mega_bfc]
    call MEGA_SEL_CODE:mega_selbasef ; DX:AX = the heap piece's base
    pop di
    mov cx, bp
    call mega_hgcnt
    mov bx, bp
    call mega_hgfill                ; ...and the heap's, after them
    pop di
    popf
    lea bp, [di+4]                  ; BP = the run's first selector
    mov ax, [mega_bfbase]
    mov dx, [mega_bfbase + 2]
    mov bl, [mega_bfown]            ; (mega_mxat matches on the owner too)
    MXT_ES                          ; (the caller's ES is banked: claimf.o6)
    call mega_mxat                  ; DI = the pool block's entry
    mov [es:di+MX_SEL], bp
    or byte [es:di+MX_FL], MX_FHUGE | MX_FBRIDGE
    mov ax, [mega_bfc]
    mov [es:di+MX_AUX], ax
    dec byte [sch_lock]
    mov dx, bp
    mov cx, 8
    mov ax, [mega_bfp]              ; WHERE THE CUT IS (14.169): the caller's
    shr ax, 6                       ; BX = the pool piece's windows, so window
    mov bp, sp                      ; BX (DX + 8 x BX) is the conventional
    mov [bp+8], ax                  ; piece's first (BP: .out pops the caller's)
    clc
    jmp mega_claimf.o6              ; (.out's own jump: no hop through it)
.full:
    popf
    mov ax, [mega_bfbase]
    mov dx, [mega_bfbase + 2]
    call MEGA_SEL_CODE:mx_freef
    jmp .noc

; mega_hgcntx - CX = KB, SI = the ask (8000h a window every 32KB, 4000h
; every 16KB, else 64KB) -> CX = the run's selectors. Clobbers nothing else
mega_hgcntx:
    cmp si, 0x8000
    je mega_hgcnt.c32
    cmp si, 0x4000
    je mega_hgcnt.c16
                                    ; (64KB: falls in)
; mega_hgcnt - CX = KB -> CX = a run's selectors, one per 64KB. ONE ROUNDED
; DIVIDE, halved in front: ceil(ceil(x / 2) / 32) is ceil(x / 64), and the
; carry RCR takes back keeps a 64K-1 count whole (vsp1 k-mega, -8)
mega_hgcnt:
    add cx, 1
    rcr cx, 1
.c32:                               ; ...one per 32KB
    add cx, 1
    rcr cx, 1
.c16:                               ; ...one per 16KB
    add cx, 15
    rcr cx, 1
    shr cx, 3
    ret

; mega_hugec - OSAPI_MEM_HUGE's CONVENTIONAL arm in protected mode (KERN-MEGA-
; MEMORY-PLAN MC7.4): DX = the claim mmf_mem_claim_own has just made (its
; pair's data selector), AX = its KB, BX = the ask (8000h a window every 32KB,
; 4000h every 16KB, else every 64KB) -> CF = 0, DX = the first of a RUN of
; data selectors over it, a 64KB window each (the last its end), CX = 8, BX =
; 0 when a 32KB or 16KB step was asked and given; CF = 1 no run of LDT entries
; was free (the caller gives the claim back). The pair is remade as the entry
; BEFORE the run, so the run's first selector IS the claim's value - its code
; half at - 8, as for every claim - and every window is based in the block:
; mega_mpmovef rebases them with a move and mega_mpfreef frees them with it.
; Not regrown past its first 64KB. Clobbers nothing else
mega_hugec:
    push ax
    push bx
    push si
    push di
    push bp
    push es
    mov si, bx                      ; SI = the ask
    mov bp, ax                      ; BP = KB
    MXT_ES                          ; (the caller's ES is banked: .o)
    mov bx, mem_sel
.f:
    cmp [es:bx], dx
    je .got
    inc bx
    inc bx
    cmp bx, mem_sel + MEGA_MSELN * 2
    jb .f
    jmp .no
.got:
    push bx                         ; [the claim's mem_sel slot]
    mov cx, bp
    call mega_hgcntx                ; CX = the windows...
    inc cx                          ; ...and the code half before them
    push dx                         ; [the old data selector]
    mov di, dx
    and di, 0xFFF8
    push word MEGA_SEL_LDTD
    pop es
    mov ax, [es:di+2]
    mov dl, [es:di+4]
    xor dh, dh                      ; DX:AX = the claim's base
    pushf
    cli                             ; the scan and the claim are one step
    call mega_hgfree                ; DI = a run of CX free entries
    jc .full
    push bx
    mov bx, bp
    push cx
    mov cx, 1                       ; the code half: the first 64KB or the
    call mega_hgfill                ; claim's end, as a window's...
    pop cx
    mov byte [es:di+5], 0x9A        ; ...but CODE
    add di, 8
    dec cx
    call mega_hgfillx               ; the windows, at SI's step
    pop bx
    popf
    pop ax                          ; the old pair goes back
    push ax
    sub ax, 8
    call MEGA_SEL_CODE:mega_ldt_freef
    pop ax
    call MEGA_SEL_CODE:mega_ldt_freef
    pop bx                          ; the slot...
    lea dx, [di+4]                  ; ...holds the run's first selector
    MXT_ES
    mov [es:bx], dx
    mov cx, 8
    cmp si, 0x8000
    je .met
    cmp si, 0x4000
    jne .ok
.met:
    mov bp, sp
    mov word [bp+8], 0              ; the caller's BX: 0, the ask was met
.ok:
    clc
    jmp short .o
.full:
    popf
    pop dx
    pop bx
.no:
    stc
.o:
    pop es
    pop bp
    pop di
    pop si
    pop bx
    pop ax
    ret

; mega_hgchk - ES = MEGA_SEL_LDTD, DI = an entry's offset, CX = a count ->
; CF = 0 the CX entries from DI are all free (DI and CX kept); CF = 1 one is
; taken or the LDT ends first, and DI = that entry. Clobbers nothing else
mega_hgchk:
    push cx
    push di
.l:
    cmp di, [ss:mega_ldte]
    jae .no
    cmp byte [es:di+5], 0
    jne .no
    add di, 8
    loop .l
    pop di
    pop cx
    clc
    ret
.no:
    pop cx                          ; (the DI it was asked from, dropped)
    pop cx
    stc
    ret

; mega_hgfree - ES = MEGA_SEL_LDTD, CX = a count -> CF = 0 and DI = the
; first of CX consecutive free entries; CF = 1 there is no such run. The
; caller holds interrupts off from here to its fill. Clobbers nothing else
mega_hgfree:
    mov di, MEGA_LDT_FREE0 * 8
.s:
    call mega_hgchk
    jnc .r
    add di, 8                       ; past the taken one
    cmp di, [ss:mega_ldte]
    jb .s
    stc
.r:
    ret

; -----------------------------------------------------------------------------
; THE REGROW OF A HUGE CLAIM THE POOL'S OWN DID NOT TAKE (docs/plans/
; MEGA-HUGE-PLAN.md F8, KERN-MEGA-PLAN 14.174, SPEC.md 50.3.5). Three routes,
; the cheapest first, and none ever changes what a refusal leaves:
;   * a BRIDGE regrown to its pool piece or less gives its conventional piece
;     back and is the pool's one run, cut where it stands;
;   * a bridge's CONVENTIONAL PIECE, or a claim mega_hugec made a run over, is
;     regrown as the heap regrows any claim (mem_regrow: in place, or moved
;     with every window based in it) and its windows refitted - the run
;     extended into the entries straight after it, or cut (mega_hgcpr);
;   * otherwise CLAIM, COPY, FREE (mega_hugek): OSAPI_MEM_HUGE's own claim of
;     the new size, a window at a time copied, the old one freed. One run
;     stays one run (the pool's or the heap's); only a bridge may come back
;     a bridge. A regrow keeps the claim's SHAPE, so HUGE_NOBRIDGE's promise
;     (one run of memory) outlives every regrow without a flag to say so
; -----------------------------------------------------------------------------

; mega_hugergf - FAR (osapi_mem_regrow, `.cold`): DX = the first selector of a
; POOL claim (MX_FHUGE, a window every 64KB) that mega_claimregrowf did not
; resize - a bridge, or one run the pool cannot hold at AX KB - AX = the new
; KB, ES = the caller -> CF = 0, DX = the claim's first selector now (the
; same one unless it was claimed again); CF = 1 no such claim of the caller's
; (or one of 32KB or 16KB windows, which never regrows), or no room: nothing
; changed. Every other register kept
mega_hugergf:
    push ax
    push bx
    push cx
    push si
    push di
    push bp
    push es
    mov bp, sp                      ; [bp] = the caller's ES
    or ax, ax
    jz .no
    call mega_claimfind             ; SI = its entry, ES = the tables' tail
    jc .no
    mov bl, [es:si+MX_FL]
    test bl, MX_FHUGE
    jz .no
    test bl, MX_FH32 | MX_FH16      ; (their windows overlap: never regrown,
    jnz .no                         ; 14.41)
    mov cx, [es:si+MX_KB]           ; CX = the pool's KB: the claim's, or a
    test bl, MX_FBRIDGE             ; bridge's pool piece
    jnz .br
    mov bx, HUGE_NOBRIDGE           ; ONE RUN the pool cannot hold: claimed
    mov es, [bp]                    ; again as one run, copied and freed
    call mega_hugek
    jmp short .o
.no:
    stc
.o:
    pop es
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    retf
.br:
    mov di, [es:si+MX_AUX]          ; DI = the conventional piece's value
    cmp ax, cx
    ja .bc
    push dx                         ; --- DOWN INTO THE POOL PIECE ---------
    mov dx, di
    mov es, [bp]
    COLDCALL mmf_osapi_mem_free      ; the piece, and the run's windows over
    pop dx                          ; it with it (mega_mpfreef's mega_cdfree)
    jc .no
    MXT_ES                          ; ...and the claim is the pool's one run,
    and byte [es:si+MX_FL], ~MX_FBRIDGE ; which mega_claimregrowf cuts where it
    mov word [es:si+MX_AUX], 0      ; stands (a shrink or a level is never
    mov es, [bp]                    ; refused)
    COLDCALL mega_claimregrowf
    jmp short .o
.bc:                                ; --- THE CONVENTIONAL PIECE REGROWN ---
    push ax
    push dx
    sub ax, cx                      ; AX = the piece's new KB
    mov si, cx
    shr si, 6                       ; (the pool piece is whole windows:
    shl si, 3                       ; mega_hugebf's P)
    add si, dx                      ; SI = window P, the piece's first
    mov dx, di
    mov es, [bp]
    push ax
    push cx
    mov cx, 0xFFFF
    COLDCALL mem_hrecf              ; AX = the piece's KB now
    mov bx, ax
    pop cx
    pop ax
    jc .bcok                        ; (CF = 1 there: refused, nothing changed)
    push cx
    mov cx, bx                      ; CX = the piece's KB now
    call mega_hgcpr                 ; regrown, and its windows refitted
    pop bx                          ; BX = the pool piece's KB
    jnc .bcok
    add cx, bx                      ; CX = the claim's KB now
    pop dx
    pop ax
    xor bx, bx                      ; a bridge again allowed: it was one
    call mega_hugek
    jmp short .o
.bcok:
    pop dx                          ; (the claim's first selector: kept)
    pop ax
    jmp short .o                    ; (CF as the jnc or the jc left it)

; mega_hugecrgf - FAR (osapi_mem_regrow's conventional arm, `.cold`): DX = a
; conventional claim's value, AX = the new KB, ES = the caller. A claim over
; 64KB that mega_hugec made a RUN over (window 1 based 64KB past window 0) is
; regrown with its windows (mega_hgcpr), else claimed again as one run, copied
; and freed (mega_hugek) -> CF = 0, DX = the claim now; CF = 1 ZF = 1 such a
; run, refused, nothing changed - and a run of 32KB or 16KB windows always
; is, as in the pool; CF = 1 ZF = 0 no run at all: the plain regrow is the
; answer (a claim of 64KB or less below 1MB is the heap's ordinary claim and
; regrows as one). Keeps the rest
mega_hugecrgf:
    push ax
    push bx
    push cx
    push si
    push di
    push es
    mov bx, ax                      ; BX = the new KB
    mov cx, 0xFFFF
    COLDCALL mem_hrecf              ; AX = its KB
    jc .not
    cmp ax, 64
    jbe .not
    mov cx, ax                      ; CX = its KB
    push dx
    mov ax, dx
    call MEGA_SEL_CODE:mega_selbasef ; DX:AX = window 0's base
    pop di                          ; (the claim, still banked)
    push di
    and di, 0xFFF8                  ; DI = window 0's entry
    push es
    push word MEGA_SEL_LDTD
    pop es
    mov si, [es:di+8+4]             ; window 1: present data (the access
    and si, 0xFE00                  ; byte less its ACCESSED bit, which the
    cmp si, 0x9200                  ; CPU sets on a load)...
    jne .nw
    mov si, [es:di+8+2]
    sub si, ax                      ; ...based SI past window 0
    jnz .s32
    mov si, [es:di+8+4]
    sub si, dx
    and si, 0xFF                    ; (the high byte's difference)
    cmp si, 1
    jne .nw
    push cx                         ; A RUN OF 64KB WINDOWS - every one of
    call mega_hgcnt                 ; them, or it is the heap's claim with a
    call mega_hcrun                 ; SUB that happens to sit after its pair
    pop cx
    pop es
    pop dx
    jc .not
    mov ax, bx                      ; regrown with them, its first window
    mov si, dx                      ; the claim
    call mega_hgcpr
    jnc .o
    mov bx, HUGE_NOBRIDGE           ; ...else claimed again, one run
    call mega_hugek
    jnc .o
.ref:
    cmp ax, ax                      ; ZF = 1: a run, and refused
    stc
    jmp short .o
.s32:
    cmp si, 0x8000                  ; a window every 32KB or 16KB (in the
    je .r32                         ; same 64KB): never regrown, as in the
    cmp si, 0x4000                  ; pool
    jne .nw
.r32:
    pop es
    pop dx
    jmp short .ref
.nw:
    pop es
    pop dx
.not:
    or sp, sp                       ; ZF = 0: no run
    stc
.o:
    pop es
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    retf

; mega_hcrun - ES:DI = window 0's entry (ES = the LDT), DL:AX = its base, CX
; = the windows a run of the claim's size has -> CF = 0 entries 1..CX-1 after
; it are each a present data descriptor based 64KB on from the last: the run
; mega_hugec made; CF = 1 they are not. Keeps every register
mega_hcrun:
    push ax
    push cx
    push dx
    push si
    push di
    dec cx
    jz .ok
.l:
    add di, 8
    inc dl                          ; 64KB on
    mov si, [es:di+4]
    and si, 0xFE00
    cmp si, 0x9200
    jne .no
    cmp [es:di+2], ax
    jne .no
    cmp [es:di+4], dl
    jne .no
    loop .l
.ok:
    clc
    jmp short .o
.no:
    stc
.o:
    pop di
    pop si
    pop dx
    pop cx
    pop ax
    ret

; mega_hgcpr - a run's CONVENTIONAL piece regrown and its windows refitted:
; DX = the piece's value (a claim of the caller's), SI = the selector of the
; run's first window over it (DX itself for mega_hugec's claim, window P of a
; bridge), CX = its KB now, AX = the KB it is to have, ES = the caller ->
; CF = 0 regrown in place or moved (mem_regrow, whose move rebases every
; window based in it), the windows over it the new KB's - the run extended
; into the entries straight after it, or cut and the cut entries free;
; CF = 1 nothing changed: no room, or an entry the extension needs is taken.
; sch_lock is held throughout, so no task takes an LDT entry between the
; test and the fill. Every register kept
mega_hgcpr:
    pusha
    push es
    mov bp, sp                      ; [bp] ES, [bp+14] CX, [bp+16] AX
    inc byte [sch_lock]
    call mega_hgcnt                 ; CX = its windows now
    mov bx, cx
    mov cx, ax
    call mega_hgcnt                 ; CX = the windows it is to have
    mov di, si
    and di, 0xFFF8                  ; DI = the first one's entry
    push word MEGA_SEL_LDTD
    pop es
    cmp cx, bx
    jbe .rg
    push cx
    push di
    sub cx, bx                      ; the entries more it needs, straight
    shl bx, 3                       ; after the run
    add di, bx
    call mega_hgchk
    pop di
    pop cx
    jc .no
.rg:
    mov es, [bp]
    COLDCALL osapi_mem_regrow_c      ; the piece (its value kept: a selector
    jc .no                          ; is the same when its bytes move)
    mov ax, dx
    call MEGA_SEL_CODE:mega_selbasef ; DX:AX = its base now
    push word MEGA_SEL_LDTD
    pop es
    mov bx, [bp+16]
    call mega_hgfill                ; windows 0..CX-1, the last to its end
    mov ax, cx
    mov cx, [bp+14]
    call mega_hgcnt                 ; CX = the windows it had
    sub cx, ax
    jbe .ok
    shl ax, 3
    add di, ax                      ; DI = the first one past its end
.cut:
    cmp byte [es:di+5], 0           ; (mega_mpgap may have freed it: it was
    je .cn                          ; based in what the cut gave back)
    lea ax, [di+4]
    call MEGA_SEL_CODE:mega_ldt_freef
.cn:
    add di, 8
    loop .cut
.ok:
    clc
    jmp short .o
.no:
    stc
.o:
    dec byte [sch_lock]             ; (dec keeps CF)
    pop es
    popa
    ret

; mega_hugek - CLAIM, COPY, FREE: AX = the new KB, CX = the claim's KB now,
; DX = its first selector, BX = the shape the new one may take (HUGE_NOBRIDGE,
; or 0: a bridge allowed), ES = the caller, DS = KDATA -> CF = 0, DX = the new
; claim's first selector: OSAPI_MEM_HUGE's own claim of AX KB, the first
; min(old, new) KB copied in a window at a time under sch_lock (no task runs,
; so nothing of the caller's reads either half-way), the old one freed as
; OSAPI_MEM_FREE frees it, and the old conventional piece's MC_RLOC declared
; on the new (OSAPI_MEM_MOVABLE: a pool block's refusal is harmless, every
; one moves); CF = 1 the new claim was refused and nothing changed. Old and
; new are held at once - this route's price, and why it is the last. Every
; other register kept
mega_hugek:
    push ax
    push bx
    push cx
    push si
    push di
    push bp
    push ds
    push es
    mov bp, sp                      ; [bp] ES, [bp+2] DS, [bp+10] CX,
    push dx                         ; [bp+12] BX, [bp+14] AX; [bp-2] the old
    COLDCALL mega_bfpcf             ; a bridge: its conventional piece
    mov cx, 0xFFFF                  ; (CF = 1, DX kept, for anything else)
    COLDCALL mem_hrecf              ; CX = the MC_RLOC to carry
    jnc .rl
    xor cx, cx                      ; (a pool claim: none)
.rl:
    mov dx, [bp-2]
    push cx                         ; [bp-4]
    mov ax, [bp+14]
    mov bx, [bp+12]
    COLDCALL mmf_osapi_mem_huge      ; DX = the new claim
    jc .no
    push dx                         ; [bp-6]
    mov ax, [bp+14]                 ; AX = the KB to copy: the smaller
    cmp ax, [bp+10]
    jbe .k
    mov ax, [bp+10]
.k:
    mov si, [bp-2]
    mov di, dx
    inc byte [sch_lock]
.cp:
    mov cx, 0x8000                  ; a whole window, in words...
    cmp ax, 64
    jae .w
    mov cx, ax                      ; ...or the KB left
    shl cx, 9
.w:
    push si
    push di
    mov ds, si
    mov es, di
    xor si, si
    xor di, di
    cld
    rep movsw
    pop di
    pop si
    mov ds, [bp+2]                  ; (KDATA again)
    add si, 8
    add di, 8
    sub ax, 64
    ja .cp
    dec byte [sch_lock]
    mov dx, [bp-2]                  ; the old claim goes...
    mov es, [bp]
    COLDCALL mmf_osapi_mem_free
    pop dx                          ; DX = the new
    pop ax                          ; ...and the declaration comes with it
    or ax, ax
    jz .nd
    mov es, [bp]
    COLDCALL osapi_mem_movable_x
.nd:
    pop cx                          ; (the old claim's word: CX is the
    clc                             ;   frame's at .o)
    jmp short .o
.no:
    pop cx                          ; (the MC_RLOC word)
    pop dx
    stc
.o:
    pop es
    pop ds
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

; mega_hgfill - ES:DI = a run's first entry, CX = its length, DX:AX = the
; block's base, BX = its KB: the run's descriptors, present data, a 64KB
; window each and the last ending at the claim's end. SI = 8000h: a window
; every 32KB from mega_hgfill32 instead, each still 64KB long (OSAPI_XMEM_RUN's
; shape, KERN-MEGA-PLAN 14.41). Clobbers nothing
mega_hgfillx:                       ; mega_hgfill at SI's step (mega_hgcntx's)
    cmp si, 0x8000
    je mega_hgfill32
    cmp si, 0x4000
    jne mega_hgfill
    pusha                           ; (a window every 16KB)
    mov bp, 16                      ; BP = the step, in KB
    jmp short mega_hgfill.go
mega_hgfill32:
    pusha
    mov bp, 32
    jmp short mega_hgfill.go
mega_hgfill:
    pusha
    mov bp, 64
.go:
    pushf
    cld
.fill:
    push ax
    mov ax, 0xFFFF                  ; a whole 64KB...
    cmp bx, 64
    jae .lim
    mov ax, bx                      ; ...or the claim's end
    shl ax, 10
    dec ax
.lim:
    stosw
    pop ax
    stosw                           ; base 15:0
    push ax
    mov al, dl
    mov ah, 0x92                    ; base 23:16, data, present: taken
    stosw
    xor ax, ax
    stosw
    pop ax
    mov si, bp                      ; the next window: the base on by the
    shl si, 10                      ; step - 4000h, 8000h, or (64KB) 0 and
    add ax, si                      ; the carry into DL by hand
    adc dl, 0
    cmp si, 1                       ; (CF = 1: SI = 0, the 64KB step)
    adc dl, 0
    sub bx, bp
    loop .fill
    popf
    popa
    ret

; mega_mxat - DX:AX = a block's linear base, BL = its owner, ES = the tables'
; tail -> DI = its mx_tab entry (the caller knows there is one). Clobbers
; nothing else
mega_mxat:
    push ax
    push dx
    sub dx, MEGA_XPOOL >> 16
    shr ax, 10
    shl dx, 6
    or ax, dx                       ; AX = the block's KB from the pool
    mov di, mx_tab_end - MX_BLKSZ   ; (from the END: one live block has that
.f:                                 ; base, so the order is free, and the
    cmp word [es:di+MX_KB], 0       ; walk's end is DI = 0, mx_tab less one
    je .fn                          ; entry - kern_mega size pass 3)
    cmp [es:di+MX_OFF], ax
    jne .fn
    cmp [es:di+MX_OWN], bl
    je .fs
.fn:
    sub di, MX_BLKSZ
    jnz .f
.fs:
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; mega_xmrunf - FAR: OSAPI_XMEM_RUN's body in protected mode (KERN-MEGA-PLAN
;               14.16): a RUN of data selectors over an OSAPI_XMEM_ALLOC block,
;               one every 32KB and each a 64KB window, so ANY 32KB of the block
;               lies wholly inside one of them - the one at (offset >> 15),
;               at (offset & 7FFFh). What a reader of records of 32KB or less
;               needs to read them IN PLACE, where OSAPI_MEM_HUGE's run (a
;               window every 64KB) cuts a record that straddles 64KB in two
; in:  DX:AX = the block's token (its linear base), BL = the caller, DS = KDATA
; out: CF = 0, DX = the first selector, CX = 8 (the step); CF = 1, AX = 2 not
;      the base of a block the caller owns, or the block has a selector
;      already (OSAPI_XMEM_SEL's or a run), AX = 1 no run of free LDT entries.
;      Every other register kept
; The run is the block's MX_SEL with bit 0 set (an RPL nobody hands out):
; mx_unsel frees (KB + 31) / 32 entries for it, and mega_xmsel refuses to
; re-aim it. The block MOVES (KERN-MEGA-MEMORY-PLAN MC3): DX:AX is its token,
; the run is made where the block is, and the compactor rebases every
; descriptor of it with the block, cut every 64KB with the package's rate
; hook held off (mx_cpflags) since every one of its windows crosses a cut
; -----------------------------------------------------------------------------
mega_xmrunf:
    push bx
    push si
    push di
    push bp
    push es
    cmp byte [mega_on], 0           ; (real mode: none, AX = 1)
    jne .on
.one:
    mov ax, 1
    jmp short .fail
.notl:
    dec byte [sch_lock]
    jmp short .not
.notp:
    pop dx
.not:
    mov ax, 2
.fail:
    stc
.out:
    pop es
    pop bp
    pop di
    pop si
    pop bx
    retf
.on:
    test ax, 0x03FF                 ; a block's base is a whole KB
    jnz .not
    or dh, dh
    jnz .not                        ; above 16MB: no pool there
    push dx
    sub dx, MEGA_XPOOL >> 16
    jc .notp                        ; below the pool
    shr ax, 10                      ; (protected mode: a 286's shifts)
    shl dx, 6
    or ax, dx                       ; AX = its KB from the pool's base
    pop dx
    inc byte [sch_lock]             ; the scan to the MX_SEL store: the
    MXT_ES                          ; block stays where MX_OFF says (14.37)
    mov di, mx_tab_end - MX_BLKSZ   ; (ES the tail; the caller's: .out. From
.f:                                 ; the end: a token is one block's)
    cmp word [es:di+MX_KB], 0
    je .fn
    cmp [es:di+MX_OWN], bl
    jne .fn
    cmp [es:di+MX_AUX], ax          ; its TOKEN (MC3): OSAPI_XMEM_RUN is the
    je .fs                          ; cell's alone, so the owner is one
.fn:
    sub di, MX_BLKSZ
    jnz .f
    jmp .notl
.fs:
    cmp word [es:di+MX_SEL], 0
    jne .notl                       ; (a selector already: one view a block)
    mov ax, [es:di+MX_OFF]          ; DX:AX = where the block is now
    mov dx, ax
    shl ax, 10
    shr dx, 6
    add dx, MEGA_XPOOL >> 16
    mov bx, [es:di+MX_KB]           ; BX = KB
    mov cx, bx
    call mega_hgcnt.c32            ; CX = the selectors, one per 32KB
    push di
    push word MEGA_SEL_LDTD
    pop es
    pushf
    cli                             ; the scan and the claim are one step
    call mega_hgfree                ; DI = a run of CX free entries
    jc .full
    call mega_hgfill32              ; ...a 64KB window every 32KB of it
    popf
    lea dx, [di+4]                  ; DX = the first selector (TI = 1)
    pop di
    mov ax, dx
    or al, 1                        ; MX_SEL: the run, marked
    MXT_ES
    mov [es:di+MX_SEL], ax
    dec byte [sch_lock]
    mov cx, 8
    clc
    jmp .out
.full:
    popf
    pop di
    dec byte [sch_lock]
    jmp .one                        ; no run of free entries
; mx_runcntf - FAR, for mx_unsel: AX = an OSAPI_XMEM_RUN's MX_SEL (bit 0
; set), SI = its entry, ES = the tail -> AX = the first selector, CX = the
; run's length, one per 32KB of the block
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mx_runcntf:
    dec ax
    mov cx, [es:si+MX_KB]
    add cx, 31
    shr cx, 5
    retf
section .text

; =============================================================================
; THE FLOPPY, NATIVELY (KERN-MEGA-PLAN 10, M2): int 13h AH=02h/03h on drive
; 0 or 1, run by the 765 and the 8237 in protected mode instead of reflected.
; A reflected transfer is ~200 ms of real mode with every IRQ but the BIOS's
; own masked (mega_svc), so the pointer and the sound stopped for each one;
; this one waits for IRQ6 with interrupts ON, so they do not.
;
; IT IS AN ACCELERATOR, NOT A SECOND DRIVER. It shares the BIOS's own state in
; the BDA - the rate last programmed at 40:8B, the recalibrated bits at
; 40:3E, the motor at 40:3F/40:40 - and it hands back to the BIOS everything
; it does not recognise: a call that is not dsk_xfer's, a geometry it does not
; know, the change line set, a
; buffer that crosses a DMA page, any other function, and ANY failure but a
; write-protected disk. The BIOS then does what it always did, so the native
; path can only ever be faster or equal. Eight fallbacks in a row switch it
; off for the session ([mega_fdoff]) and say so on port E9.
; =============================================================================
MEGA_FD_DOR equ 0x3F2               ; digital output: motors, DMA, drive
MEGA_FD_MSR equ 0x3F4               ; main status: RQM, DIO
MEGA_FD_DAT equ 0x3F5
MEGA_FD_CCR equ 0x3F7               ; write: data rate. read: DIR, bit 7

; [mega_fdstep] - how far mega_fdgo got, for the fallback's E9 line and
; MEGADIAG=1's strip and toast: those are its only readers, so a kern_mega
; without MEGA_E9 keeps neither the byte nor a store to it
%macro MEGA_FDSTEP 1
%ifdef MEGA_E9
    mov byte [mega_fdstep], %1
%endif
%endmacro

; mega_fdisr - IRQ6, in protected mode: the BIOS's own flag (40:3E bit 7),
; which is what both this path and a reflected BIOS call wait on
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_fdisr:
    push ax
    push ds
    push MEGA_BDA
    pop ds
    or byte [0x3E], 0x80
    mov al, 0x20
    out 0x20, al
    pop ds
    pop ax
    iret

; mega_fd13 - in: BP = mega_svc's frame, DS = KDATA, IF = 0, DF = 0 (the
; int 13h is dsk_xfer's: SPEC.md 3's DF = 0 on entry).
; out: CF = 0 handled - the frame holds the answer (AH status, AL sectors, CF
; in FLAGS); CF = 1 not taken, reflect it. Preserves DS; clobbers the rest
mega_fd13:
    cmp word [mega_fdx], 1          ; only dsk_xfer's own transfers ([mega_fdx]
    jne .no                         ; 1: the EOT in dsk_dpt is ITS volume's,
                                    ; and a run across a head with a wrong one
                                    ; reads the wrong sectors without failing),
                                    ; and the path not off ([mega_fdoff] 0, the
                                    ; word's high byte)
    mov ax, [bp+18]                 ; AH = the function, AL = the count
    mov dh, ah
    shr dh, 1                       ; CF = bit 0: 03h writes
    dec dh                          ; 02h or 03h and nothing else (dec keeps
    jnz .no                         ; CF)
    sbb dh, dh                      ; FFh a write, 0 a read
    mov [mega_fdwr], dh
%ifdef MEGA_DIAG
    mov [mega_fdop], ah             ; (mega_nmi's readout: 02h / 03h)
%endif
    or al, al
    jz .no
    cmp al, 72                      ; a cylinder of the largest geometry; the
    ja .no                          ; DMA count below must fit 16 bits
    mov [mega_fdn], al
    mov dx, [bp+14]                 ; DL = drive, DH = head
    test dx, 0xFEFE                 ; each 0 or 1
    jnz .no
    mov cx, [ss:bp+16]              ; CH = cylinder, CL = sector (a floppy's
    test cl, 0xC0                   ; cylinder has no bits 9:8)
    jnz .no
    mov di, dx
    and di, 1                       ; DI = the drive, for mega_fdgo
%ifdef MEGA_E9
    mov [mega_fdd], dl              ; (the E9 lines' and MEGADIAG=1's)
%endif
    mov al, dh                      ; the READ/WRITE DATA command's bytes in
    shl al, 2                       ; the 765's order, for one run: HD US
    or al, dl                       ; (the head, the drive), C...
    mov ah, ch
    mov [mega_fdhu], ax
    mov al, dh                      ; ...H, R (and N, a constant)
    mov ah, cl
    mov [mega_fdh], ax
    ; --- the media, from the volume and the drive - NOT 40:90, whose
    ; encoding is the BIOS's own (Bochs's says 25h for an established 1.2MB
    ; disk). Nine sectors in a 1.2MB drive is a 360KB disk: 300 kbps and
    ; every cylinder stepped twice; nine anywhere else is 250; 15 and 18 are
    ; 500. A guess that is wrong fails the transfer, and that falls back
    mov al, [dsk_dpt+4]
    mov ah, 0x10                    ; 500 kbps
    cmp al, 18
    je .rate
    cmp al, 15
    je .rate
    cmp al, 9
    je .nine
.no:                                ; (here, in reach of every test above and
    stc                             ; below as a short jump)
    ret
.nine:
    mov al, 0x10                    ; the drive's CMOS diskette type (1 360KB,
    out 0x70, al                    ; 2 1.2MB, 3 720KB, 4 1.44MB): index 10h,
    in al, 0x71                     ; A in the high nibble. IF = 0 here; NMI
                                    ; stays on (bit 7 clear), as mega_enter
                                    ; left it
    test dl, dl                     ; (DL = the drive still)
    jnz .b
    shr al, 4
.b:
    and al, 0x0F
    dec al                          ; types 1-4 only
    cmp al, 3
    ja .no
    mov ah, 0x90                    ; 250 kbps
    cmp al, 1                       ; ...but type 2, a 1.2MB drive: 300 kbps,
    jne .rate                       ; double-stepped
    mov ah, 0x70
.rate:
    mov [mega_fdms], ah
    ; --- the buffer, as a 24-bit address that must not cross a 64KB page --
    mov ax, [bp+0]                  ; ES
    call mega_selbase               ; DX:AX = its base (DH = 0)
    jc .no
    add ax, [bp+12]                 ; + BX
    adc dl, 0
    jc .no                          ; above 16MB: the 8237 cannot reach it
    mov [mega_fdlin], ax
    mov [mega_fdlin+2], dl
    mov ch, [mega_fdn]
    xor cl, cl                      ; CX = sectors x 256...
    shl cx, 1                       ; ...x 2 = bytes (<= 36864)
    dec cx                          ; the 8237 counts N - 1
    add ax, cx
    jc .no                          ; it would cross: the BIOS says 09h
    ; --- taken: from here every exit restores the motor count -------------
    push MEGA_BDA                   ; ES = the BIOS's data for everything below
    pop es                          ; (the caller's ES is its BUFFER)
    inc byte [sch_lock]             ; nothing switches under the 765
    push bp
    mov bp, 0x40                    ; [es:bp+d] is 40:40+d: mega_fdgo's BDA
                                    ; bytes at a byte's displacement each
%ifdef MEGA_DIAG
    mov cl, 1                       ; (mega_fdrst's index: MEGADIAG=1's only)
%endif
    call mm_fdrprobe                ; reset by a reflected service? Asked
    inc byte [mega_fdbusy]          ; BEFORE the busy flag (0: never nested)
%ifdef MEGA_FDMASK
    call mega_fdmskon               ; MEGAFDMASK=1: no reflection in here
%endif
    sti
    call mega_fdgo                  ; CF = 1 fall back; else AX = the answer
    cli
%ifdef MEGA_FDMASK
    call mega_fdmskoff
%endif
    dec byte [mega_fdbusy]          ; (dec keeps CF)
    mov bl, [dsk_dpt+2]
    mov [es:bp+0], bl               ; the motor-off count, ROM's own value
    pushf
    and byte [es:bp-1], 0x7F        ; ...and no write in progress
    popf
    pop bp
    dec byte [sch_lock]
    jc .fall
    mov [es:0x41], ah               ; the BIOS's last status
    mov [mega_fdfail], cl           ; none in a row: CL = 0, mega_fdgo's
                                    ; result loop ends with CX = 0
%ifdef MEGA_E9
    push cx                         ; the first one per drive, on port E9:
    mov cl, [mega_fdd]              ; a field run can see the path was taken
    mov ch, 1
    shl ch, cl
    test [mega_fdsaid], ch
    jnz .said
    or [mega_fdsaid], ch
    push si
    push ax
    mov si, mega_mfdon
    call mm_puts
    mov al, 'A'
    add al, cl
    call mm_putc
    mov al, 10
    call mm_putc
    pop ax
    pop si
.said:
    pop cx
%endif
    and byte [bp+26], 0xFE          ; CF in the caller's FLAGS
    or ah, ah
    jz .ok                          ; (CF = 0 on both paths: or, inc)
    inc byte [bp+26]                ; write protected (bit 0 is clear: CF = 1)
.ok:
    mov [ss:bp+18], ax              ; (this prefix, the one at the CHS load
    ret                             ; and mega_fdjudge's are KEPT: parity
.fall:                              ; bytes, every label even - pass 3)
%ifdef MEGA_E9
    push si
    mov si, mega_mfdfb
    call mm_puts
    mov al, [mega_fdstep]           ; ...the step it got to, and the 765's
    call mm_hex2                  ; ST0 ST1 ST2
    mov al, ' '
    call mm_putc
    mov ax, [mega_fdres]
    call mm_hex4
    mov al, [mega_fdres+2]
    call mm_hex2
    mov al, ' '
    call mm_putc
    mov al, [mega_fdd]              ; the drive, the media byte, the CHS
    call mm_hex2
    mov al, [mega_fdms]
    call mm_hex2
    mov al, ' '
    call mm_putc
    mov al, [mega_fdc]
    call mm_hex2
    mov al, [mega_fdh]
    call mm_hex2
    mov al, [mega_fds]
    call mm_hex2
    mov al, [mega_fdn]
    call mm_hex2
    mov al, 10
    call mm_putc
    pop si
%endif
    mov byte [mega_fdpend], 1       ; ...and whether it COUNTS is the BIOS's
    stc                             ; to say: mega_fdjudge, on its way back
    ret

%ifdef MEGA_FDMASK
; -----------------------------------------------------------------------------
; MEGAFDMASK=1 (KERN-MEGA-PLAN 14.125): the A/B for the empty-drive freeze.
; The native path waits with IF = 1 - a second in the motor spin-up - and an
; IRQ whose gate is a reflecting stub (mega_irv: an option ROM's, a PicoMEM's
; multiplexer) that lands there is a trip to real mode, on a 286 a CPU reset
; through the BIOS's, from the middle of a call that is driving the 765. A
; reflected int 13h never has one: the IRQ runs inside the BIOS call, which
; is real mode already. So for the native call those lines are MASKED - the
; 8259 latches an edge while masked, so the IRQ is late and not lost - and
; only the bits this set are cleared again. IF = 0, DS = KDATA. Preserves all
; -----------------------------------------------------------------------------
mega_fdmskon:
    push ax
    push bx
    push dx
    push si
    push es
    mov ax, MEGA_SEL_IDT
    mov es, ax
    mov si, 0x20*8
    mov dx, 1
    xor bx, bx
.l:
    cmp word [es:si+2], MEGA_SEL_CODE
    jne .n
    mov ax, [es:si]
    sub ax, mega_irv
    cmp ax, 14*6
    jae .n
    or bx, dx                       ; a reflecting stub's line
.n:
    add si, 8
    cmp dx, 0x80
    jne .s
    mov si, 0x70*8                  ; the slave's gates
.s:
    shl dx, 1
    jnz .l
    in al, 0x21
    mov ah, al
    in al, 0xA1
    xchg al, ah                     ; AX = the IMRs, master low
    not ax
    and bx, ax                      ; only the lines open now are ours to shut
    not ax
    mov [mega_fdmadd], bx
    or ax, bx
    out 0x21, al
    mov al, ah
    out 0xA1, al
    pop es
    pop si
    pop dx
    pop bx
    pop ax
    ret

mega_fdmskoff:
    pushf
    push ax
    push bx
    mov bx, [mega_fdmadd]
    not bx
    in al, 0x21
    and al, bl
    out 0x21, al
    in al, 0xA1
    and al, bh
    out 0xA1, al
    pop bx
    pop ax
    popf
    ret
%endif

; mega_fdjudge - a native fallback, judged by what the BIOS then made of the
; same call (mega_svc_back, BP = its frame, the BIOS's FLAGS at +20). Only a
; call the BIOS COMPLETED is a strike against the native path: one the BIOS
; failed too is the DISK's - an empty drive, a disk that is not there or not
; readable - and an empty A: probed eight times switched a working native
; path off for the session (KERN-MEGA-PLAN 14.34). DS = KDATA. Called only
; while [mega_fdpend] is 1. Preserves every register
mega_fdjudge:
    dec byte [mega_fdpend]          ; (1 -> 0)
    test byte [ss:bp+20], 1         ; the BIOS's CF: it failed as well
    jnz .out
%ifdef MEGA_E9
    push ax
%endif
%ifdef MEGA_DIAG                    ; (MEGADIAG=1's toast, KERN-MEGA-PLAN 14.65)
    cmp byte [mega_fdtold], 0       ; the FIRST fallback of a boot on the
    jne .told                       ; glass, which is all a field machine
    mov byte [mega_fdtold], 1       ; shows: one that alternates with
    push ax                         ; successes never reaches the eight
    push cx                         ; below, and the BIOS doing every write
    push di                         ; again is heard and not seen.
    push si                         ; "FD BIOS ss s0s1s2 Dmm": the step, ST0-2,
    push es                         ; the drive and the media byte
    mov di, mega_tfdfb + 8
    mov al, [mega_fdstep]
    call mega_hexb
    inc di
    mov al, [mega_fdres]
    call mega_hexb
    mov al, [mega_fdres+1]
    call mega_hexb
    mov al, [mega_fdres+2]
    call mega_hexb
    inc di
    mov al, 'A'
    add al, [mega_fdd]
    mov [di], al
    inc di
    mov al, [mega_fdms]
    call mega_hexb
    push ds
    pop es
    mov si, mega_tfdfb
    mov cx, 182                     ; ten seconds
    KDOOR toast_show
    pop es
    pop si
    pop di
    pop cx
    pop ax
.told:
%endif
    add byte [mega_fdfail], 0x20    ; fallbacks in a row, 20h each: the
    jnc .x                          ; EIGHTH carries
    inc byte [mega_fdoff]           ; (0 -> 1: nothing judges once it is off)
%ifdef MEGA_E9                      ; (MEGA_DIAG implies it)
    push si
    push cx
    push es
    mov si, mega_mfdoff
    call mm_say
 %ifdef MEGA_DIAG
    push ds                         ; ...and on the GLASS, which is all a
    pop es                          ; field machine shows: toast_show only
    mov si, mega_tfdoff             ; stages it, the UI task draws it
    mov cx, 146
    KDOOR toast_show
 %endif
    pop es
    pop cx
    pop si
%endif
.x:
%ifdef MEGA_E9
    pop ax
%endif
.out:
    ret

; mega_fdgo - the transfer itself, IF = 1 and the switch lock held. ES = BDA,
; BP = 40h, DI = the drive (mega_fd13), DS = KDATA. Its registers, for the
; whole transfer:
; CL the drive, DI the drive as a word (40:94's index), BH the drive's bit
; (40:3E, 40:3F) until the seek, CH bit 7 the change line - every routine it
; calls keeps CX, BX, SI, DI and BP.
; out: CF = 1 fall back to the BIOS; CF = 0 and AX = the int 13h answer -
; AH = 0 and AL = the sectors, or AX = 0300h write protected - and CX = 0.
; Clobbers BX DX SI
mega_fdgo:
    mov [mega_fdsp], sp             ; where mega_fdlj returns from
    mov cx, di
    mov byte [es:bp+0], 0xFF        ; 40:40: no motor-off while we work
    in al, 0x21
    and al, 0xBF                    ; IRQ6 open: the BIOS wants it so too
    out 0x21, al
    mov bh, 1
    shl bh, cl                      ; this drive's 3F (and 3E) bit
    mov al, 0x11
    mul cl
    inc ax                          ; AL = 01h / 12h: its bit and its select
    mov ah, [es:bp-1]               ; 40:3F
    test ah, bh
    pushf                           ; ZF = 1: the motor was OFF
    and ah, 0xCF                    ; 3F: bits 4-5 = the drive selected
    or ah, al
    mov al, [mega_fdwr]
    and al, 0x80                    ; bit 7: a write in progress
    or ah, al
    mov [es:bp-1], ah
    mov al, ah
    shl al, 4                       ; the motors as DOR bits 4-7
    or al, 0x0C                     ; not reset, DMA on
    or al, cl                       ; ...this drive selected
    mov dx, MEGA_FD_DOR
    out dx, al
    popf
    jnz .spun
    mov al, [dsk_dpt+10]            ; motor start, 1/8 s
    xor ah, ah
    imul si, ax, 9
    add si, 3
    shr si, 2                       ; ...in ticks: 125 / 55 ~ 9 / 4
    add si, [ticks]                 ; ...and the tick that ends it: the
%ifdef MEGA_DIAG                    ; difference's SIGN says when (the wait
    call mega_fdgini                ; is under 600 ticks)
%endif                              ; (MEGADIAG=1's floppy strip, 14.125: the
.tk:                                ; field's empty-drive freeze is in HERE)
    cmp [ticks], si                 ; SI ticks of nothing, halting
    jns .spun
%ifdef MEGA_DIAG
    mov al, 'k'                     ; painted before EVERY halt, so a machine
    call mega_fdgstep               ; that never wakes shows the state it
    jc .spun                        ; went to sleep in
%endif
    hlt
    jmp short .tk
.spun:
    MEGA_FDSTEP 1
    mov dl, MEGA_FD_CCR & 0xFF      ; (DH = 3: DX was the DOR)
    in al, dx
    mov ch, al                      ; bit 7: the change line, a disk put in or
                                    ; taken out since the last step pulse -
                                    ; cleared by the recalibrate below, which
                                    ; is forced for it (the kernel gives 06h
                                    ; no meaning of its own: it retries, and
                                    ; a swapped disk is found by the volume)
    mov al, [mega_fdms]
    and al, 0xC0                    ; the rate the BIOS established...
    and byte [es:bp+0x4B], 0x3F
    or [es:bp+0x4B], al             ; ...as the one last programmed (so a
    rol al, 2                       ; reflected call does not skip it)
    out dx, al
    MEGA_FDSTEP 2
    mov al, 0x03                    ; SPECIFY, from the parameter table
    call mm_fdout
    mov al, [dsk_dpt+0]
    call mm_fdout
    mov al, [dsk_dpt+1]
    and al, 0xFE                    ; DMA, not PIO
    call mm_fdout
    MEGA_FDSTEP 3
    ; --- recalibrate if the BIOS's reset left this drive needing it ---------
    or ch, ch
    js .uncal                       ; the change line forces it
    test [es:bp-2], bh
    jnz .cal
.uncal:
    mov al, bh
    not al
    and [es:bp-2], al               ; the BIOS's view too: not calibrated
    mov byte [es:bp+di+0x54], 0xFF  ; ...and where the head is, nobody's to
                                    ; say: the cylinder byte unknown (FFh),
                                    ; not the place .cal below would believe
    mov bl, 2                       ; twice: a 765 steps 77 tracks at most
.recal:
    mov al, 0x07
    call mm_fdcmd
    mov al, cl
    call mm_fdout
    MEGA_FDSTEP 0x31
    call mega_fdirq
    MEGA_FDSTEP 0x32
    call mm_fdsense
%ifdef MEGA_E9
    mov [mega_fdres], ax
%endif
    MEGA_FDSTEP 0x33
    test al, 0x10                   ; ST0 EC: track 0 not reached yet
    jz .calok
    dec bl
    jnz .recal
..@mega_fdfall:                     ; mega_fdgo's failures, mega_fdlj's too
    mov byte [es:bp+di+0x54], 0xFF  ; (a `..@` label: .calok stays local):
    stc                             ; where the head is now is nobody's to
    ret                             ; say. DI and BP are mega_fdgo's still
.calok:
    or ch, ch                       ; was it the change line? A recalibrate
    jns .calset                     ; at track 0 pulses nothing, so a seek to
    mov bl, 1                       ; cylinder 1 clears it; still set after
    call mega_fdseek                ; that is NO DISK - the BIOS's to report
    jc ..@mega_fdfall
    mov dl, MEGA_FD_CCR & 0xFF      ; (DH = 3: mm_fdin left DX at the 765's
    in al, dx                       ; data port)
    test al, 0x80
    jnz ..@mega_fdfall
.calset:
    or [es:bp-2], bh
.cal:
    MEGA_FDSTEP 4
    ; --- seek, unless the head is THERE (KERN-MEGA-PLAN 14.156). The
    ; cylinder is PHYSICAL - doubled for a 360KB disk in a 1.2MB drive (40:90
    ; bit 5). A seek to where the head already is is one IRQ, but the settle
    ; after it is not free: 15 ms lost the next sector of a sequential read,
    ; so every call cost a revolution and a 22 kHz stream ran dry. So after
    ; its seek this path leaves 80h + the cylinder in the BIOS's own byte for
    ; the drive (40:94) - never a number the BIOS seeks to, so ITS next call
    ; seeks as it did for the FFh written here before - and believes it only
    ; while it is still there: a BIOS call that moved the head wrote its own
    ; cylinder, a recalibrate and every failure here write FFh. A wrong
    ; belief would read the wrong cylinder, which READ DATA refuses (the ID's
    ; C), and the BIOS then does the call as ever
    mov al, [mega_fdc]
    test byte [mega_fdms], 0x20
    jz .ss
    shl al, 1
.ss:
    mov bl, al                      ; BL = the cylinder, for mega_fdseek
    or al, 0x80
    cmp [es:bp+di+0x54], al         ; there already, and nobody moved it?
    je .placed
    mov [es:bp+di+0x54], al
    call mega_fdseek
    jc ..@mega_fdfall
    ; the head settles: [dsk_dpt+9] ms. Port 61h bit 4 is the AT's refresh
    ; request, which toggles every 15 us, so a millisecond is ~66 toggles.
    ; Each toggle is bounded, so a board that does not toggle it waits a
    ; bounded time rather than for ever
    mov al, [dsk_dpt+9]
    mov ah, 66
    mul ah
    xchg ax, dx                     ; DX = the toggles
    test dx, dx
    jz .placed
.st:
    in al, 0x61
    mov ah, al
    mov cx, 200
.se:
    in al, 0x61
    xor al, ah
    test al, 0x10                   ; bit 4 moved?
    loopz .se
    dec dx
    jnz .st
.placed:
    ; --- the 8237, channel 2 ---------------------------------------------
    cli
    mov al, 0x06
    out 0x0A, al                    ; channel 2 masked
    out 0x0C, al                    ; the byte flip-flop cleared
    mov al, [mega_fdwr]
    and al, 4                       ; 46h single, increment, WRITE to memory,
    add al, 0x46                    ; or 4Ah READ from it
    out 0x0B, al
    mov ax, [mega_fdlin]
    out 0x04, al
    mov al, ah
    out 0x04, al
    mov al, [mega_fdlin+2]
    out 0x81, al                    ; the page, bits 16-23
    mov al, 0xFF                    ; the count less 1, low byte...
    out 0x05, al
    mov al, [mega_fdn]
    add al, al
    dec al                          ; ...and high: 2N - 1
    out 0x05, al
    mov al, 0x02
    out 0x0A, al                    ; channel 2 open
    sti
    MEGA_FDSTEP 6
    ; --- READ / WRITE DATA: MT MFM SK, as the BIOS's own ------------------
    mov al, [mega_fdwr]
    and al, 0x23                    ; E6h READ, C5h WRITE
    xor al, 0xE6
    call mm_fdcmd
    mov si, mega_fdhu               ; HD US, C, H, R, N...
    mov cx, 5
.cmd:
    lodsb
    call mm_fdout
    loop .cmd
    mov si, dsk_dpt+4               ; ...EOT (dsk_xfer wrote the volume's
    mov cl, 3                       ; spt), GPL, DTL
.dpt:
    lodsb
    call mm_fdout
    loop .dpt
    call mega_fdirq
    MEGA_FDSTEP 7
    mov si, mega_fdres              ; the seven result bytes
    mov cl, 7
.res:
    call mm_fdin
    mov [si], al
    inc si
    loop .res
    MEGA_FDSTEP 8
    mov al, [mega_fdn]              ; done: AH = 0, AL = the sectors
    mov ah, 0
    test byte [mega_fdres], 0xC0    ; ST0
    jz .x
    test byte [mega_fdres+1], 0x02  ; ST1 NW: write protected - a fact, not
    jz mega_fdlj                    ; a failure to fall back on (SP is the
                                    ; entry's already)
    mov ax, 0x0300                  ; 03h, nothing moved
.x:
    ret                             ; (CF = 0: the test)
; mega_fdlj - a FAILURE inside mega_fdgo, at any depth: the stack as it was
; at mega_fdgo's entry ([mega_fdsp]) and CF = 1, so the `ret` IS mega_fdgo's
; (fall back to the BIOS). mm_fdout and mm_fdin come here on a time-out while
; [mega_fdbusy] is set, and mega_fdirq on its own - so neither mega_fdgo nor
; mega_fdseek tests CF after any of them, which is a `jc` fewer per command
; byte. Whatever was pushed below that is abandoned: mega_fdgo clobbers AX..DI
mega_fdlj:
    mov sp, [mega_fdsp]
    jmp ..@mega_fdfall

; wait for IRQ6 (40:3E bit 7), at most two seconds, spinning - and when it
; never came, mega_fdgo's failure (mega_fdlj). Clears the flag. Clobbers AX
; and DX (no caller holds either across: each loads AL straight after)
mega_fdirq:
    mov dx, [ticks]
%ifdef MEGA_DIAG
    call mega_fdgini                ; MEGADIAG=1's floppy strip (14.125)
%endif
.l:
    test byte [es:bp-2], 0x80       ; SPUN, not halted: the Victory 286 took
    jnz .ok                         ; a PARITY NMI on this loop's hlt twice,
    mov ax, [ticks]                 ; both times during a native track WRITE
    sub ax, dx                      ; - the 8237 reading RAM under a halted
    cmp ax, 37                      ; CPU, which the BIOS's own spin never
    ja mega_fdlj                    ; does - and ten 1MB copies through the
%ifdef MEGA_DIAG                    ; BIOS raised none (KERN-MEGA-PLAN 10.3)
    mov al, 'q'
    call mega_fdgstep               ; CF = 1: [ticks] never moved, rescued
    jc mega_fdlj
%endif
    jmp short .l
.ok:
    and byte [es:bp-2], 0x7F        ; (CF = 0)
    ret

; A TIME-OUT IN THE BYTE LEVEL, per copy: in `.mega`'s, while mega_fdgo is
; running, it is mega_fdgo's own failure (mega_fdlj); `.text`'s is called in
; real mode by mega_r286 and returns CF = 1 as it always did. Both leave CF
; as they found it
%macro mm_fdtmo 0                   ; fdout's: CF = 1 out
    cmp byte [mega_fdbusy], 1       ; (CF = 1 only when it is 0, so a failure
    jnb mega_fdlj                   ; not inside mega_fdgo is CF = 1)
%endmacro
%macro mega_fdtmo 0
    stc
%endmacro
%macro mm_fdtmi 0                   ; fdin's: CF = 1 in, CF = 1 out
    test byte [mega_fdbusy], 1
    jnz mega_fdlj
    stc
%endmacro
%macro mega_fdtmi 0
%endmacro

; THE 765's BYTE LEVEL and the reset probe, twice from one body: mega_r286
; probes in REAL mode, so `.text` keeps a copy (mega_*), and the native path
; in `.mega` calls its own (mm_*) rather than far-calling per command byte
; (KERN-MEGA-SEGMENTS-PLAN 3.6). The copies differ where their callers do:
; `.mega`'s keeps CX (mega_fdgo's counts) and reads the BDA through BP = 40h
; (mega_fd13's), and only `.text`'s can find mega_fdgo running
%macro MEGA_FDIO 1
%ifidn %1, mm_
 %define MEGA_FDB3E es:bp-2
%else
 %define MEGA_FDB3E es:0x3E
%endif
; one byte to the 765 / from it, as soon as it asks. CF = 1 it never did.
; Clobbers DX (and in `.text`'s copy CX)
%1 %+ fdout:
%ifidn %1, mm_
    push cx
%endif
    push ax
    mov dx, MEGA_FD_MSR
    xor cx, cx
.w:
    in al, dx
    and al, 0xC0
    cmp al, 0x80                    ; RQM, and DIO = to the controller
    loopne .w                       ; (ZF = 1 and CF = 0: it asked)
    pop ax
    jne .t
    inc dx
    out dx, al
%ifidn %1, mm_
    pop cx
%endif
    ret
.t:
%ifidn %1, mm_
    pop cx
%endif
    %1 %+ fdtmo                     ; CF = 1, or (mm_) mega_fdlj
    ret
%1 %+ fdin:
%ifidn %1, mm_
    push cx
%endif
    mov dx, MEGA_FD_MSR
    xor cx, cx
.w:
    in al, dx
    and al, 0xC0
    cmp al, 0xC0                    ; RQM, and DIO = to the CPU
    loopne .w                       ; (ZF = 1 and CF = 0: it asked; else CF =
    jne .t                          ; 1, AL being below C0h)
    inc dx
    in al, dx
%ifidn %1, mm_
    pop cx
    ret
.t:
    pop cx
%else
.t:                                 ; (`.text`'s: CF as the compare left it)
%endif
    %1 %+ fdtmi                     ; CF = 1 still, or (mm_) mega_fdlj
    ret

; SENSE INTERRUPT STATUS -> AL = ST0, AH = the present cylinder
%1 %+ fdsense:
    mov al, 0x08
    call %1 %+ fdout
    jc .x
    call %1 %+ fdin
    jc .x
    mov ah, al
    call %1 %+ fdin                  ; (it keeps AH)
    xchg al, ah
.x:
    ret

; -----------------------------------------------------------------------------
; %1 %+ fdrprobe - was the 765 RESET behind our back? A reset controller
; believes every head is at cylinder 0 wherever it really is, so the next
; seek to N steps N more and can run the carriage into its end stop - which
; the Victory 286 reported as a drive that stutters through a C: copy and
; rails out of line at the next power-on. A reset leaves an interrupt pending
; for each of the four drives until SENSE INTERRUPT STATUS is issued; an idle
; controller answers that with 80h, "invalid command". So one SENSE tells.
; Seen: the rest are sensed, every drive is marked uncalibrated in 40:3E (the
; BIOS's own record, which it then also obeys) and its motor off in 40:3F,
; and (MEGADIAG=1) [mega_fdrst + CL] counts it for mega_tell (14.65).
; in:  ES = the BDA, IF = 0; `.mega`'s BP = 40h. MEGADIAG=1: CL = 0 from
;      mega_r286 (real mode), 1 from mega_fd13
; out: nothing (neither caller asks). Clobbers AX BX CX DX
; -----------------------------------------------------------------------------
%1 %+ fdrprobe:
%ifdef MEGA_DIAG
    push cx
%endif
%ifidn %1, mega_                    ; (.mega's caller, mega_fd13, sets the
    cmp byte [mega_fdbusy], 0       ; flag only after it: never nested)
    jne .no                         ; an IRQ reflected out of the middle of
%endif                              ; our own transfer: the 765 is ours
    mov dx, MEGA_FD_MSR
    in al, dx
    cmp al, 0x80                    ; idle, no drive seeking, waiting for a
    jne .no                         ; command - anything else is not ours -
    inc dx                          ; so SENSE goes straight to the data
    mov al, 0x08                    ; register: the RQM just read is
    out dx, al                      ; fdout's own test, and IF = 0 and
                                    ; nothing else drives the 765
    call %1 %+ fdin
    jc .no
    cmp al, 0x80
    je .no                          ; nothing pending: not reset
    call %1 %+ fdin                  ; its cylinder byte
    mov bl, 3
.more:
    call %1 %+ fdsense               ; the other three drives' (a missing
    dec bl                          ; second byte times out, harmlessly)
    jnz .more
    and word [MEGA_FDB3E], 0xF070   ; no drive calibrated, no IRQ pending
                                    ; (3E), no motor running (3F)
%ifdef MEGA_DIAG
    pop bx                          ; ...and the menu bar's FDC RESET line:
    push bx                         ; BL = the CL it came with
    mov bh, 0
    inc byte [mega_fdrst+bx]
    or byte [mega_tellq], 4
%endif
.no:
%ifdef MEGA_DIAG
    pop cx
%endif
    ret

%undef MEGA_FDB3E
%endmacro
; mm_fdcmd - a COMMAND's first byte (AL), the IRQ6 flag cleared ahead of it
; so the interrupt it ends in is the one mega_fdirq waits for; then mm_fdout
mm_fdcmd:
    and byte [es:bp-2], 0x7F
    MEGA_FDIO mm_

; mega_fdseek - SEEK the drive and head of [mega_fdhu] to PHYSICAL cylinder
; BL, and check it got there. CF = 1 it did not (a controller that never
; answers is mega_fdgo's failure at once, mega_fdlj). Clobbers AX DX
mega_fdseek:
    mov al, 0x0F
    call mm_fdcmd
    mov al, [mega_fdhu]             ; the 765's HD US byte
    call mm_fdout
    mov al, bl
    call mm_fdout
    call mega_fdirq
    MEGA_FDSTEP 5
    call mm_fdsense               ; AL = ST0, AH = PCN
    and al, 0xC0                    ; CF = 1 unless ST0 says done AND the
    xor ah, bl                      ; cylinder is BL: neg sets CF for any
    or al, ah                       ; bit left
    neg al
    ret
section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
    MEGA_FDIO mega_
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)

%ifdef MEGA_DIAG
; -----------------------------------------------------------------------------
; THE FLOPPY STRIP (MEGADIAG=1, KERN-MEGA-PLAN 14.125): the native path's two
; waits - the motor spin-up (mega_fdtk, 'k') and the 765's interrupt
; (mega_fdirq, 'q') - paint one line under the menu bar from INSIDE the loop,
; for the empty-drive freeze, which stops in the spin-up and leaves nothing
; else on the glass. Read left to right:
;   k/q + step   which wait, and [mega_fdstep]
;   n  passes    of the loop: with 'k' each one is a WAKE from hlt
;   t  [ticks]   ...which the wait counts. Frozen while n moves = IRQs arrive
;                and the tick does not count; both frozen = nothing wakes us
;   b  40:6C     the BIOS tick mega_t08 keeps: is the chain still running?
;   c  PIT ch0   its count, latched - moving = the PIT runs
;   p  reloads   of ch0 seen since the wait began: an IRQ-free clock
;   f  FLAGS     of the waiting code: bit 9 (0200h) is IF
;   m i r        the master 8259's mask, in-service and request registers
;   e g          40:3E (calibrated, IRQ6 flag), 40:3F (motors)
;   j v          reflections taken INSIDE a native call this boot - an option
;                ROM's IRQ (a PicoMEM's) landing in a wait - and the last one's
;                vector (1Xh-ish: 0Ah-0Fh IRQ2-7, 70h-77h IRQ8-15)
;   s d          the 765's MSR and the DIR (bit 7 the change line)
;   x            waits rescued so far this boot
; With 'k' painted before every hlt, a machine that never wakes shows the
; state it slept in; WIGGLE THE MOUSE and each IRQ4 wake repaints it. A wait
; whose [ticks] never move while 400 PIT reloads go by is RESCUED - ended as
; if it had run out - so a run that would have frozen goes on, with x > 0.
; DS = KDATA. Preserves every register; CF is mega_fdgstep's answer
; -----------------------------------------------------------------------------
mega_fdgini:
    push ax
    mov word [mega_fdgn], 0
    mov word [mega_fdgp], 0
    mov ax, [ticks]
    mov [mega_fdgt], ax
    mov word [mega_fdgtp], 0xFFFF
    call mega_fdgpc
    mov [mega_fdgc], ax
    pop ax
    ret

; AX = PIT channel 0's count, latched
mega_fdgpc:
    pushf
    cli
    xor al, al
    out 0x43, al
    in al, 0x40
    mov ah, al
    in al, 0x40
    xchg al, ah
    popf
    ret

; one pass of a wait: AL = 'k' or 'q'. CF = 1 rescue it
mega_fdgstep:
    push ax
    push bx
    mov bl, al
    inc word [mega_fdgn]
    call mega_fdgpc
    cmp ax, [mega_fdgc]             ; a down-counter: higher than last time is
    mov [mega_fdgc], ax             ; a reload
    jbe .nr
    inc word [mega_fdgp]
.nr:
    mov ax, [ticks]
    cmp bl, 'k'
    je .paint                       ; the spin-up: every pass (a wake each)
    cmp ax, [mega_fdgtp]
    jne .paint                      ; the IRQ wait: each new tick...
    test word [mega_fdgn], 0x0FFF
    jnz .chk                        ; ...or every 4,096 spins
.paint:
    mov [mega_fdgtp], ax
    mov al, bl
    call mega_fdgdraw
.chk:
    mov ax, [ticks]
    cmp ax, [mega_fdgt]
    jne .ok                         ; the tick moves: never rescued
    cmp word [mega_fdgp], 400
    jb .ok
    inc byte [mega_fdgx]
    mov al, bl
    call mega_fdgdraw
    pop bx
    pop ax
    stc
    ret
.ok:
    pop bx
    pop ax
    clc
    ret

; the line itself, AL = the wait's letter
mega_fdgdraw:
    pushf
    pop word [mega_fdgf]            ; the waiting code's FLAGS, IF and all
    pusha
    push es
    push ds
    pop es                          ; ES = KDATA: the buffer, by stosb
    mov di, mega_fdgbuf
    stosb
    mov al, [mega_fdstep]
    call mega_bhex2
    mov bx, mega_fdglab             ; " n" " t" ... as each word goes down
    mov ax, [mega_fdgn]
    call .w
    mov ax, [ticks]
    call .w
    push ds
    push word MEGA_BDA
    pop ds
    mov ax, [0x6C]
    pop ds
    call .w
    mov ax, [mega_fdgc]
    call .w
    mov ax, [mega_fdgp]
    call .w
    mov ax, [mega_fdgf]
    call .w
    pushf                           ; the 8259, one IF = 0 window: OCW3
    cli                             ; selects which register 20h reads
    in al, 0x21
    mov cl, al
    mov al, 0x0B
    out 0x20, al
    in al, 0x20
    mov ch, al
    mov al, 0x0A                    ; ...and the IRR selected again, as the
    out 0x20, al                    ; 8259 is left everywhere else
    in al, 0x20
    mov dl, al
    popf
    mov al, cl
    call .b
    mov al, ch
    call .b
    mov al, dl
    call .b
    push ds
    mov ax, MEGA_BDA
    mov ds, ax
    mov cl, [0x3E]
    mov ch, [0x3F]
    pop ds
    mov al, cl
    call .b
    mov al, ch
    call .b
    mov al, [mega_fdgj]
    call .b
    mov al, [mega_fdgv]
    call .b
    mov dx, MEGA_FD_MSR
    in al, dx
    call .b
    mov dx, MEGA_FD_CCR
    in al, dx
    call .b
    mov al, [mega_fdgx]
    call .b
    xor al, al
    stosb
    mov al, [gfx_lock_flag]         ; BANKED and forced, as KFZTRACE's strip
    mov ah, [gfx_dis]               ; is: whoever holds the mutex is not
    push ax                         ; drawing while int 13h runs
    mov al, [gfx_color]
    push ax
    push word [wm_clip_n]
    mov byte [gfx_lock_flag], 0
    mov word [wm_clip_n], 0
    mov byte [gfx_dis], 0
    mov byte [gfx_color], CBLACK
    xor cx, cx                      ; x = 0: the line ends at 560, clear of
    mov dx, MBAR_H + 8              ; the drive icons' column
    mov si, mega_fdgbuf
    mov ax, (CWHITE << 8) | CBLACK
    call KERNEL_SEG:cw_font_run
    pop word [wm_clip_n]
    pop ax
    mov [gfx_color], al
    pop ax
    mov [gfx_lock_flag], al
    mov [gfx_dis], ah
    pop es
    popa
    ret
.w:                                 ; a label pair from BX, then AX in hex
    push ax
    mov al, [bx]
    stosb
    mov al, [bx+1]
    stosb
    add bx, 2
    pop ax
    jmp mega_bhex4
.b:                                 ; ...or the next byte in AL. A space only
    push ax                         ; where the label table has one: the
    mov al, [bx]                    ; register groups run together
    cmp al, '.'
    je .bn
    stosb
.bn:
    mov al, [bx+1]
    stosb
    add bx, 2
    pop ax
    jmp mega_bhex2
%endif

; mega_selbase - AX = a selector -> DX:AX = its 24-bit base, CF = 1 for the
; null one. Every descriptor is read: the LDT through LDTD (the GDT's own
; entries below the allocator's range since MC7's step 6), the GDT through WIN
mega_selbase:
    cmp ax, 1                       ; (CF = 1: the null one)
    jb .x
    push es
    push bx
    mov bx, MEGA_SEL_LDTD
    test al, 4
    jnz .rd
    mov bx, MEGA_SEL_WIN
.rd:
    mov es, bx
    and al, 0xF8
    xchg ax, bx                     ; BX = the descriptor's offset
    mov ax, [es:bx+2]
    xor dh, dh                      ; (CF = 0)
    mov dl, [es:bx+4]
    pop bx
    pop es
.x:
    ret

section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
%ifdef MEGA_DIAG
; -----------------------------------------------------------------------------
; mega_fdmkf - FAR, BOTH MODES: the floppy reflection's stage marks
; (KERN-MEGA-PLAN 14.125). Five 8x8 blocks under the floppy strip, written
; straight into the VGA frame buffer - by its segment in the real-mode window
; where nothing else can draw, by [vid_seg]'s selector in protected mode. AL = the stage: 1 leaving protected mode (and 2-5
; blacked out), 2 real mode after the reset, 3 into the BIOS's int 13h, 4 the
; BIOS returned, 5 protected mode again. A frozen machine's last WHITE block
; is the last stage it reached. Only while [mega_fdmko] says this reflection
; is a floppy int 13h, only on a planar (VGA) display. The graphics
; controller's and sequencer's registers it uses are put back. DS = the
; kernel's data in either mode. Preserves everything
; -----------------------------------------------------------------------------
mega_fdmkf:
    pushf
    cli
    cmp byte [mega_fdmko], 0
    je .out
    cmp byte [vid_planes], 4
    jne .out
    push ax
    push bx
    push cx
    push di
    push es
    mov bl, al
    smsw ax                         ; WHICH MODE: real mode names the frame
    test al, 1                      ; buffer by its segment, protected mode
    mov ax, 0xA000                  ; by [vid_seg] - a selector since MC7.4,
    jz .seg                         ; parked in [mega_vsw] while a reflection
    mov ax, [mega_vsw]              ; holds [vid_seg] as the segment
    or ax, ax                       ; (mega_vrm)
    jnz .seg
    mov ax, [vid_seg]
.seg:
    mov es, ax
    call mega_fdvon
    cmp bl, 1
    jne .one
    mov al, 2                       ; stage 1: 2-5 black first
.clr:
    mov ah, 0
    call .blk
    inc al
    cmp al, 5
    jbe .clr
.one:
    mov al, bl
    mov ah, 0xFF
    call .blk
    call mega_fdvoff
    pop es
    pop di
    pop cx
    pop bx
    pop ax
.out:
    popf
    retf
; block AL (1-5) filled with AH: rows 40-47, byte column AL x 2
.blk:
    push cx
    mov di, ax
    and di, 0x00FF
    shl di, 1                       ; byte column 2, 4 ... 10
    add di, 40 * 80
    mov cx, 8
.row:
    mov [es:di], ah
    add di, 80
    loop .row
    pop cx
    ret

; -----------------------------------------------------------------------------
; THE BIOS-CALL SAMPLER (MEGADIAG=1, KERN-MEGA-PLAN 14.125): while a floppy
; int 13h reflection is in the BIOS, real mode's IRQ0 (IVT 20h, the BIOS's
; own handler copied there by mega_enter) goes through mega_fdsamp first,
; which prints one line at rows 56-63 in its own hex font and chains on. A
; BIOS that never returns is still sampled on every tick - the line says
; WHERE it is, and its count says whether ticks still come. Fields, spaces
; between: count, CS, IP, FLAGS, 40:3E 40:3F 40:40 40:41, the master IMR,
; ISR, IRR, the 765's MSR, the DIR. Line 2 (rows 64-71): the interrupted
; SS, the SP above the IRQ's frame and the eight words there. Line 3 (rows
; 72-79): every IVT vector whose segment is the interrupted CS, up to
; twelve - the door real mode came in by. Line 4 (rows 80-87): the
; interrupted AX BX CX DX SI DI BP DS ES. Line 5 (rows 88-95): the sixteen
; bytes at CS:IP. Line 6 (rows 96-103): the IVT's cells for vectors 06 0D
; 10 13 15 1C 40, segment then offset. Line 7 (rows 104-111): the eight
; bytes before each of the far returns at [SP] and [SP+4] - the calls that
; led here. Line 8 (rows 112-119): 40:13, [mem_top], int 40h at
; mega_enter (segment, offset), int 40h now, and twelve bytes at it.
; Lines 9-10 (rows 120-135): each vector that differs from the IVT
; mega_enter copied, as `nn ssss oooo`, six a line, twelve at most.
; mega_fdson / mega_fdsoff are NEAR, real
; mode, IF = 0, DS = KERNEL_SEG; they preserve every register
; -----------------------------------------------------------------------------
mega_fdson:
    cmp byte [mega_fdmko], 0
    je .x
    push ax
    push es
    xor ax, ax
    mov es, ax
    mov ax, [es:0x20*4]
    mov [mega_fdsold], ax
    mov ax, [es:0x20*4+2]
    mov [mega_fdsold+2], ax
    mov word [es:0x20*4], mega_fdsamp
    mov word [es:0x20*4+2], KERNEL_SEG
    mov byte [mega_fdson_], 1
    xor ax, ax                      ; THE POST-MORTEM (14.125): this call's
    mov [mega_fd5in], ax            ; counts from zero...
    mov [mega_fd5out], ax
    mov [mega_fdcapn], ax
    mov [mega_fd5old+2], ax
    cmp word [es:0x25*4+2], 0xA000  ; ...the card's IRQ5, when a ROM has it,
    jb .n5                          ; through a shim that counts the ways in
    mov ax, [es:0x25*4]             ; and out...
    mov [mega_fd5old], ax
    mov ax, [es:0x25*4+2]
    mov [mega_fd5old+2], ax
    mov word [es:0x25*4], mega_fd5sh
    mov word [es:0x25*4+2], KERNEL_SEG
.n5:
    mov ax, [es:0x21*4]             ; ...the keyboard's IRQ through a shim
    mov [mega_fdkold], ax           ; that draws the PIT, so a key pressed
    mov ax, [es:0x21*4+2]           ; in a freeze says what holds it
    mov [mega_fdkold+2], ax
    mov word [es:0x21*4], mega_fdksh
    mov word [es:0x21*4+2], KERNEL_SEG
    mov word [es:0x467], mega_fdpm  ; ...and a CPU RESET inside the call goes
    mov word [es:0x469], KERNEL_SEG ; to mega_fdpm, not to POST: CMOS
    mov al, 0x8F                    ; shutdown code 0Ah, as a 286's
    out 0x70, al                    ; reflection takes it
    mov al, 0x0A
    out 0x71, al
    mov al, 0x0D
    out 0x70, al
    pop es
    pop ax
.x:
    ret
mega_fdsoff:
    cmp byte [mega_fdson_], 0
    je .x
    push ax
    push es
    xor ax, ax
    mov es, ax
    mov ax, [mega_fdsold]
    mov [es:0x20*4], ax
    mov ax, [mega_fdsold+2]
    mov [es:0x20*4+2], ax
    mov byte [mega_fdson_], 0
    mov ax, [mega_fdkold]           ; the keyboard's shim out
    mov [es:0x21*4], ax
    mov ax, [mega_fdkold+2]
    mov [es:0x21*4+2], ax
    mov ax, [mega_fd5old+2]         ; the IRQ5 shim out
    or ax, ax
    jz .n5
    mov [es:0x25*4+2], ax
    mov ax, [mega_fd5old]
    mov [es:0x25*4], ax
.n5:
    mov al, 0x8F                    ; ...and the reset trap disarmed
    out 0x70, al
    xor al, al
    out 0x71, al
    mov al, 0x0D
    out 0x70, al
    pop es
    pop ax
.x:
    ret

; mega_fd5sh - the card's IRQ5 while a floppy call is sampled: counted in
; and out, so a post-mortem says whether the CPU died inside the ROM's
; handler (in > out) or outside it
mega_fd5sh:
    inc word [cs:mega_fd5in]
    call mega_fd5ln
    pushf
    call far [cs:mega_fd5old]
    inc word [cs:mega_fd5out]
    call mega_fd5ln
    iret

; mega_fdksh - the keyboard's IRQ while a floppy call is sampled. Line 13
; (rows 160-167): 6666, a count of keys, the interrupted CS IP FLAGS, the
; PIT's channel 0 STATUS by read-back (bit 6 NULL COUNT: a count written
; and not yet loaded - a counter waiting for its second byte does not
; count), its count read twice, and IMR ISR IRR. Then on to the ROM's
; int 09h. Nothing drawn when a key does nothing: IF is off
mega_fdksh:
    pusha
    push ds
    push es
    mov bp, sp                      ; [bp+20] IP, +22 CS, +24 FLAGS
    mov ax, KERNEL_SEG
    mov ds, ax
    mov es, ax
    cld
    inc byte [mega_fdkn]
    mov di, mega_fd5buf
    mov ax, 0x6666
    call mega_fdsamp.hw
    mov al, [mega_fdkn]
    call mega_fdsamp.hb
    mov ax, [bp+22]
    call mega_fdsamp.hw
    mov ax, [bp+20]
    call mega_fdsamp.hw
    mov ax, [bp+24]
    call mega_fdsamp.hw
    mov al, 0xE2                    ; read-back: channel 0's status only
    out 0x43, al
    jmp short $+2
    in al, 0x40
    call mega_fdsamp.hb
    call .pit
    call mega_fdsamp.hw
    call .pit
    call mega_fdsamp.hw
    in al, 0x21
    call mega_fdsamp.hb
    mov al, 0x0B
    out 0x20, al
    in al, 0x20
    call mega_fdsamp.hb
    mov al, 0x0A
    out 0x20, al
    in al, 0x20
    call mega_fdsamp.hb
    mov byte [di], 0xFE
    mov si, mega_fd5buf
    mov di, 160 * 80
    call mega_fdhex
    pop es
    pop ds
    popa
    jmp far [cs:mega_fdkold]
.pit:                               ; AX = channel 0's count, latched
    xor al, al
    out 0x43, al
    in al, 0x40
    mov ah, al
    in al, 0x40
    xchg al, ah
    ret

; mega_fd5ln - line 12 (rows 152-159), drawn by the shim at each way in and
; out of the card's handler, so a FREEZE inside it is on the glass without a
; reset: 5555, ins, outs, the capture stubs' hits and lines, then IMR ISR
; IRR and the FDC's MSR as they are now. Real mode, IF = 0; every register
; kept
mega_fd5ln:
    pusha
    push ds
    push es
    mov ax, KERNEL_SEG
    mov ds, ax
    mov es, ax
    cld
    mov di, mega_fd5buf
    mov ax, 0x5555
    call mega_fdsamp.hw
    mov ax, [mega_fd5in]
    call mega_fdsamp.hw
    mov ax, [mega_fd5out]
    call mega_fdsamp.hw
    mov ax, [mega_fdcapn]
    call mega_fdsamp.hw
    mov al, [mega_irqpend]
    call mega_fdsamp.hb
    in al, 0x21
    call mega_fdsamp.hb
    mov al, 0x0B
    out 0x20, al
    in al, 0x20
    call mega_fdsamp.hb
    mov al, 0x0A
    out 0x20, al
    in al, 0x20
    call mega_fdsamp.hb
    mov dx, MEGA_FD_MSR
    in al, dx
    call mega_fdsamp.hb
    mov byte [di], 0xFE
    mov si, mega_fd5buf
    mov di, 152 * 80
    call mega_fdhex
    pop es
    pop ds
    popa
    ret

; mega_fdpm - where a CPU RESET inside a sampled floppy call lands (40:67,
; CMOS shutdown 0Ah, armed by mega_fdson), instead of POST: real mode, every
; register undefined. Line 11 (rows 144-151): EEEE, the IRQ5 shim's ins and
; outs, the capture stubs' hits and the lines they caught, ticks sampled,
; IMR ISR IRR, the FDC's MSR, 40:3E-41, then IVT 25h and 27h as they stand.
; The machine then halts - power it off
mega_fdpm:
    cli
    mov ax, KERNEL_SEG
    mov ds, ax
    mov es, ax
    mov ss, [mega_rss]
    mov sp, [mega_rsp]
    sub sp, 0x40
    cld
    mov al, 0x8F                    ; the next reset a real one
    out 0x70, al
    xor al, al
    out 0x71, al
    mov di, mega_fdsbuf
    mov ax, 0xEEEE
    call mega_fdsamp.hw
    mov ax, [mega_fd5in]
    call mega_fdsamp.hw
    mov ax, [mega_fd5out]
    call mega_fdsamp.hw
    mov ax, [mega_fdcapn]
    call mega_fdsamp.hw
    mov al, [mega_irqpend]
    call mega_fdsamp.hb
    mov al, [mega_fdsn]
    call mega_fdsamp.hb
    in al, 0x21
    call mega_fdsamp.hb
    mov al, 0x0B
    out 0x20, al
    in al, 0x20
    call mega_fdsamp.hb
    mov al, 0x0A
    out 0x20, al
    in al, 0x20
    call mega_fdsamp.hb
    mov dx, MEGA_FD_MSR
    in al, dx
    call mega_fdsamp.hb
    mov bx, 0x3E
.bda:
    mov ax, MEGA_BDA
    mov ds, ax
    mov al, [bx]
    mov cx, KERNEL_SEG
    mov ds, cx
    call mega_fdsamp.hb
    inc bx
    cmp bx, 0x42
    jb .bda
    xor bx, bx
    mov ds, bx
    mov ax, [0x25*4+2]
    mov cx, [0x25*4]
    mov dx, [0x27*4+2]
    mov si, [0x27*4]
    mov bx, KERNEL_SEG
    mov ds, bx
    call mega_fdsamp.hw
    mov ax, cx
    call mega_fdsamp.hw
    mov ax, dx
    call mega_fdsamp.hw
    mov ax, si
    call mega_fdsamp.hw
    mov byte [di], 0xFE
    mov si, mega_fdsbuf
    mov di, 144 * 80
    call mega_fdhex
.h:
    hlt
    jmp .h

mega_fdsamp:                        ; IRQ0 in real mode, inside the BIOS
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push ds
    push es
    mov bp, sp                      ; [bp+18] IP, +20 CS, +22 FLAGS
    mov ax, KERNEL_SEG
    mov ds, ax
    cld
    inc byte [mega_fdsn]
    push ds
    pop es
    mov di, mega_fdsbuf
    mov al, [mega_fdsn]
    call .hb
    mov ax, [bp+20]
    call .hw
    mov ax, [bp+18]
    call .hw
    mov ax, [bp+22]
    call .hw
    push ds
    mov ax, MEGA_BDA
    mov ds, ax
    mov bl, [0x3E]
    mov bh, [0x3F]
    mov cl, [0x40]
    mov ch, [0x41]
    pop ds
    mov al, bl
    call .hb
    mov al, bh
    call .hb
    mov al, cl
    call .hb
    mov al, ch
    call .hb
    in al, 0x21
    call .hb
    mov al, 0x0B
    out 0x20, al
    in al, 0x20
    call .hb
    mov al, 0x0A
    out 0x20, al
    in al, 0x20
    call .hb
    mov dx, MEGA_FD_MSR
    in al, dx
    call .hb
    mov dx, MEGA_FD_CCR
    in al, dx
    call .hb
    mov byte [di], 0xFE             ; the end
    mov si, mega_fdsbuf
    mov di, 56 * 80                 ; row 56, column 0
    call mega_fdhex
    ; --- line 2 (rows 64-71): the interrupted SS and SP, then the eight
    ; words above the IRQ's frame - the looping code's own stack, whose
    ; return addresses say who called into it
    push ds
    pop es
    mov di, mega_fdsbuf
    mov ax, ss
    call .hw
    lea ax, [bp+24]
    call .hw
    mov cx, 8
    lea si, [bp+24]
.stk:
    mov ax, [ss:si]
    call .hw
    inc si
    inc si
    loop .stk
    mov byte [di], 0xFE
    mov si, mega_fdsbuf
    mov di, 64 * 80
    call mega_fdhex
    ; --- line 3 (rows 72-79): every IVT vector whose SEGMENT is the
    ; interrupted CS - the door real mode came through - up to twelve
    push ds
    pop es
    mov di, mega_fdsbuf
    mov dx, [bp+20]                 ; the interrupted CS
    push ds
    xor ax, ax
    mov ds, ax
    xor si, si
    mov cx, 256
    mov bl, 12
.ivt:
    cmp [si+2], dx
    jne .ivn
    mov ax, si
    shr ax, 1
    shr ax, 1                       ; the vector number
    call .hb
    dec bl
    jz .ivd
.ivn:
    add si, 4
    loop .ivt
.ivd:
    pop ds
    mov byte [di], 0xFE
    mov si, mega_fdsbuf
    mov di, 72 * 80
    call mega_fdhex
    ; --- line 4 (rows 80-87): the interrupted AX BX CX DX SI DI BP DS ES -
    ; a string instruction's count, source and destination, if that is what
    ; holds the CPU at one IP
    push ds
    pop es
    mov di, mega_fdsbuf
    mov si, 16                      ; [bp+16] AX ... down to [bp+0] ES
.reg:
    mov ax, [bp+si]
    call .hw
    dec si
    dec si
    jns .reg
    mov byte [di], 0xFE
    mov si, mega_fdsbuf
    mov di, 80 * 80
    call mega_fdhex
    ; --- line 5 (rows 88-95): the sixteen bytes at CS:IP, to disassemble
    push ds
    pop es
    mov di, mega_fdsbuf
    push ds
    lds si, [bp+18]                 ; DS:SI = the interrupted CS:IP
    mov cx, 16
.code:
    lodsb
    call .hb
    loop .code
    pop ds
    mov byte [di], 0xFE
    mov si, mega_fdsbuf
    mov di, 88 * 80
    call mega_fdhex
    ; --- line 6 (rows 96-103): the IVT's own cells for 06 0D 10 13 15 1C
    ; 40, segment then offset (seven: eight would run past column 79) - which chain the BIOS call went through
    push ds
    pop es
    mov di, mega_fdsbuf
    mov bx, mega_fdsvec
.vec:
    mov al, [bx]
    cmp al, 0xFF
    je .vecd
    push bx
    xor ah, ah
    shl ax, 1
    shl ax, 1
    mov si, ax
    push ds
    xor ax, ax
    mov ds, ax
    mov ax, [si+2]
    mov dx, [si]
    pop ds
    call .hw
    mov ax, dx
    call .hw
    pop bx
    inc bx
    jmp .vec
.vecd:
    mov byte [di], 0xFE
    mov si, mega_fdsbuf
    mov di, 96 * 80
    call mega_fdhex
    ; --- line 7 (rows 104-111): eight bytes before each of the two far
    ; return addresses line 2 shows at [SP+0] and [SP+4] - the CALLS
    push ds
    pop es
    mov di, mega_fdsbuf
    mov si, 24                      ; [bp+24] IP, [bp+26] CS ...
    call .callsite
    mov si, 28                      ; ...[bp+28] IP, [bp+30] CS
    call .callsite
    mov byte [di], 0xFE
    mov si, mega_fdsbuf
    mov di, 104 * 80
    call mega_fdhex
    ; --- line 8 (rows 112-119): 40:13 (int 12h's KB), the kernel's
    ; [mem_top], int 40h as it was at mega_enter and as it is now, and the
    ; twelve bytes at the vector now - the diskette service the BIOS's
    ; int 13h hands a floppy call to, which the freeze reads as RAM
    push ds
    pop es
    mov di, mega_fdsbuf
    push ds
    mov ax, MEGA_BDA
    mov ds, ax
    mov ax, [0x13]
    pop ds
    call .hw
    mov ax, [mem_top]
    call .hw
    mov ax, [mega_fdv40+2]
    call .hw
    mov ax, [mega_fdv40]
    call .hw
    push ds
    xor ax, ax
    mov ds, ax
    lds si, [0x40*4]                ; DS:SI = int 40h now
    mov ax, ds
    call .hw
    mov ax, si
    call .hw
    mov cx, 12
.v40:
    lodsb
    call .hb
    loop .v40
    pop ds
    mov byte [di], 0xFE
    mov si, mega_fdsbuf
    mov di, 112 * 80
    call mega_fdhex
    ; --- lines 9-10 (rows 120-135): every IVT vector that differs from the
    ; copy mega_enter took, `nn ssss oooo`, six a line, twelve at most
    xor bx, bx                      ; BX = the vector
    mov dx, 120 * 80                ; DX = where this line goes
.dl:
    push ds
    pop es
    mov di, mega_fdsbuf
    mov cl, 6                       ; CL = room left on the line
.dv:
    cmp bx, 256
    jae .dflush
    mov si, bx
    shl si, 1
    shl si, 1
    push ds
    xor ax, ax
    mov ds, ax
    mov ax, [si]
    mov ch, 0                       ; (scratch)
    push ax
    mov ax, [si+2]
    pop si                          ; SI = the offset now, AX = the segment
    pop ds
    push bx
    shl bx, 1
    shl bx, 1
    cmp si, [mega_ivtboot+bx]
    jne .dif
    cmp ax, [mega_ivtboot+bx+2]
    je .same
.dif:
    pop bx
    push ax
    mov al, bl
    call .hb
    pop ax
    call .hw
    mov ax, si
    call .hw
    inc bx
    dec cl
    jnz .dv
    jmp short .dflush
.same:
    pop bx
    inc bx
    jmp .dv
.dflush:
    mov byte [di], 0xFE
    push bx
    push dx
    push cx
    mov si, mega_fdsbuf
    mov di, dx
    call mega_fdhex
    pop cx
    pop dx
    pop bx
    cmp dx, 128 * 80
    jae .ddone
    cmp bx, 256
    jae .ddone
    mov dx, 128 * 80
    jmp .dl
.ddone:
    pop es
    pop ds
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    jmp far [cs:mega_fdsold]        ; the BIOS's own tick
.callsite:                          ; [bp+si] = an IP, [bp+si+2] its CS: the
    push ds                         ; eight bytes before that IP, then a gap
    mov ax, [bp+si]
    sub ax, 8
    push ax
    mov ax, [bp+si+2]
    mov ds, ax
    pop si
    mov cx, 8
.cs1:
    lodsb
    call .hb
    loop .cs1
    pop ds
    mov al, 16
    stosb
    ret
.hw:                                ; AX as four nibbles and a space
    push ax
    mov al, ah
    call .nib2
    pop ax
.hb:                                ; AL as two nibbles and a space
    call .nib2
    mov al, 16
    stosb
    ret
.nib2:
    push ax
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    stosb
    pop ax
    and al, 0x0F
    stosb
    ret

; mega_fdhex - DS:SI = glyph numbers (0-15 hex, 16 space, FEh end), DI = the
; frame buffer offset: drawn white on black, eight rows, a byte a glyph.
; IF = 0, real mode. Clobbers AX BX CX DX SI DI ES
mega_fdhex:
    cmp byte [vid_planes], 4
    jne .x
    call mega_fdvon
    mov ax, 0xA000
    mov es, ax
.g:
    lodsb
    cmp al, 0xFE
    je .done
    xor ah, ah
    shl ax, 1
    shl ax, 1
    shl ax, 1
    mov bx, ax
    add bx, mega_fdhfont
    push di
    mov cx, 8
.r:
    mov al, [bx]
    mov [es:di], al
    inc bx
    add di, 80
    loop .r
    pop di
    inc di
    jmp .g
.done:
    call mega_fdvoff
.x:
    ret

; mega_fdvon / mega_fdvoff - the VGA's write state for plain byte stores
; (map mask 0Fh; GC set/reset off, replace, write mode 0, bit mask FFh),
; banked and put back. IF = 0. Preserves everything
mega_fdvon:
    push ax
    push dx
    mov dx, 0x3C4
    in al, dx
    mov [mega_fdvs], al
    mov al, 2
    out dx, al
    inc dx
    in al, dx
    mov [mega_fdvs+1], al
    mov al, 0x0F
    out dx, al
    mov dx, 0x3CE
    in al, dx
    mov [mega_fdvs+2], al
    mov ah, 1
    call .one
    mov [mega_fdvs+3], al
    mov ah, 3
    call .one
    mov [mega_fdvs+4], al
    mov ah, 5
    call .one
    mov [mega_fdvs+5], al
    mov ah, 8
    call .one
    mov [mega_fdvs+6], al
    pop dx
    pop ax
    ret
.one:                               ; GC index AH: AL = its old value, and it
    mov al, ah                      ; is written 0 - or FFh for the bit mask
    out dx, al
    inc dx
    in al, dx
    push ax
    xor al, al
    cmp ah, 8
    jne .w
    mov al, 0xFF
.w:
    out dx, al
    pop ax
    dec dx
    ret
mega_fdvoff:
    push ax
    push dx
    mov dx, 0x3CE
    mov al, 1
    out dx, al
    inc dx
    mov al, [mega_fdvs+3]
    out dx, al
    dec dx
    mov al, 3
    out dx, al
    inc dx
    mov al, [mega_fdvs+4]
    out dx, al
    dec dx
    mov al, 5
    out dx, al
    inc dx
    mov al, [mega_fdvs+5]
    out dx, al
    dec dx
    mov al, 8
    out dx, al
    inc dx
    mov al, [mega_fdvs+6]
    out dx, al
    dec dx
    mov al, [mega_fdvs+2]
    out dx, al
    mov dx, 0x3C4
    mov al, 2
    out dx, al
    inc dx
    mov al, [mega_fdvs+1]
    out dx, al
    dec dx
    mov al, [mega_fdvs]
    out dx, al
    pop dx
    pop ax
    ret

mega_fdhfont:                       ; 0-F and a space, 8 rows each
    db 0x3C,0x66,0x6E,0x76,0x66,0x66,0x3C,0
    db 0x18,0x38,0x18,0x18,0x18,0x18,0x7E,0
    db 0x3C,0x66,0x06,0x0C,0x30,0x60,0x7E,0
    db 0x3C,0x66,0x06,0x1C,0x06,0x66,0x3C,0
    db 0x0C,0x1C,0x3C,0x6C,0x7E,0x0C,0x0C,0
    db 0x7E,0x60,0x7C,0x06,0x06,0x66,0x3C,0
    db 0x1C,0x30,0x60,0x7C,0x66,0x66,0x3C,0
    db 0x7E,0x06,0x0C,0x18,0x30,0x30,0x30,0
    db 0x3C,0x66,0x66,0x3C,0x66,0x66,0x3C,0
    db 0x3C,0x66,0x66,0x3E,0x06,0x0C,0x38,0
    db 0x18,0x3C,0x66,0x66,0x7E,0x66,0x66,0
    db 0x7C,0x66,0x66,0x7C,0x66,0x66,0x7C,0
    db 0x3C,0x66,0x60,0x60,0x60,0x66,0x3C,0
    db 0x78,0x6C,0x66,0x66,0x66,0x6C,0x78,0
    db 0x7E,0x60,0x60,0x7C,0x60,0x60,0x7E,0
    db 0x7E,0x60,0x60,0x7C,0x60,0x60,0x60,0
    db 0,0,0,0,0,0,0,0
mega_fdsold dw 0, 0                 ; the BIOS's IRQ0, while sampled
mega_fdson_ db 0                    ; 1: the sampler is installed
mega_fd5old dw 0, 0                 ; the card's IRQ5, while shimmed
mega_fd5in  dw 0                    ; ...the shim's ways in
mega_fd5out dw 0                    ; ...and out
mega_fdcapn dw 0                    ; the capture stubs' hits
mega_fd5buf times 56 db 0           ; mega_fd5ln and mega_fdksh: 36 and 46
mega_fdkold dw 0, 0                 ; the keyboard's IRQ, while shimmed
mega_fdkn   db 0                    ; keys the shim saw
mega_fdsn   db 0                    ; ticks sampled this boot
mega_fdvs   times 7 db 0            ; the VGA registers mega_fdvon banked
mega_fdsbuf times 96 db 0           ; a line, as glyph numbers (lines 9-10: 79)
mega_fdsvec db 0x06, 0x0D, 0x10, 0x13, 0x15, 0x1C, 0x40, 0xFF
mega_fdv40  dw 0, 0                 ; int 40h at mega_enter (offset, segment)
section .bss
mega_ivtboot resw 512               ; the IVT as mega_enter found it
section .text
%endif
mega_fdx    db 0                    ; 1 while dsk_xfer's int 13h is in flight
mega_fdoff  db 0                    ; 1: switched off for the session (it
                                    ; FOLLOWS mega_fdx: mega_fd13 asks both
                                    ; with one word compare)
mega_fdfail db 0                    ; fallbacks in a row, 20h each
mega_fdpend db 0                    ; 1: a fallback awaits the BIOS's verdict
mega_fdwr   db 0                    ; FFh a write (03h), 0 a read (02h)
mega_fdn    db 0                    ; sectors
mega_fdhu   db 0                    ; READ/WRITE DATA's bytes in the 765's
mega_fdc    db 0                    ; order, sent as one run: HD US, C (the
mega_fdh    db 0                    ; logical cylinder), H, R, N (512 bytes)
mega_fds    db 0
            db 2
mega_fdms   db 0                    ; 40:90's byte for the drive
mega_fdres  times 7 db 0            ; ST0 ST1 ST2 C H R N
mega_fdlin  dw 0                    ; the buffer's 24-bit address
            db 0
%ifdef MEGA_DIAG                    ; MEGADIAG=1's two toasts (14.65)
mega_fdop   db 0                    ; 02h / 03h (mega_nmi's readout)
TOASTSTR mega_tfdoff, "Floppy: BIOS from now"
TOASTSTR mega_tfdfb, "FD BIOS ss s0s1s2 Dmm"
mega_fdtold db 0                    ; 1 = mega_tfdfb has been shown this boot
mega_fdglab db " n t b c p f m.i.r e.g.j.v s.d.x" ; mega_fdgdraw's labels,
mega_fdgbuf times 80 db 0           ; two bytes a field ('.' = no space)
mega_fdgn   dw 0                    ; passes of the wait
mega_fdgp   dw 0                    ; PIT channel 0 reloads seen in it
mega_fdgc   dw 0                    ; ...its count when last read
mega_fdgt   dw 0                    ; [ticks] when the wait began
mega_fdgtp  dw 0                    ; [ticks] when last painted
mega_fdgf   dw 0                    ; FLAGS where the strip was asked for
mega_fdgx   db 0                    ; waits rescued this boot
mega_fdmko  db 0                    ; 1: this reflection is a floppy int 13h
mega_fdgj   db 0                    ; reflections taken inside a native call
mega_fdgv   db 0                    ; ...the last one's vector
%endif
%ifdef MEGA_E9
mega_fdd    db 0                    ; the drive (mega_fdgo has it in DI)
mega_fdstep db 0                    ; how far mega_fdgo got (MEGA_FDSTEP)
mega_fdsaid db 0                    ; bit n: drive n's native path said
mega_hdsaid db 0                    ; 1 = mega_mhd13 said (once a session)
%endif
mega_rmask  dw 0x3FB8               ; the OR masks the last service reflection
                                    ; set, master low and slave high
                                    ; (mega_rmaskf), for mega_r286 to compare
mega_vsw    dw 0, 0, 0, 0           ; [vid_seg] and [k_vsa] as SELECTORS while
                                    ; a reflection holds them as segments
                                    ; (mega_vrm), 0 when none does - and on two
                                    ; displays the two records' [vid_seg] words
                                    ; (SPEC.md 7.4.6)
mega_fdsp   dw 0                    ; SP at mega_fdgo's entry (mega_fdlj)
%ifdef MEGA_FDMASK
mega_fdmadd dw 0                    ; the IRQ lines mega_fdmskon shut
%endif

; =============================================================================
; M3: MEMORY ABOVE 1MB (KERN-MEGA-PLAN 10, wave M3; 12.2). Two things live
; there once mega_enter has run, and both are reached by a DESCRIPTOR, which
; is the whole of what protected mode adds:
;
;   * `.cold`, copied up and its GDT entry re-based (mega_coldup). Its
;     selector does not change, so no far reference anywhere is touched - not
;     the API table's, not a module's, not a task frame's - and its 37KB rung
;     in conventional memory becomes package heap through the ROM path's own
;     word ([rom_vgabw], mem_floor_ax), the planar decoder's buffers moving to
;     the bottom of the dead rung exactly as they do when a ROM adopts `.cold`.
;   * the XMEM pool, from MEGA_XPOOL to the top of extended memory, served by
;     the kernel itself behind the four published cells (xm_dsp's kern_mega
;     arm): XMEM.DRV's allocator, its block table and its error codes, with
;     the copy a `rep movsw` through two scratch descriptors - no BIOS, no
;     reset, no LOADALL. Every package that uses those cells gets the memory
;     with no change (12.2's table).
;
; THE TWO SCRATCH DESCRIPTORS are MEGA_SEL_XA and MEGA_SEL_XB, the GDT's last
; two entries. They are written through MEGA_SEL_WIN, as mega_oddsegc writes
; its own, and are only ever held for the length of one copy under the
; switch lock.
; =============================================================================
MEGA_XPOOL  equ 0x100000            ; the pool: from 1MB up to the fixed
                                    ; area mega_layoutf puts at the TOP of
                                    ; extended memory (KERN-MEGA-MEMORY-PLAN
                                    ; MC2), the HMA its first, pinned, 64KB.
                                    ; Its low word is 0, which every
                                    ; `add dx, MEGA_XPOOL >> 16` rests on.
                                    ; (0x140000 until MC2: `.cold`, `.mega`
                                    ; and ~50KB of padding sat under it)
%ifdef KERN_KNOB                    ; ...its offset from `.mega`'s base: past
MEGA_SCR_OFF equ ((MEGA_ALL - MPS_SIZE > MEGA_SIZE ? MEGA_ALL - MPS_SIZE : MEGA_SIZE) + 15) & ~15
%else                               ; the init tail on a knob kernel whose
MEGA_SCR_OFF equ (MEGA_SIZE + 15) & ~15 ; tail outgrows it (MEGA_E9's lines),
%endif                              ; over it on the shipped one (kernel.asm)


; mega_xdescf - FAR: BX = a GDT selector (TI and RPL 0: every caller names
; one of the MEGA_SEL_* constants, so it is its own entry's offset), DX:AX = a
; 24-bit base -> a 64KB data descriptor there. Clobbers nothing. Every caller
; is far (`.mega`, HIBER.DRV), so the body is the far entry and the
; `call / retf` door is gone (kern_mega size pass 3)
mega_xdescf:
    push es
    push di
    mov di, MEGA_SEL_WIN
    mov es, di
    mov di, bx
    mov word [es:di], 0xFFFF
    mov [es:di+2], ax
    mov [es:di+4], dl
    mov byte [es:di+5], 0x92
    mov word [es:di+6], 0
    pop di
    pop es
    retf

; mega_lincopy - CX bytes (even, 2..65534) from linear [mega_xsrc] to linear
; [mega_xdst], DS = KDATA. Clobbers AX BX CX DX SI DI; DS and ES preserved.
; The body is `.mega`'s (mx_lcopyf, KERN-MEGA-PLAN 14.49): these four bytes
; are what `.text` keeps, for HIBER.DRV's near caller (hiber.inc's BP call)
mega_lincopy:
    call MEGA_SEL_CODE:mx_lcopyf
    ret

; -----------------------------------------------------------------------------
; THE XMEM POOL'S SERVICES - XMEM.DRV's XMV_* table, in the kernel. The block
; table, the first-fit walk, the 1KB granularity and every error code are
; that image's (drivers/xmem/xmem.asm, whose notes say why each is what it
; is); only the transport differs. Entered by xm_dsp's kern_mega arm with DS
; = KDATA and ES = KDATA, which is what the overlay was handed too
; -----------------------------------------------------------------------------
MX_BLKSZ    equ 10
MX_OFF      equ 0                   ; word: KB from the pool base
MX_KB       equ 2                   ; word: size in KB, 0 = a free entry
MX_OWN      equ 4                   ; byte: the instance (0xFF the kernel)
MX_FL       equ 5                   ; byte: MX_FHUGE, cleared by every take
MX_FHUGE    equ 1                   ; an OSAPI_MEM_HUGE claim: its MX_SEL is
                                    ; the FIRST of a run, one per 64KB, and
                                    ; OSAPI_MEM_REGROW keeps it in the pool at
                                    ; any size (KERN-MEGA-PLAN 14.37)
MX_FH32     equ 2                   ; ...with MX_FHUGE: a window every 32KB,
                                    ; each 64KB long (BX = 8000h asked it,
                                    ; KERN-MEGA-PLAN 14.41) - mx_unsel frees
                                    ; one per 32KB, and it does not regrow
MX_SEL      equ 6                  ; word: OSAPI_XMEM_SEL's selector over a
                                    ; window of this block, 0 = none - freed
                                    ; with the block (mx_free, mx_relall)
MX_FPURGE   equ 4                   ; MX_FL: a kernel CACHE (MX_KOWN) the next
                                    ; claim may take back, its tag in MX_AUX
                                    ; and its one selector in MX_SEL
                                    ; (KERN-MEGA-MEMORY-PLAN MC1)
MX_AUX      equ 8                   ; word: an MX_FPURGE block's MEM_P_* tag,
                                    ; whose high byte is its purge level - or
                                    ; a TOKEN block's token, in KB from the
                                    ; pool's base (mx_istok, KERN-MEGA-MEMORY-
                                    ; PLAN MC3)
MX_FPIN     equ 8                   ; MX_FL: PINNED - something holds its
                                    ; LINEAR address (the DOS trip's park and
                                    ; arena, the hibernate's resume staging),
                                    ; so the compactor leaves it where it is.
                                    ; Every other block but the HMA moves (MC3)
MX_FBRIDGE  equ 0x40                ; ...with MX_FHUGE: a BRIDGED claim's pool
                                    ; piece (KERN-MEGA-MEMORY-PLAN MC5), its
                                    ; run going on over a conventional claim
                                    ; whose pair's data selector is MX_AUX:
                                    ; OSAPI_MEM_FREE frees both, REGROW refuses
HUGE_NOBRIDGE equ 2                 ; OSAPI_MEM_HUGE's BX bit 1: never a
                                    ; bridge - apps/os88api.inc's mirror
                                    ; (KERN-MEGA-PLAN 14.169, SPEC.md 50.3.5)
MX_FH16     equ 0x20                ; ...with MX_FHUGE: a window every 16KB,
                                    ; each 64KB long (BX = 4000h asked it,
                                    ; KERN-MEGA-MEMORY-PLAN MC7.4), MX_FH32's
                                    ; rules otherwise
MX_FWIN     equ 0x10                ; MX_FL: an OSAPI_SEG BOUND window lives in
                                    ; it (SEG_BWIN), which a rate hook may read
                                    ; through: it moves with the hook held off
                                    ; (mx_cpflags, KERN-MEGA-MEMORY-PLAN 9.1)
MX_FDMA     equ 0x80                ; MX_FL: a DMA head claim (MCL_DMA,
                                    ; KERN-MEGA-PLAN 14.160): MX_AUX is the KB
                                    ; of its head, which no compaction lands
                                    ; across a 64KB page (mx_dmafit) - and
                                    ; OSAPI_MEM_MOVABLE takes its MX_FPIN off
                                    ; and puts it back (mega_dmamovf)
MX_NBLK     equ 96                  ; entries (KERN-MEGA-PLAN 14.49): every
                                    ; pool claim, region, driver image and
                                    ; kernel block is one. Nine programs and
                                    ; SOUND.DRV take 35 under Bochs (Word,
                                    ; Scribe, the Video Player, Paint,
                                    ; Sheet, Tracker, Note Pad, TexPad,
                                    ; Calculator), where 24 ran out; a full
                                    ; INST_MAX of twelve is ~60. MX_BLKSZ
                                    ; (10) bytes each of the tables' tail,
                                    ; above 1MB (kern_mega size pass 2)


; -----------------------------------------------------------------------------
; THE TABLES' TAIL (kern_mega size pass 2): every table only protected mode
; reads, kept OUT of conventional memory - in the tables' block, past the
; IDT's last gate, so it is wherever the GDT is (above 1MB, or mega_tlowf's
; claim on a machine too small for that) and is carried by everything that
; already carries the block: mega_layoutf sizes it in, a hibernate's run 0
; copies it (hbm_xplan; hbm_xruns's size test agrees) and the DOS park sums it
; with the IDT's last lines (mega_dsave). Reached through MEGA_SEL_MXT, a GDT
; data selector of exactly MEGA_MXT_SIZE bytes in the padding before the
; scratches, which mega_mxtinit aims and zeroes once at the switch, before
; anything reads a row. Its four tables were 1,184 bytes of `.lowbss` -
; conventional memory on every kern_mega machine for ever, a refused one's
; included - read through SS.
;
; THE RULE THAT REPLACES "THROUGH SS": every routine that reads a row holds
; ES = MEGA_SEL_MXT while it does (MXT_ES), its callers' ES banked and given
; back; the pool's helpers that take an entry (mx_key, mx_kill, mx_inblk,
; mega_mxbase ...) say "ES = the tail" and are only called holding it. DS
; stays the kernel's throughout, so a kernel variable is never read through
; the wrong segment - the failure that would be silent. A routine that FREES
; a selector with its caller's ES banked gives that ES back through MXT_ESPOP,
; which nulls it when its descriptor went with the free - mega_ldt_free's own
; test (KERN-MEGA-PLAN 14.46) one frame out.
; -----------------------------------------------------------------------------
; THE ORDER (kern_mega size pass 3): mx_tab starts at MX_BLKSZ, one entry
; in, so a walk whose answer does not depend on the order it visits the
; entries runs DOWN and ends at 0 - `mov si, mx_tab_end - MX_BLKSZ` ... `sub
; si, MX_BLKSZ` / `jnz` - five bytes a loop where `add` / `cmp` / `jb` was
; nine, and one compare an entry fewer. The ten bytes under it hold the #NP
; registration and mx_dmah. A walk whose order IS seen (mx_alloc's free
; entry, mega_xmwalk's records, a hibernate's runs) or that stops at its
; first match on a hot path (mx_chk, under OSAPI_XMEM_COPY: the blocks are
; taken from the bottom up, so they are found sooner that way) still runs up
mega_npo    equ 0                   ; O8 (14.143): the #NP handler's offset,
mega_npc    equ mega_npo + 2        ;   its code selector (0 none), and the
mega_npw    equ mega_npc + 2        ;   registrant's owner byte
mx_dmah     equ mega_npw + 1        ; the head KB mx_alloc's next take must
                                    ; keep inside one 64KB page, 0 none: set
                                    ; under [sch_lock] by mega_dmahset, cleared
                                    ; by mx_alloc on every way out (14.160)
mx_tab      equ MX_BLKSZ            ; THE POOL'S BLOCK TABLE (KERN-MEGA-PLAN
mx_tab_end  equ mx_tab + MX_NBLK * MX_BLKSZ ; 14.49). Zeroed with the rest of
                                    ; the tail
%if mx_dmah + 1 > mx_tab
  %error "the bytes under mx_tab overlap its first entry"
%endif
MEGA_USTN   equ 8                   ; mega_useg's selectors over real segments
mega_ustab  equ mx_tab_end          ; at or above A000h: {segment, selector}
mega_ustab_end equ mega_ustab + MEGA_USTN * 4 ; a row, 0 a free one
MEGA_WTN    equ 32                  ; OSAPI_SEG's windows (mega_segf): a row
                                    ; (32 until kernel size pass 19, R2-3: the
                                    ; rows are in this tail, above 1MB since
                                    ; msp2, so 32 more cost 128 bytes of the
                                    ; tables' block and no conventional byte,
                                    ; and C64's and RealDMG's window refusals
                                    ; come later)
mega_wtab   equ mega_ustab_end      ; each, the selector, its owner byte and
mega_wtab_end equ mega_wtab + MEGA_WTN * 4 ; BOUND; 0 a free row (MC7)
MEGA_MSELN  equ 32                  ; mem_tab's MEM_MAX (memory.inc checks)
mem_sel     equ mega_wtab_end       ; a conventional claim's DATA selector,
                                    ; by mem_tab index, 0 = none (its CODE
                                    ; half is - 8): KERN-MEGA-MEMORY-PLAN MC7.4
mega_ivts   equ mem_sel + MEGA_MSELN * 2 ; the IVT cells as the switch found
                                    ; them (KERN-MEGA-PLAN 14.141): {cell,
mega_ivts_end equ mega_ivts + MEGA_FKVN * 6 ; offset, segment} a row,
                                    ; mega_fkvec's
mega_c32    equ (mega_ivts_end + 3) & ~3  ; 386 32-bit call state (SPEC.md 50.6.11, 141.2)
mega_c32_esp    equ mega_c32 + 0    ; dd: saved 32-bit ESP
mega_c32_ss     equ mega_c32 + 4    ; dw: saved 32-bit SS (= ds32)
mega_c32_ksp    equ mega_c32 + 6    ; dw: saved 16-bit SP
mega_c32_kss    equ mega_c32 + 8    ; dw: saved 16-bit SS (= LOW_SEG)
mega_c32_idtr   equ mega_c32 + 10   ; 6 bytes: 32-bit IDTR (dw limit, dd base)
mega_c32_cs32   equ mega_c32 + 16   ; dw: 32-bit code selector
mega_c32_ds32   equ mega_c32 + 18   ; dw: 32-bit data selector (cs32 + 8)
mega_c32_idt32  equ mega_c32 + 20   ; dd: idt32_off inside ds32
mega_c32_irqret equ mega_c32 + 24   ; 6 bytes: dd offset, dw cs32
mega_c32_hcret  equ mega_c32 + 30   ; 6 bytes: dd offset, dw cs32
mega_c32_go     equ mega_c32 + 36   ; 6 bytes: dd offset, dw cs32 (stub_enter)
mega_c32_entry  equ mega_c32 + 42   ; dd: target entry_eip
mega_c32_ivec   equ mega_c32 + 46   ; 4 bytes: dw ip, dw cs (16-bit ISR far ptr)
mega_c32_cboff  equ mega_c32 + 50   ; dw: caller host_cb near offset
mega_c32_cbcs   equ mega_c32 + 52   ; dw: caller 16-bit CS (adjacent to cboff)
mega_c32_cbds   equ mega_c32 + 54   ; dw: caller 16-bit DS
mega_c32_ctx    equ mega_c32 + 56   ; dw: caller MEGA32_CTX offset in cbds
mega_c32_ret    equ mega_c32 + 58   ; dd: return value EAX (and arg0 on entry)
mega_c32_fvec   equ mega_c32 + 62   ; dw: fault_vec (0 = ok, else 0x100|vec)
mega_c32_feip   equ mega_c32 + 64   ; dd: fault_eip
mega_c32_ivecn  equ mega_c32 + 68   ; db: active IRQ vector number
mega_c32_busy   equ mega_c32 + 69   ; db: non-zero while SEG_CALL32 is active
mega_c32_hcargs equ mega_c32 + 72   ; 16 bytes: 4 dwords (fn, a1, a2, a3)
mega_npe    equ mega_c32 + 88
MEGA_MXT_SIZE equ (mega_npe + 63) & ~63 ; whole 64-byte lines: the park
                                    ; sums lines (mega_dsave)
MEGA_MXT_LINES equ MEGA_MXT_SIZE / 64
%if mx_tab_end + MX_OWN >= MEGA_MXT_SIZE
  %error "mega_fbown reads MX_OWN at mx_tab_end (no block): past the tail's limit"
%endif
MEGA_TBL_TAIL equ MEGA_IDT_SIZE + MEGA_MXT_SIZE ; the block past the LDT
MEGA_SEL_MXT equ (MEGA_GDT_SCR - 3) * 8 ; data, base past the IDT: the tail
%if MEGA_GDT_SCR - 3 < MEGA_GDT_ID
  %error "MEGA_SEL_MXT has no padding entry to sit in"
%endif
%if MEGA_IDT_SIZE % 64
  %error "the tables' tail must start on a 64-byte line (mega_dsave sums lines)"
%endif

section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
    db 0                        ; PARITY PAD, never executed (mega_selbase
                                ; returns above it): mega_xminit went to the
                                ; init tail, and mx_*copy stays EVEN (kern_mega
                                ; size pass 3)
; mx_maxrun - AX = the largest claim ONE pool block can be given now
; (KERN-MEGA-MEMORY-PLAN MC5): the pool as mx_alloc leaves it after its
; pack (every movable block UP against the pinned one above it or the pool's
; top, mx_packupf) with every cache shed (a program outranks each one,
; mx_shed), above [mega_mxflr]. So each stretch between two pinned blocks
; offers its length less the movable, non-cache KB that start in it, and
; the answer is the best stretch. Exact for that pack; every other register
; kept. FAR: every caller is (vsp1 k-mega: the door went, -2 net)
mx_maxrunf:
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    MXT_ES                          ; (the tables' tail)
    xor bp, bp                      ; BP = the best so far
    mov di, mx_tab_end - MX_BLKSZ   ; DI = the pinned block whose END starts
.lo:                                ; the stretch (the floor, last: DI = 0,
    mov bx, [mega_mxflr]            ; mx_tab - MX_BLKSZ)
    or di, di
    jz .have
    cmp word [es:di+MX_KB], 0
    je .next
    test byte [es:di+MX_FL], MX_FPIN
    jz .next
    mov bx, [es:di+MX_OFF]
    add bx, [es:di+MX_KB]
    cmp bx, [mega_mxflr]
    jb .next
.have:                              ; BX = lo; DX = the next pinned start
    mov dx, [xm_kb]
    mov si, mx_tab_end - MX_BLKSZ
.h:
    cmp word [es:si+MX_KB], 0
    je .hn
    test byte [es:si+MX_FL], MX_FPIN
    jz .hn
    mov ax, [es:si+MX_OFF]
    cmp ax, bx
    jb .hn
    cmp ax, dx
    jae .hn
    mov dx, ax
.hn:
    sub si, MX_BLKSZ
    jnz .h
    mov cx, dx                      ; CX = the stretch's KB...
    sub cx, bx
    jbe .next
    mov si, mx_tab_end - MX_BLKSZ
.m:
    cmp word [es:si+MX_KB], 0
    je .mn
    test byte [es:si+MX_FL], MX_FPIN | MX_FPURGE
    jnz .mn                         ; (pinned: a wall; a cache: shed)
    mov ax, [es:si+MX_OFF]
    cmp ax, bx
    jb .mn
    cmp ax, dx
    jae .mn
    sub cx, [es:si+MX_KB]           ; ...less what is packed up into it
    jnc .mn
    xor cx, cx
.mn:
    sub si, MX_BLKSZ
    jnz .m
    cmp cx, bp
    jbe .next
    mov bp, cx
.next:
    sub di, MX_BLKSZ                ; (the floor's pass, at 0, is the last:
    jnc .lo                         ; then a borrow)
    mov ax, bp
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    retf

; mx_caps - OSAPI_XMEM_CAPS's answer (KERN-MEGA-PLAN 14.122): AX = the KB
; the pool can still hand out, BL = the table entries a claim can still have.
; A kernel CACHE (MX_FPURGE) counts as FREE in both, because every claim that
; reaches the pool through a cell outranks it and mx_alloc sheds it on the
; way (mx_shed, MC1) - the rule mem_avail_lvl_x applies to a conventional
; cache (SPEC.md 66.4) and mx_maxrun to this pool. Subtracting it made the
; read-ahead store's 32KB read as used to every package that plans from here
mx_caps:
    push si
    push es
    MXT_ES                          ; (the tables' tail)
    mov ax, [xm_kb]
    xor bl, bl
    mov si, mx_tab_end - MX_BLKSZ
.scan:
    test byte [es:si+MX_FL], MX_FPURGE
    jnz .free                       ; (a cache: the claim sheds it)
    sub ax, [es:si+MX_KB]
    cmp word [es:si+MX_KB], 0
    jne .next
.free:
    inc bl
.next:
    sub si, MX_BLKSZ
    jnz .scan
    mov dx, MEGA_XPOOL >> 16
    xor cx, cx
    pop es
    pop si
    ret

mx_alloc:
    push bx
    push cx
    push si
    push di
    push bp
    push es
    MXT_ES                          ; (the tables' tail; mx_packupf and the
    inc byte [sch_lock]             ; helpers take it so)             ; ONE STEP for every task: the walk, the
                                    ; take and a compaction (KERN-MEGA-PLAN
                                    ; 14.37) - interrupts stay on
    add ax, 1023
    adc dx, 0
    jc .tonr
    call mx_tokb
    jc .tonr                        ; (64MB or more: no pack can make it)
    xchg ax, cx                     ; CX = KB wanted
    or cx, cx
    jnz .slot
    inc cx
.slot:
    xor di, di                      ; DI = mx_tab - MX_BLKSZ: the FIRST free
.fscan:                             ; entry, the table's order being seen

    add di, MX_BLKSZ
    cmp di, mx_tab_end
    jae .full
    cmp word [es:di+MX_KB], 0
    jne .fscan
                                    ; EVERY CLAIM FROM THE TOP (KERN-MEGA-
                                    ; MEMORY-PLAN MC3, D1): free memory is
                                    ; then one run from the pool's base up,
                                    ; and the HMA - its first 64KB - is
                                    ; reached last
.top:
    cmp byte [es:mx_dmah], 0        ; ...BUT A DMA DOOR'S BLOCK FROM THE FLOOR
    jne .bot                        ; UP (.bot, KERN-MEGA-PLAN 14.166)
                                    ; first fit DOWNWARD: the candidate
    mov bp, [xm_kb]                 ; ends at the pool's top, and an overlap
    sub bp, cx                      ; moves it to end where that block
    jc .norun                       ; starts - strictly falling, so it ends
.trestart:
    cmp bp, [mega_mxflr]            ; nothing under the FLOOR: a DOS trip's
    jb .norun                       ; own claims stay out of the HMA (MC4)
    mov dx, bp
    add dx, cx
    mov si, mx_tab_end - MX_BLKSZ
.tscan:
    mov ax, [es:si+MX_KB]
    or ax, ax
    jz .tnext
    add ax, [es:si+MX_OFF]
    cmp bp, ax
    jae .tnext
    cmp [es:si+MX_OFF], dx
    jae .tnext
    mov bp, [es:si+MX_OFF]
    sub bp, cx
    jc .norun
    jmp short .trestart
.tonr:                              ; (.nr is past a short jump's reach from
    jmp short .nr                   ; the head's two refusals: they come
                                    ; through here - kern_mega size pass 3)
.tnext:
    sub si, MX_BLKSZ
    jnz .tscan
    xor ax, ax                      ; AX = MX_AUX: 0, or a TOKEN block's
    call mx_istok                   ; token (an OSAPI_XMEM_ALLOC block, MC3):
    jne .take                       ; a range no live token overlaps, first
.tok:
    call mx_tokfit                  ; tried where the block IS - so it is the
    jc .norun                       ; block's base until the block moves
.take:
    pushf
    cli
    mov word [es:di+MX_SEL], 0
    mov [es:di+MX_AUX], ax
    mov [es:di+MX_OFF], bp
    mov [es:di+MX_KB], cx
    mov bh, 0
    mov [es:di+MX_OWN], bx             ; ...and MX_FL clear
    cmp byte [es:mx_dmah], 0
    je .tk0
    mov byte [es:di+MX_FL], MX_FDMA | MX_FPIN ; a DMA door's: born pinned
.tk0:
    popf
    call mx_istok                   ; a token block is NAMED by its token,
    jne .phys                       ; everything else by where it is
    mov bp, ax
.phys:
    mov ax, bp
    call mx_kblin                   ; DX:AX = the name, linear
    jmp short .out
.norun:
    cmp byte [mega_cpry], 0         ; NO RUN, BUT THE POOL MAY HOLD IT IN
    jne .shed                       ; PIECES (KERN-MEGA-PLAN 14.15): pack the
    mov byte [mega_cpry], 1         ; movable blocks UP once - against the
    mov ax, [mega_mxflr]            ; fixed area or a pinned block, so every
    call MEGA_SEL_CODE:mx_packupf   ; free KB below them is one run (MC3) -
    jmp .top                        ; and try again (CX the KB, DI the free
                                    ; entry: both kept)
.shed:                              ; ...THEN A CACHE THE CLAIMANT OUTRANKS
    call mx_shed                    ; GOES (KERN-MEGA-MEMORY-PLAN MC1), and
    jc .nr                          ; the whole walk runs again - a compaction
    mov byte [mega_cpry], 0         ; included, the hole being new
.toslot:
    jmp .slot                       ; (.full's way back too)
.nr:
    mov al, 2
    jmp short .fail
.full:
    call mx_shed                    ; no free ENTRY: a cache's frees one
    jnc .toslot
    mov al, 1
.fail:
    cbw
    stc
.out:
    mov byte [mega_cpry], 0
    mov byte [es:mx_dmah], 0        ; (mov leaves CF; ES is still the tail)
    dec byte [sch_lock]             ; (dec leaves CF)
    pop es
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    ret
.bot:                               ; A DMA DOOR'S BLOCK IS BORN PINNED (14.160)
    mov bp, [mega_mxflr]            ; and goes to the pool's FLOOR END: every
.brestart:                          ; other block is taken from the top and
    mov al, [es:mx_dmah]            ; packs UP, so the free KB are one run from
    xor ah, ah                      ; the floor, and a pin at the bottom of it
    mov dx, bp                      ; never cuts it in two - where the top-down
    and dx, 63                      ; fit put the pin UNDER the blocks before
    add dx, ax                      ; it, and their frees left a run of their
    cmp dx, 64                      ; own above it (SPEC.md 66.4.2). First fit
    jbe .bpage                      ; UPWARD: AX = the head's KB, kept inside
    add bp, 64                      ; the 64KB page its first byte is in, else
    and bp, 0xFFC0                  ; the next page's floor (the pool starts
.bpage:                             ; at 1MB, a page edge); an overlap goes
    mov dx, bp                      ; past the block - strictly rising, so the
    add dx, cx                      ; walk ends. DX = the candidate's end
    jc .norun
    cmp dx, [xm_kb]
    ja .norun
    mov si, mx_tab_end - MX_BLKSZ
.bscan:
    mov dx, [es:si+MX_KB]
    or dx, dx
    jz .bnext
    add dx, [es:si+MX_OFF]          ; DX = this block's end
    cmp bp, dx
    jae .bnext
    push dx
    mov dx, bp
    add dx, cx
    cmp [es:si+MX_OFF], dx
    pop dx
    jae .bnext
    mov bp, dx                      ; overlap: restart past it
    jmp short .brestart
.bnext:
    sub si, MX_BLKSZ
    jnz .bscan
    cmp byte [mega_cpry], 0         ; ...and NOTHING MOVABLE UNDER IT: a block
    jne .totake                     ; the top was too full for packs up out
    mov si, mx_tab_end - MX_BLKSZ   ; of the way once first, or the pin would
.bmov:                              ; keep it below, a run cut off
    cmp word [es:si+MX_KB], 0
    je .bmn
    test byte [es:si+MX_FL], MX_FPIN | MX_FDMA
    jnz .bmn                        ; (another door's block, pinned or not, is
    cmp [es:si+MX_OFF], bp          ; where it belongs)
    jb .bpack
.bmn:
    sub si, MX_BLKSZ
    jnz .bmov
.totake:
    jmp .take                       ; (AX = the head: MX_AUX)
.bpack:
    mov byte [mega_cpry], 1
    mov ax, [mega_mxflr]
    call MEGA_SEL_CODE:mx_packupf   ; (CX and DI kept, as .norun's)
    jmp .bot

; mx_shed - for mx_alloc's two refusals: the cheapest purgeable cache above
; 1MB that the claimant outranks goes (mx_shedf, `.cold`, mem_shed_one's rule
; for the pool). BL = the claimant's owner; for MX_KOWN, BH = its level (a
; cache tag's high byte, else below MEM_PG_MIN); every other owner is a
; program's or a driver's and outranks every cache. CF = 0 one went, CF = 1
; none may. Clobbers nothing else
mx_shed:
    push bx
    cmp bl, MX_KOWN
    je .k
    mov bh, 0xFF                    ; MEM_LVL_TOP's byte
.k:
    call COLD_SEG:mx_shedf
    pop bx
    ret

; -----------------------------------------------------------------------------
; THE TOKEN (KERN-MEGA-MEMORY-PLAN MC3). An OSAPI_XMEM_ALLOC block is the one
; kind a package names by a NUMBER rather than a selector - DX:AX, which it
; adds offsets to and hands back to OSAPI_XMEM_COPY, _SEL, _RUN and _FREE. It
; used to be the block's linear base, so the block could never move. It is a
; TOKEN now: a KB range of its own in MX_AUX, chosen where the block is when
; it is taken (so the two agree until it first moves) and never overlapping
; another live token, and every cell finds the block by it and translates to
; where the block is NOW. No package reads a token in place on kern_mega
; (LOADALL and unreal mode are real-mode techniques, gated off under
; CPU_F_PM), so the number is all it ever was to them.
; -----------------------------------------------------------------------------

; mx_istok - BL = an owner -> ZF = 1 its blocks are named by TOKEN: a slot
; (00h-7Fh, an instance's OSAPI_XMEM_ALLOC) or FFh (the cell called outside
; any instance - a driver's store). Clobbers nothing
mx_istok:
    cmp bl, 0xFF
    je .o
    test bl, 0x80
.o:
    ret

; mx_key - SI = an entry, BL = its owner, ES = the tables' tail -> AX = the
; KB it is NAMED by: its token's for a token owner, where it is for every
; other. Clobbers nothing else
mx_key:
    mov ax, [es:si+MX_OFF]
    call mx_istok
    jne .o
    mov ax, [es:si+MX_AUX]
.o:
    ret

; mx_tophys - SI = an entry, BL = its owner, DX:AX = a linear address in the
; block's NAME, ES = the tail -> DX:AX = the same byte where the block is now, CF = 0 (a
; block that moved UP subtracts a negative distance, whose borrow is not an
; answer). Clobbers nothing else
mx_tophys:
    call mx_istok
    jne .o
    push bx
    push cx
    mov bx, [es:si+MX_AUX]
    sub bx, [es:si+MX_OFF]          ; KB the name is above the block, signed
    mov cx, bx
    shl bx, 10
    sar cx, 6                       ; CX:BX = bytes
    sub ax, bx
    sbb dx, cx
    pop cx
    pop bx
.o:
    clc
    ret

; mx_tokfit - for mx_alloc: CX = KB, BP = where the block will be -> CF = 0
; and AX = a token KB whose CX KB no live token block overlaps, the first
; tried being BP; CF = 1 none under 64MB. ES = the tail. Clobbers nothing
; else
mx_tokfit:
    push bx
    push dx
    push si
    mov ax, bp
.re:
    mov dx, ax
    add dx, cx                      ; DX = the range's end
    jc .o
    mov si, mx_tab_end - MX_BLKSZ
.l:
    cmp word [es:si+MX_KB], 0
    je .n
    mov bl, [es:si+MX_OWN]
    call mx_istok
    jne .n
    mov bx, [es:si+MX_AUX]
    cmp bx, dx
    jae .n                          ; starts at or past our end
    add bx, [es:si+MX_KB]
    cmp bx, ax
    jbe .n                          ; ends at or before our start
    xchg ax, bx                     ; overlaps: try just past it
    jmp short .re
.n:
    sub si, MX_BLKSZ
    jnz .l                          ; (out: CF = 0, the sub's)
.o:
    pop si
    pop dx
    pop bx
    ret

mx_free:
    push ax
    push cx
    push dx
    push si
    push es
    MXT_ES                          ; (the tables' tail; the caller's ES back
    test ax, 0x03FF                 ; through MXT_ESPOP: it may be the freed
                                    ; claim's own selector)
    jnz .bad
    call mx_rel
    jc .bad
    mov si, mx_tab_end - MX_BLKSZ
    pushf
    cli
.scan:
    cmp word [es:si+MX_KB], 0
    je .next
    cmp [es:si+MX_OWN], bl
    jne .next
    xchg ax, cx
    call mx_key                     ; AX = what it is named by (MC3)
    xchg ax, cx
    cmp cx, ax
    jne .next
    call mx_kill                    ; its OSAPI_XMEM_SEL selector goes too
    popf
    jmp short .out
.next:
    sub si, MX_BLKSZ
    jnz .scan
    popf
.bad:
    stc
.out:
    MXT_ESPOP
    pop es
    pop si
    pop dx
    pop cx
    pop ax
    ret

mx_relall:
    push si
    pushf
    cli
    push es
    MXT_ES                          ; (the tables' tail)
    mov si, mx_tab_end - MX_BLKSZ
.scan:
    cmp [es:si+MX_OWN], al
    jne .next
    call mx_kill
.next:
    sub si, MX_BLKSZ
    jnz .scan
    MXT_ESPOP                       ; (the caller's, nulled if it went)
    pop es
    push ds                         ; ...and the owner's OSAPI_SEG windows
    push word MEGA_SEL_MXT          ; (mega_segf, KERN-MEGA-MEMORY-PLAN MC7),
    pop ds                          ; through DS: ES stays the caller's for
    mov si, mega_wtab               ; mega_ldt_free's 14.46 test
.w:
    cmp word [si], 0
    je .wn
    cmp [si+2], al
    jne .wn
    push ax
    mov ax, [si]
    call mega_ldt_free              ; (which empties this row too: every
    pop ax                          ; row's selector is the allocator's)
.wn:
    add si, 4
    cmp si, mega_wtab_end
    jb .w
    pop ds
    popf
    pop si
    ret

; mx_kill - SI = an mx_tab entry, ES = the tables' tail: free - its
; selectors back (mx_unsel), its KB 0 and its owner FFh. Clobbers nothing
mx_kill:
    call mx_unsel
    mov word [es:si+MX_KB], 0
    mov byte [es:si+MX_OWN], 0xFF
    ret

; mx_relinst - an instance's teardown (XMV_RELINST): AL = its slot -> its
; OSAPI_XMEM_ALLOC blocks and the CLAIMS it took above 1MB (owner 0A0h | slot,
; OS88_HIGHMEM), each with its selector. NOT its region (80h | slot), which
; the region's own teardown gives back once nothing of it runs. Clobbers
; nothing
mx_relinst:
    push es
    push word LOW_SEG
    pop es
    cmp al, [es:mega_rsown]         ; the stack it lent mega_svc, if it did
    jne .nolend                     ;   (SEG_LEND): its claim goes with it
    mov word [es:mega_rsseg], 0
.nolend:
    pop es
    call mx_relall
    push ax
    or al, 0xA0
    call mx_relall
    pop ax
    jmp mega_drvup                  ; ...and a lent driver back up (53.2.3.1)

; mx_unsel - SI = an mx_tab entry, ES = the tail: its OSAPI_XMEM_SEL
; selector, if it has one, back to the allocator. Clobbers nothing
mx_unsel:
    push ax
    push cx
    xor ax, ax
    xchg ax, [es:si+MX_SEL]
    or ax, ax
    jz .none
    mov cx, 1
    test al, 1                  ; A WINDOW RUN (OSAPI_XMEM_RUN, mega_xmrunf):
    jz .nrun                    ; bit 0 marks it - AX and CX in .cold, the
    call MEGA_SEL_CODE:mx_runcntf    ; segment binding on kern_mega
    jmp short .l
.nrun:
    test byte [es:si+MX_FL], MX_FHUGE  ; A RUN (OSAPI_MEM_HUGE, mega_claimf): a
    jz .l                       ; selector per 64KB, consecutive - a
    mov cx, [es:si+MX_KB]          ; package's or a driver's. Every other block
                                ; has the one selector it was given. The
    add cx, 15                  ; count rounds up a step at a time - one
    shr cx, 4                   ; per 16KB (KERN-MEGA-MEMORY-PLAN MC7.4)...
    test byte [es:si+MX_FL], MX_FH16 ; (MX_FH16 and MX_FH32 are never both:
    jnz .l                      ; mega_claimf sets one, in one store)
    inc cx                      ; ...per 32KB (KERN-MEGA-PLAN 14.41), as
    shr cx, 1                   ; ceil(ceil(KB / 16) / 2) is ceil(KB / 32)...
    test byte [es:si+MX_FL], MX_FH32
    jnz .l
    inc cx                      ; ...or per 64KB. (MX_KB is at most 15,360,
    shr cx, 1                   ; mega_layoutf's: no `add` here carries)
.l:
    call MEGA_SEL_CODE:mega_ldtfreenf
.none:
    pop cx
    pop ax                          ; ...and into mx_dfree: its OSAPI_SEG
                                    ; SUB selectors
; mx_dfree - SI = an mx_tab entry: when it is a PROGRAM's or a DRIVER's claim
; (a slot, 0A0h-0DFh or FFh: not a region, an image or the kernel's own, whose
; selectors are freed by their own owners), every allocator DATA descriptor
; still present whose base lies inside the block is free, a SEG_SUBC pair's
; code half too - OSAPI_SEG's SUB selectors and bound windows, which are tied
; to the block
; (KERN-MEGA-MEMORY-PLAN MC7). ES = the tail. Clobbers nothing
mx_dfree:
    push ax
    mov al, [es:si+MX_OWN]
    inc al                          ; FFh -> 0, a slot 1-80h: both below 81h
    cmp al, 0x81
    jb .go
    sub al, 0xA1                    ; 0A0h-0DFh -> 0-3Fh; the rest above
    cmp al, 0x40
    jae .o
.go:
    push bx
    push cx
    push dx
    push di
    push es
    mov ax, [es:si+MX_OFF]
    call mx_kblin
    mov cx, ax
    mov bx, dx                      ; BX:CX = the block's base
    mov ax, [es:si+MX_OFF]
    add ax, [es:si+MX_KB]
    call mx_kblin                   ; DX:AX = its end
    push word MEGA_SEL_LDTD
    pop es
    mov di, MEGA_LDT_FREE0 * 8
.d:
    cmp byte [es:di+5], 0
    je .dn
    cmp [es:di+4], bl               ; base >= the block's? (data or code: a
                                    ; SEG_SUBC pair's halves both go)
    jb .dn
    ja .ge
    cmp [es:di+2], cx
    jb .dn
.ge:
    cmp [es:di+4], dl               ; ...and below its end?
    ja .dn
    jb .in
    cmp [es:di+2], ax
    jae .dn
.in:
    push ax
    mov ax, di
    call mega_iswin                 ; a window is its owner's (14.80)
    jnc .din
    lea ax, [di+4]
    call mega_ldt_free
.din:
    pop ax
.dn:
    add di, 8
    cmp di, [ss:mega_ldte]
    jb .d
    pop es
    pop di
    pop dx
    pop cx
    pop bx
.o:
    pop ax
    ret
; ...and the FAR doors for mega_claimf and mx_compactf (.cold). (mega_lincopyf,
; `.text`'s door into mx_lcopyf, went in kern_mega size pass 2: its last
; caller, fsx_rcp1, calls mx_lcopy)
mx_allocf:
    call mx_alloc
    retf
mx_freef:
    call mx_free
    retf
mx_cpmovef:
    call mx_cpmove
    retf

; mega_availf - FAR (osapi_mem_huge's MEMH_AVAIL ask, `.cold`): OSAPI_MEM_AVAIL
; with the POOL counted (MEGA-HUGE-PLAN F6). An OS88_HIGHMEM package's claim
; of 64KB or less goes above 1MB where it can (mega_claimf), so the heap's
; figures alone refuse a program the pool would serve, and size one smaller
; than it could be.
; in:  AX = the heap's largest claim, BX = its total free, in KB
;      (mem_avail_lvl_x at the caller's floor), ES = the caller, DS = KDATA
; out: AX = the largest claim a KB door serves this caller: the heap's, or
;      the pool's best run up to 64KB, the better (MEMP_CLAIM with no head
;      the same, granted the KB that cover it); BX = the heap's total plus
;      the pool's free KB (mx_caps: a kernel cache counts as free, as below
;      1MB), 0FFFFh at most; DX = the pool's best run in KB, for a caller
;      that sizes ONE claim of OSAPI_MEM_HUGE from it. A caller the pool
;      owner rule refuses (no OS88_HIGHMEM, no OS88_DRV_HICLAIM): AX and BX
;      as they came, DX = 0. Every other register kept
mega_availf:
    push cx
    push si
    push di
    mov si, ax                      ; SI = the heap's largest
    mov di, bx                      ; DI = its total
    xor dx, dx
    call MEGA_SEL_CODE:mega_ownerf  ; BL = the owner: may it have the pool?
    jc .o
    call MEGA_SEL_CODE:mx_maxrunf   ; AX = the pool's best run, packed
    push ax
    call mx_caps                    ; AX = the pool's free KB (BL, CX, DX)
    add di, ax
    jnc .t
    mov di, 0xFFFF
.t:
    pop ax
    mov dx, ax                      ; DX = the run
    cmp ax, 64
    jbe .c
    mov ax, 64                      ; a KB door's pool claim is 64KB at most
.c:
    cmp ax, si
    jae .r
.o:
    mov ax, si
.r:
    mov bx, di
    pop di
    pop si
    pop cx
    retf

; -----------------------------------------------------------------------------
; mega_xmsel - OSAPI_XMEM_SEL's body in protected mode (KERN-MEGA-PLAN 12.2):
; DX:AX = a linear address, CX = bytes (0 = 65,536), BL = the caller ->
; CF = 0 and AX = a DATA selector whose descriptor covers exactly that window,
; which must lie inside ONE block the caller owns; CF = 1 and AX = 2 it does
; not, AX = 1 no LDT entry is free. ONE SELECTOR A BLOCK: a second call for
; the same block re-aims it (a segment register already holding it keeps the
; old window until it is reloaded), and freeing the block - or the instance
; closing - frees it. The selector does not move when the block's bytes
; would, which is why no relocation proc is owed for it. DS = KDATA.
; Clobbers nothing else. FAR: its one caller, mega_claimregrowf, is `.cold`
; (vsp1 k-mega: the door went, -4)
; -----------------------------------------------------------------------------
mega_xmself:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    MXT_ES                          ; (the tables' tail)
    inc byte [sch_lock]             ; the scan to the MX_SEL it leaves: no
                                    ; other task moves the block or re-aims
                                    ; one between (14.37; it nests)
    push dx                         ; the window, banked on the stack: the
    push ax                         ; arithmetic below spends AX and DX (CX,
    or dh, dh                       ; the length, it only reads) - and taken
    jnz .notw                       ; off again before anything is called that
    sub dx, MEGA_XPOOL >> 16        ; goes deeper than mx_istok (kern_mega
    jc .notw                        ; size pass 3: mxs_lo, mxs_hi and mxs_len,
                                    ; six bytes of `.text`, are gone)
    mov si, ax                      ; SI = the window's first KB from the
    mov di, dx                      ; pool's base
    shr si, 10
    shl di, 6
    or si, di
    jcxz .full                      ; DX:AX = its end, exclusive
    add ax, cx
    adc dx, 0
    jmp short .end
.full:
    inc dx                          ; 0 = 65,536 bytes
.end:
    add ax, 1023                    ; ...rounded up to a KB
    adc dx, 0
    call mx_kb                      ; AX = the first KB past the window
    mov di, mx_tab_end - MX_BLKSZ
.scan:
    cmp word [es:di+MX_KB], 0
    je .next
    cmp [es:di+MX_OWN], bl
    jne .next
    mov dx, [es:di+MX_OFF]          ; where it is - or, for a token block,
    call mx_istok                   ; what it is NAMED (MC3)
    jne .k
    mov dx, [es:di+MX_AUX]
.k:
    cmp dx, si
    ja .next                        ; the block starts after the window...
    add dx, [es:di+MX_KB]
    cmp dx, ax
    jae .found                      ; ...or ends at or after its end: ours
.next:
    sub di, MX_BLKSZ
    jnz .scan
.notw:
    pop ax                          ; (the window, dropped)
    pop ax
.not:
    mov ax, 2                       ; not inside a block the caller owns
    jmp short .fail
.found:
    pop ax
    pop dx                          ; DX:AX = the descriptor's base, where
    mov si, di                      ; the block is now
    call mx_tophys
    dec cx                          ; ...and its limit (0 - 1 = 64KB): CX is
                                    ; the length still
    mov si, [es:di+MX_SEL]
    or si, si
    jz .new
    test si, 1                      ; (an OSAPI_XMEM_RUN: it is not one
    jnz .not                        ; window, so it is not re-aimed)
    push es                         ; RE-AIM the block's one selector
    push di
    mov di, MEGA_SEL_LDTD
    mov es, di
    mov di, si
    and di, 0xFFF8
    pushf
    cli
    mov [es:di], cx
    mov [es:di+2], ax
    mov [es:di+4], dl
    popf
    pop di
    pop es
    xchg ax, si                     ; AX = the selector (CF = 0: the `and`)
    jmp short .out
.new:
    mov bl, 0x92                    ; (BL is spent: the scan is done)
    call mega_ldt_alloc             ; AX = the selector
    jc .noldt
    mov [es:di+MX_SEL], ax
    jmp short .out
.noldt:
    mov ax, 1                       ; no LDT entry free
.fail:
    stc
.out:
    dec byte [sch_lock]             ; (dec leaves CF)
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    retf

; -----------------------------------------------------------------------------
; mega_codesel - OSAPI_MEM_CODESEL's body in protected mode: DX = a segment or
; selector naming a claim -> CF = 0 and AX = the selector to far call code in
; it; CF = 1 there is none. The CODE half of an allocator pair is itself, and
; the DATA half its code twin (- 8): every claim is a pair (KERN-MEGA-MEMORY-
; PLAN MC7.4), and the static code aliases (S >> 2) | 4 went with MC7's step
; 6. Anything else - a GDT segment, the allocator's lone data selectors (the
; read-ahead store, OSAPI_XMEM_SEL's windows) - has no code view and is
; refused rather than guessed at. Clobbers nothing else
; -----------------------------------------------------------------------------
mega_codesel:
    mov ax, dx
    test al, 4
    jz .no                          ; the GDT's: no claim's
    test al, 3
    jnz .no                         ; RPL 0 only
    cmp ax, MEGA_LDT_FREE0 * 8
    jb .no                          ; below the allocator's: the GDT's own
    push bx
    push es
    push word LOW_SEG               ; LOW_SEG by name, not SS: mega_gpfix's
    pop es                          ;   .pairq calls this on the faulting
    cmp ax, [es:mega_ldte]          ;   stack, a program's own (SPEC.md
    jae .popno                      ;   20.18.2, KERN-MEGA-PLAN 14.165)
    push word MEGA_SEL_LDTD
    pop es
    mov bx, ax
    and bx, 0xFFF8
    test byte [es:bx+5], 0x08       ; code?
    jnz .pop                        ; ...a pair's code half: itself
    sub bx, 8                       ; the entry below is CODE over the SAME
    cmp bx, MEGA_LDT_FREE0 * 8      ; base: this is a pair's data half
    jb .popno
    test byte [es:bx+5], 0x08
    jz .popno
    call mega_ldttwin               ; (AX spent: DX is it still, and no
    mov ax, dx                      ;   deeper than the push it replaces)
    jne .popno
    sub ax, 8
.pop:
    pop es
    pop bx
.yes:
    clc
    ret
.popno:
    pop es
    pop bx
.no:
    stc
    ret

; DX:AX = linear (mx_rel, as KB from the pool base) or bytes (mx_tokb, as
; KB) -> AX; CF = 1 below the pool or 64MB or more. Clobbers DX
mx_rel:
    sub dx, MEGA_XPOOL >> 16
    jc mx_kb.out
mx_tokb:
    cmp dh, 0x04
    cmc
    jc mx_kb.out
mx_kb:                              ; ...and DX:AX bytes -> AX KB with no
                                    ; range test (kernel size pass 15). The
                                    ; `or` leaves CF = 0
    shr ax, 10
    shl dx, 6
    or ax, dx
.out:
    ret

; DX:AX = linear - a NAME: a token block's token, every other block's place
; (mx_istok, MC3) - CX = bytes, BL = the caller -> CF = 0 inside one of its
; blocks, and DX:AX = where those bytes are NOW (mx_tophys); CF = 1 not, and
; DX:AX kept. Clobbers nothing else
mx_chk:
    push cx
    push si
    push di
    push es
    MXT_ES                          ; (the tables' tail: ~40 clocks a call
    push ax                         ; on a 286, one a copy below 1MB)
    push dx
    mov di, ax
    and di, 0x03FF
    add di, cx
    add di, 1023
    shr di, 10
    call mx_rel
    jc .no
    add di, ax
    jc .no
    mov si, mx_tab
.scan:
    cmp [es:si+MX_OWN], bl
    jne .next
    cmp word [es:si+MX_KB], 0
    je .next
    xchg ax, cx                     ; (CX is free: DI holds the end)
    call mx_key                     ; AX = the KB it is named by
    xchg ax, cx                     ; ...into CX, AX back
    cmp cx, ax
    ja .next
    add cx, [es:si+MX_KB]
    cmp cx, di
    jae .found                      ; (CF = 0)
.next:
    add si, MX_BLKSZ                ; (UP, kern_mega size pass 3's one walk
    cmp si, mx_tab_end              ; that stays so for speed: the blocks
    jb .scan                        ; are taken from the bottom, and this
.no:                                ; stops at the first match)
    stc
.found:
    pop dx
    pop ax
    jc .out
    call mx_tophys                  ; (CF = 0 out)
.out:
    pop es
    pop di
    pop si
    pop cx
    ret

; mx_copy - ES:SI = the kernel's XMC_ block. out CF = 0 done; CF = 1 and AX
; = 2 not inside a block the caller owns / 3 bad length. Clobbers nothing
; else (the cell banked what it needs)
mx_copy:
    push bx
    push cx
    push dx
    push si
    push di
    mov cx, [es:si+XMC_LEN]
    mov ax, 3
    jcxz .fail
    test cl, 1
    jnz .fail
    cmp cx, 32768
    ja .fail
    mov ax, [es:si+XMC_EXT]
    mov dx, [es:si+XMC_EXT+2]
    mov bl, [es:si+XMC_INST]
    call mx_chk                     ; DX:AX = where the block's bytes are now:
    jc .notmine                     ; the extended end is a TOKEN (MC3)
    push dx
    push ax
    mov ax, [es:si+XMC_CONV]        ; the conventional end: below 1MB...
    mov dx, [es:si+XMC_CONV+2]
    cmp dx, 0x10
    jb .lowend
    mov bl, [es:si+XMC_INST]        ; ...or inside the caller's OWN memory
    or bl, 0x80                     ; above it: its region (OS88_HIGH)...
    call mx_chk
    jnc .lowend
    or bl, 0xA0                     ; ...or a claim (OS88_HIGHMEM), each a
    call mx_chk                     ; place: the kernel took it off the
    jnc .lowend                     ; caller's selector a moment ago
    pop ax
    pop ax
    mov ax, 3
    jmp short .fail
.notmine:
    mov ax, 2
    jmp short .fail
.lowend:
    pop di                          ; BX:DI = the extended end
    pop bx
    cmp byte [es:si+XMC_DIR], 0
    jne .in
    call mega_xsrcset               ; out: conventional -> extended
    mov [mega_xdst], di
    mov [mega_xdst+2], bx
    jmp short .go
.in:
    mov [mega_xsrc], di             ; in: extended -> conventional
    mov [mega_xsrc+2], bx
    mov [mega_xdst], ax
    mov [mega_xdst+2], dx
.go:
    call mx_lcopy                   ; (`.mega` too: the door's round trip
    jmp short .out                  ; through `.text` bought nothing; CF = 0)
.fail:
    stc
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; THE LDT ALLOCATOR (KERN-MEGA-PLAN 13.3 step 1). Entries MEGA_LDT_FREE0 to
; [mega_ldtn] - 1 (MEGA_LDT_BASE of them, plus one per 16KB of extended
; memory: mega_layoutf) are descriptors with ANY 24-bit base and limit, handed
; out and taken back by selector; the entries below are the GDT's own, the
; LDT's base being the GDT's (KERN-MEGA-MEMORY-PLAN MC7's step 6).
; An entry is free when its access byte is 0 (not present), which is how
; mega_enter leaves the whole range. Everything that READS a selector's base
; asks its descriptor (mega_selbase, mega_s2segc), and a code selector's data
; twin is + 8 only where mega_ldt2ds finds one (mega_cs2ds).
;
; KERN-MEGA-PLAN 13.4 is the decision about the memory behind them: a
; kernel-owned block above 1MB comes out of the SAME table as the XMEM cells'
; (mx_alloc, under MX_KOWN), so extended memory has one allocator, one
; first-fit walk and one free figure, and the Task Manager's XMS line counts
; what the kernel took.
; -----------------------------------------------------------------------------
MX_KOWN     equ 0xFE                ; mx_tab's owner for kern_mega's OWN blocks:
                                    ; not an instance, and not 0xFF - the cells'
                                    ; kernel-owned blocks, which a package's
                                    ; proc frees through mx_free
MX_KDRV     equ 0xFD                ; ...and for a DRIVER'S IMAGE (drv_hi_move):
                                    ; from the top like MX_KOWN's, but MOVED by
                                    ; the compactor, every holder of it naming
                                    ; its selector pair (KERN-MEGA-PLAN 14.37)

; mega_ldt_alloc - DX:AX = a 24-bit base, CX = the limit (bytes - 1), BL = the
; access byte (0x92 data, 0x9A code) -> CF = 0 and AX = the selector (TI = 1,
; RPL 0); CF = 1 and AX kept when every allocator entry is taken. Clobbers
; nothing else
mega_ldt_alloc:
    push di
    push es
    push word MEGA_SEL_LDTD
    pop es
    mov di, MEGA_LDT_FREE0 * 8
    pushf
    cli                             ; the scan and the claim are one step
.scan:
    cmp byte [es:di+5], 0
    je .got
    add di, 8
    cmp di, [ss:mega_ldte]
    jb .scan
    jmp short mega_ldt_alloc2.no
.got:                               ; (CF = 0: the `je`)
    mov [es:di+5], bl               ; present: the entry is taken...
    jmp short mega_ldt_alloc2.w     ; ...and the rest written there, one pass

; mega_ldt_alloc2 - a CODE/DATA PAIR over one block: DX:AX = the base, CX =
; the limit -> CF = 0 and AX = the code selector, readable, with its data
; twin at AX + 8 (the rule mega_cs2ds, mega_dsimg and mega_csdata apply to
; this range); CF = 1 and AX kept when no two adjacent entries are free.
; Clobbers nothing else
;
; ONE WRITER, mega_ldt_alloc's too (kern_mega size pass 3): the access bytes
; first, then `.w` writes limit, base and the 286's last word at DI and steps
; DI down 8 - twice from here (CF = 1 in: the data half, then the code
; half), once from mega_ldt_alloc (CF = 0 in). Both frames are the same
; three words, so the exit is shared too; no call is added, so neither
; routine's stack depth moved. Under `cli` nothing reads an entry half-made
mega_ldt_alloc2:
    push di
    push es
    push word MEGA_SEL_LDTD
    pop es
    mov di, MEGA_LDT_FREE0 * 8
    pushf
    cli
.scan:
    cmp byte [es:di+5], 0
    jne .next
    cmp byte [es:di+8+5], 0
    je .got
.next:
    add di, 8
    cmp di, [ss:mega_ldtl]
    jb .scan
.no:
    popf
    stc
    jmp short .out
.got:
    mov byte [es:di+5], 0x9A        ; code, readable
    mov byte [es:di+8+5], 0x92      ; ...and its data
    add di, 8
    stc                             ; (two passes: the data half first)
.w:
    mov [es:di], cx
    mov [es:di+2], ax
    mov [es:di+4], dl
    mov word [es:di+6], 0
    lea di, [di-8]                  ; (flags kept)
    cmc
    jnc .w
    popf
    lea ax, [di+8+4]                ; the (code) entry written last
    clc
.out:
    pop es
    pop di
    ret

; mega_ldt2ds - AX = a selector in the allocator's range -> CF = 0 and AX =
; its data twin (+ 8) when it is a pair's CODE half; CF = 1 otherwise.
; Clobbers nothing else
;
; A LONE code selector from mega_ldt_alloc (DESK.DRV's library above 1MB,
; mega_dklibf) is in this range too, and the entry after it is somebody
; else's or free: so the twin is taken only when it IS one - a present
; data entry over the same base. Without that, MEGATRAP's mega_tlog loaded
; the free entry after the library's selector into ES and faulted on every
; Sticky App's first callback (KERN-MEGA-PLAN 14.39, 14.46), and
; mega_hifreef would have freed a neighbour's entry with a lone selector
mega_ldt2ds:
    push bx
    push es
    mov bx, MEGA_SEL_LDTD
    mov es, bx
    mov bx, ax
    and bx, 0xFFF8
    test byte [es:bx+5], 0x08       ; the access byte's EXECUTABLE bit
    jz .no
    push es                         ; the last entry has no twin. LOW_SEG
    push word LOW_SEG               ;   by name, not SS: a trap taken on a
    pop es                          ;   program's own stack has SS = that
    cmp bx, [es:mega_ldtl]          ;   stack (SPEC.md 20.18.2)
    pop es
    jae .no
    push ax
    mov al, [es:bx+8+5]
    and al, 0xFE                    ; (the CPU sets the ACCESSED bit)
    cmp al, 0x92                    ; present, data, writable: alloc2's
    jne .lone
    call mega_ldttwin               ; ...over the same base
.lone:
    pop ax
    jne .no
    add ax, 8                       ; (CF = 0: a selector, no carry)
    jmp short .out
.no:
    stc
.out:
    pop es
    pop bx
    ret

; mega_ldttwin - ES:BX = a descriptor -> ZF = 1 the one after it (+ 8) is
; based at the same 24 bits (mega_ldt2ds's twin, mega_codesel's pair).
; Clobbers AX
mega_ldttwin:
    mov ax, [es:bx+2]               ; the low word...
    cmp ax, [es:bx+8+2]
    jne .o
    mov al, [es:bx+4]               ; ...and the third byte
    cmp al, [es:bx+8+4]
.o:
    ret

; mega_ldt_free - AX = a selector mega_ldt_alloc gave -> its entry is free;
; CF = 1 and nothing touched for any other selector. Clobbers nothing else.
; The caller makes sure no segment register still holds it
mega_ldt_free:
    push di
    push es
    test al, 4
    jz .no
    mov di, ax
    and di, 0xFFF8
    cmp di, MEGA_LDT_FREE0 * 8
    jb .no
    push word MEGA_SEL_LDTD
    pop es
    pushf
    cli
    push ax
    xor ax, ax
    mov [es:di], ax
    mov [es:di+2], ax
    mov [es:di+4], ax
    mov [es:di+6], ax
    pop ax
    popf
    push si                         ; ...and a WINDOW naming it is no longer
    push word MEGA_SEL_MXT          ; one: a block's free takes a bound
    pop es                          ; window in it (mega_cdfree, mx_dfree),
    mov si, mega_wtab               ; and its owner's end must not free the
.wt:                                ; entry again once it is somebody else's
    mov di, [es:si]
    xor di, ax
    and di, 0xFFF8
    jnz .wn
    mov word [es:si], 0
.wn:
    add si, 4
    cmp si, mega_wtab_end
    jb .wt
    pop si
    push bp                         ; THE CALLER'S ES MAY BE THIS SELECTOR -
    mov bp, sp                      ; a claim freed with ES still on it, which
    mov di, [bp+2]                  ; PiXEL's Blur and Sepia do: the pop below
    xor di, ax                      ; then loaded a free entry, #GP that
    and di, 0xFFFC                  ; mega_gpfix's .stale arm turned into the
    jnz .kept                       ; NULL selector, a trap a free. It gets
    mov [bp+2], di                  ; that NULL here instead (KERN-MEGA-PLAN
.kept:                              ; 14.46)
    pop bp
    clc
    jmp short .out
.no:
    stc
.out:
    pop es
    pop di
    ret

; mega_ldtfreenf - FAR: AX = the first of CX (1 and up) consecutive selectors
; mega_ldt_alloc gave -> every one free (mega_ldt_free). AX past the last, CX
; 0 out. A run's selectors, as mx_unsel frees a block's and
; mega_claimregrowf the ones a regrow cuts or leaves (kern_mega size pass 3:
; the three loops were one each)
mega_ldtfreenf:
    call mega_ldt_free
    add ax, 8
    loop mega_ldtfreenf
    retf


; mx_find - DX:AX = a block's linear base, BL = its owner, ES = the tables'
; tail -> SI = its mx_tab entry, CF = 0; CF = 1 there is none. Clobbers AX,
; CL, DX
mx_find:
    call mx_rel                     ; AX = its KB from the pool's base
    jc .o
    mov si, mx_tab_end - MX_BLKSZ
.l:
    cmp word [es:si+MX_KB], 0
    je .n
    cmp [es:si+MX_OFF], ax
    jne .n
    cmp [es:si+MX_OWN], bl
    je .o                           ; (CF = 0: equal)
.n:
    sub si, MX_BLKSZ
    jnz .l
    stc
.o:
    ret

; mega_hifreef - FAR: AX = a selector mega_claimkf gave, or a module pair's
; CODE half (mega_modhif) -> its block and its selectors are free. Clobbers
; nothing. (Every caller is far: its four-byte door went in kern_mega size
; pass 3.) mx_free's mx_unsel gives back the block's MX_SEL - a claim's
; selector, or its run - and a pair, whose MX_SEL is 0, is freed here, both
; halves. A claim's own selector is NOT freed again after mx_unsel has
; (SPEC.md 50.6.14): between the two another task could have been given
; that entry
mega_hifreef:
    push bx
    push cx
    push dx
    push ax                         ; (popped last: the caller's AX, which
    call mega_selbase               ;   mega_ldt_free keeps) DX:AX = the base
    mov bl, MX_KOWN
    call mx_free
    pop ax
    push ax
    call mega_ldt2ds                ; a pair's code half: its data too
    jc .one
    call mega_ldt_free
    pop ax
    push ax
    call mega_ldt_free              ; ...and the code half
.one:
    pop ax
    pop dx
    pop cx
    pop bx
    retf
; mega_ldt_alloc2f - mega_ldt_alloc2 for mega_claimf's pair (`.cold`)
mega_ldt_alloc2f:
    call mega_ldt_alloc2
    retf

; mega_modhif - FAR (mod_hi, `.cold`): a just-loaded module image ABOVE 1MB
; (KERN-MEGA-PLAN 13.5). AX = its conventional segment, CX = its claim's bytes
; (even, 2..65534) -> CF = 0 and AX = the CODE selector of a pair holding a
; copy of all of it, image and bss; CF = 1 and nothing taken. The pair is
; mega_claimf's MCL_CODE under the kernel's owner at the top rank (SPEC.md
; 50.6.14); the caller re-arms the slots and frees the conventional claim.
; The copy runs under sch_lock, which is what serializes mega_lincopy's two
; scratch descriptors (xmem.inc's note). Clobbers nothing else
mega_modhif:
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov bp, ax
    inc byte [sch_lock]             ; to the copy's end: the base is used
    mov ax, cx                      ; before any other task can move it
    dec ax                          ; (14.37). AX = the KB that hold it:
    shr ax, 10                      ; (bytes - 1) / 1024 + 1, CX being 2 at
    inc ax                          ; least (286: mod_hi is protected mode's)
    dec cx                          ; the pair's limit: the image exactly
    xor bx, bx                      ; (no tag: above every cache)
    mov dx, MX_KOWN << 8 | MCL_CODE
    call COLD_SEG:mega_claimf       ; DX = the pair's data half
    jc .out
    xchg ax, dx
    push ax
    call mega_selbase               ; DX:AX = its base
    call mega_xdstset
    mov ax, bp                      ; the source's base, off its
    call mega_selbase               ; DESCRIPTOR: a selector since KERN-MEGA-
                                    ; MEMORY-PLAN MC7.4 (an identity segment
                                    ; reads N x 16 there all the same)
    call mega_xsrcset
    inc cx                          ; (the bytes again)
    call mx_lcopy
    pop ax
    sub ax, 8                       ; the CODE half, which mod_hi holds (CF
                                    ; = 0: the data half is 12 or more)
.out:
    dec byte [sch_lock]             ; (dec leaves CF)
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    retf

; mega_modkeepf - FAR (mod_drop, mod_need's .held; `.cold`): AX = a module
; image's pool pair (either half: mod_drop hands the DATA one, .held the CODE
; one, and the two share one base), BX = its kept tag MEM_P_MOD
; + 2 x the id -> its mx_tab block becomes a purgeable kernel cache
; (MX_FPURGE, the tag in MX_AUX), which mx_shed takes back through
; mem_pg_forget's .mod arm; BX = 0 takes the mark off again (a re-adoption).
; CF = 0 done, CF = 1 no block of the kernel's at that base. Under IF = 0
; for the mark, so a shed (mx_shedf, which scans with IF = 0) sees the block
; and its tag together or not at all (SPEC.md 2.8.3.3). Clobbers nothing else
mega_modkeepf:
    push ax
    push cx
    push dx
    push si
    push es
    pushf
    cli
    call mega_selbase               ; DX:AX = the pair's base
    MXT_ES                          ; (the tables' tail)
    push bx
    mov bl, MX_KOWN
    call mx_find                    ; SI = its entry
    pop bx
    jc .out
    mov [es:si+MX_AUX], bx
    and byte [es:si+MX_FL], ~MX_FPURGE & 0xFF
    or bx, bx                       ; (CF = 0)
    jz .out
    or byte [es:si+MX_FL], MX_FPURGE
.out:
    pop ax                          ; the caller's flags: IF back, CF ours -
    rcr al, 1                       ; our CF into bit 7 and bit 0 out, then
    rol al, 1                       ; round again: bit 0 is our CF, bits 1-7
    push ax                         ; the caller's
    popf
    pop es
    pop si
    pop dx
    pop cx
    pop ax
    retf

; mega_modsayf - FAR (mod_hi): DS:SI = a module's NUL file name, AX = the code
; selector it now runs under -> `kern_mega: above 1MB: CTRL.DRV 00FF3800` on
; the debug port, the driver line's shape (mega_drvsayf), so a field run and
; an emulator both read where every module went (KERN-MEGA-PLAN 14.47).
; Every register kept. MEGA_E9 only: the harness reads MODR_SEG's base instead
%ifdef MEGA_E9
mega_modsayf:
    push ax
    push dx
    push si
    push si
    mov si, mega_mdrv
    call mm_puts
    pop si
.n:
    mov dl, [si]
    or dl, dl
    jz .e
    xchg ax, dx
    call mm_putc
    xchg ax, dx
    inc si
    jmp short .n
.e:
    call mega_selbase               ; DX:AX = the pair's base
    xchg ax, dx
    push ax
    mov al, ' '
    call mm_putc
    pop ax
    call mm_hex4
    xchg ax, dx
    call mm_hex4
    mov al, 10
    call mm_putc
    pop si
    pop dx
    pop ax
    retf
%endif

; mega_xmwalk - osapi_xmem_walk's body (kernel.asm): ES:DI = CX records of 6
; bytes -> AX = records written, CF = 0: the pool's live blocks, {KB offset,
; KB, owner, class}, read with IF = 0 so no record is torn. Every other
; register kept.
;
; TWO ADDITIONS FOR THE TASK MANAGER (KERN-MEGA-PLAN 14.70.2), both inert for
; a caller that asks neither. A DRIVER's block - its image (MX_KDRV) or a
; claim of its (0C0h | row) - carries the driver's DRVC_* class in the byte
; that was always 0 (mega_xmcls), so a list can say WHICH driver holds what.
; And BX = XMW_FIXED puts the fixed areas ABOVE the pool in front of the
; blocks as records of their own: the GDT, the LDT and IDT, and `.cold` with
; `.mega`, from where mega_layoutf put them at the top of extended memory
; (KERN-MEGA-MEMORY-PLAN MC2). The HMA is not among them since MC2: it is the
; pool's own first 64KB, and since MC4 ordinary pool, so what stands there is
; listed as the blocks it is. There is no padding any more to name.
;
; AND BX = XMW_LONG (KERN-MEGA-PLAN 14.92) is XMW_FIXED with every record
; EIGHT bytes: the six, then the block's whole purge TAG for a kernel cache
; (MX_AUX of an MX_FPURGE block, whose low byte the class byte never carried -
; the window slot a raise cache serves), 0 for every other record. That low
; byte is how a caller tells ITS OWN cache from anybody else's: the Task
; Manager's quiet page repainted after every drop of its own pool cache
; without it (SPEC.md 28.8.1's loop, one layer down). A caller that does not
; ask gets the six-byte records it always did
mega_xmwalkf:                       ; FAR: kernel.asm's OSAPI_XMEM_WALK is its
    push cx                         ; one caller (vsp1 k-mega: the door, -4)
    push dx
    push si
    push di
    xor dx, dx                      ; DX = records written
    cmp bx, XMW_LONG                ; (LONG records name the fixed areas too)
    je .fx
    cmp bx, XMW_FIXED
    jne .pool
.fx:                                ; THE FIXED AREAS ABOVE THE POOL, from
    cmp word [mega_tbllin+2], 0x10  ; where mega_layoutf put them (MC2): the
    jb .fxc                         ; tables only when they are above 1MB
    mov si, [mega_fixkb]            ; (mega_tlowf's are conventional), the
    mov ax, [mega_tblkb]            ; HMA not here - it is the pool's own
    or ah, XMW_GDT                  ; first block - and no padding, there
    call .rec                       ; being none. ONE record: the LDT sits on
                                    ; the GDT since MC7's step 6
.fxc:
    cmp byte [mega_codehi], 0
    je .pool
    mov si, [mega_fixkb]
    add si, [mega_tblkb]
    mov ax, (XMW_KCODE << 8) | MEGA_CODE_KB
    call .rec
.pool:
    push bp
    mov bp, es                      ; BP = the caller's buffer, ES the
    MXT_ES                          ; tables' tail (.put writes the one,
    mov si, mx_tab                  ; the walk reads the other)
    pushf
    cli
.l:
    jcxz .done
    cmp word [es:si+MX_KB], 0
    je .n
    mov ax, [es:si+MX_OFF]
    call .put
    mov ax, [es:si+MX_KB]
    call .put
    mov al, [es:si+MX_OWN]
    call mega_xmcls                 ; AH = a driver's class, else 0
    call .put
    cmp ah, MEM_PG_MIN              ; ...a purge level only for a kernel
    mov ax, 0                       ; CACHE (mega_xmcls), whose tag is MX_AUX
    jb .t                           ; (mega_claimkf): AX = the tag, else 0
    mov ax, [es:si+MX_AUX]
.t:
    cmp bx, XMW_LONG                ; (.tag's test, writing through .put)
    jne .t2
    call .put
.t2:
    inc dx
    dec cx
.n:
    add si, MX_BLKSZ
    cmp si, mx_tab_end
    jb .l
.done:
    popf
    mov es, bp
    pop bp
.out:
    xchg ax, dx
    pop di
    pop si
    pop dx
    pop cx
    clc
    retf

.rec:                               ; ES:DI = one fixed record: SI = its
    jcxz .rx                        ; KB from 1MB, AL its KB, AH its owner
    xchg ax, si                     ; (SI is spent)
    stosw
    xchg ax, si
    stosb                           ; the KB...
    mov al, 0
    stosb
    xchg al, ah                     ; ...and the owner, each a word
    stosw
    xor ax, ax                      ; ...and no tag
    call .tag
    inc dx
    dec cx
.rx:
    ret

.tag:                               ; AX = the record's tag: written when BX
    cmp bx, XMW_LONG                ; asked for LONG records
    jne .tx
    stosw
.tx:
    ret

.put:                               ; AX to the caller's buffer at ES = BP
    push es
    mov es, bp
    stosw
    pop es
    ret

; mega_xmcls - AL = the owner of the mx_tab entry at ES:SI (the tables'
; tail) -> AH = the
; DRVC_* class of the driver that holds it, or 0: 0C0h | row names its
; drv_tab row outright; MX_KDRV is the image whose pair (drv_hi_move) is
; based where the block is, found by asking each row above 1MB for its
; DATA selector's base (mega_selbase, mx_rel). A driver loaded outside drv_tab
; (the screen saver, the Customize window's palette) answers 0. Keeps AL and
; everything else
mega_xmcls:
    push bx
    mov ah, 0
    cmp al, MX_KOWN                 ; A KERNEL CACHE says its purge level
    jne .ncache                     ; (KERN-MEGA-MEMORY-PLAN MC1), the byte
    test byte [es:si+MX_FL], MX_FPURGE ; that is 0 for every other kernel
    jz .ncache                      ; block
    mov ah, [es:si+MX_AUX+1]
.ncache:
    mov bl, al
    and bl, 0xE0
    cmp bl, 0xC0
    jne .img
    mov bl, al
    and bx, 0x1F
    cmp bx, DRV_MAX
    jae .o
    shl bx, 4                       ; DRVR_SIZE = 16
    mov ah, [bx+drv_tab+DRVR_CLASS]
    jmp short .o
.img:
    cmp al, MX_KDRV
    jne .o
    push cx
    push dx
    push ax
    mov bx, drv_tab
.r:
    mov ax, [bx+DRVR_SEG]
    test al, 4                      ; an LDT selector: a row above 1MB
    jz .rn
    call mega_selbase               ; DX:AX = its base (CL spent)
    jc .rn
    call mx_rel                     ; AX = KB from the pool's base
    jc .rn
    cmp ax, [es:si+MX_OFF]
    je .rf
.rn:
    add bx, DRVR_SIZE
    cmp bx, drv_tab + DRV_MAX * DRVR_SIZE
    jb .r
    pop ax
    jmp short .rx
.rf:
    pop ax
    mov ah, [bx+DRVR_CLASS]
.rx:
    pop dx
    pop cx
.o:
    pop bx
    ret

; THE FIXED AREAS' WALK OWNERS (OSAPI_XMEM_WALK, BX = XMW_FIXED): kern_mega's
; records, from mega_layoutf's variables (KERN-MEGA-MEMORY-PLAN MC2) - the
; tables and the code above the pool, and the HMA's as the pool's own first
; block. (kernel.asm checks DRVR_SIZE for mega_xmcls, once driver.inc has
; defined it)
XMW_FIXED   equ 0x4658              ; MIRRORED in apps/os88api.inc
XMW_LONG    equ 0x4C58              ; ...and LONG records (KERN-MEGA-PLAN 14.92)
XMW_HMA     equ 0xF0
XMW_GDT     equ 0xF1
XMW_LDT     equ 0xF2
XMW_KCODE   equ 0xF3
XMW_PAD     equ 0xF4                ; (none since MC2: kept for the SDK)

; mega_slotof - ES = a package's segment (its DS, as the X stub stamped it):
; BL = its instance slot, CF = 0; CF = 1 it is no package's. The region being
; loaded is [ld_base]'s, whose record is [ld_rec] (the entry proc claims before
; step 9 publishes it). Clobbers nothing else
mega_slotof:
    push ax
    push di
    mov ax, es
    mov di, [ld_rec]
    cmp ax, [ld_base]
    jne .scan
    or di, di
    jnz .slot
.scan:
    mov di, inst_tab
.l:
    cmp byte [di+I_STATE], 0
    je .n
    test byte [di+I_KIND], KIND_PKG
    jz .n
    cmp [di+I_SPTR], ax
    je .slot
.n:
    add di, I_RECSZ
    cmp di, inst_tab + INST_MAX * I_RECSZ
    jb .l
    stc
    jmp short .o
.slot:
    mov ax, di
    sub ax, inst_tab
    shr ax, 5                       ; I_RECSZ = 32 (ld_slot's shift, which
    mov bl, al                      ; hiber.inc asserts): CF = 0, bit 4 of a
                                    ; multiple of 32 the last shifted out
.o:
    pop di
    pop ax
    ret

; mega_ownerof - ES = a caller -> BL = the pool owner its claims above 1MB
; are made under, CF = 0: 0A0h | slot for a package whose header says
; OS88_HIGHMEM, 0C0h | row for a driver whose says OS88_DRV_HICLAIM (KERN-
; MEGA-PLAN items 81, 83); CF = 1 neither. Clobbers nothing else. FAR
; (every caller far-calls it: vsp1 k-mega, the door went, -2 net)
mega_ownerf:
    call mega_slotof
    jc .drv
    test byte [es:LD_H_CLASS], 0x40 ; OS88_HIGHMEM: read only once ES is
    jz .no                          ; known to be a package's
    or bl, 0xA0
    retf
.drv:
    push ax
    push bx
    mov bx, es
    call COLD_SEG:drv_row_ixf       ; AL = the row ES is the image of
    pop bx
    jc .dno
    test byte [es:0x0F], 0x40       ; DRV_H_DSV's OS88_DRV_HICLAIM
    jz .dno
    or al, 0xC0
    mov bl, al
    pop ax
    clc
    retf
.dno:
    pop ax
.no:
    stc
    retf

; mx_relallf - mx_relall for a FAR caller (drv_release): AL = the owner byte
section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
mx_relallf:
    cmp word [xm_kb], 0             ; no pool - real mode, or none above 1MB:
    je .r                           ; nothing of the owner's is there, and
    call MEGA_SEL_CODE:mx_relallm   ; `.mega` is not reachable from real mode
.r:
    retf

; THE CLAIM FAMILY IS .cold (a size pass for kern_mega's one 64KB segment):
; every entry is far and reached from .cold, and its .text helpers through
; their four-byte far doors
section .cold
; -----------------------------------------------------------------------------
; mega_gateb - FAR, from kmain_o, its last call (B3CALL): the half of the
; switch's gate that has NO SIDE EFFECT a refusal would have to undo, asked
; IN `.boot3` (the boot blob until BOOT3-PLAN wave 1), which mem_unblob gives
; back - whether the CPU is a 286,
; and where the tables go (mega_layoutf, a pure function of the BIOS's
; answer) - with the tables aimed when they go above 1MB, which is stores to
; words only real mode never reads. The answer is left in [mega_gwhy] for
; mega_enterf: 0 go on, the tables aimed above 1MB; 1 go on, the tables to
; be CLAIMED in conventional memory; else the refusal's toast line. Every
; check with an effect - the task test, A20 opened and proved, the low
; tables' claim - and the refusal itself (the toast, `.mega`'s rung to the
; heap) are mega_enterf's, at the switch's own moment and in the order
; mega_gatef had them, so the user sees what they saw (kern_mega size pass
; 2, docs/plans/completed/msp2/bootonce.md). Reached on an 8088 too, so 8086
; code up to the tier test. Clobbers AX DX (kmain_o's last call: all dead)
; -----------------------------------------------------------------------------
section .lowbss                 ; (SS-addressed: not the 64KB window's)
mega_gwhy   resw 1                  ; mega_gateb's verdict: 0 or 1 go on, else
                                    ; the refusal's line
B3SECT
mega_gateb:
    cmp byte [cpu_tier], CPU_286
    mov dx, mega_t86                ; (MOV keeps the flags)
    jb mega_gwset                   ; an 8088 or 8086: no protected mode at all

    call COLD_SEG:mega_layoutf      ; the tables at the TOP of extended
    mov dx, 1                       ; memory (KERN-MEGA-MEMORY-PLAN MC2) - or
    jc mega_gwset                   ; 1: in conventional memory, which
                                    ; mega_enterf claims (MOV keeps the flags)
    mov ax, [mega_tbllin]
    mov dx, [mega_tbllin+2]
    call COLD_SEG:mega_tset         ; every word the switch reads aimed there
    xor dx, dx                      ; GO ON
mega_gwset:
    mov [ss:mega_gwhy], dx
    retf
section .cold

; mega_mdesc - DX:AX = a 24-bit base -> MEGA_SEL_CODE, `.mega`'s CODE
; descriptor, there, its limit `.mega`'s own last byte, and MEGA_SEL_PSCR at
; the scratch past it. Clobbers nothing
mega_mdesc:
    push bx
    mov bx, MEGA_SEL_CODE
    call KERNEL_SEG:mega_xdescf
    push es
    push di
    push word MEGA_SEL_WIN
    pop es
    mov di, MEGA_SEL_CODE
    mov word [es:di], MEGA_ALL - 1  ; (the init tail too: megainit.inc)
    mov byte [es:di+5], 0x9A        ; present, ring 0, code, readable
    pop di
    pop es
    push ax                         ; ...and the park's scratch, past its end
    push dx
    add ax, MEGA_SCR_OFF
    adc dx, 0
    mov bx, MEGA_SEL_PSCR
    call KERNEL_SEG:mega_xdescf
    pop dx
    pop ax
    pop bx
    ret

; mega_hilin - DX:AX = `.mega`'s linear base above 1MB: `.cold`'s, at its
; rung's distance, as in the ladder (MEGA_HI_LIN until KERN-MEGA-MEMORY-PLAN
; MC2 made the fixed area move with the machine). Clobbers nothing else
mega_hilin:
    mov ax, [mega_coldlin]
    mov dx, [mega_coldlin+2]
    add ax, (COLD_PARA * 16) & 0xFFFF
    adc dx, (COLD_PARA * 16) >> 16
    ret

; -----------------------------------------------------------------------------
; mega_coldupf - FAR, from mega_enterf (COLDCALL, protected mode): `.cold`
; and `.mega` above 1MB, and their rungs to the heap. In protected mode with
; the real tables loaded and interrupts and NMI off, `.cold` still where the
; boot put it and its GDT entry the identity. Nothing moves when the machine
; has too little extended memory for it - and `.mega` then runs from its own
; rung, which stays: MEGA_SEL_CODE is written either way, and BEFORE
; anything can far-call it (KERN-MEGA-SEGMENTS-PLAN 3.3). No flag says which
; (none was ever read: [mega_coldhi] is the record).
;
; IT RUNS IN THE `.cold` IT COPIES, which is sound for three reasons that are
; the whole argument (kern_mega size pass 1 moved it out of `.text`): the copy
; is a snapshot of bytes nothing writes until this returns; re-basing COLD_SEG
; changes no CS already loaded - the processor keeps the old base until a far
; transfer reloads CS - so the instructions after it still come off the old
; rung, which is not heap until [mem_base] says so and nothing claims before
; this returns; and every far transfer after it (mega_vbaimf's call and retf,
; this routine's own retf to the door) lands at the SAME offset of an
; identical copy
; -----------------------------------------------------------------------------
mega_coldupf:
    mov ax, (MEGA_RAM << 4) & 0xFFFF ; `.mega` where the boot put it...
    mov dx, MEGA_RAM >> 12
    call mega_mdesc
    cmp byte [mega_codehi], 0       ; mega_layoutf: no room at the top
    je mega_rung.ret
    mov word [mega_xsrc], (COLD_RAM << 4) & 0xFFFF
    mov word [mega_xsrc+2], COLD_RAM >> 12
    mov ax, [mega_coldlin]
    mov dx, [mega_coldlin+2]
    mov [mega_xdst], ax
    mov [mega_xdst+2], dx
    mov cx, (COLD_SIZE + 1) & 0xFFFE
    call MEGA_SEL_CODE:mx_lcopyf
    mov word [mega_xsrc], (MEGA_RAM << 4) & 0xFFFF ; ...and `.mega`, a copy of
    mov word [mega_xsrc+2], MEGA_RAM >> 12 ; its own: the two can pass 64KB
    call mega_hilin                 ; DX:AX = where it goes
    mov [mega_xdst], ax
    mov [mega_xdst+2], dx
    mov cx, (MEGA_ALL + 1) & 0xFFFE ; (the init tail too: megainit.inc)
    call MEGA_SEL_CODE:mx_lcopyf
    call mega_hilin                 ; ...whose descriptor follows it up
    call mega_mdesc                 ; (keeps DX:AX: [mega_coldlin] plus
                                    ; COLD_PARA x 16, mega_hilin's sum)
    ; --- the descriptor: COLD_SEG:COLD_VSTART is the copy's first byte -----
    sub ax, (COLD_PARA * 16 + COLD_VSTART) & 0xFFFF ; [mega_coldlin] less
    sbb dx, (COLD_PARA * 16 + COLD_VSTART) >> 16    ; COLD_VSTART
    push es
    push word MEGA_SEL_WIN
    pop es
    mov di, COLD_SEG & 0xFFF8
    mov [es:di+2], ax
    mov [es:di+4], dl
    pop es
    mov byte [mega_coldhi], 1
    mov ax, COLD_RAM                ; ...and the rung to the heap, falling in

; mega_rung - FAR (and jumped to by mega_enterf's refusal, whose retf it is):
; AX = the paragraph of a rung that is dead (`.cold`'s or `.mega`'s) -> the
; planar decoder's buffers to its bottom and the heap floor onto them:
; [rom_vgabw] is both (mem_floor_ax, ROM-PLAN 3.4.2). Clobbers AX
mega_rung:
    COLDCALL mega_vbaimf
%if VGABUF_PARA
    test byte [vid_avail], VID_A_VGA
    jz .floor
    add ax, VGABUF_PARA
.floor:
%endif
    mov [mem_base], ax
.ret:
    retf


section .text                   ; REAL MODE ONLY, and called from both the
                                ; switch's door (.cold, low then) and the real-
                                ; mode bracket's way back (fsx_rland, SPEC.md
                                ; 53.2.3), which has no `.cold` to reach
; -----------------------------------------------------------------------------
; mega_a20 - open the A20 line and prove it (CF = 1 it will not open)
; Port 92h first, which every AT-class chipset since the PS/2 has; then the
; 8042's output port, which every AT has. The proof is the only thing that
; counts: 0000:0500 and FFFF:0510 are the same byte with the gate shut.
; -----------------------------------------------------------------------------
mega_a20:
    call mega_a20t
    jnc mega_a20s.o                 ; already open: do not poke a working line
    pushf                           ; --- the FAST gate, port 92h -----------
    cli
    in al, 0x92
    test al, 2                      ; set (an absent port reads FFh) and the
    jnz .nofast                     ; line still shut: not the gate here
    or al, 2
    and al, 0xFE                    ; bit 0 is a RESET
    out 0x92, al
.nofast:
    popf
    call mega_a20s
    jnc mega_a20s.o
    pushf                           ; --- the 8042, in ONE window: between D1h
    cli                             ; and DFh the next byte written to 60h is
    call mega_kbw                   ; its output port, and a keyboard ISR's
    jnz .kbx                        ; own traffic there can reset the CPU
    mov al, 0xD1
    out 0x64, al
    call mega_kbw
    jnz .kbx
    mov al, 0xDF                    ; A20 on, reset line high
    out 0x60, al
    call mega_kbw
.kbx:
    popf                            ; ...and the controller acknowledges long
                                    ; before the line moves, hence the settle
                                    ; (falling into it: its `ret` is ours)
mega_a20s:                          ; SETTLE: up to 512 probes for a gate to
    mov cx, 512                     ; take (XMEM.DRV's XM_A20_SETTLE, whose
.p:                                 ; sequence this is - the first version
    call mega_a20t                  ; here probed once, and on the Victory 286
    jnc .o                          ; that read SHUT: "real mode: A20 will
    loop .p                         ; not open")
.o:
    ret
mega_kbw:
    xor cx, cx
.w:
    in al, 0x64
    test al, 2
    loopnz .w
    ret
mega_a20t:                          ; CF = 1 the gate is SHUT, AX spent. Complement
    push ds                         ; the word at FFFF:0510 and see whether
    push es                         ; 0000:0500 moved, then complement it back
    push bx                         ; (whichever word it landed on), inside
    pushf                           ; one cli: an ISR touching low memory in
    cli                             ; between would make the probe lie
    xor ax, ax
    mov es, ax
    dec ax
    mov ds, ax
    mov bx, [es:0x0500]
    not word [0x0510]
    mov ax, [es:0x0500]
    not word [0x0510]
    popf
    sub ax, bx                      ; equal: the flip went a megabyte up -
    neg ax                          ; and NEG sets CF exactly when it was not
    pop bx                          ; (AX spent: every caller's is, A20
    pop es                          ; shut or open)
    pop ds
    ret
mega_a20f:                          ; (the door's far entry, from mega_gateb
    call mega_a20                   ; and mega_enterf)
    retf
section .cold

; -----------------------------------------------------------------------------
; mega_tset - FAR, from mega_gateb in `.boot3` and mega_enterf (it was
; near, from the gate and mega_tlowf, both `.cold`'s): DX:AX = where the tables' block goes
; ([mega_tblkb]: the GDT at DX:AX and the LDT on top of it, the IDT
; [mega_ldtend] in) -> every word the switch and the kernel read a table's
; place from aimed there: the bootstrap's window, GDTR, IDTR, [mega_tbllin],
; [mega_ldtlin], the LDT's and the IDT's descriptors (the DOS park's IDT
; line is [mega_ldtend] + 100h, megados.inc). Real mode. Clobbers nothing. Still `.cold` and not the
; blob's, whose ceiling it would reach (docs/plans/completed/msp2/bootonce.md)
; -----------------------------------------------------------------------------
mega_tset:
    push ax
    push dx
    mov [mega_tbllin], ax
    mov [mega_tbllin+2], dx
    mov [mega_bwin+2], ax           ; the GDT
    mov [mega_bwin+4], dl
    mov [mega_gdtr+2], ax
    mov [mega_gdtr+4], dx
    mov [mega_ldtlin], ax           ; the LDT: the same base
    mov [mega_ldtlin+2], dx
    mov [mega_ldtd+2], ax
    mov [mega_ldtd+4], dl
    push ax
    mov ax, [mega_ldtend]
    mov [ss:mega_ldte], ax          ; ...the scans' end, where any DS reads it
    sub ax, 8                       ; - HERE and not in mega_layoutf, whose
    mov [ss:mega_ldtl], ax          ; boot-time caller (mega_wrprobe) runs on
    add ax, 7                       ; the loader's stack, not LOW_SEG
    mov [mega_ldtd], ax             ; ...its limit, the allocator's last byte
    pop ax
    add ax, [mega_ldtend]           ; the IDT, past the LDT's last entry
    adc dx, 0
    mov [mega_idtr+2], ax
    mov [mega_idtr+4], dx
    mov [mega_idtd+2], ax
    mov [mega_idtd+4], dl
    pop dx
    pop ax
    retf

; -----------------------------------------------------------------------------
; mega_layoutf - FAR, real or protected mode: WHERE kern_mega's fixed area
; goes above 1MB (KERN-MEGA-MEMORY-PLAN MC2) - from the TOP of extended
; memory down: `.cold`, `.mega` and the park's scratch at the very top
; (MEGA_CODE_KB), the tables' block (MEGA_TBL_KB) under them, and the pool
; from 1MB up to there, the HMA its first 64KB. So free memory is one run that
; ends at 1MB and the HMA is the last of it a claim reaches.
;
; A PURE FUNCTION OF [mega_extkb]: every boot of one machine computes the same
; places, which is what lets the NEXT boot read a park's anchor in GDT entry 0
; (mega_wrprobe, before anything is switched) and a resume find the tables
; where its image had them.
;
; out: [mega_codehi] 1 when the code fits too (then [mega_coldlin] its base);
;      CF = 0 the tables fit: [mega_tbllin] their base, [mega_fixkb] the KB
;      from 1MB to it, the pool's extent; CF = 1 they do not - mega_tlowf's
;      case - and [mega_fixkb] is all of extended memory. Clobbers nothing
; -----------------------------------------------------------------------------
MEGA_CODE_KB equ (COLD_PARA * 16 + MEGA_SCR_OFF + MPS_SIZE + 1023) / 1024
mega_layoutf:
    push ax
    push dx
    mov byte [mega_codehi], 0
    mov ax, [mega_extkb]
    cmp ax, 15360                   ; the 8237 and a 286 both stop at 16MB
    jbe .e
    mov ax, 15360
.e:
    mov [mega_fixkb], ax
    push ax                         ; THE TABLES' SIZE, off the same KB: the
    shr ax, 4                       ; GDT, MEGA_LDT_BASE allocator entries and
    add ax, MEGA_LDT_FREE0 + MEGA_LDT_BASE + 7 ; one per 16KB of extended
    and ax, ~7                      ; memory, in whole 64-byte lines (the
    mov [mega_ldtn], ax             ; DOS park sums lines), then the IDT
    shl ax, 3
    mov [mega_ldtend], ax
    add ax, MEGA_TBL_TAIL + 1023      ; (and the tail, past the IDT)
    shr ax, 10
    mov [mega_tblkb], ax
    pop ax
    mov dx, [mega_tblkb]
    add dx, MEGA_HMA_KB + MEGA_CODE_KB
    cmp ax, dx
    jb .nocode
    sub ax, MEGA_CODE_KB            ; the code at the very top...
    mov byte [mega_codehi], 1
    push ax
    call .lin
    mov [mega_coldlin], ax
    mov [mega_coldlin+2], dx
    pop ax
    jmp short .tbl
.nocode:
    mov dx, [mega_tblkb]
    add dx, MEGA_HMA_KB
    cmp ax, dx
    jb .no
.tbl:
    sub ax, [mega_tblkb]            ; ...the tables under it...
    mov [mega_fixkb], ax            ; ...and the pool under them
    call .lin
    mov [mega_tbllin], ax
    mov [mega_tbllin+2], dx
    clc
    jmp short .out
.no:
    stc
.out:
    pop dx
    pop ax
    retf
.lin:                               ; AX = KB from 1MB -> DX:AX = its linear
    call mega_kbc                   ; (a 286's: the CPU test is behind us,
    add dx, 0x10                    ; and this routine shifts by immediates
    ret                             ; already)

; -----------------------------------------------------------------------------
; mx_compactf - FAR (OSAPI_MEM_REGROW's .hpack): PACK THE POOL'S MOVABLE BLOCKS
; DOWN (KERN-MEGA-PLAN 14.1 answer 12, 14.15), so the free KB they were
; splitting become one run. The blocks are taken in ascending order of where
; they are; a cursor follows them, a PINNED block raises it past itself, and
; a MOVABLE one slides down to it - always into free space, every block below
; having been placed already. What moves is what nothing names by ADDRESS,
; OF ANY SIZE (KERN-MEGA-PLAN 14.37) - which since KERN-MEGA-MEMORY-PLAN MC3
; is every block but the HMA and an MX_FPIN one (mx_canmove): OSAPI_XMEM_ALLOC
; blocks are named by a token the cells translate, and the kernel's own by
; selector. mx_alloc packs UP (mx_packupf) since MC3; this is .hpack's, which
; wants the free KB directly above one claim. A block MOVES WITH NO RELOCATION PROC: its selectors are
; stable and only their descriptors' bases change - every present LDT
; descriptor whose base is inside it is rebased - and a segment register that
; holds one picks the new base up at its next load. Every holder outside this
; call is a pushed register (a suspended task's frame, a cell's push ds, an
; interrupted ISR's) and reloads on its pop; inside it, ES is reloaded at the
; end. It runs inside mx_alloc, under [sch_lock], so no OTHER TASK runs
; until it is done; an ISR does, and sees no half-moved 64KB: mx_cpmove.
; DS = KDATA. Clobbers nothing
; -----------------------------------------------------------------------------
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mx_compactf:
    pusha
    push es
    MXT_ES                          ; (the tables' tail: mx_cpmove keeps it)
    xor bp, bp                      ; BP = the cursor, KB from the pool base
    xor bx, bx                      ; BX = the least offset still to visit
.next:
    mov si, mx_tab_end - MX_BLKSZ
    xor di, di                      ; DI = the next block, CX its offset
    mov cx, 0xFFFF
.scan:
    cmp word [es:si+MX_KB], 0
    je .sn
    mov ax, [es:si+MX_OFF]
    cmp ax, bx
    jb .sn
    cmp ax, cx
    jae .sn
    mov cx, ax
    mov di, si
.sn:
    sub si, MX_BLKSZ
    jnz .scan
    or di, di
    jz .done
    mov bx, cx                      ; the next visit is past this block
    inc bx
    call mx_canmove                 ; OF ANY SIZE (14.37)
    je .mov
.pin:
    mov ax, cx
    add ax, [es:di+MX_KB]
    cmp ax, bp
    jbe .next
    mov bp, ax
    jmp short .next
.mov:
    call mx_dmafit                  ; (a DMA door's head kept page-safe)
    cmp cx, bp
    je .stay
    push bx
    call mx_cpmove                  ; DI's block from CX to BP
    pop bx
.stay:
    add bp, [es:di+MX_KB]
    jmp short .next
.done:
    pop es                          ; reloaded: a moved block's selector in ES
    popa                            ; reads the NEW base from here on
    retf

; mx_cpmove - DI = an mx_tab entry, CX = where it is (KB from the pool base),
; BP = where it goes, below or above it and overlapping it or not: a rise
; takes the pieces and their chunks from the TOP down and copies each from its
; end (KERN-MEGA-PLAN 14.49), so either way a copy only ever overwrites bytes
; of pieces already moved, or of the one it is. Its bytes are copied and every descriptor over them rebased, and
; MX_OFF = BP after (KERN-MEGA-PLAN 14.15, 14.37). A PIECE AT A TIME, 64KB
; or less where it can be: each piece's copy and the rebase of every LDT
; descriptor whose base is in it are one step with interrupts off, and
; interrupts are ON between pieces - so a block of megabytes is never seconds
; of a deaf machine, and an ISR reading or writing it through any of its
; selectors finds each piece whole, either still at the old place (where
; nothing has written yet: a copy only ever overwrites bytes of pieces already
; moved, or of this one) or at the new. mx_pcut cuts the pieces where no
; descriptor runs across (KERN-MEGA-PLAN 14.48): every 64KB for a run, a pair
; or a claim's selector, a part at a time for a re-homed carve, and as few
; pieces as it must past 64KB when descriptors overlap - a block of 64KB or
; less is one step, as it always was. In 512-byte units, the parts' own
; grid (SPEC.md 20.12.2), so two parts sharing a KB still cut between them.
; THE ONE BLOCK WHOSE CUTS ARE ALL CROSSED is an MX_FH32 claim (the Video
; Player's ring, 14.41), and a package's is cut every 64KB anyway, with its
; windows half-moved between pieces and FSXF_RATE's hook - the only code that
; could read them - held off until the last piece (mx_cpflags says why that is
; all of it). mega_slidec's GDT scratch is
; rebased at the end: only a TASK loads it, and no other task runs under the
; [sch_lock] mx_alloc holds. ES = the tables' tail in AND out (the pieces'
; rebase spends it between). Clobbers AX BX CX DX SI
MX_CPRISE   equ 1                   ; mx_cpmove's [bp+4]: the block goes UP -
                                    ; pieces and chunks from the top down,
                                    ; each copied from its end (KERN-MEGA-PLAN
                                    ; 14.49), so a destination above an
                                    ; overlapping source reads nothing it has
                                    ; written
%if MX_CPRISE != 1
  %error "mx_cpflags (rcl) and mx_cpmove (shr) take MX_CPRISE as bit 0"
%endif
MX_CPHOLD   equ 2                   ; ...a package's MX_FH32 claim, whose odd
                                    ; windows cross every cut: cut every 64KB
                                    ; anyway, with FSXF_RATE's hook held off
                                    ; for the whole move (mx_cpflags)
mx_cpmove:
    push di                         ; [bp+16] the entry
    push bp                         ; [bp+14] where it goes
    mov ax, cx
    sub ax, bp                      ; the drop in KB: negative is a rise
    mov dx, ax
    shl ax, 10
    sar dx, 6                       ; DX:AX = the drop in bytes, signed
    push dx                         ; [bp+12]
    push ax                         ; [bp+10]
    mov ax, cx
    call mx_kblin
    push dx                         ; [bp+8] the old base, 24 bits
    push ax                         ; [bp+6]
    call mx_cpflags
    push ax                         ; [bp+4] MX_CPRISE | MX_CPHOLD
    test al, MX_CPHOLD
    jz .h0
    inc byte [sch_rbusy]            ; the hook HELD: sch_rhook skips while
.h0:                                ; this is up, its periods owed in
                                    ; [sch_rpend] for the call after
    mov ax, [es:di+MX_KB]
    shl ax, 1
    push ax                         ; [bp+2] its size in 512-BYTE UNITS (a
                                    ; part of a re-homed carve starts on
                                    ; one, SPEC.md 20.12.2; 14.48)
    push ax                         ; [bp+0] this piece's units (mx_pcut's)
    mov bp, sp
    xor bx, bx                      ; BX = the piece's first unit in the block
    test byte [bp+4], MX_CPRISE
    jz .piece
    mov bx, [bp+2]                  ; (a rise: BX = the first piece's END)
.piece:
    test byte [bp+4], MX_CPRISE
    jnz .rcut
    call mx_pcut                    ; [bp+0] = where no descriptor is cut
    jmp short .cut
.rcut:
    call mx_pcutr                   ; ...the same, cut below its end
    sub bx, [bp+0]                  ; BX = its first unit
.cut:
%ifdef MEGA_TRAPLOG
    inc byte [bp+5]                 ; (MEGATRAP=1: the pieces, for the M line)
%endif
    pushf
    cli
    mov cx, [bp+0]                  ; CX = this piece's units still to copy
.chunk:                             ; 32KB at a time
    mov ax, cx
    cmp ax, 64
    jbe .last
    mov ax, 64                      ; AX = this chunk's units
.last:
    mov si, bx
    test byte [bp+4], MX_CPRISE
    jnz .rise
    add si, [bp+0]                  ; upward from the piece's start: a
    sub si, cx                      ; destination below reads nothing it
    jmp short .at                   ; has written
.rise:
    add si, cx                      ; a rise: downward from its top
    sub si, ax
.at:                                ; SI = the chunk's first unit
    push ax
    mov ax, si
    mov dx, si
    shl ax, 9
    shr dx, 7                       ; DX:AX = its offset in the block
    add ax, [bp+6]
    adc dx, [bp+8]
    call mega_xsrcset
    sub ax, [bp+10]                 ; ...and less the drop, where it goes
    sbb dx, [bp+12]
    call mega_xdstset
    pop ax
    push ax
    push cx
    push bx
    push bp
    mov cx, ax
    shl cx, 9                       ; bytes (32KB at most: no 64KB wrap)
    mov dl, [bp+4]                  ; CF = MX_CPRISE (bit 0): a rise copies
    shr dl, 1                       ; from the end (mx_lcopyb's way into the
    call mx_lcopy.go                ; one body)
    pop bp
    pop bx
    pop cx
    pop ax
    sub cx, ax
    jnz .chunk
    push word MEGA_SEL_LDTD         ; --- this piece's descriptors -------
    pop es
    mov si, MEGA_LDT_FREE0 * 8
    mov cx, [ss:mega_ldte]
    mov dx, bx
    add dx, [bp+0]                  ; (never past its end, mx_pcut's rule:
    call mx_desc                    ; the next block's descriptors start there)
    popf                            ; ...and an interrupt may come in
    test byte [bp+4], MX_CPRISE
    jnz .rnext
    add bx, [bp+0]
    cmp bx, [bp+2]
    jb .piece
    jmp short .moved
.rnext:
    or bx, bx                       ; (a rise: the next piece ends where
    jnz .piece                      ; this one began)
.moved:
%ifdef MEGA_TRAPLOG
    call mx_cplog
%endif
    test byte [bp+4], MX_CPHOLD
    jz .h1
    dec byte [sch_rbusy]            ; every window whole again: the hook
.h1:                                ; runs at the next period, owed them all
    push word MEGA_SEL_WIN          ; --- mega_slidec's scratch, the GDT's --
    pop es
    mov si, MEGA_SEL_SLD
    lea cx, [si+8]
    xor bx, bx
    mov dx, [bp+2]
    call mx_desc
    mov ax, [bp+14]
    mov di, [bp+16]
    MXT_ES                          ; (ES the tail again, for the caller)
    mov [es:di+MX_OFF], ax          ; ...and the table says where it is now
    add sp, 14
    pop bp
    pop di
    ret

%ifdef MEGA_TRAPLOG
; mx_cplog - MEGATRAP=1: one E9 line per move, 'M kkkk pp ff' - the block's
; KB, the interrupts-off steps it took and mx_cpmove's flags (1 a rise, 2 the
; hook held), KERN-MEGA-PLAN 14.49. Clobbers nothing
mx_cplog:
    push ax
    mov al, 'M'
    call mm_putc
    mov al, ' '
    call mm_putc
    mov ax, [bp+2]
    shr ax, 1
    call mm_hex4
    mov al, ' '
    call mm_putc
    mov al, [bp+5]
    call mm_hex2
    mov al, ' '
    call mm_putc
    mov al, [bp+4]
    call mm_hex2
    mov al, 10
    call mm_putc
    pop ax
    ret
%endif

; mx_cpflags - for mx_cpmove: DI = the entry, CX = where it is, BP = where it
; goes -> AX = MX_CPRISE when BP is above CX, | MX_CPHOLD for a package's
; MX_FH32 claim (KERN-MEGA-PLAN 14.49). Its windows are 64KB every 32KB, so
; every cut is crossed and mx_pcut alone would make the whole claim ONE
; interrupts-off step - ~80 ms for the Video Player's 512KB ring on a 12 MHz
; 286. No TASK runs during a move (mx_alloc's [sch_lock]), and the only code
; that reads a package's claim from an ISR is the package's own FSXF_RATE
; hook, which mx_cpmove holds off, and its sample ISR (SPEC.md 34.11), which
; it cannot: with one open the claim moves in one step, as it did. A
; driver's (0C0h | row) FH32 claim does too - its own ISRs could read it.
; Clobbers nothing else
mx_cpflags:
    xor ax, ax
    cmp cx, bp                      ; CF = BP above CX...
    rcl al, 1                       ; ...= MX_CPRISE (1)
    test byte [es:di+MX_FL], MX_FH32 | MX_FH16
    jz .run
    cmp byte [es:di+MX_OWN], 0xA0
    jb .o
    cmp byte [es:di+MX_OWN], 0xC0
    jae .o
    jmp short .hold
.run:                               ; ...and a package's OSAPI_XMEM_RUN block,
    test byte [es:di+MX_FL], MX_FWIN ; (or one a BOUND window reads through)
    jnz .runh
    test byte [es:di+MX_SEL], 1     ; the same shape - a 64KB window every
    jz .o                           ; 32KB - since such a block moves too
.runh:
    cmp byte [es:di+MX_OWN], 0x80   ; (KERN-MEGA-MEMORY-PLAN MC3)
    jae .o
.hold:
    cmp word [spk_seg], 0
    jne .o
    or al, MX_CPHOLD
.o:
    ret

; mx_lcopy - mega_lincopy's body (KERN-MEGA-PLAN 14.49): CX bytes (even,
; 2..65534) from linear [mega_xsrc] to linear [mega_xdst], DS = KDATA.
; Entered at mx_lcopy.go with CF = 1 it copies from the END down, for a
; destination ABOVE an overlapping source - mx_cpmove's rise and mega_bparaf's
; DX != 0 each set CF from their own flag, where they branched to one of two
; entries until kern_mega size pass 3 (mx_lcopyb, `stc` and a jump, went
; with the branches). XA, XB and the two dwords are ONE pair for the machine, so the
; caller holds [sch_lock] or IF = 0 from its first store to [mega_xsrc] until
; this returns - MEGATRAP=1 checks it (mx_lcchk). Clobbers AX BX CX DX SI DI;
; DS and ES kept, and CF = 0 out (its callers' `clc` went in kern_mega size
; pass 3: `shr cx, 1` of an even length, then `xor`, `or` and a `shl` of a
; word count under 32,768 - and `rep movsw` sets no flag)
mx_lcopyf:
    call mx_lcopy
    retf

; mega_bparaf - FAR (mem_bpara in protected mode, KERN-MEGA-MEMORY-PLAN
; MC7.4): AX paragraphs (1..64, a compactor chunk) from paragraph SI to
; paragraph DI, LINEARLY - the conventional claims' compactor named both by
; segment, which is the identity GDT step 6 cuts. DX != 0 copies from the
; last word, for a move up that overlaps itself. IF = 0 for the chunk, which
; is mega_lincopy's rule for its scratch pair. Every register kept
mega_bparaf:
    pusha
    pushf
    cli
    mov bp, dx                      ; BP = the direction (0 forward)
    mov cx, ax
    shl cx, 4                       ; CX = bytes
    mov ax, si
    call mega_p2lin
    call mega_xsrcset
    mov ax, di
    call mega_p2lin
    mov [mega_xdst], ax             ; (by hand, not mega_xdstset: mx_copy is
    mov [mega_xdst+2], dx           ; hot, and the call would be 18 clocks)
    neg bp                          ; CF = 1 not 0: from the end, mx_lcopyb's
    call mx_lcopy.go                ; way into the one body
    popf
    popa
    retf
mx_lcopy:
    clc
.go:
    push bp
    sbb bp, bp                      ; BP = -1 from the end, 0 from the start
%ifdef MEGA_TRAPLOG
    call mx_lcchk
%endif
    mov bx, MEGA_SEL_XA
    mov ax, [mega_xsrc]
    mov dx, [mega_xsrc+2]
    call KERNEL_SEG:mega_xdescf
    mov bx, MEGA_SEL_XB
    mov ax, [mega_xdst]
    mov dx, [mega_xdst+2]
    call KERNEL_SEG:mega_xdescf     ; (BX kept: still MEGA_SEL_XB)
    push ds
    push es
    push word MEGA_SEL_XA
    pop ds
    mov es, bx
    shr cx, 1
    xor si, si
    or bp, bp
    jz .f
    mov si, cx                      ; the last word
    dec si
    shl si, 1
    std
.f:
    mov di, si
    rep movsw
    cld
    pop es
    pop ds
    pop bp
    ret

%ifdef MEGA_TRAPLOG
; mx_lcchk - MEGATRAP=1: mega_lincopy's rule ASSERTED (KERN-MEGA-PLAN 14.49).
; IF = 0 or [sch_lock] held, else one E9 line - 'L', then the words over
; mx_lcopy's frame, for a far caller its CS:IP and the word above - and the
; copy goes on. Clobbers nothing
mx_lcchk:
    pushf
    push ax
    push bp
    mov bp, sp                      ; +4 FLAGS +6 mx_lcopy +8 its BP +10 ...
    test byte [bp+5], 2             ; IF
    jz .ok
    cmp byte [sch_lock], 0
    jne .ok
    mov al, 'L'
    call mm_putc
    mov al, ' '
    call mm_putc
    mov ax, [bp+14]
    call mm_hex4
    mov al, ':'
    call mm_putc
    mov ax, [bp+12]
    call mm_hex4
    mov al, ' '
    call mm_putc
    mov ax, [bp+16]
    call mm_hex4
    mov al, 10
    call mm_putc
.ok:
    pop bp
    pop ax
    popf
    ret
%endif

; mx_canmove - DI = an mx_tab entry: ZF = 1 the compactor may move it, OF ANY
; SIZE (14.37). EVERY BLOCK MOVES (KERN-MEGA-MEMORY-PLAN MC3, D2) but one
; marked MX_FPIN (the HMA's own record went with MC4): a program's region, claims and
; OSAPI_XMEM_ALLOC blocks (named by token), a driver's image, claims and
; store, and the kernel's caches and modules - all named by SELECTOR, and a
; module running is no exception, a far return reloading its CS from the
; rebased descriptor. Clobbers AL
mx_canmove:
    test byte [es:di+MX_FL], MX_FPIN
    ret                             ; (ZF = 1: not pinned)

; mx_dmafit - for both compactions: DI = a movable entry (ES the tail), CX =
; where it is, BP = where the pass would put it -> BP moved TOWARD CX until a
; DMA door's head (MX_FDMA, MX_AUX KB, KERN-MEGA-PLAN 14.160) lies inside one
; 64KB page - up to the next page's floor when the block goes down, down to
; end the head on its page's floor when it goes up - and BP = CX, no move,
; when that would carry it to or past where it is: SPEC.md 66.4.2's bump, in
; KB from the pool's base (1MB, a page edge). Any other block: BP as it was.
; Clobbers AX
mx_dmafit:
    test byte [es:di+MX_FL], MX_FDMA
    jz .o
    mov ax, bp
    and ax, 63
    add ax, [es:di+MX_AUX]
    cmp ax, 64
    jbe .o                          ; the head fits where it goes
    cmp bp, cx
    ja .up
    add bp, 64                      ; GOING DOWN: the next page's floor
    and bp, ~63
    cmp bp, cx
    jb .o
    jmp short .st
.up:                                ; GOING UP: the head's end on the floor
    add bp, [es:di+MX_AUX]          ; of the page it would cross
    and bp, ~63
    sub bp, [es:di+MX_AUX]
    cmp bp, cx
    ja .o
.st:
    mov bp, cx                      ; ...or it stays where it is
.o:
    ret

; mx_packupf - FAR (OSAPI_MEM_REGROW's last try, KERN-MEGA-PLAN 14.49): AX =
; a floor, KB from the pool base. Every MOVABLE block at or above it slides
; UP, packed against the pool's top or the pinned block above it - the
; DESCENDING half of a compaction, which kern_big's has (SPEC.md 66.4.1) - so
; the free KB between the floor and the first block above it are every free
; KB up to the first pinned block. The blocks are taken in DESCENDING order
; of where they are; a ceiling follows them, a pinned block lowers it to
; itself, and a movable one rises to end at it (mx_cpmove's rise, which
; copies from the top down). DS = KDATA, under [sch_lock]. Clobbers nothing
mx_packupf:
    pusha
    push es
    MXT_ES                          ; (the tables' tail: mx_cpmove keeps it)
    mov bx, ax                      ; BX = the floor
    mov bp, [xm_kb]                 ; BP = the ceiling
    mov dx, 0xFFFF                  ; DX = visit only blocks below this
.next:
    mov si, mx_tab_end - MX_BLKSZ
    xor di, di                      ; DI = the next block, CX its offset
.scan:
    cmp word [es:si+MX_KB], 0
    je .sn
    mov ax, [es:si+MX_OFF]
    cmp ax, bx
    jb .sn
    cmp ax, dx
    jae .sn
    or di, di
    jz .tk
    cmp ax, cx
    jbe .sn
.tk:
    mov cx, ax
    mov di, si
.sn:
    sub si, MX_BLKSZ
    jnz .scan
    or di, di
    jz .done
    mov dx, cx                      ; the next visit is below this block
    call mx_canmove
    jne .ceil
    mov ax, bp
    sub ax, [es:di+MX_KB]           ; AX = where it ends at the ceiling
    cmp ax, cx
    jbe .ceil                       ; (already there)
    push bx
    push dx
    push bp
    mov bp, ax
    call mx_dmafit                  ; (a DMA door's head kept page-safe:
    cmp bp, cx                      ; it may end where it is)
    je .same
    call mx_cpmove                  ; DI's block from CX up to BP
.same:
    pop bp
    pop dx
    pop bx
    mov cx, [es:di+MX_OFF]
.ceil:
    mov bp, cx                      ; the ceiling is its start now
    jmp short .next
.done:
    pop es                          ; reloaded: a moved block's selector in ES
    popa                            ; reads the NEW base from here on
    retf

; mx_desc - for mx_cpmove's frame at [bp]: every present descriptor at
; ES:SI, ES:SI+8, ... below ES:CX whose base lies between unit BX (included)
; and unit DX (not) of the block's OLD place, rebased by the drop. Clobbers
; SI, flags
mx_desc:
    push di
.l:
    cmp byte [es:si+5], 0
    je .n
    push ax
    push cx
    call mx_dkb                     ; AX = its first unit in the block
    jc .x
    cmp ax, bx
    jb .x
    cmp ax, dx
    jae .x
    mov ax, si
    call mega_iswin                 ; a window is its owner's (14.80)
    jnc .x
    mov di, [bp+10]
    mov cl, [bp+12]
    sub [es:si+2], di
    sbb [es:si+4], cl
.x:
    pop cx
    pop ax
.n:
    add si, 8
    cmp si, cx
    jb .l
    pop di
    ret

; mx_dkb - for mx_cpmove's frame: the descriptor at ES:SI -> CF = 0, AX = the
; 512-byte unit of the block its base is in and CL:DI its byte offset from
; the block's OLD base; CF = 1 it is below the block. Clobbers nothing else
mx_dkb:
    mov di, [es:si+2]
    mov cl, [es:si+4]               ; CL:DI = the base
    sub di, [bp+6]
    sbb cl, [bp+8]                  ; ...less the block's: below it borrows
    jnc mx_dunit
    ret
mx_dunit:                           ; (CL:DI an offset -> AX its unit)
    mov al, cl
    xor ah, ah
    shl ax, 7
    push di
    shr di, 9
    or ax, di                       ; AX = its unit in the block, CF = 0
    pop di
    ret

; mx_pcut - for mx_cpmove's frame: BX = a piece's first unit in the block ->
; [bp+0] = the piece's units, cut so that NO LDT descriptor whose base is in
; the block runs across the cut (KERN-MEGA-PLAN 14.48). The cut is the
; largest at 64KB or under where none crosses; failing that, the least past
; 64KB - a descriptor is moved with ONE piece, its copy and its rebase in one
; interrupts-off step, so an ISR never reads it half-moved. A block whose
; selectors each lie in one 64KB tile (a run, a pair, a claim) is cut every
; 64KB as before; a re-homed carve (PIXELSTEIN's pair and its parts'
; selectors, each as long as its part, every part on a 512-byte boundary)
; a part at a time. A block of 64KB or less is one piece and asks nothing.
; Interrupts are ON while it scans: no other task runs under mx_alloc's
; [sch_lock], and no ISR makes a descriptor. Clobbers AX CX DX SI DI ES
mx_pcut:
    lea dx, [bx+128]                ; DX = the cut: 64KB on
    cmp dx, [bp+2]
    jae .end                        ; the block's end is never crossed
    test byte [bp+4], MX_CPHOLD     ; an FH32 claim's windows cross every
    jnz .set                        ; cut, and nothing reads them (14.49)
    push word MEGA_SEL_LDTD
    pop es
.dn:                                ; DOWN to a descriptor's start
    call mx_xcut
    jnc .set
    mov dx, ax
    cmp dx, bx
    ja .dn
    lea dx, [bx+128]                ; ...none within 64KB: UP to an end
.up:
    call mx_xcut
    jnc .set
    mov dx, cx
    cmp dx, [bp+2]
    jb .up
.end:
    mov dx, [bp+2]
.set:
    sub dx, bx
    mov [bp+0], dx
    ret

; mx_pcutr - mx_pcut for a RISE (KERN-MEGA-PLAN 14.49), which mx_cpmove takes
; from the top down: BX = a piece's END unit -> [bp+0] = its units, cut where
; no LDT descriptor whose base is in the block runs across - the largest at
; 64KB or under, failing that the least past it. Clobbers AX CX DX SI DI ES
mx_pcutr:
    mov dx, bx
    sub dx, 128                     ; DX = the cut: 64KB below
    jbe .zero                       ; (the block's start is never crossed)
    test byte [bp+4], MX_CPHOLD
    jnz .set
    push word MEGA_SEL_LDTD
    pop es
.up:                                ; UP to a descriptor's end
    call mx_xcut
    jnc .set
    mov dx, cx
    cmp dx, bx
    jb .up
    mov dx, bx                      ; ...none within 64KB: DOWN to a start
    sub dx, 128
.dn:
    call mx_xcut
    jnc .set
    mov dx, ax
    or dx, dx
    jnz .dn
.zero:
    xor dx, dx
.set:
    mov ax, bx
    sub ax, dx
    mov [bp+0], ax
    ret

; mx_xcut - for mx_pcut: CF = 1 when an LDT descriptor whose base is in the
; block starts before unit DX and ends after it, AX = its first unit and CX
; one past its last; CF = 0 none does. ES = MEGA_SEL_LDTD. Clobbers AX CX SI
; DI
mx_xcut:
    mov si, MEGA_LDT_FREE0 * 8
.l:
    cmp byte [es:si+5], 0
    je .n
    call mx_dkb                     ; AX = its first unit, CL:DI its offset
    jc .n
    cmp ax, dx
    jae .n                          ; starts at or past the cut
    add di, [es:si]
    adc cl, 0                       ; CL:DI = its last byte
    push ax
    call mx_dunit
    inc ax
    xchg ax, cx                     ; CX = one past its last unit
    pop ax
    cmp cx, dx
    ja .x                           ; ...past the cut: it crosses
.n:
    add si, 8
    cmp si, [ss:mega_ldte]
    jb .l
    clc
    ret
.x:
    stc
    ret

; mx_kblin - AX = KB from the pool base -> DX:AX = the linear address
mx_kblin:
    call mega_kblin                 ; (megados.inc: the same section)
    add dx, MEGA_XPOOL >> 16
    ret

; mega_p2lin - AX = a real-mode paragraph -> DX:AX = its linear address.
; Nine `.mega` sites wrote it out (kernel size pass 15). Clobbers nothing else
mega_p2lin:
    mov dx, ax
    shl ax, 4
    shr dx, 12
    ret

section .cold                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
; (mega_claimhf and mega_claimdf, a program's claims of 64KB or less above
; 1MB, are mega_claimf's DL = 0 and MCL_DMA now: SPEC.md 50.6.14)

; mega_dmahset - CL = a DMA claim's head KB (0 none) into mx_dmah, the
; tables' tail's byte mx_alloc reads and clears: under [sch_lock], so no other
; task's claim sees it. Clobbers nothing
mega_dmahset:
    push es
    MXT_ES
    mov [es:mx_dmah], cl
    pop es
    ret

; mega_dmamovf - FAR (osapi_mem_movable, `.cold`): DX = a pool selector, AX =
; a relocation proc or 0, ES = the caller -> CF = 0 its claim is a DMA door's
; (MX_FDMA) and is now unpinned (AX not 0: the compactor may move it, keeping
; its head page-safe, and the proc is never called - the selector is what
; the package holds, and it does not change) or pinned again (AX = 0); CF = 1
; anything else, nothing changed. Every register kept
mega_dmamovf:
    push bx
    push si
    push es
    call mega_claimfind             ; SI = its entry, ES the tail
    jc .o
    test byte [es:si+MX_FL], MX_FDMA
    stc
    jz .o
    and byte [es:si+MX_FL], ~MX_FPIN
    or ax, ax
    jnz .o                          ; (CF = 0: the or)
    or byte [es:si+MX_FL], MX_FPIN  ; (CF = 0: the or)
.o:
    pop es
    pop si
    pop bx
    retf

; mega_bfpcf - FAR (osapi_mem_movable, `.cold`): DX = a pool selector, ES =
; the caller -> CF = 0 it is a BRIDGE of the caller's (MX_FBRIDGE) and DX =
; its CONVENTIONAL piece's data selector, the claim a declaration is about:
; the pool piece moves whatever it declares (every pool block but a pinned
; one does), so the bridge's DX names the piece that is born pinned
; (KERN-MEGA-PLAN 14.169); CF = 1 anything else, DX kept. Keeps the rest
mega_bfpcf:
    push bx
    push si
    push es
    call mega_claimfind             ; SI = its entry, ES the tail
    jc .o
    test byte [es:si+MX_FL], MX_FBRIDGE
    stc
    jz .o
    mov dx, [es:si+MX_AUX]
    clc
.o:
    pop es
    pop si
    pop bx
    retf

; mega_claimfreef - FAR (osapi_mem_free, `.cold`): DX = a selector
; mega_claimf gave, ES = the caller -> CF = 0 its block and selector are
; free; CF = 1 it is no claim of the caller's. Every register kept
mega_claimfreef:
    push ax
    push bx
    push si
    push es                         ; (MXT_ESPOP: ES may be this very claim)
    call mega_claimfind             ; SI = the claim's entry, BL = its owner,
    jc .o                           ; ES the tables' tail
    xor ax, ax                      ; A BRIDGE's conventional piece, for
    test byte [es:si+MX_FL], MX_FBRIDGE ; mmf_osapi_mem_free to free after
    jz .nb                          ; this one (KERN-MEGA-MEMORY-PLAN MC5)
    mov ax, [es:si+MX_AUX]
.nb:
    mov [mega_bfpart], ax
    push dx
    call mega_mxbase                ; its base: the pool's plus KB x 1024
    call MEGA_SEL_CODE:mx_freef                    ; ...and mx_unsel takes the selector
    pop dx
.o:
    MXT_ESPOP
    pop es
    pop si
    pop bx
    pop ax
    retf

; mega_claimfind - DX = a selector, ES = the caller: SI = its claim's mx_tab
; entry and BL = its owner (0A0h | slot), CF = 0, and ES = THE TABLES' TAIL
; (the caller banks its own: the entry is read through it); CF = 1 it is no
; claim of the caller's, ES the tail or (no owner) still the caller's.
; Clobbers nothing else
mega_claimfind:
    call MEGA_SEL_CODE:mega_ownerf
    jc mega_selfind.o
    MXT_ES
; mega_selfind - the same for an owner already in BL (MX_KOWN: the kernel's
; own blocks, mega_kregrowf), ES = the tail. Clobbers nothing else
mega_selfind:
    mov si, mx_tab_end - MX_BLKSZ
.l:
    cmp word [es:si+MX_KB], 0
    je .n
    cmp [es:si+MX_SEL], dx
    jne .n
    cmp [es:si+MX_OWN], bl
    je .o                           ; (CF = 0: the compare was equal)
.n:
    sub si, MX_BLKSZ
    jnz .l
    stc
.o:
    ret

; mega_claimkbf - FAR (osapi_mem_regrow, `.cold`): DX = a selector, ES = the
; caller -> AX = its claim's KB, CF = 0; CF = 1 it is no claim of the caller's
; (AX kept) or a run (AX its KB: osapi_mem_regrow_x, the one caller, restores
; AX on either). Every other register kept
mega_claimkbf:
    push bx
    push si
    push es
    call mega_claimfind             ; (ES the tail)
    jc .o
    mov ax, [es:si+MX_KB]
    test byte [es:si+MX_FL], MX_FHUGE  ; a run (14.37): the pool's refusal is
    jz .o                           ; final - never moved to conventional
    stc                             ; memory, whose step is not 8 (CF = 0
.o:                                 ; otherwise: the `test`)
    pop es
    pop si
    pop bx
    retf

; mega_mxbase - SI = an mx_tab entry, ES = the tail -> DX:AX = its block's
; linear base. Clobbers nothing else
mega_mxbase:
    mov ax, [es:si+MX_OFF]
    call mega_kbc
    add dx, MEGA_XPOOL >> 16
    ret

; mega_kbc - AX KB -> DX:AX bytes, `.cold`'s copy of mega_kblin (`.mega`'s):
; five protected-mode-only sites here wrote it out (kernel size pass 15).
; Clobbers nothing else
mega_kbc:
    mov dx, ax
    shl ax, 10
    shr dx, 6
    ret

; mega_claimregrowf - FAR (osapi_mem_regrow, `.cold`): an OS88_HIGHMEM claim
; resized INSIDE THE POOL (KERN-MEGA-PLAN 13.6). An OSAPI_MEM_HUGE claim
; (MX_FHUGE) is .huge's, at any size (14.37). DX = its selector, AX = the
; new KB (1..64), ES = the caller -> CF = 0 and DX the SAME selector over a
; block of the new size, holding the old one's bytes (as many as fit); CF = 1
; not done here - not the caller's claim, 0 or over 64KB, no room or no LDT
; entry - and nothing changed. A shrink or level is the block's length and the
; descriptor's limit. A grow takes the KB above the block where they are free
; - at once, or once the pool is packed round it (.hpack, KERN-MEGA-PLAN
; 14.49) if no block of the new size is to be had. Otherwise it is a new block, a SCRATCH selector over it for
; the copy, then the two blocks trade selectors - the old block goes back to
; mx_free with the scratch one, and the caller's is re-aimed at the new - so
; the caller's DS or ES, reloaded on the way out of the cell, names the new
; bytes and no word the package holds has to change. Every register but DX
; kept (and DX is what it was)
; mega_kregrowf - the same for one of the KERNEL's own pool blocks
; (mega_claimkf, MX_KOWN): mem_regrow's arm for a kernel claim above 1MB
; (KERN-MEGA-PLAN 14.121 - the desktop shortcuts' table grows a KB per eight)
mega_kregrowf:
    stc                             ; CF = 1: one of the kernel's own (its
    jmp short mega_claimregrowf.in  ; one frame and its one exit, below)
mega_claimregrowf:
    clc                             ; CF = 0: a package's (no flag changes
.in:                                ; until the `jnc`)
    push ax
    push bx
    push cx
    push dx                         ; (the selector: the answer either way)
    push si
    push di
    push bp
    push ds
    push es
    mov bp, ax                      ; BP = the new KB
    inc bp
    dec bp                          ; ZF = 1 it is 0 (and CF is the entry's)
    jz .no
    jnc .pkg
    mov bl, MX_KOWN
    MXT_ES                          ; (banked above, for the shared .pop)
    call mega_selfind
    jmp short .found
.pkg:
    call mega_claimfind             ; SI = the claim's entry, BL = its owner,
.found:                             ; ES the tables' tail from here on
    jc .no
    inc byte [sch_lock]             ; every base below is used before any
    test byte [es:si+MX_FL], MX_FHUGE  ; other task can compact it away
    jz .one
    jmp .huge
.one:
    cmp bp, 64
    ja .nol
    cmp bp, [es:si+MX_KB]
    ja .grow
    mov [es:si+MX_KB], bp              ; shrink or level: in place
    call mega_mxbase
    jmp .aim
.grow:
    call .hroom                     ; the KB above it free: grown in place
    jnc .ogrow                      ; (KERN-MEGA-PLAN 14.49)
    xor cx, cx                      ; A DMA DOOR'S claim keeps its head in a
    test byte [es:si+MX_FL], MX_FDMA ; new block too, born pinned again
    jz .gh                          ; (14.160; SPEC.md 50.3's MC_DMA rule)
    mov cl, [es:si+MX_AUX]
.gh:
    call mega_dmahset
    mov ax, bp
    call mega_kbc                   ; DX:AX = the new size in bytes
    call MEGA_SEL_CODE:mx_allocf                   ; DX:AX = the new block's base
    jnc .gnew
    call .hpack                     ; no block that size: the pool packed
    jc .nol                         ; round it, and in place
.ogrow:
    mov [es:si+MX_KB], bp
    call mega_mxbase
    jmp .aim
.gnew:
    push dx
    push ax
    call .xsel                      ; AX = a scratch selector, its MX_SEL
    jnc .copy
    pop ax
    pop dx
    call MEGA_SEL_CODE:mx_freef                    ; no LDT entry: the new block goes back
.nol:
    stc
.unl:
    dec byte [sch_lock]             ; (dec keeps CF)
    jmp short .pop
.no:
    stc
.pop:                               ; THE EXIT, every one: CF the answer
    pop es
    pop ds
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    retf
.copy:
    push bx
    mov bx, ax                      ; BX = the scratch selector
    mov cx, [es:si+MX_KB]              ; the old size: the smaller of the two
    shl cx, 9                       ; KB -> words
    push si
    push ds
    push es                         ; (ES must not hold the scratch selector
    mov ax, [es:si+MX_SEL]          ; when mx_free gives it back)
    mov es, bx
    mov ds, ax                      ; the claim as it stands
    xor si, si
    xor di, di
    cld
    rep movsw
    pop es
    pop ds
    pop si
    mov di, mx_tab_end - MX_BLKSZ   ; the new block's entry: MX_SEL = scratch
.fnew:
    cmp word [es:di+MX_KB], 0
    je .fnext
    cmp [es:di+MX_SEL], bx
    je .swap
.fnext:
    sub di, MX_BLKSZ
    jnz .fnew                        ; (cannot fall out: mega_xmsel put it there)
.swap:
    pushf
    cli
    mov ax, [es:si+MX_SEL]
    mov [es:di+MX_SEL], ax             ; the new block takes the caller's...
    mov [es:si+MX_SEL], bx             ; ...and the old one the scratch
    popf
    pop bx                          ; BL = the owner again
    pop ax
    pop dx                          ; DX:AX = the new block's base
    push dx
    push ax
    call .xsel                      ; THE CALLER'S SELECTOR ONTO IT FIRST:
                                    ; freeing the old block frees every
                                    ; descriptor still based in it (mx_dfree),
    call mega_mxbase                ; which until now was the caller's - the
    call MEGA_SEL_CODE:mx_freef     ; old block, and the scratch selector
    pop ax
    pop dx
.aim:
    call .xsel                      ; the caller's selector over the new size
    clc                             ; (it cannot fail: the block is the
    jmp short .unl                  ; caller's and already has its selector)

; .xsel - DX:AX = a block's base: mega_xmsel over BP KB of it (64KB is CX =
; 0, mega_xmsel's 65,536) - its three calls here, one copy (kern_mega size
; pass 3). Its 2 bytes of return address are not on the routine's deepest
; chain, which is mx_allocf's or .hpack's into mx_cpmove
.xsel:
    mov cx, bp
    shl cx, 10
    call MEGA_SEL_CODE:mega_xmself
    ret

; --- A RUN (MX_FHUGE: OSAPI_MEM_HUGE's) AT ANY SIZE (KERN-MEGA-PLAN 14.37).
; SI = its entry, BL = its owner, BP = the new KB, ES = anything. The bytes:
; a shrink or a level keeps them where they are; a grow takes the KB above
; the block if they are free, else moves it into a fresh block of the new
; size (mx_cpmove: piece by piece, its run following it), else the pool is
; packed down and then, above the claim, UP (.hpack, KERN-MEGA-PLAN 14.49)
; and the KB above it taken: so a grow is refused only when the pool's free
; KB below the first pinned block above the claim are short. The selectors: the run is cut or extended where it is, or
; when the entries after it are taken, moved to a free run of the new length
; and the old one freed - DX is then a NEW first selector, the step still 8.
; A refusal (no KB, or no run of LDT entries) leaves MX_KB as it was, and
; the claim's bytes and run whole, wherever the pass left them
.huge:
    test byte [es:si+MX_FL], MX_FH32 | MX_FH16 | MX_FBRIDGE ; (windows
    jnz .hnol                       ; 32KB or 16KB apart: not regrown, 14.41;
                                    ; nor a bridge, MC5)
.h64:
    cmp bp, [es:si+MX_KB]
    jbe .hsel                       ; a shrink or a level: in place
    call .hroom
    jnc .hsel                       ; the KB above it are free
    mov ax, bp
    call mega_kbc
    call MEGA_SEL_CODE:mx_allocf    ; DX:AX = a fresh block of the new size
    jc .hagain
    call mega_mxat                  ; DI = its entry
    push si
    push bx
    push bp
    push di
    mov cx, [es:si+MX_OFF]             ; from
    mov bp, [es:di+MX_OFF]             ; to: clear of it, either side
    mov di, si
    call MEGA_SEL_CODE:mx_cpmovef   ; the claim's bytes there, its run aimed
    pop di
    pop bp
    pop bx
    pop si
    mov word [es:di+MX_KB], 0          ; ...and the fresh entry is the claim's
    mov byte [es:di+MX_OWN], 0xFF      ; (it has no selector of its own)
    jmp short .hsel
.hagain:
    call .hpack                     ; the pool packed round it (14.49)
    jnc .hsel
.hnol:
    jmp .nol
.hsel:                              ; --- the selectors, for BP KB --------
    mov cx, [es:si+MX_KB]           ; (ES the tail: the entry, read first)
    call mega_hgcnt
    mov ax, cx                      ; AX = the run's length now
    mov cx, bp
    call mega_hgcnt                 ; CX = the length it needs
    mov bx, [es:si+MX_SEL]          ; BX = its first selector (BL is spent)
    mov di, bx
    and di, 0xFFF8                  ; DI = its first entry
    push word MEGA_SEL_LDTD         ; ...and ES the LDT, for the run
    pop es
    cmp cx, ax
    jae .hlong
    push ax                         ; --- shorter: its tail entries go ----
    push cx
    sub ax, cx
    xchg ax, cx                     ; CX = the entries to free
    shl ax, 3
    add ax, bx                      ; AX = the first of them
    call MEGA_SEL_CODE:mega_ldtfreenf
    pop cx
    pop ax
    jmp short .hset
.hlong:
    je .hset                        ; as long: as it is
    pushf
    cli                             ; scan and claim, one step
    push di
    push cx
    mov dx, ax
    shl dx, 3
    add di, dx                      ; DI = the entry after the run
    sub cx, ax                      ; CX = the entries more it needs
    call mega_hgchk
    pop cx
    pop di
    jnc .hlfill                     ; free: it grows where it is
    call mega_hgfree                ; DI = a free run of the new length
    jc .hnorun
    push cx                         ; ...and the old run goes
    push ax
    mov cx, ax
    mov ax, bx
    call MEGA_SEL_CODE:mega_ldtfreenf
    pop ax
    pop cx
    lea dx, [di+4]
    push es
    MXT_ES
    mov [es:si+MX_SEL], dx
    pop es
.hlfill:
    call .hfill
    popf
    jmp short .hok
.hnorun:
    popf
    jmp short .hnol
.hset:
    call .hfill
.hok:
    MXT_ES                          ; (the caller's ES: .pop)
    mov dx, [es:si+MX_SEL]             ; --- the answer: the run's first -----
    mov bp, sp
    mov [bp+10], dx                 ; (the DX this proc pushed)
    clc
    jmp .unl

; .hfill - ES:DI = the run's first entry (ES = the LDT), CX = its length,
; BP = the KB: the claim is BP KB and the run's descriptors say so, over its
; block's base
.hfill:
    push es
    MXT_ES                          ; (the entry: the tables' tail)
    mov [es:si+MX_KB], bp
    call mega_mxbase                ; DX:AX = the block's base
    pop es
    push bx
    mov bx, bp
    call mega_hgfill
    pop bx
    ret

; .hpack - SI = the claim's entry, BP = the KB it wants: the pool packed DOWN
; (mx_compactf), then every movable block above the claim packed UP against
; the pinned one above it (mx_packupf), so that every free KB below that
; block sits directly over the claim (KERN-MEGA-PLAN 14.49: [R][B..][free] is
; refused no more when the free KB are enough) -> .hroom's CF. Clobbers
; nothing else
.hpack:
    push ax
    call MEGA_SEL_CODE:mx_compactf
    mov ax, [es:si+MX_OFF]
    add ax, [es:si+MX_KB]           ; the floor: the claim's end, where the
    call MEGA_SEL_CODE:mx_packupf   ; compaction left it
    pop ax
                                    ; (on into .hroom)
; .hroom - SI = the claim's entry, BP = the KB it wants: CF = 0 the KB
; between its end and BP KB from its start are free and inside the pool,
; CF = 1 they are not. Clobbers nothing else
.hroom:
    push ax
    push cx
    push dx
    push di
    mov dx, [es:si+MX_OFF]
    add dx, bp                      ; DX = the end it wants
    jc .hrn
    cmp dx, [xm_kb]
    ja .hrn
    mov ax, [es:si+MX_OFF]
    add ax, [es:si+MX_KB]              ; AX = the end it has
    mov di, mx_tab_end - MX_BLKSZ
.hr:
    cmp word [es:di+MX_KB], 0
    je .hrx
    cmp di, si
    je .hrx
    cmp [es:di+MX_OFF], dx
    jae .hrx                        ; starts at or past the end it wants
    mov cx, [es:di+MX_OFF]
    add cx, [es:di+MX_KB]
    cmp cx, ax
    ja .hrn                         ; ...or ends past the end it has: there
.hrx:
    sub di, MX_BLKSZ
    jnz .hr
    jmp short .hro                  ; (CF = 0: the sub's)
.hrn:
    stc
.hro:
    pop di
    pop dx
    pop cx
    pop ax
    ret

section .text

section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
; mega_imghif - FAR: mega_pkghif for any image, BL = the pool owner byte
; (MX_KDRV for a driver, KERN-MEGA-PLAN item 82, 14.37). AX = the conventional
; segment, CX = the bytes -> CF = 0 and AX = the pair's DATA selector; CF = 1
; nothing taken. Clobbers nothing else
;
; CX = FFFFh IS A WHOLE 64KB REGION, and it is not a rare case: ld_alloc
; saturates I_SIZE to FFFFh for any package whose image + bss rounds past 63KB
; (65024 bytes is 64KB of claim, and 64 << 10 is 0 in a word), and ld_hi hands
; that word here. `inc cx` then made the block, the limit and the copy all
; ZERO bytes, so WIREFLET (44,128 + 20,896) ran out of a 64KB pair holding none
; of its image and faulted before its entry proc's first instruction
; (KERN-MEGA-PLAN 14.67). So 0 after the round-up means 10000h: the block is
; 64KB, the limit FFFFh, and the copy 65534 bytes, mega_lincopy's ceiling -
; the last two are past image + bss <= FE00h and are nobody's
;
; mega_pkghif's keep over 64KB enters at .b with this frame's BX pushed, and
; shares the failures and the end (kern_mega size pass 3: mega_imghuge, one
; routine of its own until then, wrote them all out again)
mega_imghif:
    push bx
.b:
    push cx
    push dx
    push si
    push di
    push bp
    mov bp, ax
    inc cx
    and cl, 0xFE                    ; the copy moves words
    mov si, cx                      ; the pair's bytes, 0 being 64KB (above)
    mov ax, cx
    dec ax                          ; AX = the KB that hold CX bytes, a 0
    shr ax, 10                      ; (FFFFh above) being 64
    inc ax
    call mega_imgpair               ; AX = the pair's DATA half
    jc .out
    push ax
    or cx, cx
    jnz .copy
    mov cx, 0xFFFE                  ; a 64KB region: mega_lincopy's ceiling
.copy:
    call mx_lcopy                   ; (CF = 0 out)
.done:
    dec byte [sch_lock]             ; (dec leaves CF)
    pop ax                          ; the DATA half names the region
.out:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    retf
; mega_imgpair - mega_imghif's and mega_pkghif's: AX = the KB, SI = the bytes
; the pair covers (0 a whole 64KB), BL = the pool owner, BP = the source ->
; CF = 0, [sch_lock] raised to the copy's end (mega_imghif.done), AX = the
; pair's DATA half - mega_claimf's MCL_CODE under BL (SPEC.md 50.6.14) -
; [mega_xdst] its base and [mega_xsrc] the source's, off its DESCRIPTOR (a
; selector since KERN-MEGA-MEMORY-PLAN MC7.4: an identity segment reads N x
; 16 there all the same); CF = 1 nothing taken, [sch_lock] as it was. CX
; kept; DX spent
mega_imgpair:
    inc byte [sch_lock]             ; to the copy's end: the base is used
    push cx                         ; before any other task can move it
    lea cx, [si-1]                  ; the pair's limit
    mov dh, bl                      ; (BX itself is no ask for a named owner
    mov dl, MCL_CODE                ; but the kernel's: mega_claimf's .top)
    call COLD_SEG:mega_claimf       ; DX = its data half
    pop cx
    jc .no
    xchg ax, dx
    push ax
    call mega_selbase               ; DX:AX = its base
    call mega_xdstset
    mov ax, bp
    call mega_selbase
    call mega_xsrcset
    pop ax                          ; (CF = 0: mega_selbase's)
    ret
.no:
    dec byte [sch_lock]             ; (dec leaves CF)
    ret

; mega_pkghif - FAR (ld_hi, `.cold`): a just-loaded PACKAGE region ABOVE 1MB
; (KERN-MEGA-PLAN 13.3 step 4). AX = its conventional segment, CX = its bytes
; (the region, image and bss, 1..65534, or FFFFh = 64KB: mega_imghif), DL =
; the instance slot -> CF = 0 and AX = the DATA selector of a pair holding a
; copy of it all, its code half being AX - 8; CF = 1 and nothing taken. The
; block's owner is 80h | slot:
; mx_relall at the instance's teardown frees the slot's OWN XMEM blocks and
; not this one, and no cell will hand it to a package, both matching the
; owner byte exactly. The copy runs under sch_lock, which serializes
; mega_lincopy's scratch descriptors. Clobbers nothing else
;
; SI NON-ZERO IS A KEEP OVER 64KB (ld_hisi, KERN-MEGA-PLAN 14.48): CX is then
; its PARAGRAPHS (0x1000 and up) and SI the bytes the pair covers - ONE block
; of the whole keep, so it moves and is freed as one, the pair over its head.
; The pair's base is the block's; the copy is 32KB a call under sch_lock,
; which serializes mega_lincopy's scratch. The block is not MX_FHUGE: its
; selectors are the pair and whatever OSAPI_MEM_SUBSEG made inside it,
; all freed by mega_pkghifree. mega_imghif's frame and ends (the body was
; mega_imghuge until kern_mega size pass 3)
mega_pkghif:
    push bx
    mov bl, dl
    or bl, 0x80                     ; BL = the owner, 80h | slot
    or si, si
    jz mega_imghif.b                ; (mega_imghif's frame: BX pushed)
    push cx
    push dx
    push si
    push di
    push bp
    mov bp, ax                      ; BP = the source segment
    mov ax, cx
    add ax, 63                      ; AX = the KB that hold CX paragraphs
    rcr ax, 1                       ; (the add's carry is the 1024th KB)
    shr ax, 5
    call mega_imgpair               ; AX = the pair's DATA half
    jc mega_imghif.out
    push ax
.c:
    mov ax, 0x800                   ; 32KB a call, in paragraphs
    cmp cx, ax
    jae .f
    mov ax, cx
.f:
    push ax
    push cx
    mov cx, ax
    shl cx, 4                       ; bytes, even
    call mx_lcopy
    pop cx
    pop ax
    add word [mega_xsrc], 0x8000    ; (only a whole chunk is ever followed)
    adc word [mega_xsrc+2], 0
    add word [mega_xdst], 0x8000
    adc word [mega_xdst+2], 0
    sub cx, ax
    jnz .c
    jmp mega_imghif.done

; mega_pkghifree - FAR: AX = a region mega_pkghif gave, DL = its slot -> the
; block, both of the pair's entries AND every other LDT descriptor whose base
; is inside the block are free - OSAPI_MEM_SUBSEG's (KERN-MEGA-PLAN 14.44),
; so a selector a program asked for cannot outlive it. Clobbers nothing
mega_pkghifree:
    push bx
    mov bl, dl
    or bl, 0x80
    pusha                           ; EVERY OTHER LDT DESCRIPTOR in the
    push es                         ; allocator's range whose base lies inside
    mov bp, ax                      ; the block is free first, except the
    and bp, 0xFFF8                  ; region's own pair (.t's to free) -
    call mega_rgnblk                ; mega_rgnsubfree's walk, written in at
    jc .sx                          ; its one call (kern_mega size pass 3).
    xchg ax, cx                     ; BP = the pair's DATA entry; SI = the
    mov bx, dx                      ; entry, DX:AX = the base, CX its KB:
    mov di, ax                      ; BL:CX = the base, AX its KB
    shl di, 10
    shr ax, 6
    mov bh, al                      ; BH:DI = its bytes, 24 bits: a block
                                    ; over 64KB (14.48) holds part selectors
                                    ; past its first 64KB
    push word MEGA_SEL_LDTD
    pop es
    mov si, MEGA_LDT_FREE0 * 8
.d:
    cmp byte [es:si+5], 0
    je .dn
    cmp si, bp
    je .dn
    lea ax, [si+8]
    cmp ax, bp
    je .dn                          ; the pair's code half
    mov ax, [es:si+2]
    mov dl, [es:si+4]
    sub ax, cx
    sbb dl, bl
    jc .dn                          ; below the block
    cmp dl, bh
    ja .dn
    jb .in
    cmp ax, di
    jae .dn                         ; at or past its end: another block's
.in:
    lea ax, [si+4]
    call mega_ldt_free
.dn:
    add si, 8
    cmp si, [ss:mega_ldte]
    jb .d
.sx:
    pop es
    popa
.t:                                 ; THE BLOCK AND BOTH OF THE PAIR'S
    push ax                         ; ENTRIES (mega_imghifree's, written in
    push dx                         ; here): BL = its pool owner
    push ax
    call mega_selbase               ; DX:AX = the block's base
    call mx_free
    pop ax
    call mega_ldt_free              ; the data half...
    sub ax, 8
    call mega_ldt_free              ; ...and the code half
    pop dx
    pop ax
    pop bx
    retf

; mega_drvhifree - FAR (drv_release): AX = a driver image drv_hi placed ->
; its block and pair are free. Clobbers nothing
mega_drvhifree:
    push bx
    mov bl, MX_KDRV
    jmp short mega_pkghifree.t

; mega_rgnblk - AX = a region's DATA selector, BL = its pool owner (80h |
; slot) -> CF = 0, SI = its mx_tab entry and DX:AX = the block's linear base
; (the pair's base IS the block's: mega_imghif) and CX = its KB; CF = 1 it
; is no such block, CX spent. ES kept (the walk banks it: the tables' tail)
mega_rgnblk:
    call mega_selbase               ; DX:AX = the descriptor's base
    jc .no
    push ax
    push dx
    call mx_rel                     ; AX = KB from the pool's base
    jc .pno
    push es
    MXT_ES
    mov si, mx_tab_end - MX_BLKSZ   ; (from the end: one live block starts
.f:                                 ; there, so the order is free)
    cmp word [es:si+MX_KB], 0
    je .n
    cmp [es:si+MX_OWN], bl
    jne .n
    cmp [es:si+MX_OFF], ax
    je .y
.n:
    sub si, MX_BLKSZ
    jnz .f
    jmp short .nf
.y:
    mov cx, [es:si+MX_KB]
    CLC_OR_STC .nf                  ; (one unwind for both: kern_mega size
    pop es                          ; pass 3)
.pno:
    pop dx                          ; (CF = 1 from mx_rel's `jc`)
    pop ax
.no:
    ret

; -----------------------------------------------------------------------------
; mega_subsegf - FAR: OSAPI_MEM_SUBSEG's body in protected mode (KERN-MEGA-
; PLAN 14.44). ES = the caller's DS (the X stub's), AX = a PARAGRAPH offset
; into it, BL bit 0 = it will be far-called -> CF = 0 and DX = a DATA
; selector whose base is that paragraph and whose limit runs to the end of
; the caller's region or 64KB, whichever is first; with bit 0 its CODE twin
; is DX - 8. BL bit 1 (14.48): CX = the window's length in paragraphs, which
; ends it sooner - a part's selector over its part alone, so no descriptor
; crosses another part and mx_cpmove can move the block a part at a time.
; A descriptor already over that base, of that type and limit, is answered
; instead of a new one - never a WINDOW or a HANDLE (mega_dfind, SEG_SUB's
; match: SPEC.md 50.3.6) - so a program uses one LDT entry (two for code) per
; distinct paragraph it asks for, and every one of them is freed with the
; region (mega_pkghifree). They move with it too: mx_cpmove rebases every
; descriptor whose base is inside a block it moves. CF = 1, every register
; kept, when ES is not a package's region (above 1MB or, since KERN-MEGA-
; MEMORY-PLAN MC7.4, a conventional claim's pair), the paragraph is
; at or past its end, or no LDT entry is free - and the caller's answer then
; is its own segment + AX, which is right wherever the region is in real
; memory. DS = KDATA
; -----------------------------------------------------------------------------
mega_subsegf:
    pusha
    push es
    inc byte [sch_lock]             ; no task compacts the pool between
                                    ; reading the block's base and aiming
                                    ; a descriptor at it (mx_alloc's rule)
    mov bp, ax                      ; BP = the paragraph offset
    mov bh, bl                      ; BH bit 0 = a code twin wanted
    mov ax, es
    test al, 4                      ; an identity segment: below 1MB, and
    jz .no                          ; the caller's sum is right there
    call mega_slotof                ; BL = the instance ES is the region of
    jc .no
    or bl, 0x80
    call mega_rgnblk                ; SI = its block, DX:AX = its base,
    jnc .blk                        ; CX its KB
    mov dx, es                      ; ...or a CONVENTIONAL region, named by
    push bx                         ; its claim's pair (KERN-MEGA-MEMORY-
    call mega_mselof                ; PLAN MC7.4): SI = its record (ES the
    pop bx                          ; tables' tail, the frame's to put back)
    jc .no
    mov cx, [ss:si+MC_PARA]         ; CX = its paragraphs, DX:AX its base
    mov ax, [ss:si+MC_SEG]          ; (mega_rgnconv's, written in at its one
    call mega_p2lin                 ; call: kern_mega size pass 3)
    jmp short .sz
.no:
    jmp short .no2                  ; (one refusal tail, at the end)
.blk:
    shl cx, 6                       ; the block in paragraphs (under 1MB)
.sz:
    sub cx, bp
    jbe .no                         ; at or past its end
    test bh, 2                      ; BL bit 1: the caller's CX is the
    jz .len                         ; window's length in paragraphs (14.48),
    mov di, sp                      ; so a part's selector ends where the part
    mov di, [ss:di+14]              ; does - pusha's CX, under ES
    dec di
    cmp di, cx
    jae .len                        ; (0 or past the end: to the end)
    inc di
    mov cx, di
.len:
    cmp cx, 0x1000
    jb .lim
    mov cx, 0x1000                  ; 64KB at most
.lim:
    shl cx, 4
    dec cx                          ; the limit (0x1000 -> 0xFFFF)
    mov si, bp
    shr si, 12
    shl bp, 4
    add ax, bp
    adc dx, si                      ; DX:AX = the paragraph's linear address
    mov bl, 0x92                    ; BL = the access byte wanted: data, or
    test bh, 1                      ; a pair's code half (its data twin is
    jz .typ                         ; at + 8 by the allocator's own rule,
    mov bl, 0x9A                    ; which mega_codesel already relies on)
.typ:
    call mega_dfind                 ; AX = one already over that base, type
    jnc .hit                        ; and limit - never a WINDOW or a HANDLE
    cmp bl, 0x92                    ; (SPEC.md 50.3.6: SEG_SUB's match, so
    je .one                         ; a SUBSEG is nobody else's; kern_mega
    call mega_ldt_alloc2            ; size pass 3, subseg) - or a new one:
    jmp short .al                   ; the code half of a pair...
.one:
    call mega_ldt_alloc             ; ...or the selector
.al:
    jc .no2
.hit:
    xchg ax, dx                     ; the selector...
    cmp bl, 0x92
    je .ok
    add dx, 8                       ; ...or the pair's data half
.ok:
    mov bp, sp
    mov [bp+2+10], dx               ; pusha's DX, under the ES pushed after
    CLC_OR_STC .no2                 ; (CF = 0; `dec` keeps CF: one unwind
    dec byte [sch_lock]             ; for both, kern_mega size pass 3)
    pop es
    popa
    retf

; -----------------------------------------------------------------------------
; mega_segf - FAR: OSAPI_SEG's body in protected mode (SPEC.md 50.6.11,
; KERN-MEGA-MEMORY-PLAN MC7). BL = the verb, ES = the caller's DS, DS = KDATA.
; Every register but the answer kept.
;   SEG_LIN   the descriptor's base (mega_selbase)
;   SEG_REAL  the base as a real-mode segment, when it is one
;   SEG_WIN   a selector over a physical range, owned by the caller and
;             recorded in mega_wtab, so its end (mx_relall) frees it
;   SEG_SUB   a selector at a paragraph inside one of the caller's segments:
;             inside a POOL BLOCK it is a descriptor based in the block, which
;             the compactor rebases (mx_desc) and the block's free takes with
;             it (mx_dfree); anywhere else - a conventional claim, a region
;             below 1MB - it is a window (above), a 64KB reach at most, which
;             is what the segment + AX it replaces reached
;   SEG_FREE  a window back early; a block's selector goes with its block
;   SEG_WINL  SEG_WIN at a 32-bit linear base (DX:AX), SI the window to
;             re-aim: a window over memory above 1MB (SPEC.md 124.31.3)
; A window or a SUB asked again with the same base and reach answers the same
; selector, so a caller that asks per access holds one entry, not many
; -----------------------------------------------------------------------------
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_segf:
%if SEG_LIN != 0 || SEG_REAL != 1 || SEG_WIN != 2 || SEG_SUB != 3 || SEG_FREE != 4 || SEG_SUBC != 5 || SEG_BWIN != 6 || SEG_AIM != 7 || SEG_AT != 8
  %error "mega_segtab takes the verbs in order"
%endif
%if SEG_TILE != 9 || SEG_WINL != 10 || SEG_LEND != 11 || SEG_HND != 12 || SEG_TYPE != 13 || SEG_LOW != 14
  %error "mega_segtab takes the verbs in order"
%endif
%if SEG_FLAT32 != 15 || SEG_CALL32 != 16
  %error "mega_segtab takes the verbs in order"
%endif
    cmp bl, SEG_CALL32              ; ONE TABLE (kern_mega size pass 3): the
    ja .bad                         ; compare ladder's bodies were past a
    push bx                         ; short jump's reach, so ten of its tests
    mov bh, 0                       ; were five bytes each - and SEG_AIM, the
    add bx, bx                      ; rate hook's verb, is faster this way
    mov bx, [cs:mega_segtab+bx]     ; BX = the verb's body
    push bp
    mov bp, sp
    xchg bx, [bp+2]                 ; BX the caller's again, [SP] the body
    pop bp
    ret                             ; (near: `.mega`'s own, over the caller's
.bad:                               ; far return)
    stc                             ; STKBALANCE-OK: the dispatch above is a
    retf                            ; computed near jump - the body's address
                                    ; swapped in under BX and taken by `ret` -
                                    ; and every body is a `dw` arm of
                                    ; mega_segtab, walked from its own entry
; mega_segfv - mega_segf's verb bodies (mega_segtab's arms): each is entered
; with the caller's far return on top and every register the caller's
mega_segfv:
.typej:                             ; SEG_TYPE: the body is `.cold`'s
    push bx                         ; (mega_segty), BL = the owner for it
    call mega_segown
    call COLD_SEG:mega_segty
    pop bx
    retf
.lend:                              ; SEG_LEND: DX = the segment of a claim
    push bx                         ; below 1MB, CX = the top of the stack in
    push dx                         ; it, or DX = 0 to take it back (SPEC.md
    push es                         ; 50.6.11, 124.31.2)
    call mega_segown
    push word LOW_SEG
    pop es
    or dx, dx
    jnz .lset
    cmp bl, [es:mega_rsown]         ; withdrawn by its lender only
    jne .lok
    mov [es:mega_rsseg], dx
    jmp short .lok
.lset:
    mov [es:mega_rspar], dx         ; the segment for real mode, and its
    call mega_p2d                   ;   claim's selector for protected mode
    jc .lno
    mov [es:mega_rsseg], dx
    mov [es:mega_rstop], cx
    mov [es:mega_rsown], bl
.lok:
    clc
.lno:
    pop es
    pop dx
    pop bx
    retf
.lin:
    mov ax, dx                      ; DX:AX = its base (CF = 1 the null one;
    call mega_selbase               ; mega_selbase keeps CX)
    retf
.real:
    push ax
    push cx
    push dx
    mov ax, dx
    call mega_selbase
    jc .rno
    test al, 0x0F
    jnz .rno                        ; off the 16-byte grid
    cmp dl, 0x0F
    ja .rno                         ; at or above 1MB
    shr ax, 4
    shl dl, 4
    or ah, dl                       ; AX = the segment
    pop dx
    mov dx, ax
    pop cx
    pop ax
    clc
    retf
.rno:
    pop dx
    pop cx
    pop ax
    stc
    retf
.free:
    push di
    push ax
    call mega_wslot                 ; DI = DX's row in mega_wtab
    jc .fo                          ; not a window: a block's goes with it
    push bx
    call mega_segown                ; BL = the caller's owner byte: ANOTHER
    push ds                         ; owner's window is refused, CF = 1 and
    push word MEGA_SEL_MXT          ; nothing done - it was freed under its
    pop ds                          ; owner, whose next load of it then
    cmp [di+2], bl                  ; faulted (KERN-MEGA-PLAN 14.135)
    pop ds
    pop bx
    jne .fno
    mov ax, dx
    call mega_ldt_free              ; (its row too: mega_ldt_free's walk)
.fo:
    CLC_OR_STC .fno
    pop ax
    pop di
    retf
.at:                                ; SEG_AT: DX's base + AX paragraphs, a
    push ax                         ; 64KB window, CX the caller's to re-aim -
    push bx                         ; never matched against another window,
    push cx                         ; so two walks never share one
    push si
    push di
    mov si, cx                      ; SI = the window to re-aim, or 0
    mov di, ax                      ; DI = the paragraphs
    mov ax, dx
    call mega_selbase               ; DX:AX = the segment's base
    jc .atno
    push si
    push dx                         ; [the base, for a bridge's pieces]
    push ax
    mov si, di
    call mega_padd                  ; DX:AX = the window's base
    mov cx, 0xFFFF
    pop si
    pop di                          ; DI:SI = the base asked from
    call mega_bfmap                 ; a BRIDGE: the piece it is in, the
    pop si                          ; window cut at its end (14.169)
    jc .atno
    call mega_segown                ; BL = the caller's owner byte
    xor di, di                      ; (no match)
    call mega_wset                  ; AX = the window
    jnc .sdat
.atno:
    xor ax, ax                      ; none: the null selector, CF = 0
    jmp short .sdat
.sub:                               ; SEG_SUB and SEG_SUBC: BH = the access
    push ax                         ; byte wanted - 92h data alone, or 9Ah a
    push bx                         ; PAIR's code half, its data at + 8 -
    push cx                         ; out of the verb itself (3 or 5)
    push si
    push di
    mov bh, bl
    shl bh, 2
    add bh, 0x92 - SEG_SUB * 4
%if 0x92 - SEG_SUB * 4 + SEG_SUBC * 4 != 0x9A
  %error "SEG_SUBC's access byte is not SEG_SUB's + (SEG_SUBC - SEG_SUB) x 4"
%endif
    mov si, ax                      ; SI = the paragraph offset
    mov di, cx                      ; DI = paragraphs, 0 = to the end
    mov ax, dx
    call mega_selbase               ; DX:AX = the segment's base
    jc .sno
    push dx                         ; [the base, for a bridge's pieces]
    push ax
    call mega_padd                  ; DX:AX = the window's base
    mov cx, di                      ; CX = its reach in bytes - 1: the asked
    dec cx                          ; paragraphs, or 64KB (0FFFh: FFF0h + 15)
    cmp cx, 0x0FFF
    jb .s16
    mov cx, 0x0FFF
.s16:
    shl cx, 4
    add cx, 15
    pop si
    pop di                          ; DI:SI = the base asked from
    call mega_bfmap                 ; a BRIDGE: past its cut, the conventional
    jc .spast                       ; piece (KERN-MEGA-PLAN 14.169)
    call mega_bclip                 ; inside a pool block or a conventional
    jc .snb                         ; claim: clipped to its end, CF = 0 - a
    mov bl, bh                      ; descriptor of the block's
    call mega_dfind                 ; one already over it?
    jnc .sok
    cmp bl, 0x92
    jne .spair
    call mega_ldt_alloc             ; AX = a new one
    jnc .sok
    jmp short .snone                ; no LDT entry free
.spair:
    call mega_ldt_alloc2            ; AX = a new pair's code half
    jc .snone
.sok:
    cmp bl, 0x92
    je .sdat
    add ax, 8                       ; a pair answers its DATA half
.sdat:
    mov dx, ax
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    clc
    retf
.w:                                 ; SEG_WIN and SEG_WINL
    push ax
    push bx
    push cx
    push si
    push di
    cmp bl, SEG_WIN
    jne .wl                         ; SEG_WINL: SEG_WIN at a 32-bit LINEAR
    mov si, ax                      ; base, DX:AX, so a window may be over
    mov ax, dx                      ; memory above 1MB (SPEC.md 50.6.11,
    call mega_p2lin                 ; 124.31.3), SI = the window to re-aim;
.wl:                                ; SEG_WIN: SI = AX, the base DX's paragraph
    dec cx                          ; the limit (0 - 1 = 64KB)
.wf:
    call mega_segown                ; BL = the caller's owner byte
    call mega_wfind                 ; DI = a window of the caller's
.wput:                              ; DX:AX = the base, CX = the limit, BL =
    call mega_wset                  ; the owner, SI = a window to re-aim or 0,
    jnc .sdat                       ; DI = a match or 0 -> AX = the selector
.snone:                             ; ...or AX = 1 (mega_wset's own answer):
    mov al, 1                       ; no LDT entry free. THE REASONS are one
    SKIPF2                          ; chain (kern_mega size pass 3): each a
.spast:                             ; `mov al` the next one's SKIPF2 swallows,
    mov al, 5                       ; past a bridge's end
    SKIPF2
.sno:
    mov al, 2                       ; (the null selector)
    SKIPF2
.sn3:
    mov al, 3                       ; in no block, and a PAIR wanted
    cbw                             ; (AH = 0: each reason is under 80h)
    pop di
    pop si
    pop cx
    pop bx
    add sp, 2                       ; the caller's AX: the reason instead
    stc
    retf
.snb:
    cmp bh, 0x92                    ; a PAIR is a block's or nothing
    jne .sn3
    xor si, si                      ; anywhere else: a window of the caller's
    jmp short .wf
; .bw - SEG_BWIN's body (mega_segbw's, kern_mega size pass 3: in here, its
; tails are SEG_SUB's): DX = a selector of the caller's -> CF = 0, DX = a NEW
; data selector over the block its base lies in - the pool's or a
; conventional claim, THE CALLER'S OWN (mega_bown, 14.139) - aimed at that
; base, 64KB long or to the block's end: a WINDOW the caller re-aims with
; SEG_AIM, recorded in mega_wtab as BOUND (its row's byte 3) under the
; caller's owner, so its end frees it. Based in the block, it moves with it
; (mx_desc, mega_mpmovef) and goes with it; a pool block holding one moves
; with the rate hook held off, as an OSAPI_XMEM_RUN block does (mx_cpflags,
; MX_FWIN). CF = 1, AX = 1 no LDT entry or row, 2 the null selector, 3 in no
; block of the caller's own
.bw:
    push ax
    push bx
    push cx
    push si
    push di
    mov ax, dx
    call mega_selbase               ; DX:AX = its base
    jc .sno
    mov cx, 0xFFFF
    call mega_segown                ; BL = the caller's owner
    call mega_bown                  ; THE CALLER'S OWN block only (14.139):
    jc .sn3                         ; asked before mega_wbind flags a block
    call mega_wbind                 ; CX = the reach, the block flagged
    jc .sn3
    mov bh, 1                       ; BOUND: a free row and a FRESH entry,
    call mega_wnew                  ; never a match - re-aiming it must move
    jnc .sdat                       ; nobody else's
    jmp short .snone                ; (AX = 1 none)
mega_segtab:                        ; (read through CS: `.mega`'s own)
    dw mega_segfv.lin, mega_segfv.real, mega_segfv.w, mega_segfv.sub
    dw mega_segfv.free, mega_segfv.sub, mega_segfv.bw, mega_segaim
    dw mega_segfv.at, mega_segtile, mega_segfv.w, mega_segfv.lend
    dw mega_segh, mega_segfv.typej, mega_seglow, mega_segflat32
    dw mega_segcall32

; mega_seglow - FAR (jumped to from mega_segf): SEG_LOW's body (SPEC.md
; 50.6.11, KERN-MEGA-PLAN 14.178). ES = the caller's DS, DX = it - its OWN
; region and nothing else - AX = a relocation proc of its or 0. A region
; ld_hi put ABOVE 1MB (OS88_HIGH) moves into a conventional claim at the
; arena's TOP owned by its slot, as a region loaded low is: the bytes copied,
; every LDT descriptor based inside the old block rebased by the drop (the
; pair and any SUB of it - mx_cpmove's rule, windows excepted: a window is its
; owner's, 14.80), the claim's own fresh pair freed and its mem_sel row made
; the REGION'S pair, MC_RLOC = AX, and the pool block freed. So no selector
; changes - only bases - and a segment register holding one reads the new
; place at its next load, as after any pool move. Copy and rebase are ONE
; step with interrupts off and [sch_lock] held: no task runs the region
; between them. A real-mode bracket then finds it conventional and copies
; nothing (53.2.3), and the pool has its KB back for what the caller sizes
; after. CF = 0 and every register kept (conventional already: nothing done);
; CF = 1 AX = 1 no conventional room, AX = 3 not the caller's own region.
; DS = KDATA
mega_seglow:
    pusha                           ; [bp+16] AX, the proc ... [bp+12] DX ...
    push es                         ; [bp+8] SP, popa's spare: the KB, below
    mov bp, sp                      ; ... [bp+2] DI; [bp+0] ES
    push ax                         ; [bp-2] the pool entry (below). ONE word
                                    ; of scratch, so the unwind drops it with
                                    ; a `pop`, which writes no flag (msp3's
                                    ; final pass: `add sp, 6` there turned
                                    ; both refusals into CF = 0)
    mov ax, es
    cmp ax, dx
    jne .not                        ; its own region alone
    call mega_slotof                ; BL = its slot
    jc .not
    call mega_selbase               ; DX:AX = the region's base
    jc .not
    cmp dl, MEGA_XPOOL >> 16
    jb .ok                          ; conventional already
    or bl, 0x80
    mov ax, es
    call mega_rgnblk                ; CX = its KB (its entry and base are
    jc .not                         ; read again under the lock, below)
    and bx, 0x1F                    ; BX = the slot: the claim's owner
    mov [bp+8], cx                  ; its KB
    mov ax, cx
    call COLD_SEG:mmf_mem_claim_hi  ; DX = the claim's data selector
    jc .room
    inc byte [sch_lock]             ; THE BLOCK STAYS PUT from here: the
    push dx                         ; claim may have let a task pack the pool
    push bx                         ; (mx_canmove: a region moves), so its
    or bl, 0x80                     ; entry and base are read again under the
    mov ax, [bp+0]                  ; lock (mega_claimf's order, 14.37)
    call mega_rgnblk                ; SI = its pool entry, DX:AX its base,
    pop bx                          ; CX its KB
    call mega_xsrcset
    pop dx                          ; DX = the claim (pop and mov keep CF)
    jc .back
    cmp cx, [bp+8]
    jne .back                       ; (not the block the claim was sized for)
    mov [bp-2], si                  ; the pool entry
    mov ax, dx
    push dx
    call mega_selbase               ; DX:AX = its base
    call mega_xdstset
    pop dx                          ; DX = the new pair's data selector
    jc .back
    cmp byte [mega_xdst+2], MEGA_XPOOL >> 16
    jb .got                         ; below 1MB: the answer
.back:
    dec byte [sch_lock]
    call COLD_SEG:mmf_mem_free      ; (a base it cannot use: back - BX the
.room:                              ; slot, DX the claim)
    mov al, 1                       ; no conventional room
    SKIPF2
.not:
    mov al, 3                       ; not the caller's own region
    cbw
    mov [bp+16], ax
    stc
    SKIPAL1                         ; (over the `clc`: one unwind for both
.ok:                                ; arms, kern_mega size pass 3)
    clc
    pop ax                          ; (the scratch word: flags kept)
    pop es
    popa
    retf
.got:
    mov ax, [bp+8]
    call mega_mvblk                 ; the bytes, and every descriptor over
                                    ; them rebased (DX's fresh pair is below
                                    ; 1MB: not in the block)
    mov ax, [bp+12]                 ; THE RECORDS: the claim's mem_sel row is
    call mega_mselset               ; the region's pair from here (pusha's
    jc .rx                          ; DX), its fresh pair freed, and MC_RLOC
    mov ax, [bp+16]                 ; the proc...
    mov [ss:si+MC_RLOC], ax
.rx:                                ; (ES = the tables' tail: mega_mselset's)
    mov si, [bp-2]
    mov word [es:si+MX_KB], 0       ; ...and the pool block
    dec byte [sch_lock]
    jmp short .ok

; mega_mvblk - a block MOVED, [mega_xsrc] to [mega_xdst], AX = its KB: the
; bytes copied and every allocator descriptor based inside the old block
; rebased by the move (mx_cpmove's rule, a window excepted: its owner's,
; 14.80), as ONE step with interrupts off and [sch_lock] held, so no
; selector changes and nothing runs between the copy and the rebase - a
; segment register holding one reads the new place at its next load, as
; after any pool move. Either way across 1MB (SEG_LOW and mega_drvlow down,
; mega_drvup up). DS = KDATA. Every register kept
mega_mvblk:
    pusha
    push es
    mov cx, ax
    shl cx, 6                       ; CX = its paragraphs, mega_cdin's
    shl ax, 10                      ; the bytes - 64KB is 0, and FFFEh,
    jnz .cl                         ; mx_lcopy's ceiling, which is past
    mov ax, 0xFFFE                  ; image + bss
.cl:
    inc byte [sch_lock]
    pushf
    cli
    push cx
    xchg ax, cx
    call mx_lcopy                   ; the bytes...
    pop cx
    push word MEGA_SEL_LDTD         ; ...and every descriptor over them
    pop es
    mov si, [mega_xsrc]
    mov bl, [mega_xsrc+2]
    mov ax, si
    mov dl, bl                      ; DL:AX = the old base
    sub si, [mega_xdst]
    sbb bl, [mega_xdst+2]           ; BL:SI = the drop (a rise wraps: the
    mov di, MEGA_LDT_FREE0 * 8      ; same 24-bit sum)
.d:
    cmp byte [es:di+5], 0
    je .dn
    call mega_cdin                  ; based in the old block, and no window
    jc .dn                          ; (a window is its owner's, 14.80)?
    sub [es:di+2], si
    sbb [es:di+4], bl
.dn:
    add di, 8
    cmp di, [ss:mega_ldte]
    jb .d
    popf
    dec byte [sch_lock]
    pop es
    popa
    ret

; mega_mselset - DX = a conventional claim's own (fresh) DATA selector, AX =
; the pair it is to be named by instead -> CF = 0, SI = its mem_tab record,
; its mem_sel row AX and the fresh pair freed; CF = 1 no record has DX.
; ES = the tables' tail either way; every other register kept
mega_mselset:
    push bx
    call mega_mselof
    jc .o
    mov [es:bx], ax
    push ax
    mov ax, dx
    call mega_ldt_free
    sub ax, 8
    call mega_ldt_free
    pop ax
    clc
.o:
    pop bx
    ret

; mega_mselof - DX = a selector -> CF = 0: SI = the mem_tab record whose
; mem_sel row names it, ES:BX that row (ES = the tables' tail); CF = 1 none
mega_mselof:
    MXT_ES
    mov bx, mem_sel
    mov si, mem_tab
.r:
    cmp [es:bx], dx
    je .o                           ; (CF = 0 from the compare)
    add si, MC_SIZE
    inc bx
    inc bx
    cmp bx, mem_sel + MEGA_MSELN * 2
    jb .r
    stc
.o:
    ret

; mega_drvlow - FSXF_PREP's (SPEC.md 53.2.3.1, fsx_rdrvprep): DX = a loaded
; driver's DATA selector whose image is a pool block (drv_hi) -> CF = 0: its
; image and bss MOVED into a conventional claim owned MEM_K_DRV and placed as
; drv_load's own claim is (bottom-up first fit: the arena's low holes, not
; the top a package's rings and region are sized under - the Video Player's
; page-grid ring lost a 32 KB slot to 15 KB at the top), on a 512-byte boundary (the
; paragraph SBL_DSCS needs of SOUND.DRV in a real-mode bracket) - no
; selector changes (mega_mvblk), the claim's mem_sel row is the driver's
; pair, the pool block free. Its row's DRVR_PARA stays 0, which marks it
; LENT: a conventional image with none of drv_load's paragraphs, which
; mega_drvup takes back up when an instance ends and the pool has room.
; CF = 1: nothing changed. PM, DS = KDATA. Every register kept
mega_drvlow:
    pusha
    mov bp, dx                      ; BP = the driver's selector
    mov ax, dx
    mov bl, MX_KDRV
    call mega_rgnblk                ; CX = its KB (the base is read again
    jc .no                          ; under the lock, below)
    push cx
    mov ax, cx
    mov bx, MEM_K_DRV
    call COLD_SEG:mmf_mem_claim_lo  ; DX = the claim's (fresh) data selector:
    pop bx                          ; conventional (SPEC.md 50.6.14's door),
    jc .no                          ; bottom-up first fit as drv_load's was
    mov di, dx                      ; DI = the claim, BX its KB
    inc byte [sch_lock]             ; THE BLOCK STAYS PUT from here: a pool
    mov ax, bp                      ; block moves (mx_canmove), and the claim
    push bx                         ; may have let a task pack the pool - so
    mov bl, MX_KDRV                 ; its entry and base are read again under
    call mega_rgnblk                ; the lock (mega_claimf's order, 14.37):
    pop bx                          ; SI = its entry, DX:AX its base, CX KB
    jc .back
    cmp cx, bx
    jne .back                       ; (not the block the claim was sized for)
    call mega_xsrcset
    mov ax, di
    call mega_selbase               ; DX:AX = its base
    call mega_xdstset
    test ax, 0x1FF
    jnz .back                       ; (SBL_DSCS's boundary)
    xchg ax, cx                     ; AX = the KB
    call mega_mvblk                 ; moved, the driver's pair with it
    mov cx, si
    mov dx, di
    mov ax, bp
    push es
    call mega_mselset               ; the claim named by the driver's pair
    mov si, cx
    mov word [es:si+MX_KB], 0       ; ...and the pool block free
    pop es
    dec byte [sch_lock]
    CLC_OR_STC .no
    popa
    ret
.back:
    dec byte [sch_lock]
    mov dx, di
    mov bx, MEM_K_DRV
    call COLD_SEG:mmf_mem_free
    jmp short .no

; mega_drvup - mx_relinst's tail: an instance has ended and its pool blocks
; are free, so every LENT driver image (mega_drvlow's: a loaded row with
; DRVR_PARA 0 whose image is conventional) goes back UP into a pool block
; owned MX_KDRV, where drv_hi put it - its selectors kept (mega_mvblk) and
; its conventional record freed as mem_free_x frees one, its mem_sel row
; emptied first so the pair goes with the image. One the pool has no room
; for stays down and runs where it is, as any low driver does. PM, DS =
; KDATA. Every register kept
mega_drvup:
    pusha
    push es
    mov bx, drv_tab
.l:
    mov dx, [bx+DRVR_SEG]
    or dx, dx
    jz .n
    cmp word [bx+DRVR_PARA], 0
    jne .n                          ; drv_load's claim: not lent
    mov ax, dx
    call MEGA_SEL_CODE:mega_ishif
    jnc .n                          ; above 1MB: where drv_hi put it
    push bx
    call mega_mselof                ; SI = its record (the image's own,
    jc .o                           ; MEM_K_DRV: no other claim is named by a
    mov di, bx                      ; driver's pair), ES:BX its row
    call mega_mpbase                ; DX:AX = its base
    call mega_xsrcset
    mov ax, [ss:si+MC_PARA]
    shr ax, 6                       ; its KB
    push ax
    shl ax, 10
    xor dx, dx
    inc byte [sch_lock]             ; to the copy's end: the base is used
    mov bl, MX_KDRV
    call mx_alloc                   ; DX:AX = the block's base
    pop cx
    jc .nopool
    call mega_xdstset
    xchg ax, cx
    call mega_mvblk                 ; up, the driver's pair with it
    mov ax, [ss:si+MC_SEG]          ; AX = the paragraph it ran at
    pushf
    cli
    mov word [es:di], 0             ; the pair the block's now, not the
    and word [ss:si+MC_SEG], 0      ; record's - and the record free
    popf
    pop si                          ; the row (BX, pushed above)
    push si
    mov dx, [si+DRVR_SEG]
    call mega_drvivt                ; ...and its vectors with it (14.181)
.nopool:
    dec byte [sch_lock]
.o:
    pop bx
.n:
    add bx, DRVR_SIZE
    cmp bx, drv_tab + DRV_MAX * DRVR_SIZE
    jb .l
    pop es
    popa
    ret

; mega_drvivt - mega_drvup's, for an image it took back UP (KERN-MEGA-PLAN
; 14.181, SPEC.md 53.2.3.1): AX = the conventional paragraph it ran at, DX =
; its data selector. Every IRQ cell (IVT 08h-0Fh, 70h-77h) naming that
; paragraph - mega_ivt_sync's .fixrow wrote it there while the image was
; lent - names the pair's CODE half again, as drv_hi left it and as the next
; door's fsx_rsnddn matches it; then the gates are synced. Left naming the
; paragraph, the cell pointed at memory that was no longer the driver's:
; the next rebuild gated it to another claim's pair or reflected it there,
; and every later play was silent. A cell naming anything else is not the
; driver's. PM, DS = KDATA. Every register kept but FLAGS
mega_drvivt:
    pusha
    push es
    push word MEGA_SEL_LOW0
    pop es
    sub dx, 8                       ; the code half
    mov si, 0x08 * 4 + 2            ; each cell's SEGMENT word
.c:
    cmp [es:si], ax
    jne .n
    mov [es:si], dx
.n:
    add si, 4
    cmp si, 0x10 * 4 + 2
    jne .s
    mov si, 0x70 * 4 + 2
.s:
    cmp si, 0x78 * 4 + 2
    jb .c
    pop es
    popa
    jmp mega_ivt_sync               ; (its gates and IVT 20h's twins)

; mega_segown - ES = the caller's DS -> BL = the owner a window is recorded
; under: its instance slot (mx_relinst's), 0C0h | its drv_tab row (a
; driver's, drv_release's mx_relallf), or FFh (nobody's to end - SEG_FREE
; only). Clobbers nothing else
mega_segown:
    call mega_slotof                ; BL = the slot
    jnc .o
    push ax
    push bx
    mov bx, es
    call COLD_SEG:drv_row_ixf       ; AL = the row
    pop bx
    mov bl, 0xFF
    jc .p
    or al, 0xC0
    mov bl, al
.p:
    pop ax
.o:
    ret

; mega_segty - FAR, `.cold` (SEG_TYPE's body, mega_segf): DX = a window of
; the caller's, or a HANDLE descriptor (SEG_HND) based in a block of the
; caller's own, BL = its owner byte (mega_segown's), CX = 0 data / 1 code ->
; CF = 0 and the descriptor's type set in place (F2h data at DPL 3 / 9Eh code,
; conforming, DPL 0: either loads or far-calls with RPL 3, 14.144; base and
; limit untouched, so the selector stays its holder's own and WIN16's
; GlobalReAlloc keeps re-aiming it); CF = 1, AX = 4 anything else (a SUB, a
; pair, a tile, another's window or handle), nothing done. Every other
; register kept. The handle descriptor is the case of a program that builds
; code in a block of its own and flips the block's selector with
; PrestoChangoSelector(sel, sel), as Arcade's ASTEROID does (KERN-MEGA-PLAN
; 14.142)
section .cold
mega_segty:
    push ax
    push di
    push es
    cmp cx, 3                       ; CX = 3 REGISTERS DX:SI as this owner's
    je .reg                         ; #NP handler (O8, 14.143); DX = 0 takes
                                    ; it back, by its registrant only
    test dl, 4                      ; AN ALLOCATOR LDT ENTRY OR NOTHING, and
    jz .no                          ; never nobody's (BL = FFh). Unchecked,
    mov di, dx                      ; DX = 0 matched a FREE row of mega_wtab
    and di, 0xFFF8                  ; (its selector word 0, its owner byte
    cmp di, MEGA_LDT_FREE0 * 8      ; left) and retyped entry 0 - the GDT's,
    jb .no                          ; below the allocator's range - and a DX
    cmp di, [ss:mega_ldte]          ; past the LDT's end read beyond the
    jae .no                         ; alias, a #GP in the kernel (mega_segh
    cmp bl, 0xFF                    ; bounds its DX the same way)
    je .no
    xchg ax, di                     ; AX = the descriptor's offset, across
    MXT_ES                          ;   the walk (AX is banked)
    mov di, mega_wtab
.l:
    cmp [es:di], dx
    je .f
    add di, 4
    cmp di, mega_wtab_end
    jb .l
    stc                             ; not a window: a handle descriptor of
.h:                                 ; the caller's block (AVL set, based in
    xchg ax, di                     ; a block the caller owns). CF = 1 here,
    push word MEGA_SEL_LDTD         ; CF = 0 from .f's equal compare - and
    pop es                          ; neither `xchg` nor a push/pop writes it: DI
    jnc .set                        ; and ES are .set's either way (kernel
                                    ; size pass 18: they were derived twice,
                                    ; once on each arm, -10)
    test byte [es:di+6], MEGA_HAVL
    jz .no
    push dx
    mov ax, [es:di+2]
    mov dl, [es:di+4]
    xor dh, dh                      ; DX:AX = its base
    call MEGA_SEL_CODE:mega_bownf   ; BL = the owner: the caller's block?
    pop dx
    jnc .set
.no:
    pop es
    pop di
    pop ax
    mov ax, 4
    stc
    retf
.f:
    cmp [es:di+2], bl
    jne .no
    jmp short .h                    ; (equal: CF = 0)
.set:
    mov al, 0xF2                    ; data at DPL 3, code CONFORMING at DPL
    jcxz .s                         ; 0 (KERN-MEGA-PLAN 14.144): a program
    mov al, 0x9E                    ; that flips its odd selector in place
    cmp cl, 2                       ; far-calls it as it is, RPL 3 and all.
    jne .s                          ; CX = 2: code, NOT PRESENT (1Ah): a far
    mov al, 0x1A                    ; transfer to it is a #NP, mega_npx's
.s:
    mov [es:di+5], al
.done:
    pop es
    pop di
    pop ax
    clc
    retf
.reg:
    cmp bl, 0xFF                    ; somebody's only
    je .no
    MXT_ES
    or dx, dx
    jnz .rset
    cmp bl, [es:mega_npw]           ; withdrawn by its registrant alone
    jne .done
    jmp short .rc
.rset:
    mov [es:mega_npo], si
    mov [es:mega_npw], bl
.rc:
    mov [es:mega_npc], dx           ; (one store for both: kern_mega size
    jmp short .done                 ; pass 3)

; mega_npx - vector 0Bh (#NP), jumped to from mega_xs's stub (O8, KERN-MEGA-PLAN
; 14.143). A not-present HANDLE descriptor (SEG_TYPE CX = 2) based in a block
; of the registrant's (SEG_TYPE CX = 3), faulted on by a package's code (an LDT
; CS) on the UI task with no rate hook running, goes to the registrant's
; handler by a far return with the CPU's frame as it was: [selector] [IP] [CS]
; [FLAGS], every register as at the fault, IF = 0. Anything else is
; mega_fault's, with the frame it expects. Entered by a jump with the CPU's
; frame: [error] [IP] [CS] [FLAGS]
mega_npx:                           ; ovlchk: builds its own far frame
    ; STKBALANCE-OK: a DISPATCH - the handler's far address is built under the
    ; CPU's frame (the two slots the first pushes made), and the retf takes
    ; it with the frame left for the handler to iret; every other path
    ; unwinds to mega_fault's own entry frame
    push byte 0x0B                  ; mega_fault's vector, or the handler's CS
    push ax                         ; (the handler's offset goes here)
    push bp
    mov bp, sp                      ; [bp+4] vector, [bp+6] error, [bp+8] IP,
    push ax                         ; [bp+10] CS
    push bx
    push dx
    push di
    push ds
    push es
    push word MEGA_SEL_KDATA
    pop ds
    mov ax, [bp+6]
    test al, 3                      ; an LDT selector, and not EXT (an external
    jnz .no                         ;   event's delivery) or IDT (bit 1: the
    test al, 4                      ;   index is a GATE's, not a descriptor's)
    jz .no
    lar dx, ax                      ; inside the LDT's limit: a software int 0Bh
    jnz .no                         ;   pushes no error code, so [bp+6] is an IP
    test byte [bp+10], 4            ; a package's code faulted, never the
    jz .no                          ;   kernel's (a GDT CS stays fatal)
    cmp word [sch_rbusy], 0         ; no rate hook, no scheduler lock
    jne .no
    cmp byte [sch_cur], 0           ; the UI task's
    jne .no
    mov di, ax
    and di, 0xFFF8
    push word MEGA_SEL_LDTD
    pop es
    test byte [es:di+6], MEGA_HAVL  ; a handle descriptor (SEG_HND)...
    jz .no
    mov ax, [es:di+2]
    mov dl, [es:di+4]
    xor dh, dh                      ; DX:AX = its base
    MXT_ES
    cmp word [es:mega_npc], 0       ; a handler registered...
    je .no
    mov bl, [es:mega_npw]
    call MEGA_SEL_CODE:mega_bownf   ; ...and the base in a block of the
    jc .no                          ;   registrant's (keeps all)
    mov bx, [es:mega_npc]           ; only now the vector's slot becomes the
    mov [bp+4], bx                  ;   handler's CS: a refusal above still
    mov bx, [es:mega_npo]           ;   hands mega_fault its 0Bh
    mov [bp+2], bx
    SKIPF1                          ; (test al, 0F9h over the `stc`: CF = 0,
.no:                                ;   AL kept) - ONE unwind for both arms,
    stc                             ;   and CF says which (kernel size pass
    pop es                          ;   18, -3). The handler is entered with
    pop ds                          ;   the flags this leaves, as it was with
    pop di                          ;   mega_bownf's: the faulting FLAGS are
    pop dx                          ;   the CPU frame's, under the far return
    pop bx
    pop ax
    pop bp
    jc .f
    retf                            ; into the handler
.f:
    add sp, 2                       ; [SP] = 0Bh, the error: mega_fault's
    jmp MEGA_SEL_CODE:mega_fault
section .mega

; mega_wfind - DX:AX = a base, CX = a limit, BL = an owner -> DI = that
; owner's UNBOUND window already over exactly that, or 0. BH spent (SEG_WIN's
; and SEG_SUB's, its one caller: kern_mega size pass 3); clobbers nothing else
mega_wfind:
    push si
    push ds
    push es
    push word MEGA_SEL_LDTD
    pop es
    push word MEGA_SEL_MXT
    pop ds
    mov bh, 0                       ; (a row's owner and BOUND bytes as BX)
    mov si, mega_wtab
.l:
    mov di, [si]
    or di, di
    jz .n
    cmp [si+2], bx                  ; the caller's, and UNBOUND: a BOUND window
    jne .n                          ; (SEG_BWIN) is its owner's alone to aim
    and di, 0xFFF8
    test byte [es:di+5], 8          ; a CODE window (SEG_TYPE) is never a
    jnz .n                          ; match for a data one's question
    cmp [es:di+2], ax
    jne .n
    cmp [es:di+4], dl
    jne .n
    cmp [es:di], cx
    jne .n
    mov di, [si]                    ; the selector
    jmp short .o
.n:
    add si, 4
    cmp si, mega_wtab_end
    jb .l
    xor di, di
.o:
    pop es
    pop ds
    pop si
    ret

; mega_wset - DX:AX = a base, CX = a limit, BL = the owner, SI = the
; caller's window to re-aim (0 = none), DI = a match (0 = none) -> CF = 0 and
; AX = the selector: SI re-aimed when it is the owner's window; else the
; match; else a new entry and a row of mega_wtab. CF = 1, AX = 1 no LDT
; entry or no row. Clobbers DI, SI and BH
;
; THE CALLER'S OWN WINDOW FIRST, the match only when it named none. The match
; came first, and a re-aim that landed exactly where ANOTHER of the caller's
; windows already pointed was answered with that other window - so two words
; the caller holds named ONE descriptor, and re-aiming the second moved the
; first with it. The C64 re-aims its three ROM-bank windows in turn after its
; carve moves (c64_rbset), and a move of 5000h bytes - exactly KERNAL's
; offset less CHARGEN's - left KERNAL's window on CHARGEN: the 6510 fetched
; its reset code out of the character set and jammed (KERN-MEGA-PLAN 14.80)
mega_wset:
    or si, si
    jz .nm
    push di
    push dx
    mov dx, si
    call mega_wslot                 ; DI = SI's row
    pop dx
    jc .nown
    push ds
    push word MEGA_SEL_MXT
    pop ds
    cmp [di+2], bl
    jne .wx
    cmp byte [di+3], 0              ; ...and UNBOUND, or BOUND and aimed
    je .wx                          ; INSIDE a block OF ITS OWNER'S: re-bound
    call mega_bown                  ; there, reach clipped and the block
    jc .wn                          ; flagged as SEG_BWIN's. Another's block,
    call mega_wbind                 ; or outside every block, where it would
.wn:                                ; be freed and moved with no block
    sbb bh, bh                      ; (14.135), gets a fresh window
.wx:
    pop ds
    jne .nown                       ; (14.137: WIN16's GlobalReAlloc carries
    pop di                          ; a program's window to another arena)
    mov di, si                      ; (the match: not wanted)
    and di, 0xFFF8
    push es
    push word MEGA_SEL_LDTD
    pop es
    pushf
    cli
    mov [es:di], cx                 ; RE-AIMED: limit and base
    mov [es:di+2], ax
    mov [es:di+4], dl
    popf
    pop es
    mov di, si                      ; (DI is spent: the answer's way out)
    jmp short .ans
.nown:
    pop di
.nm:
    or di, di
    jz .new
.ans:
    mov ax, di
    clc
    ret
.new:
    mov bh, 0                       ; not bound (BX: the callers' to keep)
                                    ; ...and on into mega_wnew

; mega_wnew - DX:AX = a base, CX = a limit, BL = the owner, BH = 1 BOUND or
; 0 -> CF = 0 and AX = a FRESH data selector there, recorded in a free row of
; mega_wtab; CF = 1, AX = 1 no row or no LDT entry. Clobbers SI. mega_wset's
; tail and mega_segfv.bw's: one body for the two (kern_mega size pass 2)
mega_wnew:
    push es
    push word MEGA_SEL_MXT
    pop es
    mov si, mega_wtab               ; a free row first...
.r:
    cmp word [es:si], 0
    je .rf
    add si, 4
    cmp si, mega_wtab_end
    jb .r
.none:
    mov ax, 1                       ; none
    stc
    jmp short .o
.rf:
    push bx
    mov bl, 0x92
    call mega_ldt_alloc             ; ...then the entry
    pop bx
    jc .none
    mov [es:si], ax
    mov [es:si+2], bx               ; the owner and BOUND (CF = 0, kept)
.o:
    pop es
    ret

; mega_wslot - DX = a selector -> CF = 0 and DI = its row in mega_wtab (read
; it through MEGA_SEL_MXT); CF = 1 it is no window. Clobbers nothing else
mega_wslot:
    push ds
    push word MEGA_SEL_MXT
    pop ds
    mov di, mega_wtab
.l:
    cmp [di], dx
    je .o                           ; (CF = 0)
    add di, 4
    cmp di, mega_wtab_end
    jb .l
    stc
.o:
    pop ds
    ret

; mega_blkof - DX:AX = a linear address -> CF = 0, DI:SI = the base of the
; block that holds it - a POOL block, or a CONVENTIONAL claim (KERN-MEGA-
; MEMORY-PLAN MC7.4) - and DX:AX = its end; CF = 1 it is in neither. A pool
; block's entry is left in BX (0 for a claim). ES = the tables' tail.
; Clobbers nothing else
mega_blkof:
    push cx
    cmp dx, MEGA_XPOOL >> 16
    jb .conv
    call mx_rel                     ; AX = its KB from the pool's base
    jc .no
    push si
    call mx_inblk                   ; SI = the block
    mov bx, si
    pop si
    jc .no
    mov ax, [es:bx+MX_OFF]
    call mx_kblin
    mov di, dx
    mov si, ax                      ; DI:SI = the block's base
    mov ax, [es:bx+MX_OFF]
    add ax, [es:bx+MX_KB]
    call mx_kblin                   ; DX:AX = its end
    clc
    jmp short .o
.conv:
    shr ax, 4
    shl dx, 12
    or ax, dx                       ; AX = its paragraph
    mov si, mem_tab
.l:
    mov cx, [ss:si+MC_SEG]
    jcxz .n
    cmp ax, cx
    jb .n
    mov dx, cx
    add dx, [ss:si+MC_PARA]
    cmp ax, dx
    jb .f
.n:
    add si, MC_SIZE
    cmp si, mem_tab + MEM_MAX * MC_SIZE
    jb .l
.no:
    stc
    jmp short .o
.f:
    mov ax, dx
    shl ax, 4
    shr dx, 12                      ; DX:AX = the claim's end
    mov si, cx
    mov di, cx
    shl si, 4
    shr di, 12                      ; DI:SI = its base
    xor bx, bx
.o:
    pop cx
    ret

; mega_bclip - DX:AX = a base, CX = a limit -> CF = 0 when the base lies in a
; block (mega_blkof's: the pool's, or a conventional claim's), CX clipped so
; the reach ends at the block's end; CF = 1 in none. Clobbers nothing else
mega_bclip:
    push ax
    push bx
    push dx
    push si
    push di
    push ax
    push dx
    push es
    MXT_ES                          ; (mega_blkof reads the tables' tail)
    call mega_blkof                 ; DX:AX = the block's end
    pop es
    pop di
    pop si                          ; DI:SI = the base asked for
    jc .o
    sub ax, si
    sbb dx, di                      ; DX:AX = bytes to its end
    jnz .yes                        ; 64KB or more: CX stands
    dec ax
    cmp cx, ax
    jbe .yes
    mov cx, ax                      ; clipped at the block's end
.yes:
    clc
.o:
    pop di
    pop si
    pop dx
    pop bx
    pop ax
    ret

; mega_padd - DX:AX += SI paragraphs, as the windows' four sums wrote it out
; (SEG_AT, SEG_SUB, SEG_TILE, SEG_HND: the carry out of AX into DL alone,
; kern_mega size pass 3). Clobbers nothing else
mega_padd:
    push si
    shl si, 4
    add ax, si
    pop si
    adc dl, 0
    shr si, 12
    add dx, si
    ret

; mega_bfmap - A BRIDGE'S PIECES (KERN-MEGA-PLAN 14.169, SPEC.md 50.3.5): DI:SI
; = the base of the selector a place is asked from, DX:AX = that base + the
; offset asked for, CX = a reach - 1. When the base lies in a BRIDGED claim's
; pool piece (MX_FBRIDGE), the claim is two runs of memory and a sum past the
; piece's end - the CUT - lands in whatever pool memory follows it: DX:AX
; becomes the same offset past the cut in the conventional piece, and CX is
; clipped at the end of the piece the place is in (a reach across the cut is
; two pieces no one segment can be). CF = 1: past the conventional piece's
; end as well. Anything else comes back as it went, CF = 0. Keeps the rest
mega_bfmap:
    cmp di, MEGA_XPOOL >> 16
    jae .pool
    clc                             ; below the pool: no bridge's piece
    ret
.pool:
    push bx
    push si
    push di
    push bp
    push es
    push dx
    push ax                         ; [ss:bp] = the place
    mov bp, sp
    mov ax, si
    mov dx, di
    MXT_ES
    call mega_blkof                 ; BX = a pool block's entry, DX:AX = its
    jc .same                        ; end
    test byte [es:bx+MX_FL], MX_FBRIDGE
    jz .same
    mov si, [bp]
    mov di, [bp+2]                  ; DI:SI = the place
    cmp di, dx
    jb .left
    ja .conv
    cmp si, ax
    jb .left                        ; before the cut: clipped at it
.conv:
    sub si, ax
    sbb di, dx                      ; DI:SI = bytes past the cut
    mov ax, [es:bx+MX_AUX]
    call mega_selbase               ; DX:AX = the conventional piece's base
    jc .past
    add si, ax
    adc di, dx
    mov [bp], si
    mov [bp+2], di                  ; the place, in it
    call mega_blkof                 ; DX:AX = its end
    jc .past
.left:
    sub ax, [bp]
    sbb dx, [bp+2]                  ; DX:AX = bytes from the place to the end
    jb .past
    jnz .same                       ; 64KB or more: CX stands
    or ax, ax
    jz .past
    dec ax
    cmp cx, ax
    jbe .same
    mov cx, ax
.same:
    CLC_OR_STC .past                ; (its callers read CF alone)
    pop ax
    pop dx
    pop es
    pop bp
    pop di
    pop si
    pop bx
    ret

; mega_wbind - DX:AX = a BOUND window's base, CX = its reach: CF = 0 when the
; base lies in a block - a conventional claim or a pool block - with CX clipped
; at that block's end, and a pool block flagged MX_FWIN, so it moves with the
; rate hook held off as an OSAPI_XMEM_RUN block does (mx_cpflags). The flag is
; STICKY for the block's life: SEG_FREE and the owner's end leave it, and the
; entry's next take clears it (mx_alloc's MX_OWN/MX_FL word). What it costs once
; the window is gone is a move with the hook held off, the safe side, so no
; walk is spent on it (14.135). CF = 1 in no block. Keeps all but CX. SEG_BWIN
; making one and mega_wset re-binding one (14.137) are the two callers
mega_wbind:
    call mega_bclip                 ; CX = the reach; CF = 1 in no block
    jc .o
    push ax
    push bx
    push dx
    push si
    push di
    push es
    MXT_ES                          ; (mega_blkof reads the tables' tail)
    call mega_blkof                 ; BX = a pool block's entry, 0 a claim's
    or bx, bx                       ; (CF = 0 both ways: `or` clears it)
    jz .c
    or byte [es:bx+MX_FL], MX_FWIN
.c:
    pop es
    pop di
    pop si
    pop dx
    pop bx
    pop ax
.o:
    ret

; mega_bown - DX:AX = a base, BL = a window's owner (mega_segown's) -> CF = 0
; the block it lies in is that owner's: a conventional claim recorded under
; the slot or the package's segment (I_SPTR: mem_own records a package's
; own claims under it), a pool block under 0A0h | slot (a claim) or the bare slot (its
; OSAPI_XMEM_ALLOC block), or a driver's pool block under its 0C0h | row. A
; REGION (80h | slot) is not a block a window binds into. CF = 1 someone
; else's, nobody's, or in no block - so neither mega_wset's re-bind nor
; SEG_BWIN binds a window into another package's memory (14.137, 14.139; the
; rule 14.135 made for SEG_FREE). Keeps all
mega_bown:
    push ax
    push bx
    push cx
    push dx
    push si
    push es
    cmp bl, 0xFF
    je .no
    cmp dx, MEGA_XPOOL >> 16
    jb .conv
    MXT_ES                          ; (the tables' tail)
    call mx_rel                     ; AX = its KB from the pool's base
    jc .no
    call mx_inblk                   ; SI = the block
    jc .no
    mov al, [es:si+MX_OWN]
    cmp al, bl                      ; a driver's 0C0h | row, or the slot's
    je .yes                         ; OWN OSAPI_XMEM_ALLOC block (owner the
    cmp bl, 0xC0                    ; bare slot: the Video Player's run,
    jae .no                         ; 14.139)...
    or bl, 0xA0                     ; ...or a claim it took above 1MB
    cmp al, bl
    je .yes
.no:
    stc
    jmp short .o
.conv:
    cmp bl, 0xC0                    ; (a driver's conventional claim: not
    jae .no                         ;   matched, so a fresh window)
    shr ax, 4
    shl dx, 12
    or ax, dx                       ; AX = its paragraph
    mov si, mem_tab
.l:
    mov cx, [ss:si+MC_SEG]
    jcxz .n
    cmp ax, cx
    jb .n
    add cx, [ss:si+MC_PARA]
    cmp ax, cx
    jb .f
.n:
    add si, MC_SIZE
    cmp si, mem_tab + MEM_MAX * MC_SIZE
    jb .l
    jmp short .no
.f:
    xor bh, bh
    mov ax, [ss:si+MC_OWN]          ; the slot (a claim the kernel made for
    cmp ax, bx                      ; the instance)...
    je .yes
    cmp bl, INST_MAX
    jae .no
    shl bx, 5                       ; ...or THE PACKAGE'S SEGMENT, which is
    cmp ax, [bx+inst_tab+I_SPTR]    ; what every claim it makes itself is
    jne .no                         ; recorded under (mem_own, SPEC.md 50.2;
.yes:                               ; mega_fown reads both): matched against
    clc                             ; the slot alone, a package's own claim
.o:                                 ; was nobody's and SEG_BWIN refused it
    pop es                          ; on a 1MB machine (14.139's follow-up)
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; mega_segtile - SEG_TILE's body (mega_segf, SPEC.md 124.31.2): DX = a
; selector of the caller's based in a claim or a pool block, AX = a paragraph
; offset into it, CX = a count of 64KB tiles -> CF = 0, DX = the first of CX
; data selectors, each 8 above the last and based 64KB further on, the last
; cut at the block's end, DPL 3 (14.144). Fresh entries, never a match (a
; SUB's question is 92h, so mega_dfind passes them by); based in the block,
; they move with it (mx_desc, mega_mpmovef) and go with it (mx_dfree,
; mega_mpfreef), as a SUB does. It is what a Windows program's huge pointer,
; __AHINCR = 8, steps through. CF = 1, AX = 1 no run of CX free entries (or
; CX = 0), 2 the null selector, 3 a tile in no block; DX kept
mega_segtile:
    push ax
    push bx
    push cx
    push si
    push di
    push bp
    push es
    push dx                         ; (the caller's, for a refusal)
    mov bp, cx                      ; BP = the tiles
    mov si, ax                      ; SI = the paragraph offset
    or bp, bp
    jz .one
    mov ax, dx
    call mega_selbase               ; DX:AX = the segment's base
    jc .null
    push dx                         ; [the base, for a bridge's pieces]
    push ax
    call mega_padd                  ; DX:AX = the first tile's base
    pop si
    pop di                          ; DI:SI = the base asked from
    push dx                         ; A BRIDGE (14.169): the first tile and
    push ax                         ; the last mapped to the pieces they are
    add dx, bp                      ; in, and refused unless ONE piece holds
    dec dx                          ; every tile - a tile is 64KB of one run
    mov cx, 0xFFFF                  ; of memory, and the last may be cut at
    call mega_bfmap                 ; the claim's end but not at the cut
    mov bx, dx                      ; (BX = the last tile's high word)
    pop ax
    pop dx
    jc .nb
    cmp bx, MEGA_XPOOL >> 16
    jb .tcv
    inc cx                          ; in the pool and cut short: only a
    jnz .nb                         ; bridge's piece is (at the cut)
.tcv:
    call mega_bfmap                 ; DX:AX = the first tile's base, mapped
    jc .nb
    inc bx                          ; ...and the last must be BP - 1 tiles
    sub bx, bp                      ; on from it in the same piece
    cmp bx, dx
    jne .nb
    push dx                         ; the last tile in a block too, or none
    add dx, bp
    dec dx
    mov cx, 0xFFFF
    call mega_bclip
    pop dx
    jc .nb
    call mega_bclip
    jnc .go
.nb:                                ; THE REASONS, one chain (kern_mega size
    mov al, 3                       ; pass 3, mega_segf's): a tile in no block
    SKIPF2
.null:
    mov al, 2                       ; the null selector
    SKIPF2
.one:
    mov al, 1                       ; no run of CX free entries, or CX = 0
    cbw
    pop dx
    pop es
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    add sp, 2                       ; the caller's AX: the reason instead
    stc
    retf
.full:
    popf
    jmp short .one
.go:
    push word MEGA_SEL_LDTD
    pop es
    pushf
    cli                             ; the scan and the claim are one step
    mov bx, MEGA_LDT_FREE0 * 8      ; BX = a run's first entry
.scan:
    mov di, bx
    mov cx, bp
.chk:
    cmp di, [ss:mega_ldte]
    jae .full
    cmp byte [es:di+5], 0
    jne .skip
    add di, 8
    loop .chk
    mov di, bx                      ; a run of BP: each its 64KB, in order
    mov cx, bp
.put:
    push cx
    mov cx, 0xFFFF
    call mega_bclip                 ; CX = this tile's limit
    mov [es:di], cx
    mov [es:di+2], ax
    mov [es:di+4], dl
    mov byte [es:di+5], 0xF2        ; DPL 3: a handle descriptor's (14.144)
    mov word [es:di+6], 0
    pop cx
    add di, 8
    inc dx                          ; the next 64KB
    loop .put
    popf
    lea dx, [bx+4]
    add sp, 2
    pop es
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    clc
    retf
.skip:
    lea bx, [di+8]
    jmp short .scan

; mega_segh - SEG_HND's body (mega_segf, SPEC.md 50.6.11, 124.31.3): SI = a
; selector based in a claim or a pool block, AX = a paragraph offset into it,
; CX = bytes (0 = 64KB), DX = a HANDLE descriptor to re-aim, or 0 for a new
; one -> CF = 0, DX = it, based there and reaching CX clipped at that block's
; end. SI = 0 frees DX. A handle descriptor is a Windows handle's selector:
; one per global block, re-aimed in place when the block grows or moves, so
; the selector a program holds follows it and an overrun past its length
; faults. It is a SUB's data descriptor with byte 6's AVL bit set (MEGA_HAVL:
; the 386's bit for software, and a word a 286 never reads), so mega_dfind
; never answers it for a SUB and re-aiming one moves nobody else's. It is a
; DPL 3 data segment (14.144), so the program may hold it with RPL 3 - odd, as
; a Windows program's global selectors were - and nobody may load it into SS
; at CPL 0 (SS wants DPL = CPL). Based in its block, the compactor rebases it
; (mx_desc) and the block's free takes it, as a tile's. CF = 1: AX = 1 no free
; entry, 3 the base in no block, 4 DX not a handle descriptor; DX kept
MEGA_HAVL   equ 0x10                ; a handle descriptor's mark, in byte 6
mega_segh:
    push bx
    push cx
    push si
    push di
    push ax
    push dx
    push es                         ; ES = the LDT throughout (kern_mega size
    push word MEGA_SEL_LDTD         ; pass 3: it was loaded three times)
    pop es
    mov bx, sp                      ; [ss:bx+2] = DX, [ss:bx+4] = AX
    or dx, dx
    jz .base
    mov di, dx                      ; DX: an LDT entry marked a handle's
    and di, 0xFFF8
    test dl, 4
    jz .not
    cmp di, MEGA_LDT_FREE0 * 8
    jb .not
    cmp di, [ss:mega_ldte]
    jae .not
    test byte [es:di+6], MEGA_HAVL
    jz .not
    or si, si
    jnz .base
    pop es                          ; (the caller's ES at the free: mega_ldt_free
    mov ax, dx                      ; nulls it when it is the one freed, 14.46)
    call mega_ldt_free
    jmp short .ok1
.full:                              ; THE REASONS, one chain (kern_mega size
    mov al, 1                       ; pass 3, mega_segf's): no free entry
    SKIPF2
.nb:
    mov al, 3                       ; the base in no block
    SKIPF2
.not:
    mov al, 4                       ; DX not a handle descriptor
    cbw
    pop es
    pop dx
    add sp, 2                       ; the caller's AX: the reason instead
    pop di
    pop si
    pop cx
    pop bx
    stc
    retf
.base:
    mov ax, si
    call mega_selbase               ; DX:AX = SI's base
    jc .nb
    push dx                         ; [the base, for a bridge's pieces]
    push ax
    mov si, [ss:bx+4]               ; ...+ the paragraphs
    call mega_padd
    dec cx                          ; the limit (0 - 1 = 64KB)
    pop si
    pop di                          ; DI:SI = the base asked from
    call mega_bfmap                 ; a BRIDGE: the piece it is in (14.169)
    jc .nb
    call mega_bclip                 ; ...clipped at the block's end
    jc .nb
    mov di, [ss:bx+2]
    or di, di
    jnz .re
    push bx
    mov bl, 0xF2                    ; DATA AT DPL 3 (KERN-MEGA-PLAN 14.144):
    call mega_ldt_alloc             ; AX = a new one... loadable with RPL 3,
    pop bx                          ; so WIN16 hands it out ODD, as Windows
    jc .full                        ; did; at CPL 0 any RPL loads it
    mov [ss:bx+2], ax
    mov di, ax
    and di, 0xFFF8
    mov byte [es:di+6], MEGA_HAVL   ; ...marked a handle's
    jmp short .ok
.re:
    and di, 0xFFF8
    pushf
    cli
    mov [es:di], cx
    mov [es:di+2], ax
    mov [es:di+4], dl
    popf
.ok:
    pop es
.ok1:
    pop dx
    pop ax
    pop di
    pop si
    pop cx
    pop bx
    clc
    retf

; mega_segaim - SEG_AIM's body (mega_segf): DX = a BOUND window of the caller's
; (SEG_BWIN), CX:AX = a byte offset into its block -> CF = 0, DX = the same
; window, its base the block's + the offset and its reach 64KB or to the
; block's end, AX = 0, the offset to use in it. CF = 1, AX = 4 not a bound
; window of the caller's, 5 the offset at or past the block's end; DX kept.
; LEGAL IN AN FSXF_RATE HOOK (SPEC.md 53.2.2's exception for this verb): IF is
; never set, nothing is locked or waited on, no task can run, and the whole
; call - the cell's own frame included - is about 40 bytes of the caller's
; stack. The block is found afresh each call, so a move between two aims is
; followed
mega_segaim:
    push bx
    push cx
    push si
    push di
    push ax                         ; [the offset's low word]
    push dx
    call mega_segown                ; BL = the caller's owner (ES its DS)
    push es                         ; ES = the tables' tail until the write
    mov ax, MEGA_SEL_MXT            ; (kern_mega size pass 2), the caller's
    mov es, ax                      ; back off the stack at the end
    mov di, mega_wtab               ; DX's row: mega_wslot's walk, written
.ws:                                ; here so the rate hook's verb pays no
    cmp [es:di], dx                 ; call for it - and the segment load the
    je .wf                          ; tail costs is paid back with the cycles
    add di, 4                       ; to spare (the call, a `mov`, and a
    cmp di, mega_wtab_end           ; push/pop of CX round mega_selbase,
    jb .ws                          ; which keeps CX)
    jmp short .not
.wf:
    mov bh, 1                       ; BOUND (byte 3: mega_wnew's BH, 0 or 1)
    cmp [es:di+2], bx               ; and the caller's: one compare (kern_mega
    jne .not                        ; size pass 3)
    mov ax, dx
    call mega_selbase               ; DX:AX = where it is aimed now...
    call mega_blkof                 ; ...DI:SI = its block, DX:AX = the end
    jc .not
    mov bx, sp
    add si, [ss:bx+4]               ; the base + the offset (CX:[bx+4])
    adc di, cx
    jc .past
    sub ax, si
    sbb dx, di                      ; bytes from the new base to the end
    jc .past
    or dx, dx
    mov cx, 0xFFFF
    jnz .lim                        ; 64KB or more
    xchg ax, cx
    jcxz .past                      ; exactly at the end
    dec cx
.lim:
    mov bx, [ss:bx+2]               ; the window
    and bx, 0xFFF8
    push word MEGA_SEL_LDTD
    pop es
    pushf
    cli
    mov [es:bx], cx
    mov [es:bx+2], si
    xchg ax, di                     ; (DI is the unwind's, popped below)
    mov [es:bx+4], al
    popf
    xor ax, ax                      ; the offset to use in it, CF = 0 - and
.u:                                 ; ONE unwind for both arms (kern_mega
    pop es                          ; size pass 3) that writes NO flag: the
    pop dx                          ; caller's AX goes by a `pop` into DI,
    pop di                          ; restored next - never `add sp, 2`,
    pop di                          ; which cleared the refusal's CF (the
    pop si                          ; pass's final-pass defect: SEG_AIM
    pop cx                          ; answered AX = 5 with CF = 0)
    pop bx
    retf
.past:
    mov al, 5                       ; the offset at or past the block's end
    SKIPF2
.not:
    mov al, 4                       ; not a bound window of the caller's
    cbw
    stc
    jmp short .u

; mx_inblk - AX = a KB from the pool's base, ES = the tables' tail -> CF = 0
; and SI = the live block that holds it; CF = 1 none. Clobbers nothing else.
; (mega_sblk, its other caller, had none and went in kern_mega size pass 2)
mx_inblk:
    push cx
    mov si, mx_tab
.l:
    cmp word [es:si+MX_KB], 0
    je .n
    mov cx, [es:si+MX_OFF]
    cmp ax, cx
    jb .n
    add cx, [es:si+MX_KB]
    cmp ax, cx
    jb .o                           ; (CF = 1 there: inverted below)
.n:
    add si, MX_BLKSZ
    cmp si, mx_tab_end
    jb .l                           ; (CF = 0 out of the walk: inverted too)
.o:
    cmc
    pop cx
    ret

; mega_dfind - DX:AX = a base, CX = a limit, BL = an access byte -> CF = 0
; and AX = an allocator descriptor already exactly that, never a window or
; a handle; CF = 1 none, AX kept. BH spent (SEG_SUB's and mega_subsegf's, its
; two callers: kern_mega size pass 3); clobbers nothing else
mega_dfind:
    push di
    push es
    push word MEGA_SEL_LDTD
    pop es
    mov di, MEGA_LDT_FREE0 * 8
.l:
    mov bh, [es:di+5]
    xor bh, bl
    shr bh, 1                       ; (bit 0: the ACCESSED bit the CPU sets)
    jnz .n
    cmp [es:di+2], ax
    jne .n
    cmp [es:di+4], dl
    jne .n
    cmp [es:di], cx
    jne .n
    test byte [es:di+6], MEGA_HAVL  ; ...no HANDLE descriptor (SEG_HND),
    jnz .n                          ;   which its holder re-aims, and
    push dx                         ; ...AND NO WINDOW (SPEC.md 50.6.11): a
    push di                         ; window is its owner's to re-aim, and
    lea dx, [di+4]                  ; one left over this very base answered
    call mega_wslot                 ; as a SUB moved that SUB at its next
    pop di                          ; aim (KERN-MEGA-PLAN 14.128)
    pop dx
    jnc .n
    lea ax, [di+4]                  ; (CF = 1 here: inverted below)
    jmp short .o
.n:
    add di, 8
    cmp di, [ss:mega_ldte]
    jb .l                           ; (CF = 0 out of the walk: inverted too)
.o:
    cmc
    pop es
    pop di
    ret

; -----------------------------------------------------------------------------
; A CONVENTIONAL CLAIM'S PAIR (KERN-MEGA-MEMORY-PLAN MC7.4). In protected mode
; every mem_tab record has a code/data pair over its block, the DATA selector
; in mem_sel at the record's index and the CODE half at data - 8 for every
; claim. These keep the pair in step with the record: made at the publish and
; at the switch, re-aimed when the record's base or length changes, freed
; with the record, rebased when the compactor moves the block. Each is FAR
; (memory.inc is `.cold`), DS = KDATA, SI = the record, and keeps every
; register; the callers test [mega_on] first
; -----------------------------------------------------------------------------

; mega_ishif - FAR (MEGA_ISHI): AX = a value -> CF = 0 it is a POOL selector,
; an allocator LDT selector whose base is at or above 1MB; CF = 1 anything
; else. Clobbers AX
mega_ishif:
    push dx
    test al, 4
    jz .no
    cmp ax, MEGA_LDT_FREE0 * 8
    jb .no
    call mega_selbase               ; DX:AX = its base (CX kept)
    jc .no
    cmp dl, MEGA_XPOOL >> 16        ; CF = 1 below the pool: the answer
    SKIPAL1                         ; (AL is spent; the flags pass)
.no:
    stc
    pop dx
    retf

; mega_mpix - SI = a mem_tab record -> BX = its mem_sel slot's offset in
; the tables' tail (read it through MEGA_SEL_MXT). Clobbers nothing else
mega_mpix:
    push ax
    push dx
    mov ax, si
    sub ax, mem_tab
    xor dx, dx
    mov bx, MC_SIZE
    div bx                          ; AX = the record's index
    shl ax, 1
    add ax, mem_sel
    xchg ax, bx
    pop dx
    pop ax
    ret

; mega_mpbase - SI = a record -> DX:AX = its base, CX = its limit (64KB at
; most: a block over 64KB is reached in windows, step 5.7). Clobbers nothing
; else
mega_mpbase:
    mov ax, [ss:si+MC_SEG]
    call mega_p2lin
    mov cx, [ss:si+MC_PARA]
    cmp cx, 0x1000
    jb .l
    mov cx, 0x1000
.l:
    shl cx, 4
    dec cx                          ; (0x1000 paragraphs: 0xFFFF)
    ret

; mega_mpnewf - FAR: a pair for record SI -> CF = 0 made (or there already);
; CF = 1 no two adjacent LDT entries free, nothing changed
mega_mpnewf:
    push ax
    push bx
    push cx
    push dx
    push es
    MXT_ES
    call mega_mpix                  ; BX = the slot
    cmp word [es:bx], 0
    jne .o                          ; (one already: the switch's pass; the
    push bx                         ; compare with 0 left CF = 0)
    call mega_mpbase
    call mega_ldt_alloc2            ; AX = the code half
    pop bx
    jc .o
    add ax, 8                       ; (CF = 0: the data half exists)
    mov [es:bx], ax                 ; the DATA half is the claim's value
.o:
    pop es
    pop dx
    pop cx
    pop bx
    pop ax
    retf

; mega_mpsyncf - FAR: record SI's base or length changed -> its pair is
; re-aimed at the block as it is now (a regrow, a re-home's trim)
mega_mpsyncf:
    push ax
    push bx
    push cx
    push dx
    push di
    push es
    MXT_ES
    call mega_mpix
    mov di, [es:bx]
    or di, di
    jz .o
    call mega_mpbase
    push word MEGA_SEL_LDTD
    pop es
    and di, 0xFFF8
    pushf
    cli
    mov [es:di], cx                 ; the data half...
    mov [es:di+2], ax
    mov [es:di+4], dl
    mov [es:di-8], cx               ; ...and the code half, the same window
    mov [es:di-8+2], ax
    mov [es:di-8+4], dl
    popf
.o:
    call mega_mpgap                 ; ...and what the change gave back
    pop es
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    retf

; mega_mpgap - record SI just shrank or moved its base (mega_mpsyncf) -> every
; allocator descriptor based in the FREE runs either side of it is free: a
; SUB, a SUBC pair or a bound window the package made past what it then gave
; back. mega_mpfreef's mega_cdfree takes only what is inside the record, so
; those outlived the claim they were cut from - never freed, and the next
; claim placed there had a stranger's descriptor based in it, which that
; claim's move then rebased and its free freed under the holder (KERN-MEGA-
; PLAN 14.135). Nothing else is based in free heap: a window and a mega_useg
; row are a physical segment's and mega_cdin leaves them, and every kernel
; segment is a GDT entry the walk never reaches. DS = KDATA, IF = 0 (the
; record's change). Clobbers nothing
mega_mpgap:
    pusha
    mov ax, [ss:si+MC_SEG]          ; AX = the base
    mov dx, ax
    add dx, [ss:si+MC_PARA]         ; DX = the end
    mov bx, [mem_base]              ; BX = the run below starts here...
    mov cx, [mem_top]               ; CX = ...and the run above ends here,
    mov di, mem_tab                 ; or at the nearest claim either side
.l:
    cmp di, si
    je .n
    mov bp, [ss:di+MC_SEG]
    or bp, bp
    jz .n
    cmp bp, dx
    jb .lo
    cmp bp, cx                      ; a claim above: the nearest ends the run
    jae .n
    mov cx, bp
    jmp short .n
.lo:
    add bp, [ss:di+MC_PARA]         ; a claim below: the highest end starts it
    cmp bp, ax
    ja .n
    cmp bp, bx
    jbe .n
    mov bx, bp
.n:
    add di, MC_SIZE
    cmp di, mem_tab + MEM_MAX * MC_SIZE
    jb .l
    sub cx, dx                      ; the run above, paragraphs
    jbe .h
    xchg ax, dx
    call mega_cdfree                ; (AX = its paragraph, CX = its length)
    xchg ax, dx
.h:
    mov cx, ax                      ; the run below
    sub cx, bx
    jbe .o
    mov ax, bx
    call mega_cdfree
.o:
    popa
    ret

; mega_mpfreef - FAR: record SI is going -> its pair is free, and so is every
; other allocator DATA descriptor based in its block (OSAPI_SEG's SUBs, which
; go with their claim as a pool block's do: mx_dfree's rule)
mega_mpfreef:
    push ax
    push bx
    push cx
    push dx
    call mega_mpix
    xor ax, ax
    push es                         ; (ES the caller's again before the frees:
    MXT_ES                          ; mega_ldt_free's 14.46 test reads it)
    xchg ax, [es:bx]                ; the slot is empty from here
    pop es
    or ax, ax
    jz .o
    call mega_ldt_free              ; the data half (AX kept)...
    sub ax, 8
    call mega_ldt_free              ; ...and the code half
    mov ax, [ss:si+MC_SEG]
    mov cx, [ss:si+MC_PARA]
    call mega_cdfree                ; ...and any SUB inside it
.o:
    pop dx
    pop cx
    pop bx
    pop ax
    retf

; mega_mpmovef - FAR: the compactor moved record SI's block from paragraph AX
; to the record's MC_SEG now -> every allocator descriptor based in the OLD
; block is rebased by the move, the pair and any SUB alike (mx_desc's rule for
; a pool block). One pass with interrupts off: the copy before it is done
mega_mpmovef:
    push ax
    push bx
    push cx
    push dx
    push di
    push es
    mov cx, [ss:si+MC_PARA]         ; CX = paragraphs
    mov bx, [ss:si+MC_SEG]
    sub bx, ax                      ; BX = the move in paragraphs, signed
    call mega_p2lin                 ; DL:AX = the old base; DH is free
    mov dh, bh                      ; (mega_cdin reads DL alone)
    sar dh, 4
    shl bx, 4                       ; DH:BX = the move in bytes, signed
    push word MEGA_SEL_LDTD
    pop es
    mov di, MEGA_LDT_FREE0 * 8
    pushf
    cli
.d:
    cmp byte [es:di+5], 0
    je .n
    call mega_cdin                  ; based in [DL:AX, + CX paragraphs)?
    jc .n
    add [es:di+2], bx
    adc [es:di+4], dh
.n:
    add di, 8
    cmp di, [ss:mega_ldte]
    jb .d
    popf
    pop es
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    retf

; mega_rseg - AX = a REAL-MODE segment the BIOS handed back in ES or DS (a
; parameter table at F000h, a buffer) -> AX = a selector for it: itself on
; the GDT's identity map, a claim's base its pair's data half, anything else
; mega_useg's selector over its 64KB (KERN-MEGA-MEMORY-PLAN MC7's step 6: the
; identity map stops at `.cold`, so the segment alone loads nothing). AX = 0,
; the null selector, when there is none. Clobbers nothing else
mega_rseg:
    or ax, ax
    jz .r                           ; the null one
    cmp ax, 8 * 8                   ; GDT entries 1-7 are the kernel's own
    jb .u                           ; (LOW0, KDATA, the LDT, ODD ...) and no
    cmp ax, KERNEL_SEG              ; identity, and KERNEL_SEG's and
    je .u                           ; COLD_SEG's are CODE: segment 0030h or
    cmp ax, COLD_SEG                ; 0060h handed back loaded a descriptor
    jae .u                          ; with another base or no write (14.135)
    test al, 7
    jz .r                           ; the identity map's
.u:
    push dx
    mov dx, ax
    call mega_p2d
    jc .nu
    mov ax, dx
    pop dx
.r:
    ret
.nu:
    pop dx
    call mega_useg
    jnc .r
    xor ax, ax                      ; NONE (the table or the LDT full): the
    ret                             ; NULL selector, which the frame's `pop es`
                                    ; loads and a USE faults on, where the
                                    ; segment itself was a #GP at the pop in
                                    ; the reflection's own epilogue (14.135)

; mega_useg - AX = a real-mode segment at or above A000h (a frame buffer, a
; ROM) -> AX = the kernel's data selector over its 64KB, CF = 0: made the
; first time and the same one after (mega_ustab) - what the identity GDT used
; to answer for it before MC7.4 cut it. CF = 1, AX kept, when no LDT entry or
; row is free. Clobbers nothing else. A row names a PHYSICAL segment, so its
; selector is nobody's block's: mega_iswin answers it as a window, and a
; claim's free or move that it happens to lie in (mega_rseg also brings a
; segment inside a claim here) neither frees nor rebases it (14.135)
mega_useg:
    push bx
    push cx
    push dx
    push si
    push ds
    push word MEGA_SEL_MXT
    pop ds
    mov si, mega_ustab
.l:
    cmp [si], ax
    je .hit
    cmp word [si], 0
    je .new
    add si, 4
    cmp si, mega_ustab_end
    jb .l
.full:
    stc
    jmp short .o
.no:
    xchg ax, bx                     ; (AX kept: the segment again)
    jmp short .full
.new:
    mov bx, ax
    call mega_p2lin                 ; DX:AX = its base
    mov cx, 0xFFFF
    push bx
    mov bl, 0x92
    call mega_ldt_alloc
    pop bx
    jc .no
    mov [si], bx
    mov [si+2], ax                  ; ...and on: the row's selector is AX
.hit:
    mov ax, [si+2]                  ; (`clc`, not CLC_OR_STC: the hit is
    clc                             ; the reflection's, mega_rseg's)
.o:
    pop ds
    pop si
    pop dx
    pop cx
    pop bx
    ret


; mega_vwalk - AX = a STEP, a `.mega` near proc called with DI = each word
; that names a video or font SEGMENT, in a fixed order: VSEG's four, vid_tab's
; column, the live block's three, each display context's three, the
; full-screen modes' rows, the glyph table's (and the band's). mega_vfixall's
; step makes them selectors at the switch; the real-mode bracket's banks them
; and makes them segments again, and puts the bank back (fsx.inc, SPEC.md
; 53.2.3) - so the bracket's bank is exactly as long as this walk, and
; fsx.inc's FSX_RBN counts it. Clobbers AX CX DI; the step may use SI and DX
mega_vwalk:
    push bx
    mov bx, ax
    mov di, k_vsa
    mov cx, 4
.v:
    call bx
    inc di
    inc di
    loop .v
%if k_vsf - k_vsa != 6
 %error "mega_vwalk steps VSEG's four words as one run"
%endif
%ifdef GFX_VGA
    mov di, vid_tab
%else
    mov di, vid_tab + VID_REC       ; (row 0 is no row on a build with no
%endif                              ; VGA renderer: viddet.inc)
.t:
    call bx
    add di, VID_REC
    cmp di, vid_tab_end
    jb .t
    mov di, vid_seg
    call bx
    mov di, vid_rseg
    call bx
    mov di, vid_tseg
    call bx
    mov di, vid_ctx
    mov cx, VID_NDISP_MAX
.c:
    call bx
    add di, vid_rseg - vid_seg
    call bx
    add di, vid_tseg - vid_rseg
    call bx
    add di, VID_CTX_SZ - (vid_tseg - vid_seg)
    loop .c
    mov di, fsx_mtab
    mov cx, FSXR_ROWS              ; (FSXM_VBE8 has no row: vx_fsx writes it)
.f:
    call bx
    add di, FSXR_SIZE
    loop .f
    mov di, font_seg
    call bx
%ifdef BANDCOMP
    mov di, bnd_seg
    call bx
%endif
    pop bx
    ret

; mega_cdin - ES:DI = a present descriptor, DL:AX = a block's base, CX = its
; paragraphs -> CF = 0 the descriptor's base lies in the block; CF = 1 not.
; Clobbers nothing
mega_cdin:
    push ax
    push bx
    push dx
    mov bx, [es:di+2]
    mov dh, [es:di+4]               ; DH:BX = the descriptor's base
    sub bx, ax
    sbb dh, dl                      ; DH:BX = its offset into the block
    jc .no                          ; below it
    cmp dh, 0x10
    jae .no                         ; 1MB or more in: past any CX
    shr bx, 4
    shl dh, 4
    or bh, dh                       ; BX = the offset's whole paragraphs,
    cmp bx, cx                      ; which is below CX exactly when the
    jae .no                         ; offset is below CX x 16 bytes
    mov ax, di                      ; ...unless it is an OSAPI_SEG WINDOW:
    call mega_iswin                 ; its owner's, wherever it is based
    cmc                             ; (CF = 0 a window -> "not in")
    SKIPAL1                         ; (AL is the frame's; the flags pass)
.no:
    stc
    pop dx
    pop bx
    pop ax
    ret

; mega_iswin - AX = a descriptor's offset in the LDT (index x 8) -> CF = 0
; it is an UNBOUND OSAPI_SEG window (a mega_wtab row, byte 3 clear); CF = 1
; anything else. Clobbers nothing.
;
; A WINDOW IS ITS OWNER'S AND NOBODY ELSE'S (SPEC.md 50.6.11): only its
; owner's end or SEG_FREE frees it, and only its owner re-aims it. Its base
; is a physical paragraph the owner CHOSE, and it may lie in any block at all
; - the C64's ROM-bank windows are based BELOW its ROM part, in whatever
; claim happens to sit there (apps/c64/c64cpu.inc's c64_rbset) - so the
; free or the move of the block it happens to be based in is not its event.
; Freeing it there handed the C64 a dead selector and jammed the 6510 at
; PC 0008 the moment another package's claim was freed (KERN-MEGA-PLAN
; 14.80); rebasing it would have pointed it at the wrong bytes. A SUB, a
; SUBC pair and a BOUND window (SEG_BWIN) are the block's, and still go
; with it. A mega_ustab row's selector answers CF = 0 too
%if mega_wtab != mega_ustab_end
 %error "mega_iswin walks mega_ustab straight on into mega_wtab"
%endif
mega_iswin:
    push si
    push di
    push ds
    push word MEGA_SEL_MXT
    pop ds
    mov si, mega_ustab              ; mega_useg's rows first: a PHYSICAL
.u:                                 ; segment's selector, its row's second
    mov di, [si+2]                  ; word, which no block owns either
    or di, di                       ; (KERN-MEGA-PLAN 14.135)
    jz .un
    xor di, ax
    and di, 0xFFF8
    jz .y                           ; (CF = 0: `and` clears it)
.un:
    add si, 4
    cmp si, mega_ustab_end
    jb .u                           ; ...and on into mega_wtab, which follows
.l:
    mov di, [si]
    or di, di
    jz .n
    xor di, ax
    and di, 0xFFF8
    jnz .n
    cmp byte [si+3], 0
    je .y                           ; (CF = 0)
.n:
    add si, 4
    cmp si, mega_wtab_end
    jb .l
    stc
.y:
    pop ds
    pop di
    pop si
    ret

; mega_cdfree - AX = a block's paragraph, CX = its paragraphs -> every
; allocator descriptor still present and based in it, data or code, is free. Clobbers
; nothing
mega_cdfree:
    push ax
    push dx
    push di
    push es
    call mega_p2lin                 ; DL:AX = the base
    push word MEGA_SEL_LDTD
    pop es
    mov di, MEGA_LDT_FREE0 * 8
.d:
    cmp byte [es:di+5], 0
    je .n
    call mega_cdin                  ; data or code: a SUBSEG twin too
    jc .n
    push ax
    lea ax, [di+4]
    call mega_ldt_free
    pop ax
.n:
    add di, 8
    cmp di, [ss:mega_ldte]
    jb .d
    pop es
    pop di
    pop dx
    pop ax
    ret

; mega_dklibf - FAR (DESK.DRV's LIB, 11.103.10): AX = DESK.DRV's code
; selector when its image is ABOVE 1MB, CX = the library's offset in it, DX =
; the library's bytes -> CF = 0 and DX = a code selector whose base is the
; library's own first byte, made once and kept in [mega_dklib] until the
; image is dropped (mega_dklibfree); CF = 1 none could be made. Its clients
; far-call it and read its magic through it, as they do the alias below 1MB.
; Clobbers nothing else
mega_dklibf:
    push ax
    push bx
    push cx
    mov bx, [mega_dklib]
    or bx, bx
    jnz .have
    pushf                           ; the image's base to the alias in one
    cli                             ; step: DESK.DRV's image moves (14.37)
    push dx
    call mega_selbase               ; DX:AX = the image's base (CX kept)
    add ax, cx
    adc dx, 0
    pop cx                          ; the library's bytes
    dec cx                          ; ...as a limit
    mov bl, 0x9A
    call mega_ldt_alloc
    sbb cx, cx                      ; CX = -1: no entry
    popf
    shr cx, 1                       ; (CF back)
    jc .out
    mov [mega_dklib], ax
    xchg ax, bx
.have:
    mov dx, bx
    clc
.out:
    pop cx
    pop bx
    pop ax
    retf

; mega_dklibfree - FAR: the library's selector goes with DESK.DRV's image.
; Clobbers nothing
section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
mega_dklibfree:
    push ax
    xor ax, ax
    xchg ax, [mega_dklib]
    or ax, ax
    jz .none
    call MEGA_SEL_CODE:mega_ldt_freef
.none:
    pop ax
    retf

mega_dklib  dw 0                    ; DESK.DRV's library above 1MB, 0 = none

mega_xsrc   dw 0, 0                 ; mega_lincopy's two linear ends
mega_xdst   dw 0, 0
mega_coldhi db 0                    ; 1: `.cold` runs above 1MB
mega_mfree  db 0                    ; 1: `.mega`'s rung is heap and `.mega` is
                                    ; NOT there - protected mode was refused
mega_cpry   db 0                    ; 1: mx_alloc has compacted once this call
mega_bfpart dw 0                    ; mega_claimfreef's answer: a bridge's
                                    ; conventional piece, 0 none (MC5)
mega_bfc    dw 0                    ; mega_hugebf's: the heap piece's selector,
mega_bfp    dw 0                    ; ...the pool piece's KB,
mega_bfbase dw 0, 0                 ; ...its base,
mega_bfown  db 0                    ; ...and the owner it is claimed under
MEGA_RESKB  equ 64                  ; THE CONVENTIONAL RESERVE a bridge leaves
                                    ; (KERN-MEGA-MEMORY-PLAN D8, 2's measure)
mega_mxflr  dw 0                    ; mx_alloc's floor, KB from the pool's
                                    ; base: 64 while a DOS trip claims its park
                                    ; and arena (the HMA is kern_dos's then),
                                    ; 0 otherwise (KERN-MEGA-MEMORY-PLAN MC4)

mega_infault db 0
mega_fbuf   db " kern_mega FAULT vv err eeee at cccc:iiii sp ssss - reboot "
            db 0
MEGA_FB_V   equ 17
MEGA_FB_E   equ 24
MEGA_FB_C   equ 32
MEGA_FB_I   equ 37
MEGA_FB_S   equ 45

%ifdef MEGA_E9
mega_mrm    db "kern_mega: ", 0     ; ...the debug port's line is the toast's
%endif
%ifndef MEGA_DIAG
            db 0                    ; PARITY PAD, never read: the switch's
%endif                              ; toast (23 bytes) went to the init tail
                                    ; (megainit.inc), and wm_pkgcall stays EVEN

section .mega

section .text

; -----------------------------------------------------------------------------
; THE DOORS BETWEEN `.text` AND `.mega` (KERN-MEGA-SEGMENTS-PLAN 3.6). A body
; called both near, from its own segment, and from the other one is entered
; there through four bytes of `call / retf`. tools/os88ovlchk.py refuses a near
; call across and a far call naming the wrong segment, which is what makes
; this list complete.
; -----------------------------------------------------------------------------
%ifdef MEGA_E9                      ; low bodies `.mega` calls...
mega_putsf:                         ; (a DS string: the kernel's CS reads it)
    call mega_puts
    retf
%endif
mega_pic_pmf:
    call mega_pic_pm
    retf
section .mega                       ; ...and `.mega` bodies low code calls,
mega_selbasef:                      ; every one of them in protected mode
    call mega_selbase
    retf
mega_p2df:
    call mega_p2d
    retf
mx_relallm:
    call mx_relall
    retf
mega_ldt_freef:
    call mega_ldt_free
    retf
mega_bownf:                         ; (SEG_TYPE's owner test, 14.142)
    call mega_bown
    retf
%ifdef MEGA_DIAG
mega_tellf:
    call mega_tell
    retf
%endif
mega_ivt_syncm:
    call mega_ivt_sync
    retf
; mega_imgnf - FAR (osapi_img_name's BX = 1 arm, KERN-MEGA-PLAN 14.70.3): AX =
; a pool block's KB offset -> CF = 0, SI = the segment word of the drv_tab,
; ss_row or mod_tab row whose image is based there, CH = 0 a driver / 1 a
; module (the caller's .name takes CH); CF = 1 none, AX kept (BX's copy, so the one caller banks
; nothing - kern_mega size pass 3, -7 there for +1 here). mega_xmcls's
; match - the row's selector, its LDT base, mx_rel - over every row that
; names an image. DS = KDATA. Keeps the rest
mega_imgnf:
    push bx
    push dx
    mov bx, ax                      ; BX = the offset wanted
    mov si, drv_tab + DRVR_SEG
.d:
    call .is
    je .drv
    add si, DRVR_SIZE
    cmp si, drv_tab + DRVR_SEG + DRV_MAX * DRVR_SIZE
    jb .d
    mov si, ss_row + DRVR_SEG
    call .is
    je .drv
    mov si, mod_tab + MODR_SEG
.m:
    call .is
    je .mod
    add si, MODR_SIZE
    cmp si, mod_tab_end
    jb .m
    jmp short .no
.drv:
    mov ch, 0
    SKIPF2                          ; (test ax, imm16 over the mov below)
.mod:
    mov ch, 1
    SKIPF2                          ; (test ax, imm16 over the two below:
.no:                                ; CF = 0 - the caller reads CF, then CH)
    xchg ax, bx                     ; CF = 1: AX = the offset asked, as it
    stc                             ; came (BX is popped below)
    pop dx
    pop bx
    retf
; .is - ZF = 1 the selector at [SI] names an image based at BX KB from the
; pool's base. Clobbers AX, DX
.is:
    mov ax, [si]
    test al, 4                      ; an LDT selector: an image above 1MB
    jz .isno
    call mega_selbase               ; DX:AX = its base
    jc .isno
    call mx_rel                     ; AX = KB from the pool's base
    jc .isno
    cmp ax, bx
    ret
.isno:
    or si, si                       ; (SI is never 0: ZF = 0)
    ret
mega_codeself:
    call mega_codesel
    retf
mega_bpcall:                        ; xm_dsp's: BP = a `.mega` routine
    call bp
    retf

; =============================================================================
; SEG_FLAT32 / SEG_CALL32 - 386+ 32-bit flat protected-mode execution
; (SPEC.md 50.6.11, 141.2). Lives entirely in `.mega` + MEGA_SEL_MXT:
; 0 conventional bytes, 0 bytes in kern_big / kern_small.
; =============================================================================
MEGA32_CS32     equ 0
MEGA32_HOSTCB   equ 2
MEGA32_ENTRY    equ 4
MEGA32_ESP      equ 8
MEGA32_ARG0     equ 12
MEGA32_RET      equ 16
MEGA32_FVEC     equ 20
MEGA32_FEIP     equ 22
MEGA32_IDT32    equ 26
MEGA32_STUB_OFF equ 0x0900

; mega_segflat32 - SEG_FLAT32 (BL = 15):
; in:  DS = KDATA, ES = caller DS, DX = pool block selector, AX = KB (0 = full)
; out: CF = 0: DX = 32-bit code selector (data32 = DX + 8), AX = granted KB
;      CF = 1: AX = 2 below 386, 3 bad/bridged block or size, 4 no LDT pair
mega_segflat32:
    cmp byte [cpu_tier], CPU_386    ; a 386 OR LATER: 386SX, 486, Pentium
    jae .cpuok
    mov ax, 2
    stc
    retf
.cpuok:
    push bx
    push cx
    push si
    push di
    push bp
    push es
    push ax                         ; [sp+0] = requested KB
    push dx                         ; [sp+2] = input DX
    call mega_segown                ; BL = owner slot (or 0C0h|drv)
    cmp dx, MEGA_LDT_FREE0 * 8
    jb .bad
    test dl, 4
    jz .bad
    mov ax, dx
    call mega_selbase               ; DX:AX = 24-bit linear base
    jc .bad
    cmp dx, MEGA_XPOOL >> 16
    jb .bad
    call mx_rel                     ; AX = KB from pool base
    jc .bad
    MXT_ES
    call mx_inblk                   ; SI = mx_tab entry
    cmp si, mx_tab_end
    jae .bad
    mov cx, [es:si+MX_KB]
    or cx, cx
    jz .bad
    test byte [es:si+MX_FL], MX_FBRIDGE
    jnz .bad
    mov al, [es:si+MX_OWN]
    cmp al, bl                      ; XMEM block owned by caller?
    je .ownok
    mov ah, bl
    or ah, 0xA0                     ; OS88_HIGHMEM claim owned by caller?
    cmp al, ah
    jne .bad
.ownok:
    pop dx                          ; discard input DX
    pop ax                          ; AX = requested KB
    or ax, ax
    jnz .haskb
    mov ax, cx                      ; 0 = whole block
.haskb:
    cmp ax, cx
    ja .bad0
    and ax, 0xFFFC                  ; round down to 4KB page granularity
    cmp ax, 4
    jb .bad0
    mov bp, ax                      ; BP = granted KB
    mov ax, [es:si+MX_OFF]
    call mx_kblin                   ; DX:AX = block's 24-bit linear base
    mov cx, bp
    shr cx, 2
    dec cx                          ; CX = (pages - 1) for G=1 limit
    call mega_ldt_alloc2            ; AX = code selector (data = AX + 8)
    jc .noldt
    ; Upgrade both descriptors to 32-bit 4KB-granular (G=1, D/B=1 -> 0xC0)
    mov di, ax
    and di, 0xFFF8
    push word MEGA_SEL_LDTD
    pop es
    pushf
    cli
    mov word [es:di+6], 0x00C0
    mov word [es:di+8+6], 0x00C0
    popf
    mov dx, ax                      ; DX = code32 selector
    mov ax, bp                      ; AX = granted KB
    pop es
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    clc
    retf
.bad:
    add sp, 4
.bad0:
    mov ax, 3
    jmp short .fail
.noldt:
    mov ax, 4
.fail:
    pop es
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    stc
    retf

; mega_segcall32 - SEG_CALL32 (BL = 16):
; in:  DS = KDATA, ES = caller DS, SI = offset of MEGA32_CTX
; out: CF = 0 normal return (MEGA32_RET filled), CF = 1 refused (AX = reason)
;      or 32-bit CPU exception (MEGA32_FVEC = 0x100|vec, MEGA32_FEIP set)
cpu 386
mega_c32_setidtr:                   ; DS = KDATA, ES = MEGA_SEL_MXT -> sets mega_c32_idtr
    push eax
    push ecx
    push edx
    mov ax, [es:mega_c32_cs32]
    call mega_selbase               ; DX:AX = 24-bit linear base of cs32
    shl edx, 16
    mov dx, ax                      ; EDX = 24-bit linear base
    add edx, [es:mega_c32_idt32]
    mov word [es:mega_c32_idtr], 256 * 8 - 1
    mov [es:mega_c32_idtr + 2], edx
    pop edx
    pop ecx
    pop eax
    ret

mega_segcall32:
    ; STKBALANCE-OK: a STACK SWITCH - pushes 10 caller registers, saves SS:SP in
    ; mega_c32_ksp, and far-jumps to the 32-bit stub; mega_c32_done16 restores
    ; SS:SP, pops all 10 registers, and retf's back to the caller.
    cmp byte [cpu_tier], CPU_386    ; a 386 OR LATER (mega_segflat32's test)
    jae .cpuok
    mov ax, 2
    stc
    retf
.cpuok:
    ; Check re-entrancy guard in MEGA_SEL_MXT
    push es
    MXT_ES
    cmp byte [es:mega_c32_busy], 0
    pop es
    je .notbusy
    mov ax, 5
    stc
    retf
.notbusy:
    ; Validate cs32 and ds32 = cs32 + 8 in LDT
    mov ax, [es:si+MEGA32_CS32]
    cmp ax, MEGA_LDT_FREE0 * 8
    jb .badctx
    test al, 4
    jz .badctx
    push es
    push di
    mov di, ax
    and di, 0xFFF8
    push word MEGA_SEL_LDTD
    pop es
    mov al, [es:di+5]
    and al, 0xFE                    ; ignore CPU Accessed bit (bit 0)
    cmp al, 0x9A
    jne .badldt
    test byte [es:di+6], 0x40       ; D=1 (32-bit code)
    jz .badldt
    mov al, [es:di+8+5]
    and al, 0xFE                    ; ignore CPU Accessed bit (bit 0)
    cmp al, 0x92
    jne .badldt
    test byte [es:di+8+6], 0x40     ; B=1 (32-bit data)
    jz .badldt
    pop di
    pop es
    jmp short .ctxok
.badldt:
    pop di
    pop es
.badctx:
    mov ax, 3
    stc
    retf

.ctxok:
    ; Save all 16-bit caller state on caller's 16-bit stack
    push bp
    push di
    push si
    push dx
    push cx
    push bx
    push es
    push ds
    push fs
    push gs

    ; Copy MEGA32_CTX parameters into MEGA_SEL_MXT (FS = caller DS, ES = MXT)
    push es
    pop fs                          ; FS = caller DS
    MXT_ES                          ; ES = MEGA_SEL_MXT
    mov byte [es:mega_c32_busy], 1
    mov ax, fs
    mov [es:mega_c32_cbds], ax
    sub ax, 8
    mov [es:mega_c32_cbcs], ax
    mov [es:mega_c32_ctx], si
    mov ax, [fs:si+MEGA32_HOSTCB]
    mov [es:mega_c32_cboff], ax
    mov ax, [fs:si+MEGA32_CS32]
    mov [es:mega_c32_cs32], ax
    add ax, 8
    mov [es:mega_c32_ds32], ax
    mov eax, [fs:si+MEGA32_ENTRY]
    mov [es:mega_c32_entry], eax
    mov eax, [fs:si+MEGA32_ARG0]
    mov [es:mega_c32_ret], eax
    mov eax, [fs:si+MEGA32_IDT32]
    mov [es:mega_c32_idt32], eax
    mov word [es:mega_c32_fvec], 0
    mov dword [es:mega_c32_feip], 0
    mov [es:mega_c32_ksp], sp
    mov [es:mega_c32_kss], ss

    ; Compute stub jump targets inside cs32: (idt32_off + 0x900 + delta, cs32)
    mov edx, [es:mega_c32_idt32]
    add edx, MEGA32_STUB_OFF        ; EDX = base of copied 32-bit stubs in cs32
    mov cx, [es:mega_c32_cs32]
    mov eax, edx
    add eax, mega_c32_st_irqret - mega_c32_stubs
    mov [es:mega_c32_irqret], eax
    mov [es:mega_c32_irqret + 4], cx
    mov eax, edx
    add eax, mega_c32_st_hcret - mega_c32_stubs
    mov [es:mega_c32_hcret], eax
    mov [es:mega_c32_hcret + 4], cx
    mov eax, edx
    add eax, mega_c32_st_enter - mega_c32_stubs
    mov [es:mega_c32_go], eax
    mov [es:mega_c32_go + 4], cx

    ; Prepare initial 32-bit stack frame in ds32: [esp-8]=stub_ret, [esp-4]=arg0
    mov ebx, [fs:si+MEGA32_ESP]
    sub ebx, 8
    mov [es:mega_c32_esp], ebx
    mov ax, [es:mega_c32_ds32]
    mov [es:mega_c32_ss], ax

    ; Copy 32-bit stubs to ds32 : idt32_off + 0x900 (GS = ds32)
    mov gs, ax
    mov eax, edx
    add eax, mega_c32_st_ret - mega_c32_stubs
    a32 mov [gs:ebx], eax           ; return EIP = stub_ret
    mov eax, [es:mega_c32_ret]
    a32 mov [gs:ebx + 4], eax       ; cdecl arg0

    xor si, si
    mov edi, edx
    mov cx, mega_c32_stubs_end - mega_c32_stubs
.cpst:
    mov al, [cs:mega_c32_stubs + si]
    a32 mov [gs:edi], al
    inc si
    inc edi
    loop .cpst

    ; Build 256-entry 32-bit IDT at ds32 : idt32_off (type 0x8E interrupt gates)
    mov edi, [es:mega_c32_idt32]
    mov eax, edx
    add eax, mega_c32_st_unh - mega_c32_stubs
    mov bx, [es:mega_c32_cs32]
    mov cx, 256
.idtall:
    call .putgate
    add edi, 8
    loop .idtall

    ; Vectors 0x00..0x0F -> stub_exc0..15 (16-byte stride)
    mov edi, [es:mega_c32_idt32]
    mov eax, edx
    add eax, mega_c32_st_exc0 - mega_c32_stubs
    mov cx, 16
.idtexc:
    call .putgate
    add eax, 16
    add edi, 8
    loop .idtexc

    ; Vectors 0x20..0x27 -> stub_irq0..7 (16-byte stride)
    mov edi, [es:mega_c32_idt32]
    add edi, 0x20 * 8
    mov eax, edx
    add eax, mega_c32_st_irq0 - mega_c32_stubs
    mov cx, 8
.idtirq1:
    call .putgate
    add eax, 16
    add edi, 8
    loop .idtirq1

    ; Vectors 0x70..0x77 -> stub_irq8..15 (16-byte stride)
    mov edi, [es:mega_c32_idt32]
    add edi, 0x70 * 8
    mov eax, edx
    add eax, mega_c32_st_irq8 - mega_c32_stubs
    mov cx, 8
.idtirq2:
    call .putgate
    add eax, 16
    add edi, 8
    loop .idtirq2

    ; Compute 32-bit IDTR linear base (DS = KDATA, ES = MXT)
    call mega_c32_setidtr

    ; Enter 32-bit mode: cli, lock scheduler, load 32-bit IDT, jump to stub_enter!
    cli
    inc byte [sch_lock]             ; DS = MEGA_SEL_KDATA
    push es
    pop ds                          ; DS = MEGA_SEL_MXT
    lidt [mega_c32_idtr]
    o32 jmp far [mega_c32_go]

; .putgate - write one 32-bit interrupt gate at GS:EDI for BX:EAX (type 0x8E)
.putgate:
    a32 mov [gs:edi], ax
    a32 mov [gs:edi + 2], bx
    a32 mov word [gs:edi + 4], 0x8E00
    push eax
    shr eax, 16
    a32 mov [gs:edi + 6], ax
    pop eax
    ret

; mega_c32_irq16 - 16-bit side of a hardware IRQ taken in 32-bit mode
; in: DS = MEGA_SEL_MXT, SS:SP = LOW_SEG:mega_c32_ksp, IF = 0
mega_c32_irq16:
    mov ax, MEGA_SEL_KDATA
    mov es, ax
    lidt [es:mega_idtr]
    xor bx, bx
    mov bl, [mega_c32_ivecn]
    shl bx, 3
    push word MEGA_SEL_IDT
    pop es
    mov ax, [es:bx]
    mov dx, [es:bx + 2]
    mov [mega_c32_ivec], ax
    mov [mega_c32_ivec + 2], dx
    pushf
    call far [mega_c32_ivec]        ; invoke kern_mega's 16-bit ISR (returns via IRET)
    cli
    mov ax, MEGA_SEL_MXT
    mov ds, ax
    lidt [mega_c32_idtr]
    o32 jmp far [mega_c32_irqret]

; mega_c32_hc16 - 16-bit side of a synchronous 32->16 host callback
; in: DS = MEGA_SEL_MXT, SS:SP = LOW_SEG:mega_c32_ksp, IF = 0
mega_c32_hc16:
    mov ax, MEGA_SEL_KDATA
    mov es, ax
    lidt [es:mega_idtr]
    dec byte [es:sch_lock]
    xor ax, ax
    xor dx, dx
    cmp word [mega_c32_cboff], 0
    je .nocb
    push word MEGA_SEL_MXT
    pop es
    mov si, mega_c32_hcargs
    mov ds, [es:mega_c32_cbds]
    sti
    call far [es:mega_c32_cboff]    ; DS = pkg DS, ES = MXT, SI = hcargs -> DX:AX
.nocb:
    cli
    mov bx, MEGA_SEL_MXT
    mov es, bx
    mov [es:mega_c32_ret], ax
    mov [es:mega_c32_ret + 2], dx
    mov bx, MEGA_SEL_KDATA
    mov ds, bx
    inc byte [sch_lock]
    call mega_c32_setidtr           ; recompute IDTR in case compaction moved cs32
    push es
    pop ds                          ; DS = MEGA_SEL_MXT
    lidt [mega_c32_idtr]
    o32 jmp far [mega_c32_hcret]

; mega_c32_done16 - normal or exception return from 32-bit mode
; in: DS = MEGA_SEL_MXT, SS:SP = LOW_SEG:mega_c32_ksp, IF = 0
mega_c32_done16:
    ; STKBALANCE-OK: back half of mega_segcall32 - restores the 10 registers
    ; pushed before the 32-bit stack switch and retf's to the OSAPI_SEG caller.
    mov ax, MEGA_SEL_KDATA
    mov es, ax
    lidt [es:mega_idtr]
    dec byte [es:sch_lock]
    mov bx, [mega_c32_ctx]
    mov es, [mega_c32_cbds]
    mov eax, [mega_c32_ret]
    mov [es:bx+MEGA32_RET], eax
    mov ax, [mega_c32_fvec]
    mov [es:bx+MEGA32_FVEC], ax
    mov eax, [mega_c32_feip]
    mov [es:bx+MEGA32_FEIP], eax
    mov byte [mega_c32_busy], 0
    pop gs
    pop fs
    pop ds
    pop es
    pop bx
    pop cx
    pop dx
    pop si
    pop di
    pop bp
    sti
    cmp word [es:si+MEGA32_FVEC], 0
    jne .fault
    clc
    retf
.fault:
    stc
    retf

; --- 32-bit position-independent stub template (copied to ds32:idt32+0x900) --
bits 32
mega_c32_stubs:
; +0x000 (idt32 + 0x900): uint32_t os88_hostcall(uint32_t fn, a1, a2, a3)
mega_c32_st_hc:
    push ebx
    push esi
    push edi
    push ebp
    mov eax, [esp + 20]
    mov ebx, [esp + 24]
    mov ecx, [esp + 28]
    mov edx, [esp + 32]
    cli
    mov si, MEGA_SEL_MXT
    mov ds, si
    mov [dword mega_c32_hcargs + 0], eax
    mov [dword mega_c32_hcargs + 4], ebx
    mov [dword mega_c32_hcargs + 8], ecx
    mov [dword mega_c32_hcargs + 12], edx
    mov [dword mega_c32_esp], esp
    mov [dword mega_c32_ss], ss
    xor esp, esp
    o16 lss sp, [dword mega_c32_ksp]
    db 0xEA
    dd mega_c32_hc16
    dw MEGA_SEL_CODE
mega_c32_st_hcret:
    ; STKBALANCE-OK: back half of mega_c32_st_hc - restores the 32-bit stack
    ; after mega_c32_hc16 returns, pops the 4 callee-saved registers, and ret's.
    mov eax, [dword mega_c32_ret]
    lss esp, [dword mega_c32_esp]
    mov bx, [dword mega_c32_ds32]
    mov ds, bx
    mov es, bx
    mov fs, bx
    mov gs, bx
    sti
    pop ebp
    pop edi
    pop esi
    pop ebx
    ret

mega_c32_st_enter:
    mov edx, [dword mega_c32_entry]
    mov eax, [dword mega_c32_ret]
    lss esp, [dword mega_c32_esp]
    mov bx, [dword mega_c32_ds32]
    mov ds, bx
    mov es, bx
    mov fs, bx
    mov gs, bx
    sti
    jmp edx

mega_c32_st_ret:
    cli
    mov bx, MEGA_SEL_MXT
    mov ds, bx
    mov [dword mega_c32_ret], eax
    xor esp, esp
    o16 lss sp, [dword mega_c32_ksp]
    db 0xEA
    dd mega_c32_done16
    dw MEGA_SEL_CODE

mega_c32_st_irq:
    pushad
    push ds
    push es
    push fs
    push gs
    cld
    mov eax, [esp + 48]
    mov bx, MEGA_SEL_MXT
    mov ds, bx
    mov [dword mega_c32_ivecn], al
    mov [dword mega_c32_esp], esp
    mov [dword mega_c32_ss], ss
    xor esp, esp
    o16 lss sp, [dword mega_c32_ksp]
    db 0xEA
    dd mega_c32_irq16
    dw MEGA_SEL_CODE
mega_c32_st_irqret:
    lss esp, [dword mega_c32_esp]
    pop gs
    pop fs
    pop es
    pop ds
    popad
    add esp, 4
    iretd

mega_c32_st_exc:
    cli
    mov eax, [esp + 0]
    mov edx, [esp + 8]
    mov bx, MEGA_SEL_MXT
    mov ds, bx
    or ax, 0x0100
    mov [dword mega_c32_fvec], ax
    mov [dword mega_c32_feip], edx
    xor esp, esp
    o16 lss sp, [dword mega_c32_ksp]
    db 0xEA
    dd mega_c32_done16
    dw MEGA_SEL_CODE

mega_c32_st_unh:
    push dword 0
    push dword 0xFF
    jmp mega_c32_st_exc

%macro MEGA32_EXC_NOERR 1
%%s:
    push dword 0
    push dword %1
    jmp mega_c32_st_exc
    times 16 - ($ - %%s) nop
%endmacro

%macro MEGA32_EXC_ERR 1
%%s:
    push dword %1
    jmp mega_c32_st_exc
    times 16 - ($ - %%s) nop
%endmacro

%macro MEGA32_IRQ_STUB 1
%%s:
    push dword %1
    jmp mega_c32_st_irq
    times 16 - ($ - %%s) nop
%endmacro

mega_c32_st_exc0:
    MEGA32_EXC_NOERR 0
    MEGA32_EXC_NOERR 1
    MEGA32_EXC_NOERR 2
    MEGA32_EXC_NOERR 3
    MEGA32_EXC_NOERR 4
    MEGA32_EXC_NOERR 5
    MEGA32_EXC_NOERR 6
    MEGA32_EXC_NOERR 7
    MEGA32_EXC_ERR   8
    MEGA32_EXC_NOERR 9
    MEGA32_EXC_ERR   10
    MEGA32_EXC_ERR   11
    MEGA32_EXC_ERR   12
    MEGA32_EXC_ERR   13
    MEGA32_EXC_ERR   14
    MEGA32_EXC_NOERR 15

mega_c32_st_irq0:
    MEGA32_IRQ_STUB 0x20
    MEGA32_IRQ_STUB 0x21
    MEGA32_IRQ_STUB 0x22
    MEGA32_IRQ_STUB 0x23
    MEGA32_IRQ_STUB 0x24
    MEGA32_IRQ_STUB 0x25
    MEGA32_IRQ_STUB 0x26
    MEGA32_IRQ_STUB 0x27

mega_c32_st_irq8:
    MEGA32_IRQ_STUB 0x70
    MEGA32_IRQ_STUB 0x71
    MEGA32_IRQ_STUB 0x72
    MEGA32_IRQ_STUB 0x73
    MEGA32_IRQ_STUB 0x74
    MEGA32_IRQ_STUB 0x75
    MEGA32_IRQ_STUB 0x76
    MEGA32_IRQ_STUB 0x77
mega_c32_stubs_end:
bits 16
cpu 286
section .text

%include "megados.inc"          ; M6: DOS's park (KERN-MEGA-DOS-PLAN)

section .bss
mega_nmi61  resb 1                  ; port 61h at the last latched NMI
mega_fdbusy resb 1                  ; mega_fdgo is running
mega_fddir  resb 1                  ; the CCR read: bit 7 the change line (here
                                    ; and not in .text's state for the parity
                                    ; of the .text after it: written before read)
mega_irqr   resb 1                  ; mega_svc is reflecting an IRQ
mega_nmin   resb 1                  ; ...how many, saturating at the cap's use
%ifdef MEGA_DIAG                    ; the menu bar's field readings (14.65)
mega_nmics  resw 1                  ; ...and the CS:IP it interrupted
mega_nmifd  resb 1                  ; 1: a native floppy transfer was in
mega_nmiop  resb 1                  ; flight - its op, DMA address and
mega_nmilin resb 3                  ; sector count
mega_nmisn  resb 1
mega_rft0   resw 1                  ; PIT ch0 at a reflection's start
mega_rqi    resw 3                  ; IRQ reflections: count, PIT counts (32)
mega_rqs    resw 3                  ; ...and services' (mega_svc_back)
mega_rfsum  resw 2                  ; ...this second's total counts
mega_rfn    resw 1                  ; ...and how many
mega_rfr    resw 1                  ; the last second shown: how many
mega_rfus   resw 1                  ; ...and their average, in us
mega_rfhold resb 1                  ; seconds before the next is shown
mega_pmseg  resw 1                  ; this IRQ's ROM segment, 0 = none
mega_pmaud  resb 1                  ; it had an audio request pending
mega_pmq    resb 6                  ; this second: DMA copies, audio IRQs,
                                    ; other, audio with nothing raised, the
                                    ; IMR, replays (mega_pmpre/post,
                                    ; mega_replay)
mega_pmqs   resb 6                  ; ...the second last shown
mega_nmiip  resw 1
mega_rstn   resw 1                  ; 286 reflections (resets), for E9
mega_fdrst  resb 2                  ; 765 resets found: at mega_r286, and
                                    ; at mega_fdgo (mega_fdrprobe)
%endif
mega_tellq  resb 1                  ; lines ui_task owes the menu bar
                                    ; (mega_tell)
section .lowbss
mega_rsseg  resw 1                  ; SEG_LEND: the stack lent for a foreign
mega_rspar  resw 1                  ;   caller's BIOS call (mega_svc) - its
mega_rstop  resw 1                  ;   selector (0 none), its segment, top
mega_rsown  resb 1                  ;   and lender: .lowbss, off the kernel
                                    ;   segment
mega_pcj    resw MAX_TASKS          ; each task's innermost CATCH, 0 = none
                                    ; (mega_pcin_*, KERN-MEGA-PLAN 14.42)
mega_fkq    resw MEGA_FKINST        ; per slot: a faulted instance's region,
                                    ; owed a close by ui_task (mega_fkdo)
mega_fkmsg  resb MEGA_FKMSG         ; its toast
mega_fkt    resw 1                  ; [ticks] when the last incident began
%ifndef NO_KBDWD
mega_kwdt   resw 1                  ; [ticks] at the last stranded 8042 byte
%endif                              ; seen (mega_kwd): .lowbss, so not one
                                    ; byte of the 64KB segment
mega_fks    resw 1                  ; ...its instance's region
mega_fkslot resb 1                  ; ...and slot + 1, 0 = none being closed
mega_fkn    resb 1                  ; faults in it (0 = none ever)
mega_fktm   resb 1                  ; 1 = its toast is owed
mega_seg0   resw 1                  ; MEGA_SEG0's word for code outside .text
mega_pm     resb 1                  ; 1 = protected mode, for .cold (KDATAR_C):
                                    ; nothing promises .lowbss, so kmain stores
                                    ; the 0 that is the answer before
                                    ; mega_enter, beside [mega_seg0]
mega_ldte   resw 1                  ; [mega_ldtend] where any DS reads it: the
mega_ldtl   resw 1                  ; allocator scans' end, and that less one
                                    ; entry (mega_layoutf, MC7's step 6)
mega_hzes   resw 1                  ; THE FILE LAYER'S HUGE READ (MEGA-HUGE-PLAN
                                    ; F4, KERN-MEGA-PLAN 14.171): the output ES
                                    ; the next decode takes as LZ_HZ's (lz.inc),
                                    ; 0 none - spent by that decode's entry
mega_hzb0   resw 2                  ; X = 0's linear base (dskw_hzwalk)...
mega_hzcb   resw 2                  ; ...the conventional piece's, at the cut,
mega_hzcut  resw 1                  ; ...and the cut, X in 32KB units, 0 none
mega_hzsm   resw 2                  ; THE SEAM's linear base: X C-32KB..C+32KB
mega_hzsel  resw 1                  ; ...its claim's selector, 0 a pool block
mega_hzsf   resb 1                  ; ...and 1 while there is one (dskw_hzfree)
mega_hzxo   resw 1                  ; X of each scratch, in 32KB units: ODD's,
mega_hzxb   resw 1                  ; BACK's...
mega_hzxs   resw 1                  ; ...and SLD's
section .text
cpu 8086
%endif
