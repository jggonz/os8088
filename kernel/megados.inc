; =============================================================================
; kernel/megados.inc - DOS under kern_mega: the PARK
; (docs/plans/completed/KERN-MEGA-DOS-PLAN.md 2.3, waves W1 and W2)
;
; On kern_mega DOS has one route, the whole-machine handoff (SPEC.md
; 96.40), with EXTENDED MEMORY standing in for the hibernation file. HIBER.DRV's
; `hbm_dosrun` asks for it in three far calls:
;
;   mega_dosclaimf  the park and the XMS arena, out of the XMEM pool, BEFORE
;                   anything is torn down - so a machine with no room refuses
;                   with nothing to undo
;   mega_dosparkf   THE SNAPSHOT, where kern_big writes HIBERNAT.IMG: all of
;                   conventional memory copied into the park and a sparse sum
;                   taken over it and over the kernel's state above 1MB. It
;                   returns TWICE, the way the image's wake address does: AL =
;                   0 now, and AL = 1 when the session comes back, at which
;                   point hbm_dosrun frees the claims and jumps to hbm_wake
;   mega_dosgo      at the handover: the staged launch block's kern_mega tail,
;                   the IVT's tick, keyboard and int 15h back to the BIOS's,
;                   and out of protected mode - CR0 on a 386, the shutdown-0Ah
;                   reset on a 286 (mega_r286's one branch) - into mega_dropr,
;                   which puts the 8259 back at 08h and enters the existing
;                   loader stub
;
; THE WAY BACK is kern_dos's `kd_unpark` (kerndos/kdpark.inc, -DKD_MEGA): it
; fetches the park stub out of the park's header with `int 15h AH=87h` into
; the text framebuffer and jumps to it. The stub (kernel/megapark.inc, in
; HIBER.DRV's image, never run there) opens A20, enters protected
; mode on a GDT of its own, re-takes the sum and either restores conventional
; memory and far-jumps to mega_dwake, or - the sum differs - says so on the
; glass, waits for a key and restarts the machine (12.1 item 3).
;
; Everything here is assembled only with -DKERN_MEGA (mega.inc's scope).
; =============================================================================

; --- the kern_mega tail of the launch block, MIRRORED (kerndos/kdlaunch.inc) --
; (by hand: tests/unit/t_mirror.py does not scan kerndos/)
KDL_CAP     equ 10              ; dw KB the machine has: lowered to the park
KDL_XBASE   equ 488             ; dd the XMS arena's linear base, 0 = none
KDL_XKB     equ 492             ; dw ...and its KB
KDL_PBASE   equ 494             ; dd the park's linear base, 0 = no park
KDL_PSUM    equ 498             ; dd the sum
KDL_PKB     equ 502             ; dw KB parked
KDL_PLOW    equ 504             ; dw the lowest paragraph left in place, 0 = none
MPK_LBNAME  equ 106             ; the launch block's body: dos_name first

; --- the park block, at [mega_dpbase] ----------------------------------------
; THE HEADER IS NOT SUMMED: it is what the way back runs and reads, written
; partly after the sum, and a header a program damaged fails as a stub that
; cannot run - a reset - or as a list that sums the wrong memory, a mismatch.
MPK_GDT     equ 0x380           ; +000 the stub; +380 its GDT, six entries:
                                ;      08 code and 10 data at the park, 18 and
                                ;      20 windows it moves, 28 the text page
MPK_C_PBASE equ 0x3B0           ; dd the park, for the restore's windows
MPK_C_PSUM  equ 0x3B4           ; dd the sum
MPK_C_PKB   equ 0x3B8           ; dw KB parked
MPK_C_POUT  equ 0x3BA           ; dw ms out
MPK_C_PACC  equ 0x3BC           ; dd the stub's own PIT clocks
MPK_C_PPREV equ 0x3C0           ; dw ...and its last count
MPK_C_KGDTR equ 0x3C2           ; 6 the kernel's GDTR...
MPK_C_KIDTR equ 0x3C8           ; 6 ...and IDTR, which it loads last
MPK_C_WAKE  equ 0x3CE           ; dd where it jumps then: mega_dwake, the
                                ;    only wake mega_dosgo's header is given (a
                                ;    hibernate's resume is megares.inc's now)
MPK_C_END   equ 0x3D2
MPK_MAGIC   equ 0x400           ; +400 dd 'PARK'
MPK_NREG    equ 0x404           ; +404 dw regions the sum covers
MPK_NCPY    equ 0x406           ; +406 dw COPIES before the restore (W5)
MPK_REG     equ 0x408           ; +408 {dd linear base, dd 64-byte LINES} x n,
                                ;      then {dd from, dd to, dd bytes} x NCPY
MPK_CPYSZ   equ 12
MPK_RMAX    equ MX_NBLK + 10      ; every pool block (mega.inc's table, which
                                ; holds the kernel's own blocks too - not
                                ; XM_MAX_BLKS) and the fixed regions: a full
                                ; list DROPS a region (mega_dreg_add)
MPK_CMAX    equ MX_NBLK + 1     ; a hibernate's copies: the tables and every
                                ; pool block
MPK_PCPY    equ 4               ; a PARK's copies: the table bytes the sum's
                                ; 64-byte lines cannot cover (mega_dsave)...
MPK_HCPY    equ 1               ; ...the HMA's 64KB back (MC4)...
MPK_RUNMAX  equ MEM_MAX + 1     ; ...and one per RUN IN USE past the first
                                ; (mega_dmapb): [0, mem_base) and the claims
                                ; can make no more runs than there are of them
MPK_SLACK   equ 16              ; KB a runs park is claimed over the count,
                                ; for what is claimed between the claim and
                                ; the snapshot (a refusal there is the prefix)
MPK_SAVEL   equ 2               ; the banked table bytes' lines (MPK_SAVE)
%if MPK_RMAX * 8 + (MPK_PCPY + MPK_HCPY + MPK_RUNMAX) * MPK_CPYSZ >= MPK_CMAX * MPK_CPYSZ
MPK_LIST    equ MPK_RMAX * 8 + (MPK_PCPY + MPK_HCPY + MPK_RUNMAX) * MPK_CPYSZ ; the
%else                           ; larger of the two lists: MPS_REG's bytes
MPK_LIST    equ MPK_CMAX * MPK_CPYSZ
%endif
                                ; THE REST OF THE HEADER IS DERIVED from the
                                ; lists, which grow with mx_tab (MX_NBLK,
                                ; KERN-MEGA-PLAN 14.49). At 24 entries it is
                                ; the fixed layout it was: +700, +800, +800
MPK_SAVE    equ (MPK_REG + MPK_LIST + 63) & ~63 ; ...banked here, on a line:
                                ; GDT line 0 (+0), 1FF8h-1FFDh (+40) and IDT
                                ; 20h-21h (+70) - two lines, summed with the
                                ; list (from +400)
MPK_STACK   equ MPK_SAVE + MPK_SAVEL * 64 + 0x80 ; the stub's stack top, 128
                                ; bytes over the bank and under the image
MPK_HDR     equ (MPK_STACK + 1023) & ~1023 ; the image of linear 0 .. P, on
                                ; a KB (hbm_xneed counts the header in KB)
MPK_ANCHOR1 equ 'PK'            ; W7: GDT entry 0 while a park stands - these
MPK_ANCHOR2 equ 'RS'            ; two words, then the park's dd base
MPK_RESETCODE equ (0x80 | 9) << 8 ; W7's exit code: KDC_FAIL with DER_RESET
                                ; (apps/dos), so DOS.O88 says the program was
                                ; stopped by a restart and gives its prompt
MPK_MIN_KB  equ 128             ; a park smaller than this is no park: kern_dos
                                ; was ~42KB at 0x600 (SPEC.md 96.40) and is in
                                ; the HMA since W4, but the stage still sits
                                ; 16KB under P, clear of its low half
%if MPK_REG + MPK_RMAX * 8 > MPK_HDR
 %error "the park's region list outgrew its header"
%endif
%if MPK_C_END > MPK_MAGIC
 %error "the park header's cells run into its list"
%endif
%if MPK_SAVE + MPK_SAVEL * 64 + 0x80 > MPK_STACK
 %error "the banked table bytes run into the park stub's stack"
%endif
%if MPK_REG + MPK_LIST > MPK_SAVE
 %error "the park's lists outgrew its header, into the banked table bytes"
%endif

; MPK_SUMLINES - THE SUM's inner loop, ONCE for both of its takers (the
; kernel's mega_dsum and the stub's .sum). DS = a 64KB window, CX = 64-byte
; lines (1..1024); AX = s1 and DX = s2 carried across calls. Clobbers BX, DI.
;
; SPARSE BUT DISTRIBUTED (12.1 item 3): one word in every 64-byte line, and
; the word's place in the line steps 22 bytes (mod 64) from one line to the
; next, so every even offset of a line is sampled somewhere in each 32 lines.
; A window always starts at phase 0 (1024 x 22 is 0 mod 64), which is what
; makes the two takers agree whatever their chunking. The sums are Fletcher's,
; mod 65535: a zeroed run that happens to add to zero still moves s2.
%macro MPK_SUMLINES 0
    xor bx, bx
    xor di, di
%%l:
    add ax, [bx+di]
    adc ax, 0
    add dx, ax
    adc dx, 0
    add di, 22
    and di, 62
    add bx, 64
    loop %%l
%endmacro

section .text
cpu 286

; THE ORDER OF THE NEXT SIX IS THE LAUNCH BLOCK'S AND THE HEADER'S (kernel
; size pass 2 of kern_mega): mega_dosgo copies the first five into KDL_XBASE ..
; KDL_PKB as one run, and its header the last four into MPK_C_PBASE ..
; MPK_C_POUT as another
mega_dxbase dw 0, 0                 ; the XMS arena
mega_dxkb   dw 0
mega_dpbase dw 0, 0                 ; the park, 0 = none
mega_dsum   dw 0, 0                 ; s1, s2 at the snapshot
mega_dpkb   dw 0                    ; KB of conventional memory it holds
%ifdef MEGA_DIAG
mega_dout   dw 0                    ; ms out (the copy and the sum)...
%endif
%if mega_dxkb - mega_dxbase != KDL_XKB - KDL_XBASE || mega_dpbase - mega_dxbase != KDL_PBASE - KDL_XBASE || mega_dsum - mega_dxbase != KDL_PSUM - KDL_XBASE || mega_dpkb - mega_dxbase != KDL_PKB - KDL_XBASE || KDL_PLOW - KDL_XBASE != 16
 %error "mega_dosgo copies mega_dxbase .. mega_dpkb into KDL_XBASE .. KDL_PKB as one run"
%endif
%if mega_dsum - mega_dpbase != MPK_C_PSUM - MPK_C_PBASE || mega_dpkb - mega_dpbase != MPK_C_PKB - MPK_C_PBASE || MPK_C_POUT - MPK_C_PBASE != 10 || MPK_C_PACC - MPK_C_PBASE != 12
 %error "mega_dosgo's header copies mega_dpbase .. mega_dout into MPK_C_PBASE .. MPK_C_POUT as one run"
%endif
%ifdef MEGA_DIAG
 %if mega_dout - mega_dpbase != MPK_C_POUT - MPK_C_PBASE
  %error "mega_dosgo's header copies mega_dout into MPK_C_POUT with the rest"
 %endif
MEGA_DHCRUN equ (MPK_C_PACC - MPK_C_PBASE) / 2 ; PBASE .. POUT, in words
%else
MEGA_DHCRUN equ (MPK_C_POUT - MPK_C_PBASE) / 2 ; ...and no POUT to send: the
                                    ; trip's times are MEGADIAG=1's alone
%endif
; MEGA_DPITCK - the trip's PIT accounting, MEGADIAG=1's alone: its ms out and
; ms back are the menu bar's DOSP line and nothing else reads them (kern_mega
; size pass 2; the stub's half is megapark.inc's)
%macro MEGA_DPITCK 0
 %ifdef MEGA_DIAG
    call mega_dpitck
 %endif
%endmacro
mega_dss    dw 0                    ; the snapshot's stack: mega_dwake's
mega_dsp    dw 0
mega_dimr1  db 0                    ; the 8259's masks at the snapshot
mega_dimr2  db 0
%if mega_dimr2 - mega_dimr1 != 1
 %error "mega_dimr1/2 are read and written as one word"
%endif
mega_d8042  db 0xFF                 ; the 8042's command byte at the snapshot,
                                    ; FFh = not read (mega_d8042get)
mega_dkm1   db 0                    ; ...and the ones kern_dos is handed
mega_dkm2   db 0
mega_dstg   dw 0                    ; the staging segment, for mega_dropr...
mega_dsto   dw 0                    ; ...and where it copies it to and runs it
                                    ; (mega_dstgs, both in protected mode)
mega_dwoke  db 0                    ; 1 = mega_dosparkf's second return
mega_drop   db 0                    ; 1 = mega_r286's next landing is a drop
mega_drom   dw 0                    ; W6: the IRQ lines an option ROM owns
mega_dsnap  dw 0, 0                 ; THE PROGRAM'S LAST SCREEN: the linear of
                                    ; DOS.O88's snap record, 0 = none, which
                                    ; hbm_dosrun sets before the snapshot and
                                    ; the sum leaves out (mega_dreg_mx,
                                    ; KERN-MEGA-PLAN 14.106)
%ifdef MEGA_DIAG
mega_dback  dw 0                    ; ...and back (the stub's sum and copy):
                                    ; mega_dtell's alone, so MEGADIAG=1's
                                    ; (kern_mega size pass 2)
%endif
%ifdef MEGA_DIAG
mega_dpit   dw 0, 0, 0              ; PIT ch0's last count, and clocks since
%endif
%ifdef MEGA_DIAG                    ; (MEGADIAG=1 only: a debugger's knob)
mega_parkcap dw 0xFFFF              ; KB: THE TEST'S CAP ON THE PARK. A 1MB AT
                                    ; is a pool of ~190KB; Bochs is 16MB, so
                                    ; `os88bochs.py dbg "setpmem <linear> 2
                                    ; 0x00C0"` makes it the 1MB machine (12.1
                                    ; item 5). Nothing in the kernel writes it
%endif
HS_STAGE_PARA equ 0x400             ; the 16KB a stage is (HS_STACK's top)
mega_dmsw   dw 0                    ; the MSW at the snapshot
mega_dparked db 0                   ; 1 from the snapshot to the drop: hbm_down
                                    ; tears nothing down (0 again in the copy)
mega_drmode db 0                    ; 1: THE RUNS IN USE are parked, not 0..P
mega_dikb   dw 0                    ; KB the park's image holds (P, or the runs)
mega_dclkb  dw 0                    ; KB claimed for it
mega_dhkb   dw 0                    ; ...and over that, the HMA's save: 64 when
                                    ; a pool block stands in it at the claim,
                                    ; else 0 (KERN-MEGA-MEMORY-PLAN MC4)
MEGA_DMAPKB equ 768                 ; MPS_MAP's reach: past any conventional
                                    ; top - a bit a KB, set = in use
mega_dnreg  dw 0                    ; the header's MPK_NREG...
mega_dncpy  dw 0                    ; ...and MPK_NCPY: the bank's MPK_PCPY, a
                                    ; runs park's later runs, the HMA save
%if mega_dncpy - mega_dnreg != 2 || MPK_NCPY - MPK_NREG != 2
 %error "mega_dstubup copies mega_dnreg and mega_dncpy as one run"
%endif
; THE PARK'S SCRATCH (KERN-MEGA-SEGMENTS-PLAN W3, KERN-MEGA-PLAN 14.45): the
; three BUFFERS the trip builds - the region and copy list, the KB-in-use
; map and the header's GDT and cells - are not in `.text`. They are the tail
; of `.mega`'s RUNG, past its last byte (MEGA_SCR_OFF), reached through their
; own data selector MEGA_SEL_PSCR, and so above 1MB with `.mega` on every
; machine that copies it there. Not the park block itself, which section 3.6
; proposed: the list and the map are built BEFORE any block exists (the
; claim sizes itself off the map; a hibernate's write and its resume build
; the list with no block at all). The tail is NOT SUMMED - the high kernel's
; region stops at `.mega`'s last whole line - which the header's cells need,
; being written after the sum; the list and the map are copied into the
; header or read before it. Nothing in it outlives one trip or one image, and
; every user writes before it reads. Offsets in MEGA_SEL_PSCR, and EVERY
; ACCESS NAMES A SEGMENT: an MPS_ offset read through DS is the kernel's
; bytes at that offset
MPS_HDR     equ 0                   ; 'PARK', NREG, NCPY: the header's +400,
                                    ; filled from the .text cells at the copy
MPS_REG     equ 8                   ; the list, MPK_LIST bytes (the header's
                                    ; +408, copied with the 8 before it)
MPS_MAP     equ MPS_REG + MPK_LIST  ; the KB in use, a bit each
MPS_HC      equ MPS_MAP + MEGA_DMAPKB / 8 ; the header's +380 .. MPK_C_END
MPS_PCHK    equ MPS_HC + MPK_C_END - MPK_GDT ; MPK_SAVE's first six: the KB
                                    ; and the base, staged for their copy
MPS_NAME    equ MPS_PCHK + 6        ; the program's name, 12 bytes, staged for
                                    ; mpk_s_name (mega_dosgo)
MPS_TKB     equ MPS_NAME + 12       ; conventional memory's KB, mapped: the
                                    ; runs' bound (mega_dosparkf)
MPS_SIZE    equ MPS_TKB + 2         ; (the three were `.text` cells until
                                    ; kern_mega size pass 2: conventional
                                    ; bytes for what one trip stages)
mega_hbwk   dw 0, 0                 ; W5: where a hibernated image wakes -
                                    ; hbm_wake, HIBER.DRV's CS - stamped
                                    ; BEFORE its picture is taken
mega_hbxl   dw 0, 0                 ; HIBER.DRV's scratch for the extended
mega_hbxd   dw 0, 0                 ; section: its bytes, bytes on the disk,
mega_hbs    dw 0, 0                 ; a run's source and what is left of it,
mega_hbr    dw 0, 0                 ; the bounce's linear base and its fill
mega_hbbl   dw 0, 0                 ; (hiber.inc's hbm_xwrite, hbm_xres)
mega_hbf    dw 0
TOASTSTR mega_s_kbdos, "Use this disk's DOS.O88" ; mega_pkgok's refusal
%ifdef MEGA_DIAG
TOASTSTR mega_dstr, "DOSP 0000K o 0000 b 0000"  ; the trip, on the menu bar:
                                    ; KB parked, ms out, ms back (decimal;
                                    ; MEGADIAG=1, KERN-MEGA-PLAN 14.65)
%endif

; -----------------------------------------------------------------------------
; mega_dosclaimf - the park and the arena (far; HIBER.DRV, PM, DS = KDATA)
; out: CF = 0 claimed; CF = 1 not even MPK_MIN_KB could be had
;
; The park wants THE RUNS IN USE (mega_dmapb) and MPK_SLACK over them, and
; the header; and when they do not fit - or the cap is under them - [mem_top]
; x 16 bytes, capped by [mega_parkcap], and if the pool will not hold that,
; 16KB less each try down to MPK_MIN_KB - KERN-MEGA-DOS-PLAN 12.1 item 5:
; park what fits, leave the rest IN PLACE and give the program less
; (mega_dosgo lowers KDL_CAP to the park). A runs park gives it everything.
; THE ARENA IS EVERYTHING LEFT (item 7): the pool's free KB, 16KB less each
; try while first fit cannot place it in one run.
; -----------------------------------------------------------------------------
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_dosclaimf:
    pusha
    push es                         ; (ES = the pool's table from .hma on:
    xor ax, ax                      ; every callee below keeps it)
    inc byte [sch_lock]             ; THE POOL PACKED UP first (KERN-MEGA-PLAN
    call MEGA_SEL_CODE:mx_packupf   ; 14.166): a pin is taken from the floor,
    dec byte [sch_lock]             ; the HMA, and a block there that is only
                                    ; movable would cost the park 64KB below
    mov word [mega_mxflr], MEGA_HMA_KB ; THE HMA IS kern_dos's FOR THE TRIP
    mov bp, MEGA_HMA_KB             ; (MC4): neither claim may land in it,
    MXT_ES                          ; and what stands there now is saved
    mov si, mx_tab_end - MX_BLKSZ   ; with the park - 64KB more of it.
.hma:                               ; Nothing new can stand there before
    mov ax, [es:si+MX_KB]           ; the snapshot: the floor keeps every
    or ax, ax                       ; placement and pack above it. BP = the
    jz .hman                        ; HMA's KB still free, which the arena
    mov bx, [es:si+MX_OFF]          ; cannot have either
    cmp bx, MEGA_HMA_KB
    jae .hman
    add ax, bx                      ; its end, at most the HMA's
    cmp ax, MEGA_HMA_KB
    jbe .hme
    mov ax, MEGA_HMA_KB
.hme:
    sub ax, bx
    sub bp, ax
.hman:                              ; (a sum: the order is free, so the walk
    sub si, MX_BLKSZ                ; runs down to SI = 0, mx_tab less one
    jnz .hma                        ; entry - kern_mega size pass 3)
    cmp bp, MEGA_HMA_KB             ; ANY block in it (each takes a KB at
    sbb ax, ax                      ; least) is the HMA's save: 64KB, else 0
    and ax, MEGA_HMA_KB
    mov [mega_dhkb], ax
    call COLD_SEG:dsk_rah_dropf     ; the read-ahead store's KB to the park
    call mega_dzero                 ; first (it is re-taken at the next mount)
    mov ax, [mem_top]
    shr ax, 6                       ; paragraphs -> KB
%ifdef MEGA_DIAG
    cmp ax, [mega_parkcap]
    jbe .want
    mov ax, [mega_parkcap]
.want:
%endif
    mov [mega_dpkb], ax
    mov byte [mega_drmode], 0
    push bp                         ; (the HMA's KB free, for the arena)
    call mega_dmapb                 ; AX = KB in use: THE RUNS, if they fit
    pop bp
    add ax, MPK_SLACK               ; under the cap and are worth it (a park
    cmp ax, [mega_dpkb]             ; of nearly all of it is the prefix's
    jae .ptry                       ; one copy, and needs no list)
    mov [mega_dclkb], ax
    mov cx, ax
    add cx, MPK_HDR / 1024
    add cx, [mega_dhkb]
    call .alloc
    jc .ptry
    mov byte [mega_drmode], 1
    jmp short .pgot1
.ptry:
    mov cx, [mega_dpkb]
    cmp cx, MPK_MIN_KB
    jb .x                           ; (CF = 1: refused)
    add cx, MPK_HDR / 1024
    add cx, [mega_dhkb]
    call .alloc                     ; CX KB -> DX:AX, CF
    jnc .pgot
    sub word [mega_dpkb], 16
    jmp short .ptry
.pgot:
    mov cx, [mega_dpkb]
    mov [mega_dclkb], cx
.pgot1:
    mov [mega_dpbase], ax
    mov [mega_dpbase+2], dx
    call mx_caps                    ; AX = free KB, less the HMA's (MC4)
    sub ax, bp
    jnc .xf
    xor ax, ax
.xf:
    and al, 0xF0
.xtry:
    cmp ax, 16
    cmc
    jnc .x                          ; (CF = 0: claimed, with or without one)
    mov cx, ax
    call .alloc                     ; (CX kept)
    jnc .xgot
    mov ax, cx
    sub ax, 16
    jmp short .xtry
.xgot:
    mov [mega_dxbase], ax
    mov [mega_dxbase+2], dx
    mov [mega_dxkb], cx             ; (CF = 0)
.x:
    mov word [mega_mxflr], 0        ; (the floor is the claims' alone)
    pop es
    popa
    retf
.alloc:                             ; CX KB -> DX:AX the block, CF = refused.
    mov ax, cx                      ; CX and BP kept, ES the pool's table
    call mega_kblin
    mov bx, MX_KOWN                 ; the kernel's own, outranking every
    call mx_alloc                   ; cache - and PINNED: the park and the
    jc .ao                          ; arena are named by their LINEAR base
    push ax                         ; for the trip, and every other block
    push dx                         ; moves (KERN-MEGA-MEMORY-PLAN MC3)
    call mx_find                    ; SI = its entry
    jc .ap
    or byte [es:si+MX_FL], MX_FPIN
.ap:
    pop dx
    pop ax
    clc
.ao:
    ret

; mega_dzero - the park's and the arena's cells, none yet: mega_dxbase ..
; mega_dpbase, five words in the cells' own order. Clobbers AX, CX, DI
mega_dzero:
    push es
    push ds
    pop es
    mov di, mega_dxbase
    xor ax, ax
    mov cx, (mega_dpbase + 4 - mega_dxbase) / 2
    cld
    rep stosw
    pop es
    ret

; mega_dosfreef - both claims back (far; after the trip). Clobbers nothing
mega_dosfreef:
    pusha
    mov bl, MX_KOWN
    xor ax, ax
    call mega_dpb
    mov cx, ax
    or cx, dx
    jz .px
    call mx_free
.px:
    mov ax, [mega_dxbase]
    mov dx, [mega_dxbase+2]
    mov cx, ax
    or cx, dx
    jz .xx
    call mx_free
.xx:
    call mega_dzero
    popa
    retf

%ifdef MEGA_DIAG
; mega_dpitck - PIT channel 0's count since the last call, added to
; [mega_dpit+2] as 32 bits. Called often enough (a 32KB chunk at most) that
; the counter cannot wrap twice between two of them. Clobbers AX, BX
mega_dpitck:
    xor al, al
    out 0x43, al
    in al, 0x40
    mov ah, al
    in al, 0x40
    xchg al, ah
    mov bx, [mega_dpit]
    mov [mega_dpit], ax
    sub bx, ax
    add [mega_dpit+2], bx
    adc word [mega_dpit+4], 0
    ret
%endif

; mega_dreg_add - a region onto the list: DX:AX linear, CX:BX lines
mega_dreg_add:
    push si
    push es
    mov si, [mega_dnreg]
    cmp si, MPK_RMAX
    jae .full
    inc word [mega_dnreg]
    shl si, 3
    push word MEGA_SEL_PSCR
    pop es
    mov [es:si+MPS_REG], ax
    mov [es:si+MPS_REG+2], dx
    mov [es:si+MPS_REG+4], bx
    mov [es:si+MPS_REG+6], cx
.full:
    pop es
    pop si
    ret

; mega_dreg_mx - a POOL BLOCK onto the list (DX:AX linear, CX:BX lines), LESS
; THE PROGRAM'S LAST SCREEN (KERN-MEGA-PLAN 14.106): kern_dos writes
; [mega_dsnap]'s MEGA_SNAPLEN bytes during the trip - the record DOS.O88 keeps
; in front of con_scr, which kd_snap fills by int 15h AH=87h - so the whole
; 64-byte lines they touch are summed by neither taker, and the block goes on
; as the run below them and the run above. A block the record is not in,
; and no record at all, go on whole. Every register kept
mega_dreg_mx:
    pusha
    mov si, [mega_dsnap]
    mov di, [mega_dsnap+2]
    and si, ~63                     ; the record's first line...
    call .lines                     ; ...as lines from the block's base
    jc .whole                       ; (below it, or no record: 0 - base)
    cmp di, cx
    jb .in
    ja .whole
    cmp si, bx
    jae .whole                      ; (past its end)
.in:
    push bx
    push cx
    mov bx, si
    mov cx, di
    call .add                       ; [base, the record's first line)
    mov si, [mega_dsnap]
    mov di, [mega_dsnap+2]
    add si, MEGA_SNAPLEN + 63
    adc di, 0
    and si, ~63                     ; the line past its last
    push si
    push di
    call .lines
    pop dx
    pop ax                          ; DX:AX = that line
    pop cx
    pop bx
    sub bx, si
    sbb cx, di                      ; CX:BX = the block's lines above it
    jb .out
.whole:
    call .add
.out:
    popa
    ret
.add:                               ; mega_dreg_add, not for no lines
    push ax
    mov ax, bx
    or ax, cx
    pop ax
    jnz mega_dreg_add
    ret
.lines:                             ; DI:SI = (DI:SI - DX:AX) / 64, CF = 1 for
    sub si, ax                      ; below. Both are on a line, so nothing
    sbb di, dx                      ; is shifted out
    jb .lret
    push cx
    mov cx, 6
.lsh:
    shr di, 1
    rcr si, 1
    loop .lsh
    pop cx
    clc
.lret:
    ret
MEGA_SNAPLEN equ 4 + 80 * 25 * 2    ; the record: a cursor, a flag and 80x25
                                    ; cells (apps/dos/dos.asm's DOS_SNREC and
                                    ; con_scr, kerndos/kdpark.inc's KD_SN*)

; -----------------------------------------------------------------------------
; mega_dmapb - THE KB IN USE (KERN-MEGA-DOS-PLAN 12.1 item 5's "park only the
; runs in use"), a bit each in MPS_MAP: [0, mem_base) - the IVT, the
; kernel, the stacks - and every live claim, rounded out to whole KB. A FREE
; RUN IS NOBODY'S: mem_tab is out of band, so free heap holds no state, and
; a park of the rest restores everything the session can see.
; out: AX = KB marked, CX = runs (maximal stretches). Clobbers BX DX SI DI BP;
; ES kept (MEGA_SEL_PSCR inside, which .bt, also called from outside, takes)
; -----------------------------------------------------------------------------
mega_dmapb:
    push es                         ; ES = the scratch for the whole walk,
    push word MEGA_SEL_PSCR         ; .mark's and .bt's (kern_mega size pass
    pop es                          ; 3: each loaded and dropped it per KB)
    mov di, MPS_MAP
    mov cx, MEGA_DMAPKB / 16
    xor ax, ax
    cld
    rep stosw
    mov dx, [mem_base]              ; AX = the first KB, DX = the paragraph
    call .mark                      ; past the last
    mov si, mem_tab                 ; (mem_next's walk, which is `.cold`)
.cl:
    mov ax, [ss:si+MC_SEG]
    or ax, ax
    jz .cln
    mov dx, ax
    add dx, [ss:si+MC_PARA]
    shr ax, 6
    call .mark
.cln:
    add si, MC_SIZE
    cmp si, mem_tab + MEM_MAX * MC_SIZE
    jb .cl
.count:
    call mega_dtopkb
    mov di, ax
    xor ax, ax
    xor bp, bp
    xor dl, dl                      ; DL = the last bit
    xor bx, bx
.cn:
    cmp bx, di
    jae .cd
    call .bt
    jz .clr
    inc ax
    or dl, dl
    jnz .nx
    inc bp
    mov dl, 1
    jmp short .nx
.clr:
    xor dl, dl
.nx:
    inc bx
    jmp short .cn
.cd:
    mov cx, bp
    pop es
    ret
.mark:                              ; [AX KB, DX para rounded up): set. ES =
    push si                         ; the scratch; BX CX DX lost
    add dx, 63
    shr dx, 6
    mov bx, ax
.mk:
    cmp bx, dx
    jae .mkd
    cmp bx, MEGA_DMAPKB
    jae .mkd
    call .bit
    or [es:si+MPS_MAP], ch
    inc bx
    jmp short .mk
.mkd:
    pop si
    ret
.bt:                                ; BX = a KB -> ZF = 0 in use; ES = THE
    call .bit                       ; SCRATCH (MEGA_SEL_PSCR). Clobbers CX SI
    test [es:si+MPS_MAP], ch
    ret
.bit:                               ; BX -> SI = its byte, CH = its bit
    mov cl, bl
    and cl, 7
    mov ch, 1
    shl ch, cl
    mov si, bx
    shr si, 3
    ret

; mega_dacc - THE ACCESSED BIT on every present code or data descriptor in the
; GDT and the LDT. The CPU sets it the first time a selector is loaded, and the
; park sums both tables in place: the handoff loads the text page's B800 after
; the snapshot, so one bit of its identity entry differed and the stub refused
; the trip. It is bookkeeping the kernel never reads, so it is set here, once,
; before the sum, and no load after it writes a table. Clobbers AX, CX, DI
mega_dacc:
    push es
    push word MEGA_SEL_WIN          ; the GDT, as data
    pop es
    mov cx, MEGA_GDT_N
    call .one
    push word MEGA_SEL_LDTD         ; ...and the LDT (the GDT again, under it,
    pop es                          ; which costs a pass and changes nothing)
    mov cx, [mega_ldtn]
    call .one
    pop es
    ret
.one:
    xor di, di
.e:
    mov al, [es:di+5]
    and al, 0x91                    ; present, code/data, not yet accessed
    cmp al, 0x90
    jne .n
    or byte [es:di+5], 1
.n:
    add di, 8
    loop .e
    ret

; mega_dtopkb - AX = conventional memory's KB, as far as MPS_MAP reaches
mega_dtopkb:
    mov ax, [mem_top]
    shr ax, 6
    cmp ax, MEGA_DMAPKB
    jbe .r
    mov ax, MEGA_DMAPKB
.r:
    ret

; mega_kblin - AX KB -> DX:AX bytes. Clobbers nothing else (kernel size
; pass 15: the shifts take their count as an immediate, `.mega` being a 286's)
mega_kblin:
    mov dx, ax
    shl ax, 10
    shr dx, 6
    ret

; mega_dsave - THE TABLE BYTES THE SUM CANNOT COVER (KERN-MEGA-DOS-PLAN 10.4's
; lesser items), banked in the header at the snapshot and put back by the
; stub's copy list before it loads the kernel's tables: GDT entries 1-5 and 7
; (0 is W7's anchor, 6 is ODD's, written per use), K5 to LDTD (the sum stops
; short of XA and XB, which it moves itself, on a 64-byte line - the GDT's
; last, MEGA_GDT_SCR's placing) and IDT gates 20h-21h (mega_ivt_sync rebuilds
; from 22h), whose place is [mega_ldtend] + 100h: the IDT follows the
; LDT, whose size is the machine's (MC7's step 6). {dw from the TABLES' base -
; [mega_tbllin], which moves with the machine since KERN-MEGA-MEMORY-PLAN
; MC2 - dw bytes, dw at}; the FIRST row's `from` is from [mega_ldtend]
; (kern_mega size pass 3: it was a `from` of 0 in the last row). In
; `.mega`, read through CS (kern_mega size pass 2: it was 32 bytes of `.text`)
mega_dsave  dw 0x100, 0x10, MPK_SAVE + 0x70
            dw 0x08, 0x28, MPK_SAVE + 0x08
            dw 0x38, 0x08, MPK_SAVE + 0x38
            dw MEGA_SEL_K5, 0x30, MPK_SAVE + 0x40
mega_dsave_end:
%define MEGA_DSAVE_LEN (mega_dsave_end - mega_dsave)
%if MEGA_DSAVE_LEN / 6 != MPK_PCPY
 %error "mega_dsave and MPK_PCPY disagree"
%endif

; -----------------------------------------------------------------------------
; mega_dosparkf - THE SNAPSHOT (far; HIBER.DRV, PM, DS = KDATA, the lock held
;                 and [sch_lock] raised, as hbm_wrimg's image write has them)
; out: AL = 0 parked, carry on to the drop; AL = 1 the session is BACK (this is
;      mega_dwake returning through the same frame). Every other register is
;      the caller's either way
; -----------------------------------------------------------------------------
mega_dosparkf:
    pushf
    cli
    pusha
    push ds
    push es
    mov byte [mega_dwoke], 0        ; ...and so 0 in the snapshot
    call mega_drom_scan             ; W6: the ROM-owned lines - HERE, before
    mov [mega_drom], ax             ; the snapshot, so the wake reads them too
    smsw ax                         ; ...the MSW's MP, EM and TS, which
    mov [mega_dmsw], ax             ; kd_unpark's `or al, 1` keeps as the
                                    ; program left them (KERN-MEGA-DOS-PLAN
                                    ; 3.3's ledger): an EM a DOS program set
                                    ; would #NM the next package's x87 code
    in al, 0xA1                     ; the masks the session comes back with
    mov ah, al
    in al, 0x21
    mov [mega_dimr1], ax            ; (and mega_dimr2)
    call mega_d8042get              ; ...and the 8042's command byte, which a
                                    ; DOS program may leave with the keyboard
                                    ; switched off (KERN-MEGA-PLAN 54.3)
%ifdef MEGA_DIAG
    mov word [mega_dpit+2], 0
    mov word [mega_dpit+4], 0
    call mega_dpitck
%endif

    call mega_dacc                  ; the tables' accessed bits, set first
    ; --- THE RUNS, re-counted at the snapshot ----------------------------------
    ; mega_dosclaimf sized the claim off a count taken before the volume and
    ; the drivers were seen to; a park they outgrew is the prefix of the claim
    cmp byte [mega_drmode], 0
    je .pfx
    call mega_dmapb                 ; AX = KB in use, CX = runs
    cmp ax, [mega_dclkb]
    ja .fallb
    cmp cx, MPK_RUNMAX
    ja .fallb
    mov [mega_dikb], ax
    push word MEGA_SEL_PSCR         ; (.bt's ES; nothing below needs the
    pop es                          ; caller's, which the frame keeps)
    xor bx, bx                      ; the first run, from 0: the stub's own
.k0:                                ; restore takes it (MPK_C_PKB), and every
    cmp bx, MEGA_DMAPKB             ; later one is a copy
    jae .k0d
    call mega_dmapb.bt
    jz .k0d
    inc bx
    jmp short .k0
.k0d:
    mov [mega_dpkb], bx
    jmp short .regs
.fallb:
    mov byte [mega_drmode], 0
    mov ax, [mega_dclkb]
    mov [mega_dpkb], ax
.pfx:
    mov ax, [mega_dpkb]
    mov [mega_dikb], ax
.regs:
    ; --- the regions the sum covers -------------------------------------------
    xor ax, ax
    mov [mega_dnreg], ax
    mov [mega_dncpy], ax            ; (counted up by the copies below)
    mov ax, [mega_dikb]             ; the park's IMAGE, in 64-byte lines
    call mega_dlines
                                    ; (KB x 16)
    mov ax, MPK_HDR
    call mega_dpb
    call mega_dreg_add
    cmp word [mega_dhkb], 0         ; ...the HMA's save past the image's
    je .nohsv                       ; claim, its 64KB in lines (MC4)
    call mega_dhsave                ; DX:AX = where
    mov bx, MEGA_HMA_KB * 16
    xor cx, cx
    call mega_dreg_add
.nohsv:
    cmp byte [mega_drmode], 0       ; (a runs park leaves nothing in place:
    jne .noplace                    ; what it did not take is free)
    mov ax, [mem_top]               ; ...what was left IN PLACE, P .. the top
    shr ax, 6
    sub ax, [mega_dpkb]
    jbe .noplace
    call mega_dlines
    mov ax, [mega_dpkb]
    call mega_kblin
    call mega_dreg_add
.noplace:
    xor cx, cx                      ; the GDT less entries 0-7 (WIN and ODD
    mov bx, (MEGA_SEL_K5 - 0x40) / 64 ; move) and its last line, K5 to XB
    mov ax, 0x40                    ; (banked, and the copy's XA and XB, which
    call .tbl                       ; this very sum uses). AX = the offset in
                                    ; the tables' block
    mov bx, [mega_ldtend]           ; the LDT's own entries, past the GDT it
    sub bx, MEGA_LDT_FREE0 * 8      ; sits on (MC7's step 6): whole lines,
    shr bx, 6                       ; mega_layoutf's rounding
    mov ax, MEGA_LDT_FREE0 * 8
    call .tbl
    mov bx, 4                       ; the IDT, less the gates mega_ivt_sync
    xor ax, ax                      ; rebuilds (22h-27h, 70h-77h): the drivers'
    call .tbll                      ; detach rewrites those after this, and
    mov bx, 9                       ; mega_dwake rebuilds them from the IVT
    mov ax, 0x28 * 8
    call .tbll
    mov bx, 17 + MEGA_MXT_LINES    ; ...to its end, and the tables' tail
    mov ax, 0x78 * 8                ; past it (mega.inc's MEGA_SEL_MXT)
    call .tbll
    cmp byte [mega_coldhi], 0       ; `.cold` and `.mega`, above 1MB: one
    je .nocold                      ; region, the gap between them with it
    mov bx, (COLD_PARA * 16 + MEGA_SIZE) / 64
    mov ax, [mega_coldlin]
    mov dx, [mega_coldlin+2]
    call mega_dreg_add
.nocold:
    push es                         ; (the pool's table: the tables' tail;
    MXT_ES                          ; mega_dreg_* bank their own ES)
    mov si, mx_tab                  ; every block the pool has given out,
.mx:                                ; less the park and the arena
    mov ax, [es:si+MX_KB]
    or ax, ax
    jz .mxn
    mov di, [es:si+MX_OFF]          ; ...ABOVE THE HMA: what stands in it is
    cmp di, MEGA_HMA_KB             ; kern_dos's during the trip and the
    jae .mxa                        ; HMA copy's after (MC4), so a block
    add ax, di                      ; across its end is summed from 1MB+64K
    sub ax, MEGA_HMA_KB
    jbe .mxn
    mov di, MEGA_HMA_KB
.mxa:
    call mega_dlines
    mov ax, di
    call mx_kblin
    cmp ax, [mega_dpbase]
    jne .mx1
    cmp dx, [mega_dpbase+2]
    je .mxn
.mx1:
    cmp ax, [mega_dxbase]
    jne .mx2
    cmp dx, [mega_dxbase+2]
    je .mxn
.mx2:
    call mega_dreg_mx               ; (less the program's last screen)
.mxn:
    add si, MX_BLKSZ
    cmp si, mx_tab_end
    jb .mx
    pop es

    ; --- the table bytes the lines miss, banked, and a copy each back -------
    mov ax, MPK_MAGIC               ; the header's list and the bank, so a
    call mega_dpb
                                    ; damaged list or count cannot come back
                                    ; summing less than was parked
    mov bx, (MPK_SAVE + MPK_SAVEL * 64 - MPK_MAGIC) / 64
    xor cx, cx
    call mega_dreg_add
    push es                         ; the copies, through the scratch
    push word MEGA_SEL_PSCR
    pop es
    mov di, [mega_dnreg]            ; the copies follow the regions
    shl di, 3
    add di, MPS_REG
    xor si, si                      ; SI = the row's offset in mega_dsave
.sv:
    mov ax, [cs:mega_dsave+si]      ; {from: the bank, to: the table}
    or si, si
    jnz .svf
    add ax, [mega_ldtend]           ; mega_dsave's first row: IDT gate 20h in
.svf:                               ; the tables' block, which follows the LDT
    call .tlin                      ; and so is the machine's (MC7's step 6)
    call mega_xsrcset
    mov [es:di+4], ax
    mov [es:di+6], dx
    mov ax, [cs:mega_dsave+si+4]
    call mega_dpdst
    mov [es:di], ax
    mov [es:di+2], dx
    mov cx, [cs:mega_dsave+si+2]
    mov [es:di+8], cx
    mov word [es:di+10], 0
    pusha
    call mx_lcopy
    popa
    inc word [mega_dncpy]
    add di, MPK_CPYSZ
    add si, 6
    cmp si, MEGA_DSAVE_LEN
    jb .sv
    mov ax, [mega_dpkb]             ; the bank's first word, which no copy
    mov [es:MPS_PCHK], ax           ; puts back (entry 0's): the KB and the
    mov ax, [mega_dpbase]           ; base, summed, for the stub's check
    mov [es:MPS_PCHK+2], ax
    mov ax, [mega_dpbase+2]
    mov [es:MPS_PCHK+4], ax
    push di
    mov ax, MPS_PCHK
    call mega_pscrsrc
    mov ax, MPK_SAVE
    call mega_dpdst
    mov cx, 6
    call mx_lcopy
    pop di
    cmp byte [mega_drmode], 0       ; --- ...and a copy per run past the first,
    je .norun                       ; packed into the image after it
    call mega_dtopkb
    mov [es:MPS_TKB], ax
    mov bx, [mega_dpkb]             ; BX = the KB, BP = the image's next KB
    mov bp, bx
.rs:
    cmp bx, [es:MPS_TKB]
    jae .norun
    call mega_dmapb.bt
    jnz .rgo
    inc bx
    jmp short .rs
.rgo:
    push bx                         ; a run starts here...
.re:
    inc bx
    cmp bx, [es:MPS_TKB]
    jae .rend
    call mega_dmapb.bt
    jnz .re
.rend:                              ; ...and ends here
    pop ax
    push bx
    mov cx, bx
    sub cx, ax
    push cx
    call mega_kblin                 ; {from: the image, to: the run, bytes}
    mov [es:di+4], ax
    mov [es:di+6], dx
    pop ax
    push ax
    call mega_kblin
    mov [es:di+8], ax
    mov [es:di+10], dx
    mov ax, bp
    call mega_dkblin
    mov [es:di], ax
    mov [es:di+2], dx
    pop ax
    add bp, ax
    pop bx
    inc word [mega_dncpy]
    add di, MPK_CPYSZ
    jmp short .rs
.norun:
    cmp word [mega_dhkb], 0         ; --- ...and the HMA's 64KB back, last
    je .nohcp                       ; (MC4): saved after the snapshot, with
    call mega_dhsave                ; the runs, by the same loop
    mov [es:di], ax
    mov [es:di+2], dx
    xor ax, ax
    mov [es:di+4], ax
    mov word [es:di+6], 0x10        ; to 1MB
    mov [es:di+8], ax
    inc ax
    mov [es:di+10], ax              ; 64KB
    inc word [mega_dncpy]
.nohcp:
    pop es

    ; --- the header: the stub and the list ------------------------------------
    mov bx, sp                      ; the stub is in the CALLER's image -
    mov ax, [ss:bx+24]              ; HIBER.DRV's - so its CS, under the
    call mega_dstubup               ; frame (es ds pusha flags ip CS), says where
                                    ; (the GDT, the cells and the name follow
                                    ; at the drop: mega_dosgo)

    ; --- THE SNAPSHOT POINT ----------------------------------------------------
    ; Everything above is in the copy; everything below is not, and is either
    ; lost on the way back or recomputed there. mega_dwake comes back HERE.
    mov [mega_dss], ss
    mov [mega_dsp], sp

    ; --- conventional memory, 0 .. P, into the park ----------------------------
    xor ax, ax                      ; from linear 0...
    call mega_xsrc0
    mov ax, MPK_HDR                 ; ...to the image, past the header...
    call mega_dpdst
    mov ax, [mega_dpkb]             ; ...P's KB (kern_mega size pass 3: the
    call mega_kblin                 ; copy is .xfer's, as the runs' are)
    call .xfer
.runs:                              ; --- a runs park's other runs, each to
    push es                         ; where its copy will bring it back from,
                                    ; and the HMA's save (MC4): every copy
                                    ; past mega_dsave's is one of those, and
                                    ; a prefix park with no HMA has none
                                    ; (the list: the scratch's, through
    push ds                         ; DS for MOVSW into the kernel's cells
    pop es                          ; at ES - vsp1 k-mega)
    mov si, [mega_dnreg]
    shl si, 3
    add si, MPS_REG + MPK_PCPY * MPK_CPYSZ
    mov bp, [mega_dncpy]
    sub bp, MPK_PCPY                ; (ZF: none past the prefix's)
    jz .rcd
%if MPK_CPYSZ != 12
%error "mega_dosparkf .rc: a copy is read as six words"
%endif
.rc:
    push ds
    push word MEGA_SEL_PSCR
    pop ds
    mov di, mega_xdst               ; a copy is [dst, src, bytes], and the
    movsw                           ; cells are mega_xsrc then mega_xdst
    movsw
    mov di, mega_xsrc
    movsw
    movsw
    lodsw
    xchg ax, dx
    lodsw
    xchg ax, dx                     ; DX:AX = bytes left, SI = the next copy
    pop ds
    call .xfer                      ; (SI and BP kept)
    dec bp
    jnz .rc
.rcd:
    pop es
.copied:
    call mega_dsumall               ; DX:AX = s2:s1
    mov [mega_dsum], ax
    mov [mega_dsum+2], dx
%ifdef MEGA_DIAG
    call mega_dpitck
    mov ax, [mega_dpit+2]           ; mode 2: one count a clock
    mov dx, [mega_dpit+4]
    mov bx, 1193
    cmp dx, bx
    jae .slow
    div bx
    jmp short .tout
.slow:
    mov ax, 0xFFFF
.tout:
    mov [mega_dout], ax
%endif
%ifdef MEGA_E9
    mov si, mega_m_park             ; "kern_mega: parked kkkK at pppppp sum
    call mm_puts                  ;  ssss:ssss" on port E9 (KERN-MEGA-DOS-
    mov ax, [mega_dikb]             ; PLAN 10's W1 line), so a break-on-purpose
    call mm_hex4                  ; run knows where to write
    mov si, mega_m_at
    call mm_puts
    mov ax, [mega_dpbase+2]
    call mm_hex2
    mov ax, [mega_dpbase]
    call mm_hex4
    mov si, mega_m_sum
    call mm_puts
    mov ax, [mega_dsum+2]
    call mm_hex4
    mov al, ':'
    call mm_putc
    mov ax, [mega_dsum]
    call mm_hex4
    mov al, 10
    call mm_putc
%endif
.ret:
    pop es
    pop ds
    popa
    mov al, [mega_dwoke]
    popf
    retf
.xfer:                              ; DX:AX bytes from [mega_xsrc] to
    mov cx, ax                      ; [mega_xdst], a 32KB mx_lcopy at a time,
    or cx, dx                       ; both cells moved on. AX CX DX lost
    jz .xret
    mov cx, 0x8000
    or dx, dx
    jnz .xfull
    cmp ax, cx
    jae .xfull
    mov cx, ax
.xfull:
    sub ax, cx
    sbb dx, 0
    pusha
    call mx_lcopy
    MEGA_DPITCK
    popa
    add [mega_xsrc], cx
    adc word [mega_xsrc+2], 0
    add [mega_xdst], cx
    adc word [mega_xdst+2], 0
    jmp short .xfer
.xret:
    ret
.tbll:                              ; .tbl from [mega_ldtend] + AX: the IDT
    add ax, [mega_ldtend]           ; follows the LDT (MC7's step 6)
.tbl:                               ; AX = an offset into the tables' block,
    call .tlin                      ; under 64KB: that place onto the list
    jmp mega_dreg_add               ; (BX lines, CX = 0)
.tlin:                              ; ...and DX:AX = its linear address, where
    xor dx, dx                      ; mega_layoutf put the block (KERN-MEGA-
    add ax, [mega_tbllin]           ; MEMORY-PLAN MC2)
    adc dx, [mega_tbllin+2]
    ret

; mega_dhsave - DX:AX = the HMA's save in the park: past the header and the
; image's claim, [mega_dclkb] KB (MC4). Clobbers nothing else
mega_dhsave:
    mov ax, [mega_dclkb]
; mega_dkblin - AX = KB into the park's image -> DX:AX = its linear address,
; past the header (the copy's, the runs' and the HMA save's one sum: kernel
; size pass 15). Clobbers nothing else
mega_dkblin:
    call mega_kblin
    add ax, MPK_HDR
    adc dx, 0
    jmp short mega_dpbx

; mega_dpdst - AX = an offset into the park -> DX:AX = its linear address,
; and [mega_xdst] = it too, for mx_lcopy; mega_dpdstx the same from an
; offset in DX:AX. mega_dpb / mega_dpbx the same without the store. Every
; copy and region the park builds was these four or six instructions written
; out (kernel size pass 15). Clobbers nothing else (the flags)
mega_dpdst:
    xor dx, dx
mega_dpdstx:
    call mega_dpbx
; mega_xdstset - DX:AX -> [mega_xdst], mx_lcopy's destination: mega_xsrcset's
; twin, for the sites in mega.inc that stored it by hand, and mega_dpdstx's
; tail (kern_mega size pass 3). Clobbers nothing, FLAGS included
mega_xdstset:
    mov [mega_xdst], ax
    mov [mega_xdst+2], dx
    ret
mega_dpb:
    xor dx, dx
mega_dpbx:
    add ax, [mega_dpbase]
    adc dx, [mega_dpbase+2]
    ret

; mega_xsrc0 - AX = a linear address under 64KB -> [mega_xsrc]; mega_xsrcset
; the same from DX:AX - mx_lcopy's source, which a dozen sites stored by
; hand (kernel size pass 15). Clobbers DX on the first, nothing on the second
; mega_pscrsrc - AX = an offset in the park's scratch (MPS_*) -> [mega_xsrc]
; = its linear address. Clobbers DX (kern_mega size pass 2: three sites had
; the selector's base and the add written out, and three cells staged in
; `.text` moved into the scratch with it)
mega_pscrsrc:
    push bx
    xchg ax, bx
    mov ax, MEGA_SEL_PSCR
    call mega_selbase
    add ax, bx
    adc dx, 0
    pop bx
    jmp short mega_xsrcset
mega_xsrc0:
    xor dx, dx
mega_xsrcset:
    mov [mega_xsrc], ax
    mov [mega_xsrc+2], dx
    ret

; mega_dlines - AX = KB -> CX:BX = its 64-byte LINES (x 16), mega_dreg_add's
; count. Clobbers DX (kernel size pass 15: three sites wrote it out)
mega_dlines:
    mov bx, 16
    mul bx
    mov bx, ax
    mov cx, dx
    ret

; mega_dsumall - the sum over the scratch's list, through MEGA_SEL_XA. out DX:AX =
; s2:s1. Clobbers BX CX SI DI BP
mega_dsumall:
    push es
    push word MEGA_SEL_PSCR         ; (the list: the scratch's)
    pop es
    xor ax, ax
    cwd
    mov si, MPS_REG
    mov cx, [mega_dnreg]
    jcxz .done
.reg:
    push cx                         ; [bp+8] the regions left...
    push word [es:si+6]             ; [bp+6]:[bp+4] lines left, as 32 bits
    push word [es:si+4]
    push word [es:si+2]             ; ...and [bp+2]:[bp] the window
    push word [es:si]
    mov bp, sp                      ; (SS's, with no override: kern_mega
.chunk:                             ; size pass 3)
    mov cx, [bp+4]
    or cx, [bp+6]
    jz .rdone
    mov cx, 1024
    cmp word [bp+6], 0
    jne .n
    cmp [bp+4], cx
    jae .n
    mov cx, [bp+4]
.n:
    sub [bp+4], cx
    sbb word [bp+6], 0
    push ax
    push dx
    push cx
    mov ax, [bp]
    mov dx, [bp+2]
    mov bx, MEGA_SEL_XA
    call KERNEL_SEG:mega_xdescf
    pop cx
    pop dx
    pop ax
    push ds
    push word MEGA_SEL_XA
    pop ds
    MPK_SUMLINES
    pop ds
%ifdef MEGA_DIAG
    push ax                         ; (BX is MPK_SUMLINES's)
    call mega_dpitck
    pop ax
%endif
    inc word [bp+2]                 ; the next 64KB
    jmp short .chunk
.rdone:
    add sp, 8
    pop cx
    add si, 8
    loop .reg
.done:
    pop es
    ret

; -----------------------------------------------------------------------------
; mega_dosgo - the handover (far JUMP from hbm_dosrun; PM, IF = 0, ES = the
;              stage, the stub, the extents and the launch block staged)
; Never returns: the session comes back through mega_dwake.
; -----------------------------------------------------------------------------
section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_dosgo:
    cli
    mov bp, [mega_dpbase]           ; BP = 0: NO PARK (KERN-MEGA-MEMORY-PLAN
    or bp, [mega_dpbase+2]          ; D5: the image holds the session): the
    jnz .park                       ; stage under [mem_top], the program the
    mov byte [mega_drmode], 1       ; whole machine, and no park header, name
.park:                              ; or anchor written at linear 0 below
    call mega_dstgs                 ; the stage's REAL segments, for mega_dropr
                                    ; in real mode: ES is the selector over
                                    ; it (hbm_stageseg, MC7)
    mov si, mega_dxbase             ; --- the staged block's kern_mega tail:
    mov di, KDS_LB + KDL_XBASE      ; XBASE, XKB, PBASE, PSUM and PKB, the
    mov cx, (KDL_PLOW - KDL_XBASE) / 2 ; cells' own order (DF = 0, as the
    rep movsw                       ; header's copies below take it)...
    xor ax, ax                      ; ...and PLOW, which follows them: none
    stosw                           ; left in place...
    mov di, KDS_LB
    mov ax, [mega_dpkb]
    cmp byte [mega_drmode], 0       ; (a runs park took all that is in use)
    jne .capok
    cmp [es:di+KDL_CAP], ax         ; ...but by a PARTIAL park: the program's
    jbe .capok                      ; arena ends below the first byte left
    mov [es:di+KDL_CAP], ax         ; in place (12.1 item 5)
    shl ax, 6
    mov [es:di+KDL_PLOW], ax
.capok:
    mov di, KDS_LB + KDL_CLK        ; the clock and the BIOS tick it was read
    mov si, clk_sec                 ; at, which hbm_wake's catch-up measures
    mov cx, 5                       ; the program's run from (SPEC.md
    rep movsw                       ; 96.49.5), and the stage: KDL_CLK,
    push ds                         ; KDL_TICK and KDL_STAGE are one run
    push word MEGA_BDA
    pop ds
    mov si, 0x6C
    movsw
    movsw
    pop ds
    mov ax, [mega_dstg]             ; the stage's REAL segment, which is what
    stosw                           ; kern_dos loads: ES here is the SELECTOR
                                    ; over it, and storing that sent kd_unpark's
                                    ; clock, tick and exit code to (sel << 4) -
                                    ; so hbm_wake read the program's own text
                                    ; cells back as the clock (KERN-MEGA-PLAN
                                    ; 14.77)
    or bp, bp
    jnz .hdr                        ; (no park: no header, name or anchor)
.ivt:

    ; --- the IVT's tick and keyboard: the BIOS's, for kern_dos ---------------
    ; mouse_unhook and the kernel's tail put mega's BCODE halves there
    call mega_ivtrom

    ; --- the masks kern_dos is handed: hbm_handover's -------------------------
    call mega_dkmask                ; [mega_dkm1] and [mega_dkm2]...
    in al, 0xA1
    mov ah, al
    in al, 0x21
    mov [es:HS_MASKM], ax           ; ...and the lines as they are, HS_MASKS
    mov byte [es:HS_SLAVE], 1       ; with them
    ; --- W6: AN OPTION ROM's LINE IS LEFT OPEN (KERN-MEGA-DOS-PLAN 9.2) -----
    ; What POST would have left: the PicoMEM's multiplexer runs only while its
    ; own line is unmasked (SPEC.md 34.10.1), and nothing in a DOS program
    ; knows to open it. Both mask pairs: the one the loader stub restores
    ; (HS_MASKM/S, which kern_dos runs under) and the one mega_dropr sets
    mov ax, [mega_drom]             ; the ROM-owned lines, as the snapshot
    or ah, ah                       ; scanned them (mega_dosparkf)
    jz .nocas
    or al, 4                        ; a slave line needs the cascade
.nocas:
    not ax
    and [es:HS_MASKM], ax           ; (and HS_MASKS)
    and [mega_dkm1], ax             ; (and mega_dkm2)
.down:                              ; (mega_hbgor's way down too)
    mov al, 0xFF
    out 0x21, al
    out 0xA1, al
    mov al, 0x8D                    ; NMI off across the switch
    out 0x70, al
    jmp KERNEL_SEG:mega_dosgo_lo    ; ...and down, from below 1MB

.hdr:
    ; --- the header's GDT and cells, staged in the scratch (MPS_HC) -----------
    ; and copied up: 08 code and 10 data at the block, 28 the text page, the
    ; cells PBASE .. PKB (and POUT, MEGADIAG=1), the kernel's GDTR and IDTR,
    ; and the wake. mega_dstg is the text page's REAL segment (mega_dstgs: ES
    ; is only the SELECTOR over it since MC7, and a base built from that is
    ; selector x 16 - KERN-MEGA-PLAN 14.135). (It was mega_dhcfill, called
    ; from here alone: kern_mega size pass 3)
    push es                         ; (the stage)
    push word MEGA_SEL_PSCR
    pop es
    mov word [es:MPS_HC + MPK_C_WAKE - MPK_GDT], mega_dwake ; the only wake
    mov word [es:MPS_HC + MPK_C_WAKE - MPK_GDT + 2], MEGA_SEL_CODE ; `.mega`'s
    xor ax, ax
    call mega_dpb
    mov di, MPS_HC + 0x08
    mov cl, 0x9A
    call mega_hdesc
    mov cl, 0x92                    ; (10h follows 08h)
    call mega_hdesc
    mov ax, [mega_dstg]             ; 28 the text page: B000h on a Hercules,
    call mega_p2lin                 ; B800h otherwise - the REAL segment
    mov di, MPS_HC + 0x28
    call mega_hdesc
    mov si, mega_dpbase             ; PBASE, PSUM, PKB and POUT, the cells'
    mov di, MPS_HC + MPK_C_PBASE - MPK_GDT ; own order
    mov cx, MEGA_DHCRUN
    rep movsw
    mov si, mega_gdtr               ; the kernel's own GDTR and IDTR
    mov di, MPS_HC + MPK_C_KGDTR - MPK_GDT
    mov cx, 6
    rep movsw
    mov ax, MPS_HC                  ; ...and all of it into the header
    call mega_pscrsrc
    mov ax, MPK_GDT
    call mega_dpdst
    mov cx, MPK_C_END - MPK_GDT
    call mx_lcopy                   ; (DS and ES kept)
    pop ds                          ; --- the name, spaces past its NUL, staged
    push ds                         ; in the scratch: DS the stage, ES the
    mov si, KDS_LB + MPK_LBNAME     ; scratch
    mov di, MPS_NAME
    mov cx, 12
.nm:
    lodsb
    or al, al
    jnz .nmc
    mov al, ' '
    dec si                          ; (the NUL again, for the rest)
.nmc:
    stosb
    loop .nm
    push word MEGA_SEL_KDATA
    pop ds
    mov ax, MPS_NAME                ; ...and into the header
    call mega_pscrsrc
    mov ax, mpk_s_name - mpk_stub
    call mega_dpdst
    mov cx, 12
    call mx_lcopy

    ; --- W7: THE ANCHOR, where a warm reset's boot looks first --------------
    ; GDT entry 0, which the CPU never reads, and outside the sum (the GDT's
    ; first line is not in it): a magic and the park's base. mega_dwake
    ; clears it on the way home and mega_wrprobe on the way in. Not with no
    ; park: the boot's own resume finds the image instead
    push word MEGA_SEL_WIN
    pop es
    xor di, di
    mov ax, MPK_ANCHOR1
    stosw
    mov ax, MPK_ANCHOR2
    stosw
    mov si, mega_dpbase
    movsw
    movsw
    pop es                          ; (the stage)
    jmp .ivt
; (the run's and the word stores' layouts are asserted in megapark.inc,
; past hiber.inc's KDL_* and hbstage.inc's HS_*)
section .text                   ; the drop itself (KERN-MEGA-SEGMENTS-PLAN 3.6)
mega_dosgo_lo:
    mov byte [mega_drop], 1         ; the DOS park's landing, mega_dropr
; mega_down - OUT OF PROTECTED MODE FOR GOOD (until the caller's own way
; back), on either CPU, landing at mega_rland in real mode with IF = 0 and
; the stack as it was: [mega_drop] names the landing - 1 the DOS park's
; mega_dropr, 2 the real-mode bracket's fsx_rland (SPEC.md 53.2.3). PM, DS =
; KDATA, a writable ES, IF = 0, NMI off for a 386 (the 286's reset sets it).
; Jumped to, never called
mega_down:
    cmp byte [cpu_tier], CPU_386
    jb .r286
cpu 386
    mov eax, cr0                    ; REAL MODE, the 386's way
    and al, 0xFE
    mov cr0, eax
cpu 286
    db 0xEA
    dw mega_rland, KERNEL_SEG
.r286:                              ; ...and the 286's (W2): the reset
    stc                             ; (CF = 1: the drop's own int 3)
    jmp mega_svc_lo.r286c           ; mega_svc takes, landing in mega_r286,
                                    ; whose foot sends a drop here. The same
                                    ; body: SS:SP banked, 40:67 and shutdown
                                    ; code 0Ah, the null IDT and a fault (kern_mega
                                    ; size pass 2: it was written out twice)
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)

; mega_hdesc - [ES:DI] = a 64KB descriptor, base DX:AX, access CL; DI past
; it (DF = 0). Every other register kept
mega_hdesc:
    push ax
    mov ax, 0xFFFF
    stosw
    pop ax
    push ax
    stosw
    mov al, dl
    mov ah, cl
    stosw
    xor ax, ax
    stosw
    pop ax
    ret

; -----------------------------------------------------------------------------
; mega_dstubup - THE STUB AND THE LIST into the block at [mega_dpbase]
; in:  AX = the code selector of the image the stub is in (HIBER.DRV's)
; Clobbers AX BX CX DX SI DI
; -----------------------------------------------------------------------------
mega_dstubup:
    call mega_selbase               ; DX:AX = the image's base
    add ax, mpk_stub
    adc dx, 0
    call mega_xsrcset
    xor ax, ax
    call mega_dpdst
    mov cx, (mpk_stub_end - mpk_stub + 1) & 0xFFFE
    call mx_lcopy
    mov ax, (KERNEL_SEG << 4) + mega_gdtr ; ...its GDTR and IDTR, THIS boot's: the
    call mega_xsrc0
                                    ; tables move with the machine since
                                    ; KERN-MEGA-MEMORY-PLAN MC2, so the stub
                                    ; checks the cells against what staged it
    mov ax, mpk_tabs - mpk_stub
    call mega_dpdst
%if mega_idtr - mega_gdtr != 6
 %error "mega_dstubup copies GDTR and IDTR as one 12-byte run"
%endif
    mov cx, 12
    call mx_lcopy
    push es                         ; ...and the list, magic and counts first,
    push word MEGA_SEL_PSCR         ; in front of it in the scratch
    pop es
    mov di, MPS_HDR                 ; (DF = 0: mx_lcopy's cld)
    mov ax, 'PA'
    stosw
    mov ax, 'RK'
    stosw
    mov si, mega_dnreg              ; NREG and NCPY, which follow it
    movsw
    movsw
    pop es
    mov ax, MPS_HDR                 ; the scratch's list
    call mega_pscrsrc
    mov ax, MPK_MAGIC
    call mega_dpdst
    mov cx, 8 + MPK_LIST
    jmp mx_lcopy                    ; (mega_lincopy's body, .mega's own)

; -----------------------------------------------------------------------------
; mega_dropr - REAL MODE, at the end of either way down (IF = 0, NMI off)
; The 8259 back at 08h with every line masked (ICW1 resets its latches, so the
; masks go on first), kern_dos's masks, NMI on, and into the loader stub the
; kernel staged - hbm_handover's last instruction, with no kernel left to run.
; -----------------------------------------------------------------------------
section .text                   ; (KERN-MEGA-SEGMENTS-PLAN: back from .mega)
; mega_rland - where mega_down lands, REAL MODE on either CPU: [mega_drop]
; picks the landing. Through CS, which is KERNEL_SEG here on both ways down
mega_rland:
    cmp byte [cs:mega_drop], 2
    jne mega_dropr
    jmp fsx_rland
mega_dropr:
    cli
    mov ax, KERNEL_SEG
    mov ds, ax
    mov ax, ss                      ; LOW_SEG: the selector IS the segment
    mov ss, ax
    lidt [mega_rmidtr]
    mov al, 0xFF
    out 0x21, al
    out 0xA1, al
    mov ah, 0x08                    ; ICW1-ICW4, the BIOS's base (the IMR it
    call mega_pic_at                ; puts back is the FFh just written)
    mov ax, [mega_dkm1]             ; (and mega_dkm2)
    out 0x21, al
    mov al, ah
    out 0xA1, al
    call mega_kdrain                ; a byte the ICW1 took the edge of would
                                    ; leave the PROGRAM no keyboard (14.62)
    mov al, 0x0D                    ; NMI on (index 0Dh, read-only)
    out 0x70, al
%ifdef DOSR_MARK
    ; DOSRMARK=1: the stage stays in the framebuffer, as on kern_big, so the
    ; loader stub's own HBMARK trace (CS-relative) is on the glass - and this
    ; landing says it got here, at column 0 where kd_resume puts its 'J'.
    ; Bochs cannot run this arm: it will not fetch from video memory.
    mov es, [mega_dstg]
    mov byte [es:HM_ROW], 'D'
    mov byte [es:HM_ROW + 1], 0x07
    push es
    push word HS_CODE
    retf
%endif
    ; **THE STAGE IS RUN BELOW THE TOP OF THE PARK, NOT IN THE FRAMEBUFFER.**
    ; It is position-independent (hbstage.inc's offsets), what it overwrites
    ; is parked by now (or, for a runs park, free), and the 16KB under the top
    ; is clear of every place the loader writes - the FAT snapshot and mount
    ; buffers at 0060h and kern_dos's packed stream at KDS_TMPSEG, kern_dos
    ; itself going to the HMA (W4) - for any park of MPK_MIN_KB or more. Bochs
    ; will not fetch an instruction out of video memory at all, and a park has
    ; no reason to want to.
    mov es, [mega_dsto]             ; (mega_dstgs: under the park's top, or
    mov ds, [mega_dstg]             ; a runs park's [mem_top], parked or free)
    xor si, si
    xor di, di
    mov cx, HS_STAGE_PARA * 8
    cld
    rep movsw
    push es                         ; (both stubs load their own DS: kds_stub
    push word HS_CODE               ; and megares.inc's mrs_stub)
    retf                            ; into the stub, IF = 0

; -----------------------------------------------------------------------------
; mega_dwake - THE SESSION IS BACK (PM, entered by the park stub's far jump
;              with the real GDTR and IDTR loaded, IF = 0, NMI off).
; in:  BX = ms out, CX = ms back (MEGADIAG=1: the stub times nothing else)
; The stack the snapshot banked, the 8259 at 20h with its parked masks, NMI
; on, the IDT's IRQ gates rebuilt from the restored IVT, and out through
; mega_dosparkf's own epilogue with AL = 1.
; -----------------------------------------------------------------------------
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_dwake:
    ; STKBALANCE-OK: abandons the stub's stack on purpose - SP goes back to the frame mega_dosparkf banked
    mov ax, MEGA_SEL_KDATA
    mov ds, ax
    mov ax, MEGA_SEL_LDT
    lldt ax
    mov ss, [mega_dss]
    mov sp, [mega_dsp]
    lmsw [mega_dmsw]                ; the MSW the session parked with
%ifdef MEGA_DIAG
    mov [mega_dout], bx
    mov [mega_dback], cx
%endif
    push es                         ; W7's anchor goes: the session is home
    push word MEGA_SEL_WIN          ; (DI and CX: the frame's, popped at
    pop es                          ; .ret; DF = 0, the stub's own cld)
    xor ax, ax
    xor di, di
    mov cx, 4
    rep stosw
    pop es
    call KERNEL_SEG:mega_pic_pmf                ; 08h -> 20h
    call mega_d8042put              ; the keyboard back as the session left it,
                                    ; before any line is open
    call mega_dkbup
    not word [mega_ivtsh]           ; ...and the gates, whatever the shadow says
    call KERNEL_SEG:mega_ivt_syncf
    call mega_dprime                ; W6: the option ROMs' lines, primed
%ifdef MEGA_DIAG
    or byte [mega_tellq], 0x20      ; the trip, on the menu bar
%endif
%ifdef MEGA_E9
    mov si, mega_m_unpark
    call mm_puts
%endif
    mov byte [mega_dwoke], 1
    jmp mega_dosparkf.ret

; mega_dkbup - the 8042 drained, the banked masks on, NMI on. Clobbers AL
;
; **THE 8042 IS DRAINED, OR THE KEYBOARD IS DEAD** (found in Bochs, W4):
; ICW1 resets the 8259's edge latch, and a byte the controller is still
; holding - the release of the key that ended the program, typically - keeps
; IRQ1 high with no new edge, so the controller never sends another and no
; key reaches the desktop again. KERN-MEGA-DOS-PLAN 9.3's stranded request,
; on the one device every machine has. A stale byte is nobody's: the aux
; port's too, since hbm_wake re-arms the mouse anyway
mega_dkbup:
    call mega_dkflush               ; (its sixteen reads, CX kept)
    mov ax, [mega_dimr1]            ; (and mega_dimr2)
    out 0x21, al
    mov al, ah
    out 0xA1, al
    mov al, 0x0D
    out 0x70, al
    ret

; -----------------------------------------------------------------------------
; mega_ivtrom - the IVT's int 08h, 09h and 15h back to what the boot found, for
;               real-mode code that outlives the kernel: kern_dos at the DOS
;               handover, the streaming resume's stub. int 15h is mega_r15's
;               (KERN-MEGA-PLAN 14.119), a KERNEL_SEG offset that is somebody
;               else's code the moment the kernel is not there. PM, DS = KDATA;
;               every register kept (kern_mega size pass 3: six words by movsw)
; -----------------------------------------------------------------------------
mega_ivtrom:
    push es
    push si
    push di
    push word MEGA_SEL_LOW0
    pop es
    cld
    mov si, mega_old08              ; ...and mega_old09, which follows it
    mov di, 0x08*4
    movsw
    movsw
    movsw
    movsw
    mov si, mega_old15
    mov di, 0x15*4
    movsw
    movsw
    pop di
    pop si
    pop es
    ret
%if mega_old09 - mega_old08 != 4
 %error "mega_ivtrom reads mega_old09 at mega_old08 + 4"
%endif

; -----------------------------------------------------------------------------
; mega_hbgor - THE STREAMING RESUME's way out of the fresh kernel (KERN-MEGA-
;              MEMORY-PLAN MC4.1 (b); far, from HIBER.DRV's hbm_xres, PM, DS =
;              KDATA, the stage written into the text page). Does not return.
;
; THE DOS HANDOVER's route down, with a resume's payload: the IVT's tick and
; keyboard back to the BIOS's, the keyboard and the mice masked for the
; stub's run, and out through mega_dosgo_lo (CR0 on a 386, the shutdown-0Ah
; reset on a 286) into mega_dropr - which, with [mega_drmode] = 1, copies the
; stage to [mem_top] - 400h, its runs-park placement, and enters it there:
; kernel/megares.inc, which reads the whole image back through the BIOS and
; comes in at mega_hbwake.
; -----------------------------------------------------------------------------
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_hbgor:
    ; STKBALANCE-OK: never returns - out of protected mode and into the stub
    cli
    mov byte [mega_drmode], 1       ; the stage placed under [mem_top]
    call mega_dstgs                 ; ...and its REAL segments, for mega_dropr
    call mega_ivtrom                ; the BIOS's tick, keyboard and int 15h,
                                    ; for the stub's int 13h and int 15h
    call mega_dkmask                ; the masks the stub runs under
    jmp mega_dosgo.down             ; every line masked, NMI off, and down

; mega_dkmask - the masks mega_dropr hands the real-mode stub, hbm_handover's:
; the lines as they are, the keyboard and the mice off (IRQ 1, 3, 4 and 12),
; into [mega_dkm1] and [mega_dkm2]. AL lost
mega_dkmask:
    in al, 0x21
    or al, 0x1A
    mov [mega_dkm1], al
    in al, 0xA1
    or al, 0x10
    mov [mega_dkm2], al
    ret

; -----------------------------------------------------------------------------
; mega_hbwake - THE HIBERNATED SESSION IS BACK (PM, megares.inc's tail's far
;               jump with the image's tables loaded, IF = 0, NMI off, every
;               line masked)
; The image's LDT and data, hbm_wake's stack, the 8259 back at 20h (the stub
; ran in real mode, where mega_dropr had it at 08h), the masks banked at the
; write, and on to the wake address the write stamped (hbm_wake, which takes
; it from there exactly as on kern_big: SPEC.md 87.6). The IDT is the
; image's own.
; -----------------------------------------------------------------------------
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
mega_hbwake:
    ; STKBALANCE-OK: entered with no stack at all and left by a far jump into hbm_wake, which builds its own
    mov ax, MEGA_SEL_KDATA
    mov ds, ax
    mov es, ax                      ; (ES held a real-mode segment)
    mov ax, MEGA_SEL_LDT
    lldt ax
    mov ax, LOW_SEG
    mov ss, ax
    mov sp, [hb_sp]
    call KERNEL_SEG:mega_pic_pmf    ; 08h -> 20h
    ; THE PICTURE WAS TAKEN MID-WRITE, so three cells hold what was in
    ; flight then (SPEC.md 87.6's class: true of the machine that wrote the
    ; image, false of this one): a null-segment instruction being stepped
    ; (found in Bochs: a native-IDE write reads segment 0 one word at a time
    ; under mega_null0, so its flag is in every such image, and every later
    ; null fixup refused - "never nests" - and faulted), dsk_xfer's
    ; transfer, and the IRQs a reflection had caught
    xor ax, ax
    mov [mega_n0], al
    mov [mega_fdx], al
    mov [mega_irqpend], al
    call mega_dkbup
%ifdef MEGA_E9
    mov si, mega_m_hbwake
    call mm_puts
%endif
    jmp far [mega_hbwk]

; mega_dstgs - THE STAGE'S TWO REAL SEGMENTS, for mega_dropr (PM, DS = KDATA,
; after [mega_drmode] is final): [mega_dstg] the text page it was written in,
; [mega_dsto] where mega_dropr copies it and enters it - 16KB under the top
; of the park, or under [mem_top] for a runs park and a resume. AX lost.
; (kern_mega size pass 2: mega_dosgo and mega_hbgor each wrote the first out,
; and mega_dropr computed the second in `.text`)
mega_dstgs:
    mov ax, 0xB800
    cmp byte [vid_kind], VID_HERC
    jne .t
    mov ah, 0xB0
.t:
    mov [mega_dstg], ax
    mov ax, [mem_top]
    cmp byte [mega_drmode], 0
    jne .s
    mov ax, [mega_dpkb]
    shl ax, 6
.s:
    sub ax, HS_STAGE_PARA
    mov [mega_dsto], ax
    ret

; -----------------------------------------------------------------------------
; mega_drom_scan - the IRQ lines an OPTION ROM owns (mega_irqrom's own test,
;                  over IVT 0Ah-0Fh and 70h-77h). out: AX, bit n = IRQ n.
;                  Every other register kept
; -----------------------------------------------------------------------------
mega_drom_scan:
    push bx
    push cx
    push dx
    push di
    push es
    push word MEGA_SEL_LOW0
    pop es
    xor bx, bx
    mov ax, 0x22                    ; IRQ 2-7: IDT 22h-27h over IVT 0Ah-0Fh;
    mov di, 0x0A * 4                ; 8-15: IDT and IVT both 70h-77h
.l:
    mov cx, [es:di+2]
    call COLD_SEG:mega_irqromc      ; (AX, BX, DI kept; CF = a ROM's)
    rcr bx, 1                       ; IRQ n's bit in at the top: after the
    add di, 4                       ; fourteenth, bit n (kern_mega size pass
    inc ax                          ; 3: it was a shift by CL per line)
    cmp al, 0x28
    jne .n
    mov al, 0x70
    mov di, 0x70 * 4
.n:
    cmp al, 0x78
    jb .l
    xchg ax, bx                     ; (bits 0 and 1: the start's 14 and 15)
    pop es
    pop di
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; mega_dprime - W6's other edge (KERN-MEGA-DOS-PLAN 9.3): ICW1 resets the
; 8259's edge latches, twice on the trip, so a device that raised its line
; while it was masked and is still holding it high never makes another edge.
; The PicoMEM's request list is one such device. Each line [mega_drom] named
; at the drop gets ONE pass of its ROM's handler, by the reflection an IRQ
; there would have taken (int 22h+n / 70h+n reaches mega_irv and mega_svc);
; the handler finds its list empty or not and acknowledges either way.
; UNVERIFIED that a pass with nothing pending is harmless - the plan's 9.3 -
; which is the Victory's question. In: PM, IF = 0, DS = KDATA
; -----------------------------------------------------------------------------
mega_dprime:
    ; STKBALANCE-OK: fabricates an interrupt frame (`pushf` / `push word MEGA_SEL_CODE` / `call bx`) that the stub's mega_svc leaves by `iret`, task_yield's shape
    pusha
    mov dx, [mega_drom]
    shr dx, 2                       ; (IRQ 0, 1 never set: the tick, the keyboard)
    mov bx, mega_irv
.l:
    shr dx, 1
    jnc .n
    push bx
    push dx
    pushf                           ; THE GATE's OWN ENTRY, as `int 22h+n` /
    push word MEGA_SEL_CODE         ; `int 68h+n` reaches it: FLAGS (IF = 0
    call bx                         ; here and through the gate), CS, IP and
    pop dx                          ; the line's mega_irv stub, which is the
    pop bx                          ; gate mega_ivt_syncf just built for
.n:                                 ; every line mega_drom_scan named - the
    add bx, 6                       ; same mega_irqrom test over the same
    cmp bx, mega_irv + 14 * 6       ; IVT, restored. (kern_mega size pass 3:
    jb .l                           ; it was 48 bytes of `int n / ret`)
    popa
    ret

; -----------------------------------------------------------------------------
; THE KEYBOARD, ACROSS THE TRIP (KERN-MEGA-PLAN 10.3 item 54.3). A DOS program
; owns the 8042 while it runs, and the Victory 286 came back from Test Drive
; III with the PS/2 mouse working and the keyboard dead: the controller alive
; (IRQ12 delivered) and the KEYBOARD's half of it switched off - its interrupt
; or its clock disabled in the command byte, or the keyboard itself told to
; stop scanning. The ledger of 3.3 named the command byte and nothing built it.
; mega_d8042get banks it at the snapshot (IF = 0); mega_d8042put, in
; mega_dwake with every line still masked, puts it back, re-enables the
; interface (ADh's undo) and sends the KEYBOARD F4 (enable scanning, F5's
; undo), reading its FAh here so the keyboard ISR never sees it. Both drain
; the output buffer first, and a byte the AUX device sent (status bit 5) is
; never taken for the command byte.
; -----------------------------------------------------------------------------
mega_d8042get:
    push cx
    call mega_dkflush
    call mm_kbw
    mov al, 0x20                    ; read the command byte
    out 0x64, al
    call mega_dkobf
    jc .ff                          ; no answer: put nothing back
    in al, 0x60
    test al, 0x04                   ; the SYSTEM flag POST sets: a byte without
    jnz .n                          ; it is not a command byte, so do not
.ff:                                ; write it back over the real one
    mov al, 0xFF
.n:
    mov [mega_d8042], al
    pop cx
    ret

mega_d8042put:
    push cx
    call mega_dkflush
    mov al, [mega_d8042]
    cmp al, 0xFF
    je .en
    push ax
    call mm_kbw
    mov al, 0x60                    ; write the command byte
    out 0x64, al
    call mm_kbw
    pop ax
    out 0x60, al
.en:
    call mm_kbw
    mov al, 0xAE                    ; the keyboard interface on
    out 0x64, al
    call mm_kbw
    mov al, 0xF4                    ; ...and the keyboard scanning
    out 0x60, al
    call mega_dkobf                 ; its FAh
    jc .x
    in al, 0x60
.x:
    call mega_dkflush
    pop cx
    ret

mega_dkflush:                       ; whatever sits in the output buffer
    push cx
    mov cx, 16
.f:
    in al, 0x64
    test al, 1
    jz .d
    in al, 0x60
    loop .f
.d:
    pop cx
    ret

mega_dkobf:                         ; a byte from the CONTROLLER or the
    push cx                         ; keyboard: CF = 1 if none comes. An AUX
    xor cx, cx                      ; byte (status bit 5) is read and dropped
.w:
    in al, 0x64
    test al, 1
    jz .nx
    test al, 0x20
    jz .ok
    in al, 0x60
.nx:
    loop .w
    stc
.ok:                                ; (CF = 0 there: the test's)
    pop cx
    ret

%ifdef MEGA_DIAG
; mega_dtell - mega_tell's line for the trip: "DOSP kkkkK o tttt b tttt"
mega_dtell:
    pusha
    push es
    push ds
    pop es
    mov di, mega_dstr + 5
    mov ax, [mega_dikb]
    call mega_dec4
    mov di, mega_dstr + 13
    mov ax, [mega_dout]
    call mega_dec4
    mov di, mega_dstr + 20
    mov ax, [mega_dback]
    call mega_dec4
    mov si, mega_dstr
    jmp mega_nmitell.say

mega_dec4:                          ; AX -> four decimal digits at ES:DI
    mov cx, 4
    add di, 3
    mov bx, 10
.d:
    xor dx, dx
    div bx
    add dl, '0'
    mov [es:di], dl
    dec di
    loop .d
    ret
%endif

; =============================================================================
; .cold: the loader's check. THE PARK STUB IS kernel/megapark.inc, in
; HIBER.DRV's image: it is data as well as code, which .cold may not carry
; =============================================================================
%ifdef MEGA_E9
mega_m_park db "kern_mega: parked ", 0     ; the debug port's lines, read through
mega_m_at   db "K at ", 0                 ; `.mega`'s CS by mm_puts
mega_m_sum  db " sum ", 0
mega_m_unpark db "kern_mega: unparked", 10, 0
mega_m_hbwake db "kern_mega: resumed", 10, 0
%endif
section .cold

; =============================================================================
; mega_wrprobe - W7: A PARK THE MACHINE WAS RESET OUT OF (KERN-MEGA-DOS-PLAN
; 10, wave W7; B3CALL'd from kmain_o, real mode, before drv_boot - in
; `.boot3` since BOOT3-PLAN wave 1, the blob's before it)
;
; Ctrl-Alt-Del inside a DOS program, or a program that resets the machine:
; the ROM's warm boot keeps RAM, and a kern_mega boot does nothing above 1MB
; until mega_enter - the last thing kmain does - so the park, the session's
; GDT, LDT, IDT, `.cold` and pool blocks are all still where it left them.
; The anchor says there is one (mega_dosgo wrote it, mega_dwake clears it):
; it is CLEARED HERE FIRST, so a recovery that fails cannot be tried again,
; and then the park is entered exactly as kd_unpark enters it - text mode,
; hbm_wake's cells in the page (this boot's clock, as a resume stages it),
; A20 open, the stub's own GDT - and the stub's sum is the judge: a session
; the reset or the BIOS damaged is refused in a sentence and restarts.
; Returns (RETF, every register kept) only when there is nothing to take.
; =============================================================================
B3SECT
mega_wrprobe:
    ; STKBALANCE-OK: a BP frame (`sub sp, 64` / `mov sp, bp`) the walker does not model, and the park's way leaves by a far jump into the stub
    cmp byte [cpu_tier], CPU_286
    jae .try
    retf
.o:                                 ; (.out, for the eight refusals below: a
    jmp .out                        ; short jump each, where .out at the end
.try:                               ; cost five - kern_mega size pass 3)
    pusha                           ; (BP with the rest)
    push es
    mov bp, sp
    sub sp, 64                      ; [bp-48] int 15h AH=87h's descriptors,
                                    ; [bp-64] 16 bytes of buffer
    call COLD_SEG:mega_layoutf      ; WHERE THIS MACHINE'S TABLES GO, which is
    jc .o                           ; where the parked session put them - a
    mov ax, [mega_tbllin]           ; pure function of the BIOS's answer
    mov dx, [mega_tbllin+2]         ; (KERN-MEGA-MEMORY-PLAN MC2); none above
    mov cx, 4                       ; 1MB, no park. The anchor: GDT entry 0
    xor bx, bx                      ; BL = 0: read
    call .mv
    jc .o
    cmp word [bp-64], MPK_ANCHOR1
    jne .o
    cmp word [bp-62], MPK_ANCHOR2
    jne .o
    mov si, [bp-60]                 ; SI:DI = the park
    mov di, [bp-58]
    push di
    lea di, [bp-64]                 ; ...and the anchor CLEARED, before
    push ss                         ; anything is decided
    pop es
    xor ax, ax
    mov cx, 4
    cld
    rep stosw
    pop di
    mov ax, [mega_tbllin]
    mov dx, [mega_tbllin+2]
    mov cx, 4
    mov bl, 1                       ; BL = 1: write
    call .mv
    mov ax, MPK_MAGIC               ; the header's magic
    mov cx, 2
    call .mvp
    jc .o
    cmp word [bp-64], 'PA'
    jne .o
    cmp word [bp-62], 'RK'
    jne .o
    mov ax, MPK_C_PSUM              ; ...and the sum and the KB for the stub's
    mov cx, 3                       ; check, which after a reset nothing but
    call .mvp                       ; the header itself still holds
    jc .o
%ifdef MEGA_E9
    push si                         ; on port E9, as the kernel's other lines
    mov si, .said
.say:
    cs lodsb
    or al, al
    jz .said0
    out 0xE9, al
    jmp short .say
.said:
    db "kern_mega: a park survived the reset", 10, 0
.said0:
    pop si
%endif
    ; --- A20, which the warm boot may have shut --------------------------------
    in al, 0x92
    or al, 2
    and al, 0xFE
    out 0x92, al
    call .kbw
    mov al, 0xD1
    out 0x64, al
    call .kbw
    mov al, 0xDF
    out 0x60, al
    call .kbw
    push ds
    xor ax, ax
    mov ds, ax
    dec ax
    mov es, ax
    mov bx, [0xFFE0]
    not word [es:0xFFF0]
    mov ax, [0xFFE0]
    not word [es:0xFFF0]
    pop ds
    cmp ax, bx
    jne .out                        ; still shut: an ordinary boot
    ; --- text mode and hbm_wake's cells ----------------------------------------
    mov ax, 0x0003
    mov bx, 0xB800
    cmp byte [vid_kind], VID_HERC
    jne .mode
    mov al, 0x07
    mov bh, 0xB0
.mode:
    push bx
    int 0x10
    pop es
    push si
    push di
    mov si, clk_sec                 ; this boot's clock, current, and the
    mov di, HS_CLK                  ; tick -1: hbm_res's staging
    mov cx, 5
    rep movsw
    mov word [es:HS_DOSCODE], MPK_RESETCODE
    mov di, HS_KSEG
    mov ax, KERNEL_SEG
    stosw
    xor ax, ax
    stosw
    dec ax
    stosw
    stosw
    pop di
    pop si
    ; --- into the park stub, on its own GDT ------------------------------------
    cli
    mov al, 0xFF
    out 0x21, al
    out 0xA1, al
    mov al, 0x8D                    ; NMI off
    out 0x70, al
    add si, MPK_GDT
    adc di, 0
    mov word [bp-8], 47
    mov [bp-6], si
    mov [bp-4], di
cpu 286
    lgdt [bp-8]
    smsw ax
    or al, 1
    lmsw ax
    sub si, MPK_GDT                 ; SI:DI = the park, as the stub takes it
    sbb di, 0
    xchg si, di
    mov bx, [bp-64]                 ; DX:BX the sum, CX the KB
    mov dx, [bp-62]
    mov cx, [bp-60]
    db 0xEA                         ; jmp far 08h:0 - the stub, above 1MB
    dw 0, 0x08
.out:
    mov sp, bp
    pop es
    popa
    retf
.kbw:                               ; the 8042's input buffer empty, or give up
    push cx
    xor cx, cx
.kbl:
    in al, 0x64
    test al, 2
    loopnz .kbl
    pop cx
    ret
.mvp:                               ; .mv's read of CX words at the park's
    add ax, si                      ; offset AX (SI:DI the park)
    mov dx, di
    adc dx, 0
    xor bx, bx
    jmp short .mv
.dsc:                               ; [ES:DI] = a data descriptor over DX:AX
    push ax                         ; (bytes 6-7 left: zero). AX DX lost
    mov ax, 0xFFFF
    stosw
    pop ax
    stosw
    xchg ax, dx
    mov ah, 0x93
    stosw
    ret
.mv:                                ; int 15h AH=87h: CX words between linear
    pusha                           ; DX:AX and the buffer at [bp-64], BL = 0
    push es                         ; there to here, 1 here to there. CF
    push cx
    push ss
    pop es
    lea di, [bp-48]
    push ax
    xor ax, ax
    mov cx, 24
    cld
    rep stosw
    pop ax
    lea di, [bp-48+0x10]            ; descriptor 2, the source, unless BL
    or bl, bl
    jz .src
    lea di, [bp-48+0x18]
.src:
    call .dsc                       ; (ES = SS, DF = 0)
    xor bl, 1                       ; ...and the other end, the buffer
    lea di, [bp-48+0x10]
    or bl, bl
    jz .dst
    lea di, [bp-48+0x18]
.dst:
    mov ax, ss
    mov dx, ax
    shl ax, 4
    shr dx, 12
    lea cx, [bp-64]
    add ax, cx
    adc dx, 0
    call .dsc
    pop cx
    lea si, [bp-48]
    mov ah, 0x87
    int 0x15
    pop es
    popa
    ret
cpu 8086                        ; (the 286 code above is past the tier
                                ; test; the loader's check runs on an 8088)
section .cold                   ; ...and back to the loader's check

; -----------------------------------------------------------------------------
; mega_pkgok - may this package run on kern_mega? (the loader, before its
;              entry proc; .cold, PM, DS = KDATA, [ld_base] the image)
; out: CF = 0 yes; CF = 1 no, and the toast says why
;
; ONE PACKAGE IS REFUSED: kern_big's DOS.O88 (12.1 item 4). It runs DOS
; programs inside the kernel's session, which a protected-mode kernel cannot
; host, and it must stay byte-identical, so it cannot say so itself. A
; kern_mega DOS.O88 marks both its entry procs with 'KMEG' in the four bytes
; before them; a 'DOS' package without the mark is the other one.
; -----------------------------------------------------------------------------
mega_pkgok:
    push ax
    push bx
    push es
    mov es, [ld_base]
    cmp word [es:16], 'DO'
    jne .yes
    cmp word [es:18], 'S'           ; 'S', 0: exactly "DOS"
    jne .yes
    mov bx, [es:6]                  ; the entry offset
    cmp bx, 4
    jb .no
    cmp word [es:bx-4], 'KM'
    jne .no
    cmp word [es:bx-2], 'EG'
    je .yes
.no:
    push cx
    push si
    push ds
    pop es
    mov si, mega_s_kbdos
    xor cx, cx
    KDOOR toast_show
    pop si
    pop cx
    stc
    jmp short .x
.yes:
    clc
.x:
    pop es
    pop bx
    pop ax
    ret

section .text
cpu 286
