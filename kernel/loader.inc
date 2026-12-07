; =============================================================================
; loader.inc - package loader (SPEC.md 21)
;
; Validates a staged directory entry (SPEC.md 19), claims a region from the
; HEAP top-down (SPEC.md 20.1/50.3 - there is no package pool any more),
; reads the .o88 **v3** image into it, zeroes the package bss, FAR-calls the
; dispatcher in its header (SPEC.md 21 step 9), and registers the new
; instance in the instance table (SPEC.md 29). There is NO eviction: any
; number of package instances can be resident, and a load that cannot fit
; fails with "Out of memory" while running instances stay untouched.
;
; **v3 HAS NO RELOCATION AT ALL** (SPEC.md 20.2, and step 7 is marked
; retired): a package is linked at org 0 and loaded at a paragraph boundary
; in its own segment, so the file IS the image. This banner described the v2
; loader - a package pool at 0xB000..0xFDFF, a relocation table with two
; entry classes, a near call to the entry - for long enough that all four
; halves of that sentence were false.
;
; The region goes with the instance record (SPEC.md 29.2 rule 7): both
; teardown sites call mem_free_rec, which releases every claim the slot owns,
; region included, just before the store that frees the record. Only the
; UI task loads (loader_run runs on it exclusively), so the claim never races
; itself.
;
; loader_run is called only from the UI task (ui.inc step 3) with the gfx
; lock NOT held - it takes and releases the lock itself around wm_destroy /
; wm_show, and the package entry runs with the lock free (SPEC.md 20.2).
; ld_pending is written by files.inc and consumed by ui.inc; loader_run
; itself only receives the already-decoded directory index in AX.
;
; ld_run_body is structured as clusters with local error stubs (mov al /
; ret) because 8086 conditional jumps are short-range only.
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

; --- status codes stored in [ld_status] (SPEC.md 21) -------------------------
LD_OK       equ 0               ; loaded and shown
LD_EDISK    equ 1               ; disk_read failed
LD_EBAD     equ 2               ; not a valid package (entry or header)
LD_EBIG     equ 3               ; too large (file, image or image+bss)
LD_EABORT   equ 4               ; package entry returned CF=1
LD_ENOMEM   equ 5               ; instance table full, or no heap claim fits
LD_EVER     equ 6               ; an os8088 package of ANOTHER format: the
                                ; one refusal a normal user meets, so it is
                                ; the one that says why (SPEC.md 20.2.0)

; --- staged directory entry field offsets (SPEC.md 19) ------------------------
LD_DE_TYPE  equ 16              ; word: 1 = application package
LD_NAMELEN  equ 12              ; SPEC.md 19.1's display name: at most 12 of
                                ; a 16-byte NUL-padded field. NAMED because
                                ; step 1b's three reads after the copy are
                                ; written as `- LD_NAMELEN`: rep movsb leaves
                                ; SI advanced by exactly this
LD_DE_CLUS  equ 18              ; word: first cluster of the file's chain
LD_DE_SIZE  equ 20              ; the LOW word of a DWORD size (SPEC.md 19.1
                                ; stages 32 bits at +20). The high half is at
                                ; LD_DE_SIZE+2 and ld_run_body step 1 tests it
                                ; BEFORE it trusts this one - see there

; --- .o88 v3 header field offsets (SPEC.md 20.2) ------------------------------
LD_H_MAGIC  equ 0               ; word: 0x384F ('O','8')
LD_H_VER    equ 2               ; byte: format version = PKG_FMT
PKG_FMT     equ 13              ; the package format, and it is the API
                                ; TABLE'S: a renumbering bumps it, and so
                                ; does a cell re-contracted (SPEC.md
                                ; 20.2.0, 20.8 rule 4). Mirrored in
                                ; apps/os88api.inc and tools/os88pkg.py,
                                ; and tests/unit/t_mirror.py holds them together
LD_F_DESK   equ 0x40            ; LD_H_FLAGS bit 6, OS88_F_DESK: the package
                                ; makes a DESK window (SPEC.md 11.103.9), so
                                ; kern_big's step 5 takes its instance record
                                ; from the TOP of the table down
%ifdef KERN_BIG
LD_CFMT_KEEP equ 3 | (LD_F_DESK >> 3) ; [ld_cfmt]: bits 0-1 the format and,
                                ; three shifts down, bit 3 the desk flag - so
                                ; step 5 reads it with no byte of its own, and
                                ; the two format tests below ask bits 0-1 alone
%else
LD_CFMT_KEEP equ 3              ; kern_small has no desk layer
%endif
LD_H_FLAGS  equ 3               ; byte: bit 0 = embedded 16x16 icon
LD_HF_GLYPH equ 0x20            ; ...its bit 5: a 16-byte DOCUMENT-GLYPH block
                                ; follows the association block (SPEC.md
                                ; 54.3.2). Read by assoc.inc and by the two
                                ; clear-prefix ladders, and by nothing else
LD_HF_STIK  equ 0x80            ; ...its bit 7: the 192-byte STICKY APP CARD
LD_STIK_SIZE equ 192            ; follows the rest of the clear prefix (SPEC.md
                                ; 110.12). Only the Sticky Apps menu READS it;
                                ; the two clear-prefix ladders only step over it
LD_H_GLYPH  equ 112             ; ...and where it sits: header 32 + icon 64 +
                                ; association block 16 (the tool requires all
                                ; three in front of it)
%if DSK_PEEK < LD_H_GLYPH + 16  ; ...AND THE HEADER PEEK HAS TO REACH IT
  %error "DSK_PEEK no longer covers LD_H_GLYPH: a redirected volume's harvest would compose a glyph out of the last entry's bytes"
%endif                          ; (SPEC.md 62.9.2.2). disk.inc is included
                                ; FIRST, so it cannot derive DSK_PEEK from
                                ; this - the two are kept in step here instead
LD_H_LINK   equ 4               ; word: link base, must be 0 (org 0 - a v3
                                ; package is position-independent because it
                                ; owns its segment, SPEC.md 20.1)
LD_H_ENTRY  equ 6               ; word: entry offset
LD_H_IMG    equ 8               ; word: image size
LD_H_BSS    equ 10              ; word: bytes to zero after the image
LD_H_DISP   equ PKG_DISP        ; 12: the three-byte dispatcher, IN the
                                ; header - `call bp / retf`. Every kernel to
                                ; package call goes through it (SPEC.md 20.1)
LD_H_CLASS  equ 15              ; byte: THE WORKER'S STACK CLASS (SPEC.md 8.7),
                                ; an index into sch_clsbytes. It is the byte
                                ; that padded the dispatcher out to a word
                                ; boundary and was 0 on every package ever
                                ; built - and 0 is "no opinion", which gets the
                                ; largest class. So this field costs nothing to
                                ; adopt: an old package keeps exactly the stack
                                ; it always had, and the header version does
                                ; not move. ld_check_hdr does NOT validate it:
                                ; the one consumer bounds it itself and an
                                ; out-of-range index gets the largest class,
                                ; which is a safe answer rather than a refused
                                ; launch
LD_HDR_SIZE equ 0x20

section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own, so it costs KERN_CODE_MAX
                                ; nothing. DS is still KERNEL_SEG, so every data
                                ; reference below is unchanged - but the DATA is
                                ; not, and stays in .text at every toggle here

; -----------------------------------------------------------------------------
; ld_slot - the instance slot a reserved record sits in, which is the owner
;           word its REGION claim carries (SPEC.md 50.2)
; in:  DI = instance record ptr
; out: BX = slot index 0..INST_MAX-1
; clobbers: nothing else (flags)
;
; The region is owned by the SLOT and a package's data claims by its SEGMENT,
; deliberately: mem_free_rec already releases both, so teardown needs no new
; code, and the Task Manager's HEAP column - which sums a package's claims by
; segment - does not then count the region twice against the SIZE column that
; already reports it.
; -----------------------------------------------------------------------------
section .cold                   ; a bare restate, and it stays: this file
                                ; toggles section three more times below and
                                ; the discipline is per-block, not per-file
; ld_slot_rec: the same, with the `mov di, [ld_rec]` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
ld_slot_rec:
    mov di, [ld_rec]
ld_slot:
    push cx                     ; ...and no AX save: the arithmetic is done in
    mov bx, di                  ; BX, which is the answer's own register.
    sub bx, inst_tab            ; `sub bx, imm16` is a byte longer than the
    mov cl, 5                   ; accumulator form, and the AX bracket it
    shr bx, cl                  ; replaces is two - so it is still a win.
    pop cx                      ; CX is still preserved: the header says
    ret                         ; "clobbers: nothing else" and all three
                                ; callers are read on that - memory.inc's
                                ; mem_free_rec_x is one of them and leans on
                                ; AX being untouched as well, so this is NOT
                                ; loader-private and must not be deleted with
                                ; the loader.

; -----------------------------------------------------------------------------
; ld_lname_cp - bank THE LAUNCHING FILE'S NAME (SPEC.md 21 step 1b)
; in:  SI -> the name in the kernel's own DS, NUL-terminated or NUL-padded
; out: [ld_lname] = at most LD_NAMELEN of it and then a NUL; ES = DS
; clobbers: ES (an output) and the flags - AX, CX, SI and DI are banked
;
; THE SAME THIRTEEN BYTES, WRITTEN THREE TIMES. Step 1b had it out of a staged
; directory entry, ld_run_name_x out of the caller's 8.3 name and
; ld_pkg_start_x out of the N stub's staged copy - three copies of one loop,
; and they had already drifted to three different terminator spellings
; (`mov byte [di], 0`, the same with an ES override, and a `rep movsb` that
; wrote all twelve and terminated at +12).
;
; SI IS BANKED, and that is what let step 1b join: it used to lean on
; `rep movsb` leaving SI advanced by exactly LD_NAMELEN, so its three reads of
; the entry were written as `- LD_NAMELEN` subtractions. With SI put back they
; are the fields' own offsets, which assemble to the same disp8 - so the one
; site that was not a character loop pays nothing to become one.
;
; The NUL is the whole difference from a fixed-length copy and it is not one:
; SPEC.md 19.1's display name is a NUL-PADDED field of at most twelve
; characters, [ld_lname] is thirteen bytes, and its one reader (step 8's
; `mov si, ld_lname`) is the entry contract's NUL-terminated pointer - so what
; lay past the terminator was never read on any of the three paths.
; -----------------------------------------------------------------------------
ld_lname_cp:
    call kentc_di               ; KENT: push ax..di (kernel size pass 15: the
    push ds                     ; ladder is three bytes under four pairs)
    pop es                      ; ES = KERNEL for the destination
    mov di, ld_lname
    mov cx, LD_NAMELEN
    cld
    call fm_ncpy                ; the same loop and the same terminator,
    jmp kretc_di                ; written once in files.inc (pass 17, -8)

; -----------------------------------------------------------------------------
; ld_unreserve - give back a region, and anything the entry proc claimed
; in:  nothing - the record is [ld_rec], which is its ONE source
; out: nothing; clobbers DI
;
; It loads DI itself. Both callers spelled `mov di, [ld_rec]` in front of the
; call and there is nowhere else the argument could come from - loader_run is
; UI-task-only and one load at a time (SPEC.md 21) - so the argument was a
; parameter in name only. DI is dead at both sites: `.ret2` follows with
; `ret` and `.abort` with `mov al, LD_EABORT / ret`, and loader_run_x banks
; it.
;
; The record is not published, so mem_free_rec cannot be used: it reads
; I_SPTR, which step 9 has not written yet. Both owner words are known here
; anyway - the slot for the region, [ld_base] for whatever the entry proc
; claimed before it failed.
;
; THE BLOCKS ABOVE 1MB ARE SWEPT HERE TOO, and they have to be: since step 8
; stamps the entry proc with this instance (SPEC.md 41.5.1), an entry that
; claims extended memory and then returns CF=1 leaves blocks owned by a slot
; that is about to be handed to somebody else - so the NEXT package to take
; this slot would inherit them, and the one after that would have them freed
; out from under it. That is a worse failure than the leak it replaces, and it
; is the price of the stamp being right; it costs a table scan on a path that
; only runs when a load has already failed.
; -----------------------------------------------------------------------------
ld_unreserve:
    push bx
    mov di, [ld_rec]
%ifdef KERN_BIG
    COLDCALL desk_drop_x        ; ld_alloc's early IF_DESK off, and DESK.DRV
%endif                          ; with it if nobody else is a widget (11.103.10)
    KDOOR inst_rel_rec          ; DI = unpublished record: all entry grants
    call ld_slot
    call mem_free_owner_x
    mov bx, [ld_base]
    or bx, bx
    jz .out
    call mem_free_owner_x
%ifdef KERN_MEGA
    push dx
    mov dx, bx                  ; a region placed ABOVE 1MB (ld_hi): its
    call ld_slot                ; pair and pool block (BX = [ld_base] here;
    call ld_hifree              ; ld_slot reads DI, still [ld_rec])
    pop dx
%endif
    mov word [ld_base], 0
.out:
    pop bx
    ret

; -----------------------------------------------------------------------------
; ld_hdr_ok - the .o88 FAMILY's header prologue (SPEC.md 20.1/20.2/51.1)
; in:  ES:SI -> the header, AL = the format version this loader accepts
; out: CF = 0 well formed; CF = 1 malformed, with AL = LD_EVER when the
;      magic is ours and the VERSION is not (SPEC.md 20.2.0) and LD_EBAD for
;      anything else - ld_check_hdr's two answers, so it reads them as they
;      come. The driver loader and the re-home arm ignore AL on the refusal
; clobbers: AX, flags - and [ld_fsz], with a PACKAGE's non-zero link word
;      (SPEC.md 20.13.8). AH is dead at all three callers: ld_check_hdr and
;      drv_check document AX clobbered, and the re-home arm's next call,
;      ld_hdr_size, writes it. Nothing reads [ld_fsz] after the re-home's
;      check: steps 3 to 6a are its only readers, all behind it
;
; ONE BODY FOR TWO LOADERS. A package header and a driver header agree on
; every field this tests - magic 0, version 2, link 4, the three dispatcher
; bytes at PKG_DISP - because SPEC.md 51.1 defines the driver header AS the
; package header with a different version byte, and drv_check's own banner
; has said "ld_check_hdr's tests, on a driver" since it was written. What
; differs is only the version each accepts, so that is the argument.
;
; A MODULE IS DELIBERATELY NOT A THIRD CALLER. mod_check reads the same first
; two fields and then diverges: offset 4 is MOD_H_BUILD rather than a link
; word, and a module carries no dispatcher at all (offset 14 is MOD_H_ENT).
; It fails two of these five by design, which is SPEC.md 51.1's two
; independent gates working, and merging it would delete them.
;
; All three call sites - two in this file, drv_check's in driver.inc - are
; .cold and so is this (SPEC.md 2.6), so the call is near.
; -----------------------------------------------------------------------------
ld_hdr_ok:
    cmp word [es:si+LD_H_MAGIC], 0x384F      ; 'O','8'
    jne ld_hdr_size.bad
    cmp [es:si+LD_H_VER], al                 ; PKG_FMT or DRV_VER: the
    mov al, LD_EVER                          ; two gates SPEC.md 51.1 wants -
    jne ld_hdr_size.stc                      ; and an 'O8' file of ANOTHER
                                             ; format is the one refusal that
                                             ; says why (LD_EVER, SPEC.md
                                             ; 20.2.0). `mov` writes no flag,
                                             ; so the compare still decides.
                                             ; It was a second routine that
                                             ; re-read both fields after this
                                             ; one refused (kernel size pass 12)
    mov ax, [es:si+LD_H_LINK]                ; org 0 or it is not v3 -
    or ax, ax                                ; UNLESS it is a PACKAGE whose
    jz .disp                                 ; flags carry BOTH bit 2 and bit
    cmp byte [es:si+LD_H_VER], PKG_FMT       ; 3: then the word is the packed
    jne ld_hdr_size.bad                      ; IMAGE's length, because with
    mov [ld_fsz], ax                         ; parts the file is not it
    and word [ld_fsz+2], 0                   ; (SPEC.md 20.13.8) - and it
    mov al, [es:si+LD_H_FLAGS]               ; BECOMES [ld_fsz] here, for
    not al                                   ; ld_check_hdr's ladder. A driver,
    test al, 0x0C                            ; or any other combination, is
    jnz ld_hdr_size.bad                      ; refused as it always was
.disp:                                       ; (the store before the flags
                                             ; test is free: a refusal ends
                                             ; the load, and nothing reads
                                             ; [ld_fsz] after one). `mov`
                                             ; and not the 5-byte `and`: the
                                             ; byte keeps the FAT walk below
                                             ; at an even shift (pass 13)
    cmp word [es:si+LD_H_DISP], 0D5FFh       ; call bp
    jne ld_hdr_size.bad
    cmp byte [es:si+LD_H_DISP+2], 0CBh       ; retf - and without the pair the
    jne ld_hdr_size.bad                      ; kernel's first call in jumps
    ret                                      ; into the image's data (equal
                                             ; is CF = 0, the answer)

; -----------------------------------------------------------------------------
; ld_expand - turn the compressed file step 6 read HIGH into the image
;             (module-internal; SPEC.md 20.13)
; in:  [ld_base] the region, [ld_roff] where the file landed, [ld_fsz] the
;      file, [ld_img] the image; the clear prefix and the format come off the
;      header the file carries, at [ld_roff]
; out: CF = 0 done; CF = 1 the stream was refused
; clobbers: AX BX CX DX SI DI (DS is restored)
;
; TWO MOVES, and the first is easy to miss: the file was read high, so the
; region's first `prefix` bytes - the header the disk-swap re-check below is
; about to validate - are otherwise NEVER WRITTEN. They come down first. R is
; at least 512 and the prefix at most 320, so the copy cannot overlap.
;
; Then the body. `lz_decomp_x` wants its destination at offset 0 of a segment
; (SPEC.md 20.13.3) and the body belongs at `prefix`, which would be a
; problem if the prefix were not always a multiple of 16 - 32 to 320, by 16.
; It is, so the destination is a SEGMENT `prefix/16` paragraphs along and DI
; stays 0, which keeps the offset bound one instruction.
; -----------------------------------------------------------------------------
; (THE CODE IS ld_run_body_x's step 6a since size pass 9, its one caller.)

; -----------------------------------------------------------------------------
; ld_hdr_size - the IMAGE, BSS and ENTRY a .o88 header declares, bounded
;               (module-internal; SPEC.md 20.2, 20.12.10.4)
; in:  ES:SI -> the header
; out: CF = 0 with [ld_img], [ld_bss] and [ld_ent] filled and DX = image + bss;
;      CF = 1 with AL = LD_EBAD / LD_EBIG
; clobbers: AX, DX, flags
;
; TWO PATHS VALIDATE A HEADER and this is everything they agree about.
; ld_check_hdr is about the FILE - the 32-bit size ladder and the flags-bit
; arithmetic above belong to the container and a PART has no file to be
; compared against (SPEC.md 20.12.10.4) - but the three fields, and every
; bound on them, are the same question in both places. They were written out
; twice, and the second copy had already lost the entry test.
;
; THE CARRY IS THE WHOLE FENCE on `image + bss`: each operand is separately a
; 16-bit header field and the sum is 17 bits, so `img = 0xF000, bss = 0x1001`
; wraps to 1, sizes a ONE KILOBYTE claim at step 4 and reads 61,440 bytes into
; it at step 6 - 60,416 of them through whatever mem_claim_hi placed under it,
; top-down, which is a resident package's CODE. Every byte off a disk is
; hostile (SPEC.md 19) and os88pkg.py is not a gate on a foreign .O88. The
; bss-alone test that used to sit beside it is implied: image >= LD_HDR_SIZE,
; so bss < APP_MAX_SIZE follows.
;
; [ld_bss] is stored BEFORE the fence and that is free: both of its readers
; (step 4's `add ax` and step 7's `mov cx`) sit downstream of a `jc` on this,
; so a refused value is never read.
; -----------------------------------------------------------------------------
ld_hdr_size:
    mov ax, [es:si+LD_H_IMG]
    mov [ld_img], ax
    mov dx, [es:si+LD_H_BSS]
    mov [ld_bss], dx
    add dx, ax
    jc .toobig
    cmp dx, APP_MAX_SIZE
    ja .toobig
    mov ax, [es:si+LD_H_ENTRY]  ; ...and the entry is INSIDE the image, which
    cmp ax, LD_HDR_SIZE         ; the re-home arm did not ask before this body
    jb .bad                     ; was shared and now does
    cmp [ld_img], ax            ; ...asked image-first, so the `jbe` not
    jbe .bad                    ; taken leaves CF = 0 and is the answer: the
    mov [ld_ent], ax            ; `clc` it needed the other way round is gone
    ret                         ; (kernel size pass 12)
.toobig:
    mov al, LD_EBIG
    SKIPF2                      ; test ax, imm16 over .bad's `mov al` (pass
.bad:                           ; 17, -1). BOTH REFUSALS ARE ld_check_hdr's TOO:
    mov al, LD_EBAD             ; its own ladder above jumps here rather than
.stc:                           ; carrying a second pair four bytes long - and
    stc                         ; so are ld_hdr_ok's, the body just above
    ret

; -----------------------------------------------------------------------------
; ld_check_hdr - validate a .o88 v3 header (module-internal)
; in:  ES:SI -> 32 readable header bytes; [ld_fsz] = the file's byte count
; out: CF = 0 and [ld_img]/[ld_bss]/[ld_ent] filled, or CF = 1 and
;      AL = LD_EBAD / LD_EBIG / LD_EVER
; clobbers: AX, CX, DX
;
; ES:SI AND NOT DS:SI, which is what drv_check and mod_check have always
; taken. It used to read through DS alone, so both callers STAGED 32 bytes
; into a kernel-segment buffer first - step 3 out of the LOW_SEG sector
; buffer, step 6 out of the package's own region with a hand-rolled
; push ds/pop ds and a rep movsb - and then validated the COPY. Nothing ever
; compared the two: each call just re-ran the same ten tests. The staging
; buffer and 34 bytes of copying went with the override, and the disk-swap
; guard step 6 exists for is untouched, because what catches a swap is
; re-running this routine on what the full read delivered, not the copy.
;
; v3 (SPEC.md 20.2) has no relocation table: a package is linked at org 0 and
; loaded at a paragraph boundary in its own segment, so the file IS the
; image. The three dispatcher bytes are checked here too - they are how the
; kernel calls in, and a package whose header does not carry them would jump
; the kernel into its data on the first paint.
; -----------------------------------------------------------------------------
ld_check_hdr:
    mov al, PKG_FMT             ; magic, version, link and the dispatcher, in
    call ld_hdr_ok              ; the body the driver loader shares. v1/v2
    jc .out                     ; files - and any built for another API
                                ; table (SPEC.md 20.2.0) - fail on the version,
                                ; never a far call into cells that moved: AL
                                ; is LD_EVER or LD_EBAD as ld_hdr_ok leaves it
    ; A PARTED PACKAGE WITH A PACKED IMAGE (SPEC.md 20.13.8): ld_hdr_ok has
    ; let a non-zero link word through only beside flags bits 2 AND 3, and it
    ; is the packed image's length - the one figure everything below reads
    ; [ld_fsz] for, the size ladder, step 6's R and read and step 6a's stream.
    ; So it simply BECOMES [ld_fsz] - ld_hdr_ok stores it, the link word
    ; being in AX there already (kernel size pass 13, -7) - and every test
    ; after this is the plain compressed package's, unchanged: a length at or
    ; past the image still takes the ladder's refusal, and zero (bits 2 and
    ; 3, no length) does too, the file being longer than the image with the
    ; compression bits set.
    mov ax, [es:si+LD_H_IMG]
    cmp ax, LD_HDR_SIZE
    jb ld_hdr_size.bad                                 ; image smaller than the header
    cmp ax, APP_MAX_SIZE
    ja ld_hdr_size.toobig
    ; THE SIZE IS 32 BITS (SPEC.md 19.1) and which test bounds it is the
    ; flags byte's to say. Decided on the HIGH WORD first - "is this file
    ; bigger than a segment?" - and only then on the comparison:
    ;
    ;   hi != 0, bit2 = 0   TOO LARGE   a file past 64KB with no bit 2 cannot
    ;                                   be an image, which is what SPEC.md
    ;                                   19.1 gave up saying when the mount's
    ;                                   rule moved out to PKG_FILE_HI
    ;   hi != 0, bit2 = 1   ok          the file is longer than the image ON
    ;                                   PURPOSE and what is past it is the
    ;                                   package's own (SPEC.md 20.12)
    ;   hi == 0, img > lo   BAD         the image runs past the file, always
    ;   hi == 0, img == lo  ok          exact, always
    ;   hi == 0, img < lo, bit2 = 0  BAD    a truncated file, not a match
    ;   hi == 0, img < lo, bit2 = 1  ok     parts
    ;
    ; ONE BIT IS THE WHOLE OF WHAT THE KERNEL LEARNS about a package's parts.
    mov dx, [ld_fsz+2]
    or dx, dx
    mov dl, [es:si+LD_H_FLAGS]              ; DL = the flags, for the four
                                            ; tests below: `mov` writes no
                                            ; flag, so the `or` decides the
                                            ; jump, and the high word is spent
                                            ; (kernel size pass 12)
    jz .lowword                             ; under 64KB: compare exactly
    test dl, 4
    jz ld_hdr_size.toobig
    jmp short .notover
.lowword:
    cmp ax, [ld_fsz]
    je .notover                             ; exact
    ja .over                                ; the image runs PAST the file
    test dl, 4                              ; short of it: parts, or truncated
    jz ld_hdr_size.bad
.notover:                                   ; ...AND THE COMPRESSION BITS ARE
    test dl, 0x18                           ; A LIE ON EVERY ARM BUT .over
    jnz ld_hdr_size.bad                                ; (SPEC.md 20.13.2). Step 6 reads a
    jmp short .imgok                        ; compressed file at R =
                                            ; roundup512(image - file), a plain
                                            ; 16-bit subtract: with the file at
                                            ; or past the image it BORROWS, and
                                            ; an R of tens of KB lands the read
                                            ; outside a region step 4 sized
                                            ; from image + bss. Both bits and
                                            ; not bit 3 alone - bit 4 without
                                            ; it is a format os88pkg.py never
                                            ; writes, and [ld_cfmt] below reads
                                            ; it as LZB, which is non-zero and
                                            ; takes that same path
.over:                                      ; ...which is COMPRESSION (SPEC.md
    test dl, 8                              ; 20.13.2): `image` keeps meaning
    jz ld_hdr_size.bad                                 ; the UNPACKED bytes, so the file
                                            ; is legitimately shorter. Without
                                            ; the bit it is a truncated file
                                            ; and the guard is unchanged
.imgok:
    call ld_hdr_size            ; ...and the three fields every .o88 header
    jc .out                     ; carries, bounded - the body the RE-HOME arm
                                ; shares (see it above). AL is already
                                ; LD_EBAD / LD_EBIG on the refusal

    ; ...and SPEC.md 20.13's two facts about compression, captured here because
    ; this is where the flags byte is already in hand and both callers of this
    ; routine want them. AX is spent by now and DX is documented as clobbered.
    mov al, [es:si+LD_H_FLAGS]
    mov cl, 3                               ; bits 3 and 4, as a number: 0 =
    shr al, cl                              ; plain, 1 = LZ4, 3 = LZB - and 2,
    and al, LD_CFMT_KEEP                    ; bit 4 without bit 3, is not a
    mov [ld_cfmt], al                       ; thing os88pkg.py writes; it reads
                                            ; as LZB and the decoder refuses
                                            ; the plain bytes it is then given,
                                            ; which is a refusal by the right
                                            ; route. CX IS SPENT on the count:
                                            ; none of the three callers reads
                                            ; it after (kernel size pass 16)
.out:
    ret

; -----------------------------------------------------------------------------
; ld_say_status - record a load's verdict and SAY it (SPEC.md 59, 22.9)
; in:  AL = the LD_* status
; out: [ld_status] = AL; a toast off fm_stattab
; clobbers: BX, CX (the table and its bound).  AX AND THE FLAGS SURVIVE,
;      because toast_say preserves every register and the flags - loader_run_x
;      leans on that with its `cmp al, LD_EABORT` two lines after the call,
;      and neither caller reads BX or CX between here and its own epilogue,
;      which is what the two inline copies already relied on
;
; It used to be stamped on the window that asked, because one global put
; 'Bad package' on every open Disk window at once - a question a toast cannot
; raise, since it belongs to no window at all and appears at the moment of
; the act (SPEC.md 22.9).  Written out twice until size pass 2: here and in
; assoc.inc's assoc_run_x, whose copy carried the same "...and SAY it".
;
; NO push bx/cx here either: the two sites this replaces did not bank them and
; do not need them.  toast_say is `.text` and this is `.cold`, so the call to
; it is far; both callers are `.cold`, so the calls to this are near.
; -----------------------------------------------------------------------------
ld_say_status:
    mov [ld_status], al
    cmp byte [ld_said], 0       ; SPEC.md 20.12.4: the entry proc's own toast
    je .say                     ; is up, and it names the reason better than
    mov byte [ld_said], 0       ; `Load failed` would - record, and say nothing
.r: ret                         ; (ld_run_name_x's `.fail`: a bare ret)
.say:
    mov bx, fm_stattab
    mov cx, LD_NSTAT
    jmp ct_toast_say

; (ld_owed - the whole-screen repaint a load whose entry proc refused was
; charged - stood here. Nothing was owed: the success path draws its window
; itself (SPEC.md 11.90), a failure drew nothing, and a refusing entry proc's
; windows are destroyed by .abort's sweep, each through wm_destroy's damage
; pass. SPEC.md 22.17.1.)

; -----------------------------------------------------------------------------
; loader_run - load and launch the package at a directory index
; in:  AX = directory index (0-based), into the listing of the file-manager
;      window named by [ld_pwin] (SPEC.md 22.1) - which may not be the one
;      currently mounted
; out: nothing (all registers preserved); result in [ld_status]; on success
;      a new package instance is live in the instance table (SPEC.md 29)
;
; The stage comes first and the index is banked across it, in that order and
; for a hard reason: disk_mount deliberately zeroes [ld_pending] (SPEC.md
; 18.3), so anything that reads the pending word AFTER one reads zero. The
; index arrives here in AX, already consumed by ui.inc, which is what makes
; the order safe - and [ld_pwin] is read first too, so this stays true if the
; drain ever changes. It now binds the QUIET arm as well: a quiet chdir also
; goes through disk_mount.
; -----------------------------------------------------------------------------
loader_run_x:
    call kentc_bp               ; KENT: push ax..bp






    push es


    ; --- STAGE THE ENTRY, and prefer the POSTER'S OWN CACHE ------------------
    ; The index means a row in the listing the window that posted it is
    ; SHOWING, and that window keeps a byte-for-byte copy of it (SPEC.md
    ; 22.6.1). Reading it there is what this arm is: a QUIET chdir to stand
    ; where the poster stands - which the sector reads below need and the
    ; listing is not - and then one 24-byte copy out of its claim.
    ;
    ; What it replaces is `fmv_sync_x`, a LOUD mount: the directory scan, the
    ; sort and ONE int 13h per type-1 file for the icon harvest, on every
    ; double-click, to rebuild a snapshot that the poster already holds. It
    ; is the last consumer in the launch path that wanted the global to BE a
    ; particular window's directory, and both of its neighbours have already
    ; stopped - ui.inc's Task Manager route goes by name (SPEC.md 21.4) and
    ; assoc_run_x reads FS_DRV/FS_CWD off the poster's own block (54.9.1).
    ; docs/plans/LISTING-HOME-PLAN.md wave 1.
    mov di, [ld_pwin]           ; the window whose listing this index means
    or di, di
    jz .glob                    ; no poster (a package's own request): the
                                ; globals are the only listing there is
    cmp word [di+FS_VSEG], 0    ; ...and so they are for a window whose cache
    je .loud                    ; was refused or PURGED - that claim is
                                ; purgeable, so this arm is not exotic
    ; --- ALREADY STANDING THERE? then there is nothing to mount at all ---
    ; **AND THIS TEST IS LOAD-BEARING, MEASURED.** fmv_sync_x's own free path
    ; is these two compares, and on the common case - you act in the window
    ; you last moved - it takes them and returns having done NO I/O. A quiet
    ; chdir is not free in its place: dsk_here_ok asks whether the media
    ; CANNOT have changed, which a floppy's can, so it mounts. Without this
    ; the launch measured 3 reads / 531 ms against the loud sync's 2 / 306 -
    ; a change that removes a mount and adds a bigger one.
    ;
    ; What is NOT compared is [dsk_lstale], which fmv_sync_x has to test and
    ; this does not: its free path leaves the caller resolving an INDEX
    ; against the global snapshot, so an empty one is fatal there (SPEC.md
    ; 18.9, docs/FIELD-NOTES.md 4). Here the entry comes out of the window's
    ; own cache, and a quiet mount does not touch that.
    mov dl, [di+FS_DRV]         ; DL = the poster's drive, HELD to .move:
    cmp dl, [disk_drive]        ; the folder is compared in BX, which the
    jne .move                   ; KENT frame banked and nothing below reads
    mov bx, [di+FS_CWD]         ; (kernel size pass 21: .move's reload of
    cmp bx, [dsk_cwd]           ; DL went, -3)
%ifdef OS88_FAT32
    jne .move                   ; ...all of it (SPEC.md 19.12.3)
    mov bx, [di+FS_CWDH]
    cmp bx, [dsk_cwd+2]
%endif
    je .stage
.move:
    push ax                     ; the index: dsk_chdir_q_x wants AX
    FS_CWD_LD ax, di            ; stand where the poster stands, QUIETLY
    call dsk_chdir_q_x          ; (assoc_back's shape, SPEC.md 18.9/54.9)
    pop ax
    jc .loud                    ; the folder is gone or the disk changed:
                                ; fmv_sync carries the recovery for that -
                                ; it re-lists, falls back to the root and
                                ; retitles (SPEC.md 19.2) - so this arm
                                ; hands the case to it rather than growing a
                                ; second copy of it
.stage:
    call fmv_ld_ent             ; SI -> the entry, out of the POSTER's claim
    jnc .body
    jmp short .badix            ; past FS_N: step 1's own refusal, unchanged
.loud:
    call fmv_sync_x             ; ...make the globals BE that listing. NO ax
                                ; bank: files.inc's own banner is "out:
                                ; nothing (all registers preserved)" and the
                                ; body opens push ax/bx/dx and closes
                                ; pop dx/bx/ax on EVERY exit, so the bank is
                                ; dead by construction and not only by
                                ; contract
.glob:
    cmp ax, [disk_nfiles]       ; step 1's bound, which moved up here with the
    jae .badix                  ; stage it belongs to
    call dsk_get_dir_x          ; SI -> the entry, staged out of LOW_SEG into
                                ; the kernel segment (SPEC.md 2.1)
.body:
    call ld_run_body_x          ; in: SI -> the staged entry; out: AL = LD_*
    SKIPF2                      ; over .badix's `mov al` (pass 17, -1)
.badix:
    mov al, LD_EBAD             ; ld_take.bad's verdict, reached without it:
.said:                          ; an index past the end is not a file
    call ld_say_status          ; record the verdict and SAY it (SPEC.md 59) -
                                ; and repaint nothing (SPEC.md 22.17.1)

    jmp kretfc_es

; -----------------------------------------------------------------------------
; ld_run_body - the load pipeline (module-internal; loader_run saves regs)
; in:  SI -> the staged directory entry (loader_run_x stages it)
; out: AL = LD_* status
;
; Steps (SPEC.md 21): the entry's type and size (ld_take); peek the first
; sector (dsk_peek_x) and validate the header where it landed; size and
; reserve the record and its region, roundup512(img + bss) (ld_alloc); read
; the image - or the compressed file, high in the region - and expand it;
; re-check the header in the region (disk-swap guard); then ld_start: zero
; the bss, call the entry, register + publish the instance and wm_show its
; window. Every failure path leaves running instances untouched: the
; reserved record was never published, and ld_unreserve gives the region
; back.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; ld_run_name - the load pipeline, resolved by NAME (SPEC.md 21.4)
; in:  SI -> a NUL-terminated 8.3 name, in the CURRENT directory
; out: AL = LD_* status
;
; ld_run_body's twin, and it exists so a caller does not need a LISTING. An
; index is only meaningful against disk_dir, and making disk_dir be a given
; folder is a FULL mount - the directory scan, the sort and one icon-harvest
; read per file (SPEC.md 18.9) - where dskw_stat walks the directory sectors
; and answers the same three questions step 1 asks. Every caller that had to
; mount only to turn a name it already had into an index can stop.
;
; It is also the SAFER resolution, which is worth saying because it looks
; like a pure optimisation. An index is resolved against a snapshot that can
; have shifted underneath it - a name sorting into place moves everything
; after it (SPEC.md 19.4) - and that is docs/FIELD-NOTES.md 4, "Bad package"
; about a file nobody clicked. A name cannot be shifted into somebody else's
; entry: it either exists in this directory now or it does not.
; -----------------------------------------------------------------------------
ld_run_name_x:
    call ld_res_name            ; ...which ends in ld_take, and ld_take leaves
                                ; the cluster IN AX as well as in [ld_clus].
                                ; `.peek` takes it from the register - it used
                                ; to be an undocumented contract at a jump
                                ; target with a `mov ax, [ld_clus]` at each of
                                ; the two entries honouring it, which is
                                ; exactly the kind of difference that
                                ; assembles cleanly and runs wrong: without it
                                ; AL was still dskw_stat's ATTRIBUTE byte and
                                ; dsk_clus2lba was handed 0x20 as a cluster.
                                ; One producer now, not two.
    jc .fail
    ; --- 1b, for THIS entry: the launching file's NAME, banked --------------
    ; The index path copies it out of dsk_ent in ld_run_body_x's own step 1b,
    ; which sits ABOVE .peek - so joining at .peek used to leave ld_lname
    ; holding whatever the last index launch wrote, and step 8 handed a
    ; package opened by association, or by the Task Manager, a stale name
    ; (SPEC.md 21 step 1b). SI is the caller's NUL-terminated 8.3 name and
    ; dskw_stat_x/ld_take left it alone. At most LD_NAMELEN characters, then
    ; the terminator: the same shape 1b writes.
    call ld_lname_cp            ; ...and AX - the cluster `.peek` takes from
                                ; the register - is one of the four it banks
    jmp ld_run_body_x.peek      ; joins the pipeline exactly where the index
.fail equ ld_say_status.r   ; a bare ret (kernel size pass 16)

; -----------------------------------------------------------------------------
; ld_res_name - fill [ld_fsz]/[ld_clus] from a name (module internal)
; in:  SI -> a NUL-terminated 8.3 name
; out: CF=0 and AX = the first cluster/handle; CF=1 with AL = LD_EBAD / LD_EBIG
; -----------------------------------------------------------------------------
ld_res_name:
    call dskw_stat_x            ; AL = raw attribute, BX = first cluster,
    jc ld_take.bad              ; DX:CX = size. A near call - loader.inc and
                                ; diskw.inc are both .cold (SPEC.md 2.6)
    test al, 0x1E               ; hidden | system | volume | directory: the
    jnz ld_take.bad             ; species disk_mount's own filter drops, so
                                ; this and "type 1" agree on what may be
                                ; loaded. READ-ONLY is deliberately allowed -
                                ; TASKMGR.O88 is read-only and is an app
                                ; (SPEC.md 19.6). BOTH REFUSALS ARE ld_take's
                                ; OWN, four bytes further down, and the same
                                ; AL = LD_EBAD with CF set - so this routine
                                ; carries no stub and does not even jump: it
                                ; FALLS THROUGH into the three questions
                                ; below, shared with step 1

; -----------------------------------------------------------------------------
; ld_take - "is this a file this loader will take?", asked ONCE (SPEC.md 21
;           step 1).  ld_res_name and ld_run_body_x's step 1 asked the same
;           three questions of the same three values and stored them in the
;           same three words - and THE TWO COPIES HAD DRIFTED.  Step 1 knows
;           that on a DVK_FILE volume the "first cluster" is an OPAQUE HANDLE
;           (SPEC.md 62.9.1) and that [dsk_maxclus] belongs to the last FAT
;           volume mounted; ld_res_name range-checked it anyway.  Sharing the
;           body gives the by-NAME resolver that exception, which is a
;           BEHAVIOUR CHANGE and the point rather than a side effect.
; in:  DX:CX = the file's byte size, BX = its first cluster or handle
;      (dskw_stat_x's own output registers, which is why they are these)
; out: CF=0, [ld_fsz]/[ld_clus] filled and AX = BX for `.peek`;
;      CF=1 with AL = LD_EBAD / LD_EBIG
; -----------------------------------------------------------------------------
ld_take:
    cmp dh, PKG_FILE_HI >> 8    ; (DH: disk.inc's three bytes, its reason)
    jae .big                    ; past what the mount will type at all: a file
                                ; under 32MB is a package now (SPEC.md 19.1),
                                ; so a 70KB one arrives with a LOW word of
                                ; 4,608 - a plausible small package - and
                                ; reading it without this is the wrap SPEC.md
                                ; 21.4 warns about
    mov [ld_fsz+2], dx          ; the rest is ld_check_hdr's to bound, because
    mov [ld_fsz], cx            ; a package carrying parts is bigger than its
    or cx, cx                   ; image by construction (SPEC.md 20.12) and
    jnz .szok                   ; only the flags byte says so
    or dx, dx
    jz .bad                     ; empty file
.szok:
%ifdef OS88_REDIR                   ; SPEC.md 62.9.2.3
    cmp byte [dsk_vkind], DVK_FILE  ; ...unless the cluster word is AN OPAQUE
    je .clusok                      ; HANDLE (SPEC.md 62.9.1), in which case
                                    ; the kernel has no opinion about its range
                                    ; - and [dsk_maxclus] is the LAST FAT
                                    ; volume's, so the test is not merely wrong
                                    ; here, it is answered by a number
                                    ; belonging to another disk
%endif
%ifdef OS88_FAT32
    xchg ax, bx                 ; BX:[dsk_ch], range-checked whole (19.12.3):
    call dskw_clok              ; dskw_clok keeps AX, and `xchg` the flags
    xchg ax, bx
    jc .bad
%else
    cmp bx, 2                   ; mount already validated (SPEC.md 21 step 1 -
    jb .bad                     ; this check stands alone if the mount code
    cmp [dsk_maxclus], bx       ; ever changes). Turned round, dskw_clok's
    jb .bad                     ; way: CF = 1 exactly when BX is past the
%endif                          ; last, so the `jb` not taken IS CF = 0
.clusok:                        ; (the REDIR arm's `je` too, and the FAT32
                                ; arm's `jc`): no `clc` (kernel size pass
                                ; 21, -1)
    xchg ax, bx                 ; ...AND IN AX: `.peek` takes the cluster (or
                                ; the handle) from the register, and one byte
                                ; does it - BX becomes the old AX, which is
                                ; the directory index on step 1's path and
                                ; dskw_stat_x's attribute byte on the name
                                ; one, and .peek writes BX on every arm
                                ; before anything reads it
    CLU_ST ld_clus              ; ...and stored out of AX, the accumulator's
    ret                         ; short form (msp3, -1)
.bad:                           ; ld_hdr_size's two refusals ARE these, and
    jmp ld_hdr_size.bad         ; a near jmp to them is two bytes under a
.big:                           ; second copy of each (size pass 10); they
    jmp ld_hdr_size.toobig      ; are out of short reach of the jcc's here

; -----------------------------------------------------------------------------
; ld_where - step 6's WHERE and HOW MUCH, for both arms that fill a region
;           (module-internal; SPEC.md 20.13, 21.5)
; in:  [ld_img], [ld_fsz] and [ld_cfmt], as ld_check_hdr left them
; out: BX = [ld_roff] = where in the region the bytes land - 0 for a plain
;      image, R = roundup512(image - file) for a compressed one - and
;      AX = how many: the IMAGE plain, the FILE compressed
; clobbers: flags
;
; TWO CALLERS, and the second is the reason this is a routine. The disk path
; reads the file here; OSAPI_PKG_START's image arm COPIES it here (SPEC.md
; 21.5) and then enters step 6a exactly where the read would have - so a
; compressed image a caller is holding is expanded by the same body a
; compressed file on a disk is. The image arm used to copy [ld_img] bytes to
; offset 0 whatever the flags said: on a packed .O88 that is the unpacked
; length read out of a buffer holding the packed one, which is an over-read
; of the caller's claim and a region of LZ4 bytes far-called as code - The
; Wire's Load Program on any release package (SPEC.md 21.5.1.2).
; -----------------------------------------------------------------------------
ld_where:
    xor bx, bx                  ; BX = where in the region the bytes land
    mov ax, [ld_img]            ; THE IMAGE, NOT THE FILE. On a v3 package the
                                ; two are equal and always were; on one
                                ; carrying parts the region holds the primary
                                ; alone and the rest is the package's to read
                                ; (SPEC.md 20.12)
%ifdef KERN_BIG
    test byte [ld_cfmt], 3      ; the FORMAT bits (bit 3 is the desk flag)
    jz .rdgo
%else
    cmp byte [ld_cfmt], 0
    je .rdgo
%endif
    ; COMPRESSED (SPEC.md 20.13): the FILE, and HIGH, so step 6a
    ; can expand it DOWNWARDS into the same region - no second buffer and no
    ; second claim, which is what makes this admissible on a 128KB machine.
    ;   R = roundup512(image - file)
    ; and 512 because that is what int 13h needs of a destination. There is no
    ; margin in it: the stream's own raw tail makes image - file exactly
    ; enough (SPEC.md 20.13.7). os88pkg.py computes the same R and REFUSES to
    ; compress anything for which R + file does not fit the region this
    ; loader was going to claim anyway - so the sizing at step 4 is untouched
    ; and this cannot overflow it FOR A FILE os88pkg.py WROTE: a foreign
    ; header can, by up to 512 bytes, and nothing here refuses it (SPEC.md
    ; 20.13.8.1).
    mov bx, ax                  ; (AX = the image, just loaded)
    mov ax, [ld_fsz]
    sub bx, ax
    add bx, 511
    and bx, 0FE00h
.rdgo:
    mov [ld_roff], bx
    mov es, [ld_base]           ; ...and ES:BX = the region at that offset,
    ret                         ; which both callers loaded next (kernel size
                                ; pass 19, -4)

ld_run_body_x:
    ; --- 1. validate the directory entry --------------------------------------
    ; **THE ENTRY IS STAGED BY THE CALLER**, and so is the bound it was
    ; resolved against. An index is an index into the listing ONE window is
    ; showing (SPEC.md 22.1), and loader_run_x is where that window is known -
    ; so `cmp ax, [disk_nfiles]` + dsk_get_dir_x moved up there, where it can
    ; read the poster's own cache instead of making the global snapshot be
    ; that folder. What is left of step 1 is the question that is about the
    ; ENTRY rather than about which listing it came out of.
    cmp word [si+LD_DE_TYPE], 1
    jne ld_take.bad             ; not an application package

    ; --- 1b. the launching file's NAME, banked (SPEC.md 21 step 1b) --------
    ; HERE AND NOT AT STEP 9, because dsk_get_dir stages into dsk_ent, which
    ; is shared scratch that the icon harvest and every read below will spend.
    ; ONE BUFFER FOR THE MACHINE and not one per instance: the kernel does not
    ; remember where an instance came from - it says so once, at the only
    ; moment a package needs telling, and the package copies it (SPEC.md
    ; 20.2, 20.12.1). That is the whole of the third fact this design adds.
    call ld_lname_cp            ; SI -> the 16-byte NUL-padded display name.
                                ; **SI COMES BACK**, which is what lets the
                                ; three reads below name their own offsets: the
                                ; copy used to be an inline `rep movsb` leaning
                                ; on SI being advanced by exactly LD_NAMELEN,
                                ; so they were written as subtractions from it.
                                ; Both spellings assemble to the same disp8 and
                                ; the shared body is one loop instead of three
                                ; (see it above)
    mov dx, [si+LD_DE_SIZE+2]   ; the size and the cluster, in dskw_stat_x's
    mov cx, [si+LD_DE_SIZE]     ; own registers, because ld_take answers for
    mov bx, [si+LD_DE_CLUS]     ; both entries and that is its input shape.
%ifdef OS88_FAT32
    push word [si+14]           ; ...and the listing's high word, the name's
    pop word [dsk_ch]           ; +14 (SPEC.md 19.12.6)
%endif
    call ld_take                ; BX, CX and DX are loader_run_x's to bank and
    jc .ret1                    ; it does. On the error arm ld_take answers
                                ; with CF=1 as well as AL, and CF=1 on the way
                                ; out is already this routine's normal
                                ; failure - ld_check_hdr's `jc .ret1` below is
                                ; the same shape; the caller reads AL only
                                ; (loader_run_x: `mov [ld_status], al`)

    ; --- 2. peek the header: first sector into dsk_secbuf ---------------------
    ; dsk_secbuf is disk.inc's mount scratch - safe to reuse here because
    ; both disk_mount and loader_run run only on the UI task. It lives in
    ; LOW_SEG, so the sector lands there and is validated where it landed:
    ; ld_check_hdr reads it through ES.
.peek:
%ifdef DSK_RAHINT
%ifdef KERN_BIG
    push word [dsk_mntok]       ; BR-16's gate as the prefetch finds it
%endif
    call dsk_rah_pre            ; THE FILE IS ABOUT TO BE READ, so its first
                                ; cylinder is read now, in one int 13h, and the
                                ; peek and step 6 are served out of the cache
                                ; (SPEC.md 18.95.13). An explicit call that
                                ; leaves nothing armed; AX, the cluster, kept
%ifdef KERN_BIG
    pop cx                      ; ...and a prefetch whose 06h SHUT it (SPEC.md
    cmp [dsk_mntok], cl         ; 18.9.1) fails the load: the peek would read
    jb .edisk                   ; the NEW disk at the old cluster. CF = 1
%endif
%endif
    mov cx, 512                 ; ...whichever transport (SPEC.md 20.14.6.2).
    call dsk_peek_x             ; A redirected volume has no sectors at all -
    jnc .hdr                    ; dsk_xfer refuses one outright - so without
                                ; the arm inside dsk_peek_x every package on
                                ; one is "Bad package"; FSV_READAT at offset 0
                                ; is exactly the same 512 bytes and lands in
                                ; the same dsk_secbuf, so step 3 below is
                                ; untouched.
                                ;
                                ; **AND THE COUNT IS NOT CHECKED**, which is
                                ; this site's difference from the other two:
                                ; build/filler.o88 is 370 bytes, so a package
                                ; shorter than the ask is an ordinary thing
                                ; and ld_check_hdr is what judges it. A
                                ; cluster out of range now reads as LD_EDISK
                                ; where it read as LD_EBAD - the honest
                                ; verdict on a directory entry naming a
                                ; cluster this volume has not got, and the
                                ; only behaviour this factoring moved
.edisk:
    mov al, LD_EDISK            ; (the tails HERE, where the peek's refusal
.ret1:                          ; falls into them and the steps below jump
    ret                         ; back: no `jmp short .read` over them -
.ret2:                          ; kernel size pass 20, -2) step 6 or 6a
    jmp ld_unreserve            ; failed with a region already
                                ; (AL is the status): give it back, or a
                                ; failed load would hold heap for the session.
                                ; The record itself is unpublished, so it
                                ; needs nothing - and AL is NOT banked:
                                ; ld_unreserve preserves AX (its banner, and
                                ; every callee down to mem_free_owner_x's
                                ; "all registers preserved")
.hdr:

    ; --- 3. validate the peeked header -----------------------------------------
    mov si, bx                  ; ...WHERE IT LANDED, which is where
                                ; dsk_peek_x left BX. ES is LOW_SEG from
    call ld_check_hdr           ; .peek and ld_check_hdr reads through it, so
    jc .ret1                    ; there is no staged copy to make and none to
                                ; go stale. AL = LD_EBAD / LD_EBIG on failure

    call ld_alloc               ; --- 4 and 5, shared with OSAPI_PKG_START
    jc .ret1                    ; (SPEC.md 21.5): AL = LD_ENOMEM, and no
                                ; region was left claimed

    ; --- 6. read the whole file into the region --------------------------------
.read:
    call ld_where               ; BX = where in the region the read lands and
                                ; AX = how many bytes (ld_where, above: the
                                ; image arm asks the same two questions) -
                                ; BX HELD to the read: dsk_bytes_secs_x spends
                                ; CL alone (kernel size pass 18, -10)
    call dsk_bytes_secs_x       ; DX = ceil(AX/512)
    CLU_LD ld_clus              ; (ES = the package's OWN segment: ld_where)
    call dsk_read_chain_x ; in: AX=cluster, DX=sectors, ES:BX -> dest.
    jc .ret2                    ; on CF, AL is ALREADY the status: 1 =
                                ; LD_EDISK (disk error), 2 = LD_EBAD (chain
                                ; corrupt is bad data, not a disk error) -
                                ; SPEC.md 21 step 6

    ; --- 6a. expand it, if it came compressed (SPEC.md 20.13) -----------------
.expand:                        ; ...OSAPI_PKG_START's image arm enters HERE,
                                ; its copy standing in for the read above
                                ; (SPEC.md 21.5.1.2): ES = [ld_base], and AL
                                ; is not an input - .ret2 below sets it
%ifdef KERN_BIG
    test byte [ld_cfmt], 3      ; (the format bits alone, as at step 6)
    jz .expanded
%else
    cmp byte [ld_cfmt], 0
    je .expanded
%endif
                                ; LD_EXPAND, inlined (its header, above, is
                                ; the account of both moves)
    push ds
    mov si, [ld_roff]           ; every kernel variable this needs is read
    mov cx, [ld_fsz]            ; while DS is still KERNEL_SEG
    mov dx, [ld_img]
    mov ax, [ld_base]           ; (the format comes off the header itself,
    mov es, ax                  ; below, once DS reaches it)
    mov ds, ax                  ; source and destination are one region
    mov al, [si+LD_H_FLAGS]     ; the CLEAR prefix, off the header the file
    mov bx, LD_HDR_SIZE / 16    ; carries at R: what the mount reads out of
    test al, 1                  ; the first sector and must never have to
    jz .noico                   ; decompress to get (SPEC.md 20.13.1) - the
    add bx, 64 / 16             ; header, the icon, the association block,
.noico:                         ; the glyph, the card. At most 320, and ALWAYS
    test al, 2                  ; a multiple of 16, which is what lets the
    jz .noasc                   ; body's destination be a SEGMENT below - so
    inc bx                      ; it is counted IN PARAGRAPHS, where the two
.noasc:                         ; 16-byte blocks are an `inc` each (kernel
    test al, LD_HF_GLYPH        ; size pass 21, -5). ...and the document
    jz .nogly                   ; glyph (SPEC.md 54.3.2), sixteen bytes for
    inc bx                      ; eight of glyph for that reason
.nogly:
    test al, LD_HF_STIK         ; ...and the Sticky App card (SPEC.md 110.12),
    jz .nostk                   ; 192 bytes, so at most 320 in all - still
    add bx, LD_STIK_SIZE / 16   ; inside the first sector and under R's 512
.nostk:
%if LD_HDR_SIZE % 16 || LD_STIK_SIZE % 16
  %error "ld_run_body_x counts the clear prefix in paragraphs: every block in it is a multiple of 16"
%endif
    test al, 0x10               ; bit 4 says which format (SPEC.md 20.13): the
    mov al, LZ_LZ4              ; decoder wants 0 or 1, and CX - the file's
    jz .fmt                     ; length - is not a register to shift by
    inc ax                      ; LZ_LZB, one past LZ_LZ4 (pass 17, -1)
%if LZ_LZB != LZ_LZ4 + 1
  %error "ld_run_body_x steps LZ_LZ4 to LZ_LZB with one inc"
%endif
.fmt:
    xor di, di
    push ax                     ; ...the format, across the copy
    push cx                     ; (the file's length: CL is the shift now)
    mov cl, 4
    mov ax, bx                  ; AX = the prefix in PARAGRAPHS...
    shl bx, cl                  ; ...and BX in bytes, for the copy and the
    mov cx, bx                  ; two lengths below
    cld
    rep movsb                   ; the prefix, down to offset 0 - and this
                                ; leaves SI on the compressed body
    mov cx, es
%ifdef KERN_MEGA
    xchg ax, cx                 ; (the region is its pair's DATA selector in
    COLDCALL mega_s2segc        ; protected mode, KERN-MEGA-MEMORY-PLAN MC7.4:
    xchg ax, cx                 ; its real segment, a conventional claim's)
%endif
    add ax, cx                  ; ...is where the body's segment starts
%ifdef KERN_MEGA
    COLDCALL mega_oddsegc       ; off the identity grid: a selector for it
                                ; (both `.cold`'s: COLDCALL, vsp1, -1 each)
%endif
    pop cx
    sub cx, bx                  ; the body's length
    sub dx, bx                  ; ...and what it must produce
    mov es, ax
    xor di, di
    xor bx, bx                  ; BX:DX is the expected output (SPEC.md 20.14.5)
                                ; and an image is 16 bits by ld_check_hdr
    pop ax                      ; AL = the format
    call lz_decomp_x
    pop ds
    mov es, [ld_base]           ; ES BACK TO THE REGION'S BASE. The destination
                                ; above is a segment `prefix/16` paragraphs
                                ; along, and step 6's disk-swap re-check reads
                                ; the header at ES:0 - which without this is 96
                                ; bytes into the image, and every launch of a
                                ; compressed package answers "Bad package".
                                ; `mov` leaves the flags alone, so the CF
                                ; lz_decomp_x set is still the answer
    jnc .expanded               ; (no flag is written after lz_decomp_x)
    mov al, LD_EBAD             ; a stream that does not decode is BAD DATA and
.ret2j:                         ; not a disk error - the same class as a
    jmp .ret2                   ; corrupt chain, and the same status (and
                                ; ld_check_hdr's refusal below rides this
                                ; jump, .ret2 being out of its short reach)
.expanded:

    xor si, si                  ; re-check against the in-region header - the
    call ld_check_hdr           ; disk could have been swapped between the
    jc .ret2j                   ; peek and the read. ES IS STILL [ld_base]:
                                ; dsk_read_chain_x is "everything else
                                ; preserved", so the header is read where the
                                ; read just put it. This used to stage 32
                                ; bytes back into the kernel segment with a
                                ; push ds/pop ds and a rep movsb, purely
                                ; because ld_check_hdr read through DS

    jmp ld_start                ; --- 7, 8 and 9, shared with OSAPI_PKG_START
                                ; (SPEC.md 21.5). A TAIL jump: ld_start
                                ; answers in AL exactly as this routine does,
                                ; frees the region itself when the entry proc
                                ; aborts, and is near - both are .cold

%ifdef KERN_MEGA
; -----------------------------------------------------------------------------
; ld_hi - a package whose header says OS88_HIGH, in protected mode: its region
;         moves ABOVE 1MB before its bss is zeroed or any of it runs
;         (KERN-MEGA-PLAN 13.3 step 4). It arrived in an ordinary conventional
;         claim - off the disk, expanded, or copied by OSAPI_PKG_START - and
;         mega_pkghif copies the whole region into a code/data pair; the
;         conventional claim goes back and [ld_base] becomes the pair's DATA
;         selector, which step 9 publishes as I_SPTR. No room above 1MB, no
;         LDT entry: it simply stays low, which is not a refusal
; in:  ES = [ld_base] = the region. out: ES = [ld_base], moved or not
; clobbers: AX, BX, CX, DX, DI, flags
;
; ld_hicx is the same with CX = the BYTES to move, for step 8a's re-homed
; program (SPEC.md 20.12.10.9): its region is the carve's KEEP, which is not
; [ld_need] - that word is the program's image + bss by then, and the keep is
; the program plus every part it reads (Word's and Scribe's part 1 CODE).
; ld_hisi is a keep OVER 64KB (KERN-MEGA-PLAN 14.48, PIXELSTEIN 3D's): CX =
; its PARAGRAPHS and SI = the bytes the pair covers, the program's own image
; + bss - the parts past them are reached through OSAPI_MEM_SUBSEG's
; selectors. Clobbers SI as well
; -----------------------------------------------------------------------------
ld_hi:
    mov cx, [ld_need]
ld_hicx:
    xor si, si                  ; SI = 0: CX is the bytes, one segment
ld_hisi:
    cmp byte [ss:mega_pm], 0
    je .out
    test byte [es:LD_H_CLASS], 0x80     ; OS88_HIGH
    jz .out
    call ld_slot_rec            ; ld_slot answers off DI, the RECORD - which
                                ; it is not at ld_start's head; step 7 sets DI
                                ; itself. BX = the slot
    mov dl, bl
    mov ax, es                  ; (ES = [ld_base] on entry, and banked for
    push ax                     ; the free: vsp1, -3)
    call MEGA_SEL_CODE:mega_pkghif ; AX = the pair's data selector
    pop dx                      ; (a pop: CF is still the call's)
    jc .out
    call mem_free_x             ; the conventional claim goes back
                                ; (BX = the slot, its owner; AX kept)
    mov [ld_base], ax
    mov es, ax
.out:
    ret

; ld_hifree - DX = a package region's base, BL = its slot -> CF = 0 it was a
; region ABOVE 1MB (ld_hi) and its pool block and pair are free; CF = 1 it is
; a conventional claim, nothing done. Keeps every register. ld_unreserve's
; and the re-home's one arm (kern_mega size pass 3)
ld_hifree:
    call mem_ishidx
    jc .r
    push dx
    xchg ax, dx                 ; AX = the base
    push dx
    mov dl, bl
    call MEGA_SEL_CODE:mega_pkghifree   ; clobbers nothing
    pop ax
    pop dx
    clc
.r:
    ret
%endif

; -----------------------------------------------------------------------------
; ld_alloc - steps 4 and 5: size the region and reserve it, together with the
;            instance record that OWNS it (SPEC.md 21, 21.5)
; in:  [ld_img] and [ld_bss], both already bounded by ld_check_hdr
; out: CF = 0 with [ld_rec], [ld_base] and [ld_need] filled;
;      CF = 1 with AL = LD_ENOMEM - no instance record, or no region
;
; SPLIT OUT FOR OSAPI_PKG_START (SPEC.md 21.5), which has no directory entry, no
; cluster and no disk, and needs every one of these three words before it can
; copy an image anywhere. Nothing about the arithmetic moved.
; -----------------------------------------------------------------------------
ld_alloc:
    mov ax, [ld_img]            ; need = roundup512(img + bss)
    add ax, [ld_bss]            ; <= APP_MAX_SIZE, and NOW that is enforced:
    add ax, 511                 ; ld_check_hdr's `jc` above is what makes both
                                ; of these adds overflow-free, so `<= 0xFE00 +
                                ; 511 = 0xFFFF: no 16-bit overflow` is a fact
                                ; rather than the assumption it was - and it
                                ; is exactly WHY APP_MAX_SIZE is 0xFE00
                                ; (SPEC.md 20.1.1)
    and ax, 0FE00h              ; ...and down to the 512 boundary. `>>9 <<9`
                                ; through CL is the same operation in six
                                ; bytes instead of three, and clobbers CL
                                ;
                                ; NO SECOND BOUND TEST, and no `.big2`: with
                                ; the fence repaired this value is at most
                                ; 0xFE00 by construction, so `cmp ax,
                                ; APP_MAX_SIZE / ja .big2` was code that
                                ; could not run. It was also the one exit
                                ; here reached by a `ja` rather than a `jc`,
                                ; so it answered CF=0 with AL = LD_EBIG -
                                ; harmless only because loader_run reads AL
                                ; and never the flag
                                ;
                                ; ...AND NO `mov [ld_need], ax` HERE: step 5
                                ; below stores the CLAIM's size into the same
                                ; word and the one reader (step 9's I_SIZE) is
                                ; downstream of it. This was the size ASKED
                                ; FOR, never the size got

    ; --- 5. reserve an instance record + a pool region -------------------------
    mov bp, inst_alloc
%ifdef KERN_BIG
    test byte [ld_cfmt], LD_F_DESK >> 3
    jz .rec                     ; OS88_F_DESK (SPEC.md 11.103.9, 30): the LAST
    COLDCALL desk_need          ; (DESK.DRV first, ABOVE the region claimed
                                ; below - SPEC.md 11.103.10; CF is not ours:
                                ; a refusal is the entry proc's QUERY's;
                                ; FAR, being QUERY's own body)
    mov di, inst_tab + INST_MAX * I_RECSZ ; free record, scanning down, so
.dscan:                         ; the widget's empty tile position is at the
    sub di, I_RECSZ             ; far end of the strip. None free: inst_alloc
    cmp di, inst_tab            ; answers the full table itself
    jb .rec
    cmp byte [di+I_STATE], 0
    jne .dscan
    mov bp, inst_alloc_di
.rec:
%endif
    call ct_cw_mem_disp         ; DI = record (unpublished: still free on
    jc .nomem                   ; any later failure)
    mov [ld_rec], di            ; banked in .bss, not in BP: BP carries the
                                ; entry offset into the dispatcher below,
                                ; and loader_run is UI-task-only and one
                                ; load at a time (SPEC.md 21)
    mov cl, 4                   ; the region is a heap claim (SPEC.md
    shr ax, cl                  ; 20.1/50.3) of EXACTLY the 512 bytes int 13h
                                ; needs, in paragraphs: the granule is 512
                                ; (SPEC.md 50.2.1), so the claim is the size
                                ; asked for to the byte. It was rounded on to
                                ; a whole KB - 515 bytes a launch on average
    call ld_slot                ; BX = the owner word: this record's slot
    call mem_claimp_hi_x        ; from the TOP down, away from the data claims
    jc .nodrv                   ; growing up from the bottom (SPEC.md 50.3)
    mov [ld_base], dx
%ifdef KERN_BIG
    test byte [ld_cfmt], LD_F_DESK >> 3
    jz .nodesk                  ; a widget ON ITS WAY: desk_drop_x counts it
    or byte [di+I_FLAGS], IF_DESK   ; from here, unpublished, so a widget's
.nodesk:                        ; worker dying mid-launch keeps the image the
%endif                          ; entry proc is about to call (11.103.10)
%ifndef KERN_SMALL
    and word [ld_rehome], 0     ; NO RE-HOME UNTIL ONE IS ASKED FOR, and it is
                                ; cleared HERE rather than by the arm that
                                ; consumes it: an entry proc can set this word
                                ; and then return CF=1, and the arm never runs
                                ; to clear it. One store on the one path every
                                ; launch takes (SPEC.md 20.12.10)
%endif
    shl ax, cl                  ; I_SIZE is bytes, and it is what the region
                                ; occupies now: the paragraphs asked for, back
                                ; to bytes. **CL IS STILL 4**, set above, which
                                ; rests on TWO DOCUMENTED CONTRACTS either side
                                ; of it: ld_slot preserves CX (it pushes it -
                                ; and its header says "clobbers: nothing
                                ; else") and mem_claimp_hi_x "clobbers: DX (an
                                ; output) and the flags - every other register
                                ; preserved", which holds through mem_compact's
                                ; far calls into package relocation procs. The
                                ; `jc` between them jumps AWAY, not through.
                                ; WHAT A WRONG SHIFT COSTS: [ld_need] becomes
                                ; I_SIZE, and I_SIZE is the bound in two
                                ; OWNERSHIP FENCES - fsx.inc's "an entry inside
                                ; its image+bss" (SPEC.md 53.1) and
                                ; instance.inc's copy on the package-entry
                                ; path. Too large a value widens a security
                                ; fence, silently. Loosen either contract and
                                ; this line has to come back.
                                ; NO SATURATION any more: the value is
                                ; roundup512(image + bss) <= APP_MAX_SIZE =
                                ; 0xFE00, and the granule divides 512, so the
                                ; claim is that and the shift cannot carry. It
                                ; was a whole KB, and 64 << 10 is 0 in a word,
                                ; which is what `sbb ax, 0` was for (SPEC.md
                                ; 20.1.1)
    mov [ld_need], ax           ; ...and CF = 0 is the answer: `shl ax, cl`
    ret                         ; writes CF as the last bit shifted out, bit
                                ; 12 of a paragraph count, which a 16-bit
                                ; byte count cannot reach (paragraphs <=
                                ; 0FFFh) - so the `clc` that stood here wrote
                                ; the 0 the shift had (kernel size pass 21, -1)
.nodrv:
%ifdef KERN_BIG
    COLDCALL desk_drop_x        ; the region refused AFTER desk_need: DI is
%endif                          ; the unpublished record, IF_DESK clear, so
.nomem:                         ; DESK.DRV goes unless a live widget holds it
    mov al, LD_ENOMEM
    stc
    ret

; -----------------------------------------------------------------------------
; ld_start - steps 7, 8 and 9: zero the package bss, call its entry proc
;            through the dispatcher in its own header, and register, publish
;            and show the instance (SPEC.md 21, 21.5)
; in:  ES = the region, with the image already in it; [ld_rec], [ld_base] and
;      [ld_need] as ld_alloc left them
; out: AL = LD_OK, or LD_EABORT with the region and everything the entry proc
;      claimed given back
;
; The other half of the split OSAPI_PKG_START needed: from here down the loader
; does not care whether the image arrived off a disk or out of a caller's
; claim, which is exactly why the slot is 100-odd bytes rather than a second
; pipeline.
; -----------------------------------------------------------------------------
ld_start:
%ifdef KERN_MEGA
    call ld_hi                  ; OS88_HIGH: the region above 1MB, first
%endif
    ; --- 7. zero the package bss ------------------------------------------------
    mov di, [ld_img]            ; ...and ES is STILL the region here too
    mov cx, [ld_bss]
    xor al, al
    cld
    rep stosb                   ; CX may be 0 (no-op)
    push ds
    pop es                      ; ES = KERNEL again (SPEC.md 1 rule 3)

    ; --- 8. launch ---------------------------------------------------------------
    ; The entry runs with CS = DS = its own segment, ES = KERNEL_SEG, IF = 1
    ; and the gfx lock NOT held (SPEC.md 20.2). It is reached the same way
    ; every other package callback is - through the dispatcher in its header
    ; (SPEC.md 20.1) - so an entry proc is an ordinary near proc ending in an
    ; ordinary `ret`, and returns BX = its window / CF set.
    ;
    ; AND IT IS STAMPED LIKE ONE (SPEC.md 34.3/41.5.1). Without this the entry
    ; proc has NO INSTANCE IDENTITY: inst_caller answers with the dispatched
    ; callback's stamp or else the RUNNING TASK's T_INST, and this runs on the
    ; UI task, whose T_INST is 0xFF - so everything an entry proc asked the
    ; kernel for came back attributed to the KERNEL. A sound grant was never
    ; released at teardown, a block above 1MB was stamped XM_OWN_KERN and
    ; stranded for the session, a toast outlived its app, and the file API
    ; answered with the machine's directory instead of the instance's. The
    ; entry proc is the FIRST thing a package runs and the natural place to
    ; size itself, so it was the one dispatch that most needed identifying and
    ; the only one that lacked it.
    ;
    ; The push/call/pop bracket is wm.inc's, exactly (SPEC.md 34.3): the outer
    ; stamp is restored whatever the entry does, and it nests inside the
    ; `push ds`/`pop ds` below rather than around it, so both unwind in order.
    ; `pop` leaves the flags alone, so the entry's CF still reaches .abort.
    ;
    ; The record is UNPUBLISHED here (step 9 writes I_STATE), and that is fine:
    ; the stamp is the slot INDEX, which is fixed the moment the record was
    ; reserved. What it does mean is that an aborting entry's claims have to be
    ; swept by ld_unreserve, which is where the XMS release joins the two heap
    ; ones - the slot is about to be handed to somebody else.
.call8:                         ; ...AND THE RE-HOME COMES BACK HERE (8a
                                ; below), with [ld_base] and [ld_ent] naming
                                ; the program instead of the loader. NOT to
                                ; step 7: that is the `rep stosb` over the bss,
                                ; and on this path the bss arrived inside the
                                ; part with the loader's handoff already
                                ; written into its head (SPEC.md 20.12.10)
    push word [snd_inst]        ; the outer dispatch's stamp
    mov di, [ld_rec]
    KDOOR snd_disp_set                  ; DI = record: this instance is asking
%ifdef KERN_MEGA
    call mega_pkgok             ; kern_big's DOS.O88 refuses here, in a toast
    jnc .pkgok                  ; raised under this launch's stamp, so step
    pop word [snd_inst]         ; 10 keeps it (kernel/megados.inc)
    jmp .abort
.pcf:                           ; (MEGA_PCALLC's frame half, below, behind
    MEGA_PCFRAME [es:ld_fp], [es:ld_base] ; the jmp: fix8088, D3b)
.pkgok:
%endif

    mov bp, [ld_ent]            ; ...and NOTHING assembles a far pointer here:
                                ; [ld_fp] is PKG_DISP for the life of the
                                ; machine and [ld_fp+2] IS [ld_base], the
                                ; word step 5 already wrote (see the
                                ; declarations - driver.inc's drv_fptr /
                                ; drv_fseg pair is the same idiom, one step
                                ; less far)
    push ds                     ; ...and ES IS ALREADY KERNEL_SEG, per the
                                ; callback contract: step 7's own
                                ; `push ds / pop es` set it ten lines up and
                                ; the only thing between is cw_snd_disp_set,
                                ; whose body is "clobbers: nothing (flags)".
                                ; This `push ds` banks DS alone, for the
                                ; `pop ds` after the far call
    mov si, ld_lname            ; SI = the file we came out of (SPEC.md 20.2's
                                ; entry contract). It is [es:si] - an offset
                                ; into the KERNEL's segment - and it is the
                                ; one thing in that contract a package may
                                ; ignore, which is what makes adding it
                                ; compatible with every package built before
                                ; THE SECOND DOOR INTO PACKAGE CODE, and the
                                ; only other one (SPEC.md 66.6.1). Audited:
                                ; there are exactly two `call far` sites in the
                                ; kernel that reach a package - this and
                                ; wm_pkgcall - plus mem_reloc_call's, which is
                                ; the compactor's own and must NOT be counted.
                                ; This one needs no bracket: the only region a
                                ; frame of it can refer to is the one being
                                ; loaded, and [ld_base] names that one for
                                ; mem_frameless
    mov ds, [ld_base]           ; DS = the package's own segment, read through
%ifdef KERN_MEGA
    call COLD_SEG:mega_pcin_n   ; kern_mega's CATCH: a fault in the entry
                                ; proc comes back here as a refusal, CF = 1
                                ; (KERN-MEGA-PLAN 14.42, mega_fkill)
    MEGA_PCALLC .pcf            ; the CODE alias (kernel/mega.inc), at .pcf
..@mega_pcret_l:
    call COLD_SEG:mega_pcout_n  ; (needs no DS: the frame names the task)
%else
    call far [es:ld_fp]         ; DS while DS still names the kernel and
%endif
    pop ds                      ; loaded in one instruction - the ordering
                                ; this step's contract wants. The far pointer
                                ; is then read through ES, the only register
                                ; still naming KERNEL_SEG here
    pop word [snd_inst]         ; ...and the stamp comes off, CF untouched
    jc .abort

%ifndef KERN_SMALL
    cmp word [ld_rehome], 0     ; --- 8a. THE RE-HOME (SPEC.md 20.12.10) -----
    jne .rehome                 ; six bytes on the ordinary launch, which falls
                                ; straight through into step 9 exactly as it
                                ; always did. The arm itself is out of line,
                                ; below .reg, because it runs once per re-homing
                                ; package and never otherwise. NOT ON
                                ; kern_small, test or arm: the cell is mod_gone
                                ; there, so nothing can ever set the word
                                ; (SPEC.md 20.12.10.7)
%endif

    ; --- 9. register + publish the instance, show the window ---------------------
.reg:
    mov di, [ld_rec]
    mov word [di+I_KIND], (0xFF << 8) | KIND_PKG
%if I_TASK != I_KIND + 1
  %error "loader step 9 writes I_KIND and I_TASK as one word"
%endif
                                ; born task-less; a callback may claim one
                                ; worker later (SPEC.md 20.6). The entry
                                ; proc cannot: neither I_STATE nor
                                ; wm_owner is published until right here.
    push es
    mov ax, [ld_base]
    mov es, ax                  ; the name field is in the package's image
    mov [di+I_SPTR], ax         ; the region's base SEGMENT (SPEC.md 20.1)
    mov ax, [ld_need]           ; (ES loaded from the register that already
    mov [di+I_SIZE], ax         ; held it: kernel size pass 18, -2) -
                                ; allocated bytes: pool occupancy + RAM sum
    mov si, 16
    mov bp, inst_set_name_x
    call ct_cw_mem_disp         ; ES:SI -> the 16-byte NUL-padded name
                                ; ("out: nothing - all registers preserved")
    ; --- and the ICON, off the SAME ES -------------------------------------
    ; A SENTINEL, not a copy. The icon body is 64 bytes at a fixed offset in
    ; the package's own header, and the region holding it lives exactly as
    ; long as the instance does - so a per-slot copy in kernel .bss was 768
    ; bytes spent duplicating something that could not go away first.
    ; inst_icon_ptr stages one body back into the kernel segment when a tile
    ; is actually drawn, which is the dsk_get_icon idiom and costs nothing on
    ; any path that does not draw (SPEC.md 20.2/25). So there is nothing here
    ; but a flag test, and no reason for it to be a routine that sets up the
    ; ES the line above already has.
%if I_ICO_PKG != 1
  %error "loader step 9 takes I_ICON straight off header flag bit 0: I_ICO_PKG must be 1"
%endif
    mov al, [es:LD_H_FLAGS]     ; ...decided in AX and stored ONCE: bit 0 says
    and ax, 1                   ; the image carries an icon, and I_ICO_PKG IS
                                ; 1, so the bit is the field (AX is free here:
                                ; its last reader was I_SIZE, just up)
    mov [di+I_ICON], ax
    pop es
%ifdef KERN_BIG
    test byte [bx+W_FLAGS+1], WF_DESK >> 8
    jnz .isdesk                 ; the window it RETURNS is a widget: the
    COLDCALL desk_drop_x        ; instance is tile-less (SPEC.md 11.103.9).
    jmp short .ndesk            ; Here and not in MAKE, so a Sticky App
.isdesk:                        ; returning an ordinary window keeps the tile
    or byte [di+I_FLAGS], IF_DESK   ; it needs - and an ordinary window is not
.ndesk:                         ; a widget, so ld_alloc's early mark comes off
%endif                          ; and DESK.DRV goes if nobody is one (11.103.10)
    mov bp, inst_bind_win
    call ct_cw_mem_disp         ; DI = record, BX = window (from the entry)
    mov byte [di+I_STATE], 1    ; publish - the LAST record write
    ; --- the status BEFORE the repaint, not after ---------------------------
    ; A Disk window's status line draws [ld_status] (SPEC.md 22), so the
    ; value has to be published before the pass that draws it. Setting it in
    ; loader_run afterwards is what forced a SECOND full-screen repaint on
    ; every successful launch, purely to correct one line of text.
    mov word [ld_status], (1 << 8) | LD_OK   ; ...and the repaint flag with
                                ; it, in ONE store: the two are adjacent and
                                ; are only ever written together here. The
                                ; %if beside their declarations makes a
                                ; re-ordering a build error
    ; --- and the POSTER is owed NOTHING (SPEC.md 22.17) ---------------------
    ; There was a files_poster call here, immediately before the wm_show
    ; below. The window that posted this load used to have 'Loading...' on
    ; its status line, so somebody had to take the word back off - and doing
    ; it AFTER wm_show was one instruction too late, because by then the new
    ; window is on top, files_poster's wm_clip_set drops the raise cache
    ; wm_show has just taken (11.96) and there is nothing left on the glass
    ; to bank a new one from: that window then repainted in full on every
    ; interaction for the rest of the session (11.96.9.1's remaining row).
    ; The word is gone now - SPEC.md 12.8's menu-bar widget reports the read
    ; live, for every reader in the machine - so the poster's window is
    ; untouched by this load from beginning to end, and the ordering that
    ; had to be got right no longer exists to get wrong.
    call ct_cw_gfx_lock
    KDOOR wm_show               ; in: BX = window ptr; repaints all
    call ct_cw_gfx_unlock
    xor ax, ax                  ; (AX = 0 is LD_OK as well, which every
    mov [ld_base], ax           ; caller reads out of AL alone and no caller
                                ; asks a flag of - kernel size pass 20, -3)
                                ; ...AND NOTHING IS BEING LOADED ANY MORE
                                ; (SPEC.md 66.6.1). mem_can_move pins the
                                ; region whose base this names, so a value left
                                ; standing after a successful launch pins the
                                ; most recently launched package - the one most
                                ; likely to be the largest - for the rest of
                                ; the session. It was cleared on the ABORT path
                                ; alone, where ld_undo frees by it, and never
                                ; here, where nothing had asked
%if LD_OK != 0
  %error "ld_start's success answers LD_OK out of the xor that clears [ld_base]"
%endif
    ret

.abort:                         ; HERE, between step 9 and the re-home, and
                                ; not below the re-home: step 8's `jc .abort`
                                ; reaches it short from here, where below the
                                ; arm it was the five-byte inverted jcc (size
                                ; pass 10), and the arm's own five refusals
                                ; reach it short backwards just the same
    ; SPEC.md 20.2: an aborting entry may have created windows before it
    ; declared itself broken - the one it returns in BX, and any others.
    ; Destroy them ALL by the W_SEG creator stamp (wm_destroy_seg) rather
    ; than by trusting BX: a package that just declared itself broken gets
    ; nothing believed, and the sweep only ever touches records wm_create
    ; stamped itself. BEFORE ld_unreserve, so no window outlives the region
    ; its procs live in - a survivor's repaint would far-call a freed claim.
    ; The reserved record is unpublished; ld_unreserve still sweeps every
    ; stamped entry grant, including optional keyboard glyph holds.
    call .sweep
    ; ...but NOT its toast (SPEC.md 20.12.4). A refusal the entry proc SAID -
    ; os88parts.inc's four, a C package's - carries the reserved slot as its
    ; raiser, because step 8's stamp is in force for the whole of the call
    ; (SPEC.md 19.2.1). Step 10 would toast `Load failed` over it and the
    ; reason would never reach the glass. So when the toast that is up is
    ; this instance's, re-home it to the kernel - the slot is about to be
    ; somebody else's, and their close must not take it down - and tell
    ; ld_say_status to record the verdict without saying it. A toast raised
    ; by anybody else during the launch is not ours and is overwritten as
    ; before.
    call ld_slot_rec            ; BL = the reserved slot's index. ld_slot is
                                ; that arithmetic, near and `.cold` like this
                                ; - inst_idx is the same body in `.text` and a
                                ; shim to it would cost 5 of those; a third
                                ; inline copy costs 3 bytes more than the call
                                ; and drifts. BX is dead here (the entry's
                                ; window, on a launch that is being abandoned)
                                ; and ld_unreserve banks it anyway; AX and CX
                                ; survive, ld_slot banking CX itself
%ifdef TOAST_Q
    mov si, toast_qinst         ; a QUEUED message of the package's is
    mov al, [toast_qwant]       ; re-homed the same way - the two messages
    call .rehtoast              ; are records of one shape (toast.inc), so
    mov si, toast_inst          ; one body asks each (kernel size pass 16)
    mov ax, [toast_on]          ; toast_kill's own test: on OR staged
    or al, ah
    call .rehtoast
%else
    cmp bl, [toast_inst]
    jne .unsaid
    cmp word [toast_on], 0      ; toast_kill's own test: on OR staged
    je .unsaid
    mov byte [toast_inst], 0xFF
    mov byte [ld_said], 1
.unsaid:
%endif
    call ld_unreserve           ; the region, and anything the entry proc
                                ; claimed before it declared itself broken
    mov al, LD_EABORT
    ret
%ifdef TOAST_Q
.rehtoast:                      ; SI = a message's raiser byte, AL = 0 when
    cmp bl, [si]                ; it is not live: the reserved slot's live
    jne .rht                    ; message re-homed to the kernel, and said.
    or al, al                   ; SI and AX are dead after (ld_unreserve
    jz .rht                     ; banks what it needs)
    mov byte [si], 0xFF
    mov byte [ld_said], 1
.rht:
    ret
%endif

%ifndef KERN_SMALL
.rehome:
    ; --- 8a. THE RE-HOME: the loader hands its identity to a PART ------------
    ; SPEC.md 20.12.10. The entry proc that just returned is a LOADER: it read
    ; its parts, one of them is a package image in its own right, and it has
    ; asked for that part to become the program. What it gets is the loop back
    ; to .call8 above - a second step 8 with [ld_base] and [ld_ent] naming the
    ; part - and what the kernel gets back is 2KB of region.
    or bx, bx                   ; A RE-HOMING ENTRY OWNS NO WINDOW. Its region
    jnz .abort                  ; is about to be freed, so a window whose
                                ; W_SEG named it would far-call a dead claim on
                                ; its first repaint - and the loader has no
                                ; business creating one anyway, the program
                                ; being what the user asked to run
    ; ...AND BX IS ONLY THE HALF THE ENTRY CHOSE TO DECLARE. wm_create stamps
    ; W_SEG on every window a package makes, so a loader that created one and
    ; returned BX = 0 anyway would pass the test above and leave a record
    ; naming the region mem_free_x is about to free - the first wm_paint_all
    ; after it far-calls PKG_DISP inside whatever claimed those paragraphs.
    ; Sweep by the STAMP, which is .abort's own rule for the same region
    ; (SPEC.md 20.12.10.6): a package's word about its windows is never what
    ; protects a free. Here, before ld_hdr_ok, so a re-home that goes on to
    ; abort is not swept twice.
    call .sweep
    mov es, [ld_rehome]
    xor si, si
    mov al, PKG_FMT             ; ...and it is a PACKAGE header or it is not a
    call ld_hdr_ok              ; program: magic, version, link and the
    jc .abort                   ; dispatcher, the same five the file's own
                                ; header passed at ld_check_hdr. NOT
                                ; ld_check_hdr itself - that one is about the
                                ; FILE, and a part has no file size to be
                                ; compared against
    call ld_hdr_size            ; THE HEADER IS A FILE and a foreign tool may
    jc .abort                   ; write any LD_H_BSS it likes (SPEC.md 51.1.2's
                                ; own warning, one format along), so the image,
                                ; the bss and the entry go through the bounds
                                ; every other package's do, in the same body
                                ; (SPEC.md 20.12.10.4). The carry on image + bss
                                ; is the first half of the fence and
                                ; APP_MAX_SIZE the second: ld_check_hdr applies
                                ; that ceiling to a FILE and this path never
                                ; goes near it, so without a shared body a
                                ; re-homed program would be bounded by a 16-bit
                                ; word and nothing else - a silent divergence
                                ; between two ways of starting the same kind of
                                ; program, and the wrong direction to diverge in
    ; ...and the third bound, which is this arm's alone: the LOADER's word for
    ; what it actually put there, where the part's own header cannot be
    ; trusted. DX is image + bss, as ld_hdr_size leaves it. ONE FORM, the
    ; KEEP (SPEC.md 20.12.10.5): CX the paragraphs at DX the program keeps,
    ; and that one figure is both the bound and where the carve's tail is cut
    ; - so a keep that would cut into the program's own image + bss is
    ; refused here, by the same compare, rather than trusted. (The BYTES
    ; form, AX non-zero and the carve kept whole, had no loader left that
    ; built it and went at the flag day, kernel size pass 19.)
    ;
    ; `ceil(dx / 16) > paragraphs` is `(dx - 1) >> 4 >= paragraphs`, which
    ; ld_hdr_size's entry bound keeps above 0 (kernel size pass 12)
    mov ax, dx
    dec ax
    mov cl, 4
    shr ax, cl
    mov cx, [ld_rehkp]
    cmp ax, cx
    jae .abort                  ; CX survives to mem_reown_x: ld_slot banks it
    mov [ld_need], dx           ; **I_SIZE, AND IT IS NOT OPTIONAL.** Step 9
                                ; publishes this word and ld_alloc left the
                                ; LOADER's region size in it - so without this
                                ; line a re-homed program's I_SIZE is ~2KB
                                ; whatever it really is. That word is the bound
                                ; in inst.inc's "an entry inside its own
                                ; image+bss" fence, which is what OSAPI_FSX_RUN
                                ; is checked against (SPEC.md 53.1): a
                                ; full-screen package whose entry proc sits
                                ; above the loader's old size would be REFUSED,
                                ; and Clear Skies - the package this whole
                                ; mechanism is for - is exactly that shape.
                                ; The value is the PROGRAM's image + bss, which
                                ; is what the fence means by "its own", not the
                                ; carve's extent: the carve holds the other
                                ; parts too and they are not the region.
                                ; [ld_ent] is ld_hdr_size's and already stored

    ; --- the carve, and every other claim the loader made, RE-OWNED ---------
    ; The parts carve is claimed BY THE LOADER, whose segment is about to stop
    ; existing, and it is the block the program is now running in. Re-stamped
    ; to the instance SLOT, which is how ld_alloc owns a region (step 5).
    ;
    ; **AND TRIMMED TO THE PROGRAM** (SPEC.md 20.12.10.5). op_claim reads the
    ; run from the cluster boundary at or below it, so the program sits a HEAD
    ; SLACK up the carve - 512 bytes on the shipped DOS.O88, up to a cluster
    ; less 512 in general, and zero on a 512-byte-cluster volume. That slack
    ; is alignment the read needed and nothing needs afterwards, and while it
    ; stayed inside the claim the region's base was not the program's segment
    ; - which is the one thing every rule in the compactor assumes. For a
    ; cycle the region was PINNED over it, at 14KB of every DOS program on a
    ; Sound Blaster machine (96.35.4.1); then unpinned with an offset, a second
    ; name and a containment arm that followed the slack through four
    ; routines (66.6.1.2, +155 bytes). mem_reown_x moves the claim's base up
    ; to [ld_rehome] instead, and the slack is heap again: the base IS the
    ; segment, mem_own finds the program by the ordinary claim-base test from
    ; its entry proc onwards, and a re-homed region is a region in every sense
    ; the compactor already had.
    ;
    ; What the slot fence is NOT is a fence against the program itself, and it
    ; never was for anybody else: mem_find_own's `cmp dx, bx` arm (SPEC.md
    ; 66.6.1) has always let a package name its own region with `mov dx, cs`
    ; and free, regrow or unpin it, which is a package shooting itself and not
    ; a thing the kernel undertakes to prevent. Re-homed or not, a package
    ; sees ONE story; what stays refused is the carve's OLD base, which after
    ; the trim names no claim at all (tests/rehome/rhprog.asm's check 4).
    mov di, [ld_rec]            ; **ld_slot READS DI**, and this is where it
                                ; comes from. Nothing else on this path sets
                                ; it: step 8 above loaded it for
                                ; cw_snd_disp_set and then far-called a
                                ; PACKAGE, and a package's entry proc promises
                                ; the kernel nothing about DI. Without this
                                ; line the slot is computed from whatever the
                                ; loader left there, mem_reown_x stamps a
                                ; garbage owner word onto the carve, and
                                ; mem_free_x below matches nothing - so the
                                ; loader's region is never freed AND the
                                ; program is refused every claim it makes,
                                ; mem_own reading that word and finding
                                ; neither an instance slot nor a driver.
                                ; Clear Skies found it (SPEC.md 88.10.4);
                                ; tests/rehome's loader clobbers DI on purpose
                                ; now so it cannot come back
    call ld_slot                ; BX = this record's slot
    mov dx, bx                  ; DX = the owner to write...
    mov bx, [ld_base]           ; ...and BX the one to match: the loader's
    mov ax, [ld_rehome]         ; segment, which every claim it made carries -
    call mem_reown_x            ; and AX where the program RUNS, which is
                                ; where the carve's base goes (below) - and,
                                ; on kern_big, CX what of it the program
                                ; KEEPS, which is where its tail goes
%ifdef KERN_MEGA
    mov ax, [mega_rhval]        ; (kern_mega: the claim's own selector, the
%endif                          ; caller's being a SUB inside it, MC7)

    ; --- and the LOADER'S OWN REGION, freed ---------------------------------
    xchg bx, dx                 ; ...AND BOTH WORDS ARE ALREADY IN HAND, the
                                ; other way round. mem_reown_x is "all
                                ; registers preserved", so BX is still
                                ; [ld_base] and DX still the slot - and
                                ; mem_free_x wants DX = the base and BX = the
                                ; owner. Two bytes of `xchg` against the
                                ; `mov di, [ld_rec] / call ld_slot /
                                ; mov dx, [ld_base]` that recomputed both.
                                ; Owned by the slot since step 5, so this is
                                ; one claim BY BASE and not a sweep - the
                                ; re-owned carve is on the same owner word now
                                ; and must not go with it. AX is still
                                ; [ld_rehome]: both calls preserve it
%ifdef KERN_MEGA
    call ld_hifree              ; A LOADER PLACED ABOVE 1MB (ld_hi) is a pool
    jnc .rhfreed                ; block and a code/data pair, not a mem_tab
%endif                          ; record: mem_free_x would find nothing, the
    call mem_free_x             ; carry was never read, and the block and two
.rhfreed:                       ; LDT entries leaked on every launch until ld_hi
                                ; had no LDT left (KERN-MEGA-PLAN 14.14).
                                ; ld_unreserve's own arm, shared (ld_hifree)
    mov word [ld_rehome], 0     ; ONCE, AND THIS IS THE INSTRUCTION THAT SAYS
                                ; SO. The cell's own "already asked" test only
                                ; stops a second CALL; without this the test
                                ; six lines below .call8 fires again on the
                                ; way back, and the arm re-homes the program
                                ; to itself over and over - claiming memory and
                                ; creating a window each time round - until
                                ; wm_create runs out of slots and the launch
                                ; aborts. tests/rehome.py caught it
    mov [ld_base], ax           ; ...AND [ld_fp+2] IS THIS WORD, so step 8's
                                ; `call far [es:ld_fp]` now reaches the part
%ifdef KERN_MEGA
    ; --- 8b. RE-HOME HIGH (SPEC.md 20.12.10.9, KERN-MEGA-PLAN 14.38/14.44):
    ; a program whose OWN header says OS88_HIGH leaves conventional memory
    ; here, exactly as an OS88_HIGH package does at step 7 - its region is
    ; the carve's KEEP, and only a keep of one segment: a pair's limit is 64KB, and what is
    ; past it would need a selector of its own (14.38.4 S4). Anything else,
    ; or no room above 1MB, and it runs low as before - not a refusal.
    ; ld_hicx tests protected mode and the bit; [ld_base] comes back as the
    ; pair's DATA selector, so .call8's far call and step 9's I_SPTR follow
    mov cx, [ld_rehkp]          ; CX = the keep, in paragraphs
    mov es, ax                  ; ES = the program, whose class byte is read
    cmp cx, 0x0FFF
    ja .rhbig                   ; ...over one segment: KERN-MEGA-PLAN 14.48
    xchg ax, cx                 ; paragraphs -> bytes, through AX: ld_hisi
    mov cl, 4                   ; reloads it before it reads it (kernel size
    shl ax, cl                  ; pass 21, -2)
    xchg ax, cx
    call ld_hicx
    jmp short .rhnohi
.rhbig:                         ; ONE pool block of the whole keep, the pair
    mov si, [ld_need]           ; over the program's own image + bss alone
    call ld_hisi                ; (the parts past it are SUBSEG's)
.rhnohi:
%endif
    push ds
    pop es                      ; ES = KERNEL_SEG for that far call: the entry
    jmp .call8                  ; proc's contract does not promise it back
%endif                          ; KERN_SMALL - the arm

.sweep:
    ; Every window whose W_SEG is the region being launched, destroyed - the
    ; five instructions .abort and .rehome share, once. A re-home that goes on
    ; to abort runs it twice and the second pass finds nothing, which is
    ; cheaper than the twenty bytes a second copy cost
    call ct_cw_gfx_lock
    mov ax, [ld_base]
    mov bp, wm_destroy_seg
    call ct_cw_mem_disp
    jmp ct_cw_gfx_unlock

; -----------------------------------------------------------------------------
; ld_pkg_start - OSAPI_PKG_START: START THE PACKAGE CALLED NAME
;                (SPEC.md 21.5), OSAPI_PKG_START's cell, an N cell
;
; in:  SI    = the staged 8.3 name, in the kernel's own DS, standing in the
;              CALLING INSTANCE's folder - both of which api_n has already
;              done (SPEC.md 20.3). It is the file to start AND what the new
;              instance is told it was launched from, which is step 1b's
;              [ld_lname] and the SI of the entry contract (20.2)
;      DX:CX = the length of an image the CALLER IS HOLDING, or ZERO meaning
;              it holds none and the file is to be read
;      ES:DI = that image when DX:CX is non-zero, byte for byte what the .O88
;              file holds. ANY segment: it is COPIED, never adopted, so the
;              caller may free it the moment this returns
; out: AL = LD_* (SPEC.md 21.4); the far entry below turns it into a carry
;
; UI TASK ONLY, GFX LOCK NOT HELD - the same context loader_run runs in, and
; for its reasons: step 9 takes the lock itself around wm_show, and step 8
; runs the package's entry proc, which creates windows and may draw. ui.inc's
; ladder calls loader_run_x with the lock free (its `.chk_ld` step) and this
; is reachable only from a window callback or an OSAPI_WM_ONWAKE handler, both
; of which the UI task runs with the lock released.
;
; **ONE CELL, AND IT WAS BRIEFLY TWO** (SPEC.md 21.5.1). The by-name form
; shipped beside this one as OSAPI_PKG_START at 0x05A0, which is the failure
; SPEC.md 20.8 rule 4 names outright - a successor slot beside a permanent
; no-consumer path. Two published cells that both mean `run a package` is a
; question at every call site with no good answer, so 0x05A0 is withdrawn and
; the merged contract takes this number.
;
; WHAT IT IS NOT: a second loader. Every check, the region claim, the entry
; call and the publish are ld_check_hdr, ld_alloc and ld_start - the same
; bodies the disk path enters - and the by-name arm IS the disk path, tail
; jumping into ld_run_name (21.4), which is what ui.inc launches the Task
; Manager through. What is here is the two things a memory image needs that a
; file does not: a length that arrives in registers rather than out of a
; directory entry, and a `rep movsb` where step 6 has an int 13h.
;
; A PACKAGE WITH PARTS IS REFUSED ON THE IMAGE ARM ALONE (header flags bit 2,
; SPEC.md 20.12): parts are read by the package from its OWN FILE, and on that
; arm there is no file. It is LD_EBAD, asked BEFORE ld_check_hdr, which would
; allow the bit - and the by-name arm takes parts like any double-click,
; because there the file is exactly what was named.
; -----------------------------------------------------------------------------
ld_pkg_start_x:
    mov ax, cx                  ; **NO IMAGE MEANS READ THE FILE** (SPEC.md
    or ax, dx                   ; 21.5): the length is the argument that only
    mov ax, es                  ; exists in the image form, so zero is its
                                ; absence - and SI is already the staged name
                                ; in the kernel's own DS, which is exactly
                                ; ld_run_name's input.
                                ; **`mov` WRITES NO FLAG**, so the ZF the `or`
                                ; above answered rides through this read and
                                ; the branch below is still the image test -
                                ; which is what lets ONE `mov ax, es` serve
                                ; BOTH arms. The by-name arm's first act is to
                                ; test ES for 21.5's "nothing through ES:DI",
                                ; and it is HANDED that read rather than
                                ; making it again (SPEC.md 21.5.3.3)
    jz ld_pkg_byname            ; ...with AX = ES
    or ax, ax
    jz .bad                     ; an image at segment 0 is the interrupt
                                ; vector table, which is the fence against
                                ; HALF the image arguments being set by a
                                ; caller that meant the by-name form
    mov [ld_msrc], di           ; the source, banked: ld_alloc's chain reaches
    mov [ld_msrc+2], ax         ; mem_compact and a package relocation proc,
                                ; and ES is nobody's to promise across that
    mov [ld_fsz], cx            ; the size, in the two words ld_check_hdr
    mov [ld_fsz+2], dx          ; bounds the image against
    push si                     ; the staged name, across the header check
    mov si, di                  ; ES:SI = the image, ld_check_hdr's own shape
    test byte [es:si+LD_H_FLAGS], 4
    jnz .badpop                 ; parts, and no file to read them out of -
                                ; asked BEFORE ld_check_hdr, which allows the
                                ; bit, and true of THIS ARM rather than of the
                                ; slot (SPEC.md 21.5.1)
    call ld_check_hdr           ; ES:SI IS where it reads - the same call the
    pop si                      ; disk path makes against dsk_secbuf in
    jc .fail                    ; LOW_SEG. `pop` writes no flag, so the carry
                                ; it answered rides through

    ; --- step 1b: the launching file's NAME, out of the STAGED copy ---------
    ; It used to be lifted out of the CALLING INSTANCE's segment here, through
    ; inst_caller and a hand-rolled inst_idx - thirty-odd bytes and a special
    ; case for a call from kernel context. The N stub does it (SPEC.md 20.3),
    ; so SI is a kernel offset and this is a plain copy - the one the other two
    ; entries make, shared (see ld_lname_cp above).
    call ld_lname_cp

    call ld_alloc               ; steps 4 and 5: the record and the region
    jc .fail                    ; AL = LD_ENOMEM

    ; --- step 6, without a disk: the file, copied where the read would put it
    ; ld_where answers what the disk path's step 6 asks: offset 0 and the
    ; image for a plain package (ld_check_hdr has just proved image and file
    ; equal, parts being refused above), R = roundup512(image - file) and the
    ; FILE for a compressed one. It used to be [ld_img] to offset 0 whatever
    ; the flags said, and on a packed .O88 - every release package, PKGZ=lz4
    ; (SPEC.md 20.13.5) - that read the UNPACKED length out of a buffer
    ; holding the packed bytes: kern_mega faulted on the copy's limit, and
    ; kern_big far-called a region of LZ4 stream as code (SPEC.md 21.5.1.2).
    ; Then step 6a, ENTERED where the read would have left it: the same
    ; expansion, and the same in-region re-check after it. Here that re-check
    ; guards no swap - the bytes came from memory the caller owns - but it is
    ; the one ld_check_hdr a compressed image owes after its expansion, and
    ; a plain one pays a few hundred cycles for sharing the path.
    ; **EVERY KERNEL WORD IS READ WHILE DS STILL NAMES THE KERNEL**, and the
    ; `mov si` below is the load-bearing one. It used to sit UNDER the
    ; `mov ds`, so it read [ld_msrc] out of the CALLER'S segment - a kernel
    ; .bss offset, in a package's image - and the copy then ran from
    ; caller:<whatever is there> instead of caller:<the image>. It assembles
    ; cleanly, it passes ld_check_hdr (which read the RIGHT bytes, before
    ; this), and what it produces is a region full of something else whose
    ; PKG_DISP is not a dispatcher: step 8's far call lands at CS=0000
    ; IP=0003, in the interrupt vector table (SPEC.md 21.5.2).
    call ld_where               ; BX = where in the region, AX = how many,
    mov di, bx                  ; ES:DI = the region at that offset
    xchg cx, ax                 ; CX = the count (AX is spent)
    mov si, [ld_msrc]           ; ...the source OFFSET, first and through the
                                ; kernel's own DS
    push ds
    mov ds, [ld_msrc+2]         ; ...and only now the source SEGMENT, which is
    cld                         ; the last thing this block may read
    rep movsb
    pop ds
    jmp ld_run_body_x.expand    ; 6a, the re-check, then 7, 8 and 9 - ES is
                                ; the region, which is what all of them want.
                                ; It answers in AL, gives the region back
                                ; itself on a stream that does not decode
                                ; (.ret2) and when the entry proc aborts
.badpop:
    pop si
.bad:
    mov al, LD_EBAD
.fail:
    ret                         ; AL ALONE, and the CF is not this routine's
                                ; answer: ld_start's exits end in cw_gfx_unlock
                                ; and an `or`, so the flag arriving here means
                                ; nothing at all. The far entry below decides
                                ; on the CODE, which every arm sets

; -----------------------------------------------------------------------------
; ...and the answer, which ld_start cannot give: it is the DISK path's body
; too, and that one reports through [ld_status] rather than through a flag.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; ld_pkg_byname - the by-name arm, and the DOCUMENT that may ride with it
; in:  SI -> the staged NUL 8.3 name (EMPTY = the document names the program);
;      ES:DI -> the document's locator, or ES = 0 for none; AX = ES, which
;      ld_pkg_start_x has already read (21.5.3.3)
; out: AL = LD_*, as ld_pkg_start_x's other arm
;
; **ES = 0 IS "I AM PASSING YOU NOTHING THROUGH ES:DI"** (SPEC.md 21.5), which
; is the rule the image arm one branch up already enforces - so ONE sentence
; covers both arms, and a caller meaning the plain form zeroes ES either way.
;
; The locator is 13 NUL name bytes, the directory WORD, the volume BYTE: the
; shape OSAPI_ARG_FILE answers with, in the order it answers it - so a package
; cannot tell this launch from a double-click, which is the point (21.5.3).
;
; **AND THAT SHAPE IS assoc_doc/assoc_dclus/assoc_ddrv's OWN** (21.5.3.3), so
; the copy is ONE assoc_stage of 16 and not a staged name plus two field reads
; by hand. assoc.inc declares the three as a single block for that reason -
; assoc_fnb used to sit in the middle of them.
;
; **BOTH NAMES ARRIVE UPPER CASE AND THIS ARM DOES NOT FOLD** (21.5.3.2): the
; association tables are uppercase-exact because they are built from FAT
; names, and folding here was 44 resident bytes of every machine spent on
; behalf of ONE caller, which is ours. DOS folds in dos_pgname - the
; copy that fills both launch cells, and which was three copies - so it costs
; DOS.O88 nothing it was not already walking; tests/dosopen.py is the gate and
; types three lower- and mixed-case spellings.
;
; **A DOCUMENT TAKES THE ASSOCIATION ROUTE AND NOT ld_run_name's.** That is
; the whole of what it buys: ld_run_name resolves the program in the folder
; the caller stands in, and assoc_locate finds it by the hint cache wherever
; it lives on the volume. `NOTEPAD README.TXT` typed on A:\ is exactly the
; case those differ on - the program is in A:\APPS\.
; -----------------------------------------------------------------------------
ld_pkg_byname:
%ifdef OS88_ASSOC
    or ax, ax                   ; **AX IS ES**, read by ld_pkg_start_x on the
    jz ld_run_name_x            ; way in (21.5.3.3). There is exactly one
                                ; entry to this routine and that jz is it, so
                                ; the register costs nothing to promise.
                                ; No document: today's tail jump, unchanged,
                                ; so nothing that does not ask for this pays
                                ; an instruction for it
    push si                     ; the staged NAME, across the document's copy
    mov si, di
%ifdef OS88_FAT32
    and word [assoc_dcluh], 0   ; a locator's folder is a WORD (19.12.8)
%endif
    mov di, assoc_doc
    mov cx, 16                  ; **THE WHOLE LOCATOR, ONE WALK** (21.5.3.3):
    call assoc_stage            ; name, directory word and volume byte land in
    pop si                      ; the three cells that are already in that
                                ; order. It was a 13-byte stage and then
                                ; `mov ax, [es:si]` / `mov al, [es:si+2]`
                                ; against the two fields SI had been left on
%ifdef OS88_FAT32
    cmp word [assoc_dclus], 0xFFFF  ; ARG_FILE's far folder, which refuses
    je .ebad                    ; wherever it is taken (19.12.8)
%endif

    ; --- THE CACHE IS SEEDED HERE, because no caller's path does it ---------
    ; (SPEC.md 21.5.3.1) assoc_app_of and assoc_find read an IN-RAM table that
    ; the mount HARVEST fills - and every path a program reaches this slot by
    ; is a QUIET mount, which skips the harvest entirely. assoc_locate seeds
    ; the volume that answers, but that runs AFTER the lookup that decides
    ; whether to call it, so the seed has to go in front of both.
    ; Stamped by [asc_vol]: a volume already loaded costs ONE COMPARE.
    call asc_use_x

    cmp byte [si], 0
    je .byext
    call assoc_stem_of          ; a NAME was given: its STEM names the slot,
                                ; space-padded, which is the shape the table
                                ; holds and assoc_app_of compares - and that
                                ; is SPEC.md 54.2's own walk, which this
                                ; routine had written out again, pad loop and
                                ; `.` stop and all. It answers DI =
                                ; assoc_stemb and leaves SI alone
    call assoc_app_di
    jmp short .have
.byext:
    mov si, assoc_doc           ; ...or none was: the double-click's own
    call assoc_slot_of          ; question, asked by a program instead of by
                                ; a mouse - and assoc_ext_of-then-assoc_find
                                ; is a walk assoc.inc owns (SPEC.md 54.2.1),
                                ; written out here for one cycle
.have:
    jc .nodoc
    mov [assoc_dapp], al
    xor ax, ax
    dec ax                      ; ASSOC_PWBANK, out of the zero the compare
    mov [assoc_pwin], ax        ; below wants back (a byte under the
    inc ax                      ; immediate store: kernel size pass 18)
                                ; NO POSTER: assoc_run takes the
                                ; document's home from the locator banked
                                ; above, not from where the machine stands -
                                ; on the POSTED arm below the caller has
                                ; unwound by then, and an \AUTOSTRT walk or
                                ; assoc_back has moved the volume
    inc byte [ui_post]          ; ...and SAY SO (SPEC.md 13.13), which is the
                                ; whole of the POSTED form (SPEC.md 21.5.4):
    cmp [ld_base], ax           ; asked FROM AN ENTRY PROC - a launch is in
    jne .posted                 ; flight, [ld_base] names its region - this
                                ; must not re-enter ld_start under the outer
                                ; launch's state. [assoc_dapp] above IS the
                                ; post: ui_task's .chk_assoc spends it on its
                                ; next pass, and assoc_run_x, seeing it stand
                                ; when the entry proc refuses, says nothing
                                ; and repaints nothing for that refusal. The
                                ; over-set [ui_post] on the called arm costs
                                ; one sweep of the posted flags (13.13)
    COLDCALL assoc_run_x        ; **CALLED, NOT POSTED**: this slot already
                                ; requires the UI task with the gfx lock FREE
                                ; (21.5), which is the context assoc_run
                                ; wants - so there is nothing to defer to.
                                ; FAR, because assoc_run far-returns, being
                                ; ui.inc's own callee - and it preserves
                                ; every register, so AX is still the 0 above
.posted:                        ; AL = 0 = LD_OK on both arms (the `jne` was
    ret                         ; taken off AX = 0): it reported its own
                                ; verdict to the user (ld_say_status) -
                                ; 21.5.3's thinner answer. The `xor al, al`
                                ; that stood here is gone (kernel size pass 18)
.nodoc:
%ifdef OS88_SHORTCUTS
    call lnk_is                 ; ...but a LINK is opened by nothing, being
    jne .ebad                   ; followed (SPEC.md 26.10.3): on to
    mov al, ASSOC_FIND          ; assoc_run, which knows - with the search
    jmp short .have             ; for a program, should it not be ours. The
.ebad:                          ; equal compare cleared CF for .have's `jc`
%endif
    mov al, LD_EBAD             ; the one thing the caller could not know:
    ret                         ; nothing on this machine opens it
%else
    jmp ld_run_name_x           ; kern_small has no associations at all
%endif                          ; (SPEC.md 54.0), so a document is silently
                                ; nothing and the name still runs

ldf_ld_pkg_start:
    ; [ld_pwin] is NOT zeroed here, and that is a cut rather than an omission
    ; (SPEC.md 21.5.2): loader_run_x is its only reader, the PKG_START path
    ; never enters loader_run_x, and every caller of loader_run sets [ld_pwin]
    ; itself before the read (ui.inc and files.inc, at the seam this used to
    ; mirror). A store nothing on either arm reads is dead weight.
    call ld_pkg_start_x         ; AL = LD_* - and no repaint is owed on any
    push ds                     ; answer (SPEC.md 22.17.1)
    pop es                      ; ld_run_body's failure exits leave ES aimed
                                ; at LOW_SEG or a freed region, and nothing
                                ; below may inherit that (ui.inc's note)
    cmp al, 1                   ; every LD_* but LD_OK, ld_start's own
    cmc                         ; LD_EABORT included, is CF = 1 - `cmp`
    mov ah, 0                   ; borrows on 0 alone. AH = 0 writes no flag,
    retf                        ; so LD_OK is AX = 0 (pass 17, -3)

; -----------------------------------------------------------------------------
section .bss

ld_msrc:    resw 2              ; OSAPI_PKG_START's source image, offset then
                                ; segment (SPEC.md 21.5): banked because
                                ; ld_alloc's chain runs mem_compact and a
                                ; package's relocation procs, and no register
                                ; survives that by contract
%ifdef DSK_BIGDIR
ld_pending: resw 1              ; 0 = none, else directory index + 1
                                ; (set by files.inc, consumed by ui.inc).
                                ; A WORD on this build: a listing is sized to
                                ; its folder up to DSK_NENT = 1,024 entries
                                ; (SPEC.md 22.6.4), so index + 1 runs past a
                                ; byte - and at 256 it wrapped to the 0 that
                                ; means "nothing pending"
%else
ld_pending: resb 1              ; 0 = none, else directory index + 1
                                ; (set by files.inc, consumed by ui.inc).
                                ; A BYTE here: kern_small lists DSK_NENT = 32
                                ; entries (SPEC.md 22.6.2), so the stored
                                ; value is 1..32
 %if DSK_NENT > 254
  %error "[ld_pending] is a BYTE holding a directory index + 1, and \
[dsk_nmax] has outgrown it (kernel/dskwin.inc)"
 %endif
%endif
ld_pwin:    resw 1              ; -> the state block of the file-manager
                                ; window that posted it, 0 = none. The index
                                ; above is meaningless anywhere else, and a
                                ; BACKGROUND window's listing is a real one it
                                ; is entitled to act on (SPEC.md 22.1)
ld_status:  resb 1              ; LD_* result of the last loader_run
ld_painted: resb 1              ; 1 = ld_run_body drew the new window (assoc)
                                ; (its wm_show), so loader_run must not.
                                ; ADJACENT TO ld_status ON PURPOSE - step 9
                                ; writes the pair as one word
%if (ld_painted - ld_status) != 1
  %error "ld_status and ld_painted are written as ONE WORD by ld_run_body_x \
step 9 - little-endian, status low"
%endif
ld_said:    resb 1              ; 1 = the aborting entry proc's own toast is
                                ; up and ld_say_status must not talk over it
                                ; (set at .abort, consumed by the next
                                ; ld_say_status - SPEC.md 20.12.4)
ld_clus:    CLURES 1            ; loader_run scratch: the file's first cluster
ld_fsz:     resw 2              ; file size, BYTES, in 32 bits: a package
                                ; that carries parts is bigger than its image
                                ; and may be bigger than a segment (SPEC.md
                                ; 20.12). ld_check_hdr is what bounds it, and
                                ; which test it applies is the flags byte's
                                ; to say
%ifndef KERN_SMALL               ; ...the re-home's three words, none of
                                ; them on kern_small (SPEC.md 20.12.10.7)
ld_rehome:  resw 1              ; OSAPI_PKG_REHOME's answer: the segment the
                                ; program lives at, 0 = no re-home this launch
                                ; (SPEC.md 20.12.10). Cleared by ld_alloc on
                                ; EVERY launch, not by whoever consumed it: an
                                ; entry proc that re-homes and then aborts must
                                ; not hand the next launch its leftovers
ld_rehkp:   resw 1              ; ...and the paragraphs at [ld_rehome] the
                                ; program keeps, the bound and the carve's
                                ; new length at once (SPEC.md 20.12.10.5).
                                ; Read only when [ld_rehome] is set, which
                                ; only the cell writes, so it needs no clear
                                ; of its own
%endif
ld_img:     resw 1              ; header: image size
ld_bss:     resw 1              ; header: bss size
ld_ent:     resw 1              ; header: image-relative entry
ld_need:    resw 1              ; allocated region size (512-multiple)
ld_cfmt:    resb 1              ; SPEC.md 20.13: flags bits 3 and 4 as a number
                                ; in bits 0-1 - 0 plain, 1 LZ4, 3 LZB
                                ; (ld_check_hdr) - and on kern_big bit 3 is
                                ; the header's OS88_F_DESK (LD_CFMT_KEEP), so
                                ; the byte can read 8, 9 or 11: TEST the bits,
                                ; never compare the byte (SPEC.md 21 step 5)
ld_roff:    resw 1              ; where in the region step 6 put the file: 0
                                ; uncompressed, high enough to expand
                                ; downwards from when it is not
ld_lname:   resb 13             ; the launching file's display name, NUL
                                ; terminated (SPEC.md 21 step 1b). Thirteen
                                ; bytes for the whole machine, because step 9
                                ; hands the package a pointer and the package
                                ; is the one that remembers
ld_rec:     resw 1              ; the reserved instance record

section .text
; The package's entry far pointer, DECLARED rather than assembled. Step 8
; used to write both halves on every launch, and both are already known:
; the offset is PKG_DISP for the life of the machine (SPEC.md 20.1), and the
; segment is the region base step 5 has just stored. So ld_base IS the
; segment half - driver.inc:721's drv_fptr/drv_fseg pair is the same idiom
; and this is one step further along it.
;
; .text and not .bss because the offset half has a non-zero resting value
; (SPEC.md 2.5); .text here carries mutable data on purpose, as kernel.asm
; 6345's own comment records for dsk_vtab, vid_w and three others. Both
; sections are KERNEL_SEG, so every reference is byte-identical.
ld_fp:      dw PKG_DISP         ; the offset half - a CONSTANT
ld_base:    dw 0                ; ...and the segment half IS the region base
%if (ld_base - ld_fp) != 2
  %error "ld_base must be the segment half of ld_fp: step 8's `call far \
[es:ld_fp]` reads FOUR bytes and the second word is this one"
%endif

section .cold                   ; far entries (SPEC.md 2.6): the resident
                                ; thunks in kernel.asm far-call these, and
                                ; these near-call the bodies above - so every
                                ; routine here keeps its ordinary near `ret`
ldf_ld_run_name:        call ld_run_name_x
                    retf


; -----------------------------------------------------------------------------
; osapi_pkg_rehome - a door cell: "the program is at DX, not at me"
;                    (SPEC.md 20.12.10)
; in:  DX = the segment the program's image starts at, CX = the paragraphs
;      at DX the program keeps, the carve's tail past them going back to the
;      heap (SPEC.md 20.12.10.5) - the KEEP form, the only one since kernel
;      size pass 19 withdrew the bytes form (AX is no longer read) - ES = the
;      caller's segment (the X stub's)
; out: CF = 0 recorded; CF = 1 refused
; clobbers: flags
;
; IT RECORDS AND RETURNS, and that is the whole body. The loader is still
; executing out of the region this is going to free, so nothing may happen
; until it has returned - ld_start's step 8a is where it happens, one
; instruction after the far call comes back.
;
; THE FENCE IS ONE COMPARE. [ld_base] is the segment of the package being
; launched right now and 0 when none is (SPEC.md 66.6.1), and ES is stamped by
; the X stub from the caller's own DS - so "ES == [ld_base]" is exactly "you
; are the entry proc of the launch in flight", which is the only caller this
; can have. It needs no mem_own: that fence answers for any live package, and
; any OTHER package calling this would be re-homing somebody else's launch.
; -----------------------------------------------------------------------------
%ifndef KERN_SMALL
osapi_pkg_rehome_x:
    push bx
    mov bx, es
    cmp bx, [ld_base]
    jne .no
    cmp word [ld_rehome], 0     ; ...and ONCE. A second call would leak the
    jne .no                     ; region the first one is about to free, the
                                ; arm having only one [ld_base] to free by
    or dx, dx                   ; a segment of 0 is the heap's own "no claim"
    jz .no                      ; and can never be a part's base
%ifdef KERN_MEGA
    call mem_ishidx             ; kern_mega: a pool selector (an OS88_HIGHMEM
    jnc .no                     ; claim) has no code half and no heap record,
%endif                          ; and the re-home runs code at its base
    mov [ld_rehome], dx
    mov [ld_rehkp], cx          ; ...and the keep (SPEC.md 20.12.10.5): step
                                ; 8a reads it only when the word above says so
    CLC_OR_STC .no              ; CF = 0 recorded, or (.no) CF = 1 refused
    pop bx                      ; `pop` writes no flag, so the answer survives
    retf
%else
; No re-homing loader ships on kern_small: the only two callers of the slot -
; DOS.O88 (SPEC.md 18.4.7.4) and Skies ($(SMALLOMIT_GAMES)) - are both off
; the small disks, and no small package hands its identity to one of its parts
; (SPEC.md 20.12.10). So step 8a is not assembled here at all - its test, its
; arm, mem_reown_x and the words they read (SPEC.md 20.12.10.7) - and CF=1 is
; the refusal the body itself gives when it declines. Cell-only, so a bare retf is the whole of
; it (SPEC.md 20.3.2).
osapi_pkg_rehome_x equ mod_gone ; mod.inc's `stc` / `retf`, the same two
                                ; bytes in the same section
%endif

section .text
