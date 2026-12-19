; =============================================================================
; apps/os88parts.inc - THE PARTS STANDARD (SPEC.md 20.12)
;
; A package that needs more than its own 64KB segment, or that wants to carry
; its data rather than trail a sidecar file, embeds this. It is ordinary
; package code, assembled into you, and it owes the kernel nothing: every call
; it makes is a slot that was already published.
;
; THE KERNEL LEARNS THREE THINGS AND NOTHING ELSE (SPEC.md 20.12.1): that a
; *.O88 over 64KB is still a package, that flags bit 2 means the file is
; longer than the image on purpose, and it tells your ENTRY PROC the name of
; the file it came out of. There is no .o88 v6, no kernel-parsed block and no
; API slot. docs/plans/completed/O88-MULTISEG-PLAN.md 1 is why - the kernel-side version of
; this was built to five waves and thrown away at 2,560 resident bytes.
;
; --- what you write ----------------------------------------------------------
;
;     OS88_HEADER 'MYAPP', my_entry, OS88_F_PARTS
;     %include "os88parts.inc"
;
;     OS88_PARTS_BEGIN 4
;       OS88_PART OP_SEG                 ; 0  code you far-call
;       OS88_PART OP_ASSET               ; 1  data you read
;       OS88_PART OP_ASSET, OP_ZERO, 8   ; 2  8KB of scratch, NO DISK AT ALL
;       OS88_PART OP_ASSET, OP_ZERO | OP_OPT, 600
;     OS88_PARTS_END                     ; 3  ...and 600KB it can do without
;
;     my_entry:
;         call op_load                   ; SI is the kernel's; call this FIRST
;         jc .refused                    ; a toast has already said why
;         mov al, 1
;         call op_seg                    ; AX = part 1's segment
;
;     ...and the bss, which is an equ chain in this SDK: OUR words come first,
;     yours follow them, and OS88_BSS is told the sum.
;
;         my_thing  equ os88_image_end + OP_BSS
;         MY_BSS    equ 40
;         OS88_BSS OP_BSS + MY_BSS
;
; --- the three rules ---------------------------------------------------------
;
; 1. CALL op_load FROM THE ENTRY PROC, FIRST. SI arrives holding an offset
;    into the KERNEL's segment, at a 13-byte name buffer the loader reuses on
;    the next launch (SPEC.md 20.2). op_load copies it before anything else,
;    and nothing later can recover it.
;
;    ...AND BANK ES ACROSS IT IF YOU GO ON TO CALL OSAPI_ARG_FILE. ES arrives
;    holding KERNEL_SEG and that slot answers with an SI into THAT segment
;    WITHOUT reloading it - it is documented as read through the ES a package
;    proc was entered with (SPEC.md 54.5). Every OSAPI slot preserves ES, so
;    an entry proc may rely on it across wm_create and about_set; op_load is
;    package code and its clobber list says ES. So `push es` / `call op_load`
;    / `pop es`, or load KERNEL_SEG yourself the way apps/cc/os88thunk.asm
;    does. It is worth stating because the failure is silent and lands four
;    routines away: the name copy reads the document's 13 bytes out of a
;    PART's segment, and what surfaces is the file refusing to be read.
;
; 2. SEGMENT 0 OWNS THE IDENTITY (SPEC.md 20.12.5, binding). Your entry proc,
;    every window, every callback and your worker task live in the PRIMARY
;    segment. A part may not call the kernel's ES-fenced slots -
;    OSAPI_MEM_CLAIM and its relatives, OSAPI_MEM_FREE, OSAPI_TASK_SPAWN,
;    OSAPI_FSX_ENTER - because ES is stamped from the caller's DS and the
;    kernel reads it as WHO IS ASKING. The primary claims and passes a
;    segment down.
;
; 3. UI TASK ONLY. op_load reads a disk and claims memory, and SPEC.md 20.6
;    rule 7 forbids a worker both. The entry proc and every window callback
;    qualify; your worker does not.
;
; --- and a refusal inside an fsx bracket says nothing, if you say so ----------
;
; `%define OP_SAYGATE my_byte` before this include: op_say (the carve's and
; op_fetch's refusals) asks [my_byte] first and, nonzero, refuses with CF = 1
; and NO toast - for a package that fetches inside an fsx bracket after its
; mode set, where a toast would draw into its framebuffer (SPEC.md 53.7;
; BONANZA's game loop, bounce-bonanza's 142.19.5). Without the define nothing changes.

; --- and the claims may MOVE, if you say so (SPEC.md 20.12.12) --------------
;
; The carve and every fetched lazy part are born pinned, like every claim. A
; package that `%define OP_ONMOVE my_hook` before this include gets op_movable
; and op_pin (AL = a fetched lazy part, or OP_CARVE): the standard's proc puts
; [op_base] or the row right, then jumps to my_hook (BX = was, DX = now), whose
; job is to ask op_seg again for every segment it banked. Without the define
; nothing below changes by a byte.

; --- and the SMALL lazy parts may share ONE claim (SPEC.md 20.12.16) -------
;
; `%define OP_WANT_ARENA` before this include, and OP_ARENA on a lazy row:
; op_fetch reads the part into the ARENA's top (grown with MEMP_REGROW) and
; op_drop gives its room back, so a package's small parts cost it one claim
; however many there are. op_areserve AX grows it ahead of a batch (AX = 0
; fits it to its parts); OP_WANT_ARQUERY adds op_arquery. A fetch that grows
; the arena may MOVE it: re-read every segment you copied from op_seg after
; the batch. Without an OP_ARENA row nothing below changes by a byte.
;
; --- what it costs -----------------------------------------------------------
;
; ONE claim for every part that shares the carve, because MEM_OWNER_MAX is 8
; claims per owner word (SPEC.md 50) and a package's own claims carry its
; segment. And one OSAPI_FILE_READ_AT per 32KB of it, not one per part - each
; int 13h is ~400 ms on the target machine (PERFORMANCE.md), so what is
; counted is calls.
;
; Everything the kernel-side loader would have done it does here instead, and
; it does it AFTER the kernel has already read your image - so the size
; question is answered with NO DISK READ AT ALL and a refusal is instant.
; =============================================================================

; OS88_F_PARTS lives in os88api.inc, beside the other header flags, because
; OS88_HEADER needs it and OS88_HEADER comes before this include.

; WHERE THE STANDARD'S BSS LIVES - see the chain at the foot of this file.
; An assembly package leaves this alone; apps/cc/crt0.asm defines it before
; including, because a C package's bss is a real section rather than the bytes
; past its image.
%ifndef OP_BSS_AT
    %define OP_BSS_AT os88_image_end
%endif

OP_SEG        equ 0             ; kind: code and/or data you far-call
OP_ASSET      equ 1             ; kind: data you reach through a segment

OP_XMS        equ 1             ; flags (SPEC.md 20.12.4) - later waves
OP_ZERO       equ 2
OP_OPT        equ 4
OP_LAZY       equ 8
OP_COMP       equ 16            ; ...and the part is COMPRESSED on the disk
                                ; (SPEC.md 20.12.7). `len` below stays the
                                ; UNPACKED byte count - it is what sizes the
                                ; claim, so a refusal still costs no disk -
                                ; and `zkb`, which the macro already forbids
                                ; on a file-backed row, carries the packed one
OP_ZFILL      equ 64            ; ...and on an EAGER OP_COMP row, the part is
                                ; stored as TWO streams with a head saying
                                ; where each lands, and op_unpack ZEROES every
                                ; byte of `len` they do not write (SPEC.md
                                ; 20.12.7.5). os88pkg.py cuts them round the
                                ; longest run of zeros and the trailing ones,
                                ; so a bss or a reserved hole costs neither
                                ; the disk nor a decoder writing it out
OP_BIG        equ 128           ; ...and the row's lengths are 20 BITS, their
                                ; high bits in its `kind` byte (SPEC.md
                                ; 20.12.15): bits 4-7 `len`'s 16-19, bits 1-3
                                ; the packed length's 16-18. A table with no
                                ; such row assembles to the byte it did
OP_KIND       equ 1             ; ...so `kind` is BIT 0 of its byte
OP_BIGMAX     equ 983040        ; an OP_BIG row's `len` at most (OP_SECMAX
                                ; sectors); its packed length under 512KB
OP_ARENA      equ 64            ; ...and on an OP_LAZY row - THE SAME BIT as
                                ; OP_ZFILL, which is an EAGER row's, so the
                                ; row's OP_LAZY says which it means (SPEC.md
                                ; 20.12.16: bit 7 is OP_BIG's) - the standard
                                ; fetches, the part goes into the package's
                                ; ONE ARENA claim at its top rather than a
                                ; claim of its own, and op_drop gives its room
                                ; back (SPEC.md 20.12.16). Opted into with
                                ; `%define OP_WANT_ARENA` before this include,
                                ; whose bss the arena's words are; a table
                                ; with no such row assembles none of it
%ifndef OP_ARQUANT
 %define OP_ARQUANT 64          ; the arena GROWS in steps of this many
%endif                          ; paragraphs (1KB) - a power of two - unless
                                ; the package reserved ahead (op_areserve)
OP_MARGIN     equ 0             ; what a compressed run needs ABOVE its
                                ; unpacked bytes: NOTHING, since every stream
                                ; ends in a raw tail (SPEC.md 20.13.7) - the
                                ; name is kept because the arithmetic below
                                ; is written in terms of it and reads better
                                ; with the term in than with it silently gone

OP_ROW        equ 8             ; db kind, db flags, dw off (16-byte units),
OP_R_KIND     equ 0             ; dw len, dw zkb - off and len are os88pkg.py's
OP_R_FLAG     equ 1             ; and zkb is yours
OP_R_OFF      equ 2
OP_R_LEN      equ 4
OP_R_ZKB      equ 6             ; FOUR MEANINGS, one per flag combination, and
                                ; the flags are what say which: KB of
                                ; zero-filled scratch on an OP_ZERO row, the
                                ; PACKED length on an eager OP_COMP one, the
                                ; SEGMENT a fetched OP_LAZY part sits at - and
                                ; on an OP_COMP|OP_LAZY row the packed length
                                ; BEFORE the fetch and the segment after
                                ; (SPEC.md 20.12.7.4)
OP_SELF       equ 256           ; **AN ASSEMBLER-ONLY FLAG, never in the file**
                                ; - it is above the byte, and OS88_PART writes
                                ; the row's flags masked to eight bits. On an
                                ; OP_LAZY row it says THE PACKAGE READS THIS
                                ; PART ITSELF (OSAPI_FILE_READ_AT off op_row's
                                ; `off`), so the standard carries no op_fetch,
                                ; op_drop, op_lazyok or op_lazyp for it - a
                                ; table whose every lazy row says so assembles
                                ; none of them (SPEC.md 20.12.9.1). Clear Skies'
                                ; loader is the shape: its streams part is only
                                ; an OFFSET handed to the program
OP_FETCHED    equ 32            ; **A RUNTIME FLAG, never in the file** - set by
                                ; op_fetch and cleared by op_drop, and it is
                                ; what "is this part here?" asks. It used to be
                                ; `zkb != 0`, which was sound while zkb could
                                ; only ever be a banked segment; on an
                                ; OP_COMP|OP_LAZY row (SPEC.md 20.12.7.4) zkb
                                ; STARTS as the packed length, so a part that
                                ; had never been fetched read as already here
                                ; and op_fetch returned CF=0 having done
                                ; nothing. os88pkg.py refuses the bit in a
                                ; file, so a row always begins clear
OP_SPENT      equ 0xFFFF        ; ...and what op_drop leaves in a dropped
                                ; OP_COMP|OP_LAZY row whose shadow word is 0
                                ; (SPEC.md 20.12.7.4.1 - it never is once
                                ; op_fetch has banked one), because the packed
                                ; length it would need to be read again is the
                                ; word the segment was banked in. 0 would mean
                                ; `not fetched` and a second op_fetch would
                                ; read a stream of ZERO bytes and answer CF=0
                                ; over a claim of rubble; this makes it refuse
                                ; and say so. It is safe as a sentinel because
                                ; it is not a segment any claim can have -
                                ; 0xFFFF:0000 is 16 bytes below the 1MB wrap
                                ; - or the PACKED byte count on an OP_COMP row,
                                ; or a fetched OP_LAZY row's segment. One word,
                                ; three meanings, and no two of them can be on
                                ; the same row: the macro below refuses every
                                ; pairing (SPEC.md 20.12.7)
OP_T_ROWS     equ 10            ; the rows start past the magic and the count
OP_T_FMT      equ 9             ; ...and the byte before them is the FORMAT the
                                ; OP_COMP rows use: 0 = LZ4, 1 = LZB, and
                                ; meaningless with no such row. It is the
                                ; table's own reserved byte, which os88pkg.py
                                ; validated as zero and now writes - the
                                ; package's own scope, so it needs nothing of
                                ; the header's and nothing of the kernel's

OP_SECMAX     equ 1920          ; the carve's ceiling in sectors, packed AND
                                ; unpacked (SPEC.md 20.12.11): op_cap counts
                                ; PARAGRAPHS in a word, and 1,920 sectors plus
                                ; a 32KB cluster of slack is 65,503 of them.
                                ; Mirrored by os88pkg.py (t_lzfmt checks)

; --- THE GRANULE a part's `off` counts in (SPEC.md 20.12.2, 20.12.2.1) ------
; A 16-byte PARAGRAPH. It was a 512-byte sector until docs/plans/completed/
; PART-PACKING-PLAN.md, which is up to 511 bytes of 0xE5 a part on the disk;
; the head slack a cluster-aligned read leaves is a multiple of 16 either way,
; which is all a segment adjustment needs, so every address the standard
; hands out is still a segment with offset 0. The TABLE says so by its magic,
; 'O88PARTP' ('O88PARTS' was the 512 table), so os88pkg.py lays it out to
; match and a tool that knows only the old magic refuses rather than misread.
;
; A PACKAGE THAT READS A PART FOR ITSELF converts `off` with these and never
; with a literal shift - tests/unit/t_partoff.py fails the build on one - and
; starts its read at the sector (or cluster) AT OR BELOW off x 16, stepping
; over the head slack: a part is no longer on a sector (op_self's arithmetic)
OP_GSH        equ 4             ; granule = 1 << OP_GSH bytes = a paragraph
OP_GRAN       equ 1 << OP_GSH
OP_RUNMAX     equ OP_SECMAX << (9 - OP_GSH) ; the carve's ceiling, in granules
OP_CHUNK      equ 32768         ; bytes a read moves at a time: a multiple of
                                ; EVERY legal cluster size (512 bytes to 32KB,
                                ; a power of two capped at 64 sectors by BPB
                                ; rule 4) and safely inside one segment's 64KB

; -----------------------------------------------------------------------------
; OS88_PARTS_BEGIN / OS88_PART kind [, flags] / OS88_PARTS_END
;
; The table is YOUR DATA, in your image, at a label you place. os88pkg.py finds
; it by the magic below rather than at a derived offset, so it does not care
; where you put it and there is no interaction with the icon or the
; association block. `off` and `len` are laid out as zeros and filled in by the
; packer: the assembler cannot know a separately assembled module's length.
;
; IT IS IN THE IMAGE AND THAT IS THE DESIGN (SPEC.md 20.12.3). The kernel has
; already read it by the time your entry proc runs, so sizing costs no disk;
; and it is not hostile input, because it did not come off a disk on its own.
; -----------------------------------------------------------------------------
; --- WHAT THIS TABLE ASKS FOR, derived from the rows (SPEC.md 20.12.9) -------
; Five features, five flags, and a package states none of them: OS88_PART sets
; the one its own row implies, so the code that follows the table takes only
; what the table asked for. A SECOND place to declare it would be a second
; place to get it wrong - the failure this project has met often enough to
; have a gate for (tests/unit/t_mirror.py) - and there is no wording under
; which "I use compression" is truer than the OP_COMP already on the row.
%assign OP_HAS_XMS  0
%assign OP_HAS_ZERO 0
%assign OP_HAS_OPT  0
%assign OP_HAS_LAZY 0
%assign OP_HAS_COMP 0
%assign OP_HAS_ZLAZY 0              ; ...and a sixth, derived like them: a row
                                    ; that is BOTH, which is what earns the
                                    ; shadow words below (SPEC.md 20.12.7.4.1)
%assign OP_HAS_PLAZY 0              ; ...a PLAIN lazy row op_fetch reads, which
                                    ; is what earns its move-down (SPEC.md
                                    ; 20.12.7.4.4) - ZLAZY's other half
%assign OP_HAS_BIG 0                ; ...an OP_BIG row, which is what earns the
                                    ; 32-bit arms (SPEC.md 20.12.15) - and
                                    ; OP_WANT_BIG forces them, for OS88_REHOME
%assign OP_REHOME_NARROW 0          ; ...and OS88_REHOME expanded WITHOUT them
%assign OP_HAS_ZFILL 0              ; ...an OP_ZFILL row, which is what earns
                                    ; op_unpack its zero fill (20.12.7.5)
%assign OP_HAS_ARENA 0              ; ...an OP_ARENA row, which is what earns
                                    ; op_areserve, op_arquery and the arena's
                                    ; arms of op_fetch and op_drop (20.12.16)
%assign OP_HAS_CARVE 0              ; ...and a row that is NOT lazy, which is
                                    ; what earns op_size, op_claim, op_unpack
                                    ; and op_load's whole body: a table of
                                    ; nothing but lazy rows has no carve, so
                                    ; op_load is the name copy (SPEC.md 20.12.9)
%assign OP_HAS_FETCH 0              ; ...and either of them: a lazy row the
                                    ; STANDARD fetches rather than one marked
                                    ; OP_SELF, which is what earns op_fetch,
                                    ; op_drop, op_lazyok and op_lazyp (SPEC.md
                                    ; 20.12.9.1). OP_HAS_LAZY still says there
                                    ; is a lazy row at all, which op_size steps
                                    ; over and op_seg answers 0 for

%macro OS88_PARTS_BEGIN 1
    %assign OS88_PART_N 0
    %assign OS88_PART_WANT %1
    %if (%1) < 1
        %error "OS88_PARTS_BEGIN with no parts in it - drop the block and the flag"
    %endif
op_table:
    db 'O88PARTP'               ; `off` in PARAGRAPHS (SPEC.md 20.12.2.1)
op_t_n:
    db %1                       ; the count, and THREE things check it: this
                                ; macro's brackets count the rows, os88pkg.py
                                ; counts the --part arguments against the
                                ; filed ones, and op_size walks exactly this
                                ; many
    db 0                        ; reserved
%endmacro

%macro OS88_PART 1-3 0, 0
    %if ((%2) & OP_XMS) && ((%1) != OP_ASSET)
        %error "OP_XMS on a SEGMENT: code has to be addressable and extended memory is not"
    %endif
    %if ((%2) & OP_ZERO) && ((%3) < 1)
        %error "OP_ZERO with no KB: a scratch part of nothing is not a part"
    %endif
    %if ((%2) & OP_ZERO) && ((%3) >= 1024)
        %error "OP_ZERO of 1,024 KB or more: op_size totals the carve in PARAGRAPHS, a word of which is 1MB, and no conventional heap holds that much anyway"
    %endif
    %if !((%2) & OP_ZERO) && ((%3) != 0)
        %error "a KB on a FILE-BACKED part: the carve is contiguous, so a part that wants scratch beside it declares a second, OP_ZERO part"
    %endif
    %if ((%2) & OP_OPT) && !((%2) & OP_ZERO)
        %error "OP_OPT on a file-backed part: it sits inside the carved run, and dropping it would split the one read the carve exists to be"
    %endif
    %if ((%2) & OP_LAZY) && ((%2) & OP_ZERO)
        %error "OP_LAZY on a scratch part: a scratch part earns its declaration by being SIZED before a sector is read, and a lazy part is outside that sizing - so it is OSAPI_MEM_CLAIM with extra steps, and its zkb word is where a fetched part banks its segment"
    %endif
    %if ((%2) & OP_LAZY) && ((%2) & OP_OPT)
        %error "OP_LAZY with OP_OPT: lazy already means you may not get it - op_fetch refuses and op_lazyok answers in advance"
    %endif
    %if ((%2) & OP_LAZY) && ((%2) & OP_XMS)
        %error "OP_LAZY with OP_XMS: the parts above 1MB are ONE block claimed and filled at load, so a lazy member would force that block to be claimed anyway"
    %endif
    %if ((%2) & OP_COMP) && ((%2) & OP_ZERO)
        %error "OP_COMP on a scratch part: there are no file bytes to compress, and zkb is the KB it asks for"
    %endif
    ; OP_COMP with OP_LAZY IS THE COMMON CASE AND WAS REFUSED (SPEC.md
    ; 20.12.7.4). The refusal that stood here was right about the mechanism -
    ; one zkb word, two meanings - and wrong about which way to resolve it:
    ; EVERY lazy row in this tree is a compressed stream, and each one had
    ; grown a packer and an expander of its own outside the standard. The
    ; word is shared in TIME instead: zkb is the PACKED LENGTH until the part
    ; is fetched and the SEGMENT afterwards, which is the order op_fetch
    ; reads them in.
    %if ((%2) & OP_SELF) && !((%2) & OP_LAZY)
        %error "OP_SELF on an eager part: only a LAZY part is outside the carve, so only a lazy part is one the package could read for itself"
    %endif
    %if ((%2) & OP_COMP) && ((%2) & OP_XMS)
        %error "OP_COMP with OP_XMS: the span above 1MB is staged through a transient conventional buffer a chunk at a time, and a stream cannot be expanded a chunk at a time - the parts up there are stored plain"
    %endif
    ; BIT 6 IS TWO FLAGS, told apart by OP_LAZY (SPEC.md 20.12.16): OP_ZFILL
    ; on an eager row, OP_ARENA on a lazy one - each is meaningless on the
    ; other kind, which is what made the bit free to share when OP_BIG took
    ; bit 7, the byte's last
    %if ((%2) & OP_ZFILL) && !((%2) & OP_LAZY) && !((%2) & OP_COMP)
        %error "OP_ZFILL off an EAGER OP_COMP row: it is op_unpack's, and op_unpack expands the carve - a plain row has no stream to stop short (on a LAZY row the bit is OP_ARENA)"
    %endif
    %if ((%2) & OP_ARENA) && ((%2) & OP_LAZY) && ((%2) & OP_SELF)
        %error "OP_ARENA on an OP_SELF row: the arena holds what op_fetch reads, and the package reads that part itself"
    %endif
    %if ((%2) & OP_ARENA) && ((%2) & OP_LAZY)
      %ifndef OP_WANT_ARENA
        %error "OP_ARENA with no OP_WANT_ARENA defined before os88parts.inc: the arena's words are that define's bss (SPEC.md 20.12.16)"
      %endif
        %assign OP_HAS_ARENA 1
    %endif
    %if ((%2) & OP_BIG) && ((%2) & (OP_ZERO | OP_XMS | OP_ZFILL))
        %error "OP_BIG with OP_ZERO, OP_XMS, OP_ZFILL or OP_ARENA: a scratch row's zkb is KB, the XMS climb counts a word of bytes, OP_ZFILL's head is four words and an arena slot is a word of paragraphs and reads `kind` whole (SPEC.md 20.12.15, 20.12.16)"
    %endif
    %if ((%2) & OP_BIG)
        %assign OP_HAS_BIG 1
    %endif
    %if ((%2) & OP_ZFILL) && !((%2) & OP_LAZY)
        %assign OP_HAS_ZFILL 1
    %endif
    %if ((%2) & OP_XMS)
        %assign OP_HAS_XMS 1
    %endif
    %if ((%2) & OP_ZERO)
        %assign OP_HAS_ZERO 1
    %endif
    %if ((%2) & OP_OPT)
        %assign OP_HAS_OPT 1
    %endif
    %if ((%2) & OP_LAZY)
        %assign OP_HAS_LAZY 1
    %endif
    %if ((%2) & OP_COMP)
        %assign OP_HAS_COMP 1
    %endif
    %if !((%2) & OP_LAZY)
        %assign OP_HAS_CARVE 1
    %endif
    %if ((%2) & OP_LAZY) && !((%2) & OP_SELF)
        %assign OP_HAS_FETCH 1
        %if ((%2) & OP_COMP)
            %assign OP_HAS_ZLAZY 1
        %else
            %assign OP_HAS_PLAZY 1
        %endif
    %endif
    db %1                       ; +0 kind
    db (%2) & 0xFF              ; +1 flags - OP_SELF is above the byte
    dw 0                        ; +2 off, in OP_GRAN units - the packer's
    dw 0                        ; +4 len, in bytes           - the packer's
    dw %3                       ; +6 zkb, in KB              - yours
    %assign OS88_PART_N OS88_PART_N + 1
%endmacro

; The table's own closing checks, WITHOUT the code - which the C SDK needs
; separately, because its table is in `.data` and its code must be in `.text`.
; An assembly package uses OS88_PARTS_END and never sees this.
%macro OS88_PARTS_END_TABLE 0
    %if OS88_PART_N < 1
        %error "OS88_PARTS_BEGIN with no parts between the brackets - drop the block and the flag"
    %endif
    %if OS88_PART_N != OS88_PART_WANT
        %error "OS88_PARTS_BEGIN was told a count that is not the number of parts between the brackets"
    %endif
    %if ($ - op_table) != OP_T_ROWS + OP_ROW * OS88_PART_N
        %error "the part table is 10 bytes plus 8 per part - write nothing else between the brackets"
    %endif
    ; THE SHADOW (SPEC.md 20.12.7.4.1): a word a row, after the rows and so
    ; outside what os88pkg.py walks, for a table with an OP_COMP|OP_LAZY row
    ; ONLY - every other package assembles to the byte it did. op_fetch copies
    ; a compressed lazy row's PACKED length here before the segment overwrites
    ; it in zkb, and op_drop puts it back, so a dropped compressed part can be
    ; fetched again. It is the package's own data, in its own segment (a C
    ; package's `.data`, where this macro is expanded), so it needs no format
    ; change and no kernel byte.
    %ifdef OP_WANT_BIG
        %assign OP_HAS_BIG 1
    %endif
    %if OP_HAS_BIG && OP_REHOME_NARROW
        %error "OS88_REHOME was expanded before an OP_BIG row without OP_WANT_BIG: its keep reads `len` as a word. %define OP_WANT_BIG before os88parts.inc (SPEC.md 20.12.15)"
    %endif
    %if OP_HAS_ZLAZY
op_zshadow:
        times OS88_PART_N dw 0
    %endif
%endmacro

%macro OS88_PARTS_END 0
    OS88_PARTS_END_TABLE
    OS88_PARTS_CODE
%endmacro

; -----------------------------------------------------------------------------
; OS88_PARTS_CODE - the standard's code, gated on what YOUR TABLE asked for
;
; OS88_PARTS_END calls this for you, so an assembly package writes nothing it
; did not write before. It is a macro of its own because the C SDK has to put
; the table in `.data` and the code in `.text` (apps/cc/crt0.asm), so the two
; halves of `END` have to be separable there.
;
; IT MUST COME AFTER THE TABLE, and that is the point of the arrangement: the
; OP_HAS_* flags are derived from the rows, so code emitted at the `%include`
; - which is where it used to be - cannot be gated on them.
; -----------------------------------------------------------------------------
%macro OS88_PARTS_CODE 0
%include "os88partsbody.inc"
%endmacro

; -----------------------------------------------------------------------------
; OS88_REHOME - hand program part AL to the kernel, KEEPING the carve only
;               to the end of its last part (SPEC.md 20.12.10.5)
; in:  AL = the program part's INDEX, its handoff already written into the
;      head of its bss (SPEC.md 20.12.10.2)
; out: OSAPI_PKG_REHOME's CF: 0 recorded, 1 refused
; clobbers: AX, BX, CX, DX, SI, DI, flags
;
; It is OSAPI_PKG_REHOME's KEEP form with the figure worked out from the
; table, so a loader states it without knowing it: the walk visits every row
; the CARVE holds - not a lazy one, which is a claim of its own, and not a
; refused optional or one above 1MB, both of which op_seg answers 0 for - and
; keeps up to whichever of them ENDS highest. That is the program alone for
; a carve whose only other rows are lazy (DOS.O88, Clear Skies), part 1 for
; Word, the asset for tests/rehome and the scratch for Pixelstein, and what
; it returns to the heap is the read's margin past it - R's extra sector and
; the run rounded to clusters (and the claim rounded to a KB, until the carve
; was claimed through OSAPI_MEM_P) - which nothing ever reads. A loader that has put something of its OWN past its parts (no
; loader in the tree does) cannot use this and writes the call itself.
;
; AN INDEX AND NOT A SEGMENT, and the walk in PARAGRAPHS INTO THE CARVE
; (op_seg's OP_SUBV_RAW), because under kern_mega's protected mode op_seg
; answers a selector and the ends below are a sum and a compare on the
; layout (KERN-MEGA-MEMORY-PLAN MC7). DX, the program's own answer, is asked
; for last, and the kernel takes a selector there as the paragraph under it.
;
; A MACRO AND NOT A ROUTINE IN os88partsbody.inc, because only a re-homing
; loader wants it and the body's gates are derived from the table - which is
; written AFTER the entry proc that expands this, so a gate here could not
; read it. Expanded once, in a loader whose image is freed the instant the
; kernel acts on the call, so its bytes are the file's and never the
; session's. The scratch arm is assembled whatever the table says, and never
; taken without an OP_ZERO row: a filed row's offset is never 0.
; -----------------------------------------------------------------------------
%macro OS88_REHOME 0
    push ax                     ; the program's index, for DX at the end
    mov byte [op_subv], OP_SUBV_RAW
    call op_seg                 ; AX = its paragraphs into the carve, + 1
    mov bx, ax                  ; BX = the highest END so far: the program's
    push ax                     ; START, banked for the figure
    xor di, di                  ; DI = the row
%%row:
    mov ax, di
    cmp al, [op_t_n]
    jae %%done
    call op_row                 ; SI -> the row, AX kept
    test byte [si+OP_R_FLAG], OP_LAZY
    jnz %%next                  ; a claim of its own, wherever it landed
    call op_seg                 ; AX = where the carve put it, + 1; 0 = nowhere
    or ax, ax
    jz %%next
    xchg ax, dx                 ; DX = that start
%ifdef OP_WANT_BIG                 ; a 20-bit `len` (SPEC.md 20.12.15)
    mov ax, [si+OP_R_ZKB]       ; a SCRATCH part is zkb KB long...
    mov cl, 6
    shl ax, cl
    cmp word [si+OP_R_OFF], 0
    je %%bsum
    push dx
    call op_lenx                ; ...and a filed one `len` bytes, 20 bits
    call op_gr                  ; AX = its paragraphs
    pop dx
%%bsum:
%else
  %if OP_HAS_BIG
    %error "OS88_REHOME after an OP_BIG row needs %define OP_WANT_BIG before os88parts.inc (SPEC.md 20.12.15)"
  %endif
  %assign OP_REHOME_NARROW 1
    mov ax, [si+OP_R_ZKB]       ; a SCRATCH part is zkb KB long...
    mov cl, 6
    cmp word [si+OP_R_OFF], 0
    je %%kb
    mov ax, [si+OP_R_LEN]       ; ...and a filed one is len bytes UNPACKED,
    add ax, 15                  ; which is how op_unpack laid it down. A part
    mov cl, 4                   ; is at most OP_PARTMAX, so this cannot carry
    shr ax, cl
    db 0x3D                     ; `cmp ax, imm16` swallows the two-byte shl
%%kb:                           ; below: a byte rather than a jump round it,
    shl ax, cl                  ; and it writes no register - CLC_OR_STC's
                                ; trick, one operand byte wider
%endif
    add ax, dx                  ; AX = the paragraph this part ENDS at
    cmp ax, bx
    jbe %%next
    xchg ax, bx
%%next:
    inc di
    jmp short %%row
%%done:
    mov byte [op_subv], 0
    pop cx
    neg cx
    add cx, bx                  ; CX = the paragraphs at the program to keep
    pop ax
    call op_seg
    xchg ax, dx                 ; DX = the program: a segment, or a selector
    call OSAPI_PKG_REHOME
%endmacro

; --- our bss, and YOURS FOLLOWS IT ------------------------------------------
; This SDK's bss is an equ chain off os88_image_end (SPEC.md 20.5), so the
; standard takes the first OP_BSS bytes of it and a package bases its own at
; os88_image_end + OP_BSS. OS88_BSS is told the sum.
;
; OP_BSS_AT IS WHERE THAT CHAIN STARTS, and it is a %define so that a C
; PACKAGE can move it (SPEC.md 73.2). An assembly package's bss really is the
; bytes past its image, so os88_image_end is the base and this is invisible.
; A C package has no such label: SmallerC emits four sections and the loader
; zeroes a real `.bss` between cc_bss_beg and cc_bss_end, so apps/cc/crt0.asm
; reserves OP_BSS bytes IN THAT SECTION and points this at them. One symbol
; moves and the whole chain follows, which is the only reason the standard
; needed no second version for C.
op_name     equ OP_BSS_AT + 0       ; the file we came out of, NUL-term
op_first    equ OP_BSS_AT + 13      ; the carved run's first GRANULE (16 B)
op_secs     equ OP_BSS_AT + 15      ; ...its length in granules, 0 = none
op_np       equ OP_BSS_AT + 17      ; ...the total GRANTED, in PARAGRAPHS:
                                    ; the run plus whichever scratch the
                                    ; machine allowed (SPEC.md 50.3.7). It was
                                    ; op_kb, in KB, and the rename is so that a
                                    ; package reading the old word fails to
                                    ; assemble rather than reading a figure 64
                                    ; times what it expects
op_bendh    equ OP_BSS_AT + 19      ; op_bend's HIGH word. It was op_bytes,
                                    ; the run in a word of bytes, which is
                                    ; what held the carve under 64KB; the
                                    ; read counts paragraphs now (SPEC.md
                                    ; 20.12.11) and the slot is reused so
                                    ; that no offset below moves
op_clb      equ OP_BSS_AT + 21      ; this volume's bytes per cluster
op_off      equ OP_BSS_AT + 23      ; the cluster-aligned read offset (32)
op_slack    equ OP_BSS_AT + 27      ; ...how far the run is past it
op_cap      equ OP_BSS_AT + 29      ; the capacity that read asks for, in
                                    ; PARAGRAPHS (SPEC.md 20.12.11)
op_base     equ OP_BSS_AT + 31      ; the claim it lands in
op_reqp     equ OP_BSS_AT + 33      ; the run plus the REQUIRED scratch...
op_allp     equ OP_BSS_AT + 35      ; ...and plus the optional too
op_runp     equ OP_BSS_AT + 37      ; ...and from the base to the scratch
                                    ; area: all three in PARAGRAPHS, each
                                    ; renamed from its _kb for op_np's reason
op_optok    equ OP_BSS_AT + 39      ; byte: were the optional parts
                                         ; granted? A package that greys a row
                                         ; reads this rather than testing
                                         ; op_seg against zero, because zero
                                         ; is also what a table it mis-declared
                                         ; would answer (SPEC.md 47)
op_xmson    equ OP_BSS_AT + 40      ; byte: is there a store to put the
                                         ; OP_XMS parts in? Asked ONCE, before
                                         ; the sizing, because the answer moves
                                         ; those parts between two totals
op_xoff     equ OP_BSS_AT + 41      ; the XMS span's first granule...
op_xsecs    equ OP_BSS_AT + 43      ; ...its length in granules...
op_xmskb    equ OP_BSS_AT + 45      ; ...and the KB it wants up there - KB
                                    ; still, as OSAPI_XMEM_ALLOC counts
op_xlin     equ OP_BSS_AT + 47      ; the one block it all landed in (32)
op_xcur     equ OP_BSS_AT + 51      ; ...and where the climb is up to (32),
                                         ; which is a SECOND word and not a
                                         ; walked op_xlin: the first version
                                         ; walked the base and put it back by
                                         ; subtracting the BLOCK's size, while
                                         ; what the cursor advanced by is the
                                         ; SPAN's - so every part came out
                                         ; (block - span) low and op_xload's own
                                         ; failure path freed an address that
                                         ; was never claimed
op_xslack   equ OP_BSS_AT + 55      ; op_xload's own head slack...
op_xrd      equ OP_BSS_AT + 57      ; ...its cluster-aligned read cursor (32)
op_xleft    equ OP_BSS_AT + 61      ; ...bytes of the span still to copy up
op_xneed    equ OP_BSS_AT + 63      ; ...what the read has to cover in all
op_xcap     equ OP_BSS_AT + 65      ; ...one bufferful of it
op_xstg     equ OP_BSS_AT + 67      ; ...and the transient claim it uses
op_want     equ OP_BSS_AT + 69      ; bytes of the run that MUST still arrive,
                                    ; 32 BITS, so a file that ends inside it
                                    ; refuses rather than filling half a claim.
                                    ; (OP_BSS_AT + 71, its high word, was
                                    ; op_tail, the padding after the run's last
                                    ; body - which op_bend already excludes,
                                    ; so measuring it twice made a payload
                                    ; under 512 bytes refuse itself, SPEC.md
                                    ; 20.12.7.3. It sat unnamed until the carve
                                    ; passed 64KB and the count needed it,
                                    ; 20.12.11 - and the chain did not move,
                                    ; which apps/cc/crt0.asm reads too)

op_zn       equ OP_BSS_AT + 73      ; byte: how many rows carry OP_COMP. ZERO
                                    ; IS THE WHOLE OF THE OLD BEHAVIOUR - every
                                    ; path below tests it and takes exactly
                                    ; what it took before, so a package with no
                                    ; compressed part is unchanged to the
                                    ; instruction (SPEC.md 20.12.7)
op_usecs    equ OP_BSS_AT + 74      ; the run's UNPACKED length in granules.
                                    ; The claim is cut from this and the READ
                                    ; from op_secs, and the two are the same
                                    ; run measured at its two ends.
                                    ; (OP_BSS_AT + 76 was op_ubytes, the same
                                    ; in a word of bytes. R comes from the two
                                    ; sector counts now (SPEC.md 20.12.11), and
                                    ; the word is left UNNAMED, op_tail's way,
                                    ; so no offset below moves - until it was
                                    ; op_wa's, below)
op_wa       equ OP_BSS_AT + 76      ; op_at's two WINDOWS (OSAPI_SEG's SEG_AT,
                                    ; re-aimed each use): a selector under
                                    ; kern_mega's protected mode, where every
                                    ; claim is one, and the last sum anywhere
                                    ; else, where SEG_AT is refused
op_rpara    equ OP_BSS_AT + 78      ; R, in paragraphs: how far up the claim the
                                    ; packed run lands so op_unpack can walk
                                    ; down onto it. 0 = it lands at the base,
                                    ; which is what it always did
op_rdseg    equ OP_BSS_AT + 80      ; ...and the segment that comes to, which is
                                    ; what op_read fills from. Its callers set
                                    ; it: op_claim to the base plus R, op_fetch
                                    ; to the claim it just made
op_zsrc     equ OP_BSS_AT + 82      ; op_unpack's read pointer, as a segment -
                                    ; BP is its write pointer and there is no
                                    ; third register left to hold this one
op_bend     equ OP_BSS_AT + 84      ; the run's EXACT byte end, low word -
                                    ; op_bendh is the high one, because the
                                    ; run may pass 64KB (SPEC.md 20.12.11).
                                    ; op_want is cut from this one, because the
                                    ; last part's padding is the end of the
                                    ; FILE and asking for it is a short read
op_rcur     equ OP_BSS_AT + 86      ; FSEQ_SIZE: the READ_SEQ cursor both
                                    ; reads keep (SPEC.md 18.4.8.1) - the file
                                    ; is always op_name, so it is never zeroed
                                    ; and a lazy fetch finds it where the carve
                                    ; left it, re-seeded if the offset differs
op_wb       equ OP_BSS_AT + 102     ; ...op_at's second window (op_wa above)
op_subv     equ OP_BSS_AT + 104     ; byte: what op_seg answers for a part in
                                    ; the carve - 0 a segment (SEG_SUB under
                                    ; CPU_F_PM), OP_SUBV_C a code/data pair
                                    ; (op_cseg), OP_SUBV_RAW its PARAGRAPHS
                                    ; into the carve PLUS ONE (0 stays "not
                                    ; there"), for arithmetic on the layout
OP_SUBV_C   equ SEG_SUBC - SEG_SUB
OP_SUBV_RAW equ 0x80
%ifdef OP_WANT_ARENA                ; THE ARENA (SPEC.md 20.12.16), for a package
op_arena    equ OP_BSS_AT + 105     ; that asks: its claim, 0 = none...
op_arsz     equ OP_BSS_AT + 107     ; ...its paragraphs, as the kernel granted
op_artop    equ OP_BSS_AT + 109     ; ...the paragraph past its highest part,
                                    ; where the next fetch lands
op_arres    equ OP_BSS_AT + 111     ; ...and the floor op_areserve set: a
                                    ; fetch's fit never takes it under that,
                                    ; and a drop clears it
OP_ARBSS    equ 8
%else
OP_ARBSS    equ 0                   ; (every other package: the chain ends
%endif                              ; where it always did, byte for byte)
%ifdef OP_WANT_DICT                 ; A PRESET DICTIONARY for op_fetch (SPEC.md
op_dict     equ OP_BSS_AT + 105 + OP_ARBSS  ; 20.12.7.7), the CALLER'S three
                                    ; words: its far pointer, offset then
                                    ; segment (a selector on kern_mega)...
op_dpara    equ OP_BSS_AT + 109 + OP_ARBSS  ; ...and its length in paragraphs,
                                    ; 0 = none: op_fetch is then today's.
                                    ; OUT: D if the row was left D paragraphs
                                    ; up its claim (its room KEPT), 0 if it
                                    ; was moved down onto the base
op_dneed    equ OP_BSS_AT + 111 + OP_ARBSS  ; ...the paragraphs the heap's
                                    ; largest free run must still hold for
                                    ; the room to be kept (0FFFFh: never)
OP_DIBSS    equ 8
%else
OP_DIBSS    equ 0
%endif
OP_BSS      equ 105 + OP_ARBSS + OP_DIBSS

