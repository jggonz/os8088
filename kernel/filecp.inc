; =============================================================================
; filecp.inc - the file manager's clipboard: Cut, Copy, Paste (SPEC.md 22.3)
;
; Prefix fcp_. UI-task context only, gfx lock held by the caller - every
; entry point here is reached from a menu body, a context-menu body, a key
; handler or a drop, and all four already hold it (SPEC.md 22). It is disk
; I/O under the lock, which is the trade SPEC.md 22 already accepted for
; Refresh and for navigation.
;
; Three things about this module are load-bearing.
;
; ONE: the clipboard is (drive, folder, name, type) and NOT an index. An
; index means nothing outside the listing it came from, and the whole point
; of the feature is that the listing changes between the Cut and the Paste -
; a different window, a different folder, possibly a different drive. A name
; is a legal dskw_name83 input (SPEC.md 19) and cannot go stale the way an
; index can, which is the same argument fm_onam already won for Rename.
;
; TWO: the recursion has NO call stack. A task stack is 384 bytes
; (SPEC.md 2.1) and a directory tree is attacker-supplied, so the walk keeps
; its state in an explicit FCP_MAXD-deep array of frames and iterates. That
; is dskw_rmtree's discipline; what is different here is that a copy does
; not consume the source as it goes, so each frame has to remember WHERE IT
; WAS - fcp_scan takes an entry ordinal and re-walks the directory to it,
; which costs FAT lookups out of the RAM snapshot plus one sector read.
;
; THREE: the operation SUSPENDS on a question. "Replace this file?" cannot
; be answered from inside a loop that holds the gfx lock, so fcp_step runs
; until it is done, fails, or needs an answer - and in the last case every
; byte of its state is already in .bss, so returning to the event loop and
; coming back through fcp_answer costs nothing. That is the only reason the
; frame array exists in a module that could otherwise have recursed.
;
; What this deliberately does NOT do:
;
; - A same-volume move re-links the directory entry rather than copying the
;   data (fcp_relink, SPEC.md 22.6). Across drives it is still a copy
;   followed by a delete, which is the only thing it can be when the two
;   volumes share no FAT.
; - Nothing about the SIZE of a file: the buffer bounds the CHUNK, not the
;   file (SPEC.md 22.5). dskw_write lost its 64KB ceiling in SPEC.md 18.4.1,
;   but the copy buffer is a heap claim of whatever the machine could spare
;   and a file may still be bigger than it, so a copy stays a truncating
;   create followed by a run of appends, each one a whole number of
;   clusters - dskw_append calls on kern_small, one held WRITE_SEQ stream on
;   kern_big (SPEC.md 22.5.3).
;
; **This module is `.cold` (SPEC.md 2.6).** It is the one of the four with no
; resident thunks and no `_x` bodies at all: every caller of an fcp_ routine
; is files.inc, which is cold too, so those calls stayed near - the one other
; way in being the OSAPI_FILE_COPY cell's far call to fcpf_fcp_door (SPEC.md
; 22.24). That is kern_big; on kern_small the bodies are FILECP.DRV's
; (FCPBODY, below). Only the calls
; that leave the cold set go out, through `KERNEL_SEG:cw_*`. Two things
; are on the author rather than the build: CS is NOT KERNEL_SEG here, so
; nothing may take a kernel segment from it, and DATA stays in `.text` - the
; section toggles below are that, and a `db`/`dw` added on the wrong side of
; one is read at the wrong segment with no diagnostic at all.
; =============================================================================

FCP_NONE    equ 0               ; [fcp_op]
FCP_COPY    equ 1
FCP_CUT     equ 2

FCP_MAXD    equ 6               ; nesting depth of one paste. Six levels of
                                ; folder is far past anything a floppy holds
                                ; and the array is 36 bytes; deeper than this
                                ; is reported, never walked.
FCP_FSRC    equ 0               ; frame: word, the source folder's cluster
FCP_FDST    equ 2               ;        word, its mirror in the destination
FCP_FPOS    equ 4               ;        word, the next raw entry ordinal to
%ifdef OS88_FAT32
FCP_FSRCH   equ 6               ;        kern_mega: FCP_FSRC's high word and
FCP_FDSTH   equ 8               ;        FCP_FDST's (SPEC.md 19.12.3)
FCP_FSIZE   equ 10
%else
FCP_FSIZE   equ 6               ;        examine in the source
%endif

; FF - a frame field, at BX, wherever fcp_stack lives on this build
; (docs/plans/MODULE-SELFCONTAIN-PLAN.md 3). On kern_small the descent stack is
; in FILECP.DRV's OWN bss - the tail of the claim mod_need already rounded up
; to whole KB - so it is reached through CS like any other image data; on
; kern_big this file is resident `.cold` and there is no image, so the stack
; stays in `.bss` and BX is DS-relative as it always was.
;
; ONE %define rather than six %ifdefs, and it is the whole of the difference:
; `fcp_faddr` computes the same offset either way, because a label's value is
; the same in both sections.
; There are two, because the frame is reached through BX at one set of sites
; and DI at another - fcp_faddr answers in BX, fcp_scan walks with DI.
%ifdef FCP_MOD
  %define FF(x) [cs:bx+x]
  %define FD(x) [cs:di+x]
  %define FCV(x) [cs:x]
%else
  %define FF(x) [bx+x]
  %define FD(x) [di+x]
  %define FCV(x) [x]
%endif

FCP_MAXKB   equ 64              ; the copy buffer. It bounds the CHUNK, not
FCP_MINKB   equ 3               ; the file (SPEC.md 22.5), so the minimum is
FCP_MAXCH   equ 65024           ; small - but big is still what we ASK for,
                                ; because every chunk is a seek and a real
                                ; floppy is where that is felt. The chunk
                                ; caps at 127 sectors: 64KB exactly would
                                ; wrap a 16-bit byte count, and this is the
                                ; largest whole-sector run below it.

; The step machine's answers, returned in AL by fcp_step:
FCPS_DONE   equ 0               ; the operation finished
FCPS_ASK    equ 1               ; suspended: fcp_cname needs a verdict
FCPS_ERR    equ 2               ; stopped, [fcp_err] = FERR_*

%ifdef FCP_MOD
FCP_NENT    equ 4               ; entries FILECP.DRV publishes (SPEC.md 2.8):
                                ; arm, paste, answer and the door. NOT
                                ; fcp_ncopy, which is `equ dsk_ncopy` and
                                ; resident, and NOT dsk_goto, which DISKOPS.DRV
                                ; needs mid-clone and which therefore stays
                                ; resident too
FCPE_ARM    equ 0               ; ...and their slots, in header order
FCPE_PASTE  equ 1
FCPE_ANSWER equ 2
FCPE_DOOR   equ 3               ; OSAPI_FILE_COPY's, both verbs (SPEC.md 22.24)
%endif

; The clipboard and the OPERATION are two records of one shape, and the
; second is a COPY of the first taken as a paste starts (fcp_paste) - or
; filled from registers by the published door (fcp_door, SPEC.md 22.24), which
; is what lets a package copy a file without disturbing what the user has on
; the clipboard. dsk_ncopy moves the whole record in one call, so the layout
; is pinned here and asserted below the two definitions.
%ifdef OS88_FAT32
FCP_CBSZ    equ 21              ; ...and on kern_mega the folder's HIGH word
                                ; last (2), so one copy still moves it whole
%else
FCP_CBSZ    equ 19              ; op (1), drive (1), folder (2), type (2),
                                ; name (13)
%endif
FCP_FARBIT  equ 0x80            ; OSAPI_FCP_FAR (apps/os88api.inc), AL's bit 7

; =============================================================================
; TWO SHAPES, ONE SOURCE (docs/plans/completed/KERN-SMALL-MODULE-SPLIT.md 9.2 wave 1)
; =============================================================================
; kern_big keeps every body below in `.cold`, resident, near-called from
; files.inc's own cold code - unchanged, to the byte. kern_small emits the same
; bodies into `.modp`, which tools/os88mod.py cuts out into FILECP.DRV, and
; mod_need reads back into a heap claim when the user copies something.
;
; Five macros carry the whole difference, so no body below is written twice and
; no %ifdef appears inside one:
;
;   FCPBODY   the label a body carries. `fcp_paste` resident; `fcp_paste_x` in
;             the image, with a resident stub of the public name in front of it
;             that loads the module and far-calls in.
;   FCPX      a call OUT of the image. Near on big. On small the image sits at
;             a heap address and everything it calls is at COLD_SEG, so it is
;             `call fcpx_go` with the target in the word after it - EXTD.DRV's
;             EXK device (extmod.inc's exk_go), one segment along: fcpx_go
;             builds the far frame into COLD_SEG:<name>, an assembly-time
;             constant, and the body's near `ret` lands on cold_kretf. FIVE
;             BYTES A SITE, the same as the `call COLD_SEG:xf_<name>` it
;             replaced, and NO resident thunk per routine: that was 35 of them,
;             140 bytes of kern_small's `.cold`, for routines only the image
;             ever called this way.
;   (a TAIL jump out is written as an explicit %ifdef at each of its eight
;    sites, NOT as a fifth macro - the four kernel size pass 14 added spell
;    their kern_big arm FCPXJ, below, for os88ovlchk's sake. It cannot stay a `jmp` on small - the
;    routine it lands in ends in a NEAR `ret` and the image was entered by a
;    FAR call, so the return would pop two bytes of a four-byte frame - but
;    tools/stkbalance.py reads SOURCE and does not expand macros, so a macro
;    that ENDS a path is a path it walks straight through into the next
;    routine's pops. The same goes for the shared epilogues below.)
;   (FCPXF, the resident `xf_<name>: call <name> / retf` entry, is gone: the
;    last one, xf_fm_stage_name, was FDLG.DRV's, and fdlg.inc reaches that
;    body through its own fdx_go now.)
;   ...and the shared register epilogues, same shape and same reason: a module
;   may not `jmp kretc_cx`, so the image carries its own (fcp_x5).
; =============================================================================
%ifdef FCP_MOD
  %macro FCPBODY 1
%1 %+ _x:
  %endmacro
  %macro FCPX 1
    call fcpx_go
    dw %1
  %endmacro
%else
  %macro FCPBODY 1
%1:
  %endmacro
  %macro FCPX 1
    call %1
  %endmacro
  ; FCPXJ - kern_big's TAIL jump out of a body (kernel size pass 14): the
  ; `%else` arm of a site whose FCP_MOD arm is `FCPX x / ret`. A macro and not
  ; a bare `jmp` because os88ovlchk files the whole file's bodies as `.modp`
  ; (it cannot evaluate this %ifdef, above) and would read a near jump out of
  ; the image; on kern_big this IS `.cold` and the jump is near. stkbalance
  ; never walks it: the `ret` of the arm before it ends the path
  %macro FCPXJ 1
    jmp %1
  %endmacro
%endif

; THE ARMS ARE THIS WAY ROUND ON PURPOSE, and it is tools/os88ovlchk.py's
; requirement rather than taste: that gate reads SOURCE and cannot evaluate a
; %ifdef, so it files everything after the LAST `section` directive it sees.
; With `.cold` written second it filed this file's bodies as cold while the
; image header and the epilogues stayed `.modp`, and reported every jump between
; them as a segment crossing. `.modp` last makes its model agree with the
; kern_small build, which is the one the check exists to protect.
%ifndef FCP_MOD
section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own, so it costs KERN_CODE_MAX
                                ; nothing. DS is still KERNEL_SEG, so every data
                                ; reference below is unchanged - but the DATA is
                                ; not, and stays in .text at every toggle here
%else
section .modp                   ; THE ON-DEMAND IMAGE (SPEC.md 2.8). The header
modp_hdr:                       ; is at offset 0 because vstart is 0 and
    dw 0x384F                   ; mod_check reads it through ES
    db MOD_VER
    db MOD_FCP
    dw BUILD_NUM                ; the commit...
    dw MOD_STAMP                ; ...and this build's LAYOUT
    dw modp_end                 ; MOD_H_IMG - vstart 0, so the end label IS it
    dw FCP_NENT
%ifdef MOD_CACHE
    dw MODP_BSS                 ; MOD_H_SCR: its whole bss, .modpb - KEPT
%else                           ; at its drop (2.8.3.4)
    dw 0                        ; MOD_H_SCR: freed at its drop (2.8.3)
%endif
    dw modp_e_arm               ; the FAR entries, never the bodies: an entry
    dw modp_e_paste             ; is reached by `call far`, so it has to end in
    dw modp_e_answer            ; a retf, and every body below keeps the near
    dw modp_e_door              ; `ret` cold code has always had
                                ; FOUR, AND `fcp_ncopy` IS NOT ONE OF THEM.
                                ; files.inc's other public name here is not a
                                ; body in this file at all - the `fcp_ncopy equ
                                ; dsk_ncopy` below makes it disk.inc's routine
                                ; under a second name, and that stays RESIDENT.
                                ; So it needs no entry, no stub and no load: a
                                ; caller of it reads no disk.
                                ; The last one IS here: OSAPI_FILE_COPY's door
                                ; (SPEC.md 22.24), the one entry in this image
                                ; reached from outside the file manager

modp_e_arm:     call fcp_arm_x
            retf
modp_e_paste:   call fcp_paste_x
            retf
modp_e_answer:  call fcp_answer_x
            retf
modp_e_door:    call fcp_door_x
            retf

; -----------------------------------------------------------------------------
; fcpx_go - the far call FCPX names, built by hand (extmod.inc's exk_go, with
; COLD_SEG for KERNEL_SEG): the call left the address of `dw target` on the
; stack, and this turns that one word into a far return to just past it with
; cold_kretf's near return on top, then RETFs into COLD_SEG:target - whose
; near `ret` lands on cold_kretf and its `retf` back here. Every register and
; the flags are preserved both ways (no ADD and no INC: LEA), so a body sees
; exactly what the site handed it - BP included, which drv_fs_call takes as
; its verb.
;
; It is the cost of a COLD path: ~300 cycles a hop more than the four-byte
; resident thunk it replaced, ~60 us on a 4.77MHz 8088. The busiest sites are
; the copy loop's, a handful per CHUNK (fcp_rdnext: dsk_bytes_secs_x,
; dsk_read_chain_x, dsk_next_clus_x), each chunk being whole `int 13h` calls
; at ~400 ms apiece. The frame at the body's entry is the six bytes the
; thunk's was; the peak inside this routine is 14 above the call.
; -----------------------------------------------------------------------------
fcpx_go:                        ; ovlchk: builds its own far frame
    push ax                     ; STKBALANCE-OK: a far frame built by hand, its
    push ax                     ; four slots spent by the RETF below and by the
    push ax                     ; target's own return through cold_kretf
    push ax
    push bp
    mov bp, sp                  ; [bp+2] offset, [bp+4] segment, [bp+6] the
    push bx                     ; near return, [bp+8] the far return's offset
%ifdef ROM_ADOPT                ; and [bp+10] the call's own return, which
    push ds                     ; becomes the far return's CS. The segment is
    KDATAR_M bx                 ; where `.cold` RUNS and not COLD_SEG: a module
    mov ds, bx                  ; names it only as a far call's segment, which
    mov bx, [api_coldseg]       ; is what mod_cfix finds (MOVABLE-COLD-PLAN
    mov [bp+4], bx              ; 4). DS is loaded rather than assumed: this
    pop ds                      ; image switches it around its own copies
%endif
    mov bx, [bp+10]
    mov [bp+10], cs
    mov word [bp+6], cold_kretf
%ifndef ROM_ADOPT
    mov word [bp+4], COLD_SEG
%endif
    lea bx, [bx+2]              ; past the `dw`
    mov [bp+8], bx
    mov bx, [cs:bx-2]           ; ...which names the target
    mov [bp+2], bx
    pop bx
    pop bp
    retf
%endif

; -----------------------------------------------------------------------------
; fcp_arm - put one of the acting window's entries on the clipboard
; in:  AL = FCP_COPY or FCP_CUT, BX = its directory index; [fm_vp] published
;      (fm_layout or fm_vp_set has run); gfx lock held
; out: CF=0 armed, CF=1 refused (nothing selected, or the parent link)
; clobbers: flags
;
; The parent link is refused for fm_arm_sel's reason (SPEC.md 19.5): '..' is
; a way out of the folder, not a thing in it. Everything else - a file, a
; package, a folder - is fair game.
; -----------------------------------------------------------------------------
FCPBODY fcp_arm
%ifdef FM_MSEL
    cmp byte [fcp_busy], 0      ; ONE entry on the clipboard ends any LIST
    jne .keepl                  ; (SPEC.md 22.27) - unless a paste is walking
    FCPX fcp_lfree              ; it, which then frees it itself
.keepl:
%endif

%ifdef FCP_MOD
    push ax
    push bx
    push cx
    push si
    push di
%else
    FCPX kentc_di               ; kern_big: the ladder is the frame - DX is
%endif                          ; banked too and kept (kernel size pass 17)
    mov [fcp_cbop], al
    mov di, [fm_vp]
    mov ax, bx                  ; the INDEX is an argument: Cut and Copy pass
    cmp ax, [di+FS_N]           ; FS_SEL, a drag passes the row it began on
    jae .none                   ; (0xFFFF fails this too)
    FCPX fm_stage_name          ; fm_name + [fm_ftype], out of THIS window's
    mov ax, [fm_ftype]          ; cache (SPEC.md 22.1)
    cmp ax, 3
    je .none
    mov [fcp_cbtype], ax
    mov al, [di+FS_DRV]
    mov [fcp_cbdrv], al
    mov ax, [di+FS_CWD]
    mov [fcp_cbcwd], ax
%ifdef OS88_FAT32
    mov ax, [di+FS_CWDH]        ; ...whole (SPEC.md 19.12.3)
    mov [fcp_cbcwh], ax
%endif
    mov si, fm_name             ; COPIED, not pointed at: fm_name is rewritten
    mov di, fcp_cbname          ; for every row the painter draws
    call fcp_n13
    clc
    jmp short .out
.none:
    mov byte [fcp_cbop], FCP_NONE
    stc
.out:
%ifdef FCP_MOD
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret
%else
    FCPXJ kretc_di              ; ...and CF, the answer, survives its pops
%endif

; fcp_ncopy - CX bytes from DS:SI to DS:DI. disk.inc's dsk_ncopy is this
; body to the instruction, and both are `.cold` = COLD_SEG.
fcp_ncopy   equ dsk_ncopy

; fcp_unbatch - end the write batch and pay SPEC.md 18.9's listing debt, in
; that order: dskw_batch gates the remount dskw_sync would otherwise defer.
; clobbers: nothing but flags (dskw_sync_x preserves every register) - which
; fcp_stop and fcp_step's .ask both rely on.
;
; dskw_sync_x AND NOT dsk_relist_x, and the difference is who pays. dsk_relist
; is an UNCONDITIONAL remount whenever a quiet switch left [dsk_lstale] set -
; real disk I/O, the scan, the sort and an icon read per file - whose only
; product is the GLOBAL listing, which no Disk window is drawn from
; (SPEC.md 22.8's account: a Disk window paints from its VIEW cache, fmv_mark
; has just marked it, and fm_paste_res's fmv_reload_all is the coherence pass
; every paste already pays). dskw_sync_x settles the same debt honestly: it
; marks every window showing this folder and publishes the
; empty-listing-plus-debt that dsk_relist collects on
; the next read. So the file manager sees exactly what it always saw, and a
; PACKAGE calling the door (SPEC.md 22.24) - which has no Disk window at all -
; no longer buys a remount per call for a listing nothing reads.
; (fcp_unbatch's body is below fcp_stop, which falls into it - kernel size
; pass 14)

; fcp_n13 - ...and the length THREE of its callers pass: an 8.3 display name
; (SPEC.md 19.1).  Leaves CX = 13 on return, exactly as `mov cx, 13` +
; call did - dsk_ncopy restores CX to its OWN entry value - and no caller
; reads CX after the copy.
fcp_n13:
    mov cx, 13
%ifdef FCP_MOD
    FCPX dsk_ncopy
    ret
%else
    FCPXJ dsk_ncopy                ; kern_big: a tail jump (size pass 14, -1)
%endif

; fcp_x5 - the epilogue of the three bodies that bank BX..DI: fcp_paste,
; fcp_answer and fcp_door. Below them nothing banks those five at all - that
; is fcp_run's free set - so this is the module's one save ladder.
;
; Reached by `jmp`, never `call`, so SP here is exactly what it was at the
; routine's own epilogue and the `ret` finds that routine's caller.  Each
; site's flag is already set above its jump.
;
; The order ENDS at bx, so it is not a suffix of any other pop ladder in the
; kernel and the two cannot be mistaken for one another.
fcp_x5:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret


; -----------------------------------------------------------------------------
; fcp_paste - start a paste into (AL = drive, BX = folder) (SPEC.md 22.3)
; in:  the target folder in AL/BX; gfx lock held
; out: AL = FCPS_*, and on FCPS_ASK the caller owes the user a question
; clobbers: AX, flags
;
; The target is an argument, not the acting window's own folder, because
; three surfaces name it differently: Paste means "this window's folder",
; Paste Into means "the folder under the pointer", and a drop means "the
; folder I was released over", possibly in a DIFFERENT window (SPEC.md 22.4).
; One engine, three callers that each know their own answer.
;
; Copies the clipboard into the operation record, spends a Cut, and runs
; (fcp_run). Everything after the first question re-enters through
; fcp_answer.
;
; THE CLIPBOARD IS COPIED, NOT USED IN PLACE, and the copy is what makes
; OSAPI_FILE_COPY (SPEC.md 22.24) a door rather than a second engine: the
; published body fills the same record from registers and enters fcp_run
; below, so a package's copy and the user's paste are one path - and a
; package copying a file while the user has something on the clipboard
; disturbs nothing, because the operation never reads the clipboard at all.
; -----------------------------------------------------------------------------
FCPBODY fcp_paste
    push bx
    push cx
    push dx
    push si
    push di
    mov ah, [fcp_cbop]          ; (AH: AL is the target drive, fcp_run's)
    test ah, ah                 ; FCP_NONE
    je .empty
    mov si, fcp_cbop            ; the clipboard record, whole, into the
    mov di, fcp_op              ; operation's (FCP_CBSZ, asserted below)
    mov cx, FCP_CBSZ            ; ...and dsk_ncopy hands CX back, so CH = 0
    FCPX dsk_ncopy              ; below: FCP_NONE, and [fcp_all]'s 'ask'
    cmp ah, FCP_CUT
    jne .keep                   ; a Cut is spent by its paste - however that
    mov [fcp_cbop], ch          ; paste ends - and a Copy stays, so it can
.keep:                          ; be pasted again. It USED to be spent in
%ifdef FM_MSEL
    ; ...and is it a LIST's (SPEC.md 22.27)? Then the clipboard is spent by its
    ; paste whatever the verb, and THIS TASK'S PURGE FLOOR goes up to the
    ; list's own rank (SPEC.md 50.6.6), so the copy buffer each entry claims
    ; cannot shed the list being walked; a list purged before the paste is an
    ; empty clipboard. Written here, its one caller (it was fcp_lbegin, kernel
    ; size pass 12: -6)
    cmp word [fcp_lcnt], 0
    je .single                  ; a single entry
    mov [fcp_cbop], ch          ; FCP_NONE: CH (asserted below)
    cmp word [fcp_lseg], 1      ; CF = 1 exactly when it was purged - and the
    jc .empty                   ; stale count goes at the next arm's lfree
    mov dh, [sch_cur]           ; OSAPI_MEM_FLOOR's one store, for this task
    mov dl, MEM_PG_MED          ; (DX is banked above)
    mov [mem_pg_fl], dx
    mov [mem_pg_finst], dl      ; ...stamped as the KERNEL's (BR-11): MED is
                                ; no instance's slot (asserted below), so no
                                ; window's teardown lifts it - only fcp_lend,
                                ; which every end of the list reaches, a closed
                                ; window's stop included (fm's .pastegone)
%if MEM_PG_MED < INST_MAX
  %error "fcp_paste stamps the floor's instance with MEM_PG_MED, a slot number"
%endif
.single:
%endif
                                ; fcp_stop, at the end; here, at the start, is
                                ; the same moment as far as anything that
                                ; reads the clipboard can tell, and it keeps
                                ; fcp_stop - which the door's operations end
                                ; through too - from spending a clipboard
                                ; that was not this operation's
    mov FCV(fcp_all), ch
    call fcp_run
%ifdef FM_MSEL
    call fcp_lnext              ; ...and the list's other entries after it
%endif
    SKIPF2                      ; over .empty's load, AL kept (the flags are
                                ; a clobber: kernel size pass 20, -1)
%if FCP_NONE != 0 || FCP_CBSZ > 255
  %error "fcp_paste writes FCP_NONE and a zero [fcp_all] out of CH = FCP_CBSZ >> 8"
%endif
.empty:
    mov al, FCPS_DONE           ; nothing on the clipboard is not an error,
                                ; it is a menu item that does nothing
%if FCPS_DONE > 255
  %error "fcp_paste's SKIPF2 steps over a two-byte `mov al, FCPS_DONE`"
%endif
    jmp fcp_x5

%ifdef FM_MSEL
; =============================================================================
; THE LIST (SPEC.md 22.27) - a Cut or Copy of a whole multi-selection.
; A clipboard has to hold NAMES, for 22.3's reason: Copy, go up a folder in
; the same window, Paste is the commonest shape of the gesture, and the
; re-list it does makes every index meaningless. So the set is copied, at the
; Cut or Copy, into ONE 1KB purgeable claim of 16-byte records, each the
; operation record's own (type word, 13-byte 8.3 name) pair (fm_mw_rec).
; Record 0 is ALSO the clipboard's own single record (fm_armset arms it with
; fcp_arm), so a paste of a list starts exactly as a paste of one entry does,
; and this code only runs the records AFTER it - from the last one down,
; which is one counter and not two; a listing is sorted, so the order of the
; writes is not seen. kern_big only: FM_MSEL is never set with FCP_MOD.
;
; [fcp_lseg] = the claim (MEM_P_FLIST's one naming word, 0 = none or purged),
; [fcp_lcnt] = its records, in BYTES - 16 a record (0 = the clipboard is a
; single entry) - and during a paste the records still to run, plus one.
; =============================================================================

; fcp_lnext - an entry of a list paste has ended with AL = FCPS_*: run the
; next, for as long as each one ends DONE. A question pauses the list with
; it; a failure or a stop ends it, and it is said once (SPEC.md 59).
; clobbers: fcp_run's free set - both callers banked it
%if FCP_COPY != FCP_CUT - 1
  %error "files.inc's fm_dgarm makes FCP_COPY out of FCP_CUT with one dec"
%endif
%if FCPS_DONE != 0 || FCPS_ASK != 1 || FCPS_ERR != 2
  %error "fcp_lnext splits FCPS_* three ways with one compare against ASK"
%endif
fcp_lnext:
    cmp word [fcp_lcnt], 0
    je .ret                     ; a single entry
    cmp al, FCPS_ASK            ; below it DONE (FERR_EXIST - the folder it
    je .ret                     ; came from - is a DONE, and the list goes
    jnc .stop                   ; on), above it ERR
    ; THE NEXT RECORD into the operation's own, which [fcp_all], the source
    ; and the target outlive. The naming word is read ONCE and the copy made
    ; under the same cli: the list is purgeable (MEM_P_FLIST), and another
    ; task's claim between a test and the movsb sheds it - mem_shed_one
    ; zeroes the word and frees the block - so a second read would copy from
    ; 0000:SI, and an unlocked copy from a freed one. It was fcp_lrec, a far
    ; routine in .text "where it costs no .cold rung", called from here
    ; alone (kernel size pass 13, -6)
    sub word [fcp_lcnt], 16
    jz .stop                    ; record 0 was the clipboard's: AL = DONE
    mov si, [fcp_lcnt]
    push es
    push ds
    pop es
    mov di, fcp_type
    mov cx, 15
    pushf
    cli
    mov ax, [fcp_lseg]          ; purged UNDER the paste - another task's
    or ax, ax                   ; claim, while a question was up: it ends,
    jz .gone                    ; AX = 0 = DONE
    push ds
    mov ds, ax
    rep movsb
    pop ds
.gone:
    popf
    pop es
    or ax, ax                   ; (popf put the flags back)
    jz .stop
    call fcp_run2
    jmp short fcp_lnext
.stop:
    FCPX fcp_lend
.ret:
    ret

%endif

; -----------------------------------------------------------------------------
; fcp_run - run the operation the record describes (module-internal)
; in:  AL = the destination drive, BX = its folder; fcp_op / [fcp_drv] /
;      [fcp_cwd] / [fcp_type] / fcp_name set; [fcp_all] set
;      fcp_run2: the same with [fcp_ddrv] / [fcp_dcwd] already stored
; out: AL = FCPS_*, and [fcp_err] = FERR_OK on FCPS_DONE, FERR_EXIST when
;      the destination was the folder the entry is already in (nothing to do,
;      nothing written - the paste treats that as done and the door reports
;      it), or the FERR_* behind FCPS_ERR
; clobbers: AX, BX, CX, DX, SI, DI, flags - FCP_RUN'S FREE SET
;
; **EVERYTHING REACHED FROM HERE MAY CLOBBER BX, CX, DX, SI AND DI.** fcp_run
; and fcp_step are entered from exactly three bodies - fcp_paste, fcp_answer
; and fcp_door - and all three bank BX..DI on entry and leave through
; fcp_x5, so nothing below them has a caller that reads one of the five
; across a call. The routines under here therefore save only what a SIBLING
; needs from them: fcp_scan keeps BX (the frame, which fcp_step hands on to
; fcp_mksub), fcp_rdnext keeps DI (fcp_xfer's WRITE_SEQ token on kern_big)
; and the rest of its set, and whatever writes ES puts it back, because the
; three bodies do not bank ES. A routine that says "fcp_run's free set" in its
; clobbers line is leaning on this paragraph; one that may be reached from
; anywhere else (fcp_n13, fcp_unbatch) keeps its own contract.
;
; The copy buffer is NOT claimed here. It used to be, ahead of the first step,
; and a same-volume Cut - which fcp_relink finishes with three directory
; writes and no data I/O - paid two root switches and a heap claim for a
; buffer it never touched. fcp_step claims it at .copyit, the first moment
; the copy engine is actually going to run; what that buys the published door
; is that a MOVE on one volume needs no free heap at all, which is the case
; the DOS shell reaches it from inside an fsx bracket (SPEC.md 96.30.6).
; -----------------------------------------------------------------------------
fcp_run:
    mov [fcp_ddrv], al
    mov FCV(fcp_dcwd), bx
%ifdef OS88_FAT32
    mov ax, [dsk_ch]            ; in: BX:[dsk_ch], the target folder whole
    mov [fcp_dcwd+2], ax        ; (FS_CWD_LD at the paste's caller; AX is
%endif                          ; dead: fcp_run2 reloads AL)
fcp_run2:
    cmp byte [dsk_mntok], 1
    jne .nodisk

    ; IS THE PASTE TARGET THE FOLDER THE CLIPBOARD ENTRY ALREADY LIVES IN?
    ; Then there is nothing to do, and doing it DESTROYS the thing being
    ; copied - the easiest case in the system to reach: Copy (or Cut) and
    ; then Paste without navigating anywhere. Source and destination are the
    ; same directory, so fcp_xfer would open a read stream on an entry and
    ; hand that entry's own name to dskw_write as a truncating create, which
    ; frees the chain the stream is walking; a folder is worse, fcp_mkroot
    ; ADOPTING the one already there, so the walk mirrors a directory into
    ; itself and a Cut finishes with dskw_rmtree on the destination. NOT
    ; fcp_selfchk's job: that one asks about the TREE, and only a folder can
    ; fail it; this asks about one directory and applies to every species. A
    ; no-op rather than an error, as fm_dgdrop decided for the same fact
    ; arriving as a drag: the clipboard stays armed. (It was fcp_here,
    ; written at its one call - kernel size pass 14: AX is dead on both
    ; arms, so it needs no bank.) The predicate is an AND, and the DRIVE is
    ; tested first because the self-check below asks the same question: one
    ; compare answers both, a different drive skipping the two at once
    ; (kernel size pass 21, -9 - it was the folder, then the drive, then the
    ; drive again)
    mov al, [fcp_drv]
    cmp al, [fcp_ddrv]
    jne .selfok                 ; across drives neither can hold
    mov ax, [fcp_cwd]
    cmp ax, FCV(fcp_dcwd)
%ifdef OS88_FAT32
    jne .there
    mov ax, [fcp_cwh]           ; ...and the high words (19.12.3)
    cmp ax, [fcp_dcwd+2]
%endif
    je .none
.there:

    ; A FOLDER MAY NOT BE PASTED INTO ITSELF. It was fcp_selfchk, called from
    ; here alone and written here (kernel size pass 18, -7): its refusal is
    ; .loop_err itself and its pass falls through. Its header:
    ; fcp_selfchk - refuse a folder pasted into itself or into its own subtree
    ; out: CF=1 = refuse
    ; clobbers: AX, BX, CX, DX, flags (fcp_run's free set - see fcp_run)
    ;
    ; Without it the walk creates a copy inside the directory it is reading and
    ; then finds that copy, forever - a loop bounded only by the disk filling up.
    ; The test is a walk UP from the destination looking for the source folder's
    ; cluster, which is the cheapest way to ask "is the source an ancestor of the
    ; destination" on a file system with no paths. Same drive only; across drives
    ; the two trees cannot touch (the test above).
    cmp word [fcp_type], 2      ; only a FOLDER can contain anything
    jb .selfok
    call fcp_srcclus            ; BX = the source folder's own cluster
    jc .selfok                  ; unreadable: the copy will fail honestly
    mov dx, bx
%ifdef OS88_FAT32
    call fcp_chi                ; ...its high word, banked: fcp_godst spends
    mov [fcp_selfh], ax         ; [dsk_ch]
%endif
    call fcp_godst
    jc .selfok
    mov cx, FCP_MAXD + 2        ; the walk up is bounded like every other
.selfup:
%ifdef OS88_FAT32
    mov ax, [dsk_cwd+2]         ; AX:[dsk_ch] = where the walk stands...
    mov [dsk_ch], ax
    cmp ax, [fcp_selfh]         ; ...all 32 bits of it against the source
    jne .selfne
    cmp dx, [dsk_cwd]
    je .loop_err                ; the destination IS the source, or is under
.selfne:                        ; it: either way the copy would eat itself
    or ax, [dsk_cwd]            ; ZF: both words 0, the root
    mov ax, [dsk_cwd]
%else
    mov ax, [dsk_cwd]
    cmp ax, dx
    je .loop_err                ; the destination IS the source, or is under
    or ax, ax                   ; it: either way the copy would eat itself
%endif
    jz .selfok                  ; reached the root without meeting it
    FCPX dsk_dotdot_x
    jc .selfok
%ifdef OS88_FAT32
    CLU_STX dsk_cwd             ; AX:[dsk_ch], dsk_up's answer (.selfup
                                ; reloads AX, and .loop_err sets the AL that
                                ; fcp_stop reads)
%else
    mov [dsk_cwd], ax
%endif
    loop .selfup
    jmp short .loop_err         ; the walk ran out: refused, as it was
.selfok:

%if FERR_OK != 0
  %error "fcp_run2 stores FERR_OK out of a zeroed AX"
%endif
    xor ax, ax                  ; (AL is fcp_step's to set on the way back)
    mov FCV(fcp_depth), ax
    mov FCV(fcp_started), al
    inc ax
    mov [fcp_busy], ax          ; busy, and FERR_OK into fcp_err, the byte
                                ; after it (AH = 0)
    jmp fcp_step                ; a tail call: AL = FCPS_* is its answer
.none:
    mov byte [fcp_err], FERR_EXIST  ; the truthful name for "the destination
    mov al, FCPS_DONE           ; already holds this": the door reports it and
    ret                         ; the paste, which reads AL alone, is done
.nodisk:
    mov al, FERR_NODISK         ; AL is the courier: it is dead here, and .err
    SKIPF2                      ; reloads it with FCPS_ERR one line down (test ax, imm16 over the mov: pass 15)
.loop_err:
    mov al, FERR_NAME
.seterr:
    mov [fcp_err], al
    mov al, FCPS_ERR
    jmp fcp_stop                ; not a bare busy=0: fcp_selfchk quiet-switches
                                ; volumes before this point, so an exit here
                                ; can owe the listing debt of SPEC.md 18.9 -
                                ; fcp_stop pays it and is a no-op for the
                                ; exits that owe nothing. Today's callers
                                ; full-remount afterwards anyway; this is
                                ; what keeps "every path back to the event
                                ; loop pays" true of the NEXT caller too


; -----------------------------------------------------------------------------
; fcp_srcclus - the clipboard entry's own first cluster
; out: CF=0 with BX = it; CF=1 = it could not be looked up
; clobbers: BX (the output), AX, CX, DX, SI, flags (fcp_run's free set)
; -----------------------------------------------------------------------------
fcp_srcclus:
    call fcp_gosrc
    jc .bad
    mov si, fcp_name
    FCPX dskw_stat_x            ; CF=0 with BX = first cluster, and that flag
.bad:                           ; IS this routine's answer - no second test
    ret

; -----------------------------------------------------------------------------
; fcp_claim - the copy buffer, for fcp_step's .copyit (SPEC.md 22.5, 50)
; in:  [fcp_drv] and [fcp_ddrv], both set; [fcp_seg] = 0 (no buffer held)
; out: CF=0 with [fcp_seg] the buffer and [fcp_chunk] the bytes one pass
;      moves; CF=1 with AL = FERR_NODISK (a volume would not mount) or
;      FERR_FULL (no run of heap big enough for one cluster) - in AL, because
;      fcp_step's .fail is where it lands
; clobbers: AX, BX, CX, DX, SI, flags (fcp_run's free set - see fcp_run)
;
; Four steps, and they were four routines (fcp_clspan, fcp_floor, fcp_bufget,
; fcp_chunkset) with one caller each; one body is what lets the cluster span
; ride in SI from the first step to the last instead of in .bss.
;
; 1. THE CLUSTER SPAN, from BOTH volumes and not the current one. A chunk has
;    to satisfy two separate multiples and they belong to different disks:
;
;    - the SOURCE's, because fcp_rdnext resumes the chain by stepping past the
;      last cluster dsk_read_chain touched. A take that ends mid-cluster skips
;      the rest of it, and the copy silently loses those bytes.
;    - the DESTINATION's, because dskw_append's precondition is that the file
;      it extends is already a whole number of clusters (SPEC.md 22.5).
;
;    Both are powers of two, so a multiple of the larger is a multiple of
;    both. This used to be `dskw_clbytes` of whichever volume happened to be
;    current when the buffer was claimed, which is right only when the two
;    agree - and they always did, because the formatter gave every partition
;    512-byte clusters. It gives them 1KB and 2KB now (SPEC.md 52.3), so a
;    31MB volume and a 6MB one disagree and the bug came out: a 116KB file
;    copied from the first to the second arrived 64,512 bytes long. The root
;    is used as the folder because a cluster size belongs to the VOLUME: two
;    quiet switches, once per operation.
;
; 2. THE FLOOR: FCP_MINKB, or ONE CLUSTER if that is bigger - because step 4
;    floors the chunk to a cluster multiple and a chunk of zero clusters reads
;    nothing at all. A 32MB FAT16 volume formatted with 32KB clusters is the
;    case: three kilobytes of buffer would divide to a zero chunk and the copy
;    would report success having written an empty file.
;
; 3. THE CLAIM, one for the whole operation, released by fcp_stop - including
;    the end that a question is still waiting on, which is why every exit
;    from this module goes through it. ITS BASE IS THE BUFFER: every heap
;    claim is 512-byte aligned (kernel.asm guards 6 and 6b - HEAP_SEG % 32,
;    every claim a whole number of KB, a DMA bump onto a 64KB page floor or a
;    whole number of KB below one), which is the same fact the loader stands
;    on when it reads a package image straight into its region. This used to
;    round the base up to 32 paragraphs and keep a second word for what
;    mem_free must be handed, behind a fallback for an unaligned base that
;    nothing could produce.
;
; 4. THE CHUNK: the buffer, rounded DOWN to whole clusters - dskw_append's
;    precondition (SPEC.md 22.5), so every append but the last lands on a
;    cluster boundary. NEVER zero: the floor is a whole cluster, so the
;    divide yields at least one. A zero chunk would read no bytes, which
;    fcp_xfer cannot tell from "finished", and the copy would truncate in
;    silence.
; -----------------------------------------------------------------------------
fcp_claim:
    mov al, [fcp_drv]           ; 1. the span
    xor bx, bx
%ifdef OS88_FAT32
    mov [dsk_ch], bx
%endif
    FCPX dsk_goto
    jc .nodisk
    FCPX dskw_clbytes
    xchg ax, dx                 ; DX = the source's cluster bytes - in DX
    mov al, [fcp_ddrv]          ; because dsk_goto keeps it on EVERY arm,
    xor bx, bx                  ; where CX, SI and DI are a redirected
%ifdef OS88_FAT32
    mov [dsk_ch], bx
%endif
    FCPX dsk_goto               ; volume's driver's (SPEC.md 19.2.2's clobber
    jc .nodisk                  ; note)
    FCPX dskw_clbytes
    cmp ax, dx
    jae .have
    xchg ax, dx                 ; AX = the larger (DX is not read again until
.have:                          ; the claim answers in it: kernel size pass
                                ; 21, -2)
    mov si, ax                  ; 2. the floor, in KB, rounded up - and SI
                                ; carries the span to step 4
    FCPX mem_bytes_kb_x
    cmp ax, FCP_MINKB
    jae .floor
    mov ax, FCP_MINKB
.floor:
    xchg ax, cx                 ; CX = the smallest buffer that can work here
    FCPX mem_avail_x            ; AX = largest free run in KB
    cmp ax, cx
    jb .full                    ; (CF = 1, the `jb`'s)
    cmp ax, FCP_MAXKB
    jbe .size
    mov ax, FCP_MAXKB
.size:                          ; 3. the claim, in PARAGRAPHS (the heap's
    mov cl, 6                   ; unit: the KB DMA door went at the flag day,
    shl ax, cl                  ; kernel size pass 19)
    mov bx, MEM_K_COPY
    mov cx, ax                  ; ...THE WHOLE BUFFER INSIDE ONE 64KB DMA PAGE
                                ; (SPEC.md 22.5.1). dsk_runcap splits a run at
                                ; the page (SPEC.md 18.91), so where this
                                ; buffer lands decides how often a chunk costs
                                ; two int 13h instead of one - and that made
                                ; the copy engine's cost depend on what else
                                ; the heap happened to be holding. Aligned, a
                                ; chunk smaller than the buffer never reaches
                                ; the boundary at all
    FCPX mem_claimp_dma_x
    jnc .claimed
    FCPX mem_claimp_x           ; ...and a heap with no page-aligned run
    jc .full                    ; still copies, exactly as it did before
.claimed:                       ; the segment comes back in DX, and AX still
    mov FCV(fcp_seg), dx        ; holds the paragraphs asked for
    mov cl, 4                   ; 4. the chunk: paragraphs -> bytes. 64KB
    shl ax, cl                  ; exactly wraps to 0 - the one count that does,
    jnz .round                  ; FCP_MAXKB being the cap - and takes the
    mov ax, FCP_MAXCH           ; largest whole-sector run below it instead
.round:
    xor dx, dx
    div si
    mul si                      ; floor(bytes / clusterbytes) * clusterbytes,
    mov FCV(fcp_chunk), ax      ; and CF = 0: the product fits in AX
    ret
.full:
    mov al, FERR_FULL           ; (`mov` writes no flag: CF is still 1)
    ret
.nodisk:
    mov al, FERR_NODISK         ; ...and here, from the `jc`
    ret

; -----------------------------------------------------------------------------
; fcp_stop - end the operation, however it ended
; in:  AL = the FCPS_* to report
; out: AL unchanged
; clobbers: BX, DX, flags (fcp_run's free set - see fcp_run; fcp_answer, its
;      one caller outside it, banks the same five)
;
; The copy buffer goes back first. The word is cleared BEFORE mem_free is
; asked, so it never names a freed block whatever mem_free answers, and a
; zero is what fcp_claim's contract and this routine both read as "none".
; -----------------------------------------------------------------------------
fcp_stop:
    xor dx, dx
    xchg dx, FCV(fcp_seg)       ; the buffer, and the word left 0
    mov bx, MEM_K_COPY          ; mem_free takes the owner word too, and
    FCPX mem_free_x             ; refuses a base that is not this owner's -
                                ; and NO BUFFER, DX = 0, is nobody's: a 0 is
                                ; mem_find_own's refusal, so it needs no test
                                ; of its own (fcp_lfree's rule; kernel size
                                ; pass 21, -4). It preserves AX, so AL
                                ; survives it
    shr byte FCV(fcp_dhold), 1  ; ...then fcp_step's DISKOPS hold, if it took
    jnc .nohold                 ; one (cleared either way) - unless a clone
    push ax                     ; armed while the question was up owns the
    FCPX fm_cldrop              ; image now (fm_cldrop's own rule). Never at
    pop ax                      ; .ask: a pause keeps it, like the buffer
.nohold:
    mov byte [fcp_busy], 0
                                ; ...and INTO fcp_unbatch (it was a call and a
                                ; ret): the deferred remount is spent by the
                                ; caller; the volume switches were quiet
                                ; (SPEC.md 18.9), so the global snapshot may be
                                ; this operation's debt - and the world is
                                ; about to repaint. AFTER dskw_batch, which
                                ; gates the sync it tail-calls; a no-op when
                                ; nothing is owed. The Cut used to be spent
                                ; HERE; it is spent where the clipboard is
                                ; copied (fcp_paste), because this routine ends
                                ; the door's operations too and those own no
                                ; clipboard to spend
fcp_unbatch:
    mov byte [dskw_batch], 0
%ifdef FCP_MOD
    FCPX dskw_sync_x
    ret
%else
    FCPXJ dskw_sync_x                ; kern_big: a tail jump (size pass 14, -1)
%endif

; -----------------------------------------------------------------------------
; fcp_answer - resume a suspended paste (SPEC.md 22.3)
; in:  AL = 0 stop / 1 replace this one / 2 replace all
; out: AL = FCPS_*
; clobbers: AX, flags
; -----------------------------------------------------------------------------
FCPBODY fcp_answer
    push bx
    push cx
    push dx
    push si
    push di
    cmp byte [fcp_busy], 0
    je .idle
    or al, al
    jz .stop                    ; (AL = 0 is FCPS_DONE already)
    mov FCV(fcp_ovw), al        ; the pending file may be replaced - and
    dec ax                      ; [fcp_all] is the answer less one: 0 for
    mov FCV(fcp_all), al        ; 'this one', the 0 a question was asked
                                ; under (fcp_file1 asks only then), and 1 for
                                ; 'all'. Both flags are read as zero / NOT
                                ; zero (kernel size pass 21: -3 against a
                                ; compare that stored only a 2)
    call fcp_step
%ifdef FM_MSEL
    call fcp_lnext              ; a list carries on past the answered entry
%endif
    jmp short .out
.stop:                          ; a stop is not a failure: what was already
    call fcp_stop               ; copied stays, and the line says so
%ifdef FM_MSEL
    FCPX fcp_lend               ; ...and a stop stops the whole LIST
%endif                          ; ...and falls into .idle's load: AL is 0
.idle:                          ; already, and fcp_stop and fcp_lend keep it
    mov al, FCPS_DONE           ; (kernel size pass 21, -2: .idle's jump)
.out:
    jmp fcp_x5
%if FCPS_DONE != 0
  %error "fcp_answer's stop reports FCPS_DONE out of the AL = 0 it tested"
%endif

; -----------------------------------------------------------------------------
; fcp_step - run the operation until it finishes, fails or must ask
; out: AL = FCPS_*
; clobbers: AX, flags (called with everything else already saved)
;
; Re-entrant across a question by construction: it reads its whole state out
; of .bss and writes it back before returning, so the answer path calls it
; again and nothing needs to be threaded through the event loop.
; -----------------------------------------------------------------------------
fcp_step:
    mov al, 1
    mov [dskw_batch], al        ; one remount for the whole operation, spent
                                ; by the caller (SPEC.md 18.4 rule 3)
    FCPX dsk_batch_begin_x  ; ...and one BPB validation per volume
                                ; for as long as the interface stays frozen
                                ; (SPEC.md 18.9.3). One slice is one batch: a
                                ; question or a finish unlocks, which ends it,
                                ; and the next slice opens another. It
                                ; preserves AX, so AL is still 1 here
    xchg al, FCV(fcp_started)   ; test AND set: AL = what it was
    test al, al
    jnz .walk

    ; --- the first step: the clipboard entry itself ---
    cmp byte [fcp_op], FCP_CUT  ; a same-volume move needs no data I/O at
%ifdef DSKW_DIRMOD              ; all (SPEC.md 22.6) - try that first, and
    jne .copyit                 ; fall through to the copy engine when it
%else                           ; declines. A Copy on kern_big holds nothing
    jne .claim                  ; (below), so it goes straight to its buffer:
%endif                          ; .copyit asked [fcp_op] again (kernel size
    mov al, [fcp_drv]           ; pass 21, -7)
    cmp al, [fcp_ddrv]
    jne .copyit
    call fcp_relink             ; CF=0 done, AX = 0 = FCPS_DONE - so fcp_stop
    jnc short fcp_stop          ; is the whole finish, a short jump BACK to it
                                ; where .ok's copy of it had fallen out of reach
                                ; (kernel size pass 21, -3); CF=1 with AX=0 not
                                ; attempted; CF=1 with AX = FERR_* past the
    or ax, ax                   ; point of no return - which lands on the `jc
    stc                         ; .fail` below with CF set: .fail is one byte
    jnz .jcfail                 ; past a short jnz's reach from here (pass 8)
%if FCPS_DONE != 0
  %error "fcp_step hands fcp_relink's AX = 0 to fcp_stop as FCPS_DONE"
%endif
.copyit:                        ; A Cut's rmtree runs in DISKOPS.DRV (SPEC.md
                                ; 18.5.3) - and on kern_small a FOLDER'S
                                ; mkdirs too, Copy or Cut: its image
    cmp word [fcp_type], 2
    jb .claim
    mov al, MOD_DISKOPS         ; goes in FIRST, so the buffer below is sized
    FCPX mod_live               ; from what it leaves. CF = 1: not live, so
    rcl byte FCV(fcp_dhold), 1  ; the hold is OURS (0 here: fcp_stop clears
    FCPX clo_need               ; it) - and a refusal is no refusal: each
.claim:                         ; verb still tries the load itself
    call fcp_claim              ; THE COPY BUFFER, CLAIMED ONLY NOW - after the
.jcfail:
    jc .fail                    ; re-link has had its chance, and before the
                                ; first thing the copy engine creates
                                ; (fcp_mkroot below), so a heap that cannot
                                ; fund it refuses having written nothing
    cmp word [fcp_type], 2      ; a plain file is the WALK's .plain with
    jb .plain                   ; [fcp_depth] still 0: .walk finds nothing
                                ; pending, .next finds depth 0 and goes to
                                ; .finish - the same destination this arm
                                ; jumped to, by the same route the suspend
                                ; case already took
.tree:
    call fcp_mkroot             ; create (or adopt) the folder in the target
    jc .fail                    ; ([fcp_depth] is 0: fcp_run2 zeroed it)
    call fcp_push               ; BX = the new folder's cluster
    jc .fail

.walk:
    cmp byte FCV(fcp_pend), 0   ; an answered question: finish that file
    je .next
    call fcp_file2
    jc .fail
    cmp byte FCV(fcp_pend), 0
    jne .ask
.next:
    cmp word FCV(fcp_depth), 0
    je .finish
    call fcp_frame              ; BX -> the top frame
    call fcp_scan               ; CF=1 = this directory is exhausted
    jc .updir
    cmp word FCV(fcp_ctype), 2  ; a subdirectory: mirror it and descend
    jne .plain
    call fcp_mksub
    jc .fail
    call fcp_push
    jc .fail
    jmp short .walk
.plain:
    call fcp_file1
    jc .fail
    cmp byte FCV(fcp_pend), 0
    jne .ask
    jmp short .walk
.updir:
%ifdef DSK_DSCAN
    cmp ax, FERR_NOENT          ; dsk_dscan's end; anything else is a read
%else                           ; error
    or ax, ax                   ; fcp_scan reports a read error in AX
%endif
    jnz .fail
    dec word FCV(fcp_depth)
    jmp short .walk

.finish:
    cmp byte [fcp_op], FCP_CUT  ; a Cut removes the source, and only once
    jne .ok                     ; every byte of it has arrived
    call fcp_srcdel
    jc .fail
.ok:
    mov al, FCPS_DONE
    jmp fcp_stop                ; a tail call: fcp_step has nothing of its own
                                ; on the stack here, and fcp_stop leaves AL
.ask:
    mov al, FCPS_ASK            ; (first: fcp_unbatch and dskw_sync keep AX,
    jmp fcp_unbatch             ; so its `ret` is ours - kernel size pass 18)
                                ; the pause is a trip through the event loop,
                                ; where anything else that writes must behave
                                ; normally (fcp_step raises the batch again on
                                ; the way back in) and where the listing must
                                ; be this volume's again (SPEC.md 18.9) - the
                                ; same pair, for the same two reasons, as the
                                ; one in fcp_stop. The buffer and the frames
                                ; stay claimed: this is a pause, not an end
.fail:
    jmp fcp_run2.seterr         ; fcp_run2's own three-instruction exit (pass 16)

; -----------------------------------------------------------------------------
; fcp_relink - move an entry inside ONE volume by moving its directory entry
; out: CF=0 with AX = 0 = done; CF=1 with AX = 0 = not attempted (the caller
;      falls back to the copy engine); CF=1 with AX = FERR_* = failed past the point of
;      no return
; clobbers: AX, BX, CX, DX, SI, DI, flags (fcp_run's free set - see fcp_run)
;
; A same-volume move needs no data I/O at all (SPEC.md 22.6): the chain is
; already where it belongs and only the name of it changes hands. Three
; sector writes, against a read and a write per cluster - a folder of
; packages moves in less time than the copy path took to read one of them.
;
; It DECLINES rather than competes. Another drive, a name the destination
; already holds, a full destination directory, a source it cannot read: AX =
; 0 and the engine that knows how to ask about overwrites takes it. That is
; what keeps this an optimisation rather than a second set of semantics.
;
; Two things make it cheap. dskw_raw still holds the SOURCE's thirty-two
; bytes when the destination's lookup fails - dskw_stat bails inside
; dskw_find, which is the only thing that writes them - so the entry that
; lands in the destination carries the real 32-bit size AND the original
; timestamps, which building a fresh one through dskw_commit would not.
; And [dskw_zapnext] is consumed by dskw_ent_store, not by dskw_commit, so
; taking the slot that IS the end-of-directory marker is handled by the same
; routine that writes the entry.
;
; The order is binding: the destination entry is written BEFORE the source is
; unnamed. A crash between the two leaves the chain named from two
; directories - visible, and the user can delete one. The other order loses
; the file.
; -----------------------------------------------------------------------------
fcp_relink:
    call fcp_gosrc              ; the source entry, raw
    jc .no
%ifdef OS88_REDIR               ; (kern_small: SPEC.md 62.9.2.3)
    cmp byte [dsk_vkind], DVK_FILE
    je .no                      ; A REDIRECTED VOLUME DECLINES THIS WHOLE
%endif
                                ; PATH (SPEC.md 62.9.7). Everything below is
                                ; raw directory SLOTS - dskw_ent_store into
                                ; [dskw_fsec]/[dskw_foff], the 0x00
                                ; terminator, fcp_rlup rewriting the moved
                                ; folder's own on-disk '..' - and there are
                                ; none. It costs nothing to refuse: this is
                                ; a fast path with a fallback, so AX = 0
                                ; "not attempted" sends the caller into the
                                ; copy engine, which is entirely built here.
                                ; The '..' is moot too - FSV_CHDIR answers
                                ; the parent handle, so there is no on-disk
                                ; link to go stale
    mov si, fcp_name            ; ...for ALL THREE lookups below: dskw_stat,
                                ; dskw_take_slot, dskw_ent_store and dsk_goto's
                                ; quiet and dsk_chdir_q arms all keep SI, and
                                ; its FSV arm is out of reach - a redirected
                                ; volume declined above, and both ends are on
                                ; it (fcp_step asked)
    FCPX dskw_stat_x            ; dskw_raw = its 32 bytes, BX = first cluster
    jc .no
    mov FCV(fcp_rlclus), bx
%ifdef OS88_FAT32
    mov ax, [dsk_ch]            ; whole: a FAT volume's stat (a redirected
    mov [fcp_rlclus+2], ax      ; one declined above; AX is fcp_godst's)
%endif

    call fcp_godst              ; the destination must not hold that name
    jc .no
    FCPX dskw_stat_x
    jnc .no                     ; it does: the copy path knows how to ask
    cmp ax, FERR_NOENT
    jne .no
    cmp word [DSKW_FNONE], 0xFFFF   ; (the HIGH word on kern_big, 18.7.5)
    je .no                      ; no reusable slot: FERR_DIRFULL is the copy
                                ; engine's to report, with its own message

    FCPX dskw_take_slot         ; adopt the slot dskw_find spotted - diskw.inc's,
                                ; `.cold` like this, so the call is near
    FCPX dskw_ent_store
    jc .no                      ; nothing written yet: still declinable

    call fcp_gosrc              ; ...and ONLY now unname the source -
    jc .half                    ; WITHOUT freeing its chain, the one delete
    FCPX dskw_stat_x            ; in this system that leaves the clusters
    jc .half                    ; alone: the entry just written in the
    mov byte [dskw_raw], 0xE5   ; destination owns them now, and dskw_delete
    mov byte [dskw_zapnext], 0  ; would take the moved file with it. The
    FCPX dskw_ent_store         ; stat locates it (dskw_dsec/doff and
    jc .half                    ; dskw_raw); 0xE5 is SPEC.md 19's deleted
                                ; marker

    cmp word [fcp_type], 2      ; a folder's own '..' has to follow it:
    jae .rlup                   ; below, past .no
.done:
    xor ax, ax                  ; CF = 0 - and AX = 0, FCPS_DONE, which
    ret                         ; fcp_step hands straight to fcp_stop
.half:
    mov ax, FERR_IO             ; past the point of no return: the entry is
    ret                         ; in the destination and the source still
                                ; names it. Reported, never retried - CF = 1:
                                ; all three ways here are a `jc` (kernel size
                                ; pass 21, -1: the `stc`)
.no:
    xor ax, ax                  ; not attempted, nothing written
    stc
    ret
    ; A MOVED FOLDER'S OWN '..' FOLLOWS IT, best effort: the move has
    ; happened either way, and a stale '..' is a wrong parent link, not a
    ; lost file. Entry 1 of a subdirectory is '..' by spec, which is the same
    ; fact dsk_dotdot rests on (SPEC.md 19.2) - and it is checked here rather
    ; than assumed, because everything read off the disk is hostile. Without
    ; this the moved folder still lists and still opens, but going UP out of
    ; it lands in the folder it used to live in. (It was fcp_rlup, written at
    ; its one call - kernel size pass 14, past .no so the jumps above keep
    ; their short reach)
.rlup:
    push es
    push ss                     ; ES = LOW_SEG (SPEC.md 2.1), which is what SS names
    pop es
%ifdef OS88_FAT32
    mov ax, [fcp_rlclus+2]      ; AX:[dsk_ch]
    mov [dsk_ch], ax
%endif
    mov ax, FCV(fcp_rlclus)
%ifdef OS88_BIGVOL
    FCPX dsk_c2lba_arm_x        ; AX = the folder's first sector, its high
%else                           ; word armed (SPEC.md 18.7.5)
    FCPX dsk_clus2lba_x ; AX = the folder's first sector
%endif
    jc .rlout
    FCPX dsk_rd1_x              ; (AX, the sector, is kept: dsk_rd1_x spends
    jc .rlout                   ; BX and CX alone - kernel size pass 21, -2)
    cmp word [es:dsk_secbuf+32], '..'   ; the first TWO bytes of the name,
    jne .rlout                    ; in one compare
    mov bx, FCV(fcp_dcwd)
    mov [es:dsk_secbuf+32+DSK_R_CLUS], bx
%ifdef OS88_FAT32
    cmp byte [dsk_fattype], 2   ; FAT32: '..' carries FstClusHI @20 too (0
    jne .rl16                   ; for the root, as fcp_dcwd's 0 already is)
    mov bx, [fcp_dcwd+2]
    mov [es:dsk_secbuf+32+DSK_R_CLHI], bx
.rl16:
%endif
%ifdef OS88_BIGVOL
    FCPX dsk_c2arm_x            ; [dsk_c2hi] is still the folder's: the read
%endif                          ; between spent [dsk_lbahi], not it
    FCPX dsk_wr1_x
.rlout:
    pop es
    jmp short .done


; -----------------------------------------------------------------------------
; fcp_frame / fcp_push - the frame stack (module-internal)
; fcp_frame: out BX -> the top frame (depth >= 1 assumed)
; fcp_push:  in BX = the new destination folder's cluster, [fcp_csrc] its
;            source; out CF=0, or CF=1 = FCP_MAXD exceeded (AX = FERR_DIRFULL -
;            the truthful shape of "this tree is deeper than we walk")
; clobbers: AX, BX, DX, flags - both. Every caller is fcp_step, whose own
;      callers bank BX..DI around it, or fcp_file1's publish block (it was
;      fcp_fnames), which reloads AX, BX and DX after it; none of them reads
;      AX or DX across the call.
;
; fcp_frame FALLS INTO fcp_faddr, the address of frame AX: in AX = the index;
; out BX -> the frame, AX = whatever BX held on the way in, DX = 0 (the high
; half of a product under 64K). The `xchg` is load-bearing and must not be
; tidied into a `mov`: fcp_push arrives with the new folder's cluster in BX
; and needs it back in AX.
; -----------------------------------------------------------------------------
fcp_frame:
    mov ax, FCV(fcp_depth)
    dec ax                      ; the TOP frame is fcp_push's at depth-1
fcp_faddr:
    mov dx, FCP_FSIZE
    mul dx                      ; DX:AX, and DX = 0: the product is tiny
    add ax, fcp_stack           ; (no carry: CF = 0 out of here)
    xchg ax, bx
    ret

fcp_push:
    mov ax, FCV(fcp_depth)
    cmp ax, FCP_MAXD
    jae .deep
    inc word FCV(fcp_depth)
    call fcp_faddr              ; BX -> the new frame, AX = its destination
    mov FF(FCP_FDST), ax
    mov ax, FCV(fcp_csrc)
    mov FF(FCP_FSRC), ax
    mov FF(FCP_FPOS), dx        ; 0, out of the `mul` - and CF = 0 out of
%ifdef OS88_FAT32
    call fcp_chi                ; the destination's high word: BX's caller's
    mov FF(FCP_FDSTH), ax       ; stat (fcp_ensure) left it in [dsk_ch]
    mov ax, [fcp_csrc+2]
    mov FF(FCP_FSRCH), ax
    clc                         ; (fcp_chi's compare wrote CF)
%endif
    ret                         ; fcp_faddr's `add`: no `mov` writes a flag
.deep:
    mov ax, FERR_DIRFULL
    stc
    ret

; -----------------------------------------------------------------------------
; fcp_scan - the next usable entry of the top frame's SOURCE directory
; in:  BX -> the frame
; out: CF=0 with fcp_cname / [fcp_ctype] / [fcp_csrc] set and
;      the frame's ordinal advanced past it; CF=1 with AX = FERR_NOENT
;      (exhausted; 0 on kern_small, whose walk is its own) or FERR_IO
; clobbers: AX, CX, DX, SI, DI, flags (fcp_run's free set); BX and ES are kept
;
; The walk is disk.inc's dsk_dscan, shared with dsk_find (OSAPI_FILE_FIND):
; it resumes at the frame's ordinal - a RAW slot on a FAT volume, so one
; sector read a call, and a dense row on a redirected one, one FSV_ENUM - and
; answers the next live entry with dsk_ent staged and where to start next.
; A copy does not modify the source directory, so the ordinal stays valid
; across everything that happens between two calls: the scan of another
; directory, a write into the destination, and a trip through the event loop
; while a question is answered.
;
; DL = 0 asks for the LISTING's filter (SPEC.md 19), not the disk's, so what
; you see in the window is what gets copied - a hidden or system file is not
; silently carried along, and neither is a long-name fragment.
; -----------------------------------------------------------------------------
%ifdef DSK_DSCAN
fcp_scan:
    push bx                     ; ...the frame, which fcp_step hands on to
    mov di, bx                  ; fcp_mksub. DI -> the frame
%ifdef OS88_FAT32
    mov ax, FD(FCP_FSRCH)       ; BX:[dsk_ch]
    mov [dsk_ch], ax
%endif
    mov al, [fcp_drv]
    mov bx, FD(FCP_FSRC)
    FCPX dsk_goto
    jc .ioerr
%ifdef OS88_FAT32
    mov ax, FD(FCP_FSRCH)       ; ...and AX:[dsk_ch] for the walk: the goto
    mov [dsk_ch], ax            ; does not promise to keep it
%endif
    mov ax, FD(FCP_FSRC)        ; the folder...
    mov cx, FD(FCP_FPOS)        ; ...where this frame got to...
    xor dx, dx                  ; ...the listing's filter (DL = 0)...
    push bp
    xor bp, bp                  ; ...and the very next live entry
    FCPX dsk_dscan              ; (DI and ES come back as they went)
    pop bp
    jc .out                     ; AX = FERR_NOENT exhausted, or FERR_IO
    mov FD(FCP_FPOS), cx        ; consumed
    mov si, dsk_ent             ; SI and DI are dead from here to the `ret`
    mov di, fcp_cname           ; (dsk_ent is scratch every caller rewrites)
    call fcp_n13
    mov ax, [dsk_ent+16]
    mov FCV(fcp_ctype), ax
    mov ax, [dsk_ent+18]
    mov FCV(fcp_csrc), ax
%ifdef OS88_FAT32
    call fcp_chi                ; dsk_synth's [dsk_ch] (the listing's +14)
    mov [fcp_csrc+2], ax
    clc                         ; (fcp_chi's compare wrote CF)
%endif                          ; ...and elsewhere CF = 0 is the `jc .out`'s,
    jmp short .out              ; which fcp_n13 and the `mov`s keep (kernel
.ioerr:                         ; size pass 21, -1)
    mov ax, FERR_IO             ; CF = 1: the `jc` that got here (-1)
.out:
    pop bx
    ret
%else
fcp_scan:
    push bx                     ; ...the frame, which fcp_step hands on to
    push es                     ; fcp_mksub - and ES, for the module's callers
    mov di, bx                  ; DI -> the frame, held throughout
    push ss
    pop es
    mov al, [fcp_drv]
    mov bx, FD(FCP_FSRC)
    FCPX dsk_goto
    jnc .fatwalk                ; (kern_small: no redirected volumes)
.fsio:
    jmp .ioerr

.fatwalk:
    mov ax, FD(FCP_FSRC)
    FCPX dsk_dirw_start_x
    mov ax, FD(FCP_FPOS)       ; the ordinal splits into a sector and a slot,
    mov bx, ax                  ; and both ride in REGISTERS to the end of the
    and bx, 15                  ; walk: BX = the slot to resume at, DX = the
    mov cl, 4                   ; whole sectors to skip. The dsk_dirw_* trio
    shr ax, cl                  ; preserves both, and nothing else in this
    xchg ax, dx                 ; arm writes either until .stage exits
.skipsec:
    dec dx                      ; (at most 4,095, so the sign is the end)
    js .readsec                 ; dsk_dirw_next only computes LBAs - skipping
    FCPX dsk_dirw_next_x        ; whole sectors reads nothing
    jc .end
    jmp short .skipsec
.readsec:
    FCPX dsk_dirw_get_x ; dsk_secbuf = the sector holding the
    jnc .secok                  ; ordinal (SPEC.md 19.2.3)
    jz .end                     ; ZF=1: the chain ended (the thunk's retf
                                ; keeps the flags dsk_dirw_get_x answered)
    jmp .ioerr
.secok:
    mov si, bx
    mov cl, 5
    shl si, cl                  ; slot * 32
    add si, dsk_secbuf
    mov cx, 16
    sub cx, bx                  ; slots left in this sector, always >= 1
.entry:
    mov al, [es:si]
    test al, al
    jz .end                     ; 0x00: end of directory, per spec
    inc word FD(FCP_FPOS)      ; consumed, whatever it turns out to be
    cmp al, 0xE5
    je .next
    cmp al, '.'
    je .next                    ; the on-disk dot links (SPEC.md 19)
    cmp al, 0x20
    je .next
    mov ah, [es:si+DSK_R_ATTR]
    test ah, 0x0E               ; the volume label, or hidden or system,
    jnz .next                   ; exactly as the listing - and a long-name
                                ; fragment, whose attribute 0x0F carries all
                                ; three, which is the listing's reason too
    FCPX dsk_synth_x              ; ES:SI -> dsk_ent (SPEC.md 19): the display
                                ; name, the type word, the cluster, the size
.stage:                         ; ...and FSV_ENUM's answer arrives here too
    mov si, dsk_ent             ; SI and DI are dead from here to the `ret`
    mov di, fcp_cname           ; below - every path out of .stage is this
    call fcp_n13                ; routine's own exit.
                                ; (dsk_ent is scratch every caller rewrites)
    mov ax, [dsk_ent+16]
    mov FCV(fcp_ctype), ax
    mov ax, [dsk_ent+18]
    mov FCV(fcp_csrc), ax
    clc
    jmp short .out
.next:
    add si, 32
    loop .entry
    xor bx, bx                  ; this sector is spent; the ordinal has kept
    jmp .readsec                ; up with it, so the next one starts at 0
.end:
    xor ax, ax
    jmp short .bad
.ioerr:
    mov ax, FERR_IO
.bad:
    stc
.out:
    pop es
    pop bx
    ret
%endif

; -----------------------------------------------------------------------------
; fcp_mkroot - create (or adopt) the pasted folder in the destination
; out: CF=0 with BX = its first cluster and [fcp_csrc] = the source's;
;      CF=1 with AX = FERR_*
; clobbers: AX, BX, CX, DX, SI, flags (fcp_run's free set - see fcp_run)
;
; "A folder that already exists is not an overwrite" (SPEC.md 22.3): if the
; name is there and IS a folder, it is adopted and the recursion continues
; into it. If it is there and is a FILE, that is a genuine collision a mkdir
; cannot resolve, and it is reported rather than guessed at.
; -----------------------------------------------------------------------------
fcp_mkroot:
    call fcp_srcclus            ; BX = the source folder's own cluster
    jc .out
    mov FCV(fcp_csrc), bx
%ifdef OS88_FAT32
    call fcp_chi                ; ...whole (AX is spent: fcp_godst reloads AL)
    mov [fcp_csrc+2], ax
%endif

    ; --- CAN this source be walked at all? (SPEC.md 62.9.7) ---------------
    ; fcp_srcclus left the SOURCE volume standing, which is the only place
    ; this question can be asked: a redirected source whose driver publishes
    ; no FSV_ENUM answers every fcp_scan with CF=1 and AX=0, and that is
    ; letter for letter what the END of a folder answers - so the walk would
    ; build the top folder, find it empty and report FCPS_DONE over a copy
    ; that moved nothing. Asked HERE and not in fcp_scan because it is one
    ; probe per paste instead of one per entry, and because it comes before
    ; the destination folder is made rather than after.
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3
    cmp byte [dsk_vkind], DVK_FILE
    jne .dest
    push bp
    mov bp, FSV_ENUM
    FCPX drv_fs_has
    pop bp
    jc .noenum
%endif
.dest:
    call fcp_godst
    jc .out
    mov si, fcp_name
    jmp short fcp_ensure        ; ...whose CF is this routine's answer
%ifdef OS88_REDIR
.noenum:
    mov ax, FERR_PROT           ; the same honest refusal dskw_rmbody gives
%endif
.out:                           ; for the same absence (SPEC.md 62.10.4.5).
    ret                         ; CF is still set by the `jc` that got here

; -----------------------------------------------------------------------------
; fcp_mksub - the same, for the subdirectory fcp_scan just named
; in:  BX -> the top frame
; out: CF=0 with BX = the mirror's first cluster; CF=1 with AX = FERR_*
; clobbers: AX, BX, CX, DX, SI, flags (fcp_run's free set - see fcp_run)
;
; FALLS INTO fcp_ensure, whose CF is this routine's answer.
; -----------------------------------------------------------------------------
fcp_mksub:
%ifdef OS88_FAT32
    mov ax, FF(FCP_FDSTH)       ; BX:[dsk_ch]
    mov [dsk_ch], ax
%endif
    mov al, [fcp_ddrv]
    mov bx, FF(FCP_FDST)        ; (BX is the output: the frame is not needed
    FCPX dsk_goto               ; again until fcp_step asks for it)
    jc fcp_mkroot.out           ; ...its CF = 1 is the answer (pass 16)
    mov si, fcp_cname

; -----------------------------------------------------------------------------
; fcp_ensure - make SI a folder of the current directory, or adopt it
; in:  SI -> a NUL 8.3 name; the destination directory is current
; out: CF=0 with BX = its first cluster; CF=1 with AX = FERR_*
; clobbers: AX, BX, CX, DX, flags - dskw_stat answers a size in DX:CX
; -----------------------------------------------------------------------------
fcp_ensure:
    FCPX dskw_stat_x            ; CF=0: it is already there
    jc .make
    test al, DSKW_DIR           ; ...and `test` has cleared CF, which is this
    jz .clash                   ; arm's whole answer: a FILE of that name is
    ret                         ; a clash mkdir cannot fix
.make:
    cmp ax, FERR_NOENT
    jne .fail                   ; a lookup that failed for another reason
    FCPX dskw_mkdir_x
    jc .fail
                                ; the mount's own answer for where it landed,
                                ; and its CF is ours. A far call on kern_small,
                                ; whose `ret` is what this routine's near
                                ; caller unwinds, and a tail jump on kern_big.
                                ; Legal because this routine pushes nothing of
                                ; its own
%ifdef FCP_MOD
    FCPX dskw_stat_x
    ret
%else
    FCPXJ dskw_stat_x                ; kern_big: a tail jump (size pass 14, -1)
%endif
.clash:
    mov ax, FERR_EXIST
.fail:
    stc
    ret

; -----------------------------------------------------------------------------
; fcp_file1 - copy the pending file, asking first if it would replace one
; in:  for the first step, fcp_name / [fcp_cwd] / [fcp_drv] name the source
;      and [fcp_dcwd] the target; inside the walk, fcp_cname and the top
;      frame do. [fcp_intree] says which.
; out: CF=0 and [fcp_pend] = 1 when a question is owed, 0 when the file is
;      copied; CF=1 with AX = FERR_*
; clobbers: AX, BX, CX, DX, SI, DI, flags (fcp_run's free set - see fcp_run)
; -----------------------------------------------------------------------------
fcp_file1:
    xor ax, ax
    mov FCV(fcp_pend), ax       ; no question owed until one is found, and no
                                ; verdict: fcp_ovw is the byte after it
    mov FCV(fcp_ovwsz), ax      ; ...and it replaces nothing until proven
    mov FCV(fcp_ovwsz+2), ax    ; otherwise (SPEC.md 22.5.2)
    ; --- PUBLISH this file's source and destination (it was fcp_fnames,
    ; written at its one call: kernel size pass 21, -4) ---------------------
    ; out: fcp_fname = its name, [fcp_fsclus] the source directory and
    ; [fcp_fdclus] the destination - on the OPERATION's two drives, [fcp_drv]
    ; and [fcp_ddrv], at every depth: a tree does not change volume on the
    ; way down, so fcp_gofs and fcp_gofd read those directly. The first step
    ; and the walk name a file differently - the clipboard entry itself
    ; versus whatever fcp_scan just found - and resolving that here means
    ; fcp_file1, fcp_file2 and the question all read one set of words.
    mov si, fcp_name            ; the operation's entry itself: its name and
    mov ax, [fcp_cwd]           ; its two folders, in AX and DX...
    mov dx, FCV(fcp_dcwd)
%ifdef OS88_FAT32
    mov cx, [fcp_cwh]           ; ...and their high words in CX and DI
    mov di, [fcp_dcwd+2]
%endif
    cmp word FCV(fcp_depth), 0
    je .st
    mov si, fcp_cname           ; ...or, inside the walk, the top frame's
    call fcp_frame              ; BX -> it (AX, BX and DX spent: reloaded)
    mov ax, FF(FCP_FSRC)
    mov dx, FF(FCP_FDST)
%ifdef OS88_FAT32
    mov cx, FF(FCP_FSRCH)
    mov di, FF(FCP_FDSTH)
%endif
.st:                            ; ONE set of stores for both (kernel size
    mov FCV(fcp_fsclus), ax     ; pass 21, -6)
    mov FCV(fcp_fdclus), dx
%ifdef OS88_FAT32
    mov [fcp_fsclus+2], cx
    mov [fcp_fdclus+2], di
%endif
    mov di, fcp_fname           ; ...and it lands under the same name at the
    call fcp_n13                ; other end, which is what a copy means here:
                                ; fcp_wprep and fcp_undo read this one word
                                ; for the destination too
    call fcp_gofd               ; does the destination already hold it?
    jc fcp_ensure.fail          ; (the two exits are fcp_ensure's, just above:
                                ; kernel size pass 17)
    mov si, fcp_fname
    FCPX dskw_stat_x
    jc .free                    ; FERR_NOENT is the ordinary case
    test al, DSKW_DIR
    jnz fcp_ensure.clash        ; a FOLDER of that name: not a replaceable
    mov FCV(fcp_ovwsz), cx      ; a FILE of that name: its clusters come back
    mov FCV(fcp_ovwsz+2), dx    ; when dskw_write replaces it, so fcp_room may
                                ; count them as room. Banked HERE because this
                                ; is the one stat the engine already does -
                                ; asking again at the check would be a second
                                ; directory walk for a number we have held all
                                ; along
    cmp byte FCV(fcp_all), 0    ; file, and not something to silently remove
    jne .go                     ; "replace all" was answered earlier
    inc byte FCV(fcp_pend)      ; suspend: fcp_cname is what to ask about.
    ret                         ; 0 -> 1, and `inc` leaves CF as the `cmp`
                                ; above left it: 0, a compare against 0 never
                                ; borrows
.free:
    cmp ax, FERR_NOENT
    jne fcp_ensure.fail
.go:
    jmp fcp_xfer                ; ...whose CF and AX are this routine's

; -----------------------------------------------------------------------------
; fcp_rdnext - read the next chunk of that file into the copy buffer
; in:  the SOURCE directory is current
; out: CF=0 with AX = bytes read, 0 = the file is finished; CF=1 = FERR_*
; clobbers: AX (the output), BX, CX, DX, SI, ES, flags (fcp_run's free set); DI kept
;
; KERN_BIG READS THROUGH OSAPI_FILE_READ_SEQ'S BODY (SPEC.md 18.4.8), which is
; resident there anyway and is this routine's job written once: a cursor that
; remembers the last cluster read, so a chunk costs one FAT link and not a walk
; from the front, the run coalescer of dsk_read_chain, the byte-count stop, a
; short chain answered FERR_IO, and a redirected volume's FSV_READAT. The
; cursor goes COLD - one stat by name and a walk to the offset - only when
; [dsk_mgen] moves under it: a committed write, the START of a WRITE_SEQ hold,
; or a mount that re-reads a BPB. A copy inside one volume, or between two
; fixed disks, is therefore cold for its first chunks only; one whose other
; side is a floppy is cold every chunk, which WRITE_SEQ's token already is
; there (docs/reports/FILECP-SIZE-2026-10-18.md 5.2).
;
; kern_small has no READ_SEQ, so it keeps the walker below the %else: ONE
; dsk_read_chain call per chunk, resumed past [dsk_chain_end] with one
; dsk_next_clus. The chunk is a cluster multiple of BOTH volumes (fcp_claim),
; so every take but the last ends exactly on a cluster boundary and the resume
; point is exact - and that is also READ_SEQ's capacity rule, so both arms
; take the same chunk. **A chain that ends before the size says it should is
; an error** on both, where a cluster-at-a-time loop once returned short and
; silently truncated the copy (SPEC.md 22.5).
; -----------------------------------------------------------------------------
; (kern_big's is written at its one call, fcp_xfer's .chunk - kernel size
; pass 21, -6 with the ES bank it carried)
%ifndef KERN_BIG
fcp_rdnext:
    push di                     ; the rest is fcp_run's free set, and ES is
                                ; fcp_xfer's to put back
    mov es, FCV(fcp_seg)
    mov ax, FCV(fcp_rsz)        ; take = min(what is left, one chunk)
    cmp word FCV(fcp_rszh), 0
    jne .full                   ; more than 64KB left: a whole chunk
    cmp ax, FCV(fcp_chunk)
    jb .have
.full:
    mov ax, FCV(fcp_chunk)
.have:
    mov FCV(fcp_rgot), ax       ; stored BEFORE the test, so a finished file
    or ax, ax                   ; leaves the 0 that .done reports
    jz .done                    ; the file is finished: 0 bytes says so
    FCPX dsk_bytes_secs_x       ; sectors = ceil(take / 512). take is at most
                                ; FCP_MAXCH, so the +511 cannot carry out
    mov ax, FCV(fcp_rclus)
    cmp ax, 2
    jb .io
    cmp ax, [dsk_maxclus]
    ja .io
    xor bx, bx
    FCPX dsk_read_chain_x ; AX = first cluster, DX = sectors, ES:BX
    jc .io
    mov cx, FCV(fcp_rgot)       ; the take comes off what is left
    sub FCV(fcp_rsz), cx
    sbb word FCV(fcp_rszh), 0
    mov ax, [dsk_chain_end]     ; resume past the last cluster it touched
    FCPX dsk_next_clus_x
    jnc .store
    xor ax, ax                  ; the chain ended exactly here, which for a
.store:                         ; final chunk is what should happen
    mov FCV(fcp_rclus), ax
.done:
    mov ax, FCV(fcp_rgot)
    clc
    jmp short .out
.io:
    mov ax, FERR_IO
    stc
.out:
    pop di
    ret
%endif

; -----------------------------------------------------------------------------
; fcp_room - will this file fit the destination? (SPEC.md 22.5.2)
; in:  [fcp_need] = the whole file's byte count, [fcp_ovwsz] = the size of the
;      entry it replaces (0 = none); THE DESTINATION VOLUME IS CURRENT
; out: CF = 0 there is room, or we could not find out; CF = 1 it will not fit
; clobbers: flags
;
; **ASKED BEFORE ANYTHING IS CREATED**, which is the whole of it. Without this
; a copy that does not fit runs to the end of the volume and stops, leaving a
; TRUNCATED file whose directory entry states the truncated length as though it
; were the file's own - measured, a 304,552-byte module onto a 264K RAM disk
; lists as `BANANA.MOD 260096` and is not a module any more. Doing the work and
; throwing it away would merely be wasteful; doing the work and leaving
; something that looks like the file is the part that costs the user data.
;
; It costs no volume switch: the destination is current here anyway, because
; the create is the next thing that happens. It is NOT free on a hard disk,
; whose FAT is paged through a nine-sector window - which is why it sets
; [dsk_fcgoal] to the file's sectors round the count, and a partition with
; room stops at the first window (SPEC.md 22.5.2.1). On a floppy the FAT is resident and the count is CPU alone.
;
; **"I DO NOT KNOW" ANSWERS YES.** A volume whose dfree fails - a redirector
; that publishes no FSV_DFREE (SPEC.md 62.9.1) is the real case - falls through
; to the behaviour that stood before this existed. Turning an unknown into a
; refusal would break copies that work today, which is a worse trade than the
; one this is fixing.
;
; It compares BYTES and not clusters, so it is optimistic by up to one cluster
; per file: a file that fits by less than a cluster's rounding still passes here
; and can still fail at the end. That is deliberate - a FALSE REFUSAL is worse
; than a late failure, and the late failure is what fcp_undo below is for. The
; case this catches is the one that matters, a file the volume could not hold
; under any rounding.
; -----------------------------------------------------------------------------
%ifdef KERN_BIG
  %define FCP_NEED fcp_rcur+RSQ_SIZE    ; the file's size: READ_SEQ's cursor
%else                                   ; holds it after the first read, which
  %define FCP_NEED fcp_need             ; is before this check runs
%endif
fcp_room:                       ; clobbers AX, BX, DX - its ONE caller reloads
%ifdef OS88_BIGVOL              ; all three between here and the create, so
    mov ax, FCV(FCP_NEED+1)     ; saving them would be four bytes spent on
    mov dl, FCV(FCP_NEED+3)     ; nothing. THE WANT GOES IN (22.5.2.1): a hard
    shr dl, 1                   ; disk's count may stop once it has MORE than
    rcr ax, 1                   ; this many CLUSTERS - the file's whole
%ifdef OS88_FAT32
    neg dl                      ; a file past 32MB fits a FAT32 volume: its
    sbb dx, dx                  ; goal does not wrap, it is "all" (0FFFFh):
    or ax, dx                   ; DX = -1 exactly when DL was not 0 (-1)
%endif
    mov [dsk_fcgoal], ax        ; sectors, which is at least its clusters
                                ; however big they are. Past 32MB the goal
                                ; wraps and may stop the count early, which
                                ; answers "no room" - and no FAT16 volume
                                ; here has room for such a file
%endif
    FCPX dskw_dfree_x
%ifdef OS88_BIGVOL
    mov word [dsk_fcgoal], 0xFFFF   ; ...and back to "all" (`mov`: CF stays)
%endif
    jc .yes
    add ax, FCV(fcp_ovwsz)      ; CX is untouched: [fcp_flen] is
    adc dx, FCV(fcp_ovwsz+2)    ; already in it and the create needs it
    jc .yes                     ; the sum wrapped: bigger than any file
    sub ax, FCV(FCP_NEED)       ; room less the want: the BORROW is the
    sbb dx, FCV(FCP_NEED+2)     ; answer, CF = 1 exactly when it will not
    ret                         ; fit (kernel size pass 21, -5: a compare
.yes:                           ; of each half and three jumps)
    clc
    ret

; -----------------------------------------------------------------------------
; fcp_undo - a transfer failed after creating its destination (SPEC.md 22.5.2)
; in:  [fcp_made] = 1 if there is anything to undo; AX = the error being
;      returned
; out: AX and every other register unchanged, CF untouched
;
; **A FAILED COPY MUST LEAVE NOTHING, NOT SOMETHING THAT LOOKS LIKE THE FILE.**
; fcp_room catches the case anybody can predict; this covers the ones nobody
; can - a rounding that fits by bytes and not by clusters, a directory that
; fills, a device that errors halfway, another writer taking the space between
; the check and the write. In all of them the destination is a partial file
; with a plausible name and a plausible size, and the next thing the user does
; with it is the thing that goes wrong.
;
; A REPLACE that fails is deleted too, and that is the right answer rather than
; a hard one: dskw_write has already released the old chain by the time a chunk
; can fail, so the original is gone whichever way this goes. What is left is a
; choice between a missing file and a corrupt one wearing its name.
;
; It preserves AX because the caller is on its way out with an FERR_* in it,
; and the flags because .err's `stc` is above this. A delete that fails is
; ignored: we are already failing, and there is nothing better to report.
; -----------------------------------------------------------------------------
fcp_undo:
    shr byte [fcp_made], 1      ; CF = it was made, and the byte is 0 after
    jnc .out                    ; either way: [fcp_made] is only ever 0 or 1
                                ; (.bss is zero at boot, SPEC.md 2.5) - the
                                ; test and the clear in one (kernel size pass
                                ; 18, -6)
    push ax                     ; **AX AND NOTHING ELSE.** Its one caller is
                                ; fcp_xfer's `.err`, whose very next
    call fcp_gofd               ; instructions pop BX, CX, DX, SI, DI and ES
                                ; off the stack and whose `stc` sets the flags
                                ; after this returns - so those are free and
    jc .done                    ; saving them is bytes spent to restore values
    mov si, fcp_fname           ; that are about to be overwritten. AX is not:
    FCPX dskw_delete_x          ; it carries the FERR_* on its way out
.done:
    pop ax
.out:
    ret

; -----------------------------------------------------------------------------
; fcp_file2 - the answered half of fcp_file1: the transfer, no question
; out: as fcp_file1, and [fcp_pend] = 0 on EVERY path - a transfer that
;      fails must not leave the question owed, or the next folder paste would
;      find it at .walk and answer it with this operation's stale names
; clobbers: as fcp_file1
;
; It sits between fcp_undo and fcp_xfer so that both of its exits are where it
; already is: 'no' is fcp_undo's `ret`, one short jump back, and 'yes' FALLS
; INTO the transfer (size pass 10: a `jmp fcp_xfer` and a `ret` of its own).
; -----------------------------------------------------------------------------
fcp_file2:
    mov byte FCV(fcp_pend), 0
    cmp byte FCV(fcp_ovw), 0    ; answered 'no': leave the target alone
    je fcp_undo.out             ; (CF = 0: the compare was EQUAL)
                                ; ...and 'yes' is the transfer below, whose
                                ; CF and AX are this routine's

; -----------------------------------------------------------------------------
; fcp_xfer - move one file's bytes, source directory to destination
; out: CF=0, or CF=1 with AX = FERR_* (FERR_BIG when it does not fit the
;      buffer - see the header note about dskw_write's 16-bit length)
; clobbers: AX, BX, CX, DX, SI, DI, flags (fcp_run's free set); ES is kept
;
; TWO VOLUME SWITCHES for a file that fits the buffer (SPEC.md 22.5), which is
; every app on the disk. It used to be five, and the two that went were both
; bookkeeping rather than work:
;
;   - the destination was CREATED EMPTY and then appended to, so the first
;     chunk cost a switch back to the source to fetch what we could have
;     fetched before leaving it. Reading chunk one while the source is still
;     current, and creating the destination WITH it, removes that switch and
;     an empty file's directory write and FAT flush with it.
;   - the loop discovered the file was finished by switching to the source and
;     asking for a chunk that was not there. [fcp_rsz] already knew, so the
;     test moved to the top of the loop where it costs nothing.
;
; The replace, the slot hunt and the old chain's release still all happen in
; dskw_write exactly as before - it is the same call, with a length.
; -----------------------------------------------------------------------------
fcp_xfer:
    push es                     ; (the rest is fcp_run's free set)
    call fcp_gofs               ; open the source stream AND take its first
                                ; chunk: we are here, and the alternative is
    jc .err                     ; coming back for it

    ; --- BOTH ENDS ON ONE REDIRECTED VOLUME: let the far side do it -------
    ; A remote-to-remote copy streamed every byte across the cable and back
    ; again, which at PERFORMANCE.md Set 39's 3,741 B/s is visible on a large
    ; file and is entirely wasted: the far side has both the source and the
    ; destination. FSV_COPY hands it the pair and it copies with its own
    ; int 21h, at its own disk's speed.
    ;
    ; The test is after dsk_goto, not before, because [dsk_vkind] describes
    ; the volume we are STANDING ON - and standing on the source is what the
    ; line above just arranged. A driver that publishes no FSV_COPY is
    ; refused by drv_fs_call exactly as it is for any absent verb, so the
    ; fall-through below is the whole error path and this can never be worse
    ; than not trying (SPEC.md 62.9.8).
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3
    cmp byte [dsk_vkind], DVK_FILE
    jne .stream
    mov al, [fcp_drv]
    cmp al, [fcp_ddrv]
    jne .stream
    push bp
    mov ax, FCV(fcp_fsclus)     ; the two FOLDERS, and one name: fcp_xfer
    mov dx, FCV(fcp_fdclus)     ; copies under the same name at both ends
    mov si, fcp_fname
    mov bp, FSV_COPY
    FCPX drv_fs_call
    pop bp
    jnc .fin
%endif
.stream:
%ifdef KERN_BIG
    ; kern_big opens nothing here: READ_SEQ's first call stats the source by
    ; name (a missing one is its FERR_NOENT), and from then on its cursor
    ; carries the size - which fcp_room and the loop's end test read - so a
    ; second stat of the same name would be one directory walk per file for
    ; nothing.
    xor di, di                  ; no WRITE_SEQ token yet: the first is COLD.
                                ; DI carries it from here: nothing in the loop
                                ; below touches it but WRITE_SEQ itself, and
                                ; fcp_rdnext banks it
    mov [fcp_rcur+RSQ_GEN], di  ; ...and the READ_SEQ cursor starts COLD at
    mov [fcp_rcur+FSEQ_OFF], di ; offset 0. A generation of 0 can never be
    mov [fcp_rcur+FSEQ_OFF+2], di   ; hot - [dsk_mgen] starts at 1 and moves
                                ; in twos - so the rest needs no zeroing
%else
    mov si, fcp_fname           ; open the streaming read, in the CURRENT
    FCPX dskw_stat_x            ; directory: BX = first cluster, DX:CX = size
    jc .err
    mov FCV(fcp_rclus), bx      ; the walk starts there
    mov FCV(fcp_rsz), cx
    mov FCV(fcp_rszh), dx
    mov FCV(fcp_need), cx       ; THE WHOLE FILE, banked before the first chunk
    mov FCV(fcp_need+2), dx     ; comes off it: fcp_rsz is what REMAINS, so
                                ; after fcp_rdnext it is no longer the size
%endif

    ; --- ONE LOOP, and [fcp_made] says which write a chunk is -------------
    ; The first chunk CREATES the destination (dskw_write, a truncating
    ; create carrying its first bytes) and every later one EXTENDS it; they
    ; used to be two copies of the read-switch-write sequence. A take of 0
    ; bytes comes back only for an EMPTY file's first chunk - fcp_rdnext's
    ; take is min(what is left, the chunk) and the loop goes round only while
    ; something is left - and that creates a real empty file.
.chunk:
%ifdef KERN_BIG
    ; fcp_rdnext, written here (its header is above): READ_SEQ's body
    push di                     ; the WRITE_SEQ token, across the read
    push ds                     ; ES is NOT banked: this routine banks it at
    pop es                      ; its top and reloads it before it next reads
                                ; it (fcp_wprep). ES:DI = the cursor, in .bss
    mov di, fcp_rcur
    mov dx, [fcp_seg]
    xor bx, bx                  ; DX:BX = the copy buffer (READ_SEQ's DX:BX)
    mov cx, [fcp_chunk]         ; capacity: a cluster multiple of the source
    mov si, fcp_fname           ; THE NAME, on every call: in the current
    COLDCALL dwf_dskw_read_seq  ; directory -> DX:AX = the bytes, DX = 0 here,
    pop di                      ; or CF and FERR_*; the cursor now holds the
                                ; size and the offset
%else
    call fcp_rdnext             ; AX = bytes; a chain that ended early says so
%endif
    jc .err
%ifdef KERN_BIG
    or ax, ax                   ; 0 bytes AFTER the first chunk is a source
    jnz .got                    ; that shrank under the copy (a host file
    cmp byte [fcp_made], 0      ; rewritten, a disk swapped): the cursor would
    mov ax, FERR_IO             ; never reach the size and the loop would spin
    jne .err                    ; for ever, so it is a short source, and .err
.got:                           ; deletes the partial copy (SPEC.md 22.5)
%endif
    mov FCV(fcp_flen), ax
    call fcp_gofd               ; the destination, with the chunk in hand
    jc .err
    cmp byte [fcp_made], 0      ; the FIRST chunk creates: that arm is past
    je .first                   ; the loop, below .err, so the back edge
.more:                          ; stays short (kernel size pass 21)
    call fcp_wprep
%ifdef KERN_BIG
    mov al, WSQF_HELD           ; ONE HELD STREAM per file (SPEC.md 22.5.3):
    COLDCALL dwf_dskw_write_seq ; no lookup and no walk a chunk, and
                                ; no FAT or directory write until the close
                                ; below - a partial copy is deleted anyway,
                                ; so HELD's one loss is nothing
%else
    FCPX dskw_append_x
%endif
    jc .err
.next:
%ifdef KERN_BIG
    mov ax, [fcp_rcur+RSQ_SIZE] ; the file itself says whether there is more
    mov dx, [fcp_rcur+RSQ_SIZE+2]   ; - size less where the cursor stands -
    sub ax, [fcp_rcur+FSEQ_OFF] ; so finishing costs no I/O at all
    sbb dx, [fcp_rcur+FSEQ_OFF+2]
    or ax, dx
%else
    mov ax, FCV(fcp_rsz)        ; the file itself says whether there is more,
    or ax, FCV(fcp_rszh)        ; so finishing costs no I/O at all
%endif
    jz .fin
    call fcp_gofs
    jnc .chunk
.err:                           ; (here, in the middle, so the `jc` at the top
    call fcp_undo               ; reaches it: it was a `jmp short` hop - kernel
    stc                         ; size pass 21, -2 with .fin's `clc`) ...and a
    jmp short .out              ; partial destination goes with it (SPEC.md
                                ; 22.5.2). It preserves AX and the flags, the
                                ; FERR_* being on its way out
.first:                         ; THE FIRST CHUNK, the arm .more's `je` skips -
                                ; out here, so the loop's back edge is short
%ifdef FPG_OPS
    mov cx, [fcp_rcur+RSQ_SIZE] ; the copy is ONE operation to the user: its
    mov dx, [fcp_rcur+RSQ_SIZE+2]   ; read and its write, every chunk of
    shl cx, 1                   ; both, on one bar (SPEC.md 12.8.8) - armed
    rcl dx, 1                   ; HERE, off the size READ_SEQ's first call
    sub cx, FCV(fcp_flen)       ; statted, and less that first chunk, whose
    sbb dx, 0                   ; read nothing counted. fcp_room clobbers DX
    call KERNEL_SEG:fpg_opbegin ; and fcp_wprep reloads CX
%endif
    call fcp_room               ; ...but ASK FIRST (SPEC.md 22.5.2). Here and
    mov ax, FERR_FULL           ; not earlier, because this is the first moment
    jc .err                     ; the destination volume is current - so the
                                ; check costs no switch of its own - and it is
                                ; still before anything has been created
                                ; (`mov` writes no flag: CF is fcp_room's)
    call fcp_wprep
    xor dx, dx                  ; DX:CX = the chunk (SPEC.md 18.4.1) - the one
    FCPX dskw_write_x           ; argument the two sites do not share
    jc .err
    mov byte [fcp_made], 1      ; ...and from HERE a failure owes a delete
    jmp short .next             ; ...and back into the loop
.fin:
%ifdef KERN_BIG
    xor cx, cx                  ; THE CLOSE: the stream's link, FAT and size.
    COLDCALL dwf_dskw_write_seq ; Nothing held (one chunk, a
    jc .err                     ; redirected copy) answers AX = 0 at once; a
%endif                          ; failure is the disk's, and the partial copy
                                ; goes with it
    mov byte [fcp_made], 0      ; whole and committed: nothing to undo - and
                                ; CF = 0 already: every way here is a `jz`
                                ; after an `or`, a `jnc`, or a `jc` not taken
.out:
%ifdef FPG_OPS
fcp_opend:                      ; (a label for tests/fpgop.py's trace)
    ; STKBALANCE-OK: a label inside fcp_xfer, never called - reached by falling from .out, so its pop es / ret are fcp_xfer's own push es and return
    pushf                       ; flags kept: CF is the answer
    and byte [fpg_on], ~FPG_OPS_M & 0FFh ; ...and the operation's scale ends
    popf                        ; (fpg_opend was this, far: size pass 16)
%endif
    pop es
    ret

; fcp_wprep - the four arguments dskw_write and dskw_append share
; out: ES:BX -> the chunk, CX = its length, SI -> the destination name.
;      All four are fcp_xfer's to clobber (fcp_run's free set, and ES it
;      banks itself), which is where both callers are; the create site's
;      `xor dx, dx` stays at the site
fcp_wprep:
    mov es, FCV(fcp_seg)
    xor bx, bx
    mov cx, FCV(fcp_flen)
    mov si, fcp_fname           ; the name at BOTH ends: a copy never renames
    ret

; -----------------------------------------------------------------------------
; fcp_door - OSAPI_FILE_COPY's body, both verbs (SPEC.md 22.24)
; in:  SI -> the 8.3 name, staged in kernel scratch by the N cell (api_n);
;      AL = the verb, OSAPI_FCP_COPY (0) or OSAPI_FCP_MOVE (1); BL = the
;      source drive and DX its folder's first cluster, BH = the destination
;      drive and CX its folder's - the pair OSAPI_FILE_HERE answers and
;      OSAPI_FILE_GOTO takes
; out: CF=0 with AX = 0; CF=1 with AX = FERR_*
; clobbers: AX, flags
;
; A FILLER FOR THE ENGINE, and nothing else: it puts the verb and the two
; places into the operation record the way fcp_paste copies them off the
; clipboard, and enters fcp_run2 - so a package's copy and the user's paste
; are ONE path, the walk, the overwrite, the partial-destination undo and the
; listing debt included. What is here and is not in fcp_paste is only what a
; package cannot be assumed to have done: the busy test (the user's own
; operation may be suspended on its question, and its record must not be
; touched), the verb check, and the stat that says whether the entry is a
; FOLDER - which the paste has for free from the listing, and which decides
; the tree walk, the self-paste refusal and the re-link's '..' fix-up.
;
; A MOVE IS A CUT: re-linked on one volume, and copied then deleted where the
; re-link declines - the far side of a volume boundary, a destination that
; holds the name, a folder with no reusable slot. There is no "not attempted"
; answer any more, because the caller had nothing to do with one but copy
; and delete, which is what this does. The one thing a move never does is
; ask: [fcp_all] = 1 is the "replace all" a paste's user would have given.
;
; The answer is read back out of [fcp_err], which fcp_run leaves as FERR_OK,
; FERR_EXIST (the destination is the folder the entry is already in - nothing
; to do, nothing written, and for a door the honest answer is a refusal rather
; than a paste's silent no-op) or the FERR_* behind an FCPS_ERR. FCPS_ASK
; cannot come back with [fcp_all] set, so AL is not consulted at all.
;
; THE HEADER OF THIS FILE SAYS "gfx lock held by the caller" AND THAT IS A
; DESCRIPTION OF ITS CALLERS, NOT A REQUIREMENT. Nothing on the copy path
; draws: the exclusion the disk layer needs is [sch_lock], which dsk_xfer
; raises itself, and the bodies fcp_xfer streams through - dskw_write_x and
; dskw_append_x - are the same two OSAPI_FILE_WRITE and OSAPI_FILE_APPEND have
; always published to any package.
; -----------------------------------------------------------------------------
FCPBODY fcp_door
    push bx
    push cx
    push dx
    push si
    push di
    cmp byte [fcp_busy], 0      ; ONE OPERATION RECORD in this module, so a
    jne .busy                   ; Paste that is running - or suspended on its
                                ; overwrite question - owns it. Tested BEFORE
                                ; a byte of it is written
%ifdef OS88_FAT32
    test al, FCP_FARBIT         ; OSAPI_FCP_FAR (SPEC.md 19.12.8): ES:DI ->
    jnz .far                    ; the source folder low and high, then the
    inc dx                      ; THE 0FFFFh RULE: a word that cannot name the
    jz .bad                     ; folder is refused, never taken as a low half
    dec dx                      ; (`inc / jz / dec`: .bad leaves through
    inc cx                      ; fcp_x5, which pops DX and CX - size pass
    jz .bad                     ; vsp1, -2)
    dec cx
    push ax
    xor ax, ax                  ; the 16-bit form names a word's folders (CF
    mov [fcp_dcwd+2], ax        ; = 0 out of the xor, for .farno's `jc`)
    jmp short .hi
.far:                           ; destination's, in place of DX and CX (ES
    push ax                     ; and DI are the caller's: api_nb keeps them)
    mov dx, [es:di]
    mov cx, [es:di+4]
    mov ax, [es:di+6]           ; a high word only where the volume is
    xchg bl, bh                 ; FAT32 (dsk_farok, which keeps every
    FCPX dsk_farok              ; register): the destination's on BH...
    xchg bl, bh                 ; (FCPX: os88ovlchk reads source - 2.8)
    jc .farno
    mov [fcp_dcwd+2], ax
    mov ax, [es:di+2]           ; ...and the source's on BL
    FCPX dsk_farok
.hi:
    mov [fcp_cwh], ax           ; (a refused one is never read: not busy)
.farno:
    pop ax
    jc .bad
    and al, ~FCP_FARBIT & 0xFF  ; (a no-op on the 16-bit form's AL)
%endif
    cmp al, 1                   ; a verb the SDK does not name is refused, not
    ja .bad                     ; guessed at: a caller that left AL alone must
    inc ax                      ; not find its file moved. 0/1 -> FCP_COPY /
    mov ah, bl                  ; FCP_CUT, and fcp_drv the byte after it:
    mov [fcp_op], ax            ; one word (AX is the answer's, below)
    mov [fcp_cwd], dx
    mov [fcp_ddrv], bh
    mov FCV(fcp_dcwd), cx
    mov di, fcp_name            ; the staged name into the record; SI is
    call fcp_n13                ; api_name and dsk_ncopy preserves it
    call fcp_gosrc
    jc .ans                     ; AX = FERR_NODISK: the source volume would
                                ; not mount, and that is the whole answer
    mov si, fcp_name
    FCPX dskw_stat_x            ; dskw_raw = its 32 bytes...
    jc .ans                     ; ...or AX = FERR_NOENT et al., which is this
                                ; door's answer too - the engine would find
                                ; the same thing a directory walk later
    and ax, DSKW_DIR            ; AL = the raw attribute byte: the folder
    mov cl, 3                   ; bit, 0x10, becomes SPEC.md 19's folder type
    shr ax, cl                  ; 2 and anything else a FILE's 0 - the tree
    mov [fcp_type], ax          ; walk, fcp_selfchk and fcp_rlup all key off it
    mov FCV(fcp_all), cl        ; replace without asking (see above): any
                                ; non-zero is 'all', and CL is 3
%if DSKW_DIR != 0x10
  %error "fcp_door shifts DSKW_DIR down to the folder type 2"
%endif
    call fcp_run2
    mov al, [fcp_err]
.ans:
    cbw                         ; every FERR_* is under 128
    cmp ax, 1                   ; CF = (AX == 0)...
    cmc                         ; ...so CF = (AX != 0): 0 is FERR_OK
    jmp fcp_x5
.bad:
    mov al, FERR_NAME           ; "bad argument", which is the SDK's own
    SKIPF2                      ; reading of that code (test ax, imm16 over
.busy:                          ; the load below: .ans writes every flag it
                                ; reads - kernel size pass 18, -1)
    mov al, FERR_NODISK         ; the nearest true thing: the machinery this
    jmp short .ans              ; needs is not available to you right now,
                                ; which is fcp_pfail's own precedent
; -----------------------------------------------------------------------------
; fcp_srcdel - a Cut's second half: remove the source, once the copy is whole
; out: CF=0, or CF=1 with AX = FERR_*
; clobbers: AX, BX, CX, DX, SI, DI, flags (fcp_run's free set - see fcp_run)
; -----------------------------------------------------------------------------
fcp_srcdel:
    call fcp_gosrc
    jc .out
    mov si, fcp_name
    cmp word [fcp_type], 2
    jae .tree
    FCPX dskw_delete_x          ; ...and the callee's CF is this routine's
.out:                           ; answer on both arms
    ret
.tree:                          ; the folder AND everything under it (18.6)
%ifdef FCP_MOD
    FCPX dskw_rmtree
    ret
%else
    FCPXJ dskw_rmtree                ; kern_big: a tail jump (size pass 14, -1)
%endif

; -----------------------------------------------------------------------------
section .bss

; THE CLIPBOARD - what fcp_arm recorded, resident on both builds (SPEC.md
; 22.3.0: an arm is safe to drop the image on because this is `.bss`). It is
; READ by exactly one routine, fcp_paste, which copies it whole into the
; operation record below; the engine never looks at it.
fcp_cbop:   resb 1              ; FCP_NONE / FCP_COPY / FCP_CUT
fcp_cbdrv:  resb 1              ; the clipboard entry's drive...
fcp_cbcwd:  resw 1              ; ...folder...
fcp_cbtype: resw 1              ; ...and SPEC.md 19 type word
fcp_cbname: resb 13             ; ...and 8.3 display name, COPIED
%ifdef OS88_FAT32
fcp_cbcwh:  resw 1              ; ...and the folder's HIGH word (19.12.3),
                                ; last so the record's order is otherwise
                                ; kern_big's
%endif
%if $ - fcp_cbop != FCP_CBSZ
  %error "the clipboard record is not FCP_CBSZ bytes - fcp_paste copies it as one"
%endif

%ifdef FM_MSEL
fcp_lseg:   resw 1              ; THE LIST (SPEC.md 22.27): its claim...
fcp_lcnt:   resw 1              ; ...and its records x 16, 0 = a single entry
%endif
; WHAT STAYS RESIDENT on both builds is what is read when the image is NOT
; there (MODULE-SELFCONTAIN-PLAN 3.4's "pending" population): [fcp_busy] by
; files.inc's gates, and [fcp_err], [fcp_ddrv], [fcp_op], [fcp_drv] and
; fcp_fname by fm_paste_res and fmv_reload_all AFTER fcp_fin has dropped it.
fcp_busy:   resb 1              ; 1 = an operation is running or suspended
fcp_err:    resb 1              ; FERR_* of whatever stopped us
%if fcp_err - fcp_busy != 1
  %error "fcp_run2 raises fcp_busy and clears fcp_err with one word store"
%endif
fcp_ddrv:   resb 1              ; the operation's target drive (its folder,
                                ; fcp_dcwd, is the image's - below)
; THE OPERATION RECORD - the clipboard's shape, in the clipboard's order.
; fcp_paste fills it as a paste starts and fcp_door as a door call starts,
; and nothing reads it once the operation has ended - which is the stack's
; own scratch test, and it is NOT in the image's bss anyway: fcp_name is
; handed to resident routines (dskw_stat_x, dskw_delete_x) as a DS pointer,
; and on kern_small a `.modpb` label is an image offset reached through CS.
; fcp_paste copies FCP_CBSZ bytes from fcp_cbop to here in one dsk_ncopy,
; which is why the two records are pinned to one layout and both asserted.
fcp_op:     resb 1              ; FCP_COPY / FCP_CUT (a move IS a cut)
fcp_drv:    resb 1              ; the entry's drive - the source drive of the
                                ; whole tree, so the walk reads this one word
                                ; wherever it is. The byte after fcp_op, which
                                ; fcp_door stores with it as one word
%if fcp_drv - fcp_op != 1
  %error "fcp_door stores fcp_op and fcp_drv as one word"
%endif
fcp_cwd:    resw 1              ; ...its folder...
fcp_type:   resw 1              ; ...its SPEC.md 19 type word...
fcp_name:   resb 13             ; ...and its 8.3 name
%ifdef OS88_FAT32
fcp_cwh:    resw 1              ; ...and its folder's high word (fcp_cbcwh's)
%endif
%ifdef FM_MSEL
%if fcp_name != fcp_type+2
  %error "fcp_lnext writes a TYPE word and the 13-byte NAME after it"
%endif
%endif
%if $ - fcp_op != FCP_CBSZ
  %error "the operation record is not FCP_CBSZ bytes - fcp_paste copies it as one"
%endif

fcp_cname:  resb 13             ; fcp_scan's answer: its name (the type and
                                ; first cluster are the image's, below) - a DS
                                ; pointer handed to resident routines, so it
                                ; cannot be the image's. Its only writer is
                                ; fcp_n13, a BYTE loop: no pad needed after it
fcp_fname:  resb 13             ; the pending file: name, at BOTH ends -
                                ; files.inc reads it for the overwrite
                                ; question, so it is resident on both builds
fcp_made:   resb 1              ; 1 = fcp_xfer has CREATED the destination, so
                                ; a failure from here owes a delete (SPEC.md
                                ; 22.5.2). Resident only to keep this block's
                                ; byte count EVEN on kern_small, where every
                                ; .bss word after it would otherwise move by an
                                ; odd amount (a 286's wait state on each)

; --- THE OPERATION'S SCRATCH goes in the IMAGE's own bss on kern_small ------
; (docs/plans/MODULE-SELFCONTAIN-PLAN.md 3). It is SCRATCH by 3.4's test: its
; whole life is inside one copy operation, fcp_fin drops the image at the end
; of every one, and a suspended paste still holds the image while the user
; reads the overwrite question - so there is no moment when any of it is
; wanted and FILECP.DRV is out. It is zeros at the end of the FILE (kernel.asm's
; MODB_TAIL), so every load reads it in zeroed, exactly as `.bss` started. The descent stack went first; the scalars
; below followed in kernel size pass 13, through FCV(), once 6.4.1's failure
; had a cause: the four fcp_go* doors were RESIDENT and read fcp_dcwd,
; fcp_fsclus and fcp_fdclus through DS, and fm_paste_res reads [fcp_err]
; after the drop - so the doors are image code now and the readers' words
; stay above.
;
; THE MODULE ARM IS LAST on purpose: tools/os88ovlchk.py reads source and
; cannot evaluate an %ifdef, so the section it ends up in is the one it models
; - and kern_small is the build its module-data check exists to protect. Same
; reason filecp.inc's one other switch is written this way round.
%ifndef FCP_MOD
section .bss
%else
section .modpb
%endif
fcp_stack:  resb FCP_MAXD * FCP_FSIZE
fcp_dcwd:   CLURES 1              ; the operation's target folder (its drive is
                                ; [fcp_ddrv], resident)
fcp_seg:    resw 1              ; the copy buffer, 0 = none (fcp_claim)...
fcp_chunk:  resw 1              ; ...and the bytes one pass moves
fcp_rlclus: CLURES 1              ; fcp_relink: the moved entry's first cluster
%ifdef KERN_BIG
fcp_rcur:   resb FSEQ_SIZE      ; the streaming read: READ_SEQ's cursor, which
                                ; also holds the file's size and the offset -
                                ; fcp_room's want and the loop's end test
%else
fcp_rclus:  resw 1              ; the streaming read: the next cluster...
fcp_rgot:   resw 1              ; ...and what this chunk takes
fcp_rsz:    resw 1              ; the bytes of the file still to come, low
fcp_rszh:   resw 1              ; and high - fcp_xfer's loop test
%endif
%ifdef OS88_FAT32
fcp_selfh:  resw 1              ; fcp_run2's self-check: the source folder's
                                ; high word, across fcp_godst
%endif
fcp_depth:  resw 1              ; frames in use, 0 = not inside a tree
fcp_ctype:  resw 1              ; fcp_scan's answer: SPEC.md 19 type word...
fcp_csrc:   CLURES 1              ; ...and first cluster. NOT the size: it was
                                ; stored in two more words here and read by
                                ; nothing - fcp_xfer sizes the copy off the
                                ; DESTINATION handle, not off the scan
fcp_fsclus: CLURES 1              ; the pending file's source folder (the drives
                                ; are the operation's own, fcp_drv and fcp_ddrv)
fcp_fdclus: CLURES 1              ; ...and destination folder
fcp_ovwsz:  resw 2              ; the size of the entry this file will REPLACE,
                                ; 0 = it replaces nothing. A replace hands its
                                ; clusters back, so it is room the check may
                                ; count (22.5.2)
%ifndef KERN_BIG                ; (kern_big reads the size off the cursor)
fcp_need:   resw 2              ; the whole file, banked across dskw_dfree -
                                ; which answers in DX:AX and so spends the
                                ; register the count arrives in
%endif
fcp_flen:   resw 1              ; ...and the byte count dskw_read reported
fcp_started: resb 1             ; 1 = fcp_step is past its first step
fcp_all:    resb 1              ; 1 = 'replace all' was answered
fcp_pend:   resb 1              ; 1 = a file is waiting on a verdict
fcp_ovw:    resb 1              ; that verdict: 1 = replace it. The byte after
                                ; fcp_pend: fcp_file1 clears both as a word
%if fcp_ovw - fcp_pend != 1
  %error "fcp_file1 clears fcp_pend and fcp_ovw with one word store"
%endif
fcp_dhold:  resb 1              ; 1 = fcp_step took DISKOPS's hold, which
                                ; fcp_stop drops (SPEC.md 18.5.3)
%ifndef FCP_MOD
section .bss
%else
section .bss                    ; ...and back, for whatever follows
%endif

; =============================================================================
; dsk_goto, RESIDENT ON BOTH BUILDS - AND ITS FOUR DOORS, WHICH ARE NOT
; =============================================================================
; WHY dsk_goto DOES NOT MOVE INTO THE IMAGE (and lives in disk.inc now). DISKOPS.DRV far-calls it through
; dskf_dsk_goto BETWEEN TWO RAW TRANSFERS of a same-drive clone (SPEC.md
; 18.99.8) - which is exactly the moment the system disk is NOT in the drive.
; A mod_need there would go looking for FILECP.DRV, fail on drv_mounted, and
; hand the cloner a CF=1 it can only stop on. So the image far-calls IN to
; it like any other resident routine, and one module never loads another.
;
; THE DOORS ARE THIS FILE'S OWN, and nothing outside it names one: on
; kern_small they are image code (kernel size pass 13) - the thirteen sites
; near-call them instead of paying FCPX's five bytes, and the one hop out to
; dsk_goto is the door's own FCPX - while on kern_big they are `.cold`
; and tail-jump into dsk_goto in disk.inc (they fell into it while it was
; written here, as fcp_goto). The same source either way: the
; arms put `.modp` LAST for os88ovlchk's reason above (it files what follows
; the last `section` it reads, and cannot evaluate an %ifdef).
; =============================================================================
%ifndef FCP_MOD
section .cold
%else
section .modp
%endif
; -----------------------------------------------------------------------------
; fcp_gosrc / fcp_godst / fcp_gofs / fcp_gofd - the four dsk_goto arguments
; this module ever passes, written once each (SPEC.md 22.3)
; out: as dsk_goto
; clobbers: AX, BX, flags - BX is the argument, so every one of the thirteen
;      sites was already loading it with this exact value on the line before
;
; The clipboard entry's folder, the paste target, and the pending file's
; source and destination.  Thirteen sites spelled out the same three
; instructions; all four share one tail into dsk_goto.
; -----------------------------------------------------------------------------
; Two pairs that share a DRIVE - the pending file's source is on the
; clipboard entry's drive and its destination on the paste target's, at every
; depth - so each pair loads its folder and then shares the drive load.
%ifdef OS88_FAT32
; fcp_chi - AX = [dsk_ch] when the current volume is FAT32, else 0: a FAT12/16
; stat answers 0 there already, but a REDIRECTED volume's leaves [dsk_ch] as
; it found it, and its "cluster" is a handle word (SPEC.md 62.9.1)
; clobbers: AX (the output), flags
fcp_chi:
    xor ax, ax
    cmp byte [dsk_fattype], 2
    jne .r
    mov ax, [dsk_ch]
.r:
    ret
%endif
%ifdef OS88_FAT32
fcp_gosrc:                      ; BX:[dsk_ch], dsk_goto's (SPEC.md 19.12.3),
    mov ax, [fcp_cwh]           ; at each of the four: the record's folder and
    mov [dsk_ch], ax            ; its high word are not adjacent (FCP_CBSZ's
    mov bx, [fcp_cwd]           ; layout), the other three are dwords and
    mov al, [fcp_drv]           ; share one load through BX (kern_mega size
    jmp short fcp_god.go        ; pass 3, -15; the high word through AX before
                                ; AL, as dsk_goto reads no AH: -2)
fcp_gofs:
    mov bx, fcp_fsclus
    mov al, [fcp_drv]
    jmp short fcp_god.ld
fcp_godst:
    mov bx, fcp_dcwd
    jmp short fcp_god
fcp_gofd:
    mov bx, fcp_fdclus
fcp_god:
    mov al, [fcp_ddrv]
.ld:
    push word [bx+2]
    pop word [dsk_ch]
    mov bx, [bx]
.go:
%else
fcp_gosrc:
    mov bx, [fcp_cwd]
    jmp short fcp_gos
fcp_gofs:
    mov bx, FCV(fcp_fsclus)
fcp_gos:
    mov al, [fcp_drv]
    jmp short fcp_god.go        ; the shared tail, on both builds
fcp_godst:
    mov bx, FCV(fcp_dcwd)
    jmp short fcp_god
fcp_gofd:
    mov bx, FCV(fcp_fdclus)
fcp_god:
    mov al, [fcp_ddrv]
.go:
%endif
%ifdef FCP_MOD
    FCPX dsk_goto               ; the image's one hop out, for all four
    ret
section .cold                   ; ...and the far entries, resident
%else
    jmp dsk_goto                ; kern_big: a tail jump into disk.inc. This
%endif                          ; used to FALL into the body, which lived here

; ...and OSAPI_FILE_COPY's (SPEC.md 22.24). kernel.asm's `.text` thunk reaches
; the engine through here, which on kern_big is the body and on kern_small is
; the loading stub below - one name, both shapes, and the slot never learns
; which build it is in.
fcpf_fcp_door:          call fcp_door
                    retf

%ifdef FCP_MOD
; =============================================================================
; THE RESIDENT HALF (SPEC.md 2.8.1) - kern_small only
; =============================================================================
; What stays behind when the bodies leave: one loading stub per public name,
; and one four-byte far entry per routine the image calls out to.
;
; dskf_dsk_goto above now reaches the STUB, so DISKOPS.DRV far-calling it is one
; module asking a resident entry to load another. That is bounded rather than
; clever - the two images are separate heap claims, neither is dropped while
; the other runs, and a refusal comes back as the CF=1 that entry documents.
; -----------------------------------------------------------------------------

; fcp_load - is the image in RAM?
; out: CF=1 it is not. AX and every other register preserved: `pop ax` and
;      `ret` write no flag, so mod_need's CF reaches the caller intact.
fcp_load:
    push ax
    mov al, MOD_FCP
    call mod_need
    pop ax
    ret

; --- the four public names, unchanged, so no call site in files.inc moves ---
; Each REFUSES the way its body would have. fcp_arm's CF=1 is "nothing
; selected", a no-op its caller already handles; the two paste doors answer
; FCPS_ERR with [fcp_err] set, which is a path fcp_step already takes and
; files.inc already letters.
; fcp_fin - the operation is over, so give the image back (SPEC.md 2.8.3)
; Preserves AL and the FLAGS, because between them they are the caller's whole
; answer; mod_drop preserves every register itself and clobbers only flags.
;
; SPEC.md 2.8.3 says the caller decides when, and there is exactly one right
; moment per feature. Here it is "the operation finished", which is every
; return that is not FCPS_ASK - a suspended paste still owns the image while
; the user reads the overwrite question. What makes an arm safe to drop on is
; that the CLIPBOARD IS `.bss`: fcp_arm records a selection in resident data
; and the image is not needed again until the paste.
fcp_fin:
    pushf
    push ax
    mov al, MOD_FCP
    call mod_drop
    pop ax
    popf
    ret

fcp_arm:                        ; files.inc reaches this one with `jmp`, and a
    call fcp_load               ; stub is as jumpable as the body it replaces
    jc fcp_pfin.keep            ; the refusal is a bare `ret` (CF = 1, the
                                ; `jc`'s), and fcp_pfin has one
    cmp word [fm_vseg], 1       ; ...AND THE LOAD MAY HAVE EVICTED THE VERY
    jc fcp_fin                  ; LISTING the body reads the name out of
                                ; (SPEC.md 50.6.13.1): it lands top-down and
                                ; takes a cache where no free hole fit it,
                                ; and with [fm_vseg] = 0 fmv_copy_in stages
                                ; an all-zero entry - an EMPTY name on the
                                ; clipboard. Refused instead, as "nothing
                                ; selected"; the window owes a re-list
                                ; (fmv_demote) and the user can Copy again.
                                ; (CF = 1 exactly when the word is 0: the
                                ; compare with 1 is the stc, SPEC.md
                                ; 50.6.13.2; fcp_fin keeps CF)
    call far [FCPFP + FCPE_ARM*4]
    jmp short fcp_fin           ; CF is fcp_arm's answer and fcp_fin keeps it

fcp_paste:
    call fcp_load
    jc fcp_pfail
    call far [FCPFP + FCPE_PASTE*4]
    jmp short fcp_pfin

fcp_answer:
    call fcp_load
    jc fcp_pfail                ; a suspended paste whose image has gone cannot
    call far [FCPFP + FCPE_ANSWER*4]   ; be resumed either, and says so the
                                       ; same way
fcp_pfin:
    cmp al, FCPS_ASK            ; suspended? then the image is still the
    jne fcp_fin                 ; operation's - fcp_answer will come back for
.keep:                          ; it. Both doors document `clobbers: AX, flags`,
    ret                         ; so the compare costs nothing they promised
                                ; (one `jne` back, where a `je` hopped a `jmp`:
                                ; kernel size pass 21, -2)

; OSAPI_FILE_COPY's stub, both verbs. Its refusal is the body's own
; FERR_NODISK with CF - "the machinery is not available to you right now" -
; which is exactly what a system disk that is not in the drive means here
; too, so the slot's caller needs no way to tell the two apart.
fcp_door:
    call fcp_load
    jc .no
    call far [FCPFP + FCPE_DOOR*4]
    jmp short fcp_fin           ; AX and CF are the answer; fcp_fin keeps both
.no:
    mov ax, FERR_NODISK         ; CF = 1 already: the `jc` is the one way in,
    ret                         ; and `mov` writes no flag

fcp_pfail:
    mov byte [fcp_err], FERR_NODISK   ; the system disk was not there to read
    mov al, FCPS_ERR                  ; the image from, which is the literal
    ret                               ; truth and dskw_fmt_probe's precedent -
                                      ; "the nearest true thing" (SPEC.md
                                      ; 2.8.1). CF = 1 already: both ways in
                                      ; are a `jc`, and `mov` writes no flag
                                      ; (kernel size pass 21, -1: the `stc`)


%endif

%ifdef FM_MSEL
; THE LIST'S RESIDENT HALF (SPEC.md 22.27): reached from files.inc's arm and
; delete as well as from the bodies above, so it is .cold in the walk's model
; too - FM_MSEL is kern_big's alone and never meets FCP_MOD.
section .cold
; fcp_lend - a list paste is over: the floor it raised comes down, and the
; list goes. fcp_lfree is the second half alone (an arm replacing a list, a
; purged one). AX and every other register preserved
fcp_lend:
    mov byte [mem_pg_floor], MEM_LVL_TOP
fcp_lfree:
    push bx
    push dx
    xor dx, dx
    mov [fcp_lcnt], dx
    xchg dx, [fcp_lseg]         ; the word is 0 BEFORE the block is freed, so
    mov bx, MEM_P_FLIST         ; it never names a freed one - and a 0 is
    call mem_free_x             ; mem_find_own's refusal, so no list at all
    pop dx                      ; needs no test of its own
    pop bx
    ret

%endif

section .text
