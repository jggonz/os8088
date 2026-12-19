; =============================================================================
; os8088 - RAMDISK.DRV
;
; A DRVC_FILE driver (SPEC.md 62.9): a volume whose contents come from
; somebody ANSWERING QUESTIONS ABOUT FILES rather than about sectors. It has
; no BPB, no FAT, no directory to walk and no int 13h behind it at all -
; dsk_xfer refuses it outright - and the Disk window, the desktop zone, the
; sort, the `..` synthesis, the loader, the Standard File dialog and the copy
; engine all work on it unchanged.
;
; IT WAS THE REDIRECTOR'S HARNESS AND IT STILL IS. SPEC.md 62.9.3 is explicit:
; the harness for the redirector is a RAM DISK and not NET.DRV, because a RAM
; disk needs no hardware and so every branch site the redirector added to the
; kernel runs on a cycle-accurate 8088 in a container - which block mode never
; had, and which is why two of ITS bugs reached the field. Six more have been
; found here since.
;
; WHAT SPEC.md 62.9.9 ADDS IS THE OTHER HALF: a RAM disk worth having on the
; machine. That is a different set of questions - how big, where the store
; lives on a machine with memory above 1MB, and how anything put on it
; survives the power going off - and it is why this file is now five:
;
;   rdabi.inc    what this image and RAMPAGE.DRV both have to agree about
;   rdstore.inc  the store: chained extents, conventional or extended
;   rdfsv.inc    the directory and the FSV_* verbs
;   rdimg.inc    the settings, the mount, and the volume as one file
;   rdpage.inc   loading the page image, and the calls each way through it
;
; TICKING THE ROW MOUNTS NOTHING (SPEC.md 62.9.13). Attach claims no memory
; and adds no volume; the Control Panel's Ram Disk page is what does both, and
; DRVV_READY only restores a preserved image if one was asked for.
;
; ES IS KERNEL_SEG ON ENTRY TO EVERY CALLBACK (SPEC.md 20.1). Every string
; instruction in this tree therefore loads its own segments and puts them
; back; a bare `rep stosw` here writes into the kernel's own image, which is
; the trap apps/modplug shipped with until it was caught.
; =============================================================================

%define OS88_DRV_HIGHOK          ; kern_mega may run this image above 1MB
                                ; (KERN-MEGA-PLAN item 82): rd_fold leaves an
                                ; LDT selector's offset unfolded
%include "os88drv.inc"
%include "rdpkg.inc"            ; the package ABI - the same file the PACKAGE
                                ; includes, so the two ends cannot drift

    OS88_DRIVER 'Ram Disk', DRVC_FILE2, rd_entry  ; the SECOND file class
                                ; (SPEC.md 62.9.19), so the cable can be
                                ; attached beside it

%include "rdabi.inc"

; -----------------------------------------------------------------------------
; The service table (SPEC.md 51.2). DSV_BLK is 0 and that is the point: this
; volume has no sectors, so there is nothing for the kernel to ask for.
;
; THE PAGE CELLS ARE TRAMPOLINES (SPEC.md 62.9.9): the page's body is a second
; image read off the system volume when it is first painted. DSV_CPNAME is the
; one thing that has to stay resident, because cp_list draws it with font_str
; and the kernel stages it at attach.
; -----------------------------------------------------------------------------
rd_svc:
    dw FSCAP_LOCAL              ; DSV_CAPS    - sound's word, and on a
                                ; DRVC_FILE driver it is ours: OUR READS ARE
                                ; MEMORY (SPEC.md 62.9.2.2). A store claim and
                                ; a `rep movsw`, or an XMS block move - no
                                ; wire, no seek, no motor - so the mount
                                ; HARVESTS package icons off this volume
                                ; instead of taking 62.9.2.1's cache-only
                                ; pass. NET.DRV leaves it clear and keeps that
                                ; pass, which is what it was written for
    dw 0                        ; DSV_FM
    dw 0                        ; DSV_STREAM
    dw 0                        ; DSV_TICK
    dw 0                        ; DSV_RELINST
    dw rd_name                  ; DSV_NAME
    dw 0                        ; DSV_TONE
    dw 0                        ; DSV_TIERS
    dw 0                        ; DSV_BLK     - NO SECTORS (SPEC.md 62.9)
    dw rd_name                  ; DSV_CPNAME  - the Control Panel row's label,
    dw rd_page_paint            ; DSV_CPPAINT   and the three cells behind it,
    dw rd_page_click            ; DSV_CPCLICK   each of which is a trampoline
    dw rd_page_closed           ; DSV_CPCLOSE   into RAMPAGE.DRV
    dw rd_fsv                   ; DSV_FS      - ...and the verbs
    dw rd_page_key              ; DSV_CPKEY   - ...and the one page in the
                                ; machine that can be typed into (SPEC.md
                                ; 31.9.2), which is a fourth trampoline
    dw rd_page_up               ; DSV_CPUP    - the page acts on the RELEASE
    dw rd_page_drag             ; DSV_CPDRAG  - ...and its pressed control
                                ; follows the pointer (SPEC.md 13.8.4)
    dw rd_pkg                   ; DSV_PKGCALL - and a PACKAGE may call us
                                ; (SPEC.md 20.11). This driver is the package
                                ; door's HARNESS as much as it is software -
                                ; tests/drvcall drives it with no card and no
                                ; cable, which is the only way the fence and
                                ; the ES contract get exercised in a container
    times DSV_SIZE - ($ - rd_svc) db 0
                                ; ...AND THE PAD, which is not decoration:
                                ; drv_publish copies DSV_SIZE bytes whatever
                                ; the table's length, so a table that stops
                                ; short hands the kernel whatever FOLLOWS it
                                ; as a published cell. This one stopped at
                                ; DSV_CPKEY and rd_fsv is the next label, so
                                ; when SPEC.md 13.8.4's two cells landed the
                                ; kernel read `rd_list` as DSV_CPUP and a
                                ; release on this page would have far-called
                                ; the FILE LISTER as a mouse handler.
                                ; sound.asm and debug.asm had the idiom
                                ; already; it is the one that self-heals when
                                ; DSV_SIZE grows again

; --- the FSV_* table DSV_FS points at, in OUR segment (SPEC.md 62.9.1) -------
rd_fsv:
    dw rd_list                  ; FSV_LIST
    dw rd_chdir                 ; FSV_CHDIR
    dw rd_stat                  ; FSV_STAT
    dw rd_read                  ; FSV_READ
    dw rd_write                 ; FSV_WRITE
    dw rd_append                ; FSV_APPEND
    dw rd_readat                ; FSV_READAT
    dw rd_delete                ; FSV_DELETE
    dw rd_rename                ; FSV_RENAME
    dw rd_mkdir                 ; FSV_MKDIR
    dw rd_rmdir                 ; FSV_RMDIR
    dw rd_dfree                 ; FSV_DFREE
    dw rd_enum                  ; FSV_ENUM
    dw 0                        ; FSV_COPY - DELIBERATELY NOT IMPLEMENTED.
                                ; 62.9.8's whole safety property is that a
                                ; driver may decline and fcp_xfer streams as
                                ; before, and the only way to TEST that is a
                                ; DRVC_FILE volume which declines. A RAM disk
                                ; copy is a memcpy either way, so there is no
                                ; win here to give up - and this is the
                                ; harness for the branch rather than a user
                                ; of it. The row still exists because the
                                ; table is indexed by verb and dispatching
                                ; past its end is a wild far call
    dw 0                        ; FSV_RMTREE - DECLINED, on the same reasoning
                                ; and for the same job (SPEC.md 62.10.7). The
                                ; kernel's fallback for an unpublished verb is
                                ; the empty-only FSV_RMDIR, which is what every
                                ; redirected volume did before the verb
                                ; existed, and this is the only DRVC_FILE
                                ; driver that can exercise it
rd_fsv_end:
%if rd_fsv_end - rd_fsv != FSV_SIZE
  %error "ramdisk: the FSV_* table is not FSV_SIZE bytes - a swallowed row?"
%endif

rd_name:    db 'Ram Disk', 0
rd_label:   db 'RAM', 0         ; DV_LBL is 7 bytes inline (SPEC.md 18.7.3)
rd_s_nopage: db 'Ram Disk needs the system disk', 0

; =============================================================================
; ENTRY
; =============================================================================
rd_entry:
    cmp al, DRVV_ATTACH
    je rd_attach
    cmp al, DRVV_DETACH
    je rd_detach
    cmp al, DRVV_READY
    je rd_ready
    stc                         ; a verb we do not implement is REFUSED: CF = 0
    ret                         ; is "I did it" (SPEC.md 51.2.2)

; -----------------------------------------------------------------------------
; DRVV_ATTACH - there is no hardware, so this cannot fail
; out: CF=0 and SI = the service table
;
; ALL-OR-NOTHING (SPEC.md 51.6 rule 1) is trivially honoured: nothing is
; probed, nothing is hooked, no vector is taken AND NO MEMORY IS CLAIMED. The
; store used to be claimed at DRVV_READY and the volume mounted there with it;
; both are the page's now (SPEC.md 62.9.13), because the size and the location
; are questions that can only be answered before the store is claimed.
;
; AND THERE IS NO DIRECTORY TO CLEAR. It lives in the chain table's claim
; (SPEC.md 62.9.13.1), which does not exist until Mount - so the image this
; attach runs in is 2,304 bytes smaller than the one that carried it, and
; [rd_cwd] is 0 because the image was loaded a moment ago.
; -----------------------------------------------------------------------------
rd_attach:
    mov si, rd_svc
    clc
    ret

; -----------------------------------------------------------------------------
; DRVV_READY - the earliest point a fence keyed on our publication answers
;              (SPEC.md 51.2.2)
;
; Three things, and only the last of them touches a disk. The system volume is
; banked for RAMPAGE.DRV while drv_load's bracket still has us standing on it
; (SPEC.md 62.9.9); the settings come out of SYSTEM.CFG's blob; and if they
; ask for it, a preserved image is restored and mounted.
;
; A FAILED RESTORE IS QUIET (SPEC.md 62.9.12) - the disk the image was on may
; simply not be in the drive, and a machine that boots to a notice because a
; RAM disk could not be restored is worse than one that boots without it. The
; code is banked and the page reports it when it is next opened.
; -----------------------------------------------------------------------------
rd_ready:
    call rd_page_home
    call rd_cfg_load
    call rd_boot_restore
    clc                         ; a refused restore is the page's to report,
    ret                         ; not a reason to fail the attach

; -----------------------------------------------------------------------------
; DRVV_DETACH - cannot fail (SPEC.md 51.6 rule 1)
;
; The kernel drops our volume itself before it frees the image, and since
; DV_CLASS it drops OURS rather than every driver-backed row (SPEC.md 51.8) -
; but the store, the bounce, the extended block and the page image are all
; given back explicitly here, because a claim owned by a segment that is about
; to be freed is exactly the thing SPEC.md 51.6 says to hand over before
; returning rather than after.
; -----------------------------------------------------------------------------
rd_detach:
    call rd_page_drop
    call rd_unmount
    clc
    ret

%include "rdstore.inc"
%include "rdfsv.inc"
%include "rdimg.inc"
%include "rdpage.inc"
%include "os88rseq.inc"         ; os88_rseq: READ_AT's registers, READ_SEQ's walk

; =============================================================================
; THE SEED TREE - `make ramseed` only (SPEC.md 62.9.5.1)
;
; Two levels of directory, three text files and a copy of MINES.O88, laid into
; the store at MOUNT rather than at attach, because that is where a store now
; exists to lay them into. It is OFF by default: the files cost the shipped
; floppy 1.8KB of driver image to carry a package it already has.
;
; MINES.O88 is the real package, embedded from build/ (the Makefile passes
; -I build). It is what makes "a package launches off a redirected volume" a
; thing that can be clicked rather than argued - and it proves 62.9.2's other
; half by accident: MINES has an EMBEDDED ICON and draws with 25's generic one
; here, because a redirected volume has no first sector to harvest from.
;
; NEVER END A LINE IN THE TABLE BELOW WITH A BACKSLASH: NASM treats a trailing
; `\` as a LINE CONTINUATION even inside a comment, so an ASCII-art brace down
; the right-hand side silently swallows the row below it. That shipped here
; once and presented as an unrelated window refusing to open (SPEC.md 62.9.4).
; =============================================================================
%ifdef RDSEED
rd_d_readme:
    db 'This volume has no sectors.', 13, 10
    db 'Its contents come from RAMDISK.DRV answering', 13, 10
    db 'questions about FILES - no BPB, no FAT, and', 13, 10
    db 'no int 13h anywhere behind it.', 13, 10
rd_d_readme_end:

rd_d_notes:
    db 'Read by OSAPI_FILE_READ, which reaches', 13, 10
    db 'dskw_rbody, which asks FSV_STAT for a handle', 13, 10
    db 'and then FSV_READ for the bytes.', 13, 10
rd_d_notes_end:

rd_d_hello:
    db 'One level down, in DOCS.', 13, 10
rd_d_hello_end:

rd_d_bottom:
    db 'Two levels down, in DEEP. Going up from here', 13, 10
    db 'has to land on DOCS, which is what FSV_CHDIR', 13, 10
    db 'answering the parent handle buys.', 13, 10
rd_d_bottom_end:

rd_d_mines:
    incbin "mines.o88"
rd_d_mines_end:

; A SEED ROW IS NOT A DIRECTORY ROW, and it has its own offsets for exactly
; that reason: where a live row carries an extent byte and a 32-bit size, a
; seed carries a POINTER into this image and a 16-bit length. They share a
; stride and a name field and nothing else, and the first version of this read
; the seed's data pointer through RDE_SIZE - which is a length of 0x0123 for a
; file whose content happens to start there.
RDS_DATA    equ 4               ; dw: the content, an offset in our image
RDS_SIZE    equ 6               ; dw: how much of it

%macro RD_SEED 5                ; parent handle, type, data, size, name
%%row:
    db %1, %2, 0, 0
    dw %3
    dw %4
    db %5, 0
    times RDE_SZ - ($ - %%row) db 0
%endmacro

; The parent column is a HANDLE, and a handle is `row index + 1`, so DOCS is
; 1 and DEEP is 5 - which is why these are laid out parents-first.
rd_seed:
    RD_SEED 0, 2, 0, 0, 'DOCS'                                      ; -> 1
    RD_SEED 0, 0, rd_d_readme, rd_d_readme_end - rd_d_readme, 'README.TXT'
    RD_SEED 0, 0, rd_d_notes,  rd_d_notes_end  - rd_d_notes,  'NOTES.TXT'
    RD_SEED 0, 1, rd_d_mines,  rd_d_mines_end  - rd_d_mines,  'MINES.O88'
    RD_SEED 1, 2, 0, 0, 'DEEP'                                      ; -> 5
    RD_SEED 1, 0, rd_d_hello,  rd_d_hello_end  - rd_d_hello,  'HELLO.TXT'
    RD_SEED 5, 0, rd_d_bottom, rd_d_bottom_end - rd_d_bottom, 'BOTTOM.TXT'
rd_seed_end:
RD_NSEED    equ (rd_seed_end - rd_seed) / RDE_SZ
%if RD_NSEED > RD_MAXENT
  %error "ramdisk: more seeds than directory rows"
%endif
%if rd_d_mines_end - rd_d_mines > RD_MINKB * 1024
  %error "ramdisk: the seeded package does not fit the smallest store"
%endif

; Every row starts free (rd_dir_clear ran first, and left ES on the
; directory), then the seeds are laid in ORDER so that row i is seed i and the
; handles the seed table's parent column names come out right.
rd_seed_all:
    push si
    push di
    push cx
    mov si, rd_seed
    xor di, di                  ; row 0, at the top of the directory's claim
    mov cx, RD_NSEED
.one:
    push cx
    call rd_seed_one
    pop cx
    add si, RDE_SZ
    add di, RDE_SZ
    loop .one
    pop cx
    pop di
    pop si
    ret

; rd_seed_one - SI = a seed row (ours), ES:DI = its directory row
rd_seed_one:
    push ax
    push bx
    push cx
    push dx
    push si
    mov al, [si+RDE_PAR]
    mov [es:di+RDE_PAR], al
    mov al, [si+RDE_TYPE]
    mov [es:di+RDE_TYPE], al
    mov word [es:di+RDE_EXT], RD_NOEXT  ; a WORD now, and RD_NOEXT is 0xFFFF
    mov word [es:di+RDE_SIZE], 0
    mov word [es:di+RDE_SIZE+2], 0
    push si
    push di
    add si, RDE_NAME
    add di, RDE_NAME
    mov cx, 15
    call rd_scopy               ; DS:SI -> ES:DI, NUL and all
    pop di
    pop si
    mov cx, [si+RDS_SIZE]       ; the SEED's offsets, not a live row's
    or cx, cx
    jz .out                     ; a folder: no extent, no content
    push si
    mov si, di                  ; rd_chain_fit takes the ROW in SI and DX:CX
    xor dx, dx                  ; as the count - a seed is well under 64KB, so
    call rd_chain_fit           ; the high half is genuinely zero
    pop si
    jc .out                     ; a seed that will not fit simply is not
                                ; there, which is better than half there
    mov [es:di+RDE_SIZE], cx
    mov [rd_n], cx              ; rd_io takes its words in MEMORY (SPEC.md
    xor ax, ax                  ; 62.9.10): this many bytes, from the top of
    mov [rd_n+2], ax            ; the file...
    mov [rd_off], ax
    mov [rd_off+2], ax
    mov [rd_bufs], cs           ; ...out of this image
    mov ax, [si+RDS_DATA]
    mov [rd_bufo], ax
    mov si, di                  ; the ROW, whose extent rd_chain_fit just set
    mov ax, 0x0001              ; caller -> store, no reports
    call rd_io
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%endif

; =============================================================================
; rd_pkg - DSV_PKGCALL: a PACKAGE calling us (SPEC.md 20.11, rdpkg.inc)
; in:  BL = an RDPV_* verb, BH = DRVC_FILE (the class the kernel matched);
;      ES = THE CALLING PACKAGE'S SEGMENT, which no other entry point here
;      gets - everything else in this file is handed KERNEL_SEG in ES
; out: per verb. CF=1 with AX=0 for a verb we do not have, which is the same
;      answer the kernel gives for a driver that is not there: a package
;      testing CF alone cannot tell those apart and does not need to
;
; A NEAR PROC WITH A NEAR ret, like every other callback in a driver - the
; kernel reaches it through the header's dispatcher (SPEC.md 51.2), so there
; is no retf anywhere in this file and there must not be one here.
; =============================================================================
%if RDPV_IDENT != 0 || RDPV_UPCASE != 1 || RDPV_STATE != 2 || RDPV_MOUNT != 3 || RDPV_MOUNTC != 4 || RDPV_UNMOUNT != 5 || RDPV_MAX != RDPV_UNMOUNT
  %error "rd_pkg's ladder tests the verbs by their order"
%endif
rd_pkg:
    cmp bl, RDPV_MOUNTC
    ja .unmount                 ; an unchecked verb into a jump table is a
                                ; wild near call. The table is six entries and
                                ; these are compares, so it is a ladder instead
    je .mountc                  ; (one compare: MOUNTC, and UNMOUNT past it)
    cmp bl, RDPV_STATE
    je .state
    ja .mount                   ; (one compare: STATE, and MOUNT above it)
    or bl, bl
    jnz .upcase

    mov ax, RD_SIG              ; RDPV_IDENT. NASM puts the FIRST character in
    clc                         ; the LOW byte, so a caller storing AX stores
    ret                         ; 'D' then 'R' and the string reads DR

.upcase:                        ; RDPV_UPCASE: ES:SI, CX -> AX, in place
    push si
    push cx
    mov dx, si                  ; where it starts, so AX is end - start
    jcxz .done
.walk:
    mov al, [es:si]             ; ...THROUGH ES, and that is the whole test:
    or al, al                   ; this is the package's memory, not ours
    jz .done
    call rd_upper
    mov [es:si], al
    inc si
    loop .walk
.done:
    xchg ax, si
    sub ax, dx                  ; the length it found, and CF = 0: SI only
    pop cx                      ; ever moved forward
    pop si
    ret
; --- RDPV_UNMOUNT: give back an EMPTY store (SPEC.md 62.9.16) --------------
; out: CF=0 none is mounted now; CF=1 and AL = RDERR_HELD, nothing changed
;
; rd_unmount behind the one test that makes it safe for a package: a store
; holding any row is someone's, and a package that mounted one for itself
; may only give back what it emptied. rd_nfiles answers 0 with no store at
; all, and rd_unmount with none mounted is rd_store_free's no-op - so "none
; to begin with" is CF=0 by the same path. The setting is not touched.
.unmount:
    cmp bl, RDPV_UNMOUNT        ; = RDPV_MAX
    ja .none
    call rd_nfiles              ; AX = live rows
    or ax, ax
    mov al, RDERR_HELD          ; (MOV leaves the flags)
    stc
    jnz .held                   ; someone's: refused, nothing changed
    jmp rd_sv_unmount           ; THE PAGE'S UNMOUNT (rdpage.inc): the
                                ; volume, then the store and its table, CF = 0
.held:
    ret
.none:
    xor ax, ax
    stc
    ret

; --- RDPV_STATE: is there a store, and how big could one be (SPEC.md 62.9.16)
; out: CF=0, AL = [rd_vol] (0xFF = none), AH = [rd_loc], BX = the store's KB
;      (0 = none), CX = its free KB, DX = rd_kb_max, SI = free directory rows
;
; UI TASK ONLY, and it is rd_kb_max that says so: it asks OSAPI_MEM_AVAIL,
; which SPEC.md 20.6 rule 7 does not let a worker near. Everything else here
; is a read of our own segment. The other verbs in this file are worker-safe
; and these two are not, which is why rdpkg.inc states it per verb.
;
; THE CEILING IS ASKED LIVE, for rd_kb_max's own reason (SPEC.md 62.9.10.1):
; an application opening takes heap, so a figure staged at attach is a Mount
; that fails for a reason the caller cannot see.
.state:
    call rd_kb_max              ; BX = KB, and it clobbers nothing else
    mov dx, bx
    xor bx, bx                  ; no store: no size and no free space. The test
    xor cx, cx                  ; is [rd_have] and not [rd_vol], because it is
    cmp byte [rd_have], 0       ; the STORE the two figures describe - and
    je .st_dir                  ; rd_free_ext walks the chain TABLE, which a
                                ; freed store has given back (segment 0)
    mov bx, [rd_kb]
    push dx
    call rd_free_ext            ; AX = free extents...
    mul word [rd_extkb]         ; ...x the LIVE granule, which is the page's
    mov cx, ax                  ; own arithmetic (SPEC.md 62.9.10.5). DX comes
    pop dx                      ; back zero - 2,048 extents of 8KB is 16,384,
                                ; inside a word - but MUL wrote it, so the
                                ; ceiling is banked across the multiply
.st_dir:
    call rd_nfiles              ; AX = the live rows, so RD_MAXENT less them is
    mov si, RD_MAXENT           ; what a caller may still create
    sub si, ax
    mov al, [rd_vol]
    mov ah, [rd_loc]
    clc
    ret

; --- RDPV_MOUNT: mount a store of at least AX KB (SPEC.md 62.9.16) -----------
; in:  AX = KB wanted
; out: CF=0 and AL = the volume index; CF=1 and AL = RDERR_*
;
; UI TASK ONLY: rd_kb_max asks OSAPI_MEM_AVAIL and rd_mount registers a volume.
;
; IT SETS THE LIVE SIZE AND NOT THE SETTING. [rd_kb] is what rd_geom and
; rd_store_get read, so it is written; rd_cfg_mark is NOT called, so the size
; the user chose on the page is what the next boot restores. A package
; borrowing the RAM disk does not get to edit the machine's settings.
.mountc:                        ; RDPV_MOUNTC: the same, the KB in CX - the
    mov ax, cx                  ; register OSAPI_DRV_USE's DRVU_CALL passes
.mount:                         ; through, so the store is the MACHINE'S
    cmp byte [rd_vol], 0xFF
    jne .mounted                ; already up: its own index, whatever AX said,
                                ; and nothing resized. The caller has
                                ; RDPV_STATE for the size it actually got
    add ax, RD_STEPKB - 1       ; round UP to a whole step, which is what keeps
    jc .nomem                   ; the last chunk of a preserve cluster-aligned
                                ; (rdimg.inc's header). A size so large the
                                ; round WRAPS is a size no machine can fund,
                                ; and refusing it here is what stops it landing
                                ; back on RD_MINKB as a store that succeeds
    and ax, ~(RD_STEPKB - 1) & 0xFFFF
    cmp ax, RD_MINKB
    jae .msz
    mov ax, RD_MINKB            ; ...and never under the floor
.msz:
    push ax
    call rd_kb_max              ; BX = the largest store this machine will fund
    pop ax                      ; RIGHT NOW - and it is already clamped to
    cmp ax, bx                  ; RD_MAXKB, so a request past the arithmetic
    ja .nomem                   ; limit is refused here too and rd_geom keeps
                                ; its promise that nothing bigger reaches it
    push word [rd_kb]           ; BANKED, because a mount that fails must leave
    mov [rd_kb], ax             ; the machine as it found it - the same
    call rd_mount               ; property RDERR_MEM above has for free. The
    jnc .mok                    ; LIVE size is what rd_store_get calls rd_geom
    pop word [rd_kb]            ; off, so the extent, the count and the table
    stc                         ; all follow with no second poke; AL is
    ret                         ; rd_mount's own RDERR_*
.mok:
    pop ax                      ; the banked size, discarded
.mounted:
    mov al, [rd_vol]
    clc
    ret
.nomem:
    mov al, RDERR_MEM
    stc
    ret

; STATE
;
; A driver has no bss (os88drv.inc): its zeroed data is written as `db 0` in
; the image and ships on the floppy, which buys a load path with exactly one
; heap claim in it.
; =============================================================================
; --- THE STATE THAT DOES NOT START AT ZERO, all of it, here ------------------
; os88drv.py takes the image's TRAILING zeros off the file and drv_bss puts
; them back at load, so every word below that starts non-zero ends that run
; where it stands. Gathered here, ahead of the settings, the run reaches back
; to [rd_loc] and the file carries none of the zeros behind them (RDPV_UNMOUNT
; paid for itself this way: SPEC.md 62.9.16).
rd_sext:    dw RD_NOEXT         ; which extent the bounce is holding
rd_extkb:   dw RD_EXTMINKB      ; the geometry rd_geom derives from [rd_kb]:
rd_extb:    dw RD_EXTMINKB * 1024   ; the extent in KB and in bytes...
rd_extpara: dw RD_EXTMINKB * 64     ; ...in paragraphs, for a conventional
                                    ; store
rd_vol:     db 0xFF             ; the volume index we registered, FF = none

; --- the settings, and the blob they ride in ---------------------------------
; THESE SIX ARE THE BLOB'S OWN LAYOUT, RDC_KB to the end of RDC_NAME, so
; rd_cfg_load and rd_cfg_mark are one block copy each way rather than a field
; at a time. The %if below is what keeps the two from drifting.
rd_kb:      dw RD_DEFKB         ; the store's size. The DEFAULT lives here and
                                ; not in rd_cfg_load, so a machine with no
                                ; SYSTEM.CFG at all gets it
rd_loc:     db RDL_CONV
rd_flags:   db 0                ; RDCF_*
rd_idrv:    db 0                ; the preserved image: the volume it is on...
rd_icwd:    dw 0                ; ...its folder's first cluster...
rd_iname:   times 13 db 0       ; ...and its name
rd_cfg_end:
%if rd_loc - rd_kb != RDC_LOC - RDC_KB || rd_flags - rd_kb != RDC_FLAGS - RDC_KB || rd_idrv - rd_kb != RDC_DRV - RDC_KB || rd_icwd - rd_kb != RDC_CWD - RDC_KB || rd_iname - rd_kb != RDC_NAME - RDC_KB || rd_cfg_end - rd_kb != RDC_SZ - RDC_KB
  %error "ramdisk: the live settings no longer mirror the RDC_* blob layout"
%endif
rd_blob:    times DRV_RBLOB_SZ db 0

; --- the store ---------------------------------------------------------------
rd_have:    db 0                ; 1 = there is a store
rd_arena:   dw 0                ; conventional: its segment
rd_bounce:  dw 0                ; extended: the one-extent conventional bounce
rd_dtab:    dw 0                ; the DIRECTORY AND CHAIN TABLE's claim
                                ; (SPEC.md 62.9.10, 62.9.13.1): RD_DIRB bytes of
                                ; rows, then a word per extent. A claim rather
                                ; than arrays in this image because the chain
                                ; array is what capped the store at 224KB and
                                ; the rows were 2,304 bytes every loaded driver
                                ; paid for with nothing mounted. THESE THREE
                                ; ARE ADJACENT for rd_reloc, which walks them
rd_wa:      dw 0                ; rd_at's windows: rd_ext_seg's and
rd_wb:      dw 0                ; rd_blk_out's, 0 = not made yet
rd_xbase:   dw 0, 0             ; the extended block's 32-bit linear base
rd_xerr:    db 0                ; ONE operation's verdict: the extended store
                                ; refused a stage, so what is in the bounce is
                                ; not what the caller asked about. Cleared at
                                ; the top of rd_io and tested by every verb
                                ; that calls it (SPEC.md 62.9.10.2) - a
                                ; swallowed refusal is a copy that silently
                                ; never happened
                                ; (rd_extkb, rd_extb, rd_extpara: the
                                ; geometry rd_geom derives from [rd_kb], the
                                ; extent in KB, in bytes, in paragraphs for a
                                ; conventional store - ABOVE, with the other
                                ; non-zero starts)
rd_next:    dw 0                ; ...and how many extents there are
rd_ctabp:   dw 0                ; ...and what the table costs, in paragraphs

; --- the volume --------------------------------------------------------------
                                ; (rd_vol: ABOVE, with the non-zero starts)
rd_cwd:     db 0                ; the folder we are standing in, 0 = the root
rd_err:     db 0                ; the last RDERR_*, for the page to report

; --- scratch: an operation's own words ---------------------------------------
rd_n:       dw 0, 0             ; bytes this operation is about to move,
                                ; banked across the copy that spends CX. A
                                ; DWORD now: a file is bounded by the volume
rd_off:     dw 0, 0             ; where rd_io starts: READAT's offset, APPEND's
                                ; old length, 0 for READ and WRITE
rd_fitlo:   dw 0                ; rd_fits' low half
rd_bufo:    dw 0                ; the kernel's buffer, banked across a lookup
rd_bufs:    dw 0
rd_want:    dw 0                ; rd_chain_fit's arithmetic, and rd_load's
rd_hasn:    dw 0                ; banked image size
rd_head:    dw 0                ; the private list a grow builds before it
                                ; links any of it on
rd_io_dir:  db 0                ; rd_io's walk, which takes the rest of its
rd_io_prog: db 0                ; arguments in [rd_off], [rd_n] and
rd_io_ext:  dw 0                ; [rd_bufs]:[rd_bufo] - the words every verb
rd_io_len:  dw 0, 0             ; banks them in anyway
%if rd_io_prog - rd_io_dir != 1
  %error "ramdisk: rd_io stores AL/AH into rd_io_dir/rd_io_prog as one word"
%endif
rd_io_o:    dw 0                ; the offset inside the current extent
rd_io_n:    dw 0                ; ...and how much of it this piece moves
rd_pos:     dw 0, 0             ; how far a preserve or a load has got
rd_ilen:    dw 0                ; ...and one chunk's length, banked across a
                                ; file slot whose CX is an argument
rd_itok:    dw 0                ; the image's WRITE_SEQ token (SPEC.md 18.4.9)
rd_rcur:    times FSEQ_SIZE db 0 ; ...and the Load's READ_SEQ cursor (SPEC.md
                                ; 18.4.8.1), zeroed at every Load
rd_wseg:    dw 0                ; the metadata block's buffer...
rd_wown:    db 0                ; ...and whether it is ours to free
rd_badcode: db 0                ; rd_meta_check's verdict
rd_iop:     db 0, 0             ; (a pad byte: nothing after moves odd) 1 = rd_iop_go's OSAPI_FS_OP is ours to end
rd_bdrv:    db 0                ; where the caller was standing, banked across
rd_bcwd:    dw 0                ; a visit to the image's folder
rd_dlgmode: db 0                ; FDLG_OPEN / FDLG_SAVE, across the dialog
rd_dlgname: times 14 db 0       ; ...and its default name, staged out of the
                                ; page's segment into ours

; --- the volume's own scratch -----------------------------------------------
rd_ent:     times 32 db 0       ; the staged SPEC.md 19.1 entry, ours to fill -
rd_nbuf     equ rd_ent          ; ...and a name verb's NAME, staged out of
                                ; KERNEL_SEG so ES is free to be the directory
                                ; (rdfsv.inc's rd_vlook). The two never meet:
                                ; only FSV_LIST and FSV_ENUM stage an entry, and
                                ; neither takes a name
; THE DIRECTORY IS NOT HERE (SPEC.md 62.9.13.1). It is the first RD_DIRB bytes
; of [rd_dtab]'s claim, read through ES, and it exists only while a store does.
%if RD_DIRB != RD_MAXENT * RDE_SZ || RD_DIRB & 1
  %error "ramdisk: the chain table starts at RD_DIRB, which is the directory's size and a word boundary"
%endif

%if rd_bounce - rd_arena != 2 || rd_dtab - rd_bounce != 2
  %error "ramdisk: rd_reloc walks rd_arena, rd_bounce and rd_dtab as three adjacent words"
%endif
%if rd_icwd - rd_idrv != 1 || rd_bcwd - rd_bdrv != 1 || rd_pcwd - rd_pvol != 1 || rd_pcsav - rd_pvsav != 1
  %error "ramdisk: a (volume, folder) pair is no longer a byte and its word"
%endif

    OS88_DRV_END
