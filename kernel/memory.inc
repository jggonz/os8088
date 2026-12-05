; =============================================================================
; os8088 - memory.inc
;
; The claim heap (SPEC.md 50): every paragraph of conventional memory from
; the heap floor up, handed out in MEM_GRAN-granular (512 bytes as shipped),
; segment-aligned blocks to whoever asks - a package through the API slots,
; or the kernel itself for the things it uses speculatively (the menu
; save-under, a Disk window's listing cache, the clipboard).
;
; Why this exists. Before it, memory outside the pool was carved up by
; CONSTANTS - SND_SEG, SAVE_SEG, VIEW_SEG, BB_SEG - each claimed whole from
; boot whether or not a byte of it was ever written, and a package that
; wanted more than its 19.5KB region had no way to ask: apps/paint simply
; took linear 0x66000 and hoped, reading a kernel policy constant to guess
; whether SPEC.md 32's then-live back buffer would ever want it
; (docs/plans/completed/PAINT-NOTES.md records
; that as the least defensible thing in the file). One map, owned by the
; kernel, retires the whole class: two packages cannot pick the same
; address, an app cannot outlive its claim, and the Task Manager can bill
; every byte to whoever holds it.
;
; The kernel does NOT gate individual accesses. A claim is a segment and a
; length; what the holder does inside it is its own business, exactly as
; with a package's own region. The kernel owns the MAP, not the memory.
;
; Concurrency (binding): the table is read and written under one
; pushf/cli..popf window per operation, the task_spawn precedent (SPEC.md
; 8). Claims are made from the UI task in practice - window callbacks,
; kmain, the loader - and mem_free_owner ran on a dying package's own
; worker task inside inst_task_die until BR-4 posted that teardown to the UI
; task (SPEC.md 20.6); the window stays, for driver verbs that claim from a
; worker.
; =============================================================================

%ifdef KERN_SMALL
MEM_MAX     equ 16              ; SIXTEEN heap claims on kern_small
                                ; (SPEC.md 11.102; it was 20 at D7). The SDK's
                                ; copy STAYS AT 32, on MAX_TASKS' rule:
                                ; apps/os88api.inc derives
                                ; CLAIM_SNAPSHOT_SIZE from it and taskmgr
                                ; allocates that, so a package built at 32
                                ; reading a 20-record snapshot OVER-allocates
                                ; and is safe, where the reverse overflows the
                                ; buffer. The only visible cost is twelve
                                ; empty rows on the Task Manager's heap page.
%else
MEM_MAX  equ 32                 ; claim records; more than this and a claim
%endif
                                ; is refused, which is the same answer as
                                ; "no room" and needs no new failure path.
                                ; Mirrored in apps/os88api.inc (SPEC.md 20.9
                                ; buffer sizing) - change together, rebuild
                                ; every .o88. It
                                ; was 16 while a package's REGION came out of
                                ; a pool of its own and only data competed for
                                ; records; a region is a claim now (SPEC.md
                                ; 20.1), so twelve instances can hold twelve
                                ; of these before anything asks for data
%ifdef KERN_MEGA
MEM_OWNER_MAX equ 12            ; (kern_mega: SPEC.md 50's twelve - the Video
%else                           ; Player's kern_mega arm holds eight before a
MEM_OWNER_MAX equ 8             ; play's ring, KERN-MEGA-PLAN 14.129)
%endif                          ; ...and no one owner may hold more than this
                                ; many. It does NOT shrink the table - the
                                ; table is sized by what the machine can hold,
                                ; not by the cap - and that is not what it is
                                ; for. Since a region is a claim, running the
                                ; table out now means NO PACKAGE CAN LOAD, so
                                ; the failure has to be charged to whoever
                                ; caused it: one app is refused its ninth
                                ; claim instead of every other app being
                                ; refused its first. Eight is Paint's
                                ; measured peak (scratch, canvas, undo,
                                ; clipboard, LZW, plus the transient sixth it
                                ; holds while trading a bigger clipboard for
                                ; a smaller) and two spare: DATA claims, the
                                ; REGION being owned by its instance slot and
                                ; counted apart
MC_SEG   equ 0                  ; word: base segment, 0 = free record
MC_PARA  equ 2                  ; word: size in paragraphs, whole MEM_GRAN granules
MC_OWN   equ 4                  ; word: owner - 0..INST_MAX-1 an instance
                                ; slot (a package's REGION, a built-in's data);
                                ; 0xFF00 | tag the kernel's own; 0xFB00-0xFEFF
                                ; a purgeable kernel cache, the high byte its
                                ; rank (SPEC.md 50.6); anything else the
                                ; SEGMENT of the package or driver whose data
                                ; it is (SPEC.md 50.2)
MC_DMA   equ 6                  ; word: WHERE THIS CLAIM MAY LAND, in one word,
                                ; because a placement is what both halves are.
                                ;
                                ; Bits 0-13 are the 64KB-page-safe HEAD in
                                ; paragraphs, 0 = no constraint - and
                                ; mem_claim_1 refuses a head over 0x1000, a
                                ; page being 4,096 paragraphs, so the top two
                                ; bits are free by that check and not by hope.
                                ; (Bit 14 is MC_DISK, below.)
                                ;
                                ; Bit 15 (MC_DMA_HI) is the DOOR it came in
                                ; through: set = top-down (SPEC.md 50.3.2), and
                                ; it goes back through it. The compactor's two
                                ; passes each own one direction, and a claim
                                ; dragged the wrong way moves the free run from
                                ; BELOW the whole ceiling stack to BETWEEN the
                                ; movers and the stayers - two runs where there
                                ; was one (docs/plans/HEAP-UNPIN-PLAN.md 5). It
                                ; was a byte of its own and MEM_MAX bytes of
                                ; .lowbss; the head is the only other thing
                                ; that decides where a block may sit, so the
                                ; two share the word and EVERY read of the head
                                ; masks.
                                ;
                                ; Recorded so that a claim
                                ; which MOVES keeps the property it was
                                ; granted for: mem_regrow's path 3 is a fresh
                                ; search, and without this it searched as if
                                ; the block were ordinary and could land the
                                ; head straddling - which the 8237 answers by
                                ; wrapping to the start of its page and moving
                                ; the wrong memory, silently
MC_RLOC  equ 8                  ; word: the RELOCATION HANDLE (SPEC.md 66).
                                ; 0 = PINNED, which is the default and what
                                ; every claim was before compaction existed;
                                ; otherwise the near offset of the holder's
                                ; relocation proc, called through the owner's
                                ; dispatcher when the compactor moves the
                                ; block. It is a PROC and not the address of
                                ; the word naming the block, which was the
                                ; first design and is not enough for either of
                                ; the two consumers that matter: the Disk
                                ; window's view cache has TWO naming words
                                ; (FS_VSEG and the [fm_vseg] mirror every
                                ; reader looks at) and Tracker normalises 32
                                ; sample segments off its module base, none of
                                ; which a poke at [trk_modseg] reaches
MC_SIZE  equ 10
%ifdef KERN_MEGA                ; A RECORD'S PAIR (KERN-MEGA-MEMORY-PLAN MC7.4):
%if MEM_MAX != MEGA_MSELN
  %error "mega.inc's mem_sel has MEGA_MSELN slots, one per mem_tab record"
%endif
%macro MEM_MP 1                 ; SI = the record -> mega_mp*f's step for it,
    call %1                     ; in protected mode only (every register kept):
%endmacro                       ; mem_mpfree/move/sync, `.cold`'s near tests
%macro KDATAR_CA 0              ; KDATAR_C ax, through mem_kdatac's near body
    call mem_kdatac             ; (kern_mega size pass 2)
%endmacro
%macro MEM_VAL 1                ; SI = a live record -> %1 = the value its
%ifidni %1, ax                  ; holders hold: its DATA selector in protected
    call mem_val                ; mode (mem_sel), its base otherwise
%else
    push ax
    call mem_val
    mov %1, ax
    pop ax
%endif
%endmacro
%else
%macro MEM_MP 1
%endmacro
%macro KDATAR_CA 0
    KDATAR_C ax
%endmacro
%macro MEM_VAL 1
    mov %1, [ss:si+MC_SEG]
%endmacro
%endif
MC_DMA_HI   equ 0x8000          ; MC_DMA bit 15: the top-down door
MC_DISK     equ 0x4000          ; ...bit 14: the DISK class (SPEC.md 50.2.1.1),
                                ; a base an int 13h may land on and so kept
                                ; 512-aligned - set and read only on a build
                                ; whose granule is finer than that
MC_DMA_HEAD equ 0x3FFF          ; ...and the mask every reader of the head
                                ; takes: a head is at most 0x1000 (mem_claim_1
                                ; refuses more), so bits 14 and 15 are free by
                                ; a check and not by hope

                                ; kernel tags (SPEC.md 50.2). 0xFF01 was the
                                ; menu save-under's until SPEC.md 12.4.2 made
                                ; it MEM_P_MSAVE below, and is not reused
MEM_K_DRV  equ 0xFF03           ; a loaded driver's image (SPEC.md 51.3)
MEM_K_COPY equ 0xFF04           ; the file manager's copy buffer (22.3): held
                                ; for exactly one Cut/Copy/Paste operation,
                                ; including the part of it that is suspended
                                ; on an overwrite question
MEM_P_MSAVE equ MEM_PG_TRIV<<8 | 0x02   ; THE MENU SAVE-UNDER (SPEC.md 12.4.2):
                                ; TRIVIAL for MEM_P_WSAVE's reason - losing it
                                ; costs the repaint menu_drop already falls
                                ; back to - and a SAVE-UNDER IS NEVER A WALL,
                                ; the mem_avail plan and a compacting claim
                                ; both dissolve it (mem_pg_cheap, mem_cp_drop)
%ifndef KERN_SMALL
MEM_P_ICO  equ MEM_PG_TRIV<<8 | 0x01    ; THE MACHINE-WIDE ICON STORE (SPEC.md
%else                           ; 25.9) - and on kern_small its own spelling,
MEM_P_ICO  equ MEM_P_ICO_SM     ; MEM_P_ICO_SM below (SPEC.md 50.6.13.2)
%endif
MEM_P_ICO_N equ 1               ; TRIV (but on kern_small) because losing it costs a
                                ; REDRAW and not a read: every reference then
                                ; resolves to SPEC.md 25's generic icon, and
                                ; the next mount fills the rows back from the
                                ; volume's own ASSOC.DAT in ONE file read.
                                ; That is the cheapest thing on the scale, and
                                ; it is exactly what a 4KB block in front of a
                                ; DOS program should be: the arena is what
                                ; binds this machine
                                ; (docs/reports/DOS-GAMES-2026-09-16.md has
                                ; Chip 'n Dale losing by three kilobytes)
MEM_P_ICO_SM equ MEM_PG_LOW<<8 | 0x01   ; kern_small's tag for the store
                                ; (SPEC.md 50.6.13.2): LOW, beside the
                                ; listings and above the save-unders and the
                                ; read-ahead, because that kernel has no
                                ; ASSOC.DAT - losing the store there is a
                                ; sector PER PACKAGE at the next listing,
                                ; seconds on the target, not one file read.
                                ; Not MED: an icon claim would then outrank,
                                ; and shed, the Disk windows' listings that
                                ; its icon passes are filling it for
MEM_K_ICO_UNUSED equ 0xFF0E     ; ...the ordinary tag it had before, kept as a
                                ; number nobody may reuse while a hibernation
                                ; image written with it could still be read
                                ; docs/plans/ICON-IDENTITY-PLAN.md): one
                                ; 64-byte body per DISTINCT icon, keyed by the
                                ; (name, size) the directory already reports,
                                ; so the copy of a package on the system disk
                                ; and the copy on the apps disk are one row.
                                ; Movable and PURGEABLE - a lost row is the
                                ; generic icon until the next mount, which is
                                ; a picture SPEC.md 25 already has
MEM_K_ASC  equ 0xFF06           ; one volume's ASSOC.DAT cache (SPEC.md
                                ; 54.7) - shared, reloaded on a volume switch
                                ; 0xFF05 was MEM_K_FATW, one volume's FAT
                                ; window, held for as long as that volume was
                                ; mounted. It is MEM_P_FATW below now: a
                                ; window is a CACHE and the machine may take
                                ; it back (SPEC.md 18.8.4)
MEM_K_MOD  equ 0xFF08           ; an on-demand kernel module's image (SPEC.md
                                ; 2.8) - claimed top-down like a driver's,
                                ; because its base IS its CS - and PINNED
                                ; (mem_can_move): nothing brackets a call into
                                ; a module, so nothing can say no frame stands
                                ; in it - and freed by the feature that
                                ; asked for it rather than by a teardown
MEM_K_CLONE equ 0xFF09          ; the disk cloner's buffer (SPEC.md 18.99) -
                                ; the job block AND the sectors in flight, so
                                ; freeing it is the whole of the operation's
                                ; teardown; held for exactly one clone
; 0xFF0B WAS MEM_K_OVL, the relocated boot overlay - a CS like MEM_K_DRV's,
; claimed high at MARK 12 and freed after drv_boot. The overlay rides stage 2's
; blob now (SPEC.md 2.9.6), which is the same lifetime at a fixed address and
; no claim at all, so the tag is retired. It is LEFT UNUSED rather than reused:
; a value that has meant one thing in a shipped kernel and something else in
; the next is exactly the kind of collision a debug read cannot see.
MEM_K_BAND equ 0xFF0A           ; the 1bpp band composer's buffer (SPEC.md
                                ; 5.9.2) - taken ONCE at boot and never freed,
                                ; because a composer with nowhere to compose
                                ; is a composer that silently stops composing.
                                ; Claimed rather than declared in .bss for the
                                ; obvious reason: 2KB of KERN_BUDGET buys a
                                ; 128px band and 2KB of the arena buys a band
                                ; as wide as the screen, and SPEC.md 5.9.1's
                                ; cost is per CHUNK
MEM_K_HIB  equ 0xFF0C           ; the resume's extent list (SPEC.md 87.5):
                                ; claimed on the way into the stub and never
                                ; freed, because the machine it is in is
                                ; about to be overwritten; freed on the one
                                ; path that turns back. 0xFF0C and not the
                                ; retired 0xFF0B above, for the reason above

MEM_K_CMPR equ 0xFF0D           ; the Compress verb's working block (SPEC.md
                                ; 22.22) - the source, the output and the
                                ; compressor's 8KB head[] plus its prev[]
                                ; window, all in ONE claim so the three
                                ; segments are paragraph arithmetic off a
                                ; single base. Held for exactly one compress,
                                ; and it is the LARGEST transient claim in the
                                ; kernel: twice a file plus up to 40KB, which
                                ; is why the window drops until the claim fits
                                ; rather than the verb refusing outright.
                                ; 0xFF0B is skipped (it was MEM_K_OVL and is
                                ; retired above) and so is 0xFF0C, which is
                                ; MEM_K_HIB's
MEM_K_FDLG equ 0xFF0F           ; RESERVED, AND NOTHING CLAIMS UNDER IT: the
                                ; chooser's listing is its Disk window's own
                                ; VIEW claim since SPEC.md 38.1, billed to its
                                ; record. Kept because the tag is published
                                ; (os88api.inc, the Task Manager's names).
                                ; What it WAS - the Standard File dialog's
                                ; LISTING (docs/plans/LISTING-HOME-PLAN.md 13):
                                ; claimed at fdlg_open, handed to dsk_dest_x
                                ; so every mount the dialog makes writes
                                ; straight into it, and freed at fdlg_close.
                                ; Transient with the dialog, which is the
                                ; whole of why it costs no resident byte.
                                ;
                                ; It exists because a listing no longer has a
                                ; home of its own. The module's own header
                                ; said it needed "NO cache of its own" and
                                ; read the mount snapshot directly; there is
                                ; no snapshot to read now, so modality buys
                                ; something different - not that the dialog
                                ; can share one buffer, but that it can hold
                                ; ONE claim while it is up and nobody else is
                                ; listing.
                                ;
                                ; 0xFF0E is MEM_K_ICO_UNUSED above, kept as a
                                ; tombstone, so this is 0xFF0F
MEM_K_FONT equ 0xFF10           ; the 8x8 glyph table COPIED OUT OF AN OPTION
                                ; ROM (SPEC.md 6.0.1): 1KB, claimed top-down
                                ; and pinned by font_init at boot, and only on
                                ; a machine whose planar ROM does not carry
                                ; the same glyphs. 0xFF0E is a tombstone and
                                ; 0xFF0F the dialog's, so this is 0xFF10
MEM_K_SC   equ 0xFF11           ; the desktop SHORTCUTS' table (SPEC.md 26.8):
                                ; one claim for all of them, a KB per eight,
                                ; movable, freed with the last one. 0xFF10 is
                                ; the font's, so this is 0xFF11
MEM_K_IMG  equ 0xFF12           ; a MOUNTED IMAGE's run table (SPEC.md
                                ; 18.101): 1KB a mount, top-down, MOVABLE once
                                ; mounted (img_reloc), freed at its unmount. 0xFF11 is the
                                ; shortcuts', so this is 0xFF12
MEM_K_MTBL equ 0xFF13           ; kern_mega's DESCRIPTOR TABLES in conventional
                                ; memory (KERN-MEGA-PLAN 14.1 answer 16): 82KB
                                ; - the GDT, the LDT and the IDT - on a machine
                                ; whose extended memory cannot hold them;
                                ; top-down and pinned for the session. 0xFF12
                                ; is the image run table's, so this is 0xFF13
MEM_K_SEAM equ 0xFF14           ; kern_mega's HUGE READ's SEAM (KERN-MEGA-PLAN
                                ; 14.171, SPEC.md 20.14.5.4): 64KB, a copy of
                                ; a packed stream either side of a bridge's
                                ; cut, held for one OSAPI_FILE_READ and freed
                                ; on its way out (dskw_hzfree)
MEM_K_CLIP equ 0xFF07           ; the system clipboard's text (SPEC.md 55) -
                                ; sized to what is in it, freed when it is
                                ; emptied, and deliberately NOT an instance's,
                                ; so closing the app that copied does not take
                                ; the clipboard down with it

; --- PURGEABLE claims (SPEC.md 50.6) -----------------------------------------
; A cache the kernel can take back the instant anything else needs the room.
; The Macintosh Memory Manager's purgeable handle, which is where the name
; comes from and this OS is that machine's homage.
;
; IT IS ENCODED IN THE OWNER, and that is what makes it cost nothing. The
; owner word already carries a namespace - 0..INST_MAX-1 an instance slot,
; 0xFFxx a kernel tag - so 0xFExx is "a kernel tag, and purgeable". Three
; things fall out of that with no new field anywhere:
;
;   the RECORD does not grow, so mem_tab is the size it was;
;   osapi_claim_snapshot (20.9) is unchanged, so no .o88 is invalidated and
;     the Task Manager can pick the class out of what it already reads;
;   mem_claim cannot be asked for a purgeable claim and place it as an
;     ordinary one, because the tag IS the request.
;
; TO BE PURGEABLE A CLAIM MUST HAVE EXACTLY ONE KERNEL WORD NAMING IT, and a
; zero in that word must ALREADY mean "no buffer, do it the slow way" - "one
; word" being per BLOCK, not per tag: a tag may name an ARRAY of them and add
; an ordinal to itself, which is how there is one raise cache per window
; rather than one for the machine (SPEC.md 11.96.3). That is
; the whole contract, and it is what lets the shed skip a notification
; protocol entirely: mem_shed_one zeroes the word through mem_pg_own before it
; frees the block, so the consumer's existing refusal path is the notice.
; menu_drop's `or ax, ax / jz .nosave` is the shape - every purgeable consumer
; has to already have one.
; THE HIGH BYTE IS THE PRIORITY, and higher means harder to take (SPEC.md
; 50.6.4). It was one value meaning "purgeable", which made every cache worth
; the same as every other - so a WINDOW RAISE CACHE, whose loss is one
; redraw, could evict the DIRECTORY READ-AHEAD WINDOW, whose loss triples an
; install's metadata I/O. Both were "a cache"; they are not the same thing to
; the person waiting.
;
; The scale runs up to the ordinary claim, which is what makes the test one
; compare: a record is takeable by a claimant of level L when its high byte
; is >= MEM_PG_MIN (so it is a cache at all) and < L. An ordinary claim ranks
; MEM_LVL_TOP and so takes any cache; a cache ranks itself and so takes only
; cheaper ones; and NOTHING takes a claim that is not a cache, because 0xFF
; and every instance slot fall outside the range by construction.
MEM_PG_TRIV equ 0xFB            ; losing it costs a redraw or a recompute
MEM_PG_LOW  equ 0xFC            ; ...a little I/O, or a visible pause
MEM_PG_MED  equ 0xFD            ; ...seconds of work the user waits through
MEM_PG_HIGH equ 0xFE            ; ...a long operation getting much longer
MEM_PG_MIN  equ MEM_PG_TRIV     ; the range, for the two-compare test
MEM_PG_MAX  equ MEM_PG_HIGH
MEM_LVL_TOP equ 0xFF            ; an ordinary claim: UNPURGEABLE, the default,
                                ; and the only rank that outranks every cache

MEM_P_WSAVE equ MEM_PG_TRIV<<8 | 0x10   ; a window's raise cache (SPEC.md
                                ; 11.96): TRIVIAL, because what it costs to
                                ; lose is one window redrawing itself, which
                                ; is what every window did before it existed.
                                ; IT IS A RANGE, not a tag - the window's slot
                                ; is added to it, so there is one cache per
                                ; window and 0x10..0x1F is reserved for them
                                ; (SPEC.md 11.96.3). Low bytes are per-rank,
                                ; so a future TRIVIAL tag must avoid that
                                ; block; the ranks below are free of it
MEM_P_FATW  equ MEM_PG_MED<<8 | 0x20    ; one volume's FAT window (SPEC.md
MEM_P_FATW_N equ 8              ; 18.8.4): MED, and it was LOW for one commit
                                ; on a number that was measured wrong. Losing
                                ; a window is not ONE ~400 ms reload - a shed
                                ; volume falls back to the pin, only one volume
                                ; can hold that, so two that alternate evict
                                ; each other and reload NINE SECTORS A SWITCH
                                ; for as long as it is gone. 18.8.1 measured
                                ; that state: 45 mounts, 45 loads, 405 of 873
                                ; sectors on the reference copy, against 3 with
                                ; a window. ~17 s, which is "seconds of work
                                ; the user waits through" and not "a little
                                ; I/O". MEM_P_DIRW stays above it at HIGH,
                                ; still ~5x dearer (202 int 13h on an install,
                                ; 18.95). IT IS A RANGE, MEM_P_WSAVE's shape:
                                ; the VOLUME is added to it, 0x20..0x27, so
                                ; there is one per volume and dsk_fatwc is the
                                ; array mem_pg_own names. MEM_P_FATW_N is
                                ; DVOL_MAX, asserted where that is defined -
                                ; a name ending _N is a length, not a tag
%ifdef KERN_SMALL
MEM_P_VIEW  equ MEM_PG_LOW<<8 | 0x10    ; a Disk window's listing cache (SPEC.md
MEM_P_VIEW_N equ 5              ; 22.1), kern_small only - the user's four
                                ; and the Standard File chooser's (38.1). A
                                ; LITERAL and not
%if MEM_P_VIEW_N != VIEW_SLOTS+1 ; VIEW_SLOTS+1, because apps/os88api.inc mirrors
%error "MEM_P_VIEW_N has drifted from VIEW_SLOTS+1"
%endif                          ; it and t_mirror compares the two files as
                                ; TEXT - MEM_P_FATW_N's shape exactly, which is
                                ; 8 here and DVOL_MAX asserted beside it. LOW -
                                ; "a little I/O,
                                ; or a visible pause" - and the RANK is the
                                ; part that needs an argument, because losing
                                ; this is floppy I/O and MEM_P_FATW is MED for
                                ; exactly that. The difference is that a shed
                                ; window SELF-HEALS: fmv_fit's only caller is
                                ; fmv_store, so the cache is re-claimed the
                                ; next time a listing is stored into that
                                ; window - where a shed FAT window stays gone
                                ; until the volume is remounted, and two
                                ; volumes that alternate then evict each other
                                ; for as long as it is (18.8.1's 45 mounts).
                                ;
                                ; IT IS A RANGE, MEM_P_WSAVE's shape: the
                                ; window's fm_pool slot is added to it, so
                                ; there is one per Disk window. Low bytes are
                                ; per-RANK, so 0x10 here does not collide with
                                ; MEM_P_WSAVE's 0x10 at TRIV.
                                ;
                                ; ON kern_big THIS CLAIM STAYS an ordinary,
                                ; MOVABLE, instance-owned one (SPEC.md
                                ; 66.5.6): that kernel has the heap to keep a
                                ; cache AND a compactor to move it out of the
                                ; way, so shedding one there would be paying
                                ; floppy I/O for room it does not need
%endif
MEM_P_FLIST equ MEM_PG_MED<<8 | 0x30    ; the Disk window's MULTI-FILE
                                ; CLIPBOARD (SPEC.md 22.27): the names a Cut
                                ; or Copy of a whole selection put on it, 1KB.
                                ; MED because losing it loses the user's
                                ; clipboard - a gesture to repeat - and it is
                                ; cleared on paste anyway. Its zero is "the
                                ; clipboard is empty", which Paste already
                                ; handles, and a paste raises the floor to
                                ; this rank so its own copy buffer cannot
                                ; take the list it is walking
MEM_P_MOD   equ MEM_PG_LOW<<8 | 0x40    ; a DROPPED module's image, kept
MEM_P_MOD_N equ 32              ; (SPEC.md 2.8.3): MEM_K_MOD's claim re-tagged
                                ; by mod_drop, and back to MEM_K_MOD by the
                                ; mod_need that re-adopts it. A RANGE, two
                                ; owners a ROW: the tag is MEM_P_MOD + 2 x the
                                ; module id, so mem_pg_own's `base + 2d` lands
                                ; on the row's MODR_SEG in a stride-4 mod_tab
                                ; with no arm in mem_pg_forget (an odd owner
                                ; would name a MODR_FILE word, and none is
                                ; ever stamped). LOW: losing it is the read
                                ; the cache saved - 1-2 int 13h, and the
                                ; system disk in the drive - "a little I/O, or
                                ; a visible pause"; never TRIV, which a window
                                ; raise cache's claim could then take
MEM_P_DIRW_SM equ MEM_PG_TRIV<<8 | 0x03 ; kern_small's tag for the read-ahead
                                ; (SPEC.md 50.6.13.2): TRIV there and BELOW
                                ; the icon store, so a refusal sheds it
                                ; first - losing it costs the next reads
                                ; their batching until the next mount, where
                                ; the icons cost a sector per package. 0x03
                                ; because MEM_P_MSAVE holds TRIV's 0x02
%ifdef KERN_SMALL
MEM_P_DIRW  equ MEM_P_DIRW_SM
%else
MEM_P_DIRW  equ MEM_PG_HIGH<<8 | 0x02   ; the directory read-ahead window:
%endif
                                ; HIGH, because it is the difference between
                                ; 316 int 13h calls and 114 on an install
                                ; (SPEC.md 18.95), which on the target machine
                                ; is measured in seconds the user watches
                                ; (SPEC.md 19.2.3) - its zero already means
                                ; "read one sector at a time", which is what
                                ; every directory walk did before it existed
%ifdef KERN_MEGA
MEM_P_RAHB  equ MEM_PG_HIGH<<8 | 0x03   ; kern_mega's read-ahead LANDING
                                ; (SPEC.md 18.95, KERN-MEGA-PLAN 13.3): with
                                ; the store above 1MB, every fill reads one
                                ; chunk into these 5KB below it and copies it
                                ; up, because a reflected int 13h reaches only
                                ; a real-mode ES:BX. MEM_P_DIRW's rank and its
                                ; reason - and shedding it costs the same
                                ; thing, the fills, until the next mount takes
                                ; it again; what the store already holds keeps
                                ; being served
%endif

MEM_PARA_KB equ 64              ; paragraphs per KB
MEMP_CLAIM    equ 0             ; OSAPI_MEM_P's verbs, in BL (SPEC.md 50.3.7):
MEMP_CLAIM_HI equ 1             ; bit 0 of a claim is the direction, and
MEMP_CPU      equ 2             ; bit 1 says no int 13h will land in it, so
MEMP_REGROW   equ 4             ; its base need not be 512-aligned (a DISK
MEMP_AVAIL    equ 5             ; claim's is, SPEC.md 50.2.1.1)
MEMP_KPARTS   equ 6             ; ...and the kernel's three fixed parts, exact
MEMP_CONV     equ 0x80          ; + a claim verb: CX = the head, and stay
                                ; conventional on kern_mega (bit 7: tested by
                                ; the verb byte's sign)
MEMP_DMAPOOL  equ 0x40          ; + MEMP_CONV: the head a POOL block on
                                ; kern_mega (an OS88_HIGHMEM package's, 14.160)
MEMH_REGROW   equ MEMP_REGROW   ; OSAPI_MEM_HUGE's BX: DX's pool claim to AX KB
%if MEMP_CONV != 0x80
  %error "osapi_mem_p tests MEMP_CONV as the verb byte's sign"
%endif
MEMH_AVAIL    equ 1             ; OSAPI_MEM_HUGE's AX = 0 ask with BX = this:
                                ; the KB doors' answer, the pool counted
%ifndef MEM_GRAN                ; (MEMGRAN=16 builds the 256-byte knob,
MEM_GRAN    equ 32              ; SPEC.md 50.2.1.1)
%endif
%if MEM_GRAN < 32               ; ...and a granule finer than 512 bytes cannot
 %define MEM_ALIGN_CLASS 1      ; inherit a base's alignment from its size, so
%endif                          ; it ASKS for it: the DISK class below
; MEM_DIR - ZF clear = this claim goes TOP-DOWN. BP is the door word, 0 or
; MC_DMA_HI, and with the DISK class it carries MC_DISK too
%macro MEM_DIR 0
%ifdef MEM_ALIGN_CLASS
    test bp, MC_DMA_HI
%else
    or bp, bp
%endif
%endmacro
                                ; THE GRANULE (SPEC.md 50.2.1): every claim's
                                ; size, in paragraphs, is a multiple of this -
                                ; 512 bytes. It was a whole KB, by way of the
                                ; KB doors' shift, and that is still all the
                                ; KB doors can ask for; the paragraph doors
                                ; (mem_claimp_*, OSAPI_MEM_P) ask for less. A
                                ; power of two, at most 256 (`and al`), and a
                                ; multiple of 32 while guard 6b stands

; --- osapi_claim_snapshot's buffer, a door cell (SPEC.md 20.9) ----------------
; The three fields of a claim record that mean anything outside this module.
; MC_DMA is not one of them: it is how a claim that MOVES keeps the page
; property it was granted for, and nothing outside can move a claim.
CLS_SEG    equ 0                ; word: base segment, 0 = a free record
CLS_PARA   equ 2                ; word: size in paragraphs, whole MEM_GRAN granules
CLS_OWN    equ 4                ; word: owner (SPEC.md 50.2)
CLS_RECSZ  equ 6
CLAIM_SNAPSHOT_SIZE equ MEM_MAX * CLS_RECSZ

; --- osapi_sys_kb's buffer, a door cell (SPEC.md 20.9) --------------------
; The kernel's own footprint broken into its parts, then the heap's totals.
; The parts sum to SK_KERN exactly - see the routine at the foot of this file
; for how the rounding is arranged so that they do, and why none of them is a
; residual any more.
; THERE IS NO `SK_DSK` AND THE BLOCK IS 20 BYTES, NOT 22 (SPEC.md 20.9). It
; was the mount-owned window of 2.1.2 - and 25.9 took the icon bodies to one
; machine-wide store while docs/plans/LISTING-HOME-PLAN.md 13 took the
; entries and their reference index into the store the CALLER supplies, which
; left `dsk_secbuf` alone: 512 bytes, reading `-` on kern_big and 1 KB on
; kern_small off the same ladder. Those bytes are `.lowbss` like every other
; table here, so they accumulate into SK_IMG, whose label already covers
; them. Removing the word rather than storing a permanent 0 in it is the
; point: a published field that always reads zero is read as a fact about the
; machine, and this one would be a false one.
SK_KERN    equ 0                ; word: the whole span (SPEC.md 2)
SK_IMG     equ 2                ; word: image + .bss + the cold segment + the
                                ; planar rung + the kernel's tables in
                                ; .lowbss, dsk_secbuf among them
SK_FAT     equ 4                ; word: the mount-time FAT window (18.8)
SK_STK     equ 6                ; word: the MAX_TASKS-1 background stacks
SK_STK0    equ 8                ; word: task 0's - the UI task's
SK_BUF     equ 10               ; word: FAT + stacks together, the part of the
                                ; kernel that is scratch rather than program
SK_HEAP    equ 12               ; word: the claim heap's size
SK_CLAIM   equ 14               ; word: claimed out of it, every owner, and
                                ; never a purgeable claim (SPEC.md 50.6.3)
SK_KCLAIM  equ 16               ; word: ...of which the kernel's own tags
SK_XMS     equ 18               ; word: the pool above 1MB, 0 on tier 0 (41)
SYSKB_SIZE equ 20
section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own. DS is still KERNEL_SEG,
                                ; so the DATA stays in .text at every toggle


; -----------------------------------------------------------------------------
; mem_init - size the heap and clear the map (kmain, before anything claims)
;
; in:       nothing
; out:      nothing; every register preserved but BP (wm_cbd's argument -
;           kmain_o holds nothing in it)
;
; int 12h gives conventional memory in KB; the heap is everything from
; HEAP_SEG (the paragraph the kernel ends on) to the top of it. On a
; machine whose RAM ends below HEAP_SEG the heap is empty and every claim is
; refused - which is a supported outcome, not a boot failure: the kernel's
; own claims all have a "then don't" path.
;
; Runs on task 0 before any other task exists, so it needs no critical
; section (SPEC.md 7's only-the-UI-task-calls-BIOS rule holds here).
; -----------------------------------------------------------------------------
B3SECT                          ; `.boot3` on every kernel since BOOT3-PLAN
                                ; wave 3 (SPEC.md 2.9.15): kern_big's arm was
                                ; the WINDOW half (SPEC.md 2.5.3) until then,
                                ; and kern_small's has been `.boot3` since
                                ; wave 1 (the BLOB half before it). So the
                                ; build choice OVBCALL made (SPEC.md 2.5.3.2)
                                ; is gone for this body, and kmain_o calls it
                                ; with a plain B3CALL. The deadline was the
                                ; same either way - kmain runs this long
                                ; before drv_boot - so the choice was only
                                ; ever about WHOSE bytes, and on kern_small
                                ; `.ovl` is read onto the FAT window and the
                                ; mount buffers, whose bytes it needs back
                                ; (docs/plans/LAST-DROP-BYTES.md row 11): kmain sizes
                                ; the heap once. mem_unblob_x, which runs LATER
                                ; and gives the blob back, is a different body
                                ; and stays resident - it has to, because it
                                ; runs at the moment this section stops existing
mem_init_x:
    push ax
    push cx
    push di
    push es

    push ss                     ; mem_tab is in LOW_SEG now (SPEC.md 2.1), so
    pop es                      ; the clear writes through SS, not DS
    mov di, mem_tab             ; every record free
    mov cx, MEM_MAX * MC_SIZE
    xor al, al
    cld
    rep stosb

    mov bp, mem_floor_ax        ; (wm_cbd, BP: kmain_o holds nothing in it)
    call COLD_SEG:wm_cbd        ; THE FLOOR (SPEC.md 39.22), and it is a proc
                                ; rather than eight instructions here because
                                ; mem_unblob below has to arrive at the same
                                ; answer - two copies of a conditional whose
                                ; disagreement would be a mono machine handed
                                ; a VGABUF rung the decoder is still using
%if VGABUF_PARA
    test byte [vid_avail], VID_A_VGA ; ...and the kernel row osapi_sys_kb
    jnz .vga                    ; reports with it (vga_skkern): a STORE, so
    mov byte [vga_skkern], KERN_KB - SK_VGAB_KB ; a second run of this
.vga:                           ; cannot take the rung off twice
%endif

    ; --- AND STAGE 2 IS DOWN HERE (SPEC.md 2.9.5) ---------------------------
    ; The loading screen lives in the loader, and the loader copied itself to
    ; HEAP_SEG before it read a sector - so the blob sits on the heap's FLOOR
    ; and is LIVE until spl_finish, which is after drv_boot. The arena
    ; therefore starts above it and the whole top of RAM stays claimable.
    ;
    ; It is ASKED OF [spl_fseg] rather than assumed to be HEAP_SEG, because
    ; that word is what stage 2 actually published and a kernel reached some
    ; other way - a diagnostic payload, a test harness - never wrote it.
    ; 0 is its seed (kernel.asm's `spl_fseg: dw 0`), so the test skips the
    ; raise and that kernel keeps the whole floor.
    ;
    ; A blob ABOVE the floor is not tested for: stage 2 puts itself exactly on
    ; HEAP_SEG and the floor is HEAP_SEG or one VGABUF rung below it, so the
    ; raise is never a lowering. What IS tested is the seed.
    cmp word [spl_fseg], 0
    je .nospl
    mov ax, [spl_fseg]
    add ax, BOOT2_PAD / 16      ; ...the paragraph past the blob's last byte.
                                ; Every kernel since BOOT3-PLAN wave 2 moved
                                ; SYSTEM.CFG's buffer (ovc_buf) from past the
                                ; blob into `.boot3b`, under it. A floor ON THE
                                ; 512-BYTE GRID, and it must stay one: every
                                ; boot claim stacks bottom-up on it and a
                                ; pinned one (the FAT window's) keeps its phase
                                ; for the session, so a paragraph floor put
                                ; every bottom-up base off the grid (SPEC.md 1)
                                ; and PiXEL's OSAPI_MEM_CLAIM_DMA refused every
                                ; open (tests/vesablitd.py, tests/vesasu.py)
.nospl:
    mov [mem_base], ax
    mov [mem_top], ax           ; an empty heap until int 12h says more

    int 0x12                    ; AX = conventional KB
    mov cl, 6                   ; KB -> paragraphs: AX * 64, and the top
    shl ax, cl                  ; segment IS that paragraph count (640KB ->
    jc .done                    ; 0xA000). A shift out is impossible below
                                ; 1MB, but a hostile BIOS is not our problem
                                ; to crash for
    cmp ax, [mem_base]          ; ...against the FLOOR and not HEAP_SEG, which
    jbe .done                   ; is only its seed now: RAM ending at or below
                                ; the heap means none of it
    mov [mem_top], ax
.done:
    pop es
    pop di
    pop cx
    pop ax
    retf

; -----------------------------------------------------------------------------
; mem_unblob - stage 2's 2KB back, and the hole it leaves closed (SPEC.md
;              50.6.3)
;
; in:       nothing
; out:      nothing; AX spent (kmain, the one caller, has it dead there:
;           kernel size pass 21, -2), CF is mem_compact's, and no caller has
;           anything to do with either
;
; Called ONCE, from kmain the line after spl_finish - the moment nothing wants
; the loading screen again. Two halves, and the second is the half that makes
; the first worth anything:
;
;   1. [mem_base] goes back to the floor mem_init worked out, which hands the
;      arena BOOT2_PAD bytes it has never been allowed to see.
;   2. ...and mem_compact packs the movable claims down onto it. Without this
;      the released bytes are a hole UNDER kern:FATW and kern:ASC rather than
;      part of the long run, which is the fragmentation this whole move exists
;      to avoid - the blob would simply have strung the boot out at the other
;      end of the heap.
;
; AX = 0 is mem_compact's "compact regardless": there is no pending claim to
; size the decision against, and the whole point is to close a hole nobody has
; asked for memory across yet.
;
; A kernel whose [spl_fseg] was never written never raised the base in the
; first place, so [mem_floor] equals [mem_base], the store is a no-op and
; mem_compact finds every claim already at its fill point.
; -----------------------------------------------------------------------------
section .cold                   ; ...and back, and mem_unblob_x is exactly why
                                ; the line is here: it is the routine that frees
                                ; the blob, so it is the one body in this file
                                ; that could not live in it
mem_unblob_x:
%ifdef B3_POISON
    call b3p_lay                ; B3POISON=1 (a knob, never shipped): the dead
                                ; range CCh, and KEPT out of the heap
%endif
    call mem_floor_ax
%ifdef B3_POISON
    mov ax, [b3p_hi]            ; ...the QUARANTINE: the floor stays where
                                ; mem_init_x raised it (b3p_lay's banner)
%endif
    mov [mem_base], ax
%ifdef OS88_COMPACT
    xor ax, ax                  ; AX = 0, mem_compact's "regardless" below...
    mov [mem_pg_rank], al       ; ...and DISSOLVE NOTHING, said rather than
                                ; inherited: mem_compact no longer zeroes this
                                ; for an AX = 0 pass, because mem_cpq_run_x's
                                ; poster needs it kept (SPEC.md 66.10.1). The
                                ; zero through AL (kernel size pass 21, -2)
    call mem_compact
%endif                          ; ...and on kern_small the store IS the whole
                                ; routine: with nothing movable there is
                                ; nothing to pack onto the bytes the blob gave
                                ; back, and the hole this call exists to close
                                ; cannot open - every claim below the released
                                ; run is a barrier either way
    retf                        ; (no AX bank: kmain reads it nowhere after
                                ; this call - kernel size pass 21, -2)

%ifdef B3_POISON
%ifdef KERN_MEGA
 %error "B3POISON=1 is kern_big's and kern_small's: b3p_trap is a real-mode vector and its record a CS write, and kern_mega runs the desktop in protected mode (tests/cswrites.txt, tests/seg0.txt)"
%else                           ; (and so t_cswrite and t_seg0 count none of it)
; -----------------------------------------------------------------------------
; b3p_lay - B3POISON=1's runtime half of BOOT3-PLAN 4.2 (SPEC.md 2.9.15.4):
;           the dead `.boot3`, `.boot3m`, `.boot3b`, the lift and the blob
;           filled with CCh at the drop and QUARANTINED, so a late call into
;           any of them is `int 3` at the very byte it lands on, for the
;           whole session
;
; in:  nothing (near, from mem_unblob_x, before the floor store)
; out: [b3p_lo], [b3p_hi] the range; every register preserved
;
; THE RANGE is [b3p_lo, b3p_hi), in paragraphs:
;   hi  [mem_base] before the store - the paragraph past the blob that
;       mem_init_x raised it to (or the floor itself on a kernel no stage 2
;       published, whose `.boot3` is then the whole range)
;   lo  the LOWER of the floor the store would write and `.boot3`'s first
;       paragraph past b3_live: on a VGA or an EGA at home (COLD_SLIDE) the
;       floor is HEAP_SEG and `.boot3`'s head sits under it, on the
;       `.vgabuf` rung, whose first KVGABUF_SIZE bytes are the planar
;       decoder's for the session - b3_live is asserted past them
;       (boot3.inc), so everything from it up is as dead as the rest. On a
;       mono machine, a ROM- or HMA-adopted one and kern_small the floor is
;       at or below `.boot3`, and the range is exactly what the store gives
;       back (the slid-off `.cold` copy and the VGA rung included)
; Nothing in it is live: the shipped store hands all of [floor, hi) to the
; heap, and the `.vgabuf` share below the floor stops at b3_live.
;
; WHY QUARANTINED, NOT GIVEN BACK (the plan said "before it compacts", and
; the code disagreed): the shipped drop's mem_compact slides the boot's
; claims down onto exactly these bytes - on kern_big on a CGA + Hercules
; machine, all 13KB of them, measured - so poison laid and then given back
; is overwritten before the desktop's first frame, and a late call then runs
; a claim's bytes instead of trapping. Kept out of the heap, the range stays
; CCh for the session: a late CALL traps where it lands, and a late WRITE
; (an ISR, a buffer pointer left aimed at `.boot3b`) shows as bytes that are
; no longer CCh, which tests/b3poison.py reads at its end. The price is the
; range's bytes of heap, on a kernel nobody ships.
;
; It also takes int 3 (IVT 0Ch) for b3p_trap: a CCh is executed as `int 3`,
; and what a BIOS leaves there is usually an IRET, which would walk the
; poison a byte at a time into whatever follows it.
; -----------------------------------------------------------------------------
b3p_lay:
    push ax
    push cx
    push dx
    push di
    push es
    xor ax, ax
    mov es, ax
    pushf
    cli
    mov word [es:3*4], b3p_trap
    mov word [es:3*4+2], KERNEL_SEG
    popf
    mov dx, [mem_base]
    mov [b3p_hi], dx
    call mem_floor_ax
    cmp ax, B3_SEG + (B3_LIVEOFF + 15) / 16
    jbe .lo
    mov ax, B3_SEG + (B3_LIVEOFF + 15) / 16
.lo:
    mov [b3p_lo], ax
    cld
    xchg ax, dx                 ; DX = the cursor, AX = the end
.fill:                          ; 0FFFh paragraphs at a time (a segment's worth)
    sub ax, dx
    jbe .done
    cmp ax, 0x0FFF
    jbe .f1
    mov ax, 0x0FFF
.f1:
    mov es, dx
    add dx, ax
    mov cl, 3
    shl ax, cl                  ; paragraphs -> words
    xchg ax, cx
    xor di, di
    mov ax, 0xCCCC
    rep stosw
    mov ax, [b3p_hi]
    jmp short .fill
.done:
    pop es
    pop di
    pop dx
    pop cx
    pop ax
    ret

section .text                   ; the trap and its record: KERNEL_SEG, which
                                ; does not move (a `.cold` handler would be a
                                ; vector the slide had to re-point)
; b3p_trap - int 3 under B3POISON=1. Records WHERE the poison was run and
; WHO far-called it, then stops the machine: cli, hlt, for good. The row
; (tests/b3poison.py) reads the record; a machine that never ran poison
; keeps it 0.
;   b3p_hit   CS, IP of the CCh executed (the frame's IP less one)
;   b3p_from  IP, CS of the far return below the frame - the CALLER, when the
;             poison was entered by a far call, which is BOOT3-PLAN R3's shape
b3p_trap:
    cli
    push bp
    mov bp, sp                  ; (BP addresses SS: the stack, which is right)
    push ax
    mov ax, [bp+4]
    mov [cs:b3p_hit], ax
    mov ax, [bp+2]
    dec ax
    mov [cs:b3p_hit+2], ax
    mov ax, [bp+8]
    mov [cs:b3p_from], ax
    mov ax, [bp+10]
    mov [cs:b3p_from+2], ax
.halt:
    hlt
    jmp short .halt
b3p_lo:     dw 0
b3p_hi:     dw 0
b3p_hit:    dw 0, 0
b3p_from:   dw 0, 0
section .cold
%endif                          ; (KERN_MEGA)
%endif

; -----------------------------------------------------------------------------
; mem_floor_ax - the heap's lowest paragraph (module internal)
; out: AX = the heap's first paragraph (onto 512 bytes under LADDER_PACK):
;      past `.vgabuf` on a VGA, under it without one, and with neither a VGA
;      nor an EGA (COLD_SLIDE) on the VGA rung itself - past `.cold` when it
;      slid there, at the rung when `.cold` is in a ROM or the HMA
; clobbers: AX and the flags
;
; `.vgabuf` is the planar decoder's two buffers and nothing else, sitting in a
; rung of their own at the TOP of the kernel - so on a machine with no VGA
; they are never reserved and the heap simply starts under them. Nothing moves
; and nothing is claimed: [mem_base] was always a runtime word and HEAP_SEG is
; only what it is seeded with.
;
; It asks [vid_avail] AND NEVER [vid_mono] (SPEC.md 39.22): a machine that
; boots mono can never acquire the VGA bit, there being no probe at 0xA000 -
; but a VGA machine always has VID_A_CGA too and can be SWITCHED to mono, so
; it may never give these back. That is also what makes the answer STABLE
; across a boot, which is what lets mem_unblob ask it a second time.
; vid_probe_avail runs before mem_init in kmain, which is what makes the bit
; readable at all.
; -----------------------------------------------------------------------------
; mem_init_x, in the boot overlay (SPEC.md 2.5.2), reaches it through wm_cbd
; with BP = mem_floor_ax (kernel size pass 13: it had a far entry of its own,
; memf_mem_floor_ax); mem_unblob_x still near-calls it from `.cold`.

mem_floor_ax:
%ifdef COLD_SLIDE
    ; NEITHER A VGA NOR AN EGA (docs/plans/MOVABLE-COLD-PLAN.md 2): the VGA
    ; rung is dead, so the floor starts on it - past `.cold` too when kmain_o
    ; slid it down onto the rung, and on the rung itself when `.cold` left RAM
    ; for a ROM or the HMA (a segment past A000 is not RAM at all). `.vgabuf`
    ; is the VGA's alone, so it is not counted either
    test byte [vid_avail], VID_A_VGA | VID_A_EGA
    jnz .planar
%if VGABUF_PARA
    mov byte [vga_skkern], KERN_KB - SK_MONO_KB ; ...and the kernel row
%endif                          ; osapi_sys_kb reports with it: both rungs
    mov ax, VGA_RAM
    cmp byte [api_coldseg + 1], 0xA0
    jae .round
    add ax, COLD_PARA
    jmp short .round
.planar:
%endif
%ifdef ROM_COLD
    ; `.cold` FOUND IN ROM OR THE HMA (docs/plans/ROM-PLAN.md 3.4.2): its RAM
    ; rung, the top one under `.vgabuf`, holds a copy nothing calls any more,
    ; so the heap starts on it - and on a VGA machine the decoder's buffers
    ; have moved to the BOTTOM of that rung (VGABUF_SEG's one site), so they
    ; stay below the floor. ONE WORD SAYS ALL OF IT: [rom_vgabw] names the
    ; `.vgabuf` rung, rp_walk moves it from VGABUF_RAM to COLD_RAM in the
    ; same pass that re-points [api_coldseg], and the floor is that word plus
    ; the rung on VGA - HEAP_SEG and HEAP_SEG - VGABUF_PARA as built, each
    ; less COLD_PARA adopted. It was a test of [api_coldseg] and a
    ; subtraction, and the VGA arm a subtraction from HEAP_SEG (kernel size
    ; pass 12, -8 on either kernel; kernel.asm's rom_vgabw)
    mov ax, [rom_vgabw]
%else
    mov ax, HEAP_SEG - VGABUF_PARA
%endif
%if VGABUF_PARA
    test byte [vid_avail], VID_A_VGA
    jz .round
    add ax, VGABUF_PARA
%endif
.round:
%ifdef LADDER_PACK
    add ax, 31                  ; ...and onto a 512-byte boundary: the rungs
    and al, 0xE0                ; under the floor are paragraphs now, and a
%endif                          ; heap base is an int 13h target (guard 6,
    ret                         ; MOVABLE-COLD-PLAN 5)
                                ; (kern_small's PARITY PAD that stood here,
                                ; never executed, went again when SPEC.md
                                ; 50.6.13.1's mem_evmv moved `.cold` by an
                                ; odd count; 50.6.13.2 moved it by an even
                                ; one. dsk_xfer, dsk_runcap and
                                ; dsk_next_clus_x sit past it, and
                                ; tests/unit/t_hotpar.py measures them)

; -----------------------------------------------------------------------------
; mem_claim / mem_claim_hi / mem_claim_dma - claim a block of the heap
; (SPEC.md 50.3)
;
; in:       AX = KB wanted (1..640), BX = owner word (instance slot, or a
;           MEM_K_* kernel tag); mem_claimp_dma also CX = PARAGRAPHS of the
;           block's HEAD that must not cross a 64KB physical boundary
; out:      CF = 0, DX = base segment of the block; CF = 1 refused (no free
;           record, no hole big enough, this owner is at MEM_OWNER_MAX, a
;           silly size, or nothing page-safe when CX asked for it)
; clobbers: DX (an output) and the flags - every other register preserved
;
; **Two ends, one heap.** mem_claim is first fit from the BOTTOM upward, and
; is what data asks for. mem_claim_hi is first fit from the TOP downward, and
; is what a package's REGION asks for (SPEC.md 20.1/21), because the two have
; different lifetimes and move at different prices:
;
;   a data claim moves whenever its holder declared a proc (SPEC.md 66.2);
;   a package region is a CS, so moving it costs its holders' procs and
;   mem_region_reloc's rewrite of W_SEG, I_SPTR, every MB_SEG and every claim
;   owner word - it CAN move when frameless (SPEC.md 66.6.1), and putting it
;   high keeps it out of the data traffic. The door is a preference about
;   cost (SPEC.md 50.2); MC_RLOC alone says whether a claim moves.
;
; Allocated from one end they interleave, and one long-lived data claim
; landing mid-heap permanently splits the space a package can be loaded into:
; a package then fails to load not because 8KB is not free but because 8KB is
; not CONTIGUOUS. From opposite ends they only meet when the heap is genuinely
; full, and either side may still use all of it when the other is not there.
;
; The scan is the ld_alloc idiom it replaced (SPEC.md 21): walk the claims; if
; one overlaps the candidate, restart just past it (or just below it, going
; down). Each bump lands on a claim edge and moves monotonically, so both
; loops terminate.
;
; **The 64KB page constraint is a THIRD kind of bump, not a caller's problem.**
; The 8237 has no register for address bits 16..19 - port 8xh holds them and
; the chip never carries into them - so an ISA DMA buffer that straddles a
; 64KB PHYSICAL boundary wraps to the start of its page and transfers the
; wrong memory. The sound driver used to discover that by claiming, testing,
; and claiming AGAIN while HOLDING the block that failed, up to four times:
; correct, but it can hold 128KB to find 32KB and refuse on a machine that
; had the room all along. mem_claim_dma asks the scan instead. A candidate
; whose head would straddle bumps to the next page floor (going up) or to the
; highest base in its own page that still fits (going down) - both strictly
; monotonic, like the overlap bump, so termination is unchanged, and the very
; next test passes by construction because the new base's head starts at
; offset 0 or ends exactly at the page's end.
;
; CX is the HEAD, not the whole block, because only part of a buffer is
; usually the chip's: the sound driver's staging pool sits above its double
; buffer and ring and is copied with rep movsb, so it may straddle freely.
; Constraining the whole 32KB would halve the legal bases for nothing.
;
; A head bigger than a page can never be satisfied and is refused up front -
; which is also what keeps the bump loop finite, since the bump only helps
; when a page can hold the head at all.
;
; PRESERVED by mem_regrow: the record carries the constraint (MC_DMA), so a
; claim that MOVES (regrow path 3) is re-placed under the same page rule -
; mem_dmaok is the re-test, and mem_hifit refuses a straddling candidate
; rather than bumping, which can refuse where a legal base exists (rare,
; conservative, never wrong memory).
; -----------------------------------------------------------------------------
; --- ...AND THE TOP-DOWN DOORS (SPEC.md 50.3.2) ------------------------------
; A claim the HARDWARE addresses can never move: the 8237 holds a sound ring's
; page and offset in its own registers and a NIC's descriptors point at its
; buffers. That is the property mem_claim_hi exists for - "a package region can
; NEVER move, because its base IS its CS" - and 50.3's own warning is what a
; driver's ring was doing in the data arena: "one long-lived data claim landing
; mid-heap permanently splits the space a package can be loaded into".
;
; They were down there because OSAPI_MEM_CLAIM was the only door a driver had.
; These two are the other one. Nothing else changes: the scan, the page bump
; and the record are the same code, reached with the direction (DI) set.
; (mem_claim_dma_x and mem_claim_dma_hi_x, the KB DMA doors' near bodies,
; went with the package doors at the flag day, kernel size pass 19: a head is
; asked in PARAGRAPHS now, through mem_claimp_dma_x or OSAPI_MEM_P, and the
; KB head's shift - which made CX = 2048KB no page rule at all, BR-105 - had
; no caller left.)
mem_claim_hi_x:
    push si
    push di
    mov di, MC_DMA_HI           ; ...and this one MEANS it: an explicit hi
    jmp short mem_claim_x.nodma ; claim is a caller's request, not a tag's
mem_claim_x:
%ifdef KERN_MEGA
    cmp byte [ss:mega_pm], 0    ; kern_mega in protected mode: a KERNEL CACHE
    je .low                     ; whose every use is a segment-register load
    call mem_hitag              ; (KERN-MEGA-PLAN item 84) is a pool block
    jc .low                     ; under a selector instead, 63KB or less, and
    dec ax                      ; conventional exactly as before whenever the
    cmp ax, 63                  ; pool refuses. 1..63KB: AX - 1 below 63, and
    inc ax                      ; inc keeps CF (kern_mega size pass 3, -2)
    jae .low
    push ax
    push cx
 cpu 286                        ; (protected mode only: [mega_pm] tested
    shl ax, 10                  ; above, no label between - an immediate
 cpu 8086                       ; shift, -1, no CL)
    xchg ax, cx                 ; CX = KB << 10: 63KB fits a word
    call MEGA_SEL_CODE:mega_hiclaimf   ; AX = the selector
    pop cx                      ; (pop writes no flag, and CF = 0 needs no
    jc .hno                     ; clc after the jc: kern_mega size pass 3)
    mov dx, ax
    pop ax
    ret
.hno:
    pop ax
.low:
%endif
    push si
    push di
    xor di, di                  ; A PURGEABLE TAG IS AN ORDINARY DATA CLAIM
                                ; (SPEC.md 50.6.1). It used to place itself
                                ; top-down under a ceiling of its own, and
                                ; what that bought was a cache the shed could
                                ; not give back: the read-ahead is claimed at
                                ; the A: mount, BEFORE any driver image
                                ; exists, so the ceiling was [mem_top] and it
                                ; took the roof - after which every region
                                ; packed underneath it and shedding it opened
                                ; an island above them that only another
                                ; top-down claim could ever reach
.nodma:
    xor si, si                  ; no 64KB page rule on either plain door
.go:                            ; AX = KB, from every KB door
%ifdef MEM_ALIGN_CLASS
    or di, MC_DISK              ; ...each of which is DISK class: a package
%endif                          ; built before 50.2.1 may rely on the base
    push ax                     ; ...and it comes back as it went in
    cmp ax, 1024                ; 1MB and more asked for: refused BEFORE the
    jae .big                    ; shift, whose CF is the LAST bit out alone -
    push cx                     ; bit 10 - so 2048KB was 0 paragraphs, CF=0
    mov cl, 6
    shl ax, cl                  ; KB -> paragraphs, the heap's own unit
    pop cx
.gran:                          ; AX = PARAGRAPHS from here (SPEC.md 50.2.1):
    add ax, MEM_GRAN - 1        ; ...rounded up to the granule ONCE, here,
    jc .big                     ; for every door, so mem_claim_1 and
    and ax, -MEM_GRAN           ; mem_compact see a whole number of granules
    jz .big                     ; and nothing else does the rounding. 0 asks
.retry:                         ; for nothing and gets nothing
%ifdef OS88_COMPACT
    cmp byte [mem_cp_busy], 0   ; INSIDE A COMPACTION - a relocation proc that
    jne .big                    ; claimed (SPEC.md 66.3 rule 3 forbids it) -
                                ; the map is mid-walk and first fit would hand
                                ; it the very run the walk is about to copy
                                ; the next block onto. Refuse, and refuse the
                                ; shed too, which frees records the walk holds
%endif                          ; ...and with no compactor there is no walk to
                                ; be inside, so kern_small has no such state
                                ; and asks nothing
%ifdef KERN_MEGA
    call mem_ringtop           ; A RING AT THE TOP END when it is free for
%endif                          ; one (KERN-MEGA-PLAN 14.166): DI's door
    call mem_claim_1            ; COMPACT, THEN SHED AND RETRY (SPEC.md 66.4 /
    jnc .out                    ; 50.6.2). A cache loses to anything that is
%ifdef OS88_COMPACT
    cmp byte [sch_cur], 0       ; ...BUT ONLY THE UI TASK COMPACTS OR SHEDS
    jne .big                    ; (SPEC.md 66.3.1). Any other caller gets first
                                ; fit and nothing more: a compaction run from
                                ; another task's stack could move a claim the
                                ; UI task holds in a register while it is
                                ; pre-empted (an ONWAKE handler runs with no
                                ; gfx lock at all), and a shed could free one.
                                ; The callers this reaches are a worker's
                                ; own drawing banking raise caches (a dying
                                ; worker's repaint was one until BR-4), which
                                ; declines a copy - never a wrong pixel - and a driver verb that
                                ; claims from a worker, which is first fit
    call mem_compact            ; not one, and a package load loses to nothing
    jnc .retry                  ; - so both are on mem_claim_hi's path too.
%endif                          ; ...and on kern_small it is SHED AND RETRY,
                                ; which is what this loop was before SPEC.md
                                ; 66.4 and is the whole of what SPEC.md 66.0
                                ; gives up: the shed still reaches every cache
                                ; in priority order, and a barrier stays where
                                ; it is - but a CACHE is never one there, a
                                ; claim that outranks it having evicted it
                                ; out of its way (MEM_EVICT, SPEC.md 50.6.13)
    call mem_shed_one           ; Compaction goes FIRST because a shed can
    jnc .retry                  ; destroy MEM_P_DIRW, priced at "a long
                                ; operation getting much longer" - seconds of
                                ; int 13h on the field machine - where a
                                ; compaction is a memcpy in tenths of a
                                ; second. Cheapest first is what the priority
                                ; ladder exists to say.
                                ;
                                ; It terminates because each shed removes a
                                ; record and mem_shed_one refuses when there
                                ; are none, and because a compaction packs
                                ; every movable claim against the one below
                                ; it - so the next call finds no movers and
                                ; answers CF = 1 (SPEC.md 66.4) - which is
                                ; already set as it falls through here
.big:
    stc
.out:
    pop ax
    pop di
    pop si
    ret

; -----------------------------------------------------------------------------
; mem_claimp_x / mem_claimp_hi_x / mem_claimp_dma_x - the same doors with AX
; in PARAGRAPHS (and the DMA head in CX, in paragraphs too), for a caller whose
; size is a BYTE count (SPEC.md 50.2.1): the loader's region, a driver or
; module image, the disk caches. They join the KB doors' tail after its shift,
; so the granule is rounded in one place for both. Contract as mem_claim_x:
; out CF = 0 and DX = the base, AX preserved, everything else preserved.
; -----------------------------------------------------------------------------
mem_claimp_hi_x:
    push si
    push di
    mov di, MC_DMA_HI           ; a CS: top-down, like mem_claim_hi_x
    jmp short mem_claimp_x.nod
mem_claimp_x:
%ifdef KERN_MEGA
    cmp byte [ss:mega_pm], 0    ; kern_mega in protected mode: the plain door
    je .low                     ; is where a kernel cache goes to the POOL
    push ax                     ; (mem_claim_x's own arm, which counts in KB),
    call osapi_mem_p.kb         ; so a paragraph count is handed to it as the
                                ; KB that covers it. The pool is above 1MB:
                                ; the half-KB it rounds is not conventional
                                ; memory anybody else wanted
    call mem_claim_x
    pop ax
    ret
.low:
%endif
    push si
    push di
    xor di, di
.nod:
%ifdef MEM_ALIGN_CLASS
    or di, MC_DISK              ; the kernel's own paragraph doors are DISK:
%endif                          ; images, caches - every one an int 13h target
    xor si, si
.pgo:
    push ax                     ; mem_claim_x.out pops it
    jmp short mem_claim_x.gran
mem_claimp_dma_x:
    push si
    push di
%ifdef MEM_ALIGN_CLASS
    mov di, MC_DISK
%else
    xor di, di
%endif
    mov si, cx                  ; the head, already paragraphs
    jmp short mem_claimp_x.pgo
mem_claimp_sd:                  ; ...and SI = the head, DI = the direction as
    push si                     ; the caller staged them (OSAPI_MEM_P, which
    push di                     ; decodes both out of its verb)
    jmp short mem_claimp_x.pgo

; the scan-and-publish itself; mem_claim above is the retry loop around it
;
; SI AND DI ARE PARAMETERS AND ARE PRESERVED, which they were not: both are
; staged into the globals below and then reused as scan scratch, and the
; epilogue restored only AX and CX. That is invisible on the first call and
; wrong on the SECOND - mem_claim's shed-and-retry re-enters with whatever the
; failed scan left, so the retry stages a record pointer as [mem_dir] (it
; allocates top-down instead of bottom-up) and another as [mem_dma] (it
; invents a 64KB-page constraint nobody asked for). The one path that needs
; the shed most is the one that could not use it: measured on a 256KB
; machine, a 75KB claim failed, shed the 63KB read-ahead window, and failed
; again against 95.5KB of contiguous free heap (SPEC.md 50.6.2).
mem_claim_1:
    push ax
    push cx
    push si
    push di
    push bp
    pushf
    cli                         ; the whole scan-and-publish, one window -
.ifoff:                         ; (a label, no byte: smallfrag's IF = 0 meter)
%ifdef MEM_EVICT
    call mem_evrank             ; (and the rank its scan may evict below,
%endif                          ; SPEC.md 50.6.13, inside the same window)
    mov [mem_dma], si           ; the operation's PARAMETERS included. The
    mov bp, di                  ; entries stage them in registers because a
                                ; global stored BEFORE the cli is another
                                ; task's to overwrite in the gap: a worker's
                                ; DMA head silently dropped, or a region
                                ; claim allocating from the wrong end. BP IS
                                ; THE DIRECTION for the rest of the scan
                                ; (0 = bottom up, MC_DMA_HI = top down): it
                                ; was a word of .bss, [mem_dir], read three
                                ; times at five bytes a test (size pass 9)

                                ; AX = PARAGRAPHS, a whole number of
                                ; granules and not zero: mem_claim_x.gran is
                                ; the one place that rounds and refuses a
                                ; silly size (SPEC.md 50.2.1). (The ceiling
                                ; the scan may not pass is [mem_top] for every
                                ; claim there is now - SPEC.md 50.6.1 - so it
                                ; is read where it is used)
    cmp si, 0x1000              ; ...and a head bigger than a 64KB page can
    ja .fail0                   ; never sit inside one (SI is still the head
                                ; [mem_dma] was stored from: a register
                                ; compare, two bytes under the memory one)

    mov di, mem_tab + MEM_MAX*MC_SIZE   ; this owner's share first
    mov cx, MEM_MAX             ; (MEM_OWNER_MAX): the table is a shared
    xor si, si                  ; resource and running it out stops packages
    xor dx, dx                  ; LOADING, so the app that wants a ninth
.own:                           ; claim pays, not the next app to ask for its
    sub di, MC_SIZE             ; first. The SAME walk finds the free record:
    cmp word [ss:di+MC_SEG], 0  ; it runs top down so the last free one it
    jne .used                   ; meets is the FIRST in the table, the one the
    mov dx, di                  ; separate walk that used to follow this one
    jmp short .ownext           ; took (a free record has no owner to count)
.used:
    cmp [ss:di+MC_OWN], bx
    jne .ownext
    inc si
.ownext:
    loop .own
    cmp si, MEM_OWNER_MAX
    jae .fail0
    mov di, dx                  ; DI = the free record, 0 = the table is full:
    or di, di                   ; refusing early costs nothing and keeps the
    jz .fail0                   ; scan simple

    MEM_DIR
    jnz .hi
    mov dx, [mem_base]          ; DX = candidate base
    jmp short .retry

.fail0:                         ; .fail is out of SHORT reach of the seven
    jmp .fail                   ; refusals above, so NASM was assembling each
                                ; of them as `jcc $+5 / jmp near .fail` - five
                                ; bytes where two will do. One trampoline, in
                                ; a spot nothing can fall into, and they are
                                ; two again. Re-measure it after any change to
                                ; this routine's length: a trampoline only pays
                                ; while it is itself in short reach.
.hi:
    mov dx, [mem_top]           ; the highest base that still fits
.below:                         ; (DX = an edge: the base AX paragraphs under
    sub dx, ax                  ; it, refused under the floor - .down's too)
    jc .fail0
    cmp dx, [mem_base]
    jb .fail0
.retry:
%ifdef MEM_ALIGN_CLASS
    test bp, MC_DISK            ; THE DISK CLASS (SPEC.md 50.2.1.1): a fourth
    jz .algok                   ; bump, beside the overlap and the page - a
    test dl, 31                 ; candidate off a 512-byte boundary goes UP to
    jz .algok                   ; the next one, or DOWN to the one below it,
    MEM_DIR                     ; monotonic like the other two, so the scan
    jnz .adn                    ; still terminates
    add dx, 31
    jc .fail0
.adn:
    and dl, 0xE0
    cmp dx, [mem_base]
    jb .fail0
.algok:
%endif
    cmp word [mem_dma], 0       ; the 64KB DMA-page test, when one was asked
    je .fit                     ; for (CX is dead here - .fit rebuilds it)
    mov cx, dx
    and ch, 0x0F                ; paragraphs into this 64KB physical page
    add cx, [mem_dma]
    cmp cx, 0x1000              ; the head has to END inside the same page
    jbe .fit
    mov cx, dx                  ; it straddles. Going UP, the next base that
    and cx, 0xF000              ; can work is the next page's floor...
    add cx, 0x1000
    jc .fail0                   ; ...past 1MB, so there is no next page
    MEM_DIR
    jz .dmago
    sub cx, [mem_dma]           ; ...and going DOWN, the highest base in THIS
    cmp cx, [mem_base]          ; page whose head still fits. Below the heap
    jb .fail                    ; floor means every lower page is too
.dmago:
    mov dx, cx
    jmp short .retry
.fit:
    mov cx, dx
    add cx, ax                  ; CX = candidate end
    jc .fail                    ; wrapped past 0xFFFF
    cmp cx, [mem_top]
    ja .fail

    mov si, MEM_FIRST           ; overlap scan: CX is the candidate end and
.scan:                          ; the only register free, so it doubles as
    call mem_next               ; the claim-end scratch and is rebuilt after
    jc .publish
%ifdef MEM_EVICT
    call mem_pg_cheap           ; A CACHE THIS CLAIM OUTRANKS IS NOT IN THE WAY
    jnc .scan                   ; (SPEC.md 50.6.13): the block lands where it
%endif                          ; would on a heap with no caches, and .publish
                                ; evicts what it lands on. CX is untouched, so
                                ; it is still the candidate end there
    cmp [ss:si+MC_SEG], cx         ; claim starts at/past our end: no overlap
    jae .scan
    mov cx, [ss:si+MC_SEG]
    add cx, [ss:si+MC_PARA]        ; CX = this claim's end
    cmp cx, dx
    jbe .nover                  ; claim ends at/before our start: ditto
    MEM_DIR
    jnz .down
    mov dx, cx                  ; overlap: restart just past this claim...
    jmp .retry
.down:                          ; ...or just BELOW it, coming down from the
    mov dx, [ss:si+MC_SEG]         ; top. Monotonic either way, so it terminates
    jmp .below                  ; (.hi's own five instructions, which this
                                ; spelled out a second time - kernel size
                                ; pass 16)
.nover:
    mov cx, dx                  ; rebuild the candidate end and carry on
    add cx, ax
    jmp short .scan

.publish:
%ifdef MEM_EVICT
    call mem_evict              ; [DX, DX + AX): the caches it lands on go
%endif                          ; first, owners told, under this same cli
%if MC_SEG != 0 || MC_PARA != 2 || MC_OWN != 4 || MC_DMA != 6 || MC_RLOC != 8 || MC_SIZE != 10
  %error "mem_claim_1 publishes the record as five words in order through ES:DI"
%endif
    push es                     ; publish the claim: the five words IN ORDER
    push ss                     ; through ES:DI = the record (LOW_SEG), six
    pop es                      ; bytes under five displaced SS stores (size
    cld                         ; pass 10). AX, DX and BX come back as they
    xchg ax, dx                 ; went in: DX is the base this answers, and
    stosw                       ; AX is popped below anyway
    xchg ax, dx                 ; MC_SEG = the base...
    stosw                       ; MC_PARA = the length...
    xchg ax, bx
    stosw                       ; MC_OWN = the owner...
    xchg ax, bx
    mov ax, [mem_dma]           ; MC_DMA = the page constraint it was granted
    or ax, bp                   ; under, with WHICH DOOR it came in through in
    stosw                       ; the top bit of the same word - the two being
                                ; the whole of where a later move may put it
                                ; (SPEC.md 50.3.2). BP IS that bit: 0 or
                                ; MC_DMA_HI, and a head is <= 0x1000
    xor ax, ax                  ; ...and MC_RLOC = 0: PINNED until the holder
    stosw                       ; says otherwise (SPEC.md 66.2). A record is
    pop es                      ; REUSED - freeing is one store to MC_SEG - so
%ifdef KERN_MEGA
    cmp byte [mega_on], 0       ; PROTECTED MODE: the record's pair (KERN-
    je .mpok                    ; MEGA-MEMORY-PLAN MC7.4), and no claim
    lea si, [di - MC_SIZE]      ; without one
    call MEGA_SEL_CODE:mega_mpnewf
    jc .mpno
    call mem_val                ; THE CLAIM'S VALUE IS ITS SELECTOR: every
    xchg ax, dx                 ; holder names it by the pair's data half
                                ; from here on, and a move is a rebase (AX
                                ; is .out's to pop: kern_mega size pass 3)
    jmp short .mpok
.mpno:
    and word [ss:si+MC_SEG], 0  ; (`and`, flags dead - pass 16)
    jmp short .fail
.mpok:
%endif
                                ; a stale handle here would let the compactor
                                ; move a new tenant's block and then call the
                                ; PREVIOUS tenant's proc to tell it about it.
                                ; DI walked: it is popped at .out
    SKIPF2                      ; ...over .fail's `xor dx, dx`: DX is the base
.fail:                          ; here, a segment above [mem_base] and so never
    xor dx, dx                  ; 0, and 0 on every refusal - so ONE compare
.pf:                            ; (smallfrag's IF = 0 meter: the window's end)
    popf                        ; after the shared popf IS the answer, CF = 1
    cmp dx, 1                   ; iff DX = 0 (kernel size pass 17, -1: the
.out:                           ; success arm's own popf / clc / jmp)
    pop bp
    pop di                      ; the parameters, so a RETRY re-enters with
    pop si                      ; the same ones (pop touches no flag, and CF
    pop cx                      ; is this routine's answer)
    pop ax
    ret

; -----------------------------------------------------------------------------
; mem_pg_own - owner -> the ONE kernel word that names that purgeable block
;
; The whole notification protocol (SPEC.md 50.6). Zeroing this word IS the
; notice, because a purgeable consumer's contract is that zero there already
; means "no buffer, do it the slow way" - a path it must already have and
; already test. An owner matching no row here simply keeps its block until it
; is freed properly, which is safe and is why the list ends in a 0 rather than
; an assertion.
;
; A ROW IS A RANGE, and that is what makes one cache per WINDOW possible
; (SPEC.md 11.96.3): the tag is a base, the consumer adds an ordinal to it,
; and the words it names are an array of that many. The lookup is therefore
; `d = owner - tag; if d < count then word = base + d*2` rather than an
; equality - unsigned, so a row whose tag is ABOVE the owner wraps high and
; fails the compare rather than matching backwards into somebody else's array.
;
; The stride is not a column because there is nothing for it to be: every
; purgeable owner word is a WORD, by the contract above.
; -----------------------------------------------------------------------------
PGO_TAG   equ 0                 ; word: the first owner this row answers for
PGO_BASE  equ 2                 ; word: -> its array of naming words
PGO_CNT   equ 4                 ; word: how many (1 = a plain tag)
PGO_SIZE  equ 6
section .text                   ; DATA, so back to the kernel segment
                                ; (SPEC.md 2.6 rule 1)


; -----------------------------------------------------------------------------
; The CLAIMANT'S FLOOR (SPEC.md 50.6.6): the level at and above which the task
; named beside it has asked that no cache be shed or dropped, and WHOSE it is.
; Set by OSAPI_MEM_FLOOR, read by mem_rank_bh, lifted by the package or by its
; teardown (mem_free_rec_x). In .text with real initialisers because -f bin
; zeroes no .bss and this is read before anything sets it - the default has to
; be "no floor", which is the behaviour every caller that has never heard of
; this had. ONE WORD, deliberately: the setter stores it in one instruction
; and the reader loads both halves in one, which is what makes the task stamp
; cost a compare and nothing else.
; -----------------------------------------------------------------------------
mem_pg_fl:
mem_pg_floor: db MEM_LVL_TOP    ; low byte: the floor. MEM_LVL_TOP = none
mem_pg_ftask: db 0              ; high byte: whose (sch_cur). Task 0 with the
                                ; default floor is a no-op, so this needs no
                                ; impossible value to start from


mem_pg_own:
    dw MEM_P_WSAVE, wm_su_segs,  MAX_WIN
    dw MEM_P_MSAVE, menu_sseg,   1
    dw MEM_P_DIRW,  dsk_rah_seg, 1
%ifdef KERN_MEGA
    dw MEM_P_RAHB,  dsk_rah_bnc, 1
%endif
mem_pg_fatwrow:                 ; NAMED: mem_pg_forget asks which ROW matched
    dw MEM_P_FATW,  dsk_fatwc,   MEM_P_FATW_N
    dw MEM_P_ICO,   ico_seg,     MEM_P_ICO_N
%ifdef FM_MSEL
    dw MEM_P_FLIST, fcp_lseg,    1
%endif
%ifdef MOD_CACHE
mem_pg_modrow:                  ; NAMED on kern_mega: mem_pg_forget's .mod arm
    dw MEM_P_MOD,   mod_tab,     MEM_P_MOD_N ; a kept module: its MODR_SEG
%endif                          ; (MODR_SEG = 0, so the row IS the word),
                                ; zeroed by the shed - and its slots already
                                ; read mod_gone, mod_drop having disarmed
                                ; them before the tag went on (SPEC.md 2.8.3)
%ifdef KERN_SMALL
mem_pg_viewrow:
    dw MEM_P_VIEW,  0,           MEM_P_VIEW_N
%endif                          ; ...and its PGO_BASE is 0 because this row's
                                ; naming word is not in a flat array of words:
                                ; FS_VSEG sits at FS_SIZE stride inside
                                ; fm_pool, and there is a second word - the
                                ; [fm_vseg] mirror - besides. The row is here
                                ; to be MATCHED; mem_pg_forget's `.view` arm
                                ; hands the owner to fmv_demote, which is what
                                ; MEM_P_FATW's `.fatw` arm already does and
                                ; for the same reason
    dw 0
%ifdef MEM_EVICT
; mem_evw - the words mem_evmv re-points when it MOVES a cache (SPEC.md
; 50.6.13.1), found by value: the icon store's, and each Disk window's
; listing - FS_VSEG in every fm_pool block and the [fm_vseg] mirror
mem_evw:
    dw fm_vseg, ico_seg         ; the MIRROR FIRST, index 0: mem_evmv's test
    dw dsk_rah_seg              ; ...and the read-ahead (SPEC.md 50.6.13.2):
                                ; one word, its table holds LBAs and lengths
                                ; and no address, so the word is all a move
                                ; has to re-point (dsk_rah_reloc's argument)
%assign mem_evw_i 0
%rep MEM_P_VIEW_N
    dw fm_pool + FS_VSEG + mem_evw_i*FS_SIZE
%assign mem_evw_i mem_evw_i+1
%endrep
mem_evw_end:
%endif
section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own. DS is still KERNEL_SEG,
                                ; so the DATA stays in .text at every toggle


; -----------------------------------------------------------------------------
; mem_shed_one - give up the CHEAPEST purgeable block this claimant outranks
; in:  BX = the owner being claimed FOR (mem_claim holds it across the retry)
; out: CF = 0 one was shed, CF = 1 there was nothing it may take
; clobbers: flags
;
; SPEC.md 50.6.4. It used to shed the first purgeable record in table order,
; which is two wrong answers at once: it could take a block MORE valuable than
; the thing being claimed - a window raise cache evicting the directory
; read-ahead window - and, given the choice, it took whichever happened to sit
; lower in mem_tab rather than whichever costs least to lose.
;
; So: one pass, remembering the lowest-priority record strictly below the
; claimant's own rank, and shed that. The rank comes out of BX because the tag
; IS the request (see the constants) - an ordinary claim's high byte is not in
; the purgeable range, so it ranks MEM_LVL_TOP and outranks every cache.
;
; A cache taking a cheaper cache cannot thrash in any way that matters, and
; that is a property of the LEVELS being honest rather than of this routine:
; whatever it takes is by definition cheaper to rebuild than what it is
; taken for.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; mem_rank_bh - the claimant's purgeable rank (module internal)
; in:  BH = an owner word's high byte
; out: AL = BH when that is a cache level, MEM_LVL_TOP when it is an ordinary
;      claim - which is every high byte outside the range, 0xFF and instance
;      slots alike
; clobbers: AL, flags
;
; SPEC.md 50.6.4's ladder, in ONE door. mem_shed_one and mem_compact both need
; it and mem_compact's own comment said so while keeping a second copy:
; "putting that rule in one door and not the other is how 50.6.4 gets undone".
;
; ...AND THE CALLER'S OWN FLOOR IS APPLIED HERE FOR THE SAME REASON (SPEC.md
; 50.6.6). A claimant may declare a level it will not shed at or above -
; "compact the disk cache, do not destroy it" - and that is arithmetic on
; exactly this number: the rank a claimant scans with is min(its own rank,
; its floor). Putting it in this door rather than at the two call sites means
; the SHED and the COMPACTOR'S DROP honour it by construction, which is the
; whole of what 50.6.4 was written to keep true.
; -----------------------------------------------------------------------------
mem_rank_bh:
    mov al, bh
    cmp al, MEM_PG_MIN
    jae mem_rank_top.floor      ; a cache level - or 0xFF, which IS the top, so
mem_rank_top:                   ; the range needs one compare and not two.
    mov al, MEM_LVL_TOP         ; mem_rank_top: an ORDINARY claim's rank net
.floor:                         ; of the floor, which is what BH = MEM_LVL_TOP
                                ; gave its three callers for a `mov bh` each,
                                ; BH being dead at all of them (kernel size
                                ; pass 16, -2 a site)
    push bx                     ; THE FLOOR IS THE RUNNING TASK'S OR IT IS NOT
    mov bx, [mem_pg_fl]         ; APPLIED. BL = the floor, BH = whose: mem_claim's
    cmp bh, [sch_cur]           ; retry loop is not a no-switch window - it
    jne .keep                   ; cannot be, because mem_compact deliberately
    cmp al, bl                  ; DROPS [sch_lock] around a park - so a floor
    jbe .keep                   ; held in a global across it is visible to any
    mov al, bl                  ; other task that claims in the gap, and what
.keep:                          ; that task would get is a refusal where the
    pop bx                      ; heap had room: the invisible direction
    ret                         ; (SPEC.md 50.3's own rule). Stamping the owner
                                ; makes the race impossible rather than
                                ; unlikely, for one byte and one compare

mem_shed_one:
    call kentc_di               ; KENT: push ax..di





    pushf
    cli
    call mem_rank_bh            ; AL = the claimant's own rank, which is what
    xor di, di                  ; DI = the best candidate so far, 0 = none
                                ; the scan is seeded with, so that only
                                ; STRICTLY cheaper records win
    mov si, MEM_FIRST
.scan:
    call mem_next
    jc .done
    mov dl, [ss:si+MC_OWN+1]
    cmp dl, MEM_PG_MIN          ; not a cache at all: never takeable
    jb .scan
    cmp dl, al                  ; at or above the best so far (which starts at
    jae .scan                   ; the claimant's rank): leave it
    call mem_fatw_dirty         ; ...and never the FAT window somebody is
    jc .scan                    ; part-way through writing (SPEC.md 18.8.4) -
                                ; nor, on kern_small, the listing a mount is
                                ; aimed at (BR-2, the same call)
    mov al, dl                  ; a new cheapest
    mov di, si
    jmp short .scan
.done:
    or di, di
    jz .none
    mov bx, [ss:di+MC_OWN]
    call mem_pg_forget          ; the owner is told BEFORE the block goes, so
                                ; there is no window in which the word names
                                ; memory somebody else already holds
%ifdef KERN_MEGA
    xchg si, di
    MEM_MP mem_mpfree
    xchg si, di
%endif
    and word [ss:di+MC_SEG], 0  ; (`and`, flags dead - pass 16)
.none:
    popf
    cmp di, 1                   ; CF = 1 exactly when nothing was takeable
    jmp kretc_di                ; DI, SI, DX, CX, BX, AX: kentc_di's frame,
                                ; SI BEFORE DX - the pair was crossed here
                                ; once, and SI is mem_claim_x's PARAMETER
                                ; (SPEC.md 50.6.4.1): the shed-and-retry
                                ; restaged the caller's DX as [mem_dma]. The
                                ; three pops it spelled out before a jump to
                                ; kretc_cx were kretc_di's own three (kernel
                                ; size pass 16, -3)

; mem_pg_forget - zero the word mem_pg_own names for owner BX
; preserves every register and the flags
;
; THE ROW IS WALKED WITH `lodsw` (kernel size pass 21, -3; kern_mega -4): its
; tag, and two more past the base and the count to the next row - so at .hit
; SI is the row PLUS PGO_BASE, which every arm below compares and reads at.
; DF = 0 on entry, SPEC.md 1 rule 3: no caller is an ISR
%if PGO_TAG != 0 || PGO_BASE != 2 || PGO_SIZE != PGO_BASE + 4
  %error "mem_pg_forget walks a mem_pg_own row as three lodsw: tag, base, count"
%endif
mem_pg_forget:
    pushf
    push ax
    push bx
    push cx
    push si
    mov si, mem_pg_own
.lp:
    lodsw                       ; AX = PGO_TAG, SI -> PGO_BASE
    or ax, ax
    jz .out
    mov cx, bx
    sub cx, ax                  ; d = owner - tag, UNSIGNED: a row above the
    cmp cx, [si+PGO_CNT-PGO_BASE] ; owner wraps high and fails this compare
    jb .hit
    lodsw                       ; ...past PGO_BASE and PGO_CNT
    lodsw
    jmp short .lp
.hit:                           ; (SI = the row + PGO_BASE)
%ifdef KERN_SMALL
    cmp si, mem_pg_viewrow + PGO_BASE ; ...and a DISK WINDOW'S CACHE has two as well
    je .view                    ; (SPEC.md 22.1), for the reason in the table
%endif                          ; above. The ROW that matched says which
    cmp si, mem_pg_fatwrow + PGO_BASE ; A FAT WINDOW HAS MORE NAMING WORDS THAN THIS
    je .fatw                    ; PROTOCOL CARRIES (SPEC.md 18.8.4): the LIVE
                                ; one is also [dsk_fatseg], which every access
                                ; reads, and [dsk_fatw0], which says what is
%ifdef DSK_WANT_ICONS
    cmp bx, MEM_P_ICO           ; ...AND SO DOES THE ICON STORE (SPEC.md
    je .ico                     ; 25.9.5): [ico_n] beside it says how many rows
%endif                          ; it holds, and 54.7.4's guard against a stale
                                ; ASSOC.DAT stamp is a compare on that byte -
                                ; so leaving it set made the guard inert and
                                ; the next mount paid a sector per package.
                                ; MEM_P_ICO_N is 1, so this is one compare and
                                ; needs no range
    shl cx, 1                   ; a word per entry (see the header: there is
    add cx, [si]                ; no stride column because there is nothing
%ifdef MOD_CACHE                ; for it to be)
%ifdef KERN_MEGA
    cmp si, mem_pg_modrow + PGO_BASE ; ...AND A KEPT MODULE ON kern_mega (SPEC.md
    je .mod                     ; 2.8.3.3) is a POOL PAIR: its two selectors,
%endif                          ; and DESK.DRV's library, go with the word -
%endif                          ; asked HERE, past the sum both want (kern_mega
                                ; size pass 3, -4; the rows are distinct, so
                                ; the order of the questions is no answer's)
    mov si, cx
    and word [si], 0            ; resident - and dsk_fat_window believing that
    jmp short .out              ; returns WITHOUT loading, so the reads and
.fatw:                          ; writes after it land in whatever claim owns
    call dsk_fatw_demote        ; those paragraphs now. So the disk layer is
                                ; handed the owner and clears the word itself
%ifdef DSK_WANT_ICONS
    jmp short .out
.ico:
    call ico_demote
%endif
%ifdef KERN_SMALL
    jmp short .out
.view:
    call fmv_demote             ; ...and the file manager likewise, BX = owner
%endif
%ifdef MOD_CACHE
%ifdef KERN_MEGA
    jmp short .out
.mod:                           ; mx_shedf (a kept POOL pair) or mem_shed_one
                                ; (a kept image left below 1MB, a mem_tab
                                ; record). CX = 2 x the id: the row's MODR_SEG
    push dx
    push di
    mov bx, cx                  ; BX = the row, mod_free_row's input: the
    call mod_free_row           ; slots (already mod_gone's) to mod_gone, the
    pop di                      ; word zeroed, and mega_hifreef - the block and
    pop dx                      ; BOTH halves of the pair - and DESK.DRV's
                                ; library selector. mx_shedf's own mx_freef
                                ; after this finds the block gone and refuses,
                                ; which it does not read. A LOW one's
                                ; mem_free_x refuses instead (the record is
                                ; the kept tag's, not MEM_K_MOD's) and
                                ; mem_shed_one frees it and its pair after
%endif
%endif
.out:
    pop si
    pop cx
    pop bx
    pop ax
    popf
    ret

%ifdef KERN_MEGA
; -----------------------------------------------------------------------------
; mx_shedf - FAR, from mx_alloc's refusals (`.mega`, mx_shed): mem_shed_one's
; rule for the POOL above 1MB (KERN-MEGA-MEMORY-PLAN MC1), whose blocks have
; no mem_tab record. The cheapest kernel cache (MX_KOWN with MX_FPURGE, its
; tag in MX_AUX) strictly below the claimant's rank is forgotten - its owner
; told first, through the same mem_pg_forget, so no word ever names freed
; memory - and its block and selector freed (mx_free, whose mx_unsel takes
; MX_SEL). Never the FAT window part-way through a write (mem_fatw_dirty's
; test, against the selector the window lives under).
; in:  BH = the claimant's rank byte (mem_rank_bh's input: a cache tag's high
;      byte, anything else the top). DS = KDATA, under mx_alloc's [sch_lock]
; out: CF = 0 one was shed, CF = 1 there was nothing it may take
; clobbers: nothing else
; -----------------------------------------------------------------------------
mx_shedf:
 cpu 286                        ; (protected mode only: its one caller is
    pusha                       ; mx_shed, in `.mega`. One pusha for six
 cpu 8086                       ; pushes, four bytes deeper - kern_mega size
                                ; pass 3, -10 with the popa)
    push es
    pushf
    cli
    call mem_rank_bh            ; AL = the rank a cache must be below
    MXT_ESR cx                  ; ES = the tables' tail (kern_mega size
    xor di, di                  ; pass 2). DI = the cheapest so far, 0 = none
    mov si, mx_tab
.scan:
    cmp word [es:si+MX_KB], 0
    je .n
    cmp byte [es:si+MX_OWN], MX_KOWN
    jne .n
    test byte [es:si+MX_FL], MX_FPURGE
    jz .n
    mov dl, [es:si+MX_AUX+1]    ; its level
    cmp dl, al
    jae .n                      ; at or above the best so far
    cmp word [dsk_fatd0], 0xFFFF
    je .take                    ; nothing is dirty anywhere
    mov bx, [es:si+MX_SEL]
    cmp bx, [dsk_fatseg]
    je .n                       ; ...and this is the window it is dirty in
.take:
    mov al, dl
    mov di, si
.n:
    add si, MX_BLKSZ
    cmp si, mx_tab_end
    jb .scan
    or di, di
    jz .none
    mov bx, [es:di+MX_AUX]
    call mem_pg_forget          ; the owner first (every register kept)
    mov ax, [es:di+MX_OFF]      ; DX:AX = the block's linear base: its KB
    mov cx, 1024                ; x 1024 in one mul where two shift pairs
    mul cx                      ; were (kern_mega size pass 3, -5)
    add dx, MEGA_XPOOL >> 16
    mov bl, MX_KOWN
    call MEGA_SEL_CODE:mx_freef ; the block, and its selector with it
.none:
    popf
    cmp di, 1                   ; CF = 1 exactly when nothing went
    pop es
 cpu 286
    popa
 cpu 8086
    retf

; mem_ishidx / mem_ishiax - MEGA_ISHI dx / MEGA_ISHI ax for a `.cold` site, as a
; NEAR call (kern_mega size pass 2: seventeen bytes inline, three here): CF = 0
; the value is a POOL selector, CF = 1 anything else, every value in real
; mode among them. mem_ishidx keeps every register; mem_ishiax clobbers AX
; (mega_ishif's contract), so a site that needs AX banks it
mem_ishidx:
    push ax
    mov ax, dx
    call mem_ishiax
    pop ax
    ret
mem_ishiax:
    cmp byte [mega_on], 0
    stc
    je mem_mpfree.n
    call MEGA_SEL_CODE:mega_ishif
    ret

; mem_cselc - MEGA_CSELTOP for MEGA_PCALLC (kernel.asm): the word UNDER the
; return address, a 512-aligned DATA segment, becomes its CODE alias - in
; protected mode, when it is an LDT selector; real mode and a GDT selector
; leave it alone. Every register and FLAGS kept. Twenty-five bytes inline,
; three here (kern_mega size pass 2)
mem_cselc:
    push bp
    mov bp, sp
    pushf
    cmp byte [ss:mega_pm], 0    ; (.cold names no CS data: KDATAR_C's flag)
    je .rm
    test byte [bp+4], 4         ; (BP addresses SS by default: no ss:
    jz .rm                      ; prefix - kern_mega size pass 3, -2)
    sub word [bp+4], 8
.rm:
    popf
    pop bp
    ret

; mem_kdatac - KDATAR_C ax as a near call: AX = the kernel's data segment, its
; data alias in protected mode. FLAGS clobbered, as KDATAR_C's are
mem_kdatac:
    KDATAR_C ax
    ret

; mem_mpfree / mem_mpmove / mem_mpsync - MEM_MP's three steps (SI = the
; record), in protected mode only: twelve bytes inline, three here. Every
; register kept, as mega_mp*f keep them
mem_mpmove:
    cmp byte [mega_on], 0
    je mem_mpfree.n
    call MEGA_SEL_CODE:mega_mpmovef
    ret
mem_mpsync:
    cmp byte [mega_on], 0
    je mem_mpfree.n
    call MEGA_SEL_CODE:mega_mpsyncf
    ret
mem_mpfree:
    cmp byte [mega_on], 0
    je .n
    call MEGA_SEL_CODE:mega_mpfreef
.n:
    ret
%endif

; -----------------------------------------------------------------------------
; mem_next - SI = the next LIVE record of mem_tab after SI (module internal)
; in:  SI = a record, or MEM_FIRST to start a walk from the top of the table
; out: CF = 0 and SI = the next record whose MC_SEG is not 0; CF = 1 the
;      table is done (SI is then past its end)
; clobbers: nothing else (flags)
;
; THE WALK THE CLAIM MAP'S READERS ALL WROTE OUT (size pass 9): `mov si,
; mem_tab / mov cx, MEM_MAX / .scan: cmp word [ss:si+MC_SEG], 0 / je .next /
; ... / .next: add si, MC_SIZE / loop .scan` was seventeen bytes and a CX at
; every one of them, where `call mem_next / jc .done` and a `jmp short` back
; is seven and no CX. Cold, every caller: a claim, a free, a shed, a walk the
; Task Manager asks for - none of them is per frame.
; -----------------------------------------------------------------------------
MEM_FIRST equ mem_tab - MC_SIZE ; (wraps below 0 harmlessly: the add brings it
                                ; back to mem_tab and the carry is not read)
mem_next:
    add si, MC_SIZE
    cmp si, mem_tab + MEM_MAX*MC_SIZE
    cmc                         ; CF = 1 once SI is past the last record
    jc .out
    cmp word [ss:si+MC_SEG], 0  ; CF = 0: no unsigned word is below 0
    je mem_next                 ; a free record - skip it
.out:
    ret

; -----------------------------------------------------------------------------
; mem_runfree - is the paragraph run [CX, DI) clear of every live claim?
; in:  CX = first paragraph, DI = one past the last, [mem_skip] = a record to
;      ignore (0 = ignore none)
; out: CF = 0 the run is free, CF = 1 something is in it
; clobbers: nothing else (flags)
; -----------------------------------------------------------------------------
mem_runfree:
    push ax
    push si
    mov si, MEM_FIRST
.next:
    call mem_next
    cmc                         ; the table is done: CF = 0, the run is free
    jnc .out
    cmp si, [mem_skip]
    je .next
%ifdef MEM_EVICT
    call mem_pg_cheap           ; a cache the grower outranks is room (SPEC.md
    jnc .next                   ; 50.6.13): mem_regrowp evicts it if it lands
%endif                          ; there, and set the rank before asking
    mov ax, [ss:si+MC_SEG]
    cmp ax, di
    jae .next                   ; it starts at or past our end
    add ax, [ss:si+MC_PARA]
    cmp cx, ax                  ; ...and it ends past our start: overlap,
    jae .next                   ; and CF = 1 as it falls out
.out:
    pop si
    pop ax
    ret

; -----------------------------------------------------------------------------
; mem_hifit - the HIGHEST free run of AX paragraphs
; in:  AX = paragraphs
; out: CF = 0 and CX = its base; CF = 1 nothing that big is free
; clobbers: CX (the output), CF
;
; Highest and not lowest on purpose: the one caller is a claim being GROWN,
; and a block at the top has the rest of the heap's free space above it, so
; the next grow extends in place instead of moving again. The low holes stay
; where they are for claims that are not growing.
;
; The only candidate bases worth trying are the heap's floor and the end of
; each live claim - a gap starts at one of those or nowhere - so this is
; MEM_MAX candidates against MEM_MAX claims, not a walk of the heap.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; mem_dmaok - would a block based at CX keep [mem_dma] paragraphs inside one
;             64KB physical page? (module internal)
; in:  CX = candidate base, [mem_dma] = the head in paragraphs (0 = no rule)
; out: CF = 0 fine; CF = 1 it would straddle
; clobbers: nothing else (flags)
;
; mem_claim's scan does this inline because it also has to BUMP to the next
; page floor; mem_hifit only has to reject. It is INLINED there now, its one
; caller (size pass 9), and it lost its "no rule" test on the way: with
; [mem_dma] = 0 the sum is CX's offset into its page, at most 0x0FFF, which
; never reaches 0x1001 - so the general compare already answers "fine".
; -----------------------------------------------------------------------------

mem_hifit:
    push ax
    push bx                     ; (no DX: nothing here writes it, mem_runfree
    push di                     ; included - banked until size pass 10)
    push si
    xor bx, bx                  ; BX = best base so far, 0 = none
    mov [mem_skip], bx          ; ...and a destination may overlap nothing at all
    mov si, MEM_FIRST           ; SI = the claim walk, mem_next's (mem_runfree
    mov cx, [mem_base]          ; banks its own); the first candidate is the
.cand:                          ; heap's floor
    mov di, cx
    add di, ax
    jc .step                    ; wrapped
    cmp di, [mem_top]
    ja .step
    call mem_runfree
    jc .step
%ifdef MEM_ALIGN_CLASS
    cmp byte [mem_dsk], 0       ; a DISK claim moving (SPEC.md 50.2.1.1): an
    je .anyb                    ; unaligned candidate is skipped rather than
    test cl, 31                 ; bumped - this only has to reject, as the
    jnz .step                   ; page test below does
.anyb:
%endif
    mov di, cx                  ; mem_dmaok, inlined: a constrained block may
    and di, 0x0FFF              ; not straddle a 64KB page here any more than
    add di, [mem_dma]           ; at its first claim. DI (the run's end) is
    cmp di, 0x1001              ; dead once mem_runfree has answered, and the
    jae .step                   ; head has to END inside the same page
    cmp cx, bx
    jbe .step
    mov bx, cx                  ; a higher one that fits
.step:                          ; ...then the end of each LIVE claim: mem_next
    call mem_next               ; skips a free record, which has no end to
    jc .done                    ; try, and stops at the table's (kernel size
    mov cx, [ss:si+MC_SEG]      ; pass 21: the walk was spelled out here with
    add cx, [ss:si+MC_PARA]     ; BX, -6; each candidate's mem_runfree is a
    jmp short .cand             ; whole walk of its own, so a call more a
.done:                          ; record is noise beside it)
    mov cx, bx
    cmp bx, 1                   ; CF = 1 exactly when BX = 0: nothing that big
                                ; was free (kernel size pass 16, -2 against
                                ; `or`, a branch and `stc`)
    pop si
    pop di
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; mem_bcopy - move CX paragraphs from segment SI to segment DI
; in:  SI = source base segment, DI = destination base segment, CX = paragraphs
; out: nothing; preserves every register but DX, which is the chunk
;      direction on the way out (0 forward, 1 backward), and SI, which is
;      spent: both callers reload it at once (a `pop si` after each call),
;      so it is not banked (kernel hot-paths pass 1, size: -2)
;
; Segment-stepped, 1KB at a time, so a block bigger than 64KB moves without a
; 16-bit offset ever binding - the dskw_rdata idiom (SPEC.md 18.4.1). The two
; blocks MAY overlap, and which way decides both the order the chunks are taken
; in and the direction of the copy inside one; see the note on the ascending
; arm below.
; -----------------------------------------------------------------------------
mem_bcopy:
    push ax
    push cx
    push di
%ifdef MEM_EVICT
    inc byte [sch_lock]         ; kern_small: THE COPY RUNS AT IF = 1 UNDER
    sti                         ; THE SCHEDULER LOCK (SPEC.md 50.6.13.2).
.ifon:                          ; (labels, no byte: smallfrag's IF = 0 meter)
                                ; Both callers are IF = 0 windows with the
                                ; heap mid-operation, and only a TASK could
                                ; see that - no ISR claims, frees or reads a
                                ; heap record or a cache this moves - so an
                                ; interrupt is serviced and no task runs: the
                                ; compactor's own terms on kern_big. A 13.5KB
                                ; read-ahead is ~35 ms of copy, and an 8250
                                ; holds ONE byte, 8.3 ms at 1200 baud
%endif
    cld                         ; DF is 0 except inside .uchunk below
    xor dx, dx                  ; a forward chunk starts at its first word
    cmp di, si
    ja .up                      ; destination above source: see below
.chunk:
    jcxz .done
    call mem_bcut
    call mem_bpara
    add si, ax                  ; ...and both bases step by what moved
    add di, ax
    jmp short .chunk
.done:
%ifdef MEM_EVICT
.ifoff:
    cli                         ; IF = 0 again, as both callers' windows are,
    dec byte [sch_lock]         ; before the lock goes (dec writes no CF:
%endif                          ; mem_evmv reads it)
    pop di
    pop cx
    pop ax
    ret

    ; DESTINATION ABOVE SOURCE, which is the descending pass's move and the one
    ; case a plain forward copy gets wrong. The banner is right that mem_hifit's
    ; destination cannot overlap its source - but the compactor's destination
    ; comes from the FILL POINT and not from mem_hifit, and a block sliding up
    ; into a gap SMALLER than itself overlaps its own source.
    ;
    ; BOTH HALVES ARE NEEDED AND NEITHER IS SUFFICIENT. Taking the chunks from
    ; the TOP stops one chunk's destination landing on the NEXT chunk's source;
    ; running the copy backwards inside a chunk stops it landing on its OWN. A
    ; shift of a megabyte needs the first, a shift of one paragraph the second.
    ;
    ; CAPPING THE CHUNK AT THE SHIFT would remove the second - a chunk no
    ; longer than the distance it travels cannot overlap itself - and it is
    ; refused on speed: the shift is the hole above the claim, so a 16-paragraph
    ; hole under an 18KB driver image would copy it in 1,152 passes of 256
    ; bytes. mem_bpara's fixed cost is ~250 clocks, which is 60 ms of overhead
    ; on a 4.77 MHz 8088 against 49 ms of copying - and the pass this runs in is
    ; already the machine's last resort before refusing a claim.
.up:
    add si, cx                  ; both bases to one past their last paragraph
    add di, cx
    inc dx                      ; ...and every chunk from here runs backwards
.uchunk:
    jcxz .done
    call mem_bcut
    sub si, ax                  ; ...then DOWN by this chunk, so the HIGHEST
    sub di, ax                  ; one is the one that moves first
    std                         ; ...and the chunk itself runs backwards
    call mem_bpara
    cld                         ; DF back to 0, which the whole kernel assumes
    jmp short .uchunk           ; (CLAUDE.md's register discipline)

; mem_bcut - AX = the next chunk, and CX loses it (module internal)
; in:  CX = paragraphs left; out: AX = min(CX, 64) - 64 paragraphs is 1KB, the
;      pass size both directions take - and CX -= AX
mem_bcut:
    mov ax, 64
    cmp cx, ax
    jae .last
    mov ax, cx
.last:
    sub cx, ax
    ret

; mem_bpara - copy AX paragraphs from segment SI to segment DI (module
;             internal). DX = 0 walks it forwards from the first word; DX != 0
;             backwards from the last, and the caller has set DF to match.
;             Preserves every register; the caller owns the overlap argument
;             above, and this is where BOTH of its answers land.
mem_bpara:
%ifdef KERN_MEGA
    cmp byte [mega_on], 0       ; PROTECTED MODE: the same chunk, linearly -
    je .rm                      ; a paragraph is not a selector (KERN-MEGA-
    call MEGA_SEL_CODE:mega_bparaf ; MEMORY-PLAN MC7.4)
    ret
.rm:
%endif
    push cx
    push si
    push di
    push ds
    push es
    mov ds, si
    mov es, di
    mov cx, ax
    shl cx, 1                   ; paragraphs -> words (x16 bytes / 2)
    shl cx, 1
    shl cx, 1
    xor si, si
    or dx, dx
    jz .go
    mov si, cx                  ; ...or the LAST word, which is where a chunk
    shl si, 1                   ; whose destination overlaps its own source has
    dec si                      ; to start (the flags are nobody's: two decs
    dec si                      ; are a byte under `sub si, 2`)
.go:
    mov di, si
    rep movsw
    pop es
    pop ds
    pop di
    pop si
    pop cx
    ret

; =============================================================================
; HEAP COMPACTION (SPEC.md 66)
;
; The data arena is first fit from the bottom (SPEC.md 50.2), so over a long
; session it fills with holes: a claim freed between two live ones leaves a
; run nothing that big will fit in, and `mem_avail` reports a healthy TOTAL
; over a largest RUN that refuses a 116KB module (docs/FIELD-NOTES.md 2).
; Compaction slides the movable claims down against each other and gives the
; middle of the heap back in one piece.
;
; WHY IT IS NOT A WORD POKE. SPEC.md 50.6's purgeable contract - one kernel
; word names the block, and a zero in it already means "do it the slow way" -
; is the obvious mechanism to borrow, and it is not enough for either consumer
; that matters. The Disk window's view cache has TWO naming words, FS_VSEG in
; the state block and the [fm_vseg] global "every reader looks at"; Tracker
; normalises a base segment per sample off its module base and never reads
; [trk_modseg] again after load. So a move NOTIFIES, through the holder's own
; dispatcher, and the holder puts its own derived state right.
;
; WHAT MAY MOVE is one predicate, mem_can_move, and the default is PINNED -
; a claim moves only if its holder has declared a relocation proc. That is
; what makes this safe to adopt one claimant at a time rather than all at
; once, and it is why nothing in the tree changed behaviour on the commit
; that introduced it.
;
; THE THREE CONTEXTS THAT CAN HOLD A POINTER INTO A BLOCK, and what bounds
; each - the whole safety argument, and the reason a wrong one here is silent
; memory corruption rather than a crash:
;
;   OTHER TASKS      [sch_lock], raised across the moves, which pauses task
;                    switching while the tick keeps running - dsk_xfer's own
;                    bargain for exactly this (SPEC.md 18.9). It does NOT
;                    reach a task already suspended mid-access, so a claim
;                    whose owner has a live worker moves only once that
;                    worker has PARKED (SPEC.md 66.5, inst_seg_parked).
;   INTERRUPTS       not bounded by sch_lock at all, so a block a chip is
;                    armed on is pinned by its holder never declaring it
;                    (SPEC.md 66.4.2): MC_DMA is a PLACEMENT rule mem_cp_dest
;                    honours, not a pin. A driver IMAGE, whose ISR runs out
;                    of it, moves at IF = 0.
;   THE CALLER       mem_claim compacts only for the UI task or a window
;                    callback (a worker's claim is served first fit alone,
;                    never compacted for or shed for - SPEC.md 66.3.1),
;                    so the caller may itself be a holder deeper in its own
;                    frame - menu_drop holds the save-under across a whole
;                    menu, and a menu command can claim. Bounded by the
;                    holder's own discipline, which is SPEC.md 66.3 rule 2:
;                    re-read your base at each use, and never carry a derived
;                    pointer across a claim. menu_drop already obeys it.
; =============================================================================

; -----------------------------------------------------------------------------
; mem_can_move - may the compactor relocate this claim? (module internal)
; in:  SI = record pointer
; out: CF = 0 movable, CF = 1 pinned
; clobbers: nothing else (flags)
;
; ONE routine decides, and every rule that pins a block lives in it - the
; `dsk_xfer` reads-the-class-while-BX-is-still-the-row discipline. Some of
; the tests below can never fire on a correctly-behaved holder - nothing
; declares a module image movable, for one - and they are here because
; "no caller does that" is not the same statement as "this cannot happen",
; and the failure it would buy is the worst one this tree can ship.
; -----------------------------------------------------------------------------
%ifdef OS88_COMPACT
mem_can_move:
%ifdef NOCOMPACT
    stc                         ; make HEAPCOMPACT=0: nothing can move on this
    ret                         ; build, so mem_avail's plan must model the
                                ; heap it really has (SPEC.md 66.8)
%endif
    push ax
    push bx
    push di
    cmp word [ss:si+MC_RLOC], 0
    je .pin                     ; the default: nobody declared it movable
                                ;
                                ; MC_DMA IS NOT TESTED HERE ANY MORE, and the
                                ; sentence it used to carry - "a bus master's,
                                ; and unrelocatable in principle" - was wrong
                                ; on both halves (SPEC.md 66.4.2). The field is
                                ; a PLACEMENT constraint: the 64KB-page-safe
                                ; head in paragraphs, which mem_cp_dest now
                                ; honours exactly as mem_claim's own scan does,
                                ; and mem_regrow's path 3 has relocated one of
                                ; these page-safely since before compaction
                                ; existed. Of the four MC_DMA claims in the
                                ; tree only the Sound Blaster's ring has a chip
                                ; armed on it, and what keeps that one still is
                                ; the same thing that keeps every other claim
                                ; still: nobody declared it
    call mem_in_xfer            ; ...and the block a DISK TRANSFER is reading
    jc .pin                     ; into, which the kernel is holding a pointer
                                ; into on its own stack (SPEC.md 66.3 rule 5)
    mov bx, [ss:si+MC_OWN]      ; A PURGEABLE CACHE MOVES IF IT DECLARED A
                                ; PROC, AND IS PINNED IF IT DID NOT - which is
                                ; the rule every other claim is under, and the
                                ; MC_RLOC test at the top of this routine has
                                ; already applied it. (A range test on BH
                                ; stood here after the refusal went, with
                                ; both arms and the fall-through all landing
                                ; on .notpg: ten dead bytes, taken out in
                                ; kernel size pass 8.) What stood here was a
                                ; BLANKET refusal that overrode a declaration
                                ; (SPEC.md 50.6.7), on three reasons that have
                                ; each stopped being true:
                                ;
                                ;   "mem_claim's loop already reaches the same
                                ;    room by SHEDDING it one step later" - not
                                ;    for a claimant with a FLOOR (50.6.6). A
                                ;    floor is a promise not to shed at or above
                                ;    a level, so for that claimant the block is
                                ;    a pure wall and the shed is not available
                                ;    at all
                                ;   "a 63KB block with a 64KB page head cannot
                                ;    be packed tight" - the window is 32KB
                                ;    (18.95.6) and claims no head at all
                                ;    (18.95.7)
                                ;   "its contents are disposable, so a
                                ;    relocation would copy 63KB to preserve
                                ;    nothing" - it preserves them, and the
                                ;    alternative it was weighed against was a
                                ;    shed, which loses them. 32KB of memcpy is
                                ;    ~86 ms against up to seven ~400 ms fills
                                ;
                                ; A cache that declares nothing is still pinned
                                ; by MC_RLOC, so the other three are unmoved
                                ; and reach mem_cp_drop exactly as before.
.notpg:
    cmp bx, MEM_K_DRV
%ifdef OS88_DRIVERS
    je .drvimg                  ; A DRIVER IMAGE MAY MOVE (SPEC.md 66.6.3) -
                                ; it is a CS, and a CS moves when nothing
                                ; anywhere refers to it, which is 66.6.1's rule
                                ; applied to the other kind of CS on the heap
%else
    je .pin                     ; kern_small loads no driver at all (kernel.asm
%endif                          ; defines OS88_DRIVERS for KERN_BIG alone), so
                                ; it carries none of 66.6.3 either
    cmp bx, MEM_K_MOD           ; an on-demand module's is still a CS nothing
    je .pin                     ; asks about (SPEC.md 2.8). The boot overlay
                                ; was a third of these until SPEC.md 2.9.6 put
                                ; it in stage 2's blob, where it is not a claim
                                ; at all and there is nothing to pin
    cmp bx, INST_MAX
    jae .notslot
    call mem_is_region          ; an instance slot owns a package's REGION and
    jnc .ok                     ; a built-in's data claims alike, and only the
                                ; first of those is a CS - and a CS may move
                                ; when nothing anywhere refers to it (SPEC.md
                                ; 66.6.1). MEM_FRAMELESS, INLINED (size pass
                                ; 9 - this was its one caller; its header below
                                ; carries the reasons for every test, and AX,
                                ; BX and DI are this routine's to spend, .cf
                                ; restoring all three):
.frameless:                     ; (mem_can_move.frameless: the name SPEC.md
                                ; 66.6.1 and 66.4.3.2 use for this predicate)
                                ; DI = the slot's record: mem_is_region's,
                                ; which looked it up (kernel size pass 21:
                                ; the second `mov ax, bx` / KDOOR inst_ptr, -5)
    cmp byte [di+I_TASK], 0xFF
    je .fmseg                   ; no worker at all: SPEC.md 66.6.1's own case
    shl bx, 1                   ; IT OWNS A WORKER: without a declared restart
    cmp word [bx+inst_restart], 0   ; point (SPEC.md 66.6.2) this is a hard
    je .pin                     ; pin, asked BEFORE the running/parked question
.fmseg:
    mov bx, [di+I_SPTR]         ; the segment the package runs in = the claim's
    cmp bx, [ld_base]           ; base (SPEC.md 66.6.1.2)
    je .pin                     ; the loader is standing in it
    cmp word [mem_cp_self], 0   ; THE WHAT-IF (SPEC.md 66.4.3.2) excuses both
    jne .ok                     ; remaining tests
    call mem_in_nest            ; a callback is standing in the REGION
    jc .pin
    jmp short .busy             ; ...and is its worker running: the question a
                                ; package's DATA claim asks, the same body
.notslot:
    cmp bh, 0xFF
    je .ok                      ; a kernel tag: its proc is the kernel's own
    ; A CHIP MAY BE POINTING AT IT (SPEC.md 66.6.4) - AND THE DRIVER THAT
    ; ARMED IT SAYS SO. This used to pin EVERY MC_DMA head whenever ANY driver
    ; had a worker ([drv_wcnt]), which froze the parts carves, the lazy part
    ; claims and the typeface caches - none of which a chip ever points at -
    ; for as long as a sound stream played, and protected nothing: SOUND.DRV's
    ; double buffer is never declared movable (sbl_dma_get), its direct pool
    ; is PINNED by the driver for exactly the stream (sbl_unpin declares it
    ; again), and a package ring handed over as SND_OPENF_EXT is the package's
    ; to keep still while it plays (docs/plans/NO-PINNING-PLAN.md K1a).
                                ; THE WHAT-IF'S EXCUSE LIVES IN THE CALLEE NOW
                                ; (SPEC.md 66.4.3.2): it was the asker's claims
                                ; alone, tested here, and inst_seg_parked
                                ; answers "will be parked" for EVERY package's
                                ; worker while [mem_cp_self] stands - the
                                ; posted pass parks them all - which covers the
                                ; asker's as one case of many
.busy:                          ; ...a package's or a driver's own segment,
                                ; and somebody may be RUNNING in it - which was
                                ; mem_busy_seg, this one caller's, inline since
                                ; size pass 10 (its notes are where it stood)
    call KERNEL_SEG:inst_seg_parked     ; CF = 0: no worker, or one that has
    jnc .cf                             ; PARKED at OSAPI_TASK_ALIVE (66.5).
                                        ; A segment matching no instance -
                                        ; a driver's - answers CF = 0 only
                                        ; once every TF_SERVICE task has
                                        ; parked and no package worker is
                                        ; inside a driver verb (66.5.5)
    mov byte [mem_wpin], 1      ; ...and RECORD that this is why we refused, so
    jmp short .pin              ; mem_compact knows a park would be worth
                                ; asking for. Without it the compactor either
                                ; pays for a park on every failed claim or
                                ; never asks for one at all
%ifdef OS88_DRIVERS
.drvimg:
    ; THREE FACTS AND NO DECLARATION (SPEC.md 66.6.3). The kernel owns every
    ; word that names a driver image - mem_region_reloc's table walk is all of
    ; them - so what it cannot know from its own tables is the only thing worth
    ; asking, and each of these three ASKS rather than trusting a driver to
    ; have remembered:
    MEM_VAL bx                  ; (the selector in protected mode, MC7.4)
    call mem_in_nest         ; 1. a frame is standing in it right now
    jc .pin
    cmp byte [drv_wcnt], 0      ; 2. ...or ANY driver worker exists at all -
    jne .pin                    ;    and PARKED IS NOT ENOUGH HERE. A driver's
                                ;    service task runs IN the image, so its
                                ;    stack carries the image's CS as return
                                ;    addresses whether it is parked or not;
                                ;    inst_svc_parked answers the question a
                                ;    driver's DATA claim asks, not the one its
                                ;    IMAGE asks. [drv_wcnt] is exactly right and
                                ;    already exact - "zero means no task's CS
                                ;    points into the image" is drv_unload's own
                                ;    reason for waiting on it before it frees
                                ;    one (SPEC.md 51.7). No [mem_wpin]: a park
                                ;    does not lower this count, only an exit
                                ;    does
%endif
.ok:
    CLC_OR_STC .pin             ; CF = 0 movable, or (.pin) CF = 1 pinned
.cf:
    pop di
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; mem_cp_mine - is the claim at SI THIS PASS's business? (module internal)
; in:  SI = record
; out: CF = 0 this pass may move it, CF = 1 leave it alone
; clobbers: nothing else (flags)
;
; A claim goes back through the door it came in by. The ascending pass packs
; the data arena DOWN and must not drag a top-down claim with it: doing so
; moves the free run from BELOW the whole ceiling stack to BETWEEN the movers
; and the stayers, which is two runs where there was one and strictly worse
; than leaving it (SPEC.md 66.4). The descending pass is the mirror.
;
; SO IT IS THREE INSTRUCTIONS AND NO BRANCH AT ALL. The door lives in MC_DMA's
; top bit and the pass direction is a mask of all ones or none, so XOR-ing them
; leaves that bit CLEAR exactly when they agree - and `add ax, ax` lifts it
; straight into the carry the caller wants. `pop` writes no flags, which is
; what lets AX come back between the answer and the `ret`. mem_is_hi was a
; routine of its own for one caller and is folded in here.
; -----------------------------------------------------------------------------
; (INLINED into mem_cp_walk, its one caller, by size pass 9 - the four
; instructions below are this header's body.)

; -----------------------------------------------------------------------------
; mem_cp_both - the largest run BOTH passes would leave, and the total (internal)
; in:  [mem_pg_rank] = the rank a cache must be cheaper than to count as free;
;      [mem_cp_self] = a segment to plan as if no frame stood in it (0 = none)
; out: AX = the largest run, BX = the total free, both in paragraphs
; clobbers: nothing else (flags)
;
; SPEC.md 66.4.3.1. mem_claim compacts BOTH ways (SPEC.md 66.4.1), so a plan
; that models one is a mem_avail smaller than what the allocator would hand
; out - and a package with an EXACT requirement refuses a file it could have
; opened, silently. This is the plan that matches the compactor it has - the
; ceiling packed up, then the floor packed down. mem_compact's .both runs
; them the OTHER way round, for a reason measured there (a region's move
; restarts the worker the floor pass needs parked), so the two agree except
; where a run of ceiling movers has a floor mover above it with a hole
; between; SPEC.md 66.4.3.1 carries that.
;
; ONE ASCENDING WALK, AND THE DESCENDING PASS IS A DEFERRED SUM. What that
; pass does to a top-down claim is slide it up until it meets the next thing
; above that does not move with it - a bottom-up claim, a pinned one, or the
; ceiling - so a RUN of top-down movers ends packed solid under that barrier B
; and the hole it leaves is BELOW the run: B - S - fill, S being the run's
; paragraphs and fill the point the floor has packed up to. That is what this
; walk measures when it arrives at B, and it needs only two things to do so:
; how much is packed below (BX, as in every walk in this file) and whether a
; run is pending (DX). So a top-down mover ADDS ITS SIZE TO THE FILL POINT as
; if it had packed there - it has not, but the hole it leaves is the same size
; wherever the run finally stands - and raises DX; a bottom-up mover with DX
; up, or a pinned claim, is where the run stops: the hole is measured against
; its base and the fill point resumes past it. A bottom-up mover with no run
; pending packs onto the fill point and is no barrier at all, which is the
; ascending pass exactly.
;
; It was this walk asking a routine "where would the descending pass put this
; claim" per top-down mover - two O(MEM_MAX) scans a claim and 108 bytes, for
; the number B - S the walk reaches on its own by waiting for B. The two are
; the same arithmetic; what changed is that the barrier is charged when the
; walk ARRIVES at it rather than looked up ahead. tools/heapwhatif.py is this
; arithmetic on the host, and tests/heapcheck.py's both_passes() a second
; reader of it written from the spec.
;
; THE ORDER IS THE POINT, and the obvious spelling is wrong in the dangerous
; direction. Two INDEPENDENT sweeps - a floor fill rising over the bottom-up
; claims, a ceiling fill falling over the top-down ones - OVER-REPORT by tens
; of KB whenever a bottom-up claim sits above a top-down one, because the two
; stacks WALL EACH OTHER IN: the lo claim is a barrier to the descending pass,
; so the hi claim beneath it never reaches the ceiling, and once that pass has
; left it there it is a barrier to the ascending pass in turn. An over-report
; is the worst answer available here - mem_avail promising memory mem_claim
; cannot produce, so the claimant sheds its caches on the way to being
; refused anyway. The two passes in the OTHER order are the same trap one
; level up - the same free space cut at different places - and .both has to
; run them that way (see there), which is the one open mismatch.
;
; THE TOTAL RIDES ALONG. Every live claim passes through .pack exactly once -
; mem_cp_next steps past each base - and one that is not a cache this rank may
; drop counts against free; mem_avail_lvl_x had a second O(MEM_MAX) loop for
; that and it is folded in here on the kernel that has this walk.
;
; PLAN ONLY. There is no mem_cp_both_run and there must not be: one walk may
; plan both directions and may not RUN them, because packing a top-down claim
; up inside an ascending walk writes onto claims the walk has not visited yet.
; That is what the two separate mem_cp_run calls in mem_compact are for.
; -----------------------------------------------------------------------------
; (mem_cp_both's walk is written inline in mem_avail_lvl_x since size pass 10
; - its one caller, whose bank it now shares - and `.run` sits after that
; routine's `ret`. Everything above still describes it.)

; -----------------------------------------------------------------------------
; mem_is_region - is the claim at SI a package's REGION? (module internal)
; in:  SI = record, BX = its owner (an instance slot, already tested)
; out: CF = 1 it is a region, CF = 0 it is a data claim; DI = the slot's
;      instance record either way, which mem_can_move's .frameless reads next
;      (kernel size pass 21: it looked the record up a second time, -5 there
;      and -2 here, +2 for mem_reloc_call's bank of DI)
; clobbers: DI (the record) and the flags
;
; A region is the one claim whose base IS the instance's I_SPTR, and only a
; KIND_PKG record has one - a built-in stamps its DATA claims with its slot too
; (the Disk window's listing cache), which is the distinction that made SPEC.md
; 50.6.1's purgeable ceiling dead on arrival before that ceiling was deleted
; outright.
;
; **THE EQUALITY HOLDS FOR EVERY PACKAGE, RE-HOMED OR NOT** (SPEC.md
; 66.6.1.2). It stopped holding for one - a re-homed program ran a head slack
; up its loader's carve - and for a cycle the compactor carried an offset, a
; second name for the block and a containment arm to follow it. The re-home
; TRIMS the carve to the program now (mem_reown_x, SPEC.md 20.12.10.5), so the
; base is the segment again and the compare below is the whole rule.
; -----------------------------------------------------------------------------
mem_is_region:
    push ax
    mov ax, bx                  ; the slot to its record - inst_ptr's own job
    KDOOR inst_ptr              ; (SPEC.md 29.4), and the shim already exists.
                                ; mem_can_move has tested cmp bx, INST_MAX /
                                ; jae before calling, so AH is 0 - and inst_ptr
                                ; zeroes it anyway
    test byte [di+I_KIND], KIND_PKG
    jz .out                     ; not a package: CF is 0 off the test
    MEM_VAL ax                  ; (the selector in protected mode, MC7.4)
    sub ax, [di+I_SPTR]
    neg ax                      ; CF = 1 unless the two were EQUAL...
    cmc                         ; ...so this is CF = 1 exactly when they were
.out:
    pop ax                      ; pop writes no flag: the answer survives it
    ret

; -----------------------------------------------------------------------------
; mem_frameless - is there NO frame anywhere referring to this region? (internal)
; in:  SI = the record, BX = its owner (an instance slot, already tested)
; out: CF = 0 nothing refers to it, CF = 1 something might
; clobbers: nothing else (flags)
;
; SPEC.md 66.6.1, and it is three exact questions rather than a stack scan.
; The scan is refused for SPEC.md 66.3 rule 5's own reason: a heap segment
; number shares a 16-bit range with kernel return addresses and a package's own
; near pointers, so a sweep that PATCHED would corrupt a return address
; silently. And it could not work anyway - the six ways a segment reaches a
; stack (docs/plans/HEAP-UNPIN-PLAN.md 4.1) include whatever the package pushed
; itself, at an offset nothing can compute.
;
; What a design CAN know is that no copy was ever made, and that is counting:
;
;   the RESTART declaration   a region that owns a worker at all is pinned
;                             without one (SPEC.md 66.6.2), because the
;                             worker's stack carries this segment from before
;                             its first instruction and at a depth nothing can
;                             find. That is the only question here that is this
;                             routine's own, and it is asked FIRST so that a
;                             region a park could not have helped never raises
;                             [mem_wpin] and never spends the pass's one park
;   MC_SEG != [ld_base]       it is not the region being loaded right now
;   mem_in_nest               no kernel -> package call into THIS region is in
;                             flight - the walk a driver IMAGE asks for as
;                             well, both being a CS on the heap. The two doors
;                             are AUDITED, not assumed: `call far` into a
;                             package happens at wm_pkgcall and at the loader's
;                             entry call and nowhere else in the kernel
;   mem_busy_seg              ...and then the question a package's DATA claim
;                             already asks: is its worker running.
;                             inst_seg_parked IS "no worker, or one that has
;                             parked at OSAPI_TASK_ALIVE"; mem_can_move's
;                             .busy arm raises [mem_wpin] when it refuses.
;                             This used to be two tests of I_TASK and
;                             [sch_parked] written out here, which had to
;                             keep agreeing with the ones next door
;
; WHAT MAKES THE COUNTER SAFE IS ALREADY THERE: mem_compact raises [sch_lock]
; across the plan AND the moves, so no task can raise the depth between this
; test and the copy. The one window is the park request, which drops the lock -
; and the run pass re-calls mem_can_move per block under the re-raised lock, so
; a design that hoisted this out of that loop for speed would be wrong in a way
; nothing would catch.
; -----------------------------------------------------------------------------
; (mem_frameless's CODE is at its one call site in mem_can_move since size
; pass 9; what follows is its commentary, test by test, kept in order.)
                                ; the slot to its record - inst_ptr's own job
                                ; (mem_is_region's own shim), and mem_can_move
                                ; has tested cmp bx, INST_MAX / jae, so AH is 0
                                ; no worker at all: SPEC.md 66.6.1's own case
    ; IT OWNS A WORKER, and 66.6.2 is the only way past that. Has the package
    ; DECLARED a restart point? Without it the worker's stack carries this
    ; segment at a depth nothing can find, and no amount of waiting changes
    ; that - so this arm is a hard pin, and asking for a park would be asking
    ; for nothing. Raising [mem_wpin] here would spend the pass's one park
    ; request on a region that could not have used it, which is why the
    ; declaration is tested BEFORE the running/parked question below.
                                ; the side table is WORDS - it holds an offset
                                ; the segment the package runs in - which is
                                ; the claim's base too, for every package
                                ; (SPEC.md 66.6.1.2), and a byte shorter to
                                ; read off the record DI still holds from the
                                ; inst_ptr above than off the claim. The three
                                ; tests below all speak that segment: wm_pkgs
                                ; records the one a callback is standing in,
                                ; [ld_base] is the part's after step 8a, and
                                ; mem_busy_seg's header says "a segment that
                                ; owns claims"
                                ; the loader is standing in it
                                ; ...UNLESS THIS IS THE WHAT-IF (SPEC.md
                                ; 66.4.3.2) - about ANY declared region, and
                                ; not only the asker's own. It was the asker's
                                ; alone, and that read LOW on exactly the heap
                                ; the feature is for: every other package's
                                ; worker is running or sleeping at the moment
                                ; of asking, so every other region was planned
                                ; as a wall - measured with seven idle Trackers
                                ; stacked under the ceiling, 65 KB answered
                                ; where the posted pass would have delivered
                                ; 123. The pass runs at ui_task step 0a with
                                ; the nest empty and parks every worker first,
                                ; so both remaining tests are ones it will not
                                ; ask; the restart declaration above still
                                ; binds, and a region without one never gets
                                ; here
                                ; ...or a callback is, and this claim is the
                                ; REGION, so a frame's return address points
                                ; into it (SPEC.md 66.6.1). No [mem_wpin]: a
                                ; park does not retire a return address
                                ; ...AND THE REST IS THE QUESTION A PACKAGE'S
                                ; DATA CLAIM ALREADY ASKS: is a frame standing
                                ; in the segment, and is its worker running.
                                ; This used to re-derive both from [wm_pkgs],
                                ; I_TASK and [sch_parked] by hand - three
                                ; answers that had to keep agreeing with
                                ; mem_busy_seg's, for a region rather than for
                                ; a claim the region owns. inst_seg_parked IS
                                ; "no worker, or one that has parked at
                                ; OSAPI_TASK_ALIVE" (SPEC.md 66.5.4), which is
                                ; exactly what 66.6.2 needs once the
                                ; declaration above is in hand - and the .busy
                                ; arm it shares raises [mem_wpin], so a region
                                ; asks for the park on the same terms a data
                                ; claim does
                                ; THE WHAT-IF EXCUSES BOTH REMAINING TESTS, and
                                ; the worker is the half that was missed: at
                                ; ui_task's service point the asker's callback
                                ; has returned, so the nest is empty - and
                                ; mem_compact PARKS on its way past a refusal
                                ; it is told about ([mem_wpin], SPEC.md 66.5),
                                ; so a worker that is merely RUNNING now is not
                                ; what it will be then. The restart declaration
                                ; is tested ABOVE and still binds: without one
                                ; no park helps and this arm is never reached.
                                ;
                                ; SO THE WHAT-IF MAY READ HIGH, and that is the
                                ; right direction for it. It is a measurement
                                ; and not a promise: nothing is claimed against
                                ; it, the number to claim against is plain
                                ; mem_avail on the wake, and a what-if that
                                ; read LOW would have a package skip a post
                                ; that would have worked - which is the failure
                                ; that is silent
                                ; CF = 0 frameless, or (.nope) CF = 1

; -----------------------------------------------------------------------------
; mem_busy_seg - is anybody RUNNING in the image at BX? (module internal)
; in:  BX = a segment that owns claims (a package region or a driver image)
; out: CF = 1 pin it, CF = 0 nothing is running in there
; clobbers: nothing else (flags)
;
; A package's data claims are owned by the segment it runs in (SPEC.md 50.2),
; and its WORKER reads them with no lock of any kind - Tracker's mixer walks
; sample data through a segment it derived at load time and holds in a
; register across the mix. [sch_lock] stops a switch from happening NOW; it
; does nothing about a task already suspended inside such a loop, so an
; instance that owns a live worker keeps its claims where they are.
;
; A DRIVER's segment has no instance record to read I_TASK out of, and it may
; well own a service task (SPEC.md 34.5's transient refill task is exactly
; one), so it moves only once every TF_SERVICE task has parked and no package
; worker is inside a driver verb (inst_seg_parked's .drv arm, SPEC.md 66.5.5).
;
; **IT DOES NOT ASK THE NEST, AND MUST NOT.** A package's data claim may move
; while the package itself is executing - that is SPEC.md 66.3 rule 2's whole
; bargain, re-read your base at each use - and a package reaches mem_claim only
; from inside its own callback, so a compactor that pinned on "a frame is in
; the owning segment" would refuse every claim of the package that asked. The
; frame question belongs to the CS itself, where mem_frameless and
; mem_can_move's driver-image arm ask it. A DRIVER's claim needs no such test
; here either: it matches no instance, so inst_seg_parked asks its service
; tasks instead.
;
; Both of these lifted when SPEC.md 66.5's park handshake landed - in one
; place, which is the point of putting them behind one predicate.
; -----------------------------------------------------------------------------
; (mem_busy_seg's body is mem_can_move's .busy arm, inline since size pass
; 10: it was the one caller. Everything above still describes it.)

; -----------------------------------------------------------------------------
; mem_in_nest - is a frame standing in the image at BX? (module internal)
; in:  BX = a segment
; out: CF = 1 somebody is inside it, CF = 0 nobody is
; clobbers: nothing else (flags)
;
; SPEC.md 66.6.1 and 66.6.3, WHICH ARE ONE QUESTION. A package region and a
; driver image are both a CS on the heap, and "may it move out from under a
; return address" has the same answer and the same evidence for either: the
; eight sites that far-call a driver image and the one that far-calls a package
; bracket themselves with wm_nest_pushd / wm_nest_pop, so wm_pkgs[0..wm_pkgd)
; is exactly the set of images the machine is executing in. It was two stacks
; and two walks - and `sbl_v_grant` CLAIMS, so that set is non-empty at
; precisely the moment a driver-triggered compaction runs, which is why neither
; can be a depth.
;
; A segment that is neither cannot collide with one that is, so one table
; answers both callers without either learning about the other.
; -----------------------------------------------------------------------------
mem_in_nest:
    push cx
    push di
    mov cx, [wm_pkgd]           ; [wm_tcnt] IS THE HIGH BYTE (wm.inc), so
    cmp cx, WM_PKGD_MAX         ; this one bound pins everything both when the
    ja .yes                     ; UI task is deeper than wm_pkgs records and
                                ; while ANOTHER TASK is inside SOME image (K9)
    mov di, wm_pkgs
    jcxz .no                    ; nothing is being called at all
.s:
    cmp [di], bx
    je .yes
    inc di
    inc di
    loop .s
.no:
    CLC_OR_STC .yes             ; CF = 0 not in the nest, or (.yes) CF = 1
    pop di
    pop cx
    ret

; -----------------------------------------------------------------------------
; mem_in_xfer - is a disk transfer reading INTO the claim at SI? (internal)
; in:  SI = record pointer
; out: CF = 1 the destination is inside it, CF = 0 it is not
; clobbers: nothing else (flags)
;
; SPEC.md 66.3 rule 5. [mem_pinseg] is dsk_xfer's, set and cleared inside its
; own [sch_lock] hold, and 0 is the value it spends every path back to.
;
; Factored because it now has TWO callers that must not drift: mem_can_move,
; which refuses to relocate such a block, and mem_cp_drop, which refuses to
; dissolve one. The second is the newer and the sharper - a relocation would
; at least leave the bytes somewhere, where a free hands them to whoever asks
; next while the controller is still writing.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
%endif                          ; OS88_COMPACT - SPAN A: the one predicate and
                                ; the five questions only it asks (SPEC.md
                                ; 66.3). mem_fatw_dirty below is NOT in it -
                                ; mem_shed_one asks it too

; -----------------------------------------------------------------------------
; mem_fatw_dirty - is the record at SI the LIVE FAT window, with FAT edits in
;                  it that have not reached the disk? (SPEC.md 18.8.4)
; in:  SI = record pointer
; out: CF = 1 do not take it, CF = 0 it may go
; clobbers: nothing else (flags)
;
; mem_in_xfer's shape and for mem_in_xfer's reason - TWO callers that must not
; drift, mem_shed_one and mem_cp_drop. Shedding a FAT window costs nine sectors
; to read back and nothing worse, WHICH IS THE WHOLE POINT of it being a cache;
; shedding a DIRTY one throws away a half-built chain instead.
;
; Only the live window can be dirty: dsk_fatw_park flushes the outgoing volume
; at the top of every mount, so a banked window is clean by construction. And
; this is belt to dskw_flush's braces rather than the only thing standing
; there - a demote leaves [dsk_fatw0] = 0xFFFF, which dskw_flush already reads
; as "there is no buffer this range could be written out of" and refuses.
;
; **ON kern_small IT ALSO REFUSES THE LISTING A MOUNT IS AIMED AT** ([dsk_dseg],
; SPEC.md 25.9.5, BR-2), the other block whose loss is not a cache's: a Disk
; window's listing is a MEM_P_VIEW at LOW there, mount step 2's read-ahead and
; FAT window claims shed it and could be HANDED it, and step 3 then wrote the
; listing into the FAT window - which the next write put on the floppy. 0 at
; rest, and both callers skip free records, so it binds only inside an aimed
; mount. kern_small has no compactor, so the shed is its only caller there and
; MEM_RR_ONE dsk_dseg (a MOVE's backstop) covers nothing.
; -----------------------------------------------------------------------------
%ifdef MEM_EVICT
; mem_pg_cheap - kern_small's (its banner is below, at the other kernels').
; The same two compares, and then ...AND NOT THE DIRTY FAT WINDOW OR THE AIMED
; LISTING (mem_shed_one's own exception): on kern_small this predicate EVICTS
; (SPEC.md 50.6.13), so it has to refuse what the shed refuses - and
; mem_avail, asking the same door, then stops counting either as room. It is
; HERE so that it FALLS INTO mem_fatw_dirty rather than popping AX to jump to
; it, and its refusals ARE mem_fatw_dirty's `.yes` (stc / pop ax / ret) -
; kernel size, -6, SPEC.md 50.6.13.2
%ifndef KERN_SMALL
  %error "mem_pg_cheap's SKIPAL1 needs mem_fatw_dirty's KERN_SMALL arm, which reloads AX first"
%endif
mem_pg_cheap:
    push ax
    mov al, [ss:si+MC_OWN+1]
    cmp al, MEM_PG_MIN
    jb mem_fatw_dirty.yes       ; not a cache at all
    cmp al, [mem_pg_rank]
    jae mem_fatw_dirty.yes      ; not cheaper than the claimant
    SKIPAL1                     ; over mem_fatw_dirty's `push ax` - pushed
%endif                          ; above - writing only AL, which it reloads
mem_fatw_dirty:
    push ax
%ifdef KERN_SMALL
    mov ax, [ss:si+MC_SEG]      ; THE RECORD'S BASE, once, for both of
    cmp ax, [dsk_dseg]          ; kern_small's compares (kernel size pass
    je .yes                     ; 20, -1)
%endif
    cmp word [dsk_fatd0], 0xFFFF
    je .no                      ; nothing is dirty anywhere
%ifdef KERN_MEGA
    call mem_val                ; (AX is banked above: kern_mega size pass 3)
    cmp ax, [dsk_fatseg]        ; ...and is THIS the window it is dirty in?
%elifdef KERN_SMALL
    cmp ax, [dsk_fatseg]        ; ...and is THIS the window it is dirty in?
%else
    mov ax, [dsk_fatseg]
    cmp ax, [ss:si+MC_SEG]      ; ...and is THIS the window it is dirty in?
%endif
    je .yes
.no:
    CLC_OR_STC .yes             ; CF = 0 clean, or (.yes) CF = 1 dirty here
    pop ax
    ret

%ifdef OS88_COMPACT
; -----------------------------------------------------------------------------
mem_in_xfer:                    ; TWO WORDS (docs/plans/NO-PINNING-PLAN.md
    push ax                     ; K2): [mem_pinimg], a mounted image's run
    push bx                     ; table while the kernel holds its segment
%ifdef KERN_MEGA
    call mem_val                ; (the selector in protected mode, MC7.4;
    cmp ax, [mem_pinimg]        ; AX banked above, BX reloaded at .pseg)
%else
    mov bx, [ss:si+MC_SEG]      ; across disk calls, and [mem_pinseg], the
    cmp bx, [mem_pinimg]        ; transfer's destination - a nested transfer
%endif
    stc                         ; re-points the second and leaves the first
    je .out                     ; alone. THE IMAGE'S IS A BASE, so it is an
                                ; EQUAL compare and not a range: every writer
                                ; stores IMG_DVSEG or the claim clo_mseg names,
                                ; which is the claim's own MC_SEG, and 0 (none)
                                ; is no live record's base (kernel size pass
                                ; 14: it was this walk's second word, -3)
    mov ax, [mem_pinseg]        ; 0 = none, which needs no test of its own
%ifdef KERN_MEGA                ; off kern_mega: BX is a LIVE record's base,
                                ; never 0, so a 0 is below it and `jb .no`
                                ; answers (kernel size pass 21, -4).
    KPARA                       ; PROTECTED MODE: [mem_pinseg] is a selector
                                ; (a claim's, a SUB, a window), so the test is
                                ; on its descriptor's BASE, as a paragraph -
                                ; mega_s2segc's answer, FFFFh above 1MB (no
                                ; conventional claim's, so .no as before),
                                ; 0 for 0 and AX as it is in real mode: the
                                ; mode test, the zero test and the shifts
                                ; were all its own (kern_mega size pass 3)
    mov bx, [ss:si+MC_SEG]      ; (BX the base again)
%endif
    cmp ax, bx                  ; BX = the base, loaded once off kern_mega
    jb .no                      ; (kernel size pass 16, -3)
    add bx, [ss:si+MC_PARA]
    cmp ax, bx
    jb .out                     ; inside - and `jb` is CF = 1, the answer
.no:
    clc
.out:
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; mem_cp_drop - may this pass DISSOLVE the claim at SI? (module internal)
; in:  SI = a record mem_can_move has just PINNED
; out: CF = 0 it is a cache and this pass may drop it, CF = 1 it is a barrier
; clobbers: nothing else (flags)
;
; SPEC.md 66.10. The compactor's third outcome, and the one that costs nothing
; to execute: a purgeable block that declared no relocation proc is never
; relocated (one that did moves - mem_can_move, SPEC.md 50.6.7) - but it can
; be made to STOP BEING A BARRIER, which is the whole of what it was doing
; wrong.
;
; [mem_pg_rank] IS THE "ONLY UNDER PRESSURE" RULE, and it is a parameter that
; already existed: mem_compact takes the size of the pending claim, and 0
; means "compact regardless, nobody is waiting". mem_unblob is the one caller
; that passes 0 - the boot giving the loader's floor back - and it must not
; drop, because the A: mount claimed this cache four routines ago and the
; desktop would then run with no read-ahead until the next mount.
; -----------------------------------------------------------------------------
; THE BODY IS AT ITS ONE CALL SITE, mem_cp_walk's .pinned (size pass 9): the
; rank test, then mem_fatw_dirty (SPEC.md 18.8.4, and mem_shed_one's other
; half), then mem_in_xfer, then mem_pg_cheap. Why mem_in_xfer is there:
;
;                               A DROP IS NOT A WEAKER PIN THAN A MOVE HERE.
;                               The walk reaches this AFTER mem_can_move has
                                ; already refused, so every other reason that
                                ; routine pins is being deliberately overruled
                                ; - which is right for all of them but one.
                                ; MC_DMA is an address property and we are not
                                ; changing the address; a region or a driver
                                ; segment is never purgeable. An IN-FLIGHT
                                ; TRANSFER is different in kind: dsk_rah_fill
                                ; reads INTO this very cache, so freeing it
                                ; there would hand a live int 13h destination
                                ; to the next claimant. No path reaches here
                                ; from inside dsk_xfer today - mem_claim is
                                ; the only way in and a transfer does not
                                ; claim - and "no caller does that" is not the
                                ; same statement as "this cannot happen",
                                ; which is mem_can_move's own rule

; -----------------------------------------------------------------------------
%endif                          ; OS88_COMPACT - SPAN B. mem_pg_cheap below is
                                ; NOT in it: mem_avail ranks a cache with it

; -----------------------------------------------------------------------------
; mem_pg_cheap - is this record a cache STRICTLY cheaper than [mem_pg_rank]?
; in:  SI = a live claim record
; out: CF = 0 takeable, CF = 1 not
; clobbers: flags
;
; mem_shed_one's two compares, and they have to be the same two: is it a cache
; at all, and is it strictly cheaper than the claimant. The second subsumes the
; range's top - 0xFF is never below a level, and neither is an instance slot.
; Two routines read the same global with the same pair of compares, so it is
; one door: mem_cp_drop falls in here and mem_avail_lvl_x's total calls it.
; (mem_shed_one's own copy is deliberately NOT merged: it is inside the scan
; and holds its candidate's level in AL rather than reading the global.)
; -----------------------------------------------------------------------------
%ifndef MEM_EVICT                ; (kern_small's is IN FRONT OF
mem_pg_cheap:                   ; mem_fatw_dirty, and falls into it)
    push ax
    mov al, [ss:si+MC_OWN+1]
    cmp al, MEM_PG_MIN
    jb .no
    cmp al, [mem_pg_rank]
    jae .no
    CLC_OR_STC .no              ; CF = 0 takeable, or (.no) CF = 1
    pop ax
    ret
%endif

%ifdef MEM_EVICT
; -----------------------------------------------------------------------------
; mem_evrank - [mem_pg_rank] for a claim about to be PLACED (SPEC.md 50.6.13)
; in:  BH = the claimant's owner word's high byte
; out: [mem_pg_rank] = mem_rank_bh's answer for an ordinary claim on the UI
;      task, 0 (evict nothing) for a claimant that is itself a cache or is on
;      any other task; every register kept, the flags not
;
; A cache asking for room does not move another cache out of its PLACE: it
; is an optimisation, and an optimisation must not be the reason anything
; is lost while the heap has a hole it fits (50.6). It still sheds by rank on
; a refusal, which mem_claim_x's loop is.
; -----------------------------------------------------------------------------
mem_evrank:
    push ax
    mov al, bh
    sub al, MEM_PG_MIN          ; a cache level is MEM_PG_MIN..MEM_PG_MAX, so
    cmp al, MEM_PG_MAX - MEM_PG_MIN + 1  ; one unsigned compare: below it,
    mov al, 0                   ; a cache, which evicts nothing (mov writes
    jb .c                       ; no flag)...
    cmp [sch_cur], al           ; ...AND NOTHING ON ANY TASK BUT THE UI TASK,
    jne .c                      ; SPEC.md 66.3.1's rule for the shed on
                                ; kern_big: a cache the pre-empted UI task
                                ; holds in a register is not another task's
                                ; to free. (The task test second and AL's
                                ; zero shared: kernel size, -2, SPEC.md
                                ; 50.6.13.2)
    call mem_rank_bh            ; ...else the rank net of the caller's floor
.c:                             ; (SPEC.md 50.6.6), as the shed takes it
    mov [mem_pg_rank], al
    pop ax
    ret

; -----------------------------------------------------------------------------
; mem_evict - shed every cache [mem_pg_rank] outranks that [DX, DX + AX)
;             overlaps (SPEC.md 50.6.13)
; in:  DX = the first paragraph, AX = paragraphs; IF = 0 (the caller's
;      window: mem_claim_1's publish, mem_regrowp's .set and its path 3)
; out: nothing; every register kept, the flags not (no caller reads them)
;
; mem_shed_one's tail for each record it meets: the owner told through
; mem_pg_forget BEFORE the record goes, so no word ever names memory a new
; claim holds. mem_pg_cheap is the same door the placement scan asked, so
; exactly the records the scan stepped over are the ones that go.
; -----------------------------------------------------------------------------
mem_evict:
    call kentc_di               ; KENT: push ax..di (a byte under its own
    mov cx, dx                  ; three pushes and pops: SPEC.md 50.6.13.2)
    add cx, ax                  ; CX = one past the block
    mov di, MEM_P_DIRW          ; TWO PASSES, THE READ-AHEAD IN THE SECOND
.p:                             ; (SPEC.md 50.6.13.2): the first passes over
    mov si, MEM_FIRST           ; the owner in DI, so the icon store and the
.n:                             ; listings take the free holes first - table
    call mem_next               ; order would hand one hole to whichever
    jc .end                     ; record is lower, and the read-ahead's, the
    call mem_pg_cheap           ; boot mount's, is usually the lowest.
    jc .n                       ; Not a cache this claim outranks
    mov bx, [ss:si+MC_SEG]
    cmp bx, cx
    jae .n                      ; starts at or past our end
    add bx, [ss:si+MC_PARA]
    cmp bx, dx
    jbe .n                      ; ends at or before our start
    mov bx, [ss:si+MC_OWN]
    cmp bx, di
    je .n                       ; the first pass's one exception
    call mem_evmv               ; MOVED into a free hole, when one fits and
    jnc .n                      ; the owner reads it by a word mem_evw holds
    call mem_pg_forget          ; ...else the owner first (every register kept)
    and word [ss:si+MC_SEG], 0
    jmp short .n
.end:                           ; MEM_P_DIRW is NEGATIVE as a word, so `neg`
    neg di                      ; makes it a positive one, which no cache's
    jns .p                      ; owner is - the second pass skips nothing -
    jmp short mem_evmv.out      ; and the second makes it negative: done.
                                ; (mem_evmv's own `jmp kretc_di`, two bytes
                                ; away where kretc_di is three)
%if (MEM_P_DIRW & 0x8000) == 0 || MEM_P_DIRW == 0x8000
  %error "mem_evict's pass word: MEM_P_DIRW must be negative, and not -32768"
%endif

; -----------------------------------------------------------------------------
; mem_evmv - MOVE an overlapped cache to a FREE hole instead of evicting it
;            (SPEC.md 50.6.13.1)
; in:  SI = the cache's record, BX = its owner, [DX, DX + AX) = the block that
;      is about to land on it; IF = 0 (mem_evict's caller's window) - and
;      the COPY at IF = 1 under [sch_lock] (mem_bcopy, SPEC.md 50.6.13.2)
; out: CF = 0 moved: its bytes copied, its record re-based and every word in
;      mem_evw that named the old base naming the new one. CF = 1 not: no
;      hole, or no word in mem_evw names it - the record is then left based
;      at DX, which the caller's eviction frees anyway. Every register kept
;
; THE HOLE IS mem_hifit's: the highest base, among the heap's floor and the
; end of each live claim, at which the cache fits clear of every LIVE record
; - and two things make that "genuinely free and outside the new block":
; [mem_pg_rank] is BL for the search, the owner's low byte and below every
; cache level, so mem_runfree counts EVERY cache as in the way (no cache is
; destroyed or overlapped to make room); and the cache's own record stands
; over [DX, DX + AX) while it runs, so the block being placed is in the way
; too. That covers all three callers' blocks the same: mem_claim_1's (not
; published yet), mem_regrowp's path 2 extent and its path 3 destination
; (the grower's old bytes are its own record). Highest = the BOTTOM of the
; highest run that fits: under top-down regions, above bottom-up claims.
;
; THE WORDS ARE FOUND BY VALUE: each of mem_evw's words is 0 or its owner's
; live claim, so the one equal to the old base is the one that names it -
; except the [fm_vseg] mirror, which can be stale, and so is re-pointed when
; it matches but is not on its own a reason to move.
; That table is the whole of WHICH caches move - the icon store, the Disk
; windows' listings, both of a listing's words (FS_VSEG and the [fm_vseg]
; mirror, fm_reloc's pair), and since SPEC.md 50.6.13.2 the read-ahead,
; whose 13.5KB is copied with the interrupts on. A cache with no word there
; is evicted as before: the dirty FAT window and the aimed listing never get
; here (mem_pg_cheap), and the save-unders and a kept module are cheaper to
; lose than to copy.
;
; ONLY THE UI TASK EVICTS (mem_evrank), so only it moves - SPEC.md 66.3.1's
; reason: a cache a pre-empted task holds in a register is not another
; task's to move any more than to free.
; -----------------------------------------------------------------------------
mem_evmv:
    call kentc_di               ; KENT: push ax..di
    xchg bl, [mem_pg_rank]      ; no cache is room for the search
    xchg dx, [ss:si+MC_SEG]     ; DX = the old base, and the record stands
    xchg ax, [ss:si+MC_PARA]    ; over the new block; AX = its paragraphs
    call mem_hifit              ; CX = the hole
    mov [ss:si+MC_PARA], ax     ; (mov and xchg write no flag)
    xchg bl, [mem_pg_rank]
    jc .out                     ; no hole
    mov [ss:si+MC_SEG], cx      ; the record follows the bytes (a refusal
                                ; below is evicted, which frees it)
    mov bx, mem_evw_end - mem_evw - 2   ; the table walked DOWN by index
    xor di, di                  ; DI = the OR of every index that named it
.w:
    mov si, [bx+mem_evw]
    cmp [si], dx
    jne .wn
    mov [si], cx                ; the owner's word follows the bytes too
    or di, bx
.wn:
    dec bx
    dec bx
    jns .w                      ; ...down to index 0, the MIRROR, whose 0
    cmp di, 1                   ; ORs in nothing: CF = 1 when no word but
    jc .out                     ; the mirror named it - the one word that can
                                ; be stale (a closed window's, until
                                ; fm_vp_set), so a hit there alone is not a
                                ; cache that moves. (Indexed and walked down,
                                ; an OR for the hit: kernel size, -3, SPEC.md
                                ; 50.6.13.2)
    mov si, dx
    mov di, cx
    xchg cx, ax                 ; mem_bcopy: SI to DI, CX paragraphs - and
    call mem_bcopy              ; CF = 0 out of it: its last flag writer is
.out:                           ; an `add`/`or` that cannot carry
    jmp kretc_di
%endif

; -----------------------------------------------------------------------------
%ifdef OS88_COMPACT
; -----------------------------------------------------------------------------
; mem_cp_next - the live claim the walk has not passed yet (module internal)
; in:  [mem_cp_key] = the base segment to search from (mem_cp_fill0 sets it and
;      mem_cp_step advances it); BX is the FILL POINT and is left alone
; out: CF = 0 and SI = its record; CF = 1 there is none
; clobbers: SI (the output), flags
;
; The compactor walks the arena in ascending base order and this is the walk.
; A sort would be the obvious alternative and is the wrong shape: the RUN pass
; moves blocks while it walks, so any order captured up front is stale by the
; second step - where "the lowest base at or above the last one processed"
; stays true through every move, because a claim only ever slides DOWN and
; only ever to a paragraph the walk has already passed.
; -----------------------------------------------------------------------------
mem_cp_next:
    push ax
    push bx
    push cx
    push dx
    push di
    push bp
    mov bx, [mem_cp_key]
    mov bp, [mem_cp_msk]        ; ONE SCAN AND NOT TWO. Complementing a segment
                                ; REVERSES the order, so "the lowest base at or
                                ; above the key" in complemented space IS "the
                                ; highest at or below it" in real space - and
                                ; the descending scan was these same nine
                                ; instructions with every comparison turned
                                ; round. The mask lives in a REGISTER for the
                                ; reason the two loops existed at all: the body
                                ; runs MEM_MAX times a call, and `xor ax, bp`
                                ; is three clocks where a memory read is twenty
    xor bx, bp                  ; the key, in the same space
    xor si, si                  ; SI = best record so far, 0 = none
    mov dx, 0xFFFF              ; DX = its base, and the walk always wants the
    mov di, mem_tab             ; LOWEST one now
    mov cx, MEM_MAX
.scan:
    mov ax, [ss:di+MC_SEG]
    or ax, ax
    je .next                    ; a free record - tested BEFORE the mask, 0
    xor ax, bp                  ; being the VALUE and not a base
    cmp ax, bx
    jb .next                    ; already behind the walk
    cmp ax, dx
    jae .next                   ; not the nearest
    mov dx, ax
    mov si, di
.next:
    add di, MC_SIZE
    loop .scan
    cmp si, 1                   ; CF = 1 exactly when SI = 0: none ahead
    pop bp
    pop di
    jmp kretc_dx                ; (pops write no flag)

; -----------------------------------------------------------------------------
; THE EIGHT PLACES THE TWO PASSES DIFFER (SPEC.md 66.4)
;
; One walk, parameterised, rather than a descending copy of it. The two
; directions disagree about eight decisions and about nothing else, so each is
; a routine here and the walk calls them - which is what keeps the two passes
; step for step, the property SPEC.md 66.4 says is the one way this feature can
; promise room it does not deliver.
;
; A duplicated pair would have been ~220 bytes against ~120 and would have to
; be kept in step by hand. The PLAN and the RUN used to need the same care and
; no longer do: they are two entries into one body now (mem_cp_walk), so the
; only thing parameterised here is the direction.
;
; [mem_cp_msk] IS A MASK and not a flag - 0 going up, 0xFFFF coming down -
; because two of the eight want it as one. mem_cp_next complements a segment to
; reverse the ORDER, which turns its two scans into one; mem_cp_mine XORs it
; with the door bit, which turns a two-branch compare into three instructions.
; Every other reader takes the LOW BYTE against zero and cannot tell.
; -----------------------------------------------------------------------------
; (THE PAIR SPENDS AX, kernel size pass 21, -4: their two callers are
; mem_cp_walk, whose loop holds no value in AX from one claim to the next -
; its own banner's AX IS THIS WALK'S SCRATCH - and mem_avail_lvl_p's walk,
; which reloads AX before every read. Both banked it round each call.)
mem_cp_fill0:                   ; BX = the fill point to start from, and the
    mov ax, [mem_cp_msk]        ; search key that walks with it - and THE KEY
    mov [mem_cp_key], ax        ; STARTS AS THE MASK, both being 0 going up and
    mov bx, [mem_base]          ; 0xFFFF coming down: "no claim is behind the
    inc ax                      ; walk yet" is the bottom of the arena in one
    jnz .out                    ; direction and the top in the other, which is
    mov bx, [mem_top]           ; what complementing means. `inc`: 0 becomes 1
.out:                           ; and 0xFFFF 0, a byte under `or ax, ax`
    ret                         ; (kernel size pass 16). AX spent

mem_cp_step:                    ; the key steps past SI's ORIGINAL base, which
    mov ax, [mem_cp_msk]        ; is the one quantity that reads the same in
    add ax, ax                  ; both passes: +1 going up and -1 coming down,
    inc ax                      ; which is the mask (0 or 0xFFFF) doubled, plus
    add ax, [ss:si+MC_SEG]      ; one - no branch. AX spent
    mov [mem_cp_key], ax
    ret

; (mem_cp_near, mem_cp_far and mem_cp_adv were three-instruction routines
; with one caller each; size pass 9 put each body at its call site - in
; mem_cp_gap and mem_cp_walk's .nogap and .stay.)

; mem_cp_dest - DI = where SI's bytes belong at the fill point, PAGE-SAFELY.
; clobbers: AX (mem_cp_walk's scratch), flags
;
; Going up that is the fill point; coming down it is a block-length below it.
; And then, for a claim carrying MC_DMA, it is bumped off a 64KB physical page
; boundary its head would straddle - the same arithmetic mem_claim_1's own scan
; does, in the same two directions (SPEC.md 66.4.2).
;
; THE BUMP IS THE ONE THING IN THIS WALK THAT CAN MOVE A DESTINATION THE WRONG
; WAY, and both passes rest on it not doing so: going up a claim only ever
; slides DOWN, coming down it only ever slides UP. So the direction that
; relieves the straddle is chosen to agree - the next page's floor going up,
; the highest base in THIS page going down - and a destination that would
; still pass the claim's own base is turned into "do not move it", which both
; callers already handle because it is the same answer as "already packed".
mem_cp_dest:
    mov ax, [ss:si+MC_PARA]     ; the fill point, less the block's length
    and ax, [mem_cp_msk]        ; MASKED IN - 0 going up, all of it coming
    mov di, bx                  ; down - with no branch (kernel size pass 21,
    sub di, ax                  ; -1: mem_cp_gap's own idiom; AX is this
.page:                          ; routine's to spend)
    push cx                     ; CX is the walk's largest run. NOT AX: it is
.pchk:
    mov ax, [ss:si+MC_DMA]      ; the walk's scratch, and the one caller banks
    and ax, MC_DMA_HEAD         ; it at its own entry (size pass 10). AX = the
    jz .out                     ; page-safe head, 0 = no constraint (bit 15 is
                                ; the door, no business of the arithmetic)
    mov cx, di                  ; the head's LAST paragraph...
    add cx, ax
    dec cx
    xor cx, di                  ; ...against its first: if they agree in the
    test ch, 0xF0               ; top four bits the whole head is inside one
    jz .out                     ; 64KB physical page, which is the rule
    mov cx, di
    and cx, 0xF000
    add cx, 0x1000              ; the top of this page
    jc .stay                    ; ...past 1MB, so there is no next page at all
    cmp byte [mem_cp_msk], 0
    mov di, cx                  ; going up, that floor IS the answer (`mov`
    je .up                      ; writes no flag, so it is staged ahead of the
    sub di, ax                  ; test); coming down, back off by the head:
    cmp di, [ss:si+MC_SEG]      ; the highest base in THIS page that still fits
    jae .out                    ; ...and a bump PAST its own base is not
    jmp short .stay             ; packing, it is moving it
.up:
    cmp di, [ss:si+MC_SEG]
    jbe .out                    ; the mirror going up
.stay:
    mov di, [ss:si+MC_SEG]      ; the bump has nowhere legal to go: leave it
.out:
%ifdef MEM_ALIGN_CLASS
    test byte [ss:si+MC_DMA+1], MC_DISK >> 8
    jz .aok                     ; THE DISK CLASS (SPEC.md 50.2.1.1): a DISK
    test di, 31                 ; claim's destination stays 512-aligned, and
    jz .aok                     ; it rounds TOWARD the claim's own base - up
    cmp byte [mem_cp_msk], 0    ; going up, down coming down - so it agrees
    jne .adn                    ; with the walk's rule that a destination
    add di, 31                  ; never moves the wrong way; one that would
    and di, -32                 ; pass the base is "leave it", as above
    cmp di, [ss:si+MC_SEG]      ; ...and rounding UP can push the head over
    jbe .pchk                   ; a page floor the test above passed, so the
    jmp short .astay            ; aligned base is tested again (32-aligned
                                ; now, so it ends at .aok, a page floor or
                                ; .stay - MC_SEG - on that second pass)
.adn:
    and di, -32
    cmp di, [ss:si+MC_SEG]
    jae .aok
.astay:
    mov di, [ss:si+MC_SEG]
.aok:
%endif
    pop cx
    ret

; mem_cp_gap / mem_cp_tail measure a run and KEEP THE LONGEST: CX = the
; larger of CX and the run, where a run of zero (the claim already packed
; against the fill point) or a borrow (the walk has gone wrong, and the answer
; must not be taken as a run) leaves CX alone. AX is clobbered. Their only
; caller is mem_cp_walk, and the keep was written out after each of its two
; calls until size pass 10 put it here, once.
mem_cp_gap:                     ; AX = the hole between the fill point and SI
    mov ax, [ss:si+MC_PARA]     ; ...measured from the edge that must MEET the
    and ax, [mem_cp_msk]        ; fill point for the claim to be already
    add ax, [ss:si+MC_SEG]      ; packed: its base going up, its end coming
    jmp short mem_cp_sub        ; down - the length masked in, no branch

mem_cp_tail:                    ; AX = the run from the fill point to the end
    mov ax, [mem_top]           ; of the arena this pass is walking into
    cmp byte [mem_cp_msk], 0
    je mem_cp_sub
    mov ax, [mem_base]

; mem_cp_sub - AX = the distance from the fill point in BX to AX, measured the
; way this pass walks, and then the keep above off the SUBTRACTION's flags:
; `jbe` is zero or a borrow, and either is no run. Two callers, one direction
; test - the gap beside a barrier and the run past the last claim are the same
; measurement.
mem_cp_sub:
    push bx                     ; POP WRITES NO FLAGS, which is what lets the
    xor bx, [mem_cp_msk]        ; fill point come back after the subtraction
    xor ax, [mem_cp_msk]        ; that the keep is about to branch on. NO
    sub ax, bx                  ; BRANCH: coming down the mask is 0xFFFF and
    pop bx                      ; ~a - ~b IS b - a, borrow and zero alike - the
                                ; complemented space mem_cp_next walks in
                                ; (kernel size pass 16, -4)
    jbe .r                      ; no run at all
    cmp ax, cx
    jbe .r
    mov cx, ax                  ; a longer one
.r:
    ret

; -----------------------------------------------------------------------------
; mem_cp_plan / mem_cp_run - what WOULD compaction achieve, and do it
; mem_cp_plan  out: CX = the largest run it would leave, DX = how many claims
;                   would move or dissolve; AX, BX, SI, DI preserved
; mem_cp_run   in:  nothing; [sch_lock] already raised by mem_compact
;              out: nothing; AX, BX, SI, DI preserved, CX and DX spent
;
; ONE WALK AND TWO ENTRIES. They were two copies of the same twenty-line body,
; and SPEC.md 66.4 rests on them agreeing step for step - the plan promises a
; run the run has to deliver, so a walk that diverged would report room that
; never arrives. Keeping two bodies in step is a thing somebody has to remember;
; one body with the moves behind a flag is a thing nobody can get wrong.
;
; BP IS THE FLAG, and a register rather than a byte because it is read three
; times a claim: 0 counts, 1 moves. It is a VALUE and never an address, so the
; SS != DS rule is untouched (CLAUDE.md), and every routine the walk calls
; either preserves BP or - mem_cp_next, mem_reloc_call - banks it.
;
; THE RUN COUNTS TOO, into CX and DX it does not return. The accounting is four
; instructions a barrier against a `rep movsw` of up to 64KB, and leaving it in
; is what makes the two walks ONE walk rather than one walk with a hole in it.
;
; Order inside one moved block is binding and is the purgeable shed's rule
; turned round: the bytes go first, then the record, then the holder is told -
; so there is no instant in which the map names a block whose contents have not
; arrived, and none in which the holder has been sent to an address the map
; does not agree with.
; -----------------------------------------------------------------------------
mem_cp_plan:
    push bp
    xor bp, bp                  ; COUNT what would move, and touch nothing
    jmp short mem_cp_walk
mem_cp_run:
    push bp
    mov bp, 1                   ; ...or the same walk with the move in it
mem_cp_walk:
    push ax
    push bx
    push si
    push di                     ; mem_cp_dest's answer, and mem_avail plans
                                ; through here (SPEC.md 66.10.3)
    xor dx, dx                  ; movers
    xor cx, cx                  ; largest run
    mov [mem_wpin], cl          ; ...and "a worker is what stopped me", which
                                ; mem_can_move's .busy arm raises (SPEC.md 66.5)
    call mem_cp_fill0           ; BX = the fill point - the first paragraph
                                ; nothing has been packed into yet - and the
                                ; search key that walks with it. Both depend on
                                ; the direction; nothing else in this body does
.loop:
    call mem_cp_next            ; SI = the next claim this pass has not passed
    jc .tail
    call mem_cp_step            ; step the key past the ORIGINAL base, banked
                                ; here because a move is about to overwrite it
    call mem_can_move
    jc .pinned
                                ; mem_cp_mine, inlined: is it THIS pass's to
    mov ax, [ss:si+MC_DMA]      ; move (66.4)? Bit 15 is the door it came in
    xor ax, [mem_cp_msk]        ; by, complemented coming down, so it is 0
    add ax, ax                  ; exactly when it agrees with this pass - and
    jc .door                    ; `add` lifts that bit straight into the carry.
                                ; GOING UP, A BARRIER and NOT .pinned (.door):
                                ; the claim is MOVABLE, only not this pass's,
                                ; so the other pass packs it - and .pinned
                                ; would DISSOLVE it when it is a cheap cache.
                                ; A kept module image (top-down, MEM_P_MOD)
                                ; was dropped by every ascending pass that
                                ; way before the descending one could move it
                                ; (SPEC.md 2.8.3, tests/modcache.py). COMING
                                ; DOWN nothing runs after this pass (SPEC.md
                                ; 66.10.6), so a cheap bottom-up cache goes
                                ; to .pinned and dissolves, as mem_avail's
                                ; plan already counted it. A truly pinned
                                ; cache still dissolves: mem_can_move's arm
                                ; AX IS THIS WALK'S SCRATCH: the entry banks
                                ; it, and nothing in the loop carries a value
                                ; in it from one claim to the next (it was
                                ; banked round this, and inside mem_cp_dest,
                                ; until size pass 10)
                                ; **THE ROOM MODE THAT WAS HERE IS GONE**
                                ; (SPEC.md 66.10.4): BP=2 counted a movable
                                ; cache as DISSOLVED for mem_avail_lvl's sake,
                                ; and mem_cp_both - which arrived on another
                                ; branch and is that call site's walk now -
                                ; already does it, skipping a cheap claim
                                ; without advancing its fill point. Two fixes
                                ; to one question, and the survivor answers
                                ; both halves
    call mem_cp_dest            ; DI = where its bytes go: the fill point going
    cmp di, [ss:si+MC_SEG]      ; up, a block-length below it coming down, and
    je .stay                    ; off a 64KB page boundary its MC_DMA head
                                ; would straddle. Equal to its own base means
                                ; already where it belongs (NOT inline: built
                                ; and measured in size pass 10, the walk grows
                                ; past three short jcc's and they cost nine
                                ; bytes against the call's four)
    test bp, bp                 ; ...and only mode 1 TOUCHES anything: 0 is
    jz .count                   ; mem_compact's plan and counts
    ; --- mem_cp_move, INLINE (size pass 10: this was its one caller, and its
    ; header below is where the IF = 0 reasoning still lives). BX is dead
    ; here - .stay rebuilds the fill point from DI - so it carries the OLD
    ; base to mem_reloc_call directly, and DI comes back off mem_bcopy, which
    ; banks it (SI, the record, is banked here); CX and DX are spent, as they
    ; always were
    pushf
    cmp word [ss:si+MC_OWN], MEM_K_DRV
    jne .noff
    cli                         ; A DRIVER IMAGE MOVES AT IF = 0, AND ONLY ONE
.noff:
    mov cx, [ss:si+MC_PARA]     ; only what is claimed travels
    push si                     ; the RECORD: SI is about to become the source
    mov si, [ss:si+MC_SEG]
    call mem_bcopy              ; source SI, destination DI, CX paragraphs -
                                ; segment-stepped, so a block over 64KB moves
                                ; without a 16-bit offset ever binding, and
                                ; from the top down when DI is above SI
    pop si
    mov bx, [ss:si+MC_SEG]      ; BX = where it WAS, for the notification
    mov [ss:si+MC_SEG], di      ; the map follows the bytes...
%ifdef KERN_MEGA
    xchg ax, bx                 ; ...and its pair and SUBs with them
    MEM_MP mem_mpmove           ; (KERN-MEGA-MEMORY-PLAN MC7.4)
    xchg ax, bx
%endif
    mov dx, di                  ; ...and the holder follows the map (BX = old
%ifdef KERN_MEGA                ; base, DX = new)
    cmp byte [mega_on], 0       ; ...and in protected mode NOBODY is told:
    je .tell                    ; every holder holds the selector, which the
    call KERNEL_SEG:mem_ivt_relocf ; rebase has just aimed at the new bytes -
    jmp short .moved            ; BUT THE IVT, which stays REAL (KERN-MEGA-PLAN
.tell:                          ; 14.90)
%endif
    call mem_reloc_call
%ifdef KERN_MEGA
.moved:
%endif
    popf                        ; ...and IF back, whatever it was
.count:
    inc dx
.stay:
    mov bx, [mem_cp_msk]        ; the fill point advances past the DESTINATION
    not bx                      ; and not from the old fill point, because
    and bx, [ss:si+MC_PARA]     ; mem_cp_dest's page bump can put the two apart
    add bx, di                  ; (SPEC.md 66.4.2): coming down the destination
                                ; IS the new fill point; going up it is a
                                ; block-length below it
.next:
    jmp .loop
.tail:                          ; (HERE, in the middle, so the loop head's
                                ; `jc .tail` is short: below the barrier arms
                                ; it was the five-byte inverted jcc)
    call mem_cp_tail            ; ...and the run past everything, which is the
                                ; one compaction is usually enlarging
.done:
    pop di
    pop si
    pop bx
    pop ax
    pop bp
    ret
.door:                          ; MOVABLE, but through the other door (above):
    mov ax, [mem_cp_msk]        ; 0 going up, where the descending pass still
    inc ax                      ; packs it: a barrier. 0xFFFF coming down,
    jnz .barrier                ; where nothing will (SPEC.md 66.10.6): AX is
                                ; this walk's scratch, and 6 bytes and not
                                ; the 7 of a `cmp byte`, so the hot routines
                                ; behind it keep their parity (t_hotpar)
.pinned:                        ; ...unless it is a cache this pass may
    cmp byte [mem_pg_rank], 0   ; dissolve - mem_cp_drop, inlined (its header
    je .barrier                 ; carries the reasons for each test):
    call mem_fatw_dirty
    jc .barrier
    call mem_in_xfer
    jc .barrier
    call mem_pg_cheap
    jc .barrier                 ; (SPEC.md 66.10): the fill point does
                                ; NOT advance and no barrier is recorded, so
                                ; the plan counts exactly the room the run is
                                ; about to produce. The KEY has already stepped
                                ; past it, so it is not revisited
.dropped:
    test bp, bp                 ; BP = 0: only planning
    jz .count2
    push bx                     ; mem_cp_kill, inlined: the owner is told
    mov bx, [ss:si+MC_OWN]      ; BEFORE the record goes - mem_shed_one's
    call mem_pg_forget          ; order, for its reason - and BX, the FILL
    pop bx                      ; POINT, does not move
    MEM_MP mem_mpfree
    and word [ss:si+MC_SEG], 0  ; (`and`, flags dead - pass 16)
.count2:
    inc dx
    jmp short .next             ; ...through .stay's own jmp: .loop is out of
                                ; short reach from here
.barrier:
    call mem_cp_gap             ; the gap beside a pinned claim is a hole that
                                ; compaction cannot close - it is a barrier,
                                ; and claims past it still pack against it
    mov di, [ss:si+MC_SEG]      ; the fill point resumes past it: its end
    jmp short .stay             ; going up, its base coming down - which is
                                ; .stay's sum with the claim's OWN base in DI
                                ; for the destination (DI is dead outside
                                ; .stay: mem_cp_dest writes it before every
                                ; other read)

; -----------------------------------------------------------------------------
; mem_cp_move - the RUN pass's move - INLINE in mem_cp_walk since size pass
;               10 (it was the one caller); these are its notes
; in:  SI = the record, DI = where its bytes belong
; out: SI and DI preserved; BX, CX and DX are spent
;
; A DRIVER IMAGE MOVES AT IF=0, AND ONLY A DRIVER IMAGE (SPEC.md 66.6.3.1). Its
; vectors name the OLD segment until mem_region_reloc rewrites them, so an ISR
; taken between the copy and that rewrite runs the old copy - whose bytes are
; still intact but whose BSS is about to be left behind, so a write it makes
; there is lost. Six bytes closes the whole window, for every vector including
; the four SOUND.DRV installs while it is probing, where masking one line would
; not.
;
; WHAT IT COSTS is one image copy's worth of latency, charged once and only
; when a driver image actually moves: ~17 ms for the sound driver's 6KB, and
; ~50 ms - under one tick - for the largest image in the tree, ETHER's 18KB.
; That is the honest bound and not the typical case. What it costs: no tick,
; the PIC holding one pending; about two serial mouse packets, the 8250 keeping
; one byte of the ~six a 1200-baud mouse sends meanwhile, which mou_isr resyncs
; on the framing bit rather than corrupting; and a sound refill IRQ ~50 ms late.
; It cannot land inside a floppy transfer - dsk_xfer holds [sch_lock] and
; claims nothing - and it cannot land inside IRQ discovery, which runs on the
; UI task with a frame in the image that mem_in_nest already refuses on.
;
; Ordinary compaction is untouched: every other block takes this path with the
; flag unchanged. And no PACKAGE code runs inside it, a driver image's holder
; being mem_region_reloc and not a dispatcher.
; -----------------------------------------------------------------------------

; mem_cp_kill - the RUN pass's dissolve (module internal). The owner is told
; BEFORE the record goes - mem_shed_one's order, for its reason: there is no
; instant in which a kernel word names memory somebody else already holds. BX
; is the FILL POINT and does not move, which is what makes this walk the plan's
; step for step.
; (mem_cp_kill's body is at its one call site, mem_cp_walk's .dropped, since
; size pass 9.)

section .text                   ; A KERNEL RELOCATION PROC IS A NEAR PROC IN
                                ; .text: cw_mem_disp reaches it with `call bp`
                                ; and CS = KERNEL_SEG, so a .cold body would be
                                ; entered at the wrong segment - which is why
                                ; this block sits in .text inside a .cold file)
; -----------------------------------------------------------------------------
; mem_rr_walk - re-point every word in a table group from BX to DX (internal)
; in:  DS:SI = the group, ES = the segment its rows address, BX = the segment
;      they may name, DX = the one they should name
; out: SI past the group's terminator
; clobbers: AX, CX, DI (flags)
;
; ONE LOOP FOR FOUR ADDRESS SPACES, which is what makes the twelve holders of
; SPEC.md 66.6 cost a table row each instead of a loop each. A row is
; `dw base` + `db count` + `db stride`: four bytes, and a SCALAR is the row
; with count 1 and stride 0, so a lone kernel word costs the same four bytes it
; cost as an entry in a pointer list with a second loop to read it. The group
; ends at a zero base and the caller moves ES on and calls again - the kernel's
; own .bss through DS, .lowbss through SS, and the interrupt vectors through 0.
;
; SPEC.md 66.6.3.1. SIXTEEN VECTORS AND NOT 256, AND THAT IS THE WHOLE SAFETY
; OF IT. The first build of this walked the entire table on the argument that
; asking the 8086 is right about a driver that has not been written yet - and
; it CORRUPTED A MACHINE, which is the finding worth keeping: **the IVT is not
; a table of pointers.** Its unused slots are scratch, and third parties use
; them as such. Measured on `os8088_xt_hdd`, whose XT-IDE option ROM keeps two
; words at int C1h and int C3h: one of them read 0x8000, a package claim moved
; off 0x8000, this loop rewrote the ROM's word to 0x6000, and the hard disk
; then probed as **"No hardware found"** - a machine with no C: drive, from a
; heap compaction, silently. `tests/hdmove.py` is what caught it.
;
; So the loop is cut to the slots a driver can legitimately own: the hardware
; IRQ vectors. That is a FACT and not a guess - a driver hooks its own IRQ line
; and there is nowhere else for one to go (SPEC.md 51) - and it is the same
; argument SPEC.md 66.3 rule 5 makes against a stack scan, one address space
; along: a sweep that PATCHES on a coincidence corrupts, where one that merely
; refuses is only conservative. The old mem_ivt_names had the identical false
; positive and was harmless, because all it did was pin. The rule survives the
; merge as two ROWS of eight rather than a loop of its own.
; -----------------------------------------------------------------------------
mem_rr_walk:
.row:
    lodsw                       ; AX = the base of this row's first word
    xchg ax, di
    or di, di
    jz .done                    ; a zero base ends the group
    lodsw                       ; AL = how many, AH = the stride between them
    xchg ax, cx                 ; CL = how many, CH = the stride
    mov al, ch
    cbw                         ; AX = the stride - every one is under 128,
    xor ch, ch                  ; which MEM_RR_ROW asserts; a SCALAR row's is
.l:                             ; 0 and its count 1, so it never uses it
    cmp [es:di], bx
    jne .n
    mov [es:di], dx
.n:
    add di, ax
    loop .l
    jmp short .row
.done:
    ret
%ifdef KERN_MEGA
%ifdef OS88_DRIVERS
; mem_ivt_relocf - FAR, kern_mega in protected mode: a block moved from
; paragraph BX to DX -> the IVT's rows (mem_rr_ivt: IRQ0-15 and int 33h) follow
; it, and the IDT is re-read from them. Every register kept.
;
; WHY ONLY THE IVT (KERN-MEGA-PLAN 14.90). A protected-mode move tells nobody:
; every holder holds the block's SELECTOR, which mega_mpmovef has just rebased
; (KERN-MEGA-MEMORY-PLAN MC7.4). The IVT is the one holder that cannot - its
; rows stay REAL, because a real-mode BIOS during a reflection (the PIC stays
; at 20h, and mega_ivt_sync copies IVT 08h-0Fh to 20h-27h for it) and a DOS
; trip are what read them, and mega_ivt_sync writes a driver's stamped CS
; back as its image's PARAGRAPH. So a Sound Blaster image moved while the
; card idled left IRQ5's real-mode vector on the vacated block, and the next
; IRQ to land inside an int 13h ran whatever the heap put there.
mem_ivt_relocf:
 cpu 286                        ; (protected mode only: its one caller,
    pusha                       ; mem_cp_walk's move, tests [mega_on] just
 cpu 8086                       ; before. pusha for four pushes, a leaf eight
                                ; bytes deeper - kern_mega size pass 3, -6
                                ; with the popa)
    push es
    cld
    mov si, mem_rr_ivt
    MEGA_SEG0 es                ; segment 0 is the NULL selector
    call mem_rr_walk
    pop es
 cpu 286
    popa
 cpu 8086
    jmp mega_ivt_syncf          ; ...and the gates: its retf is this one's
%endif                          ; (a tail jump, kern_mega size pass 3, -3)
%endif
mem_rr_none equ mem_rr_walk.done ; the relocation proc of a claim whose word
                                ; is a ROW above: nothing left to do (kernel
                                ; size pass 14)

; -----------------------------------------------------------------------------
; mem_region_reloc - THE KERNEL'S HALF of a package REGION's move (SPEC.md 66.6)
; in:  BX = the base segment it WAS at, DX = the base it is at NOW
; out: nothing; every register preserved
;
; SPEC.md 66.6 lists twelve holders and it listed four for a year. Each of the
; seven that were missing fails in a way nobody would trace back to a
; compaction - a stale [menu_seg] draws every bar title out of the wrong
; segment, a stale [fdlg_rqsp] makes the completion callback silently skip so
; the user's Save does nothing at all.
;
; UNCONDITIONAL, and that is the design: a block that is not a region matches
; no row here, and the walk is ~70 compares against a
; rep movsw of up to 64KB. Making it conditional would put a second copy of
; "is this a region" somewhere that has to be kept agreeing with mem_is_region.
;
; FOUR ADDRESS SPACES and ONE LOOP, mem_rr_walk, called once per group of
; mem_rr_tab. wm_wins, inst_tab, drv_tab and the lone words are .bss and
; reached through DS; menu_bar is .lowbss and mem_tab is the claim table, both
; reached through SS (SPEC.md 2.6); and the hardware IRQ vectors through
; segment 0 (SPEC.md 66.6.3.1).
;
; What needs NOTHING is most of the kernel: sound grants, XMS blocks, toast
; ownership, the dock, the clipboard, wm_owner and every wm_about / wm_onwk /
; wm_oncl / wm_onrc / wm_pref hook are keyed on an instance SLOT or on a near
; offset read live through W_SEG. And a package's own code needs nothing at
; all - it is org 0 with no relocation of any kind, so every near offset inside
; the image survives untouched and only SEGMENT words are ever wrong.
; -----------------------------------------------------------------------------
mem_region_reloc:
    call kent_bp                ; = push ax/bx/cx/dx/si/di/bp, and ES: the
    push es                     ; ladder's whole run, so the worker block's
                                ; own DX/BP bank and the later `push bx` went
                                ; with the five pushes and six pops (kernel
                                ; size pass 16, -10; per region MOVE, beside a
                                ; rep movsw of up to 64KB)
    cld                         ; mem_rr_walk reads its rows with `lodsw`
    mov si, mem_rr_tab
    push ds
    pop es                      ; ES = KERNEL_SEG: wm_wins, inst_tab, drv_tab
    call mem_rr_walk            ; and the eight lone words, all .bss
    push ss
    pop es                      ; ES = LOW_SEG: the menu bar and the claim map
    call mem_rr_walk
%ifdef OS88_DRIVERS
%ifdef KERN_MEGA
    MEGA_SEG0 es                  ; segment 0 is the NULL selector (no zero:
%else                           ; mem_rr_walk's lodsw writes AX first)
    mov es, di                  ; ES = 0: the hardware IRQ vectors, the fourth
                                ; - and DI IS 0, mem_rr_walk's only exit being
                                ; the zero word that ends a group (kernel size
                                ; pass 17, -2: `xor ax, ax` / `mov es, ax`)
%endif
    call mem_rr_walk            ; address space and the only one outside this
%ifdef KERN_MEGA                ; kernel (SPEC.md 66.6.3.1) - and on kern_mega
    TEXTCALL mega_ivt_syncf     ; the IDT reads those vectors, not the IVT
%endif
%endif
    ; ...AND A WORKER STANDING ON THE OLD SEGMENT is re-entered at the new one
    ; (SPEC.md 66.6.2). The other half of mem_frameless's 66.6.2 arm: that one
    ; decided the move was allowed, this makes it true. A region that owns no
    ; worker, or one whose package never declared a restart point, matches
    ; nothing here and pays four compares - and could not have got this far
    ; anyway, mem_can_move having refused it.
    ;
    ; IT LOOKS UP THE **NEW** SEGMENT, and that is not a shortcut: the walk
    ; above has already put every I_SPTR right, so the record that matches BX
    ; no longer exists and DX is the only thing that finds it. Moving this
    ; above the walk would silently stop finding anything.
    ;
    mov bx, dx
    call inst_of_seg            ; DI = the live KIND_PKG record at the new base
    jc .nowk
    mov al, [di+I_TASK]
    cmp al, 0xFF
    je .nowk                    ; no worker: nothing to re-enter
    call inst_fhome_idx         ; BX = the slot, the one place the side tables'
    shl bx, 1                   ; indexing lives
    mov cx, [bx+inst_restart]
    jcxz .nowk                  ; never declared: it cannot have moved, and if
                                ; it did, the wrong thing to do is guess
    ; --- sch_wk_restart, INLINE (size pass 10; it had this one caller): throw
    ; the worker's stack away and re-enter it (SPEC.md 66.6.2). AL = the task
    ; slot, DX = the new segment, CX = the entry offset. task_spawn's tail,
    ; run again on a slot that ALREADY EXISTS - the one way past SPEC.md
    ; 66.6.1's limit: a worker's stack carries its own package's segment from
    ; before its first instruction and at depths nothing can find
    ; (docs/plans/HEAP-UNPIN-PLAN.md 4.1), so the answer is to arrange for the
    ; stack not to matter, which only the package can authorise
    ; (OSAPI_TASK_RESTARTABLE). A REBUILD IN PLACE AND NOT A KILL AND
    ; RESPAWN: a respawn can FAIL (first fit over a busy table), and
    ; task_exit releases the INSTANCE record with the task. The slice keeps
    ; its 0xCC fill and its SCH_MAGIC canary - properties of a slice already
    ; cut, and the high-water mark tools/stkwater.py reads stays the deepest
    ; this worker has ever been. Every register is this routine's own
    ; bank's (the ladder's), and the flags ride the pushf.
    pushf
    cli                         ; the frame below is what sch_switch resumes
                                ; from, so it is built whole or not at all
    mov bp, dx                  ; BP = the segment, sch_frame's DS and CS
    cbw                         ; AX = the slot (under MAX_TASKS: AH = 0)
    mov si, ax
    mov byte [si+sch_parked], 0 ; **IT MUST CLEAR [sch_parked].** The worker
                                ; is standing in inst_park_hold or gfx_lock's
                                ; .block arm, and BOTH clear that byte on the
                                ; way out - a way out this has just deleted.
                                ; Left set, inst_seg_parked answers "parked"
                                ; for ever and the next compaction moves the
                                ; claims of a worker that is running. (Its
                                ; [gfx_lock_want] stays set, harmlessly: SPEC.md
                                ; 7.3 makes it a fairness hint.)
    shl si, 1                   ; SI = slot*2, the index BOTH slice tables take
    mov di, [si+sch_stkbase]
    add di, [si+sch_stksize]    ; base + size = the slice TOP...
    sub di, SCH_FRAME           ; ...and the frame is carved from it, exactly
    shl si, 1                   ; as task_spawn carves it. T_SIZE = 8, so the
    shl si, 1                   ; record index is two more open shifts
    mov [si+sch_tasks+T_SP], di
    mov dx, bx                  ; DX = THE INSTANCE INDEX and not the task
    shr dx, 1                   ; slot: it is task_spawn's spawn argument
                                ; and the worker's documented `in:` - and BX
                                ; is still inst_fhome_idx's slot x 2, which
                                ; is that index (inst_pkg_spawn's DX, whose DL
                                ; is the T_INST this read until kernel size
                                ; pass 21: -2)
    mov si, cx                  ; SI = the entry, the builder's register
    push ss
    pop es                      ; ES = LOW_SEG: the frame lives there and DS
                                ; cannot reach it - and DF is still the 0 of
                                ; the entry's `cld` (kernel size pass 21, -1)
    call sch_frame              ; ...and the same twelve words task_spawn
    popf                        ; writes, from the same body
.nowk:
    jmp kret_es

; --- THE TWELVE HOLDERS, AS ROWS (SPEC.md 66.6) ------------------------------
; `dw base, db count, db stride`, in three groups by the segment they live in.
; What needs NOTHING is most of the kernel: sound grants, XMS blocks, toast
; ownership, the dock, the clipboard, wm_owner and every wm_about / wm_onwk /
; wm_oncl / wm_onrc / wm_pref hook are keyed on an instance SLOT or on a near
; offset read live through W_SEG. And a package's own code needs nothing at
; all - it is org 0 with no relocation of any kind, so every near offset inside
; the image survives untouched and only SEGMENT words are ever wrong.
%macro MEM_RR_ROW 3
    dw %1
    db %2, (%3) | ((%3) & 0x80) << 1    ; = the stride, and "byte data exceeds
%endmacro                       ; bounds" (an error under -w+error) when it is
                                ; 128 or more: mem_rr_walk widens it with cbw.
                                ; An %if cannot say it - three of the strides
                                ; are defined in modules included after this
%macro MEM_RR_ONE 1
    dw %1
    db 1, 0                     ; a lone word: one of it, and no stride
%endmacro
mem_rr_tab:
    ; --- ES = KERNEL_SEG, the kernel's own .bss --------------------------
    MEM_RR_ROW wm_wins + W_SEG,   MAX_WIN,  WIN_SIZE
    MEM_RR_ROW inst_tab + I_SPTR, INST_MAX, I_RECSZ
    ; A DRIVER IMAGE (SPEC.md 66.6.3) is named the same way a region is: by
    ; kernel words in tables. It is rows here rather than a proc of its own
    ; because mem_region_reloc already runs unconditionally for every move
    ; (mem_reloc_call), and a block that is not a driver matches none of them.
%ifdef OS88_DRIVERS
    MEM_RR_ROW drv_tab + DRVR_SEG, DRV_MAX, DRVR_SIZE
    MEM_RR_ROW drv_fseg,    DRVC_MAX,       4   ; EVERY published class's fast
%endif                                          ; path, contiguous BY DESIGN
                                                ; (driver.inc:841). It said 5
                                                ; through two appended classes
                                                ; - DRVC_POINT's and DRVC_EMS's
                                                ; segments went stale on a move
                                                ; - so it names the ceiling now
    ; A DONATED listing claim had two rows here - dsk_vtab's DV_SEG and the
    ; live [dsk_dseg] - and SPEC.md 22.6 retired the donation, so DV_SEG can
    ; no longer name one.
    MEM_RR_ONE dsk_dseg         ; ...but [dsk_dseg] STILL CAN, and after 22.6.3
                                ; it always does: fmv_load aims dsk_dest_x at
                                ; the window's own FS_VSEG (files.inc), which
                                ; is MOVABLE on kern_big, and the mount then
                                ; reaches mem_claim through ico_need - so a
                                ; compaction inside the harvest moves the
                                ; cache while fm_reloc patches FS_VSEG and
                                ; [fm_vseg] and NOT this word. The sort and
                                ; every ico_ref_set below it write through
                                ; `mov es, [dsk_dseg]`
    ; TWO ADJACENT WORDS ARE ONE ROW, and each pair carries a %error beside its
    ; own declaration to keep it that way: a row is four bytes whether it names
    ; one word or twelve, so a neighbour rides free - and an edit that puts
    ; something between them fails the build where the words are declared
    ; rather than silently dropping a holder here.
    MEM_RR_ROW menu_seg, 2, 2   ; the bar's owner, and the DROPPED menu, which
                                ; is live in exactly the context SPEC.md 66.3
                                ; rule 3 names
%ifdef KERN_MEGA                ; (in mem_rr_lone off kern_mega, pass 15)
    MEM_RR_ONE fdlg_rqsp        ; the file dialog's staleness cookie
%endif
%ifdef KERN_BIG
    MEM_RR_ROW hb_dosseg, 2, 2  ; the DOS handoff's posted region (SPEC.md
                                ; 96.40.8) and the driver file dialog's
                                ; image; kern_small has neither - no
                                ; HIBER.DRV, and its dialog slot is a
%endif                          ; refusing stub with no state (62.9.15)
%ifdef MOD_CACHE
%ifndef KERN_MEGA               ; (kern_mega keeps only in protected mode,
    MEM_RR_ROW mod_tab + MODR_SEG, MOD_MAX, MODR_SIZE ; a KEPT module image,
%endif                          ; where a move rebases the selector MODR_SEG
                                ; holds and tells nobody: SPEC.md 2.8.3.3)
                                ; movable from its drop to its re-adoption
                                ; (mod.inc, SPEC.md 2.8.3); a LIVE one is
                                ; MEM_K_MOD and never moves, so its row never
                                ; matches a moving base
%endif
    MEM_RR_ROW dskw_seg, 3, 2   ; a CALLER's segment, the advancing one and
                                ; a compressed read's destination, banked
                                ; across a whole file transfer: three adjacent
                                ; words (diskw.inc's %error keeps them so)
    ; ...and the driver words that are NOT in drv_tab. Three of them are rows
    ; shaped like a drv_tab row and deliberately outside it (SPEC.md 41.12.5),
    ; and a walk of the table alone would miss every one.
%ifdef OS88_DRIVERS
    MEM_RR_ONE ss_row + DRVR_SEG    ; SAVER.DRV (kernel/blank.inc)
%ifndef KERN_MEGA
    MEM_RR_ONE xm_row + DRVR_SEG    ; XMEM.DRV (kernel/xmem.inc)
%endif
%ifdef KERN_MEGA                    ; (in mem_rr_lone off kern_mega, pass 15)
    MEM_RR_ONE drv_blkseg           ; the block-verb far pointer's segment half
%endif
%endif
%ifdef KERN_BIG
    MEM_RR_ONE thmv_row + DRVR_SEG  ; THMPAL.DRV (kernel/vga12.inc, SPEC.md
                                    ; 76.14.14): cached while the panel is open,
                                    ; so a compaction can move it under us
%endif
%ifdef KERN_MEGA
    MEM_RR_ONE desk_svc_seg         ; THE SERVICE ZONE's driver (desk.inc,
                                    ; SPEC.md 26.7): registered at attach, in
                                    ; real mode, and drv_hiboot_f then moves
                                    ; the image above 1MB through this walk -
                                    ; so the word kept the conventional
                                    ; segment, osapi_desk_item_x's withdraw
                                    ; compared it with the driver's selector
                                    ; and refused, and unticking Ethernet left
                                    ; the Wire's zone on the desktop for good
                                    ; (KERN-MEGA-PLAN 14.86, tests/wirezone.py)
%endif
%ifdef VID_EXT
    MEM_RR_ONE vx_ep + 2            ; VESA.DRV's hook entry, a far pointer
                                    ; into its image (kernel/vidext.inc, SPEC.md
                                    ; 120.3.2): a moved image is otherwise
                                    ; called at its OLD address
%endif
%ifndef KERN_MEGA
    ; FOUR KERNEL WORDS whose relocation procs were `cmp bx, [w] / jne /
    ; mov [w], dx / ret`, eleven bytes each against a four-byte row (kernel
    ; size pass 14). Each declares itself movable with mem_rr_none, the walk's
    ; own `ret`, and is EXACT because its word is 0 whenever its claim is
    ; gone: the free paths zero it (menu_drop's and stm_shut's xchg,
    ; dsk_rah_redo's store, asc_use's exit, which zeroes before it frees)
    ; and mem_shed_one zeroes the caches' through mem_pg_own,
    ; so it never holds a base that is not its own live claim. Not on
    ; kern_mega, where [ico_seg] and [dsk_rah_seg] can hold a SELECTOR
    ;
    ; ...and AS TWO ROWS, not six (kernel size pass 15): a row names a run of
    ; adjacent words for its four bytes, so the lone words were gathered -
    ; [ico_seg] and [dsk_rah_seg] side by side in disk.inc (kerndos assembles
    ; that file too, so they stay there), and the rest in mem_rr_lone below,
    ; which also took [clip_seg] and [sc_seg]: their procs were a bare
    ; `mov [w], dx / ret`, and each word is zeroed before its claim is freed
    ; (clip_drop's, ovl_sc_free's and sc_m_kb's stores; nothing between the
    ; free and the store can compact) and set only from the claim's own base,
    ; so a row is as exact for them as for the four above
    MEM_RR_ROW ico_seg, 2, 2        ; ...and dsk_rah_seg
    MEM_RR_ROW mem_rr_lone, (mem_rr_lone_end - mem_rr_lone) / 2, 2
%endif
    dw 0
    ; --- ES = LOW_SEG (SPEC.md 2.6) --------------------------------------
    MEM_RR_ROW menu_bar + MB_SEG, MENU_BARMAX, MB_ENTSZ  ; .lowbss (SPEC.md 12.2)
    MEM_RR_ROW mem_tab + MC_OWN,  MEM_MAX,     MC_SIZE   ; a package's DATA
    dw 0                                                 ; claims are owned by
                                                         ; the segment it runs
                                                         ; in (SPEC.md 50.2)
%ifdef OS88_DRIVERS
    ; --- ES = 0, the hardware IRQ vectors --------------------------------
    ; A vector into a driver image names it by SEGMENT and its OFFSET does not
    ; move, so the patch is the one every other row here gets - and it is what
    ; lets SOUND.DRV's image move at all, that driver being the only one in the
    ; tree that hooks a vector and hooking FIVE of them: `sbl_isr` on its IRQ
    ; plus four candidates it installs a stub in while finding it. No driver in
    ; the tree reaches IRQ8..15 yet - sbl_f_irqdisc is `add al, 8` and so 8-bit
    ; only - and a 16-bit card on IRQ 10 would land there, so the second eight
    ; are covered for four bytes rather than left as the next reader's trap.
mem_rr_ivt:                         ; (kern_mega's mem_ivt_relocf walks from here)
    MEM_RR_ROW 0x08*4 + 2, 8, 4     ; IRQ0..7  -> int 08h..0Fh, the SEGMENT half
    MEM_RR_ROW 0x70*4 + 2, 8, 4     ; IRQ8..15 -> int 70h..77h
    ; ...and int 33h, the POINTING class's own vector (SPEC.md 66.6.3.1,
    ; 9.12.7). USBMOUSE.DRV's PicoMEM backend hooks it, because the card's
    ; IRQ multiplexer hands each report to `int 33h AX=0060h` - so a move
    ; left the vector on the OLD copy, whose bytes still ran and whose feed
    ; the fence then refused: a pointer dead for the session with nothing
    ; else wrong (docs/FIELD-NOTES.md 67, after a Video Player play). Not
    ; scratch on any machine: it is the mouse driver's interrupt or nothing
    MEM_RR_ONE 0x33*4 + 2
    dw 0
%endif
section .cold

; -----------------------------------------------------------------------------
; mem_reloc_call - tell a holder its block moved (module internal)
; in:  SI = the record, BX = the old base segment, DX = the new one
; out: nothing (all registers preserved)
;
; wm_pkgcall's shape, with the far pointer taken out of the claim record
; instead of a window record - which is drv_call's relationship to it as well
; (SPEC.md 51). So a holder writes an ordinary near proc with a near `ret`
; and never a `retf`, exactly as it does for W_PAINT: the dispatcher at
; PKG_DISP owns the far boundary, and a missing `retf` cannot exist because
; nobody writes one.
;
; The kernel's own holders go through cw_mem_disp, which is that same three
; bytes living in .text - so a kernel relocation proc is a near proc in .text
; too, whatever section the module around it is in. memory.inc is .cold, so
; this could not be a near call in any case (tools/os88ovlchk.py refuses one),
; and making both cases far makes them one code path rather than two.
;
; DS is the holder's, because the proc's whole job is to write the holder's
; own data. ES is KERNEL_SEG, wm_pkgcall's promise, so a package proc may read
; the kernel structures it is used to reading.
; -----------------------------------------------------------------------------
; The far pointer is BUILT rather than written as an immediate, because the
; 8086 has no `call far <reg>:<imm>` and this module is `.cold`, where a data
; directive is refused outright (tools/os88ovlchk.py, SPEC.md 2.6 rule 1). It
; is staged in `.lowbss` and reached with an `ss:` override for the reason
; mem_tab is: DS belongs to the HOLDER by the time the call goes out, so a
; scratch word in the kernel's own segment would be unreachable at exactly the
; instruction that needs it. One word of shared state, and it is safe because
; the compactor is not re-entrant ([mem_cp_busy]) and runs with [sch_lock]
; raised.
%ifdef KERN_MEGA
; -----------------------------------------------------------------------------
; mem_hitag - is BX a kernel cache tag that may live ABOVE 1MB (KERN-MEGA-PLAN
; item 84)? CF = 0 yes. The census's list: the window save-unders, the menu
; save-under, the icon store, the multi-file list and the clipboard - every
; use of each is a segment-register load and offsets inside it, never a BIOS
; buffer, a DMA head or paragraph arithmetic - and the FAT windows, since item
; 85 bounces a selector a RUN at a time. Not anything the compactor or a
; regrow must reach - except the desktop shortcuts' table and a mounted image's
; run table (KERN-MEGA-PLAN 14.121): every use of either is a segment load too,
; and mem_regrow resizes a pool block in the pool (mega_kregrowf), so a
; shortcut added after the switch no longer lands in conventional memory.
; Clobbers nothing else
;
; mem_hipool - mem_free_x's and mem_regrow's question: is DX a POOL selector
; (mem_ishidx) AND BX one of these tags? CF = 0 both. Five bytes in front of
; mem_hitag where each site spent ten (kern_mega size pass 3, -5)
; -----------------------------------------------------------------------------
mem_hipool:
    call mem_ishidx
    jc mem_hitag.no
mem_hitag:
    cmp bx, MEM_P_ICO
    je .yes
    cmp bx, MEM_K_SC
    je .yes
    cmp bx, MEM_K_IMG
    je .yes
    cmp bx, MEM_P_MSAVE
    je .yes
    cmp bx, MEM_K_CLIP
    je .yes
%ifdef FM_MSEL
    cmp bx, MEM_P_FLIST
    je .yes
%endif
    cmp bx, MEM_P_FATW          ; the FAT windows (item 86): nine sectors, so
    jb .nofw                    ; a selector window loads and flushes as ONE
    cmp bx, MEM_P_FATW + MEM_P_FATW_N ; run through the landing (item 85)
    jb .yes
.nofw:
    cmp bx, MEM_P_WSAVE
    jb .no
    cmp bx, MEM_P_WSAVE + MAX_WIN
    jae .no
.yes:
    SKIPF1                      ; CF = 0 over .no's stc, one ret for both
.no:                            ; (kernel size pass 16, -1)
    stc
    ret

;-----------------------------------------------------------------------------
; mem_xlatf - FAR, once, straight after mega_enter (KERN-MEGA-MEMORY-PLAN
; MC7.4): every claim the boot made in real mode is named by its PHYSICAL base,
; and from here on its value is its pair's DATA selector. So each live record
; whose two differ runs the relocation protocol once, exactly as a move does -
; BX = the base it was named by, DX = the selector - which re-points every row
; mem_region_reloc walks (driver rows, the class fast paths, the claim owners,
; the IRQ vectors and through them the IDT) and calls the holder's own proc
; where the record declares one. A pinned record (MC_RLOC = 0) gets the
; kernel's half only: nothing else was told it could ever change. Real mode
; (a machine mega_enter could not drive): nothing to do. Clobbers nothing
; -----------------------------------------------------------------------------
mem_xlatf:
    cmp byte [mega_on], 0
    je .ret
    push ax
    push bx
    push dx
    push si
    push bp
    mov si, MEM_FIRST
.l:
    call mem_next
    jc .done
    call mem_val                ; AX = the selector
    mov bx, [ss:si+MC_SEG]
    cmp ax, bx
    je .l
    xchg ax, dx                 ; BX = the base, DX = the selector
    cmp word [ss:si+MC_RLOC], 0
    je .kern
    call mem_reloc_call         ; both halves, as the compactor's move
    jmp short .l
.kern:
    mov bp, mem_region_reloc    ; the kernel's half alone
    call KERNEL_SEG:cw_mem_disp
    jmp short .l
.done:
    pop bp
    pop si
    pop dx
    pop bx
    pop ax
.ret:
    retf

; -----------------------------------------------------------------------------
; mem_hicaches_f - FAR, once, after mega_enter: the caches the boot claimed in
; real mode, up now that there is a pool (item 84). The window save-unders
; are DROPPED - they are a redraw's shortcut, and the next raise re-takes
; each above 1MB - and the icon store is MOVED, because the listings hold
; references into it: a copy, [ico_seg] swapped with interrupts off, and the
; low claim freed. The glyph table's copy (MEM_K_FONT) moves the same way
; (KERN-MEGA-PLAN 14.120). Clobbers nothing
; -----------------------------------------------------------------------------
mem_hicaches_f:
    cmp byte [ss:mega_pm], 0
    je .ret
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push ds
    push es
    call KERNEL_SEG:wm_su_drop_allf
    mov si, ico_seg
    mov bx, MEM_P_ICO
    call .one
    mov si, font_seg            ; ...and the GLYPH TABLE'S COPY (KERN-MEGA-PLAN
    mov bx, MEM_K_FONT          ; 14.120): font_init took it top-down in real
    call .one                   ; mode, so it sat at the conventional ceiling
                                ; for the whole session - a kilobyte of the
                                ; DOS trip's arena and of a bridge's low piece
                                ; for a table whose every use is a segment-
                                ; register load. A ROM pointer, or a baked
                                ; face's LOW_SEG, is no MEM_K_FONT claim and
                                ; mem_find_own refuses it: nothing done
    mov si, sc_seg              ; ...the DESKTOP SHORTCUTS' table (14.121),
    mov bx, MEM_K_SC            ; read out of SYSTEM.CFG by the boot overlay
    call .one                   ; in real mode...
    mov si, dsk_fatseg          ; ...the boot's FAT WINDOWS, each MOVED with
    call .xl                    ; its sectors (dsk_fatw_lowf used to drop the
    mov si, dsk_fatwc           ; idle ones by paragraph and so freed nothing,
    mov bx, MEM_P_FATW          ; leaking a 5KB record low for the session).
.fw:                            ; mem_xlatf's walk has no row for their words
    push si                     ; - they are a cache's, which nothing moves -
    call .xl                    ; so each is named by its SELECTOR here first
    call .one
    pop si
    inc si
    inc si
    inc bx
    cmp bx, MEM_P_FATW + MEM_P_FATW_N
    jb .fw
    cmp byte [dsk_rah_hi], 0    ; ...and the READ-AHEAD STORE, 32KB, with its
    jne .rdone                  ; chunks: above 1MB a fill reads into the 5KB
    mov si, dsk_rah_seg         ; landing below and copies up (dsk_rah_wanthi,
    mov bx, MEM_P_DIRW          ; KERN-MEGA-PLAN 13.3). mega_pmtail's
    call .one                   ; dsk_rah_redof re-solved it by paragraph
    MEGA_ISHI [dsk_rah_seg]     ; before mem_xlatf, which freed nothing
    jc .rdone
    mov byte [dsk_rah_hi], 1
    call dsk_rah_land           ; (refused: the store serves what it holds
.rdone:                         ; and fills nothing until a mount re-takes it)
    pop es
    pop ds
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    retf
; .xl - SI = a word that may still name a claim by its PARAGRAPH: its
; selector instead (mem_val). Clobbers AX, DI
.xl:
    mov ax, [si]
    push si
    mov si, MEM_FIRST
.xn:
    call mem_next
    jc .xo
    cmp [ss:si+MC_SEG], ax
    jne .xn
    call mem_val
    pop di
    mov [di], ax
    mov si, di
    ret
.xo:
    pop si
    ret
; .one - SI = the word naming a claim, BX = its tag: the claim to a pool block
; of its size, the word swapped with interrupts off, the low claim freed. Any
; refusal leaves it where it is. Clobbers AX, CX, DX, SI, DI, ES
.one:
    mov dx, [si]
    or dx, dx
    jz .done
    MEGA_ISHI dx
    jnc .done                   ; already above 1MB
    push si
    push bx
    call mem_find_own           ; SI = its record: its size
    mov cx, [ss:si+MC_PARA]
    pop bx
    pop si
    jc .done
    cmp cx, 63 << 6
    ja .done
    push cx
    shl cx, 1
    shl cx, 1
    shl cx, 1
    shl cx, 1                   ; bytes
    call MEGA_SEL_CODE:mega_hiclaimf   ; AX = the selector
    pop cx
    jc .done
    shl cx, 1
    shl cx, 1
    shl cx, 1                   ; words
    pushf
    cli
    push si
    push ds
    mov es, ax
    mov ds, dx
    xor si, si
    xor di, di
    cld
    rep movsw
    pop ds
    pop si
    mov [si], ax                ; the store is up here from now on
    cmp [dsk_fatseg], dx        ; ...and a FAT window that is the LIVE one is
    jne .nlive                  ; also [dsk_fatseg] (SPEC.md 18.8.4)
    mov [dsk_fatseg], ax
.nlive:
    popf
    call mem_free_x.conv        ; ...and the low claim goes (BX, DX kept)
.done:
    ret

; -----------------------------------------------------------------------------
; mem_hiclaims - (drv_hiboot_f) ES = a driver whose header says
; OS88_DRV_HICLAIM: each claim it holds that it declared MOVABLE, that no DMA
; head constrains and that is 64KB or less goes ABOVE 1MB (KERN-MEGA-PLAN
; item 83). mega_claimhf makes the pool block and its selector under the
; driver's owner; the bytes are copied and the holder's relocation proc told
; (BX = the old segment, DX = the selector, its DS its own, through
; PKG_DISP) with interrupts off, so nothing reads the block half-moved; then
; the conventional claim is freed. Its attach made these in real mode, before
; there was a pool. Clobbers nothing
; -----------------------------------------------------------------------------
mem_hiclaims:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push ds
    mov si, mem_tab
.l:
    cmp word [ss:si+MC_SEG], 0
    je .n
    mov ax, es
    cmp [ss:si+MC_OWN], ax
    jne .n
    cmp word [ss:si+MC_RLOC], 0
    je .n                       ; pinned: whatever names it, it said so
    test word [ss:si+MC_DMA], MC_DMA_HEAD
    jnz .n                      ; a DMA head: the 8237's, conventional
    mov ax, [ss:si+MC_PARA]
    cmp ax, 0x1000
    ja .n
    add ax, 63                  ; AX = the KB that HOLDS it, rounded UP: a
    mov cl, 6                   ; claim is a granule and not a KB (SPEC.md
    shr ax, cl                  ; 50.2.1), and the copy below moves all of
                                ; MC_PARA - a KB rounded down was a pool block
                                ; the copy ran off the end of
    call COLD_SEG:mega_claimhf    ; DX = a selector over a pool block
    jc .n
    mov bx, [ss:si+MC_SEG]      ; BX = the old segment
    mov bp, [ss:si+MC_RLOC]     ; BP = the holder's proc
    mov cx, [ss:si+MC_PARA]
    shl cx, 1
    shl cx, 1
    shl cx, 1                   ; CX = its words
    push si
    push es
    pushf
    cli
    push es                     ; (the holder's DS, for its proc)
    mov ds, bx
    mov es, dx
    xor si, si
    xor di, di
    cld
    rep movsw
    pop ds                      ; DS = the driver
    push ax
    KDATAR_C ax
    mov es, ax                  ; ES = the kernel's, as every callback has it
    pop ax
    mov ax, ds
    MEGA_PCALL PKG_DISP, ax     ; its proc: BX the old base, DX the new
    popf
    pop es
    pop si
    KDATAR_C ax
    mov ds, ax
    push bx
    mov dx, bx                  ; ...and the conventional claim goes back
    mov bx, es
    call mem_free_x
    pop bx
.n:
    add si, MC_SIZE
    cmp si, mem_tab + MEM_MAX * MC_SIZE
    jb .l
    pop ds
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%endif

mem_reloc_call:
    call kentc_bp               ; KENT: push ax..bp
                                ; ALL of them, because the proc is a window
                                ; callback in every other respect and a window
                                ; callback may clobber AX/BX/CX/DX/SI/DI/ES
                                ; (SPEC.md 13). mem_cp_run reads SI - the
                                ; record - straight after this returns, and a
                                ; proc that used SI would have moved the fill
    push ds                     ; point onto a live block
    push es
    KDATAR_CA
    mov es, ax                  ; wm_pkgcall's ES contract: the callback may
                                ; read the kernel structures it always reads.
                                ; NAMED and not `push cs`, which in .cold is
                                ; COLD_SEG and would be quietly wrong

    ; THE KERNEL IS A HOLDER OF CLAIMS IT DOES NOT OWN (SPEC.md 66.5.10.2).
    ; A package's region, a driver's image and an overlay are all named by
    ; KERNEL words on this side of the ABI, where the owner's own proc cannot
    ; go. So the kernel's half runs FIRST, unconditionally, for every move: a
    ; record that no row names costs a handful of compares against a rep movsb
    ; of up to 64KB. Unconditional is the design - the next holder is covered
    ; the day it gets a row, with nothing to remember at the call site. BX and
    ; DX are the parameters for the owner's call below and mem_region_reloc
    ; preserves both.
    ;
    ; **A DONATED LISTING CLAIM WAS THE WORKED EXAMPLE HERE AND IS GONE**
    ; (SPEC.md 22.6): osapi_vol_add's DX took one, dsk_vtab's DV_SEG and
    ; [dsk_dseg] were its two rows, and no volume donates now. The argument is
    ; unchanged and the rows it was made about are not the only ones.
    mov ds, ax                  ; DS = KERNEL_SEG: a kernel proc's own
    mov bp, mem_region_reloc    ; THE KERNEL'S HALF, for the reason above and
    call KERNEL_SEG:cw_mem_disp ; (a direct far call: the pointer this staged
                                ; in mem_fptr first is the .kernel arm's now,
                                ; kernel size pass 16, -8). SPEC.md
                                ; 66.6.1's: a region, a driver image
                                ; and a donated listing alike are named by
                                ; kernel words the owner's own proc cannot
                                ; reach, and a block that is none of them
                                ; matches no row

    mov bp, [ss:si+MC_RLOC]     ; BP = the proc, PKG_DISP's own contract
    mov ax, [ss:si+MC_OWN]
%if MEM_LVL_TOP != 0xFF
  %error "mem_reloc_call's one compare takes MEM_PG_MIN..MEM_LVL_TOP as 'AH at or above MEM_PG_MIN': the top must be 0xFF"
%endif
    cmp ah, MEM_PG_MIN          ; MEM_PG_MIN..MEM_LVL_TOP, and the top IS 0xFF,
    jae .kernel                 ; so one compare (its upper bound was a second,
                                ; always true, until size pass 10). 0xFBxx up
                                ; to 0xFFxx alike: a kernel tag. A SEGMENT can
                                ; never collide with this range - conventional
                                ; memory ends at 0xA000
    cmp ax, INST_MAX
    jae .pkg                    ; a package's or a driver's own SEGMENT
    push bx                     ; an instance slot, and it is TWO things
    push di                     ; (SPEC.md 66.6.1): a built-in's data claim,
    mov bx, ax                  ; whose proc is the kernel's, or a package's
    call mem_is_region          ; REGION, whose holder is the package itself.
    pop di                      ; (DI is mem_is_region's record: the proc gets
    pop bx                      ; the DI it always had.) Pops write no flags
    jnc .kernel                 ; It reads MC_SEG, which
                                ; mem_cp_run has already re-based - and I_SPTR,
                                ; which the kernel's half above has just put
                                ; right - so the two agree at the NEW base
    MEM_VAL ax                  ; ...AT ITS NEW BASE, which mem_cp_run wrote
                                ; before calling this. The old one is BX and
                                ; there is nothing there any more. PKG_DISP is
                                ; a fixed offset in the program's image and the
                                ; program is AT the base, re-homed or not
                                ; (SPEC.md 20.12.10.5)
.pkg:
%ifdef HMA_DRV
    mov cx, PKG_DISP            ; (CX is no input to a proc: SI/BX/DX are)
    cmp ax, DRV_HMA_SEG         ; a DRIVER in the HMA (docs/plans/HMA-PLAN.md
    jb .pdisp                   ; 5) owns heap claims too - SOUND.DRV's pool
    mov ch, DRV_HMA_ORG >> 8    ; - and its dispatcher is DRV_HMA_ORG further
.pdisp:                         ; on (PKG_DISP < 256: wm_create asserts it)
%else
    mov cx, PKG_DISP
%endif
    jmp short .go               ; DS = the holder's own segment below: the
.kernel:                        ; proc's whole job is to write its own data
    mov cx, cw_mem_disp         ; ...and the kernel's proc goes through the
                                ; one shim, CX the offset either way (it was
                                ; left in mem_fptr by the kernel's half above,
                                ; which calls direct now - kernel size pass
                                ; 16). What the paragraph below argued, it
                                ; argued about that distance dependency, and
                                ; this arm no longer has one:
                                ; The low word of mem_fptr is ALREADY
                                ; cw_mem_disp - the kernel's half above staged
                                ; it unconditionally, and the only thing that
                                ; overwrites it is the .notk arm, which never
                                ; reaches here. THAT IS A DISTANCE DEPENDENCY
                                ; and is written down deliberately: it holds
                                ; because mem_fptr is named nowhere outside
                                ; this file (tree-wide grep), cw_mem_disp is
                                ; `call bp / retf`, and mem_region_reloc writes
                                ; only the words mem_rr_tab names. Re-check all
                                ; three before putting anything between them.
    mov ax, KERNEL_SEG          ; a kernel relocation proc is a NEAR proc in
                                ; .text, reached through the one shim, so DS
                                ; is the kernel's own
.go:
    mov [ss:mem_fptr], cx       ; ONE tail: both arms stage the same two words
    mov [ss:mem_fptr+2], ax
%ifdef KERN_MEGA
    cmp ax, KERNEL_SEG          ; kern_mega: the KERNEL's proc runs under CS
    jne .mpkg                   ; 0x0060 with DS the data alias (0x0060 being
    KDATAR_CA                   ; code); a PACKAGE's with DS its pair's DATA
    mov ds, ax                  ; selector and CS the CODE half below it
    jmp short .mgo              ; (KERN-MEGA-MEMORY-PLAN MC7.4). FLAGS are
.mpkg:                          ; nobody's here
    mov ds, ax
    cmp byte [ss:mega_pm], 0    ; ...and in REAL MODE (a compaction during
    je .mgo                     ; the boot) the segment is its own code
    sub word [ss:mem_fptr+2], 8
.mgo:
%else
    mov ds, ax                  ; from the same register, and differ only in
                                ; the OFFSET they put in the low half
%endif
    call far [ss:mem_fptr]
    pop es
    pop ds
    jmp kretc_bp

; -----------------------------------------------------------------------------
; mem_compact - close the data arena's holes (SPEC.md 66.4)
; in:  AX = the PARAGRAPHS the pending claim needs (0 = compact whatever the size, and
;           DISSOLVE NOTHING - see mem_cp_drop and SPEC.md 66.10.1)
;      BX = the owner it is being compacted FOR, read only when AX is non-zero:
;           its high byte is the rank a cache has to be cheaper than before
;           this pass may drop it (SPEC.md 50.6.4)
; out: CF = 0 something moved, so the map has changed and the claim is worth
;      retrying; CF = 1 nothing moved and nothing was copied
; clobbers: nothing else (flags)
;
; Called from mem_claim's retry loop, AHEAD of the shed. That ordering is
; deliberate and is an improvement on what the shed did alone: mem_shed_one
; can destroy MEM_P_DIRW, whose own priority is set at "a long operation
; getting much longer" - seconds of int 13h on the field machine - where
; compaction costs a memcpy in tenths of a second. Cheapest first is what the
; priority ladder was built to express, and a memcpy is cheaper than that
; cache.
;
; TERMINATION, which the retry loop rests on: the run packs every movable
; claim against the one below it, so a second call immediately after finds
; every one of them already at its fill point, counts no movers, and answers
; CF = 1. The loop can therefore compact at most once per shed, and sheds are
; bounded by MEM_MAX.
; -----------------------------------------------------------------------------
mem_compact:
%ifdef NOCOMPACT
    stc                         ; make HEAPCOMPACT=0: the A/B, with the body
    ret                         ; gone and not merely the call (SPEC.md 66.8)
%else
    call kentc_di               ; KENT: push ax..di





    cmp byte [mem_cp_busy], 0
    jne .none                   ; a relocation proc that claimed would arrive
                                ; here inside the walk it is being driven by,
                                ; and the walk's own map would move under it
                                ; (SPEC.md 66.3 rule 3 forbids it; this is what
                                ; makes the forbidden thing bounded)
    mov di, ax                  ; DI = what the caller needs, in PARAGRAPHS
                                ; (mem_claim_x.gran rounded it - SPEC.md
                                ; 50.2.1); 0 = compact whatever the size
    or di, di                   ; ...and the rank a drop is judged against
    jz .rank                    ; (SPEC.md 66.10.1), WHICH WITH NO PENDING
                                ; CLAIM IS THE CALLER'S AND NOT DERIVABLE
                                ; HERE, so AX = 0 leaves [mem_pg_rank] exactly
                                ; as the caller set it: mem_unblob_x says 0 and
                                ; dissolves nothing, mem_cpq_run_x says the
                                ; rank the POSTER named (SPEC.md 66.4.3.3).
                                ; This used to `xor al, al` and store it
                                ; unconditionally, which threw the poster's
                                ; rank away one instruction after it was
                                ; written - so every posted pass ran at rank 0,
                                ; dissolved nothing, and stopped at the first
                                ; purgeable cache as a BARRIER. The hole that
                                ; cache was standing in then opened in the
                                ; package's OWN mem_claim instead, where
                                ; mem_in_nest pins the asking region and it
                                ; cannot follow the hole down
    call mem_rank_bh            ; Otherwise the CLAIMANT's own level,
    mov [mem_pg_rank], al       ; mem_shed_one's derivation exactly - and now
.rank:                          ; literally the same door, which is what
                                ; SPEC.md 50.6.4 needs

    inc byte [mem_cp_busy]      ; THE ASCENDING PASS FIRST, always: it is the
                                ; cheaper of the two and it is the one that
                                ; answers the ordinary case. [mem_cp_msk] is
                                ; ALREADY 0 here and needs no store: .bss
                                ; arrives zeroed, nothing but this routine and
                                ; mem_cp_end writes it, and every path out
                                ; past the busy byte leaves through mem_cp_end,
                                ; which zeroes it (mem_avail plans through here
                                ; too, SPEC.md 66.10.3)
    inc byte [sch_lock]         ; pause task switching across the PLAN as well
                                ; as the moves - the dsk_xfer bargain (SPEC.md
                                ; 18.9), where the tick, the mouse and any
                                ; sound IRQ keep running. The plan is
                                ; arithmetic over 32 records - a MEM_MAX scan
                                ; per live claim in mem_cp_next, so some
                                ; milliseconds on the 8088 (predicted, not
                                ; measured) - and taking it inside the same
                                ; window is what stops the map changing
                                ; between deciding a move is worth making and
                                ; making it
    ; THE ESCALATION, AS A LOOP AND NOT A LADDER (SPEC.md 66.4, 66.5). There
    ; are two independent things to try when a plan comes back short - stand
    ; the workers up, and turn the walk round - and the ladder that spelt them
    ; out in order got the combination wrong: it parked only for the ASCENDING
    ; plan, so a machine whose only blocked mover was a top-down claim owned by
    ; a package with a worker reached the descending pass with that worker
    ; still running, and mem_can_move refused the one block the pass was for.
    ;
    ; As a loop each is asked for whichever plan needs it, and it still
    ; terminates in at most three plans: [mem_parked] admits one park and
    ; [mem_cp_msk] one turn.
.plan:
    call mem_cp_plan            ; CX = the run it would leave, DX = movers
    or dx, dx                   ; IS IT WORTH RUNNING? Nothing can move, so not
    jz .nowt                    ; a byte is touched...
    or di, di
    jz .nowt                    ; ..."compact regardless" (SPEC.md 66.10.1) is
                                ; BOTH passes: nobody is waiting on a size, so
                                ; there is no plan to satisfy and no reason to
                                ; leave the other half of the arena unpacked -
                                ; BUT DOWN THE LADDER, not straight to .both.
                                ; This used to jump to .both the moment the
                                ; plan counted ANY mover, and the posted
                                ; self-compaction (SPEC.md 66.4.3) is exactly
                                ; a DI = 0 pass on a heap where something
                                ; small always moves - a 5 KB cache it may
                                ; dissolve - so it ran the pair with every
                                ; worker-pinned region still pinned, the park
                                ; .nowt asks for never asked: tests/trkbigmod
                                ; measured the asker's region unmoved under
                                ; 147 KB of room and the load refused. .nowt
                                ; parks if a worker refused, .flip turns the
                                ; walk, and the second .flip is .both - so
                                ; the pair still runs, at most three plans in
    cmp cx, di
    jae .doit                   ; ...or IT STILL WOULD NOT FIT, and the caller
.nowt:                          ; is about to be refused either way: a quarter
                                ; second of memcpy would not change that
                                ; (SPEC.md 66.4)

    ; --- it is not enough. Would standing the workers still make it enough? --
    ;
    ; SPEC.md 66.5. Asking costs up to INST_PARKW ticks, so it is asked ONLY
    ; when the last plan actually refused a claim because somebody might be
    ; running in it - otherwise every failed claim on a machine with a worker
    ; would pay for a park that could not have helped.
    cmp byte [mem_wpin], 0
    je .flip
    cmp byte [mem_parked], 0
    jne .flip                   ; they are already standing: asking again is
                                ; INST_PARKW ticks for a state that cannot
                                ; change while this pass holds the machine
    dec byte [sch_lock]         ; a park needs the machine RUNNING: the workers
    call KERNEL_SEG:inst_park_req    ; have to reach OSAPI_TASK_ALIVE
    inc byte [sch_lock]
    inc byte [mem_parked]       ; ...and it is withdrawn on EVERY path out
    jmp short .plan             ; ...then ask again, with whoever parked now
                                ; movable
                                ; (.none0, a `jmp short .none` for the
                                ; prologue's refusal, stood here: .none is in
                                ; its short reach again since .end's stores
                                ; became two words - kernel size pass 21, -2)

    ; --- STILL not enough: pack the CEILING instead (SPEC.md 66.4) ----------
    ; The last resort, and it is asked last for the reason every tier here is:
    ; the top-down claims are the CS-based ones, so a pass over them is the
    ; most expensive copy this machine can make and it is worth nothing at all
    ; unless the claim it is being made for would then fit. mem_cp_worth is
    ; what says so, exactly as it does for the ascending pass.
    ;
    ; The two are ALTERNATIVES and not cumulative: each plan is made against
    ; the layout as it stands, so whichever single pass satisfies the claim is
    ; the one that runs. Running both would spend the ascending copy for a
    ; claim the descending pass was going to have to satisfy anyway.
.flip:
    cmp byte [mem_cp_msk], 0
    jne .both                   ; the walk has already been turned round, so
    not word [mem_cp_msk]       ; the last thing left to try is the PAIR;
                                ; else 0 -> 0xFFFF, the descending plan
    jmp short .plan
.doit:
    call mem_cp_run
    mov bx, sp                  ; any NON-ZERO word: one pass funds it, so the
    jmp short .end              ; answer below is CF = 0
.both:
    ; NEITHER PASS ALONE FUNDS IT, so take BOTH - which is what SPEC.md
    ; 66.4.1's alternatives rule refused, and it refused it by copying NOTHING
    ; at all: CF = 0 came back only from .doit, and .doit is reached only when a
    ; SINGLE pass's own plan already satisfies the claim. A claim needing the
    ; pair therefore got neither half and fell through to the shed with the
    ; room sitting there in two runs.
    ;
    ; NOTHING HERE IS SPECULATIVE. .flip has already established that the
    ; expensive pass alone is short, so the cheap copy is needed rather than
    ; guessed at - and neither pass can make the largest run SMALLER, only
    ; slide a claim onto paragraphs the walk has already passed, so a claim
    ; that fails anyway is left on a better-packed heap either way round.
    ;
    ; THE FLOOR FIRST, THEN THE CEILING - AND NOT THE ORDER mem_cp_both PLANS
    ; THEM IN (SPEC.md 66.4.3.1), which was tried and MEASURED WRONG: the
    ; ceiling pass moves the asking package's REGION, and a region's move
    ; restarts its parked worker (SPEC.md 66.6.2), so a floor pass that
    ; follows finds the worker RUNNING and mem_busy_seg pins every claim the
    ; package holds. tests/heapcheck.py's R4 read the wake at 223K against a
    ; what-if of 250K ceiling-first - the 27K being the asker's own three
    ; claims, left where they stood - and 250K floor-first. The two orders
    ; cut the same free space differently and the plan models the other one;
    ; that mismatch is recorded there and is NOT fixed by reordering here.
    not word [mem_cp_msk]       ; 0xFFFF (.flip's) -> 0: the ascending walk
    call mem_cp_run             ; ...the floor packs down, under the park
    mov bx, dx                  ; DX = what it moved, banked across the second
                                ; walk (mem_cp_walk preserves BX, and BX has
                                ; been spent since .rank)
    not word [mem_cp_msk]       ; 0 -> 0xFFFF (no walk writes it)
    call mem_cp_run             ; ...and then the ceiling packs up
    or bx, dx                   ; DID EITHER PASS MOVE ANYTHING? mem_claim's
                                ; retry loop rests on CF = 1 when nothing did -
                                ; a CF = 0 that moved nothing is an infinite
                                ; loop there (SPEC.md 66.4's termination)
.end:
    ; HAND THE MACHINE BACK. Every path that raised the lock leaves through
    ; here - one body, so "left as it was found" cannot drift between two
    ; (it was a routine, mem_cp_end, while it had two callers). AX is free:
    ; kentc_di banked it.
    xor ax, ax
    mov [mem_parked], ax        ; release the workers, if this pass ever asked
                                ; them to stand (SPEC.md 66.5): [mem_parked]
                                ; and [inst_parkreq] AS ONE WORD (the %if at
                                ; the .bss; kernel size pass 21, -3) - withdraw
                                ; the request and every parked worker resumes
                                ; (inst_park_end was this one store behind a
                                ; far call, size pass 9). UNCONDITIONALLY:
                                ; inst_park_req, reached from .nowt alone, is
                                ; the request's only writer and [mem_parked]
                                ; is raised beside it, so a pass that never
                                ; asked finds both 0 already and the test that
                                ; skipped two stores of 0 was 6 bytes (kernel
                                ; size pass 16)
    mov [mem_cp_msk], ax        ; mem_avail plans through mem_cp_plan too, so
    dec byte [sch_lock]         ; the direction goes back as it was found
    dec byte [mem_cp_busy]
    or bx, bx                   ; ...and the answer: `or` leaves CF = 0
    jnz .out
.none:                          ; .both gave the lock back itself; this is the
    stc                         ; only arm left that never took it
.out:
    jmp kretc_di


%endif


; -----------------------------------------------------------------------------
; mem_movable - declare (or withdraw) a claim's relocation proc (SPEC.md 66.2)
; in:  DX = the claim's base segment, AX = the near offset of the relocation
;      proc in the OWNER's segment (0 = pin it again), BX = the owner word
; out: CF = 0 recorded; CF = 1 no such claim, or not this owner's
; clobbers: nothing else (flags)
;
; Separate from the claim rather than an argument to it, for three reasons
; that all turned out to be the same one. There are three claim entries
; (mem_claim, mem_claim_hi, mem_claim_dma) and a variant of each would be six.
; A claim already held can be declared movable, so adopting this is one line
; at a time rather than a rewrite of a package's startup. And AX = 0 gives a
; holder the other half - a way to PIN itself for a stretch - which is the
; Macintosh Memory Manager's HLock beside its purgeable handle, and this
; module is already that machine's homage.
;
; It does NOT test whether the claim is one the compactor would actually move:
; mem_can_move decides that, alone, every time it is asked. A holder is
; allowed to declare a claim movable that the kernel then pins for reasons of
; its own - having a live worker, being a driver's - and to have that decision
; change under it later without being told.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
%endif                          ; OS88_COMPACT - SPAN C: the walk, both
                                ; relocation dispatchers and mem_compact
                                ; itself. It spans two `section` switches and
                                ; that is safe because they BALANCE - .cold is
                                ; in force at the top and at the bottom - so a
                                ; build without the span never leaves .cold

section .text
; --- THE LONE RELOCATED WORDS, ONE BLOCK (kernel size pass 15) --------------
; Each is one kernel claim's base segment, 0 = none, and on kern_big (not
; kern_mega, where each can hold a SELECTOR) mem_rr_tab names them all with
; ONE row - four bytes for the lot where each was a row or a proc of its own.
; Declared here, outside every OS88_COMPACT span, because every kernel has
; them and only kern_big walks them. In .text with real initialisers, so all
; of them read 0 before anything sets them on any boot path.
%ifdef OS88_DRIVERS
drv_blkfp:  dw PKG_DISP         ; driver.inc's staged block-verb far pointer:
%endif                          ; the offset half, BEFORE the row, so that
mem_rr_lone:                    ; `call far [drv_blkfp]` reads its segment
%ifdef OS88_DRIVERS             ; from the row's first word (kernel size
drv_blkseg: dw 0                ; pass 15, -4: it was a row of its own)
%endif
%ifndef FDLG_MOD
fdlg_rqsp:  dw 0                ; the file dialog's staleness cookie
%endif                          ; (fdlg.inc; kern_small's is FDLG.DRV's own)
menu_sseg:  dw 0                ; the menu save-under claim's segment, 0 =
                                ; none (menu_drop then repaints instead)
%ifdef OS88_ASSOC
asc_seg:    dw 0                ; ASSOC.DAT's one-call file buffer (assoc.inc)
%endif
clip_seg:   dw 0                ; the clipboard's claim (clip.inc), 0 = none
                                ; held - which IS an empty clipboard
%ifdef OS88_SHORTCUTS
sc_seg:     dw 0                ; the desktop shortcuts' table (desksc.inc),
%endif                          ; 0 = no shortcuts
mem_rr_lone_end:
section .cold

%ifndef OS88_COMPACT
; -----------------------------------------------------------------------------
; mem_runat / mem_bigrun - the largest free run, where nothing moves
;                          (SPEC.md 66.0, kern_small)
;
; mem_runat   in:  DI = a candidate base paragraph
;             out: AX = the free run starting there, 0 if something is standing
;                  on it or it is above the ceiling
; mem_bigrun  out: AX = the largest such run over every candidate
; both:       [mem_pg_rank] set; every other register and the flags preserved
;
; **mem_avail ANSWERS THE QUESTION mem_claim ANSWERS**, which is the whole of
; its contract (SPEC.md 50.3) and does not change with the compactor gone -
; only the arithmetic behind it does. On kern_big that answer is
; mem_cp_plan's, because the refusal path COMPACTS (SPEC.md 66.10.3); here the
; refusal path sheds and retries, so the answer is the biggest hole the shed
; leaves and this is that walk.
;
; A CACHE AT OR BELOW THE CALLER'S RANK IS NOT A BARRIER - mem_pg_cheap is the
; same predicate the total below uses and the same one mem_shed_one picks
; with, so the run and the total cannot disagree. Everything else is, whether
; it is pinned, purgeable-but-dearer, or an ordinary claim.
;
; THE CANDIDATE LIST IS THE FLOOR AND EACH BARRIER'S END, because a free run
; starts at one of those or nowhere. That makes it MEM_MAX+1 candidates
; against MEM_MAX records - O(MEM_MAX^2), exactly what mem_cp_plan was, and
; exactly what the hand-rolled walk it replaced was before that.
; -----------------------------------------------------------------------------
mem_runat:
    push bx
    push dx
    push si
    mov dx, [mem_top]           ; the ceiling, until a barrier undercuts it
    mov si, MEM_FIRST
.scan:
    call mem_next
    jc .done
    call mem_pg_cheap           ; CF = 0 is TAKEABLE - room, not a wall - and
    jnc .scan                   ; the polarity is the way round mem_avail's
                                ; own total reads it five lines further down.
                                ; Inverted, this walk called every cache a
                                ; wall and every wall room, and answered 48.0
                                ; KB where the heap had 50.0 - under-reporting,
                                ; which SPEC.md 50.3 names as the direction the
                                ; error is invisible in
    mov bx, [ss:si+MC_SEG]
    cmp bx, di
    jbe .below
    cmp bx, dx
    jae .scan
    mov dx, bx                  ; the lowest wall above us so far
    jmp short .scan
.below:
    add bx, [ss:si+MC_PARA]     ; it starts at or below DI - does it REACH it?
    cmp bx, di
    jbe .scan
    mov dx, di                  ; DI is inside it: no run here at all, and no
    jmp short .scan             ; later record can lower DX past DI
.done:
    mov ax, dx
    sub ax, di
    jnc .out
    xor ax, ax                  ; a candidate above the ceiling
.out:
    pop si
    pop dx
    pop bx
    ret

mem_bigrun:
    push bx
    push si
    push di
    mov di, [mem_base]          ; candidate 0: the floor
    call mem_runat
    mov bx, ax                  ; BX = best so far
    mov si, MEM_FIRST
.cand:
    call mem_next
    jc .done
    call mem_pg_cheap
    jnc .cand                   ; a takeable cache is not a wall, so its end
                                ; is not a candidate either - the run through
                                ; it was measured from the wall below
    mov di, [ss:si+MC_SEG]
    add di, [ss:si+MC_PARA]     ; ...just past a wall
    call mem_runat
    cmp ax, bx
    jbe .cand
    mov bx, ax
    jmp short .cand
.done:
    mov ax, bx
    pop di
    pop si
    pop bx
    ret
%endif

; -----------------------------------------------------------------------------
; mem_find_own - the claim based at DX and owned by BX (module internal)
; in:  DX = a base segment, BX = the owner word
; out: CF = 0 and SI = the record; CF = 1 = no such claim, or not this owner's
; clobbers: SI (the output), flags. CX is banked.
;
; THE FENCE, written once. The three tests and THEIR ORDER are the whole of it
; - MC_SEG != 0 first, because a free record can match a DX of 0; then the
; base; then the owner, which is what stops a package freeing somebody else's
; claim (SPEC.md 50.3/50.4). Four routines spelled it out: mem_free,
; mem_movable, mem_regrow's own find, and mem_own_drv - which did NOT have the
; first test and now does.
; -----------------------------------------------------------------------------
%ifdef KERN_MEGA
; mem_val - SI = a live record -> AX = the value its holders hold: in protected
; mode its DATA selector (mem_sel, KERN-MEGA-MEMORY-PLAN MC7.4), else its base.
; Clobbers nothing else
%if (MC_SIZE & 1) || (MEM_MAX * 2 > 255)
  %error "mem_val divides by MC_SIZE / 2 in a byte: an even MC_SIZE, a quotient under 256"
%endif
mem_val:
    mov ax, [ss:si+MC_SEG]
    cmp byte [mega_on], 0
    je .o
    push bx
    mov ax, si
    sub ax, mem_tab             ; the record's offset, MC_SIZE x the index...
    mov bl, MC_SIZE / 2
    div bl                      ; ...so AL = 2 x the index, AH = 0, exactly -
    xchg ax, bx                 ; the slot's offset (kern_mega size pass 3:
    push es                     ; a byte divide, no DX, no shift, -7 and
    MXT_ESR ax                  ; faster). mem_sel: the tables' tail (kern_mega
    mov ax, [es:bx+mem_sel]     ; size pass 2)
    pop es
    pop bx
.o:
    ret
%endif

mem_find_own:
    mov si, MEM_FIRST
.scan:
    call mem_next               ; (skipping free records, which could match
    jc .out                     ; a DX of 0) - CF = 1: no such claim
%ifdef KERN_MEGA
    push ax
    MEM_VAL ax                  ; (the selector in protected mode, MC7.4)
    cmp ax, dx
    pop ax
%else
    cmp [ss:si+MC_SEG], dx
%endif
    jne .scan
    cmp [ss:si+MC_OWN], bx
    je .out                     ; equal, so CF is already 0
    cmp dx, bx                  ; ...OR IT IS THE CALLER ITSELF: a package's
    jne .scan                   ; REGION is owned by its instance SLOT where BX
                                ; is its SEGMENT (SPEC.md 66.6.1), and a record
                                ; whose base equals the caller's own segment
                                ; can be nothing but that caller's region. Five
                                ; bytes, and it WIDENS the fence rather than
                                ; holing it - the two words still have to agree
                                ; about something. Equal falls out, CF = 0
                                ; (kernel size pass 21: `je .out` / `jmp short
                                ; .scan`, -2)
.out:
    ret

; -----------------------------------------------------------------------------
; mem_free - release a block (SPEC.md 50.3)
;
; in:       DX = the base segment mem_claim returned, BX = the owner word it
;           was claimed with
; out:      CF = 0 released; CF = 1 no such claim, or not this owner's
; clobbers: nothing else (flags)
;
; The owner test is what stops a package freeing the kernel's own claims,
; or another instance's canvas, with one wrong word.
; -----------------------------------------------------------------------------
mem_free_x:
%ifdef KERN_MEGA
    call mem_hipool             ; a kernel cache mem_claim_x put above 1MB
    jc .conv                    ; (item 84): its block and selector go back
                                ; (not one of those tags: refused below, as
    push ax                     ; any unknown segment is)
    mov ax, dx
    call MEGA_SEL_CODE:mega_hifreef
    pop ax
    clc
    ret
.conv:
%endif
    push si
    pushf
    cli
%ifdef OS88_COMPACT
    cmp byte [mem_cp_busy], 0   ; a relocation proc may not free (SPEC.md 66.3
    jne .busy                   ; rule 3): the walk is standing on the record
%endif                          ; ...and kern_small has no walk to be inside
    call mem_find_own
    jc .busy
    MEM_MP mem_mpfree
    and word [ss:si+MC_SEG], 0     ; the record IS the allocator (SPEC.md 50.3)
.ok:                            ; ...and mem_movable_x's two exits, below, are
    popf                        ; these: the same fence under the same IF = 0
    SKIPF2                      ; window, writing a different word. test ax,
.busy:                          ; imm16 over .busy's popf/stc: CF = 0 (kernel
    popf                        ; size pass 15)
    stc
.out:
    pop si
    ret

mem_movable_x:
%ifndef OS88_COMPACT
    stc                         ; NOTHING MOVES ON THIS KERNEL (SPEC.md 66.0),
    ret                         ; so the honest answer is a refusal and not a
                                ; handle nothing will ever read. The SLOT
                                ; stays - a small-built package calls the same
                                ; table at the same offsets - and every caller
                                ; in the tree already has a path for CF = 1,
                                ; because the fence below could always refuse
%else
    push si
    pushf
    cli
    call mem_find_own           ; the mem_free fence: yours, or not at all
    jc mem_free_x.busy          ; ...and mem_free's own two exits, directly
    mov [ss:si+MC_RLOC], ax     ; above: the same pushf/si frame
    jmp short mem_free_x.ok
%endif

; -----------------------------------------------------------------------------
; mem_regrow - resize a claim you already hold (SPEC.md 50.3)
; in:  DX = the claim's current base segment, AX = the new size in KB,
;      BX = the owner word (the API stub supplies it)
; out: CF=0 and DX = the claim's base NOW - unchanged when it grew where it
;      stood, different when it had to move, and the contents came with it
;      either way. CF=1 and the old claim is untouched at its old base.
; clobbers: DX (the output), CF
;
; WHY THIS EXISTS. Growing a claim used to mean claim-new, copy, free-old,
; which needs old + new free AT ONCE and contiguously - so a heap with plenty
; of total room refused a resize it could afford, and the app reported "not
; enough memory" over hundreds of free KB. Three paths, and the first two
; move nothing:
;
;   1. shrink or level -> the record's length changes and that is all.
;   2. grow with free paragraphs directly above -> extend in place. This is
;      the case that matters: it needs only the DIFFERENCE free, not old +
;      new, and it is what a canvas dragged bigger hits nearly every time.
;   3. grow with something above -> a new block, HIGHEST-fit so the grower
;      lands at the top with the free space above it, the kernel copies, and
;      the old block is freed. Only this path pays for a move, and it is the
;      same copy the caller used to make itself.
;
; ...and when 3 finds no run, SHED ONE PURGEABLE BLOCK AND RETRY FROM 2, which
; is mem_claim's own loop and which this routine went its whole life without
; (SPEC.md 50.6.2.1). A cache is memory held on the understanding that the
; kernel can take it back, so a grow refused over one is a claim mem_claim
; would have granted - measured in the field as Note Pad refusing a 14,722-byte
; README.TXT with 31,744 bytes of the heap sitting in three caches.
;
; WHAT IT IS NOT. It does not compact the heap by sliding OTHER claims down -
; SPEC.md 66 does that, and this routine deliberately stays out of it. The two
; answer different questions: mem_regrow resizes ONE claim whose holder is
; standing right there and takes the new base out of DX, where the compactor
; moves claims whose holders are not asking for anything and have to be TOLD.
; So a regrow does not call the relocation proc even when the claim has one -
; that would tell a holder twice, in two different ways, about one move
; (SPEC.md 66.7) - and MC_RLOC rides through all three paths untouched. That
; is also why the shed above is NOT joined by a compaction: the walk calls the
; procs this routine may not call, on a set that includes this very claim.
;
; Path 2 is still worth what it always was: a claim that grows in place never
; leaves a hole behind it, and fragmentation not created needs no repairing.
; -----------------------------------------------------------------------------
mem_regrow:
%ifdef KERN_MEGA
    call mem_hipool             ; ONE OF THE KERNEL'S POOL BLOCKS (mem_hitag,
    jc .conv                    ; KERN-MEGA-PLAN 14.121): resized in the pool
                                ; and its selector kept - the shortcuts' table
                                ; after the switch. Any other selector falls
    COLDCALL mega_kregrowf      ; to the fence below, which refuses it
    ret
.conv:
%endif
    stc                         ; CF = 1: AX is KB - and SKIPCY1 is `jnc`
    SKIPCY1                     ; over the clc, never taken with CF = 1: no
mem_regrowp:                    ; register, no flag (kernel size pass 20, -1,
    clc                         ; where a `mov cl` would push the caller a
                                ; CL it never had). mem_regrowp: AX in
.e:                             ; PARAGRAPHS (SPEC.md 50.2.1), CF = 0. Its
                                ; callers are the driver KEEP and OSAPI_MEM_P,
                                ; neither of which names a kern_mega POOL
                                ; block, so it may start below that arm
    push ax                     ; (no BX: nothing here writes it - every
    push cx                     ; callee banks its own - which is a byte under
    push si                     ; the kretc_cx ladder it left through until
    push di                     ; size pass 10)
    pushf                       ; (no push, pushf or cli writes CF)
    cli
.ifoff:                         ; (a label, no byte: smallfrag's IF = 0 meter)
    jnc .para
    cmp ax, 1024                ; 1MB and more refused BEFORE the shift, as
    jae .fail                   ; mem_claim_x does: the shift's CF is the
    mov cl, 6                   ; LAST bit out alone (bit 10), so 2049KB was
    shl ax, cl                  ; 64 paragraphs, CF = 0 - a SHRINK to 1KB.
.para:                          ; AX = paragraphs wanted
%ifdef MEM_EVICT
    call mem_evrank             ; the rank paths 2 and 3 may evict below
%endif                          ; (SPEC.md 50.6.13), past CF's last reader
    add ax, MEM_GRAN - 1        ; ...a whole number of granules, and 0 asks
    jc .fail                    ; for nothing (the `or ax, ax / jz` that sat
    and ax, -MEM_GRAN           ; before the shift is this jz now)
    jz .fail
%ifdef OS88_COMPACT
    cmp byte [mem_cp_busy], 0   ; not from inside a relocation proc either
    jne .fail                   ; (SPEC.md 66.3 rule 3): path 3 would claim
%endif                          ; ...and kern_small has no walk to be inside

    call mem_find_own           ; it must be a base, and yours
    jc .fail
%ifdef KERN_MEGA
    mov dx, [ss:si+MC_SEG]      ; the arithmetic below is on the BASE (DX is
%endif                          ; a selector in protected mode: .set's
                                ; mem_val gives it back)
    cmp ax, [ss:si+MC_PARA]
    jbe .set                    ; 1. shrink or level: the tail is free now

.grow:
    mov di, dx                  ; 2. does it fit where it stands?
    add di, ax
    jc .move
    cmp di, [mem_top]
    ja .move
    mov [mem_skip], si          ; our own paragraphs are not in the way
    mov cx, dx
    add cx, [ss:si+MC_PARA]        ; CX = our end = the extension's start
    call mem_runfree            ; ([mem_skip] is left naming us: the only
    jnc .set                    ; other reader is mem_hifit, which zeroes it
                                ; first - kernel size pass 16, -6). It does:
                                ; extend, copy nothing

.move:                          ; 3. the highest block that will take it
                                ; the constraint this block was GRANTED under
    mov di, [ss:si+MC_DMA]         ; travels with it: mem_hifit rejects a base
%ifdef MEM_ALIGN_CLASS
    mov byte [mem_dsk], 0       ; (...and the DISK class travels too, in a
    test di, MC_DISK            ; byte of its own because [mem_dma] is summed;
    jz .ndsk                    ; the whole op is IF=0, so a byte of .bss is
    inc byte [mem_dsk]          ; this window's alone)
.ndsk:
%endif
    and di, MC_DMA_HEAD         ; whose head would straddle, exactly as the
    mov [mem_dma], di           ;
                                ; first claim did. DI is dead here - it held
                                ; .grow's overflow test and is reloaded from
                                ; CX below. Paths 1 and 2 need no such
                                ; care - the rule is on the HEAD, so a shrink
                                ; and an extend upward both keep it
    call mem_hifit              ; CX = its base
%ifdef MEM_ALIGN_CLASS
    mov byte [mem_dsk], 0       ; (mov writes no flag)
%endif
                                ; [mem_dma] is a transient and is LEFT: its
                                ; two readers are mem_hifit, reached from here
                                ; alone, and mem_claim_1, which stores it from
                                ; SI before its first read - so the zeroing
                                ; that stood here was dead (kernel size pass
                                ; 16, -6). The whole op is IF=0
    jc .shed                    ; no run: SHED AND RETRY (.shed, past the
                                ; `ret` below)
%ifdef MEM_EVICT
    xchg cx, dx                 ; the destination's caches go before the copy
    call mem_evict              ; lands on them (SPEC.md 50.6.13)
    xchg cx, dx
%endif
    push si                     ; BANK the record. SI is about to be spent as
%ifdef KERN_MEGA
    push dx                     ; (the OLD base, which mem_mpmove below takes:
%endif                          ; mem_bcopy WRITES DX - its chunk direction -
                                ; whatever its banner says, so this arm was
                                ; handing mega_mpmovef 0 or 1. Kernel size
                                ; pass 16 found it; kern_mega only, +2)
    mov di, cx                  ; mem_bcopy's source SEGMENT, and that - not
    mov cx, [ss:si+MC_PARA]        ; anything about the map - is the only
    mov si, dx                  ; reason a bounded re-find walk stood here.
    call mem_bcopy              ; The whole of mem_regrow is one IF=0 window,
%ifdef KERN_MEGA
    pop dx
%endif
    pop si                      ; so nothing can have cleared the record
    mov [ss:si+MC_SEG], di         ; the record follows the bytes; MC_DMA is
                                   ; already right - it never changed. DI,
                                   ; and no bank of AX and CX round the copy:
                                   ; mem_bcopy preserves AX, CX and DI, and
                                   ; DI IS the new base (kernel size pass 21,
                                   ; -4). .out restores the caller's DI
%ifdef KERN_MEGA
    xchg ax, dx                 ; protected mode: the pair and any SUB based
    MEM_MP mem_mpmove           ; in the OLD block follow the bytes (AX = the
    xchg ax, dx                 ; old base, MC7.4)
%endif
    mov dx, di                  ; ...and the caller is told where it went
.set:                           ; (all three paths: the new length)
%ifdef MEM_EVICT
    call mem_evict              ; EXTEND IN PLACE OVER AN OUTRANKED CACHE
%endif                          ; (SPEC.md 50.6.13): [DX, DX + AX) is the
                                ; whole new extent, and we are not a cache
                                ; anything here outranks. HERE, for every
                                ; path, and not in path 2 alone: path 1's
                                ; extent is inside its own record and path
                                ; 3's was cleared before its copy, so both
                                ; find nothing - a walk, for two bytes
                                ; (SPEC.md 50.6.13.2)
    mov [ss:si+MC_PARA], ax
%ifdef KERN_MEGA
    MEM_MP mem_mpsync           ; (its pair's window, MC7.4) - and in
    call mem_val                ; protected mode the caller keeps the VALUE
    xchg ax, dx                 ; it named the claim by: a selector does not
                                ; change when its bytes move. mem_val IS that
                                ; value - mem_find_own matched DX against it -
                                ; and in real mode the base, which DX already
                                ; is on all three paths; AX is .out's to pop
                                ; (kern_mega size pass 3: mem_rgv's word of
                                ; .lowbss and -13 .cold)
%endif
.pf:                            ; (a label, no byte: smallfrag's IF = 0 meter)
    popf
    SKIPF2                      ; test ax, imm16 over .fail's popf/stc: CF = 0
.fail:                          ; (kernel size pass 15)
    popf
    stc
.out:
    pop di
    pop si
    pop cx
    pop ax
    ret

    ; SHED AND RETRY, which mem_claim has had all along and this routine had
    ; not (SPEC.md 50.6.2.1). A purgeable block is memory the kernel holds on
    ; the understanding that it can give it away, so refusing a GROW over one
    ; refuses a claim mem_claim would have granted - measured in the field as
    ; Note Pad refusing a 14,722-byte README.TXT with 31,744 bytes of the heap
    ; sitting in three caches.
    ;
    ; OUT OF LINE, PAST THE `ret`, and that is worth 3 bytes rather than
    ; tidiness: inline it costs 10 instead of 7, because pushing `.fail` seven
    ; bytes further down takes one of the prologue's `jc .fail` out of short
    ; range and nasm spends 5 bytes on it instead of 2. It is the cold path
    ; anyway, so out of the fall-through is where it belongs.
    ;
    ; BACK TO .grow AND NOT TO .move, because the block shed is often the one
    ; directly ABOVE this claim - the field case is exactly that - and an
    ; extend in place leaves no hole behind it. AX, DX and SI are all still
    ; live here, and BX - which is what mem_shed_one ranks against - survives
    ; because mem_find_own and mem_hifit both preserve it, so the retry
    ; re-derives nothing.
    ;
    ; It cannot shed THIS record: mem_shed_one takes only records strictly
    ; cheaper than the claimant's rank, and ours ranks equal to itself. It
    ; terminates because each shed removes a record and mem_shed_one refuses
    ; when there are none. And no COMPACTION goes with it - SPEC.md 66.7: this
    ; routine may not call a relocation proc, and the claim the walk would
    ; most likely move is this very one.
.shed:
%ifdef OS88_COMPACT
    cmp byte [sch_cur], 0       ; ONLY THE UI TASK SHEDS (SPEC.md 66.3.1):
    jne .fail                   ; Fractal's worker grows its cache here, and a
%endif                          ; shed from its stack could free a cache the
                                ; pre-empted UI task holds in a register
    call mem_shed_one
    jnc .grow
    jmp short .fail


; -----------------------------------------------------------------------------
; mem_free_owner - release every claim an owner holds (SPEC.md 50.4)
;
; in:       BX = owner word
; out:      nothing (all registers preserved)
;
; The teardown fence. Called from both SPEC.md 29.4 paths beside
; inst_rel_rec's sound half, so a closed package can no more leak a quarter of a
; megabyte than it can leave a tone droning.
; -----------------------------------------------------------------------------
mem_free_owner_x:
    push si
    pushf
    cli
    mov si, MEM_FIRST
.scan:
    call mem_next
    jc .done
    cmp [ss:si+MC_OWN], bx
    jne .scan
    MEM_MP mem_mpfree
    and word [ss:si+MC_SEG], 0  ; (`and`, flags dead - pass 16)
    jmp short .scan
.done:
    popf
    pop si
    ret

; -----------------------------------------------------------------------------
; mem_reown - hand every claim an owner holds to a DIFFERENT owner, and TRIM
;             the one the program runs in to where it runs (SPEC.md 50.4.1,
;             20.12.10.5)
;
; in:       BX = the owner word to match, DX = the owner word to write,
;           AX = a segment INSIDE one of those claims - the claim it lies in
;                gives up its head, up to AX, to the heap
;           CX = the paragraphs of that claim, from AX, to KEEP -
;                its tail past them goes back too; 0xFFFF keeps it whole
; out:      nothing (all registers preserved)
;
; mem_free_owner_x above with one instruction changed, and deliberately a
; SECOND WALK rather than one walk with a flag. The obvious factoring - pass
; the new owner in AX and let 0 mean "free instead" - is a TRAP: `ld_slot`
; answers 0 for instance slot 0, which is a real owner word, so the sentinel
; collides with the first package that launches. Thirteen bytes, measured, and
; the collision is silent.
;
; SPEC.md 20.12.10's re-home is the one caller: the parts carve is claimed by
; the LOADER and outlives it, so without this the loader's teardown frees the
; segment the program is now running in - or, if the teardown is skipped, the
; carve is owned by a segment that no longer exists and is leaked for the
; session. Both halves are why this is a re-stamp and not a free.
;
; **AND THE CARVE IS TRIMMED TO THE PROGRAM ON THE WAY PAST** (SPEC.md
; 20.12.10.5). op_claim reads the run from the cluster boundary at or below
; it, so the program sits a HEAD SLACK up the carve - 512 bytes on the shipped
; DOS.O88, a cluster less 512 in general - and every rule in the compactor
; says "the region's base IS the package's segment". The slack is alignment
; the READ needed and nothing needs afterwards, so the claim's base moves up
; to AX and its length down by the same, and the slack is heap again. What
; that buys is every question 66.6.1.2 once answered with an offset, a second
; name and a containment arm, answered by the equality that already held for
; every other package: seven bytes here against ~150 there.
; -----------------------------------------------------------------------------
%ifndef KERN_SMALL                  ; step 8a's alone, and kern_small has no
                                    ; step 8a (SPEC.md 20.12.10.7)
mem_reown_x:
    push si
%ifdef KERN_MEGA
    mov [mega_rhval], ax         ; kern_mega: AX may be a SELECTOR (op_seg's
    KPARA                       ; SEG_SUB, MC7) - its paragraph for the sums,
%endif                          ; and [mega_rhval] the trimmed claim's own name
    pushf
    cli                         ; the walk-and-write, one window, exactly as
                                ; mem_free_owner_x's is: a claim published
                                ; between the compare and the store would keep
                                ; the owner that is about to stop existing
    mov si, MEM_FIRST
.scan:
    call mem_next
    jc mem_free_owner_x.done    ; its exit too: the same pushf/si frame
    cmp [ss:si+MC_OWN], bx
    jne .scan
    mov [ss:si+MC_OWN], dx
    push ax
    sub ax, [ss:si+MC_SEG]      ; AX = how far into this claim the program sits
    cmp ax, [ss:si+MC_PARA]
    jae .whole                  ; not inside it: an ordinary claim, kept whole
    add [ss:si+MC_SEG], ax      ; the head slack goes back to the heap, so the
    sub [ss:si+MC_PARA], ax     ; base IS the segment the program runs in
    cmp [ss:si+MC_PARA], cx     ; ...AND THE TAIL past what the loader said
    jbe .wsync                  ; the program keeps (SPEC.md 20.12.10.5):
    mov [ss:si+MC_PARA], cx     ; 0xFFFF keeps it whole, which is every
                                ; loader that did not say. A free run is the
                                ; gap between two claims, so a shorter claim
                                ; IS the free - it merges with whatever run
                                ; stood above it the way any free does
.wsync:
    MEM_MP mem_mpsync           ; (its pair's window: MC7.4)
%ifdef KERN_MEGA
    call mem_val                ; ...which is what the program is called now
    mov [mega_rhval], ax        ; (through AX, which .whole pops: MEM_VAL's
%endif                          ; own bank was two bytes - kern_mega size
.whole:                         ; pass 3)
    pop ax
    jmp short .scan
%endif                              ; KERN_SMALL

; -----------------------------------------------------------------------------
; mem_free_rec - mem_free_owner for an instance record pointer
; in:  DI = instance record ptr
; out: nothing (all registers preserved) - inst_rel_rec's twin
; -----------------------------------------------------------------------------
mem_free_rec_x:
    push bx
    call ld_slot                ; BX = the record's slot - loader.inc's, and
                                ; `.cold` like this, so the call is near.  It
                                ; is the sixth site of an arithmetic that had
                                ; six copies; this was the last one left
    cmp bl, [mem_pg_finst]      ; a floor THIS instance set and never lifted
    jne .flkeep                 ; goes with its claims (SPEC.md 50.6.6.2):
    mov byte [mem_pg_floor], MEM_LVL_TOP   ; left standing it would cost every
.flkeep:                        ; later claim on the UI task the read-ahead
                                ; window's worth of heap, silently. ANOTHER's
                                ; stays: lifted by any teardown, a multi-file
                                ; paste's floor went when the user closed any
                                ; window under its overwrite question, the next
                                ; copy buffer shed the list, and the paste
                                ; stopped part-way reporting success (BR-11)
    call mem_free_owner_x       ; a built-in's claims are stamped with its
                                ; instance slot (the Disk window's cache)
    test byte [di+I_KIND], KIND_PKG
    jz .done
    mov bx, [di+I_SPTR]         ; ...and a package's with its segment, which
    call mem_free_owner_x       ; is what it could name itself by
%ifdef KERN_MEGA
    push ax                     ; ...and a region ABOVE 1MB is no claim at
    push dx                     ; all: its pair and pool block go back
    mov dx, bx                  ; (KERN-MEGA-PLAN 13.3 step 4). BX is still
    call mem_ishidx             ; [di+I_SPTR] - mem_free_owner_x keeps it -
    jc .hlow                    ; and is popped below, so it is spent on the
    xchg ax, bx                 ; slot (kern_mega size pass 3, -5)
    call ld_slot
    mov dl, bl
    call MEGA_SEL_CODE:mega_pkghifree
.hlow:
    pop dx
    pop ax
.done:
%else
.done:
%endif
    pop bx                      ; NO AX OR CX BANK: the arithmetic that wrote
    retf                        ; them has moved into ld_slot, which preserves
                                ; both, and mem_free_owner_x banks CX/SI/flags
                                ; and never names AX.  "All registers
                                ; preserved" still holds - by nothing writing
                                ; them rather than by saving them

; -----------------------------------------------------------------------------
; mem_avail - how much heap is there, and how much of it in one piece?
;
; in:       nothing
; out:      AX = largest free run in KB, BX = total free KB
; clobbers: nothing else (flags)
;
; The query a package sizes itself from (SPEC.md 50.3), and the whole of its
; contract is one sentence: IT ANSWERS THE QUESTION mem_claim ANSWERS. Every
; consumer sizes itself DOWN from this number - Paint's canvas, Tracker's
; module, ArtfulType's document, the recorder's tiers, bb_canfit's greying -
; so a caller that CHECKS FIRST AND BAILS never discovers a claim it would
; have been granted. Under-reporting here is not a safe error; it is the only
; direction in which the error is invisible.
;
; **PURGEABLE claims are counted as FREE** (SPEC.md 50.6.3). They were counted
; as occupied, on the reasoning that a conservative direction is a safe one -
; and that is the mistake above, in its first half. Measured on a 256KB
; machine, this said 21.5KB while a caller went on to fund an 18KB claim AND a
; 16KB one out of the same heap.
;
; **AND THE LARGEST RUN IS mem_cp_plan's, BECAUSE mem_claim COMPACTS** (SPEC.md
; 66.10.3). That is the second half, and it went unfixed for a release: the
; refusal path is COMPACT, then shed, then retry - so the run a claimant can
; have is the one compaction would leave, not the one lying about now. This
; routine used to walk the holes itself, measuring each candidate base to the
; nearest claim above it, and a movable 3KB claim sitting above a cache was
; enough to make it answer 373.0K where the allocator would hand out 442.5K.
;
; So it does not have a scan of its own any more. mem_cp_plan IS the model of
; what mem_claim will do, it is already written, and it is already the routine
; the compactor decides with - which makes the two the same arithmetic rather
; than two walks with matching comments. It costs no more: the walk it
; replaced was O(MEM_MAX^2) too.
;
; The TOTAL needs no compaction - packing claims together does not change how
; many bytes they occupy - and rides the same walk on kern_big (mem_cp_both
; returns it in BX); kern_small's arm below still sums it in a loop of its own.
; -----------------------------------------------------------------------------
mem_avail_x:
    mov al, MEM_LVL_TOP         ; an ORDINARY claim's rank: every cache counts
mem_avail_lvl_x:                  ; as free, because mem_claim sheds them all.
                                ; AL = the caller's own level otherwise, and
                                ; only caches BELOW it count (SPEC.md 50.6.4)
    call mem_avail_lvl_p        ; ...in KB, which is the paragraph answer below
mem_avail_kbdn:                 ; (AX and BX paragraphs -> KB: the what-if's)
    push cx                     ; ROUNDED DOWN: a claim of the answer must
    mov cl, 6                   ; always fit. OSAPI_MEM_P's avail takes the
    shr ax, cl                  ; paragraphs themselves (SPEC.md 50.3.7),
    shr bx, cl                  ; which are a whole number of granules already:
    pop cx                      ; every edge a run is measured between is
    ret                         ; the floor, the top or a claim's
mem_avail_lvl_p:                ; AX/BX in PARAGRAPHS, otherwise the same
    push cx                     ; ...and, on the kernel with the walk, the DX,
%ifdef OS88_COMPACT             ; SI and DI mem_cp_both's walk below spends;
    push dx                     ; on the one without, the SI of its own .tot
    push si                     ; walk (mem_bigrun banks everything it spends)
    push di                     ; - nothing else here writes DX or DI
%else
    push si
%endif
    pushf
    cli
%ifdef OS88_COMPACT
    cmp byte [mem_cp_busy], 0   ; INSIDE A COMPACTION, which means a relocation
    jne .nested                 ; proc is asking (SPEC.md 66.3 rule 3 forbids
                                ; it claiming, and this is the same rule): the
                                ; walk below would reset [mem_cp_key] and
                                ; [mem_wpin] under the walk driving it. Zero
                                ; is the honest answer to a holder that has no
                                ; business sizing anything mid-move
%endif
    mov [mem_pg_rank], al       ; inside the window, with the other three
%ifdef OS88_COMPACT
    inc byte [mem_cp_pl]        ; PLANNING FOR A CLAIM, NOT MOVING (SPEC.md
                                ; 66.4.3.5): inst_seg_parked answers "parked" for
                                ; every package worker while it stands, because
                                ; the claim this answers for parks them first
    ; --- mem_cp_both, INLINE (size pass 10; its header, where it stood, is
    ; the design): AX = the largest run compaction would leave, BX = the
    ; total, both in paragraphs - caches at or below AL dissolved with it -
    ; and BOTH PASSES, because mem_claim takes both (SPEC.md 66.4.1). It was
    ; mem_cp_plan, which models the ascending one alone and so answered up to
    ; 48KB short of what the allocator would hand out - measured over
    ; thirteen layouts by tools/heapwhatif.py.
    ;
    ; **AND IT SUBSUMES mem_cp_room** (66.10.4), which was this call site's
    ; other fix and arrived on another branch: .loop skips a claim
    ; mem_pg_cheap passes WITHOUT advancing the fill point, so a cache this
    ; rank outranks already counts as free whether or not it could have
    ; moved - which is the whole of what the third walk mode was for
    call mem_cp_fill0           ; BX = [mem_base], and the search key with it.
                                ; ASCENDING: [mem_cp_msk] is 0 on every path
                                ; out of mem_compact, and mem_avail refuses
                                ; inside one (.nested), so it is 0 here
    mov di, [mem_top]           ; DI = the total: the arena, less every claim
    sub di, bx                  ; that counts
    xor cx, cx                  ; CX = the largest run so far
    xor dx, dx                  ; DX = a run of ceiling movers is pending
.loop:
    call mem_cp_next
    jc .tail
    call mem_cp_step            ; past this claim's ORIGINAL base
    call mem_pg_cheap
    jnc .loop                   ; a cache this rank may drop: free space, and
                                ; no barrier to anything
    call mem_can_move
    jc .barrier                 ; pinned: a barrier where it stands
    test byte [ss:si+MC_DMA+1], MC_DMA_HI >> 8
    jz .lo
    inc dx                      ; a ceiling mover: its size joins the fill
                                ; point and a run is pending - AND ITS PAGE
    mov ax, [ss:si+MC_DMA]      ; HEAD WITH IT (SPEC.md 66.4.3.1, KERN-MEGA-
    and ax, MC_DMA_HEAD         ; PLAN 14.185). The descending pass bumps an
%ifdef MEM_ALIGN_CLASS          ; MC_DMA mover DOWN off a page its head would
    test byte [ss:si+MC_DMA+1], MC_DISK >> 8
    jz .hslack                  ; straddle - by less than the head - and a
    add ax, 31                  ; DISK one down to 512 bytes (< 32 more), so
.hslack:                        ; the run occupies at most its size plus that
%endif                          ; under B: charged here, the hole measured at
    add bx, ax                  ; B is never more than the pass leaves. The
    jmp short .pack             ; slack's own gap is not a run (under-report)
.lo:
    or dx, dx                   ; a floor mover packs onto the fill point...
    jnz .barrier
    push di                     ; ...AT mem_cp_dest's DESTINATION, which is
    call mem_cp_dest            ; the fill point unless MC_DMA bumps it to the
    mov bx, di                  ; next page's floor (or DISK aligns it): the
    pop di                      ; run's own arithmetic, so the plan cannot put
    jmp short .pack             ; a block where the run will not (SPEC.md
                                ; 66.4.3.1, KERN-MEGA-PLAN 14.185). The gap the
                                ; bump opens is NOT measured, as mem_cp_walk
                                ; does not measure it: mem_compact decides on
                                ; that walk's run, and a hole it cannot see
                                ; is not one mem_claim compacts for. DI is the
                                ; total, banked round the call that writes it
.barrier:                       ; ...unless a run is pending under it, and
    call mem_cp_gap             ; then it is where that run stops: the hole is
    mov bx, [ss:si+MC_SEG]      ; base - fill, which is B - S - fill, and the
    xor dx, dx                  ; fill point resumes at its base. mem_cp_gap
                                ; and mem_cp_tail ARE the old .run going up,
                                ; and [mem_cp_msk] is 0 here (above), so the
                                ; private copy is gone (kernel size pass 16,
                                ; -16): base + (length AND 0) is the base
.pack:
    sub di, [ss:si+MC_PARA]     ; it counts against free...
    add bx, [ss:si+MC_PARA]     ; ...and the fill point moves past it
    jmp short .loop
.tail:
    call mem_cp_tail            ; ...and the run past everything: [mem_top]
    mov ax, cx                  ; going up
    mov bx, di
    dec byte [mem_cp_pl]
%else
    call mem_bigrun             ; ...and where nothing moves, the run a
                                ; claimant can have is the biggest hole the
                                ; shed leaves - which is a walk of its own
                                ; again (SPEC.md 66.10.3 read backwards). The
                                ; CONTRACT is unchanged and it is the one that
                                ; matters: this answers the question mem_claim
                                ; answers, and under-reporting is the error
                                ; that is invisible
                                ; ...AND THE TOTAL IS A WALK OF ITS OWN HERE,
                                ; where the compact walk folds it in: heap
                                ; less every claim that OUTRANKS the caller
    mov si, MEM_FIRST           ; total free = heap - sum of claims, and a
    mov bx, [mem_top]           ; PURGEABLE claim is only one of them when it
    sub bx, [mem_base]          ; OUTRANKS the caller - a total that disagreed
.tot:                           ; with the run scan above would be the same lie
    call mem_next               ; in the other register
    jc .tdone
    call mem_pg_cheap           ; takeable = it does NOT count against free
    jnc .tot
    sub bx, [ss:si+MC_PARA]
    jmp short .tot
.tdone:

%endif
    popf
.out:
%ifdef OS88_COMPACT
    pop di
    pop si
    pop dx
%else
    pop si
%endif
    pop cx
    ret
%ifdef OS88_COMPACT
.nested:
    popf
    xor ax, ax
    xor bx, bx
    jmp short .out
%endif

; -----------------------------------------------------------------------------
; mem_owned_kb - how many KB does one owner hold? (SPEC.md 50.6)
; in:  BX = owner word
; out: AX = KB claimed by that owner (0 if none)
; clobbers: nothing else (flags)
;
; ONE DOOR, AND NEAR. Both callers are in `.cold` already - instance.inc's
; snapshot (SPEC.md 29.9) and osapi_drv_classk_x (51.12.2) - so neither has
; ever needed a far entry. It had one, plus a four-byte trampoline in front of
; the body to feed it, because the snapshot's `call COLD_SEG:mem_owned_kb_x`
; was written while THAT body was still `.text` and was carried across
; unexamined when it moved: instance.inc's own section comment says "its one
; outbound is already `call COLD_SEG:` and stays exactly as it is". Six
; resident bytes for a segment crossing to the segment it was already in.
; -----------------------------------------------------------------------------
mem_owned_kb:
    mov ax, 63                  ; no paragraphs of its own to add, and the
                                ; sum ROUNDED UP to the KB: truncated, a
                                ; 512-byte claim was 0 and a 19.5K region
                                ; 19K (SPEC.md 28.4.7) - and osapi_drv_
                                ; classk_x rounds its image up the same way
mem_owned_kba:                  ; ...or AX = PARAGRAPHS to add to the sum
    push cx                     ; before the one shift - osapi_drv_classk_x's
    push dx                     ; image, which is a granule and not a KB
    push si                     ; (SPEC.md 50.2.1). mem_sum_kb's frame, so its
    xchg ax, dx                 ; tail below is this routine's too: DX the
    xor ax, ax                  ; paragraphs, AX the KB total they go into
    mov si, MEM_FIRST
.scan:
    call mem_next
    jc mem_sum_kb.done
    cmp [ss:si+MC_OWN], bx
    jne .scan
    add dx, [ss:si+MC_PARA]
    jmp short .scan

; -----------------------------------------------------------------------------
; mem_sum_kb - the Task Manager's two heap terms
;
; in:  AX = a running KB total, BX = 0 all owners / 1 kernel tags only
; out: AX = that total plus the claimed KB
; clobbers: nothing else (flags)
;
; ADD-style rather than a plain reader because both call sites are building a
; sum in AX and have no spare register to hold a partial total in. It had two
; single-caller wrappers (mem_claimed_kb, mem_kernel_kb) that did nothing but
; set BX and bank it - and BX is dead at both sites, being an output at one
; and already stored at the other.
;
; It does not count a PURGEABLE claim (SPEC.md 50.6.3): SK_CLAIM and SK_KCLAIM
; are the same question asked of two owner sets, so "of which the kernel's own"
; is only honest if both draw the line in the same place.
; -----------------------------------------------------------------------------
mem_sum_kb:
    push cx
    push dx
    push si
    mov dx, 63                  ; ROUNDED UP to the KB, as mem_owned_kb: the
    mov si, MEM_FIRST           ; claims are whole granules, half of them an
                                ; odd half-KB, and a truncated total called a
                                ; lone 512-byte claim nothing at all. SK_HEAP
                                ; stays (top - base) >> 6, TRUNCATED: the Task
                                ; Manager's tm_csums checks its derived heap
                                ; against exactly that
.scan:
    call mem_next
    jc .done
    mov cl, [ss:si+MC_OWN+1]        ; PURGEABLE is in nobody's total,
    sub cl, MEM_PG_MIN              ; not even System's (SPEC.md 50.6.3) - and
    cmp cl, MEM_PG_MAX - MEM_PG_MIN ; it is a RANGE now, because the high
    jbe .scan                       ; byte carries the priority (50.6.4): one
                                    ; unsigned compare off the bias, and CL
                                    ; holds the byte for the 0xFF test too
                                    ; (kernel size pass 16, -4; CL is .done's
                                    ; to set again). It is not memory anyone
                                    ; can run out of -
                                    ; the next claim that needs it takes it -
                                    ; so counting it as used would be the
                                    ; misleading answer, not the honest one
    or bx, bx
    jz .take
    cmp cl, 0xFF - MEM_PG_MIN       ; the kernel tags are 0xFFxx; an instance
%ifndef OS88_DRIVERS                ; slot is 0..INST_MAX-1 (kern_small: no
    jne .scan                       ; segment is a driver's, so the test below
%else                               ; always skipped - kernel size pass 11)
    je .take
    push bx                         ; ...and a LOADED DRIVER's own buffers,
    mov bx, [ss:si+MC_OWN]             ; which name themselves by the segment the
    call drv_owns_seg_x               ; driver runs in and so match neither test
    pop bx                          ; above. They belong under System, where
    jc .scan                        ; the driver's image already is (51.3) -
                                    ; without this they were in the totals and
                                    ; in the map, and in no row at all
%endif
.take:
    add dx, [ss:si+MC_PARA]
    jmp short .scan
.done:
    mov cl, 6
    shr dx, cl                  ; paragraphs -> KB
    add ax, dx
    pop si
    pop dx
    pop cx
    ret

; -----------------------------------------------------------------------------
; mem_total_kb - the heap's size and how much of it is spoken for
; in:  nothing
; out: AX = claimed KB, BX = heap size KB
; clobbers: nothing else (flags)
;
; **A PURGEABLE claim is not spoken for** (SPEC.md 50.6.3/28.4.1). This had a
; record walk of its own that counted every live record, which made SK_CLAIM
; the one figure in the module answering a different question from the rest:
; mem_avail counts a cache as free, mem_sum_kb leaves it out of every total,
; every per-row column omits it - and this put it back into the one number
; the Task Manager builds its RAM figure from. Measured on the field machine,
; that was `RAM 195/384K` over rows accounting for 132: the missing 63 being
; SPEC.md 18.95's DirRead window, which no row shows because it belongs to no
; instance. 28.4.1 fixed the HEAP half of that line by subtracting the
; purgeables in the VIEW and left the RAM half reading this.
;
; So the walk is gone and mem_sum_kb answers instead: ONE routine decides
; what is in a total, which is what stops the two drifting again. That is
; also mem_sum_kb's first caller - the wrapper it used to reach it through
; had been written for this and never wired up, which is why the duplicate
; walk survived being noticed.
;
; INLINE in osapi_sys_kb_x since size pass 9 - that is its one caller, and
; the call and the ret were four bytes of nothing. The block there is marked
; with this name, so what the SPEC.md citations call it still finds it.
; -----------------------------------------------------------------------------

; =============================================================================
; The API slot targets (SPEC.md 20.3/50.3).
;
; A package does not name itself: its SEGMENT is its identity, and the API
; stub hands that over in ES (SPEC.md 20.3). Nothing can be spoofed - a
; package cannot forge the CS/DS it runs in - and, unlike a window-pointer
; fence, it works from the ENTRY PROC, where there is no window and no
; published instance yet. That matters: sizing yourself to the memory you can
; actually get is the first thing an app does, before it creates its window.
; =============================================================================

;-----------------------------------------------------------------------------
; osapi_mem_hma - OSAPI_MEM_HMA: a DRIVER's buffer in the HMA (SPEC.md 2.10.8,
;                 docs/plans/HMA-PLAN.md 5)
; in:  AX = bytes, 1..8,192 -> a block; AX = 0 and DX = a block's segment ->
;      give it back; AX = MEMHMA_KEEP | bytes -> the caller's own image in
;      the pool cut to them (the tail's, passed through: SPEC.md 51.1.3.1).
;      ES = the caller's DS (an X cell), which must be a loaded
;      driver's: drv_release gives back every block a driver forgot, and
;      nothing does that for a package
; out: a block: CF = 0, DX = its segment and AX = its first OFFSET - which is
;      not 0, nothing above 1MB being reachable at offset 0 - and its physical
;      address is DX * 16 + AX, 24 bits, for a DMA controller. CF = 1: no HMA
;      on this machine, no room in it, or not a driver asking
;      back: CF = 0 given back; CF = 1 not a block of yours
; clobbers: AX
;
; COLDHMA.SYS's tail owns the pool; this is its door for a driver. Nothing
; else in a block's life is the kernel's: drv_release gives back every block
; a driver still holds when it unloads, so a driver that forgets one costs
; nothing past its own lifetime.
; -----------------------------------------------------------------------------
%ifdef OS88_DRIVERS                ; (kern_small's is a label on driver.inc's
osapi_mem_hma_x:                    ; shared refusal, kernel size pass 12)
%ifdef HMA_DRV
    push bx
    push cx
    mov bx, es                  ; the caller - a loaded driver, or nobody
    call drv_owns_seg_x
    jc .out
    xchg cx, ax                 ; CX = the bytes, or 0 for a give-back:
    mov al, ROMF_HCLAIM         ; the tail's HCLAIM takes CX = 0 as DX's
    call drv_hma_door           ; block back, so one call serves both. CF = 1
.out:                           ; from the door: no HMA on this machine
    pop cx
    pop bx
    retf
%else
    stc
    retf
%endif
%endif

; -----------------------------------------------------------------------------
; mmf_mem_claim_own - FAR, kernel-private: AX = KB, ES = the caller the claim
;                     is FOR -> CF = 0 and DX = its base, CF = 1 refused;
;                     every register kept but DX
;
; The CONVENTIONAL claim a KB-counted cell makes on a package's behalf:
; OSAPI_MEM_HUGE's (whose own retf is this one's, its CX framed underneath -
; kernel size pass 16) and kern_mega's regrow MOVING a pool block down. It was
; the far entry of OSAPI_MEM_CLAIM_DMA, and with OSAPI_MEM_CLAIM, _CLAIM_HI
; and _CLAIM_DMA_HI it was a package door until the flag day withdrew all four
; for OSAPI_MEM_P (kernel size pass 19, SPEC.md 20.3.1, 50.3.7). Every caller
; left asks no 64KB page, so the head - and BR-105's shift of it, CX = 2048KB
; arriving as no page rule at all - went with them.
; -----------------------------------------------------------------------------
%ifndef KERN_MEGA                ; OSAPI_MEM_HUGE's whole body on every other
mmf_osapi_mem_huge:             ; kernel (its banner is below, at kern_mega's):
    mov cx, 0x1000              ; OS88_HUGE_INCR, as the CX the frame pops on
%endif                          ; the way out - so this retf is the cell's, CF
                                ; and DX its answer. It FALLS IN: the cell is
                                ; this routine's only caller there, so the
                                ; jump past the `push cx` went, and the `xor
                                ; cx, cx` that zeroed a DMA head nothing reads
                                ; since the flag day (kernel size pass 19, -4)
mmf_mem_claim_own:
    push cx
    push bx
    call mem_own                ; BX = owner word = the calling segment
    mov dx, 0                   ; THE REFUSAL'S DX, ahead of the test: `mov`
    jc .out                     ; keeps mem_own's CF = 1, and DX is no input
%ifdef KERN_MEGA                ; of the claim, which answers it (kernel size
    call mem_claim_x.low        ; pass 20, -2: a `.fail` arm and the jump over
%else                           ; it). (.low: past the arm that offers a
    call mem_claim_x            ; KERNEL cache the pool: an owner is no
%endif                          ; cache's tag)
.out:
    pop bx                      ; pop leaves CF alone, and so does retf
    pop cx
    retf
%ifdef KERN_MEGA
mmf_mem_claim_ownhi:            ; ...and from the TOP: the bridge's
    push cx                     ; conventional piece (mega.inc, MC5 and
    push bx                     ; 14.169)
    call mem_own
    mov dx, 0
    jc mmf_mem_claim_own.out
    call mem_claim_hi_x
    jmp short mmf_mem_claim_own.out
%endif

; -----------------------------------------------------------------------------
; osapi_mem_huge - OSAPI_MEM_HUGE (a door cell, KERN-MEGA-PLAN 14.1 answers 6, 7):
; in:  AX = KB (1..65535), ES = the caller's segment
; out: CF = 0, DX = the claim's first segment or selector and CX = the STEP to
;      the next 64KB of it: 1000h for a conventional claim on every kernel,
;      8 for a run of selectors above 1MB on kern_mega in protected mode (an
;      OS88_HIGHMEM package's, mega_hugef). CF = 1 refused. Freed with
;      OSAPI_MEM_FREE and DX, as any claim
; -----------------------------------------------------------------------------
%ifdef KERN_MEGA
mmf_osapi_mem_huge:
    or ax, ax                   ; AX = 0 ASKS (KERN-MEGA-MEMORY-PLAN MC5):
    jnz .claim                  ; the most one claim gets - the heap's, and
    cmp bx, MEMH_AVAIL          ; in protected mode the pool's and the
    push bx                     ; bridge's (mega_hugeqf), for the claim BX
    pushf                       ; names: 16KB and 32KB windows never
    call mem_rank_top           ; bridge (MEGA-HUGE-PLAN F3). ONE heap answer
    call mem_avail_lvl_x        ; for both asks, the compare's ZF banked
    popf                        ; across it (kern_mega size pass 3, -3)
    je .avail
    pop bx
    COLDCALL mega_hugeqf
    clc
    retf
.avail:                         ; BX = MEMH_AVAIL: OSAPI_MEM_AVAIL with the
    pop dx                      ; POOL counted (MEGA-HUGE-PLAN F6) - what the
                                ; KB doors serve THIS caller in either
    xor dx, dx                  ; region; DX = the pool's best run, 0 none
    cmp byte [mega_on], 0
    je .ar                      ; real mode: the heap's answer as it stands
    call MEGA_SEL_CODE:mega_availf
.ar:
    clc
    retf
.claim:
    cmp bx, MEMH_REGROW         ; BX = MEMH_REGROW: DX's POOL claim (a run or
    jne .new                    ; a bridge) regrown to AX KB - past 1,023KB,
    call mem_ishidx             ; which OSAPI_MEM_P's paragraphs cannot say
    jc .bret                    ; (megargw's L3, RunCPM's files). Any other
    jmp osapi_mem_regrow_x      ; claim: CF = 1. (Its retf is the cell's)
.new:
    COLDCALL mega_hugef             ; above 1MB, if it can be
    jc .conv
    retf
.conv:
    push ax
    COLDCALL mmf_mem_claim_own      ; (the conventional KB claim)
    pop cx                      ; (the KB, for the bridge)
    jnc .cgot
    xchg ax, cx                 ; AX = the KB, CX = the heap's refusal
    COLDCALL mega_hugebf        ; NEITHER ALONE: the bridge (MC5, D7)
    jnc .bret
    xchg ax, cx                 ; refused: the heap's answer, as before
.bret:
    retf
.cgot:
    cmp byte [mega_on], 0       ; PROTECTED MODE: the claim is a selector, so
    je .hrm                     ; its next 64KB is a run's next one and not
    call mega_hugec             ; + 1000h (KERN-MEGA-MEMORY-PLAN MC7.4)
    jnc .hret
    push bx                     ; no run: the claim goes back, refused
    call mem_own
    call mem_free_x
    pop bx
    stc
.hret:
    retf
.hrm:
    mov cx, 0x1000              ; OS88_HUGE_INCR (mov leaves CF)
    retf
%endif                          ; (every other kernel: mmf_mem_claim_own)
                                ; (ODD on every kernel, and so is mem_claim_1's
                                ; range test above: the two cancel, and
                                ; dsk_xfer and the hot disk routines after
                                ; them in .cold keep their measured parity
                                ; without the two never-executed pads each
                                ; once carried - kernel size pass 14, t_hotpar)

; -----------------------------------------------------------------------------
; osapi_mem_free - in: DX = segment, ES = the caller's segment
;                  out: CF = 0 released, CF = 1 refused (not yours)
; -----------------------------------------------------------------------------
mmf_osapi_mem_free:             ; (the cell's far entry IS the body)
%ifdef KERN_MEGA
    call mem_ishidx             ; a pool SELECTOR (mega_claimhf): its block
    jc .conv                    ; and the selector go back together
    COLDCALL mega_claimfreef
    jc .r
    push dx                     ; ...and a BRIDGE's conventional piece after
    mov dx, [mega_bfpart]       ; it (KERN-MEGA-MEMORY-PLAN MC5)
    or dx, dx
    jz .nb                      ; (.conv's own body, far-called: its CF is
    COLDCALL .conv              ; the clc's below - kern_mega size pass 3,
.nb:                            ; -6: COLDCALL)
    pop dx
    clc
.r:
    retf
.conv:
%endif
    push bx
    call mem_own
    jc .out                     ; CF = 1 already
    call mem_free_x
.out:
    pop bx
    retf

; -----------------------------------------------------------------------------
; osapi_mem_regrow_x - FAR, kern_mega's alone: a POOL block's regrow, in KB -
;                      DX = the selector, AX = the new KB, ES = the caller;
;                      out CF = 0 and DX = the claim now, CF = 1 refused.
;                      OSAPI_MEM_P's MEMP_REGROW reaches it for a pool block
;                      (an OS88_HIGHMEM claim), which counts in KB
;
; It was OSAPI_MEM_REGROW's body on every kernel until the flag day withdrew
; the KB doors (kernel size pass 19, SPEC.md 20.3.1): the conventional half
; is mem_regrowp's under OSAPI_MEM_P, and only the pool's is left here - with
; osapi_mem_regrow_c, the far entry mega_hgcpr regrows a run's piece through.
; -----------------------------------------------------------------------------
%ifdef KERN_MEGA
osapi_mem_regrow_x:
    COLDCALL mega_claimregrowf
    jc .huge
    retf
.huge:                          ; A HUGE CLAIM the pool's regrow did not take
    COLDCALL mega_hugergf       ; - a bridge, or one run the pool cannot hold
    jc .move                    ; (MEGA-HUGE-PLAN F8): CF = 1 is final for it,
    retf                        ; as mega_claimkbf below refuses a run
.move:                          ; ...or, past 64KB or with no room up there,
    push ax                     ; MOVED DOWN: a conventional claim, the old
    push bx                     ; bytes copied in and the pool block freed -
    push cx                     ; exactly a path-3 regrow, so the caller takes
    push si                     ; the new segment out of DX as it always has
    push di
    mov cx, ax                  ; CX = the new KB
    COLDCALL mega_claimkbf        ; AX = the old KB (CF = 1: not yours)
    jc .mfail
    xchg ax, cx                 ; AX = new, CX = old
    mov bx, dx                  ; BX = the selector
    COLDCALL mmf_mem_claim_own      ; (DX = the new segment, CX kept)
    jc .mback
                                ; CX = the old claim's words, KB << 9
 cpu 286                        ; (protected mode only: both callers pass
    shl cx, 9                   ; mem_ishidx, CF = 1 in real mode. One
 cpu 8086                       ; immediate shift - kern_mega size pass 3, -5)
    push ds
    push es
    mov es, dx
    mov ds, bx
    xor si, si
    xor di, di
    cld
    rep movsw
    pop es
    pop ds
    xchg dx, bx                 ; DX = the selector, BX = the new segment
    COLDCALL mega_claimfreef      ; the selector and its block go back
    mov dx, bx
    clc
    jmp short .mout
.mback:
    mov dx, bx                  ; no conventional room either: as it was
.mfail:
    stc
.mout:
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    retf
osapi_mem_regrow_c:             ; (a far entry: the run's piece, mega_hgcpr)
    push bx
    call mem_own                ; BX = the owner ES names (CF=1 = not a
    jc .out                     ; region or driver image we know)
    call mem_regrow
.out:
    pop bx                      ; pop leaves CF and DX alone
    retf

; mem_hrecf - FAR (mega.inc's huge regrow, MEGA-HUGE-PLAN F8): DX = a claim's
; value, ES = the caller -> CF = 0, AX = its KB and CX = its MC_RLOC (CX =
; FFFFh in: read; anything else is written first); CF = 1 it is no claim of
; the caller's here. Keeps the rest
mem_hrecf:
    push bx
    push si
    call mem_own
    jc .o
    call mem_find_own
    jc .o
    inc cx                      ; FFFFh: read (inc / dec, a byte under
    jz .r                       ; the compare - kern_mega size pass 3)
    dec cx
    mov [ss:si+MC_RLOC], cx
.r:
    mov ax, [ss:si+MC_PARA]     ; the KB (protected mode only: called from
 cpu 286                        ; mega.inc's huge regrow alone, whose way in
    shr ax, 6                   ; is [mega_on] or a pool claim - an immediate
 cpu 8086                       ; shift, kern_mega size pass 3)
    mov cx, [ss:si+MC_RLOC]
    clc
.o:
    pop si
    pop bx
    retf
%endif

; -----------------------------------------------------------------------------
; osapi_mem_p - OSAPI_MEM_P (a door cell, SPEC.md 50.3.7): the claim heap counted
;               in PARAGRAPHS, the one unit (kernel size pass 19)
; in:  BL = MEMP_CLAIM (0, bottom up) or MEMP_CLAIM_HI (1, top down):
;           AX = paragraphs -> CF=0, DX = the base, AX = the paragraphs
;           GRANTED (the request rounded up to the granule: the slack is the
;           caller's). CX is not read
;           | MEMP_CPU (2): no int 13h lands in it, so its base need not be
;           512-aligned - on a granule of 512 every base is anyway
;           | MEMP_CONV (80h): CX = the 64KB-page-safe HEAD in paragraphs, 0 =
;           none, and the claim stays CONVENTIONAL on kern_mega
;           | MEMP_CONV | MEMP_DMAPOOL (C0h): the same, but on kern_mega in
;           protected mode an OS88_HIGHMEM package's claim and head (not 0)
;           of 64KB or less are a PINNED POOL block, the head inside one 64KB
;           page (mega_claimdf, KERN-MEGA-PLAN 14.160), as the withdrawn KB
;           DMA doors gave; anywhere else, or refused there, as MEMP_CONV
;      BL = MEMP_REGROW (4): DX = your claim, AX = paragraphs -> as
;           OSAPI_MEM_REGROW, AX = the paragraphs granted
;      BL = MEMP_AVAIL (5): out AX = the largest claim you can have and BX =
;           the total, in paragraphs, as OSAPI_MEM_AVAIL at the caller's floor
;      ES = the caller's segment (the X stub), the same fence as every claim
; out: CF=1 refused, and a CLAIM or REGROW verb's AX is then the request
;      rounded up to the granule - what was asked for, as the door counts it.
;      Every register not named is preserved, CX included
;
; ONE CELL AND FOUR VERBS where the KB doors were five cells and a KB arm.
; A verb is a register a cell need not cost (SPEC.md 20.3), and the DMA
; variants fold in: a head is only read under MEMP_CONV, which is also what
; keeps a block conventional on kern_mega, so a plain claim's site sets BL
; and nothing else.
;
; On kern_mega the arm below offers the POOL first, as the KB doors did; a
; claim it declines is the conventional heap's.
; -----------------------------------------------------------------------------
osapi_mem_p:
%ifdef KERN_MEGA
    ; THE POOL FIRST, as the KB doors do (KERN-MEGA-PLAN 13.6): an
    ; OS88_HIGHMEM package's claim of 64KB or less goes above 1MB where it
    ; can, and mega_claimhf answers CF = 1 for every caller and every claim it
    ; does not take - so this arm only ADDS the pool, never removes the
    ; paragraph door. The pool counts in KB, so a pool claim is granted the
    ; KB that covers it: conventional memory is what the granule is for. A
    ; MEMP_CONV claim stays conventional: THE door for a page-safe buffer or
    ; a block a real-mode path names, or one that is or will be a CS (the
    ; parts' carve and their fetches, the C overlay - KERN-MEGA-PLAN 14.160)
    ; - unless MEMP_DMAPOOL asks, with a head, for what the withdrawn KB DMA
    ; doors gave an OS88_HIGHMEM package: a pinned pool block (14.160;
    ; restored by kernel size pass 19's megacmp after C1 had made every such
    ; head conventional). REAL MODE (an 8086 never leaves it) has no pool:
    ; every arm below ended at .gen with AX, CX and BL as they came in, so
    ; one test sends it there, and everything below is PROTECTED MODE ONLY
    ; (kern_mega size pass 3)
    cmp byte [mega_on], 0
    je .gen
    or bl, bl                   ; MEMP_CONV is the sign
    js .mdma
    cmp bl, MEMP_AVAIL
    jae .gen
    cmp bl, MEMP_REGROW
    je .mreg
.mpool:
    push ax
    call .kb                    ; AX = the KB that covers it
    COLDCALL mega_claimhf
.mpc:
    jc .mno
    add sp, 2
.mkb:
 cpu 286                        ; AX = the granted, in paragraphs again
    shl ax, 6                   ; (protected mode only: [mega_on] tested at
 cpu 8086                       ; the arm's head - an immediate shift, CX
                                ; untouched, kern_mega size pass 3, -3)
    clc
    retf
.mno:
    pop ax
    jmp short .gen
.mdma:                          ; MEMP_CONV: conventional with the head CX...
    test bl, MEMP_DMAPOOL       ; ...UNLESS MEMP_DMAPOOL: a head (none is
    jz .gen                     ; conventional) is a pool block with the head
    jcxz .gen                   ; inside one 64KB page, born pinned, for an
    push ax                     ; OS88_HIGHMEM package (mega_claimdf), else
    push cx                     ; the conventional head claim
    call .kb
    xchg ax, cx
    call .kb
    xchg ax, cx                 ; AX = the claim's KB, CX the head's
    COLDCALL mega_claimdf
    pop cx
    jmp short .mpc
.mreg:
    push ax
    call .kb                    ; (in KB, both arms)
    call mem_ishidx             ; a POOL block: OSAPI_MEM_REGROW's own arm
    jc .mconv                   ; resizes it (or moves it down), in KB
    COLDCALL osapi_mem_regrow_x
    jmp short .mpc
.mconv:                         ; ...and so does it a conventional claim
                                ; mega_hugec made a RUN over (MEGA-HUGE-PLAN
                                ; F8): the paragraph regrow would leave its
    COLDCALL mega_hugecrgf      ; windows as they were ([mega_on] tested above)
    jnc .mpc
    jnz .mno                    ; (no run: the paragraph door's own)
    pop ax                      ; a run, refused
    stc
    retf
.kb:                            ; AX paragraphs -> the KB that cover them,
    add ax, 63                  ; CX kept (mem_claimp_x's too). Protected
 cpu 286                        ; mode only: [mega_on] tested at the arm's
    shr ax, 6                   ; head, and mem_claimp_x's [mega_pm] - an
 cpu 8086                       ; immediate shift, kern_mega size pass 3, -3
    ret
.gen:
%endif
    cmp bl, MEMP_AVAIL          ; (signed: a MEMP_CONV claim is below it)
    jge .avail
    add ax, MEM_GRAN - 1        ; THE ANSWER IS WHAT WAS GRANTED: the door
    and ax, -MEM_GRAN           ; rounds to the same granule, so rounding here
                                ; first changes nothing it does and is the
                                ; figure handed back. A carry masks to 0,
                                ; which the door refuses
    push bx
    push si
    push di
    push cx                     ; (the verb's body rides in CX: below)
    mov di, bx
    and di, 1                   ; bit 0 -> MC_DMA_HI, the top-down door
    ror di, 1
    xor si, si                  ; SI = the head: none...
    or bl, bl
    jns .nh
    mov si, cx                  ; ...or MEMP_CONV's CX
%ifdef KERN_MEGA
    jcxz .nh                    ; ...EXCEPT A RING, as mem_claim_dma_hi_x
    xor di, di                  ; (KERN-MEGA-PLAN 14.55, SPEC.md 50.3.2): a
                                ; HEAD is a chip's 64KB page, held only while
                                ; it plays, so on kern_mega it goes BOTTOM-UP
                                ; - SOUND.DRV's staging pool is the one that
                                ; asks here, and the KB door took it low. A
                                ; claim with no head keeps the top: a carve,
                                ; an overlay, an index - a block that is or
                                ; may become a CS
%endif
.nh:
%ifdef MEM_ALIGN_CLASS
    test bl, MEMP_CPU           ; ...and DISK unless the caller says no int
    jnz .cpu                    ; 13h will land in it
    or di, MC_DISK
.cpu:
%endif
    mov cx, mem_claimp_sd       ; ONE fence and one call for both verbs: a
    cmp bl, MEMP_REGROW         ; REGROW reads AX, DX and the owner and
    jne .verb                   ; keeps SI and DI, so the head and door just
    mov cx, mem_regrowp         ; worked out for it are harmless (kernel size
.verb:                          ; pass 21, -3 on the second fence)
    call mem_own                ; BX = the owner ES names (it keeps CX)
    jc .out
    call cx
.out:
    pop cx
    pop di                      ; pop leaves CF and DX alone
    pop si
    pop bx
    retf
.avail:
    cmp bl, MEMP_KPARTS         ; THE KERNEL'S OWN FIXED PARTS, in BYTES
    je .kparts                  ; (SPEC.md 50.3.7, 28.4.7): osapi_sys_kb's
                                ; are whole KB, rounded cumulatively so they
                                ; sum, which showed a 4.5 KB FAT window as 5
    call mem_rank_top           ; an ordinary claim's rank, net of THIS TASK's
                                ; floor - mmf_osapi_mem_avail's question
    call mem_avail_lvl_p
    retf
.kparts:
    mov ax, SKB_FAT             ; the resident FAT window (18.8)...
    mov bx, SKB_STK             ; ...the background task slices...
    mov cx, SKB_STK0            ; ...and task 0's stack. Build constants: the
    retf                        ; image row is the kernel less these, and it
                                ; is the only one that moves at run time
%ifndef MOD_CACHE
    nop                         ; PARITY PAD, never executed: the hot
%endif                          ; `.cold` routines past this - dsk_xfer,
                                ; dsk_runcap, dsk_next_clus_x - keep their
                                ; measured parity (tests/unit/t_hotpar.py).
                                ; kern_big and kern_emu need none since
                                ; kernel size pass 20: MOD_CACHE's mod_live
                                ; is the other byte


; -----------------------------------------------------------------------------
; osapi_mem_movable - in: DX = the claim, AX = your relocation proc (0 pins it
;                     again), ES = the caller's segment
;                     out: CF = 0 recorded, CF = 1 refused (not yours)
;
; SPEC.md 66.2. The fence is mem_own's, exactly as osapi_mem_free's is: a
; package names itself by the segment it runs in and the X stub puts it in ES,
; so there is nothing to pass and nothing to forge. A package cannot make
; somebody else's claim movable, and it cannot point the kernel at a proc
; outside its own image, because the proc is called through ITS dispatcher in
; ITS segment.
; -----------------------------------------------------------------------------
osapi_mem_movable_x:
    push bx
%ifdef KERN_MEGA
    push dx
    test dl, 4                  ; kern_mega: a package declares its REGION
    jz .seg                     ; with DX = CS (OS88_REGION_MOVABLE), which
    call mem_ishidx             ; is its pair's CODE half: above 1MB a region
    jnc .hi                     ; never moves (CF = 1, as a region's
    push ax                     ; declaration may always answer), and a
    mov ax, dx                  ; conventional one names the claim by its
    call MEGA_SEL_CODE:mega_cs2dsf ; data twin, the value its record holds
    jc .cdat                    ; (KERN-MEGA-MEMORY-PLAN MC7.4)
    mov dx, ax
.cdat:
    pop ax
.seg:
%endif
    call mem_own
    jc .out                     ; CF = 1 already
    call mem_movable_x
%ifdef KERN_MEGA
    jmp short .out
.hi:                            ; above 1MB: a region never moves, and of the
    COLDCALL mega_bfpcf         ; (A BRIDGE: its conventional piece is the
    jnc .seg                    ; claim declared, KERN-MEGA-PLAN 14.169)
    COLDCALL mega_dmamovf       ; pool's claims only a DMA door's is ever
%endif                          ; pinned, so only its pin is the caller's to
.out:                           ; take off or put back (KERN-MEGA-PLAN 14.160)
%ifdef KERN_MEGA
    pop dx
%endif
    pop bx
    retf

%ifdef OS88_COMPACT
; -----------------------------------------------------------------------------
; osapi_mem_compact - a door cell: MY OWN REGION IN THE PASS (SPEC.md 66.4.3)
; in:  AH = the verb, ES = the caller's segment (the X stub's own contract):
;        MEMC_WHATIF (0): AL = a purge level, answered as OSAPI_MEM_AVAIL
;                         would answer at that level
;        MEMC_POST   (1): BX = a window of yours, AL = the shed rank the pass
;                         is to respect
;        MEMC_WHATIF_P (2): the what-if, in PARAGRAPHS
; out: the what-if: AX = the largest run KB, BX = total free KB, planned as if
;        the caller's own region and claims could move (SPEC.md 66.4.3.2) -
;        paragraphs for MEMC_WHATIF_P
;      the post:    CF = 0 posted, CF = 1 refused (a post is already standing)
; clobbers: flags
;
; ONE DOOR AND TWO VERBS, because they are the two halves of one question and
; a cell apiece was 14 resident bytes of a table that cannot grow: "how much
; would I have if my region moved too?" is what the what-if answers, and the
; post is what makes that number true. The X stub puts the caller's segment in
; ES, which is the region the what-if excuses; the post does not read it.
;
; THE WHAT-IF IS A MEASUREMENT AND NOT A PROMISE: a claim of this number
; refuses, because the caller really is standing in its region as it asks.
; [mem_cp_self] names it for the walk and nothing else - mem_frameless and
; mem_can_move excuse exactly the tests that stop being true once the
; callback has returned - and it is cleared before this returns: a compaction
; that ran with it standing would move a region with a frame in it.
;
; THE POST RECORDS AND RETURNS - OSAPI_PKG_REHOME's shape (SPEC.md 20.12.10)
; and for its reason one mechanism along: *you are still executing in the
; region this is going to move*, so nothing may happen until you have
; returned. ui_task's step 0a is where it happens, beside the posted restart
; and for that one's reason - with NOTHING HELD. [wm_pkgd] is 0 there by
; construction, which is what makes mem_frameless answer "movable" for the
; asker's own region with no predicate changed. The service is within one
; tick: the post is made from a callback ON the UI task, whose pass ends at
; task_sleep(1) (SPEC.md 8.1.2), so it needs no wake byte of its own.
;
; THE RANK RIDES ON THE REQUEST. mem_compact takes the rank a cache must be
; cheaper than from the PENDING CLAIM's owner, and there is no pending claim
; here - the pass runs after the asking package's turn is over - so without
; this it would dissolve nothing and the pack would stop at the first
; purgeable barrier (SPEC.md 66.4.3.3).
;
; ONE MAY STAND AT A TIME. A second post before the first is serviced is
; refused rather than queued: the answer to "I asked and nothing happened yet"
; is to wait for the wake, and a queue would let a package spend the machine
; on compactions it has already been promised. BX is trusted, as OSAPI_WM_WAKE
; trusts it - the sibling slot every worker wakes its window through.
; -----------------------------------------------------------------------------
osapi_mem_compact_x:
    cmp ah, 1                   ; MEMC_POST (apps/os88api.inc)
    je .post
    pushf                       ; [mem_cp_self] is MACHINE-WIDE and mem_can_move
    cli                         ; reads it from mem_cp_walk - the REAL move, not
                                ; only the plan - so a tick between the store
                                ; and the clear would let ANOTHER task's
                                ; compaction excuse this region's frames and
                                ; move a running package out from under its own
                                ; CS. The inner pushf/cli nests harmlessly
    push es                     ; THE WHAT-IF: the caller's segment is the one
    pop word [mem_cp_self]      ; the walk excuses...
    or ah, ah                   ; MEMC_WHATIF_P (2): the same walk's own
    call mem_avail_lvl_p        ; PARAGRAPHS, before the KB rounding - for a
    jnz .wd                     ; caller that prints the half-K the heap is
                                ; counted in (the Task Manager, 28.4.1). The
                                ; walk's popf hands the `or`'s ZF back (its
                                ; .nested arm's xor sets ZF, and a 0 is 0 in
                                ; either unit - kernel size pass 19, -2)
    call mem_avail_kbdn         ; ...AT THE CALLER'S LEVEL (SPEC.md 66.4.3.2):
                                ; the what-if and the claim beside it must be
                                ; answers to the same question
.wd:
    and word [mem_cp_self], 0   ; ...and for this walk alone
    popf
    retf
.post:
    cmp word [mem_cpq], 0
    jne .no                     ; one is already standing
    mov [mem_cpq], bx
    mov [mem_cpq_lvl], al       ; (CF = 0 still: the cmp found it free)
    retf
.no:
    stc
    retf

; -----------------------------------------------------------------------------
; mem_cpq_run_x - service the posted compaction (SPEC.md 66.4.3); ui_task step 0a
; in:  [mem_cpq] != 0, which ui_task has tested
; out: nothing; AX and BX spent, everything else preserved (mem_compact and
;      wm_wake both preserve theirs), and nothing is live at the loop head it
;      is called from
;
; CLEARED FIRST, [ui_rebootq]'s own discipline: a path that ever returned must
; not find the post still standing - and mem_compact returns, after up to
; INST_PARKW ticks with [sch_lock] dropped for a park, during which a worker
; may post again and is told "one is standing" until this store.
; -----------------------------------------------------------------------------
mem_cpq_run_x:
    mov bx, [mem_cpq]           ; the window to wake
    mov al, [mem_cpq_lvl]
    mov [mem_pg_rank], al       ; the rank the asker named, which mem_compact
                                ; cannot derive with no claim pending - and
                                ; which its AX = 0 arm leaves alone for this
                                ; store's sake (SPEC.md 66.4.3.3). Nothing
                                ; clears it after: every reader sets it first
    xor ax, ax
    mov [mem_cpq], ax           ; cleared first (AX is 0 for the call below)
    call mem_compact            ; "compact regardless", which is BOTH passes
                                ; (SPEC.md 66.4.1)
    call KERNEL_SEG:apic_wm_wake ; ...and the asker's next turn is its wake
                                ; handler, where plain mem_avail is EXACT: the
                                ; heap is packed both ways, so the plan and
                                ; the heap agree. Through the published cell
                                ; rather than a shim of its own (kernel.asm,
                                ; `apic_*`)
    retf
%endif                          ; OS88_COMPACT: the self-compaction door and
                                ; its service. kern_small's cell is a stub in
                                ; .text (kernel.asm) and posts nothing

; -----------------------------------------------------------------------------
; osapi_mem_avail - in: nothing; out: AX = largest free KB, BX = total free KB
; -----------------------------------------------------------------------------
; osapi_mem_floor - "COMPACT THE DISK CACHE, DO NOT DESTROY IT" (SPEC.md 50.6.6)
; in:  AL = a purge level: from here on THIS TASK's claims shed and drop only
;      caches strictly below it, and OSAPI_MEM_AVAIL answers net of the same
;      rule. MEM_LVL_TOP is no floor, which is what every task starts with
; out: nothing - every register and the FLAGS preserved, so a package can lift
;      its floor between a claim and the `jnc` that reads the claim's answer
;
; ONE STORE, and the whole of the feature's resident cost is the eleven bytes
; below plus the cell and its thunk. It used to be two slots - an avail that
; took the level in AL and a claim that took it in BL, the second with a body
; that banked the direction, stamped the task, chose a door and lifted the
; floor again on every path out - because the ORDINARY slots could not read a
; register a package built before them had left junk in. A floor SET ONCE
; needs no register on any door: mem_rank_bh reads it wherever a rank is
; derived, and the avail door asks mem_rank_bh too, so the shed, the
; compactor's drop and the what-if all honour it by construction and the
; package calls the slots it always called.
;
; THE FLOOR OUTLIVES THE CALL, and that is the point rather than a hazard: the
; DOS sets it, sizes, posts a compaction, RETURNS, and claims on the wake -
; and the pass in between drops only what the floor allows. It is the TASK's
; (SPEC.md 50.6.6.2) so nothing another task claims in a switch window sees
; it, and it is lifted by the package when the claim is behind it, or by
; mem_free_rec_x when the instance that set it goes, whichever comes first.
; The body is the far thunk itself: no kernel caller wants a near one.
; -----------------------------------------------------------------------------
mmf_osapi_mem_floor:
    push ax
    mov ah, [sch_cur]           ; AH = whose, AL = the level...
    mov [mem_pg_fl], ax         ; ...stored as the one word mem_rank_bh reads
    mov al, [snd_inst]          ; ...and the calling INSTANCE, whose teardown
    mov [mem_pg_finst], al      ; lifts it (BR-11): inst_caller's answer for
                                ; every caller on the UI task, which is every
                                ; caller there is (a floor binds only its own
                                ; task's claims, and no worker sets one); 0xFF
                                ; outside a callback
    pop ax
    retf

; -----------------------------------------------------------------------------
; osapi_cm_alloc / osapi_cm_free / osapi_cm_caps - main's v3 arena slots
; (SPEC.md 20.8), answered by the claim heap
;
; main numbers these 0x01B8/0x01C0/0x01C8 and counts in PARAGRAPHS; the heap
; counts KB. The wrappers convert - a paragraph count rounds UP to whole KB,
; so a grant is never smaller than asked - and keep main's register contracts
; exactly: cm_alloc answers in AX (not DX) and fails with main's code in AX,
; cm_free takes AX and preserves it, cm_caps answers AX/DX/BL preserving BH.
; A package built against main's SDK runs on this kernel unchanged; one built
; against this SDK uses the KB slots directly (SPEC.md 50.3).
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; mem_own - the calling package's owner word (module-internal)
; in:  ES = the caller's segment, stamped by the API stub
; out: CF = 0 and BX = the owner word (that same segment); CF = 1 if the
;      caller is not a loaded package
; clobbers: BX (the output), flags
;
; It used to be a range test - a segment inside the package pool was a loaded
; package and nothing else could be. There is no pool now, so the question is
; asked of the claim map instead: **ES is a package if a live claim STARTS at
; it and that claim is owned by an instance slot**, which is exactly how a
; region is allocated (loader_run step 5) and what nothing else looks like.
; Data claims carry a segment or a 0xFFxx tag as their owner, so the second
; half of the test is what separates a region from anything else that might
; happen to begin at the same paragraph.
;
; **It has to answer during the ENTRY PROC**, which is where an app sizes
; itself - and the entry runs at loader_run step 8, BEFORE I_STATE and I_SPTR
; are published at step 9. So this cannot be an inst_tab scan, however much it
; reads like one. The region claim exists from step 5, which is why the claim
; map is the right table to ask.
;
; No weaker than the range test it replaces: ES is stamped by the API stub
; from the caller's own DS, so a package can only name a segment it is
; actually executing at, and two instances of one package live at different
; bases and so remain distinct owners.
; -----------------------------------------------------------------------------
mem_own:
%ifdef KERN_MEGA
    mov bx, es                       ; A PACKAGE PLACED ABOVE 1MB (KERN-MEGA-
    test bl, 4                       ; PLAN 13.3 step 4) has no mem_tab record:
    jz .conv                         ; its region is a pool block, named by
    cmp bx, [ld_base]                ; the pair's data selector - the one the
    je .yes                          ; loader is starting (whose entry proc
    push di                          ; claims before step 9 publishes it), or
    mov di, inst_tab                 ; a live instance's I_SPTR
.hscan:
    cmp byte [di+I_STATE], 0
    je .hnext
    test byte [di+I_KIND], KIND_PKG
    jz .hnext
    cmp [di+I_SPTR], bx
    je .hyes
.hnext:
    add di, I_RECSZ
    cmp di, inst_tab + INST_MAX * I_RECSZ
    jb .hscan
    pop di                           ; ...or a DRIVER placed above 1MB (item
    jmp short .no                    ; 82), whose claims it owns by the same
                                     ; data selector: .no asks drv_tab, for
                                     ; this arm and the conventional one alike
.hyes:                               ; (BX = ES, and CF = 0 off the equal
    pop di                           ; compare: .yes's two lines already
    ret                              ; true - kern_mega size pass 3, -1)
%else
    mov bx, es                       ; a claim that starts exactly here...
%endif
.conv:                               ; (kern_mega: BX = ES from the arm's
    call mem_owner_of_x              ; test, -2) ...and BX is now WHOSE it is
    jc .no
                                     ; The walk that used to be written out
                                     ; here also carried on past a record whose base
                                     ; matched but whose owner failed all
                                     ; three tests below - unreachable, since
                                     ; two live claims cannot share a base
                                     ; (mem_claim_1 refuses a 0 KB claim) and a
                                     ; free record's MC_SEG is 0, which ES
                                     ; never is
    cmp bx, INST_MAX                 ; ...owned by an instance slot: a
    jb .yes                          ; PACKAGE's region...
    cmp bx, MEM_K_DRV                ; ...or by the driver tag: a DRIVER's
    je .yes                          ; image, which is the same kind of thing
                                     ; and the same kind of caller. Without
                                     ; this a driver cannot claim the bulk
                                     ; buffers its own SDK tells it to claim -
                                     ; it has no instance, so the test above
                                     ; can never say yes about it
    push dx                          ; ...or by a SEGMENT that is itself a
    push si                          ; driver image: SPEC.md 52.11.7's second
    mov dx, bx                       ; image, one level and no further (this
    mov bx, MEM_K_DRV                ; was mem_own_drv - its header below -
    call mem_find_own                ; inline since size pass 9: "the claim
    pop si                           ; based at DX and owned by MEM_K_DRV").
    pop dx                           ; DX is banked because osapi_mem_free
    jc .no                           ; passes the segment to free in it, SI
                                     ; because mem_find_own walks it, and BX
                                     ; is this routine's output either way
                                     ; (`pop` leaves the flags alone)
.yes:
    mov bx, es                       ; the OWNER WORD is that same segment -
    clc                              ; the walk above spent BX on the answer
%if %isdef(HMA_DRV) || %isdef(KERN_MEGA) ; to a different question
    ret
.no:                                 ; ...AND A DRIVER IN THE HMA RUNS IN NO
    mov bx, es                       ; CLAIM AT ALL (SPEC.md 2.10.8), so it and
    call drv_owns_seg_x              ; its second image (52.11.7, the installer:
    jnc .yes                         ; "Not enough memory to copy" until this)
                                     ; are asked of drv_tab once everything
                                     ; above has refused. That is exactly
                                     ; those two and nothing more: drv_owns_seg
                                     ; says yes for a segment drv_tab names or
                                     ; a claim one of them owns, and every
                                     ; heap case of either has already said
                                     ; yes above. One arm for the two the HMA
                                     ; work added (kernel size pass 12) - and
                                     ; kern_mega's, whose driver ABOVE 1MB is in
                                     ; the same place: drv_hi_move freed its
                                     ; conventional claim, so the tool image it
                                     ; claimed is owned by a selector no
                                     ; MEM_K_DRV record starts at, and the
                                     ; installer was refused every rung of its
                                     ; copy buffer (KERN-MEGA-PLAN 14.28)
%else
.no:                                 ; (`jc` arrives with CF = 1)
%endif
    ret

; -----------------------------------------------------------------------------
; mem_owner_of - who owns the claim based at BX?
; in:  BX = a base segment
; out: CF = 0 and BX = that claim's owner word; CF = 1 = no claim starts there
; clobbers: BX (the output), flags
;
; SPEC.md 52.11.6. The kernel has two fences that ask "is this segment one I
; handed out" - mem_own for a claim and drv_owns_seg for a driver image - and
; a driver's SECOND image (SPEC.md 52.11) answers no to both, because it is
; neither an instance, nor MEM_K_DRV, nor a row in drv_tab. Both need the same
; one step: take the owner of the claim the caller is running in and ask about
; THAT. This is the step; each fence decides for itself what a valid answer is.
; -----------------------------------------------------------------------------
mem_owner_of_x:
    push dx
    push si
    mov dx, bx                  ; mem_find_own with DX = BX matches the FIRST
    call mem_find_own           ; live record based at DX whatever it is
    jc .out                     ; owned by - its `cmp dx, bx / je .out` - so
    mov bx, [ss:si+MC_OWN]      ; it IS this routine's walk, MEM_VAL and free
.out:                           ; records skipped included, and the walk this
    pop si                      ; spelled out a second time is gone (kernel
    pop dx                      ; size pass 16, -4). CF = 1: no claim there,
    ret                         ; BX untouched; `mov` keeps CF = 0

; -----------------------------------------------------------------------------
; mem_own_drv - is DX the segment of a DRIVER's image? (INLINE in mem_own)
; in:  DX = a candidate segment
; out: CF = 0 yes, CF = 1 no
; clobbers: flags
;
; SPEC.md 52.11.7. A driver may load a SECOND IMAGE of its own - HDD.DRV reads
; HDDTOOL.DRV when the user clicks Format or Install - and it claims that
; image through OSAPI_MEM_CLAIM like any other buffer, so the claim's owner is
; the RESIDENT's segment. The tool then runs in a segment mem_own had never
; heard of: not an instance, not MEM_K_DRV, so every claim it made was refused
; whatever its size. This is the one level of indirection that says otherwise.
;
; ONE LEVEL, deliberately: an image loaded by an image loaded by a driver is
; not a shape anything here has, and a walk that followed the chain could be
; made to loop by a table it does not own.
;
; Since it became a call to mem_find_own it also tests MC_SEG != 0, which its
; own walk did not. A strict improvement and not a behaviour change here: its
; one caller has already established DX >= INST_MAX (mem_own's `cmp word
; [MC_OWN], INST_MAX / jb .yes` failed), so DX can never be 0 - what the test
; refuses is a FREE record whose stale MC_OWN would otherwise have been read.
; -----------------------------------------------------------------------------

; =============================================================================
; osapi_claim_snapshot - a door cell: the whole claim table into the caller's
;                    buffer (SPEC.md 20.9/50.5)
;
; in:  ES:DI = a CLAIM_SNAPSHOT_SIZE buffer the caller owns
; out: the buffer filled (MEM_MAX records, this kernel's); DI unchanged
; clobbers: the flags. The AX = MEM_MAX answer was withdrawn at kernel
;      size pass 19 (nogrow, -3 bytes): one test read it
;
; Whole rather than per record because both things a memory map does with
; this table want all of it: it walks every record to draw a band, and hashes
; every record to decide whether any band moved. Per record that is MEM_MAX
; far calls twice over; here it is one call and a near walk of the copy.
;
; No cli. A claim is published by a single word store (MC_SEG last), so a
; record is either there or not, and a torn table would at worst draw one
; band wrong for half a second - which is not what osapi_sys_snapshot's window is
; guarding against and does not deserve the same price.
; =============================================================================
%if MC_SEG != CLS_SEG || MC_PARA != CLS_PARA || MC_OWN != CLS_OWN \
    || CLS_RECSZ != 6 || MC_SIZE < CLS_RECSZ
%error "a claim record is no longer its own snapshot prefix - the copy below"
%endif
mmf_osapi_claim_snapshot:       ; (the cell's far entry, as mmf_osapi_mem_claim)
    push cx                     ; NO DS BANK: the one door in is the RCS door
                                ; kind, which banks and restores DS round
                                ; this whole body (size pass 10)
    push si
    push di
    push ss                     ; DS = LOW_SEG for the duration: the claim map
    pop ds                      ; lives there and movs reads DS:SI
    mov si, mem_tab
    mov cx, MEM_MAX
    cld                         ; SPEC.md 1 rule 3 says DF is 0 on entry; this
                                ; is the kernel's own string-op convention and
                                ; costs one byte to not depend on it
.rec:
    movsw                       ; A CLAIM RECORD IS ITS OWN SNAPSHOT PREFIX:
    movsw                       ; MC_SEG/MC_PARA/MC_OWN are its first three
    movsw                       ; words at 0/2/4 and CLS_SEG/PARA/OWN are the
    add si, MC_SIZE - CLS_RECSZ ; snapshot's, with CLS_RECSZ = 6 - so the copy
    loop .rec                   ; is three movsw and a stride, not nine fields
    pop di
    pop si
    pop cx
    retf

; =============================================================================
; osapi_sys_kb - a door cell: what the KERNEL occupies and what the heap
;                holds, in KB (SPEC.md 20.9/2/50)
;
; in:  ES:DI = a SYSKB_SIZE buffer the caller owns
; out: the buffer filled; every register preserved
;
; The first seven figures were assembly-time constants of the kernel's own
; until a task monitor stopped being part of it, and that is precisely what a
; program outside cannot have: KERN_KB moves with every build, and a package
; carrying last month's number would report a footprint the machine does not
; have. They still ARE constants - this call just puts them where something
; else can read them.
;
; EVERY TERM IS A MEASURED SPAN NOW, and the arithmetic that derives them is
; in kernel.asm beside the ladder they come off (SKB_*/SK_*_KB): the sizes are
; not known until the foot of that file, and a constant belongs with what
; declares it. What is worth knowing HERE is which row holds what.
;
; SK_DSK IS GONE AND SO IS ITS ROW (SPEC.md 20.9). It was the mount-owned
; window - 3,584 bytes of disk_dir + disk_icons + dsk_secbuf (SPEC.md 2.1.2)
; - and before that it was "the buffers less the FAT window and the stacks",
; which is what "whatever else is in .lowbss" meant when .lowbss held nothing
; else; by the time it held 2,824 bytes of table it read 6 KB for 3.5 KB of
; buffer, with nothing bounding the error because a residual has no size of
; its own. Then SPEC.md 25.9 took the icon bodies to one machine-wide store
; and docs/plans/LISTING-HOME-PLAN.md 13 took the entries and their reference
; index into the caller's own store, leaving `dsk_secbuf`: one sector. Half a
; kilobyte cannot be a row under the cumulative rounding - it read `-` on
; kern_big and 1 KB on kern_small, the same buffer twice - so it accumulates
; into SK_IMG, whose label already covered every other `.lowbss` table.
;
; SK_IMG is what is left, and it is the honest name for it: image, .bss, the
; COLD SEGMENT (cold code is code, it is resident for the whole session and it
; is inside the span SK_KERN measures), SPEC.md 39.22's `.vgabuf` rung, and
; the kernel's own tables in .lowbss - glyph table, row table, pair tables,
; claim map, event ring, menu bar, built-in state pools, and now the mount's
; sector buffer. Those are .bss-class data living in LOW_SEG to buy back
; KERN_CODE_MAX and for no other reason, so `Code+data` was always their
; label. Adding a row of their own would change a published block that a
; package reads (SPEC.md 28) and cost the memory view the one row of window
; height VGA has left, for a figure nobody can act on - which is the same
; arithmetic that retired SK_DSK, run the other way.
;
; The KB figures are rounded CUMULATIVELY - each part is the difference of two
; rounded running boundaries - so they sum to SK_KERN by construction and no
; part is a kilobyte from its true size. Guard 7 proves both.
; =============================================================================
osapi_sys_kb_x:
    push ax
    push bx
    push cx
    push di
%if VGABUF_PARA
    mov al, [vga_skkern]        ; ...and on a machine with NO VGA the kernel is
%ifdef KERN_MEGA
    mov ah, 0                   ; (kern_mega's KERN_KB passes 127 - its cold
%else                           ; rung runs above 1MB - so unsigned there)
    cbw                         ; (KERN_KB < 128: vga_skkern says so)
%endif
%else
    mov ax, KERN_KB
%endif
                                ; a KB smaller, because `.vgabuf` was never
                                ; reserved (SPEC.md 39.22). Reported and not
                                ; hidden: the free figure comes out right by
                                ; construction - mem_avail is
                                ; [mem_top] - [mem_base] - claims and the
                                ; floor already moved - but the SYSTEM row is
                                ; a build constant, and left alone it would
                                ; bill a mono machine for a buffer it does not
                                ; have. That is exactly the misreporting a
                                ; heap claim was rejected for.
                                ;
                                ; It comes off SK_IMG because that is the row
                                ; the rung is IN, and off both figures by the
                                ; SAME amount because the parts have to go on
                                ; summing - which they do for any SK_VGAB_KB
                                ; at all, the two subtractions cancelling.
                                ; mem_init_x took it off [vga_skkern] at boot
%ifdef KERN_MEGA
    cmp byte [mega_coldhi], 0   ; ...and the cold and mega rungs, when both
    je .kmega                   ; run above 1MB (mega_coldup): COLD_SEG never
    sub ax, SK_HIK_KB           ; changes there, so [api_coldseg] cannot say
    jmp short .kram             ; so, and the rungs are heap (KERN-MEGA-PLAN
.kmega:                         ; 10.3 item 35)...
    cmp byte [mega_mfree], 0    ; ...or `.mega`'s alone, when protected mode
    je .kram                    ; was refused and nothing can run it
    sub ax, SK_MEGA_KB          ; (KERN-MEGA-SEGMENTS-PLAN 3.3)
.kram:
%elifdef COLD_SLIDE
    cmp byte [api_coldseg + 1], 0xA0 ; ...and the cold rung, when a ROM or the
    jb .kram                    ; HMA runs `.cold`: a segment past A000 is not
    sub ax, SK_COLD_KB          ; RAM. Not "is it home?" - a slide moves it
.kram:                          ; and keeps it in RAM (MOVABLE-COLD-PLAN 2)
%elifdef ROM_COLD
    cmp byte [api_coldseg + 1], COLD_HOME_HI ; ...and the cold rung, when the
    je .kram                            ; ROM runs `.cold` (ROM-PLAN 3.4.2)
    sub ax, SK_COLD_KB
.kram:
%endif
%if SK_KERN != 0 || SK_IMG != 2 || SK_FAT != 4 || SK_STK != 6 || SK_STK0 != 8 || SK_BUF != 10 || SK_HEAP != 12 || SK_CLAIM != 14 || SK_KCLAIM != 16 || SK_XMS != 18
%error "osapi_sys_kb stores the ten words in order with one walking pointer; they are no longer consecutive from 0"
%endif
    cld                         ; ALL TEN WORDS IN ORDER, through one walking
    stosw                       ; pointer (size pass 10: it was four of them,
                                ; and six displaced stores either side).
    sub ax, KERN_KB - SK_IMG_KB ; SK_KERN, SK_IMG - the IMAGE row is the whole
    stosw                       ; kernel less the same constant rows on every
                                ; machine, so both subtractions above are made
                                ; once, on AX, and BX is not spent on a second
                                ; copy of them (kernel size pass 12)
    mov al, SK_FAT_KB           ; AH IS 0: the image row just stored is the
    stosw                       ; kernel's KB less constants, under 256 on
    mov al, SK_STK_KB           ; every kernel (the `cbw` / `mov ah, 0` above
    stosw                       ; is the same fact, and kernel.asm's guard
                                ; beside KBUF_KB holds all five under 256), so
                                ; each constant row is a byte load (kernel
                                ; size pass 18, -4)
    mov al, SK_STK0_KB
    stosw
    mov al, KBUF_KB             ; SK_BUF, FAT + stacks together
    stosw
    mov ax, [mem_top]           ; SK_HEAP - mem_total_kb's other half, inline
    sub ax, [mem_base]
    mov cl, 6
    shr ax, cl
    stosw
    xor ax, ax
    xor bx, bx                  ; BX = 0: every owner
    call mem_sum_kb             ; ...which preserves BX and DI
    stosw                       ; SK_CLAIM
    xor ax, ax
    inc bx                      ; BX = 1: kernel tags (0xFF00 and up) only
    call mem_sum_kb             ; AX = the kernel's own tagged claims
    stosw                       ; SK_KCLAIM
%ifdef KERN_BIG
    mov ax, [xm_kb]             ; the pool above 1MB, 0 on tier 0 (SPEC.md 41)
%else
    xor ax, ax                  ; kern_small has no store above 1MB at all
                                ; (SPEC.md 41.11), so SK_XMS is the 0 that
                                ; tier 0 reports and the Task Manager's line
                                ; reads 'XMS 0/0K' - the same words on the
                                ; same build for the same reason
%endif
    stosw                       ; SK_XMS
    pop di
    pop cx
    pop bx
    pop ax
    retf

; =============================================================================
; Far entries (SPEC.md 2.6): the resident thunks in kernel.asm far-call these,
; and these near-call the bodies above, so every routine here keeps its
; ordinary near `ret`.
; =============================================================================
mmf_mem_claim:            call mem_claim_x
                      retf

mmf_mem_free:             call mem_free_x
                      retf
%ifdef KERN_MEGA
mmf_mem_claim_hi:         call mem_claim_hi_x ; (SEG_LOW: a region brought
                      retf                    ; down, at the arena's top)
%endif
%ifdef KERN_BIG                 ; its callers are kern_big only
mmf_mem_movable:          call mem_movable_x
                      retf
%endif

mmf_osapi_mem_avail:      call mem_rank_top       ; an ordinary claim's rank,
                                              ; net of THIS TASK's floor
                      call mem_avail_lvl_x    ; (SPEC.md 50.6.6): the number a
                      retf                    ; claim from here will be SERVED




; -----------------------------------------------------------------------------
section .lowbss                 ; LOW_SEG (SPEC.md 2.1). The claim map is
                                ; scanned through a pointer and never
                                ; addressed by name outside this module, so it
                                ; costs one ss: prefix per field and nothing in
                                ; the kernel's own 64KB segment - which since
                                ; hard-disk support is the binding guard
mem_tab:  resb MEM_MAX * MC_SIZE  ; the claim map (layout above)
%ifdef OS88_COMPACT
mem_fptr: resw 2                  ; mem_reloc_call's staged far pointer. HERE
                                  ; and not in .bss because DS is the HOLDER's
                                  ; at the instruction that reads it, and SS
                                  ; is the one segment register the compactor
                                  ; can count on (SPEC.md 66.3)

%endif                          ; OS88_COMPACT - mem_reloc_call's, and it is
                                ; the only thing in this file that names it
section .bss


                                  ; (mem_dir, the claim's DIRECTION, was a word
                                  ; here until size pass 9 - it lives in BP for
                                  ; the length of mem_claim_1, the one reader)
%ifdef MEM_ALIGN_CLASS
mem_dsk:  resb 1                  ; mem_hifit's DISK class, staged as [mem_dma]
%endif                            ; is (SPEC.md 50.2.1.1)
mem_dma:  resw 1                  ; mem_claim_dma's head, in paragraphs,
                                  ; for the same reason: 0 = no page constraint
mem_base: resw 1                  ; the arena's first paragraph: the floor
                                  ; (mem_floor_ax), raised past stage 2's
                                  ; blob until mem_unblob
mem_skip:   resw 1              ; mem_runfree: a record to ignore, 0 = none -
                                ; SET BY EVERY CALLER before the call (mem_hifit
                                ; to 0, mem_regrowp to its own record), and
                                ; never put back
                                ; (a two-byte mem_av_pad followed, claiming to
                                ; "keep the words aligned": .bss is nobits
                                ; vfollows=.text valign=1, so nothing here is
                                ; aligned by anything, and an EVEN pad cannot
                                ; change any following symbol's parity even if
                                ; it were)
%ifdef OS88_COMPACT             ; ...and the three words the self-compaction
                                ; door keeps are INSIDE the guard, because
                                ; kern_small's copy of that cell is a refusing
                                ; stub in .text and names none of them
                                ; (SPEC.md 66.0, 66.4.3)
mem_cpq:     resw 1             ; OSAPI_MEM_COMPACT's post: the window to wake
                                ; once the pass has run, 0 = none standing
                                ; (SPEC.md 66.4.3)
mem_cpq_lvl: resb 1             ; ...and the shed rank it asked the pass to
                                ; respect, which mem_compact cannot derive with
                                ; no claim pending
mem_cp_self: resw 1             ; THE WHAT-IF'S ASKER, or 0 (SPEC.md 66.4.3).
                                ; A package asking "how much would I have if I
                                ; moved too" is asking about a state the posted
                                ; compaction really does reach - at ui_task's
                                ; step 0 every callback has returned and
                                ; [wm_pkgd] is 0 - so while it stands
                                ; mem_frameless excuses the NEST for every
                                ; declared region, not only the asker's
                                ; (66.4.3.2). [ld_base] is still asked, being
                                ; as true then as now; the worker question is
                                ; [mem_cp_pl]'s, below, and every mem_avail
                                ; plan asks it.
                                ;
                                ; PLAN-ONLY BY DISCIPLINE: the what-if sets it,
                                ; clears it before returning, and no path that
                                ; can reach mem_cp_run ever sets it. A
                                ; compaction running with it set would move a
                                ; region with a frame in it.
mem_cp_pl:   resb 1             ; mem_avail is PLANNING (SPEC.md 66.4.3.5): the
                                ; walk models the claim it answers for, which
                                ; parks package workers before it moves - so
                                ; inst_seg_parked excuses them. Set and cleared
                                ; inside mem_avail_lvl_x's cli window, and never
                                ; standing while mem_cp_run can be reached
mem_cp_busy: resb 1             ; the compactor is running (SPEC.md 66.4): a
                                ; relocation proc that claims - which 66.3
                                ; rule 3 forbids - would otherwise re-enter
                                ; the walk that is driving it and move the map
                                ; under itself. Bounded rather than trusted
mem_cp_msk:  resw 1             ; THE COMPACTION PASS'S DIRECTION (SPEC.md 66.4),
                                ; as a MASK: 0 = the original ascending pass,
                                ; packing the data arena DOWN against
                                ; [mem_base]; 0xFFFF = the descending pass,
                                ; packing the CS-based claims UP against
                                ; [mem_top]. One word rather than a second copy
                                ; of the walk, because the two differ in eight
                                ; decisions and nothing else - and a claim that
                                ; came in through the top-down door has to go
                                ; back through it or the pass that "helps"
                                ; splits the ceiling.
                                ;
                                ; A MASK AND NOT A FLAG because mem_cp_next
                                ; wants it as one: complementing a segment
                                ; reverses the order, which turns its two scans
                                ; into one. Every other reader takes the LOW
                                ; BYTE against zero and cannot tell the
                                ; difference
mem_wpin:    resb 1             ; the last plan pinned something ONLY because a
                                ; worker might be running in it, so a park is
                                ; worth asking for (SPEC.md 66.5)
mem_parked:  resb 1             ; ...and this pass has asked, so it owes the
                                ; withdrawal on every path out
inst_parkreq: resb 1            ; SPEC.md 66.5: the compactor is asking every
                                ; package worker to stand still (instance.inc's
                                ; to read and inst_park_req's to raise; HERE,
                                ; after [mem_parked], because mem_compact's
                                ; .end clears the two as one word)
%if inst_parkreq - mem_parked != 1
  %error "mem_compact clears [mem_parked] and [inst_parkreq] as ONE word: keep them adjacent, mem_parked first"
%endif
%endif                          ; OS88_COMPACT: mem_cp_busy, mem_cp_msk,
                                ; mem_wpin and mem_parked are the walk's own
                                ; state. mem_pg_rank below is NOT - the SHED
                                ; and mem_avail both take it (SPEC.md 50.6.4)
mem_pg_rank: resb 1             ; THE RANK AT WHICH A PURGEABLE CLAIM COUNTS AS
                                ; TAKEABLE (SPEC.md 50.6.4): a cache is free
                                ; to this asker when its own level is >=
                                ; MEM_PG_MIN and strictly BELOW this byte.
                                ; 0 = nothing is takeable, which is what
                                ; mem_compact stores when no claim is waiting
                                ; (66.10.1).
                                ;
                                ; ONE byte for what were two: mem_avail staged
                                ; this as [mem_av_pg] to answer "how much may
                                ; I have", and the compactor needs the same
                                ; number to answer "may I dissolve this" -
                                ; asking it twice under two names is how the
                                ; two answers drift apart. Staged inside the
                                ; asker's own cli window, never a parameter
                                ; channel another task can overwrite in the
                                ; gap, and mem_avail refuses outright while
                                ; [mem_cp_busy] so a walk cannot be re-entered
                                ; and have this changed underneath it.
                                ; It spends the byte that used to sit here as
                                ; alignment padding, so the words below are
                                ; where they were
mem_pg_finst: resb 1            ; WHICH INSTANCE set the floor (mem_pg_fl,
                                ; SPEC.md 50.6.6.2; BR-11). The task stamp
                                ; says whose claims it binds, but every package
                                ; callback, the DOS and the kernel's paste run
                                ; on the UI task, so it cannot say whose
                                ; TEARDOWN lifts it: mem_free_rec_x lifts the
                                ; floor only for this slot. .bss: 0 names slot
                                ; 0 before any floor is set, and lifting the
                                ; floor that is not there is no-op
%ifdef OS88_COMPACT
mem_pinseg:  resw 1             ; a segment a disk transfer is reading into, so
                                ; the claim holding it may not move under the
                                ; kernel's own pointer (SPEC.md 66.3 rule 5).
                                ; dsk_xfer's, set and cleared inside its
                                ; [sch_lock] hold - and 0 is the safe value it
                                ; spends every path back to
mem_pinimg:  resw 1             ; ...and a MOUNTED IMAGE's run table while the
                                ; kernel holds its segment: the image arm of
                                ; dsk_xfer across the host's transfer, and
                                ; DISKOPS.DRV's unmount and eject across their
                                ; own disk calls. Bucket C of NO-PINNING-PLAN:
                                ; in use right now. 0 = none
mem_cp_key:  resw 1             ; the compaction walk's cursor: the ORIGINAL
                                ; base + 1 of the last claim processed. A word
                                ; rather than a stack slot because BOTH passes
                                ; use it and the run rewrites the bases it is
                                ; walking - see mem_cp_plan
%endif                          ; OS88_COMPACT: mem_pinseg's ONLY reader is
                                ; mem_in_xfer and mem_cp_key's is the walk, so
                                ; both go with it - and so do the writes, in
                                ; disk.inc, clip.inc and hiber.inc
mem_top:  resw 1                  ; one past the last, from int 12h

section .text

; -----------------------------------------------------------------------------
; mem_bytes_kb - a byte count as whole kilobytes, rounded UP and never 0
; in:       AX = bytes
; out:      AX = kilobytes, at least 1
; clobbers: flags
;
; The KB doors' unit is the kilobyte, so every caller of mem_claim that
; starts from a byte count spells this out; three of them did, in .text alone.
; CX is banked because one of the three carries the byte count in it, and a
; helper that clobbers a caller's register is worth less than the two bytes.
;
; **A zero answer is refused**, which is the merged form of two shapes that
; differed: a claim of 0 KB gets no memory and the caller has nowhere to put
; what it asked about. The site that had no clamp cannot reach 0 either - its
; count is already past a `jcxz` - so the answer is the same at all three.
; -----------------------------------------------------------------------------
mem_bytes_kb:
    push cx
    add ax, 1023
    mov cl, 10
    shr ax, cl                  ; ...whose ZF IS the zero test: a shift by a
    jnz .out                    ; non-zero CL sets ZF from its result (kernel
    inc ax                      ; size pass 17, -2: an `or ax, ax` re-asked it)
.out:
    pop cx
    ret

section .cold                   ; COLD_SEG (SPEC.md 2.6)

; -----------------------------------------------------------------------------
; mem_bytes_kb_x - the same, for the four callers that are in .cold
; in:       AX = bytes, and AT LEAST 512 of them - see below
; out:      AX = kilobytes;  CL = 10, which loader.inc's `shl ax, cl` reads
; clobbers: CL, and the flags
;
; A TWIN AND NOT A CALL, because a near call from COLD_SEG to a KERNEL_SEG
; body assembles cleanly and runs wrong (SPEC.md 2.6) - which is exactly why
; the four sites open-coded these three instructions instead of using the
; routine above them.
;
; TWO DELIBERATE DIFFERENCES from the .text original, and both are why this is
; eight bytes rather than fifteen:
;
;   * NO CX BANK. All four callers destroy CL themselves today, so the bank
;     bought nothing - and dropping it is what SATISFIES loader.inc's
;     documented "CL IS STILL 10" dependency rather than breaking it.
;   * NO ZERO CLAMP, because no caller can reach zero (n = 0 would answer
;     64, not 0, since the body is `dec`/`shr`/`inc`): driver and mod have
;     already refused anything under their *_HDR_SZ, filecp's input is a
;     cluster size (>= 512 by the BPB rules), and loader's is
;     `(img + bss + 511) & 0FE00h` with `img >= LD_HDR_SIZE` enforced by
;     ld_check_hdr, so it is at least 512. **A NEW CALLER MUST PROVE THE SAME
;     OR USE mem_bytes_kb**: 0 KB is a claim with nowhere to put anything.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; mem_bytes_gp_x - BYTES -> PARAGRAPHS, rounded up to a whole SECTOR: the size
;                  a paragraph door claims for an IMAGE read off a disk
;                  (SPEC.md 50.2.1)
; in:       AX = bytes, at most 0xFE00 (the caller bounds it: the round-up
;           carries past that and answers a small number)
; out:      AX = paragraphs, a multiple of 32;  CL = 4
; clobbers: CL, and the flags
;
; 512 AND NOT THE GRANULE, on purpose: an image's file is stripped to a 512
; rung (tools/os88drv.py), so it is the size that covers its bss whatever the
; granule is, and an image is a top-down DISK claim (50.2.1.1) whose base is
; 512-aligned - on a finer granule the difference would only be a hole above
; it. At MEM_GRAN = 32 the two are the same number.
; -----------------------------------------------------------------------------
mem_bytes_gp_x:
    add ax, 511
    and ax, -512
    mov cl, 4
    shr ax, cl
    ret

mem_bytes_kb_x:
    dec ax                      ; ceil(n / 1024) = (n - 1) / 1024 + 1 for any
    mov cl, 10                  ; n >= 1, and NEVER CARRIES: `add ax, 1023`
    shr ax, cl                  ; did, and answered 0 KB for every n from
    inc ax                      ; 64,513 up - a 63.5KB package's region
    ret                         ; (SPEC.md 20.1.1). A byte shorter, too -
                                ; and its parity pad went with mod.inc's
                                ; (mod_disarm), the two cancelling with
                                ; nothing hot between them (kernel size pass
                                ; 14; tests/unit/t_hotpar.py)

%ifdef KERN_MEGA
; -----------------------------------------------------------------------------
; mem_ringtop - from mem_claim_x's retry, both `.cold` (kern_mega, KERN-MEGA-PLAN
; 14.166, SPEC.md 50.3.2): A RING GOES TO THE TOP END of conventional memory
; when the top end is free for it. in: AX = paragraphs (granule-rounded), SI
; = the page-safe head in paragraphs, DI = the door's bits, BX = the owner.
; out: DI | MC_DMA_HI when the top-down first fit would put the claim where
; nothing above it but other RINGS and the kernel's own claims (0xFFxx: the
; low descriptor tables, a boot driver's image) stands - so mem_claim_1 then takes exactly
; that place - and DI as it was otherwise: no head (no ring), the top door
; already, a kernel claim, real mode, or a claim with no head above the
; candidate (a carve, an
; overlay, a region: the top is not free, and a ring under them would be in
; the middle - bottom-up first fit, 14.55's, stands). Everything else kept.
;
; WHY THE TOP: a ring is held while it plays and PINNED for all of that, and
; bottom-up it lands on the FILL POINT, above whatever programs' claims and
; caches stand there - which are freed while it plays (a program closed, a
; cache shed), and their KB then stand UNDER the pin as a run of their own
; (measured on a 1MB kern_mega: SOUND.DRV's 16KB staging pool over 86KB that
; Sheet's spill had held, the heap's best run 474KB of 560KB free). The
; floor end is never free for it after the boot - caches and spills stand
; there - and the top end is, on a machine with a pool, from the boot until
; a program wants a conventional CS.
;
; NOT THE READ-AHEAD'S LANDING, though it is pinned and page-safe and since
; KERN-MEGA-PLAN 14.167 comes back mid-session (dsk_bnc_want): it is a CACHE,
; which every claim sheds and every planner (mem_avail's walk, the
; compactor's) dissolves rather than walks round, so wherever it lands it
; cuts nothing a claim can have. Sent to the top it stood ABOVE the rings
; and stranded its own 9KB there once shed - measured, the one claim 679KB
; where 688KB is the answer bottom-up A ring at the top has only free memory
; under it, and what is later taken top-down stacks under the ring and
; frees back into that run. Idle (declared movable) it came in by the top
; door, so the descending pass packs it back to the top (SPEC.md 66.4.1)
; -----------------------------------------------------------------------------
mem_ringtop:
    or si, si
    jz .r                       ; no head: not a ring
    test di, MC_DMA_HI
    jnz .r
    cmp byte [ss:mega_pm], 0
    je .r
    cmp bh, MEM_PG_MIN          ; a kernel cache (0xFBxx..0xFExx: the
    jae .r                      ; read-ahead's landing) or a kernel tag
 cpu 286                        ; (0xFFxx): its own place - below. (pusha:
    pusha                       ; protected mode only, [mega_pm] tested
 cpu 8086                       ; above; DI, the answer, is written after the
                                ; popa - kern_mega size pass 3, -6, a leaf six
                                ; bytes deeper)
    mov bx, si                  ; BX = the head
    mov dx, [mem_top]
.cand:                          ; DX = an edge: the base AX under it
    sub dx, ax
    jc .no
.re:
    cmp dx, [mem_base]
    jb .no
%ifdef MEM_ALIGN_CLASS
    test di, MC_DISK            ; mem_claim_1's bumps, going DOWN: the DISK
    jz .al                      ; class's 512-byte line...
    and dl, 0xE0
.al:
%endif
    mov cx, dx                  ; ...and the head inside its 64KB page, else
    and ch, 0x0F                ; the highest base in this page whose head
    add cx, bx                  ; still fits
    cmp cx, 0x1000
    jbe .fit
    mov cx, dx
    and cx, 0xF000
    add cx, 0x1000
    sub cx, bx
    mov dx, cx
    jmp short .re
.fit:
    mov si, mem_tab             ; ONE WALK (kern_mega size pass 3, -24): an
.ov:                            ; OVERLAP moves the candidate just under it,
    cmp word [ss:si+MC_SEG], 0  ; as mem_claim_1 does going down, and walks
    je .ovn                     ; again from the top; a claim ABOVE it - its
    mov cx, dx                  ; base at or past the candidate's end, which
    add cx, ax                  ; for a live claim that does not overlap is
    cmp [ss:si+MC_SEG], cx      ; "at or above DX" - must be a ring, or the
    jae .up                     ; KERNEL'S own (the descriptor tables and the
    mov cx, [ss:si+MC_SEG]      ; boot drivers' images of a machine with no
    add cx, [ss:si+MC_PARA]     ; pool, which hold the top from the boot), or
    cmp cx, dx                  ; it is not the top end. A claim above refused
    jbe .ovn                    ; at one candidate is above every lower one,
    mov dx, [ss:si+MC_SEG]      ; so refusing before the last move answers as
    jmp short .cand             ; the two walks did
.up:
    test word [ss:si+MC_DMA], MC_DMA_HEAD
    jnz .ovn
    cmp byte [ss:si+MC_OWN+1], 0xFF
    jne .no
.ovn:
    add si, MC_SIZE
    cmp si, mem_tab + MEM_MAX * MC_SIZE
    jb .ov
 cpu 286
    popa
 cpu 8086
    or di, MC_DMA_HI            ; THE CANDIDATE, DX: the top door, and
    ret                         ; mem_claim_1 takes DX
.no:
 cpu 286
    popa
 cpu 8086
.r:
    ret
%endif

section .text                   ; ...and the file ends in .text (CLAUDE.md 1)
