; =============================================================================
; os8088 - diskw.inc
;
; The FAT write path (SPEC.md 18.4). disk.inc reads a data floppy; this
; module makes every FILE-level change to one - though it is not the only
; caller of disk_write: the disk cloner (diskops.inc), the Control Panel's
; boot-sector byte (driver.inc's cpc_fdbs) and FSCHECK.DRV (fsck.inc) write
; sectors beneath it. Five public routines - dskw_write,
; dskw_read, dskw_delete, dskw_rename, dskw_dfree - were the first surface,
; and read and write are ONE routine each: both take a far pointer and a
; 32-bit count, so there is no separate big-file entry point any more
; (SPEC.md 18.4.1; its a door cell has since gone to OSAPI_VOL_KIND),
; for the OS and for packages alike (they ARE the API cells 0x0103..0x0118,
; SPEC.md 20.3): whole files, by name, in the volume's CURRENT directory
; (SPEC.md 19.2 - [dsk_cwd], which dsk_chdir moves). No handles and no
; paths - the chunked and positioned doors (SPEC.md 18.4.4-18.4.9) came
; later and are bodies here too: a name is resolved in one directory, the
; one the volume is currently sitting in. dskw_mkdir joins them as the
; sixth (SPEC.md 18.5) and dskw_rmdir as the seventh (SPEC.md 18.6) - the
; two that act on a directory rather than on a file, and the two the API
; deliberately does not expose, because a package cannot navigate.
;
; Everything here is UI-task-only, exactly like the read path: int 13h runs
; with [sch_lock] raised, dsk_secbuf and the FAT snapshot are shared with
; disk_mount, and nothing serializes the two but the single-task rule
; (SPEC.md 18/18.4). A window callback is a legal caller and holds the gfx
; lock, so a save stalls painters for its duration - by design, on the same
; terms as a Refresh remount (SPEC.md 22).
;
; That now includes a HARD PROHIBITION on package worker tasks (SPEC.md
; 20.6): a package may own one, and nothing here can tell. A second
; concurrent caller cross-links the FAT through the shared dsk_secbuf and
; FAT snapshot - the commit order below defends against a crash, not
; against a second writer.
;
; The disk stays hostile. No LBA is ever computed from a raw on-disk field:
; clusters go through dsk_clus2lba (which bounds them to [2, dsk_maxclus]),
; FAT offsets rest on SPEC.md 18.2 rule 16, and directory LBAs come from
; dsk_dirw_next (SPEC.md 19.2), which bounds the root by dsk_rootsecs and
; a subdirectory's chain by both dsk_clus2lba and a sector-count guard. A corrupt volume can make a write fail;
; it cannot make one land outside itself.
;
; The commit order is binding (SPEC.md 18.4): allocate + write the data,
; flush the FAT, THEN write the directory entry, THEN free the old chain
; and flush again. A power failure at the worst moment leaks lost clusters,
; which any host fsck reclaims - it never cross-links and never loses the
; bytes the user already had. Anything that fails before the commit rolls
; the snapshot back by re-reading the FAT off the disk.
;
; **This module is `.cold` (SPEC.md 2.6).** Its code has a CS of its own, so
; a routine the kernel reaches from outside is a six-byte resident thunk in
; kernel.asm under the PUBLIC name, and the body here carries an `_x` suffix;
; calls that leave the cold set go out through `KERNEL_SEG:cw_*`. Two things
; are on the author rather than the build: CS is NOT KERNEL_SEG here, so
; nothing may take a kernel segment from it, and DATA stays in `.text` - the
; section toggles below are that, and a `db`/`dw` added on the wrong side of
; one is read at the wrong segment with no diagnostic at all.
; =============================================================================

; --- error codes, pinned (SPEC.md 18.4; mirrored as FERR_* in os88api.inc) ---
FERR_OK      equ 0             ; success
FERR_NODISK  equ 1             ; no mounted volume (or the mount failed)
FERR_IO      equ 2             ; unrecoverable read/write error
FERR_NAME    equ 3             ; malformed 8.3 name / bad argument
FERR_NOENT   equ 4             ; no such file
FERR_EXIST   equ 5             ; the target name already exists
FERR_FULL    equ 6             ; no free clusters
FERR_DIRFULL equ 7             ; the current directory has no free slot
FERR_PROT    equ 8             ; read-only/hidden/system/label/subdirectory
FERR_WPROT   equ 9             ; the media is write-protected
FERR_BIG     equ 10            ; larger than the caller's buffer - or, on a
                               ; write, than the 32MB sector count a 16-bit
                               ; count can hold (SPEC.md 18.4.1)

; --- directory attribute bits + the raw fields disk.inc does not name -------
%macro DSKW_CLBA_INC 0
  %ifdef OS88_BIGVOL
    call dskw_clba_inc
  %else
    inc word [dskw_clba]
  %endif
%endmacro

%macro DSKW_CLBA_SET 0
  %ifdef OS88_BIGVOL
    call dskw_clba_set
  %else
    mov [dskw_clba], ax
  %endif
%endmacro

; THE 'NO FREE SLOT' SENTINEL: in [dskw_fsec]'s HIGH word where it has one
; (SPEC.md 18.7.5), because FFFFh is an ordinary low word past 32MB
%ifdef OS88_BIGVOL
  %define DSKW_FNONE dskw_fsec+2
%else
  %define DSKW_FNONE dskw_fsec
%endif

DSKW_PROT    equ 0x1F          ; read-only|hidden|system|volume|directory:
                               ; any of them and the entry is untouchable
DSKW_NPROT   equ 0x0F          ; the RENAME mask (SPEC.md 18.4) - the same
                               ; four bits WITHOUT the directory one. A
                               ; rename moves the eleven name bytes and
                               ; nothing else, and nothing on the volume
                               ; records a directory by NAME: a child's '..'
                               ; holds the parent's first CLUSTER and its own
                               ; '.' holds its own, so a folder may be renamed
                               ; without breaking the walk back up. Replace
                               ; and delete keep DSKW_PROT, because both of
                               ; those would strand the subtree.
DSKW_ARCH    equ 0x20          ; archive: what a fresh entry carries
DSKW_DIR     equ 0x10          ; directory: what dskw_mkdir stamps (18.5)
DSKW_HID     equ 0x02          ; hidden
DSKW_SYS     equ 0x04          ; system
DSKW_SYSAT   equ DSKW_HID | DSKW_SYS
                               ; what a KERNEL file wears (SPEC.md 19.6):
                               ; hidden + system, so neither DOS's DIR nor
                               ; our own file manager lists it
DSKW_RDO     equ 0x01          ; read-only
DSKW_SPROT   equ DSKW_PROT & ~DSKW_SYSAT
                               ; the replace mask for dskw_write_sys - the
                               ; same refusals WITHOUT hidden and system,
                               ; because those two are what the kernel just
                               ; stamped on its own file and it must be able
                               ; to rewrite it. The volume label and a
                               ; subdirectory still refuse, and so does an
                               ; ordinary READ-ONLY file.
DSKW_KPROT   equ DSKW_SPROT & ~DSKW_RDO
                               ; ...and the mask for replacing a file that is
                               ; ALREADY WEARING the kernel's own species.
                               ;
                               ; SPEC.md 19.6 stamps THREE bits on KERNEL.SYS
                               ; and every *.DRV - read-only, hidden AND
                               ; system - and DSKW_SPROT forgave two of them,
                               ; so the kernel could not rewrite its own file.
                               ; Nothing noticed while every install went onto
                               ; a freshly formatted disk, where the entry
                               ; does not exist and the replace path is never
                               ; taken; the field found it the first time a
                               ; machine was installed to TWICE, as
                               ; `Install ... KERNEL.SYS` on a disk that was
                               ; already a working system (SPEC.md 19.6.2).
                               ;
                               ; It is narrower than "dskw_write_sys forgives
                               ; read-only": the ENTRY has to be hidden+system
                               ; already, so a driver still cannot replace an
                               ; ordinary read-only file that happens to share
                               ; a name. SYSTEM.CFG needs none of this - it is
                               ; deliberately not read-only, for exactly the
                               ; reason this exists (19.6)
DSK_R_CTIME  equ 14            ; create time (word)
DSK_R_CDATE  equ 16            ; create date (word)
DSK_R_ADATE  equ 18            ; last-access date (word)
DSK_R_WTIME  equ 22            ; last-write time (word)
DSK_R_WDATE  equ 24            ; last-write date (word)

%ifdef OS88_FAT32
DSK_R_CLHI   equ 20            ; FstClusHI: FAT32's first cluster's high word
                               ; (SPEC.md 19.12.6) - the hint's CZL elsewhere
%endif
; RAW_CLU_LD reg: reg = dskw_raw's first cluster, and on kern_mega [dsk_ch] its
; high word - FstClusHI on FAT32, 0 on every other volume (19.12.3)
%macro RAW_CLU_LD 1
    mov %1, [dskw_raw+DSK_R_CLUS]
  %ifdef OS88_FAT32
    call dskw_rawhi
  %endif
%endmacro
; RAW_CLU_ST reg: ...and stored, [dsk_ch] into FstClusHI on a FAT32 volume
%macro RAW_CLU_ST 1
    mov [dskw_raw+DSK_R_CLUS], %1
  %ifdef OS88_FAT32
    call dskw_rawsthi
  %endif
%endmacro
; CLU_STV var: CLU_ST var, and DX:[dsk_vh] = the same cluster, AX kept - the
; high word moved once, through AX (kern_mega size pass 3, -5 a site; the
; `mov dx, ax` both builds had)
%macro CLU_STV 1
    mov [%1], ax
    mov dx, ax
  %ifdef OS88_FAT32
    mov ax, [dsk_ch]
    mov [%1+2], ax
    mov [dsk_vh], ax
    mov ax, dx
  %endif
%endmacro

DSKW_EOC12   equ 0x0FFF        ; end-of-chain marks: >= the spec's EOC floor
DSKW_EOC16   equ 0xFFFF        ; (0FF8h / 0FFF8h), so a host fsck walks the
                               ; chains exactly the way this kernel does

%ifdef DSK_STREAM                ; WRITE_SEQ's record rides the append body
%define DSKW_WSEQ                ; (SPEC.md 18.4.9) on kern_big and in
%define DSKW_SYSW                ; kern_dos, whose DOS streams (96.53.1)
%endif                           ; ...and DSKW_SYSW: can a SYSTEM write
%ifdef OS88_DRIVERS              ; happen at all (SPEC.md 19.6)? WSQF_SYS, a
%define DSKW_SYSW                ; driver's fenced cell, the assoc writer and
%endif                           ; HIBER.DRV are its only setters, so on
                                 ; kern_small [dskw_syswr] was 0 for ever and
                                 ; its whole tier is not assembled there
                                 ; (kernel size pass 13)

; the legal short-name symbols, beyond A-Z and 0-9 (SPEC.md 18.4). Spaces,
; path separators, wildcards and "+,;=[]:" are absent on purpose.
dskw_syms:  db '$', '%', 0x27, '-', '_', '@', '~', 0x60
            db '!', '(', ')', '{', '}', '^', '#', '&', 0

; dskw_commit stamps ATTR_DIRECTORY instead of ARCHIVE while this is set,
; and dskw_mkbody is the only thing that ever sets it (SPEC.md 18.5).
;
; It lives HERE, in .text, and not in .bss - the same rule, and the same
; hard-won reason, as [dsk_keepcwd] in disk.inc. When this was written (before
; 2026-08-08) .bss had no image bytes and read back as whatever the machine
; left there - reliably NON-ZERO on the hardware this was found on. It
; arrives zero now (SPEC.md 10). In .bss this byte made dskw_commit stamp attribute 0x10
; on every file the OS ever created - which every reader then refused as
; FERR_PROT (a directory is protected), so nothing could be read back or
; deleted, and every chain those writes allocated leaked. It is exactly the
; kind of flag that is only ever cleared on a path that has never run.
dskw_isdir: db 0                ; 1 = dskw_commit is stamping a folder
dskw_batch: db 0                ; 1 = a MULTI-FILE operation is running and
                                ; owns the coherence remount (SPEC.md 22.3).
                                ; A .text `db`, not .bss, for dskw_isdir's
                                ; reason: -f bin zeroes nothing, and the very
                                ; first write must not see a garbage flag
%ifdef KERN_SMALL
            db 0                ; PARITY PAD (kernel size pass 13): with
%endif                          ; instance.inc's pad kern_big's alone, ui_task
                                ; is back at an even shift on kern_small and
                                ; this puts the disk path after it back too
%ifdef DSKW_WSEQ
dws_hd0:    dw 0xFFFF           ; the HELD volume's dirty FAT range, banked
dws_hd1:    dw 0                ; while the machine stands elsewhere (SPEC.md
                                ; 18.8.5); 0xFFFF = none. .text, for this
                                ; block's reason: the empty value is not 0
%endif
%ifdef DSKW_SYSW
dskw_syswr: db 0                ; 1 = dskw_write_sys, not dskw_write: this
                                ; file is the KERNEL's (SPEC.md 19.6). Here
                                ; for the same reason again, and with the
                                ; sharper edge - garbage in this byte would
                                ; make every package's write create a hidden
                                ; system file and overwrite one
%endif

section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own, so it costs KERN_CODE_MAX
                                ; nothing. DS is still KERNEL_SEG, so every data
                                ; reference below is unchanged - but the DATA is
                                ; not, and stays in .text at every toggle here

; -----------------------------------------------------------------------------
; dskw_pmask - which attribute bits refuse THIS replace (SPEC.md 19.6.2)
; in:  dskw_raw holds the existing entry's 32 raw bytes; [dskw_syswr] says
;      whose write this is
; out: AL = the mask, and ZF the entry's DSK_R_ATTR tested against it (ZF = 0
;      refuses); every other register preserved
;
; Three tiers, and the third is the one the field paid for:
;
;   an ordinary write        DSKW_PROT   - anything protected refuses
;   dskw_write_sys           DSKW_SPROT  - hidden and system forgiven
;   ...over a KERNEL FILE    DSKW_KPROT  - read-only forgiven as well
;
; The last needs the ENTRY to already be hidden+system, not merely the writer
; to be privileged: those three bits together are what SPEC.md 19.6 stamps on
; KERNEL.SYS and every *.DRV, so forgiving them is the kernel rewriting its
; own file and nothing wider. A driver still cannot replace a user's
; read-only document.
;
; It is a routine rather than two copies because it had been two copies -
; dskw_wbody's and dskw_apbody's, identical and eleven hundred lines apart -
; and the append one would have kept the bug through the fix.
;
; A DSKW_SYSW kernel's alone: with no system writer the answer is DSKW_PROT
; every time, and both sites test that immediate instead (kernel size pass 13)
; -----------------------------------------------------------------------------
%ifdef OS88_IMG
; -----------------------------------------------------------------------------
; dskw_imgro - the VIRTUAL read-only bit of a mounted image's file (SPEC.md
;              18.101.3)
; in:  dskw_raw = an entry dskw_find just found in the CURRENT volume
; out: DSKW_RDO ORed into its staged attribute byte if a mounted image's
;      claim names this host volume and this first cluster; everything else
;      as it was. Every register preserved; flags clobbered
;
; A file that is a drive must not be deleted, replaced, appended to or
; renamed, and the FAT layer already refuses all four on a read-only entry -
; so the four tests that refuse ask this first, and the bit exists only in
; the STAGED copy, never on the disk. A machine switched off, reset or
; restarted under a mount leaves the file exactly as it found it.
;
; The OR is safe because every caller tests the byte next and refuses on it,
; so an entry with the bit added is never written back - with one exception
; nobody reaches: dskw_write_sys replacing a hidden+system file, whose mask
; forgives read-only (dskw_pmask), would carry the bit onto the new entry.
; An image file wearing the kernel's own species and being reinstalled over
; is the whole of that case. Matched by cluster alone: a Move keeps the
; cluster and so keeps the protection, and a floppy swapped under a mount
; costs at most a Protected answer for a file at the same cluster
; -----------------------------------------------------------------------------
dskw_imgro:
    call kentc_bp               ; the ladder banks AX..BP, ES by hand: four
    push es                     ; pairs were nine bytes (pass 17, -2)
    mov al, [disk_drive]
    mov dx, [dskw_raw+DSK_R_CLUS]
    mov bx, dsk_vtab + 3*DV_SIZE    ; dsk_vol_add never gives an image C:
.next:
    call dsk_img_next           ; ES = a claim this volume hosts
    jc .out
    cmp dx, [es:IMG_M_CLUS]
    jne .next
    or byte [dskw_raw+DSK_R_ATTR], DSKW_RDO
.out:
    jmp kretc_es
%endif                          ; OS88_IMG

%ifdef OS88_IMG
  %ifndef DSKW_SYSW
    %error "dskw_imgro reaches the replace and append tests through dskw_pmask, which only a DSKW_SYSW kernel calls"
  %endif
%endif
%ifdef DSKW_SYSW
dskw_pmask:
%ifdef OS88_IMG
    call dskw_imgro             ; both callers are a replace (SPEC.md 18.101.3)
%endif
    push bx
    mov al, DSKW_PROT
    cmp byte [dskw_syswr], 0
    je .out
    mov al, DSKW_SPROT
%ifndef INST_RDONLY             ; `make INSTRO=1` keeps read-only refusing,
                                ; which is the A/B for 19.6.2: with it, a
                                ; second install onto the same disk errors
                                ; naming KERNEL.SYS, and a first onto a fresh
                                ; format still works - the two legs the field
                                ; reported
    mov bl, [dskw_raw+DSK_R_ATTR]
    and bl, DSKW_SYSAT
    cmp bl, DSKW_SYSAT          ; the kernel's own species, both bits?
    jne .out
    mov al, DSKW_KPROT
%endif
.out:
    test byte [dskw_raw+DSK_R_ATTR], al ; ...and the test both callers made
    pop bx                      ; after the call: ZF = 0 = refused (kernel
    ret                         ; size pass 19, -4)
%endif                          ; DSKW_SYSW

; -----------------------------------------------------------------------------
; dskw_write - create or replace a whole file (SPEC.md 18.4, a door cell)
; in:  SI -> NUL-terminated 8.3 name, ES:BX -> the bytes, DX:CX = byte count
;      (32-bit, DX high; 0 = an empty file)
; out: CF=0, AX = 0; CF=1, AX = FERR_*
; clobbers: AX (the output), CF
;
; ES:BX is a plain far pointer and DX:CX a 32-bit count, so there is ONE
; write and it has no 64KB ceiling (SPEC.md 18.4.1): the source is normalised
; to an offset of 0..15 and the transfer loop then walks it by SEGMENT. A
; buffer inside the caller's own segment and a multi-segment heap claim are
; the same call.
; -----------------------------------------------------------------------------
dskw_write_x:
    push bx
    push cx
    push dx
    mov ax, dskw_wbody          ; THE BODY IN AX, and dskw_append_x arrives at
                                ; dskw_wrp with dskw_apbody in it: AX is an
                                ; OUTPUT of both and an input to neither, and
                                ; everything between here and the call is the
                                ; same for the two. `call ax` is 16 clocks
                                ; against `call rel16`'s 19
dskw_wrp:
    push si
    push di
    push bp
    push es
%ifdef KERN_MEGA
    call dskw_hiseg             ; kern_mega: the caller's ES is a SELECTOR,
                                ; and dskw_norm's arithmetic wants the segment
                                ; it stands for (kernel/mega.inc) - or, above
                                ; 1MB, the selector itself (dskw_hiseg)
%else
    mov [dskw_seg], es          ; the caller's buffer segment, for the data
%endif
    mov [dskw_src], bx          ; loop (which re-loads ES per transfer)
    mov [dskw_len], cx
    mov [dskw_lenhi], dx
%ifdef KERN_SMALL                ; (kern_small's heap rung is locked:
    call ax                     ; no media check there, SPEC.md 18.9.1.3)
%else
    call dskw_wck               ; the body in AX, behind SPEC.md 18.9.1.3's
%endif                          ; media check: out CF + AX (pops do not touch
                                ; flags)
    call ct_fpg_end             ; the ONE place the widget is given back,
                                ; however many ways the body returned - and it
                                ; preserves CF and AX too (SPEC.md 12.8)
%ifdef DSKW_SYSW
    mov byte [dskw_syswr], 0    ; one shot, cleared here so it can never
%endif                          ; leak into the next caller's write
.pop:
    pop es                      ; (dskw_wrap7's pop run as well)
    pop bp
    jmp dskw_find.pdi           ; ...and dskw_find's for the rest (size
                                ; pass 13): DI, SI, DX, CX, BX, ret

; -----------------------------------------------------------------------------
; dskw_write_sys - dskw_write, for a file that belongs to the KERNEL
; in/out: dskw_write's, exactly
;
; KERNEL AND DRIVERS ONLY - OSAPI_FILE_WRITE_SYS (0x015C) publishes it behind
; a caller test that refuses a package FERR_PROT (SPEC.md 19.6.1), because the
; whole point of SPEC.md 19.6 is that a package cannot make a file the user
; can neither see nor delete. Two differences from the ordinary write,
; both keyed off [dskw_syswr] and both inside dskw_commit / dskw_wbody:
;
;   1. a file it CREATES is stamped hidden + system, and
;   2. a file it REPLACES may already be hidden + system.
;
; The second is not a courtesy: SYSTEM.CFG is rewritten every time the
; Control Panel closes, and without it the first save would make the file
; and every save after that would be refused FERR_PROT by the very bits the
; first one set. Nothing else relaxes - a read-only SYSTEM.CFG, or a folder
; by that name, is still refused.
;
; It is the far entry dwf_dskw_write_sys and nothing else (size pass 10, -6):
; one store, falling into dwf_dskw_write's call, where it was a thunk calling
; a two-instruction body that jumped to the same place. [dskw_syswr] is
; cleared again by dskw_wrp on the way out.
; -----------------------------------------------------------------------------

; -----------------------------------------------------------------------------
; dskw_read - read a whole file by name (SPEC.md 18.4, a door cell)
; in:  SI -> name, ES:BX -> destination, DX:CX = its capacity in bytes
;      (32-bit, DX high)
; out: CF=0, DX:AX = bytes read (the file's 32-bit size); CF=1, AX = FERR_* -
;      and on FERR_BIG, decided from the directory entry's 32-bit size BEFORE
;      any data I/O, the destination is untouched and DX = the KB the read
;      needs, the UNPACKED size where the file is compressed (20.14.6.3)
; clobbers: AX/DX (the outputs), CF
;
; dskw_write's mirror, and the same argument: the destination is normalised
; to an offset of 0..15 and then advances BY SEGMENT (ES += 32 paragraphs per
; 512-byte sector, the offset held), so the 16-bit offset limit never binds
; and dsk_xfer's per-sector int 13h granularity is unchanged. A package reads
; a 116KB module into a heap claim and the kernel reads a 32-byte settings
; file into a .bss buffer through this one entry point.
; -----------------------------------------------------------------------------
dskw_read_x:
    push bx
    push cx
    push si
    push di
    push bp
    push es
%ifdef KERN_MEGA
    call dskw_hiseg             ; kern_mega: the SEGMENT, not the selector
                                ; (dskw_wrp's note above)
%else
    mov [dskw_seg], es
%endif
    mov [dskw_src], bx
    mov [dskw_cap], cx
    mov [dskw_caphi], dx
    call dskw_rbody             ; out: CF + DX:AX (pops touch neither)
%ifdef KERN_MEGA
    call dskw_hzfree            ; a huge read's seam back (14.171): neither
%endif
    call ct_fpg_end             ; ...and neither does this (SPEC.md 12.8)
    pop es
    pop bp
    jmp dskw_ent_store.pdi      ; DI, SI, CX, BX (size pass 13)

; -----------------------------------------------------------------------------
; dskw_delete - delete a file by name (SPEC.md 18.4, a door cell)
; in:  SI -> name
; out: CF=0, AX = 0; CF=1, AX = FERR_*
; clobbers: AX (the output), CF
; -----------------------------------------------------------------------------
dskw_delete_x:
    mov ax, dskw_dbody
    jmp short dskw_wrap7

; THE DIRECTORY MUTATIONS' BODIES (SPEC.md 18.5.3), each a dskw_wrap7 body:
; resident on every kernel but kern_small - and the tree, which is
; DISKOPS.DRV's, through dskw_dirbody - and on kern_small all four in
; DISKOPS.DRV through dskw_dirb, ONE body entered at the verb's own byte
; (kernel size pass 21: kern_small's dskw_dircall, a ladder of its own, and
; the four `mov ax, CLV_*` / `jmp` it was reached by, went)
%ifdef DSKW_DIRMOD
%define DSKW_B_MKDIR  dskw_dirb
%define DSKW_B_RENAME (dskw_dirb + 1)
%define DSKW_B_RMDIR  (dskw_dirb + 2)
%define DSKW_B_RMTREE (dskw_dirb + 3)
%else
%define DSKW_B_MKDIR  dskw_mkbody
%define DSKW_B_RENAME dskw_nbody
%define DSKW_B_RMDIR  dskw_rmbody
%define DSKW_B_RMTREE dskw_dirbody
%endif

%ifndef KD_BUILD
; dskw_rmtree - remove a subdirectory AND EVERYTHING UNDER IT (SPEC.md 18.6;
; the full header is below, where the band's comment is). The TREE stays in
; DISKOPS.DRV on every kernel (SPEC.md 18.5.3): it is the file manager's
; folder Delete. Its body is one of the ladder's like any resident write
; body's (kernel size pass 21: dskw_dircall's own seven pushes - and on
; kern_big its jump back to dskw_wck - went)
dskw_rmtree:
    mov ax, DSKW_B_RMTREE
    jmp short dskw_wrap7
%endif
; dskw_mkdir - create a subdirectory in the current directory (SPEC.md 18.5;
; the header is below, at dskw_vstat's end, where it was): dskw_wrap7's
; argument too, HERE in its short reach (kernel size pass 21, -1). It had a
; ladder of its own one push shorter (neither of these two spends BP); two
; bytes of stack buy the fifteen of the copy
dskw_mkdir_x:
    mov ax, DSKW_B_MKDIR
    jmp short dskw_wrap7

; -----------------------------------------------------------------------------
; dskw_rename - rename a file in place (SPEC.md 18.4, slot 0x00D3)
; in:  SI -> old name, DI -> new name
; out: CF=0, AX = 0; CF=1, AX = FERR_*
; clobbers: AX (the output), CF
; -----------------------------------------------------------------------------
dskw_rename_x:
    mov ax, DSKW_B_RENAME
                                ; ...and THE LADDER, once. Three public
                                ; wrappers differ only in the body they call;
                                ; each of them takes SI (rename SI and DI) and
                                ; answers in AX, so AX is free to carry the
                                ; address in. dskw_rmtree is 500 lines below
                                ; and reaches this with a near jmp rather than
                                ; being moved up to it
dskw_wrap7:
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
%ifdef KERN_SMALL
    call ax
%else
    call dskw_wck               ; the body in AX, behind the media check
%endif
    jmp short dskw_wrp.pop      ; the same seven pops, the same order

; DSKW_DIRRUN - load DISKOPS.DRV, run verb DL, drop the hold only if this call
; took it (SPEC.md 18.5.3). in: DL = the CLV_* verb, the gate already open;
; out: the verb's CF/AX, or CF=1 AX = FERR_IO when the image cannot be had
; and nothing was mutated; clobbers AX, BX, BP and whatever the verb does -
; both users bank all seven of dskw_wrap7's registers round it
%macro DSKW_DIRRUN 0
    mov al, MOD_DISKOPS
    call mod_live
    pushf                       ; CF = 1: this operation acquires the hold
    call clo_need               ; (AX kept, CF = 1: not resident)
    mov ax, FERR_IO             ; ...the existing file-error surface, and no
    jc %%returned               ; mutation ran. No verb reads AX: clo_disp_x
    call far [CLFP + CLE_DISP*4] ; dispatches on DL (kernel size pass 21: -2)
%%returned:
    pop bp                      ; entry liveness, leaving result CF untouched
    pushf
    push ax
    shr bp, 1                   ; CF = the entry's: 1 = the hold is ours
    jnc %%kept                  ; (`test bp, 1` / `jz`, -2)
    call clo_drop
%%kept:
    pop ax
    popf
%endmacro

%ifndef KERN_SMALL
; -----------------------------------------------------------------------------
; dskw_wck - EVERY WRITE BODY'S DOOR: is this still the disk we mounted?
; (SPEC.md 18.9.1.3) in: AX = the body, everything else the body's; out: the
; body's CF/AX, or CF=1 AX = FERR_NODISK and nothing written; clobbers what
; the body clobbers
;
; Every create, replace, append, write-at, WRITE_SEQ chunk, delete, rename,
; mkdir, rmdir and rmtree comes through dskw_wrp or dskw_wrap7, and so through
; here - the kernel's own writers as well as the cells. A WRITE is asked what
; a read is not: a read of a swapped floppy returns bunk and refuses, a write
; of one puts the old disk's FAT and free map on the new disk. So the volume
; is re-read (a quiet mount: LBA 0, the FAT window kept on a matching
; signature) when the motor is stopped NOW, or when [dsk_mvok] says a
; transfer ran with it stopped since the last mount - which is the case the
; motor test alone misses: an unchecked READ after the swap spins the motor,
; and then the write is "within two seconds". A different signature REFUSES
; the write, leaving the new disk mounted for the next operation to resolve
; against: the name and the folder this one was handed are the old disk's.
; Fixed, driver and redirected volumes answer the motor test with no I/O and
; never clear [dsk_mvok].
;
; NOT INSIDE A BATCH: there the caller has said the disk is the same disk
; (SPEC.md 18.9.3, which rejects a motor gate in a batch), and the re-mount
; would read nothing - a banked head - yet would PARK the volume onto itself
; mid-call, flushing a held stream's dirt that 18.8.5 banks: a join's two
; FAT writes a block came back with this door until it asked.
; -----------------------------------------------------------------------------
dskw_wck:
    cmp byte [dsk_batch], 0     ; the caller vouches for the disk
    jne .go
    push ax                     ; THE BODY and the caller's DX, banked ONCE
    push dx                     ; for every arm (kernel size pass 21)
    mov dx, [dsk_mntok]         ; DL = the gate, DH = [dsk_mvok] (ADJACENT:
    dec dl                      ; .publish sets the pair with one word)
    jne .ok                     ; nothing mounted: the body's own gate says so
    mov dl, [disk_drive]
    call dsk_media_ok           ; CF=1: the motor has stopped - check. It
    jc .chk                     ; keeps every register, so DL rides on
    test dh, dh                 ; ...or a transfer ran with it stopped since
    jnz .ok                     ; the last mount: check
.chk:
%ifdef DSKW_WSEQ
    cmp byte [dws_hold], 1      ; A HELD STREAM ON THIS VOLUME BANKS ITS DIRT
    jne .mnt                    ; FIRST (SPEC.md 18.8.5): the mount's park
    call dws_ours.vol           ; would flush it onto a disk not yet read -
    jne .mnt                    ; its own WRITE_SEQ chunk is the call
    cmp word [dsk_fatd0], 0xFFFF ; dws_hpark refuses, [dws_flg] raised. The
    je .mnt                     ; same disk takes it back (dws_hret), another
    call dws_hswap              ; poisons the hold (dws_hload), and the close
.mnt:                           ; that meets it answers FERR_IO
%endif
    push word [dsk_sigcur]      ; which disk the caller's view came off
    mov ax, [dsk_cwd]
    call dsk_chdir_q_x.go       ; a QUIET mount where we stand (disk.inc's
    pop ax                      ; arm: [dsk_quiet] round dsk_chdir_x): LBA 0
    jc .no                      ; off the platter, never the cache. No disk
    cmp ax, [dsk_sigcur]        ; at all now: refused
    jne .no                     ; ANOTHER DISK: refused, nothing written
.ok:
    pop dx
    pop ax
.go:
    jmp ax
.no:
    pop dx
    pop ax
.nodisk:                        ; (dskw_dirbody's shut gate answers here too)
    mov ax, FERR_NODISK
    stc
    ret
%if dsk_mvok - dsk_mntok != 1
  %error "dskw_wck reads dsk_mntok and dsk_mvok as ONE WORD: keep them adjacent"
%endif

%ifndef KD_BUILD
; dskw_dirbody - THE TREE'S BODY (SPEC.md 18.5.3): dskw_wrap7 banks the seven
; registers and dskw_wck has asked its media question, exactly as for every
; resident write body, and this is what is left of dskw_dircall on the kernels
; whose New Folder, Rename and empty folder are resident (kernel size pass 21:
; it was a ladder of its own that called dskw_wck back with a body in itself).
; in: the verb's own (SI); out: CF/AX as dskw_rmtree
dskw_dirbody:
    cmp byte [dsk_mntok], 1     ; THE GATE BEFORE ANYTHING LOADS: a shut gate
    jne .nodisk                 ; makes mod_need bank the BOOT volume's root,
                                ; and the load would leave the verb standing
                                ; there with the gate open. dskw_wck passes a
                                ; shut gate straight through, and a quiet
                                ; mount it made opened it again or refused
    mov dl, CLV_RMTREE          ; the module's one verb here
    DSKW_DIRRUN                 ; the load, the verb and the drop
    ret
.nodisk equ dskw_wck.nodisk     ; dskw_gate's own answer: nothing is held
                                ; yet, so nothing is dropped
%endif
%endif


; -----------------------------------------------------------------------------
; dskw_dfree - free space on the mounted volume (SPEC.md 18.4, a door cell)
; in:  nothing
; out: CF=0, DX:AX = free bytes, BX = SECTORS per cluster (1..64 by mount
;      rule 4, so spc*512 fits a word; the cell answers sectors and callers
;      multiply); CF=1, AX = FERR_*
; clobbers: AX/BX/DX (the outputs), CF
;
; Answered by counting the FAT - no disk I/O on a floppy, whose FAT is wholly
; resident, but FAT re-reads through the window on a FAT16 partition (SPEC.md
; 18.8) - AND NEITHER IS CHEAP. dsk_free_clus_x counts every entry, so
; this is O(clusters) of CPU: ~105ms a call on a 20MB hard disk on the field's
; 4.77MHz 8088, measured (SPEC.md 18.4.5). The sentence that used to be here -
; "so a package may call it as freely as it likes" - is what apps/ftpd read
; before asking it once per chunk and spending 44% of an upload in it.
; -----------------------------------------------------------------------------
dskw_dfree_x:
    push cx                     ; the shift count below; dsk_free_clus_x
                                ; banks everything but AX itself
    call dsk_free_clus_x ; AX = free clusters - ONE counting body for
    jc .bad                     ; this cell and for the status line's figure
    mov bl, [dsk_spc]           ; (SPEC.md 22.7), so the two cannot disagree.
    xor bh, bh                  ; BX is this routine's own output and `mul dx`
%ifdef OS88_FAT32
    call dsk_is32               ; FAT32: AX:[dsk_ch] clusters, and the bytes
    je .f32                     ; can pass 4GB (SPEC.md 19.12.8)
%endif
    mov dx, bx                  ; writes DX:AX only, so one load serves both
    mul dx                      ; DX:AX = free sectors (under 2^22:
                                ; clusters < 65,525 and spc <= 64)
.sh9:
    mov cx, 9                   ; bytes = sectors * 512, in 32 bits
.shift:
    shl ax, 1
    rcl dx, 1
    loop .shift                 ; CF = 0 out of the last `rcl`: free sectors
    pop cx                      ; are under 65,536 * 128 = 2^23, so bit 31 of
    ret                         ; the bytes is never set (pass 17, -1)
.bad:
    mov ax, FERR_NODISK
    stc
.out:
    pop cx
    ret
%ifdef OS88_FAT32
.f32:
    push ax
    mov ax, [dsk_ch]
    mul bx                      ; the count's high word x spc
    mov cx, ax
    pop ax
    or dx, dx
    jnz .clamp                  ; sectors past 2^32
    mul bx                      ; low word x spc...
    add dx, cx                  ; ...DX:AX = the free sectors
    jc .clamp
    cmp dx, 0x80                ; bytes past 2^32 - 1: clamped there, as
    jb .sh9                     ; OSAPI_VOL_STAT clamps its counts (one jcc
.clamp:                         ; inverted - kern_mega size pass 3, -2)
    or ax, -1                   ; (`or` clears CF)
    cwd
    pop cx
    ret
%endif

; -----------------------------------------------------------------------------
; dskw_vstat - the volume's geometry and its free count, in FOUR REGISTERS
;              (SPEC.md 18.4.6)
; in:  nothing
; out: CF=0 with AX = sectors per cluster, BX = free clusters, CX = bytes
;      per sector, DX = total clusters (CountOfClusters); CF=1 with
;      AX = FERR_NODISK
; clobbers: AX/BX/CX/DX (the outputs), CF
;
; DOS AH=36h's own register shape, and that is not an accident: DOS.O88
; forwards these four to the program unchanged, and the other callers
; (SysCheck, PIXEL, XTMP3, REDLINE's inspector, os88wseq.inc, HDD.DRV's
; installer) take the same four. It used to be a twelve-byte RECORD with
; eight fields and a "the size you pass is the request" rule, so that a
; short buffer skipped the FAT walk - and no caller ever passed a short buffer, or read any field
; but these four (SPEC.md 18.4.6.1). The record cost 147 bytes; this is 26.
;
; Bytes per sector is a constant here because the mount makes it one - rule 3
; (disk.inc) refuses any BPB whose BytsPerSec is not 512 - and a redirected
; volume answers with [dsk_spc] = 1 and SECTORS in BX, exactly as
; dskw_dfree_x above does, because dsk_free_clus_x is the one counting body
; for both (SPEC.md 22.7).
; -----------------------------------------------------------------------------
%ifndef KERN_SMALL                 ; kern_small's cell is a stub (18.4.7.4)
dwf_dskw_vstat:                 ; THE FAR ENTRY IS THE BODY (SPEC.md 2.6.1):
                                ; nothing near-calls it, so the thunk that
                                ; called it went and both exits are far
                                ; returns (size pass 10, -4)
    call dsk_free_clus_x        ; AX = free clusters; CF=1 = no volume - and
    jc .bad                     ; it banks every other register itself
%ifdef OS88_FAT32
    call dsk_is32
    je .v32
    clc                         ; FAT12/16 is 0/1 here, so that `cmp` BORROWED:
                                ; CF=1 with every output valid, and every
                                ; caller read a mounted volume as no disk
                                ; (XT-MP3's Save: "Pick a hard drive folder")
%endif
    mov bx, ax
    mov al, [dsk_spc]
    cbw                         ; (<= 64, a zero extension; CF is 0 from the
                                ; `jc` above - or the `clc` - and nothing
                                ; below writes it)
    mov cx, 512                 ; mount rule 3
    mov dx, [dsk_maxclus]       ; CountOfClusters + 1 is what the mount stored
    dec dx                      ; (SPEC.md 19 rule 15), and the COUNT is what
    retf                        ; the caller means
.bad:
    mov ax, FERR_NODISK
    stc
    retf
%ifdef OS88_FAT32
.v32:                           ; FAT32 (SPEC.md 19.12.8): the counts SCALE -
    push si                     ; AX doubles and BX/DX halve until both fit a
    push di                     ; word; past AX = 32,768 they clamp at 0FFFFh
    xchg bx, ax
    mov si, [dsk_ch]            ; SI:BX = the free clusters
    mov dx, [dsk_maxclus]
    mov di, [dsk_maxclus+2]
    sub dx, 1                   ; DI:DX = the count (maxclus less one)
    sbb di, 0
    mov al, [dsk_spc]
    cbw                         ; (<= 64 by mount rule 4: a zero extension)
.vsc:
    mov cx, si
    or cx, di
    jz .vfit                    ; (CF = 0 out of the `or`)
    or ax, ax                   ; AX is a power of two, so 32,768 and up is
    js .vclamp                  ; its sign bit
    shl ax, 1
    shr si, 1
    rcr bx, 1
    shr di, 1
    rcr dx, 1
    jmp short .vsc
.vclamp:
    neg si                      ; CF = a high word left: CX = 0FFFFh, and
    sbb cx, cx                  ; the `or` clamps the low word to it (and
    or bx, cx                   ; clears CF, the answer: kern_mega size pass
    neg di                      ; 3, -6 with the `xchg` and the `cbw`)
    sbb cx, cx
    or dx, cx
.vfit:
    mov cx, 512
    pop di
    pop si
    retf
%endif
%endif

; -----------------------------------------------------------------------------
; dskw_mkdir - create a subdirectory in the current directory (SPEC.md 18.5)
; in:  SI = NUL 8.3 name; UI-task/window-callback context like every dskw_*
; out: CF=0 AX=0, else CF=1 AX = FERR_*
; clobbers: nothing else
; -----------------------------------------------------------------------------
; (it is beside dskw_delete_x, in dskw_wrap7's short reach: kernel size pass
; 21)

; -----------------------------------------------------------------------------
; dskw_mounted - the write gate (SPEC.md 18.4): is there a volume to write to?
; dskw_gate / dskw_gate83 - ...and the rest of a name-taking body's opening
; in:  dskw_mounted: nothing
;      dskw_gate: SI -> the name, AX = the FSV_* verb a redirected volume is
;      handed (kern_big; ignored where OS88_REDIR is not built)
;      dskw_gate83: SI -> the name
; out: ALL THREE RETURN ONLY TO CONTINUE. dskw_mounted: there is a volume,
;      and where OS88_REDIR is built ZF = it is a redirected one (DVK_FILE).
;      dskw_gate and dskw_gate83: that, and it is not a redirected one, and
;      dskw_n83 holds the 11-byte raw name (DI = its address). Otherwise they
;      do not come back to the body at all: they drop the body's return
;      address and answer the BODY'S CALLER with CF=1 and AX = FERR_NODISK /
;      FERR_NAME, or with the redirected verb's own CF/AX
; clobbers: dskw_mounted nothing on the way on; the other two AX and DI, and
;      BP on the redirected arm, as the bodies always did
;
; Every one of the eight operation bodies below opens with the gate, and five
; of them went on with the same DVK_FILE hand-off and 8.3 parse, differing
; only in the FSV_* verb: thirty-two bytes a body. `call dskw_gate` is three.
; The drop is two `inc sp`, which leave the carry alone, so the body's caller
; sees exactly what the inline `ret`s gave it. A body may call any of the
; three ONLY while it has pushed nothing since it was entered - the drop is
; one word deep - which is why dskw_stat_x (a push frame) spells its own.
; -----------------------------------------------------------------------------
dskw_gate:
%ifdef DSKW_WSEQ
    call dws_gate               ; DELETE, MKDIR and RMDIR come in HERE and not
%endif                          ; through dskw_mounted (SPEC.md 18.4.9.2)
    cmp byte [dsk_mntok], 1
    jne dskw_mounted.no
%ifdef OS88_REDIR
    cmp byte [dsk_vkind], DVK_FILE
    jne dskw_gate83
    xchg ax, bp                 ; BP = the verb; AX was don't-care (the body
    call dskw_fsop              ; address dskw_wrap6/7 called through)
    jmp short dskw_mounted.quit ; CF/AX = the driver's answer
%endif                          ; OS88_REDIR
dskw_gate83:
    call dskw_name83n           ; SI -> the 11-byte raw name field
    jnc dskw_mounted.ret
    mov ax, FERR_NAME
    jmp short dskw_mounted.fail
dskw_mounted:
%ifdef DSKW_WSEQ
    call dws_gate
%endif
    cmp byte [dsk_mntok], 1
%ifdef OS88_REDIR
    jne .no                     ; ...and ZF = a REDIRECTED volume, the test
    cmp byte [dsk_vkind], DVK_FILE  ; all five callers made next (kernel
    ret                         ; size pass 15: five bytes a caller)
%else
    je .ret
%endif
.no:
    mov ax, FERR_NODISK
.fail:
    stc
.quit:
    inc sp                      ; the body's return address; CF survives
    inc sp                      ; `inc`
.ret:
    ret

; dsk_wr1_clba - DSK_WR1D dskw_clba: dsk_secbuf out to the data walk's cursor
; (disk.inc's macro names it; its three sites are the mkdir's '.'/'..' sector,
; its zeroed tail and dskw_wone's - kernel size pass 14, a jump per sector)
dsk_wr1_clba:
%ifdef OS88_BIGVOL
    mov bx, dskw_clba
    jmp dsk_wr1p_x
%else
    mov ax, [dskw_clba]
    jmp dsk_wr1_x
%endif

%ifdef DSKW_WSEQ
; dws_gate - A HELD STREAM ENDS BEFORE ANY OTHER WRITE ON ITS VOLUME (SPEC.md
; 18.4.9) - a delete of its temporary, a rename, anything - so the FAT and the
; entry that write finds are the ones the disk will hold. Not WRITE_SEQ's own
; call, and not on another volume: a commit from in here must not move the
; machine. BOTH gates call it: DELETE, MKDIR and RMDIR open with dskw_gate and
; never reach dskw_mounted, and until 18.4.9.2 they skipped it - a delete of
; the held file freed its committed chain and left the hold pending, to link
; a freed cluster at the next commit. clobbers: nothing
dws_gate:
    push ax
    call dws_ours
    jne .no
    call dws_commit
.no:
    pop ax
    ret
%endif

; -----------------------------------------------------------------------------
; dskw_mkbody - the mkdir pipeline (module-internal)
; in:  SI = the name; out: CF/AX as dskw_mkdir
;
; The SPEC.md 18.4 commit order, unchanged and for the same reason: the new
; directory's own cluster is allocated and fully WRITTEN first, the FAT is
; flushed second, and only then does the one-sector parent entry go down.
; A crash before that last write leaks a formatted-but-unreferenced cluster
; - which any host fsck reclaims - and can never produce a directory entry
; pointing at a cluster that was never initialised. Every failure ahead of
; the commit runs dskw_refat, so a half-built chain cannot survive in RAM
; to be flushed by some later, unrelated write.
;
; The new directory is born with its own '.' and '..', which is what makes
; dsk_dotdot (SPEC.md 19.2) work without the kernel remembering a path, and
; the REST of the cluster is written zero: a slot search reaching
; uninitialised sectors would read whatever the disk last held there and
; could match a name that is not in this directory at all.
; -----------------------------------------------------------------------------
dskw_mkbody:
%ifndef DSKW_DIRMOD
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3: mkdir's
    mov ax, FSV_MKDIR
%endif                          ; OS88_REDIR
    call dskw_gate              ; returns only with dskw_n83 filled
    call dskw_find              ; CF=0 = the name is already taken
    jnc .exists
    cmp ax, FERR_NOENT
    jne dskw_mounted.ret        ; FERR_IO: the scan itself failed (CF = 1, as
                                ; 2 < 4). The `ret` just above this routine,
                                ; where .fail's is past short reach (-3)
    call dskw_dirgrow           ; a slot - the folder GROWN for one if it
    jc .fail                    ; had none (BR-60) - or the refusal

    mov bp, dskw_dotents        ; '.' and '..' in the cluster's first sector
    call dskw_mkclus            ; ...the rest zero: [dskw_first] = it
    jc .fail                    ; (rolled back already)

    call dskw_flush_x           ; the FAT, THEN the entry (SPEC.md 18.4)
    jc .rollax

    xor ax, ax                  ; a directory's size field is zero by spec -
    mov [dskw_len], ax          ; both words of it, since SPEC.md 18.4.1.
    mov [dskw_lenhi], ax        ; dskw_commit takes its arguments in MEMORY,
    inc ax                      ; so the accumulator is free across it: 15
    mov [dskw_new], al          ; bytes against 22
    mov [dskw_isdir], al        ; ...which dskw_commit clears again on its
    call dskw_commit            ; way out, either answer (kernel size pass
    jc .rollax                  ; 21: two stores here went)
    jmp dskw_relold.flush       ; coherence by remount (SPEC.md 18.4); the
                                ; FAT is clean, so the flush is AX = 0, CF = 0

%endif                          ; KD_BUILD; shared failures stay resident
.exists:                        ; (these three answer for dskw_nbody,
    mov al, FERR_EXIST          ; dskw_wbody and dskw_wdata too: one
    SKIPF2                      ; spelling each). ONE tail for the three:
.dirfull:                       ; each SKIPF2 is `test ax, imm16` over the
    mov al, FERR_DIRFULL        ; next `mov al`, so the FIRST label entered
    SKIPF2                      ; is the code that stands, and `cbw` is AH =
.nospace:                       ; 0 for every FERR_* (all under 80h)
    mov al, FERR_FULL           ; (kernel size pass 17, -4)
    cbw
    stc
    ret
.badclus:                       ; the allocator handed back a cluster the
    mov ax, FERR_IO             ; geometry cannot address: corrupt volume
    jmp short .rollax
.wfail:
    call dskw_ioerr             ; AX = FERR_IO / FERR_WPROT
.rollax:                        ; CF = 1 on every way in, and [dskw_isdir]
    call dskw_refat             ; 0 (the commit clears it): the snapshot goes
.fail:                          ; back to what the disk says, and dskw_refat
    ret                         ; keeps every register and flag - so the bank
                                ; of AX, the clear and the `stc` that were
                                ; here kept nothing (kernel size pass 21, -8)

; -----------------------------------------------------------------------------
; dskw_mkclus - allocate a DIRECTORY cluster and write it whole: sector 0 as
;               the routine at BP builds it in dsk_secbuf, every other zero
; in:  BP = dskw_dotents (a new folder) or dskw_zerobuf (a folder's growth)
; out: CF=0 with [dskw_first] = the cluster, marked end-of-chain in the FAT
;      window and NOT flushed - and DX = it too when BP is dskw_zerobuf
;      (dskw_dotents spends DX); CF=1 with AX = FERR_* and the FAT window
;      already rolled back (dskw_mkbody's tails, which `ret` for the caller)
; clobbers: AX, BX, CX, DX, SI, DI, ES, flags
;
; The REST of a directory cluster is written zero: a slot search reaching
; uninitialised sectors would read whatever the disk last held there and could
; match a name that is not in this directory at all. Both directory clusters
; the kernel makes go through here - mkdir's and dskw_dirgrow's - so that is
; one loop (BR-60).
; -----------------------------------------------------------------------------
dskw_mkclus:
    call dskw_alloc             ; AX = cluster, already marked end-of-chain
    jnc .haveclus
    inc ax                      ; 0xFFFF -> 0: the mark could not be written,
    jz dskw_mkbody.wfail        ; which is an I/O failure and not a full disk
    jmp short dskw_mkbody.nospace   ; - and it takes the ROLLBACK path, because
                                ; a half-marked cluster must not survive in RAM
                                ; to be flushed by a later unrelated write
.haveclus:
    CLU_STV dskw_first          ; ...and in DX, which survives to the `ret`,
                                ; with [dsk_vh] its high word: DX:[dsk_vh]
                                ; is the value dskw_dirgrow links to it
    call dsk_clus2lba_x         ; when BP is dskw_zerobuf. AX = its first LBA
    jc dskw_mkbody.badclus
    DSKW_CLBA_SET               ; ...in the data walk's own cursor, which
                                ; nothing else is using between here and the
                                ; commit - all 32 bits of it (SPEC.md 18.7.5)
    call bp                     ; sector 0 built in dsk_secbuf, and ES =
                                ; LOW_SEG (SPEC.md 2.1), which is what SS names
    mov al, [dsk_spc]           ; (<= 64: cbw is a zero extension)
    cbw
    xchg ax, si                 ; SI = the cluster's sectors, all written by
.zsec:                          ; ONE loop: sector 0 as BP built it, then the
    DSK_WR1D dskw_clba          ; buffer zeroed for the rest. SI survives the
    jc dskw_mkbody.wfail        ; write and the zeroing; the last pass zeroes
    DSKW_CLBA_INC               ; and steps the cursor once more than it uses,
    call dskw_zerobuf           ; and nothing reads either before setting its
    dec si                      ; own (dskw_xclus sets the cursor; the buffer
    jnz .zsec                   ; is scratch). CF = 0: the write's `jc` was
    ret                         ; not taken, and nothing since writes it
                                ; (kernel size pass 20, -11)

; -----------------------------------------------------------------------------
; dskw_dirgrow - a free slot in the current directory, GROWING a subdirectory
;                that has none (SPEC.md 18.5.2, BR-60)
; in:  dskw_find's NOENT answer: [dskw_fsec]/[dskw_foff]/[dskw_fend], and the
;      directory walker as that scan left it ([dsk_wlast], [dsk_wguard])
; out: CF=0 with [dskw_fsec]/[dskw_foff]/[dskw_fend] a free slot, as
;      dskw_find leaves one; CF=1 with AX = FERR_*
;      (FERR_DIRFULL: the ROOT, which FAT12/16 fixes in size, or a folder the
;      walk could not reach the end of)
; clobbers: AX, BX, CX, DX, SI, DI, BP, ES, [dskw_first], flags - the two
;      callers, dskw_mkbody and dskw_wbody, are module-internal bodies whose
;      registers dskw_wrp banked, and set [dskw_first] afresh after this
;
; DOS has grown subdirectories since 2.0; this kernel refused at the end of
; the first cluster - 14 entries in a kernel-made folder on a 512-byte-cluster
; disk (1.44MB, 1.2MB, the 360KB system disk), and RunCPM's save failed on the
; glass for it. The order is SPEC.md 18.4's: the new cluster is written zero
; and its end mark flushed BEFORE the folder's last cluster is linked to it
; and that flushed, so a crash between the two leaves a lost cluster, never
; a folder whose chain runs into garbage. Then dskw_find runs again and finds
; the new cluster's first entry - a 00h, so the slot it publishes is exactly
; the one a folder with room would have handed over. Every pass either finds
; a slot or spends a cluster, so the loop ends at one or at Disk full.
; -----------------------------------------------------------------------------
dskw_dirgrow:
    cmp word [DSKW_FNONE], 0xFFFF   ; CF = 1 exactly when a slot was found
    cmc                         ; (below FFFFh), so CF = 0 out of the `cmc`
    jnc .ret                    ; is "there is one": answered as it stands
%ifdef KD_BUILD                 ; kern_dos refuses as before: its image is at
    jmp short dskw_mkbody.dirfull   ; KD_IMG_KB's edge (kdlayout.inc)
%else
%ifdef OS88_FAT32
    mov ax, [dsk_wlast]         ; kern_mega: the same test on all 32 bits of
    or ax, [dsk_wlast+2]        ; [dsk_wlast] - and on FAT32 the root's walk
    jz .dfull                   ; steps too, so the ROOT grows there (SPEC.md
    cmp word [dsk_wguard], 0    ; 19.12.5)
    jne .grow
.dfull:
    jmp dskw_mkbody.dirfull
.grow:
%else
    mov ax, [dsk_wguard]        ; THE ROOT, AND A WALK THAT DID NOT REACH THE
    mul word [dsk_wlast]        ; END, NEVER GROW: [dsk_wlast] is 0 for the
    or ax, dx                   ; root (no step is taken there) and the guard
    jz dskw_mkbody.dirfull      ; 0 when the walk was capped short of the end
%endif
                                ; - either factor 0 makes the product 0, and
                                ; growing either would link a cluster the
                                ; volume's chain does not end at
    mov bp, dskw_zerobuf
    call dskw_mkclus            ; [dskw_first] = the new cluster, zeroed
    jc .ret
    call dskw_flush_x           ; ...its end mark durable FIRST
    jc dskw_mkbody.rollax
    CLU_LD dsk_wlast            ; the folder's last cluster -> the new one,
    call dskw_setfat            ; DX (dskw_mkclus's); preserves every register
    jc dskw_mkbody.wfail        ; a FAT window that would not load
    call dskw_flush_x           ; ...then the link
    jc dskw_mkbody.rollax
    call dskw_find              ; THE SEARCH AGAIN: it now walks into the new
    cmp ax, FERR_NOENT          ; cluster and stops at its first entry, the
    je dskw_dirgrow             ; slot, which the test above then answers.
                                ; Its directory sectors are the read-ahead
                                ; cache's still; FERR_IO is CF = 1 (2 < 4)
%endif
.ret:
    ret

; -----------------------------------------------------------------------------
; dskw_zerobuf - fill dsk_secbuf with 512 zero bytes
; in:  nothing
; out: ES = LOW_SEG (SS's, SPEC.md 2.1), which both callers want next
; clobbers: AX, CX, DI, flags. Its two callers are dskw_mkbody, between a
;      dskw_dotents (which spends all four itself) and a reload of AX and CX,
;      and dskw_dotents, which spends them - so the KENT bank that was here
;      preserved nothing anybody read (kernel size pass 18, -6, and -2 more
;      in dskw_dotents, whose own `push ss / pop es` it now does)
; -----------------------------------------------------------------------------
dskw_zerobuf:
    push ss
    pop es
    mov di, dsk_secbuf
    mov cx, 256
    xor ax, ax
    cld
    rep stosw
    ret

; -----------------------------------------------------------------------------
; dskw_dotents - build a new directory's first sector in dsk_secbuf
; in:  [dskw_first] = the new directory's own cluster
; out: dsk_secbuf holds '.' then '..' and 480 zero bytes, and ES = LOW_SEG
;      (SS's, SPEC.md 2.1) - which is what its one caller's write wants next
; clobbers: AX, CX, DX, SI, DI, ES, flags. dskw_mkbody holds nothing in any of
;      them across the call, so the bank that was here went (size pass 10,
;      -9 with the caller's own `push ss / pop es`). Written IN PLACE it was
;      worse: 78 more bytes inside dskw_mkbody put four of its forward `jcc`s
;      past short reach, and NASM relaxes each to five bytes
;
; '..' carries [dsk_cwd], the parent - and when the parent IS the root that
; is 0, which is both the FAT spec's convention and this kernel's own value
; for the root, so nothing has to translate.
; -----------------------------------------------------------------------------
dskw_dotents:
    call dskw_zerobuf           ; ...and ES = LOW_SEG, which dskw_now keeps
    call dskw_now               ; [dskw_date] / [dskw_time] (SPEC.md 37)
    ; '.' IS BUILT ONCE AND '..' IS ITS COPY. The two links differ in two
    ; bytes - the second dot and the cluster - so the slot is written by
    ; string stores in field order, then moved 32 bytes along and patched.
    ; It was a per-slot routine called twice, which also zeroed the size a
    ; zeroed sector already holds.
    mov di, dsk_secbuf
    cld
    mov al, '.'                 ; name[0]...
    stosb
    mov al, ' '                 ; ...name[1..10] = spaces
    mov cx, 10
    rep stosb
    mov al, DSKW_DIR            ; +11 the attribute
    stosb
    scasw                       ; +12 the compression hint, left 0: `scasw`
                                ; only to step DI two (it reads, never writes)
    mov ax, [dskw_time]
    mov dx, [dskw_date]         ; both held, traded with xchg (pass 17, -2)
    stosw                       ; +14 create time
    xchg ax, dx
    stosw                       ; +16 create date
    stosw                       ; +18 last-access date
    scasw                       ; +20 FstClusHI, 0 - stepped over likewise
    xchg ax, dx
    stosw                       ; +22 last-write time
    xchg ax, dx
    stosw                       ; +24 last-write date
    mov ax, [dskw_first]        ; +26 '.' -> this directory, stored in the
    stosw                       ; run; +28 the size, which the sector holds
%if DSK_R_ATTR != 11 || DSK_R_CTIME != 14 || DSK_R_CDATE != 16 || DSK_R_ADATE != 18 || DSK_R_WTIME != 22 || DSK_R_WDATE != 24 || DSK_R_CLUS != 26
  %error "dskw_dotents stores the dot entry's fields IN ORDER from +11: re-derive the stosb/stosw/scasw run"
%endif
    push ds
    push es
    pop ds                      ; DS = ES = LOW_SEG for the copy: '.' up to
    mov si, dsk_secbuf          ; its cluster, 26 bytes, becomes '..'...
    mov di, dsk_secbuf + 32
    mov cl, DSK_R_CLUS / 2      ; (CX = 0 out of the `rep` above)
    rep movsw
    pop ds
    mov ax, [dsk_cwd]           ; ...and DI is ITS +26: '..' -> the parent,
    stosw                       ; in the run too (kernel size pass 21, -6:
                                ; the two clusters were stores of their own)
    mov byte [es:dsk_secbuf+33], '.'   ; the second dot
%ifdef OS88_FAT32
    call dsk_is32               ; FAT32: both carry FstClusHI, and '..' is 0
    jne .d16                    ; - the root - when [dsk_cwd] is (19.12.5)
    xchg ax, dx                 ; (DX = [dsk_cwd]'s low word, just stored)
    mov ax, [dskw_first+2]
    mov [es:dsk_secbuf+DSK_R_CLHI], ax
    mov ax, [dsk_cwd+2]
    mov [es:dsk_secbuf+32+DSK_R_CLHI], ax
    cmp ax, [dsk_rclus+2]       ; ...and a parent that is the root BY NUMBER
    jne .d16                    ; is written 0 too: '..' names the root as 0
    cmp dx, [dsk_rclus]         ; on every FAT (19.12.5)
    jne .d16
    xor ax, ax
    mov [es:dsk_secbuf+32+DSK_R_CLUS], ax
    mov [es:dsk_secbuf+32+DSK_R_CLHI], ax
.d16:
%endif
.ret:                           ; (dskw_rmbody_n83's refusals take it too)
    ret

; -----------------------------------------------------------------------------
; dskw_rmdir - remove an EMPTY subdirectory of the current directory (18.6)
; in:  SI = NUL 8.3 name; UI-task/window-callback context like every dskw_*
; out: CF=0 AX=0, else CF=1 AX = FERR_*
; clobbers: nothing else
; -----------------------------------------------------------------------------
%ifdef KD_BUILD                 ; kerndos's kdback.inc is its one caller:
dskw_rmdir:                     ; dwf_dskw_rmany spells it itself (pass 17)
    mov ax, dskw_rmbody
    jmp dskw_wrap7
%endif

; -----------------------------------------------------------------------------
; dskw_rmbody - the rmdir pipeline (module-internal)
; in:  SI = the name; out: CF/AX as dskw_rmdir
;
; The counterpart to dskw_mkbody, and the reason File > Delete on a folder is
; not an item that can only ever fail. It is dskw_dbody's shape - mark the
; parent's entry deleted FIRST (one sector, the commit), then free the chain
; - and it is that order for dskw_dbody's reason: a crash between the two
; leaks lost clusters, while the reverse would leave a live directory entry
; pointing at free space the next write could hand to someone else. Nothing
; is allocated ahead of the commit, so - again as in dskw_dbody - there is no
; half-built chain and no dskw_refat rollback to run.
;
; The emptiness scan is where the safety actually lives, and it is
; deliberately stricter than a host's rmdir: refusing a folder someone else
; could have removed costs one message, while removing an occupied one costs
; every child's clusters at once. The children's directory SECTORS live
; inside the cluster we are about to free, so the moment it is gone nothing
; on the volume names them any more - there is no fsck answer to that.
; -----------------------------------------------------------------------------
%ifndef DSKW_DIRMOD
dskw_rmbody:
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3: rmdir's
    mov ax, FSV_RMDIR           ; EMPTINESS is the driver's test, exactly as
                                ; it is the FAT path's: only the side holding
                                ; the directory can answer it
%endif                          ; OS88_REDIR
    call dskw_gate              ; '.' and '..' cannot be spelled (18.4), and
                                ; the root has no entry, so neither can be
                                ; the target
%endif
dskw_rmbody_n83:                ; the same pipeline with dskw_n83 already
%ifndef DSKW_DIRMOD
                                ; filled - what dskw_rmtree called, because it
                                ; works from raw 11-byte names it read off the
                                ; disk rather than from display names. ONE
                                ; BODY NOW: dskw_fdir, dskw_isempty and
                                ; dskw_scan1 were its single-caller helpers
                                ; once the tree went into DISKOPS.DRV, and
                                ; they are written in (kernel size pass 21)
    call dskw_find              ; in the CURRENT directory (SPEC.md 19.2): a
    jc dskw_dotents.ret         ; plain FOLDER with a real cluster, or AX =
    mov al, [dskw_raw+DSK_R_ATTR]   ; the FERR_* saying why not: the find's
    test al, DSKW_NPROT         ; NOENT / IO, FERR_PROT (read-only, hidden,
    jnz .prot                   ; system, a label - or a FILE: the caller
    test al, DSKW_DIR           ; wanted dskw_delete), or FERR_IO for a
    jz .prot                    ; cluster outside the volume, which a
    RAW_CLU_LD ax               ; subdirectory never has, so it is corruption
    call dskw_clok              ; - and a walk we refuse is cheaper than one
    jc .corrupt                 ; we bound. (dskw_clok keeps AX:[dsk_ch])
    CLU_ST dskw_oldclus
    ; THE EMPTINESS SCAN (SPEC.md 18.6), the safety argument itself: every
    ; 32-byte slot of the folder's own chain must be 00h (the end: empty),
    ; E5h (deleted) or a dot link - a first byte '.' and a second '.' or a
    ; pad space, since DOS never makes a name like '.XT     TXT' but a foreign
    ; disk may carry one, and this module trusts nothing it reads. Anything
    ; else - an LFN fragment included - is FERR_PROT. The registers the scan
    ; spends are dskw_wrap7's to restore, and nothing after it reads them
    push ss
    pop es                      ; ES = SS for the walk (SPEC.md 2.1)
    call dsk_dirw_start_x       ; AX:[dsk_ch] = the folder, from above
.sector:
    call dsk_dirw_get_x         ; dsk_secbuf = the next sector (19.2.1)
    jc .ended                   ; ...and ZF says which failure it was
    mov si, dsk_secbuf
    mov cx, 16                  ; entries per sector
.entry:
    mov al, [es:si]
    test al, al
    jz .delent                  ; end of directory: nothing past it counts
    cmp al, 0xE5
    je .next                    ; a deleted entry
    cmp al, '.'
    jne .prot                   ; anything that is not '.' or '..'
    mov al, [es:si+1]
    cmp al, '.'
    je .next
    cmp al, ' '
    jne .prot
.next:
    add si, 32
    loop .entry
    jmp short .sector
.prot:
    jmp dskw_wbody.prot         ; AX = FERR_PROT, CF = 1
.corrupt:
    jmp dskw_rdata.corrupt      ; AX = FERR_IO, CF = 1
.ended:
    jz .delent                  ; the chain ended with nothing found: empty
    jmp dskw_ioerr              ; AX = FERR_IO / FERR_WPROT, CF = 1
%endif
.delent:                        ; ...dskw_dbody's commit too, entered with
                                ; [dskw_oldclus] set as this body has set it
    mov byte [dskw_raw], 0xE5   ; THE commit: one directory sector (18.6)
.entrel:                        ; ...and the write-at truncate enters here,
                                ; its entry already changed (18.4.7.5)
    mov byte [dskw_zapnext], 0
    call dskw_ent_store
    jc dskw_dotents.ret         ; only now is the chain nobody's: dskw_relold
                                ; is next, and the `jnc` to it and the `ret`
                                ; after went (kernel size pass 21, -1)

; -----------------------------------------------------------------------------
; dskw_relold - the shared TAIL of the three bodies that replace or remove an
;               entry: the commit has landed, so free the chain it let go of
; in:  [dskw_oldclus] = that chain's head (0 or garbage = nothing to free);
;      entered by `jmp`, at the depth the body was called at
; out: CF=0 AX=0; CF=1 AX = FERR_* when the free did not reach the disk -
;      committed, but lost clusters, and the user should know. The caches
;      become a mount snapshot again either way (dskw_sync_x)
;
; dskw_rmbody, dskw_wbody and dskw_dbody each spelt this out. A garbage old
; link (0 included) leaves the FAT alone, and dskw_free_chain is what says so:
; its first dsk_next_clus_x refuses a cluster outside [2, dsk_maxclus] and the
; walk ends having changed nothing. The dskw_clok that stood here asked it
; first, a second asking of a question with one answer.
; -----------------------------------------------------------------------------
dskw_relold:
    CLU_LD dskw_oldclus
    call dskw_free_chain
.flush:                         ; ...but FLUSH EITHER WAY: a commit point
    call dskw_flush_x           ; leaves the window CLEAN (dsk_fatw_park
                                ; relies on it - dirt carried across a media
                                ; change lands on the NEXT disk's FAT), and
                                ; a truncate at the file's own allocated end
                                ; has re-marked the last cluster and frees
                                ; nothing (18.4.7.5). Clean is no I/O, and
                                ; its answer is already ours: CF=0 AX=0, or
                                ; CF=1 AX = the FERR_*
    pushf                       ; dskw_sync_x preserves every register but
    call dskw_sync_x            ; not the flags, and the answer is CF
    popf
    ret

; -----------------------------------------------------------------------------
; dskw_rmtree - remove a subdirectory AND EVERYTHING UNDER IT (SPEC.md 18.6)
; in:  SI = NUL 8.3 name of a subdirectory of the current directory;
;      UI-task/window-callback context like every dskw_*
; out: CF=0 AX=0, else CF=1 AX = FERR_*; the volume is back in the directory
;      the call started in either way
; clobbers: nothing else
;
; **Iterative, and it uses the disk's own parent links instead of a stack.**
; A recursive descent would need one frame per level on a 384-byte task
; stack (SPEC.md 8) and a depth bound nobody could justify; but every
; subdirectory records its parent in its own '..' entry (SPEC.md 19.2), so
; the walk can go down with dsk_chdir and come back up with dsk_dotdot,
; carrying nothing between iterations but the volume's position.
;
; The loop is one rule: look at the directory we are standing in, and
;
;   a file      -> delete it            (dskw_dbody_n83)
;   a folder    -> step into it         (dsk_chdir)
;   nothing     -> step out and remove the folder we just emptied
;
; so the tree empties depth-first with no memory of where it has been. The
; folder we just left is re-found in the parent BY ITS FIRST CLUSTER
; (dskw_rt_byclus) rather than by a name we would have had to keep: the
; cluster is what we already hold, and it cannot be ambiguous the way a name
; that failed to convert to 8.3 could.
;
; Two things are deliberately kept from the empty-folder path. Each removal
; goes through dskw_rmbody_n83, which re-runs the emptiness scan - so if the
; scan below and the scan there ever disagreed, the answer is a refusal and
; not a lost subtree. And dskw_dbody_n83 still refuses a read-only, hidden
; or system file: a tree with one of those in it stops there, partially
; deleted, with FERR_PROT - the same thing any rm -r does when it meets a
; permission it does not have, and much better than silently removing files
; the user's other operating system marked.
;
; LFN fragments (attr exactly 0x0F) are the one species this handles that
; dskw_rmdir will not: they carry no cluster chain, so removing one is
; marking its slot 0xE5 and nothing else. Without that, no folder a host OS
; wrote a long name into could ever be deleted, which would have made this
; feature useless on exactly the disks it is for.
;
; DSKW_RT_MAX bounds the whole operation. A cross-linked or cyclic directory
; tree cannot be detected locally - the '..' link that walks you in a circle
; looks exactly like a legitimate one - so the guard is the answer, and it is
; generous enough that no real floppy can reach it.
; -----------------------------------------------------------------------------
DSKW_RT_MAX equ 4096            ; iterations: one per entry removed or level
                                ; crossed. A 1.44MB volume cannot legitimately
                                ; need this many; a cyclic '..' would spin
                                ; forever without it. **OUTSIDE THE BAND**: it
                                ; emits nothing, and `dskw_append`'s own chain
                                ; walk bounds itself with it too

%ifndef KD_BUILD                ; **DOS HAS NO RECURSIVE DELETE** (SPEC.md
                                ; 96.44.8): AH=3Ah removes an EMPTY directory
                                ; and refuses a populated one, which is
                                ; `dskw_rmdir` with AL=0 - the strict arm
                                ; `dos_k_rmdir` already takes. This pipeline is
                                ; the file manager's Trash verb, and its only
                                ; callers outside itself are `files.inc` and
                                ; `filecp.inc`, neither of which is in a
                                ; kerndos root
                                ; (dskw_rmtree itself is beside
                                ; dskw_delete_x, in dskw_wrap7's short reach:
                                ; kernel size pass 21)

%endif                          ; KD_BUILD - and `dskw_clok` below is NOT in the
                                ; band: `dskw_rmdir` asks it too (the header
                                ; below says ten places do)

; -----------------------------------------------------------------------------
; dskw_clok - is AX inside [2, dsk_maxclus], i.e. a cluster that could exist?
; in:  AX; out: CF=1 = no. Preserves AX and every other register.
;
; TEN places ask this and eight of them used to spell it out; it was rmtree's
; alone, which is what the old name said and what kept the other eight from
; finding it. NOT extended to dsk_next_clus_x's callers in disk.inc, and
; specifically not into dskw_alloc's `.try` loop, which runs it up to
; [dsk_maxclus] times: eleven microseconds a cluster is 440 ms on a
; nearly-full 20MB partition.
; -----------------------------------------------------------------------------
dskw_clok:
%ifdef OS88_FAT32
    cmp byte [dsk_fattype], 2   ; FAT32: AX:[dsk_ch], against a dword max
    jne .w16                    ; (SPEC.md 19.12.3)
    jmp dsk_f32_clok
.w16:
%endif
    cmp ax, 2
    jb .out                     ; CF = 1: below the first data cluster
    cmp [dsk_maxclus], ax       ; CF = 1 exactly when AX is past the last -
.out:                           ; the compare turned round, so the flag IS
    ret                         ; the answer and needs no stc/clc arms

%ifdef OS88_FAT32
; dskw_rawhi - [dsk_ch] = dskw_raw's first cluster's high word: FstClusHI on a
; FAT32 volume, 0 on any other (SPEC.md 19.12.6). Registers and flags kept
dskw_rawhi:
    pushf
    push ax
    xor ax, ax
    cmp byte [dsk_fattype], 2
    jne .s
    mov ax, [dskw_raw+DSK_R_CLHI]
    and ah, 0x0F
.s:
    mov [dsk_ch], ax
    pop ax
    popf
    ret
; dskw_rawsthi - ...and back: FstClusHI = [dsk_ch] on a FAT32 volume; on any
; other @20 is not this kernel's to touch. Registers and flags kept
dskw_rawsthi:
    pushf
    cmp byte [dsk_fattype], 2
    jne .s
    push word [dsk_ch]
    pop word [dskw_raw+DSK_R_CLHI]
.s:
    popf
    ret
; dskw_czlget - AX = the compression hint's U, low word, for the staged entry
; dskw_czknow judged: [dskw_czl] on FAT32 (19.12.6), @20 elsewhere. Flags kept
dskw_czlget:
    pushf
    mov ax, [dskw_raw+DSK_R_CZL]
    call dsk_is32
    jne .s
    mov ax, [dskw_czl]
.s:
    popf
    ret
; dskw_firstdx - DX:[dsk_vh] = [dskw_first], the sub-chain's head as
; dskw_setfat takes a link's value (its two sites in dskw_wabody, msp3).
; Every other register and the FLAGS kept
dskw_firstdx:
    mov dx, [dskw_first]
    push word [dskw_first+2]
    pop word [dsk_vh]
    ret
; dskw_offdiv - dskw_wabody's two: [dwr_off] / BX (the cluster's bytes) into
; [dskw_skh]:CX, and ZF = 1 when that is 0. clobbers: AX, DX, flags
dskw_offdiv:
    mov ax, [dwr_off]
    mov dx, [dwr_off+2]
    mov cx, bx
    call dskw_div32
    mov dx, cx
    or dx, [dskw_skh]
    ret
; dskw_div32 - DX:AX / CX in 32 bits, which a FAT32 file's cluster count needs
; (a 4GB file is 8M clusters of 512 bytes). out: AX = CX = the quotient's low
; word, [dskw_skh] its high, DX = the remainder. clobbers: flags
dskw_div32:
    push ax
    xchg ax, dx
    xor dx, dx
    div cx
    mov [dskw_skh], ax
    pop ax
    div cx
    mov cx, ax
    ret
; dskw_walk32 - AX:[dsk_ch] = the cluster [dskw_skh]:CX links on from AX:[dsk_ch]
; out: CF=1 = the chain ended or left [2, maxclus] first. clobbers: CX,
; [dskw_skh], flags (DX, SI, DI, BP kept: dsk_next_clus_x keeps them)
dskw_walk32:
    jcxz .hi
.step:
    call dsk_next_clus_x
    jc .r
    call dskw_clok
    jc .r
    loop .step
.hi:
    cmp word [dskw_skh], 0      ; CF = 0 when it is
    je .r
    dec word [dskw_skh]
    jmp short .step             ; CX = 0: 65,536 steps
.r:
    ret
%endif

%ifndef KD_BUILD                ; ...and the second band of the same pipeline

; -----------------------------------------------------------------------------
; dskw_rt_scan - the first entry of the CURRENT directory that is not '.',
;                '..' or free
; out: CF=0 with dskw_n83 = its 11 raw name bytes, [dskw_rt_attr] = its
;      attribute and [dskw_rt_clus] = its first cluster; CF=1 = the directory
;      holds nothing else (or could not be read - AX = FERR_IO then, and
;      [dskw_rt_ioerr] says which)
; clobbers: AX, CF
;
; Species rules are dskw_isempty's, because the two answers have to agree:
; anything that routine calls "occupied" this one has to be able to name.
; -----------------------------------------------------------------------------
%endif                          ; KD_BUILD - **`dskw_isempty` IS LIVE** and is
                                ; why the band stops here: `dskw_rmdir` calls
                                ; it to refuse a populated directory, which is
                                ; exactly what AH=3Ah is
; dskw_isempty's pop run is all that is left of it (its scan is written into
; dskw_rmbody_n83, kernel size pass 21): drvvol.inc's compressed-header reader
; shares this exact saved-register tail - ES, then dskw_find's SI, DX, CX, BX
dskw_isempty:                   ; STKBALANCE-OK: a pop tail, not a routine - entered only by drvvol.inc's `jmp dskw_isempty.out`, five deep
.out:
    pop es
    jmp dskw_find.psi

; -----------------------------------------------------------------------------
; dskw_wbody - the write pipeline (module-internal; dskw_write saves regs)
; in:  SI -> name; [dskw_seg]:[dskw_src] = the bytes,
;      [dskw_lenhi]:[dskw_len] = the 32-bit count
; out: CF + AX = FERR_*
;
; Steps, in the binding SPEC.md 18.4 order: gate, parse the name, size the
; job, find (or make room for) the directory entry, allocate + write the
; data clusters, flush the FAT, write the entry (THE commit), free the old
; chain, flush again, remount. Every failure before the commit rolls the
; FAT snapshot back off the disk, so a half-built chain never survives in
; RAM to be flushed by some later, unrelated write.
;
; There is no "the buffer must not wrap its segment" test any more, and there
; is nothing left for one to say: dskw_norm makes the source a segment RUN,
; which is the whole point of SPEC.md 18.4.1. What replaces it is the sector
; count's own ceiling, below.
; -----------------------------------------------------------------------------
%ifdef OS88_REDIR
; dskw_fsargs - a redirected transfer's buffer and count, as FSV_READ and
; FSV_WRITE both take them (SPEC.md 51.8's rule): DX:BX = [dskw_seg]:
; [dskw_src], DI:CX = [dskw_lenhi]:[dskw_len]. Clobbers exactly those four.
dskw_fsargs:
    mov bx, [dskw_src]
    mov dx, [dskw_seg]
    mov cx, [dskw_len]
    mov di, [dskw_lenhi]
    ret

; -----------------------------------------------------------------------------
; dskw_fsop - run one FSV_* write verb and reconcile (module internal)
; in:  BP = the verb, plus whatever that verb's own arguments are
; out: CF and AX exactly as the FAT body it replaced would have answered
; clobbers: BP, and whatever the verb clobbers
;
; The tail all six write bodies share on a redirected volume (SPEC.md 62.9),
; and sharing it is the point rather than a saving: dskw_sync_x is what marks
; every Disk window showing this folder (SPEC.md 22.8) and rebuilds the global
; snapshot, and it has to run after a SUCCESSFUL write of any kind. Six copies
; of that would be six chances to forget one, which is precisely how a
; coherence rule decays - and the FAT side already learned it, which is why
; dskw_sync has one caller per operation and not one per code path.
;
; THE PROTECTION MASK IS THE DRIVER'S HERE, and that is a real difference
; worth stating. DSKW_PROT is a test on the raw FAT attribute byte out of a
; directory entry, and a redirected volume has neither. A driver that wants
; a file to be undeletable refuses FSV_DELETE; the kernel cannot do it for it.
; -----------------------------------------------------------------------------
dskw_fsop:
    call drv_fs_call
    jc .out                     ; AX = the driver's FERR_*, passed through
    call dskw_sync_x            ; the folder changed (SPEC.md 22.8/18.4)
    clc                         ; ...and dskw_sync does not propagate CF
.out:
    ret

; -----------------------------------------------------------------------------
; dskw_fsstat - FSV_STAT for a body that is about to READ: a name to a handle,
;               refusing what is not a file (SPEC.md 62.9.1)
; in:  SI -> the NUL 8.3 name, in KERNEL_SEG
; out: CF=0, AX = the handle, DX:CX = the size, BL = the attribute byte; or
;      CF=1 with AX = the driver's FERR_*, or FERR_PROT for a folder or a
;      volume label (BL & 18h) - the 0x18 test every FAT read path makes
; clobbers: BP and the outputs. dskw_rbody and dskw_read_at_x each spelled
;           this out (size pass 10, -10)
; -----------------------------------------------------------------------------
dskw_fsstat:
    mov bp, FSV_STAT
    call drv_fs_call
    jc .out
    test bl, 0x18               ; (CF = 0 from the `jc`, and `test` keeps it)
    jz .out
    mov ax, FERR_PROT
    stc
.out:
    ret
%endif                          ; OS88_REDIR: dskw_fsargs, dskw_fsop and
                                ; dskw_fsstat have no caller without it
dskw_wbody:
    call dskw_mounted           ; returns only when there is a volume
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3: the write's
    jne .fatw
    call dskw_norm              ; the source becomes seg:0..15 + a run, so the
                                ; driver is handed a normalised (seg, offset)
                                ; exactly as a read is
    call dskw_fpgb              ; ...and arm the widget as the FAT arm below
                                ; does (DX:CX = the job in BYTES, SPEC.md
                                ; 12.8.1): the driver steps it from inside
                                ; FSV_WRITE through OSAPI_FS_PROG, and without
                                ; this that report has nothing to report into.
                                ; dskw_write_x ends it either way
    call dskw_fsargs            ; DX:BX = the bytes, DI:CX = how many
    mov bp, FSV_WRITE
    jmp dskw_fsop
%endif                          ; OS88_REDIR
.fatw:
    call dskw_gate83            ; SI -> the 11-byte raw name field
    call dskw_norm              ; the source becomes seg:0..15 + a segment run

    ; --- size the job: sectors, and the length of a partial final one -----
    call dskw_size32            ; [dskw_rem] / [dskw_tail]
    jnc .sized
.big:                           ; (dskw_rbody's refusal too)
    mov al, FERR_BIG            ; >= 32MB: no volume this kernel mounts can
    SKIPF2                      ; hold it, and the count would wrap. SKIPF2
.prot:                          ; steps over .prot's `mov al` (pass 17, -2):
    mov al, FERR_PROT           ; (dskw_nbody, dskw_wabody and
    cbw                         ; dskw_rmbody_n83 answer here too) read-only,
    stc                         ; hidden, system, label or dir. cbw: AH = 0
    ret
.sized:

    ; --- the directory entry: replace an existing one, or take a slot -----
    call dskw_find              ; CF=0 found; CF=1 AX = NOENT / IO
    jnc .replace
    cmp ax, FERR_NOENT          ; a read error mid-scan is reported as is:
    jne .out                    ; FERR_IO is CF = 1 out of this compare (2 <
                                ; 4), and `jne` keeps it (kernel size pass
                                ; 20, -2, as dskw_mkbody's does)
    call dskw_dirgrow           ; the slot dskw_find spotted, or the folder
    jc .out                     ; grown for one (BR-60) - or the refusal
    xor ax, ax                  ; (AX is dead: dskw_wdata's own output)
    mov [dskw_oldclus], ax      ; no old chain...
%ifdef OS88_FAT32
    mov [dskw_oldclus+2], ax
%endif
    inc ax
    mov [dskw_new], al          ; ...and the slot dskw_find already spotted
    jmp short .data
.replace:
    mov byte [dskw_new], 0      ; dskw_find left the entry's 32 raw bytes in
                                ; dskw_raw two instructions ago (SPEC.md
                                ; 18.4.3), so this path re-read the sector it
                                ; had just been handed - a whole revolution
%ifdef DSKW_SYSW
    call dskw_pmask             ; AL = what may not be replaced here, and
%else                           ; ZF = 0 if the entry carries any of it
    test byte [dskw_raw+DSK_R_ATTR], DSKW_PROT  ; (no system writer: AL is
%endif                          ; dead on both arms below)
    jnz .prot                   ; FERR_PROT, written beside .big above
.keep:
    RAW_CLU_LD ax
    CLU_ST dskw_oldclus         ; freed only after the commit, below

    ; --- 1. allocate the new chain and write its data ---------------------
    ; The old chain stays allocated throughout, so the two are disjoint and
    ; a crash here costs nothing. The price is that a replace briefly needs
    ; room for both copies (SPEC.md 18.4).
.data:
    call dskw_fpgb              ; arm the progress widget HERE and not up at
                                ; .sized, though the count is known there:
                                ; (DX:CX = the job in BYTES, SPEC.md 12.8.1)
                                ; dskw_find's directory scan sits between the
                                ; two and its sectors are not part of the job
                                ; the bar is measuring (SPEC.md 12.8).
                                ; dskw_write_x ends it, whichever way this
                                ; body returns
    call dskw_wdata
    jc .rollback

    ; --- 2. flush the FAT: the new chain is now durable -------------------
    call dskw_flush_x
    jc .rollback

    ; --- 3. the commit: one directory-sector write ------------------------
    call dskw_commit            ; past here the file IS the new bytes, and
                                ; rolling back is no longer an option
    ; --- 4. release the replaced chain and flush again --------------------
    jnc dskw_relold             ; (one jcc where it reaches - kern_small, -2:
.out:                           ; kernel size pass 21 - and nasm's own
.rbret:                         ; `jc $+5 / jmp near` on kern_big, as was).
    ret                         ; dskw_wdata's nothing-to-write exit (pass
                                ; 16) is this `ret` too, in its short reach
                                ; (kernel size pass 23, -1)
.rollback:                      ; the half-built chain FREED and flushed,
    jmp dskw_wabody.rbfree      ; as an append's is (SPEC.md 18.4, Rollback)

dskw_wdata:
; -----------------------------------------------------------------------------
; dskw_wdata - allocate the chain and write the bytes into it
; in:  [dskw_rem] = sectors, [dskw_tail] = bytes in a partial final sector,
;      [dskw_seg]:[dskw_src] = the source, normalised by dskw_norm
; out: CF=0 with [dskw_first] = the chain's head (0 for an empty file), or
;      CF=1 with AX = FERR_*
; clobbers: AX (the output), CF - and SI, DI, ES, BP like every module-
;           internal body: dskw_wrp banked them, so nothing here does. A
;           caller holding a flag in SI across this call loses it, which is
;           how dskw_wabody's first version stopped moving the size
;
; The source advances BY SEGMENT (SPEC.md 18.4.1), which is what makes the
; offset horizon unreachable, so a 100KB file is one dskw_write.
;
; **Data goes out in RUNS THAT CROSS CLUSTERS.** The loop allocates, links and
; addresses one cluster at a time, but it does not write one at a time: each
; cluster's whole sectors are appended to a pending run, and the run is spent
; only when the next cluster is not contiguous with it, when it reaches
; dskw_runmax's cap, or when the file ends. dskw_alloc rovers forward, so on
; a volume with room the clusters of a new file ARE contiguous and the whole
; chunk is one transfer.
;
; That used to be one disk_write per sector, on the reasoning that dsk_xfer
; looped int 13h anyway - true for a floppy, and false since a driver-backed
; volume started handing the count to DSV_BLK in one call (SPEC.md 18.7),
; where a run is one IDE command instead of N.
;
; Three things keep it honest. The run is flushed BEFORE the partial final
; sector, because those bytes come after it and because flushing is what
; advances [dskw_wseg] to where the tail's source is. A sector the 8237
; cannot carry still goes alone through the stage (.stg, and SPEC.md 18.4.2.1
; is why that sentence only became true there), and dskw_runmax is only
; ever asked with no run pending, so that path can never orphan one. And
; every failure exit leaves the run unspent, which is exactly right: a
; half-built chain is rolled back by dskw_refat and nothing that was not
; written needs unwriting.
; -----------------------------------------------------------------------------
    xor ax, ax                  ; AX is this routine's OUTPUT and never its
    mov [dskw_first], ax        ; input - the contract above says so - so the
    mov [dskw_prev], ax         ; four stores are the accumulator's: 15 bytes
%ifdef OS88_FAT32
    mov [dskw_first+2], ax      ; (both dwords on kern_mega)
    mov [dskw_prev+2], ax
%endif
    mov [dskw_rlen], ax         ; against 23, and no data run is pending
    inc ax
    mov [dskw_fop], al          ; the direction, set ONCE for the body rather
                                ; than three bytes ahead of every flush
    mov ax, [dskw_seg]
    mov [dskw_wseg], ax         ; the ADVANCING source segment
%ifdef KERN_MEGA
    mov ax, [dskw_src]          ; ...and byte 0's OFFSET, banked: above 1MB
    mov [dskw_czsrc], ax        ; the run moves [dskw_src] itself, so the
%endif                          ; stamp reads the header from here (14.27)
    cmp word [dskw_rem], 0
    je dskw_wbody.rbret         ; nothing to write: CF = 0, out of the compare
.go:
    mov bp, .clus               ; dskw_xclus's continuation: where it goes
                                ; for the next cluster (see dskw_rdata)
.clus:
    call dskw_alloc             ; AX = a cluster, already marked EOC
    jnc .haveclus
    inc ax                      ; 0xFFFF -> 0: an I/O failure wearing the
    jz .ioerr                   ; allocator's refusal, and 'Disk full' is the
    jmp dskw_mkbody.nospace     ; one thing it certainly is not
.haveclus:
%ifdef OS88_FAT32
    mov [dskw_cur], ax          ; CLU_STV dskw_cur - DX:[dsk_vh] = this one,
    mov dx, ax                  ; the link's value - and CLU_TST dskw_first
    mov ax, [dsk_ch]            ; as one: AX carries the high word, then the
    mov [dskw_cur+2], ax        ; head's two words OR'd, then DX back
    mov [dsk_vh], ax            ; (kern_mega size pass 3, -5)
    mov ax, [dskw_first]
    or ax, [dskw_first+2]
    mov ax, dx
%else
    CLU_STV dskw_cur            ; DX:[dsk_vh] = this one, the link's value
    CLU_TST dskw_first
%endif
    jne .link
    CLU_STX dskw_first          ; the chain's head (.lba reloads AX)
    jmp short .lba
.link:
    CLU_LD dskw_prev
    call dskw_setfat            ; prev -> this one
    jc .ioerr                   ; a link that never landed leaves a chain that
                                ; stops short of its own data
.lba:
    CLU_CP dskw_prev, dskw_cur
    jmp dskw_xclus              ; the take, the run and the tail: dskw_rdata's
                                ; own body, which is this one's
.ioerr:
    jmp dskw_ioerr              ; AX = FERR_IO / FERR_WPROT, CF = 1

; -----------------------------------------------------------------------------
; dskw_runadd - append CX whole sectors at [dskw_clba] to the pending run
; in:  CX = sectors, [dskw_clba] = the first of them, [dskw_fop] = direction
; out: CF=1 = I/O error, AX = FERR_*.  CF=0 with CX=0 = all of them are in the
;      run.  CF=0 with CX != 0 = dskw_runmax answered 0, so not even one
;      sector fits this DMA page: the caller stages that one and calls again
;      (SPEC.md 18.4.2.1 - and NEITHER CALLER DID until it, because a shared
;      `jmp .ioerr` trampoline sat where the third answer fell through)
; clobbers: AX, CX (an output), flags
;
; THE RUN ARITHMETIC, ONCE. dskw_wdata and dskw_rdata carried a copy each and
; they were identical to the instruction bar the flush they called - which is
; the same thing [dskw_fop] and dskw_flushrun were introduced to stop (SPEC.md
; 18.4.2): only the flush had been unified, and the arithmetic around it was
; still two copies free to drift.
;
; The entry `jcxz` is the callers' own `or cx,cx / jz .tail`, moved in. It
; matters: a take that is nothing but a partial sector arrives here with CX=0
; and a run possibly pending, and going round the loop with CX=0 would flush
; that run one boundary early.
; -----------------------------------------------------------------------------
dskw_runadd:
    jcxz .done
.sect:
    cmp word [dskw_rlen], 0
    je .newrun
%ifdef OS88_BIGVOL
    push dx                     ; does this sector continue the pending run?
    mov ax, [dskw_clba]         ; In 32 bits (SPEC.md 18.7.5): cursor - run
    sub ax, [dskw_rlba]         ; start == run length, which is a word - so
    mov dx, [dskw_clba+2]       ; the high half of the difference is 0 and
    sbb dx, [dskw_rlba+2]       ; its low half is the length. DX is the
    sub ax, [dskw_rlen]         ; caller's (`mov` leaves the borrow alone)
    or ax, dx
    pop dx
%else
    mov ax, [dskw_rlba]         ; does this sector continue the pending run?
    add ax, [dskw_rlen]
    cmp ax, [dskw_clba]
%endif
    jnz .breakrun
    mov ax, [dskw_rcap]         ; ...and is there room left in it?
    cmp ax, [dskw_rlen]
    ja .append
.breakrun:
    call dskw_flushrun          ; no: spend it and start again here
    jc .out
    jmp short .sect
.newrun:
%ifdef KERN_MEGA
    call dskw_runmax            ; kern_mega keeps the routine: its ABOVE-1MB
%else                           ; arm puts the entry's jcxz out of reach
    ; --- dskw_runmax, written at its one call (kernel size pass 17, -4) -----
    push cx
    mov ax, [dskw_wseg]
    mov cl, 4
    shl ax, cl
    add ax, [dskw_src]          ; AX = the offset within the DMA page
    neg ax                      ; ...so this is the bytes left in it, with 0
    cmc                         ; meaning a whole page rather than none:
    rcr ax, 1                   ; dsk_runcap's 17-bit negation, CF being the
    mov cl, 8                   ; 65,536s bit, so AX = whole sectors left in
    shr ax, cl                  ; the page, 0..128
    cmp al, 128                 ; ...and 128 only from a page-aligned base,
    jb .rmout                   ; which the 127 bound below takes one off
    dec ax
.rmout:
    pop cx
%endif
                                ; AX = the cap, from the CURRENT wseg:src -
    or ax, ax                   ; which is where this run's first byte is
    jz .out                     ; not even one sector fits its DMA page, and
                                ; `or` clears CF: CX != 0 is the answer
    mov [dskw_rcap], ax
    mov ax, [dskw_clba]
    mov [dskw_rlba], ax         ; ([dskw_rlen] is already 0)
%ifdef OS88_BIGVOL
    mov ax, [dskw_clba+2]
    mov [dskw_rlba+2], ax
%endif
.append:
    mov ax, [dskw_rcap]
    sub ax, [dskw_rlen]         ; room in the run...
    cmp ax, cx
    jbe .grow
    mov ax, cx                  ; ...and what is left of this cluster's take
.grow:
    add [dskw_rlen], ax
    add [dskw_clba], ax
%ifdef OS88_BIGVOL
    adc word [dskw_clba+2], 0
%endif
    sub cx, ax
    jnz .sect
.done:
    clc
.out:
    ret

; -----------------------------------------------------------------------------
; dskw_flushrun - spend the pending data run (module-internal)
; in:  [dskw_rlba]/[dskw_rlen], the source at [dskw_wseg]:[dskw_src]
; out: CF=0 and [dskw_rlen] = 0, [dskw_wseg] advanced past it; CF=1 = I/O
; clobbers: flags
;
; A no-op with nothing pending, which is what lets every path out of the
; cluster loop call it without asking.
;
; [dskw_fop] is set ONCE at the top of dskw_wdata / dskw_rdata now rather than
; three bytes ahead of each flush. That is a weaker invariant than it was:
; it holds because this routine has exactly two callers' worth of call sites
; and nothing in either body's call tree re-enters the other (dsk_rah_fill
; and the FAT window both go through disk_read, not through here).
; -----------------------------------------------------------------------------
dskw_flushrun:
    call kentc_bp
    push es
    mov cx, [dskw_rlen]
    jcxz .out
%ifdef KERN_MEGA
    call dskw_wsel              ; (before AX is the LBA: dsk_armp keeps ES)
    mov es, ax
%else
    mov es, [dskw_wseg]
%endif
%ifdef OS88_BIGVOL
    mov bx, dskw_rlba           ; AX = the run's LBA and its high word armed
    call dsk_armp               ; for the transfer that is next (18.7.5)
%else
    mov ax, [dskw_rlba]
%endif
    mov bx, [dskw_src]
    cmp byte [dskw_fop], 0      ; in: AX=LBA, CX=count, ES:BX
    je .rd
    call disk_write_x
    jmp short .did
.rd:
    call disk_read_x
.did:
    jc .pop                     ; CF = 1 is the answer, as it arrives
    xor ax, ax
    xchg ax, [dskw_rlen]        ; read the run and clear it in one (-3)
%ifdef KERN_MEGA
    cmp byte [dskw_hi], 0       ; above 1MB the OFFSET moves, a run's worth
    je .seg                     ; (127 sectors at most: 65,024 bytes)
    xchg ah, al                 ; (AH = 0: a run is 127 sectors at most)
    shl ax, 1
    add [dskw_src], ax
    jnc .out                    ; ...and a run that ENDED the window steps
    call dskw_hicarry           ; the selector a whole 64KB on (CF: none,
    jmp short .pop              ; and the answer)
.seg:
%endif
    mov cl, 5
    shl ax, cl                  ; sectors -> paragraphs, 32 each
    add [dskw_wseg], ax
.out:
    clc                         ; the answer first, then ONE pop ladder: a
.pop:                           ; `pop` writes no flag
    jmp kretc_es

; -----------------------------------------------------------------------------
; dskw_clba_inc - the data walk's cursor, one sector on, in 32 bits
; out: nothing (every register preserved; flags clobbered)
; DSKW_CLBA_INC is the call, or the plain `inc` it always was on kern_small
; -----------------------------------------------------------------------------
%ifdef OS88_BIGVOL
dskw_clba_inc:
    add word [dskw_clba], 1
    adc word [dskw_clba+2], 0
    ret

; dskw_clba_set - [dskw_clba] = AX:[dsk_c2hi], dsk_clus2lba_x's whole answer.
; Every register and the flags preserved. DSKW_CLBA_SET is the call, or the
; plain word store on kern_small
dskw_clba_set:
    mov [dskw_clba], ax
    push word [dsk_c2hi]
    pop word [dskw_clba+2]
    ret
%endif

; -----------------------------------------------------------------------------
; dskw_last_p - is the current take the file's last, with a partial sector?
; in:  [dskw_take], [dskw_rem], [dskw_tail]
; out: ZF=1 if this take ends the file AND the last sector is partial
; clobbers: AX, flags. Both callers (dskw_xclus's take, whose AX nothing reads, and
;           dskw_xclus.tail, which reloads it) had nothing in AX to keep, so
;           the bank went: -2, and 25 cycles off each of its two calls a
;           cluster (size pass 10). Nor does either read CF: the take's
;           dskw_runadd writes it before it reads it (its `cmp` or its
;           `.done: clc`), and .tail's .advance `sub` - so the answer is
;           the `jne`'s own ZF = 0 or the `sbb`'s, with no `or`/`cmp ax, ax`
;           to set it again and a `ret` fewer (kernel size pass 23, -6)
; -----------------------------------------------------------------------------
dskw_last_p:
    mov ax, [dskw_take]
    cmp ax, [dskw_rem]
    jne .no                     ; more clusters follow: every sector is full
    cmp word [dskw_tail], 1     ; CF = a whole last sector (no tail)...
    sbb ax, ax                  ; ...AX = -1, ZF = 0 then; 0 and ZF = 1 for
.no:                            ; a partial one
    ret

; -----------------------------------------------------------------------------
; dskw_rbody - the read pipeline (module-internal; dskw_read saves regs)
; in:  SI -> name; [dskw_seg]:[dskw_src] = destination,
;      [dskw_caphi]:[dskw_cap] = its 32-bit capacity
; out: CF=0 with DX:AX = bytes read, or CF=1 with AX = FERR_*
;
; The mirror of the write loop, minus allocation: walk the chain the entry
; names, read whole sectors straight into the caller's buffer, and stage
; the file's partial final sector through dsk_secbuf so the copy out stops
; exactly at EOF. Any link outside [2, dsk_maxclus] while bytes remain is
; corruption, reported as FERR_IO (the read path's own verdict, SPEC.md 18).
;
; The size compare is 32-bit against the caller's capacity and happens
; BEFORE any data I/O, so FERR_BIG always leaves the destination untouched.
; A size field whose sector count would not fit 16 bits (>= 32MB) is past
; what this path can count ([dskw_rem] is 16 bits; kern_big mounts bigger
; volumes, SPEC.md 18.7.5, but no caller's buffer holds such a file) and is
; refused as FERR_IO up front: a wrapped count could otherwise make the
; chain walk STOP EARLY and report success over a hostile entry (SPEC.md 18
; - every byte off the disk is hostile input).
; -----------------------------------------------------------------------------
dskw_rbody:
    call dskw_mounted           ; returns only when there is a volume
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3
    jne .fatname
    jmp .fsread                 ; a REDIRECTED volume (SPEC.md 62.9): there is
                                ; no chain to walk and no entry to walk it from
%endif
.fatname:
    call dskw_gate83
    call dskw_norm              ; the destination becomes seg:0..15 + a run
    call dskw_find
    jc .out                     ; AX = FERR_NOENT / FERR_IO already
    test byte [dskw_raw+DSK_R_ATTR], 0x18
    jz .isfile
    jmp dskw_wbody.prot         ; a volume label or a subdirectory: FERR_PROT
%ifdef KERN_MEGA
.out:                           ; kern_mega: a ret of its own, in a short
    ret                         ; jump's reach of the find above and of .fits'
                                ; empty file below, where dskw_runadd's was a
                                ; near jump's and .empty another (kern_mega
                                ; size pass 3, -5; the other kernels' body is
                                ; shorter, and both jumps short already)
%else
.out equ dskw_runadd.out   ; its neighbour's ret (kernel size pass 16)
%endif
.isfile:
    call dskw_czknow                ; **AND IF THE DIRECTORY DID NOT SAY, ASK
                                    ; THE FILE** (SPEC.md 20.14.6). The hint is
                                    ; a CACHE and a foreign tool drops it: a
                                    ; file copied in by DOS reached the
                                    ; application packed. A file that HAS one
                                    ; is never sniffed, so our own disks pay a
                                    ; compare and no I/O at all - and the
                                    ; compare's FLAGS are the verdict `.sizes`
                                    ; branches on below, every instruction
                                    ; between being a `mov`
    ; --- ONE PLACEMENT FOR BOTH KINDS OF FILE (SPEC.md 20.14.2) -------------
    ; A compressed file's packed bytes are read HIGH in the caller's buffer,
    ; R = U - P above its base, and expanded downwards onto themselves - no
    ; second claim and no scratch, exactly as the package loader does it
    ; (SPEC.md 20.13). A plain file is the SAME arithmetic with U = P: R is 0
    ; and the read lands where it always did. There is no margin in R any
    ; more - the stream's own raw tail is what makes U - P exactly enough
    ; (SPEC.md 20.13.7) - so the whole capacity question is U against the
    ; caller's capacity, once, BEFORE any data I/O; FERR_BIG still leaves the
    ; destination untouched, and a buffer of exactly U is enough for either
    ; format. The sliding window that used to serve that case, and the rule
    ; refusing to write an LZ4 file that would land in it, went with the
    ; margin.
    ;
    ; **ALL OF IT IS 32-BIT**, because the file this whole feature is for is
    ; BEVERLY.MOD at 116,085 bytes: 42,169 compressed, 36.3%, 145 sectors of a
    ; floppy. `R` is a byte offset that can be tens of KB, so it goes into the
    ; SEGMENT and never into [dskw_src], which is how the destination reaches
    ; past 64KB without any of this arithmetic being able to wrap (SPEC.md
    ; 18.4.1's idiom, one layer up); its low nibble lives in [dskw_src], which
    ; every consumer already reads - dskw_rdata writes to seg:src and
    ; dskw_czexp finds the 'CZ' header at it.
    mov ax, [dskw_raw+DSK_R_SIZE]       ; P: what the file OCCUPIES, and what
    mov dx, [dskw_raw+DSK_R_SIZE+2]     ; gets READ, compressed or not
    mov [dskw_len], ax
    mov [dskw_lenhi], dx
    mov bx, ax
    ja .sizes                           ; dskw_czknow's verdict, still in the
                                        ; flags: a plain file becomes what it is.
                                        ; P PAST 64KB IS FINE: the decoder's
                                        ; source crosses too (SPEC.md
                                        ; 20.14.5.1), and the hint's U being
                                        ; bigger than P is checked below
%ifdef OS88_FAT32
    call dskw_czlget                    ; (FAT32: dskw_czhdr's [dskw_czl])
%else
    mov ax, [dskw_raw+DSK_R_CZL]        ; U, 24 bits out of the hint. A hint
%endif
    mov dl, [dskw_raw+DSK_R_CZH]        ; no bigger than the file it describes
    mov dh, 0                           ; has drifted from it, and it is caught
    mov [dskw_uz], ax                   ; below: R = U - P BORROWS, and a
    mov [dskw_uzhi], dx                 ; borrowed R is past the megabyte
%ifdef KERN_MEGA
    call dskw_subsrc                    ; (a selector at a paragraph offset)
%endif
    cmp word [dskw_src], 0
    jne .czjae                          ; a compressed file expands into a
                                        ; (CF=0 out of a compare with 0, so
                                        ; the `jae .czbad` below takes it:
                                        ; .czbad is out of a byte's reach)
                                        ; PARAGRAPH-ALIGNED buffer: lz_decomp_x
                                        ; wants DI = 0 (SPEC.md 20.13.3), the
                                        ; SDK says so, and R's own low nibble
                                        ; is about to share this word - so an
                                        ; offset here could not be told from
                                        ; it later, and is refused now
.sizes:                                 ; DX:AX = U, BX = P's low word
    cmp dx, [dskw_caphi]                ; U against the caller's 32-bit
    jb .fits                            ; capacity, BEFORE any data I/O
    ja .toobig
    cmp ax, [dskw_cap]
    jbe .fits
.toobig:                        ; too big for the buffer: nothing is written
%ifdef OS88_SHORTCUTS
    cmp byte [dskw_trunc], 0    ; ...UNLESS the caller asked for the file's
    je .big                     ; first bytes and no more - mod_need's
    cmp ax, bx                  ; settings core (SPEC.md 2.8.7) - and the
    jne .big                    ; file is PLAIN (U = P): a packed stream's
    mov ax, [dskw_cap]          ; prefix decodes to nothing. P becomes the
    xor dx, dx                  ; capacity, so the chain walk stops there and
    mov bx, ax                  ; the answer is what arrived. Its high word is
                                ; 0: mod_need alone sets the flag, and hands
                                ; every read DX = 0 (vsp1 m-ctrl2, -2)
    mov [dskw_len], ax
    mov [dskw_lenhi], dx
    jmp .fits
.big:
%endif
%ifdef KERN_MEGA
.czkb:                          ; (the huge read's refusals, 14.171)
%endif
    cmp dx, 0x3FF               ; 64MB or more SATURATES at 0xFFFF KB, which
    jb .kb                      ; no claim meets: the shift below would drop
    mov dx, 0xFFFF              ; U's top bits and the inc would wrap, and a
    jmp short .kbsaid           ; small wrong figure is a retry that lies
.kb:
    mov cl, 10                  ; ...and DX = the KB it WOULD take, rounded
    shr ax, cl                  ; up (SPEC.md 20.14.6.3). U is in hand here
    mov cl, 6                   ; and nowhere a caller can reach: a HINTLESS
    shl dx, cl                  ; compressed file was sized by FIND at what
    or dx, ax                   ; it OCCUPIES, and only this read's sniff
    inc dx                      ; knows what it becomes. One over on an
.kbsaid:
    jmp dskw_wbody.big          ; exact multiple, which a claim in KB does
                                ; not mind; CX is dskw_read_x's to restore
.fits:
    mov cx, ax
    or cx, dx
%ifdef KERN_MEGA
    jz .out                     ; a 0-byte file: no chain to walk, and DX:AX
%else
    jz .empty
%endif
                                ; is already the 0 to answer with
    sub ax, bx                  ; R = U - P: where the packed bytes go so that
    sbb dx, [dskw_lenhi]        ; the writer can never overtake the reader
                                ; (SPEC.md 20.14.2) - and 0 for a plain file
    cmp dx, 0x10
.czjae:
    jae .czbad                  ; R past a megabyte, which is what a hint
                                ; smaller than its file comes out as, and not
                                ; an address in this machine either way - the
                                ; shift below is the one thing here that could
                                ; lose it
    mov cx, [dskw_seg]          ; where the expansion LANDS, banked before R
    mov [dskw_czseg], cx        ; goes into [dskw_seg]
%ifdef KERN_MEGA
    cmp byte [dskw_hi], 0       ; ON THE SELECTOR ARM the buffer is one
    je .czlo                    ; selector of at most 64KB: R is an OFFSET in
    or dx, dx                   ; it and the packed bytes land there; a
    jnz .czfb                   ; stream that would cross the window goes
    or ax, ax                   ; to the segment arm below 1MB and is refused
    jz .czhpl                   ; above it. R = 0 is a PLAIN file, whose
    cmp word [dskw_uzhi], 0     ; [dskw_uz] was never written and whose size
    jne .czfb                   ; the capacity bounds
    jmp short .czhip
.czhpl:                         ; A PLAIN file must fit the window from the
    mov cx, [dskw_src]          ; offset too: the selector arm walks the
    add cx, [dskw_len]          ; OFFSET, which would wrap onto the bytes
    adc ax, [dskw_lenhi]        ; already read (KERN-MEGA-MEMORY-PLAN MC7.4).
    sub cx, 1                   ; Its END, in 32 bits (AX:CX, AX and DX being
    sbb ax, 0                   ; 0 here), may be 65,536 itself: a whole 64KB
    jz .czhip                   ; file into a 64KB claim, whose low word is 0
    xor ax, ax                  ; - refused as a misfit until KERN-MEGA-MEMORY-
    jmp short .czfb             ; PLAN 8.6, and the claim being above 1MB,
                                ; dskw_tolo then refused the read FERR_IO. So
                                ; the END LESS ONE is in the window (U is not
                                ; 0 here: .fits took the empty file), and
                                ; both ways on leave AX = DX = 0, R
.czhip:
    add [dskw_src], ax          ; R on from the caller's offset (0 for a
    mov ax, [dskw_src]          ; packed file, checked above) - and banked,
    mov [dskw_czsrc], ax        ; for dskw_czexp to find them by after the
    jmp .czsized                ; read has moved [dskw_src] past them
.czfb:
    call dskw_tolo              ; a conventional claim decodes as it always
    jnc .czfbl                  ; did, by paragraph - its registers loaded
    mov cx, ax                  ; through scratch selectors (KERN-MEGA-MEMORY-
    or cx, dx                   ; PLAN MC7.4). ABOVE 1MB A PLAIN FILE (R = 0)
    jz .czhip                   ; past the window is read by the selector
                                ; arm's own walk, a window on at each carry
    ; --- AND A PACKED ONE IS THE HUGE READ (MEGA-HUGE-PLAN F4, KERN-MEGA-PLAN
    ; 14.171). It was refused here: the decoder walked its output by base
    ; arithmetic, which past a bridge's cut is another program's memory. Now
    ; the destination is WALKED first - every 64KB of X a window of the claim,
    ; each 64KB but the last, and the cut, if any, on that grid (FERR_PROT
    ; off it, FERR_BIG for a claim shorter than U) - the packed bytes are read
    ; at R as before, and dskw_czexp decodes through mega_hz*'s map. A stream
    ; that itself straddles the cut gets THE SEAM, 64KB claimed here, before
    ; any data I/O, so a refusal still leaves the destination untouched
    mov [dskw_czsrc], ax        ; R's low word: where the packed bytes start
    mov cx, dx                  ; in their window, and (& 7FFFh) the input's
    shl ax, 1                   ; offset in its 32KB view (AX is spent:
    rcl cx, 1                   ; dskw_hzwalk does not read it)
    mov [ss:mega_hzxs], cx      ; R >> 15: that view, which the walk halves
    call dskw_hzwalk            ; for the window to bank in [dskw_seg]
    jc .czhrf
    mov cx, [ss:mega_hzcut]
    shr cx, 1                   ; the cut's window, 0 none
    jz .czhrd
    cmp dx, cx
    jae .czhrd                  ; R at or past it: the stream is one piece's
    call dskw_hzseam            ; ...and before it, as U is past it: a seam
    jc .czhbig
.czhrd:
    mov ax, [dskw_czsrc]
    mov [dskw_src], ax          ; the packed bytes' place in [dskw_seg]
    jmp .czsized
.czhrf:
    cmp al, FERR_PROT
    jne .czhb
    jmp dskw_wbody.prot         ; the cut off the 64KB grid
.czhbig:
    stc                         ; no 64KB for the seam: FERR_BIG, DX = U's
.czhb:                          ; KB and the seam's 64 more (CF = 1); the
    mov ax, [dskw_uz]           ; claim short of U: U's alone (CF = 0, out
    mov dx, [dskw_uzhi]         ; of `cmp al, FERR_PROT` with AL = FERR_BIG).
    adc dx, 0                   ; The KB as .toobig says it, past its
    jmp .czkb                   ; SHORTCUTS test, which is a plain read's
.czfbl:                         ; (dskw_hicarry - the write's since MC7):
                                ; it was refused FERR_IO, so no file over
                                ; 64KB reached an OSAPI_MEM_HUGE claim in the
                                ; pool (MEGA-HUGE-PLAN F7, Frotz's story)
    mov cx, [dskw_seg]
    mov [dskw_czseg], cx
.czlo:                          ; kern_mega: the expansion LANDS at an exact
    mov bx, [dskw_src]          ; paragraph (lz wants DI = 0), which may be
    mov cl, 4                   ; off the grid - so it is banked as the real
    shr bx, cl                  ; paragraph, and dskw_czexp asks for a
    add [dskw_czseg], bx        ; selector for it (BX, P's low word, is spent:
%endif                          ; `sub ax, bx` was its last read)
    add ax, [dskw_src]          ; R's low nibble is the OFFSET - and a plain
    mov [dskw_src], ax          ; read's own 0..15 survives, R being 0
%ifdef KERN_MEGA
    and word [dskw_src], 127    ; (0..127 on kern_mega: granules, as above;
                                ; CL = 4 from .czlo, the one way here)
%else
    and word [dskw_src], 15     ; there...
    mov cl, 4
%endif
    shr ax, cl                  ; ...and the rest is paragraphs, the high
    shl dl, cl                  ; word carrying what does not fit: DX is
    or ah, dl                   ; under 10h (.czjae), four bits on top
%ifdef KERN_MEGA
    and al, 0xF8
%endif
    add [dskw_seg], ax
%ifdef KERN_MEGA
.czsized:
%endif
    call dskw_size32            ; [dskw_rem] / [dskw_tail], off [dskw_len]
    jc .czbad                   ; >= 32MB: impossible on this media, so the
                                ; entry is hostile rather than merely large
    call dskw_fpgb              ; the widget's scale, in BYTES (SPEC.md
                                ; 12.8.1) - a 116KB module is a minute of
                                ; frozen screen; dskw_read_x ends it
%ifdef OS88_REDIR
    cmp byte [dsk_vkind], DVK_FILE
    je .fsdata                  ; **THE ONE THING THE TRANSPORT DECIDES**
%endif                          ; (SPEC.md 20.14.6): who moves the bytes.
    RAW_CLU_LD ax                   ; Everything either side of this - the
    CLU_ST dskw_cur                 ; capacity refusal, the compressed
    call dskw_rdata             ; walk the chain into the caller's buffer
.read_done:
    jc .ret                     ; (a `ret` a hop on: .out is past short
                                ; reach, and CF=1 rides through either)
    mov al, [dskw_raw+DSK_R_CZM]    ; ...and if it arrived COMPRESSED, expand
    sub al, DSK_CZ_MARK             ; it before anyone is told it is there.
    cmp al, LZ_LZB                  ; The hint again, dskw_raw being untouched
    ja .plainlen                    ; by the transfer: a flag would cost more
    call dskw_czexp
    jc .czbad
    mov ax, [dskw_uz]           ; the caller is told the UNPACKED size, which
    mov dx, [dskw_uzhi]         ; is the whole point (SPEC.md 20.14) - CF = 0
.ret:                           ; from the `jc`
    ret
.plainlen:
    mov ax, [dskw_len]          ; bytes read = the file's size, 32-bit
    mov dx, [dskw_lenhi]
.empty:                         ; CF = 0 on both ways in: `ja` is taken only
    ret                         ; with CF = 0, and .empty's `jz` follows an `or`
.czbad:
    jmp dskw_rdata.corrupt      ; the same answer, spelled once

%ifdef OS88_REDIR
    ; --- a REDIRECTED volume: STAT to a handle, then READ (SPEC.md 62.9.1) ---
    ; Reads are BY HANDLE and only FSV_STAT takes a name, so this is `open`
    ; and `read` - which is also what makes the refusals below identical to
    ; the FAT path's: the same 0x18 attribute test and the same 32-bit size
    ; check against the caller's capacity, BOTH before a byte crosses.
.fsread:
    call dskw_norm              ; the destination becomes seg:0..15 + a run,
                                ; exactly as it does for a chain walk - the
                                ; driver is handed a normalised (seg, offset)
                                ; and cannot be made to carry past 64KB
    call dskw_fsstat            ; SI = the name -> AX = the handle, DX:CX =
    jc .fsfail                  ; size; a folder or a volume label refused
                                ; FERR_PROT, as .isfile says. BP is this
                                ; body's to clobber (dskw_read_x banks it)
    ; **AND THEN IT JOINS THE ONE FLOW** (SPEC.md 20.14.6). What stood here
    ; was this arm's own copy of the capacity test, its own FERR_BIG and its
    ; own fpg_begin - and none of that is about the TRANSPORT. Writing the
    ; size where the FAT arm reads it, and the handle where the FAT arm keeps
    ; its first cluster, leaves exactly one thing that differs: who moves the
    ; bytes, which is the branch at the read below. The compressed placement,
    ; the 32-bit capacity refusal and the expansion are had for nothing.
    mov [dskw_raw+DSK_R_SIZE], cx
    mov [dskw_raw+DSK_R_SIZE+2], dx
    mov [dskw_raw+DSK_R_CLUS], ax   ; the handle, IN THE CELL THE FAT ARM
                                ; keeps its first cluster in - dskw_raw is
                                ; this arm's to fill (there is no directory
                                ; entry here to overwrite), and putting it
                                ; there is what lets dskw_czsniff and
                                ; dsk_peek_x below be told the transport by
                                ; [dsk_vkind] alone rather than by an argument
    xor ax, ax                          ; NO DIRECTORY ENTRY HERE, so there is
    mov [dskw_raw+DSK_R_CZM], ax        ; no hint to inherit and no stale one
    mov [dskw_raw+DSK_R_CZL], ax        ; to trust - and through the
                                        ; accumulator, which is 8 bytes where
                                        ; two `mov word [m], 0` are 12
    jmp .isfile                         ; to trust: the file's own header is
                                        ; the only thing that can say, and
                                        ; dskw_czknow asks it
.fsfail equ dskw_rbody.ret   ; CF = 1 and AX = FERR_* from dskw_fsstat:
                                ; its neighbour's ret (kernel size pass 16)
.fsdata:                        ; the widget's scale is BYTES (SPEC.md 12.8.1)
                                ; and fpg_begin above was handed them: a
                                ; redirected volume has no sectors to give it,
                                ; so before that the one file operation that
                                ; can take a MINUTE over a cable was the only
                                ; one in the machine reporting nothing at all.
                                ; The driver steps it from inside FSV_READ
                                ; through OSAPI_FS_PROG, which is the other
                                ; half: the kernel is not standing in a loop
                                ; here, it is one far call deep and blind
                                ; until the verb returns
    push bp
    mov ax, [dskw_raw+DSK_R_CLUS]   ; the handle FSV_STAT answered, banked
    call dskw_fsargs            ; ...and the destination the placement above
                                ; has already moved up by R when the file is
                                ; compressed, which is the whole point of
                                ; joining: P bytes, where P is what the FILE
    mov bp, FSV_READ            ; occupies and never what it becomes
    call drv_fs_call              ; -> DX:AX = bytes read
    pop bp
    jmp short .read_done        ; ...and the expansion below is shared
%endif

; -----------------------------------------------------------------------------
; dskw_rdata - read [dskw_rem] sectors along the chain at [dskw_cur]
; in:  [dskw_cur] = first cluster, [dskw_rem]/[dskw_tail] sized by the
;      caller, [dskw_seg]:[dskw_src] = the destination, normalised
; out: CF=0, or CF=1 with AX = FERR_*
; clobbers: AX (the output), BX, CX, DI, ES, BP (dskw_xclus's continuation),
;           CF
;
; dskw_wdata's twin, and since size pass 10 its BODY too (dskw_xclus), and coalescing the same way (SPEC.md 18.4.2): whole
; sectors are APPENDED TO A PENDING RUN rather than read here, and the run is
; spent by dskw_flushrun when the LBA stops being contiguous, when its DMA page
; is full, or at the end. A run crosses CLUSTER boundaries, which is the whole
; point - a file laid down contiguously is one run per track. The partial
; final sector stages through dsk_secbuf with only its live bytes copied out,
; so no memory past EOF reaches the caller - and there is nothing here to
; zero, because the buffer is the caller's.
; -----------------------------------------------------------------------------
dskw_rdata:
    mov byte [dskw_fop], 0      ; the direction, set ONCE for the body
    and word [dskw_rlen], 0     ; no data run pending
    mov ax, [dskw_seg]
    mov [dskw_wseg], ax         ; the ADVANCING destination segment
    mov bp, .next               ; dskw_xclus's continuation (below)
    CLU_LD dskw_cur
    jmp short dskw_xclus
.corrupt:                       ; (dskw_rbody and dskw_wabody answer here too)
    mov ax, FERR_IO             ; any link outside [2, maxclus] while bytes
    stc                         ; remain is corruption (SPEC.md 18)
    ret
.next:
    CLU_LD dskw_cur             ; follow the chain
    call dsk_next_clus_x
    jc .corrupt
    CLU_ST dskw_cur          ; ...and FALL INTO the shared body: the read
                                ; path pays no jump at all to get there

; -----------------------------------------------------------------------------
; dskw_xclus - ONE CLUSTER's take, for dskw_wdata and dskw_rdata both
; in:  AX = the cluster, BP = where to go for the next one, [dskw_fop] = the
;      direction; the rest of the two callers' state as they set it up
; out: (it is jumped to and RETURNS for its caller) CF=0 when [dskw_rem]
;      reaches 0 with the last run spent, or CF=1 with AX = FERR_*
;
; The two routines' bodies were the same 29 instructions, differing only in
; dskw_wone against dskw_rone - which [dskw_fop] already names, so dskw_one
; asks it (once per STAGED sector, a disk transfer each) - and in what the
; loop does for its next cluster, which is the continuation in BP. `jmp bp`
; is 11 cycles where the read path's `jmp .clus` + `mov ax, [dskw_cur]` was
; 29, so the per-cluster chain walk got 18 cycles FASTER on a read; a write
; pays one near jmp (15) more a cluster, against dskw_alloc's FAT scan.
; BP is free for it: every module-internal body clobbers BP (dskw_wrp and
; dskw_read_x bank it), and nothing this loop calls touches it.
;
; take1's refusal keeps each caller's answer: FERR_IO on a read (a cluster
; outside [2, maxclus] is corruption) and dskw_ioerr's mapping on a write,
; exactly as the two copies answered.
; -----------------------------------------------------------------------------
dskw_xclus:
    ; --- THE TAKE: size this cluster's, its one caller's (it was dskw_take1,
    ; kernel size pass 12: -6). CF=1 for a cluster the geometry cannot
    ; address - outside [2, dsk_maxclus], dsk_clus2lba_x being the first thing
    ; asked; else [dskw_take] = min(spc, sectors remaining), [dskw_clba] = the
    ; cluster's first LBA and CX = the whole sectors of the take (one fewer
    ; when it ends in a partial sector, which goes through the stage). The
    ; cursor is set BEFORE the count is tested: a take that is nothing but a
    ; partial sector skips the walk and .tail still reads it
    call dsk_clus2lba_x         ; AX = the cluster's first LBA
    jc .t1fail
    DSKW_CLBA_SET               ; ...all 32 bits of it (SPEC.md 18.7.5)
    mov al, [dsk_spc]           ; take = min(spc, sectors remaining)
    cbw                         ; (<= 64: a zero extension, a byte shorter)
    cmp ax, [dskw_rem]
    jbe .take
    mov ax, [dskw_rem]
.take:
    mov [dskw_take], ax
    mov cx, ax
    call dskw_last_p            ; ZF=1 if this take ends in a partial sector,
    jnz .addrun                 ; (its CF is nobody's: dskw_runadd sets it)
    dec cx
.addrun:
    call dskw_runadd            ; the whole sectors of this take, appended to
    jc .ioerr                   ; the pending run (SPEC.md 18.4.2). CX comes
    jcxz .tail                  ; back non-zero when the run cap said 0, and
                                ; THAT FALLS THROUGH TO .stg (SPEC.md
                                ; 18.4.2.1)
.stg:                           ; one sector the 8237 cannot carry, alone,
    push cx                     ; through the scratch - which is 512-aligned
    mov cx, 512                 ; and therefore never straddles. No run can be
    call dskw_one               ; pending here: dskw_runmax answered 0, and it
    pop cx                      ; is only asked with [dskw_rlen] = 0
    jc .ioerr
    DSKW_CLBA_INC
%ifdef KERN_MEGA
    mov al, [dskw_hi]           ; (0, 1, or 3: bit 1 rides only with bit 0;
    shr al, 1                   ; AX is dead - dskw_runadd and dskw_last_p
    jnc .stgseg                 ; load it before reading it)
    jnz .stgon                  ; bit 1: a sector across a window's end:
                                ; dskw_one stepped past it already (14.169)
    add word [dskw_src], 512    ; above 1MB the OFFSET moves (dskw_runmax)
    jnc .stgon
    call dskw_hicarry
    jc .ioerr
    jmp short .stgon
.stgseg:
%endif
    add word [dskw_wseg], 32    ; 512 bytes = 32 paragraphs on. The buffer is
%ifdef KERN_MEGA
.stgon:
%endif
    loop .addrun                ; now 1..511 bytes PAST the page edge, so the
    jmp short .tail             ; next dskw_runadd gets the whole 127 back:
                                ; one staged sector per 64KB, at most
.t1fail:
    cmp byte [dskw_fop], 0
    je dskw_rdata.corrupt       ; a read's answer...
.ioerr:                         ; ...and a write's, and every arm's here: AX =
    jmp dskw_ioerr              ; FERR_IO / FERR_WPROT, CF = 1

    ; the partial final sector. A write stages it zero-filled, so nothing of
    ; the caller's neighbourhood past EOF reaches the disk; a read copies only
    ; its live bytes up, so no memory past EOF reaches the caller. The run
    ; goes first - its bytes come BEFORE these, and flushing it is also what
    ; advances [dskw_wseg] to where the tail actually is.
.tail:
    call dskw_last_p
    jnz .advance
    call dskw_flushrun
    jc .ioerr
%ifdef KERN_MEGA
    call dskw_hifix             ; (the tail may not straddle a window's end)
%endif
    mov cx, [dskw_tail]
    call dskw_one               ; the sector the whole-sector walk stopped at
    jc .ioerr
.advance:
    mov ax, [dskw_take]
    sub [dskw_rem], ax
    jz .done
    jmp bp                      ; the caller's next cluster
.done:
    call dskw_flushrun            ; the last run of the file
    jc .ioerr
    ret                         ; CF = 0 from the `jc`

; tests/dskwstage.py breakpoints the staging arm BY NAME, dskw_xclus.stg: a
; write call reaches it only for a write and a read call only for a read, so
; a count per call still says which pipeline staged

; -----------------------------------------------------------------------------
; dskw_czexp - expand the compressed file dskw_rdata just delivered
; out: CF=0 done; CF=1 the stream was refused
; clobbers: AX BX CX DX SI DI ES (DS is restored)
;
; The 'CZ' header is checked HERE and not from the directory hint, and that is
; the whole safety argument for the hint: a foreign tool may drop those four
; bytes or leave them stale, so what the kernel BELIEVES comes out of the file
; - the magic and the format. The length it is handed is the HINT's, because
; that is what sized the destination; a header disagreeing with it is refused
; by the decoder itself, which must produce exactly that many bytes.
; -----------------------------------------------------------------------------
dskw_czexp:
    push ds
    mov dx, [dskw_uz]           ; every kernel word FIRST, while DS reaches
    mov bx, [dskw_uzhi]         ; them: BX:DX = the 32-bit expected output...
    mov cx, [dskw_len]
    mov ax, [dskw_lenhi]        ; ...AH:CX = the stream, past the header, 24
    sub cx, DSK_CZ_HDR          ; bits (SPEC.md 20.14.5.1). P is under the
    sbb al, 0                   ; hint's U, so the top byte is all there is -
    jc .bad                     ; and a file shorter than the header borrows
    mov ah, al                  ; out of it and is refused here...
%ifdef KERN_MEGA
    push ax                     ; (AH is the length's top byte: kept)
    mov ax, [dskw_czseg]        ; kern_mega: a real paragraph, maybe off the
    cmp byte [dskw_hi], 0       ; grid - a selector for it; above 1MB the
    je .czlo                    ; caller's selector is already the answer -
    test bx, bx                 ; BX = [dskw_uzhi]: THE HUGE READ (dskw_rbody's
    jnz .czhz                   ; .czfb, 14.171), an expansion past 64KB
    mov es, ax
    mov si, [dskw_czsrc]        ; ABOVE 1MB the read moved [dskw_src] on to
    mov ds, [dskw_seg]          ; the END of what it read (the offset is what
    jmp short .czpo             ; walks there, not the selector), so the
                                ; packed bytes are where they were banked -
                                ; read at [dskw_src], the header was past the
                                ; file and every packed file read into a high
                                ; claim was refused (KERN-MEGA-PLAN 14.20)
.czlo:
    call COLD_SEG:mega_oddsegc
    mov es, ax
    mov si, [dskw_src]          ; ...and the segment arm's packed bytes are
    mov ax, [dskw_seg]          ; a PARAGRAPH, loaded through MEGA_SEL_SLD in
    call COLD_SEG:mega_sldsegf  ; protected mode - the output holds the ODD
    mov ds, ax                  ; scratch (KERN-MEGA-MEMORY-PLAN MC7.4)
.czpo:
    pop ax
    xor di, di                  ; ES:0 = where it expands (as below)
.czsi:
%else
    mov es, [dskw_czseg]        ; ...ES:0 = where it expands: source and
    xor di, di                  ; destination are one buffer, the packed bytes
                                ; R paragraphs up and the expansion walking
                                ; down onto them...
    lds si, [dskw_src]          ; ...and DS:SI = the packed bytes, where
                                ; dskw_rdata put them - one load, the two
                                ; words being adjacent for it
%endif
    cmp word [si], DSK_CZ_MAG   ; the file's own word, not the hint's
    jne .bad
    mov al, [si+2]              ; the format, which the decoder checks
    add si, DSK_CZ_HDR
    call lz_decomp_big          ; ...AH being the length's top byte
%ifdef KERN_MEGA
    jmp short .fin
.bad:
    stc
.fin:
    mov word [ss:mega_hzes], 0  ; (a refusal before the entry's own test
                                ; would leave the name standing: `mov` keeps CF)
    pop ds
    ret
.czhz:                          ; THE HUGE READ (AX pushed above): the map
                                ; again - the seam's claim may have moved the
                                ; claim, whose
    call dskw_hzwalk            ; windows follow it and whose bases do not
    jc .czhzb                   ; stand still - then the seam's copy...
    call dskw_hzfill
    xor ax, ax                  ; ...ODD at X 0 and BACK beside it...
    mov [ss:mega_hzxo], ax      ; (X, which mega_hzaim aims at: AX = 0 is
    mov [ss:mega_hzxb], ax      ; it, -6)
    push dx
    mov di, MEGA_SEL_ODD
    call mega_hzaim
    mov es, ax
    mov ax, [ss:mega_hzxs]      ; ...SLD at the 32KB view R is in...
    mov di, MEGA_SEL_SLD
    call mega_hzaim
    pop dx
    mov si, [dskw_czsrc]
    and si, 0x7FFF              ; ...at R's offset in it, the header's 4
    mov word [ss:mega_hzes], MEGA_SEL_ODD ; bytes inside it - and the decoder
    mov ds, ax                  ; told, by its ES, that this is the one
    jmp short .czpo
.czhzb:
    pop ax
    jmp short .bad
%else
    pop ds
    ret
.bad:
    pop ds
    stc
    ret
%endif

; -----------------------------------------------------------------------------
; dskw_fpgb - arm the progress widget for the whole job (SPEC.md 12.8.1)
; in:  [dskw_len]/[dskw_lenhi] = the job in BYTES
; out: CX = [dskw_len], DX = [dskw_lenhi]; fpg_begin's own contract after
;
; Three bodies loaded the pair and called it (size pass 10, -13).
; -----------------------------------------------------------------------------
dskw_fpgb:
    mov cx, [dskw_len]
    mov dx, [dskw_lenhi]
    jmp ct_fpg_begin

; -----------------------------------------------------------------------------
; dskw_norm - reduce [dskw_seg]:[dskw_src] to the same address with an offset
;             of 0..15 (module-internal)
; out: nothing
; clobbers: AX, CX, flags. All five callers hold nothing in either - the next
;           thing each does loads or recomputes both, and no FSV_* verb a
;           redirected body goes on to call takes AX or CX in (SPEC.md
;           62.9.1) - so the bank that was here guarded nothing (size pass
;           10, -4)
;
; This is the whole of SPEC.md 18.4.1's unification. Both transfer loops hold
; the offset and walk the SEGMENT, which works for any offset below 16
; (offset + 512 can never carry), so normalising once at the top of each
; pipeline is what lets one contract serve a buffer inside the caller's own
; segment and a heap claim of any size alike.
; -----------------------------------------------------------------------------
dskw_norm:
%ifdef KERN_MEGA
    cmp byte [dskw_hi], 0       ; a buffer ABOVE 1MB is a selector and an
    jne .hi                     ; offset, and only the offset moves
%endif
    mov ax, [dskw_src]
    mov cl, 4
    shr ax, cl                  ; whole paragraphs of the offset...
%ifdef KERN_MEGA
    cmp byte [mega_on], 0       ; (REAL MODE - an 8088's kern_mega: whole
    je .rmp                     ; paragraphs as every other kernel, 0..15 -
                                ; a granule's 0..127 left a packed file's
                                ; paragraph-aligned buffer an offset, which
                                ; dskw_rbody refuses FERR_IO: the wallpaper
                                ; gallery read nothing. fix8088)
    and al, 0xF8                ; ...in kern_mega, whole 128-byte GRANULES
.rmp:
    add [dskw_seg], ax          ; only, so the segment stays an identity
    shl ax, cl                  ; selector (kernel/mega.inc) and the offset
    sub [dskw_src], ax          ; is 0..127. offset + 512 still cannot carry
%else
    add [dskw_seg], ax          ; ...move into the segment
    and word [dskw_src], 15
%endif
.hi:
    ret

%ifdef KERN_MEGA
; -----------------------------------------------------------------------------
; dskw_tolo - (kern_mega) a selector buffer BELOW 1MB onto the segment arm:
; [dskw_seg]:[dskw_src] become its real paragraph and an offset of 0..15, and
; [dskw_hi] = 0 - for the one thing the selector arm cannot do, a packed
; stream past its 64KB window, which the decoder walks by paragraph. The arm's
; segment registers are loaded through scratch selectors (DSKW_WSEG, the
; decoder's mega_sldsegf, oddseg), never through the identity GDT that step 6
; cuts. CF = 1, nothing changed, when the base is at or above 1MB. Every
; register kept
; -----------------------------------------------------------------------------
dskw_tolo:
    push ax
    push cx
    push dx
    mov ax, [dskw_seg]
    call MEGA_SEL_CODE:mega_selbasef ; DX:AX = its base
    jc .o
    add ax, [dskw_src]
    adc dx, 0                       ; ...the buffer's
    cmp dx, 0x0F
    ja .no                          ; above 1MB: no paragraph names it
    mov cx, ax
    and cx, 15
    mov [dskw_src], cx
    mov cl, 4
    shr ax, cl
    shl dl, cl                      ; DX <= 0Fh: its four bits are the
    or ah, dl                       ; paragraph's top four (pass 3, -2)
    mov [dskw_seg], ax
    mov byte [dskw_hi], 0
    clc
    jmp short .o
.no:
    stc
.o:
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; dskw_subsrc - a COMPRESSED read into a selector at a paragraph offset
; (KERN-MEGA-MEMORY-PLAN MC7.4): the decoder wants its output at offset 0,
; which the identity arm got by moving the segment, so the selector arm asks
; OSAPI_SEG for a SUB based at that paragraph - tied to the caller's claim,
; freed and moved with it, the same one for the same offset next time - and
; reads at its offset 0. Any other offset, or no SUB, is left for the
; refusal below it. Every register kept
; -----------------------------------------------------------------------------
dskw_subsrc:
    cmp byte [dskw_hi], 0
    je .o
    push ax
    mov ax, [dskw_src]
    or ax, ax
    jz .p
    test al, 15
    jnz .p
    push bx
    push cx
    mov cl, 4
    shr ax, cl                  ; AX = the paragraph offset
    pop cx
    mov bx, dskw_seg            ; dskw_hisub's body, on the CALLER's word
    call dskw_hisubb            ; (kern_mega size pass 3)
    jc .q
    and word [dskw_src], 0      ; (CF = 0 either way, the `jc`'s; the one
.q:                             ; caller compares [dskw_src] next)
    pop bx
.p:
    pop ax
.o:
    ret

; -----------------------------------------------------------------------------
; dskw_hifix / dskw_hicarry - THE SELECTOR ARM PAST 64KB (KERN-MEGA-MEMORY-
; PLAN MC7). A selector reaches 64KB and the arm moves only the OFFSET, so a
; transfer of 64KB or more wrapped onto its own first bytes - a 115KB Save
; Bmp from Paint's canvas wrote its header again at 65,536 - and a sector
; across the end would have faulted. So the selector itself moves on, by
; OSAPI_SEG's SEG_SUB over the caller's block (a SUB tied to the block,
; rebased and freed with it, the same one for the same place next time):
; dskw_hicarry after an offset that carried out of 64KB, a whole window on;
; dskw_hifix before a sector that would cross the end, to the offset's
; paragraph. Only reached with [dskw_hi] = 1. CF = 1 (hicarry) there is no
; SUB to be had; hifix leaves things as they were then. Every register kept
; -----------------------------------------------------------------------------
dskw_hifix:
    cmp byte [dskw_hi], 0
    je .o
    push ax
    call dskw_hileft            ; a whole sector before the window's end?
    cmp ax, 512
    jae .q
    push cx
    mov ax, [dskw_src]
    mov cl, 4
    shr ax, cl                  ; the offset's paragraph...
    call dskw_hisub
    jc .p
    and word [dskw_src], 15     ; ...and what is left of it
.p:
    pop cx
.q:
    pop ax
.o:
    ret
dskw_hicarry:
    push ax
    mov ax, 0x1000              ; a whole window on: the offset wrapped
    call dskw_hisub             ; there already
    pop ax
    ret
dskw_hisub:                     ; [dskw_wseg] - the ADVANCING segment the
    push bx                     ; transfers load, not the caller's banked
    mov bx, dskw_wseg           ; [dskw_seg] - = a SUB AX paragraphs on, CF
    call dskw_hisubb            ; = 1 none (unchanged then)
    pop bx
    ret
dskw_hisubb:                    ; ...the same on the word BX names (dskw_subsrc
    push cx                     ; names [dskw_seg]): every register kept
    push dx
    mov dx, [bx]
    xor cx, cx                  ; to its end, 64KB at most
    push bx
    mov bl, SEG_SUB
    call MEGA_SEL_CODE:mega_segf
    pop bx
    jc .n
    mov [bx], dx
.n:
    pop dx
    pop cx
    ret

; -----------------------------------------------------------------------------
; dskw_hileft / dskw_hin1 / dskw_hinext - THE WINDOW'S END, not the offset's
; wrap (KERN-MEGA-PLAN 14.169). A selector's window is not always 64KB: a
; SUB is cut at its block's end, and a BRIDGED claim (OSAPI_MEM_HUGE, SPEC.md
; 50.3.5) is two runs of memory - its last pool window ends at the CUT, and
; the next byte is the conventional piece's, which OSAPI_SEG's SUB answers
; (mega_bfmap). So a run is bounded by the window's LIMIT (dskw_runmax), a
; sector is moved on before it would cross it (dskw_hifix), and a sector
; that straddles the cut itself - a buffer whose offset from it is not a
; multiple of 512 - is staged in two parts: dskw_hin1 cuts its live bytes at
; the end, dskw_hinext steps [dskw_wseg] to the window that starts there
; and leaves [dskw_src] where the sector ends in it, [dskw_hi] bit 1 saying
; so for dskw_xclus's .stg (dskw_one clears it).
; dskw_hileft: AX = the bytes from [dskw_src] to the window's end (its limit
;   + 1; FFFFh for 64KB), 0 at or past it. Keeps the rest
; dskw_hin1: CX = live bytes -> CX = those before the end, BX = the rest (0:
;   none, or the segment arm). Clobbers AX
; dskw_hinext: BX = the rest -> CX = BX; when not 0 the window stepped on,
;   [dskw_src] = BX. CF = 1 no window to be had (AX clobbered); else it ends
;   in dskw_wsel: AX = the selector for the new [dskw_wseg], CF = 0
; -----------------------------------------------------------------------------
dskw_hileft:
cpu 286
    lsl ax, [dskw_wseg]         ; (protected mode only: [dskw_hi] = 1)
cpu 8086
    jnz .z
    sub ax, [dskw_src]
    jb .z                       ; past the end
    inc ax
    jnz .o
    dec ax                      ; 65,536: FFFFh
.o:
    ret
.z:
    xor ax, ax
    ret
dskw_hin1:
    xor bx, bx
    cmp byte [dskw_hi], 0
    je .o
    call dskw_hileft
    cmp cx, ax
    jbe .o
    mov bx, cx
    sub bx, ax                  ; BX = the rest...
    mov cx, ax                  ; ...CX = what fits
.o:
    ret
dskw_hinext:
    mov cx, bx
    or cx, cx
    jz dskw_wsel
cpu 286
    lsl ax, [dskw_wseg]         ; the window's end, from its base
    inc ax
    jz .w                       ; 64KB: a whole window on
    shr ax, 4                   ; ...in paragraphs (a window's end is on
cpu 8086                        ; one: its base and the cut both are).
                                ; PROTECTED MODE ONLY, as the lsl is: BX is
                                ; not 0 only past dskw_hin1's [dskw_hi] test,
                                ; which dskw_hiseg leaves 0 in real mode
                                ; (fix8088: D5's follow-on, -3)
    call dskw_hisub
    jmp short .x
.w:
    call dskw_hicarry
.x:
    jc dskw_lsel.sel            ; (a ret)
    mov [dskw_src], cx          ; where the sector ends, in the next window
    or byte [dskw_hi], 2        ; ...said for .stg, and on into dskw_wsel
; dskw_wsel / dskw_lsel - DSKW_LD's body (kernel.asm), called: AX = the
; selector for [dskw_wseg] (dskw_wsel) or for the door segment word in AX
; (dskw_lsel) - the word itself on the selector arm, MEGA_SEL_FD aimed at the
; paragraph on the segment arm. Every other register kept; CF = 0 out (the
; `cmp` with 0 clears it and mega_kaimf keeps FLAGS), which dskw_hinext's
; callers read after it has fallen in here. The macro was 26 bytes inline at
; seven sites (msp3)
dskw_wsel:
    mov ax, [dskw_wseg]
dskw_lsel:
    cmp byte [dskw_hi], 0
    jne .sel
    push di
    mov di, MEGA_SEL_FD
    call COLD_SEG:mega_kaimf
    pop di
.sel:
    ret

; -----------------------------------------------------------------------------
; dskw_hzwalk / dskw_hzseam / dskw_hzfill / dskw_hzfree - THE HUGE READ's map
; (MEGA-HUGE-PLAN F4, KERN-MEGA-PLAN 14.171; mega.inc's mega_hz* aim by it).
; dskw_hzwalk: the destination from [dskw_czseg] (X = 0) to U, a window of
;   64KB at a time by SEG_SUB (dskw_hicarry): every window but the last 64KB
;   long, and the last reaching U's last byte - else FERR_BIG, a claim
;   shorter than U - and where a window's base is not the last one's + 64KB,
;   THE CUT, there and only there, on the 64KB grid of X: a window cut short
;   with another after it is a cut OFF the grid, FERR_PROT (SPEC.md 50.3.5:
;   a packed read across a bridge starts at one of its windows). Out: CF = 0
;   with [mega_hzb0], [mega_hzcut] (32KB units, 0 none) and [mega_hzcb], and
;   [dskw_seg] = the window [mega_hzxs] >> 1; CF = 1, AX = FERR_*. Every
;   other register kept; [dskw_wseg] spent
; dskw_hzseam: 64KB for THE SEAM - a conventional claim, else a pool block -
;   CF = 1 neither. Every register kept
; dskw_hzfill: the seam's copy of X C-32KB..C+32KB, out of the claim after
;   the read; nothing without a seam. Every register kept
; dskw_hzfree: the seam back, after the read whichever way it went. Every
;   register and FLAGS kept
; -----------------------------------------------------------------------------
dskw_hzwalk:
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov ax, [dskw_czseg]
    mov [dskw_wseg], ax
    call MEGA_SEL_CODE:mega_selbasef ; DX:AX = X 0's base
    jc .big
    mov [ss:mega_hzb0], ax
    mov [ss:mega_hzb0 + 2], dx
    and word [ss:mega_hzcut], 0
    mov si, ax                  ; DI:SI = this window's base
    mov di, dx
    mov bx, [dskw_uz]
    mov cx, [dskw_uzhi]
    sub bx, 1
    sbb cx, 0                   ; CX = the last window, BX = U's last byte in it
    xor bp, bp                  ; BP = this window
.l:
    mov ax, [ss:mega_hzxs]
    shr ax, 1
    cmp ax, bp
    jne .nb
    mov ax, [dskw_wseg]
    mov [dskw_seg], ax          ; the window R is in: the read's
.nb:
cpu 286
    lsl ax, [dskw_wseg]         ; AX = its limit
cpu 8086
    jnz .big
    cmp bp, cx
    je .last
    inc ax
    jnz .short                  ; under 64KB with U still to come
    call dskw_hicarry           ; [dskw_wseg] = the next window
    jc .big                     ; ...none: the claim ends short of U
    mov ax, [dskw_wseg]
    call MEGA_SEL_CODE:mega_selbasef
    jc .big
    inc bp
    inc di                      ; DI:SI = where it would be in one run
    cmp ax, si
    jne .cut
    cmp dx, di
    je .l
.cut:
    cmp word [ss:mega_hzcut], 0
    jne .prot                   ; a second cut: no claim has one
    mov si, bp
    shl si, 1
    mov [ss:mega_hzcut], si
    mov [ss:mega_hzcb], ax
    mov [ss:mega_hzcb + 2], dx
    mov si, ax
    mov di, dx
    jmp short .l
.short:
    call dskw_hicarry           ; a window after a short one: the cut is
    jc .big                     ; off the grid; none: the claim's end
.prot:
    mov ax, FERR_PROT
    jmp short .no
.last:
    cmp ax, bx
    jae .ok                     ; (CF = 0)
.big:
    mov ax, FERR_BIG
.no:
    stc
.ok:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret
dskw_hzseam:
    push ax
    push bx
    push dx
    mov ax, 64
    mov bx, MEM_K_SEAM
    call mem_claim_lo_x         ; DX = its selector: CONVENTIONAL first, the
                                ; BIOS reading straight in (SPEC.md 50.6.14)
    jc .pool
    mov [ss:mega_hzsel], dx
    mov ax, dx
    call MEGA_SEL_CODE:mega_selbasef ; DX:AX = its base
    jmp short .set
.pool:
    inc byte [sch_lock]         ; (mx_alloc's, as mega_claimf holds it)
    xor ax, ax
    mov dx, 1                   ; 64KB
    mov bx, MX_KOWN
    call MEGA_SEL_CODE:mx_allocf ; DX:AX = its base
    dec byte [sch_lock]         ; (`dec` keeps CF)
    jc .o
    and word [ss:mega_hzsel], 0
.set:
    mov [ss:mega_hzsm], ax
    mov [ss:mega_hzsm + 2], dx
    mov byte [ss:mega_hzsf], 1  ; (`mov` keeps CF = 0)
.o:
    pop dx
    pop bx
    pop ax
    ret
dskw_hzfill:
    cmp byte [ss:mega_hzsf], 0
    je .o
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov ax, [ss:mega_hzcut]
    dec ax                      ; X = C - 32KB, in the pool's piece...
    xor di, di                  ; (not SLD: the piece, not the seam)
    call mega_hzmap
    mov [mega_xsrc], ax
    mov [mega_xsrc + 2], dx
    mov ax, [ss:mega_hzsm]      ; ...to the seam's first half
    mov dx, [ss:mega_hzsm + 2]
    mov [mega_xdst], ax
    mov [mega_xdst + 2], dx
    mov cx, 0x8000
    call MEGA_SEL_CODE:mx_lcopyf
    mov ax, [ss:mega_hzcb]      ; ...and X = C, the conventional piece's
    mov dx, [ss:mega_hzcb + 2]  ; first 32KB, to its second
    mov [mega_xsrc], ax
    mov [mega_xsrc + 2], dx
    add word [mega_xdst], 0x8000
    adc word [mega_xdst + 2], 0
    mov cx, 0x8000
    call MEGA_SEL_CODE:mx_lcopyf
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.o:
    ret
dskw_hzfree:
    pushf                       ; (the read's CF, whichever way out)
    cmp byte [ss:mega_pm], 0    ; (before the switch .lowbss is not zeroed)
    je .o
    cmp byte [ss:mega_hzsf], 0
    je .o
    push ax
    push bx
    push dx
    mov byte [ss:mega_hzsf], 0
    mov dx, [ss:mega_hzsel]
    or dx, dx
    jz .pool
    mov bx, MEM_K_SEAM
    call mem_free_x
    jmp short .x
.pool:
    mov ax, [ss:mega_hzsm]
    mov dx, [ss:mega_hzsm + 2]
    mov bl, MX_KOWN
    call MEGA_SEL_CODE:mx_freef
.x:
    pop dx
    pop bx
    pop ax
.o:
    popf
    ret

; -----------------------------------------------------------------------------
; dskw_hiseg - the doors' segment for the caller's buffer (KERN-MEGA-PLAN 13.3
; step 4): ES as the caller held it -> [dskw_seg]: for an ALLOCATOR selector - every
; claim's since KERN-MEGA-MEMORY-PLAN MC7.4, below 1MB or above it, an
; OSAPI_XMEM_SEL window, a package placed high - the selector itself and
; [dskw_hi] = 1, so the body moves the OFFSET and never does arithmetic on it,
; and dsk_runcap splits a run at a DMA page from the selector's base; for one
; of the kernel's own segments, the real segment it stands for and [dskw_hi] =
; 0 (the arm whose granules are identity selectors), or FFFF's arm above 1MB.
; Every register kept
; -----------------------------------------------------------------------------
dskw_hiseg:
    push ax
    mov ax, es                  ; (both callers' ES, into [dskw_seg] here:
    mov byte [dskw_hi], 1       ; msp3) AX and every other register kept
    cmp byte [ss:mega_pm], 0    ; REAL MODE - an 8088's kern_mega: ES is a
    je .gdt                     ; segment, whatever its bit 2 (fix8088: D5)
    test al, 4                  ; AN ALLOCATOR SELECTOR, wherever its base:
    jz .gdt                     ; every claim is one in protected mode (KERN-
    cmp ax, MEGA_LDT_FREE0 * 8  ; MEGA-MEMORY-PLAN MC7.4), and only the
    jae .sel                    ; kernel's own segments are on the identity
.gdt:                           ; grid that the real-segment arm walks
    push ax
    call COLD_SEG:mega_s2segc
    cmp ax, 0xFFFF              ; mega_s2seg's answer for a base past 1MB
    jne .lo
    pop ax
.sel:
    mov [dskw_seg], ax
    pop ax
    ret
.lo:
    add sp, 2                   ; (the selector)
    mov byte [dskw_hi], 0
    jmp short .sel
%endif

; -----------------------------------------------------------------------------
; dskw_runmax - how many sectors one int 13h may carry from here
; out: AX = 0..127; 0 = not even one (this sector straddles a 64KB DMA page)
; clobbers: AX (the output), flags
;
; THE 8237 HAS NO REGISTER FOR ADDRESS BITS 16..19: the page port holds them
; and the chip never carries into them, so a transfer that crosses a page
; wraps to the start of that page and moves the wrong memory - int 13h answers
; 09h (SPEC.md 18.1, and guard 6 in kernel.asm).
;
; The kernel keeps every base of its OWN making 512-aligned, which makes that
; unreachable for them - 64KB is a whole number of sectors, so a sector that
; starts 512-aligned always ends inside its own page. Since SPEC.md 18.4.1 the
; buffer is the CALLER's, at any offset it likes, and this is what makes that
; promise true rather than nearly true. It was already nearly true and already
; wrong: an app reading into its own bss straddled whenever its region
; happened to land near a page edge, and the symptom was a "Disk error" that
; moved when anything else in the tree changed size.
;
; This is that question asked of a RUN rather than of a sector, which is what
; lets the write path issue one transfer per cluster instead of one per
; sector. That was free when dsk_xfer looped int 13h itself; it stopped being
; free when a driver-backed volume started handing the whole count to DSV_BLK
; in one call (SPEC.md 18.7), where a run is one IDE command instead of N.
;
; TWO bounds, and both are real:
;   - the run must end inside the 64KB page it starts in. The test is ONE ADD:
;     the low 16 bits of seg*16 + off ARE the offset within the page, because
;     the carry out of that add is the page number.
;   - dsk_xfer walks BX from the caller's offset, which dskw_norm leaves at
;     0..15 (SPEC.md 18.4.1). 127 sectors is the most that cannot overflow
;     it, and it is also the most a real controller will do in one go.
; -----------------------------------------------------------------------------
%ifdef KERN_MEGA                ; (written at dskw_runadd's .newrun on the
                                ; other kernels: kernel size pass 17)
dskw_runmax:
%ifdef KERN_MEGA
    cmp byte [dskw_hi], 0       ; ABOVE 1MB: a selector has no DMA page, so
    jne .hi                     ; the run is bounded by the OFFSET's 64KB
%endif                          ; wrap (below) - and dsk_xfer bounces it a run
                                ; at a time through the landing (item 85)
    push cx
    mov ax, [dskw_wseg]
    mov cl, 4
    shl ax, cl
    add ax, [dskw_src]          ; AX = the offset within the DMA page
    neg ax                      ; ...so this is the bytes left in it, with 0
    cmc                         ; meaning a whole page rather than none:
    rcr ax, 1                   ; dsk_runcap's 17-bit negation, CF being the
    mov cl, 8                   ; 65,536s bit, so AX = whole sectors left in
    shr ax, cl                  ; the page, 0..128
    cmp al, 128                 ; ...and 128 only from a page-aligned base,
    jb .out                     ; which the 127 bound below takes one off
    dec ax
.out:
    pop cx
    ret
%ifdef KERN_MEGA
.hi:
    call dskw_hifix             ; no sector across the window's end
    call dskw_hileft            ; bytes left before the window ENDS - its
    mov al, ah                  ; limit, not the offset's wrap: a bridge's
    shr al, 1                   ; last pool window ends at the cut, where
    cbw                         ; the next byte is another piece's (KERN-
    ret                         ; MEGA-PLAN 14.169) - as whole sectors, AX >>
                                ; 9: 0FFFFh at most, so 127 at most, the bound
                                ; every run has (msp3: the clamp was dead)
%endif
%endif

; -----------------------------------------------------------------------------
; dskw_size32 - the sector count and partial-tail length of a 32-bit byte
;               count (module-internal)
; in:  [dskw_lenhi]:[dskw_len] = the count
; out: CF=0 with [dskw_rem] = sectors and [dskw_tail] = bytes in a partial
;      final sector (0 = none); CF=1 when the sector count would not fit 16
;      bits (>= 32MB), in which case [dskw_rem] is left alone and every
;      caller refuses the job outright
; clobbers: AX, CX, DX, flags. Its three callers (dskw_wbody, dskw_rbody,
;           dskw_wabody) each load or recompute all three before reading
;           them, so the bank that was here guarded nothing (size pass 10, -7)
; -----------------------------------------------------------------------------
dskw_size32:
    mov ax, [dskw_len]
    mov dx, [dskw_lenhi]
    mov cx, ax
    and ch, 1                   ; bytes in a partial final sector (CX & 511)
    mov [dskw_tail], cx
    push cx                     ; the tail, banked across the shift, so the
    mov cx, 9                   ; test below is a jcxz and not a re-read
.shr:                           ; sectors = count >> 9 (32-bit shift)...
    shr dx, 1
    rcr ax, 1
    loop .shr
    pop cx
    jcxz .whole
    add ax, 1                   ; ...+ 1 for the partial sector
    adc dx, 0
.whole:
    or dx, dx                   ; (`or` clears CF: the answer below)
    jnz dskw_nbody.out          ; ...a stc / ret, shared (kernel size pass 16)
    mov [dskw_rem], ax
    ret

; -----------------------------------------------------------------------------
; dskw_dbody - the delete pipeline (module-internal)
; in:  SI -> name
; out: CF + AX = FERR_*
;
; Order is the reverse of a write's, for the same reason: mark the entry
; deleted FIRST (one sector write, the commit), then free the chain. A
; crash between the two leaks lost clusters; the opposite order would leave
; a live entry pointing at free space, which the next write could hand out
; to someone else.
; -----------------------------------------------------------------------------
dskw_dbody:
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3: delete's
    mov ax, FSV_DELETE
%endif                          ; OS88_REDIR
    call dskw_gate              ; returns only with dskw_n83 filled
dskw_dbody_n83:                 ; dskw_n83 already filled (dskw_rmtree)
    call dskw_find
    jc .out
%ifdef OS88_IMG
    call dskw_imgro             ; a mounted image's file (SPEC.md 18.101.3)
%endif
    test byte [dskw_raw+DSK_R_ATTR], DSKW_PROT
    jz .live
.protj:                         ; (dskw_nbody's refusal jumps here too)
    jmp dskw_wbody.prot         ; read-only, hidden, system, label or dir:
.out equ dskw_norm.hi   ; its neighbour's ret (kernel size pass 16)
.live:
    RAW_CLU_LD ax
    CLU_ST dskw_oldclus
    jmp dskw_rmbody_n83.delent  ; the deleted mark (SPEC.md 19's species),
                                ; the commit, and the chain it let go of -
                                ; rmdir's own ending, byte for byte

; -----------------------------------------------------------------------------
; dskw_nbody - the rename pipeline (module-internal)
; in:  SI -> old name, DI -> new name
; out: CF + AX = FERR_*
;
; Name bytes only: the chain, the size, the ATTRIBUTE and the timestamps are
; the file's own and stay untouched. The new name is parsed and its absence
; proved BEFORE the old entry is located, so the second scan cannot disturb
; the location the write uses.
;
; Because it moves nothing but the name, this is the one path whose
; protection mask is DSKW_NPROT (0x0F) rather than DSKW_PROT (0x1F): a
; subdirectory may be renamed. See DSKW_NPROT up top for why that is safe
; and SPEC.md 18.4 for why replace and delete may not do the same.
; -----------------------------------------------------------------------------
dskw_nbody:
%ifndef DSKW_DIRMOD
    call dskw_mounted           ; returns only when there is a volume
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3: rename's
    jne .fatn
    mov bp, FSV_RENAME          ; SI = the old name, DI = the new one, which
    jmp dskw_fsop               ; is this cell's own argument order already
%endif                          ; OS88_REDIR
.fatn:
    mov bx, si                  ; the new name first: parse it, then prove
    mov si, di                  ; it is free. BX = the OLD name until the
    call dskw_name83n           ; `xchg`, and then the NEW one, held to the
    xchg si, bx                 ; patch below: nothing between spends BX
    jnc .named                  ; (dskw_find, dskw_gate83 and dskw_imgro
%endif                          ; keep it; `xchg` writes no flag)
.badarg:                        ; (dskw_rtbody and dskw_wabody answer here too)
    mov ax, FERR_NAME
.out:                           ; ...and dskw_size32's stc / ret is this one
    stc                         ; (kernel size pass 21, -2)
.ret:
    ret
%ifndef DSKW_DIRMOD
.named:
    call dskw_find              ; the NEW name, in dskw_n83
    jc .vacant                  ; the new name is free (or the scan failed)
    jmp dskw_mkbody.exists
.vacant:
    cmp ax, FERR_NOENT
    jne .ret                    ; FERR_IO from the scan: CF = 1 (2 < 4)
    call dskw_gate83            ; now the old name (nothing is pushed here)
    call dskw_find
    jc .ret
%ifdef OS88_IMG
    call dskw_imgro             ; a mounted image's file (SPEC.md 18.101.3)
%endif
    test byte [dskw_raw+DSK_R_ATTR], DSKW_NPROT
    jnz dskw_dbody_n83.protj    ; 0x0F, not 0x1F: a FOLDER may be renamed -
                                ; and the refusal is the delete's own `jmp`,
                                ; in short reach (kernel size pass 14, -3)
.patch:
    mov si, bx                  ; THE NEW NAME AGAIN, out of BX, parsed
    mov di, dskw_raw            ; straight into the staged copy's 11 name
    call dskw_name83            ; bytes - the first parse's answer again,
                                ; CF = 0. It was copied to a dskw_n83b of its
                                ; own across the two scans and copied back
                                ; here (kernel size pass 21: -12, and the 11
                                ; bytes of .bss)
    and word [dskw_oldclus], 0  ; the entry store, then dskw_relold's sync -
%ifdef OS88_FAT32
    and word [dskw_oldclus+2], 0
%endif
    jmp dskw_rmbody_n83.entrel  ; with no chain to free (dskw_clok refuses 0)
%endif

; -----------------------------------------------------------------------------
; dskw_sync - make the read-path caches a mount snapshot again (SPEC.md 18.4)
; in:  nothing (the volume just changed under disk_dir / disk_nfiles)
; out: nothing (all registers preserved); CF is NOT propagated - the write
;      already happened, and a mount that now fails is the disk's news, not
;      the write's
;
; Remounting rather than patching is the whole coherence story: disk_dir,
; disk_icons and disk_nfiles stay EXACTLY what a mount produced, so no new
; staleness rule enters the kernel and a written .o88 gets its icon
; harvested for free. It cannot repaint the Disk window (the caller may
; hold the gfx lock) - SPEC.md 22 covers what the user sees.
;
; WHEN that rebuild happens is never "now" any more (SPEC.md 38.2: the
; Standard File dialog was the one thing ON SCREEN drawn from the global
; listing, and it is a Disk window now, painting from its own cache) - it is
; always the debt (SPEC.md 18.4 rule 3). The invariant above is about what
; the snapshot IS, never about how soon: a mount snapshot or nothing at all,
; and the empty-listing-plus-debt this leaves is the second of those - the
; identical state a quiet mount publishes (18.9), paid by the next mount
; that lists (dsk_relist, which paid it, is deleted - SPEC.md 18.4). What
; that buys is every write the user cannot see, and the Control Panel is the
; measured case: 3 mounts and 47 sectors to save SYSTEM.CFG while the user
; is on B:, none of which changed a pixel.
;
; [dsk_keepcwd] is raised for the same reason dsk_chdir raises it, and
; leaving it out was a real bug (SPEC.md 18.4/19.2): a bare disk_mount
; resets [dsk_cwd] to the root BY DESIGN, so every successful write, delete,
; rename or mkdir performed inside a subdirectory silently teleported the
; volume back to the root. The window kept showing a folder it was no longer
; listing, and the next write resolved its name in the root instead - a
; wrong-directory write, not just a display glitch.
; -----------------------------------------------------------------------------
dskw_sync_x:
%ifdef DSK_STREAM
    add word [dsk_mgen], 2      ; a write happened: every READ_SEQ cursor and
                                ; WRITE_SEQ token on the machine goes stale
                                ; (SPEC.md 18.4.8, 18.4.9) -
                                ; here, because the remount below may be
                                ; DEFERRED and the cursor must not wait for it
%endif
    call fmv_mark               ; every Disk window showing THIS folder now
                                ; owes a refresh (SPEC.md 22.8) - marked
                                ; ahead of the batch test, because the folder
                                ; changed whether or not the remount is
                                ; deferred, and a tree copy walks folders
                                ; the single remount at its end has left
    cmp byte [dskw_batch], 0    ; a tree copy remounts ONCE, when it ends -
    jne .defer                  ; not after every one of its files (22.3)
    and word [disk_nfiles], 0   ; ...otherwise publish the EMPTY listing and
                                ; (`and`: the flags it leaves are the `cmp`'s
                                ; above, ZF = 1 and CF = 0 - SPEC.md
                                ; 50.6.13.2's byte. kern_small's spelling
                                ; on every kernel now: size pass vsp1, -1)
    mov byte [dsk_lstale], 1    ; the debt, exactly the state a quiet mount
                                ; leaves (18.9): a wrong listing is worse than
                                ; no listing, and the next listing mount pays
.defer:
    ret

; -----------------------------------------------------------------------------
; dskw_stat - does NAME exist in the current directory? (SPEC.md 18.4)
; in:  SI -> a NUL-terminated 8.3 name
; out: CF=0 = it exists, with AL = its raw attribute byte, BX = its first
;      cluster and DX:CX = its size - and on kern_mega [dsk_ch] the cluster's
;      high word (0 off FAT32, SPEC.md 19.12.3); CF=1 with AX = FERR_NODISK /
;      FERR_NAME
;      / FERR_NOENT / FERR_IO
; clobbers: AX, BX, CX, DX (the outputs), CF
;
; The lookup half of every other operation in this module, published because
; filecp.inc has to ask "would this replace something, and is that something
; a folder?" BEFORE it writes anything - which is the whole overwrite prompt
; (SPEC.md 22.3), and which no existing entry point can answer without also
; doing the thing.
; -----------------------------------------------------------------------------
dskw_stat_x:
%ifdef OS88_REDIR               ; SI for the driver's FSV_STAT alone, which
    push si                     ; may spend every register: the FAT arm's
%endif                          ; dskw_name83n and dskw_find keep it
    push di                     ; (kernel size pass 21, -2 on kern_small)
    cmp byte [dsk_mntok], 1
    jne .nodisk
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3
    cmp byte [dsk_vkind], DVK_FILE
    jne .fat

    ; --- a REDIRECTED volume: ASK (SPEC.md 62.9.1) --------------------------
    ; The 8.3 name is handed over VERBATIM rather than through dskw_name83:
    ; that routine's job is to build the 11-byte padded FAT field a directory
    ; entry is compared against, and there is no directory here to compare it
    ; to. The driver gets the caller's string and answers about it.
    push bp
    mov bp, FSV_STAT
    call drv_fs_call              ; -> AX = the handle, DX:CX = size, BL =
    pop bp                          ; a FAT-style attribute byte
    jc .out                     ; CF = 1 and the driver's AX, as they arrive
    xchg ax, bx                 ; ...and this cell answers BX = the "first
                                ; cluster" and AL = the attributes, so ONE
                                ; instruction puts each where the contract
                                ; says: AX takes the attribute byte in AL,
                                ; BX takes the handle. DX:CX is already the
                                ; size. `mov bx, ax` first would have eaten
                                ; the attribute byte, BL being where it is
    jmp short .out              ; (CF = 0 from the `jc`; xchg writes no flag)
%endif
.fat:
    call dskw_name83n
    jc .badname
    call dskw_find              ; ...which now leaves the 32 raw bytes in
    jc .fail                    ; dskw_raw itself (AX = FERR_* on failure)
    RAW_CLU_LD bx               ; (kern_mega: [dsk_ch] its high word)
    mov cx, [dskw_raw+DSK_R_SIZE]
    mov dx, [dskw_raw+DSK_R_SIZE+2]
    mov al, [dskw_raw+DSK_R_ATTR]
    jmp short .out              ; (CF = 0 from the `jc .fail`)
.badname:
    mov al, FERR_NAME
    SKIPF2                      ; over .nodisk's `mov al` (pass 17, -2)
.nodisk:
    mov al, FERR_NODISK
    cbw                         ; AH = 0: both are under 80h
.fail:
    stc
.out:
    pop di
%ifdef OS88_REDIR
    pop si
%endif
    ret

; -----------------------------------------------------------------------------
; dskw_clbytes - bytes per cluster
; out: AX = [dsk_spc] * 512 (a power of two, <= 32,768 by mount rule 4)
; clobbers: AX (the output), flags
; -----------------------------------------------------------------------------
dskw_clbytes:
    push cx
    mov al, [dsk_spc]           ; AH is NOT cleared, and need not be: a shift
    mov cl, 9                   ; by 9 takes all of it out the top, and its
    shl ax, cl                  ; flags (CF is bit 7, in AL) are the same
    pop cx
    ret

; -----------------------------------------------------------------------------
; dskw_read_at - read one chunk of a file, by BYTE OFFSET (SPEC.md 18.4.4)
; in:  SI -> a NUL 8.3 name, ES:BX -> the buffer, CX = its capacity in bytes,
;      DX:AX = the offset into the file to read from
; out: CF=0 with DX:AX = the bytes delivered, 0 meaning the offset is at or
;      past the end; CF=1 with AX = FERR_*
; clobbers: AX, DX (the outputs), CF - and NOTHING ELSE, DI included:
;      dwf_dskw_read_seq addresses its cursor copy off DI across the call
;      (DWC, below), so a body that spent DI unbanked would corrupt it
;
; The read half of what SPEC.md 22.5's copy has had internally since it was
; written, and what OSAPI_FILE_READ could never express: that call reads a
; WHOLE file into a buffer that must hold it, so the largest file a package
; could touch was the largest claim it could take. A 116KB module on a small
; machine simply could not be opened.
;
; **STATELESS, AND THE OFFSET IS THE WHOLE ARGUMENT.** fcp_rdnext resumes
; through [dsk_chain_end] and three module words, which is right for a caller
; that is the only thing running; it is wrong for a published slot, because
; the loop this exists for is read -> write -> read and the WRITE walks
; directories and the FAT. A resume token living in the kernel would be
; destroyed by exactly the work it is feeding - the same reasoning that made
; OSAPI_FILE_FIND take an ordinal (SPEC.md 19.7.1).
;
; The price is walking the chain from the front on every call, and it is
; smaller than it looks: the walk is FAT lookups, the FAT window is resident,
; and the caller is spending ~24 ms per 512 bytes (PERFORMANCE.md Part 2,
; Set 24; it was 65 at Set 17 and 238 under the AL bug) on the data this is
; handing it. A 116KB file in 32KB chunks is four walks averaging ~116
; clusters - a few hundred word reads against ~5.6 seconds of floppy.
;
; TWO PRECONDITIONS, both refused rather than mis-read, and both the same
; discipline dskw_append carries at the other end: the offset and the
; capacity must each be a whole number of CLUSTERS on kern_small, and of
; SECTORS on kern_big (SPEC.md 18.4.4.2). That is what makes the
; resume point exact and lets one dsk_read_chain call serve a chunk. A caller
; asks OSAPI_FILE_DFREE for the cluster size, which has always answered it.
; The FINAL chunk is the exception the arithmetic makes for itself: the take
; is clamped to what is left of the file, so a tail shorter than a cluster is
; delivered whole and the next call answers 0.
; -----------------------------------------------------------------------------
dskw_read_at_x:
    push bx
    push cx
    push si
%ifdef DSK_STREAM               ; DI is the hot cursor's links (DSK_STREAM)
    push di                     ; and BP the driver's verb (OS88_REDIR):
%endif                          ; with neither, nothing here or below writes
%ifdef OS88_REDIR               ; them - dskw_stat_x, dsk_next_clus_x and
    push bp                     ; dsk_read_chain_x keep both - so kern_small
%endif                          ; banks neither (kernel size pass 21, -4)
    mov [dwr_buf], bx
    mov [dwr_cap], cx
    mov [dwr_off], ax
    mov [dwr_off+2], dx

%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3
    cmp byte [dsk_vkind], DVK_FILE
    jne .fatat
    ; --- a REDIRECTED volume: STAT to a handle, then READAT (62.9.1) --------
    ; dskw_stat_x is redirected too, so this could have fallen through to the
    ; code above and got the right handle and size out of it - and then walked
    ; a cluster chain that does not exist. The branch is here rather than
    ; after the stat because everything between them is FAT arithmetic.
.fsat:
    call dskw_fsstat            ; SI = the name -> AX = the handle, DX:CX =
    jc .out                     ; size; a folder is refused FERR_PROT, as
                                ; everywhere else
    mov [dwr_sz], cx            ; the size, as the FAT arm stores it, so a
    mov [dwr_sz+2], dx          ; READ_SEQ cursor carries it here too
%ifdef FPG_OPS
    mov cx, [dwr_cap]           ; A PHASE, as the FAT arm's read_chain arms
    xor dx, dx                  ; one (SPEC.md 12.8.8): without it [fpg_total]
    call ct_fpg_begin           ; stays 0 and the driver's OSAPI_FS_PROG
%endif                          ; reports fall on the floor, so a copy OFF a
                                ; redirected volume counted only its writes
    mov bx, [dwr_buf]           ; AX is still the handle
    mov dx, es                  ; DX:BX = the buffer, ES being the caller's
%ifndef FPG_OPS                 ; (FPG_OPS: CX is [dwr_cap] already, which
    mov cx, [dwr_cap]           ; fpg_begin keeps) and DX not carrying it
%endif                          ; into the driver
    mov si, [dwr_off]           ; DI:SI = the 32-bit offset, and a driver is
    mov di, [dwr_off+2]         ; free to answer 0 for "at or past the end"
    mov bp, FSV_READAT
    call drv_fs_call              ; -> DX:AX = the bytes delivered
%ifdef FPG_OPS
    call ct_fpg_end             ; (flags and registers kept)
%endif
    jmp short .out              ; CF and DX:AX are already the answer
%else                           ; ...and on kern_small the jump OVER the
    jmp short .fatat            ; answers is all there is: 15 cycles where
%endif                          ; the compare and its taken `jne` were ~36

    ; --- the answers, ABOVE the FAT body so its refusals reach them short ---
.eof:
    xor ax, ax                  ; (CF = 0)
    cwd
    jmp short .out
.badarg:
    mov ax, FERR_NAME           ; a bad ARGUMENT, and FERR_NAME is this API's
    stc                         ; word for that (SPEC.md 20.3)
.err:
.out:
%ifdef OS88_REDIR
    pop bp
%endif
%ifdef DSK_STREAM
    pop di
%endif
    pop si
    pop cx
    pop bx
    ret

.fatat:
    call dskw_clbytes           ; AX = bytes per cluster on this volume
    mov [dwr_clb], ax
    test ax, ax
    jz .badarg                  ; an unmounted volume has no cluster size

%ifdef DSK_STREAM
    xor di, di                  ; DI = 0 (it is pushed above, and nothing
                                ; below reads it but the walk): BX = first
                                ; cluster, DX:CX = the size - or a READ_SEQ
                                ; cursor's, and then DI = 1 (18.4.8). That is
                                ; dwr_stat, written at its one call (pass 17,
                                ; -2); its banner is at the routine's old place
    mov ax, [dsk_mgen]          ; STILL THE SNAPSHOT IT WAS SEEDED IN, on the
    cmp ax, [dwr_c+RSQ_GEN]     ; same volume? then its cluster and size mean
    jne .dwname                 ; what they meant
    mov al, [disk_drive]
    cmp al, [dwr_c+RSQ_VOL]
    jne .dwname
%ifdef OS88_FAT32
    call dwr_hot32              ; [dsk_ch] = its cluster's high word - or
    jc .dwname                  ; the kernel does not hold it (19.12.8)
%endif
    mov ax, [dwr_off+2]         ; (an offset whose index does not fit a word
    cmp ax, [dwr_clb]           ; would overflow the `div` - INT 0, and none
    jae .dwname                 ; is hooked: past the end, the name says so)
    call dwr_cidx               ; HOT, and FORWARD (18.4.8.2): the links from
                                ; +6 are the offset's cluster index less +4's,
                                ; plus one - ONE when the caller left +12
    sub ax, [dwr_c+RSQ_IDX]     ; where the last call put it, more when it
    jc .dwname                  ; moved it on. Back past +6: from the name, as
    inc ax                      ; a cold cursor is (a misaligned offset is
    xchg di, ax                 ; refused below either way). DI = the links
    mov bx, [dwr_c+RSQ_CUR]
    mov cx, [dwr_c+RSQ_SIZE]
    mov dx, [dwr_c+RSQ_SIZE+2]
    jmp short .dwgot            ; CF=0: the cmp above was equal
.dwname:
%endif
    call dskw_stat_x            ; BX = first cluster, DX:CX = the size
.dwgot:
    jc .err
    mov [dwr_sz], cx
    mov [dwr_sz+2], dx

    ; AT OR PAST THE END IS TESTED FIRST, AND THE ORDER IS THE CONTRACT.
    ; A normal answer rather than an error - it is how a caller's loop
    ; terminates - and it has to be decided BEFORE the cluster-alignment
    ; tests below, because the final chunk is exactly what makes the next
    ; offset unaligned. The take is clamped to what is left of the file, so a
    ; tail shorter than a cluster leaves the offset mid-cluster; asked about
    ; that offset, the aligned-offset test answered FERR_NAME and the loop
    ; that had just copied the file whole reported a failure on it. Nothing
    ; is read here, so there is nothing to align: the preconditions exist to
    ; make a resume point exact, and past the end there is no resume.
    mov ax, [dwr_off+2]
    cmp ax, dx
    ja .eof
    jb .inrange
    mov ax, [dwr_off]
    cmp ax, cx
    jae .eof
.inrange:
%ifdef KERN_SMALL
    mov cx, [dwr_clb]           ; a POWER OF TWO (mount rule 4: spc is), so
    dec cx                      ; each remainder below is a mask - dskw_wabody's
%else                           ; test - where it was two `div`s (-6, and
    mov cx, 511                 ; ~300 cycles a call). kern_big's are whole
%endif                          ; SECTORS (18.4.4.2), kern_small's CLUSTERS
    test [dwr_off], cx          ; - the rule this was written to, and a 32 KB
    jnz .badarg                 ; cluster then made a 1.8 KB read cost 64 KB
    mov si, [dwr_cap]           ; of disk and of RAM. A chunk must end where
    test si, cx                 ; the next one starts. (Only the offset's LOW
    jnz .badarg                 ; word can carry a remainder: the mask is
    test si, si                 ; under 65,536.) SI, the stat's name, is
    jz .badarg                  ; spent: the capacity is held in it to the
                                ; take (kernel size pass 18, -4). A capacity
                                ; under one cluster reads nothing
    mov ax, [dwr_sz]            ; take = min(size - offset, capacity)
    mov dx, [dwr_sz+2]
    sub ax, [dwr_off]
    sbb dx, [dwr_off+2]
    or dx, dx
    jnz .wholecap               ; more than 64KB left: the buffer is the bound
    cmp ax, si
    jbe .take
.wholecap:
    mov ax, si
.take:
    mov [dwr_take], ax

    ; --- walk to the cluster holding the offset ------------------------------
    ; offset / cluster_bytes, and one div: a REAL file's quotient fits 16 bits
    ; (a volume holds under 65,525 clusters), but the offset is bounded only
    ; by the entry's size, and a hostile size can overflow it - unguarded.
%ifdef OS88_FAT32
    mov ax, [dwr_off]           ; kern_mega: clusters to skip in 32 bits - a
    mov dx, [dwr_off+2]         ; FAT32 offset/cluster outgrows a word, and a
    mov cx, [dwr_clb]           ; 16-bit `div` would fault (19.12.3)
    call dskw_div32             ; [dskw_skh]:CX, DX = bytes into the cluster
    mov dl, dh                  ; (under 64KB: a cluster is)
    shr dl, 1                   ; DL = its SECTORS (18.4.4.2), DH unread
    or di, di                   ; a HOT cursor: DI links from its cluster
    jz .w32
    mov cx, di
    and word [dskw_skh], 0      ; (dskw_walk32 opens on a `jcxz`)
.w32:
    mov ax, bx                  ; AX:[dsk_ch] = the stat's, or the hot one's
    call dskw_walk32
    jc .rdend
%else
%ifdef DSK_STREAM
    call dwr_cidx               ; AX = clusters to skip: the cursor's own
%else                           ; division, below (kernel size pass 19, -8)
    mov ax, [dwr_off]
    mov dx, [dwr_off+2]
    div word [dwr_clb]          ; AX = clusters to skip
%endif
%ifndef KERN_SMALL
    mov cl, 9                   ; ...and DX the bytes into the one it lands
    shr dx, cl                  ; in: its SECTORS, which dsk_read_chain skips
%endif                          ; in that cluster alone (18.4.4.2) - DL, kept
                                ; through the walk and armed at .atclus
    mov cx, ax
%ifdef DSK_STREAM
    or di, di                   ; ...ONE, from a HOT READ_SEQ cursor's
    jz .walk                    ; cluster, which is the last one the previous
    mov cx, di                  ; call read (SPEC.md 18.4.8) - so its FAT link
.walk:                          ; is this walk's, checked as every link is
%endif
    mov ax, bx                  ; the walk's start, the stat's BX, which
    jcxz .atclus                ; nothing above has touched
.skip:
    call dsk_next_clus_x    ; AX = the next cluster; CF=1 = the
    jc .rdend                   ; chain ended before the size said it would
    loop .skip                  ; ...and a link outside [2, dsk_maxclus] is
                                ; refused by whatever reads it next: the next
                                ; pass's dsk_next_clus_x, or dsk_read_chain_x's
                                ; own range test (FERR_IO either way). It was
                                ; asked here as well, a dskw_clok a cluster
%endif
.atclus:
%ifndef KERN_SMALL
    mov [dsk_csk], dl           ; ARMED ONLY NOW, with the chain read next:
%endif                          ; armed above the walk, a walk that failed
                                ; left it set and the NEXT chain read or
                                ; write anywhere began that many sectors in,
                                ; CF=0 (dsk_next_clus_x keeps DX)
    push ax                     ; THE CLUSTER IS NEVER STORED. It was banked
                                ; in [dwr_clus], which on kern_big IS the
                                ; READ_SEQ cursor's +6 - so a read that FAILED
                                ; handed the caller a cursor whose +6 was
                                ; already the cluster at +12, under a
                                ; generation that still matched, and the
                                ; retry walked one link too far and delivered
                                ; the wrong cluster with CF=0. +6 is the
                                ; wrapper's to write, on success (18.4.8)

    ; --- and read it ---------------------------------------------------------
    ; dsk_read_chain moves whole SECTORS, so a tail shorter than one is
    ; rounded up. That cannot overrun the caller: the capacity is a cluster
    ; multiple, the take is at most the capacity, and a cluster is a whole
    ; number of sectors.
    mov ax, [dwr_take]
    call dsk_bytes_secs_x       ; DX = sectors
    pop ax
    mov bx, [dwr_buf]
    call dsk_read_chain_x
.rdend:                         ; CF=1 = the chain ended early or the read
    mov ax, [dwr_take]          ; failed, FERR_IO both (`mov` keeps CF)
    mov dx, 0
    jnc .rdout
    mov ax, FERR_IO
.rdout:
    jmp .out                    ; (up past the FAT body: not a byte's reach)


;
; -----------------------------------------------------------------------------
; dskw_read_seq - a streaming read, whose place the CALLER keeps (SPEC.md
;                 18.4.8, slot OSAPI_FILE_READ_SEQ; kern_big)
; in:  SI -> a NUL 8.3 name, DX:BX -> the buffer, CX = its capacity (a
;      cluster multiple), ES:DI -> the 16-byte cursor (zeroed, +12 = where to
;      start), in any segment
; out: CF=0 with DX:AX = the bytes delivered (0 = at or past the end) and the
;      cursor advanced past them; CF=1 with AX = FERR_*, the cursor unmoved
; clobbers: AX, DX (the outputs), CF
;
; READ_AT without the walk. The cursor caches what READ_AT recomputes every
; call - the stat by name and the chain walk to the offset, 142 ms a MB on the
; W0 machine - and is TRUSTED ONLY UNDER THE MOUNT GENERATION it was seeded
; in: a committed write and every mount that READS a boot sector bump
; [dsk_mgen] (disk.inc), so a media change, a write, or a navigation on a
; floppy outside a batch make the next call re-seed from the name, silently,
; at the offset the cursor holds. A banked mount (a fixed disk, a quiet hop a
; batch vouches for) does not, and the cursor names no file - which is why
; the caller zeroes it when the file changes (SPEC.md 18.4.8.1). The token
; is the caller's, so the copy loop's writes that §18.4.4 kept statelessness
; for cannot destroy it - they only cost one re-walk.
; -----------------------------------------------------------------------------
%ifdef DSK_STREAM
RSQ_GEN     equ 0               ; the mount generation it was seeded under
RSQ_VOL     equ 2               ; the volume
RSQ_IDX     equ 4               ; FSEQ_OFF's cluster index (18.4.8.2)
RSQ_CUR     equ 6               ; the cluster before FSEQ_OFF's
RSQ_SIZE    equ 8               ; the file's size
FSEQ_OFF    equ 12              ; the offset: the caller's to set (SDK)
FSEQ_SIZE   equ 16
FSEQ_FLG    equ 3               ; the caller's flags (SDK, 18.4.8.3)...
FSEQF_RUN   equ 1               ; ...+16..+23 are a run
FSEQF_MAP   equ 2               ; ...this call maps the file
FSEQ_RUN    equ 16              ; the run: first cluster, last (SDK)
FSEQ_RGEN   equ 20              ; ...and the generation the map answered
FSEQ_XSIZE  equ 22
%if FSEQ_SIZE != 16
  %error "disk.inc seeds [dwr_c] as 16 bytes: FSEQ_SIZE is its size"
%endif

; IT IS READ_AT, with the cursor standing in for READ_AT's two per-call costs:
; [dwr_seq] makes dskw_read_at's stat come from dwr_stat below, which answers
; out of a cursor still valid and marks the walk to be skipped, and this
; wrapper does the bookkeeping READ_AT has no words for - the size, the
; generation, and the cluster one FAT link past what was read.
;
; IT IS ITS OWN FAR ENTRY (SPEC.md 2.6): nothing near-calls it, so the cell
; reaches it by name and it ends in `retf` - the `call`/`retf` pair a separate
; dwf_ stub would add is four bytes that buy nothing.
;
; DWC(n) IS [dwr_c+n] OFF DI, a byte shorter an access than the absolute
; form: the copy-in's `rep movsw` leaves DI one copy past dwr_c, and nothing
; from there to .out moves it (dskw_read_at_x keeps it; BOOT3-PLAN 16.16).
%ifdef DSK_RUN
%define DWC(n) di+(n)-FSEQ_XSIZE
%else
%define DWC(n) di+(n)-FSEQ_SIZE
%endif

; dwr_cidx - AX = the cluster INDEX of the cursor's +12 offset (18.4.8.2),
; DX = the bytes past that cluster's start; clobbers AX, DX, flags. The one
; division READ_AT's forward seek and the wrapper's bookkeeping both make
; ([dwr_off] IS [dwr_c+FSEQ_OFF] under DSK_STREAM, the only build with
; either). DX is the remainder of a power-of-two cluster size, so DX = 0 is
; exactly the old `test` of the offset against [dwr_clb]-1
dwr_cidx:
    mov ax, [dwr_off]
    mov dx, [dwr_off+2]
    div word [dwr_clb]
    ret

%ifdef OS88_FAT32
; dwr_seed32 - READ_SEQ's cursor has no room for RSQ_CUR's high word (SPEC.md
; 19.12.8), so the kernel keeps it beside a copy of the cursor it seeded:
; IDX, CUR and SIZE, the generation and the volume. clobbers: AX, flags
dwr_seed32:
    push si
    push di
    push cx
    push es
    call dwr_shset
    rep movsw
    mov ax, [dwr_c+RSQ_GEN]
    mov [dwr_shg], ax
    mov al, [dwr_c+RSQ_VOL]
    mov [dwr_shv], al
    mov ax, [dsk_chain_end+2]
    mov [dwr_curh], ax
    jmp short dwr_hot32.r
; dwr_hot32 - ...and a HOT cursor in [dwr_c] is trusted only when it is that
; cursor still: CF=0 with [dsk_ch] = its cluster's high word (0 off FAT32);
; CF=1 = another stream was read in between, so walk from the name.
; clobbers: AX, flags
dwr_hot32:
    push si
    push di
    push cx
    push es
    and word [dsk_ch], 0
    call dsk_is32
    jne .ok
    mov ax, [dsk_mgen]
    cmp ax, [dwr_shg]
    jne .no
    mov al, [disk_drive]
    cmp al, [dwr_shv]
    jne .no
    call dwr_shset
    repe cmpsw
    jne .no
    mov ax, [dwr_curh]          ; (AX is clobbered: through it, kern_mega
    mov [dsk_ch], ax            ; size pass 3)
.ok:
    clc
    jmp short .r
.no:
    stc
.r:
    pop es
    pop cx
    pop di
    pop si
    ret
; dwr_shset - the two routines' string operands: DS:SI the cursor's index and
; cluster and size, ES:DI the kept copy, CX its four words, forward (msp3)
dwr_shset:
    push ds
    pop es
    mov si, dwr_c + RSQ_IDX
    mov di, dwr_sh
    mov cx, 4
    cld
    ret
%endif
dwf_dskw_read_seq:
    push bx
    push cx
    push si
    push di
    push es                     ; ...the caller's ES:DI, which is ALSO where
                                ; the cursor goes back to at .out
    push si                     ; THE CURSOR IS COPIED IN AND OUT, so it can
    push cx                     ; live anywhere the caller likes and the buffer
    push ds                     ; can be a segment of its own - a player's ring
    push es                     ; reads every chunk into a different one
    pop ds                      ; (SPEC.md 18.4.8). DS = the cursor's segment,
    pop es                      ; ES = ours; SI is the NAME, which READ_AT
    mov si, di                  ; still needs, and CX the capacity
    mov di, dwr_c
    mov cx, FSEQ_SIZE / 2       ; 16 bytes: every cursor has those...
    cld
    rep movsw                   ; DI = dwr_c + the copy: [DWC(n)] is +n
%ifdef DSK_RUN
    test byte [si+FSEQ_FLG-FSEQ_SIZE], FSEQF_RUN ; ...and the run's 6 ONLY
    jnz .xin                    ; when +3 says the cursor has them (18.4.8.3).
%if FSEQ_XSIZE - FSEQ_SIZE != 6
  %error "the run is three words past a 16-byte cursor: three movsw below"
%endif
    sub si, FSEQ_XSIZE - FSEQ_SIZE ; A 16-byte cursor's 6 past it are not
.xin:                           ; read: on kern_mega it is read through its
    movsw                       ; package's selector, and a cursor ending
    movsw                       ; its bss took a #GP 6 bytes early. Without
    movsw                       ; the flag the three words are its own +10
                                ; to +15 again, read where they were - DI
                                ; still lands on the base DWC needs, and no
                                ; reader looks at +16..+21 without the flag:
                                ; .norun voids +18, and dsk_next_clus_x
                                ; answers nothing off a 0 there (kernel size
                                ; pass 21, -2: the `add di` and its jump)
%endif
    push es
    pop ds                      ; DS = KERNEL_SEG again
    pop cx
    pop si
%ifdef OS88_FAT32
    call dsk_is32               ; FAT32: a run is word pairs, so RUN and MAP
    jne .r16                    ; are refused (SPEC.md 19.12.8)
    test byte [DWC(FSEQ_FLG)], FSEQF_RUN | FSEQF_MAP
    jz .r16
    mov ax, FERR_NAME
    stc
    jmp .out
.r16:
%endif
%ifdef DSK_RUN
    test byte [DWC(FSEQ_FLG)], FSEQF_RUN ; THE CALLER'S RUN (18.4.8.3), held
    jz .norun                   ; only under the map's own snapshot, on the
    mov ax, [dsk_mgen]          ; cursor's own volume: anything else and the
    cmp ax, [DWC(FSEQ_RGEN)]    ; kernel's +18 is 0, which dsk_next_clus
    jne .norun                  ; never matches
    mov al, [disk_drive]
    cmp al, [DWC(RSQ_VOL)]
    je .run
    cmp word [DWC(RSQ_GEN)], 0      ; ...or a COLD cursor, which stats the name
    je .run                         ; on the current volume: a seek's walk is
.norun:                             ; where a run saves the most
    and word [DWC(FSEQ_RUN+2)], 0
.run:
    test byte [DWC(FSEQ_FLG)], FSEQF_MAP
    jnz .map
%endif
    mov es, dx                  ; ES:BX = the caller's DX:BX buffer
    mov ax, [DWC(FSEQ_OFF)]
    mov dx, [DWC(FSEQ_OFF+2)]
    call dskw_read_at_x         ; DX:AX = the bytes, or CF and FERR_*
    jc .out
    add [DWC(FSEQ_OFF)], ax     ; the cursor moves only when bytes arrived
    adc [DWC(FSEQ_OFF+2)], dx
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3
    cmp byte [dsk_vkind], DVK_FILE
    je .out                     ; a REDIRECTED volume (SPEC.md 62.9) serves
                                ; any offset: its cursor is only that. CF=0,
                                ; the compare having been equal
%endif
    push ax                     ; ...otherwise it is trusted under THIS
    push dx                     ; snapshot, on this volume: the LAST cluster
    mov ax, [dsk_chain_end]     ; read, whose one FAT link is the next call's
    mov [DWC(RSQ_CUR)], ax      ; whole walk; +4 the cluster INDEX of +12's
%ifdef OS88_FAT32
    xor ax, ax                  ; kern_mega: an index past a word leaves the
    mov dx, [dwr_off+2]         ; cursor COLD - dwr_cidx's `div` would fault
    cmp dx, [dwr_clb]           ; on it (19.12.8)
    jae .cold
%endif
    call dwr_cidx               ; offset (18.4.8.2), DX what is past it -
    mov [DWC(RSQ_IDX)], ax      ; and non-zero DX is a read that ENDED
    xor ax, ax                  ; MID-CLUSTER (18.4.4.2): the cursor is left
    or dx, dx                   ; cold and the next call walks from the name
    jnz .cold                   ; (`xor` then `or`: AX = 0, ZF = DX's).
    mov ax, [dsk_mgen]          ; The size is already in the cursor:
.cold:                          ; [dwr_sz] IS its field on kern_big, stored
    mov [DWC(RSQ_GEN)], ax      ; by READ_AT from the stat, whichever way it
    mov al, [disk_drive]        ; answered
    mov [DWC(RSQ_VOL)], al
%ifdef OS88_FAT32
    call dwr_seed32             ; ...and the high word, which the cursor has
%endif                          ; no room for, kept here (19.12.8)
    pop dx
    pop ax                      ; After a call that delivered nothing the
    clc                         ; cluster is stale and unread: READ_AT
.out:                           ; answers the end before it walks
    pop es                      ; ...and the cursor goes back where it came
    pop di                      ; from, success or not - to the caller's own
    push di                     ; ES:DI, banked at the door. No flag is
    mov si, dwr_c               ; written from here to the retf, so CF is
    mov cx, FSEQ_SIZE / 2       ; still the answer. 16 bytes back, run or
    cld                         ; none: the run is the caller's, unchanged
    rep movsw
%ifdef DSK_RUN
    mov [si+FSEQ_RUN+2-FSEQ_SIZE], cx ; ...no run outside the call (18.4.8.3)
%endif                          ; (SI = dwr_c + 16, one copy-out past it)...
    mov [si+RSQ_GEN-FSEQ_SIZE], cx ; ...and the KERNEL's copy is left invalid
    pop di                      ; (CX = 0 after the rep): dwr_stat consults
    pop si                      ; it on EVERY READ_AT, and a plain one must
    pop cx                      ; find no cursor there
    pop bx
    retf

%ifdef DSK_RUN
; THE MAP (18.4.8.3): the file's chain walked from the name to its end, or
; until the caller's CX runs (first cluster, last) at DX:BX are written - so a
; FAT with a loop in it ends too, each jump back being a run. AX = the runs
; written, DX = the generation they hold under
.map:
%ifdef OS88_REDIR
    mov ax, FERR_NAME           ; (no clusters on a redirected volume)
    cmp byte [dsk_vkind], DVK_FILE
    stc
    je .out
%endif
    push bp
    push dx                     ; the buffer
    push bx
    push cx                     ; how many runs it holds
    call dskw_stat_x            ; BX = the first cluster
    pop bp                      ; BP = the runs the buffer holds
    pop di
    pop es                      ; ES:DI = the buffer (pops keep CF)
    jc .mout
    xchg ax, bx
    xor dx, dx                  ; DX = the runs written
.mrun:
    call dskw_clok              ; a run starts at a cluster there is: the end
    jc .mdone                   ; of the chain (or an empty file's 0) is not
    mov bx, ax
.mnext:
    mov si, ax
    call dsk_next_clus_x        ; (no run is live: +18 was cleared above)
    jc .mbad
    inc si
    cmp ax, si
    je .mnext                   ; contiguous: the run goes on
    dec si
    xchg ax, bx                 ; BX..SI is a run
    stosw
    xchg ax, si
    stosw
    xchg ax, bx                 ; AX = the next again
    inc dx
    dec bp
    jnz .mrun                   ; ...and the buffer full is the end too
.mdone:
    xchg ax, dx                 ; AX = the runs, DX = the generation the map
    mov dx, [dsk_mgen]          ; holds under - the caller's +20
    clc
.mout:
    pop bp
    jmp .out
.mbad:
    mov ax, FERR_IO
    stc
    jmp short .mout
%endif

; dwr_stat - dskw_read_at's stat: dskw_stat_x's contract (BX = the walk's
; start, DX:CX = the size), from the READ_SEQ cursor's kernel copy while it is
; valid (DI 0 -> 1 then says the walk is ONE link, from the last cluster the
; previous call read), from the name otherwise. A plain READ_AT asks too,
; and finds [dwr_c]'s generation 0, which [dsk_mgen] never is: the wrapper
; leaves it so after every call, and it is seeded so in .text
; (written at dskw_read_at_x's .fatat now, its one caller: pass 17)
%endif

; -----------------------------------------------------------------------------
; dskw_write_seq - a streaming append, whose place the KERNEL keeps and the
;                  caller holds a TOKEN for (SPEC.md 18.4.9, slot
;                  OSAPI_FILE_WRITE_SEQ; kern_big)
; in:  SI -> a NUL 8.3 name, ES:BX -> the bytes, CX = the count (a cluster
;      multiple, but the last), AL = flags (bit 0 = HELD), DI = the token the
;      last call handed back (0, or anything stale, = none); CX = 0 CLOSES
; out: CF=0, AX = 0, DI = the token for the next call; CF=1 with AX = FERR_*
;      and DI as it was. A close touches neither DI nor anything but AX
; clobbers: AX, DI (the outputs), CF
;
; APPEND without the name lookup and without the walk. There is ONE stream
; record, the kernel's (dws_rec): the entry as the lookup found it, where it
; lives, the file's last cluster and its volume, written by every successful
; call. A token is the [dsk_mgen] that call left, and it is the record's
; only key: every WRITE and every mount that re-reads a boot sector moves
; [dsk_mgen] on, and so does the first call of a NEW hold (the one kind of
; call that moves nothing else), so a token equal to it names the stream
; the record describes and no other. A banked hop inside a batch (18.9.3)
; moves nothing, so the join's C: -> A: -> C: every block keeps it; the
; volume is checked as well, the token being the same on either side.
;
; HELD (AL bit 0) writes the data and grows an UNREACHABLE chain - never
; linked to the file, so a FAT flush at any moment puts nothing on the disk a
; crash could make wrong - and the ONE link, the FAT flush and the entry wait
; for dws_commit: at a close, before any other write on the volume, before a
; mount leaves it outside a batch, at a cold call, and at gfx_unlock, which
; is every way the user can reach the drive (18.9.3). The flag is the
; STREAM's: a caller keeps one value for a file's whole life.
;
; THERE IS NO SECOND BODY. This door decides HOT or COLD and dskw_wabody, the
; one append/write-at body, reads [dws_flg]: a cold call is an APPEND, a hot
; one loads the record in place of the lookup and the walk, and HELD changes
; only what .grow does once the data is down. So everything an append
; refuses, WRITE_SEQ refuses the same way, and a redirected volume (SPEC.md
; 62.9) takes it as the append it is.
; -----------------------------------------------------------------------------
%ifdef DSKW_WSEQ
WSQF_HELD   equ 0x01            ; the caller's AL...
WSQF_SYS    equ 0x02            ; ...and a SYSTEM file's permission (18.4.4):
                                ; a hidden + system file may be grown
WSQF_KEEP   equ 0x04            ; ...the hold outlives a WAKE (18.4.9.3), on a
                                ; fixed disk: [dws_keep] is the verdict
WSQF_CKPT   equ 0x08            ; ...and a close that keeps the token HOT
WSQF_HOT    equ 0x40            ; the door's: the token names the record
WSQF_IN     equ 0x80            ; ...and inside a call at all
%ifdef OS88_FAT32
DWS_REC0    equ dskw_raw + DSK_R_CLHI   ; kern_mega: from FstClusHI @20, so the
DWS_RECW    equ 13              ; tail store carries it - @20..31, dskw_dsec,
                                ; dskw_doff and the two DWORD clusters
                                ; (SPEC.md 19.12.3)
%else
DWS_REC0    equ dskw_raw + DSK_R_CLUS   ; the record's run: the entry's head
DWS_RECW    equ 8               ; and size, dskw_dsec, dskw_doff, dskw_prev,
%endif
                                ; dskw_first - ADJACENT for it, and asserted
                                ; where declared

%ifndef KD_BUILD
; dwsf_dskw_write_seq - THE CELL's way in (a door cell), and the kernel's
; writers call the door below it. WSEQF_SYS is a SYSTEM file's permission, so
; it takes OSAPI_FILE_WRITE_SYS's FENCE (SPEC.md 19.6.1): drv_owns_seg on
; the caller's DS, which api_nb banked under the far return api_far built -
; BP, BX, IP, CS, the caller's SI, the caller's DS. A close reads no flag
dwsf_dskw_write_seq:
    jcxz dwf_dskw_write_seq
    test al, WSQF_SYS
    jz dwf_dskw_write_seq
    push bx
    push bp
    mov bp, sp
    mov bx, [bp+API_RN_DSOFF]   ; the caller's DS (SS: the stack's own)
    call drv_owns_seg_x         ; CF = 0: a loaded driver's segment
    pop bp
    pop bx
    jnc dwf_dskw_write_seq
    mov ax, FERR_PROT           ; a package: protected, DI as it was
    retf
%endif
dwf_dskw_write_seq:
    and al, WSQF_HELD | WSQF_SYS | WSQF_KEEP | WSQF_CKPT    ; the CALLER's
    or al, WSQF_IN              ; bits: WSQF_HOT is the door's
    mov [dws_flg], al
    jcxz .close                 ; a CLOSE: the commit, and nothing more
.hot:
    cmp di, [dsk_mgen]          ; the token still names the record...
    jne .cold
    call dws_ours.vol           ; ...on this volume
    jne .cold
    jcxz .ckpt                  ; (a CHECKPOINT's way here, below)
    or byte [dws_flg], WSQF_HOT
    jmp short .go
.close:                         ; A CHECKPOINT (18.4.9.3) is a close whose
    test al, WSQF_CKPT          ; token survives it: the commit stamps the
    jnz .hot                    ; record (WSQF_IN), so after it the record
.cold:                          ; names the file exactly as the disk does and
    call dws_commit             ; the next call may start a NEW hold from it,
    jc .out                     ; hot - for a HOT token only, the pending hold
    jcxz .out                   ; then being this stream's and nobody's else
.go:                            ; (every other write moved [dsk_mgen]). A cold
    mov al, [dws_flg]           ; one is a plain close: a hold ends before a
    and al, WSQF_SYS            ; file is looked up again, its size being the
    mov [dskw_syswr], al        ; lookup's answer, and a close's answer is the
    call dskw_append_x          ; commit's (AX = 0 when nothing was held).
    jc .out                     ; WSQF_SYS is [dskw_syswr], which dskw_wrp
    mov al, [dws_flg]           ; clears on the way out - set on EVERY call,
    and al, WSQF_KEEP           ; so none can leak into the next write. DI as
    jz .keep                    ; it was on a refusal: the record is untouched
    push bx                     ; MAY THE HOLD OUTLIVE A WAKE (18.4.9.3)? Only
    mov bl, [disk_drive]        ; on a FIXED disk: a floppy can be taken out
    call dsk_vol_fixed_x        ; between two callbacks, which is the whole
    pop bx                      ; reason a hold ends with the callback that
.keep:                          ; made it. AL = 1 fixed, 0 removable - and the
    mov [dws_keep], al          ; written volume has a row, so no CF; were it
    xor ax, ax                  ; ever CF=1, AL = WSQF_KEEP is not 1 either
    jmp short .tok              ; the append's answer, which AL just spent
.ckpt:
    call dws_commit             ; the checkpoint: AX = 0 out of the commit
    jc .out
.tok:
    mov di, [dsk_mgen]          ; THE TOKEN: what the call left (`mov`: CF
.out:                           ; stays the answer)
    mov byte [dws_flg], 0       ; `mov`: CF stays the answer
    retf

; dws_load - the record back into what the lookup would have answered: the
; entry's head and size, [dskw_dsec], [dskw_doff] - the rest of dskw_raw is
; NOT the entry, which is why a grow stores only its tail (dskw_ent_tail).
; clobbers: CX, SI, DI, ES - dskw_wrp's banked registers inside the body, and
; dws_commit's own
dws_load:
    mov si, dws_rec
    mov di, DWS_REC0
.mv:
    push ds
    pop es
    mov cx, DWS_RECW
    cld
    rep movsw
    ret

; -----------------------------------------------------------------------------
; dws_commit - end the pending HELD stream: its chain durable, its ONE link,
;              its size (SPEC.md 18.4.9)
; in:  nothing; out: CF=0 (or nothing held); CF=1 with AX = FERR_*
; clobbers: AX, flags - everything else, [disk_drive] and [dsk_cwd] included,
;           as it was: a commit that had to hop to the held volume hops back
;
; It is NOT a second link-and-store: it loads the record and enters the
; append body at .seal, the same link, flush and entry store an append makes
; once its data is down (18.4.7.6's single flush included), once per stream
; instead of once per call. The hold is cleared FIRST, so a failure is not
; retried at every gate and the remount dskw_sync may run cannot re-enter.
; -----------------------------------------------------------------------------
dws_commit:
    xor ax, ax
    xchg al, [dws_hold]
    or al, al
    jz short .none              ; nothing held: AX = 0, CF = 0. SHORT BY
                                ; NAME: .none is an equ 126 bytes on, and
                                ; NASM's passes once settled it long with
                                ; nothing between having moved (+3 and an
                                ; odd `.cold` tail on kern_mega)
    add word [dsk_mgen], 2      ; ANY end of a hold stales every token
                                ; (dws_hlose's rule): a FAILED commit leaves
                                ; the record's size past the linked chain
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov al, [disk_drive]
    push ax                     ; where we stood, to hop back to
    push word [dsk_cwd]
%ifdef OS88_FAT32
    push word [dsk_cwd+2]       ; ...all 32 bits of it
%endif
    mov dl, [dws_vol]
    cmp dl, al
    je .here
    xor ax, ax                  ; the volume's ROOT: the entry is found by
%ifdef OS88_FAT32
    mov [dsk_ch], ax
%endif
    call dsk_chdir_q_x          ; its sector, so any folder of the volume will
    jc .back                    ; do, and inside the batch the hop is banked
.here:
    call dws_load               ; the entry, and [dskw_first] the held head
%ifdef OS88_FAT32
    mov ax, [dws_hlink]         ; the committed last cluster, 0 = empty, or
    and ax, [dws_hlink+2]       ; a -1 DWORD, poisoned (no cluster is that:
    inc ax                      ; the AND is 0FFFFh only then)
    jz .lost
    CLU_LD dws_hlink
%else
    mov ax, [dws_hlink]         ; the committed last cluster, 0 = empty...
    inc ax                      ; ...or 0FFFFh, POISONED (dws_hlose) - before
    jz .lost                    ; the hop or BY it: the chain never reached
    dec ax                      ; the disk, so there is only a stream to
%endif
    call dskw_wabody.seal       ; report lost
    jmp short .back
.lost:
    mov ax, FERR_IO
    stc
.back:
%ifdef OS88_FAT32
    pop cx                      ; [dsk_cwd]'s high word (CX: the pop run's)
%endif
    pop dx                      ; [dsk_cwd] as it was
    pop bx                      ; BL = the volume
    pushf
    push ax
    cmp bl, [disk_drive]
    je .home
    xchg ax, dx
    mov dl, bl
%ifdef OS88_FAT32
    mov [dsk_ch], cx
%endif
    call dsk_chdir_q_x          ; ...back where the caller stood
.home:
    pop ax
    popf
    jmp dskw_find.out           ; ES, DI, SI, DX, CX, BX - its pop run (size
                                ; pass 13); a `pop` writes no flag, so popf's
                                ; CF rides through
.none equ dws_ours.no   ; its neighbour's ret (kernel size pass 16)

; dws_ours - ZF=1: a hold is pending on [disk_drive] and no WRITE_SEQ call is
; running (the word is [dws_hold] = 1 with [dws_flg] = 0 beside it); .vol
; asks only whether [disk_drive] is the record's volume. clobbers: AL, flags
dws_ours:
    cmp word [dws_hold], 1
    jne .no
.vol:
    mov al, [disk_drive]
    cmp al, [dws_vol]
.no:
    ret

; -----------------------------------------------------------------------------
; THE HELD VOLUME'S DIRTY FAT, BANKED ACROSS A HOP (SPEC.md 18.8.5)
;
; The FAT windows are per volume (18.8.1-18.8.4) but the dirty range is one
; pair, so dsk_fatw_park used to WRITE the outgoing volume's dirt - a seek to
; the FAT and back per hop. Every writer but a held stream has flushed by the
; time it returns, so the held volume's is the only dirt a park can meet, and
; one bank holds it: park keeps it with the window, pick gives it back when
; the window is reused. What must not happen is the WINDOW going while its
; dirt is banked, and there are four ways, each answered here:
;   - a SHED takes the claim, or the PIN is evicted from under it: both
;     leave the volume's banked sector 0xFFFF (dsk_fatw_demote,
;     dsk_fatw_evict), so the way back to it is a LOAD, and dws_hload
;     loses the hold there - before anything could be linked into it,
;     because the one thing that links, dws_commit, goes back first;
;   - the volume is RE-READ: the same disk keeps the window and its dirt, a
;     different one loses the hold (dws_hload);
;   - a HIBERNATE zeroes the range: it runs from a menu, and gfx_unlock has
;     committed every hold before any menu can be reached.
; LOSING the hold POISONS it: the stream is abandoned to its last commit,
; and because its dirt never reached the disk, nothing links to it. The
; token goes stale with it, and the cold call that follows meets the poison
; in dws_commit and answers FERR_IO rather than appending past a hole.
; -----------------------------------------------------------------------------

; dws_hpark - CF=0 the dirty range was the held volume's and is banked (the
; live pair cleared); CF=1 = flush it as ever. in: [disk_drive] = the volume
; being left, DL = the one being mounted. clobbers: AX, flags
;
; ONLY WHERE THIS HOP CANNOT TAKE THE WINDOW AWAY. A mounted volume always has
; a window (18.8.3's "no third state"), but when it is the PIN, the incoming
; volume may evict it - and on a machine the heap refused, two volumes do
; that at EVERY hop. So it banks when the incoming volume already has a claim
; of its own, which cannot take anybody's window; otherwise the flush is
; today's, and slower and never lost. (A held volume with a claim of its own
; would be safe to bank either way; it is one test cheaper not to ask, and
; the join's target is the pin in the case that matters - the system disk.)
dws_hpark:
    call dws_ours
    jne .no
    push bx                     ; the incoming volume has a claim of its own
    mov bl, dl                  ; to go to, so it cannot take the held one's
    call dsk_fatw_slot          ; window whichever it is: the pin or a claim
    cmp word [bx+DVOL_MAX*2], 0 ; (never the pin, which only one volume holds
    pop bx                      ; - and if that is the held one, the pin is
    jnz dws_hswap               ; exactly what must not be taken)
.no:
    stc
    ret

; dws_hload - dsk_fatw_pick is about to RE-READ the window of [disk_drive].
; The held volume's, with dirt banked: the hold is LOST. Inside the batch a
; held stream lives in, a hop is a QUIET reuse, so this is a full mount or a
; different disk, and neither can vouch for the banked bytes. clobbers: AX
dws_hload:
    call dws_hmine
    je dws_hlose
    ret

; dws_hret - the window of [disk_drive] is live again: the held volume's
; takes its banked dirt back. out: CF=0. clobbers: AX
dws_hret:
    call dws_hmine
    jne dws_hswap.out
; dws_hswap - exchange the live dirty pair with the bank: EMPTY (0xFFFF, 0)
; is what each side is left holding, so one routine banks and restores.
; out: CF=0. clobbers: AX
;
; EITHER WAY THE HOLD STOPS BEING KEPT (SPEC.md 18.4.9.3): a bank is the one a
; shed can poison, so a WSEQF_KEEP hold whose dirt has been banked since its
; last write commits at the next UI-task unlock, wake or not - and gfx_unlock
; asks one word for it instead of two. The next write sets the verdict again
dws_hswap:
    mov byte [dws_keep], 0
    mov ax, [dsk_fatd0]
    xchg ax, [dws_hd0]
    mov [dsk_fatd0], ax
    mov ax, [dsk_fatd1]
    xchg ax, [dws_hd1]
    mov [dsk_fatd1], ax
.out:
    clc
    ret

; dws_hmine - ZF=1 when [disk_drive] is the held volume and dirt is banked
; for it. clobbers: AX, flags
dws_hmine:
    cmp word [dws_hd0], 0xFFFF
    jne dws_ours.vol

    or al, 1                    ; ZF=0 (AL is anything but zero after it)
    ret

; dws_hlose - the held stream is POISONED: its banked dirt goes with its
; window, and every token goes stale. The hold stays pending, so the first
; commit to meet it - a cold call, a close, the unlock - is the one that
; answers FERR_IO and clears it; nothing it names ever reached the disk, so
; there is nothing to undo. clobbers: flags
;
; Its 0 and 0FFFFh are stored out of AX, banked: a word `mov` from a register
; is three bytes where an `or`/`and` with an immediate is five (kernel size
; pass 23: -3 big, -1 emu and small, -5 mega). AX is kept for .rbfree's
; caller, whose FERR_* it is
dws_hlose:
    push ax
    xor ax, ax
%ifdef DSK_FCC
    mov [dsk_fcvol], al         ; the kept free count moved for that dirt
%endif                          ; (SPEC.md 18.4.10.1)...
    mov [dws_hd1], ax           ; ...and the bank EMPTY, both halves: a stale
    dec ax                      ; top would be swapped into the live range at
    mov [dws_hd0], ax           ; the next park and widen it past the window
    mov [dws_hlink], ax         ; no cluster is 0xFFFF: the poison
%ifdef OS88_FAT32
    mov [dws_hlink+2], ax       ; (nor 0FFFFFFFFh)
%endif
    add word [dsk_mgen], 2
    pop ax
    ret
%endif                          ; DSKW_WSEQ

; -----------------------------------------------------------------------------
; dskw_write_at - write CX bytes at a byte offset: INSIDE what the file has
;                 allocated, or exactly AT its end, in which case it grows
;                 (SPEC.md 18.4.7)
; in:  SI -> a NUL 8.3 name, ES:BX -> the bytes, CX = count (>= 1),
;      DX:AX = the byte offset (a multiple of the cluster)
; out: CF=0 with AX=0; CF=1 with AX = FERR_*
; clobbers: AX (the output), CF
;
; dskw_append - add CX bytes to the END of a file (SPEC.md 18.4.4; OSAPI_FILE_WRITE_AT's append form)
; in:  SI -> a NUL 8.3 name, ES:BX -> the bytes, CX = count (>= 1)
; out/clobbers: dskw_write_at's
;
; ONE BODY, TWO DOORS, and an append is a write-at whose offset is the file's
; size: the append door enters with the offset's high word 0xFFFF, which no
; real offset can carry (no FAT16 volume reaches 4GB), and the body substitutes the
; size once it has the entry in hand. That is what turns the append's own
; precondition - the size must be a whole number of clusters (SPEC.md 18.4.4)
; - into the SAME test the write-at makes on any offset: it must land on a
; cluster boundary. Two bodies used to make that test two ways.
;
; The offset decides which of two exclusive things happens, and DOS's
; window (SPEC.md 96.11.6) is why there is no third:
;
;   INSIDE  - offset + count fits what the file OWNS (its size rounded up to
;             a cluster). Walk to the offset's cluster and write over what is
;             there; no cluster is allocated, no FAT sector is written, and
;             the only thing touched beyond the data is the size word, UP,
;             when the end passes it (18.4.7.2).
;   AT END  - the offset is exactly the allocated end. Allocate and write the
;             new sub-chain, flush, link it to the last cluster (or make it
;             the head of an empty file), flush again, and only then let the
;             entry take the new size - SPEC.md 18.4's commit order in the
;             only shape an append can have: a crash before the commit leaks
;             clusters, which is the failure the rule exists to prefer.
;
; Anything else - past the allocated end, or straddling it - is FERR_NAME. A
; caller that has a partly-full last cluster to top up before it grows makes
; two calls, which is what DOS's window does by construction: its
; last window ends at the size and the first window past it starts at the
; allocated end.
;
; THE TWO GRANULARITIES DIFFER ON PURPOSE. The OFFSET is a cluster multiple
; because that makes the walk exact - offset/cluster clusters to skip and no
; partial-cluster arithmetic - which is dskw_read_at's own rule. The COUNT is
; a SECTOR multiple only while the write is wholly inside the file's size:
; the transfer moves whole sectors, and a count rounded up there would write
; bytes from past the CALLER's buffer over bytes the file owns. At or past
; the size the rounded tail lands on slack, so any count goes (18.4.7.2).
; -----------------------------------------------------------------------------
; (The SYSTEM-file flavour, dskw_append_sys, was its far entry alone until
; kernel size pass 19 withdrew OSAPI_FILE_APPEND_SYS, which had no caller: a
; driver appends to a system file through WRITE_SEQ's WSEQF_SYS.)
dskw_append_x:
    or word [dwr_off+2], -1     ; "at the END": the body reads the size in
                                ; place of an offset (the low word is
                                ; don't-care) - stored straight, ahead of the
                                ; ladder's pushes, so the caller's DX is
                                ; what they bank (kernel size pass 21: -1
                                ; kern_big, -2 kern_small)
%ifndef KERN_SMALL                 ; the offset door is kern_big's (18.4.7.4)
    jmp short dskw_wat
dskw_write_at_x:
    mov [dwr_off], ax           ; THE OFFSET FIRST: dskw_wrp spends DX as the
    mov [dwr_off+2], dx         ; count's high word, and a count here is one
%endif                          ; 16-bit number by contract
dskw_wat:
    push bx
    push cx
    push dx
    xor dx, dx
    mov ax, dskw_wabody
    jmp dskw_wrp

; THE EPILOGUES ARE IN THE MIDDLE, and that is a measured choice rather than
; untidiness: the 8086 has no near `jcc`, so a conditional jump to a label
; past 127 bytes assembles as `jcc short; jmp near` - five bytes for two -
; and this body is 350 of them. With .prot beside the one arm that jumps to
; it and the rest at the half-way mark, every refusal in it is two bytes.
dskw_wabody:
    call dskw_mounted
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3; ZF = redirected
    jne .fat
    mov ax, [dwr_off+2]         ; a REDIRECTED volume (SPEC.md 62.9) has
    inc ax                      ; FSV_APPEND and no write-at verb to pair
    jnz .prot                   ; with FSV_READAT, so an offset has nothing
                                ; to be handed to
    call ct_fpg_begin               ; CX = the count and DX = 0, both exactly
                                ; as the cell was handed them: arm the widget
                                ; as the FAT arm does, so a file-manager copy
                                ; over a cable reports chunk by chunk too
                                ; (SPEC.md 12.8.1). dskw_wrp ends it
    mov dx, es                  ; DX:BX = the bytes, CX = how many - the same
    mov bp, FSV_APPEND          ; three registers this cell was handed
    jmp dskw_fsop
%else
    jnc .fat
%endif
.out:                           ; ...and a `ret` any error can share, AX
    ret                         ; and CF being already the answer
.prot:
    jmp dskw_wbody.prot
.fat:
    call dskw_gate83
%ifdef DSKW_WSEQ
    test byte [dws_flg], WSQF_HOT   ; --- A HOT TOKEN (SPEC.md 18.4.9) ----
    jz .find                    ; the lookup's three answers, from the record
    call dws_load               ; (the door decided, and committed any hold a
    jmp short .args             ; cold call must not look past)
.find:
%endif
    call dskw_find
    jc .out                     ; AX = FERR_NOENT / FERR_IO already
%ifdef DSKW_SYSW
    call dskw_pmask             ; AL = what may not be written here (ZF:
%else                           ; the entry's attribute tested against it)
    test byte [dskw_raw+DSK_R_ATTR], DSKW_PROT  ; (.args spends AX next)
%endif
    jnz .prot
.args:
    call dskw_clbytes           ; --- the arguments, all refused ------------
    mov bx, ax                  ; BX = bytes per cluster for the rest of the
    test ax, ax                 ; arithmetic; nothing between here and the
    jz .badarg                  ; walk touches it. 0 = an unmounted volume
    cmp word [dwr_off+2], 0xFFFF
    jne .have                   ; an APPEND: the offset is the size
    mov dx, [dskw_raw+DSK_R_SIZE]
    mov [dwr_off], dx
    mov dx, [dskw_raw+DSK_R_SIZE+2]
    mov [dwr_off+2], dx
.have:
    dec ax                      ; the offset on a cluster boundary. A power of
    and ax, [dwr_off]           ; two, so the modulo is a mask - and the mask
    jnz .badarg                 ; is under 65,536, so only the LOW word of a
                                ; 32-bit offset can carry a remainder
    call dskw_norm              ; the source becomes seg:0..15 + a segment run
    call dskw_size32            ; ...and [dskw_rem]/[dskw_tail] size it. It
                                ; cannot refuse a 16-bit count
    mov byte [dskw_zapnext], 0  ; dskw_ent_store consumes this and nothing
                                ; clears it: a create that took the end
                                ; marker leaves it set, and the next entry
                                ; store would zap the slot after ITS entry
    mov ax, [dskw_len]
%ifdef KERN_SMALL
    test ax, ax
    jz .badarg                  ; nothing to write is a bad argument here, not
                                ; a no-op: the caller has miscomputed
%endif                          ; ...and on kern_big it is THE FILE ENDS HERE
                                ; (SPEC.md 18.4.7.5), decided at .loose below:
                                ; a count of 0 makes END the offset, so the
                                ; compare that follows is the truncate's own
                                ; "not past the size" test, answered in SI

    add ax, [dwr_off]           ; --- END = offset + count, and it DECIDES ---
    mov [dwr_end], ax           ; whether the tail may be rounded and whether
    mov ax, [dwr_off+2]         ; the size moves (18.4.7.2): SI = 1 when it
    adc ax, 0                   ; passes the size
    mov [dwr_end+2], ax
    xor si, si
    cmp ax, [dskw_raw+DSK_R_SIZE+2]
    jb .strict                  ; end < size
    ja .up
    mov ax, [dwr_end]
    cmp ax, [dskw_raw+DSK_R_SIZE]
    ja .up
    je .loose                   ; ...at the size: loose, and it stays
.strict:
    cmp word [dskw_tail], 0     ; WHOLLY INSIDE THE FILE, so the transfer may
    je .loose                   ; not round: the bytes past the count are the
                                ; file's own and the caller did not give them
.badarg:
    jmp dskw_nbody.badarg       ; FERR_NAME, spelled once
.corrupt:
.ioerr:
    jmp dskw_rdata.corrupt      ; the same answer, spelled once
%ifndef KERN_SMALL
    ; --- A COUNT OF ZERO TRUNCATES (SPEC.md 18.4.7.5) ----------------------
    ; The file keeps offset/cluster clusters - the offset being a cluster
    ; multiple, checked above - and takes the offset as its size. The ENTRY is
    ; written first and the FAT after (18.4, dskw_dbody's order): a crash
    ; between the two leaks the freed clusters rather than leaving an entry
    ; that names clusters somebody else may be handed. Only DOWN: a size past
    ; the file's own is refused, the growing door being the one above.
%ifdef OS88_FAT32
.trunc:                         ; kern_mega: the count in 32 bits, the chain
    or si, si                   ; AX:[dsk_ch] (SPEC.md 19.12.3)
    jnz .tbad
    mov ax, [dwr_off]
    mov [dskw_raw+DSK_R_SIZE], ax
    mov ax, [dwr_off+2]
    mov [dskw_raw+DSK_R_SIZE+2], ax
    call dskw_offdiv            ; [dskw_skh]:CX = the clusters kept
    RAW_CLU_LD ax               ; (flags kept)
    jz .tnone                   ; none: the entry gives up its whole chain
    sub cx, 1                   ; ...else one fewer steps, to the LAST kept
    sbb word [dskw_skh], 0
    call dskw_walk32
    jc .tcor
    push ax                     ; the last kept...
    push word [dsk_ch]
    call dsk_next_clus_x        ; ...the first one freed, or the end mark
    jc .tcor2
    CLU_STX dskw_oldclus        ; ...which dskw_relold frees once the entry
    pop word [dsk_ch]           ; has landed
    pop ax
    mov dx, 0xFFFF              ; the chain ENDS here
    mov [dsk_vh], dx
    call dskw_setfat
    jc .tcor
    jmp dskw_rmbody_n83.entrel
.tcor2:
    pop ax
    pop ax
.tcor:
    jmp .corrupt
.tbad:
    jmp .badarg
.tnone:
    CLU_STX dskw_oldclus        ; the whole chain, and the entry owns none:
    xor ax, ax                  ; @26 and FstClusHI both 0
    mov [dsk_ch], ax
    RAW_CLU_ST ax
    jmp dskw_rmbody_n83.entrel
%else
.trunc:
    or si, si                   ; END (the offset) past the size: refused
    jnz .badarg
    mov ax, [dwr_off]
    mov dx, [dwr_off+2]
    cmp dx, bx                  ; a quotient past 16 bits: only an entry
    jae .corrupt                ; claiming more than any volume holds
    mov [dskw_raw+DSK_R_SIZE], ax
    mov [dskw_raw+DSK_R_SIZE+2], dx
    div bx                      ; the clusters kept - one div, for .in's reason
    xchg cx, ax
    mov ax, [dskw_raw+DSK_R_CLUS]
    jcxz .tnone                 ; none: the entry gives up its whole chain
    jmp short .tloop            ; ...else CX - 1 steps, `loop` counting first
.tskip:
    call dsk_next_clus_x        ; to the LAST cluster kept. A chain shorter
    jc .corrupt                 ; than the entry's size says ends in a value
.tloop:                         ; this refuses on the next step
    loop .tskip
.tlast:
    mov si, ax
    call dsk_next_clus_x        ; ...the first one freed, or the end mark
    jc .corrupt
    xchg ax, si
    mov dx, 0xFFFF              ; setfat keeps 12 bits of it on FAT12
    call dskw_setfat            ; the chain ENDS here
    jc .corrupt
    jmp short .tstore
.tnone:
    mov [dskw_raw+DSK_R_CLUS], cx
    mov si, ax                  ; SI = the first cluster freed, both arms
.tstore:
    mov [dskw_oldclus], si      ; ...which dskw_relold frees once the entry
    jmp dskw_rmbody_n83.entrel  ; has landed: THE COMMIT, then the tail a
%endif                          ; OS88_FAT32
                                ; delete ends in (an end mark frees nothing)
%endif
.up:
    inc si
.loose:                         ; ...at or past the size, where a rounded tail
                                ; lands on slack the file already owns
%ifndef KERN_SMALL
    cmp word [dskw_len], 0      ; a count of 0 arrives here whatever the
    je .trunc                   ; offset, its [dskw_tail] being 0 too
%endif

    ; --- what the file OWNS: its size rounded up to a cluster, in bytes -----
    ; ((size - 1) | (clb - 1)) + 1: clb is a power of two under 65,536, so
    ; the round-up is one OR on the low word, and an EMPTY file comes out
    ; right by wrapping - 0xFFFFFFFF | mask, plus one, is 0. Comparing in
    ; BYTES rather than clusters is what makes the two questions below one
    ; compare each and needs no cluster count at all.
    mov ax, [dskw_raw+DSK_R_SIZE]
    mov dx, [dskw_raw+DSK_R_SIZE+2]
    sub ax, 1
    sbb dx, 0
    mov cx, bx
    dec cx
    or ax, cx
    add ax, 1
    adc dx, 0                   ; DX:AX = the allocated end
    xor bp, bp                  ; BP = 0: the write is INSIDE what is owned...
    cmp dx, [dwr_end+2]
    ja .in
    jb .at
    cmp ax, [dwr_end]
    jae .in
.at:
    inc bp                      ; ...1: it starts exactly AT the allocated end
    cmp dx, [dwr_off+2]
    jne .jbad                   ; past it, or across it: this is not the
    cmp ax, [dwr_off]           ; allocator, and DOS never asks
    jne .jbad
.in:
%ifdef DSKW_WSEQ
    mov ax, [dwr_end]           ; THE NEW SIZE, into the entry now: nothing
    mov [dskw_raw+DSK_R_SIZE], ax   ; below reads the old one, .size stores
    mov ax, [dwr_end+2]         ; it only when it moved, and .stamp keeps
    mov [dskw_raw+DSK_R_SIZE+2], ax ; the entry a HELD call's commit will
                                ; store - so the copy is made once, here
    test byte [dws_flg], WSQF_HOT   ; a hot record KNOWS the last cluster: no
    jz .div                     ; walk at all (BP is 1 - its size is the
    CLU_LD dws_last             ; allocated end, as an append's always is)
    jmp short .atclus
.div:
%endif
%ifdef OS88_FAT32
    call dskw_offdiv            ; kern_mega: clusters to skip in 32 bits - a
                                ; FAT32 file outgrows 65,535 of them, and the
                                ; quotient cannot overflow (19.12.3)
    jz .walk                    ; an empty file owns no cluster to stop on
    sub cx, bp                  ; a grow stops ON the last cluster
    sbb word [dskw_skh], 0
.walk:
    RAW_CLU_LD ax
    call dskw_walk32
    jc .jcor
%else
    mov ax, [dwr_off]           ; clusters to skip. One div: a REAL file's
    mov dx, [dwr_off+2]         ; quotient fits 16 bits (a volume holds under
    div bx                      ; 65,525 clusters), but an APPEND's offset is
    xchg cx, ax                 ; the entry's size, which a hostile disk can
                                ; make overflow it - unguarded here, unlike
                                ; .trunc's (SPEC.md 18.4.7.5)
    jcxz .walk                  ; an empty file owns no cluster to stop on -
    sub cx, bp                  ; the entry's head reads 0 below. Otherwise a
                                ; grow stops ON the last cluster, one step
                                ; short of the count, to link to it

    ; --- the walk: CX clusters along the chain from the head ---------------
.walk:
    mov ax, [dskw_raw+DSK_R_CLUS]
    jcxz .atclus
.skip:
    call dsk_next_clus_x
    jc .jcor                    ; the chain ended before the entry's size said
    call dskw_clok              ; it would
    jc .jcor
    loop .skip
%endif
.atclus:
%ifndef KERN_SMALL                 ; kern_small only ever arrives by the append
    or bp, bp                   ; door, whose offset IS the allocated end, so
    jnz .grow                   ; BP is 1 there and this arm is unreachable

    ; --- INSIDE: the transfer, into clusters the file has -----------------
    mov dx, [dskw_rem]          ; sectors; the walk arms the widget itself
    mov bx, [dskw_src]
%ifdef KERN_MEGA
    push ax                     ; (the cluster)
    mov ax, [dskw_seg]
    call dskw_lsel
    mov es, ax
    pop ax
%else
    mov es, [dskw_seg]
%endif
    mov byte [dsk_chwr], 1      ; dsk_write_chain_x, written at its one
    call dsk_read_chain_x       ; caller: the walk's write arm (pass 17, -4)
    mov byte [dsk_chwr], 0      ; `mov` writes no flag: the CF stands
    jnc .size                   ; CF = 1 a media error, mapped as one: 03h is
                                ; FERR_WPROT here as on every other write path.
                                ; (In reach without FAT32, -2: kernel size pass
                                ; 21. With it nasm writes `jc $+5 / jmp near`,
                                ; the two that stood here)
.jio:
    cmp al, 1                   ; AL = 2 is the CHAIN ending before the size
    jne .jcor                   ; said: corruption, not [dsk_ioerr]'s last
    jmp dskw_ioerr              ; (and possibly stale) transfer status
.jcor:                          ; TWO RELAYS, here where nothing falls in:
    jmp dskw_rdata.corrupt      ; .corrupt and .badarg above are out of short
.jbad:                          ; reach of this arm on kern_big, so its five
    jmp dskw_nbody.badarg       ; refusals were five-byte inverted pairs (-9)
%else
.jcor equ .corrupt              ; ...and in reach on kern_small, which is
.jbad equ .badarg               ; shorter by the INSIDE arm, so no relay there
%endif

    ; --- AT END: allocate, write, flush, link, flush ----------------------
.grow:
    push ax                     ; the last cluster the file owns; 0 = none
%ifdef OS88_FAT32
    push word [dsk_ch]          ; ...all of it
%endif
    mov cx, [dskw_len]          ; arm the widget as dskw_wbody does, so a
    xor dx, dx                  ; file-manager copy reports chunk by chunk
    call ct_fpg_begin
    call dskw_wdata             ; the new sub-chain, allocated and written
    jc .rollback
%ifdef DSKW_WSEQ
    test byte [dws_flg], WSQF_HELD
    jnz .held
%endif
%ifdef OS88_FAT32
    pop word [dsk_ch]
%endif
    pop ax

    ; --- THE SEAL: the new sub-chain durable, then linked, then the size ---
    ; in: AX = the file's last cluster (0 = it was empty), [dskw_first] the
    ; sub-chain's head, dskw_raw the entry. dws_commit calls in HERE with a
    ; held stream's, so a commit is exactly this tail and never a copy of it.
    ;
    ; **ONE FLUSH WHEN ONE SECTOR IS THE WHOLE UPDATE** (SPEC.md 18.4.7.6).
    ; The two flushes keep the link off the disk until the chain it points
    ; into is there - which only a MULTI-sector flush can get wrong. So the
    ; last cluster's own end mark is stored back unchanged first: that puts
    ; its sector (both, for a FAT12 straddle) in the dirty range without
    ; changing a byte, and a range that is still ONE sector holds the link and
    ; every new entry, which a single write lands whole or not at all.
    ; Otherwise the chain goes alone, then the link.
.seal:
    mov si, sp                  ; THE SIZE MOVES, whatever SI said: it always
                                ; does on this arm, and dskw_wdata has just
                                ; spent SI on the source (it is module-
                                ; internal and banks nothing). SP is never 0
    mov dx, DSKW_EOC16          ; the mark it already holds (setfat keeps 12
%ifdef OS88_FAT32
    mov [dsk_vh], dx            ; (28 on FAT32: DX:[dsk_vh])
%endif
    call dskw_setfat            ; bits), stored back UNCHANGED: its sector -
                                ; both, for a FAT12 straddle - joins the dirty
                                ; range, and an empty file's 0 is no store at
                                ; all. No CF test: it fails only when the
                                ; window will not load, and .link's store is
                                ; the same load and answers the same way
%ifdef OS88_FAT32
    call dskw_firstdx           ; DX:[dsk_vh] = the sub-chain's head
    CLU_TAXC or
    jnz .grown
    push word [dsk_vh]          ; the file was empty: the ENTRY takes the head,
    pop word [dsk_ch]           ; FstClusHI with it...
    RAW_CLU_ST dx
    mov [dsk_ch], ax            ; ...and AX:[dsk_ch] the empty file's 0 again
%else
    mov dx, [dskw_first]
    or ax, ax
    jnz .grown
    mov [dskw_raw+DSK_R_CLUS], dx   ; the file was empty: the ENTRY takes the
%endif
.grown:                         ; head, stored at .size after the chain
    mov cx, [dsk_fatd0]         ; **ONE FLUSH WHEN ONE SECTOR IS THE WHOLE
    cmp cx, [dsk_fatd1]         ; UPDATE** (SPEC.md 18.4.7.6): the link and
    je .link                    ; every new entry share it, and one write
                                ; lands them whole or not at all. (A store
                                ; above that MOVED the window flushed the
                                ; chain first, leaving the link's sector
                                ; alone: the same one-sector case.)
    xchg bx, ax                 ; otherwise the chain alone, durable and
    call dskw_flush_x           ; unreached, first (dskw_flush_x keeps BX
    jc .rbdrop                  ; and DX)
    xchg bx, ax
.link:
    call dskw_setfat            ; THE link: last -> first. setfat refuses an
    jc .lnkio                   ; empty file's 0 with CF = 0: no link
    call dskw_flush_x
    jc .out2

    ; --- and the SIZE, if it moved (SPEC.md 18.4.7.2) ---------------------
    ; Only ever UP: a write inside the file leaves the entry alone, and a
    ; grow always passes it, so this is the one store that makes the new
    ; bytes part of the file (18.4) and the head store above rides on it.
.size:
    or si, si
    jz .same
%ifdef DSKW_WSEQ                 ; (the size was copied in at .in)
    call dskw_ent_tail          ; the single sector write that makes those
%else                           ; bytes part of the file (18.4): the head and
    mov ax, [dwr_end]           ; the size, which are all a grow changes -
    mov [dskw_raw+DSK_R_SIZE], ax   ; and all a HOT record or a commit has
    mov ax, [dwr_end+2]
    mov [dskw_raw+DSK_R_SIZE+2], ax
    call dskw_ent_store
%endif
    jc .out2
.same:
    call dskw_sync_x
%ifdef DSKW_WSEQ
    test byte [dws_flg], WSQF_IN
    jnz .stamp                  ; after the sync: the token carries its bump
%endif
    xor ax, ax                  ; ...and CF=0 with it
    ret
.rollback:
    pop cx                      ; the banked last cluster, into a dead register
%ifdef OS88_FAT32
    pop cx                      ; ...both words of it
%endif
.rbfree:                        ; (dskw_wbody's rollback too: one arm, BR-17)
    push ax                     ; **THE HALF-BUILT CHAIN FREED, THEN FLUSHED**
    CLU_LD dskw_first           ; (SPEC.md 18.4's Rollback, 18.4.9.1). Never
    call dskw_free_chain        ; linked, it is this call's alone - and an
                                ; invalidate alone cannot take it back: on a
                                ; FAT longer than the window the scan and the
                                ; links moved the window, dsk_fat_window
                                ; flushed before it evicted, and what it
                                ; flushed is allocated on the disk and
                                ; reachable from nothing. On a DISK FULL that
                                ; was every free cluster the volume had left,
                                ; and it stayed "full" until a repair. Freed
                                ; in RAM, those windows fault back in with
                                ; their links, so the walk frees exactly what
                                ; was built; [dskw_first] = 0 (nothing taken)
                                ; is no walk at all.
    call dskw_flush_x           ; FLUSH it, rather than dropping the window:
    pop ax                      ; for a HELD stream the drop would take the
    jnc .rbkept                 ; held chain's unflushed allocations with it
%ifdef DSKW_WSEQ                ; and the commit would then link the file
    test byte [dws_flg], WSQF_HELD  ; into clusters the disk calls free. Only
    jz .rbdrop                  ; a flush that ALSO fails drops the window,
    call dws_hlose              ; and a HELD stream with it: POISONED, as a
                                ; lost bank is, so its next call answers
                                ; FERR_IO rather than appending past what
                                ; never reached the disk (SPEC.md 18.4.9)
%endif
.rbdrop:
    call dskw_refat             ; drop the half-built sub-chain; it keeps AX
.rbkept:
    stc
.out2:
    ret
.lnkio:                         ; setfat's CF = 1 is a FAT window that would
    jmp dskw_ioerr              ; not load, with AX still a CLUSTER: map it
%ifdef DSKW_WSEQ
    ; --- HELD: an unreachable chain grows; dws_commit links it -------------
.held:
%ifdef OS88_FAT32
    pop word [dsk_ch]
%endif
    pop ax                      ; the file's last cluster, or the held tail
    mov dl, 1
    xchg dl, [dws_hold]
    or dl, dl
    jnz .hmore
    CLU_ST dws_hlink            ; a NEW hold: the link dws_commit will make,
    add word [dsk_mgen], 2      ; ...and a token no older one can equal: the
    jmp short .stamp            ; one call that moves nothing else. Its head
                                ; is [dskw_first], which the record keeps
.hmore:                         ; the held tail -> the new sub-chain: both
%ifdef OS88_FAT32
    call dskw_firstdx
%else
    mov dx, [dskw_first]
%endif
    call dskw_setfat            ; unreachable, so any flush of it is harmless
    jc .lnkio                   ; (and no sync: nothing the disk shows moved)
    CLU_CP dskw_first, dws_hfirst   ; ...and the record goes on naming the
                                ; HELD chain's head, not this call's

    ; --- THE RECORD, after a WRITE_SEQ call that wrote (SPEC.md 18.4.9) ---
    ; the entry's head and size, where it lives, the last cluster, and the
    ; volume; the door hands [dsk_mgen] back as the token
.stamp:
    mov al, [disk_drive]
    mov [dws_vol], al
    mov si, DWS_REC0
    mov di, dws_rec
    call dws_load.mv
    xor ax, ax
    ret
%endif

; -----------------------------------------------------------------------------
; dskw_commit - write the directory entry that switches the file over
; in:  [dskw_new], [dskw_first], [dskw_len]; for a replace, dskw_raw holds
;      the existing entry and [dskw_dsec]/[dskw_doff] locate it; for a
;      create, [dskw_fsec]/[dskw_foff] locate the free slot
; out: CF=0, or CF=1 with AX = FERR_*
; clobbers: AX (the output), CF
; -----------------------------------------------------------------------------
dskw_commit:
    push bx
    push cx
    push si
    push di
    call dskw_now               ; [dskw_date] / [dskw_time] from SPEC.md 37
    mov byte [dskw_zapnext], 0
    cmp byte [dskw_new], 0
    je .patch

    ; a fresh entry: 32 zero bytes, the name, the creation stamps. ARCHIVE is
    ; .patch's, which ORs it onto every file whatever made it - so it is not
    ; stored here as well, and neither is the access date .patch writes
    mov di, dskw_raw
    mov cx, 16
    xor ax, ax
.zero:
    mov [di], ax
    inc di
    inc di
    loop .zero
    mov si, dskw_n83
    mov di, dskw_raw
    call dskw_copy11
%ifdef DSKW_SYSW
    cmp byte [dskw_syswr], 0    ; hidden + system, if the kernel is making
    je .notsys1                 ; one of its own (SPEC.md 19.6)
    mov byte [dskw_raw+DSK_R_ATTR], DSKW_SYSAT
.notsys1:
%endif
    cmp byte [dskw_isdir], 0     ; a folder is ATTR_DIRECTORY and
    je .notdir1                 ; never ARCHIVE (SPEC.md 18.5)
    mov byte [dskw_raw+DSK_R_ATTR], DSKW_DIR
.notdir1:
    mov ax, [dskw_time]
    mov [dskw_raw+DSK_R_CTIME], ax
    mov ax, [dskw_date]
    mov [dskw_raw+DSK_R_CDATE], ax
    call dskw_take_slot         ; adopt the slot dskw_find spotted

.patch:
    mov ax, [dskw_first]
    mov [dskw_raw+DSK_R_CLUS], ax
    mov ax, [dskw_len]          ; the size field is 32 bits, and since
    mov [dskw_raw+DSK_R_SIZE], ax       ; SPEC.md 18.4.1 so is the count
    mov ax, [dskw_lenhi]                ; that reaches it
    mov [dskw_raw+DSK_R_SIZE+2], ax
    mov ax, [dskw_time]
    mov [dskw_raw+DSK_R_WTIME], ax
    mov ax, [dskw_date]
    mov [dskw_raw+DSK_R_WDATE], ax
    mov [dskw_raw+DSK_R_ADATE], ax
    cmp byte [dskw_isdir], 0
    jne .noarch                 ; ORing ARCHIVE onto a directory
    or byte [dskw_raw+DSK_R_ATTR], DSKW_ARCH
.noarch:
    ; ...and the compression hint (SPEC.md 20.14): dskw_czstamp, written at
    ; its one call (kernel size pass 17, -4). Its banner stays below.
    push es
    xor ax, ax                  ; cleared on every path, first: the mark and
    mov [dskw_raw+DSK_R_CZM], ax    ; the high byte are one word, and the
    mov [dskw_raw+DSK_R_CZL], ax    ; accumulator is 8 bytes where two
                                ; `mov word [m], 0` are 12 - AND it goes on
                                ; paying below. The zero has to survive as
                                ; far as `.look`, which is why nothing
                                ; between here and there spends AX
%ifndef DSKW_DIRMOD
    xchg al, [dskw_isdir]       ; ...and THE FOLDER FLAG IS SPENT HERE, its
                                ; last reader: AL = it, the flag 0 again on
                                ; every way out of the commit, so dskw_mkbody
                                ; neither clears it after nor on its rollback
                                ; (kernel size pass 21). AH is still 0
%endif
%ifdef OS88_FAT32
    call dsk_is32               ; FAT32: @12/@13 cleared and NO hint (SPEC.md
    jne .czgo                   ; 19.12.6) - @20 is FstClusHI, written here,
    mov ax, [dskw_first+2]      ; after the clear
    mov [dskw_raw+DSK_R_CLHI], ax
    jmp short .czout
.czgo:                          ; (AX is the clear's 0, or the flag in AL:
%endif                          ; the `xor` that stood here re-zeroed a
                                ; register nothing had spent - pass 21, -2)
%ifdef DSKW_DIRMOD
    cmp [dskw_isdir], al        ; `cmp [m], al` is 4 bytes where `cmp byte
%else                           ; [m], 0` is 5
    test al, al
%endif
    jne .czout                  ; a folder has no bytes to look at
    cmp [dskw_lenhi], ax
    jne .look                   ; a file over 64KB is still a candidate: it is
    cmp word [dskw_len], DSK_CZ_HDR ; only this kernel's READ path that caps
    jbe .czout                  ; there (SPEC.md 20.14.2), and a hint written
.look:                          ; now outlives the cap
%ifdef KERN_MEGA
    mov ax, [dskw_seg]          ; (AX is spent: dskw_czhdr writes it before
    call dskw_lsel              ; reading it, and this routine clobbers it)
    mov es, ax
%else
    mov es, [dskw_seg]
%endif
%ifndef KERN_MEGA
    mov bx, [dskw_src]
%else
    mov bx, [dskw_czsrc]        ; byte 0 as dskw_wdata banked it: a high
                                ; buffer's write has moved [dskw_src] past
                                ; the file, and a stamp read there ran off
                                ; FTPD's selector (KERN-MEGA-PLAN 14.27)
%endif
    call dskw_czhdr
.czout:
    pop es
    call dskw_ent_store         ; CF + AX
    jmp dskw_ent_store.pdi      ; DI, SI, CX, BX: its pop run (size pass 13)

; -----------------------------------------------------------------------------
; dskw_czstamp's design - set, or clear, the compressed-file hint (SPEC.md 20.14)
; in:  dskw_raw = the entry about to be stored; [dskw_seg]:[dskw_src] = the
;      bytes being written, [dskw_len]/[dskw_lenhi] = how many
; clobbers: AX, BX, CX, flags - BX and CX being what dskw_commit, its one
;           caller, pops back on its way out
;
; THE HINT IS DERIVED FROM THE BYTES and never propagated from another entry,
; which is what makes it unable to describe a different file: a save, a
; file-manager copy and a package's own write all arrive here with the file's
; first sector in hand, so all three get it right without knowing it exists.
; CLEARING IS THE HALF THAT MATTERS MOST - a plain file landing on a
; compressed one's slot has to take the mark off, or that slot goes on
; describing a file which is no longer there.
;
; Only dskw_wbody and the mkdir path reach dskw_commit, so this can never see
; an APPEND's later chunk: [dskw_src] is byte 0 of the file every time it runs.
; -----------------------------------------------------------------------------
; (written at dskw_commit's .noarch now - its one caller: kernel size pass
; 17. BX and CX are what dskw_commit pops back on its way out.)

; -----------------------------------------------------------------------------
; dskw_czknow - is dskw_raw's file compressed? The hint, and the FILE when the
;               directory did not say (SPEC.md 20.14.6)
; in:  dskw_raw's entry as dskw_find or dskw_stat left it (DSK_R_CLUS its first
;      cluster, or the driver handle .fsread banks there)
; out: the flags of `cmp al, LZ_LZB` on the hint's mark less DSK_CZ_MARK, so
;      BE = compressed and the hint in dskw_raw holds U, A = plain
; clobbers: AL when the hint is there; AX, BX, CX, DX and ES when it sniffs
;
; THE ONE PLACE THE HINT IS JUDGED ON THE WAY IN: the read (dskw_rbody), its
; redirected arm, and drv_find - which sizes every driver's and every
; module's claim, and used to read the hint and believe its absence. A
; driver copied onto the system disk by a host tool carries no hint, so the
; claim was the PACKED size and the read refused it FERR_BIG: the driver
; simply never loaded (tests/lzdrv.py --nohint). A file WITH a hint costs the
; same one compare it always did.
; -----------------------------------------------------------------------------
dskw_czknow:
%ifdef OS88_FAT32
    call dsk_is32               ; FAT32: @12/@13 are not a hint there (SPEC.md
    jne .k16                    ; 19.12.6) - the file is always asked
    and word [dskw_raw+DSK_R_CZM], 0
    jmp short .sniff
.k16:
%endif
    call .judge
    jbe .out                    ; the directory said, and it said compressed
.sniff:
    call dskw_czsniff           ; ...or it said nothing: ask the file, and
.judge:                         ; judge again on whatever that wrote
    mov al, [dskw_raw+DSK_R_CZM]    ; the mark LESS its format (SPEC.md
    sub al, DSK_CZ_MARK             ; 20.14.1), so 0xA4 and 0xA5 pass
    cmp al, LZ_LZB
.out:
    ret

; -----------------------------------------------------------------------------
; dskw_czsniff - ask the FILE, when the directory did not say (SPEC.md 20.14.6)
; in:  dskw_raw's entry, with the hint already read as ABSENT, and
;      DSK_R_CLUS holding its first cluster or its driver handle
; out: nothing; the hint in dskw_raw when the file's own header says 'CZ'
; clobbers: AX, BX, CX, DX, ES, flags - both call sites reload everything
;           they want from memory at `.sniffed`, so there is nothing to save
;
; THE HINT IS A CACHE AND THIS IS THE MISS PATH. `disk.inc` has said since it
; was written that a foreign tool may drop those four bytes and that the read
; path checks the file's own header too - and it did not: `dskw_czexp`
; VALIDATES the hint, it never DISCOVERS compression, so a file copied in by
; DOS, or onto a volume with no directory entry to carry a hint at all,
; reached the application as packed bytes.
;
; **IT COSTS NO EXTRA `int 13h` ON A FILE THAT HAS A HINT**, because it is not
; called for one - and on a file that has not, it costs none either: the peek
; is a one-sector `disk_read`, SPEC.md 18.95's cache fills the slot to the end
; of the track, and `dskw_rdata`'s first sector comes straight back out of it.
; The one case that pays is a hintless file opened while `MEM_P_DIRW` has been
; shed and stayed shed, and that is one sector, once, on OPEN and not on a
; listing.
;
; A redirected volume has no directory entry at all, so this is the ONLY thing
; that can tell it - and neither transport is spelled here: dsk_peek_x
; (SPEC.md 20.14.6.2) is that, shared with the loader's header peek and the
; icon harvest's. It FALLS THROUGH into the judgement below rather than
; calling it, which is what the two halves being adjacent is for.
; -----------------------------------------------------------------------------
dskw_czsniff:
    RAW_CLU_LD ax                   ; the first cluster - or, on a redirected
                                    ; volume, THE HANDLE, which .fsread banks
                                    ; in the same cell precisely so that this
                                    ; routine never learns the difference
    mov cx, DSK_CZ_HDR
    call dsk_peek_x             ; ES:BX = the bytes, AX = how many arrived
    jc dskw_czhdr.no            ; ...and CX the count that was asked for, so
    cmp ax, cx                  ; the compare costs 2 bytes and not 3
    jne dskw_czhdr.no           ; a file shorter than the header is not one
                                ; ...and falls through

; -----------------------------------------------------------------------------
; dskw_czhdr - a file's first bytes -> the hint (SPEC.md 20.14.6)
; in:  ES:BX = at least DSK_CZ_HDR bytes of the file, from its byte 0
; out: nothing; the hint in dskw_raw is written only when the bytes say 'CZ'
; clobbers: AX, CX, flags
;
; FACTORED OUT OF dskw_czstamp because the READ path needs the same judgement
; from a different place (SPEC.md 20.14.6): the writer has the bytes in hand
; and the reader has to go and get them, and what they do with them once they
; have them is the same six stores. The CLEARING stays in the stamper - that
; is the writer's half, and a reader that cleared would erase a hint it is
; about to want.
; -----------------------------------------------------------------------------
dskw_czhdr:
    cmp word [es:bx], DSK_CZ_MAG
    jne .no
    mov al, [es:bx+2]
    cmp al, LZ_LZB
    ja .no                      ; a format no decoder in this kernel has
    mov cx, [es:bx+6]           ; the unpacked size, high word - of which the
                                ; hint holds a BYTE, 16MB being past any
                                ; volume here. A size that does not fit, or is
                                ; no bigger than the file, is stamped as it
                                ; comes: the READ refuses either as FERR_IO,
                                ; which is the right verdict on a header that
                                ; is not describing its file, and saying it
                                ; here as well cost 20 bytes
    mov [dskw_raw+DSK_R_CZH], cl
    mov cx, [es:bx+4]
%ifdef OS88_FAT32
    mov [dskw_czl], cx          ; U's low word where FAT32 can hold it: @20
    call dsk_is32               ; is FstClusHI there (19.12.6), so the hint
    je .nolo                    ; cell is left alone and dskw_czlget reads
%endif                          ; this one
    mov [dskw_raw+DSK_R_CZL], cx
.nolo:
    add al, DSK_CZ_MARK             ; ...and the FORMAT rides in the mark
    mov [dskw_raw+DSK_R_CZM], al    ; (SPEC.md 20.14.1)
.no:
    ret

; -----------------------------------------------------------------------------
; dskw_find - locate a directory entry, and the first free slot on the way
; in:  dskw_n83 = the 11-byte raw name to match
; out: CF=0 - found: [dskw_dsec] = its sector LBA, [dskw_doff] = its offset
;      within that sector. CF=1 with AX = FERR_NOENT (scanned to the end)
;      or FERR_IO. Either way [dskw_fsec]/[dskw_foff] hold the first
;      reusable slot (FFFFh in fsec = none) and [dskw_fend] says whether
;      that slot is the 0x00 end-of-directory marker.
; clobbers: AX (the output), CF
;
; The scan follows SPEC.md 19's species rules, including the one that
; matters most here: a 0x00 first byte ends the directory, so nothing past
; it is ever matched OR reused.
; -----------------------------------------------------------------------------
dskw_find:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    or word [DSKW_FNONE], -1        ; NONE, in the HIGH word: no directory
                                ; sector's LBA reaches FFFFxxxxh, and a low
                                ; word of FFFFh is an ordinary one past
                                ; 32MB (SPEC.md 18.7.5)
    mov byte [dskw_fend], 0
    push ss
    pop es
%ifdef OS88_DRIVERS
    call dsk_dirw_cwd           ; the CURRENT directory, not the root
%else
    mov ax, [dsk_cwd]           ; the CURRENT directory, not the root
    call dsk_dirw_start_x ; (SPEC.md 19.2 - one walker, both shapes)
%endif
.sector:
    call dsk_dirw_get_x ; dsk_secbuf = the next sector (19.2.1)
    jnc .secok
    jz .noent                   ; the directory ended
    jmp short .ioerr
.secok:
    mov [dskw_cursec], ax       ; ...and its high word is the walker's
                                ; [dsk_c2hi], which nothing moves before the
                                ; next sector: dskw_hit and dskw_mark_free
                                ; read it there (SPEC.md 18.7.5)
    mov si, dsk_secbuf
    mov cx, 16                  ; entries per sector
.entry:
    mov al, [es:si]
    test al, al
    jz .endmark
    cmp al, 0xE5
    je .free
    mov al, [es:si+DSK_R_ATTR]
    and al, 0x3F
    cmp al, 0x0F
    je .next                    ; an LFN entry: never matched, never reused
    push cx                     ; THE NAME COMPARE: ES:SI's 11 name bytes
    push si                     ; against dskw_n83, ZF = 1 identical - its
    mov di, si                  ; one caller's, so a call and a return less
    mov si, dskw_n83            ; an entry (it was dskw_cmp, kernel size pass
    mov cx, 11                  ; 12: -4). DI holds nothing here (dskw_hit
    cld                         ; and dskw_mark_free set it), and the raw
    repe cmpsb                  ; name is the ES-side operand
    pop si
    pop cx
    jne .next
    call dskw_hit               ; found - and TAKE THE ENTRY WHILE IT IS HERE.
                                ; dsk_secbuf holds this very sector - we read
    clc                         ; it two instructions ago - and every
    jmp short .out              ; caller that succeeds here wanted these 32
                                ; bytes next. dskw_ent_load used to re-read
                                ; the sector to get them, which on the field
                                ; machine is a whole REVOLUTION: the trace of
                                ; a 16KB read showed LBA 5 twice, 199 ms of a
                                ; 2,090 ms read, and a third of the cost of
                                ; opening a small file (SPEC.md 18.4.3).
                                ; Copying here rather than caching the buffer
                                ; is what makes it safe: there is no window in
                                ; which dsk_secbuf could be reused, so there
                                ; is no invalidation anybody can forget.
.free:
    call dskw_mark_free         ; ...unless an earlier slot already won
    jmp short .next
.endmark:
    call dskw_mark_free
    jne .noent                  ; ZF = 0: an earlier slot had won
    mov byte [dskw_fend], 1     ; this slot IS the end-of-directory marker
    jmp short .noent
.next:
    add si, 32
    loop .entry
    jmp short .sector
.noent:
    mov ax, FERR_NOENT
    stc
    jmp short .out
.ioerr:
    call dskw_ioerr             ; ...which sets CF itself
.out:                           ; ...AND FIVE OTHER ROUTINES' POP RUN: the
    pop es                      ; ones that push this order jump to .out,
.pdi:                           ; .pdi, .psi or .pdx (a `pop` writes no flag,
    pop di                      ; so each one's CF rides through). kernel.asm's
.psi:                           ; kretc_* ladder pops AX too, which none of
    pop si                      ; these may
.pdx:
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; dskw_hit - a scan's MATCH: publish where the entry is and take its 32 bytes
; in:  SI -> the entry inside dsk_secbuf, [dskw_cursec] = that sector (and
;      [dsk_c2hi] its high word, the walker's, SPEC.md 18.7.5)
; out: [dskw_dsec]/[dskw_doff] = its location, dskw_raw = the whole entry
; clobbers: AX, CX, DI, flags
;
; dskw_find and dskw_rt_scan each carried this. Once a scan, on its hit - not
; once an entry - so the per-entry loops are exactly as they were. 32 and not
; 11: dsk_copy_in halves the count into words, so 11 would drop a byte.
; -----------------------------------------------------------------------------
dskw_hit:
    mov di, dskw_dsec
    call dskw_here
    mov di, dskw_raw
    mov cx, 32
    jmp dsk_copy_in_x

; -----------------------------------------------------------------------------
; dskw_mark_free - record the current scan position as the free slot,
;                  unless one is recorded already
; in:  [dskw_cursec] and [dsk_c2hi], SI -> the entry inside dsk_secbuf
; out: ZF = 1 and [dskw_fsec] / [dskw_foff] set; ZF = 0 = an earlier slot won
; clobbers: AX, DI, flags. Both calls are dskw_find's, where neither holds
;      anything: DI is loaded afresh for each entry's name compare, and AX is
;      either the entry byte the loop reloads or answered over at .noent - so
;      the bank that was here kept nothing (kernel size pass 18, -4)
; -----------------------------------------------------------------------------
dskw_mark_free:
    cmp word [DSKW_FNONE], 0xFFFF   ; the FIRST free slot wins: both callers
    jne .out                    ; asked this before calling (size pass 10, -3)
    mov di, dskw_fsec
    call dskw_here
    cmp ax, ax                  ; ZF = 1: this slot was taken
.out:
    ret

; -----------------------------------------------------------------------------
; dskw_here - store the scan's position as a {sector, offset} record
; in:  DI -> dskw_dsec or dskw_fsec (each is followed by its offset word),
;      SI -> the entry inside dsk_secbuf, [dskw_cursec] = that sector and
;      [dsk_c2hi] its high word - the walker's, which nothing between the
;      sector's read and here moves (SPEC.md 18.7.5)
; clobbers: AX, flags
;
; dskw_hit and dskw_mark_free each carried this, for the two records
; dskw_ent_store and dskw_take_slot read
; -----------------------------------------------------------------------------
%ifdef OS88_BIGVOL
DSKW_LBASZ   equ 4             ; bytes of an LBA cell (LBARES)
%else
DSKW_LBASZ   equ 2
%endif
dskw_here:
    mov ax, [dskw_cursec]
    mov [di], ax
%ifdef OS88_BIGVOL
    mov ax, [dsk_c2hi]
    mov [di+2], ax
%endif
    mov ax, si
    sub ax, dsk_secbuf
    mov [di+DSKW_LBASZ], ax
    ret

; -----------------------------------------------------------------------------
; dskw_copy11 - copy an 11-byte raw name inside the kernel segment
; in:  SI = source, DI = destination
; out: nothing; preserves all registers
;
; THE COUNT IS IN HERE, not at the seven call sites: every one of them moves
; a raw 8.3 name and every one of them used to spell `mov cx, 11` first. That
; also makes CX genuinely preserved, where before the sites left it holding
; 11 - two of the seven are inside a loop whose counter that was.
;
; ES belongs to the caller's buffer here and is not this routine's to
; reload; disk.inc's dsk_ncopy banks it around its string move, and it is the
; same body four files each used to carry.
; -----------------------------------------------------------------------------
; dskw_rawn83 / dskw_rtn83 - dskw_copy11 INTO dskw_n83, from dskw_raw or from
; dskw_rt_name: dskw_rmtree's four `mov si / mov di / call` triples
; (size pass 10, -13). SI and DI come back as those sites left them
; -----------------------------------------------------------------------------
dskw_copy11:
    push cx                     ; banked HERE and popped by dsk_ncopy's own
    mov cx, 11                  ; tail, so the caller's CX comes back (pass
    jmp dsk_ncopy.held          ; 17, -2)

; -----------------------------------------------------------------------------
; dskw_take_slot - adopt the directory slot dskw_find spotted (SPEC.md 19.2)
; in:  [dskw_fsec]/[dskw_foff]/[dskw_fend], as dskw_find left them
; out: [dskw_dsec]/[dskw_doff]/[dskw_zapnext], which is what dskw_ent_store
;      reads
; clobbers: AX.  Both callers overwrite AX immediately - dskw_commit's
;      `.patch` reloads it and fcp_relink's next act is dskw_ent_store, whose
;      AX is an OUTPUT - so it is not banked
;
; Taking the 0x00 terminator means the next entry must be zeroed to remain
; one, which is what [dskw_zapnext] carries.  Written out twice until size
; pass 2: dskw_commit above and filecp.inc's fcp_relink, whose copy carried
; these same two comments - which is the tell.  Both are `.cold`, so near.
; -----------------------------------------------------------------------------
dskw_take_slot:
    mov ax, [dskw_fsec]
    mov [dskw_dsec], ax
%ifdef OS88_BIGVOL
    mov ax, [dskw_fsec+2]
    mov [dskw_dsec+2], ax
%endif
    mov ax, [dskw_foff]
    mov [dskw_doff], ax
    mov al, [dskw_fend]
    mov [dskw_zapnext], al
    ret

; -----------------------------------------------------------------------------
; dskw_ent_store - write dskw_raw back into its directory sector
; in:  dskw_raw, [dskw_dsec], [dskw_doff], [dskw_zapnext]
; out: CF=0, or CF=1 with AX = FERR_*
; clobbers: AX (the output), CF
;
; Read-modify-write of the whole sector, and the read is done HERE rather
; than trusted from an earlier one: dsk_secbuf is shared scratch, and
; writing back a stale copy would resurrect neighbouring entries from some
; other sector. [dskw_zapnext] keeps the end-of-directory marker alive when
; the entry being written took its place.
; -----------------------------------------------------------------------------
%ifdef DSKW_WSEQ
; dskw_ent_tail - dskw_ent_store for the entry's LAST SIX BYTES: its head and
; its size, which are all a grow changes (SPEC.md 18.4.9) and all WRITE_SEQ's
; record keeps. Same in, out and clobbers
dskw_ent_tail:
    push bx
%ifdef OS88_FAT32
    mov bx, 0x0600 + DSK_R_CLHI ; kern_mega: from FstClusHI @20 - the record
%else                           ; holds @20..31 whole (DWS_REC0)
    mov bx, 0x0300 + DSK_R_CLUS ; BH = words, BL = where they start
%endif
    jmp short dskw_ent_store.go
%endif
dskw_ent_store:
    push bx
%ifdef DSKW_WSEQ
    mov bx, 0x1000              ; the whole entry: 16 words from byte 0
.go:
%endif
    push cx
    push si
    push di
    push es
    push ss
    pop es
%ifdef DSKW_WSEQ
    push bx                     ; (DSK_RD1D names its LBA in BX)
%endif
    DSK_RD1D dskw_dsec          ; all 32 bits of it (SPEC.md 18.7.5)
%ifdef DSKW_WSEQ
    pop bx                      ; `pop` leaves CF alone
%endif
    jc .ioerr
%ifdef DSKW_WSEQ
    xor cx, cx
    xchg cl, bh                 ; CX = the words, BX = the byte offset
    lea si, [bx+dskw_raw]       ; DS = kernel, ES = LOW_SEG: a plain movsw
    mov di, dsk_secbuf          ; (an OFFSET, the ES side: no lea through
    add di, bx                  ; a LOW_SEG label - SPEC.md 2.1)
%else
    mov si, dskw_raw            ; DS = kernel, ES = LOW_SEG: a plain movsw
    mov di, dsk_secbuf
    mov cx, 16
%endif
    add di, [dskw_doff]
    cld
    rep movsw
%ifdef DSKW_WSEQ
    or bl, bl                   ; a TAIL store is never a new slot's: no zap,
    jnz .write                  ; whatever a failed create left in the flag
%endif
    cmp byte [dskw_zapnext], 0
    je .write
    mov ax, [dskw_doff]
    add ax, 32
    cmp ax, 512
    jae .write                  ; the next slot is the next sector's, which
    add ax, dsk_secbuf          ; has never been written and is already 00
    mov di, ax
    mov byte [es:di], 0
.write:
    DSK_WR1D dskw_dsec
    jnc .out                    ; CF = 0, and the read's failure falls in:
.ioerr:
    call dskw_ioerr             ; ...which sets CF itself
.out:
    pop es
.pdi:                           ; ...and dskw_commit's and dskw_read_x's pop
    pop di                      ; run too (size pass 13): DI, SI, CX, BX
    pop si
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; dskw_alloc - claim one free cluster (SPEC.md 18.4)
; in:  nothing ([dsk_rover] is the scan hint)
; out: CF=0, AX = the cluster, ALREADY marked end-of-chain in the snapshot;
;      CF=1 and AX = 0 = no free cluster; CF=1 and AX = 0xFFFF = the mark could
;      not be written, which is an I/O failure and not a full disk
; clobbers: AX (the output), BX, CX, DX, DI, ES, flags. Its two callers spend
;      all of them on every path after it - dskw_mkclus says so in its own
;      header, and dskw_wdata's walk (dskw_xclus, dskw_one) writes each before
;      it reads it, round the loop too - so the banks of BX/CX/DX round the
;      body and of DI/ES round the FAT16 search kept nothing anybody read
;      (kernel size pass 21, -11)
;
; Marking it on the spot is what makes a multi-cluster chain safe to build:
; the next call cannot hand the same cluster out again, whatever happens in
; between. It also means allocation can fail for a REASON OTHER THAN SPACE,
; and the two must not be reported as one: a disk that answered an I/O error
; while there were thousands of free clusters on it used to say 'Disk full',
; which sends the user to delete files that were never the problem.
; -----------------------------------------------------------------------------
dskw_alloc:
%ifdef OS88_FAT32
    cmp byte [dsk_fattype], 2   ; FAT32: AX:[dsk_ch], below (SPEC.md 19.12.7)
    jne .a16
    jmp dskw_alloc32            ; ...its answer is ours
.a16:
    and word [dsk_ch], 0        ; a FAT12/16 cluster is a word (`and`: the
                                ; `cmp` at .try writes every flag first)
%endif
    mov cx, [dsk_maxclus]
    dec cx                      ; candidates: clusters 2..maxclus
    mov ax, [dsk_rover]
.try:
    cmp ax, [dsk_maxclus]       ; wrap the rover into range: past the last
    ja .wrap                    ; cluster or below the first, both are 2
    cmp ax, 2
    jae .check
.wrap:
    mov ax, 2
.check:
    cmp byte [dsk_fattype], 0   ; FAT16: A WINDOW AT A TIME (SPEC.md 18.4.10)
    jne .scan
.one:
    push ax
    call dsk_next_clus_x
    jc .skip
    test ax, ax
    jz .got                     ; 0 = free
.skip:
    pop ax
    inc ax
    loop .try
    jmp short .nospace
.got:
    pop ax                      ; AX = the free cluster
.got1:
    mov dx, DSKW_EOC16          ; ...on FAT12 too: dskw_setfat keeps the low
                                ; 12 bits there, which is DSKW_EOC12 exactly
    call dskw_setfat            ; the EOC mark. A cluster we could not MARK is
    jc .iofail                  ; not a cluster we have taken - reporting it as
                                ; allocated hands the same one out again on the
                                ; next call, which is the cross-link the commit
                                ; order exists to make impossible
    inc ax
    mov [dsk_rover], ax         ; next search starts past it (CF = 0: the
    dec ax                      ; `jc` above, and inc/mov/dec keep it)
    ret
.iofail:
    sbb ax, ax                  ; ...and say WHICH failure it was: 0xFFFF,
    ret                         ; out of the CF the `jc` arrived with, and
                                ; CF = 1 still (the borrow)

; THE FAT16 SEARCH (SPEC.md 18.4.10). The per-cluster loop above is three
; nested calls a cluster - dsk_next_clus_x, dsk_fat_ofs_x, dsk_fat_window and
; its KENT frame - to ask whether one word is zero, and the rover goes back
; to 2 at every mount, so the first allocation after one walks every USED
; cluster from the front: on a nearly full 32MB volume 16,000 of them, the
; field's 1.55s first commit of an FTP upload (SPEC.md 77.50.1). A FAT16 entry
; is a WORD and free is ZERO, so the resident window is searched with one
; `repne scasw`, from AX to the window's end or the last cluster, whichever
; comes first (the last FAT sector's tail is zero PADDING). A window that will
; not load asks that one cluster the per-cluster way, which retries it.
;
; The scan is NOT bounded by the candidates left (CX), only charged against
; them: past the last candidate lie only clusters this search has already
; seen USED, so an overrun can find nothing a bounded scan would not, and the
; first `sub` that borrows or reaches zero is the full volume.
.scan:
    call dsk_fat_ofs_x          ; BX = AX's entry in the window, now resident
    jc .one                     ; (DX spent)
    push cx                     ; the candidates left
    mov di, bx
    mov ch, [dsk_fatwn]         ; the window's entries, x256 a sector: under
    mov cl, 0                   ; 256 sectors, so the byte move IS the shift
    shr bx, 1
    sub cx, bx                  ; CX = the entries from AX to the window's end
    mov bx, [dsk_maxclus]
    sub bx, ax
    inc bx                      ; BX = ...to the last cluster, inclusive
    cmp cx, bx
    jbe .lim
    mov cx, bx
.lim:
    mov bx, cx                  ; BX = how many this window asks (>= 1)
    xchg ax, dx                 ; DX = the first of them
    xor ax, ax                  ; the free word
    mov es, [dsk_fatseg]
    cld
    repne scasw
    xchg ax, dx                 ; AX = the first again (xchg writes no flag)
    jne .miss
    stc                         ; AX + (asked - left) - 1, the hit: CX = the
    sbb ax, cx                  ; entries the scan did not reach
    add ax, bx
    pop cx
    jmp short .got1
.miss:
    pop cx
    add ax, bx                  ; none here: on past this window...
    sub cx, bx                  ; ...charged against the candidates
    ja .try
.nospace:
    xor ax, ax
    stc
    ret

%ifdef OS88_FAT32
; dskw_alloc32 - dskw_alloc's FAT32 body (SPEC.md 19.12.7): the window, a
; sector of 128 entries at a time from the rover, free when the low 28 bits
; are 0, marked 0FFFFFFFh. Out as dskw_alloc: CF=0 AX:[dsk_ch] = the cluster;
; CF=1 AX=0 full, AX=0FFFFh the window would not load or the mark not land.
; Clobbers BX, CX, DX, as dskw_alloc does (its tail jump: kernel size pass 21)
dskw_alloc32:
    push si                     ; (DI and ES are clobbers, the FAT16 scan's)
    mov ax, [dsk_maxclus]       ; candidates: clusters 2..maxclus
    mov dx, [dsk_maxclus+2]
    sub ax, 1
    sbb dx, 0
    mov [dskw_acnt], ax
    mov [dskw_acnt+2], dx
    CLU_LD dsk_rover
.try:
    call dsk_f32_clok           ; past the last or below the first: 2
    jnc .chk
    mov ax, 2
    and word [dsk_ch], 0        ; (dsk_f32_ent reads no flag)
.chk:
    call dsk_f32_ent            ; ES:BX = AX's entry, its sector resident
    jc .io
    mov cx, ax                  ; CX = 128 - (AX & 127): this sector's rest,
    or cx, -128                 ; as -(AX | FF80h) (msp3, -4)
    neg cx
    mov si, [dsk_maxclus]       ; ...not past the last cluster...
    mov di, [dsk_maxclus+2]
    sub si, ax
    sbb di, [dsk_ch]
    add si, 1
    adc di, 0
    or di, di
    jnz .c1
    cmp cx, si
    jbe .c1
    mov cx, si
.c1:
    cmp word [dskw_acnt+2], 0   ; ...nor past the candidates left
    jne .c2
    cmp cx, [dskw_acnt]
    jbe .c2
    mov cx, [dskw_acnt]
.c2:
    mov si, cx                  ; SI = how many this sector asks (>= 1)
.scan:
    mov dx, [es:bx]
    or dx, dx
    jnz .nx
    mov dx, [es:bx+2]
    and dx, 0x0FFF              ; the WHOLE high word, its top nibble
    jz .hit                     ; reserved (DH alone took 0001h for free)
.nx:
    add bx, 4
    loop .scan
    add ax, si                  ; none here: on past it...
    adc word [dsk_ch], 0
    sub [dskw_acnt], si         ; ...charged against the candidates
    sbb word [dskw_acnt+2], 0
    mov dx, [dskw_acnt]
    or dx, [dskw_acnt+2]
    jnz .try
    xor ax, ax                  ; full
    stc
    jmp short .r
.hit:
    add ax, si                  ; AX + (asked - left): the free one
    adc word [dsk_ch], 0
    sub ax, cx
    sbb word [dsk_ch], 0
    mov dx, 0xFFFF              ; end of chain, 0FFFFFFFh under the mask
    mov [dsk_vh], dx
    call dskw_setfat            ; (preserves every register and [dsk_ch])
    jc .io
    mov cx, ax                  ; the rover: one past it, built in DX:CX
    mov dx, [dsk_ch]            ; (both spent: dskw_alloc banks nothing for
    add cx, 1                   ; its callers)
    adc dx, 0                   ; ...a 28-bit cluster: this carries nothing,
    mov [dsk_rover], cx         ; CF = 0 is the answer
    mov [dsk_rover+2], dx
    jmp short .r
.io:                            ; (CF = 1 from the `jc`): AX = 0FFFFh
    sbb ax, ax
.r:
    pop si
    ret
%endif

; -----------------------------------------------------------------------------
; dskw_free_chain - zero every FAT entry of a chain
; in:  AX = first cluster
; out: nothing (all registers preserved)
;
; Bounded by dsk_maxclus iterations: a looped or cross-linked chain off a
; foreign machine's disk terminates the walk instead of hanging it with
; [sch_lock] raised.
; -----------------------------------------------------------------------------
dskw_free_chain:
    call kentc_di               ; KENT: push ax..di
%ifdef OS88_FAT32
    call dsk_is32               ; FAT32: AX:[dsk_ch], whose high word is kept
    jne .f16                    ; as AX is (SPEC.md 19.12.3), and a dword
    push word [dsk_ch]          ; bound: a chain can outgrow 65,535 - in
    mov cx, [dsk_maxclus]       ; BX:CX, and the cluster in DI:SI, all four
    mov bx, [dsk_maxclus+2]     ; kept by dsk_next_clus_x and dskw_setfat
    xor dx, dx                  ; free: 0 under the 28-bit mask, DX:[dsk_vh]
    mov [dsk_vh], dx            ; (which neither of the two writes)
.l32:
    mov si, ax                  ; DI:SI = this cluster
    mov di, [dsk_ch]
    call dsk_next_clus_x        ; AX:[dsk_ch] = its link, read before erased
    jc .d32
    xchg ax, si                 ; AX = this cluster, SI = the link's low word
    xchg di, [dsk_ch]           ; ...and DI the link's high
    call dskw_setfat
    mov [dsk_ch], di
    mov ax, si
    sub cx, 1
    sbb bx, 0
    jnc .l32
.d32:
    pop word [dsk_ch]
    jmp kretc_di
.f16:
%endif
    mov cx, [dsk_maxclus]
    mov si, ax
.loop:
    mov ax, si
    call dsk_next_clus_x        ; AX = the link, before we erase it - and CF=1
    jc .done                    ; for a cluster outside [2, dsk_maxclus], which
                                ; is dskw_clok's own test: it was asked here
                                ; first as well, the same answer twice
    xchg ax, si                 ; SI = the link, AX = this cluster
    xor dx, dx
    call dskw_setfat            ; free this one (it preserves AX..SI)
    loop .loop
.done:
    jmp kretc_di

; -----------------------------------------------------------------------------
; dskw_setfat - write one FAT entry into the snapshot (SPEC.md 18.4)
; in:  AX = cluster, DX = value
; out: nothing (all registers preserved)
;
; The mirror of dsk_next_clus and the single WRITER of the FAT buffer: ES only,
; never DS. FAT12 is a read-modify-write of the straddling word - the
; entry shares a byte with its neighbour, and that neighbour's nibble must
; survive. The dirty range grows to cover the touched sector and, for a
; straddle, the next one.
;
; **IT GOES THROUGH dsk_fat_ofs, exactly as dsk_next_clus does** (SPEC.md 18.8),
; and that is the whole of the conversion the FAT window needed on this side.
; The offset arithmetic used to be open-coded here and ABSOLUTE - clus*2 for
; FAT16 - which was right while the FAT was a whole snapshot and is wrong for a
; nine-sector window: on a 32MB FAT16 partition FATSz16 is about 64, so an entry
; past cluster 2,048 is written outside the buffer, into whatever LOW_SEG holds
; there (task stacks, disk_dir, disk_icons), while the real FAT never gets it -
; so the allocator hands the same cluster out twice AND the flush writes those
; foreign bytes to both FAT copies. A fresh volume hides it, because below
; cluster 2,048 absolute and window-relative are the same number.
;
; dsk_fat_ofs faults the sector in (and, for a FAT12 straddle, its successor),
; answers BX window-relative and DX as the ABSOLUTE FAT sector, and CF=1 when
; the window could not be loaded - which is an I/O failure and must not be
; silently dropped, or the entry is lost while the caller thinks it was stored.
; -----------------------------------------------------------------------------
dskw_setfat:
    push ax
    push bx
    push cx
    push dx
    push si
    push es
    call dskw_clok
    jc .ok
%ifdef OS88_FAT32
    cmp byte [dsk_fattype], 2   ; FAT32 (SPEC.md 19.12.4): the value is
    jne .w16                    ; DX:[dsk_vh], written under the 28-bit mask
    call dsk_f32_ent            ; ES:BX = the entry, which never straddles
    jc .out
    mov [es:bx], dx
    mov ax, [dsk_vh]            ; the top four bits are the format's: old ^
    xor ax, [es:bx+2]           ; ((old ^ new) & 0FFFh) is the new value's
    and ah, 0x0F                ; low twelve under the old top four (kern_mega
    xor [es:bx+2], ax           ; size pass 3, -6)
    jmp short .dirty            ; one sector dirty - .dirty's second call is
.w16:                           ; its own sector again (an entry never
                                ; straddles), and marking it twice is the
                                ; range it was (-7)
%endif
    mov si, dx                  ; SI = the value: DX is dsk_fat_ofs's second
                                ; output and cannot carry it
    call dsk_fat_ofs_x  ; BX = window-relative, DX = abs sector
    jc .out                     ; the window would not load: CF straight out
    mov es, [dsk_fatseg]
    cmp byte [dsk_fattype], 0
    jne .fat16
    and si, 0x0FFF
    test al, 1                  ; the cluster's parity, asked BEFORE AX is
    mov ax, [es:bx]             ; reloaded with the straddling word - `mov`
    jz .even                    ; leaves the flags alone
    and ax, 0x000F              ; odd cluster: keep the low nibble
    mov cl, 4
    shl si, cl
    jmp short .or
.even:
    and ax, 0xF000              ; even cluster: keep the high nibble
.or:
    or ax, si
    mov [es:bx], ax
    jmp short .dirty
.fat16:
%ifdef DSK_FCC
    mov al, [disk_drive]        ; THE KEPT FREE COUNT MOVES WITH THE ENTRY
    inc ax                      ; (the volume + 1, as it is kept)
    cmp al, [dsk_fcvol]         ; (SPEC.md 18.4.10.1), on the volume it is
    jne .f16st                  ; kept for. AX is spent: .dirty reloads it
    cmp word [es:bx], 1         ; CF = the old entry was free...
    sbb ax, ax                  ; ...AX = -1 if it was, 0 if not
    cmp si, 1                   ; CF = the new one is free...
    adc [dsk_fcnt], ax          ; ...so -1 taken, +1 freed, 0 neither (one
                                ; `adc` for `adc ax, 0 / add`: kernel size
                                ; pass 23, -3)
.f16st:
%endif
    mov [es:bx], si
.dirty:
                                ; The dirty range is in ABSOLUTE FAT sectors,
                                ; because that is what the flush turns into an
                                ; LBA. BX is window-relative and the window
                                ; starts on a sector boundary, so bx>>9 is the
                                ; offset INTO the window and [dsk_fatw0] is
                                ; what makes it absolute again
    mov ax, bx                  ; the sector holding the entry...
    mov cl, 9
    call dskw_dirty
    mov ax, bx                  ; ...and the one holding its last byte
    inc ax                      ; (CL is still 9: dskw_dirty shifts by it
    call dskw_dirty             ; and writes only AX, memory and flags)
.ok:
    clc
.out:
    pop es
    jmp kretc_si

; -----------------------------------------------------------------------------
; dskw_dirty - grow the dirty FAT sector range to include a window byte
; in:  AX = a byte offset INTO the FAT window, CL = 9
; out: nothing; AX clobbered (dskw_setfat, its one caller, banks it)
;
; The >>9 and the [dsk_fatw0] rebase were spelled at both of dskw_setfat's
; call sites; they are here once (size pass 10, -6).
; -----------------------------------------------------------------------------
dskw_dirty:
    shr ax, cl                  ; the sector within the window...
%ifndef OS88_FAT32              ; (kern_mega keeps it WINDOW-RELATIVE: an
    add ax, [dsk_fatw0]         ; absolute FAT32 sector's low word can be
%endif                          ; the "clean" 0FFFFh, SPEC.md 19.12.4)
    cmp ax, [dsk_fatd0]
    jae .hi
    mov [dsk_fatd0], ax
.hi:
    cmp ax, [dsk_fatd1]
    jbe .out
    mov [dsk_fatd1], ax
.out:
    ret

; -----------------------------------------------------------------------------
; dskw_flush - write the dirty FAT sectors back to FAT1 (and FAT2)
; in:  the dirty range [dsk_fatd0, dsk_fatd1]
; out: CF=0 (clean, or written and now clean); CF=1 with AX = FERR_*
; clobbers: AX (the output), CF
;
; Both copies are written from the same buffer bytes, so FAT1 == FAT2
; after every operation - which is exactly what a host fsck checks first.
; Writing the range instead of the whole FAT keeps a save at a couple of
; sector writes instead of eighteen.
;
; **THE DIRTY RANGE IS ABSOLUTE AND THE BUFFER OFFSET IS WINDOW-RELATIVE**
; (SPEC.md 18.8), and the subtraction between them is the second half of the
; FAT-window conversion. Absolute is what an LBA needs; window-relative is what
; the buffer needs; using the absolute index for both read four kilobytes past
; the window on any volume whose FAT is longer than nine sectors and wrote them
; to BOTH copies - destroying the redundancy dsk_fat_window falls back on. With
; the range bounded to the window the shift maxes at 4,096 and BX cannot wrap,
; which the absolute form did outright past FAT sector 128.
; -----------------------------------------------------------------------------
dskw_flush_x:
    push bx
    push cx
    push dx
    push es
    mov ax, [dsk_fatd0]
    inc ax                      ; 0xFFFF as `inc / jz / dec`, twice: .done and
    jz .done                    ; .stale both load AX themselves and read no
    dec ax                      ; BX (size pass vsp1, -2). Clean (and .done's
                                ; re-store of the empty range is a no-op: d1
                                ; is 0 whenever d0 is)
    mov bx, [dsk_fatw0]         ; nothing resident: there is no buffer the
    inc bx                      ; dirty range could be read out of, and
    jz .stale                   ; writing one anyway is what would corrupt
    dec bx
%ifdef OS88_FAT32
    ; kern_mega: the range is WINDOW-RELATIVE (19.12.4), so it is inside the
    ; window exactly when its top is under [dsk_fatwn], and every LBA is
    ; 32-bit: the window's start has a high word on FAT32 (0 on FAT12/16)
    mov cx, [dsk_fatd1]
    cmp cx, [dsk_fatwn]
    jae .stale
    sub cx, ax
    inc cx                      ; CX = sectors to write
    mov es, [dsk_fatseg]
    mov bh, al                  ; BX = the range's offset in the window, x512
    mov bl, 0
    shl bh, 1
    mov dx, [dsk_fatw0h]        ; DX: this routine banks it, and the transfer
    add ax, [dsk_fatw0]         ; takes AX, CX and ES:BX and keeps every one
    adc dx, 0
    add ax, [dsk_fatlba]        ; FAT1
    adc dx, 0
    mov [dsk_lbahi], dx
    call disk_write_x
    jc .ioerr
    cmp byte [dsk_nfats], 1     ; mount rule 6: 1 or 2, and the equal
    je .done                    ; compare leaves CF = 0
    add ax, [dsk_fatsz]         ; FAT2 = FAT1 + FATSz (32-bit on FAT32)
    adc dx, [dsk_fatsz32]
    mov [dsk_lbahi], dx
    call disk_write_x
    jc .ioerr                   ; ...and .done is next, the 16-bit arm being
                                ; the other half of this %if (kernel size
                                ; pass 21, -5 on kern_mega)
%else
    cmp ax, bx
    jb .stale                   ; the range starts below the window
    mov cx, [dsk_fatd1]
    mov dx, bx
    add dx, [dsk_fatwn]
    cmp cx, dx
    jae .stale                  ; ...or ends above it
    sub cx, ax
    inc cx                      ; CX = sectors to write
    mov es, [dsk_fatseg]
    sub bx, ax                  ; BX was [dsk_fatw0]: the range's offset IN
    neg bx                      ; THE WINDOW, in sectors (< DSK_FAT_SECS)...
    mov bh, bl                  ; ...times 512, as bytes. The x256 is a byte
    mov bl, 0                   ; move and the x2 one shift, and neither needs
    shl bh, 1                   ; CL, so CX keeps the count
    add ax, [dsk_fatlba]        ; FAT1
    call disk_write_x           ; preserves EVERY register (dsk_xfer's
    jc .ioerr                   ; contract): AX, BX, CX and ES serve FAT2 too
    cmp byte [dsk_nfats], 2
    jne .done
    add ax, [dsk_fatsz]         ; FAT2 = FAT1 + FATSz16
    call disk_write_x
    jc .ioerr
%endif
.done:
    xor ax, ax                  ; (CF = 0 with it)
.reset:                         ; the range is EMPTY now, whichever way out
    call dskw_fatclean          ; (it leaves CF alone)
    jmp short .out
.stale:
                                ; The dirty range and the window have parted -
                                ; which nothing in the tree can currently do,
                                ; because dsk_fat_window flushes before it
                                ; evicts. It is a refusal rather than an
                                ; assertion because the alternative is writing
                                ; bytes we cannot vouch for to both FAT copies,
                                ; and the caller's rollback (dskw_refat) drops
                                ; the window, which is exactly the right answer
    mov ax, FERR_IO
    stc
    jmp short .reset
.ioerr:
    call dskw_ioerr             ; ...which sets CF itself
.out:
    jmp dsk_next_clus_x.out     ; the same four pops (size pass 10, -2)

; -----------------------------------------------------------------------------
; dskw_refat - roll the FAT snapshot back to what the disk says
; in:  nothing
; out: nothing (all registers preserved)
;
; The rollback for any failure before the commit: a half-built chain must
; never survive in RAM, or a later unrelated write would flush it.
;
; **It is an INVALIDATE now, and does no I/O at all** (SPEC.md 18.8): the FAT
; is a window, so dropping it is one word, and the next access faults a clean
; window in off the disk - which is precisely what re-reading the whole FAT
; used to buy. It can no longer fail, so the write gate no longer has a reason
; to close here.
;
; What the window DOES change is the reach of the rollback: an eviction may
; already have flushed part of a half-built chain to the disk, and no
; invalidate can take that back. So the write bodies' rollback FREES the
; chain and flushes first (dskw_wabody.rbfree), and comes here only when that
; flush fails - then it costs LOST CLUSTERS and never a cross-link, the same
; guarantee the commit order gives a crash (18.4).
; -----------------------------------------------------------------------------
dskw_refat:
%ifdef DSK_FCC
    mov byte [dsk_fcvol], 0     ; a ROLLBACK drops FAT edits the kept free
%endif                          ; count has already moved for (SPEC.md
dskw_refat0:                    ; 18.4.10.1); the mount's reset enters here
    mov word [dsk_fatw0], 0xFFFF
dskw_fatclean:                  ; ...the dirty range EMPTY, which is the half
    mov word [dsk_fatd0], 0xFFFF ; dskw_flush_x ends every way out with and
    mov word [dsk_fatd1], 0     ; disk_mount_x starts with: `mov` only, so
    ret                         ; every flag (CF above all) comes back as sent

; -----------------------------------------------------------------------------
; dskw_ioerr - map the last int 13h status to an error code
; in:  [dsk_ioerr] (set by the failing dsk_xfer)
; out: AX = FERR_WPROT if the media is write-protected, else FERR_IO, and
;      CF = 1 - so a caller's `call dskw_ioerr / stc / ret` is a `jmp`
; clobbers: AX (the output), CF
; -----------------------------------------------------------------------------
dskw_ioerr:
    mov ax, FERR_IO
    cmp byte [dsk_ioerr], 0x03
    jne .out
    mov al, FERR_WPROT          ; (AH is 0 from the line above)
.out:
    stc
    ret

; -----------------------------------------------------------------------------
; dskw_wone / dskw_rone - ONE sector through dsk_secbuf, at [dskw_clba]
; in:  CX = the live bytes (1..512), at [dskw_wseg]:[dskw_src]
; out: CF = 1 an I/O error (dskw_ioerr maps it); SI and DX preserved
; clobbers: AX, BX, CX, DI, ES, flags. Both callers are dskw_xclus's: .stg
;      banks its own CX round the call (the loop count), and .tail reads none
;      after it, so the CX this kept went (kernel size pass 18, -4); and the
;      zero-fill counts off DI, which the copy leaves at the live bytes' end,
;      so DX is not borrowed for it (-4)
;
; The staged-sector arm of dskw_wdata and dskw_rdata, and each one's partial
; final sector: four sites that each loaded the caller's segment and offset,
; called a copier, set ES back and spelt the one-sector transfer. They were a
; stager and a fetcher that took ES:SI from the caller; they are the whole
; step now, which is what all four sites were writing out around them.
;
; dskw_wone stages the bytes ZERO-FILLED - so whatever sits past the caller's
; buffer never reaches the disk - and writes the scratch. DS is the caller's
; buffer segment for the move, so NO kernel variable is readable between the
; `mov ds` and the `pop ds`: the dsk_copy_in discipline (SPEC.md 18).
; dskw_rone reads the scratch and copies only the live bytes up, so no
; memory past EOF reaches the caller - and there is nothing to zero, the
; buffer being the caller's.
; -----------------------------------------------------------------------------
dskw_one:                       ; ...whichever [dskw_fop] says (dskw_xclus)
%ifdef KERN_MEGA
    and byte [dskw_hi], 1       ; (no straddle said yet: dskw_hinext)
%endif
    cmp byte [dskw_fop], 0
    je dskw_rone
dskw_wone:
    push si
    push ds
    mov si, [dskw_src]          ; (read through the KERNEL's DS, before...)
%ifdef KERN_MEGA
    call dskw_hin1              ; (CX = what this window holds, BX the rest)
    call dskw_wsel              ; (AX: dskw_hin1 spent it)
    mov ds, ax                  ; ...DS:SI = the caller's bytes
%else
    mov ds, [dskw_wseg]         ; ...DS:SI = the caller's bytes
%endif
    push ss
    pop es
    mov di, dsk_secbuf
    cld
    rep movsb
%ifdef KERN_MEGA
    pop ds                      ; THE REST from the next window's start, past
    push ds                     ; a cut (KERN-MEGA-PLAN 14.169): the kernel's
    call dskw_hinext            ; DS for the step, the caller's for the bytes
    jc .wx                      ; (AX = dskw_wsel's: dskw_hinext ends in it)
    xor si, si
    mov ds, ax
    rep movsb
%endif
    mov cx, dsk_secbuf + 512
    sub cx, di                  ; CX = the bytes past the live ones, to zero
    xor al, al
    rep stosb
    pop ds
    DSK_WR1D dskw_clba          ; ES = LOW_SEG already: the scratch goes out
    pop si
    ret
%ifdef KERN_MEGA
.wx:
    pop ds                      ; no window past the end: CF = 1
    pop si
    ret
%endif

dskw_rone:
    push ss
    pop es
    push cx
    DSK_RD1D dskw_clba          ; the sector, whole, into the scratch
    pop cx
    jc .out
    push si
%ifdef KERN_MEGA
    call dskw_hin1              ; (CX = what this window holds, BX the rest)
    call dskw_wsel              ; (AX: dskw_hin1 spent it)
    mov es, ax                  ; ES:DI = the caller's destination
%else
    mov es, [dskw_wseg]         ; ES:DI = the caller's destination
%endif
    mov di, [dskw_src]
    push ds
    push ss
    pop ds
    mov si, dsk_secbuf
    cld
    rep movsb                   ; DS:SI -> ES:DI
    pop ds
%ifdef KERN_MEGA
    call dskw_hinext            ; THE REST into the next window, past a cut
    jc .rx                      ; (KERN-MEGA-PLAN 14.169; AX = dskw_wsel's)
    mov es, ax
    xor di, di
    push ds
    push ss
    pop ds
    rep movsb
    pop ds
.rx:
%endif
    pop si                      ; CF = 0 from the `jc`, which nothing since
.out:                           ; has touched (on kern_mega: from dskw_hinext)
    ret

; -----------------------------------------------------------------------------
; dskw_now - the current date and time in FAT form (SPEC.md 18.4/37)
; in:  nothing
; out: [dskw_date] / [dskw_time]
; clobbers: AX, BX, CX, flags. ES is kept, which dskw_dotents leans on. Its
;      three callers spend all three after it: dskw_dotents and dskw_commit
;      load each before reading it, and FSCK.DRV's lost-chain save (KC
;      dskw_now) reloads AX and pops CX, its BX being the spent digit index -
;      so the KENT-shaped bank that was here kept nothing anybody read
;      (kernel size pass 21, -5)
;      date = (year-1980)<<9 | month<<5 | day
;      time = hour<<11 | minute<<5 | second>>1   (2-second resolution)
; -----------------------------------------------------------------------------
dskw_now:
    call KERNEL_SEG:cw_clk_snapshot ; read the fields the SPEC.md 37 way
    mov al, [clk_sn_hour]       ; Horner's rule, one field at a time: shift
    cbw                         ; what is there up by the next field's width
    mov bl, [clk_sn_min]        ; and OR it in (.pk) - every field is below
    mov cl, 6                   ; its width, so the OR is an add
    call .pk                    ; hour:minute
    mov bl, [clk_sn_sec]
    shr bl, 1                   ; FAT keeps seconds in twos
    dec cx                      ; CL = 5 (.pk leaves CL alone)
    call .pk
    mov [dskw_time], ax
    mov ax, [clk_sn_year]
    sub ax, 1980
    mov bl, [clk_sn_mon]
    mov cl, 4
    call .pk
    mov bl, [clk_sn_day]
    inc cx                      ; CL = 5
    call .pk
    mov [dskw_date], ax
    ret
.pk:
    shl ax, cl
    or al, bl
    ret

; -----------------------------------------------------------------------------
; dskw_name83 - display name -> the raw 11-byte FAT name field
; in:  SI -> NUL-terminated name, DI -> an 11-byte destination
; out: CF=0 and the field filled, space-padded and upper-cased; CF=1 if the
;      name is not a legal 8.3 short name
; clobbers: CF (SI/DI and the rest are preserved)
;
; The exact inverse of SPEC.md 19's synthesis: 1..8 stem characters, an
; optional '.' plus 1..3 extension characters, nothing after that. The
; legal set is the FAT short-name set, so a space, a path separator, a
; wildcard or a byte outside 21h..7Eh is a rejection - and 0xE5 (the
; deleted mark) and "." / ".." cannot be spelled at all.
; -----------------------------------------------------------------------------
; dskw_name83n: the same, with the `mov di, dskw_n83` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
dskw_name83n:
    mov di, dskw_n83
dskw_name83:
    call kentc_di               ; KENT: push ax..di, so the exit is kretc_di's
                                ; rung
    cld
    mov cx, 11                  ; the field starts as eleven spaces
    mov bx, di
    mov al, ' '
.pad:
    mov [bx], al
    inc bx
    loop .pad
    xor cx, cx                  ; CX = characters taken so far
    mov dl, 8                   ; DL = this part's width: the stem's, then 3.
                                ; ONE loop for both parts (size pass 10, -9):
                                ; the extension's was this one with DI moved
                                ; on by 8 and a width of 3
.stem:
    lodsb
    test al, al
    jz .ext_end                 ; ...whose test - an empty name - is .ext_end's
    cmp al, '.'
    je .dot
    call dskw_char_x            ; upcase + legality (AL and CF only)
    jc .bad
    cmp cl, dl
    jae .bad                    ; a ninth stem character, a fourth extension one
    mov bx, cx                  ; [bx+di]: the count IS the column
    mov [bx+di], al
    inc cx
    jmp short .stem
.dot:
    jcxz .bad                   ; ".TXT" has no stem, and "A..B" no extension
    cmp dl, 3
    je .bad                     ; a second '.' - which the extension's own
    xor cx, cx                  ; loop used to refuse through dskw_char_x
    mov dl, 3
    add di, 8                   ; the extension's columns (kretc_di puts DI
    jmp short .stem             ; back: it is not an output)
.ext_end:
    jcxz .bad                   ; a trailing dot with no extension (or, from
                                ; .stem, no name at all)
    CLC_OR_STC .bad             ; (kernel size pass 15: every caller reads CF)
.out:
    jmp kretc_di

; -----------------------------------------------------------------------------
; dskw_char - one short-name character: upper-case it, or reject it
; in:  AL = the character
; out: AL upper-cased, CF=0 if legal; CF=1 if not
; clobbers: AL (the output), CF
; -----------------------------------------------------------------------------
dskw_char_x:
    call dsk_upper              ; disk.inc's, and this WAS its five
                                ; instructions again; both files are `.cold`,
                                ; so it is a plain near call - the same kind
                                ; dskw_* already makes to dsk_next_clus_x
    cmp al, 'A'
    jb .notalpha
    cmp al, 'Z'
    jbe .good
.notalpha:
    cmp al, '0'
    jb .symbol
    cmp al, '9'
    jbe .good
.symbol:
    push si
    mov si, dskw_syms
.scan:
    cmp byte [si], 0
    je .badsym
    cmp al, [si]
    je .goodsym
    inc si
    jmp short .scan
.badsym:
    stc
.goodsym:                       ; CF = 0 here from the equal `cmp`: one pop
    pop si                      ; and ret for both answers (pass 17, -1)
    ret
.good:
    clc
    ret


; =============================================================================
; The FAT12 floppy formatter (SPEC.md 18.96)
;
; **AN ON-DEMAND MODULE** (SPEC.md 2.8), shipped as FORMAT.DRV and read into a
; heap claim when the user asks to format a disk. It qualifies on
; docs/plans/completed/ONDEMAND-PLAN.md 1's test the way the Control Panel does and for a
; different reason: preparing a disk is a PREPARED operation with a trip to
; the disk box already in it, and it is among the rarest deliberate actions
; in the system. MS-DOS drew the same line in 1981 - COPY lives in
; COMMAND.COM and FORMAT is a file on the system disk - and the constraint
; that produced that split is the hardware, which is the same hardware.
;
; **kern_small HAS IT NOW, and that is the payoff rather than the saving.**
; This was `%ifndef KERN_SMALL` - a whole feature compiled out, so a 128KB
; machine could not format a floppy at all - and on demand it costs that
; build the strings, the menu item and a stub. `kern_big` gives back the
; ~750 bytes of cold code as well. The first edition of ONDEMAND-PLAN read
; the guard as a saving already taken; it was a missing feature.
;
; There is no API slot here, deliberately (see the note at the foot of
; SPEC.md 18.96), so nothing a package can name changed and one .o88 still
; serves both kernels.
;
; Every TRACK is laid down first with int 13h AH=05h (dskw_fmt_low, SPEC.md
; 18.96.3), and then the boot sector, both FATs and the root directory - 12
; sectors on a 360KB disk and 33 on a 1.44MB one - over the tracks just laid.
; It used to be that second half alone, on the argument that a surface format
; turns a disk this OS cannot read into one nothing can; every disk anybody
; actually brought to it was one it could not read, so that was the wrong
; way round.
; =============================================================================

; --- the four standard IBM formats (SPEC.md 18.96) ---------------------------
; NOT computed. tools/os88disk.py's GEOMETRY table already pins three of these
; and this is the same arithmetic; a formatter that re-derives a layout DOS
; has had since 1983 can only differ from it.
;
; 1.44MB's FAT is 9 sectors = DSK_FAT_SECS exactly, and SPEC.md 18.2 rule 10
; refuses a floppy whose FAT is larger - so the biggest thing this can write
; is the biggest thing that can be mounted, by construction.
;
; **A ROW IS THE BPB ITSELF**, bytes 13 to 25 of the boot sector in the boot
; sector's own order - so dskw_fmt_boot lays a row down with ONE copy where it
; used to load and store six fields and three constants - plus the cylinder
; count the BPB does not carry. The size the confirmation says is TOT/2.
DFMT_SPC     equ 0              ; byte: BPB_SecPerClus
DFMT_RSVD    equ 1              ; word: BPB_RsvdSecCnt (1, every row)
DFMT_NFATS   equ 3              ; byte: BPB_NumFATs (2, every row)
DFMT_ROOTN   equ 4              ; word: BPB_RootEntCnt
DFMT_TOT     equ 6              ; word: BPB_TotSec16 = spt * 2 * cyl
DFMT_MEDIA   equ 8              ; byte: BPB_Media
DFMT_FATSZ   equ 9              ; word: BPB_FATSz16
DFMT_SPT     equ 11             ; word: BPB_SecPerTrk (the MEDIUM's)
DFMT_BPB     equ 13             ; ...the BPB span ends here
DFMT_CYL     equ 13             ; byte: cylinders (the DRIVE's - see the probe)
DFMT_SIZE    equ 14
%if DFMT_RSVD != DSK_B_RSVD-DSK_B_SPC || DFMT_NFATS != DSK_B_NFATS-DSK_B_SPC || DFMT_ROOTN != DSK_B_ROOTN-DSK_B_SPC || DFMT_TOT != DSK_B_TOT16-DSK_B_SPC || DFMT_MEDIA != DSK_B_MEDIA-DSK_B_SPC || DFMT_FATSZ != DSK_B_FATSZ-DSK_B_SPC || DFMT_SPT != DSK_B_SPT-DSK_B_SPC || DFMT_BPB != DSK_B_HEADS-DSK_B_SPC
  %error "a dskw_fmt_tab row is the BPB from BPB_SecPerClus to BPB_SecPerTrk, byte for byte: dskw_fmt_boot copies it whole"
%endif

DFMT_ROWS    equ 4

; The entry indices - this image's ABI with the resident stubs below.
FME_PROBE   equ 0
FME_FORMAT  equ 1               ; the format, its reach test and the fallback
                                ; (dskw_fmt_do_x) - FME_REACH was a fifth entry
                                ; until kernel size pass 14 took the test that
                                ; called it into the image
FME_LINE    equ 2               ; the status line's own composer (SPEC.md
                                ; 2.8.6): every string the confirmation, the
                                ; swap prompt and the two verdicts letter is
                                ; in THIS FILE now, read through CS
%ifdef OS88_ASSOC
FME_ASCW    equ 3               ; ...and the ASSOC.DAT flush (SPEC.md
FM_NENT     equ 4               ; 54.7.6.4): kern_big's alone - kern_small has
%else                           ; no associations (54.0), and its FORMAT.DRV
FM_NENT     equ 3               ; carries no flush code at all
%endif

%ifndef KD_BUILD                    ; **NO MODULE UNDER kern_dos** (SPEC.md
                                    ; 96.43): `mod_need` is not in that root,
                                    ; so nothing could load this image - and
                                    ; INT 21h has no format function, so
                                    ; nothing would ask. 1,235 bytes of a
                                    ; DISK FORMATTER that sat inside a build
                                    ; whose every byte is a byte off the DOS
                                    ; program's own memory
section .modf                   ; the on-demand image (SPEC.md 2.8)
modf_hdr:
    dw 0x384F                   ; MOD_H_MAGIC
    db MOD_VER                  ; MOD_H_VER
    db MOD_FMT                  ; MOD_H_ID
    dw BUILD_NUM                ; MOD_H_BUILD - another COMMIT...
    dw MOD_STAMP                ; ...and another BUILD of this one
    dw modf_end                 ; MOD_H_IMG
    dw FM_NENT                  ; MOD_H_NENT
%ifdef OS88_ASSOC
    dw modf_end - asw_v         ; MOD_H_SCR: ascw's cells, the image's last
%else                           ; bytes and zeros in the file (2.8.3) - KEPT
    dw modf_end - modf_scr      ; ...and kern_small's: ONE zero byte, the
%endif                          ; image writing nothing else of its own
                                ; (DESK.DRV's shape, SPEC.md 2.8.3.4.1) - KEPT
    dw dskw_fmt_probe_x         ; the FAR entries ARE the bodies: each is
    dw dskw_fmt_do_x            ; reached by `call far` - the two inside
    dw dskw_fmt_line_x          ; dskw_fmt_do_x by `push cs / call` - so each
                                ; ends in the `retf` itself: a `call`/`retf`
                                ; thunk per entry was 16 bytes of image buying
                                ; nothing (size pass p1)
%ifdef OS88_ASSOC
    dw ascw_flush_x             ; FME_ASCW (ascw.inc, SPEC.md 54.7.6.4)
%endif

; -----------------------------------------------------------------------------
; dskw_fmt_row_x - a table row's address (module-internal)
; in:  AL = row index
; out: SI -> the row
; clobbers: SI (the output), flags
; -----------------------------------------------------------------------------
dskw_fmt_row_x:
    push ax
    mov ah, DFMT_SIZE
    mul ah                      ; AX = AL * DFMT_SIZE (AL <= 3)
    add ax, dskw_fmt_tab
    xchg si, ax
    pop ax
    ret

; The four standard IBM formats - IN THE IMAGE, and read through CS like its
; strings (SPEC.md 2.8.6). They were `.text`, 56 resident bytes on every
; machine, because DISKOPS.DRV sized a disk image against the same rows; the
; cloner carries its own four (size, spt) pairs now (clo_geom_img), and
; nothing but this image reads a row.
;
; Every MEDIA byte is F0h or above, and dskw_format_x rests on it: `cbw` off
; the media byte is what makes the FAT's two FFh bytes after it.
;
;        SPC RSVD NFATS ROOTN  TOT  MEDIA FATSZ SPT         CYL
dskw_fmt_tab:
    db 1
    dw 1
    db 2
    dw 224, 2880
    db 0xF0
    dw 9, 18
    db 80                       ; 1.44MB
    db 1
    dw 1
    db 2
    dw 224, 2400
    db 0xF9
    dw 7, 15
    db 80                       ; 1.2MB
    db 2
    dw 1
    db 2
    dw 112, 1440
    db 0xF9
    dw 3, 9
    db 80                       ; 720KB
    db 2
    dw 1
    db 2
    dw 112, 720
    db 0xFD
    dw 2, 9
    db 40                       ; 360KB
%if $ - dskw_fmt_tab != DFMT_ROWS * DFMT_SIZE
  %error "dskw_fmt_tab's rows are DFMT_SIZE bytes"
%endif

; int 13h AH=08h's BL - the CMOS drive type, 1..6 - to the row that drive
; makes at its LARGEST (dskw_fmt_probe_x). 2.88MB drives make 1.44MB here:
; the largest FAT §18.2 rule 10 will mount
dskw_fmt_btab:
    db 3, 1, 2, 0, 0, 0         ; 360K, 1.2M, 720K, 1.44M, 2.88M, 2.88M

; =============================================================================
; The formatter's own STRINGS and the composer that letters them (SPEC.md
; 2.8.6). None of this is in KERNEL.SYS.
;
; Every line below goes on screen only while a format confirmation or its swap
; prompt is up, and both are armed after `mod_need` succeeds and taken down by
; the `fm_edit_end` that drops this image - so there is no moment at which one
; is on screen and the image is not. That is the ordering §2.8.6 asks for, and
; here it holds by construction rather than by care.
;
; Three of the formatter's strings STAYED in `files.inc`, and each is one of
; §2.8.6's three shapes: the menu item (the bar is built by the press that
; leads to loading), the swap prompt's step 0 and its key line (that prompt
; exists BECAUSE this file could not be read), and the `Format needs disk A:`
; toast beside it.
; =============================================================================
dskf_s_pr2:  db 'ERASE and format ', 0  ; ...when the volume MOUNTED, which is
                                ; the whole of what removing §22.12's old
                                ; refusal costs: the disk has files on it and
                                ; the question has to say so
dskf_s_pr:   db 'Format ', 0    ; TWO lines (SPEC.md 22.12): 'Format A: as
dskf_s_as:   db ': as ', 0      ; 720K?' in the row above, the answers on the
dskf_s_q:    db 'K?', 0         ; status line itself - as one line it is 44
                                ; characters and fm_stat_line truncates at
                                ; ([fm_cw]-12)/8 = 38 on the 320px template,
                                ; losing 'Esc=no'
dskf_s_k2:   db 'Spc=size  '    ; ...when there IS another size to offer
dskf_s_k:    db 'Enter=yes  Esc=no', 0  ; (the drive makes two) - and the
                                ; plain key line is that one's TAIL, so it
                                ; costs no bytes of its own
dskf_s_swap: db 'Insert the disk to format, then Enter', 0   ; mode 6 step 1,
                                ; which runs AFTER this image is loaded
dskf_s_ok:   db 'Formatted ', 0 ; ...and the verdict, SPEC.md 59.6's own
                                ; reasoning: a format is seconds of floppy the
                                ; user waited for, so success speaks rather
                                ; than only failure
dskf_s_col:  db ':', 0         ; RIGHT BEHIND dskf_s_ok, and dskf_s_q right
                                ; behind dskf_s_as: dskw_fmt_cat leaves SI
                                ; past the NUL, so the line composer reaches
                                ; each second half without loading it
dskf_s_bad:  db 'Made 360K, not 720K', 0    ; the OUTCOME, where this said the
                                ; cause first and the outcome last and had 40
                                ; characters to do it in. What the user has to
                                ; know is which disk they are now holding
                                ; (SPEC.md 59.8)
%if dskf_s_col != dskf_s_ok + 11 || dskf_s_q != dskf_s_as + 6
  %error "dskw_fmt_line_x reaches dskf_s_col and dskf_s_q by falling off the string before each"
%endif

; -----------------------------------------------------------------------------
; dskw_fmt_cat - fm_scat over THIS IMAGE's strings (SPEC.md 2.8.6)
; in:  SI = a NUL string in this segment, DI = where it goes in KERNEL_SEG
; out: DI -> the terminator's place; SI past the NUL
; clobbers: AL, SI, DI, flags
;
; `[cs:si]`, and diskops.inc's `clo_cat` is the same eleven bytes for the same
; reason - duplicated rather than shared because the two live in different
; images and a far call between two on-demand modules is a thing this
; mechanism deliberately cannot do (only one of them need be loaded).
; -----------------------------------------------------------------------------
dskw_fmt_cat:
    mov al, [cs:si]
    inc si
    mov [di], al
    or al, al
    jz .done
    inc di
    jmp short dskw_fmt_cat
.done:
    ret

; -----------------------------------------------------------------------------
; dskw_fmt_line_x - stage one of the formatter's lines (SPEC.md 2.8.6)
; in:  AL = which, AH = the volume (selector 2 alone), DI = the destination in
;      KERNEL_SEG; [fm_fmtrow], [fm_ldrv] and [fm_lmok] published by the
;      caller's own paint for the two that are PROMPTS
; out: DI -> the NUL it wrote
; clobbers: DI (the output), flags. Returns FAR (it is the entry)
;
;   0  the confirmation's row line   'ERASE and format A: as 720K?'
;   1  the confirmation's key line   'Enter=yes  Esc=no' / with 'Spc=size'
;   2  the success verdict           'Formatted B:'
;   3  mode 6 step 1's row line      'Insert the disk to format, then Enter'
;   4  the fell-back verdict         'Made 360K, not 720K'
;
; 2 and 4 are TOASTS rather than prompt lines, and they are here for §2.8.6's
; own reason: `fm_edit_commit` composes them before its `fm_edit_end`, so the
; image is still loaded, and `toast_show` copies the buffer - so the message
; outlives the module without the module's bytes outliving it.
; -----------------------------------------------------------------------------
dskw_fmt_line_x:
    push ax
    push bx
    push si
    cmp al, 1
    jb .pr
    je .keys
    cmp al, 3
    mov si, dskf_s_swap         ; (`mov` writes no flag)
    je .tail
    mov si, dskf_s_bad
    ja .tail
    mov si, dskf_s_ok           ; 2: the VERDICT's volume comes from the
    call dskw_fmt_cat           ; caller in AH and not from [fm_ldrv]: that
    mov al, ah                  ; word is a PAINT's snapshot, and a verdict
    add al, 'A'                 ; is composed on a keystroke, after which any
    mov [di], al                ; window may have painted (SPEC.md 22.9).
    inc di                      ; SI is on dskf_s_col now, laid behind it
.tail:
    call dskw_fmt_cat           ; ...which stores the NUL and leaves DI on it
    pop si
    pop bx
    pop ax
    retf

    ; --- 1: the key line, which names Space only where it does something
    ; (SPEC.md 18.96.4/47). The SAME byte files.inc's Space key tests: the
    ; LINE that names the key and the KEY that acts on it must not disagree
.keys:
    mov si, dskf_s_k
    cmp byte [fm_fmtalt], 0xFF  ; the probe found the drive no other row
    je .tail
    mov si, dskf_s_k2
    jmp short .tail

    ; --- 0: the confirmation. The SIZE is the point of naming it:
    ; dskw_fmt_probe cannot always tell 360K media from 720K in a 1.2MB
    ; drive, and this line is the one place the user can catch that before
    ; it costs them anything
.pr:
    mov al, [fm_fmtrow]
    call dskw_fmt_row_x         ; SI = the row it is about to write
    mov bx, [cs:si+DFMT_TOT]    ; ...in sectors, so the KB are half of it
    mov si, dskf_s_pr
    cmp byte [fm_lmok], 0
    je .pr1
    mov si, dskf_s_pr2
.pr1:
    call dskw_fmt_cat
    mov al, [fm_ldrv]
    add al, 'A'
    mov [di], al
    inc di
    mov si, dskf_s_as
    call dskw_fmt_cat           ; ...SI on dskf_s_q, laid behind it
    xchg ax, bx
    shr ax, 1
    push bp                     ; (every register but DI kept: wm_cbd takes
    mov bp, fm_utoa             ; the routine in BP - kernel size pass 13,
    call COLD_SEG:wm_cbd        ; and no far entry of its own) the one thing
    pop bp                      ; this image does NOT carry: a
                                ; decimal formatter is real code and a second
                                ; copy of it is a second thing to be wrong.
                                ; It clobbers DI alone, so SI survives it
    jmp short .tail

; -----------------------------------------------------------------------------
; dskw_fmt_probe_x - which of the four formats is this drive holding?
; in:  [disk_drive] = the volume; UI task, gfx lock held (it reads the disk)
; out: CF=0 with AL = a dskw_fmt_tab row, the default, and AH = the other row
;      this drive makes or 0FFh (SPEC.md 18.96.4) - both also stored, as
;      [fm_fmtrow] and [fm_fmtalt], the confirmation's pair; CF=1 with AX =
;      FERR_* and neither stored
; clobbers: AX (the output), flags. Returns FAR: it is the module entry
;
; READS ONLY. That is what lets the Disk window call it before the user has
; agreed to anything, so the confirmation can name the size it is about to
; make (SPEC.md 22.12).
;
; **The geometry is two questions with two different answers**, and running
; them together is the trap this routine exists to avoid.
;
; How many sectors a TRACK holds is a property of the MEDIUM, and it is read
; off it: one disk_read of CHS (0,0,N) for N in 18, 15, 9, first success
; wins. That works because disk_read derives CHS from [disk_spt]/[disk_heads]
; and those are ours to set - LBA N-1 with spt = N is exactly CHS (0,0,N).
;
; How many CYLINDERS it has is a property of the DRIVE and is not readable at
; all. A 40-track disk in an 80-track drive answers a read of cylinder 40
; with whatever is on physical track 40 - which is logical track 20's data,
; written at 48tpi and read at 96 - so the obvious probe returns a confident
; WRONG answer and formats a 360KB disk as 720KB. So the cylinder count comes
; from int 13h AH=08h, and the one case that stays undecidable - 9-sector
; media in a 1.2MB drive, where 360KB and 720KB are indistinguishable - is
; resolved DOWNWARD: a 360KB layout on 720KB media wastes half a disk, and a
; 720KB layout on 360KB media is a volume whose second half does not exist.
; AH=08h failing (an XT ROM need not implement it for floppies) lands on the
; same safe default, which is why there is no error path for it.
;
; The cost is up to two doomed reads before the answer, and a doomed
; disk_read is three attempts and two controller resets. It is bounded and it
; is once per format; the alternative is trusting AH=08h about the MEDIUM,
; which is the thing this routine exists to not do.
; -----------------------------------------------------------------------------
dskw_fmt_probe_x:
    push bx
    push cx
    push dx
    push si
    push di
    push es

    ; --- is it a floppy at all? (SPEC.md 18.7: DV_KIND is the TRANSPORT,
    ;     and a BIOS unit below 80h is the MEDIUM - disk_mount's own test).
    ;     ONE word answers both: DV_KIND is the low byte and must be
    ;     DVK_BIOS = 0, DV_UNIT the high one and must have bit 7 clear
    mov bl, [disk_drive]
    call COLD_SEG:dskf_dsk_vol_row
    jc .noflop
    mov ax, [bx+DV_KIND]
    test ax, 0x80FF
    jnz .noflop
%if DV_KIND != 0 || DV_UNIT != 1 || DVK_BIOS != 0
  %error "dskw_fmt_probe_x reads DV_KIND and DV_UNIT as one word and tests DVK_BIOS as zero"
%endif
    mov dl, ah                  ; the int 13h drive, for AH=08h below
    inc byte [dsk_rah_busy]     ; the probe's reads NEVER touch §18.95's
                                ; cache, either way: a hit would answer the
                                ; geometry question from RAM - the previous
                                ; disk's RAM, since the probe only runs after
                                ; a failed mount - and a fill would cache
                                ; sectors read under a TRIAL geometry, keyed
                                ; as if the real one had read them
    push word [disk_spt]        ; ...and the three words dskw_fmt_geo writes,
    push word [disk_heads]      ; banked on the stack until .got2 puts them
    push word [dsk_totsec]      ; back - the probe leaves NO geometry behind
                                ; (see there). After the refusals: none of
                                ; them has aimed anything anywhere yet

    ; --- the DRIVE's own idea of itself, before anything is read -----------
    ; DI = its cylinders, DX = its sectors per track. int 13h AH=08h is the
    ; same question DOS's own FORMAT asks, and the answer is about the DRIVE.
    ;
    ; **A BIOS that will not answer is a 360KB machine, and that inference is
    ; the load-bearing one here.** AH=08h for FLOPPIES arrived with the AT,
    ; which is also when 1.2MB and 1.44MB arrived - so a ROM old enough to
    ; refuse it is a ROM driving 40-cylinder 5.25" drives, and 9/40 is not a
    ; guess but the only thing such a machine can be. Measured: neither
    ; GLaBIOS nor the 27 Oct 1982 IBM ROM answers it, and the 1982 ROM does
    ; not support any other format either.
    push bp                     ; AH=08h spends BX, CX, DX, DI and ES, and
                                ; some BIOSes spend BP as well - and BP is
                                ; the row walker below, so it comes back
                                ; only at .got2. (DX is not banked round the
                                ; call: nothing reads the unit after it)
    mov ah, 0x08
    xor bx, bx                  ; BL = 0: a ROM that reports no drive type
    int 0x13                    ; leaves it so, and a stale BL cannot pass
    jc .nogeom                  ; for one
    ; **BL, the drive TYPE, is asked first, because CL is not always about
    ; the drive.** An AT-class ROM may answer CL/CH for the media it last
    ; ESTABLISHED rather than for the drive, and what it establishes on a
    ; disk with nothing on it is whatever its retry ladder ended on - so an
    ; erased disk in a 1.44MB drive can read as a 15-sector drive. BL is the
    ; CMOS type and does not move with the medium: 1 = 360K, 2 = 1.2M,
    ; 3 = 720K, 4 = 1.44M, 5/6 = 2.88M. Anything else - and the 0 a ROM that
    ; reports no type leaves - falls to CL/CH as before
    dec bx                      ; 1..6 -> 0..5; a 0 wraps out of range
    cmp bl, 6
    jae .bycl
    mov bh, 0
    mov al, [cs:bx+dskw_fmt_btab]   ; the row that drive makes at its largest
    call dskw_fmt_row_x         ; SI = it
    mov dx, [cs:si+DFMT_SPT]    ; DX = its sectors per track
    mov al, [cs:si+DFMT_CYL]
    cbw                         ; (80 and 40 are positive)
    xchg di, ax                 ; DI = its cylinders
    jmp short .geom
.bycl:
    cmp ch, 0xFF                ; CH = 0FFh is not a geometry. (Tested on CH
    je .nogeom                  ; itself: the old widen-and-`inc ax` form made
                                ; 0x0100 of it, which is not zero, so the
                                ; guard never fired)
    mov al, cl
    and ax, 0x003F              ; AH = 0 and ZF in one: a zero would make the
    jz .nogeom                  ; descent skip every row
    mov dx, ax                  ; DX = the drive's sectors per track
    mov al, ch                  ; CH = max cylinder low 8 (a floppy is < 256),
    inc ax                      ; and AH is still the `and`'s zero
    xchg di, ax                 ; DI = its cylinders
    jmp short .geom
.noflop:                        ; (HERE, a hop from the tests at the top that
    mov ax, FERR_PROT           ; jump to it, rather than past the whole
    jmp dskw_fmt_stc            ; routine) a hard-disk partition is HDDTOOL's
                                ; (52.2), refused BEFORE the cache bypass went
                                ; up - and the probe's ONLY refusal now: a
                                ; medium that nothing reads is formatted, not
                                ; refused (SPEC.md 18.96.3)
.nogeom:
    mov di, 40                  ; no usable answer is a 360KB machine - and
    mov dx, 9                   ; these are SET here, not left standing from
                                ; above: AH=08h returns ES:DI = the diskette
                                ; parameter table even when its numbers are
                                ; unusable, so DI does not survive the call
.geom:

    ; --- the MEDIUM's sectors per track: descend from the drive's ----------
    ; How many sectors a TRACK holds is read off the MEDIUM: one read of CHS
    ; (0,0,N) for N in 18, 15, 9, first success wins - LBA N-1 under spt = N
    ; is exactly CHS (0,0,N), and dskw_fmt_geo aims the read at that spt.
    ; Starting at the drive's own figure rather than at 18 is what keeps a
    ; 360KB machine - the one this project is calibrated against - from
    ; paying two doomed reads it can never need: a candidate ABOVE what the
    ; drive can do is refused WITHOUT a read, because asking a 360KB drive
    ; for 18 sectors is a guaranteed failure that costs three attempts and
    ; two controller resets to establish.
    push ss                     ; ES = LOW_SEG, which SS always is
    pop es
    xor bp, bp                  ; BP = the row walker, and the answer
.row:
    mov ax, bp
    call dskw_fmt_row_x         ; SI = the candidate row
    cmp [cs:si+DFMT_SPT], dx
    ja .next                    ; more than the drive can do: no read
    call dskw_fmt_geo           ; AX = its spt, and the read aimed by it
    dec ax                      ; LBA spt-1 = CHS (0,0,spt) under this spt
    call dskw_fmt_get
    jnc .got
.next:
    inc bp
    cmp bp, DFMT_ROWS
    jb .row
    ; NOTHING ANSWERED, and that is not a refusal any more (SPEC.md
    ; 18.96.3). It used to be FERR_IO - "no medium here this can read, so
    ; none it can safely write either" - which was true of a formatter that
    ; only ever rewrote METADATA over sectors that had to exist already. Now
    ; that every format lays the tracks down itself, an unreadable disk is
    ; exactly the one it exists for: a 1.44MB disk taped for a 250 kbps
    ; drive, whose HD recording nothing here can read; a disk whose ID
    ; fields are damaged; a medium formatted for another machine. What it
    ; gets is what the DRIVE makes - the same answer DOS's FORMAT gives -
    ; which is row 0 below: "the drive's largest"
    xor bp, bp
.got:

    ; --- the DRIVE's pair: AL = the row it makes at its largest, AH = the
    ;     other one it can make, or 0FFh (SPEC.md 18.96.4) -----------------
    ; A read is EVIDENCE about the medium and not a verdict, and the field
    ; is why: a bulk-erased 1.44MB disk in a 1.44MB drive was offered 1200K,
    ; then 720K, then 1440K on three erasures, because a read of magnetic
    ; noise can succeed and the descent takes the first success. So the
    ; read only picks the DEFAULT out of the two formats this drive makes,
    ; and the confirmation's Space offers the other. Nothing a read says can
    ; put a row outside the drive's pair on the line.
    ;
    ; The 18- and 15-sector drives have two rows each - 1.44M/720K, the
    ; 3.5" HD drive's, and 1.2M/360K, the 5.25" HD drive's (DOS's FORMAT
    ; offers 720K in neither of the 5.25" one nor 1.2M in the 3.5" one).
    ;
    ; HOW MANY CYLINDERS a 9-sector drive has is not readable at all: a
    ; 40-track disk in an 80-track drive answers a read of cylinder 40 with
    ; logical track 20's data, so the obvious probe formats a 360KB disk as
    ; 720KB - and §18.96.1 is why reading it was tried and is WRONG. So it
    ; is the DRIVE's (DI): 720K over 80 cylinders, 360K otherwise, AH=08h
    ; refused landing on the safe one. Its other row is offered on the
    ; EXTERNAL units alone (18.96.2): an 80-cylinder 3.5" drive on the 5.25"
    ; adapter's 37-pin connector is a drive whose ROM answers nothing about
    ; it, and units 0 and 1 are the machine's own
    mov ax, 0x0200              ; 1.44M, else 720K
    cmp dx, 18
    jae .pair
    mov ax, 0x0301              ; 1.2M, else 360K
    cmp dx, 15
    jae .pair
    mov ax, 0x0203              ; 360K, else 720K...
    cmp di, 80
    jb .p9
    mov ax, 0x0302              ; ...or 720K, else 360K
.p9:
    mov bl, [disk_drive]
    call COLD_SEG:dskf_dsk_vol_row  ; (BX alone; it answered at the top)
    cmp byte [bx+DV_UNIT], 2
    jae .pair                   ; an external unit: the other is offered
    mov ah, 0xFF                ; an internal one: no other
.pair:
    ; --- ...and the read picks between them. 9 sectors read (rows 2 and 3
    ; read the same sector, so it is BP = 2) is the 9-sector one of the pair
    ; - 720K in a 1.44MB drive, 360K in a 1.2MB one, which is what a
    ; readable disk got before. 18 or 15 read, or nothing, is the drive's
    ; largest: a 15 read in an 18-sector drive is the noise above
    mov bx, bp
    cmp bl, 2
    jb .got2                    ; 18, 15 or nothing: AL as it stands
    cmp al, 2
    jae .got2                   ; a 9-sector drive: AL already is
    xchg al, ah                 ; an HD drive: its 9-sector row, the HD alt
.got2:
    mov [fm_fmtrow], ax         ; ...and the confirmation's pair, fm_fmtalt
                                ; the byte after: its one caller, fm_fmt_go,
                                ; banked them (kernel size pass 14 - three
                                ; bytes of image for three resident)
    pop bp
    pop word [dsk_totsec]       ; THE PROBE LEAVES NO GEOMETRY BEHIND:
    pop word [disk_heads]       ; dskw_fmt_geo wrote these three to aim its
    pop word [disk_spt]         ; reads, and they go back as they came in
    dec byte [dsk_rah_busy]
    jmp dskw_fmt_clc            ; ...through dskw_format_x's six pops

    ; --- why the geometry is banked and put back (.got2) ------------------
    ; The probe writes [disk_spt]/[disk_heads] to aim its reads, and it must
    ; not leave them written: its caller may ARM a confirmation and then be
    ; cancelled, and until the next mount those words are what any raw
    ; disk_read/disk_write on this volume would use. Nothing in the tree does
    ; one today - every path back here goes through a mount, which derives
    ; both from the BPB - so this closes a trap rather than fixing a bug, and
    ; it is the cheap end of that trade.
    ;
    ; **The values on the way IN, and that is a correction.** It used to force
    ; 9/2 - exactly what disk_mount's own failure path leaves (SPEC.md 18.3) -
    ; on the reasoning that the probe is only ever called with a failed mount
    ; behind it. docs/FIELD-NOTES.md 17.2 took that premise away: a volume that
    ; mounted can be formatted now, so the probe runs over live geometry, and
    ; forcing 9/2 there would leave a mounted 1.44MB volume claiming 9 sectors
    ; a track after a CANCELLED confirmation - a raw read at the wrong CHS with
    ; nothing at all to say so. Banking is two words more than the constant was
    ; and it is right whichever way the caller arrived. dskw_format_x sets the
    ; row's geometry itself and owes this nothing.

; -----------------------------------------------------------------------------
; dskw_fmt_geo - aim disk_read/disk_write at a row's geometry (module-internal)
; in:  SI = a dskw_fmt_tab row
; out: [disk_spt] = its spt, [disk_heads] = 2, [dsk_totsec] = its extent;
;      AX = the spt. Clobbers AX, flags.
;
; The probe's candidates and the format both aim this way, and it was the same
; five instructions twice. [dsk_totsec] because §18.95's read-ahead clamps its
; fill against the volume's extent and a failed mount leaves whatever the last
; good one set: it only ever shortens a fill, so a stale value cannot read
; wrong bytes - but it can make the probe's own surplus meaningless. The probe
; puts the caller's three back; a format's own mount re-derives them from the
; BPB regardless.
; -----------------------------------------------------------------------------
dskw_fmt_geo:
    mov ax, [cs:si+DFMT_TOT]
    mov [dsk_totsec], ax
    mov word [disk_heads], 2
    mov ax, [cs:si+DFMT_SPT]
    mov [disk_spt], ax
    ret

; -----------------------------------------------------------------------------
; dskw_fmt_get / dskw_fmt_put - read / write dsk_secbuf at LBA AX
; in:  AX = LBA, ES = LOW_SEG (dsk_secbuf is .lowbss, SPEC.md 2.1)
; out: CF as disk_read/disk_write, which clobber nothing but CF (dsk_xfer is
;      KENT); BX = dsk_secbuf and CX = 1, the two loaded here
;
; dsk_secbuf is the kernel's sector scratch and this is a sector - the same
; buffer disk_mount reads the BPB into, shared on the same terms as every
; other write here (UI task only, SPEC.md 18.4). Nothing can rewrite it under
; the format: dsk_xfer never touches it, and SPEC.md 18.95's cache refills
; into its own claim ([dsk_rah_seg]). It is 512-byte aligned for SPEC.md
; 2.1.1's reason, which is the DMA controller's rather than this routine's.
; -----------------------------------------------------------------------------
dskw_fmt_get:
    mov bx, dsk_secbuf
    mov cx, 1
    call COLD_SEG:dskf_disk_read
    ret
dskw_fmt_put:
    mov bx, dsk_secbuf
    mov cx, 1
    call COLD_SEG:dskf_disk_write
    ret

; -----------------------------------------------------------------------------
; DSK_VOLID base - a FRESH VOLUME SERIAL for the boot sector at ES:base
;                  (SPEC.md 18.8.2.1). A MACRO, expanded in each image that
;                  writes a boot sector - FORMAT.DRV's dskw_format_x here and
;                  DISKOPS.DRV's clo_volid - so it costs those two files and no
;                  resident byte.
; in:  ES:base = a whole boot sector about to be written, whose BS_BootSig
;      (+38) the CALLER has established is 0x29 - the format by its own
;      template, clo_volid by asking, since only that byte says +39 is a
;      serial at all; DS = KERNEL_SEG
; out: BS_VolID (+39) has had the moment ADDED to it. Every register and DF
;      preserved; flags clobbered.
;
; The disk's identity to this kernel is its boot sector (dsk_bpb_sig), so two
; disks made here must not share one. ADDED rather than stored: a format's
; template serial and a clone's source serial both survive as the base, and
; what goes on top is the moment - the PIT's live count (838 ns, so two
; stamps in one second differ), [ticks], and the clock's fields as words, the
; way DOS mixes its date and time into a serial. The latch and both reads sit
; in one cli window: SPEC.md 34.1's rule for reading the 8254.
; -----------------------------------------------------------------------------
%macro DSK_VOLID 1
    push ax
    pushf
    cli
    mov al, 0x00                ; latch channel 0's count
    out 0x43, al
    in al, 0x40
    mov ah, al
    in al, 0x40                 ; (byte order is no matter to a sum)
    add ax, [clk_sec]           ; + the second and the minute
    add [es:%1+39], ax          ; the serial's LOW word
    mov ax, [ticks]
    add ax, [clk_hour]          ; + the hour and the day
    add ax, [clk_mon]           ; + the month
    add ax, [clk_year]
    add [es:%1+41], ax          ; ...and its HIGH word
    popf
    pop ax
%endmacro

; -----------------------------------------------------------------------------
; dskw_format_x - lay a fresh FAT12 volume on the floppy in [disk_drive]
; in:  AL = a dskw_fmt_tab row (dskw_fmt_probe_x's answer), [disk_drive] = the
;      volume. UI task, gfx lock held - dskw_*'s context exactly.
; out: CF=0; CF=1 with AX = FERR_IO / FERR_WPROT
; clobbers: AX (the output), flags. Returns FAR: it is the module entry
;
; **The boot sector goes FIRST and the root directory LAST**, which is the
; opposite of SPEC.md 52.3's order and is right for the same reason that one
; is. There the tool lays a volume into a partition table that already
; describes it, so the BPB must be the commit; here the volume being replaced
; is one nothing could mount anyway, and what an interruption must not leave
; is a valid BPB over a FAT that was never written. Writing it first means an
; interrupted format leaves a disk that still fails to mount - and so still
; offers Format, which is the state the user was already in.
;
; No volume label entry is written: it is legal to have none, disk_mount
; filters labels out of the listing anyway, and the alternative is a name the
; user was never asked for.
;
; The caller owes the remount. This routine leaves [disk_spt]/[disk_heads]
; set to the format's, which is what its own writes needed - and the mount
; that follows re-reads both off the BPB just written, through the one
; hostile-BPB pipeline (SPEC.md 18.2), rather than trusting the arithmetic
; here.
; -----------------------------------------------------------------------------
dskw_format_x:
    push bx
    push cx
    push dx
    push si
    push di
    push es

    call dskw_fmt_row_x         ; SI = the row, IN THIS IMAGE, live throughout
    call dskw_fmt_geo           ; ...and the geometry its writes are aimed by

    ; --- 0. every TRACK, laid down fresh (SPEC.md 18.96.3) -----------------
    call dskw_fmt_low
    jc dskw_fmt_ioerr

    ; --- 1-3. every METADATA sector, in LBA order --------------------------
    ; The boot sector at 0, FAT1 from 1, FAT2 from FATSZ+1, the root
    ; directory after it - ONE walk, each sector zeroed and then given what it
    ; holds. Sector 0 of a FAT is the only one with content in it - the media
    ; byte then all ones (entry 0), and entry 1's EOC mark - which is what a
    ; host fsck reads back to identify the volume. The root is zeroed whole:
    ; 0x00 in a name byte is "this entry and every one after it is free",
    ; which is what disk_mount's walk stops on. The boot sector going FIRST
    ; and the root directory LAST is the header's order and is kept by walking
    ; up.
    mov ax, [cs:si+DFMT_ROOTN]
    mov cl, 4
    shr ax, cl                  ; RootDirSectors = RootEntCnt/16, and every
    add ax, [cs:si+DFMT_FATSZ]  ; row here is a multiple of 16 by construction
    add ax, [cs:si+DFMT_FATSZ]
    inc ax                      ; 1 + 2*FATSZ + RootDirSectors...
    xchg dx, ax                 ; ...DX = the first sector past the root
    xor di, di                  ; DI = the LBA
.meta:
    call dskw_fmt_zero          ; ...and ES = LOW_SEG, where dsk_secbuf is
                                ; (.lowbss, SPEC.md 2.1): every store below is
                                ; `es:`, and without it one lands in the
                                ; KERNEL at the same offset - which is exactly
                                ; how a FAT once went out all zeros. CX = 0
                                ; out of it, which the `mov cl` below rests on
    or di, di
    jnz .notboot
    mov di, dsk_secbuf          ; --- the boot sector -----------------------
    mov bx, dskw_fmt_jmp        ; Byte for byte what tools/os88disk.py's
    mov cl, DFMT_T1             ; boot_sector() writes for a data floppy,
    call dskw_fmt_cpy           ; which is what makes a formatted disk and a
    mov bx, si                  ; built image the same kind of object: the
    mov cl, DFMT_BPB            ; jump, 'MSDOS5.0' and BPB_BytsPerSec; the
    call dskw_fmt_cpy           ; ROW, which IS the BPB from SecPerClus to
    mov bx, dskw_fmt_t2         ; SecPerTrk; then the heads, BootSig 0x29 and
    mov cl, DFMT_T2             ; a volume id, 'FAT12   ' and the
    call dskw_fmt_cpy           ; not-bootable stub. Every byte past the stub
                                ; is the zeroed scratch's.
    mov word [es:dsk_secbuf+510], 0xAA55    ; rule 1's signature, last
    DSK_VOLID dsk_secbuf        ; ...and a serial of this disk's own
                                ; (SPEC.md 18.8.2.1): the template carries
                                ; BootSig 0x29, so there is nothing to ask
    xor di, di
    jmp short .put
.notboot:
    mov ax, di
    dec ax
    jz .head                    ; FAT1's first sector (LBA 1)...
    cmp ax, [cs:si+DFMT_FATSZ]
    jne .put                    ; ...or FAT2's (LBA FATSZ+1)
.head:
    mov al, [cs:si+DFMT_MEDIA]
    cbw                         ; every media byte is F0h or above, so AH = FFh
    mov [es:dsk_secbuf], ax     ; the media byte and FFh...
    mov [es:dsk_secbuf+2], ah   ; ...and FFh: entry 0, then entry 1's EOC
.put:
    mov ax, di
    call dskw_fmt_put
    jc dskw_fmt_ioerr
    inc di
    cmp di, dx
    jb .meta
dskw_fmt_clc:                   ; THE MODULE'S ONE EPILOGUE, for the probe and
    clc                         ; dskw_fmt_reach_x too: all three are far
    jmp short dskw_fmt_pop6     ; entries that push the same six
dskw_fmt_ioerr:
    mov ax, FERR_IO             ; dskw_ioerr's two compares, in the image:
    cmp byte [dsk_ioerr], 0x03  ; a far entry for them would be a fifth
    jne dskw_fmt_stc            ; thing the resident half publishes for the
    mov ax, FERR_WPROT          ; sake of a predicate
dskw_fmt_stc:
    stc
dskw_fmt_pop6:                  ; (a pop writes no flag)
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    retf

; -----------------------------------------------------------------------------
; dskw_fmt_reach_x - can this drive actually reach the volume just declared?
; in:  AL = the dskw_fmt_tab row that was written, [disk_drive] = the volume,
;      [disk_spt]/[disk_heads] still the format's (dskw_format_x leaves them)
; out: CF=0 = the last sector was written and read back intact; CF=1 = it was
;      not. Clobbers AX, flags. Returns FAR, though no entry names it now:
;      dskw_fmt_do_x below reaches it with `push cs / call`.
;
; SPEC.md 18.96.2. The size on the confirmation can be the USER's rather than
; the probe's, and a 720KB pick on a 40-cylinder drive is the one wrong answer
; that stays silent: the whole layout is boot + 6 FAT + 7 root = LBA 0..13,
; all of it inside CYLINDER 0, so the format completes, the volume mounts and
; the disk lies about its size until something writes past cylinder 39 - by
; which time it is mountable, so 22.12's predicate has greyed Format Disk out
; and there is no way back.
;
; **The LAST sector, not the 360KB boundary.** LBA 720 is cylinder 40, the
; first sector a 360KB disk has not got, and it is too weak a test: plenty of
; 40-track drives step to 41 or 42, so a probe there PASSES on exactly the
; drive it exists to catch. No 40-cylinder mechanism reaches cylinder 79, it
; is one seek either way, and it validates the extent the BPB just claimed.
;
; **It writes, and that is what makes it a POSITIVE test** (18.96.1's rule:
; every test is a read SUCCEEDING). A bare read of cylinder 79 breaks that
; twice - it rests on a failure, and a head stopped at track 39 can answer
; with track 39's data. A marker written first removes both, and the buffer
; is re-zeroed BETWEEN the write and the read so a read that never touched it
; cannot compare equal against our own staging.
;
; It destroys the sector it tests, which is free here and nowhere else: the
; only caller is a commit the user has already agreed to erase the disk for.
; -----------------------------------------------------------------------------
dskw_fmt_reach_x:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    call dskw_fmt_row_x
    mov dx, [cs:si+DFMT_TOT]
    dec dx                      ; DX = the last sector the BPB now claims
    call dskw_fmt_zero          ; ...and ES = LOW_SEG: dsk_secbuf is .lowbss
    mov di, dsk_secbuf          ; (SPEC.md 2.1), so the marker goes in through
    mov ax, dx                  ; ES and never through DS - dskw_format_x's
    mov cx, 3                   ; own trap. `stos` writes ES:DI and nothing
    rep stosw                   ; else, which is exactly the segment wanted.
                                ; THE MARKER IS THE LBA, THREE TIMES: never 0
                                ; (it is the last sector of a 360KB disk at
                                ; least), so the zeroed buffer below cannot
                                ; match it, and a seek that landed on a
                                ; DIFFERENT track cannot match by accident.
    call dskw_fmt_put           ; AX is that LBA for the write, too
    jc dskw_fmt_stc
    call dskw_fmt_zero          ; a read that never happened must not compare
                                ; equal against what we staged for the write
    mov ax, dx
    call dskw_fmt_get
    jc dskw_fmt_stc
    mov di, dsk_secbuf          ; `scas` reads ES:DI as well - and AX is
    mov cx, 3                   ; still the LBA: dskw_fmt_get clobbers
    repe scasw                  ; nothing but CF, BX and CX
    jne dskw_fmt_stc            ; the same six pops, right above
    jmp short dskw_fmt_clc

; -----------------------------------------------------------------------------
; dskw_fmt_do_x - FME_FORMAT: the Disk window's whole format (SPEC.md 18.96.2)
; in:  [fm_fmtrow] = the row the confirmation named, [fm_fmtalt] = the other
;      size this drive makes (or 0FFh), [disk_drive] = the volume; UI task,
;      gfx lock held
; out: CF=0 with AL = 1 if it had to FALL BACK to 360K and 0 if the size the
;      user asked for stood; [fm_fmtrow] names the volume ACTUALLY on the
;      platter either way. CF=1 with AX = FERR_* - the format failed, the
;      fallback format failed, or a format with no fallback did not reach its
;      last sector (FERR_IO)
; clobbers: AX, flags. Returns FAR (it is the entry)
;
; dskw_format_x, then dskw_fmt_reach_x on what it wrote (every row is checked,
; SPEC.md 18.96.4: Space can pick a size the read argued against), then for
; the one row that FALLS BACK - 720K on a drive whose other format is 360K,
; the 40-cylinder case - the 360K. Anywhere else a failure is FERR_IO.
;
; A failure RE-FORMATS as 360K rather than reporting and stopping, and that is
; not a courtesy: the 720K volume just written MOUNTS - its whole layout is
; inside cylinder 0 - and 22.12's predicate greys Format Disk out on a window
; whose mount succeeded. Stopping would leave a disk that lies about its size
; and no way left to remake it.
;
; IT SAYS NOTHING ITSELF: one operation gets one verdict (SPEC.md 59), so the
; answer comes back in AL and fm_edit_commit picks which of the two to say -
; after the re-list, on 22.12.1's own ordering.
;
; It was fm_fmt_reach in files.inc - RESIDENT, and reaching this image through
; two stubs and two far entries for a decision taken while the image is in RAM
; throughout (kernel size pass 14). The two callees are far entries and stay
; so, reached here as `push cs / call`.
; -----------------------------------------------------------------------------
dskw_fmt_do_x:                  ; STKBALANCE-OK: its two callees are far
                                ; entries reached as `push cs / call`, so each
                                ; `retf` takes the pushed CS with the return -
                                ; a pairing no static walk sees. Both callees
                                ; are walked on their own
    mov al, [fm_fmtrow]
    push cs
    call dskw_format_x
    jc .out                     ; AX = FERR_*, said by the caller
    mov al, [fm_fmtrow]         ; (dskw_format_x spends AX)
    push cs
    call dskw_fmt_reach_x       ; two int 13h calls, nothing to an ~80-second
    mov al, 0                   ; format; AL = 0, the size stood (`mov`
    jnc .out                    ; writes no flag)
    mov ax, FERR_IO
    cmp word [fm_fmtrow], 0x0302 ; only 720K (2) falls back, and only where
    jne .stc                    ; 360K (3, in fm_fmtalt, the byte after) is
                                ; the drive's other format - an HD drive's or
                                ; an internal 720K drive's 720K that cannot
                                ; reach its end is a bad disk, not a
                                ; 40-cylinder drive
    mov al, 3                   ; 360K - and the caller re-lists and re-titles
    mov [fm_fmtrow], al         ; from this, so the window describes the disk
    push cs                     ; that exists rather than the one asked for
    call dskw_format_x
    jc .out                     ; AX = FERR_*
    mov al, 1                   ; ...and the caller says WHICH verdict
.out:
    retf
.stc:
    stc                         ; AX = FERR_IO
    retf


;-----------------------------------------------------------------------------
; dskw_fmt_low - lay every track of the row in SI down fresh (SPEC.md 18.96.3)
; in:  SI = a dskw_fmt_tab row, [disk_drive] = the volume (a BIOS floppy: the
;      probe refused anything else); UI task, gfx lock held
; out: CF=0; CF=1 with [dsk_ioerr] = the BIOS status of the call that failed
; clobbers: AX, flags
;
; int 13h AH=05h, one call per track with a four-byte (C, H, R, N) address
; field per sector - which is what DOS's FORMAT does and what 18.96 once
; refused to, on the grounds that it can turn a disk this OS merely cannot
; read into one nothing can. That was the wrong way round for the disks
; people actually bring to a formatter: every one this OS could not reclaim
; was a disk it could not READ - HD recording taped for a DD drive, ID
; fields a failed write had damaged, a foreign filesystem on HD media - and
; only new tracks reclaim those. Laid at the row's own geometry, the result
; is a disk this drive reads by construction.
;
; **The track's sector count reaches the controller through the DPT**, not
; AL: the IBM ROM's FORMAT takes SC out of byte 4 (EOT) and the gap and
; fill out of bytes 7 and 8, so byte 4 is written for this row first, as
; dsk_xfer writes it before every transfer. On an AT-class BIOS, AH=18h
; (SET MEDIA TYPE FOR FORMAT) is asked first and its table used instead -
; that is the call that picks the DATA RATE, and a 720KB format in a 1.44MB
; drive at the wrong rate is not a 720KB disk. An XT ROM answers it with
; CF=1 and the kernel's own table stands. Either way the table in force
; before is put back after: it is int 1Eh's for the rest of the session
; (18.92).
;
; No per-track VERIFY (AH=04h). The IBM ROM checks the whole track's DMA
; extent against a 64KB page even though a verify moves nothing, and
; dsk_secbuf is 512 bytes; a buffer that could stand in would be a claim of
; its own. The metadata writes, the remount and 18.96.2's last-sector test
; are what check the result.
; -----------------------------------------------------------------------------
dskw_fmt_low:
    push bx
    push cx
    push dx
    push di
    push bp
    push es
    ; STKBALANCE-LOOP: .bank pushes six words a turn at a time and .rest pops the six; the count is in CX
    mov bx, dsk_dpt+10          ; the table in force, banked whole: DPT_LEN
    mov cx, 6                   ; is 11, so six words cover it - and the
.bank:                          ; twelfth byte is fdd_unit's, which nothing
    push word [bx]              ; on this path writes, so putting it back is
    dec bx                      ; putting back what was there. A loop and not
    dec bx                      ; six `push word [mem]`: 12 bytes against 24,
    loop .bank                  ; and the same again at .out
%if DPT_LEN > 12
  %error "dskw_fmt_low banks the DPT as six words"
%endif
    cld

    ; --- an AT BIOS picks the data rate for this medium --------------------
    push si
    mov ah, 0x18
    mov ch, [cs:si+DFMT_CYL]
    dec ch                      ; the LAST cylinder, as AH=18h takes it
    mov cl, [cs:si+DFMT_SPT]
    call .i13
    pop si
    jc .noset                   ; an XT ROM: the kernel's table stands
    push si
    push ds                     ; (the one to put back)
    push ds
    push es
    pop ds                      ; DS:SI = the BIOS's table for this medium...
    pop es                      ; ...ES:DI = int 1Eh's, which is ours (18.92)
    mov si, di                  ; - so the BIOS reads it from there
    mov di, dsk_dpt
    mov cx, DPT_LEN
    rep movsb
    pop ds
    pop si
.noset:
    mov al, [cs:si+DFMT_SPT]    ; SC for the FORMAT command, read from EOT
    mov [dsk_dpt+4], al

    ; --- the bar: the whole disk, a TRACK a unit (SPEC.md 12.8) -----------
    mov al, [cs:si+DFMT_CYL]
    cbw                         ; (a cylinder count is under 128)
    mov cx, 1024                ; two 512-byte units a cylinder, so .ok
    mul cx                      ; steps the bar one unit a track
    xchg ax, cx                 ; DX:CX = that, in bytes
    call KERNEL_SEG:fpg_begin

    xor bp, bp                  ; BP = the track: cylinder BP/2, head BP&1
.track:
    push ss                     ; the address fields go in dsk_secbuf, which
    pop es                      ; is 512-aligned (SPEC.md 2.1.1) and so
    mov ax, bp                  ; cannot straddle a DMA page
    shr ax, 1                   ; AL = C, AH = 0, CF = H...
    adc ah, 0                   ; ...so AX = C | H<<8: the first half of every
    push ax                     ; field, and DL/DH for every attempt below
    mov di, dsk_secbuf
    mov cx, [cs:si+DFMT_SPT]
    mov dx, 0x0201              ; R from 1, N = 2: 512 bytes
.id:
    stosw                       ; C, H
    xchg ax, dx
    stosw                       ; R, N
    xchg ax, dx
    inc dx                      ; R never reaches DH: SPT <= 18
    loop .id

    mov di, 3                   ; attempts at this track
.try:
    pop dx                      ; DL = C, DH = H
    push dx
    mov ch, dl                  ; CH = the cylinder
    mov cl, 1                   ; (CL is no diskette FORMAT's, and is set as
                                ; dsk_xfer would so no ROM sees sector 0)
    mov bx, dsk_secbuf          ; ES:BX = the address fields
    mov al, [cs:si+DFMT_SPT]
    mov ah, 0x05
    call .i13
    jnc .ok
    mov [dsk_ioerr], ah
    cmp ah, 0x03
    je .fail                    ; write-protected: retrying cannot help
    xor ah, ah                  ; reset, and try the track again
    call .i13
    dec di
    jnz .try
.fail:
    pop dx
    stc
    jmp short .out
.ok:
    pop dx
    mov ax, 512                 ; one unit: this track
    KDOOR fpg_stepb
    inc bp
    mov ax, bp
    shr ax, 1                   ; AL = the next track's cylinder
    cmp al, [cs:si+DFMT_CYL]
    jb .track                   ; ...and CF = 0 falling out of it
.out:
    call KERNEL_SEG:fpg_end     ; preserves the flags (fprog.inc)
    mov bx, dsk_dpt             ; the table back: `mov`, `pop`, `inc` and
    mov cx, 6                   ; `loop` all leave CF alone
.rest:
    pop word [bx]
    inc bx
    inc bx
    loop .rest
    pop es
    pop bp
    pop di
    pop dx
    pop cx
    pop bx
    ret

    ; --- one int 13h at [disk_drive]'s unit, in dsk_xfer's bracket ---------
    ; in: AH = the function and its other registers but DL. out: the BIOS's.
    ; DL is looked up here rather than carried, because it is every call's
    ; and the BIOS need not give it back. [sch_lock] because nothing switches
    ; under an int 13h (SPEC.md 18), and CURXFER because the arrow may move
    ; through it (SPEC.md 7.4) - the reset included, as dsk_xfer's is; `mov`
    ; and `dec` leave CF alone, so the BIOS's answer reaches the caller
.i13:
    push bx
    mov bl, [disk_drive]
    call COLD_SEG:dskf_dsk_vol_row
    mov dl, [bx+DV_UNIT]
    pop bx
    inc byte [sch_lock]
    CURXFER_ON
%ifdef KD_HMA
    call kdh_dptsync            ; kern_dos in the HMA: the format's fields
%endif                          ; reach the low copy the BIOS reads
    int 0x13
    CURXFER_OFF
    dec byte [sch_lock]
    ret

; -----------------------------------------------------------------------------
; dskw_fmt_zero - blank the staging sector
; in:  nothing
; out: ES = LOW_SEG, where dsk_secbuf is - and every caller's next store is
;      into it, so ES is an OUTPUT rather than a register to bank (every
;      caller banks the caller's ES at its own entry); DF = 0; AX = CX = 0.
;      DI preserved, and nothing else touched.
; -----------------------------------------------------------------------------
dskw_fmt_zero:
    push di
    push ss                     ; SS is LOW_SEG, always (SPEC.md 2.1)
    pop es
    mov di, dsk_secbuf
    xor ax, ax
    mov cx, 256
    cld
    rep stosw
    pop di
    ret

; -----------------------------------------------------------------------------

; dskw_fmt_cpy - CX bytes from CS:BX to ES:DI (module-internal)
; in:  BX = source IN THIS IMAGE, ES:DI = destination, CX = count, DF = 0
; out: BX and DI past the copy, CX = 0 - so the boot sector is three calls
;      that each start where the last ended; AL clobbered
;
; IT WAS `rep movsb` FROM `.text`, and the blocks it copies are now in the
; image with it (SPEC.md 2.8.6): they are bytes written into a SECTOR and
; nothing ever draws them, so the ordering rule has no window to fail in.
; What that costs is the instruction: a `cs rep movsb` is refused on this
; machine because an 8086 drops the segment prefix if an interrupt lands
; mid-`rep` (SPEC.md 5.9), and the rest of a boot sector would then come from
; whatever is at that offset in KERNEL_SEG - which assembles, runs, and writes
; a disk that SPEC.md 18.2 rule 2 will not mount. So it is a byte loop
; (kernel/vga12.inc's is the other site that obeys the rule).
; -----------------------------------------------------------------------------
dskw_fmt_cpy:
    mov al, [cs:bx]
    inc bx
    stosb
    loop dskw_fmt_cpy
    ret

                                ; DATA, and it STAYS IN THE IMAGE (SPEC.md
                                ; 2.8.6): nothing here is ever drawn, it is
                                ; bytes written into a sector, so the ordering
                                ; rule is satisfied by construction - there is
                                ; no window in which something wants these
                                ; while FORMAT.DRV is not loaded, because the
                                ; only thing that wants them is the format
                                ; itself. dskw_fmt_cpy above reads them
                                ; through CS.
; THE BOOT SECTOR, as two templates either side of the row (dskw_format_x):
; bytes 0-12 here, 13-25 the dskw_fmt_tab row, and 26 onward the second
; template - which runs on into the stub, so the boot sector is three copies.
; Every field NOT written is the zeroed scratch's, and right: nothing past the
; stub, and nothing a floppy wants non-zero.
dskw_fmt_jmp: db 0xEB, 0x3C, 0x90   ; jmp short 0x3E / nop - and SPEC.md 18.2
                                ; rule 2 tests this first byte for 0EBh/0E9h,
                                ; so a sector without it would not mount the
                                ; volume this has just finished writing
              db 'MSDOS5.0'     ; interop OEM name, os88disk.py's
              dw 512            ; BPB_BytsPerSec
DFMT_T1 equ $ - dskw_fmt_jmp
dskw_fmt_t2:  dw 2              ; BPB_NumHeads: every row is double-sided
              dd 0, 0           ; BPB_HiddSec, BPB_TotSec32
              db 0, 0           ; BS_DrvNum, BS_Reserved1: int 13h is told the
                                ; drive by dsk_xfer, never by this
              db 0x29           ; BS_BootSig: VolID/Lab/Type follow
              dw 0x0888, 0x8800 ; BS_VolID: os88disk.py's fallback, and only
                                ; the BASE - DSK_VOLID adds the moment of
                                ; the format to it, so no two disks formatted
                                ; here share a serial (SPEC.md 18.8.2.1)
              db 'NO NAME    '  ; BS_VolLab: DOS's own word for a volume
                                ; nobody has named - which is what this is,
                                ; since no label ENTRY is written either
              db 'FAT12   '     ; BS_FilSysType

; The not-bootable stub, byte for byte os88disk.py's BOOT_STUB: set up DS,
; print the message with int 10h AH=0Eh, wait for a key and int 19h. It is 44
; bytes and it is the difference between a machine that says what is wrong
; and one that executes a root directory.
    db 0x31, 0xC0, 0x8E, 0xD8, 0xBE, 0x59, 0x7C, 0xAC
    db 0x08, 0xC0, 0x74, 0x09, 0xB4, 0x0E, 0xBB, 0x07
    db 0x00, 0xCD, 0x10, 0xEB, 0xF2, 0x30, 0xE4, 0xCD
    db 0x16, 0xCD, 0x19
    db 0x0D, 0x0A, 'Not a bootable disk. Press any key.', 0x0D, 0x0A, 0
DFMT_T2 equ $ - dskw_fmt_t2
%if DFMT_T1 != DSK_B_SPC || DFMT_T1 + DFMT_BPB != DSK_B_HEADS || DFMT_T2 > 255 || DFMT_T1 > 255 || DSK_B_HEADS + DFMT_T2 > 510
  %error "the boot sector is template 1, a dskw_fmt_tab row, then template 2 and the stub - contiguous, and short of the signature"
%endif

%endif                              ; KD_BUILD
section .text                   ; ...and back to the kernel segment for what
                                ; follows (CLAUDE.md 1: a file ends in .text)
section .cold                   ; ...and the RESIDENT stubs (SPEC.md 2.8.1)
;
; Four public names, unchanged, so not one call site in files.inc moved. Each
; loads the image if it is not there and far-calls into it; each REFUSES with
; CF=1 - the failure every caller already handles - and one AX for all four,
; dskw_fmt_go's, so no caller learned a new failure mode.
;
; There is no resident dskw_fmt_row. SPEC.md 2.8.6 moved the status line's
; composer INTO the image as dskw_fmt_line_x, which calls dskw_fmt_row_x
; directly, and nothing outside the image has asked for a row since.
; dskw_fmt_load - is the image in RAM? (fm_c_format asks this too)
; out: CF=1 it is not. AX and every other register preserved: `pop ax` and
;      `ret` write no flag, so mod_need's CF reaches the caller intact
dskw_fmt_load:
    push ax
    mov al, MOD_FMT
    call mod_need
    pop ax
.in:
    ret

; dskw_fmt_go - the four stubs' shared prologue, which REFUSES FOR THEM
; out: returns to the stub ONLY when the image is in RAM. When it is not, the
;      stub's own return is dropped and this returns straight to the STUB'S
;      CALLER with CF=1 and AX = FERR_NODISK - every stub's refusal, so not
;      one of them carries a `jc` or a refusal tail of its own. Every other
;      register is preserved either way; `pop` and `mov` write no flag.
;
; NOT for a caller that wants to hear CF and carry on - fm_c_format arms the
; swap prompt on it, and calls dskw_fmt_load above for exactly that reason.
;
; FERR_NODISK is dskw_fmt_probe_x's own refusal for a medium it cannot read -
; the nearest true thing, and the toast names the disk either way. It is now
; dskw_format's and dskw_fmt_line's refusal too, which costs them nothing
; they promised: the format's one caller says AX's FERR_* on the CF=1 arm, and
; every dskw_fmt_line site reloads AL or has AX banked round the call
; (files.inc). THE IMAGE CANNOT BE ABSENT ON THE LINE'S PATH anyway: a prompt
; is armed by a probe that loaded it and taken down by the fm_edit_end that
; drops it.
dskw_fmt_go:                    ; STKBALANCE-OK: the refusal returns past the
    call dskw_fmt_load          ; STUB - its `pop ax` drops the stub's return,
    jnc dskw_fmt_load.in        ; so the four stubs need no refusal of their own
    pop ax                      ; the stub's return: its caller hears the refusal
    mov ax, FERR_NODISK
    ret

dskw_fmt_probe:
    call dskw_fmt_go
    call far [FMFP + FME_PROBE*4]
    ret

dskw_format:                    ; [fm_fmtrow], proved and fallen back as
    call dskw_fmt_go            ; dskw_fmt_do_x says
    call far [FMFP + FME_FORMAT*4]
    ret

; dskw_fmt_line - the formatter's own status line (SPEC.md 2.8.6)
;
; dskw_fmt_row's twin in every respect, including the one that matters: it is
; called from the STATUS LINE's composer, once per repaint while a format
; prompt is up, and the prompt can only have been armed by a probe that
; already loaded the image. Its refusal leaves an empty string, so a line
; composed after the image somehow went away is BLANK rather than rubbish:
; the NUL goes down FIRST, and the image's line overwrites it from the same DI.
dskw_fmt_line:
    mov byte [di], 0
    call dskw_fmt_go
    call far [FMFP + FME_LINE*4]
    ret

%ifdef OS88_ASSOC
; -----------------------------------------------------------------------------
; asc_flush - bring volume DL's ASSOC.DAT up to date (SPEC.md 54.7.6.4)
; in:  DL = the volume, AL = 0 incremental / 1 full - OSAPI_ASSOC_FLUSH's own
;      registers, so the cell's far entry below is the call and nothing else
; out: CF=0 = it describes the volume now; CF=1, AX = FERR_* = it could not -
;      FERR_NODISK when the image itself could not be had. SILENT either way
; clobbers: AX on CF=1 (the code), flags
;
; The format image's fifth entry, and the formatter's own load. dskw_fmt_go
; returns past ITS CALLER on a refusal, and its caller is this routine, so a
; refusal answers asc_flush's own caller - CF=1, AX = FERR_NODISK - with
; fm_fmt_drop skipped: a refused mod_need leaves no image (MODR_SEG is 0 on
; every .fail), so the drop it skips would have freed nothing (kernel size
; pass 13: this was two nested routines so the drop always ran). The image is
; dropped again afterwards, WHATEVER held it: no formatter code can be on the
; stack here (a flush runs on the UI task's idle pass, or from a package's own
; call), and a format prompt that was holding it reloads it through
; dskw_fmt_go like every other formatter stub does - one read, in the rare
; case the two overlap.
; THE HOLD (SPEC.md 54.7.6.4): AL with ASCF_NOFLUSH flushes nothing. With
; ASCF_HOLD as well it LOADS the image and keeps it, without it it RELEASES -
; loading nothing - and either way that is all it does. A flush leaves the
; hold as it found it, so the runtime flush the UI task posts cannot drop an
; image an installer is holding; fm_fmt_drop is where the hold is honoured.
; -----------------------------------------------------------------------------
asc_flush:
    test al, ASCF_NOFLUSH
    jz .run
    and al, ASCF_HOLD
    mov [asc_hold], al
    jz .rel                     ; (`mov` leaves the `and`'s ZF)
    call dskw_fmt_go            ; acquire: a refusal answers our caller
.rel:
    xor ax, ax                  ; acquire and release answer CF=0, AX=0
    jmp short .drop
.run:
    call dskw_fmt_go            ; ...as does a refusal here
    call far [FMFP + FME_ASCW*4]
.drop:
    pushf
    call fm_fmt_drop            ; ...which a hold makes a no-op
    popf
    ret

; OSAPI_ASSOC_FLUSH's far entry (a door cell, SPEC.md 54.5): the rare cold slot
; far-calls its body (the door's RCS kind), and asc_flush ends in a near ret
osapi_assoc_flush_x:
    call asc_flush
    retf
%endif

; fm_fmt_drop - the formatter is finished with (SPEC.md 2.8.3)
;
; Called from every path that ends a format confirmation, which is the one
; moment nothing is on the module's stack and nothing will call it again.
fm_fmt_drop:
%ifdef OS88_ASSOC
    cmp byte [asc_hold], 0      ; HELD for an installer (SPEC.md 54.7.6.4):
    jne .held                   ; the copy on the boot volume may no longer
%endif                          ; be this kernel's, so this one stays
    push ax
    mov al, MOD_FMT
    call mod_drop
    pop ax
.held:
    ret


; -----------------------------------------------------------------------------
section .bss

; --- the located / staged directory entry ------------------------------------
%ifdef DSKW_WSEQ
dws_rec:      resb DWS_RECW*2   ; WRITE_SEQ's ONE stream record (18.4.9): the
                                ; entry's head and size, where the entry is,
                                ; and the file's last cluster (the held tail),
                                ; as the stream's last call left them...
%ifdef OS88_FAT32
dws_last      equ dws_rec + DWS_RECW*2 - 8   ; (dwords on kern_mega)
dws_hfirst    equ dws_rec + DWS_RECW*2 - 4
%else
dws_last      equ dws_rec + DWS_RECW*2 - 4
dws_hfirst    equ dws_rec + DWS_RECW*2 - 2   ; the HELD chain's head: .hmore
%endif
                                ; puts it back in dskw_first after every call
dws_vol:      resb 1            ; ...and its volume. The held stream's too
dws_hold:     resb 1            ; 1 = a HELD stream is pending (dws_commit),
                                ; 0FFh = pending and POISONED (dws_hlose)
dws_flg:      resb 1            ; inside WRITE_SEQ: WSQF_*. ADJACENT to
                                ; dws_hold: the gates read one word
dws_hlink:    CLURES 1          ; the file's committed last cluster; 0 = empty
dws_keep:     resb 1            ; 1 = the pending hold may outlive a WAKE
                                ; (WSEQF_KEEP on a fixed disk, 18.4.9.3)...
dws_inwk:     resb 1            ; ...and 1 = ui_task is inside one. ADJACENT,
                                ; keep low: gfx_unlock reads the pair as one
                                ; word and skips the commit at exactly 0101h
%endif
dskw_raw:     resb 32           ; one raw 32-byte entry, staged in the kernel
                                ; segment (the write path's dsk_ent)
dskw_dsec:    LBARES 1            ; the found entry's sector LBA, 32 bits...
dskw_doff:    resw 1            ; ...and its offset within that sector
dskw_prev:    CLURES 1          ; dskw_wdata: the cluster before the one being
                                ; written, awaiting its link - and at the end,
                                ; the chain's LAST...
dskw_first:   CLURES 1          ; ...and the new chain's head (0 = empty file).
                                ; Here and not beside dskw_cur so that dws_rec
                                ; takes both
dskw_fsec:    LBARES 1            ; the first reusable slot's, high word FFFFh
                                ; = none (SPEC.md 18.7.5)
dskw_foff:    resw 1
%if dskw_doff - dskw_dsec != DSKW_LBASZ || dskw_foff - dskw_fsec != DSKW_LBASZ
    %error "each slot's offset must follow its LBA: dskw_here stores both"
%endif
%ifdef DSKW_WSEQ
%ifdef OS88_FAT32
%if dskw_first + 4 - DWS_REC0 != DWS_RECW*2 || dskw_dsec != dskw_raw + 32
    %error "dws_load moves @20..31, dskw_dsec, dskw_doff, dskw_prev and dskw_first as ONE run: keep them adjacent"
%endif
%elif dskw_first + 2 - DWS_REC0 != DWS_RECW*2 || dskw_dsec != dskw_raw + 32
    %error "dws_load moves the entry's head and size, dskw_dsec, dskw_doff, dskw_prev and dskw_first as ONE run: keep them adjacent"
%endif
%endif
dskw_n83:     resb 11           ; the 11-byte raw name being looked for.
                                ; EVERY WRITER STORES ELEVEN: dskw_name83's
                                ; pad loop, dskw_copy11 (a BYTE loop) and
                                ; FSCK.DRV's 5 x stosw + stosb - so nothing
                                ; reaches dskw_cursec behind it. (dskw_n83b,
                                ; the rename target's, held across the scan,
                                ; went in kernel size pass 21: both renames
                                ; parse the new name a second time, out of
                                ; the pointer in BX. A dskw_pad after it had
                                ; gone before, for the alignment an 8-bit bus
                                ; does not charge for; its sibling dskw_pad2
                                ; below took a narrowing first)
dskw_cursec:  resw 1          ; dskw_find: the sector being scanned (its
                                ; high word is [dsk_c2hi], SPEC.md 18.7.5)
dskw_fend:    resb 1            ; 1 = that free slot is the 00h terminator
dskw_new:     resb 1            ; 1 = this write is creating the entry
dskw_zapnext: resb 1            ; 1 = re-zero the slot after the one written.
                                ; (dskw_isdir is NOT here - see .text above.)
                                ; A `dskw_pad2` USED TO FOLLOW, and every
                                ; grep in the tree called it dead - the
                                ; declaration was its only mention. It was
                                ; not: :2717 was the one
                                ; `mov word [dskw_zapnext], 0` of six stores,
                                ; so a neighbour's WORD store was zeroing the
                                ; pad and deleting it would have put that zero
                                ; into dskw_seg's low byte, in the middle of
                                ; the write path. Narrowing that one store to
                                ; `mov byte` is what made the pad free, and
                                ; the pad then went. THE ORDER MATTERED and
                                ; the two halves have to stay together.

; --- the transfer in progress -------------------------------------------------
; dskw_src FIRST and dskw_seg right behind it, IN THAT ORDER: dskw_czexp
; loads the pair with one `lds si, [dskw_src]` (SPEC.md 20.14.2)
dskw_src:     resw 1            ; the caller's buffer offset, 0..15 after
                                ; dskw_norm has folded the rest into the
                                ; segment - HELD for the whole transfer,
                                ; because the segment is what moves (SPEC.md
                                ; 18.4.1)...
dskw_seg:     resw 1            ; ...and that segment (ES at entry), right
                                ; behind it for the `lds`
dskw_wseg:    resw 1            ; the advancing source/destination segment
                                ; (+32 paragraphs per 512-byte sector)
dskw_czseg:   resw 1            ; a COMPRESSED read's (SPEC.md 20.14): the
                                ; segment it expands INTO - the caller's own
                                ; base, banked before R is folded into
                                ; [dskw_seg]
%if dskw_wseg - dskw_seg != 2 || dskw_czseg - dskw_wseg != 2
    %error "dskw_seg, dskw_wseg and dskw_czseg must stay adjacent (mem_rr_tab names them as one row)"
%endif                          ; ADJACENT ON PURPOSE: memory.inc's mem_rr_tab
                                ; names the three as ONE row of three words
                                ; (kernel size pass 21: dskw_czseg was a row of
                                ; its own, -4)
%if dskw_seg - dskw_src != 2    ; ...and dskw_src:dskw_seg is a far pointer
    %error "dskw_src and dskw_seg must stay adjacent (lds si, [dskw_src])"
%endif
%ifdef KERN_MEGA
dskw_hi:      resb 1            ; 1 = [dskw_seg] is a SELECTOR above 1MB and
                                ; not a segment (dskw_hiseg)
%endif
dskw_len:     resw 1            ; the file's byte count, low word...
dskw_lenhi:   resw 1            ; ...and high (the DX:AX answer on a read)
dskw_cap:     resw 1            ; the destination's capacity, low word...
dskw_caphi:   resw 1            ; ...and high
%ifdef OS88_SHORTCUTS
dskw_trunc:   resb 1            ; 1 = read a PLAIN file's first [dskw_cap]
                                ; bytes rather than refuse it as too big -
                                ; mod_need's settings core, for one read
                                ; (SPEC.md 2.8.7). Zero at boot, like .bss
%endif
dskw_rem:     resw 1            ; sectors still to move
dskw_tail:    resw 1            ; bytes in the partial final sector (0 = none)
dskw_rlba:    LBARES 1            ; the pending data run: its first LBA, 32
                                ; bits (SPEC.md 18.7.5)...
dskw_rlen:    resw 1            ; ...how many sectors are in it (0 = none)...
dskw_rcap:    resw 1            ; ...and the most it may ever hold
dskw_clba:    LBARES 1            ; the whole-sector walk's cursor inside a take
dskw_fop:     resb 1            ; 0 = read, 1 = write, for the ONE flush body
                                ; the two data walkers share (SPEC.md 18.4.2)
                                ; - dsk_op's idiom, and for dsk_op's reason:
                                ; the run arithmetic must not be able to
                                ; differ between reading and writing
dskw_take:    resw 1            ; sectors this cluster contributes
dskw_cur:     CLURES 1          ; the cluster being written / read
dskw_rt_home:  CLURES 1         ; dskw_rmtree: the directory it was called in
dskw_rt_top:   CLURES 1         ; ...the folder it was asked to remove
dskw_rt_clus:  CLURES 1         ; ...the entry the scan last named
dskw_rt_guard: resw 1           ; ...iterations left (DSKW_RT_MAX)
dskw_rt_attr:  resb 1           ; ...that entry's attribute byte
dskw_rt_ioerr: resb 1           ; ...the scan ended on a read error
dskw_rt_name:  resb 11          ; ...the caller's name as 11 RAW bytes. A
                                ; 12th kept the buffer even-sized, for a bus
                                ; this target has not got; it went in kernel
                                ; size pass 21 with dskw_n83b's eleven, which
                                ; keeps every .bss word after them at the
                                ; parity it had
%ifdef OS88_FAT32
dskw_skh:     resw 1            ; a cluster walk's count, HIGH word: a FAT32
                                ; file can outgrow 65,535 clusters (19.12.3)
dskw_acnt:    resd 1            ; dskw_alloc32's candidates
dskw_czl:     resw 1            ; a FAT32 entry's U, low word: the hint's CZL
                                ; cannot be @20 there, which is FstClusHI
                                ; (SPEC.md 19.12.6) - dskw_czlget reads it
%endif
dskw_oldclus: CLURES 1          ; the replaced chain's head, freed after the
                                ; commit (0 = there was none)
dskw_uz:      resw 1            ; a COMPRESSED read (SPEC.md 20.14): what the
dskw_uzhi:    resw 1            ; entry's hint says the file expands to, 32
                                ; bits of it, and what the caller is told it
                                ; read. BEVERLY.MOD is 116,085 bytes, which is
                                ; the whole reason this is not one word
                                ; (its segment, dskw_czseg, sits beside
                                ; dskw_wseg for mem_rr_tab's row)
%ifdef KERN_MEGA
dskw_czsrc:   resw 1            ; ...and ABOVE 1MB the packed bytes' OFFSET,
                                ; banked before the read: that read moves
                                ; [dskw_src] on a run at a time (dskw_flushrun).
                                ; A WRITE banks byte 0 here too, for the
                                ; stamp (dskw_wdata, dskw_czstamp)
%endif
dskw_date:    resw 1            ; dskw_now: the FAT-encoded date...
dskw_time:    resw 1            ; ...and time
; --- dskw_read_at's arguments, banked (SPEC.md 18.4.4) -----------------------
; Module scratch on dsk_op's terms: the disk is the UI task's (SPEC.md 18) and
; a transfer holds sch_lock, so nothing can be inside this twice.
dwr_buf:      resw 1            ; the caller's buffer offset (ES is theirs)
dwr_cap:      resw 1            ; ...and its capacity in bytes
%ifdef DSK_STREAM               ; ...TWO OF THEM ARE READ_SEQ'S CURSOR on
dwr_off     equ dwr_c + FSEQ_OFF ; kern_big (SPEC.md 18.4.8): the offset and
dwr_sz      equ dwr_c + RSQ_SIZE ; the size are the cursor's own fields, so
%else                           ; READ_AT leaves them where the wrapper wants
dwr_off:      resd 1            ; them. Outside a READ_SEQ call [dwr_c]'s
dwr_sz:       resd 1            ; generation is 0 and these are plain scratch,
%endif                          ; which is all READ_AT and WRITE_AT ask. The
                                ; CLUSTER is not one of them and must never
                                ; be: +6 is the wrapper's, written on success
                                ; only, or a FAILED read hands back a cursor
                                ; already one link on (dskw_read_at's .atclus)
dwr_clb:      resw 1            ; bytes per cluster on this volume
%ifdef OS88_FAT32
dwr_sh:       resb 8            ; dwr_seed32: the seeded cursor's IDX..SIZE,
dwr_shg:      resw 1            ; ...its generation,
dwr_shv:      resb 1            ; ...its volume
dwr_curh:     resw 1            ; ...and RSQ_CUR's high word (19.12.8)
%endif
dwr_take:     resw 1            ; bytes this call will deliver
dwr_end:      resd 1            ; dskw_write_at: offset + count (SPEC.md
                                ; 18.4.7.2), which decides both whether the
                                ; tail may round and whether the size moves

section .text

section .cold                   ; far entries (SPEC.md 2.6): the resident
                                ; thunks in kernel.asm far-call these, and
                                ; these near-call the bodies above - so every
                                ; routine here keeps its ordinary near `ret`
                                ; (dwf_dskw_vstat, whose body nothing near-
                                ; calls, is the one far entry that IS its
                                ; body, above)
dwf_dskw_delete:        call dskw_delete_x
                    retf
dwf_dskw_dfree:         call dskw_dfree_x
                      retf
dwf_dskw_read:          call dskw_read_x
                    retf
dwf_dskw_rename:        call dskw_rename_x
                    retf
dwf_dskw_stat:          call dskw_stat_x
                    retf
%ifdef OS88_FAT32
dwf_dskw_czknow:        call dskw_czknow    ; DISKOPS's cmz_sizes on a FAT32
                    retf                    ; volume: the header, staged (19.12.6)
%endif
%ifdef DSKW_SYSW
dwf_dskw_write_sys:     mov byte [dskw_syswr], 1    ; ...and the plain
%endif
dwf_dskw_write:         call dskw_write_x           ; write, which clears it
                    retf
dwf_dskw_mkdir:         call dskw_mkdir_x
                    retf
dwf_dskw_read_at:       call dskw_read_at_x
                    retf
%ifdef KERN_SMALL
dwf_dskw_write_at:      cmp dx, -1  ; DX = 0xFFFF IS the append (SPEC.md
                        jne dwf_dskw_wat_no ; 18.4.7.3), which is what
%endif                  ; OSAPI_FILE_APPEND was withdrawn for (kernel size
dwf_dskw_append:        call dskw_append_x  ; pass 19) - so kern_small
                    retf                    ; answers that offset and
                                ; refuses every other: DOS.O88 does not ship
                                ; on the small disks, os88data.inc's od_write
                                ; takes its full arm (SPEC.md 19.9.1), and
                                ; the INSIDE arm is kern_big's
%ifndef KERN_SMALL
dwf_dskw_write_at:      call dskw_write_at_x
                    retf
%ifdef KERN_BIG
%ifndef KD_BUILD
dwsf_commit:            push ax         ; gfx_unlock's (SPEC.md 18.4.9): every
                        call dws_commit ; register kept, the answer dropped -
                        pop ax          ; an unlock has nobody to tell
                    retf
%endif
%endif
%else                           ; (kern_big's READ_SEQ door is its body)
dwsf_dskw_write_seq:            ; ...and the cell's fenced way in to it
dwf_dskw_write_seq:             ; SPEC.md 18.4.9: kern_big's alone too
dwf_dskw_read_seq:  mov ax, FERR_NAME   ; SPEC.md 18.4.8: kern_big's alone, and
                                        ; the cell is in both kernels (20.8
                                        ; rule 4) - falling into the refusal
dwf_dskw_wat_no:    stc         ; every caller tests CF (SPEC.md 18.4.7.4).
                    retf        ; Cold, because the N cell reaches the far
                                ; entry by name (SPEC.md 20.3.2)
%endif
; THE AL DISPATCH IS HERE, in the COLD far entry, and not in a second resident
; thunk: both bodies are already cold, so branching here costs one far entry
; and one `.text` thunk instead of two of each (SPEC.md 18.6).
%ifndef KD_BUILD            ; ...and AL=1 is the tree arm, gated with it
dwf_dskw_rmany:         or  al, al              ; the empty folder or the
                    mov ax, DSKW_B_RMDIR        ; tree, both dskw_wrap7's
                    jz .go                      ; bodies (SPEC.md 18.5.3):
                    mov ax, DSKW_B_RMTREE       ; `mov` keeps ZF
.go:                call dskw_wrap7
                    retf
%endif                      ; KD_BUILD - the file manager is the only caller
                            ; and no kerndos root has one

%ifndef KD_BUILD
%ifdef DSKW_DIRMOD
; dskw_dirb - kern_small's directory mutations (SPEC.md 18.5.3): New Folder,
; Rename, the empty folder and the tree, all four in DISKOPS.DRV, as ONE
; dskw_wrap7 body entered at the verb's own byte: wrap7's `call ax` leaves
; AX = the entry, so the three `nop`s each caller runs fewer of are the verb.
; Only a new hold is dropped: Compress calls Rename from inside this same
; image and must retain its code. mod_need/clo_need read and restore the
; target mount before any verb executes.
; (diskops.inc asserts that the four CLV_* are consecutive from CLV_MKDIR)
dskw_dirb:                      ; +0 New Folder
    nop                         ; +1 Rename
    nop                         ; +2 the empty folder
    nop                         ; +3 the tree
    sub ax, dskw_dirb - CLV_MKDIR   ; AL = the verb, CLV_MKDIR + the entry
    xchg dx, ax                 ; DL = it (DX is dskw_wrap7's to restore)
    cmp byte [dsk_mntok], 1     ; THE GATE FIRST, before anything loads: a
    jne .nodisk                 ; shut gate makes mod_need bank the BOOT
                                ; volume's root, and the load would leave
                                ; the verb standing there with the gate open
    DSKW_DIRRUN                 ; the load, the verb and the drop
    ret
.nodisk:
    mov ax, FERR_NODISK         ; dskw_gate's own answer (SPEC.md 18.5.3):
    stc                         ; nothing is held yet, so nothing is dropped
    ret
%endif

%ifdef DSKW_DIRMOD
dskw_dir_mkclus_f:              ; mkclus's BP is its near cold callback
    call dskw_mkclus
    retf
%endif
%ifdef OS88_REDIR
dskw_dir_fsop_f:                ; fsop's BP is its FSV_* verb
    call dskw_fsop
    retf
%endif
%endif

section .text
