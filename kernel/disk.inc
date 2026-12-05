; =============================================================================
; os8088 - disk.inc
;
; BIOS int 13h floppy reads and the FAT12/FAT16 mount (SPEC.md 18-19). The
; data floppy is a standard FAT volume written by foreign machines, so every
; byte read off it is hostile: the BPB runs the 17-rule validation table
; (SPEC.md 18.2) before any derived number is trusted, the FAT is reached
; through a window of up to DSK_FAT_SECS sectors (SPEC.md 18.8), and the
; root directory is re-shaped into 32-byte SYNTHESIZED entries (SPEC.md 19)
; so no consumer ever sees an on-disk layout. Only the UI task touches the
; disk. Task switching is
; paused around all int 13h activity by inc/dec of [sch_lock] - the timer
; ISR still chains the BIOS tick (the floppy motor logic needs it), it just
; stops switching. Interrupts stay ON during int 13h. The gfx lock is NOT
; held here.
;
; A transfer goes in as few int 13h calls as the track (the cylinder, on
; kern_big's fixed disks), the 64KB DMA page and the buffer allow (SPEC.md
; 18.91). Each run gets up to 3 attempts with an AH=00 controller reset
; between them, and a run that fails all three drops to one sector, which
; gets three of its own.
;
; The sector scratch, dsk_secbuf, lives in .lowbss (LOW_SEG, SPEC.md 2.1),
; not in the kernel's own 64KB window; a listing is written into the store its
; caller supplied through dsk_dest_x, and icon bodies into the machine-wide
; store (SPEC.md 25.9). int 13h writes through ES:BX and needs no help.
; Everything that READS a listing goes through dsk_get_dir / dsk_get_icon
; below, which stage one entry at a time into a kernel-segment buffer, so
; consumers keep the plain DS:SI pointer they always had and no drawing or
; parsing code learns about segments. The FAT
; window lives at [dsk_fatseg] - a per-volume claim or the FAT_SEG pin (SPEC.md
; 18.8) - reached via ES only, never DS. dsk_next_clus is not its only
; reader: dsk_free_clus and the write side (diskw.inc) reach it the same way.
; =============================================================================

; DSK_STREAM: the stream slots' machinery - [dsk_mgen], READ_SEQ's cursor and
; WRITE_SEQ's record and FAT bank (SPEC.md 18.4.8, 18.4.9) - is kern_big's
; and kern_dos's, whose disk layer is this source (SPEC.md 96.53.1)
%ifdef KERN_BIG
%define DSK_STREAM
%endif
; DSK_HCYL: a FIXED disk's reads run to the cylinder's end (SPEC.md 18.91.5)
; - kern_big's; kern_small is on a diet and kern_dos boots nothing. ON BY
; DEFAULT AND UNASKED for now, at the owner's word, to go wide and see:
; every ROM measured carries it. `make NOHDCYL=1` is the A/B (the track, as
; before), and `make HDCYLPROBE=1` the CHECKED arm - the boot disk's ROM
; asked first (dsk_hcyl_probe), which does not fit the shipped boot overlay
; yet (184 bytes against its 109) and does fit a knob build's
%ifdef KERN_BIG
%ifndef NO_HDCYL
%ifndef KD_BUILD
%define DSK_HCYL
%ifdef HD_CYLPROBE
%define DSK_HCYLPROBE
%endif
%endif
%endif
%endif
%ifdef KD_BUILD
%define DSK_STREAM
%endif
; DSK_RUN: READ_SEQ's caller-held RUN and the MAP (SPEC.md 18.4.8.3) - kern_big's
; alone: kern_dos's image has no room, and its DOS reads nothing that needs one
%ifdef KERN_BIG
%ifndef KD_BUILD
%define DSK_RUN
%endif
%endif
; DSK_DSCAN: dsk_find and the copy engine's fcp_scan share one directory walk,
; dsk_dscan (docs/reports/FILECP-SIZE-2026-10-18.md 5.2) - kern_big's alone.
; kern_small is on a diet (SPEC.md 39.27.4) and the shared walk is RESIDENT
; there while the scan it replaces is in FILECP.DRV, so sharing would spend
; resident bytes to save module ones; kern_dos has no fcp_scan to share with
%ifdef KERN_BIG
%ifndef KD_BUILD
%define DSK_DSCAN
%endif
%endif

DSK_FIND_SZ  equ 24              ; dsk_find's answer (SPEC.md 19.7.1): a
                                 ; 13-byte NUL name, the attribute, the type
                                 ; word, the first cluster, a 32-bit size and
                                 ; one reserved word

; DSK_DE_SIZE, DSK_DE_STRIDE, DSK_ICO_SIZE, DSK_NENT and DSK_ICOIX_N are in
; kernel/dskwin.inc, with the `.lowbss` pair they size. They went there because
; the pair's ADDRESS became load-bearing (SPEC.md 2.1.2) - it has to sit at the
; bottom of the rung, against the FAT window - and a reservation is placed by
; the order its file is included, so it had to move to the front. The constants
; went with it rather than being typed twice; everything else about a listing
; is still here.

; --- BPB field offsets, valid inside dsk_bpb after staging (SPEC.md 19) ------
DSK_B_JMP    equ 0               ; BS_jmpBoot[0] (byte)
DSK_B_BPS    equ 11              ; BPB_BytsPerSec (word)
DSK_B_SPC    equ 13              ; BPB_SecPerClus (byte)
DSK_B_RSVD   equ 14              ; BPB_RsvdSecCnt (word)
DSK_B_NFATS  equ 16              ; BPB_NumFATs (byte)
DSK_B_ROOTN  equ 17              ; BPB_RootEntCnt (word)
DSK_B_TOT16  equ 19              ; BPB_TotSec16 (word)
DSK_B_MEDIA  equ 21              ; BPB_Media (byte)
DSK_B_FATSZ  equ 22              ; BPB_FATSz16 (word)
DSK_B_SPT    equ 24              ; BPB_SecPerTrk (word)
DSK_B_HEADS  equ 26              ; BPB_NumHeads (word)
; --- VOLUMES PAST 32MB (SPEC.md 18.7.5) -------------------------------------
; kern_big and kern_dos carry an LBA's high word; kern_small does not, and is
; byte for byte the kernel it was (SPEC.md 39.27.4's diet: nothing is spent
; there, and its disks ship no HDD.DRV to reach a big volume with anyway).
; Every site that differs is an %ifdef on this, or one of the two macros
; below - which read one dword on the build that has one and one word on the
; build that does not, so neither build pays for the other's shape.
%ifndef KERN_SMALL
  %define OS88_BIGVOL
  %define LBARES resd           ; an LBA variable: 32 bits...
  %ifndef KD_BUILD
   %ifndef KERN_EMU
    %define DSK_FCC             ; ...and one FAT16 volume's free count KEPT
   %endif                       ; (SPEC.md 18.4.10.1). kern_dos's writes are
  %endif                        ; its own layer's, so it carries none; and
%else                           ; kern_emu's rung had 96 bytes, this is 95
  %define LBARES resw           ; ...or the 16 it always was
%endif
%include "clu.inc"              ; OS88_FAT32 and the CLU_* macros
%macro DSK_RD1D 1               ; one sector into dsk_secbuf, its LBA the
  %ifdef OS88_BIGVOL            ; (d)word at %1
    mov bx, %1
    call dsk_rd1p_x
  %else
    mov ax, [%1]
    call dsk_rd1_x
  %endif
%endmacro
%macro DSK_C2LBA 0              ; AX = cluster -> AX = its first LBA (CF=1:
  %ifdef OS88_BIGVOL            ; out of range), and where there is a high word
    call dsk_c2lba_arm_x        ; it is ARMED for the very next transfer
  %else
    call dsk_clus2lba_x
  %endif
%endmacro
%macro DSK_WR1D 1               ; ...and out of it
  %ifidni %1, dskw_clba
    call dsk_wr1_clba           ; three sites name the data walk's cursor: its
                                ; load is diskw.inc's, once (kernel size pass 14)
  %elifdef OS88_BIGVOL
    mov bx, %1
    call dsk_wr1p_x
  %else
    mov ax, [%1]
    call dsk_wr1_x
  %endif
%endmacro

DSK_B_TOTHI  equ 28              ; NOT the sector's byte 28 (HiddSec's low
                                 ; byte, which nothing here reads): the staged
                                 ; copy's pad, where the staging puts BITS
                                 ; 16..23 OF TotSec32 when TotSec16 is 0, and
                                 ; 0 otherwise (SPEC.md 18.7.5). One byte
                                 ; names 8GB, four times FAT16's reach, so the
                                 ; bank grows by nothing
%ifdef OS88_FAT32
DSK_BPB_SZ   equ 40              ; ...and on kern_mega through FAT32's FSInfo
                                 ; word @48 (SPEC.md 19.12.2): TotSec32 @32,
                                 ; FATSz32 @36, ExtFlags @40, FSVer @42,
                                 ; RootClus @44 - STAGED. The bank keeps
                                 ; DSK_BPB_BANK, FAT12/16's 18: a FAT32 head
                                 ; is never banked (19.12.2)
DSK_B_TOT32  equ 32              ; BPB_TotSec32 (dword) - the RAW field; the
                                 ; fold above writes TOT16/TOTHI, never this
DSK_B_FSZ32  equ 36              ; BPB_FATSz32 (dword)
DSK_B_EXTF   equ 40              ; BPB_ExtFlags (word)
DSK_B_FSVER  equ 42              ; BPB_FSVer (word), must be 0
DSK_B_RCLUS  equ 44              ; BPB_RootClus (dword)
DSK_B_FSINF  equ 48              ; BPB_FSInfo (word)
%else
DSK_BPB_SZ   equ 18              ; bytes staged and banked per volume: the BPB
                                 ; from DSK_B_BPS through DSK_B_HEADS+1 (even,
                                 ; for rep movsw). DSK_B_JMP is asked of the
                                 ; sector itself, beside rule 1 (SPEC.md 18.9.2)
%endif
DSK_BPB_BANK equ 18              ; bytes a BANK row keeps (dsk_bpbv): FAT12/16's
%if DSK_BPB_BANK < DSK_B_HEADS + 2 - DSK_B_BPS || DSK_BPB_BANK > DSK_BPB_SZ
  %error "DSK_BPB_BANK no longer covers DSK_B_BPS..DSK_B_HEADS"
%endif
%if DSK_BPB_SZ < DSK_B_HEADS + 2 - DSK_B_BPS
  %error "DSK_BPB_SZ no longer covers DSK_B_BPS..DSK_B_HEADS"
%endif

; --- raw on-disk root directory entry field offsets (SPEC.md 19) -------------
DSK_R_NAME   equ 0               ; name[8] (space-padded)
DSK_R_EXT    equ 8               ; ext[3] (space-padded)
DSK_R_ATTR   equ 11              ; attribute byte
DSK_R_CZM    equ 12              ; THE COMPRESSION HINT (SPEC.md 20.14,
DSK_R_CZH    equ 13              ; docs/plans/O88-COMPRESSION-PLAN.md 15): a mark
DSK_R_CZL    equ 20              ; byte, then the UNPACKED size as a high byte
DSK_CZ_MARK  equ 0xA4            ; and a low word. **THE MARK CARRIES THE
                                 ; FORMAT**: 0xA4 + the LZ_* id, so 0xA4 is
                                 ; LZ4 and 0xA5 is LZB (SPEC.md 20.14.1) -
                                 ; BITS 3 AND 4 CLEAR, which NT, Linux vfat and
                                 ; macOS read as lower-case flags: 5Ah/5Bh
                                 ; listed every packed file in lower case
                                 ; there until kernel size pass 19 (F3). It
                                 ; had to when the two formats got different
                                 ; answers at the capacity decision, which
                                 ; happens BEFORE any data I/O; they get the
                                 ; same answer now (20.13.7), and what the
                                 ; format still buys is that Compress can
                                 ; refuse a file already stored LZB without
                                 ; reading it. THESE FOUR BYTES ARE FREE -
                                 ; dskw_commit clears all 32 and writes only
                                 ; name, attribute, the three stamps, cluster
                                 ; and size, and 19.1 already documents @20 as
                                 ; "FAT32-only per spec - ignored". The
                                 ; directory sector is read anyway, so knowing
                                 ; a file is compressed costs NO extra I/O at
                                 ; mount, per listing or per entry.
                                 ; **IT IS A CACHE**: a foreign tool may drop
                                 ; it, a missing hint reads as "not
                                 ; compressed", and trusting that would hand an
                                 ; application compressed bytes - so the read
                                 ; path checks the file's own 'CZ' header too
DSK_CZ_MAG   equ 0x5A43          ; 'CZ', as the word a `cmp` reads it back as
DSK_CZ_HDR   equ 8               ; magic, format, a reserved zero, and the
                                 ; unpacked size as a dword
DSK_R_CLUS   equ 26              ; FstClusLO (FstClusHI @20 is FAT32-only)
DSK_R_SIZE   equ 28              ; file size, dword

; --- the volume table (SPEC.md 18.7) -----------------------------------------
; A VOLUME IS A SMALL INDEX - 0 = A:, 1 = B:, 2 = C:, 3 = D: - and never an
; int 13h drive number. Everything that already turns a drive into a letter
; (`add al, 'A'` in files.inc), into a desktop zone (desk.inc) or into a
; window's FS_DRV keeps working untouched, which is the whole reason for the
; choice: putting 80h in [disk_drive] would have broken all three, silently.
;
; The int 13h drive number, or a driver's own volume handle, lives in the row.
; Rows 0 and 1 are the BIOS floppies and are never taken away; rows 2 and up
; are registered by a DRVC_DISK driver (osapi_vol_add) and dropped when it
; unloads.
;
; **The kernel knows nothing about partitions.** A driver-backed volume's LBAs
; are VOLUME-RELATIVE, exactly like a floppy's, and the driver adds its own
; 32-bit partition base - the one exception being the BIOS boot partition
; (SPEC.md 52.10.3), whose base is dsk_vbase's and is added in dsk_xfer. So
; the FAT layer never sees a partition. kern_small's LBAs are 16-bit, which
; caps a volume at 65,535 sectors (31.99MB), the DOS 3.3 partition limit these
; machines ran; kern_big's carry a high word (OS88_BIGVOL, SPEC.md 18.7.5).
%ifdef KERN_SMALL
DVOL_MAX     equ 4               ; FOUR ON kern_small, and it is a bound the
                                 ; machine cannot exceed rather than a trim
                                 ; that might pinch: SPEC.md 51.0 takes the
                                 ; loadable-driver mechanism out of that
                                 ; build, so a DVK_DRV row can never be
                                 ; created and every volume it will ever have
                                 ; is a BIOS floppy - of which SPEC.md 18.98
                                 ; says there are at most four, the ROM's own
                                 ; `cmp dl,4 / jae <invalid>`. So this is the
                                 ; same number as `int 11h` can report and not
                                 ; one fewer.
                                 ;
                                 ; It follows A3 and could not have preceded
                                 ; it: with drivers loadable, four partitions
                                 ; plus two floppies is six and this would
                                 ; have cost a machine sight of its own disk.
%else
DVOL_MAX     equ 8               ; the FLOPPIES the machine has, and one per
                                 ; PARTITION a disk driver can mount: four
                                 ; primaries is the whole of what a partition
                                 ; table holds (SPEC.md 52.2), and each is its
                                 ; own volume, its own drive letter and its
                                 ; own desktop icon.
                                 ;
                                 ; It was 6 - A:, B: and the four partitions -
                                 ; and SPEC.md 18.98's external pair would have
                                 ; eaten two of them, so a machine with four
                                 ; floppies could not reach all of a
                                 ; four-partition disk at once. 8 is 54 bytes
                                 ; of .text (this table, dsk_vbase and 18.8.1's
                                 ; three per-volume words) and 2 of .bss, and
                                 ; every one of them scales off this constant
                                 ; rather than being written out
%endif
%if DVOL_MAX > 8
  %error "assoc_go (assoc.inc) keeps one bit a volume in the byte [assoc_dead]"
%endif
; ...and the purge protocol's array has to be exactly as long as the volume
; table (SPEC.md 18.8.4), or mem_shed_one gives a claim away that a volume
; above the end still holds. It was written `!= 8` because DVOL_MAX was not
; yet defined where the check sat; moved BELOW the definition it can name the
; thing it is checking, which is what let it catch kern_small's 4 against
; memory.inc's 8 on the first assembly.
%if MEM_P_FATW_N < DVOL_MAX
  %error "MEM_P_FATW_N is SHORTER than DVOL_MAX (SPEC.md 18.8.4) - the purge \
protocol would name a shorter array than there are volumes, and a volume \
above the end would keep a claim mem_shed_one has already given away"
%endif
; ...and the other way round is FINE, which is what kern_small needs it to be.
; MEM_P_FATW_N is the purgeable RANK RANGE and it is mirrored in the SDK
; (apps/os88api.inc), where taskmgr reads it to label an owner word - so it is
; one number for both kernels, because a package is one binary that runs on
; both (SPEC.md 24). DVOL_MAX is how many volumes there ARE, and on kern_small
; that is four. dsk_fatwc is therefore sized from the RANGE and not from the
; count: eight words where four would do, and the eight bytes buy the
; guarantee that mem_shed_one cannot walk off the end of it.
DV_KIND      equ 0               ; db: 0 = BIOS int 13h, 1 = driver, 0xFF free
DV_UNIT      equ 1               ; db: the int 13h DL, or the driver's handle
DV_FLAGS     equ 2               ; db: bit 0 = show a desktop zone (SPEC 26)
                                 ;     bit 1 = DVF_525, a BIOS floppy whose
                                 ;     DRIVE takes 5.25" media (SPEC 26.4.1)
                                 ;     bit 2 = DVF_GUESS, the ROM would not
                                 ;     say, so the first mount decides bit 1
DVF_525      equ 2
DVF_GUESS    equ 4
DV_CLASS     equ 3               ; db: the DRVC_* whose published DSV_BLK owns
                                 ; this row's transport; 0 on a BIOS volume.
                                 ;
                                 ; It was DV_PAD - "every kind-1 row belongs
                                 ; to the ONE published DRVC_DISK driver, so
                                 ; nothing has to record WHICH driver a volume
                                 ; came from" - and that was true right up
                                 ; until a SECOND class could serve blocks
                                 ; (docs/plans/completed/NET-PLAN.md 2.1: a cable and a hard
                                 ; disk have to coexist on the machine this
                                 ; project is calibrated against, which has an
                                 ; ST-225 in it). It costs NOTHING: the byte
                                 ; was already here keeping the stride a power
                                 ; of two, so DV_SIZE is still 16 and a row is
                                 ; still reached with a shift
DV_SECS      equ 4               ; dw: sectors in the volume, 0 = unknown.
                                 ;     BPB rule 13's replacement reads it
                                 ; DV_SEG WAS HERE - a word naming the listing
                                 ; claim the row's driver donated, 0 meaning
                                 ; the `.lowbss` floor. SPEC.md 22.6 retired
                                 ; the donation, so every volume lists into
                                 ; the floor and there is nothing per-row to
                                 ; record. DV_SIZE does NOT shrink with it:
                                 ; 16 is what makes a row a shift rather than
                                 ; a multiply, so what the word bought is two
                                 ; SPARE bytes at 14..15 for whoever needs one
DV_LBL       equ 6               ; db[8]: the desktop label, NUL-terminated
                                 ;     and INLINE - a desktop label is six
                                 ;     glyphs (the 48px zone), and inline
                                 ;     means `lea si, [bx+DV_LBL]` is already
                                 ;     the DS pointer font_str wants, with no
                                 ;     staging buffer behind it
DV_BUNIT     equ 14              ; db: a row a DRIVER TOOK from the BIOS
                                 ;     (osapi_vol_add's take, 52.1.1): the
                                 ;     int 13h drive it is given back to, 0
                                 ;     on every other row. One of the two
                                 ;     spare bytes DV_SEG's retirement left
DV_SIZE      equ 16

DVK_BIOS     equ 0
DVK_DRV      equ 1
DVK_FILE     equ 2               ; a REDIRECTED volume (SPEC.md 62.9): its
                                 ; contents come from a DRVC_FILE driver
                                 ; answering questions about FILES, and it has
                                 ; no sectors at all - no BPB, no FAT, no
                                 ; directory to walk. dsk_xfer REFUSES one
                                 ; rather than falling back, because a caller
                                 ; that reaches it is a bug
DVK_FREE     equ 0xFF
; [dsk_vkind] - the mounted volume's transport - is READ only by a driver's
; volume (OS88_DRIVERS: dsk_xfer's cache gate) and a redirected one
; (OS88_REDIR: every DVK_FILE test). A build with neither - kern_small - had
; the byte and its two stores at the mount and nothing that ever looked at
; them (size pass vsp1: -6 kern_small `.cold`, -1 `.bss`); assembling the
; cell only where a reader is means a new reader that forgets the gate fails
; the build rather than reading a byte nobody wrote
%ifdef OS88_DRIVERS
  %define DSK_VKIND 1
%endif
%ifdef OS88_REDIR
  %define DSK_VKIND 1
%endif
%ifdef OS88_IMG
; --- a MOUNTED IMAGE (SPEC.md 18.101) ----------------------------------------
; A DVK_DRV row of this PSEUDO-class: like DRVC_OVL (0x40) it lies outside
; 1..DRVC_MAX, so it is never published, drv_cls_idx refuses it by range, and
; dsk_vol_drop_drv's class match cannot sweep it up with a real driver's
; volumes (driver.inc asserts the range). dsk_xfer's .drv arm tests for it
; before anything else and re-issues the transfer on the HOST volume.
DRVC_IMG     equ 0x41
; The image's claim, named by the row's IMG_DVSEG. Its first FIVE bytes are
; the host's disk_drive, disk_spt and disk_heads IN THAT ORDER, because
; dsk_img_swap trades them with those three cells in one loop.
IMG_FLG      equ 5               ; db: IMGF_*
IMGF_RO      equ 1               ;   writes are refused with int 13h's 03h:
                                 ;   the byte is ANDed with [dsk_op], and bit
                                 ;   0 is set in 03h (write), clear in 02h
IMG_END      equ 6               ; dw: the offset of the sentinel run
IMG_TAB      equ 8               ; the runs: { dw first image sector,
IMG_REC      equ 6               ;   dd its host-relative LBA MINUS that
                                 ;   sector }, ascending - BIASED, so the
                                 ; host LBA is the image LBA plus the dword -
                                 ; and a sentinel whose first word is the
                                 ; image's sector count
IMG_DVSEG    equ DV_LBL + 6      ; ...and the claim's SEGMENT lives in the
                                 ; ROW, in the last two bytes of its label: a
                                 ; desktop label is six glyphs at most (the
                                 ; 48px zone) and an image's is cut to FIVE, so
                                 ; its NUL is at or before DV_LBL+5 and these
                                 ; two are never read as text. That is what
                                 ; saves a per-volume table and its lookup.
%if IMG_DVSEG + 2 > DV_BUNIT
  %error "IMG_DVSEG must stay inside DV_LBL, clear of DV_BUNIT (SPEC.md 18.101)"
%endif
; ...and its TOP, which DISKOPS.DRV writes at the mount: the file's name and
; folder (the unmount that starts from the volume, 18.101.5) and its first
; cluster on the host - which dskw_imgro reads as well, because the cluster is
; what makes the file READ-ONLY while it is a drive (18.101.3). Nothing about
; the mount is written to the file's own entry any more
IMG_KB       equ 1
IMG_M_NAME   equ IMG_KB*1024 - 17  ; 13 bytes: the file's 8.3 name on its host
IMG_M_DIR    equ IMG_KB*1024 - 4   ; dw: the folder that holds it (0 = root)
IMG_M_CLUS   equ IMG_KB*1024 - 2   ; dw: the file's first cluster on its host
%endif
%if DVK_DRV != 1 || DVK_FILE != 2 || DVK_BIOS != 0
  %error "dsk_vol_del and dsk_vol_drop_drv_x test the two DRIVER kinds as one range, DVK_DRV..DVK_FILE = 1..2, below which BIOS (0) wraps"
%endif

; How much of a package a HEADER PEEK has to bring back (SPEC.md 62.9.2.2).
; It is not a sector and must not become one: it is every byte the harvest
; below reads out of the buffer - the SPEC.md 20.2 header at 0..31, the
; embedded icon at 32..95 and the document glyph at LD_H_GLYPH..+15 - rounded
; to the 128 that covers the last of them. The FAT arm still reads a whole
; sector, because that is what int 13h moves; the redirected arm asks for
; exactly this and refuses a short answer.
DSK_PEEK     equ 128             ; ...and loader.inc ASSERTS it against
                                 ; LD_H_GLYPH, because disk.inc is included
                                 ; first and cannot name it here

; --- and what a PACKAGE is told about a volume (SPEC.md 18.7.2) -------------
; Deliberately NOT the DVK_* values: those are the transport and are kernel
; internals, and a package asking OSAPI_VOL_KIND is nearly always asking about
; the MEDIUM. Two separate answers in one call, so neither has to be inferred
; from the other - which is the mistake this section was written to end.
VK_REMOVABLE equ 0               ; AL: a floppy
VK_FIXED     equ 1               ; AL: a hard disk, however it is reached
VT_BIOS      equ 0               ; AH: int 13h
VT_DRIVER    equ 1               ; AH: a DRVC_DISK driver (SPEC.md 52)
VT_FILE      equ 2               ; AH: a DRVC_FILE driver ANSWERING QUESTIONS
                                 ; ABOUT FILES (SPEC.md 62.9) - so there are no
                                 ; sectors behind it and OSAPI_FILE_* is the
                                 ; only way in. A package that does not know
                                 ; this value reads "not 0 and not 1", which is
                                 ; already the right conclusion for every
                                 ; question it could be asking

%ifndef KD_BUILD
  %define DSK_RAHINT            ; the read-ahead's FILL HINT (dsk_rah_fill,
%endif                          ; disk_mount_x step 1, ld_run_body_x): not
                                ; kern_dos, whose image has no room. kern_mega
                                ; too since its landing is DSK_BNC_SECS (18):
                                ; a run into a store above 1MB is dsk_xfer's
                                ; own bounce through it (SPEC.md 18.95.13)

; .text and not .bss for the reason every other boot-reachable table is: -f bin
; zeroes nothing, and the first disk_mount runs before anything could.
dsk_vtab:
    db DVK_BIOS, 0, 0, 0         ; volume 0 = A:
    dw 0, 0
    db 0, 0, 0, 0, 0, 0, 0, 0   ; named by the kernel (SPEC.md 26.4)
    db DVK_BIOS, 1, 0, 0         ; volume 1 = B:
    dw 0, 0
    db 0, 0, 0, 0, 0, 0, 0, 0   ; ...as every other volume already was
    times DVOL_MAX - 2 db DVK_FREE, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0

; --- the BOOT VOLUME's partition base (SPEC.md 52.10.3) ----------------------
; A SIDE TABLE, for inst_fdrv's reason (SPEC.md 19.2.1): DV_SIZE is 16 and the
; row is full - DV_LBL runs to the last byte of it - and index*DV_SIZE with a
; power-of-two stride is what makes a row cheap to reach everywhere else.
;
; It is non-zero for exactly ONE row and usually for none: the volume the
; machine booted from when that was a hard-disk partition. Every driver-backed
; volume adds its own base inside the driver (SPEC.md 18.7), and a floppy has
; none - so a machine that boots from a floppy carries 24 zero bytes and runs
; the arithmetic below on a base of 0, which is the identical transfer it made
; before this existed.
;
; .text with real initialisers, like dsk_vtab above it and for the same
; reason: -f bin zeroes nothing and the first disk_mount runs before any init
; routine of ours could.
dsk_vbase:   times DVOL_MAX dd 0

; Which volume the system files are on - what drv_mounted mounts (SPEC.md
; 51.5.1) and what the desktop calls the system disk. 0 = A:, which is every
; floppy machine and was hardcoded as `xor dl, dl` until an installed hard
; disk could be the answer instead.
dsk_bootvol: db 0

; The boot drive's own geometry, probed once (SPEC.md 52.10.3). Zero on a
; floppy machine and unread there. disk_mount needs it for the ONE read that
; cannot get a geometry from the BPB - the read that fetches the BPB - and
; there is nowhere else to get it: the volume table carries a unit and a base,
; and the drive's shape belongs to the drive.
dsk_bootspt: dw 0
dsk_boothds: dw 0

; --- module data (initialized: lives in .text, not .bss) ---------------------
; 0040:003F's motor bit per int 13h drive (SPEC.md 18.9.1). A table because
; dsk_here_ok preserves every register and `shl al, cl` would spend CX.
dsk_mbit:    db 1, 2, 4, 8
%ifdef OS88_BIGVOL              ; kern_big and kern_dos: the builds with a
dsk_fcgoal:  dw 0xFFFF           ; hard disk behind them. dsk_free_clus_x may
                                 ; STOP once it has counted MORE (SPEC.md
                                 ; 22.5.2.1) - 0FFFFh, the value it always
                                 ; rests at, is "count them all". Only
                                 ; fcp_room lowers it, round one dskw_dfree,
%endif                           ; and puts it back

disk_drive:  db 1                ; current VOLUME (0 = A:, 1 = B:), init B:
disk_spt:    dw 9                ; sectors per track  } fallback geometry,
disk_heads:  dw 2                ; heads              } replaced at mount
dsk_cylrun:  db 0                ; may a transfer run cross a HEAD on this
                                 ; machine? (SPEC.md 18.93.1) Set at mount from
                                 ; the boot sector's canary; 0 until then, so
                                 ; the cautious answer is the one in force
                                 ; before anybody has asked
%ifdef DSK_HCYLPROBE
dsk_hcyl:    db 0                ; ...and on the BOOT disk's ROM, 1 when
                                 ; dsk_hcyl_probe saw one int 13h carry a run
                                 ; across a head and bring back the bytes two
                                 ; calls did (SPEC.md 18.91.5). The boot
                                 ; partition is the only fixed disk dsk_xfer
                                 ; reaches - every other is HDD.DRV's - so one
                                 ; byte is the whole state
%endif
disk_nfiles: dw 0                ; file count, valid after a good mount

; The diskette parameter table (SPEC.md 18.92) - int 1Eh's, ours from
; dsk_dpt_init onward. In .text because the BIOS reads it on EVERY floppy
; operation and dsk_xfer writes byte 4 before every transfer; the values here
; are the fallback for a machine whose vector is null, and are the IBM 5.25"
; ones with the ONE byte this exists for already right.
dsk_dpt:
    db 0xDF                      ; +0  step rate / head unload
    db 0x02                      ; +1  head load, DMA
    db 0x25                      ; +2  motor-off delay, ticks
    db 0x02                      ; +3  bytes/sector code: 2 = 512
    db 9                         ; +4  EOT - THE one dsk_xfer rewrites
    db 0x2A                      ; +5  gap length, read/write
    db 0xFF                      ; +6  DTL
    db 0x50                      ; +7  gap length, format
    db 0xF6                      ; +8  format fill byte
    db 0x0F                      ; +9  head settle, ms
    db 0x08                      ; +10 motor start, 1/8 s
DPT_LEN equ 11

fdd_unit:    db 1                ; WHICH unit dsk_fdd_probe is asking about
                                 ; (SPEC.md 18.98). It was unit 1 by
                                 ; construction, in four places.
                                 ;
                                 ; HERE and not beside the probe's own
                                 ; constants, which are .boot2: the overlay is
                                 ; overwritten by the first mount, so a byte
                                 ; there is FAT data by the time anything can
                                 ; read it back - measured, it read 1 after a
                                 ; boot that had probed unit 3. The probe does
                                 ; not care (it runs before that mount) and a
                                 ; test does, which is the same argument that
                                 ; puts the fdd_dbg_* block below in .text.

; --- the floppy-presence probe's published state (SPEC.md 18.97/57.5) --------
; The int 11h equipment word is a CLAIM - on a 5150 it is the SW1 DIP switches
; read back through the 8255 - and this is what the FDC answered when the
; kernel asked it instead.
;
; UNCONDITIONAL, and not behind DISKCNT like the block below it: the whole
; value of this one is that no emulator here can be trusted about what a 765
; reports for a drive that is not there (SPEC.md 18.92 is the same lesson
; about int 1Eh, docs/FIELD-NOTES.md 5 is what it cost), so the raw status
; bytes have to be in the build the field machine is actually sent. It is also
; the one block that costs bytes rather than pointing at state the kernel
; already keeps - SPEC.md 57.3 rule 6's exception, and it exists because
; before this the kernel never asked the question at all.
;
; In .text with real initialisers, like dsk_vtab and dsk_dpt above it and for
; their reason: -f bin zeroes nothing, and a reader may well find this block on
; a machine where the probe never ran.
FDD_S_OFF    equ 0               ; never ran: one drive claimed, or FDDPROBE=0
FDD_S_TRK0   equ 1               ; ST3 said TRACK 0 with the motor off - the
                                 ; drive is there and nothing further ran
FDD_S_SEEKOK equ 2               ; ...said it after the recalibrate: the drive
                                 ; is there and was parked off track 0
FDD_S_NOTRK0 equ 3               ; the recalibrate ran and TRK0 never came up.
                                 ; THE absent drive, and the one verdict in
                                 ; this list that removes anything
FDD_S_SEEKST0 equ 5              ; ST3 never showed TRK0 and ST0 DID NOT PROVE
                                 ; ABSENCE - so the drive is kept and its TRK0
                                 ; line is not reaching ST3 (SPEC.md
                                 ; 18.97.3/18.97.4). The Packard Bell Victory
                                 ; 286's 1.2MB drive B, measured: ST3 = 21
                                 ; twice, ST0 = 21, against the 5150's absent
                                 ; drive answering ST3 = 21 twice and ST0 = 71.
                                 ; A KEEP-ONLY signal, and it is now everything
                                 ; that is not 71's exact shape rather than 21's:
                                 ; EC clear proves presence, EC set proves
                                 ; nothing (the 4865 is present and sets it -
                                 ; docs/FIELD-NOTES.md 19), and a sense that
                                 ; answered nothing proves less than either
FDD_S_NORDY  equ 4               ; the controller never took a byte, or never
                                 ; offered one - a refusal, and it KEEPS the
                                 ; drive like every other thing that goes wrong
; ...and it is ONE ROW PER UNIT, because SPEC.md 18.98 made the probe run up
; to three times. It was one set of bytes, written by every run, so on a
; machine claiming three or four drives the block described the LAST unit
; asked and said nothing at all about the others - and that is precisely the
; configuration this diagnostic exists for, an internal drive plus a 4865 on
; the 37-pin connector. Ten bytes of .text.
FDU_ST3      equ 0               ; SENSE DRIVE STATUS, motor off. bit 4 = TRACK
                                 ; 0, and bit 3 = two-side, which the field 5150
                                 ; also reads CLEAR on the drive it does not
                                 ; have (ST3 = 21)
FDU_ST3B     equ 1               ; ...and again after the recalibrate. THIS is
                                 ; what decides: the same physical line, asked
                                 ; once the head has been told to go and find it
FDU_ST0      equ 2               ; a drained SENSE INTERRUPT STATUS ST0, taken
                                 ; to leave the controller clean. DIAGNOSTIC
                                 ; ONLY - nothing branches on it (18.97.1)
FDU_STEP     equ 3               ; where it stopped - THE byte that carries, for
                                 ; the reason clk_dbg_step is (SPEC.md 37.92):
                                 ; the verdict alone cannot tell "proved
                                 ; present" from "failed to prove absent"
FDU_VRD      equ 4               ; 0 = absent (retired, or never given a row);
                                 ; 1 = kept
FDU_SIZE     equ 5

fdd_dbg_blk:
    dw DBG_TAG_FDD               ; 'FD' - the magic, and the block's own first
    dw fdd_dbg_span              ; word, so a reader can check where it landed

fdd_dbg_span:
fdd_dbg_eqp:  db 0               ; drives int 11h claimed, after the clamp
fdd_dbg_ran:  db 0               ; a BITMAP: bit n = the probe ran on unit n.
                                 ; It was a flag, and a flag cannot answer for
                                 ; three units - nor can `step != FDD_S_OFF`,
                                 ; which is the same fact only while every exit
                                 ; writes step, i.e. only until somebody adds
                                 ; one that does not
fdd_dbg_u:                       ; three FDU_SIZE rows: unit 1, unit 2, unit 3.
                                 ; Unit 0 is where the kernel came from and is
                                 ; never a question, so it has no row
    db 0xFF, 0xFF, 0xFF, FDD_S_OFF, 1
    db 0xFF, 0xFF, 0xFF, FDD_S_OFF, 1
    db 0xFF, 0xFF, 0xFF, FDD_S_OFF, 1
FDD_DBG_SPAN equ ($ - fdd_dbg_span)
%if FDD_DBG_SPAN != 2 + 3*FDU_SIZE
  %error "disk: SPEC.md 57.5 block - the published span is not 17 bytes"
%endif

%ifdef DISK_COUNTERS
; The measurement instruments of docs/plans/completed/DISK-PERF-PLAN.md 2, compiled in only by
; `make DISKCNT=1` and never shipped. Read over QMP with `xp /3xh <linear>`;
; derive the offset from `nasm -l` after EVERY rebuild, because anything added
; to an include before this one moves it. They are never reset: take a reading,
; do the thing, take another, subtract.
;
; They are also PUBLISHED, at the fixed offset 0060:000E, so a test package can
; read them without an API slot (SPEC.md 18.94). That is what makes them an
; answer to PERFORMANCE.md Part 9 Set 14 rather than a debugging aid: the BIOS
; reads a whole 9-sector track in 1.92 revolutions and dsk_xfer takes 1.34 a
; SECTOR, so the question is whether the run splitter is issuing 4 calls for a
; 32-sector run or 32, and dsk_dbg_i13 against dsk_dbg_sec says which.
dsk_dbg_blk:
dsk_dbg_mag: dw 0x4444           ; +0  'DD' - a package checks this before it
                                 ;     trusts an offset it read out of a word
dsk_dbg_mnt: dw 0                ; +2  disk_mount calls - mechanism A's meter
dsk_dbg_sec: dw 0                ; +4  sectors transferred - the work asked for
dsk_dbg_i13: dw 0                ; +6  int 13h DATA calls (02h/03h, retries
                                 ;     included; not the 00h resets) -
                                 ;     mechanism C's meter. Phase 1 must drive
                                 ;     this DOWN while dsk_dbg_sec stays put;
                                 ;     if both move, the splitter is dropping
                                 ;     work. sec/i13 is SECTORS PER CALL, which
                                 ;     is the whole question
dsk_dbg_max: dw 0                ; +8  the largest AL ever passed to one call:
                                 ;     a mean can hide a splitter that manages
                                 ;     one long run and then gives up
dsk_dbg_rst: dw 0                ; +10 controller resets (the 00h after a
                                 ;     failure). A read that is quietly
                                 ;     retrying is a read that looks slow for
                                 ;     a reason no timing row can show
dsk_dbg_ent: dw dsk_dbg_raw      ; +12 near offset of the FAR entry below
dsk_dbg_tn:  dw 0                ; +14 how many trace slots are filled; a
                                 ;     reader ZEROES this to start a trace
dsk_dbg_tp:  dw dsk_dbg_trc      ; +16 ...and where they are - an offset in
                                 ;     LOW_SEG, not in this segment
dsk_dbg_tsg: dw LOW_SEG          ; +18 ...and WHICH segment, because the ring
                                 ;     is the one part of this block that is
                                 ;     not here (SPEC.md 18.94.4)

DSK_DBG_TRC equ 400              ; (lba, run|drive|op) pairs. 40 covered the
                                 ; 16KB read this was written for - 34 calls -
                                 ; and a whole INSTALL is 154, so it is 400
                                 ; now: the trace is what an offline cache
                                 ; simulation is run against (§18.94.3), and a
                                 ; trace that stops halfway answers the wrong
                                 ; question. It stops rather than wrapping,
                                 ; because a wrapped trace is
                                 ; indistinguishable from a short one and this
                                 ; exists to be READ. 1,600 bytes, and only in
                                 ; the DISKCNT build
; ...and the ring itself lives in LOW_SEG, not here. It is 1,600 bytes of
; ZEROS, and in .text they were 1,600 bytes of the kernel's own 64KB segment
; AND of the image the boot sector loads - for a buffer that no shipped kernel
; has at all. .text+.bss was 65,632 of KERN_CODE_MAX with it, which is a
; DISKCNT build that would not assemble while the shipped one had 1,572 bytes
; spare: the guard cannot say that the overflowing bytes are an instrument's,
; it sees one number (SPEC.md 18.94.4). Reached through SS, which is LOW_SEG.
section .lowbss
dsk_dbg_trc: resw DSK_DBG_TRC*2
section .text

; WHERE THE SECTORS WENT, which dsk_dbg_sec's total cannot say. The progress
; widget (SPEC.md 12.8) reports the DATA PHASE of one file operation and
; nothing else - deliberately, because that is the only part whose size is
; known when it starts - so a user watching it sees a bar that stalls for
; whole seconds with no account of what the machine is doing in between.
; These six are that account.
;
; They need NO CALLER TAGGING, which is what makes them cheap enough to be
; worth having: the mounted volume's own layout says which REGION a sector is
; in, and [fpg_total] says whether the bar was counting it. So dsk_dbg_pdat is
; exactly what the widget shows and the other five are exactly what it does
; not, with no second opinion about the boundary.
;
; NOT in the published block above, deliberately. That one's offsets are an
; ABI - tests/sysbench reads it by offset - so this goes after it and is
; reached by NAME through tools/os88sym.py instead.
dsk_dbg_ph:
dsk_dbg_pbpb: dw 0               ; +0  below the FAT: the boot sector / BPB
dsk_dbg_pfr:  dw 0               ; +2  FAT region, read (the window)
dsk_dbg_pfw:  dw 0               ; +4  ...and written - a flush is BOTH copies
dsk_dbg_prt:  dw 0               ; +6  the root directory
dsk_dbg_pdat: dw 0               ; +8  data area, widget ARMED: the payload
dsk_dbg_pmet: dw 0               ; +10 data area, widget NOT armed - a
                                 ;     subdirectory walk, or an icon harvest

; ...and the same six as int 13h CALLS rather than sectors, which is the
; currency closer to TIME. A sector inside a run costs about what the media
; can stream; a call costs a seek and a rotation whatever it carries, and the
; 5150 measured a whole 9-sector track in ONE call at 384 ms against 10.02
; revolutions for the same nine sectors in nine (PERFORMANCE.md Set 14). So
; sectors-per-call PER PHASE is the thing to look at: the payload coalesces
; into runs and the overhead phases are scattered single sectors, which is
; exactly why a bar that is 76% of the SECTORS is nothing like 76% of the
; wait.
dsk_dbg_phc:  times 6 dw 0

; --- WHAT the transfer that failed actually was (SPEC.md 18.99.10) ----------
; docs/FIELD-NOTES.md 32 is reported off a machine with no debugger, by
; PHOTOGRAPH, and the one surface a cloner failure is guaranteed to put on the
; glass is its toast (SPEC.md 59.5). fm_clotab indexes its strings by CERR_*,
; so on this build CERR_IO's entry points HERE and the toast carries the
; failing int 13h instead of the words 'Disk error':
;
;     S80 14/1/07 W0 n09 01FE
;
; status, cylinder/head/sector AS ISSUED, direction and unit, the sectors the
; call carried, and the BIOS's own motor byte (0040:003F) and motor-off count
; (0040:0040) - every field hex. A TEMPLATE poked in place rather than a
; formatter, and each sub-label IS its field's offset, so nobody counts the
; characters of a quoted string. It starts as DASHES: a CERR_IO with no failed
; int 13h behind it (a file error, a driver volume) says so instead of
; repeating an old transfer.
TOASTRUN dsk_flstr
             db 'S'
dsk_fl_st:   db '-- '
dsk_fl_cyl:  db '--/'
dsk_fl_hd:   db '-/'
dsk_fl_sec:  db '-- '
dsk_fl_op:   db '-'
dsk_fl_un:   db '- n'
dsk_fl_run:  db '-- '
dsk_fl_mot:  db '--'
dsk_fl_cnt:  db '--'
dsk_fl_end:  db 0
TOASTEND
section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own. DS is still KERNEL_SEG,
                                ; so the DATA stays in .text at every toggle


; -----------------------------------------------------------------------------
; dsk_dbg_class - attribute [dsk_run] sectors at LBA DI to a phase (internal)
; in:  DI = the volume-relative LBA, [dsk_run] = sectors, [dsk_op], [fpg_total]
; out: nothing - every register AND the flags preserved
;
; Called from inside dsk_xfer's run loop, where the flags are live and AX is
; about to be popped back into: it is a measurement and must be invisible.
; -----------------------------------------------------------------------------
dsk_dbg_class:
    pushf
    push ax
    push bx
    push dx
    mov dx, [dsk_run]
    mov ax, di
    xor bx, bx                  ; +0: below the FAT
    cmp ax, [dsk_fatlba]
    jb .add
    cmp ax, [dsk_rootlba]
    jb .fat
    cmp ax, [dsk_datalba]
    jb .root
    mov bx, 8                   ; the data area, and the widget decides which
    cmp word [fpg_total], 0     ; half of the answer this sector is - the
                                ; SCALE and not [fpg_on], which since SPEC.md
                                ; 12.8.3 says the icon is up rather than that
                                ; the bar is counting this sector
    jne .add
    mov bx, 10
    jmp short .add
.fat:
    mov bx, 2
    cmp byte [dsk_op], 0x03
    jne .add
    mov bx, 4
    jmp short .add
.root:
    mov bx, 6
.add:
    add [bx+dsk_dbg_ph], dx
    inc word [bx+dsk_dbg_phc]   ; ...and this run is ONE int 13h call
    pop dx
    pop bx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; dsk_flrec - bank the failing transfer into dsk_flstr (SPEC.md 18.99.10)
; in:  AH = the BIOS status, CH/CL/DH/DL as the int 13h was issued,
;      [dsk_run] = the sectors it carried, [dsk_op] = 02h/03h
; out: nothing - every register AND the flags preserved
;
; Called on EVERY failed attempt, so what the toast shows is the LAST one -
; after SPEC.md 18.91's fallback that is normally a single sector, and n01
; beside a sector number is the one that would not go.
; -----------------------------------------------------------------------------
dsk_flrec:
    pushf
    push ax
    push bx
    push es
    mov bx, dsk_fl_st
    call dsk_flhex              ; AH = the status
    mov al, ch                  ; the cylinder's low 8 - a floppy has no high
    mov bx, dsk_fl_cyl          ; bits
    call dsk_flhex2
    mov al, dh
    mov bx, dsk_fl_hd
    call dsk_flnib
    mov al, cl
    and al, 0x3F                ; the sector, without a cylinder's 9:8
    mov bx, dsk_fl_sec
    call dsk_flhex2
    mov al, 'R'
    cmp byte [dsk_op], 0x03
    jne .op
    mov al, 'W'
.op:
    mov [dsk_fl_op], al
    mov al, dl                  ; 80h prints as 0: the motor byte beside it
    mov bx, dsk_fl_un           ; says whether a floppy was in this at all
    call dsk_flnib
    mov al, [dsk_run]
    mov bx, dsk_fl_run
    call dsk_flhex2
    mov ax, 0x0040              ; ...and the BIOS's own motor state, which is
    mov es, ax                  ; what the spin-up question is about
    mov al, [es:0x003F]
    mov bx, dsk_fl_mot
    call dsk_flhex2
    mov al, [es:0x0040]
    mov bx, dsk_fl_cnt
    call dsk_flhex2
    pop es
    pop bx
    pop ax
    popf
    ret

; two hex digits of AH / of AL at [BX]; and one of AL's low nibble. AX and
; BX preserved by all three
dsk_flhex:
    mov al, ah
dsk_flhex2:
    push ax
    push cx
    mov cl, 4
    shr al, cl
    call dsk_flnib
    pop cx
    pop ax
    inc bx
    call dsk_flnib
    dec bx
    ret
dsk_flnib:
    push ax
    and al, 0x0F
    add al, '0'
    cmp al, '9'
    jbe .put
    add al, 7                   ; 'A'..'F'
.put:
    mov [bx], al
    pop ax
    ret
section .text                   ; ...but NOT this one. dsk_dbg_raw is a FAR
                                ; ENTRY a package calls, and SPEC.md 18.94
                                ; publishes its NEAR OFFSET at dsk_dbg_ent
                                ; +12 with KERNEL_SEG implied - so it has to
                                ; stay in the segment that contract names
                                ; (SPEC.md 2.6 rule 3, from the other side:
                                ; the pointer is read by a HOST tool and a
                                ; test package, neither of which can be
                                ; taught a second segment by a thunk)


; -----------------------------------------------------------------------------
; dsk_dbg_raw - one raw int 13h, from the KERNEL, with sch_lock held
; FAR entry: far-call KERNEL_SEG:[dsk_dbg_blk+12]
; in:  AL = sectors, CH = cylinder, CL = sector, DH = head, DL = drive,
;      ES:BX = the buffer. AH is supplied here.
; out: AH = the BIOS status, AL = sectors moved, CF as int 13h left it
; clobbers: AX, CF (DS, SI and everything else preserved)
;
; This exists because tests/sysbench called int 13h ITSELF and hard froze the
; 5150 (docs/FIELD-NOTES.md 10). A package cannot make that call safe: a BIOS
; runs its disk handler and its IRQ6 nesting on whichever 384-byte task stack
; is current (SPEC.md 8), on top of the harness's own frames, and every other
; int 13h in this system holds sch_lock across the call so nothing switches
; underneath one. From here it is exactly as safe as dsk_xfer's own transfer,
; because it is the same two lines around the same instruction.
;
; It deliberately does NOT count itself: the counters above measure os8088's
; transfer path, and a row that prices the BIOS must not move them.
; -----------------------------------------------------------------------------
dsk_dbg_raw:
    push ds
    push si
    KSEGR si                    ; (far-called at KERNEL_SEG: CS is the kernel's)
    mov ds, si
    inc byte [sch_lock]         ; pause task switching, exactly as dsk_xfer
    mov ah, 0x02                ; does - the tick still runs, the motor needs
    int 0x13                    ; it
    dec byte [sch_lock]
    pop si
    pop ds
    retf
%endif
section .text                   ; DATA, so back to the kernel segment
%ifdef DSK_PMHD
DSK_PMRUN     equ 8             ; sectors a call on the card's disk, IRQ0
                                ; masked: ~12-13 ms on 5150 #1, just under
                                ; Video Battle's 13.7 ms hook period
                                ; (18.91.7). 4 and 6 read 97 and 111 KB/s
                                ; and still dropped sound in heavy clips
dsk_pmhd:     db 0xFF           ; the first int 13h unit a PicoMEM 2 serves,
                                ; FFh none (drv_sniff; SPEC.md 18.91.7)
%endif
                                ; (SPEC.md 2.6 rule 1)


; -----------------------------------------------------------------------------
; THE BATCH BRACKET (SPEC.md 18.9.3)
;
; §18.9.2 lets a FIXED disk skip re-reading its boot sector, because an ST-225
; cannot be swapped between two writes. A floppy can, and no predicate the
; kernel can evaluate answers it: §18.9.1's motor timeout is physical proof
; for one quiet switch and nothing more - copying A to B the spindle stops
; between files, so a motor-gated batch would revalidate on nearly every
; switch and buy almost nothing.
;
; So the assertion is the CALLER'S: "I am in the middle of a batched operation
; with the user interface frozen, so the disk is the same disk."
;
; **AND ANY UNLOCKING OF THE USER INTERFACE ENDS IT.** That is the whole
; safety argument and it is one instruction: `gfx_unlock` zeroes the counter.
; The bracket is therefore not something a caller can leave open - not by
; forgetting `dsk_batch_end`, not by returning early, not by failing - because
; every path out of a locked run of kernel code goes through the unlock that
; put the cursor back. What the user CAN do between two of our reads is bounded
; by what they can do while their machine is frozen, which is nothing.
;
; The installer is the shape this was specified against: it stops to ask for a
; disk change, and that ask unlocks the interface and so ends the batch - the
; click that answers begins another. When the apps disk is found instead of
; asked for, both stages run under the same lock and so under the same batch.
;
; **`dsk_bpbok` carries 2 for "banked inside a batch".** A floppy's evidence
; expires with the batch that took it, a fixed disk's does not, and the
; distinction has to be in the bank rather than in the reader - so the
; outermost begin clears every 2 and leaves every 1. No new array, and no
; second opinion about which volumes are removable.
; -----------------------------------------------------------------------------
dsk_batch: db 0                  ; nesting depth, 0 = no batch. In .text with a
section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own. DS is still KERNEL_SEG,
                                ; so the DATA stays in .text at every toggle

                                 ; real initialiser: -f bin zeroes nothing and
                                 ; gfx_unlock writes it before any mount reads

dsk_batch_begin_x:
    push ax
    mov al, [dsk_batch]         ; read ONCE: flopzap keeps every register
    test al, al
    jnz .nest                   ; nested: the outer batch's banks stand
    call dsk_bpb_flopzap        ; a NEW batch is a new assertion, and the last
                                ; one's evidence expired when the UI unlocked
.nest:
    inc al                      ; saturate rather than wrap into 0, which would
    jz .out                     ; read as "no batch" and be the safe answer for
    mov [dsk_batch], al         ; the wrong reason: 0xFF + 1 is the one value
.out:                           ; that sets ZF, and it is not stored (-3)
    pop ax
    ret

dsk_batch_end_x:
    cmp byte [dsk_batch], 0
    je .out                     ; gfx_unlock may have ended it already, which
    dec byte [dsk_batch]        ; is not an error and is the common case
.out:
    retf

; dsk_bpb_flopzap - forget every bank that was taken inside a batch
; preserves every register and the flags
dsk_bpb_flopzap:
    pushf
    push ax
    mov al, 2                   ; a batch-scoped bank is a 2...
    jmp short dsk_bpb_zap

; -----------------------------------------------------------------------------
; dsk_bpb_bank_zap - forget every banked BPB (SPEC.md 18.9.2)
; out: nothing; every register preserved
;
; Called wherever the volume TABLE changes and wherever the disk answers an
; error. A banked head is a claim that a specific volume still has a specific
; boot sector, and both of those events break it: a partition can be formatted
; under us between an unmount and a mount, and an I/O error is exactly the
; shape "this is not the disk you think it is" arrives in.
;
; ONE LOOP FOR BOTH (size pass 10, -15): a row is 0, 1 or 2 and nothing
; else (dsk_bpb_bank's one store is [dsk_vflop] + 1, and [dsk_vflop] is 0 or
; 1), so "zero every row at or above AL" is the flop zap at AL = 2 and the
; whole bank at AL = 1. kern_big's image on a floppy banks a 3 (vflop 2,
; SPEC.md 18.101.7), which the flop zap takes with the 2s. The bank zap was a
; `rep stosb`, which wanted ES and DF banked around it; the compare touches
; neither.
; -----------------------------------------------------------------------------
dsk_bpb_bank_zap:
    pushf                       ; AX included: this is called at the TOP of
    push ax                     ; dsk_vol_add/del, where AL is an argument
%ifdef DSK_FCC
    xor ax, ax                  ; ...and THE KEPT FREE COUNT goes with the
    mov [dsk_fcvol], al         ; bank that vouches for it (SPEC.md
    inc ax                      ; 18.4.10.1): +4, EVEN, so dsk_xfer and the
%else                           ; hot runs behind keep their parity (t_hotpar;
                                ; kernel size pass 23, -2: AX and the flags
                                ; are banked above, and AH is nobody's)
    mov al, 1                   ; ...and a bank of either kind is >= 1
%endif
dsk_bpb_zap:
    push bx
    push cx
    mov bx, dsk_bpbok
    mov cx, DVOL_MAX
.row:
    cmp [bx], al
    jb .next
    mov [bx], ch                ; CH is 0 for the whole loop (CX counts the
.next:                          ; rows down): a byte under the immediate (pass 21)
    inc bx
    loop .row
.pcx:                           ; (dsk_rah_want's tail too: pass 21)
    pop cx
    pop bx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; dsk_bpb_bank_get - restore [disk_drive]'s banked BPB, if it has one
; out: CF = 0 and dsk_bpb + [dsk_sigcur] filled with NO disk read;
;      CF = 1 = read the boot sector the ordinary way
; clobbers: AX..DI, ES, flags
;
; dsk_bpb_bank_put - remember [disk_drive]'s validated BPB, if it is fixed
; out: nothing
; clobbers: AX..DI, ES, flags - both halves' one caller, disk_mount_x, carries
;      no register across either (kernel size pass 15)
;
; ONE BODY, the direction in DX: the two halves gate on the same question
; (a floppy outside a batch is neither banked nor trusted, SPEC.md 18.9.3),
; bank the same registers, ask for the same slot and end in the same
; `rep movsw` with SI and DI the other way round. They were two routines that
; each spelled all of that out, and put banked the flags as well for a caller
; that never read them.
; -----------------------------------------------------------------------------
dsk_bpb_bank_put:
    stc                         ; PUT...
    SKIPDL1                     ; (mov dl, imm8 over the clc: CF kept, and the
dsk_bpb_bank_get:               ; sbb overwrites DL - kernel size pass 15)
    clc                         ; ...or GET
dsk_bpb_bank:                   ; (no frame: disk_mount_x carries nothing
    sbb dx, dx                  ; across either call - pass 15, -8) DX = 0 GET, 0xFFFF PUT
%ifdef OS88_IMG
    cmp byte [dsk_vflop], 0     ; ...and an image ON one, vflop 2 (SPEC.md
    je .ok                      ; 18.101.7), is swapped with it
%else
    cmp byte [dsk_vflop], 1
    jne .ok
%endif                          ; a floppy is the one that can be swapped, so
    cmp byte [dsk_batch], 0     ; it needs the CALLER's assertion that it has
    je .no                      ; not been (SPEC.md 18.9.3), either way
.ok:
    mov bl, [disk_drive]        ; [disk_drive]'s row in the BPB bank: none at
    xor bh, bh                  ; an index >= DVOL_MAX. BX = the index, AX
    cmp bx, DVOL_MAX            ; its DSK_BPB_SZ-byte slot in dsk_bpbv, and
    jae .no                     ; ES:CX:DF set for the `rep movsw` either way.
                                ; (kern_big's `cmc / jc` parity byte here,
                                ; ksp12/xfile.md's, went in kernel size pass
                                ; 16: assoc_tryfold's SKIPDL1 is the odd byte
                                ; that keeps dsk_xfer and the FAT walk where
                                ; they were measured)
    mov al, DSK_BPB_BANK        ; (it was dsk_bpb_slot, kernel size pass 12)
    mul bl                      ; index * DSK_BPB_BANK (AX = AL*BL; DX untouched)
    add ax, dsk_bpbv            ; CF = 0: the slot is inside the segment,
    push ds                     ; and nothing below writes a flag but DF
    pop es
    mov cx, DSK_BPB_BANK / 2
    cld
    or dx, dx
    jnz .put
    cmp byte [bx+dsk_bpbok], 0  ; 1 permanent or 2 batch-scoped; a 2 that
    je .no                      ; outlived its batch was cleared at the next
                                ; begin, so reaching one here means this batch
                                ; took it
    add bx, bx                  ; (CF = 0 out of it: the GET's answer, which
    mov si, [bx+dsk_bpbsg]      ; nothing below writes)
    mov [dsk_sigcur], si        ; the signature, banked with the head
    mov si, ax
    mov di, dsk_bpbh            ; the staged head
    mov byte [dsk_bpbpre], 1    ; ...so dsk_bpb_check skips rules 1-2 and the
    jmp short .move             ; staging, and only those. (The copy was
                                ; written out here for parity in pass 15;
                                ; the PUT's -2 below took that back, kernel
                                ; size pass 21)
.put:
%ifdef OS88_FAT32
    call dsk_is32               ; A FAT32 HEAD IS NOT BANKED (19.12.2): the
    jne .bput                   ; row says so, and the next mount reads
    mov [bx+dsk_bpbok], bh      ; sector 0 (BH = 0: the index is < DVOL_MAX)
    ret
.bput:
%endif
    mov di, ax
    mov al, [dsk_vflop]         ; 1 = permanent (a fixed volume, vflop 0)...
    inc ax                      ; ...2 = only for as long as this batch runs
    mov [bx+dsk_bpbok], al      ; (a floppy, vflop 1), and 3 the same for an
                                ; image on a floppy (vflop 2, OS88_IMG) -
    mov si, [dsk_sigcur]        ; stored BEFORE the index doubles for the
    add bx, bx                  ; word row, so no `shr` undoes it (kernel
    mov [bx+dsk_bpbsg], si      ; size pass 21, -2)
    mov si, dsk_bpbh
.move:
    rep movsw
    ret
.no:
    stc
    ret
section .text                   ; DATA, so back to the kernel segment
                                ; (SPEC.md 2.6 rule 1)


; The listing's home, and there is ONE (SPEC.md 22.6). Every volume on the
; machine lists into the .lowbss buffers below with a cap of DSK_NENT. A
; DVK_DRV volume used to list into a claim its driver donated instead, with a
; bigger cap - one code path, two configurations - and these three words are
; what made that one code path possible.
;
; **THEY ARE THE DESTINATION, AND THE DESTINATION IS AN ARGUMENT**
; (docs/plans/LISTING-HOME-PLAN.md 13). `dsk_list_pick` and `dsk_list_floor`
; were deleted with the donation and for a while nothing wrote these at all;
; what writes them now is `dsk_dest_x`, and the caller of a LOUD mount is who
; calls it. A Disk window hands over its own `FS_VSEG` claim, the Standard
; File dialog its own, and a caller with nowhere to put a listing hands over
; nothing - at which point the mount is quiet, which is a state the whole
; kernel already handles.
;
; They are kept as words rather than folded into immediates because every
; reader is smaller this way: `mov es, [dsk_dseg]` is four bytes where
; `mov ax, LOW_SEG` + `mov es, ax` is five and wants a scratch register. They
; are in .text and not .bss for the reason the paragraph below gives.
dsk_dseg:    dw 0                ; the segment the listing lives in, and ZERO
                                ; IS THE DEFAULT: a listing has no home of
                                ; its own, so a mount that nobody gave a
                                ; store to has nowhere to put one and is
                                ; quiet. It was LOW_SEG:disk_dir, the floor
                                ; listing, and `.lowbss` is 1,600 bytes
                                ; lighter for its going
dsk_doff:    dw 0                ; entry 0's offset in it
dsk_ioff:    dw 0                ; **AND `dsk_ioff` IS BACK**, for a different
                                ; job than the one SPEC.md 25.9 retired. That
                                ; one was the base of a per-listing ARRAY OF
                                ; BODIES; this is the base of the one
                                ; REFERENCE BYTE an entry keeps, and it exists
                                ; because the index is no longer at a fixed
                                ; `.lowbss` address - it follows the entries
                                ; into whatever store the caller supplied.
                                ; DERIVED by dsk_dest_x rather than passed, so
                                ; a store has one shape and not two
dsk_nmax:    dw DSK_NENT         ; how many entries fit

; The current directory (SPEC.md 19.2) - the one disk_dir lists and the one
; every dskw_* name resolves inside. 0 = the root. These live HERE, in
; .text, and not in .bss. The very first disk_mount reads [dsk_keepcwd] to
; decide whether to reset [dsk_cwd]; when this was written .bss booted as
; whatever the RAM held, and one garbage byte sent the mount walking a
; garbage cluster chain. Since 2026-08-08 .bss arrives zero (SPEC.md 10).
dsk_fatw0:   dw 0xFFFF           ; the FAT WINDOW (SPEC.md 18.8): the first
                                 ; resident FAT sector, 0xFFFF = none
; The per-volume FAT windows (SPEC.md 18.8.1/18.8.2). ALL THREE ARE .text
; WITH REAL INITIALISERS, and that is load-bearing rather than tidy: dsk_fatww
; rests at 0xFFFF, which .bss's zero cannot give, dsk_fatw_pick reads
; dsk_fatwc as a SEGMENT, and volumes 0 and 1 are reached before anything
; has written them. (Before 2026-08-08 .bss booted as RAM garbage, which
; would have aimed the FAT window at whatever paragraph it named.)
; ADJACENT AND IN THIS ORDER: dsk_fatw_slot answers the first and reaches the
; second at +DVOL_MAX*2 and the third at +DVOL_MAX*4.
dsk_fatww:   times DVOL_MAX dw 0xFFFF   ; the FAT sector each private window
                                 ; holds, 0xFFFF = nothing resident...
dsk_fatwc:   times MEM_P_FATW_N dw 0    ; ...the claim it lives in, 0 = none,
                                 ; so this volume shares the window below the
                                 ; stacks exactly as it always did...
dsk_fatwsig: times DVOL_MAX dw 0        ; ...and the SIGNATURE of the disk
                                 ; those bytes came off (18.8.2), 0 = none
                                 ; banked, so a fresh row can never match
%ifdef OS88_FAT32
dsk_fatwwh:  times DVOL_MAX dw 0        ; ...and [dsk_fatww]'s HIGH word, FAT32
                                        ; sectors being 32-bit (19.12.4). .text
                                        ; beside it so the bank reaches it at a
                                        ; constant offset from [dsk_fatww]
%endif
dsk_sigcur:  dw 0                ; the signature of the volume mounted NOW,
                                 ; computed once per mount off the boot sector
                                 ; that mount already reads
dsk_fatd0:   dw 0xFFFF           ; the dirty range's low end, 0xFFFF = clean
                                 ; (high end: dsk_fatd1 in .bss). BOTH ARE IN
                                 ; .text and not .bss, because dsk_fatw_park
                                 ; runs at the top of the machine's very FIRST
                                 ; mount and a zeroed word there reads as
                                 ; "sector 0 resident and dirty" - which would
                                 ; flush an unloaded window over a real FAT
;%ifdef OS88_FAT32: [dsk_fatd0]/[dsk_fatd1] are WINDOW-RELATIVE on kern_mega
; (0..[dsk_fatwn]-1), because an absolute FAT32 sector's low word can be
; 0FFFFh, the "clean" sentinel (SPEC.md 19.12.4)
dsk_fatseg:  dw FAT_SEG          ; WHERE the FAT window lives (SPEC.md 18.8.1).
                                 ; The shared one below the stacks by default;
                                 ; a driver-backed volume that could claim its
                                 ; own points this at that instead, so
                                 ; alternating between two of them reloads
                                 ; nothing. In .text with a real initialiser
                                 ; because drv_boot's very first mount reads it
dsk_cwd:     dw 0                ; current directory's first cluster
%ifdef OS88_FAT32
             dw 0                ; ...its high word (SPEC.md 19.12.3)
dsk_fsimask: db 0                ; a bit a volume: FSInfo already "unknown"
                                 ; this boot (19.12.7). .text: read at the
                                 ; first mount, and -f bin zeroes no .bss
dsk_f32mask: db 0                ; a bit a volume: its last mount was FAT32 -
                                 ; what the DOS session's gather drops (O3,
                                 ; 19.12.9), which a table row cannot say
%endif
dsk_keepcwd: db 0                ; 1 = this mount is a dsk_chdir: keep it
dsk_quiet:   db 0                ; 1 = this mount is a VOLUME switch, not a
                                 ; listing (SPEC.md 18.9) - here for
                                 ; dsk_keepcwd's reason, a garbage byte at
                                 ; boot would skip the boot volume's scan
dsk_lstale:  db 0                ; 1 = the global listing is not this volume's

; The folder icon (SPEC.md 19.2): 16 mask rows then 16 data rows, bit 15 =
; leftmost, the SPEC.md 20.2 body format the harvest copies into a slot. A
; folder has nothing on disk to harvest an icon FROM, so this is the one
; icon body that is built in - hand-authored like the menu-bar logo.
;
;   ..#####.........      tab
;   .#.....#........
;   .##############.      body
;   .#............#.
;   .##############.
;
; HELD AS RUNS - (count, word) pairs, a zero count ending them - because the
; body is eleven runs of identical rows and dsk_ico_stage writes it into
; dsk_ico with a `rep stosw` a run: 34 bytes of table where the rows were 64,
; and the decoder is smaller than the copy's setup it replaced.
dsk_folder_ico:
    db 1                         ; 16 mask rows (white underlay: the body,
    dw 0x0000                    ; filled, so the icon reads on the dither)
    db 1
    dw 0x3E00
    db 1
    dw 0x7F00
    db 11
    dw 0x7FFE
    db 3                         ; mask rows 14-15 and data row 0 - one run
    dw 0x0000
    db 1                         ; 16 data rows (black pixels)
    dw 0x3E00
    db 1
    dw 0x4100
    db 1
    dw 0x7FFE
    db 9
    dw 0x4002
    db 1
    dw 0x7FFE
    db 2
    dw 0x0000
    db 0
%if 1+1+1+11+3+1+1+1+9+1+2 != DSK_ICO_SIZE / 2
  %error "dsk_folder_ico's runs must cover exactly DSK_ICO_SIZE / 2 rows"
%endif
dsk_ico_blank:                   ; ...and "no icon", as the same runs: every
    db DSK_ICO_SIZE / 2          ; row of the slot zero
    dw 0x0000
    db 0
section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own. DS is still KERNEL_SEG,
                                ; so the DATA stays in .text at every toggle


; -----------------------------------------------------------------------------
; disk_read  - read  CX sectors starting at LBA AX to   ES:BX
; disk_write - write CX sectors starting at LBA AX from ES:BX (SPEC.md 18.4)
; in:  AX = start LBA, CX = sector count, ES:BX -> destination / source
;      (the internal pointer advances 512 bytes per sector - the caller's
;       ES:BX budget must cover count*512). Drive from [disk_drive].
; out: CF=1 on unrecoverable error (a run failed 3 attempts and then its
;      first sector 3 more, or the media is write-protected); [dsk_ioerr] =
;      the last int 13h status byte, which is how diskw.inc tells 03h
;      (write-protected) from a real failure
; clobbers: nothing but CF (and the two module bytes above)
;
; ONE transfer routine, entered with [dsk_op] = the int 13h function: the
; CHS conversion, the cylinder guard and the retry policy exist once and
; cannot drift apart between reading and writing.
;
; LBA (plus the row's dsk_vbase, 0 except on a BIOS boot partition) -> CHS
; with one 32/16 div, refused when the quotient would pass a word or
; [dsk_cylmax] (80 on a floppy, 1024 on a fixed disk):
;   cyl = LBA / (spt*heads); rem = LBA % (spt*heads)
;   head = rem / spt; sector = rem % spt + 1
; int 13h regs: CH = cyl low 8, CL = sector | cyl bits 9:8 in bits 7:6 (0 on
; a floppy), DH = head, DL = the row's unit ([dsk_unit]).
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; dsk_dpt_init - take ownership of the diskette parameter table (SPEC.md 18.92)
; in:  nothing;  DS = KERNEL_SEG.  Called once from kmain, before any transfer
; out: nothing (all registers preserved)
;
; int 1Eh is a FAR POINTER to an 11-byte table the BIOS re-reads on every
; floppy operation, and byte 4 of it is EOT - the last sector number the FDC
; may touch. The IBM PC and XT ROMs ship EOT = 8, from the 8-sector diskettes
; of DOS 1.x, and every DOS since has replaced the table at boot for exactly
; this reason. An OS that issues multi-sector transfers and leaves the ROM's
; table alone is reading a number that has been wrong since 1982.
;
; It is COPIED and patched rather than replaced outright: the other ten bytes
; are the step rate, head load/unload, motor timings and gap lengths of THIS
; machine's drives, and a Tandon TM100 is not a place to substitute guesses.
; Only a machine with no vector at all falls back to the values above.
; -----------------------------------------------------------------------------
%ifndef KD_BUILD                    ; **THE BOOT OVERLAY IS NOT IN kern_dos**
                                    ; (SPEC.md 96.43.2): there is no kmain to
                                    ; run it, the DPT arrives in the launch
                                    ; block (96.40.2) and the volume the
                                    ; program came off is named rather than
                                    ; enumerated - so nothing in that root
                                    ; calls one of these and they are 762
                                    ; bytes of a build whose every byte is a
                                    ; byte off the DOS program
section .ovl                  ; THE BOOT OVERLAY (SPEC.md 2.5.2,
                                ; docs/plans/LAST-DROP-BYTES.md row 12): kmain runs
                                ; this once, before the first mount, and
                                ; nothing re-installs int 1Eh afterwards -
                                ; dsk_xfer READS the table, it does not
                                ; rebuild it. Zero outbound calls
dsk_dpt_init_x:
    push ax
    push cx
    push si
    push di
    push ds
    push es
    mov ax, KERNEL_SEG
    mov es, ax
    mov di, dsk_dpt             ; ES:DI = our copy
    xor ax, ax
    mov ds, ax
    lds si, [0x0078]            ; DS:SI = the BIOS's table (int 1Eh's vector)
    mov ax, ds
    or ax, si
    jz .keep                    ; no vector: the built-in values stand
    mov cx, DPT_LEN
    cld
    rep movsb
.keep:
%ifndef DPT_ROM                 ; DPTROM=1 LEAVES int 1Eh THE ROM'S (18.92.1):
                                ; an AT-class BIOS swaps parameter tables per
                                ; MEDIA, and owning the vector for ever stops
                                ; it - docs/FIELD-NOTES.md 32 candidate 1. The
                                ; copy above still happens, so `dsk_dpt` holds
                                ; the machine's own bytes and dsk_xfer's EOT
                                ; write lands somewhere harmless
    xor ax, ax
    mov ds, ax
    pushf
    cli                         ; the vector is two words and an ISR between
    mov word [0x0078], dsk_dpt  ; them would hand the BIOS half an address
    mov word [0x007A], KERNEL_SEG
    popf
%endif
    pop es
    pop ds
    pop di
    pop si
    pop cx
    pop ax
    retf

%endif                              ; KD_BUILD
section .cold                   ; ...and back to resident cold code

; -----------------------------------------------------------------------------
; dsk_bytes_secs_x - a byte count as whole 512-byte sectors, rounded UP
; in:  AX = bytes (the +511 must not carry out - every caller's bound below)
; out: AX = DX = sectors, which is the shape dsk_read_chain_x's callers want
; clobbers: CL, exactly as the four open-coded copies did
;
; `.cold` and near-called, which is the whole reason it can exist at all: the
; sites are in three files that cannot reach a `.text` helper with a near call
; (SPEC.md 2.6). The DX copy is free here and dead at the one site that does
; not want it.
; -----------------------------------------------------------------------------
dsk_bytes_secs_x:
    add ax, 511
    mov cl, 9
    shr ax, cl
    mov dx, ax
    ret
                                ; (a PARITY nop stood here for dsk_xfer's
                                ; entry: dsk_bpb_bank's -3 in kernel size
                                ; pass 21 is the odd byte that took it)

; -----------------------------------------------------------------------------
; dsk_rd1_x / dsk_wr1_x - ONE sector, to or from dsk_secbuf (SPEC.md 18.94.1)
; in:  AX = LBA; ES = LOW_SEG (dsk_secbuf is .lowbss, SPEC.md 2.1)
; out: exactly disk_read_x's / disk_write_x's - CF, and [dsk_ioerr] on failure
; clobbers: BX and CX, which every site was loading anyway
;
; "read one sector into the scratch" was spelled out at fourteen `.cold` sites:
; three instructions of marshalling in front of a call that costs ~400 ms
; (PERFORMANCE.md), so the call+ret this adds is 11 us against one disk
; revolution. dsk_rd1_x FALLS THROUGH into disk_read_x and pays no jump at all;
; dsk_wr1_x cannot (disk_read_x is between) and pays a short one.
; -----------------------------------------------------------------------------
; dsk_rd1p_x / dsk_wr1p_x - the same, with BX -> a DWORD LBA in the kernel's
; segment (SPEC.md 18.7.5). The high word arms the transfer and the low one
; goes in AX, so a site that loaded `mov ax, [var]` loads `mov bx, var`
; instead and pays nothing: BX was the helper's to clobber either way.
%ifdef OS88_BIGVOL
dsk_wr1p_x:
    call dsk_armp               ; ...and falls into dsk_wr1_x, as the read
%endif                          ; one falls into dsk_rd1_x below
dsk_wr1_x:
    mov cx, 1
    mov bx, dsk_secbuf
    jmp short disk_write_x
%ifdef OS88_BIGVOL
dsk_rd1p_x:
    call dsk_armp
%endif
dsk_rd1_x:
    mov cx, 1
    mov bx, dsk_secbuf
                                ; ...and falls through
disk_read_x:
    mov byte [dsk_op], 0x02     ; AH=02 read (mov leaves the flags alone)
    jmp short dsk_xfer
disk_write_x:
    mov byte [dsk_op], 0x03     ; AH=03 write - the ONLY difference
%ifdef OS88_FSCK
    push bx                     ; ...and the volume's WRITE GENERATION moves
    mov bl, [disk_drive]        ; (SPEC.md 118.14.6): a check that spans
    mov bh, 0                   ; many calls sees that something else wrote
    inc byte [bx+dsk_wgen]      ; the disk between two of them. No flag bank:
    pop bx                      ; `inc` leaves CF, and dsk_xfer reads no
%endif                          ; other flag before setting it, and leaves
                                ; through `dec byte [sch_lock]`, which sets
                                ; every one but CF (kernel size pass 17)
    call dsk_rah_wr             ; ...and it drops §19.2.3's directory window if
                                ; this write lands in it. Preserves every
                                ; register AND the flags, which dsk_xfer's
                                ; "clobbers nothing but CF" requires
dsk_xfer:
    call kentc_bp               ; KENT: push ax..bp







    mov si, cx                  ; SI = sectors remaining - taken HERE, so
                                ; the warm test below may spend CX, and DX is
                                ; dead until .sector's CHS arithmetic (kentc_bp
                                ; banked both for the exit)
    mov dl, [disk_drive]        ; **A STOPPED FLOPPY MOTOR IS WARM ALREADY**
    call dsk_media_ok           ; (SPEC.md 12.8.3.1). The first transfer of a
    jnc .warm                   ; mount is the one-sector boot read, and it is
%ifndef KERN_SMALL
    mov [dsk_mvok], ch          ; (...and a write must now re-check the disk,
                                ; SPEC.md 18.9.1.3: this transfer may spin
                                ; the motor up on a disk nobody has signed.
                                ; CH is 0 here - below - so the store is 4
                                ; bytes, and dsk_runcap keeps its parity.
                                ; kern_dos asks for this store alone: its
                                ; DOS writes through dskw_wck as well)
%endif
%ifndef KD_BUILD                ; (kern_dos's fpg_busy is a stub: nothing to arm)
    mov cl, FPG_WARM            ; the one that carries the SPIN-UP - an AT
%endif
.warm:                          ; BIOS waits DPT byte 10 for it, one second on
                                ; a 286 - so FPG_WARM's sector count put the
                                ; widget and the busy pointer up only AFTER the
                                ; second the machine sat dark. dsk_media_ok's
                                ; CF=1 is exactly "this floppy's motor is not
                                ; turning" (a fixed disk and a driver volume
                                ; answer CF=0), so it is asked here as it is
                                ; asked for the media question. CL and not CX:
                                ; a transfer is at most 128 sectors (ES:BX is
                                ; one segment), so CH is already 0
    call KERNEL_SEG:fpg_busy    ; **EVERY SECTOR IN THE MACHINE PASSES HERE,
                                ; SO THIS IS WHERE THE PROGRESS WIDGET IS PUT
                                ; UP** (SPEC.md 12.8.3). CX is what this call
                                ; is about to move, and fpg_busy accumulates
                                ; it against FPG_WARM: a mount, a directory
                                ; walk, an icon harvest and a FAT flush all
                                ; freeze the machine for as long as their
                                ; sectors take and none of them has a byte
                                ; count to arm SPEC.md 12.8's bar with, so
                                ; until this they froze it with nothing on
                                ; screen at all. No operation has to remember
                                ; to ask and none can forget - dskw_sync's
                                ; argument (22.8) at the other end of the same
                                ; problem.
                                ;
                                ; ABOVE the pin and the lock, deliberately: it
                                ; draws the first time it decides to, and
                                ; that draw must not land inside the window
                                ; where ES:BX is pinned and switching is off.
                                ; Every register and the flags are preserved

%ifdef KERN_MEGA
    call dsk_bnc_want           ; A BUFFER ABOVE 1MB HAS ITS LANDING: a shed
                                ; one is taken back HERE, before the lock -
                                ; an ordinary claim from the caller's task -
                                ; so a shed never leaves the bounce a sector
                                ; a call (KERN-MEGA-PLAN 14.167)
%endif
    inc byte [sch_lock]         ; pause task switching across all int 13h
%ifdef OS88_COMPACT             ; ...and kern_small pins nothing, because
                                ; nothing there MOVES (SPEC.md 66.0): the word
                                ; and its one reader, mem_in_xfer, are the
                                ; compactor's and go with it. The three
                                ; instructions below are one stack-balanced
                                ; group and are gated as one
    push word [mem_pinseg]      ; NESTED, not owned: clip_put pins its source
                                ; through the same word across a claim that
                                ; can yield, and a transfer on another task
                                ; that zeroed it on the way out would unpin
                                ; that source for the compaction that follows
    push es
    pop word [mem_pinseg]       ; ...AND PIN WHATEVER CLAIM THE DESTINATION IS
                                ; IN (SPEC.md 66.3 rule 5). A transfer holds
                                ; ES:BX across a call that itself CLAIMS -
                                ; SPEC.md 18.95's sector cache, MEM_P_DIRW,
                                ; taken lazily inside disk_read - so a movable
                                ; block being read INTO could be compacted out
                                ; from under the kernel's own walking pointer,
                                ; which no relocation proc can repair because
                                ; the stale copy is on this stack.
                                ;
                                ; It fails SAFE by construction: the only
                                ; thing a wrong value here can do is refuse to
                                ; move a block, so the worst outcome is a
                                ; compaction that achieves less. That is why
                                ; the guard lives here rather than in an
                                ; author rule - the rule would be correct,
                                ; unenforceable, and paid for in silent
                                ; corruption the one time somebody missed it
%endif

    mov di, ax                  ; DI = current LBA (SI was taken above)

    push bx                     ; the volume's transport: a BIOS floppy falls
    mov bl, [disk_drive]        ; into the code below unchanged, and a
    call dsk_vol_row_x            ; driver-backed volume goes out to its driver
    jc .jbadvol                 ; with the SAME volume-relative LBA (18.7)
    mov al, [bx+DV_UNIT]        ; THE ROW'S UNIT, not the volume index
    mov [dsk_unit], al          ; (SPEC.md 52.10.3). This was [disk_drive] and
                                ; was right only because A: and B: are volumes
                                ; 0 and 1 AND drives 0 and 1; a boot partition
                                ; is volume 2 and drive 80h and ends that
%ifdef OS88_DRIVERS
    mov al, [bx+DV_KIND]        ; AL is free: the unit went to [dsk_unit] above
    mov ch, [bx+DV_CLASS]       ; ...and the CLASS, for .drv: CX is dead here
%ifdef OS88_IMG
    mov dx, [bx+IMG_DVSEG]      ; ...and a MOUNTED IMAGE's claim (SPEC.md
                                ; 18.101), whatever the row: DX is dead until
                                ; .drv makes it the buffer's segment, and the
                                ; word is only READ on a DRVC_IMG row
%endif
%endif                          ; (SI took the count) and this is the one
    pop bx                      ; lookup of the row the transfer makes
%ifdef OS88_DRIVERS             ; - on kern_small and kern_dos EVERY row is a
    cmp al, DVK_DRV             ; BIOS one: only dsk_vol_add stamps another

    je .drv
    cmp al, DVK_FILE            ; A REDIRECTED VOLUME HAS NO SECTORS AT ALL
    je .jfilevol                ; (SPEC.md 62.9). This REFUSES rather than
                                ; falling back, because a caller that reaches
                                ; dsk_xfer on one is a bug - and the fallback
                                ; is the worst available answer: DV_UNIT on
                                ; such a row is the DRIVER'S OWN HANDLE, so
                                ; the LBA would go to whatever int 13h drive
                                ; that number happens to name
%endif                          ; kind, and it is OS88_DRIVERS's (SPEC.md
                                ; 62.9.2.3, 51.0.2)
    ; --- the volume's partition base and cylinder bound -------------------
    ; Properties of the VOLUME, so once per dsk_xfer and not once a sector:
    ; the run loop below rereads both from memory. On a floppy this stores a
    ; zero base and 80, which is what the transfer assumed when both were
    ; constants (SPEC.md 52.10.3). The bound is taken from the UNIT and not
    ; from the kind, because that is the thing it is a fact about: 80 is a
    ; floppy's last cylinder plus one, and int 13h drive numbers >= 80h are
    ; the fixed disks (a driver-backed volume left through .drv above).
    ; It was dsk_geom_pick, this routine's one caller's: written here it
    ; banks nothing - BP is not read before .sector's arms set it, and AX
    ; and the flags are spent - and indexes through BP rather than banking
    ; the caller's BX (kernel size pass 18, -7; -8 with dsk_vol_fixed_x's
    ; `clc`, which keeps the routines from here to dsk_next_clus_x even).
    ; 38 bytes, an EVEN count, so the per-sector loop below keeps the parity
    ; it was measured at (tests/unit/t_hotpar.py pins this routine's entry)
    mov al, [disk_drive]
    cbw                         ; (a volume index, 0..DVOL_MAX-1)
    xchg bp, ax
    shl bp, 1
    shl bp, 1                   ; volume * 4: dsk_vbase is dwords
    mov ax, [ds:bp+dsk_vbase]   ; (BP names SS by default: SS != DS)
    mov [dsk_base], ax
    mov ax, [ds:bp+dsk_vbase+2]
    mov [dsk_base+2], ax
    mov ax, 80                  ; the floppy bound, and the corrupt-LBA net
    test byte [dsk_unit], 0x80  ; that has caught bad directory entries since
    jz .gset                    ; before there was a hard disk to ask about
    mov ax, 1024                ; CHS's own ceiling: 10 bits of cylinder
.gset:
    mov [dsk_cylmax], ax
%if %isdef(KERN_MEGA) && %isdef(FPG_OPS)
    jmp .sector                 ; (the driver arm's bar, below, pushed it past
%elifdef OS88_ZIP               ; a short jump on kern_mega alone)
    jmp .sector                 ; ...and kern_big's too, once the arm's 0C6h
    nop                         ; tag (SPEC.md 18.9.2.1) took it past 127:
                                ; the never-executed pad keeps .sector's loop
                                ; and dsk_runcap at their measured parity
                                ; (t_hotpar) - near +1, the tag +4, this +1
%else
    jmp short .sector
%endif
.jbadvol:
    pop bx
%ifdef OS88_DRIVERS
.jfilevol:
    jmp .fail

.drv:                           ; DI = LBA, SI = count, ES:BX = the buffer.
%ifdef OS88_IMG
    cmp ch, DRVC_IMG            ; A MOUNTED IMAGE (SPEC.md 18.101): no driver
    jne .drvcls                 ; serves it, the host volume's transport does
    jmp .img
.drvcls:
%endif
%ifdef KERN_MEGA                ; (kern_big's .drvcut builds AX per call in
    mov ah, [dsk_unit]          ; .dcall and reads none on the way in, so
    mov al, [dsk_op]            ; only kern_mega's two arms are handed it -
    sub al, 2                   ; kernel size pass 17) the row's unit, stored
    push ax                     ; above, and the int 13h function -> 0 read /
%endif                          ; 1 write. FIRST, so AL is free for the class
                                ; below (kernel size pass 21)
                                ; THE ROW SAYS WHICH CLASS (SPEC.md 18.7). This
                                ; was `drv_svc + DSV_SIZE`, the DISK class's
    mov al, ch                  ; entry hard-coded - right while one class
                                ; served blocks and silently wrong the moment
                                ; two did: a network volume's sectors would
                                ; have been handed to the hard-disk driver.
                                ; AL is the lookup's, so it is stored out of
                                ; AL and not re-read (kernel size pass 21, -2)
    mov [drv_blkcls], al        ; the CLASS, read with the kind above while BX
    mov dx, es                  ; was the row - it was a second dsk_vol_row_x.
    mov cx, si                  ; DSV_BLK takes DX:BX and not ES:BX, because
    mov si, di                  ; the buffer is in LOW_SEG, the FAT window or
                                ; a heap claim and NEVER in the driver's
                                ; segment or the kernel's
    push es                     ; (the caller's buffer)
    call drv_cls_svc_x          ; CLSCF: a volume's class serves blocks, so it has a table
    mov bp, [es:di+DSV_BLK]     ; ...read in place (kernel size pass 19)
    pop es
%ifdef KERN_MEGA
    pop ax
%endif
%ifdef OS88_BIGVOL
    mov di, [dsk_lbahi]         ; DI = the LBA's HIGH word (SPEC.md 18.7.5);
%else                           ; SI is the low one. The LBA itself is dead on
    xor di, di                  ; this path, which is why DI is no longer
%endif                          ; banked across the lookup that clobbers it
%ifdef FPG_OPS
    push cx                     ; the run, for the file bar below...
    push si                     ; ...and where it starts (dsk_fpgdata)
%endif
    CURXFER_ON                  ; **AND THE DRIVER'S TRANSFER TOO** (SPEC.md
                                ; 7.4.1.1). Not the ROM, so the "CPU parked on
                                ; IRQ6" half of 15.3.8 does not apply and the
                                ; draw costs real time here - but the SCREEN
                                ; argument is the whole of what the flag
                                ; claims, and it is unchanged: a DRVC_DISK
                                ; block verb moves sectors and does not draw,
                                ; and [sch_lock] is up across this call, so no
                                ; other task can be inside a primitive either.
                                ; Without it a hard-disk install - the longest
                                ; freeze on the machine - keeps a dead pointer
                                ; for its whole run, because a DVK_DRV volume
                                ; leaves this routine before the int 13h loop
                                ; below ever runs
%ifdef KERN_MEGA
    test dl, 4                  ; THE BUFFER IS AN LDT SELECTOR: a driver
    jz .drvlo                   ; that says BLKCAP_SEL takes it as it is, and
    push es                     ; the write bounce borrows ES for its scratch
    call .drvhi                 ; every other is bounced a RUN at a time
    pop es                      ; restore the caller's buffer on both exits
    jmp short .drvret           ; through the landing (KERN-MEGA-PLAN 14.167)
.drvlo:
    call drv_blk_call_x
.drvret:
%else
    call .drvcut                ; ...cut at a sector a 64KB page crosses
%endif                          ; (SPEC.md 18.91.4.1)
    CURXFER_OFF                 ; ...and CF is the driver's answer, which `mov`
%ifdef FPG_OPS                  ; leaves alone
    pop di                      ; the run's LBA - DI is dead here
    pop cx                      ; (`pop` writes no flag)
    jc .drverr
    cmp word [fpg_total], 0     ; **A DRIVER'S SECTORS COUNT TOO** (SPEC.md
    je .success                 ; 12.8.8): a DVK_DRV volume - HDD.DRV's C: -
    call dsk_fpgdata            ; (its data sectors, as .count's)
    jc .success
    jcxz .success               ; [a 0-count piece moves nothing, and `loop`
                                ; would step the bar 65,536 times for it]
.drvnotch:                      ; leaves before .notch ever runs, so a copy
    mov bp, fpg_step            ; onto one counted its reads and not one of
    call ct_cw_mem_disp         ; its writes and ended at half the bar. Per
    loop .drvnotch              ; sector, as .notch steps: fpg_step clamps
    jmp short .success          ; at the total and preserves everything
.drverr:
%else
    jnc .success
%endif
%ifdef OS88_ZIP
    cmp al, 0x06                ; MEDIA CHANGED shuts the mount gate exactly
    jne .drvst                  ; as BR-16 does on the BIOS arm (SPEC.md
    shr byte [dsk_mntok], 1     ; 18.9.1, 138.1): ZIP.DRV answers it for a
    jc .drvst                   ; SCSI UNIT ATTENTION - a Zip disk was swapped
    or al, 0xC0                 ; - and without it the next operation wrote
.drvst:                         ; the new disk with the old one's FAT.
                                ; Unretried, like every driver failure: the
                                ; next operation remounts. ...AND A 06h THAT
                                ; FINDS THE GATE ALREADY SHUT is inside a
                                ; mount, and is stored as 0C6h, which no int
                                ; 13h status is and the BIOS arm never writes
                                ; (it retries ITS 06h and leaves 06h): the
                                ; mount's .cwd_ok reads it and starts the
                                ; mount again, because a banked head took no
                                ; LBA 0 and dsk_fat_window's FAT2 read had
                                ; swallowed the swap (SPEC.md 18.9.2.1).
                                ; Twelve bytes where it was eight, EVEN, so
                                ; the routines behind keep their measured
                                ; parity (t_hotpar)
%endif
    mov [dsk_ioerr], al         ; the driver reports int 13h's status byte
%endif                          ; (.jbadvol falls into .jfail on kern_small)
.jfail:                         ; ...AND the two range refusals in .sector, at
    jmp .fail                   ; two bytes each rather than the five NASM
                                ; spells an out-of-reach `jcc` as.  The jump
                                ; itself was already here (so 03h still means
                                ; write-protected) and is NEAR because the
                                ; batching below pushed .fail out of short
                                ; range
.success:                       ; ...and the success arm, HERE below that
    cmp word [dsk_bnc_si], 0    ; jump, where the driver's `jnc` and .sector's
    jne .unbounce               ; `jz` reach it short: at the foot it was two
                                ; five-byte inverted pairs (-5 net). A bounced
    jmp .out                    ; sector arrives here too, its pass done. CF =
                                ; 0 out of the compare with 0: its `clc` went
                                ; in kernel size pass 21
                                ; ...and .unbounce right under it, so that
                                ; `jne` is short too: at the foot it was
                                ; five bytes, the jump relaxed (size pass 10)
.unbounce:
    mov al, 0x02
    call .bcp                   ; a read's sector out to the caller
    les bx, [dsk_bnc_bx]        ; the caller's ES:BX back
    xor si, si
    xchg si, [dsk_bnc_si]       ; the count back, and the flag down
%ifdef KERN_MEGA
    mov ax, [dsk_bnc_n]         ; ...by the run the bounce moved
    sub si, ax
    shl al, 1                   ; x 512 is x 2 into BH: n mod 128 is all
    add bh, al                  ; of it in 16 bits, and .sector's `test`
                                ; rewrites the flags (kern_mega size pass 3,
                                ; -4 and faster)
%else
    add bx, 512                 ; DI was advanced by the bounced pass, and the
    dec si                      ; notch counted it: only the caller's own
%endif                          ; cursor and count are left to move - and
                                ; .sector is the next line: the `jmp .sector`
                                ; each arm ended in was a jump of 0 (kernel
                                ; size pass 20, -2)

.sector:
    test si, si
    jz .success                 ; all sectors read (count 0 reads nothing)

    ; --- §18.95: can the cache serve this, and may it try? -------------------
    ; Reads only (a write must reach the platter), BIOS volumes only (a driver
    ; splits its own runs and has no revolution to save), and never inside a
    ; fill, which re-enters this routine to do the reading.
    cmp word [dsk_rah_seg], 0
    je .nocache
%ifdef KERN_MEGA
    cmp word [dsk_bnc_si], 0    ; ...and never inside a RUN bounce (item 85):
    jne .nocache                ; its run can split at a track, and a fill
%endif                          ; would land in the very landing it is using
%ifdef OS88_BIGVOL
    cmp word [dsk_rah_busy], 0  ; ...and never a sector past the first 32MB,
                                ; which the cache's 16-bit keys cannot name:
                                ; [dsk_lbahi] is the word's high byte (18.7.5)
%else
    cmp byte [dsk_rah_busy], 0
%endif
    jne .nocache
    cmp byte [dsk_op], 0x02
    jne .nocache
%ifdef OS88_DRIVERS
    cmp byte [dsk_vkind], DVK_DRV
    je .nocache
%endif
%ifdef KERN_BIG
    push word [dsk_mntok]       ; BR-16's gate as the fill finds it (byte 0)
%endif
    call dsk_rah_serve          ; CF=0 with AX = sectors copied out of it, the
%ifdef KERN_BIG
    pop dx                      ; (DX is dead: the serve spent it too)
    jc .rahmiss                 ; slot filled first if a fill would have paid
%else
    jc .nocache                 ; slot filled first if a fill would have paid
%endif
                                ; (SPEC.md 18.95.1). THREE CALLS AND A TEST
                                ; STOOD HERE - take, len, the surplus compare,
                                ; fill, take AGAIN - and the second take
                                ; re-scanned the whole table for the slot the
                                ; fill had just written. One routine holds the
                                ; slot across the fill instead, so a miss that
                                ; fills costs ONE scan rather than two
    jmp .count                  ; the same advance and THE SAME NOTCHES .count
                                ; makes, which is the whole of SPEC.md
                                ; 12.8.2: a sector the cache served is a
                                ; sector the operation is DONE with, and a bar
                                ; that counts only what reached the drive
                                ; stops short and vanishes there. This was a
                                ; second copy of that block, notching before
                                ; the DI/SI advance instead of after - and the
                                ; order is immaterial, both steppers
                                ; preserving every register and the flags and
                                ; neither reading DI or SI. CX is dead at
                                ; .sector, so the copy's own push/pop pair
                                ; goes with it
%ifdef KERN_BIG
.rahmiss:                       ; A FILL'S 06h THAT SHUT THE GATE (BR-16,
    cmp [dsk_mntok], dl         ; SPEC.md 18.9.1) fails THIS transfer: the AT
    jb .jfail                   ; BIOS has reset its change line, so the read
%endif                          ; behind it would land on the NEW disk. Under
                                ; the hit's jump rather than over it (kernel
                                ; size pass 21, -3): the hit falls into its
                                ; `jmp .count` instead of jumping to it, 12
                                ; clocks less, and a refusal takes .jfail's
                                ; trampoline
.nocache:

    ; --- LBA (DI) + the partition base -> CHS in CH/CL/DH, drive in DL ---
    ; The base is 0 on every floppy and on every driver-backed volume (the
    ; driver adds its own, SPEC.md 18.7), so what follows is arithmetically
    ; the transfer this always made except on a BOOT PARTITION reached through
    ; the BIOS, which is the one row that carries one (SPEC.md 52.10.3).
    mov ax, [disk_spt]
    mul word [disk_heads]       ; AX = spt*heads (<= 16,065 on a hard disk)
    mov cx, ax
    mov ax, di                  ; the volume-relative LBA, all 32 bits of it
%ifdef OS88_BIGVOL
    mov dx, [dsk_lbahi]         ; (SPEC.md 18.7.5)...
%else
    xor dx, dx
%endif
    add ax, [dsk_base]          ; ...made absolute
    adc dx, [dsk_base+2]
    cmp dx, cx                  ; ONE div pair and no 32/16 two-step, on
    jae .jfail                  ; hd_chs's proof: the highest LBA CHS can name
                                ; is 1024*255*63 and the quotient - the
                                ; cylinder - is under 1024, so DX is far below
                                ; the divisor. A dividend that fails this is a
                                ; corrupt LBA and must fail, not wrap
    div cx                      ; AX = cylinder, DX = rem
    cmp ax, [dsk_cylmax]        ; a corrupt LBA (bad directory entry) must
    jae .jfail                  ; fail, not truncate into CH and read the
                                ; wrong sector. 80 on a floppy - all three
                                ; geometries end at cylinder 79 or below - and
                                ; CHS's own 1024 on a hard disk
    mov ch, al                  ; CH = cyl low 8 bits
    mov cl, ah                  ; ...and bits 9:8, which ride in CL bits 7:6
                                ; below on a hard disk and are always 0 on a
                                ; floppy - held in CL itself until then, which
                                ; nothing between here and there spends
                                ; (dsk_runcap banks CX), where it was a .bss
                                ; byte stored here and loaded there
    mov ax, dx
    xor dx, dx
    div word [disk_spt]         ; AX = head, DX = sector-1

    ; --- how many sectors this ONE call may carry (SPEC.md 18.91) ---
    ; The track first, because a CHS call must not cross one - and this is
    ; the only place that knows the sector's index within it (DX). AX holds
    ; the head and CH the cylinder, so both are banked across the sum.
    push ax                     ; the head, wanted for DH below
%ifndef TRACK_RUN
%ifdef DSK_HCYL
    cmp byte [dsk_op], 0x02     ; A FIXED DISK'S READS go to the cylinder's
    jne .runtrk_only            ; end (SPEC.md 18.91.5) - unasked by default,
    test byte [dsk_unit], 0x80  ; or when HDCYLPROBE's boot probe saw the ROM
%ifdef DSK_HCYLPROBE            ; carry one call across a head right. Writes
    jz .flop                    ; keep the track. The SAME three tests as the
    cmp byte [dsk_hcyl], 0      ; floppy's below, in another order - zero
    je .runtrk_only             ; bytes on the default arm
    jmp short .runcyl
.flop:
%else
    jnz .runcyl
%endif
%endif
    cmp byte [dsk_cylrun], 0    ; ...but ONLY on a machine whose FDC was seen
    je .runtrk_only             ; to do it (SPEC.md 18.93.1). The boot sector
                                ; settled that with a canary before we ran, so
                                ; there is no probe to pay for here
    ; ...to the end of the CYLINDER (SPEC.md 18.91.1): the FDC's multi-track
    ; bit carries a run onto the other head at EOT, so the bound a CHS call
    ; must not cross is the cylinder and not the track. That is
    ; (heads - head) * spt - (sector - 1).
    ;
    ; FLOPPIES ONLY, and the test is the one dsk_geom_pick already uses. The
    ; mechanism is the 765's (SPEC.md 18.92); a BIOS hard-disk handler is
    ; different code with its own rules about crossing a head, and a wrong
    ; guess there is SILENT - the wrong sectors, CF = 0, full count.
    ;
    ; `make TRACKRUN=1` puts it back at the track, in both loops together.
    ;
    ; **READS ONLY, AND THAT IS MEASURED RATHER THAN CAUTIOUS** (SPEC.md
    ; 18.91.3). A WRITE whose run crosses the head fails with status 0x80 -
    ; a timeout - and dsk_xfer then shortens the run and resets the
    ; controller, so it does not corrupt anything; it just grinds. The
    ; correlation is exact, from the trace of a 360KB clone's write pass:
    ;
    ;   LBA  7 run 11  c0/h0/s8  crosses  FAILED, retried at run 1
    ;   LBA  8 run 10  c0/h0/s9  crosses  FAILED x3, retried at run 1
    ;   LBA  9 run  9  c0/h1/s1  stays    OK
    ;
    ; ...against a read pass over the same platter streaming 18 a call the
    ; whole way. Whether the ROM simply does not set the multi-track bit on
    ; WRITE DATA or the drive will not accept it, the answer here is the
    ; same, and it costs the change NOTHING: every figure in 18.91.1 is a
    ; BOOT, and a boot is all reads.
    ;
    ; It was invisible because a write path is only reached in anger by the
    ; disk cloner - SPEC.md 18.99, the one thing in the system that writes
    ; hundreds of sectors in long runs - and the verification that landed the
    ; cylinder bound was KERNEL.SYS and TRACKER.O88, both READS.
%ifndef DSK_HCYL
    cmp byte [dsk_op], 0x02
    jne .runtrk_only
    test byte [dsk_unit], 0x80
    jnz .runtrk_only
%else
.runcyl:
%endif
    push dx                     ; the sector index: mul is about to take DX
    mov bp, [disk_heads]
    sub bp, ax                  ; BP = heads left on this cylinder (>= 1: the
                                ; head came out of a div by spt on a remainder
                                ; below spt*heads, so it is under heads)
    mov ax, [disk_spt]
    mul bp                      ; AX = this track's start to the cylinder's end
    pop dx                      ; (DX = 0 - 255*63 is all CHS can name)
    sub ax, dx                  ; ...less what is already behind the head
    jmp short .runcmp
.runtrk_only:
%endif
    mov ax, [disk_spt]
    sub ax, dx                  ; sectors left in THIS track (>= 1)
%ifndef TRACK_RUN
.runcmp:
%endif
    cmp ax, si
    jbe .runtrk
    mov ax, si                  ; ...and never more than were asked for
.runtrk:
    mov bp, ax
    call dsk_runcap             ; BP = min(BP, what the BUFFER allows)
    or bp, bp
    jnz .runok                  ; ...0 is NOTHING, and it is staged IN LINE:
                                ; at the foot `jz .bounce` was out of reach and
                                ; NASM relaxed it to `jnz +3 / jmp`, five bytes
                                ; whose taken `jnz` the hot path paid anyway -
                                ; so this costs the run not one cycle, is four
                                ; bytes shorter, and takes 29 bytes out from
                                ; between `jbe .fail` and .fail, which then
                                ; reaches it short as well (size pass 10)
    ; --- ONE SECTOR THE 8237 CANNOT CARRY, through dsk_secbuf (18.91.4) ---
    ; dsk_runcap answered 0: the caller's buffer is not 512-aligned and the
    ; sector at ES:BX runs across a 64KB physical page, which int 13h answers
    ; with 09h. SPEC.md 18.4.1 lets a caller hand the file layer a buffer at
    ; any offset, and dskw_runadd stages this case for an append and a read
    ; (18.4.2.1) - but WRITE_AT's inside arm and every dsk_read_chain caller
    ; reach the transfer with the caller's ES:BX, so it is staged HERE, once,
    ; for every BIOS volume - a DVK_DRV volume left for its driver above,
    ; which bounds its own runs. The sector re-enters .sector as a
    ; one-sector transfer of the scratch (512-aligned, so it cannot
    ; straddle) and .success puts the caller's buffer back. NOT a recursive
    ; dsk_xfer: its head calls fpg_busy, which may draw, and the head's own
    ; rule is that no draw lands inside this sch_lock with ES:BX pinned.
    ; (fpg_arm refuses rather than waits when another task holds the gfx
    ; lock, and the read-ahead fill and the .img arm DO re-enter, so the rule
    ; is not kept everywhere.) dsk_secbuf is free: no caller of a transfer on
    ; a buffer of its own holds a live sector there across it.
.bounce:
%ifdef KERN_MEGA
    mov bp, ax                  ; the run the track allows (dsk_runcap banks AX)
%endif
    pop ax                      ; the head pushed for DH: .sector recomputes it
    mov [dsk_bnc_bx], bx        ; the caller's ES:BX, as a far pointer
    mov [dsk_bnc_es], es        ; (offset first: .bcp's lds, .unbounce's les)
    mov [dsk_bnc_si], si        ; >= 1 here, so non-zero IS "bouncing"
%ifdef KERN_MEGA
    mov cx, es                  ; A BUFFER ABOVE 1MB (an LDT selector: a
    test cl, 4                  ; package placed high, its claims, a kernel
    jz .b1                      ; cache - KERN-MEGA-PLAN item 85) bounces a
    mov cx, [dsk_rah_bnc]       ; RUN, through the read-ahead's landing -
    jcxz .b1                    ; DSK_BNC_SECS page-safe sectors, scratch
    cmp bp, si                  ; between fills (14.167) - where a sector at
    jbe .bn1                    ; a time through dsk_secbuf cost a call, and
    mov bp, si                  ; on a floppy a revolution, per 512 bytes
.bn1:
    cmp bp, DSK_BNC_SECS        ; (BP >= 1: .runtrk's AX is the track's
    jbe .bnrun                  ; rest, capped by SI >= 1 - so a run of ONE
    mov bp, DSK_BNC_SECS        ; goes .bnrun's way as itself, the sector
    jmp short .bnrun            ; through dsk_secbuf)
.b1:
    mov bp, 1                   ; ONE sector: dsk_secbuf, which .bcp keys on
.bnrun:                         ; (one store and one copy for both, and the
    mov [dsk_bnc_n], bp         ; run's ES:BX chosen after it - kern_mega
    mov al, 0x03                ; size pass 3, -12)
    call .bcp                   ; a write's run (or sector) into its scratch
    push ss
    pop es                      ; ES:BX = LOW_SEG:dsk_secbuf...
    mov bx, dsk_secbuf
    cmp bp, 1
    je .bnone
    mov es, [dsk_rah_bnc]       ; ...or the landing, for a run
    xor bx, bx
.bnone:
    mov si, bp                  ; this run, then .success
%else
    mov al, 0x03
    call .bcp                   ; a write's sector into the scratch
    push ss
    pop es                      ; ES:BX = LOW_SEG:dsk_secbuf, the sector's
    mov bx, dsk_secbuf          ; new home for one pass
    mov si, 1                   ; this one sector, then .success
%endif
    jmp .nocache                ; NOT .sector: the cache missed this very LBA
                                ; one pass ago, and at SI = 1 its gate would
                                ; now FILL - re-entering dsk_xfer with
                                ; [dsk_bnc_si] set, whose .success would then
                                ; unbounce THIS transfer against its own state
.runok:
%ifdef FLOPPY_ONE
    mov bp, 1                   ; FLOPPY1=1: one sector a call, the pre-18.91
                                ; transfer, for A/B-ing this on real iron
%endif
%ifdef DSK_PMHD
    mov al, [dsk_unit]          ; A PICOMEM 2's DISK (SPEC.md 18.91.7): at
    cmp al, [dsk_pmhd]          ; most DSK_PMRUN sectors a call, IRQ0 masked
    jb .nopm                    ; for it, so no timer hook lands inside the
    cmp bp, DSK_PMRUN           ; card's copy wait - where its sound goes
    jbe .nopm                   ; silent - and the hook is held off a few ms
    mov bp, DSK_PMRUN           ; at most. AX is the run the track allowed,
.nopm:                          ; spent by now (the head is popped over it
%endif                          ; below). The mask is at .attempt, per call
    mov [dsk_run], bp
%ifdef DISK_COUNTERS
    add [dsk_dbg_sec], bp
    call dsk_dbg_class          ; ...and WHERE they went (SPEC.md 18.94.2)
%endif
    pop ax                      ; the head again...
    mov dh, al                  ; ...into DH at once: DX's high half is 0 (the
                                ; sector index is under 64) and only DL is
                                ; read below, so AL is free for the shift
    mov al, cl                  ; Cylinder bits 9:8 ride in CL bits 7:6
    mov cl, 6                   ; (SPEC.md 52.10.3) - the standard CHS packing,
    shl al, cl                  ; inert on a floppy where the byte is 0. The
                                ; count goes through CL because an 8086 has no
                                ; `shl reg, imm` other than 1
    or al, dl                   ; ...over the sector index, still 0-based
    inc ax                      ; (at most 0xFE before it: no carry out of AL)
    mov cl, al                  ; CL = sector (1-based) | cylinder high
    mov dl, [dsk_unit]          ; DL = THE ROW'S int 13h drive

    mov bp, 3                   ; attempts left at this run length
.attempt:
%ifdef DISK_COUNTERS
    inc word [dsk_dbg_i13]
    mov al, [dsk_run]           ; ...and the longest run anything managed
    xor ah, ah
    cmp ax, [dsk_dbg_max]
    jbe .dbgnomax
    mov [dsk_dbg_max], ax
.dbgnomax:
    push bx                     ; ...and the (LBA, run) of this very call, so
    mov bx, [dsk_dbg_tn]        ; a reader can see whether the SAME sectors
    cmp bx, DSK_DBG_TRC         ; are being fetched more than once - which is
    jae .dbgnotrc               ; the shape 148 sectors for a 32-sector file
    add bx, bx                  ; has, and which no total can distinguish
    add bx, bx                  ; from "reads too much"
    mov [ss:dsk_dbg_trc+bx], di ; DI is the LBA this pass is issuing - and
                                ; SS, because the ring is in LOW_SEG
    mov ah, [disk_drive]        ; ...and the run, which is at most 128 - so AL
    cmp byte [dsk_op], 0x03     ; holds it and AH is free for the VOLUME and,
    jne .dbgrd                  ; in its top bit, for WRITE. A simulation of a
    or ah, 0x80                 ; cache has to tell a read from a write and one
.dbgrd:                         ; volume from another
    mov [ss:dsk_dbg_trc+bx+2], ax
    xor ah, ah                  ; ...and AX goes back to the plain run
    inc word [dsk_dbg_tn]
.dbgnotrc:
    pop bx
%endif
    mov al, [disk_spt]          ; the FDC stops a multi-sector transfer at EOT
    mov [dsk_dpt+4], al         ; and the ROM's is 8 (SPEC.md 18.92) - so this
                                ; volume's real spt goes in before every call,
                                ; because the table is one and the mounted
                                ; volume is not
%ifdef DSK_PMHD
    cmp dl, [dsk_pmhd]          ; ...and IRQ0 masked on the card's disk for
    jb .nopmm                   ; EVERY call, a retry's as well (SPEC.md
    pushf                       ; 18.91.7): DL is the row's drive here on
    cli                         ; every pass, and the unmask below runs after
    in al, 0x21                 ; each one
    or al, 1
    out 0x21, al
    popf
.nopmm:
%endif
    mov ax, [dsk_run]           ; AL = the run (<= 128, so AH is 0)...
    mov ah, [dsk_op]            ; ...AH = 02 read / 03 write
    CURXFER_ON                   ; **THE ARROW MAY MOVE FROM HERE TO THE `iret`**
                                ; (SPEC.md 7.4). The bracket is the INSTRUCTION
                                ; and not the operation, which is the whole
                                ; safety argument: nothing between .attempt and
                                ; here draws, so no primitive of ours can be in
                                ; flight while the flag is set - and the CPU in
                                ; there is parked on IRQ6 waiting for DMA
                                ; (SPEC.md 15.3.8), so what the ISR spends is a
                                ; gap the machine was going to spend idle
%ifdef KERN_MEGA
    mov byte [mega_fdx], 1      ; kern_mega: this is a transfer the native
%endif                          ; floppy path may take (mega_fd13)
%ifdef KD_HMA
    call kdh_dptsync            ; kern_dos in the HMA: the BIOS reads int 1Eh's
%endif                          ; LOW copy, so the EOT above has to reach it
    int 0x13
%ifdef KERN_MEGA
    mov byte [mega_fdx], 0      ; (`mov` leaves CF alone)
%endif
    CURXFER_OFF                  ; `mov` leaves the flags alone, so int 13h's CF
%ifdef DSK_PMHD
    pushf                       ; ...and IRQ0 open again on the card's disk
    mov al, [dsk_unit]          ; (SPEC.md 18.91.7). AL only: a failure's
    cmp al, [dsk_pmhd]          ; status is AH, and a success's AL is never
    jb .nopu                    ; read (.ok below says why)
    cli                         ; (the popf below gives IF back)
    in al, 0x21
    and al, 0xFE
    out 0x21, al
.nopu:
    popf
%endif
    jnc .ok                     ; still reaches this branch
    mov [dsk_ioerr], ah         ; keep the status for diskw.inc's mapping
%ifdef DISK_COUNTERS
    call dsk_flrec              ; ...and the WHOLE transfer, for the cloner's
%endif                          ; toast (SPEC.md 18.99.10)
    cmp ah, 0x03
    je .wpfail                  ; write-protected: retrying cannot help (ZF=1
                                ; rides to a `jbe .fail` below, which takes it:
                                ; .fail itself is out of a byte's reach)
    ; **MEDIA CHANGED** (BR-16, SPEC.md 18.9.1): an AT BIOS's change line is
    ; the only hardware word that the disk was swapped, and a retry that
    ; succeeds throws it away - so a write would land on the NEW disk with
    ; the OLD disk's FAT. While MOUNTED, `shr` takes [dsk_mntok] 1 -> 0 with
    ; CF = 1 (which .wpfail's `jbe` takes): the gate shuts, the next operation
    ; remounts, and this one fails with 06h unretried. Inside a mount it is
    ; already 0, stays 0 with CF = 0, and the retry stands
    cmp ah, 0x06
    jne .retry
    shr byte [dsk_mntok], 1
    jc .wpfail                  ; (a `%ifndef DSK_PMHD` parity nop stood here,
                                ; the other half of these 11 bytes on the
                                ; kernels without DSK_PMHD: .success's `clc`
                                ; is that odd byte now - kernel size pass 21)
.retry:
%ifndef KD_BUILD                ; **A FAILING DISK SAYS SO** (SPEC.md 12.8.3.2).
    dec byte [sch_lock]         ; FPG_WARM counts sectors MOVED and a retry
    push cx                     ; moves none, so a one-sector read failing on
    mov cx, FPG_WARM            ; marginal media ground on for as long as its
    call KERNEL_SEG:fpg_busy    ; retries took with nothing on the glass - the
    pop cx                      ; field saw 30 seconds of it and took it for a
    inc byte [sch_lock]         ; hang. So a failure arms the chrome and the
%endif                          ; clock, as a stopped motor does (12.8.3.1):
                                ; outside the switch lock, as at the top; the
                                ; pin stays, and only ever refuses. EVERY
                                ; failure and not only the first: armed, it is
                                ; the call the top of this routine makes for
                                ; every transfer anyway (cur_busy and a
                                ; compare), so the `[fpg_on]` test that
                                ; skipped it bought nothing but its 7 bytes
    mov ah, 0x00                ; failed: reset the controller and retry
    mov dl, [dsk_unit]          ; the ROW's drive (SPEC.md 52.10.3): resetting
    CURXFER_ON                   ; ...and the arrow keeps moving through it too
    int 0x13                    ; drive 2 because the volume index is 2 resets
    CURXFER_OFF                  ; a floppy that is not in this transfer. A
                                ; reset on ageing media is where the machine
                                ; grinds longest, so it is the LAST place to
                                ; let the pointer die (SPEC.md 7.4.1)
%ifdef DISK_COUNTERS
    inc word [dsk_dbg_rst]
%endif
%ifdef KERN_BIG
    cmp byte [dsk_ioerr], 0x06  ; ...but not for MEDIA CHANGED inside a mount
    je .again                   ; (a mounted one failed above): it is every
%endif                          ; swap's first answer and not a failing disk
    cmp byte [dsk_rah_busy], DSK_RAH_SPEC
    je .wpfail                  ; A SPECULATIVE READ GETS ONE ATTEMPT (SPEC.md
                                ; 18.95.14): a read-ahead fill or the loader's
                                ; prefetch fails here, abandoned, and the real
                                ; read behind it runs this whole ladder for
                                ; the sectors it wants. Laddered, a failing
                                ; disk paid six failed calls for the guess and
                                ; six for the read. ZF = 1 rides .wpfail's
                                ; `jbe`; the reset above stays, so the real
                                ; read's first attempt meets a reset drive as
                                ; a retry does. Every OTHER reader that stands
                                ; the cache aside - the swap detector, the
                                ; cloner, the format probe - raises the byte
                                ; with `inc` to 1 and keeps its ladder
.again:
    dec bp
    jnz .attempt
    ; Three strikes at this run length. If it WAS a run, drop to a single
    ; sector and try again (SPEC.md 18.91): one bad sector must cost its own
    ; 512 bytes, not the seven good ones beside it. The retry unit widened
    ; with the transfer, so the fallback is what keeps ageing media readable.
    cmp word [dsk_run], 1
.wpfail:
    jbe .fail                   ; already per-sector: unrecoverable
    mov word [dsk_run], 1
    mov bp, 3
    jmp .attempt                ; NOT `jmp short`: SPEC.md 7.4.1's two stores
                                ; put .attempt out of a byte's reach on the
                                ; DISKCNT=1 build, whose counters sit in this
                                ; same loop - and a knob nothing ships is a
                                ; build only test-full compiles, so it fails
                                ; for somebody else. Written plainly, this
                                ; grows a byte rather than failing to
                                ; assemble (fprog.inc's idiom, for its reason)
    nop                         ; PARITY, never executed: the speculative
                                ; read's 7-byte test above is odd (kern_big:
                                ; its 06h test's 7, BR-16's 14 at the cache
                                ; gate and three relaxed jumps, 23), and .ok,
                                ; the run loop and the hot routines behind
                                ; it (dsk_runcap, dsk_next_clus_x) keep the
                                ; parity they were measured at (t_hotpar)
.ok:
    ; CF=0 IS the BIOS saying the whole request completed, and AL is not.
    ;
    ; This used to advance by AL, on the reasoning that a real BIOS reports
    ; what the FDC really moved and a multi-sector read terminated early comes
    ; back CF=0 and SHORT. That reasoning is sound and the case never
    ; occurred; what happens instead on the IBM 5150 is that a nine-sector
    ; read MOVES ALL NINE and answers AL = 1. Believing it, dsk_xfer advanced
    ; one sector and re-asked for the other eight, then seven, then six - the
    ; DATA stayed correct, because the sectors it re-read were the sectors it
    ; had already read, and CF stayed 0 and nothing retried - so the only
    ; symptom was that every sector cost its own revolution. Measured: a 16KB
    ; file is 32 sectors and cost 34 int 13h calls with a run sum of 148
    ; (PERFORMANCE.md Part 9 Set 16, docs/FIELD-NOTES.md 7). It is also why
    ; 18.91's batching measured SLOWER than one-sector-per-call on that
    ; machine: the same call count plus the run arithmetic, for nothing.
    ;
    ; SeaBIOS returns the full count, so QEMU can show none of it, and the
    ; trace of (LBA, run) pairs that 18.94 publishes is what made it visible.
    ;
    ; `make DISKAL=1` restores the old behaviour, for A/B-ing this on iron.
%ifdef DISK_TRUST_AL
    xor ah, ah
    or al, al
    jnz .moved
    mov al, 1                   ; a BIOS answering 0 with CF=0 is trusted for
                                ; one sector: the loop must always progress
.moved:
    cmp ax, [dsk_run]
    jbe .count
%endif
    mov ax, [dsk_run]           ; the whole run: CF=0 is the contract
.count:
    mov cx, ax                  ; the boot bar counts SECTORS, and a call now
%ifndef KD_BUILD                ; (kern_dos has no bars: SPLCALL is empty
                                ; there and fpg_step a bare `ret`)
    cmp word [spl_fseg], 0      ; ...BUT ASKED ONCE A RUN FIRST (SPEC.md
    jne .notch                  ; 18.91.6): with neither bar live - the
    cmp word [fpg_total], 0     ; splash gone (SPLCALL's own test) and no
    je .notched                 ; scale armed (fpg_step's) - every pass below
%ifdef FPG_OPS
    cmp byte [dsk_rah_busy], 0  ; ...AND NOT FOR A READ-AHEAD FILL (SPEC.md
    jne .notched                ; 12.8.2): it reads the track's speculative
                                ; tail too, and the caller's own sectors are
                                ; stepped again when the cache serves them -
                                ; so a run of small files counted twice and a
                                ; whole-operation bar (12.8.8) hit 100% early
    call dsk_fpgdata            ; ...NOR THE FAT OR THE ROOT DIRECTORY: on a
    jc .notched                 ; volume whose free space is scattered, the
                                ; free-cluster search and the freeing of an
                                ; overwritten file's chain are FAT traffic
                                ; inside every write's phase - 2,201 steps
                                ; against a 1,530 scale on a disk three
                                ; installs old, where a fresh one took 1,502
%endif
                                ; is two calls answering "not armed": 5.2% of
                                ; a bracketed 32 KB read on an XT, measured
                                ; (DISK-CPU-PLAN 7.4). CX is left holding the
                                ; run, and .sector writes it before it reads it
%endif
.notch:                         ; carries a run of them (SPEC.md 18.91) - so
    SPLCALL splf_step               ; it is stepped per sector rather than per
    mov bp, fpg_step
    call ct_cw_mem_disp         ; call, or the bar would under-count exactly
    loop .notch                 ; as far as the batching won. BOTH preserve
                                ; every register and the flags - CX is this
                                ; loop's counter and CF is dsk_xfer's answer
                                ; in flight - and both are a compare and a
                                ; return when their bar is not on screen:
                                ; spl_step after spl_finish (SPEC.md 15.3),
                                ; fpg_step whenever no file operation armed
                                ; it (SPEC.md 12.8). The two are never both
                                ; live, the splash owning the screen being
                                ; one of the things fpg_begin refuses on.
.notched:
    add di, ax                  ; next LBA...
%ifdef OS88_BIGVOL
    adc word [dsk_lbahi], 0     ; ...carrying into its high word (18.7.5)
%endif
    sub si, ax                  ; sectors still wanted
    mov cl, 9
    shl ax, cl                  ; run * 512...
    add bx, ax                  ; ...advances the destination
    jmp .sector

%ifdef KERN_MEGA
; --- .drvhi: DSV_BLK for a buffer that is an LDT SELECTOR (KERN-MEGA-PLAN
; 14.167). in: DX:BX the caller's buffer, CX sectors, DI:SI the LBA, AX and
; BP the block call's (AH the handle, AL 0 read / 1 write). Out: CF and AL,
; the driver's. Clobbers the rest - .drv reloads what it needs.
;
; A DRIVER THAT SAYS BLKCAP_SEL GETS THE SELECTOR AS IT IS: HDD.DRV's rung 1
; is `rep insw` through ES, which a selector above 1MB serves exactly as a
; segment does, so a run goes to the drive as ONE command with no copy at
; all. Its answer 09h - "no transfer I have can reach this buffer", rung 0's
; for a buffer above 1MB, which the ROM's DMA cannot address - has moved
; nothing, and is the one answer that falls through to the bounce. Every
; other driver's block call is BOUNCED, a RUN at a time through the landing
; ([dsk_rah_bnc], DSK_BNC_SECS page-safe sectors), and a sector at a time
; through dsk_secbuf only when no landing could be had (dsk_bnc_want). It
; was a sector a call through dsk_secbuf for every driver - one IDE command
; per 512 bytes on rung 1, one reflected int 13h (a CPU reset on a 286) per
; 512 bytes on rung 0. The copier is .bcp, the BIOS bounce's own.
.drvhi:
    push ax
    push di
    push es
    mov al, [drv_blkcls]
    call drv_cls_svc_x          ; CLSCF: .drv read BP off this same class's table
    test byte [es:di+DSV_CAPS], BLKCAP_SEL
    pop es                      ; (pop writes no flag)
    pop di
    pop ax
    jz .dhbnc
    push ax
    call .dhcl                  ; the selector, as it is
    jnc .dhdrop                 ; moved: CF = 0 out
    cmp al, 0x09                ; ...or refused before a sector moved
    jne .dhbad
    pop ax                      ; the block call's AX back: bounce it
.dhbnc:
.dhl:
    jcxz .dhok
    push ax                     ; (DI:SI and BP ride through .bcp and .dhcl,
    push bx                     ; which keep them: kern_mega size pass 3, -9)
    push cx
    push dx
    mov [dsk_bnc_bx], bx        ; the caller's run, as .bcp reads it
    mov [dsk_bnc_es], dx        ; ([dsk_bnc_si] stays 0: nothing is
    mov bx, 1                   ; "bouncing" for .unbounce or .fail)
    cmp word [dsk_rah_bnc], 0
    je .dhn                     ; no landing: one sector, dsk_secbuf
    mov bx, cx
    cmp bx, DSK_BNC_SECS
    jbe .dhn
    mov bx, DSK_BNC_SECS
.dhn:
    mov [dsk_bnc_n], bx         ; 1 = dsk_secbuf, more = the landing (.bcp)
    push ax
    mov al, 0x03
    call .bcp                   ; a write's run into the scratch
    pop ax
    mov cx, bx
    mov dx, ss
    mov bx, dsk_secbuf
    cmp cx, 1
    je .dhgo
    mov dx, [dsk_rah_bnc]
    xor bx, bx
.dhgo:
    call .dhcl
    jc .dhfail
    mov al, 0x02
    call .bcp                   ; a read's run out to the caller
    pop dx
    pop cx
    pop bx
    mov ax, [dsk_bnc_n]         ; n sectors done: the count, the LBA and
    sub cx, ax                  ; the offset move (n <= 127, so n x 512
    add si, ax                  ; is a word: x 2 into BH)
    adc di, 0
    shl al, 1
    add bh, al
    pop ax                      ; the block call's AX, banked at the top
    jmp short .dhl
.dhfail:
    pop dx
    pop cx
    pop bx
.dhbad:
    pop bx                      ; the banked AX, dropped: AL is the status
    stc
    ret
.dhdrop:
    pop bx                      ; (CF = 0 from the `jnc`: pop writes none)
    ret
.dhcl:                          ; DSV_BLK with every register but AX and the
    push bx                     ; flags kept: a driver's block verb owns them
    push cx
    push dx
    push si
    push di
    push bp
    call drv_blk_call_x
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret
.dhok:
    clc
    ret
%endif
%if %isdef(OS88_DRIVERS) && !%isdef(KERN_MEGA)
; --- .drvcut: DSV_BLK for a run, CUT at a sector a 64KB page crosses --------
; (SPEC.md 18.91.4.1) in: DX:BX the caller's buffer, CX sectors, DI:SI the
; LBA, BP the driver's DSV_BLK; [dsk_op]/[dsk_unit] say what AX is. Out: CF
; and AL, the driver's. Clobbers the rest - .drv reloads what it needs. A
; driver bounds its runs at the page but cannot make a run of a sector that
; STRADDLES one, which only an unaligned buffer has: that sector goes through
; dsk_secbuf on its own, as dsk_xfer's .bounce does for a BIOS volume - and
; through .bounce's own copier, .bcp (kernel size pass 17: .dhcp, a second
; copier, was assembled on kern_big for this one sector).
.drvcut:
    jcxz .dcok                  ; all of it moved
    call .dcn                   ; AX = sectors that may go as they are
    or ax, ax
    jz .dcone                   ; ...none: the first one straddles
    call .dcall                 ; CX = AX of them, the caller's buffer
    jc .dcret
    call .dcn                   ; the same inputs, so the same AX
.dcadv:
    sub cx, ax                  ; AX sectors done: the count, the LBA and
    add si, ax                  ; the SEGMENT move - not BX, which would wrap
    adc di, 0
    push cx
    mov cl, 5
    shl ax, cl                  ; x 32 paragraphs
    pop cx
    add dx, ax
    jmp short .drvcut
.dcone:                         ; THE STRADDLER, through dsk_secbuf by .bcp,
    mov [dsk_bnc_bx], bx        ; which reads the caller's sector as this far
    mov [dsk_bnc_es], dx        ; pointer. [dsk_bnc_si] stays 0: nothing is
    push es                     ; "bouncing" for .unbounce or .fail to see.
    push cx                     ; .bcp spends ES and CX
    mov al, 0x03
    call .bcp                   ; a write's sector into the scratch
    push dx
    push bx
    mov dx, ss
    mov bx, dsk_secbuf
    mov ax, 1                   ; one sector, from the scratch
    call .dcall
    pop bx
    pop dx
    jc .dcput                   ; (pop writes no flag)
    mov al, 0x02
    call .bcp                   ; a read's sector out to the caller: CF = 0
.dcput:                         ; either way, .bcp's compare being 2 - 2 or
    pop cx                      ; 3 - 2
    pop es
    jc .dcret
    mov ax, 1
    jmp short .dcadv
.dcok:
    clc                         ; (.dcadv's `add` may have left a carry)
.dcret:
    ret
.dcall:                         ; AX sectors of DX:BX through the driver,
    push cx                     ; everything but AX and the flags kept
    push dx
    push bx
    push si
    push di
    push bp
    mov cx, ax
    mov ah, [dsk_unit]
    mov al, [dsk_op]
    sub al, 2                   ; 0 read / 1 write, as .drv built it
    call drv_blk_call_x
    pop bp
    pop di
    pop si
    pop bx
    pop dx
    pop cx
    ret
.dcn:                           ; in DX:BX, CX -> AX = the sectors before the
    push cx                     ; one a page boundary crosses (CX if none)
    mov ax, dx
    mov cl, 4
    shl ax, cl
    pop cx
    add ax, bx                  ; the physical address's low 16 bits
    neg ax                      ; ...and the bytes left in its page
    test ax, 511
    jz .dcnall                  ; 512-aligned: no sector can straddle
    mov al, ah                  ; / 512, which is AH / 2 - under 128, so
    shr al, 1                   ; cbw is AH = 0 (kernel size pass 17: `mov
    cbw                         ; cl, 9 / shr ax, cl` and its CX bank)
    cmp ax, cx
    jb .dcnr
.dcnall:
    mov ax, cx
.dcnr:
    ret
%endif
.bcp:                           ; AL = the op that copies at this end
    cmp [dsk_op], al
    jne .bret
    push ds
    push si
    push di
%ifdef KERN_MEGA
    mov ch, [dsk_bnc_n]         ; a RUN through the landing (item 85), x 256
    mov cl, 0                   ; words - n <= DSK_BNC_SECS, so a byte - and
    cmp ch, 1                   ; ONE is the one sector through dsk_secbuf,
    je .bsec                    ; whose 256 that already is (kern_mega size
    mov es, [dsk_rah_bnc]       ; pass 3, -5)
    xor di, di
    jmp short .bsrc
.bsec:
%endif
    push ss
    pop es
    mov di, dsk_secbuf          ; ES:DI = the scratch...
%ifdef KERN_MEGA
.bsrc:
%endif
    lds si, [dsk_bnc_bx]        ; ...DS:SI = the caller's sector (no kernel
    cmp al, 0x02                ; variable is read until the pop)
    jne .bgo
    push ds                     ; a read goes the other way
    push es
    pop ds
    pop es
    xchg si, di
.bgo:
%ifndef KERN_MEGA
    mov cx, 256
%endif
    cld
    rep movsw
    pop di
    pop si
    pop ds
.bret:
    ret

.fail:
    xor ax, ax                  ; a bounced sector that failed: the flag goes
    xchg ax, [dsk_bnc_si]       ; down and the caller's ES goes back (the
    or ax, ax                   ; frame restores the rest, AX among it)
    jz .fnb
    mov es, [dsk_bnc_es]
.fnb:
    call dsk_bpb_bank_zap       ; an I/O error is exactly the shape "this is
    stc                         ; not the disk you think it is" arrives in
.out:
%ifdef OS88_BIGVOL
    mov word [dsk_lbahi], 0     ; SPENT, on every path out (SPEC.md 18.7.5):
                                ; the next transfer is metadata unless its
%endif                          ; caller arms it again. `mov` leaves CF alone
%ifdef OS88_COMPACT
    pop word [mem_pinseg]       ; the destination is nobody's again - or the
%endif
    dec byte [sch_lock]         ; outer pin's (dec and pop leave CF alone, and
    jmp kretc_bp

%ifdef OS88_IMG
; --- .img: a MOUNTED IMAGE's transfer (SPEC.md 18.101) -----------------------
; in:  DI = the image-relative LBA, SI = the count, ES:BX = the buffer,
;      [dsk_op] = 02h/03h, [disk_drive] = the image's volume
;
; Each run-sized piece goes back through dsk_xfer ITSELF on the host volume,
; with the host's volume index and geometry swapped into disk_drive/disk_spt/
; disk_heads for the length of that one call - the re-entry SPEC.md 18.95's
; cache fill already makes, and the bank DISKOPS.DRV's Write Img already makes
; (SPEC.md 18.99.8). So the host's partition base, CHS, DMA-page bounce, EOT,
; head-crossing run and retries are all the ordinary transfer's, and nothing
; here knows what kind of disk the host is.
;
; Safe to re-enter from here: the outer call has its lock and its pin (both
; NESTED), and from .drv onwards it reads only [dsk_bnc_si] (0 after any inner
; call) on its way to .success or .fail. The inner .out zeroes [dsk_lbahi],
; which this level never needs: an image is under 32MB.
;
; Image reads skip SPEC.md 18.95's cache - [dsk_vkind] is the image mount's
; DVK_DRV - and image WRITES drop the host's slots over the sectors written,
; by host volume and host LBA, so a host-side read of the file stays honest.
; -----------------------------------------------------------------------------
.img:                           ; DX = the claim, off the row (above), and it
                                ; STAYS in DX for every piece and both swaps:
                                ; nothing below writes DX, and the inner
                                ; dsk_xfer banks it (kentc_bp) - so it needs
                                ; no cell (kernel size pass 12: it had one)
%ifdef OS88_COMPACT
    push word [mem_pinimg]      ; ...AND SO IT MAY NOT MOVE while we hold it
    mov [mem_pinimg], dx        ; (NO-PINNING-PLAN K2): the claim is movable
%endif                          ; now, and the host's transfer below can claim.
                                ; NESTED, for DISKOPS.DRV's own pin around it
.ipiece:                        ; a count of 0 takes one pass that moves
    push es                     ; nothing (CX = 0 below), as .sector's would
    mov es, dx
    mov bp, IMG_TAB
.ifind:
    cmp di, [es:bp+IMG_REC]     ; below the NEXT run's first sector?
    jb .ihit
    add bp, IMG_REC
    cmp bp, [es:IMG_END]
    jb .ifind
    mov al, 0x04                ; past the image's end: a corrupt LBA, which
.iref:                          ; fails here as it would on a real disk - and
    mov [dsk_ioerr], al         ; SAYS so, int 13h's SECTOR NOT FOUND, where
                                ; [dsk_ioerr] was the last transfer's (kernel
    pop es                      ; size pass 12, 0 bytes: the write refusal's
    stc                         ; store is this one now) - a REFUSAL, for:
.ijf:                           ; BOTH EXITS, CF = 1 failed and CF = 0 done:
    pop word [mem_pinimg]       ; the pin back as we found it (pop writes no
    jc .fail                    ; flag). One pop and not one per exit, and the
    jmp .out                    ; done one is short from here where it was not
                                ; from the loop's foot (kernel size pass 14,
                                ; -3: 19 cycles more on a done transfer, which
                                ; is a run of whole int 13h calls). OS88_IMG
                                ; is kern_big's alone, so the pin always is
.ihit:
    mov al, [dsk_op]            ; IMG_FLG is a mask of the int 13h functions
    test [es:IMG_FLG], al       ; this image REFUSES: IMGF_RO is bit 0, set
    jnz .iref                   ; in 03h (write) and clear in 02h (read) -
                                ; 03h, write-protected in int 13h's own word,
                                ; so every caller already says the right thing
    mov cx, [es:bp+IMG_REC]
    sub cx, di                  ; CX = sectors left in this run...
    cmp cx, si
    jbe .icnt
    mov cx, si                  ; ...or all that were asked for
.icnt:
    mov ax, di                  ; the run's dword is BIASED - its host LBA
    add ax, [es:bp+2]           ; minus its first image sector (clo_mruns) -
    mov bp, [es:bp+4]           ; so BP:AX = the host-relative LBA is DI plus
    adc bp, 0                   ; it, 32-bit (`mov` writes no flag). BP is
    mov [dsk_lbahi], bp         ; free from here, and the swap spends it
    pop es
    call dsk_img_swap           ; the HOST's volume and geometry in
    call dsk_rah_wr             ; the host's cache over these sectors, keyed
                                ; by the host volume - on a READ too, where
                                ; dropping a slot costs nothing but the slot:
                                ; an image read is never cached, and the test
                                ; that would spare it is seven bytes
    call dsk_xfer               ; preserves everything but CF
    call dsk_img_swap           ; ...and the image's back. CF survives it
    jc .ijf                     ; [dsk_ioerr] is the host's answer
    add di, cx
    sub si, cx
    xchg cl, ch                 ; CX = count * 256, CH having been 0...
    shl ch, 1                   ; ...* 512: a piece is inside one caller
    add bx, cx                  ; buffer, so count < 128
    or si, si
    jnz .ipiece
    jmp short .ijf              ; CF = 0 off the `or`, and .success's one test
                                ; - [dsk_bnc_si] - is 0 by the note above, so
                                ; it is skipped rather than taken
%ifndef OS88_DRIVERS            ; (kern_big's went with kernel size pass 19's
    nop                         ; odd +3 at .drv's in-place read - a pad
%endif                          ; moved to disk_mount_x's OS88_REDIR arm)
                                ; PARITY PAD, never executed: the exits above
                                ; are 3 bytes shorter, and dsk_runcap and
                                ; dsk_next_clus_x keep an EVEN shift
                                ; (t_hotpar.py). DSK_PMHD's bytes in dsk_xfer
                                ; are 51 since its mask moved to .attempt -
                                ; odd, the `jmp .attempt` relaxing to near
                                ; among them - and the media-changed test's
                                ; 11 (BR-16) are the other odd half, so the
                                ; second pad that stood here was that test's
                                ; own, on the kernels WITHOUT DSK_PMHD - and
                                ; is .success's `clc` now (kernel size pass
                                ; 21): those kernels lost both odd bytes



%ifdef FPG_OPS
; dsk_fpgdata - CF = 1 when the run at volume LBA DI is the FAT or the root
; directory, which a file operation's bar does not count (SPEC.md 12.8.8):
; dsk_dbg_class's own boundary, [dsk_datalba]. Everything else preserved
dsk_fpgdata:
%ifdef OS88_FAT32
    push ax                     ; FAT32's FAT CAN be that far in (19.12.2):
    mov ax, [dsk_lbahi]         ; the boundary is the whole dword, high
    cmp ax, [dsk_datalbh]       ; words first - and ONE compare for every
    pop ax                      ; type: [dsk_datalbh] is 0 on any volume
    jne .r                      ; that is not FAT32 (disk_mount_x zeroes it
                                ; with [dsk_fattype], and only .f32 writes
                                ; it), so a high word past 0 is data there,
                                ; CF = 0, as `cmp [dsk_lbahi], 1` said it
                                ; (kern_mega size pass 3, -16). CF = 1 below
                                ; the data area, 0 above it (`pop` writes no
                                ; flag)
%elifdef OS88_BIGVOL
    cmp word [dsk_lbahi], 1     ; past the first 64K sectors is data: CF = 0
    jnc .r                      ; there (no FAT is that far in)
%endif
    cmp di, [dsk_datalba]       ; CF = 1: below the data area
.r:
    ret
%endif

; dsk_img_swap - disk_drive/disk_spt/disk_heads <-> the first five bytes of
; the image claim at DX. CF preserved - mov, xchg, push, pop, dec and jns
; leave it alone, which is what lets the caller test the inner CF after it -
; and every register but BP, which .img is done with by both of its calls.
; (Indexed by BX it is a byte shorter and keeps BP, and it puts the 76
; routines after it at an ODD shift: dsk_runcap and the FAT walk are there.)
dsk_img_swap:
    push es
    push ax
    mov es, dx
    mov bp, 4
.l:
    mov al, [es:bp]
    xchg al, [ds:bp+disk_drive]
    mov [es:bp], al
    dec bp
    jns .l
    pop ax
    pop es
    ret
%if disk_spt - disk_drive != 1 || disk_heads - disk_spt != 2
  %error "dsk_img_swap trades disk_drive, disk_spt and disk_heads as five ADJACENT bytes in that order (SPEC.md 18.101)"
%endif
%endif

; -----------------------------------------------------------------------------
; dsk_runcap - cap a transfer run to what the BUFFER allows (SPEC.md 18.91)
; in:  BP = the run the track and the caller allow, ES:BX = the buffer
; out: BP = that, capped by the 64KB DMA page and by BX's own 16 bits; 0 =
;      not even one sector fits the page (an unaligned base at its edge)
; clobbers: BP (the output), flags - and AX but on kern_mega, whose bounce
;      reads the run the track allowed back out of it; dsk_xfer, the one
;      caller, otherwise pops AX over it on both ways out (kernel size pass
;      20, -2 and ~27 clocks a run)
;
; Two limits, and the first is the one this optimisation INTRODUCES: a single
; 512-aligned sector cannot straddle a 64KB physical page, a run can, and the
; DMA controller answers a straddle with error 09h - the transfer-side twin of
; mem_claim_dma's rule (SPEC.md 50.3). The second is that the BIOS advances
; ES:BX itself and must not wrap it.
;
; Both are "bytes left before a 16-bit quantity wraps", which is its own
; negation - and a value that is already at the boundary negates to 0, which
; means a WHOLE window (128 sectors) and not none. So the negation is taken
; as SEVENTEEN bits: `neg` sets CF exactly when its operand was non-zero, so
; `cmc` makes CF the 65,536s bit of 65,536 - x, `rcr` brings it in at the top
; of the halved value, and eight more shifts finish the /512. No zero test and
; no branch: 4 bytes and ~19 clocks fewer a limit than the jz/128 arms were.
; -----------------------------------------------------------------------------
dsk_runcap:
%ifdef KERN_MEGA
    push ax
%endif
    push cx
    push dx
    mov ax, es                  ; the low 16 bits of the physical address:
%ifdef HMA_DRV
    cmp ax, DRV_HMA_SEG         ; A BUFFER IN THE HMA IS NEVER A DMA TARGET
    jae .hma                    ; (docs/plans/HMA-PLAN.md 5) - below
%endif
%ifdef KERN_MEGA
    cmp byte [mega_on], 0       ; IN PROTECTED MODE A SELECTOR IS NOT A
    je .seg                     ; SEGMENT: the page math is on its
                                ; descriptor's BASE - the scratch ones the
                                ; file doors load (ODD, SLD) and every
    call MEGA_SEL_CODE:mega_selbasef ; claim's value in protected mode
    cmp dx, 0x0F                ; (KERN-MEGA-MEMORY-PLAN MC7.4). Above 1MB (a
    ja .hi                      ; window, a pool claim) the ROM's int 13h
    jmp short .lin              ; cannot reach it at all: 0 bounces it...
.seg:
%endif
    mov cl, 4                   ; the carry out of this is the page number,
    shl ax, cl                  ; which is exactly what we do not want
%ifdef KERN_MEGA
.lin:
%endif
    add ax, bx
    neg ax                      ; bytes to the next 64KB page, 17 bits wide:
    cmc                         ; CF = 1 only when page-aligned (the whole
    rcr ax, 1                   ; page is ours)...
    mov cl, 8
    shr ax, cl                  ; ...so whole sectors to the page end, 1..128
    mov dx, bx                  ; the same sum for BX alone
    neg dx
    cmc
    rcr dx, 1
    shr dx, cl                  ; (CL is still 8)
    cmp dx, ax
    jae .capped
    mov ax, dx                  ; whichever bites first
.capped:
    cmp ax, bp                  ; 0 only from a base that is NOT 512-aligned
                                ; with under a sector to the page end: BP = 0
                                ; then, and dsk_xfer bounces that one sector
                                ; through dsk_secbuf (SPEC.md 18.91.4)
    jae .out                    ; the track was the tighter bound
    mov bp, ax
.out:
    pop dx
    pop cx
%ifdef KERN_MEGA
    pop ax
%endif
    ret
%ifdef HMA_DRV
 %define DSK_RCHMA
%endif
%ifdef KERN_MEGA
 %define DSK_RCHMA
%endif
%ifdef DSK_RCHMA
%ifdef KERN_MEGA
.hi:                            ; ...BUT A FLOPPY'S 8237 CAN (KERN-MEGA-PLAN
    or dh, dh                   ; 14.156): mega_fd13 programs all 24 bits,
    jnz .hma                    ; so below 16MB a run into a pool claim goes
    cmp byte [dsk_unit], 1      ; native as one track - the page math on its
    ja .hma                     ; linear base - and a call the native path
    cmp byte [mega_fdoff], 0    ; hands back is bounced by mega_svc itself
    je .lin                     ; (mega_hibnc). Bounced here, nine sectors a
%endif                          ; call missed a revolution each: 22 kHz ran dry
.hma:                           ; ...the IBM AT's diskette code keeps four
    xor bp, bp                  ; page bits, so a transfer there lands under
    jmp short .out              ; 1MB. 0 bounces it through dsk_secbuf, a
%endif                          ; sector a call. OUT OF LINE so the heap's
                                ; buffer - every run on most machines - takes
                                ; the `jae` untaken: 4 clocks, not 16

; =============================================================================
; The volume table (SPEC.md 18.7)
; =============================================================================

; -----------------------------------------------------------------------------
; dsk_vol_row - a volume index's row
; in:  BL = volume index
; out: CF = 0 and BX = the row; CF = 1 = out of range or a free row
; clobbers: BX (the output), flags
; -----------------------------------------------------------------------------
; dsk_vol_row_dl: the same, with the `mov bl, dl` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
dsk_vol_row_dl:
    mov bl, dl
dsk_vol_row_x:
    call dsk_vol_slot_x
    jc .out                     ; the slot already left BX = 0 and CF = 1
    cmp byte [bx+DV_KIND], DVK_FREE
    je dsk_vol_slot_x.bad       ; ...and a free row is answered the same way,
    clc                         ; by the slot's own `xor bx, bx / stc / ret`
.out:                           ; (kernel size pass 21, -3)
    ret

; -----------------------------------------------------------------------------
; dsk_boot_from - adopt the volume the boot sector loaded us from
; in:  DL = the BIOS drive it read with; BX:CX = the partition base on a
;      hard-disk boot (boot/boothd.asm sets them); on a floppy boot they are
;      stage 2's residue, and the floppy arm never reads them
; out: nothing; every register preserved
;
; Called from kmain before anything touches a disk (SPEC.md 52.10.3).
;
; A FLOPPY BOOT IS ALMOST NOTHING: for units 0 and 1 the unit IS the volume
; index - a live row whose unit matches - so this stores the byte drv_mounted
; was hardcoding and returns. It is not true of a unit above 1 and the arm
; used to assume it was (SPEC.md 18.7.1.1), so the store is now behind a look
; at the row it is about to name. Still the common path, still free.
;
; A HARD DISK BOOT claims the first free row for the partition, as DVK_BIOS -
; the transport really is the BIOS, which is the entire point: rung 0 answers
; for drive 80h with no driver in the machine, so the kernel can read
; SYSTEM.CFG and load HDD.DRV off the very volume the driver would otherwise
; have been needed to reach.
;
; The label is left EMPTY so desk_caprect derives one from the index, which
; is the same courtesy dsk_vol_add extends a driver: the drive letter is the
; kernel's to assign (SPEC.md 52.4) and this row has no more right to name
; itself than a driver's does.
;
; DV_SECS is left 0 - "unknown" - because the boot sector does not know it and
; could not tell us in the registers it has. Rule 13's replacement reads that
; word, and 0 means it does not run; what stands in its place for this volume
; is rule 16, which proves the declared FAT covers its own cluster count. The
; row is describing a volume the machine has just successfully read a kernel
; out of, which is a stronger statement than any of the bounds would make.
; -----------------------------------------------------------------------------
%ifndef KD_BUILD                    ; **THE BOOT OVERLAY IS NOT IN kern_dos**
                                    ; (SPEC.md 96.43.2): there is no kmain to
                                    ; run it, the DPT arrives in the launch
                                    ; block (96.40.2) and the volume the
                                    ; program came off is named rather than
                                    ; enumerated - so nothing in that root
                                    ; calls one of these and they are 762
                                    ; bytes of a build whose every byte is a
                                    ; byte off the DOS program
section .ovl                  ; THE BOOT OVERLAY (SPEC.md 2.5.2,
                                ; docs/plans/LAST-DROP-BYTES.md row 4): which volume
                                ; the machine came off, asked once by kmain
                                ; from the registers the boot sector left.
                                ; dsk_bootltr goes with it - it is this
                                ; body's only caller's only callee, and its
                                ; work (stamping the letter into three fixed
                                ; messages) is done once and stays done
dsk_boot_from_x:
    push ax
    push bx
    push si
    test dl, 0x80
    jnz .hard

    ; --- A FLOPPY BOOT, AND DL IS A BIOS UNIT (SPEC.md 18.7.1.1) ------------
    ; It is a volume index as well for units 0 and 1 and for nothing else:
    ; row 2 is C:, reserved for the hard disk, and dsk_flop_add skips it, so
    ; a third drive is unit 2 at volume 3 and `mov [dsk_bootvol], dl` named a
    ; DVK_FREE row. `boot/boot.asm`'s range check passes 0..3 - a unit above
    ; 3 is not a drive that sector can have come from and 2 and 3 are - so
    ; the contract that arm was written against ("DL is 0 or 1") was never
    ; enforced anywhere.
    ;
    ; So NAME A ROW THAT EXISTS. Rows 0 and 1 are live from the initialiser
    ; here and every other one is free, so this asks exactly "is DL a volume
    ; index too" - written as that question rather than as `cmp dl, 1`, which
    ; would be the same answer for a reason that could go stale.
    mov bl, dl
    xor bh, bh
    add bx, bx                  ; DV_SIZE = 16: the index to a row, four
    add bx, bx                  ; doublings rather than `shl bx, cl`, because
    add bx, bx                  ; CX is the caller's partition base and this
    add bx, bx                  ; routine preserves every register it is given
    cmp bx, DVOL_MAX*DV_SIZE
    jae .nota                   ; past the table entirely
    cmp byte [bx+dsk_vtab+DV_KIND], DVK_FREE
    je .nota                    ; ...or a row nothing has claimed
    mov [dsk_bootvol], dl
    jmp short .out
.nota:
    ; **BOOTING FROM AN EXTERNAL FLOPPY IS NOT SUPPORTED** (18.7.1.1): getting
    ; it right means claiming the drive's row here, which is desk_init's job
    ; three phases later. A: is what the out-of-range arm already chose and it
    ; names a volume that is there.
    mov byte [dsk_bootvol], 0
    jmp short .out
.hard:
    mov si, bx                  ; the base is banked BEFORE BX becomes the row
                                ; walker - SI:CX for the rest of the routine

    ; --- the drive's geometry, while we still know which drive it is --------
    ; int 13h AH=08h: every CHS read of this volume needs a geometry, and the
    ; FIRST of them fetches the BPB, so it cannot come from there.
    ; boot/boothd.asm NO LONGER asks this question - since FIELD-NOTES 33 it
    ; reads with the BPB's own spt/heads - so where the two differ this read
    ; is the one that disagrees. AH=08h spends BX, CX, DX, DI and ES, so
    ; everything live crosses it on the stack.
    push cx
    push dx
    push di
    push es
    mov ah, 0x08
    int 0x13
    jc .nogeom
    and cl, 0x3F                ; sectors per track, bits 0..5
    xor ch, ch
    jcxz .nogeom                ; a zero would divide by zero in dsk_xfer
    mov [dsk_bootspt], cx
    mov al, dh                  ; heads = last head + 1
    xor ah, ah
    inc ax
    jz .nogeom                  ; DH = 0FFh is not a geometry
    mov [dsk_boothds], ax
.nogeom:
    pop es
    pop di
    pop dx
    pop cx
%ifdef DSK_HCYLPROBE
    call dsk_hcyl_probe         ; may one call cross a head? (18.91.5)
%endif

    mov bx, dsk_vtab + 2*DV_SIZE    ; the row walks, as dsk_vol_add's does -
                                ; and from row 2, which at THIS point in kmain
                                ; is always free, so a boot partition is
                                ; always C:. That used to be a happy accident
                                ; of the call order; SPEC.md 18.7.1 makes it
                                ; the rule, and dsk_flop_add now skips row 2
                                ; so a floppy cannot take it first. Do not
                                ; "tidy" this to scan from 0: rows 0 and 1
                                ; are the floppies' by that same rule
.scan:
    cmp bx, dsk_vtab + DVOL_MAX*DV_SIZE
    jae .out                    ; no free row cannot happen at boot, nothing
                                ; having run - but a scan that falls off its
                                ; own table must not write past the end of it
    cmp byte [bx+DV_KIND], DVK_FREE
    je .got
    add bx, DV_SIZE
    jmp short .scan
.got:
    mov [bx+DV_UNIT], dl
    and word [bx+DV_SECS], 0    ; unknown - see the header
    mov byte [bx+DV_FLAGS], 1   ; shown on the desktop, like any volume
    mov byte [bx+DV_LBL], 0     ; ...and named by the kernel, not by us
    mov ax, bx
    sub ax, dsk_vtab
    push cx                     ; the base's high word, and shr wants CL
    mov cl, 4                   ; DV_SIZE = 16: the index back out of the row
    shr ax, cl
    pop cx
    mov [dsk_bootvol], al
    mov byte [bx+DV_KIND], DVK_BIOS ; published LAST, dsk_vol_add's discipline:
                                    ; the row is live from this store on
    mov bl, al                  ; the base goes in the side table, which is
    xor bh, bh                  ; indexed by VOLUME and not by row
    add bx, bx
    add bx, bx
    mov [dsk_vbase+bx], si
    mov [dsk_vbase+bx+2], cx
.out:
    call dsk_bootltr            ; and the messages that NAME the system disk
    pop si
    pop bx
    pop ax
    retf

; -----------------------------------------------------------------------------
; dsk_bootltr - stamp the boot volume's drive letter into the messages
; in:  [dsk_bootvol] settled
; out: nothing (all registers preserved)
;
; Three kernel messages say which disk the system files are on and all three
; said A: whatever the machine had booted from - so an installed machine
; reported "No system disk in A:" about a driver sitting on C:, which points
; the user at a drive that is not even involved.
;
; STAMPED once rather than composed per use, because the boot volume is
; settled here and cannot change afterwards: the alternative is a buffer and
; a format call at three sites, for one byte. Each store below names the
; letter BYTE, and each of those is its own LABEL inside its string - an
; offset would silently drift the first time somebody reworded a message.
;
; Called from dsk_boot_from's .out, so a floppy machine runs it too and
; writes back the 'A' that was already there.
; -----------------------------------------------------------------------------
dsk_bootltr:
    push ax
    mov al, [dsk_bootvol]
    add al, 'A'
    ; FIVE STORES, NOT A TABLE. This used to walk `dsk_ltrtab`, five words of
    ; `.text` naming the letter bytes - and since this body is in `.ovl` and
    ; runs once, that table was the only part of the stamp still RESIDENT: ten
    ; bytes kept for the life of the machine to serve one boot-time loop. A
    ; `mov [moffs], al` is three bytes, so the unrolled stamp is SMALLER than
    ; the loop it replaces (no BX/CX/SI to bank) and the table is gone
    ; (kernel size pass 5). Each target is still a LABEL on the letter byte
    ; inside its string, never an offset, for the reason above.
    mov [ui_s_nodisk_l], al     ; the Task Manager's notice (SPEC.md 28.3)
%ifndef OS88_DRIVERS
    mov [drv_e1_l], al          ; DRVE_DISK's 'A:' (kern_small's stub arm, 51.0;
%endif                          ; with drivers it IS cp_s_nodrv, stamped below)
    mov [cp_s_nodrv], al        ; the Control Panel's OPEN refusal (SPEC.md
                                ; 2.8.4) - the panel's own code is a file on
                                ; that same disk - and its SAVE refusal
                                ; (51.5.1), which CTRL.DRV copies it into
    mov [fm_s_swapnd], al       ; ...and the formatter's REFUSAL toast (2.8.5).
                                ; Its swap PROMPT names the volume too, and is
                                ; the one standalone 'A:' of the six - it is
                                ; `fm_s_swapd equ ui_s_nodisk_l` now, so the
                                ; first store stamps both and there is no sixth
    pop ax
    ret

%ifdef DSK_HCYLPROBE
; -----------------------------------------------------------------------------
; dsk_hcyl_probe - may ONE int 13h carry a read across a head on the boot
; disk? (SPEC.md 18.91.5)
; in:  DL = the unit, SI:CX = the partition's first LBA (low:high),
;      [dsk_bootspt]/[dsk_boothds] the drive's geometry
; out: [dsk_hcyl] = 1 when it may; every register preserved
;
; A ROM that does not walk the head answers a wrong read with CF = 0, so the
; question is asked of the DATA: the partition's own boot sector and the
; sector before it - the last of the previous head - read a sector a call
; (the truth) and then in ONE call, into a buffer whose second half was
; filled first, and compared. The boot sector is the partition's first
; sector, never blank and never the MBR, so a call that stayed on the old
; head, started the new one in the wrong place or stopped short brings back
; other bytes. Measured on the owner's 5150 (ST-225, ST11M) and in 86Box,
; MartyPC and QEMU, every ROM so far carries it; this is for the one that
; does not. Asked only when the partition starts a track on head 1 or above,
; which is every layout this tree writes (cylinder 0, head 1, sector 1); any
; other answers "no", the track, which is what shipped before.
;
; THE BUFFER is 2 KB above the blob, 1 KB-aligned so no read straddles a DMA
; page: this runs as kmain's first act, before mem_init, and nothing has
; been put above the blob yet. Boot code, so it is in `.ovl` and gone with
; the window at the first mount.
; -----------------------------------------------------------------------------
DSK_HCYLSEG equ ((BLOB_SEG_AT + BOOT2_SECS * 32 + 0x3F) / 0x40) * 0x40
                                ; (BLOB_SEG_AT: the blob is lifted off HEAP_SEG
                                ; where `.cold` is the top rung, SPEC.md 2.10.3)
dsk_hcyl_probe:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    push ds
    mov di, dx                  ; DI = the unit, across the divides
    mov ax, [dsk_bootspt]
    mul word [dsk_boothds]      ; AX = spt x heads (<= 16,065, DX = 0)
    xchg ax, si                 ; DX:AX = the base, SI = the divisor
    mov dx, cx
    cmp dx, si
    jae .out                    ; (a quotient past a word: not CHS's)
    div si                      ; AX = cylinder, DX = the rest
    xchg ax, dx
    mov bp, dx                  ; BP = cylinder
    xor dx, dx
    div word [dsk_bootspt]      ; AX = head, DX = sector - 1
    or dx, dx
    jnz .out                    ; the partition does not start a track
    dec ax
    js .out                     ; ...or starts head 0: no head before it
    mov dh, al                  ; DH = the head before the boot sector's
    mov ax, bp
    mov ch, al                  ; CH = cylinder low 8, CL bits 6-7 = 8-9
    mov cl, ah
    ror cl, 1
    ror cl, 1
    or cl, [dsk_bootspt]        ; ...and the LAST sector of that head
    mov ax, di
    mov dl, al                  ; DL = the unit again
    mov ax, DSK_HCYLSEG
    mov es, ax
    xor bx, bx                  ; THE TRUTH: that sector to ES:0...
    mov ax, 0x0201
    call .i13
    jc .out
    push cx
    push dx
    and cl, 0xC0                ; ...and sector 1 of the next head, the boot
    inc cx                      ; sector, to ES:512
    inc dh
    mov bx, 512
    mov ax, 0x0201
    call .i13
    pop dx
    pop cx
    jc .out
    push cx
    mov di, 1024 + 512          ; the one call's second sector, PATTERNED: a
    mov ax, 0xE5A6              ; read that stops short leaves this
    mov cx, 256
    cld
    rep stosw
    pop cx
    mov bx, 1024                ; THE QUESTION: both, in one call, to ES:1024
    mov ax, 0x0202
    call .i13
    jc .out
    push es
    pop ds
    xor si, si                  ; the two truth sectors must DIFFER, or the
    mov di, 512                 ; comparison below proves nothing
    mov cx, 256
    repe cmpsw
    je .out
    xor si, si                  ; ...and the one call must equal them
    mov di, 1024
    mov cx, 512
    repe cmpsw
    jne .out
    pop ds
    push ds
    mov byte [dsk_hcyl], 1
.out:
    pop ds
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
.i13:                           ; one int 13h, CX and DX kept; on a failure
    push cx                     ; the controller is reset, as dsk_xfer's
    push dx                     ; retry would, and the answer is CF = 1
    int 0x13
    jnc .ok
    xor ah, ah
    int 0x13
    stc
.ok:
    pop dx
    pop cx
    ret
%endif
%endif                              ; KD_BUILD
section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own. DS is still KERNEL_SEG,
                                ; so the DATA stays in .text at every toggle



; -----------------------------------------------------------------------------
; dsk_flop_add - register a BIOS floppy beyond A: and B: (SPEC.md 18.98)
; in:  AL = the int 13h drive number (2 or 3)
; out: CF=0 and AL = the volume index it took; CF=1 = no free row
; clobbers: AX (the output), flags
;
; The pair on the 5.25" adapter's external 37-pin connector. Nothing about
; the transport is new - a floppy is already "a DVK_BIOS row whose unit is
; below 80h" everywhere that asks (disk_mount's medium test, dsk_geom_pick's
; cylinder bound, dsk_here_ok's motor bit, dskw_fmt_probe's refusal), and
; dsk_mbit has had four entries since SPEC.md 18.9.1. All that was missing is
; a ROW.
;
; It takes the first FREE row rather than row AL, and that is what keeps
; SPEC.md 52.10.3's boot partition at C: on a machine that booted from a hard
; disk: dsk_boot_from runs first and has already taken row 2 there, so the
; externals land at D: and E: and the volume the machine booted from keeps the
; letter dsk_bootltr has already stamped into three messages. ON A FLOPPY
; MACHINE THEY ARE D: AND E: TOO, not the C: and D: this paragraph used to
; claim: row 2 is the hard disk's whether or not one turns up (SPEC.md
; 18.7.1) and the scan below skips it, which is the departure from DOS 4 and
; earlier that section pays on purpose.
; -----------------------------------------------------------------------------
%ifndef KD_BUILD                    ; **THE BOOT OVERLAY IS NOT IN kern_dos**
                                    ; (SPEC.md 96.43.2): there is no kmain to
                                    ; run it, the DPT arrives in the launch
                                    ; block (96.40.2) and the volume the
                                    ; program came off is named rather than
                                    ; enumerated - so nothing in that root
                                    ; calls one of these and they are 762
                                    ; bytes of a build whose every byte is a
                                    ; byte off the DOS program
section .ovl                  ; ...and row 9, for the same reason one
                                ; screen down: desk_init is ALREADY in the
                                ; overlay and reaches this through a `.text`
                                ; thunk, which is the only edge there is
dsk_flop_add_x:
    push bx
    push cx
    mov cl, al                  ; the unit, before AX becomes the answer
    mov bx, dsk_vtab            ; the ROW walks, as dsk_vol_add's does - and
                                ; it starts at A: (SPEC.md 18.7.1). This was
                                ; row 2, which made an external floppy C:
                                ; even on a machine whose B: had been proven
                                ; absent and freed: A and B are the first two
                                ; FLOPPIES the machine has, wherever they are
                                ; plugged in. Row 0 is never free (only
                                ; dsk_fdd_retire frees one, and only row 1),
                                ; so this cannot hand out A: by accident
.scan:
    cmp bx, dsk_vtab + DVOL_MAX*DV_SIZE
    jae .full
    cmp bx, dsk_vtab + 2*DV_SIZE
    je .next                    ; ...and C: BELONGS TO THE HARD DISK, whether
                                ; or not one ever turns up. dsk_vol_add still
                                ; scans from row 2, so the first partition
                                ; lands there the moment floppies stop taking
                                ; it - and on a floppy-only machine with three
                                ; drives the letters read A, B, D, which is
                                ; the price and is paid on purpose
    cmp byte [bx+DV_KIND], DVK_FREE
    je .got
.next:
    add bx, DV_SIZE
    jmp short .scan
.got:
    mov [bx+DV_UNIT], cl
    and word [bx+DV_SECS], 0    ; unknown, like every other floppy's
    mov byte [bx+DV_FLAGS], 1   ; shown on the desktop - the caller only calls
                                ; for a drive the equipment word claims
    mov byte [bx+DV_LBL], 0     ; ...and NAMED by the kernel, not here: an
                                ; empty label is what makes desk_caprect
                                ; derive 'Disk C' from the index, the same
                                ; courtesy dsk_vol_add extends a driver
    mov byte [bx+DV_KIND], DVK_BIOS ; published LAST, dsk_vol_add's discipline
    mov ax, bx
    sub ax, dsk_vtab
    mov cl, 4
    shr ax, cl                  ; DV_SIZE = 16: the row back to an index
    pop cx
    pop bx
    clc
    retf
.full:
    pop cx
    pop bx
    stc
    retf

; -----------------------------------------------------------------------------
; dsk_vol_fixed - is this volume a HARD DISK? (SPEC.md 18.7.2)
; in:  BL = volume index
; out: CF=1 = no such volume (out of range, or a free row); CF=0 with AL = 0
;      removable / 1 fixed, and AH = VT_BIOS / VT_DRIVER
; clobbers: AX (the output), flags
;
; **DV_KIND IS THE TRANSPORT AND NOT THE MEDIUM**, which SPEC.md 18.7 has said
; since the volume table existed and which nothing shared enforced. A hard
; disk reached through a DRIVER is DVK_DRV; a hard disk reached through the
; BIOS - a boot partition, SPEC.md 52.10.3 - is DVK_BIOS with unit 80h or
; above, and every `cmp DV_KIND, DVK_DRV` in the tree read that as a floppy.
; desk_draw_zone did, so a machine booted off its hard disk drew C: with the
; FLOPPY icon.
;
; One predicate, so the desktop and OSAPI_VOL_KIND cannot drift: the same
; question is now asked once and answered once.
; -----------------------------------------------------------------------------
%endif                              ; KD_BUILD
section .cold                   ; ...and back to resident cold code
dsk_vol_fixed_x:
    push bx
    call dsk_vol_row_x          ; CF = 1: out of range, or a free row - the
    jc .no                      ; row's own test, where this asked the slot
                                ; and then the kind (kernel size pass 21, -5)
    mov ah, [bx+DV_KIND]        ; AH IS the transport: VT_BIOS/VT_DRIVER are
                                ; DVK_BIOS/DVK_DRV, asserted below rather than
                                ; assumed, so a change to either breaks the
                                ; BUILD instead of the published ABI
    mov al, 1                   ; a driver volume is fixed by construction
%ifdef OS88_IMG
%ifdef OS88_ZIP
    cmp byte [bx+DV_CLASS], DRVC_ZIP    ; ...BUT A ZIP DISK COMES OUT (SPEC.md
    stc                         ; 138.1): CF = 1 is dsk_vol_rmv's "removable",
    je .rmv                     ; asked of the row's CLASS and not of
                                ; dsk_vol_rmv, whose other two callers would
                                ; then re-validate the medium at every
                                ; mount and every quiet hop. The drive says
                                ; when its disk changed - UNIT ATTENTION, 06h
                                ; on dsk_xfer's driver arm - and that is the
                                ; whole of the Zip's media test. A live row
                                ; carries DRVC_ZIP only if dsk_vol_add stamped
                                ; it, and a row given back to the BIOS has 0
%endif
    call dsk_vol_rmv            ; ...AND A MOUNTED IMAGE IS ITS HOST'S MEDIUM
.rmv:
    sbb al, 0                   ; (SPEC.md 18.101.7), so one on a floppy is
                                ; removable and a WSEQF_KEEP hold on it ends
                                ; with its callback. The %else arm's test,
                                ; asked there of the host: AL 1 -> 0 on CF = 1
%else
%ifdef OS88_DRIVERS             ; (kern_small and kern_dos: every row is BIOS)
    cmp ah, DVK_BIOS            ; (SPEC.md 52 mounts partitions and nothing
    jne .out                    ; else through DSV_BLK), and so is a REDIRECTED
%endif
                                ; one, which has no medium at all to eject
                                ; (SPEC.md 62.9).
                                ;
                                ; THE TEST IS "NOT BIOS" AND NOT "IS DVK_DRV",
                                ; because DV_UNIT below is an int 13h DRIVE
                                ; NUMBER on a BIOS row and THE DRIVER'S OWN
                                ; HANDLE on every other one. Fallen through to,
                                ; a handle with bit 7 set would have answered
                                ; `fixed` by luck and one without it
                                ; `removable` - which is a floppy icon on the
                                ; desktop for a network drive, decided by a
                                ; number the kernel does not get to interpret
    test byte [bx+DV_UNIT], 0x80    ; ...and a BIOS one is fixed exactly
    jnz .out                    ; when its int 13h drive says so - disk_mount's
    dec ax                      ; own test, in the one place that owns it.
                                ; AL 1 -> 0 and AH (VT_BIOS) untouched: no
%endif                          ; borrow out of a 1 (size pass 10, -3)
.out:                           ; CF = 0 ALREADY on every way in: `sbb al, 0`
                                ; on a 1 cannot borrow, `cmp ah, DVK_BIOS` is
                                ; a compare with 0 and `test` clears it - so
                                ; the `clc` that stood here went (kernel size
                                ; pass 18, -1)
    SKIPBL1                     ; mov bl over the stc: BL is popped (pass 17)
.no:
    stc
    pop bx
    ret
%ifdef OS88_ZIP
    nop                         ; PARITY, never executed: the Zip test above is
%endif                          ; 7 bytes, and dsk_vol_rmv, dsk_next_clus_x
                                ; and the rest behind keep their measured
                                ; parity (t_hotpar, SPEC.md 138.1)

%ifdef OS88_IMG
; -----------------------------------------------------------------------------
; dsk_vol_rmv - can this row's MEDIUM be swapped? (SPEC.md 18.101.7)
; in:  BX = a live row
; out: CF = 1 removable, BL = its int 13h unit (0xFF: none); CF = 0 fixed
; clobbers: BX, flags
;
; The three medium questions - disk_mount_x's, dsk_media_ok's and the one
; above - asked once. A MOUNTED IMAGE answers for its HOST, because its sectors
; ARE the host's: one on a floppy is on a medium the user can take out, and
; the next floppy in that drive is written at the image's old host LBAs if
; nothing asks. One whose host is gone answers removable with no unit:
; re-validated and never trusted. The host is never an image itself
; (clo_mount refuses it), so one step is the whole walk.
;
; THE HOST LOOKUP IS WRITTEN HERE, its one caller. It was dsk_img_host, a far
; routine in .text that this called through KERNEL_SEG and that tail-jumped
; back into .cold through dskf_dsk_vol_row - in .text "by size alone", for
; a .cold rung (kernel size pass 13, -13 with the orphan walk's near
; call). Byte 0 of the claim is the host's volume, dsk_img_swap's own byte; an ORPHAN's is 0xFF (dsk_vol_del's orphan walk),
; which no row is. The class alone is the test, as at every other DRVC_IMG
; site: a live row of any other kind never carries it (dsk_vol_add stamps the
; class on every row it hands out).
; -----------------------------------------------------------------------------
dsk_vol_rmv:
    cmp byte [bx+DV_CLASS], DRVC_IMG
    jne .own                    ; not an image: its own medium
    push ds
    mov ds, [bx+IMG_DVSEG]
    mov bl, [0]                 ; the HOST's volume
    pop ds
    call dsk_vol_row_x          ; ...its row; CF = 1 = gone (an orphan)
    jc .gone
.own:
    mov bx, [bx+DV_KIND]        ; BL = the kind, BH = the unit (asserted)...
    xchg bl, bh                 ; ...and BX below 80h is exactly "a BIOS row
    cmp bx, 0x0080              ; whose drive is below 80h": a floppy. CF is
    ret                         ; the answer, BL the unit
.gone:
    dec bx                      ; BX = 0 off the refused lookup, so BL = 0xFF,
    ret                         ; and `dec` leaves its CF = 1
%if DV_UNIT != DV_KIND + 1 || DVK_BIOS != 0
  %error "dsk_vol_rmv reads the kind and the unit as ONE word, BIOS = 0"
%endif
%endif

%if VT_BIOS != DVK_BIOS || VT_DRIVER != DVK_DRV || VT_FILE != DVK_FILE
  %error "disk: SPEC.md 18.7.2 - VT_* must equal DVK_*, or dsk_vol_fixed lies"
%endif

; -----------------------------------------------------------------------------
; dsk_vol_slot - a volume index's row, live or not (module internal)
; in:  BL = volume index
; out: CF = 0 and BX = the row; CF = 1 = out of range
; clobbers: BX (the output), flags
; -----------------------------------------------------------------------------
dsk_vol_slot_x:
    cmp bl, DVOL_MAX
    jae .bad
    mov bh, 0
    push cx                     ; x DV_SIZE (16) through CL: two bytes under
    mov cl, 4                   ; four `shl bx, 1` (kernel size pass 16)
    shl bx, cl
    pop cx
    add bx, dsk_vtab            ; CF = 0: an address inside the table, so
    ret                         ; the add cannot carry
.bad:
    xor bx, bx
    stc
    ret
%if DV_SIZE != 16
  %error "dsk_vol_slot_x multiplies by DV_SIZE as a shift of 4"
%endif

%ifndef KD_BUILD                ; **NO DRIVER-BACKED VOLUME UNDER kern_dos**
                                ; (SPEC.md 96.44.9). A `DVK_DRV` volume's
                                ; transport is a loadable driver and a
                                ; `DVK_FILE` one has no sectors at all - and
                                ; neither survives the handoff, which is not a
                                ; hope: `hbm_*`'s gather writes every NON-BIOS
                                ; row `DVK_FREE` into the launch block
                                ; (kernel/hiber.inc), so kern_dos's own table
                                ; can hold only DVK_BIOS and DVK_FREE by
                                ; construction. The RAM disk keeps working in
                                ; the WINDOW, which is this same file with
                                ; KD_BUILD undefined
; -----------------------------------------------------------------------------
; dsk_vol_kind lived here: [dsk_vkind], set at mount, is the byte it answered
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; osapi_vol_at - is this PARTITION already a volume? (a door cell, SPEC 52.10.3)
; in:  DL = an int 13h drive number, BX:CX = the partition's 32-bit base LBA
;      (BX = the high word, CX = the low - dsk_boot_from's own argument shape)
; out: CF = 0 and AL = the volume index that covers it; CF = 1 = none does
; clobbers: AL (the output), flags
;
; **This exists because the kernel gets there first.** On a machine installed
; to its hard disk, dsk_boot_from adopts the partition the BIOS booted it from
; before any driver loads (52.10.3) - it has to, because HDD.DRV is a file on
; that very volume. The driver then probes the same disk, finds the same FAT
; partition, and has no way of knowing it is already C:, so its Mount put a
; SECOND volume and a second desktop icon on the same sectors: one from the
; mount, one from the BIOS.
;
; It answers about DVK_BIOS rows - and a row a driver TOOK from one (DV_BUNIT,
; osapi_vol_add's take, 52.1.1), which is still the partition the kernel booted
; from - and no others, which is not tidiness. A
; driver-backed row's DV_UNIT is the DRIVER's own volume handle - a small
; integer that would collide with an int 13h drive number for free - and its
; partition base never reaches the kernel at all, dsk_xfer handing the driver
; a volume-relative LBA and the driver adding its own base (18.7). So a
; driver's rows are the DRIVER's to recognise, out of its own table, and this
; is the half it cannot see.
;
; dsk_vbase is written by dsk_boot_from ALONE and that row can never be freed
; (dsk_vol_del takes only DVK_DRV and DVK_FILE, and gives a TAKEN row back
; rather than freeing it), so a stale base cannot be
; inherited by a row somebody else later takes - which is what makes the
; comparison below safe with no clearing anywhere.
; -----------------------------------------------------------------------------
osapi_vol_at_x:
    push bx
    push si
    push di
    xor al, al                  ; AL = the volume index under test, and the
    mov si, dsk_vtab            ; answer if one matches
    mov di, dsk_vbase           ; ...whose stride is 4 and not DV_SIZE: the
.scan:                          ; base is a side table indexed by VOLUME
    cmp byte [si+DV_KIND], DVK_BIOS ; a free row is 0xFF, so this drops it too
%ifdef OS88_DRIVERS
    jne .took
    cmp [si+DV_UNIT], dl
    jmp short .unit
.took:
    cmp [si+DV_BUNIT], dl       ; ...or a row a driver TOOK (52.1.1): still
.unit:                          ; the partition the kernel booted from, and
%else                           ; its base still in dsk_vbase. (No driver, no
    jne .next                   ; take: kern_small's rows are BIOS or free)
    cmp [si+DV_UNIT], dl
%endif
    jne .next
    cmp [di], cx                ; the base, low word...
    jne .next
    cmp [di+2], bx              ; ...and high
    je .found
.next:
    add si, DV_SIZE
    add di, 4
    inc al
    cmp al, DVOL_MAX
    jb .scan
    stc                         ; no row matched...
.found:                         ; ...and a match arrives on `je`, CF = 0 -
    pop di                      ; so the one tail serves both (`pop` writes
    pop si                      ; no flag)
    pop bx
    retf

%ifdef OS88_DRIVERS            ; ...AND THE THREE ROUTINES THAT ADD AND DROP A
                                ; DRIVER'S ROW are not on kern_small at all:
                                ; their only callers are the fenced slots
                                ; below and drv_release, and with no driver
                                ; layer (SPEC.md 51.0) the fence refuses
                                ; every caller for the life of the machine -
                                ; so the slots are driver.inc's `stc / retf`
                                ; stubs there and these are code nothing can
                                ; reach (kernel size pass 11)
; -----------------------------------------------------------------------------
; dsk_vol_add - register a driver-backed volume (osapi_vol_add, SPEC.md 18.7)
; in:  AL = the driver's own volume handle, CX = the volume's sector count,
;      ES:SI = a NUL label in the CALLER's segment (0 = derive one),
;      DX = a listing claim's segment (0 = none, use the .lowbss floor)
; out: CF = 0 and AL = the volume index; CF = 1 = no free row
; clobbers: AL (the output), flags
;
; The desktop zone and the letter both fall out of the index, so this is the
; whole of "mount": what follows is an ordinary disk_mount on that index.
; -----------------------------------------------------------------------------
dsk_vol_add:
    call dsk_bpb_bank_zap       ; the volume TABLE moved: a banked head names a
                                ; row, and a row can be re-used by another
                                ; partition, or the same one re-formatted
    push bx
    push cx
    push dx
    push si
    push di
    mov ah, al                  ; AH = the handle for the duration
    mov bx, dsk_vtab + DV_SIZE      ; the ROW walks, not an index: the index
    cmp byte [dsk_vcls], DRVC_DISK  ; ...AND C: IS RESERVED FOR A HARD DISK.
    je .scan                        ; Index 2 is the first a driver may have
    add bx, DV_SIZE                 ; and a RAM disk or a cable took it simply
                                    ; by mounting first - so a machine that
                                    ; gained a hard disk later found C: in use
                                    ; and its partitions lettered from D:,
                                    ; which is not what anybody who has used
                                    ; DOS expects a hard disk to be called.
                                    ; Everything that is not a DRVC_DISK now
                                    ; starts its search one row up.
                                    ;
                                    ; THE GAP COSTS NOTHING ON THE DESKTOP:
                                    ; desk_reflow gives each flowing volume the
                                    ; first FREE cell (SPEC.md 26.9), not one
                                    ; by its table index, so a reserved C: on a
                                    ; machine with no hard disk leaves no hole -
                                    ; the RAM disk is simply the third icon and
                                    ; is called D:
.scan:                          ; is derivable from the pointer, and the
    add bx, DV_SIZE             ; version that kept it in BL had to bank it
    cmp bx, dsk_vtab + DVOL_MAX*DV_SIZE     ; across dsk_vol_slot - which it
    jae .full                   ; did on the stack, and popped BH over the
    cmp byte [bx+DV_KIND], DVK_FREE ; HANDLE. A volume whose handle is
    jne .scan                   ; garbage answers no sector the kernel asks
                                ; for, and the mount fails as "not a FAT
                                ; volume". (The step leads the test, from
                                ; a row BELOW the first: one jump a row
                                ; fewer - kernel size pass 21, -2)
    mov [bx+DV_UNIT], ah
    mov [bx+DV_SECS], cx
    mov byte [bx+DV_FLAGS], 1   ; shown on the desktop
    lea di, [bx+DV_LBL]         ; the label is INLINE, so this is the copy
    mov byte [di], 0            ; and there is nothing to point at
    or si, si
    jz .live                    ; no label: desk_caprect derives 'Disk X'
    mov cx, 7                   ; ...else fm_ncpye, SPEC.md 4's counted copy
    call fm_ncpye               ; with its source at ES:SI: at most 7 and the
.live:                          ; NUL always (it was spelled here, pass 16)
    mov al, [dsk_vcls]          ; which CLASS serves this row - the fence
    mov [bx+DV_CLASS], al       ; matched the caller's segment against a
                                ; publication slot and left the class here
    mov ah, DVK_DRV             ; ...AND THE KIND FOLLOWS THE CLASS. A
    cmp al, DRVC_HTTP           ; (the range is CLOSED: DRVC_IMG is 0x41, a
    ja .kindpub                 ; mounted image has SECTORS, and an open
                                ; `jae` made every one a sectorless DVK_FILE
                                ; row whose proof-mount said 'Not a disk
                                ; image' - SPEC.md 18.101. So is DRVC_ZIP,
                                ; 12, the second BLOCK class: its volume is
                                ; DVK_DRV like DRVC_DISK's, SPEC.md 138.1)
    cmp al, DRVC_FILE2          ; (every file class - SPEC.md 62.9.19, and
    jae .kindfile               ; DRVC_CD and DRVC_HTTP past it, 119.1, 122.1)
    cmp al, DRVC_FILE           ; DRVC_FILE driver answers questions about
    jne .kindpub                ; FILES (SPEC.md 62.9), so its volume has no
.kindfile:
    mov ah, DVK_FILE            ; sectors at all and dsk_xfer refuses it.
.kindpub:                       ; DERIVED and not passed, because a driver
    mov [bx+DV_KIND], ah        ; that published DSV_FS and then asked for a
                                ; BLOCK volume is not a thing that can be
                                ; meant - and an argument would be one more
                                ; way for the row and the dispatch to
                                ; disagree. Published LAST either way: the
                                ; row is live from this store on
    call desk_reflow              ; the desktop owes a zone - and a driver adds
                                ; a volume from a page click, with the gfx
                                ; lock HELD, so the repaint is deferred to
                                ; ui_task's idle pass exactly as the Control
                                ; Panel defers its own (SPEC.md 31.2). Its own
                                ; flag and not [cp_dirty]: that one means the
                                ; SCHEDULER MODE changed, which every window
                                ; quoting it has to be told about, and a drive
                                ; zone is one icon (SPEC.md 26.3).
                                ;
                                ; AFTER the flag and the kind are set, so the
                                ; mark counts the zone being added - that is
                                ; what sizes the damage rect, and the delete
                                ; side marks BEFORE clearing for the same
                                ; reason (SPEC.md 26.3)
    mov ax, bx                  ; the index, back out of the row pointer
    sub ax, dsk_vtab
    mov cl, 4                   ; / DV_SIZE
    shr ax, cl
%ifdef OS88_FAT32
    mov cl, al                  ; a NEW volume in this slot: its FSInfo has
    mov ch, 0xFE                ; not been made "unknown" (SPEC.md 19.12.7)
    rol ch, cl                  ; and is not known to be FAT32: the two
    mov cl, ch                  ; masks are adjacent bytes, so one word AND
    and [dsk_fsimask], cx       ; clears both (kern_mega size pass 3, -2)
%if dsk_f32mask - dsk_fsimask != 1
  %error "dsk_vol_add clears dsk_fsimask and dsk_f32mask as one word"
%endif
%endif
    call dsk_fatw_claim         ; and its own FAT window, if the heap will
                                ; fund one (SPEC.md 18.8.1) - a refusal just
                                ; leaves it sharing, as every volume did
    CLC_OR_STC .full            ; (every caller reads CF alone: kernel size
    jmp dskw_find.pdi           ; pass 21, -2) the same five pops (a pop
                                ; writes no flag)

; -----------------------------------------------------------------------------
; dsk_vol_del - unregister one driver-backed volume (SPEC.md 18.7)
; in:  AL = volume index
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
dsk_vol_del:
%ifdef DSK_STREAM
    cmp al, [dws_vol]           ; A HOLD ON THE VOLUME GOING AWAY ENDS FIRST
    jne .nohold                 ; (SPEC.md 18.4.9.3): a WSEQF_KEEP hold can be
    push ax                     ; pending when a callback unloads a driver,
    call dws_commit             ; and dsk_fatw_drop below would take its FAT
    pop ax                      ; edits with the window. Committed while the
.nohold:                        ; driver still serves the volume. [dws_vol]
%endif                          ; may be stale: dws_commit asks [dws_hold]
    call dsk_bpb_bank_zap       ; the volume TABLE moved: a banked head names a
                                ; row, and a row can be re-used by another
                                ; partition, or the same one re-formatted
    push ax
    push bx
    mov bl, al
    call dsk_vol_row_x
    jc .out
    mov ah, [bx+DV_KIND]        ; EITHER kind of driver row: DVK_DRV serves
    dec ah                      ; sectors, DVK_FILE serves FILES (SPEC.md
    cmp ah, DVK_FILE - DVK_DRV  ; 62.9), and both were added by a driver and
    ja .out                     ; are that driver's to take away. A BIOS
                                ; floppy is not (0 - 1 wraps high), and
                                ; neither is a free row (0xFF - 1). One
                                ; unsigned range test for the two kinds
    mov ah, [bx+DV_BUNIT]       ; ...BUT A ROW THE DRIVER TOOK IS GIVEN BACK
    or ah, ah                   ; (52.1.1): the boot volume, mounted, and the
    jz .free                    ; BIOS reads it again - an unload, an unmount,
    mov al, DVK_BIOS            ; a hibernate's detach or DOS's
    mov [bx+DV_KIND], ax        ; handoff must never drop the system volume.
    mov [bx+DV_CLASS], al       ; Kind and unit in ONE store (osapi_vol_add's
    mov [bx+DV_BUNIT], al       ; take), then class and BUNIT back to 0
    jmp short .out
.free:
    mov byte [bx+DV_KIND], DVK_FREE
    mov [bx+DV_FLAGS], ah       ; AH = 0: the `jz` that got here (pass 16)
    mov [bx+DV_LBL], ah
    call desk_reflow              ; ...and its cell goes back: the zones after
                                  ; it pack up into it (SPEC.md 26.9)
%ifndef KERN_EMU                ; (held byte-identical, SPEC.md 22.29)
    ; ...AND SO DOES EVERY DISK WINDOW ON IT, on the next UI pass (SPEC.md
    ; 22.29). Left up, it went on painting the dropped disk's cache, and a
    ; volume added back at this index (ZIP.DRV's Eject) was fronted by
    ; fm_choose as "already showing" the letter - the FIRST disk's files.
    ; Only a POST: wm_close_req (.text, through the rare door on the index
    ; it already has as OSAPI_WM_CLOSE) sets the window's bit in [wm_clreq]
    ; and ui_task's .chk_close spends it on its own stack - so a page
    ; click's held lock, or a drv_release inside app_close_win, is no
    ; matter. The chooser is a KIND_FILES instance too, and fdlg_reap ends
    ; it as a Cancel (SPEC.md 38.1.1); Unmount Image's own window was
    ; parked at FS_DRV = 0xFF by clo_unmntw, which no volume is. The
    ; give-back arm above keeps its volume and its windows. WRITTEN HERE,
    ; its one caller's, and not called: 26 bytes is an EVEN shift for
    ; dsk_next_clus_x below (tests/unit/t_hotpar.py), where a routine in
    ; files.inc and a 3-byte call to it moved it by an odd one. BX is
    ; banked above and nothing below reads it before its own store
    push si
    call fmv_ifirst
    jc .wdone
.wscan:
    mov bx, [si+I_SPTR]
    cmp al, [bx+FS_DRV]
    jne .wnext
    mov bx, [si+I_WIN]
    KDOOR wm_close_req          ; keeps every register
.wnext:
    call fmv_inext
    jnc .wscan
.wdone:
    pop si
%endif
    call dsk_fatw_drop          ; AL is still the index; it also puts the
                                ; live window back if this volume owned it
%ifdef OS88_IMG
    ; ...AND AN IMAGE IT HOSTED IS ORPHANED (SPEC.md 18.101.1): its claim's
    ; host byte goes to 0xFF, which no row is, so its next transfer fails at
    ; the inner row lookup - Disk error, never a sector. Left naming the
    ; index, the row's next tenant served it: another image recursed through
    ; .img and traded the wrong claim back, and a partition took the image's
    ; writes at its host LBAs. From row 3: dsk_vol_add never gives an image
    ; C:. AL is the index throughout; BX is banked above. (It was
    ; dsk_img_orphan, a near routine with this one caller - written here,
    ; kernel size pass 14)
    push es
    mov bx, dsk_vtab + 3*DV_SIZE
.orph:
    call dsk_img_next
    jc .orphed
    mov byte [es:0], 0xFF       ; ...which no longer names AL, so the next
    jmp short .orph             ; scan starts past it with nothing to add
.orphed:
    pop es
%endif
    cmp al, [disk_drive]
    jne .out
    xor ax, ax                  ; the mounted volume just went away: fall back
    mov [disk_drive], al        ; to A: with the write gate shut, exactly as a
    mov [dsk_mntok], al         ; failed mount leaves things (SPEC.md 18.3).
    mov [disk_nfiles], ax       ; AL was the index and the compare above is
    dec ax                      ; its last reader, so these four are the
    mov [dsk_fatw0], ax         ; accumulator's: 15 bytes against 22
.out:
    pop bx
    pop ax
    ret

%ifdef OS88_IMG
; -----------------------------------------------------------------------------
; dsk_img_next - the next MOUNTED IMAGE whose host is volume AL, from row BX
; in:  AL = the host's volume index, BX = a row of dsk_vtab to start at
; out: CF = 0, ES = its claim and BX = the row AFTER it (so a walk calls
;      again without stepping); CF = 1 none at or past BX
; clobbers: BX, ES, flags
;
; The walk dsk_vol_del's orphaning and dskw_imgro share (SPEC.md 18.101.1,
; 18.101.3).
; A FREE row keeps its old class AND its IMG_DVSEG, which then names a freed
; claim, so the kind is asked first
; -----------------------------------------------------------------------------
dsk_img_next:
    cmp bx, dsk_vtab + DVOL_MAX*DV_SIZE
    cmc                         ; CF = 1 past the table: none
    jc .out
    add bx, DV_SIZE
    cmp byte [bx+DV_KIND-DV_SIZE], DVK_DRV
    jne dsk_img_next
    cmp byte [bx+DV_CLASS-DV_SIZE], DRVC_IMG
    jne dsk_img_next
    mov es, [bx+IMG_DVSEG-DV_SIZE]
    cmp [es:0], al
    jne dsk_img_next            ; CF = 0 out of an EQUAL compare
.out:
    ret
%endif

; -----------------------------------------------------------------------------
; dsk_vol_drop_drv - drop every driver-backed volume (drv_release, SPEC 51.8)
; in:  nothing
; out: nothing (all registers preserved but AX)
;
; Called BEFORE the driver's claims are freed: a mounted volume whose
; transport has been freed is a read into whatever claims that memory next.
; -----------------------------------------------------------------------------
dsk_vol_drop_drv_x:
    push bx                     ; (AX is not banked: its one caller, drv_free,
    push cx                     ; zeroes it next - kernel size pass 20, -1)
    mov cl, al                  ; the class being torn down
    mov al, 2
.next:
    mov bl, al
    call dsk_vol_slot_x           ; BX = the row; AX is untouched by it - and
                                ; AL is 2..DVOL_MAX-1, so it never refuses
                                ; (its `jc` went: kernel size pass 21, -2)
%ifndef OS88_ZIP
    mov ah, [bx+DV_KIND]        ; either kind of driver row (dsk_vol_del's
    dec ah                      ; reasoning, and the same range test): a
    cmp ah, DVK_FILE - DVK_DRV  ; DRVC_FILE driver detaching has to take its
    ja .skip                    ; REDIRECTED volume with it, or the desktop
                                ; keeps a zone whose transport has been freed
%endif                          ; ...a test dsk_vol_del makes ITSELF, which
                                ; is why OS88_ZIP leaves it there (SPEC.md
                                ; 18.9.2.1 spent the bytes). A BIOS row's class
                                ; is 0 and drv_release passes a real one; a
                                ; FREE row that still carries this class goes
                                ; to dsk_vol_del's own refusal (one bank zap
                                ; more, and dws_commit asking [dws_hold])
    cmp [bx+DV_CLASS], cl       ; ...and is it THIS driver's?
    jne .skip
    call dsk_vol_del            ; takes AL, which is still the index
.skip:
    inc al
    cmp al, DVOL_MAX
    jb .next
    pop cx
    pop bx
    ret

%endif                          ; OS88_DRIVERS
%endif                          ; KD_BUILD
; dsk_list_floor and dsk_list_pick lived here, and SPEC.md 22.6 deleted both.
; There were two homes for a listing - the `.lowbss` floor, and the claim a
; DVK_DRV volume's driver donated - so the mount had to CHOOSE one and the
; volume-removal path had to put it back. With the donation retired there is
; one home, [dsk_dseg]/[dsk_doff]/[dsk_nmax] are written by nobody, and their
; `.text` initialisers below are the whole of the configuration.
;
; **THE THREE WORDS STAY, and that is a size decision rather than inertia**:
; every reader is `mov es, [dsk_dseg]` at four bytes, where the immediate form
; is `mov ax, LOW_SEG` + `mov es, ax` at five AND costs a scratch register at
; sites that have none to spare.

; =============================================================================
; The API slots a DRVC_DISK driver mounts a volume through (SPEC.md 51.8)
;
; The fence on all four is the same one drv_task uses: the caller's segment
; must be the segment of the driver whose DISK services are published. That
; is an identity test rather than an approximation, and it is what stops a
; package from registering a volume the kernel would then read through a
; transport nobody published.
; =============================================================================

%ifndef KD_BUILD                ; ...and the SLOTS a driver registers one
                                ; through, which are reachable only via the
                                ; API table - and since 96.44.6 kern_dos has
                                ; no table at all
%ifdef OS88_DRIVERS            ; (kern_small: driver.inc's stubs - the fence
                                ; is `stc / ret` and the three fenced slots
                                ; `stc / retf`, the answer this code gives
                                ; there anyway, kernel size pass 11)
; -----------------------------------------------------------------------------
; osapi_vol_fence - is the caller the published disk driver? (internal)
; in:  ES = the caller's segment (the slot's X stub, or the caller's own DS)
; out: CF = 0 allowed, CF = 1 refused
; clobbers: nothing else (flags)
; -----------------------------------------------------------------------------
osapi_vol_fence:
    call kentc_di               ; the ladder: three pairs were seven bytes
                                ; (kernel size pass 17, -1; with dsk_dirw_cwd
                                ; it keeps the FAT walk's parity)
    mov bx, es
    or bx, bx
    jz .no
%ifdef KERN_MEGA                ; THE CALLER'S DS MAY BE ITS CODE HALF on
    test bl, 4                  ; kern_mega, and the published segment is the
    jz .data                    ; DATA one: HDDTOOL.DRV calls the resident
    push ax                     ; with DS = the `push cs` its HDT_INIT was
    mov ax, bx                  ; handed, and a DS write converts it only when
    call MEGA_SEL_CODE:mega_cs2dsf ; one faults (mega_gpw). A call with no
    jc .pdata                   ; write before it - HSV_UNMOUNT's - was
    xchg ax, bx                 ; refused here, silently: the volume kept its
.pdata:                         ; row, its icon and its letter, so the next
    pop ax                      ; mount of the same partition came up as D:
.data:                          ; (KERN-MEGA-PLAN 10.3 item 26). Every image
%endif                          ; is a pair (KERN-MEGA-MEMORY-PLAN MC7.4): its
                                ; code half's data is + 8, mega_cs2ds's rule
    mov al, 1                   ; WALK the classes rather than naming one. It
.cls:                           ; tested [drv_fseg2] alone - the DISK class -
    call drv_cls_fp_x             ; which is a fence that only one kind of
    jc .no                      ; driver can ever pass, and a second
    cmp bx, [di+2]              ; block-serving class (docs/plans/completed/NET-PLAN.md 2.1)
    je .yes                     ; would have been refused its own volumes
    inc al
    cmp al, DRVC_MAX
    jbe .cls
.no:
    stc
    jmp short .out
.yes:                           ; CF = 0 from the equal compare, and a `mov`
    mov [dsk_vcls], al          ; writes none: dsk_vol_add stamps the row with it
.out:
    jmp kretc_di

; -----------------------------------------------------------------------------
; osapi_vol_add - a door cell (X: ES = the caller's segment)
; in:  AL = the driver's volume handle, CX = sectors, ES:SI = a NUL label or
;      SI = 0, DX = 0 (the listing claim it used to take, SPEC.md 22.6)
;      ...OR DX != 0: TAKE the BIOS volume whose index is DL - the one
;      OSAPI_VOL_AT answered - with AL the handle; CX and SI unread
; out: CF = 0 and AL = the volume index; CF = 1 refused
;
; THE TAKE (SPEC.md 52.1.1). The boot partition of an installed machine is a
; DVK_BIOS row the kernel adopted before any driver loaded (52.10.3), and
; int 13h is the BIOS's PIO with interrupts OFF on an AT - which loses the PC
; speaker's samples. A DRVC_DISK driver that has proved it reaches the same
; disk with interrupts on hands the row to itself: mounted as it is, nothing
; re-read. Its int 13h drive goes to DV_BUNIT and its base STAYS in
; dsk_vbase, so OSAPI_VOL_AT still names it and dsk_vol_del gives it BACK
; rather than freeing it. dsk_xfer reads the row on every transfer, so the
; next is the driver's. It was a slot of its own, 0x0467, for one cycle; DX
; was RESERVED here, so a flag on this door is six resident bytes cheaper
; and needs no second fence call (kernel size pass 11).
;
; KIND AND UNIT ARE ONE WORD (DV_KIND 0, DV_UNIT 1), so the row changes
; transport in ONE store and needs no IF = 0 bracket: a transfer can never
; see a driver's handle on a BIOS row, or the BIOS's drive on a driver's.
; -----------------------------------------------------------------------------
%if DV_KIND != 0 || DV_UNIT != 1
  %error "osapi_vol_add's take and dsk_vol_del's give-back store DV_KIND and DV_UNIT as one word"
%endif
osapi_vol_add_x:
    call osapi_vol_fence
    jc .no                      ; CF = 1 is the answer as it arrives, and
    or dx, dx                   ; dsk_vol_add's is the answer otherwise
    jnz .take
    call dsk_vol_add
.no:
    retf
.tno:
    stc
.tout:
    pop bx
    retf
.take:
    push bx
    call dsk_vol_row_dl         ; BX = the row; CF = 1 = no such index
    jc .tout
    cmp byte [bx+DV_KIND], DVK_BIOS
    jne .tno                    ; taken already, or not the BIOS's
    mov ah, al                  ; AH = the driver's handle, the row's new unit
    mov al, [bx+DV_UNIT]
    mov [bx+DV_BUNIT], al       ; ...and the BIOS's drive, to give it back to
    mov al, [dsk_vcls]          ; the fence's class serves it from here
    mov [bx+DV_CLASS], al
    mov al, DVK_DRV
    mov [bx+DV_KIND], ax        ; kind and unit together: the row is the
    mov al, dl                  ; driver's from this store on. AL = the index,
    jmp short .tout             ; CF = 0 still from the equal compare

%endif                          ; OS88_DRIVERS
%ifdef OS88_REDIR               ; (kern_small: [dsk_fslist] is raised only by
                                ; the OS88_REDIR arm of disk_mount, so this
                                ; refuses every call there - driver.inc's
                                ; `xor ax, ax / stc / retf` is the same answer)
; -----------------------------------------------------------------------------
; osapi_fs_ent - a door cell (X: ES = the caller's segment), SPEC.md 62.9.1
; in:  ES:SI -> a DSK_DE_SIZE-byte staged SPEC.md 19.1 entry, in the DRIVER's
;      own segment
; out: CF = 0 and AX = the index it landed at; CF = 1 = the listing is full,
;      or this was called from outside FSV_LIST
; clobbers: AX (the output), flags
;
; THE DRIVER APPENDS, IT DOES NOT STAGE. dsk_put_dir is module-internal and
; knows whether this volume's listing is the .lowbss floor or a claim the
; driver itself donated (SPEC.md 22.6); the count is disk_nfiles'; and the
; sort has not run yet. Three pieces of kernel bookkeeping, none of which a
; driver may hold - so it hands over one entry and is told where it went.
;
; [dsk_fslist] IS THE WHOLE FENCE, and it is a gate on the MOMENT rather than
; on the caller. There is no identity test here and there does not need to be:
; the only window in which the flag is up is between disk_mount's two stores
; around FSV_LIST, the kernel is inside a far call to the driver for all of
; it, and nothing else on the machine is running - dsk_xfer's [sch_lock] is
; not even needed, because a mount holds the gfx lock. Outside that window
; every caller is refused, driver or not.
; -----------------------------------------------------------------------------
osapi_fs_ent_x:
    push cx                     ; (NO BX or SI bank: nothing below writes
    push dx                     ; either - dsk_copy_seg_x and dsk_put_dir keep
    push di                     ; every register. Kernel size pass 18, -4)
    cmp byte [dsk_fslist], 0
    je .no
    mov ax, [dsk_fsn]
    cmp ax, [dsk_nmax]
%ifdef DSK_BIGDIR
    jae .full                   ; full: SAY there was more (SPEC.md 22.6.4),
%else                           ; at .full - on into .no's refusal
    jae .no                     ; SPEC.md 19's cap for this volume: the extras
%endif
                                ; are invisible, exactly as they are on a FAT
                                ; volume whose folder overruns it
    mov dx, es                  ; the driver's segment...
    mov di, dsk_ent             ; ...into the mount's own staging entry, which
    mov cx, DSK_DE_SIZE         ; is where every other producer puts one
    push ax
    mov ax, ds                  ; the KERNEL segment, and NOT `mov ax, cs`:
                                ; this body is in .cold now, where CS is
                                ; COLD_SEG and only DS still names KERNEL_SEG
                                ; (SPEC.md 2.6 rule 1)
    call dsk_copy_seg_x
    pop ax
    mov byte [dsk_ent+15], 0    ; THE NAME TERMINATES, whatever arrived. Bytes
                                ; 0..15 are it and font_str reads to a NUL, so
                                ; a driver that filled all sixteen would send
                                ; the renderer into the type word and on
                                ; through the entry - one store against a
                                ; whole class of bug, in the one place every
                                ; redirected entry passes
    call dsk_put_dir            ; AX = the index, and the listing's home is
    inc word [dsk_fsn]          ; the one every volume has (SPEC.md 22.6)
    clc                         ; (`inc` leaves CF alone, so it is said here)
.out:
    pop di
    pop dx
    pop cx
    retf
%ifdef DSK_BIGDIR
.full:                          ; Every shipped driver stops at its first
    inc word [dsk_nover]        ; refusal, so this counts 1 and not the rest,
%endif                          ; and fmv_load grows by DOUBLING for that
.no:
    xor ax, ax
    stc
    jmp short .out

%endif                          ; OS88_REDIR
%ifdef OS88_DRIVERS
; -----------------------------------------------------------------------------
; osapi_vol_del - a door cell (X).  in AL = volume index
; -----------------------------------------------------------------------------
osapi_vol_del_x:
    call osapi_vol_fence
    jc .out
    call dsk_vol_del
.out:
    retf

; -----------------------------------------------------------------------------
; osapi_vol_mount - a door cell (X).  in AL = volume index; out CF = 1 refused
;
; The Mount button (SPEC.md 51.8). UI-task context only, exactly like every
; other file slot: it takes [sch_lock] around int 13h and rewrites the one
; global mount snapshot.
; -----------------------------------------------------------------------------
osapi_vol_mount_x:
    call osapi_vol_fence
    jc .nofence
    push bx
    push dx
    mov dl, al                  ; the INDEX, for the mount - and the row's
    call dsk_vol_row_dl         ; lookup takes it from DL and keeps DL: its
    jc .no                      ; own existence is the check (pass 21, -2)
    call disk_mount_x
.no:                            ; ...and ITS CF is the answer, as the two
    pop dx                      ; refusals' CF = 1 is theirs: every path in
    pop bx                      ; arrives with the carry it returns (`pop`
.nofence:                       ; writes no flag)
    retf
%endif                          ; OS88_DRIVERS

; -----------------------------------------------------------------------------
; osapi_vol_paint lived here: slot 0x026A is dropped (kernel.asm's API table)
; -----------------------------------------------------------------------------

; =============================================================================
; The FAT window (SPEC.md 18.8)
;
; FAT_SEG stopped meaning "the FAT" and started meaning "these DSK_FAT_SECS
; FAT sectors". Same 4,608 bytes, same segment, same alignment - what changed
; is that a 32MB FAT16 volume, whose FAT is 64 sectors, is now mountable at
; all, and that a floppy gets the DEGENERATE case: [dsk_fatwn] covers the
; whole FAT, dsk_fat_window returns on its first compare forever, and not one
; sector of I/O moved.
;
; Every entry access goes through dsk_fat_window, and it guarantees the
; sector asked for AND THE ONE AFTER IT are resident - because a FAT12 entry
; is 12 bits at 1.5 bytes and can straddle the 512-byte boundary. That is the
; case DOS special-cases with two buffers; nine sectors makes it disappear.
; =============================================================================

%endif                          ; KD_BUILD
; -----------------------------------------------------------------------------
; dsk_fat_ofs - where a cluster's FAT entry lives (module internal)
; in:  AX = cluster (already range-checked by the caller)
; out: BX = its byte offset INSIDE THE WINDOW, DX = its absolute FAT sector
; clobbers: BX, DX (the outputs), flags
;
; The two FAT types are split here rather than sharing one byte offset, and
; that is not tidiness: a FAT16 entry's absolute byte offset is clus*2, which
; for the 65,524 clusters the format allows is 131,048 - PAST 16 BITS. The
; sector and the offset within it both fit; their product does not.
; -----------------------------------------------------------------------------
dsk_fat_ofs_x:
    push ax
    cmp byte [dsk_fattype], 0
    jne .fat16
    mov bx, ax                  ; FAT12: off = clus + clus>>1, and the WHOLE
    shr bx, 1                   ; offset fits - the format's 4,084-cluster
    add bx, ax                  ; ceiling puts it under 6,127
    mov dl, bh                  ; DL = off >> 9, the sector (under 12)...
    shr dl, 1
    and bh, 1                   ; ...and BX = off & 511, the offset in it
    jmp short .win
.fat16:
    mov dl, ah                  ; FAT16: 256 entries a sector, so the sector
    mov bl, al                  ; is clus>>8 and the offset (clus & 255)*2 -
    mov bh, 0                   ; neither of which can overflow, while their
    shl bx, 1                   ; product does at 65,524 clusters
.win:
    mov dh, 0                   ; BOTH sectors fit a byte. No `shr reg, cl`
                                ; anywhere in here any more: the byte moves
                                ; are the shifts by 8 and 9, at 2-3 clocks
                                ; where `mov cl, 9 / shr dx, cl` was ~48 - and
                                ; this is dsk_next_clus_x's per-cluster path
    call dsk_fat_window         ; ensure DX and DX+1 are resident - ZF = 1
    je .bad                     ; the load failed                     ; the load failed: there is no offset to give
    mov al, dl                  ; the window-relative sector: at most
    sub al, [dsk_fatw0]         ; [dsk_fatwn]-1 <= 8, so its low byte is all
    shl al, 1                   ; of it, and x512 is x2 into the high byte -
    add bh, al                  ; bounded by the WINDOW and never by the FAT's
.out:                           ; size. CF = 0 out of the add: BX < 5,120
    pop ax
    ret
.bad:
    stc
    jmp short .out

; -----------------------------------------------------------------------------
; dsk_fat_window - make FAT sector DX (and DX+1) resident (SPEC.md 18.8)
; in:  DX = a FAT sector index
; out: ZF = 1 when the window is not resident ([dsk_fatw0] = 0xFFFF, the
;      compare both callers made after the call - kernel size pass 19, -6),
;      every register preserved. A read failure leaves the window
;      invalid, which the next access retries - and dsk_next_clus answers
;      CF=1 for it, which every walker already reads as "the chain ends here"
; -----------------------------------------------------------------------------
dsk_fat_window:
    call kentc_di               ; KENT: push ax..di (SI, DI for the rung)
    push es
    mov ax, [dsk_fatw0]
    inc ax                      ; 0xFFFF: nothing resident - `inc / jz / dec`
    jz .load                    ; where `cmp ax, 0xFFFF` was: a byte less and
    dec ax                      ; no slower, and .load reloads AX from DX
    cmp dx, ax                  ; (size pass vsp1, -1)
    jb .load
    mov bx, ax
    add bx, [dsk_fatwn]
    dec bx                      ; BX = the LAST resident sector, and the
    cmp dx, bx                  ; straddle needs DX+1 as well - so the last
    jb .out                     ; sector is not good enough unless it is the
    jne .load                   ; last of the FAT
    mov bx, [dsk_fatsz]
    dec bx
    cmp dx, bx
    je .out                     ; the final sector: nothing follows it
.load:
    call dskw_flush_x             ; anything dirty goes back before it is lost.
                                ; An eviction flush BEFORE the commit leaks
                                ; clusters and can never cross-link (18.4)
    mov ax, dx
    mov bx, [dsk_fatsz]
    sub bx, [dsk_fatwn]         ; the highest start that keeps the window
    cmp ax, bx                  ; whole - so a straddle at the end of the FAT
    jbe .have                   ; still has its second sector
    mov ax, bx
.have:
    or word [dsk_fatw0], -1
    mov dx, ax                  ; DX = the window's start (the caller's DX is
    mov es, [dsk_fatseg]        ; banked, and the sector it asked for is
    mov cx, [dsk_fatwn]         ; spent): disk_read preserves EVERY register,
    xor bx, bx                  ; so ES:BX, CX and AX all serve FAT2 as they
    add ax, [dsk_fatlba]        ; stand (size pass 10, -11)
    call disk_read_x
    jnc .ok
    cmp byte [dsk_nfats], 2     ; FAT1 unreadable: FAT2 is the redundancy the
    jne .out                    ; format gives for free (SPEC.md 18.3)
    add ax, [dsk_fatsz]
    call disk_read_x
    jc .out
.ok:
    mov [dsk_fatw0], dx
%ifdef OS88_FAT32
    mov word [dsk_fatw0h], 0    ; a FAT12/16 window's high word
%endif
.out:
    cmp word [dsk_fatw0], 0xFFFF    ; ZF = 1: none resident (the banner)
    pop es                      ; (pop writes no flag, nor does kretc_di)
    jmp kretc_di

; -----------------------------------------------------------------------------
; disk_mount - mount a FAT12/FAT16 data floppy (SPEC.md 18.3)
; in:  DL = drive (0 = A:, 1 = B:)
; out: CF=1 if the disk is unreadable, unformatted or fails any SPEC.md 18.2
;      rule (then [disk_nfiles] = 0 and the fallback geometry 9/2 is
;      restored); CF=0 on success with [disk_spt]/[disk_heads]/[disk_nfiles]
;      and the SPEC.md 18.1 variables loaded, the FAT window holding FAT
;      sector 0 (SPEC.md 18.8) and - when the caller aimed one with
;      dsk_dest_x - the sorted listing and its icon references in the
;      caller's store; a mount with no destination, or a quiet one, builds
;      no listing (SPEC.md 22.6.3, 18.9)
; clobbers: nothing but CF
;
; A torn mount is a failed mount, and NO cross-mount state survives: every
; open/refresh fully remounts. [ld_pending] is cleared on entry - a queued
; click indexes the directory being replaced (SPEC.md 18.3 step 1). LBA 0 is read with the fallback geometry
; spt=9/heads=2 - that maps to CHS 0/0/1 under any real floppy geometry, so
; the boot sector is readable before the true geometry is known - except on a
; BIOS boot partition, which takes the boot drive's [dsk_bootspt]/[dsk_boothds].
; -----------------------------------------------------------------------------
disk_mount_x:
    call kentc_bp               ; KENT: push ax..bp






    push es
%ifdef DISK_COUNTERS
    inc word [dsk_dbg_mnt]
%endif

    call dsk_fatw_park          ; the OUTGOING volume's window, banked while
                                ; [disk_drive] still says which one it is
    mov [disk_drive], dl
%if DVK_BIOS != 0               ; the block below SPELLS DVK_BIOS as a zeroed
  %error "DVK_BIOS is no longer 0: dsk_vkind below is stored from AL"
%endif                          ; AL, so the named constant is asserted here
                                ; rather than quietly assumed. Five stores
                                ; through the accumulator are 21 bytes where
                                ; five immediates are 28, and AX is dead here
                                ; by construction: dsk_fatw_park above answers
                                ; in nothing, and dsk_vol_row_x below spends
                                ; AX for its own reasons whichever way it goes
    xor ax, ax
%ifdef DSK_VKIND
    mov [dsk_vkind], al         ; what the BPB rules are checked against
%endif
    mov [dsk_vsecs], ax         ; (SPEC.md 18.2/18.7)
    inc ax
    mov [dsk_vflop], al
    inc ax
    mov [disk_heads], ax        ; the geometry for the LBA 0 read, BEFORE the
    mov al, 9                   ; BPB can supply one - see .nofloppy below
    mov [disk_spt], ax
    push bx
    call dsk_vol_row_dl
    jc .kindok
    ; DV_SECS is loaded FIRST and DV_KIND LAST, because `mov ax, [bx+DV_SECS]`
    ; writes AL and the floppy test below reads it. The other order assembles
    ; to the same twelve bytes and asks `is DV_SECS's low byte zero?`.
    mov ax, [bx+DV_SECS]
    mov [dsk_vsecs], ax
    mov al, [bx+DV_KIND]
%ifdef DSK_VKIND
    mov [dsk_vkind], al
%endif
    ; --- IS IT A FLOPPY? which is not the same question as DV_KIND ----------
    ; Four of the BPB rules below are floppy limits - a FAT of at most
    ; DSK_FAT_SECS, the two geometry whitelists, and the total-sectors bound -
    ; and every one of them used to ask DVK_BIOS, because for as long as BIOS
    ; transport meant a floppy that was the same question.
    ;
    ; SPEC.md 52.10.3 separated them: a BOOT PARTITION is a DVK_BIOS row, so
    ; that the kernel can read it through int 13h before HDD.DRV exists, and
    ; it is a 32MB FAT16 volume whose FAT is far more than nine sectors. Asked
    ; the old way it failed rule 10 and would not mount - which is the mount
    ; refusing the disk the machine had just booted from.
    ;
    ; DV_KIND stays the TRANSPORT, because that is what dsk_xfer needs it for.
    ; This byte is the MEDIUM, and a floppy is a BIOS row whose unit is below
    ; 80h - the same test dsk_geom_pick uses for the cylinder bound, and a
    ; fact about int 13h drive numbers rather than about this OS.
    cmp al, DVK_BIOS
    jne .nofloppy
    test byte [bx+DV_UNIT], 0x80
    jz .kindok                  ; a floppy: vflop stays 1, geometry stays 9/2
    mov ax, [dsk_bootspt]       ; a BIOS HARD DISK - SPEC.md 52.10.3's boot
    or ax, ax                   ; partition - needs its OWN geometry, and this
    jz .nofloppy                ; is the one read that cannot get it from the
    mov [disk_spt], ax          ; BPB: it is the read that FETCHES the BPB.
    mov ax, [dsk_boothds]       ; Never probed: leave the floppy fallback and
    mov [disk_heads], ax        ; let the mount fail honestly
.nofloppy:
%ifdef OS88_IMG
    call dsk_vol_rmv            ; ...BUT A MOUNTED IMAGE ON A FLOPPY HAS A
    sbb al, al                  ; FLOPPY'S MEDIUM (SPEC.md 18.101.7): vflop 2,
    and al, 2                   ; so its BPB is banked for a batch only, LBA 0
    mov [dsk_vflop], al         ; is re-read at every other mount and a
                                ; swapped host fails there - under an image's
                                ; BPB rules still (dsk_bpb_check's mask)
%else
    mov byte [dsk_vflop], 0
%endif
.kindok:
    pop bx
    ; THE GEOMETRY IS SETTLED ABOVE, inside the block that already had the
    ; row. It used to be a second dsk_vol_row_x lookup asking the same two
    ; questions of the same row thirty lines later. Its LBA is not 0 either:
    ; a partition's sector 0 is `base` sectors in, so the wrong geometry does
    ; not merely mis-seek by a track, it asks for a CHS that translates
    ; somewhere else entirely. With 9/2 and a base of 26 the drive was asked
    ; for (1,0,9) and answered LBA 112 - inside the FAT - so the BPB never
    ; validated and the volume "was not an os8088 disk". The machine still
    ; booted, because the BOOT SECTOR probes AH=08h and reads the kernel
    ; correctly; the kernel simply never mounted the volume it had booted
    ; from, which is why this showed up as a Task Manager that could not find
    ; its file and a Disk window with nothing in it rather than as a failure
    ; to start.
    ; **EIGHT IMMEDIATE STORES, THROUGH THE ACCUMULATOR.** `mov word [m], imm`
    ; is SIX bytes and 20 clocks where `mov [m], ax` is THREE and 14, so this
    ; is 31 bytes against 46 and faster on the target machine as well - the
    ; same argument dsk_bpb_check makes for `mov bh, [dsk_vflop]` a page down.
    ; AX is dead here by CONSTRUCTION and not by inspection: the block above
    ; ends at `pop bx`, and every path through it - the row lookup, the floppy
    ; test, the boot partition's geometry - has already spent AX for its own
    ; reasons. The stores are ordered by what AX has to hold; each keeps the
    ; comment that says why it is set. No FAT window state survives a mount:
    ; its three words are dskw_refat's, called below rather than spelled again.
%ifdef OS88_ZIP
.zremount:                      ; ...and where a driver's 06h inside this
%endif                          ; mount starts it again (SPEC.md 18.9.2.1)
    xor ax, ax
    mov [disk_nfiles], ax       ; stays 0 unless the mount fully succeeds
%ifdef OS88_ZIP
    mov [dsk_ioerr], al         ; ...and no tag from an EARLIER transfer may
%endif                          ; restart it: only this mount's 0C6h (18.9.2.1)
%ifdef OS88_FAT32
    mov [dsk_fattype], al       ; no FAT32 arm runs for a volume whose BPB
                                ; was never read (a redirected one, a torn
                                ; mount): the type is re-derived per mount
    mov [dsk_datalbh], ax       ; ...and the data area's high word with it,
                                ; which dsk_fpgdata asks of every type: only
                                ; dsk_bpb_check's .f32 writes it again (it
                                ; was zeroed there, after LBA 0's read)
%endif
    mov [dsk_mntok], al         ; the write gate (SPEC.md 18.4) closes for
                                ; the whole mount: a torn mount leaves it
                                ; closed, so nothing can write a volume
                                ; whose layout was never fully validated
%ifdef DSK_BIGDIR
    mov [ld_pending], ax        ; a queued click indexes the OLD directory;
%else
    mov [ld_pending], al        ; a queued click indexes the OLD directory;
%endif
                                ; never let it run against the new one
    cmp [dsk_keepcwd], al       ; a remount always lands at the root, and
    jne .cwd_kept               ; dskw_* resolve there until dsk_chdir
    mov [dsk_cwd], ax           ; moves - EXCEPT when dsk_chdir is the
%ifdef OS88_FAT32
    mov [dsk_cwd+2], ax         ; (the whole cluster, 19.12.3)
%endif
.cwd_kept:                      ; caller, which is how navigation reuses
                                ; this whole validated pipeline (19.2).
                                ; Asked while AX is still 0: -4 bytes
    inc ax
    mov [dsk_fatwn], ax         ; window itself is invalid until rule 10 has
    inc ax                      ; sized it (SPEC.md 18.8)
    mov [dsk_rover], ax         ; ...and 2 is the allocator hint's first
                                ; cluster
    call dskw_refat0            ; the FAT dirty range and the window's base,
                                ; both of which mean "nothing" - diskw.inc's
                                ; rollback stores exactly these three words.
                                ; Past the rollback's forget of the kept free
                                ; count: the park has flushed, so nothing the
                                ; count moved for is dropped (SPEC.md 18.4.10.1)

%ifdef OS88_REDIR                   ; ...and kern_small CANNOT HAVE ONE EITHER
                                    ; (SPEC.md 62.9.2.3), for a reason one
                                    ; link further back than 96.44.9's: no
                                    ; class is ever published there, so
                                    ; osapi_vol_fence refuses every caller and
                                    ; no row is ever stamped DVK_FILE
    cmp byte [dsk_vkind], DVK_FILE  ; a REDIRECTED volume (SPEC.md 62.9) has
    jne .bpbread                    ; no boot sector, no BPB, no FAT window
    jmp .fsmount                    ; and no directory to walk: everything
%endif                              ; between here and the listing is SECTORS.
                                    ; **AND kern_dos CANNOT HAVE ONE** (SPEC.md
                                    ; 96.44.9): `[dsk_vkind]` is written from a
                                    ; table whose non-BIOS rows the gather
                                    ; already turned FREE, so the test is one
                                    ; that can only answer `jne` and the arm
                                    ; below is reached by falling through
.bpbread:

    ; --- 1. boot sector: read LBA 0, validate the BPB (SPEC.md 18.2) ---
    ; ...unless this volume is FIXED and we have validated it before, in which
    ; case the banked head is the same head and the read is a seek to cylinder
    ; 0 and back for an answer we already have (SPEC.md 18.9.2). A floppy
    ; always reads, because a floppy is the thing that can be swapped.
%ifdef DSK_RAHINT
    ; A LISTING MOUNT EMPTIES §18.95's CACHE FIRST - 2b's test, below - and
    ; then reads LBA 0 THROUGH it (kernel hot-paths pass 1). A full mount is a
    ; navigation or a Refresh and must re-read the disk (step 3), so nothing
    ; it lists may be older than this mount's swap detector; and the swap
    ; detector is this read. So it is a FILL of EIGHT sectors, LBA 0-7 - the
    ; most every floppy geometry SPEC.md 18.2 rule 11 admits has on its first
    ; track, the fallback 9/2 being in force - which on 360KB, 720KB and 1.2MB
    ; is the boot sector AND the FAT window step 2 loads AND, at a root, the
    ; directory's first sectors: what were two or three int 13h before the
    ; first entry is listed are one. Each of those sectors still came off the
    ; platter in this mount, in the very transfer that read LBA 0; the chunk is
    ; tagged with THIS disk's signature (.resig) before anything can ask it.
    call dsk_mquiet             ; (one body for the mount's three asks of
    jc .nolist                  ; 2b's gate: kernel size pass 21, -9 a site)
    call dsk_rah_flush
    mov byte [dsk_rah_lim], 8   ; the fill's ceiling, lowered to the cap
.nolist:
%endif
    call dsk_bpb_bank_get
    jnc .bpb_staged
%ifdef DSK_STREAM
    add word [dsk_mgen], 2      ; the media is being re-read: no READ_SEQ
%endif                          ; cursor or WRITE_SEQ token trusts what it
                                ; knew (18.4.8, 18.4.9)
    push ss
    pop es
    xor ax, ax                  ; LBA 0
%ifdef DSK_RAHINT
    cmp byte [dsk_rah_lim], DSK_RAH_SECS
    jne .thru                   ; a listing mount: the cache is empty (above)
%endif
    inc byte [dsk_rah_busy]     ; NEVER from §18.95's cache: this read is the
    call dsk_rd1_x                ; swap detector itself. Served from a cached
    dec byte [dsk_rah_busy]     ; chunk it would re-sign the OLD disk's boot
                                ; sector, [dsk_sigcur] would never move, and
                                ; every later hit - FAT window included -
                                ; would be the old disk's bytes laid onto the
                                ; new one by the next write. (dec leaves CF)
    jc .jfail
    call dsk_bpb_sig            ; [dsk_sigcur] = which disk this is (18.8.2),
                                ; off the sector we have just read anyway.
                                ; ONLY on this path: it sums dsk_secbuf, which
                                ; the banked path never filled - the bank
                                ; restored the signature along with the head
%ifdef DSK_RAHINT
    jmp short .bpb_staged       ; (the arm is an even 58 bytes since kernel
                                ; size pass 18, so the parity pad that kept
                                ; dsk_next_clus_x at its measured parity is
                                ; gone)
.thru:
    call dsk_rd1_x              ; ...so this misses and fills, off the platter
    inc byte [dsk_rah_lim]      ; disarmed at once, 8 back to DSK_RAH_SECS,
    jc .jfail                   ; BEFORE the failure test (inc leaves CF): a
                                ; refused LBA 0 must not leave the next
                                ; unrelated fill capped
    call dsk_bpb_sig
    mov si, dsk_rah_tab + RAH_SIG ; .resig: every live chunk is the one that
    mov cx, DSK_RAH_RUNS        ; read filled - the cache was emptied for it -
.resig:                         ; so every record takes THIS disk's signature,
    mov [si], ax                ; which dsk_bpb_sig leaves in AX. The fill
    add si, RAH_REC             ; stamped the one mounted before, and a chunk
    loop .resig                 ; of the new disk under the old disk's key is
                                ; the one thing this cache must never hold
%endif
.bpb_staged:
%ifdef DSK_RAHINT
    mov byte [dsk_rah_lim], DSK_RAH_SECS ; ...and on the banked path, which
%endif                          ; never read
    call dsk_bpb_check          ; fills the 18.1 vars + disk_spt/disk_heads
    jc .jfail
%ifndef KD_BUILD                ; (kern_dos draws no desktop)
    ; --- DESK_LEARN: a floppy just mounted settles its drive's KIND off the
    ; medium, if the ROM would not say (SPEC.md 26.4.1). Only a row desk_init
    ; marked DVF_GUESS is touched, so a drive whose ROM answered AH=08h is
    ; never second-guessed by what happens to be in it - and that is also the
    ; whole of the "is it a floppy" test: desk_init marks BIOS floppy rows and
    ; nothing else, and every other writer of DV_FLAGS stores the byte whole,
    ; so a partition or a driver's volume can never carry the bit. The medium
    ; settles the drive only where the medium CAN: 15 sectors a track is the
    ; 1.2MB format and 720 sectors or fewer a 40-track one, and both exist only
    ; on 5.25" media; 720KB and up is 3.5". A 5.25" drive fed an 80-track
    ; 9-sector disk would read as 3.5" here - it is the one medium that fits
    ; both, and on a ROM this old it is by far the rarer drive. It was
    ; desk_learn_x in desk.inc with this one call; AX and BX are nobody's
    ; here, dsk_bpb_bank_put below clobbering AX..DI with nothing carried
    ; across it (kernel size pass 21, -8)
    mov bl, [disk_drive]
    call dsk_vol_row_x
    jc .learnt
    mov al, [bx+DV_FLAGS]
    test al, DVF_GUESS
    jz .learnt                  ; the drive said what it is
    cmp word [disk_spt], 15     ; AL becomes the bit that must FLIP: the
    je .is525                   ; row's own DVF_525, complemented where the
    cmp word [dsk_totsec], 720  ; medium says 5.25" - so it is 0 exactly when
    ja .flip                    ; the guess was right, and the `and` that
.is525:                         ; isolates it sets ZF on every path in
    xor al, DVF_525
.flip:
    and al, DVF_525
    jz .learnt                  ; the guess was right - nothing to repaint
    xor [bx+DV_FLAGS], al
    mov al, [disk_drive]        ; the picture changed: its CELL owes a repaint
    call desk_zs                ; (SPEC.md 26.9), if it is shown at all
    jc .learnt
    call desk_cmark
.learnt:
%endif
    call dsk_bpb_bank_put       ; ...and remember it, if this volume is fixed
%ifdef OS88_FAT32
    call dsk_f32_fsi            ; FSInfo "unknown", once a boot (19.12.7)
%endif

    ; --- 2. the FAT WINDOW's first load (SPEC.md 18.8; ES only, never DS) ---
    ; Not the whole FAT any more - a 32MB FAT16 volume's is 64 sectors and the
    ; window is nine. Sector 0 is read EAGERLY, with its FAT2 fallback, for
    ; one reason: "a torn mount is a failed mount" is a property worth keeping,
    ; and a lazy first fault would move the moment an unreadable disk is
    ; diagnosed to some later cluster walk. Every window after this one faults
    ; in, with the same fallback.
    call dsk_rah_want           ; §18.95's cache, if a shed took it - here
                                ; rather than in the walker, because it now
                                ; serves every read and not only a directory's
                                ; (A LISTING mount's flush is step 1's, where
                                ; LBA 0 is read THROUGH the cache on every
                                ; kernel but kern_dos - kern_mega's arm here
                                ; went with DSK_RAHINT reaching it, SPEC.md
                                ; 18.95.13 - and kern_dos keeps it at step 3:
                                ; its image has twenty bytes left, and its DOS
                                ; program reads a root once a session)
    call dsk_fatw_want          ; ...give a floppy one first, if the machine
                                ; can spare it (SPEC.md 18.8.2)
    call dsk_fatw_pick          ; this volume's own window, if it has one and
    jnc .fat_ok                 ; this is a quiet switch back to it (18.8.1)
%ifdef OS88_FAT32
    xor ax, ax                  ; sector 0 for both: DX alone for FAT12/16,
    cwd                         ; which reads no AX (kern_mega size pass 3, -3)
    call dsk_is32               ; FAT32's first window: sector 0, 32-bit
    jne .fw16
    call dsk_f32_win
    jnc .fat_ok
    jmp short .jfail
.fw16:
%else
    xor dx, dx
%endif
    call dsk_fat_window         ; ZF = 0: the window is resident
    jne .fat_ok
.jfail:                         ; relay: short jc's cannot reach .fail
    jmp .fail
.fat_ok:

    ; --- 2a. is the current directory still ALLOCATED? (SPEC.md 19.2) --------
    ; A dsk_chdir remount carries [dsk_cwd] across, but the directory that
    ; cluster names can have stopped existing in the meantime: dskw_rmdir
    ; removed it from another file-manager window, or the foreign machine
    ; that had this floppy last deleted it. Removing a directory frees its
    ; cluster and nothing more - the sectors still hold intact '.' and '..'
    ; and a 0x00 terminator - so the walk below would mount and list it
    ; perfectly happily, and the next write would commit a directory entry
    ; into space the FAT calls free. dskw_alloc would then hand that same
    ; cluster to the next file and the user's folder would silently
    ; evaporate.
    ;
    ; The FAT is the only witness that can tell the difference, and by now
    ; it is resident: a live directory's entry is a link or an EOC mark,
    ; NEVER 0. Falling back to the root is safe in a way that guessing is
    ; not, and it self-corrects the window too - fmv_load (SPEC.md 22.1)
    ; already records what really happened rather than what it asked for,
    ; so the view's FS_CWD follows us here instead of dangling.
%ifdef OS88_FAT32
    mov ax, [dsk_cwd+2]
    call dsk_is32               ; a FAT12/16 folder is a WORD: whatever high
    je .cw32                    ; word the caller carried, it is 0 here, so
    xor ax, ax                  ; every root test sees the root (19.12.3)
    mov [dsk_cwd+2], ax
.cw32:
    mov [dsk_ch], ax            ; CLU_LD's high half, and CLU_TAX's test as
    or ax, [dsk_cwd]            ; one OR of the two words (kern_mega size
    jz .cwd_ok                  ; pass 3, -8): the root is not a cluster
    mov ax, [dsk_cwd]
%else
    CLU_LD dsk_cwd
    CLU_TAX
    jz .cwd_ok                  ; the root is not a cluster and cannot go
%endif
    call dsk_next_clus_x          ; CF = outside [2, dsk_maxclus]
    jc .cwd_lost
    CLU_TAXC                    ; 0 = free: the directory was removed
    jnz .cwd_ok
.cwd_lost:
    xor ax, ax
    mov [dsk_cwd], ax
%ifdef OS88_FAT32
    mov [dsk_cwd+2], ax
%endif
.cwd_ok:
%ifdef OS88_ZIP
    ; --- 2c. ...and the VOLUME was the disk the head describes (18.9.2.1) ---
    ; A banked head reads no LBA 0, so step 2's FAT load is the first transfer
    ; a swapped Zip disk answers, with 06h - and dsk_fat_window's FAT2 read,
    ; or a window fault under .cwd_lost, took that as a bad sector and read
    ; on: the driver had learned the new disk by then, the read worked, and
    ; the mount finished on the OLD disk's head (QA-6: 0 files, the wrong
    ; free space). dsk_xfer tagged that 06h 0C6h; start again, now reading
    ; LBA 0, because its .fail forgot every bank. (Ten bytes, EVEN with the
    ; arm's six and the store's three less dsk_vol_drop_drv_x's eleven, so
    ; dsk_next_clus_x keeps its measured parity - t_hotpar)
    cmp byte [dsk_ioerr], 0xC6
    jne .cwd_same
    jmp .zremount
.cwd_same:
%endif

    ; --- 2b. a QUIET mount stops here (SPEC.md 18.9) -------------------------
    ; Everything above is the VOLUME - the BPB, the geometry, the FAT window
    ; and the current directory. Everything below is the LISTING, which a file
    ; operation never looks at: dskw_find and fcp_scan walk directory sectors
    ; themselves. So a caller that is switching volumes to read or write a
    ; file, rather than to show one, stops here and skips the scan, the sort
    ; and the per-file icon harvest.
    ;
    ; [disk_nfiles] goes to 0 rather than being left alone, because the
    ; listing buffer still holds the PREVIOUS volume's entries and a stale
    ; count is the one thing that could make a reader believe they are this
    ; volume's. An empty listing is a state the whole kernel already handles;
    ; a wrong one is not. [dsk_lstale] is the debt (dsk_relist paid it; it is
    ; gone, and a loud mount is what clears the flag now).
    call dsk_mquiet             ; ...AND A MOUNT WITH NOWHERE TO PUT A LISTING
    jnc .listing                ; IS QUIET TOO (13.1). A listing has no home
                                ; of its own: it is written into the store its
                                ; CALLER supplied through dsk_dest_x, and a
                                ; caller that supplied none - the boot mount,
                                ; a driver registering a volume, inst_vol_enter
                                ; on every package file call - did not want one
.quiet:                         ; ...and .fsmount's copy of this arrives here
    xor bp, bp                  ; no entries, and the listing is STALE: the
    mov al, 1                   ; same three stores .done makes, so it is
    jmp .publish                ; .done's tail (BP and AL are kretc_es's)
.listing:

    ; --- 3. root-dir scan -> synthesized directory (SPEC.md 19) ---
    ; §18.95's cache WAS DROPPED at step 2, and only on this path. A full mount
    ; is a navigation or a Refresh, and Refresh is exactly a request to re-read
    ; the disk - answered out of a cache it would be a no-op, which is the one
    ; thing it must never be (SPEC.md 18.9's rule for the quiet path, from the
    ; other end). What the scan may still be served is what step 2's FAT
    ; window read itself, after the boot sector - re-read, by this mount. A
    ; QUIET mount does not come through here, so a volume switch and back
    ; keeps the runs, which is the whole win.
%ifdef KD_BUILD
    call dsk_rah_flush          ; (kern_dos: here, as it always was - step 2)
%endif
    ; A sector at a time out of dsk_secbuf, wherever dsk_dirw_get got it from.
    ; DS never leaves the kernel
    ; segment while parsing: raw fields are read via es:, the staged entry is
    ; built in dsk_ent (kernel scratch) and copied out through dsk_put_dir -
    ; which knows whether this volume's listing is the .lowbss floor or a
    ; driver's claim, so nothing below has to (SPEC.md 22.6).
    push ss
    pop es
    call dsk_up_open            ; BP = accepted entry count: in a subdirectory
                                ; the listing OPENS with '..' (SPEC.md 19.5) -
                                ; built before the scan so the scan's entries
                                ; land above it and the sort below never has
                                ; to keep it in place
%ifdef OS88_DRIVERS             ; (kern_small keeps the pair: there the -3
    call dsk_dirw_cwd           ; puts the FAT walk odd, and the entry would
%else                           ; buy that build nothing)
    CLU_LD dsk_cwd              ; the current directory (0 = root at mount;
    call dsk_dirw_start_x         ; dsk_chdir re-enters here, SPEC.md 19.2)
%endif
.rootsec:
    call dsk_dirw_get_x           ; dsk_secbuf = the next directory sector
    jnc .rootok
    jz .scan_done               ; ...the directory ended
    jmp .jfail                  ; ...as against a torn mount, which fails
.rootok:
    mov si, dsk_secbuf          ; ES:SI -> raw 32-byte entry
    mov cx, 16                  ; entries per sector
.entry:
    ; classify, in the binding SPEC.md 19 species order
    mov al, [es:si]             ; name[0]
    test al, al
    jz .scan_done               ; 0x00 = end of directory: stop the scan
    cmp al, 0xE5
    je .skip                    ; deleted
    mov ah, [es:si+DSK_R_ATTR]
    test ah, 0x0E               ; volume label, or hidden or system (DOS
    jnz .skip                   ; convention) - and a LONG-NAME FRAGMENT,
                                ; whose attribute 0x0F carries all three, so
                                ; the spec's mask-then-compare for it is this
                                ; same test and needs no second one
    cmp al, 0x20
    je .skip                    ; a name may not start with a space (spec)
    cmp al, '.'
    je .skip                    ; a subdirectory's own '.' and '..' links:
                                ; navigation uses dsk_dotdot, not these
                                ; (SPEC.md 19.2) - listing them would put
                                ; two undeletable oddities in every folder
    ; accepted: synthesize in kernel scratch, copy out (DS stays kernel)
%ifdef DSK_BIGDIR
    cmp bp, [dsk_nmax]          ; THE CAP IS THE CLAIM'S (SPEC.md 22.6.4): an
    jb .store                   ; entry past it is COUNTED and the walk goes
    inc word [dsk_nover]        ; on, so fmv_load learns how big the folder
    jmp short .skip             ; really is and can grow the claim to fit
.store:
%endif
    call dsk_synth_x              ; ES:SI raw entry -> dsk_ent (SPEC.md 19)
    mov ax, bp                  ; (AX is dead here: .entry reloads AL and AH,
    call dsk_put_dir            ; and nothing past .scan_done reads it) -> the
                                ; listing, wherever it lives
    inc bp
%ifndef DSK_BIGDIR
    cmp bp, [dsk_nmax]
    jae .scan_done              ; the cap: extras are invisible
%endif
.skip:
    add si, 32
    loop .entry
    jmp .rootsec
.scan_done:
    mov es, [dsk_dseg]          ; the sort reads and writes the LISTING, so
    mov bx, [dsk_doff]          ; ES leaves the sector buffer for it
    mov cx, bp                  ; folders first, then by name, and BEFORE the harvest:
    CLU_TSTX dsk_cwd            ; slot i is then filled for whatever entry
    je .sortall                 ; ended up at i, so the icons never have to be
    add bx, DSK_DE_STRIDE       ; permuted alongside the entries (19.4). The
    dec cx                      ; parent link is not IN the sort - it is
.sortall:                       ; always the first entry (19.5)
    ; --- dsk_sortdir, written at its one call (kernel size pass 17) -------
    ; (no frame: BP and ES are all disk_mount_x carries past it - pass 15)





%ifdef DSK_BIGDIR
    ; A SHELL SORT (SPEC.md 19.4.1), because a listing runs to DSK_NENT =
    ; 1,024 entries on this build (22.6.4) and the selection sort below is
    ; n(n-1)/2 compares: 2,016 at 64, 32,640 at 256 and over half a million
    ; at 1,024, at a few hundred cycles each with the case fold - seconds on a
    ; 4.77 MHz 8088 by 256. Knuth's gaps h = 3h'+1, kept in BYTES (h x 24):
    ; each one is found again by climbing the sequence under the last, so
    ; there is no divide and no table. Insertion within a gap only moves an
    ; entry past a STRICTLY greater one, which keeps equal keys in order
    ; inside one gap's pass but not across gaps: a Shell sort is not stable,
    ; and a FAT directory's unique names make that moot.
    ; 0 OR 1 ENTRIES NEED NO TEST of their own: the span is then 0 or one
    ; entry, the gap climb's first step (one entry) is not below it, so the
    ; first gap is 0 and .sh_done is taken before any entry is read. It was
    ; a `cmp cx, 2 / jb .sd_out`, which the compare written inline pushed
    ; out of short reach (kernel size pass 18); every register the test
    ; would have kept is one the sort spends on every other count, so
    ; nothing past .sd_out reads it
    push bp                     ; BP = the gap, in bytes: disk_mount_x's
    mov ax, DSK_DE_STRIDE       ; count is banked across the sort
    mul cx                      ; DX:AX, DX 0: count <= DSK_NENT
    mov bp, ax                  ; BP = the span, the first gap's bound
    add ax, bx
    xchg ax, dx                 ; DX = one past the last entry
.sh_gap:
    xor ax, ax                  ; SI = the largest gap below BP
.sh_seq:
    mov si, ax
    shl ax, 1
    add ax, si
    add ax, DSK_DE_STRIDE       ; AX = 3 x SI + one entry
    cmp ax, bp
    jb .sh_seq
    mov bp, si
    or bp, bp
    jz .sh_done                 ; the 1-gap pass was the last
    mov cx, bx
    add cx, bp                  ; CX = i, the entry being inserted
.sh_i:
    cmp cx, dx
    jae .sh_gap
    mov si, cx                  ; SI = j
.sh_j:
    mov di, si
    sub di, bp                  ; DI = j - gap...
    jc .sh_next
    cmp di, bx                  ; ...unless that is before the first entry
    jb .sh_next
    ; --- THE KEY COMPARE (it was dsk_sdcmp, this its one caller - kernel
    ; size pass 18): CF = 1 exactly when [ES:SI] sorts before [ES:DI].
    ; Folders first (19.4 - the type word's bit 1, set for type 2 alone;
    ; compared REVERSED, so a folder at SI reads as below a file at DI), then
    ; the 16-byte display name, case-folded and NUL-padded, so PAINT.O88
    ; sorts before PAINT2.O88. SI IS DI + BP HERE, so [es:bp+di] reads SI's
    ; byte and only DI walks: SI needs no bank and no `inc`, and the walk
    ; lost a call and a ret besides. `loop` writes no flag, so sixteen equal
    ; bytes fall out with the last `cmp` - equal - still in them
    push cx
    push di
    mov al, [es:di+16]
    mov ah, [es:bp+di+16]       ; [SI]'s type word
    and ax, 0x0202
    cmp al, ah
    jne .cdone
    mov cx, 16
.ncmp:
    mov al, [es:bp+di]          ; [SI]'s byte
    mov ah, [es:di]
    cmp al, ah                  ; EQUAL BYTES NEED NO FOLD - the common case
    je .neq                     ; down a shared prefix, and two calls a byte
    call dsk_upper              ; were most of the compare (measured: 4.3 s
    xchg al, ah                 ; of sort at 1,000 entries on the XT)
    call dsk_upper              ; AH = [SI]'s byte, AL = [DI]'s, both folded
    cmp ah, al
    jne .cdone
.neq:
    inc di                      ; (`inc` writes no CF: sixteen equal bytes
    loop .ncmp                  ; fall out with the last compare's CF = 0)
.cdone:
    pop di
    pop cx
    jae .sh_next                ; [j] does not sort before [j - gap]
    push cx                     ; --- exchange [SI] and [DI] ---
    push di
    mov cx, DSK_DE_STRIDE/2     ; a WORD at a time: half the iterations
.sh_swap:
    mov ax, [es:si]
    xchg ax, [es:di]
    mov [es:si], ax
    inc si
    inc si
    inc di
    inc di
    loop .sh_swap
    pop si                      ; j = j - gap
    pop cx
    jmp short .sh_j
.sh_next:
    add cx, DSK_DE_STRIDE
    jmp short .sh_i
.sh_done:
    pop bp
%else
    cmp cx, 2
    jb .sd_out                     ; 0 or 1 entries are already in order
    mov ax, DSK_DE_STRIDE       ; count * DSK_DE_STRIDE. A MULTIPLY, because
    mul cx                      ; the stride is no longer a power of two -
                                ; count <= DSK_NENT so DX is 0, and DX is
                                ; overwritten on the next line anyway. Every
                                ; register here is banked at entry. The
                                ; stride is the immediate and not the count,
                                ; and the xchg is one byte where a mov is two:
                                ; -3 between them, which pays for most of the
                                ; folder key below and keeps what follows on
                                ; an EVEN shift (tests/unit/t_hotpar.py)
    add ax, bx
    xchg ax, dx                 ; DX = one past the last entry (AX is free:
    mov cx, dx                  ; nothing reads it before the compare loads it)
    sub cx, DSK_DE_STRIDE       ; CX = the last entry: no choice to make for
                                ; it once everything below is placed
.sd_outer:                         ; BX = the slot being filled
    cmp bx, cx
    jae .sd_out
    mov di, bx                  ; DI = the smallest name seen so far
    mov si, bx
.sd_inner:
    add si, DSK_DE_STRIDE       ; SI = the candidate
    cmp si, dx
    jae .sd_placed
    ; THE NAME COMPARE, its one caller's (it was dsk_ncmp, kernel size pass
    ; 12: -4): the flags of an unsigned compare of [SI]'s display name
    ; against [DI]'s. Case-insensitive, because "alphabetical" is what the
    ; user is promised and a FAT short name is uppercase only BY CONVENTION -
    ; dsk_synth_name's sanitizer folds unprintables and nothing else, so a
    ; volume some other tool wrote with lowercase short names would otherwise
    ; sort its whole lowercase half after 'Z'. The 16 bytes are NUL-padded
    ; (dsk_synth zeroes the entry before filling it), so a short name sorts
    ; before a longer one sharing its prefix with no length test anywhere:
    ; PAINT.O88 before PAINT2.O88, because 0 < '2'. `loop` does not touch the
    ; flags on an 8086, so falling out of the bottom means sixteen equal bytes
    ; AND that the last `cmp` is still what `jae` reads
    push cx
    push si
    push di
    ; FOLDERS FIRST (SPEC.md 19.4): the type word's bit 1 is set for type 2
    ; and clear for 0 and 1, and type 3 is never in the sort - so it is the
    ; folder bit, and a package stays mixed in with the files. Compared
    ; REVERSED, [DI]'s key against [SI]'s, so a folder candidate reads as
    ; "below" a file and wins; equal keys fall through to the name compare
    mov al, [es:di+16]
    mov ah, [es:si+16]
    and ax, 0x0202
    cmp al, ah
    jne .sd_ndone
    mov cx, 16                  ; the display-name field (SPEC.md 19)
.sd_ncmp:
    mov al, [es:di]
    call dsk_upper
    mov ah, al                  ; AH = [DI]'s byte, folded
    mov al, [es:si]
    call dsk_upper              ; AL = [SI]'s byte, folded
    inc si
    inc di
    cmp al, ah
    jne .sd_ndone
    loop .sd_ncmp
.sd_ndone:
    pop di
    pop si
    pop cx
    jae .sd_inner                  ; not smaller: keep looking
    mov di, si
    jmp short .sd_inner
.sd_placed:
    cmp di, bx
    je .sd_next                    ; already in place: an entry not moved
    mov si, bx                  ; --- exchange [SI] and [DI], 32 bytes (it
    push cx                     ; was dsk_swapent, this its one caller -
    mov cx, DSK_DE_STRIDE       ; kernel size pass 15) ---
.sd_swap:
    mov al, [es:si]             ; one xchg where a second load and store were
    xchg al, [es:di]            ; (size pass 10, -3)
    mov [es:si], al
    inc si                      ; SI and DI run off the two entries, and
    inc di                      ; .sd_outer reloads both
    loop .sd_swap
    pop cx
.sd_next:
    add bx, DSK_DE_STRIDE
    jmp short .sd_outer
%endif
.sd_out:

    ; Blank EVERY icon slot up front so none ever carries a previous mount's
    ; bytes (SPEC.md 18.3 step 4: fully rewritten every mount) - the harvest
    ; below then only fills the slots that earn an icon.
%ifdef DSK_WANT_ICONS           ; **STEP 4 IS THE DISK WINDOW'S** (SPEC.md
                                ; 96.44.7): a build with nothing to draw an
                                ; icon on has no `disk_icons` to blank and
                                ; nothing to harvest into it. The LISTING
                                ; above stays - 96.47's live resume finds
                                ; HIBERNAT.IMG through it
                                ; SPEC.md 25.8: blanking the INDEX is what
                                ; retires a listing, and the bodies below it
                                ; are simply re-reserved. 64 bytes of stosb
                                ; where this was 2,048 of stosw.
                                ;
                                ; **ES IS LEFT AS [dsk_dseg]**, which the sort
                                ; above has just loaded, and that is the
                                ; change rather than a saving: the index used
                                ; to be at a fixed `.lowbss` address while the
                                ; LISTING could be in a driver's claim, so it
                                ; had to be forced to SS. The two are one
                                ; block in one store now (13.1), so forcing it
                                ; would blank the wrong segment
%ifdef DSK_BIGDIR
    mov ax, bp                  ; THE INDEX FOLLOWS THE ENTRIES STORED, not
    call dsk_ioffx              ; the room (SPEC.md 22.6.4): its base is the
    mov di, [dsk_ioff]          ; boundary past them, and only they are
    mov cx, bp                  ; blanked - so a claim that is then cut down
%else                           ; to fit keeps every byte it still owes
    mov di, [dsk_ioff]
    mov cx, [dsk_nmax]
%endif
    mov al, 0xFF
    cld
    rep stosb

%ifdef OS88_REDIR
    cmp byte [dsk_vkind], DVK_FILE  ; ...and a REDIRECTED volume takes the
    jne .harvest0                   ; CACHE-ONLY pass below: it has no sectors
                                    ; to peek at, and reading an ASSOC.DAT over
                                    ; a cable is the one thing this may not do
    push di                     ; WHICH file class serves it (62.9.19):
    call drv_fs_seg             ; ES:DI = its table, in place - and ES needs
    test byte [es:di+DSV_CAPS], FSCAP_LOCAL ; no bank: both paths below
    pop di                      ; reload it from SS (pop writes no flag)
    jnz .harvloc                ; ...UNLESS ITS READS ARE MEMORY (SPEC.md
                                ; 62.9.2.2), in which case it takes the real
    jmp .fsicons                ; harvest below - the peek is a `rep movsw`
%endif                          ; and the pass was refusing, on the CABLE's
.harvest0:                      ; grounds, a read the RAM disk serves faster
                                ; than the floppy it is being denied. **THE
                                ; INNER `%ifdef OS88_DRIVERS` IS GONE** and
                                ; the OS88_REDIR above is the whole gate now
                                ; (SPEC.md 62.9.2.3): the drv_svc read it was
                                ; protecting is exactly as impossible as the
                                ; volume it asks about, so one symbol says it.
                                ; (The `es:` above is odd, and the parity pad
                                ; that paid for it went with dsk_fat_window's
                                ; odd -5 later in kernel size pass 19:
                                ; dsk_next_clus_x keeps its even shift,
                                ; t_hotpar.py)

%ifdef OS88_ASSOC               ; (kern_small has no call below, and the
                                ; pair after it is this one: kernel size pass
                                ; 20, -2 there)
    push ss                     ; **AND [dsk_dseg] MAY NOT BE LIVE ACROSS THE
    pop es                      ; CALL BELOW** (SPEC.md 66.5.10.2). This is not
                                ; the redundant load Fdisk-15 removed: asc_use_x
                                ; does bank ES, so the pair after the call is
                                ; enough to get the harvest its sector buffer -
                                ; but asc_use_x reaches mem_claim_x, and a claim
                                ; COMPACTS on its refusal path (50.6.2), which
                                ; MOVES the donated listing block this segment
                                ; names. Nothing reads the stale value today,
                                ; because that pair overwrites ES first - which
                                ; is precisely why the next use added between
                                ; the two would be silent. tools/dsegaudit.py
                                ; refuses the WINDOW rather than the read, and
                                ; it is the reason those five bytes are back
%endif

    ; --- 4. icon harvest (SPEC.md 18.3 step 4; failures are NON-fatal) ---
    ; Type-1 entries carry a validated first cluster: peek the file's first
    ; sector, and if it is a v3 .o88 with the embedded-icon flag, its bytes
    ; 32..95 are the 16x16 icon body. Everything else - type 0, iconless,
    ; read failure - gets the all-zero slot (the generic-icon sentinel).
    ; disk_icons is fully rewritten every mount (SPEC.md 29.1).
%ifdef OS88_ASSOC
    call asc_use_x                ; this volume's ASSOC.DAT (SPEC.md 54.7), so
                                ; the loop below can answer most of its icon
                                ; reads without doing them
%endif                          ; ...and kern_small has none (SPEC.md 54.0):
                                ; every icon below is read the slow way
%ifdef OS88_REDIR
.harvloc:                       ; **AND asc_use_x IS ABOVE THIS LABEL** (SPEC.md
                                ; 62.9.2.2): the peek is free and re-keying the
                                ; association cache to this volume is not - it
                                ; reads an ASSOC.DAT the RAM disk almost never
                                ; has and EVICTS the rows 62.9.2.1's own
                                ; lookups live on. The harvest below fills the
                                ; cache from the headers it reads anyway
%endif
    push ss                     ; asc_use reads the disk: put ES back. OUTSIDE
    pop es                      ; the gate - it is the loop's guarantee about
                                ; ES and not asc_use's own cleanup, so it must
                                ; not depend on whether the call happened
    xor dx, dx                  ; DX = entry index
.harvest:
    cmp dx, bp
    jae .harvested
    call dsk_get_dir_dx         ; SI -> dsk_ent, the synthesized entry
    call ico_ref_try            ; a folder, or a body the store already has?
    jnc .h_next                 ; then this entry costs no sector read at all
.h_read:
%ifdef DSK_BIGDIR
    dec word [dsk_hbud]         ; THE PEEK IS BUDGETED (SPEC.md 22.6.4): ~400
    js .h_zero                  ; ms an `int 13h` on the target, so a folder
%endif                          ; of new packages is sixteen of them a visit
                                ; and the generic icon for the rest. A WORD,
                                ; so it cannot count down far enough to wrap:
                                ; two mounts of 1,024 entries is the most one
                                ; listing ever asks of it
%ifdef OS88_FAT32
    mov ax, [si+14]             ; the first cluster's high word, the name's
    mov [dsk_ch], ax            ; +14 on FAT32 and 0 everywhere else
%endif                          ; (19.12.6), through AX (kern_mega size pass 3)
    mov ax, [si+18]             ; first cluster - or, on a redirected volume,
                                ; THE DRIVER'S OPAQUE HANDLE, which is what
                                ; rd_stage puts at @18 and what FSV_READAT
                                ; takes (SPEC.md 62.9.1)
    mov cx, DSK_PEEK            ; ...and DSK_PEEK bytes is every byte below
    call dsk_peek_x             ; reads: the header is 32, the embedded icon
    jc .h_zero                  ; 32..95 and the document glyph
    cmp ax, cx                  ; LD_H_GLYPH..+15. dsk_peek_x hands the asked
    jne .h_zero                 ; count back in CX, so this compare is 2 bytes
                                ; and not 3. **THE WHOLE ASK OR
                                ; NOTHING** - a short answer would leave the
                                ; PREVIOUS entry's header sitting in the
                                ; buffer, and that one is VALID, so a 40-byte
                                ; file would take the icon of the package
                                ; above it in the sort (SPEC.md 62.9.2.2).
                                ; The FAT arm answers the whole ask off one
                                ; sector, so this compare only ever bites a
                                ; redirected volume
    mov si, bx                  ; stage the 32 header bytes, from where
                                ; dsk_peek_x left BX pointing; dsk_ent's
    mov di, dsk_ent             ; directory copy is done with above.
    mov cx, DSK_DE_SIZE         ; A PACKAGE HEADER, not a 19.1 entry - so
                                ; DSK_DE_SIZE (dsk_ent's own width) and never
                                ; DSK_DE_STRIDE, which would be a .bss overrun
                                ; the moment the two diverge. It was a bare
                                ; `32` and that is exactly why it hid
    call dsk_copy_in_x
    cmp word [dsk_ent+0], 0x384F    ; .o88 magic 'O','8'
    jne .h_zero
    cmp byte [dsk_ent+2], PKG_FMT   ; format version (SPEC.md 20.2.0)
    jne .h_zero
    mov al, [dsk_ent+3]             ; BANK the header flags here. dsk_get_dir
%ifdef OS88_ASSOC
    mov [assoc_hflags], al          ; below re-stages the DIRECTORY entry over
                                    ; dsk_ent, so [dsk_ent+3] stops being the
                                    ; header's flags and becomes the fourth
                                    ; character of the file's NAME. The LOAD
                                    ; stays outside the gate: `test al, 1`
                                    ; below is the icon flag and is both
                                    ; builds'
%endif
    test al, 1                      ; embedded-icon flag
    jz .h_noicon                ; ...and an ICONLESS package still gets the
    mov bx, dsk_secbuf+32       ; rest of this: its header may DECLARE
    mov ax, dx                  ; extensions (SPEC.md 54.6), and hanging that
    push dx                     ; off the icon flag skipped precisely the
    mov dx, ss                  ; (LOW_SEG, which SS always is, SPEC.md 2.1:
    call ico_put                ; a byte under the immediate - pass 21) AL =
                                ; the row it took
%ifdef OS88_ASSOC
    cmp al, ICO_R_NONE          ; ...AND THE SHIPPED GLYPH GOES WITH IT
    je .h_noglyph               ; (SPEC.md 54.7.4). A row stored with an EMPTY
                                ; glyph column is not merely incomplete: the
                                ; next HIT on it takes asc_take's `.body` arm
                                ; and REDUCES, which overwrites whatever the
                                ; baked table, the seed or this very harvest
                                ; had resolved. Measured - browse APPS/, force
                                ; one miss, browse it again, and DOS's slot
                                ; goes 7effbfdfb1ff7e00 -> 7e818181b17e3c00,
                                ; after which every .EXE on the machine draws
                                ; its document icon with the wrong glyph in
                                ; it. asc_row_take fills this column out of a v2
                                ; cache row, and the harvest has to fill it
                                ; out of the header, or a package the cache
                                ; does not name can never keep one
    call asc_learn              ; A ROW TAKEN IS A ROW THIS VOLUME'S FILE LACKS
                                ; (SPEC.md 54.7.6.1): post its flush and keep
                                ; the declarations the store cannot hold
    test byte [assoc_hflags], LD_HF_GLYPH
    jz .h_noglyph               ; ships none: the zeros ico_add wrote are the
    mov si, dsk_secbuf+LD_H_GLYPH   ; truth, and a hit reducing the body is
    call ico_glyph_put          ; exactly assoc_img_glyph's own fallback
.h_noglyph:                     ; (DX is still LOW_SEG, where the sector is)
%endif
    pop dx
.h_noicon:                      ; case the declaration ships on first
%ifdef OS88_ASSOC
    call dsk_get_dir_dx         ; the NAME again - the header staged above
                                ; overwrote dsk_ent's copy of it
    call assoc_note_app_x         ; this program is HERE, declares THIS, and
                                ; looks like THAT (SPEC.md 54.3) - no extra
                                ; I/O: the sector is the one just read
%endif                          ; THE RE-STAGE GOES WITH THE CALL: its only
                                ; reader is assoc_note_app, and the next pass
                                ; of this loop calls dsk_get_dir_x itself
.h_zero:                        ; no icon: the slot is already blank
.h_next:
    inc dx
    jmp .harvest
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3: ...so neither arm
.fsicons:
    ; --- 4a'. A REDIRECTED VOLUME'S ICONS, FROM RAM ONLY (SPEC.md 62.9.2.1) --
    ; The harvest above is a sector read per package and there are no sectors
    ; here - but the ANSWER to most of those reads is already in memory, and
    ; asking costs nothing. asc_lookup matches a package on its STEM AND ITS
    ; SIZE, so a hit is the same name and the same byte count: the same
    ; package, not a guess that happens to be plausible. A miss leaves the
    ; blank slot the loop above wrote and 25's generic icon does its job.
    ;
    ; **asc_use_x IS DELIBERATELY NOT CALLED**, and that is the whole design
    ; rather than an omission. It re-keys the cache to [disk_drive] and reads
    ; that volume's ASSOC.DAT - which over a cable is exactly the traffic this
    ; exists to avoid, and would evict the rows that make the pass work. So
    ; the cache is used AS IT STANDS: whatever volume it describes, a row is
    ; only ever spent on a name-and-size match.
    ;
    ; The consequence to know is that this is SESSION STATE. A Link listing
    ; shows a package's icon if the user has browsed the disk it also lives on,
    ; and the generic one after a fresh boot. That is inherent to "only if it
    ; is already in RAM" and not a defect; nothing here may make it otherwise
    ; by going to look.
    push ss                     ; **AND [dsk_dseg] MAY NOT BE LIVE ACROSS THIS
    pop es                      ; LOOP EITHER** (SPEC.md 66.5.10.2), which is
                                ; `.harvest0`'s rule above applied to the pass
                                ; that did not have it. This read
                                ; `mov es, [dsk_dseg]`, and every one of
                                ; `ico_have`, `asc_take_x` and `ico_put` below
                                ; reaches `ico_need` -> `mem_claim_x` since
                                ; SPEC.md 25.9 made the icon bodies a
                                ; machine-wide store - and a claim COMPACTS on
                                ; its refusal path (50.6.2), which MOVES the
                                ; donated listing block that segment names
                                ; (`dsk_dseg_reloc` is its own relocation
                                ; proc). `asc_take_x` banks and restores ES, so
                                ; what the loop got back after a compaction was
                                ; a STALE segment.
                                ;
                                ; Nothing here reads ES at all - `dsk_get_dir_x`
                                ; takes the segment from `[dsk_dseg]` itself
                                ; and answers a KERNEL-segment pointer,
                                ; `ico_put` takes the body's segment in DX, and
                                ; `ico_ref_set` writes through SS - so the load
                                ; was left over from when this loop wrote icon
                                ; BODIES into the listing. It is not merely
                                ; deleted, though: the icon-index blank above
                                ; ends `pop es`, which restores
                                ; `[dsk_dseg]` from `.scan_done`, so deleting
                                ; it would leave the stale segment in ES and
                                ; only make tools/dsegaudit.py go quiet.
                                ; Overwriting it is what closes the window.
    call dsk_icopass            ; THE SAME CLASSIFICATION the harvest above
                                ; makes, which is why it is one routine: a
                                ; folder takes the built-in body out of
                                ; `.text`, a package already in the store
                                ; takes its row, and a document is pass 4b's
                                ; business. The one thing this pass does
                                ; differently is what it does with a MISS -
                                ; nothing, there being no sector here to go
                                ; and read - so `ico_ref_try`'s carry is
                                ; simply not tested. It is a routine rather
                                ; than a loop here because SPEC.md 25.9.5's
                                ; repair walks it too, over a WINDOW's listing
                                ; instead of a mount's
                                ; **AND THEN IT FALLS THROUGH TO PASS 4b**,
                                ; which is what `jmp short .done` used to skip
                                ; (SPEC.md 62.9.2.1). The reason given for
                                ; skipping it was that a redirected volume has
                                ; no program to have learned an icon from, and
                                ; that is not what pass 4b reads: it composes
                                ; from the ASSOCIATION's glyph, which is
                                ; machine-wide and warm out of the boot
                                ; volume's ASSOC.DAT, so a `.TXT` on the RAM
                                ; disk has exactly the same claim on a Note
                                ; Pad page as a `.TXT` on a floppy. It also
                                ; costs no I/O at all - which is the property
                                ; that lets this arm run it - so the two bytes
                                ; that went were buying a volume with LESS
                                ; than the machine already knew

%endif                          ; OS88_REDIR
.harvested:
%endif                          ; DSK_WANT_ICONS

%ifdef OS88_ASSOC
    call dsk_docpass            ; --- 4b. document icons (SPEC.md 54.3) ------
%endif                          ; kern_small composes none (SPEC.md 54.0)
.done:
    mov al, 0                   ; ...the listing is this volume's again...
.publish:
    mov [disk_nfiles], bp       ; publish the count last
    mov [dsk_lstale], al
%ifdef KERN_SMALL
    mov byte [dsk_mntok], 1     ; the volume IS validated: only now open the
%else                           ; write gate...
    mov word [dsk_mntok], 0x0101 ; ...and [dsk_mvok], its medium just read
%endif                          ; (SPEC.md 18.9.1.3)
%ifdef KD_BUILD                 ; CF = 0 on BOTH ways in on every kernel, so
    clc                         ; no `clc` there: .quiet is `xor bp, bp`'s,
%endif                          ; and .done's every way in is a `jae` that
    jmp .out                    ; took (the harvest's, dsk_icopass's and
                                ; dsk_docpass's own exits). kern_dos has no
                                ; harvest, and its selection sort's 0-or-1
                                ; entry `jb .sd_out` reaches .done with CF =
                                ; 1, so it keeps one (kernel size pass 21,
                                ; -1). kern_big's parity nop that stood here
                                ; (the word store's odd byte) went with
                                ; dsk_free_clus_x's .slowj, an odd -3
    ; --- A REDIRECTED VOLUME: ASK THE DRIVER, READ NO DISK (SPEC.md 62.9) ---
    ; Everything the FAT path does between .cwd_kept and the listing is about
    ; SECTORS - the boot sector, the BPB's seventeen rules, the FAT window,
    ; the root directory's extent - and a DRVC_FILE volume has none of them.
    ; What replaces the lot is one question: stand in this folder, and say
    ; what is above it.
%ifndef KD_BUILD                ; ...and the arm itself (SPEC.md 96.44.9)
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3: no volume here
.fsmount:
    mov byte [dsk_spc], 1       ; FSV_DFREE answers BYTES and dsk_free_clus
                                ; answers CLUSTERS, so a redirected volume's
                                ; "cluster" is one sector and both consumers
                                ; of the free figure are untouched (22.7)
%ifdef OS88_FAT32
    mov word [dsk_cwd+2], 0     ; a driver's handle is a WORD: whatever high
%endif                          ; word the caller carried is 0 here (19.12.3)
    mov ax, [dsk_cwd]           ; the opaque handle (62.9.1); 0 = the root
    mov bp, FSV_CHDIR
    call drv_fs_call
    jc .fail                    ; no DRVC_FILE driver published, or it refuses
                                ; this handle. THE MOUNT FAILS, exactly as an
                                ; unreadable boot sector does and for the same
                                ; reason: nothing below may run against a
                                ; folder we are not standing in
    mov [dsk_fsup], dx          ; the parent's handle, which dsk_up_open
                                ; spends - there is no '..' on a disk here to
                                ; read one out of (62.9.1)

    call dsk_mquiet             ; 2b's gate, and 2b's ANSWER: a caller
                                ; switching volumes to READ a file never looks
                                ; at the listing, and an EMPTY one is a state
                                ; the whole kernel handles where a stale one
                                ; is not (SPEC.md 18.9)
                                ; **...AND THE SECOND HALF, WHICH THIS COPY DID
    jnc .fslist                 ; NOT HAVE** (SPEC.md 22.6.3.1). The FAT path's
.fsquiet:                       ; gate is two tests - no DESTINATION is as quiet
    jmp .quiet                  ; as a quiet mount - and osapi_vol_mount is
                                ; named in 22.6.3's own table as a caller that
                                ; supplies none, which is every driver
                                ; registering a volume. Without it `.scan_done`
                                ; below does `mov es, [dsk_dseg]` on a ZERO and
                                ; the icon blank writes [dsk_nmax] = 64 bytes of
                                ; 0xFF at 0000:0000 - interrupt vectors 0..15,
                                ; int 08h among them. The mount COMPLETES and
                                ; the caller repaints; the machine dies at the
                                ; next tick, which is why the RAM disk's Mount
                                ; button read as a freeze rather than a failure

.fslist:
    push ss                     ; dsk_up_open stages (SS IS LOW_SEG)
    pop es                      ; through the kernel segment, so ES only has
    call dsk_up_open            ; to hold something valid until .scan_done
                                ; reloads it from [dsk_dseg]. The parent link,
                                ; type 3, opens the listing exactly as it does
                                ; on a FAT volume - built before the driver's
                                ; entries so the sort below never has to keep
                                ; it in place (19.5)
    mov [dsk_fsn], bp           ; THE DRIVER APPENDS AND THE KERNEL COUNTS
    mov byte [dsk_fslist], 1    ; (62.9.1). osapi_fs_ent is legal only between
    mov bp, FSV_LIST            ; these two stores, because an append outside a
    call drv_fs_call            ; mount would leave disk_nfiles describing a
    mov byte [dsk_fslist], 0    ; listing the sort never saw - and the gate is
    jc .fail                    ; lowered whatever the driver answered, or one
                                ; refusal leaves the cell open all session
    mov bp, [dsk_fsn]           ; what it actually appended, parent link and
    jmp .scan_done              ; all. The sort, the icon blank and the publish
                                ; below are the FAT path's, untouched: two
                                ; places deciding a listing's order is how a
                                ; display index stops meaning what the
                                ; hit-test thinks it means (19.4)
%endif                          ; OS88_REDIR
%endif                          ; KD_BUILD

.fail:
    xor ax, ax                  ; ...and the same here: 15 bytes against 18
    mov [dsk_cwd], ax           ; a failed chdir must not leave the volume
%ifdef OS88_FAT32
    mov [dsk_cwd+2], ax
%endif
    mov al, 2                   ; pointed inside a directory nothing listed
    mov [disk_heads], ax        ; ...and sane fallback geometry is left behind
    mov al, 9
    mov [disk_spt], ax
    stc
.out:
    jmp kretc_es

; -----------------------------------------------------------------------------
; dsk_bpb_check - validate the boot sector's BPB (module-internal)
; in:  dsk_secbuf holds LBA 0
; out: CF=0: the SPEC.md 18.2 table passed; the 18.1 variables and
;      disk_spt/disk_heads are filled, dsk_fattype set per the SPEC.md 19
;      detection. CF=1: reject; nothing guaranteed stored (the caller
;      resets the fallback).
; clobbers: AX..DI, ES and flags (disk_mount_x reads none of them after)
;
; Rule 1 runs via one es: word compare against the sector in low memory;
; the boot sector's BPB (offsets 11..28) is then staged into dsk_bpbh (kernel
; .bss) and every later rule runs on plain DS reads - odd-offset word loads
; are plain 8086 loads, no alignment requirement exists. The BPB is
; HOSTILE: each rule protects a specific downstream consumer (18.2), and
; the two failure modes the table exists to prevent are a divide fault or
; hang with sch_lock held and a read landing outside its buffer.
; -----------------------------------------------------------------------------
dsk_bpb_check:                  ; (no frame: its one caller, disk_mount_x,
                                ; carries none of AX..DI or ES across it -
                                ; kernel size pass 15, -8)

    ; A BANKED head skips rules 1 and 2 and the staging, and only those (SPEC.md
    ; 18.9.2): it passed rules 1 and 2 when it was banked (both are asked of
    ; the sector, and the jump byte is not banked), the bytes in dsk_bpb ARE
    ; that sector's, and dsk_secbuf now holds something else entirely. Every
    ; rule from 3 down still runs, because re-validating costs no I/O and a
    ; bank that has been corrupted in RAM must not be trusted further than a
    ; sector off the disk. READ-AND-CLEAR: the flag is for exactly one call,
    ; and a leaked 1 would skip rule 1 on a sector that never passed it.
    xor ax, ax
    xchg al, [dsk_bpbpre]       ; read AND clear in one (-2)
    or al, al
    jnz .staged

    ; rule 1: boot signature 0xAA55 at bytes 510..511
    push ss
    pop es
    cmp word [es:dsk_secbuf+510], 0xAA55
    jne .jfail1

    ; rule 2: BS_jmpBoot[0] in {0xEB, 0xE9} (MS-spec first validity test).
    ; Asked of the SECTOR, beside rule 1, because the jump byte is not staged:
    ; a banked head passed both when it was banked and neither can change in RAM
    mov al, [es:dsk_secbuf+DSK_B_JMP]
    cmp al, 0xEB
    je .r2ok
    cmp al, 0xE9
    jne .jfail1
.r2ok:
    ; stage the BPB fields rules 3..16 read, so they read plain DS (SPEC.md
    ; 18.2) - offsets DSK_B_BPS..DSK_B_BPS+DSK_BPB_SZ-1 and nothing else
    mov si, dsk_secbuf+DSK_B_BPS
    mov di, dsk_bpbh
    mov cx, DSK_BPB_SZ
    call dsk_copy_in_x
%ifdef OS88_BIGVOL
    xor ax, ax                  ; ...and a volume past 32MB counts its
    cmp [dsk_bpb+DSK_B_TOT16], ax   ; sectors in TotSec32 (SPEC.md 18.7.5):
    jne .tothi                  ; folded into the SAME staged word plus the
    mov ax, [es:dsk_secbuf+32]  ; pad byte, so every rule below reads one
    mov [dsk_bpb+DSK_B_TOT16], ax   ; place and the bank carries it for free.
    mov al, [es:dsk_secbuf+34]  ; AL is 0 on the TotSec16 arm, which is the
.tothi:                         ; pad's value there
    mov [dsk_bpb+DSK_B_TOTHI], al
%endif
.staged:
    mov bh, [dsk_vflop]         ; FOUR rules below ask this and `cmp byte
                                ; [mem],1` is five bytes against `cmp bh,1`'s
                                ; three. BH survives: BX is first written at
                                ; rule 14, dsk_copy_in_x banks everything it
                                ; touches and never names BX, and `mul` writes
                                ; only AX and DX
%ifdef OS88_IMG
    and bh, 1                   ; ...the FLOPPY bit alone: an image on a
                                ; floppy (vflop 2, SPEC.md 18.101.7) has a
                                ; floppy's medium and an image's BPB rules -
                                ; any geometry, bounded by its DV_SECS
%endif

    ; rule 3: bytes/sector == 512 exactly (disk_read moves exactly 512)
    cmp word [dsk_bpb+DSK_B_BPS], 512
    jne .jfail1
    ; rule 4: sectors/cluster a power of two, capped at 64 (0 would
    ; divide-fault below; 128 makes a 65,536-byte cluster, which overflows
    ; dskw_clbytes' word to 0 - a divide fault in fcp_chunkset under the gfx
    ; lock, and fcp_clspan's max() then under-spans a mixed pair so a copy
    ; skips the tail of every source cluster. The MS spec notes >32KB
    ; clusters break most tools; DOS never formats them)
    mov al, [dsk_bpb+DSK_B_SPC]
    dec ax                      ; 1..64 as "value-1 <= 63": 0 wraps to 0xFF
    cmp al, 63                  ; and fails, as rule 6 asks its {1, 2}
    ja .jfail1
    mov ah, al
    inc ah
    test al, ah                 ; (x-1) AND x == 0: {1,2,4,...,64} - one
    jnz .jfail1                 ; range test for the zero and the cap
                                ; (kernel size pass 21, -3)
    ; rule 5: reserved sectors >= 1 (the FAT starts at RsvdSecCnt)
    cmp word [dsk_bpb+DSK_B_RSVD], 1
    jb .jfail1
    ; rule 6: FAT copies in {1, 2}
    mov al, [dsk_bpb+DSK_B_NFATS]
    dec ax                      ; {1, 2} as "value-1 <= 1": 0 wraps to 0xFF
    cmp al, 1
    ja .jfail1
%ifdef OS88_FAT32
    ; FATSz16 = 0 is FAT32's layout (SPEC.md 19.12.2). [dsk_fatsz] is a COPY
    ; on kern_mega - FAT32's FATSz32 is not where FATSz16 is staged, and the
    ; staged 0 cannot be overwritten because the bank re-checks it
    mov ax, [dsk_bpb+DSK_B_FATSZ]
    mov [dsk_fatsz], ax
    xor ax, ax
    mov [dsk_fatsz32], ax       ; ...and the FAT12/16 layout's high words
    mov [dsk_maxclus+2], ax     ; ([dsk_datalbh] is disk_mount_x's, at the top)
    cmp [dsk_bpb+DSK_B_FATSZ], ax
    jne .r7
    ; --- FAT32's own rules (SPEC.md 19.12.2), AX = 0, and then the SHARED
    ; rules 9, 11 and 12 below - a fixed disk's, BH = 0 - with rule 10's
    ; FATSz16 >= 1 not asked (FAT32's is FATSz32's, at .f32); rule 13 is where
    ; the two layouts part (.r13d). They were .f32's own copies until kern_mega
    ; size pass 3 (-24)
    test bh, bh                 ; no floppy is FAT32 - the format needs
    jnz .jfail1                 ; 65,525 clusters, and a floppy claiming it is
    cmp [dsk_bpb+DSK_B_ROOTN], ax   ; hostile or broken. Rule 7: no root
    jne .jfail1                 ; region, the root is a chain
    cmp [dsk_bpb+DSK_B_FSVER], ax
    jne .jfail1
    jmp short .r9
.r7:
%endif
    ; rule 7: root entries >= 1, <= 512, and a whole-sector count
    ; ((RootEntCnt*32) mod 512 == 0 <=> RootEntCnt mod 16 == 0)
    mov ax, [dsk_bpb+DSK_B_ROOTN]
    dec ax                      ; 1..512 as "value-1 <= 511" - 0 wraps to
    cmp ax, 511                 ; 0xFFFF and fails - and then back for the
    ja .jfail1                  ; whole-sector test, which needs only the low
    inc ax                      ; nibble and so only AL
    test al, 15
    jnz .jfail1
    ; rule 8, "the sector count is not 0", is RULE 14's now (SPEC.md 18.2):
    ; FirstDataSec is at least 3, so a count of 0 borrows there, and nothing
    ; between here and there divides by it or bounds a loop with it
    ; rule 9: media byte in {0xF0, 0xF8..0xFF}
%ifdef OS88_FAT32
.r9:
%endif
    mov al, [dsk_bpb+DSK_B_MEDIA]
    cmp al, 0xF0
    je .r10
    cmp al, 0xF8
    jae .r10
.jfail1:                        ; relay: the early rules' jumps land here,
    stc                         ; and rule 9 falls in - and a relay to a
    ret                         ; `stc / ret` IS one, a byte shorter than the
                                ; jump to it (kernel size pass 18, -1)
.r10:
    ; rule 10: FATSz16 >= 1, and on a FLOPPY <= DSK_FAT_SECS. On a
    ; DRIVER-BACKED volume there is no cap at all - the FAT is a WINDOW now
    ; (SPEC.md 18.8), and rule 16 below proves the declared FAT actually
    ; covers its own cluster count, which is the check this cap was standing
    ; in for. A 32MB FAT16 volume declares 64 sectors and mounts.
    mov ax, [dsk_bpb+DSK_B_FATSZ]
%ifndef OS88_FAT32              ; (kern_mega: a FATSz16 of 0 is FAT32's, which
    test ax, ax                 ; reaches here off its own rules with BH = 0,
    jz .jfail1                  ; and so skips the floppy cap; FAT12/16 never
%endif                          ; arrives with one)
    test bh, bh                 ; BH is 0 or 1 - [dsk_vflop], masked above on
    jz .r11                     ; kern_big - so a test is the compare
    cmp ax, DSK_FAT_SECS
    ja .jfail1
.r11:
    ; rules 11 and 12: the geometry. On a floppy these are the real-geometry
    ; whitelists, and their job is to stop a hostile spt*heads product from
    ; zeroing disk_read's CHS divisor and divide-faulting with sch_lock held.
    ; A driver-backed volume never reaches that divisor - its driver owns the
    ; addressing - so the bound is only that the product cannot overflow.
    mov ax, [dsk_bpb+DSK_B_SPT]
    test bh, bh
    jz .r11d
    or ah, ah                   ; {8,9,15,18,21,36} walked as DELTAS in AL,
    jnz .jfail1                 ; where `sub al, imm8` is the two-byte
    sub al, 8                   ; accumulator form and `cmp ax, imm8` was
    je .r12                     ; three. A floppy spt is a byte, which is what
    dec al                      ; makes AL enough - and AX is dead past here,
    je .r12                     ; rule 12 reloading from dsk_bpb
    sub al, 6
    je .r12
    sub al, 3
    je .r12
    sub al, 3
    je .r12
    sub al, 15
    jne .jfail1
    jmp short .r12
.r11d:
    dec ax                      ; 1..63 as one range: the CHS sector field is
    cmp ax, 62                  ; six bits, and 0 wraps to 0xFFFF and fails
    ja .jfail1
.r12:
    mov ax, [dsk_bpb+DSK_B_HEADS]
    dec ax                      ; both arms are "value-1 <= N": a floppy has
    mov cx, 254                 ; one head or two, a driver-backed volume
    test bh, bh                 ; 1..255, the CHS head field being eight bits.
    jz .r12d                    ; 0 wraps to 0xFFFF and fails, which is the
    mov cl, 1                   ; case the rule exists for. AX is dead past
.r12d:                          ; here and CX is rule 13's own to write
    cmp ax, cx
    ja .jfail1
.r13:
    ; rule 13: on a floppy, TotSec16 <= spt*heads*80, so every in-volume LBA
    ; stays CHS-reachable under disk_read's cyl<80 guard. On a driver-backed
    ; volume the DRIVER declared the partition's length when it registered
    ; the volume, and the question stops being "is this geometry plausible"
    ; and becomes the sharper "does this volume claim to be bigger than the
    ; partition it lives in" (SPEC.md 18.7).
    test bh, bh
    jz .r13d
    mov ax, [dsk_bpb+DSK_B_SPT]
    mul word [dsk_bpb+DSK_B_HEADS]  ; AX = spt*heads (<= 72), DX = 0
    mov cl, 80                      ; ...so AL is all of it, and a BYTE
    mul cl                          ; multiply makes AX = spt*heads*80
                                    ; (<= 5760; pass 21, -1 and faster)
    jmp short .r13c             ; ...and the SAME compare as a driver's
.r13d:
%ifdef OS88_FAT32
    cmp word [dsk_bpb+DSK_B_FATSZ], 0
    je .f32                     ; FAT32's rule 13 and on are its own
%endif
    mov ax, [dsk_vsecs]
    test ax, ax
    jz .r14                     ; the driver did not say: nothing to check -
.r13c:                          ; which is what a driver serving a partition
%ifdef OS88_BIGVOL              ; past 32MB declares (18.7.5). AX = the limit:
    cmp byte [dsk_bpb+DSK_B_TOTHI], 0   ; a 24-bit count is past any word,
    jne .jfail2                 ; so no floppy and no DECLARED partition
%endif                          ; holds one
    cmp [dsk_bpb+DSK_B_TOT16], ax
    ja .jfail2
.r14:

    ; the raw fields are now trusted, and dsk_spc, dsk_nfats, dsk_fatlba and
    ; dsk_fatsz ARE four of them (SPEC.md 18.1: they alias the staged BPB, see
    ; the .bss) - the volume's extent, [dsk_totsec], at rule 14 where the
    ; count is loaded

    ; derived layout (SPEC.md 19 detection; all sums carry-checked - a
    ; hostile RsvdSecCnt near 0xFFFF must reject, not wrap)
    mov ax, [dsk_bpb+DSK_B_ROOTN]
    mov cl, 4
    shr ax, cl                  ; RootDirSectors = RootEntCnt/16 (rule 7:
    mov [dsk_rootsecs], ax      ; an exact multiple), <= 32
    mov al, [dsk_nfats]
    cbw                         ; (1 or 2: rule 6 above)
    mul word [dsk_fatsz]        ; AX = NumFATs*FATSz16: <= 18 on a floppy,
    jc .jfail2                  ; but a DRIVER volume's FATSz16 has no cap
                                ; (rule 10), so a hostile one overflows the
                                ; word and would put the root inside the FAT
    add ax, [dsk_fatlba]
    jc .jfail2
    mov [dsk_rootlba], ax       ; first root-dir LBA
    add ax, [dsk_rootsecs]
    jc .jfail2
    mov [dsk_datalba], ax       ; FirstDataSec
    mov bl, [dsk_spc]
    xor bh, bh
    mov ax, [dsk_bpb+DSK_B_TOT16]
%ifdef OS88_BIGVOL
    mov dl, [dsk_bpb+DSK_B_TOTHI]   ; DX:AX = the count, 24 bits (SPEC.md
    mov dh, 0                   ; 18.7.5)
    mov cx, dx                  ; ...and [dsk_totsec] its word CLAMP: FFFFh
    neg cx                      ; past 64K sectors (CF = a high part), which
    sbb cx, cx                  ; the cache never serves past anyway (18.7.5)
    or cx, ax
    mov [dsk_totsec], cx
%else
    mov [dsk_totsec], ax        ; ...the volume's extent, which §18.95's
%endif                          ; fill clamps against: reading to the end of a
                                ; track near the end of a small volume asks for
                                ; sectors that are not there, and dsk_xfer
                                ; answers that with a cylinder-guard failure
                                ; the caller would read as an unreadable file
    ; rule 14: FirstDataSec <= TotSec - and FirstDataSec + SecPerClus <=
    ; TotSec, which is "at least one cluster exists", is rule 15's
    ; CountOfClusters >= 1: the same comparison, asked once
    ; CountOfClusters = (TotSec - FirstDataSec) / SecPerClus
    sub ax, [dsk_datalba]
%ifdef OS88_BIGVOL
    sbb dx, 0                   ; ...24 bits over 8
    jc .jfail2                  ; (a borrow out of the top: rule 14)
    cmp dx, bx                  ; a quotient past a word is a divide FAULT,
    jae .jfail2                 ; with sch_lock held: refuse it first
%else
    jc .jfail2                  ; rule 14
    xor dx, dx
%endif
    div bx                      ; BX = spc >= 1
    ; rule 15: 1 <= CountOfClusters < 65525 (FAT32 is out of scope -
    ; dead after rule 13 on a floppy, and live on any other volume: rule 13
    ; bounds a declared one only by its DV_SECS and skips one that declared
    ; none). Asked as "count-1 < 65524", 0 wrapping to 0xFFFF and failing:
    ; one compare for both ends, and the FAT type's below asked of count-1
    ; too, so the two `inc`s rebuild the highest cluster (pass 21, -2)
    dec ax
    cmp ax, 65524
    jae .fail
    ; FAT type from the cluster count ALONE (SPEC.md 19): < 4085 = FAT12
    cmp ax, 4084                ; (count-1 < 4084 <=> count < 4085)
    sbb dl, dl                  ; 0xFF below 4085, 0 at or above it...
    inc dx                      ; ...so DL = 0 FAT12, 1 FAT16, and DL is
    mov [dsk_fattype], dl       ; rule 16's test below (DX is dead here)
    inc ax
    inc ax
    mov [dsk_maxclus], ax       ; CountOfClusters+1 = highest valid cluster
    ; rule 16: the FAT must cover its own cluster count, or dsk_next_clus
    ; would read past the end of it. entries = CountOfClusters+2.
    ;
    ; **In SECTORS, not bytes**, and that is the FAT window's doing: a
    ; FAT16 volume with 65,000 clusters needs 130,004 FAT bytes and declares
    ; 254 FAT sectors, and BOTH `entries*2` and `FATSz16*512` are past 16
    ; bits. Neither product is needed - the comparison is a sector count
    ; against a sector count, and every term of it fits.
    inc ax                      ; AX = entries (<= 65,526: no wrap)
    test dl, dl
    jnz .cap16
    mov dx, ax                  ; FAT12: ceil(entries*1.5) bytes
    inc dx                      ; = entries + ceil(entries/2), and entries
    shr dx, 1                   ; is <= 4,086 here so the bytes fit
    add ax, dx
    call dsk_bytes_secs_x       ; ...as whole sectors. DX comes back a copy of
    jmp short .capcmp           ; AX and .capcmp reads AX alone
.jfail2:                        ; the second relay, .jfail1 having gone out of
.fail:                          ; range half way down - the answer itself, as
    stc                         ; there (-1), and the routine's own refusal
    ret                         ; too, HERE where every jump from rule 13 on
                                ; reaches it short (kernel size pass 20, -2)
.cap16:
    test al, al                 ; FAT16: 256 entries a sector, so the count
    mov al, ah                  ; is entries>>8 rounded up - written as a
    mov ah, 0                   ; test rather than a +255, which wraps. The
    jz .capcmp                  ; byte move IS the shift, and mov writes no
    inc ax                      ; flag, so the test still stands
.capcmp:
    cmp ax, [dsk_fatsz]
    ja .fail

    ; the FAT window's size (SPEC.md 18.8): as much of the FAT as fits, which
    ; for every floppy geometry is ALL of it - so the window degenerates to
    ; the snapshot it replaced and no floppy pays a sector of extra I/O.
    mov ax, [dsk_fatsz]
    cmp ax, DSK_FAT_SECS
    jbe .wsz
    mov ax, DSK_FAT_SECS
.wsz:
    mov [dsk_fatwn], ax
.geom:

    ; all 16 rules passed: the geometry fields become disk_read's own
    mov ax, [dsk_bpb+DSK_B_SPT]
    mov [disk_spt], ax
    mov ax, [dsk_bpb+DSK_B_HEADS]
    mov [disk_heads], ax

    ; ...and whether a transfer run may cross a HEAD on this machine (SPEC.md
    ; 18.93.1). The boot sector already paid for the answer - a canary over its
    ; own load - so this is a test of one word, not a probe.
    ;
    ; It is a fact about THE MACHINE'S BIOS and not about this volume, which is
    ; why nothing here looks at [disk_spt]. It did, once: the loader published
    ; its run bound and this compared that against the mounted volume's spt.
    ; That reads correctly on the volume the loader loaded from and wrongly on
    ; any other - a 286 booting 1.44MB publishes 18 (a TRACK there), and
    ; mounting a 360KB disk or a 17-sector hard disk made 18 > spt true and
    ; turned the crossing back ON, on the one BIOS class that cannot do it.
    cmp word [boot_cylrun], 1   ; the loader writes that word on ONE path: the
    sbb al, al                  ; one where a run crossed a head and the canary
    inc ax                      ; came back right: AL = 0 if it is 0, else 1.
    mov [dsk_cylrun], al        ; Zero is the kernel image's
                                ; own value, so "it fell back", "it never had
                                ; cause to look" and "this image predates the
                                ; canary" are one answer and it is the cautious
                                ; one.
    clc
    ret
%ifdef OS88_FAT32
; --- FAT32's rules (SPEC.md 19.12.2) from rule 13, BH = 0. Every count
; is 32-bit and every sum carry-checked: a hostile FATSz32 must refuse, not
; wrap into a data area that starts inside the FAT
.f32:                           ; (rules 1-12 passed above, FAT32's own and
    mov ax, [dsk_bpb+DSK_B_EXTF]    ; the shared) mirroring off with a live FAT other
    and ax, 0x8F                ; than the first is refused: this kernel
    cmp ax, 0x80                ; reads FAT 0 (19.12.2)
    ja .f32no
    mov ax, [dsk_bpb+DSK_B_FSZ32]   ; rule 10: FATSz32 >= 1
    mov dx, [dsk_bpb+DSK_B_FSZ32+2]
    mov [dsk_fatsz], ax
    mov [dsk_fatsz32], dx
    mov cx, ax
    or cx, dx
    jz .f32no
    cmp byte [dsk_nfats], 1     ; FirstDataSec = Rsvd + NumFATs * FATSz32
    je .f32one
    add ax, ax
    adc dx, dx
    jc .f32no
.f32one:
    add ax, [dsk_fatlba]
    adc dx, 0
    jc .f32no
    mov [dsk_datalba], ax
    mov [dsk_datalbh], dx
    mov [dsk_rootlba], ax       ; no root region: an empty one where the data
    and word [dsk_rootsecs], 0  ; starts, so nothing classifies a sector as it
    or word [dsk_totsec], -1    ; past 64K sectors by construction (the cache
                                ; never serves past 32MB, 18.7.5)
    mov si, [dsk_bpb+DSK_B_TOT32]   ; DI:SI = TotSec32, all 32 bits: 2TB
    mov di, [dsk_bpb+DSK_B_TOT32+2]
    mov cx, [dsk_vsecs]         ; rule 13: a length the driver declared
    jcxz .f32r14                ; bounds it (0 = unknown, past a word)
    or di, di
    jnz .f32no
    cmp si, cx
    ja .f32no
.f32r14:
    sub si, ax                  ; rule 14: DataSec = TotSec32 - FirstDataSec,
    sbb di, dx                  ; and not negative
    jc .f32no
    mov bl, [dsk_spc]           ; (BH is 0 since rule 13: kern_mega size pass 3)
    mov ax, di                  ; CountOfClusters = DataSec / spc, 32 over 8
    xor dx, dx                  ; in two divides that cannot overflow
    div bx
    mov cx, ax
    mov ax, si
    div bx                      ; CX:AX = the count
    jcxz .f32low                ; rule 15: 65,525 <= count <= 0FFFFFF5h
    cmp cx, 0x0FFF
    jb .f32cnt
    ja .f32no
    cmp ax, 0xFFF5
    ja .f32no
    jmp short .f32cnt
.f32low:
    cmp ax, 65525
    jb .f32no
.f32cnt:
    add ax, 1                   ; [dsk_maxclus] = count + 1, a dword
    adc cx, 0
    mov [dsk_maxclus], ax
    mov [dsk_maxclus+2], cx
    mov byte [dsk_fattype], 2
    mov si, [dsk_bpb+DSK_B_RCLUS]   ; RootClus in [2, maxclus]
    mov di, [dsk_bpb+DSK_B_RCLUS+2]
    mov [dsk_rclus], si
    mov [dsk_rclus+2], di
    or di, di
    jnz .f32rhi
    cmp si, 2
    jb .f32no
.f32rhi:
    cmp di, cx
    ja .f32no
    jb .f32rok
    cmp si, ax
    ja .f32no
.f32rok:
    mov si, [dsk_bpb+DSK_B_FSINF]   ; FSInfo: a sector inside the reserved
    cmp si, [dsk_fatlba]        ; area, or none (0, 0FFFFh, or anything that
    jb .f32fs                   ; is not inside it - advisory, so a bad one is
    xor si, si                  ; ignored rather than refused, 19.12.7)
.f32fs:
    mov [dsk_fsinfo], si
    add ax, 1+127               ; rule 16: the FAT holds an entry for every
    adc cx, 0                   ; cluster, 0..maxclus, at 128 a sector:
    mov dx, 7                   ; ceil((maxclus + 1) / 128) <= FATSz32
.f32sh:
    shr cx, 1
    rcr ax, 1
    dec dx
    jnz .f32sh
    cmp cx, [dsk_fatsz32]
    ja .f32no
    jb .f32win
    cmp ax, [dsk_fatsz]
    ja .f32no
.f32win:
    mov word [dsk_fatwn], DSK_FAT_SECS  ; FATSz32 >= 512 by rule 15: the
    jmp .geom                   ; window is always full
.f32no:
    stc
    ret
%endif

; -----------------------------------------------------------------------------
; dsk_ent_zero - blank the staged directory entry (module-internal)
; out: dsk_ent is 32 zero bytes; CX and DI clobbered, everything else kept
;
; NOT a `rep stosw`: ES is LOW_SEG at both call sites and DS never points
; there (SPEC.md 2.1), which is why the loop is written by hand.
; -----------------------------------------------------------------------------
dsk_ent_zero:
    mov di, dsk_ent
    mov cx, DSK_DE_SIZE/2
.zero:
    mov word [di], 0
    inc di
    inc di
    loop .zero
    ret

; -----------------------------------------------------------------------------
; dsk_synth_name - a raw entry's DISPLAY NAME: stem[.ext], trimmed, sanitized
; in:  ES:SI -> a raw 32-byte directory entry (ES = LOW_SEG)
; out: dsk_ent @0.. holds the name, NOT terminated; DI -> the byte after it,
;      so DI - dsk_ent is its length (0..12)
; clobbers: AX, BX, CX, DI, flags
;
; dsk_synth's name half, on its own because it has TWO callers: the staged
; entry every listing and OSAPI_FILE_FIND record is built from, and
; dsk_byclus's, which names one level of an OSAPI_FILE_PATH answer (SPEC.md
; 19.2.4). One formatter is what makes a path's spelling of a folder the
; same as the listing's, KANJI escape and sanitizer included - the slot
; carried its own 8.3 formatter once, and it was 69 bytes that could disagree.
; -----------------------------------------------------------------------------
dsk_synth_name:
    mov di, dsk_ent
    xor bx, bx                  ; BX = the field's offset in the raw entry,
    mov cx, 8                   ; CX = its width: the stem first...
    call .part
    mov bx, DSK_R_EXT           ; ...then the extension, whose `ret` is ours
    mov cx, 3
.part:                          ; one field, trimmed of trailing spaces
    add bx, cx                  ; BX = one past the field's end, and BX - CX
.trim:                          ; stays the field's start as both count down
    cmp byte [es:bx+si-1], ' '
    jne .live
    dec bx
    loop .trim
    ret                         ; all spaces: nothing at all, not even a dot
.live:
    sub bx, cx                  ; BX = the field's start, CX = its length -
    jz .copy                    ; and ZF its zero test: the stem has no prefix...
                                ; (an `or bx, bx` re-asked it until kernel
                                ; size pass 21)
    mov byte [di], '.'          ; ...and a non-blank extension follows a dot
    inc di
.copy:
    mov al, [es:bx+si]          ; THE SANITIZER, its one caller's (it was
    cmp al, 0x21                ; dsk_sanit, kernel size pass 12: -4): '_'
    jb .sfold                   ; for any byte outside 0x21..0x7E, so OEM-
    cmp al, 0x7E                ; codepage bytes never reach the font renderer
    jbe .sok                    ; (SPEC.md 19). A KANJI-escape 05h first byte,
.sfold:                         ; which this turned into E5h before the
    mov al, '_'                 ; sanitizer until size pass 10, folds to '_'
.sok:                           ; from either: the test was dead
    mov [di], al
    inc di
    inc bx
    loop .copy
    ret

; -----------------------------------------------------------------------------
; dsk_synth - synthesize one staged directory entry (module-internal)
; in:  ES:SI -> an ACCEPTED raw 32-byte root entry (ES = LOW_SEG);
;      the SPEC.md 18.1 variables are valid
; out: dsk_ent holds the 32-byte staged entry (SPEC.md 19): display name
;      @0 (NUL-padded, sanitized), type word @16, first cluster @18, size
;      word @20 (clamped), zero @22..31
; clobbers: flags
;
; DS stays the kernel segment throughout - every raw field is read with an
; es: override, and the entry is built in kernel scratch.
; -----------------------------------------------------------------------------
dsk_synth_x:
    call kentc_di               ; KENT: push ax..di - SI banked too, which it
                                ; never moves, for kretc_di's rung (-3)

    call dsk_ent_zero           ; zero the staged entry first: the name's
                                ; NUL padding and bytes 22..31 fall out
    call dsk_synth_name         ; display name @0: stem[.ext], trimmed,
                                ; sanitized (SPEC.md 19)

    ; --- @18: first cluster = raw FstClusLO, verbatim even when type=0 ---
    mov ax, [es:si+DSK_R_CLUS]  ; ...and HELD in AX for the range test below
    mov [dsk_ent+18], ax
%ifdef OS88_FAT32
    xor dx, dx                  ; FAT12/16: FstClusHI is ignored (19.1)
    call dsk_is32
    jne .hi16
    mov dx, [es:si+DSK_R_CZL]   ; FAT32: FstClusHI @20 is the cluster's high
    and dh, 0x0F                ; word, and the listing carries it in the
    mov [dsk_ent+14], dx        ; name's +14 (SPEC.md 19.12.6), which a
.hi16:                          ; twelve-character name never reaches
    mov [dsk_ch], dx            ; (DX is reloaded below: pass 3, -4)
%endif
    ; --- @20: size dword - lo word at 20, hi at 22 (SPEC.md 19). It was one
    ;     word clamped to 0xFFFF, and a 116KB module listed as 65535. HELD in
    ;     DX:BX and stored at .size, by every species but a walkable folder ---
    mov dx, [es:si+DSK_R_SIZE+2]
    mov bx, [es:si+DSK_R_SIZE]
    ; --- @16: type 2 = subdirectory, and nothing else about it is trusted:
    ;     a folder's size field is zero by spec, and its first cluster is
    ;     validated exactly like a file's because dsk_chdir will walk it
    ;     (SPEC.md 19.2). Tested first - the ext rule below must never see
    ;     a directory, or a folder literally named "X.O88" would type as a
    ;     package and reach the loader.
    ;
    ;     CX is the type the entry EARNS if its cluster passes, so the two
    ;     species share one range test: a directory we cannot walk is type 0
    ;     (listed, inert, never enterable), and a walkable one keeps the zero
    ;     size dsk_ent_zero left - both halves, a hostile entry can carry
    ;     either. One test where there were two, and the size stored once.
    ;     CL alone: both of dsk_synth_name's exits are a `loop` run out, so
    ;     CH is 0 already (kernel size pass 21, -1)
    mov cl, 2
    test byte [es:si+DSK_R_ATTR], 0x10
    jnz .clus

    ; --- @16: type word = 1 iff ext == "O88" AND the file is under 1MB AND
    ;     size >= 1 AND first cluster in [2, dsk_maxclus] (SPEC.md 19) -
    ;     a garbage entry can never reach the loader as type 1
    cmp byte [es:si+DSK_R_EXT], 'O'
    jne .size
    cmp word [es:si+DSK_R_EXT+1], '88'  ; both 8s in one compare (kernel
    jne .size                   ; size pass 18, -6, and a compare less an
                                ; entry)
    cmp dh, PKG_FILE_HI >> 8    ; the file must be under 32MB (DH: the same
                                ;   3 bytes as `cmp dx, imm8`, so nothing hot
                                ;   moves - PKG_FILE_HI a multiple of 256,
                                ;   kernel.asm asserts it). It was `test dx,
    jae .size                   ; dx` - the file had to fit 16 bits - and what
                                ; changed it is that APP_MAX_SIZE no longer
                                ; bounds a FILE (SPEC.md 19.1). It bounds the
                                ; primary segment's image+bss, which is all it
                                ; ever meant. LIFTING THIS ALONE IS A DEFECT:
                                ; a 70KB file's size LOW word is 4,608, a
                                ; plausible small package, so ld_run_body step
                                ; 1 tests the high word before it trusts the
                                ; low one (SPEC.md 21) - the two are one
                                ; change
    mov di, bx                  ; ...and not EMPTY, which is BOTH words zero.
    or di, dx                   ; It was `cmp word [..SIZE], 1 / jb`, right
    jz .size                    ; while the high word had to be 0 and wrong
                                ; the moment it did not: a parts package of
                                ; exactly n x 65,536 bytes has a low word of
                                ; 0 and was typed 0 - not a package - here,
                                ; while ld_take's own test (`or cx,cx / jnz
                                ; / or dx,dx / jz .bad`) launched it by name
    dec cx                      ; CX = 1, a package - if the cluster passes
.clus:
    call dskw_clok              ; AX in [2, dsk_maxclus]? (diskw.inc's ten)
    jc .size                    ; no: type 0, and its size is shown
    mov [dsk_ent+16], cl        ; the low byte: dsk_ent_zero zeroed the high
    dec cx                      ; a folder (2 -> 1) skips the size; a package
    jnz .typed                  ; (1 -> 0) stores it like any file
.size:
    mov [dsk_ent+20], bx
    mov [dsk_ent+22], dx
.typed:
    jmp kretc_di

; -----------------------------------------------------------------------------
; dsk_up_open - open a listing with the parent link '..' (module-internal,
;               19.5): the mount's two listing paths, FAT and redirected
; in:       nothing
; out:      BP = the entries staged - 0 at the root; 1 in a subdirectory, the
;           32-byte entry at listing index 0: name '..', TYPE 3, the parent's
;           first cluster at +18, size 0
; clobbers: AX, flags (dsk_ent)
;
; Type 3 is what makes this safe to put in the listing at all. It behaves
; like a folder everywhere that navigates and everywhere that draws, but it
; is NOT one to Rename or Delete, and a name comparison against '..' would be
; a poor way to know that - a volume is allowed to hold a real file called
; '..' precisely because dsk_synth's own species filter drops the on-disk
; dot entries and never re-surfaces them (19.2). The fact belongs in the
; entry, not in a string.
;
; A '..' link that cannot be read gets cluster 0 - the root - rather than no
; entry at all. Losing the row would strand the user in a folder whose only
; way out is Root Folder, and the root is where Root Folder would take them.
; -----------------------------------------------------------------------------
dsk_up_open:
    xor bp, bp
    CLU_TSTX dsk_cwd            ; (AX is clobbered: kern_mega size pass 3)
    je .out                     ; the root has no parent
    push cx
    push di
    call dsk_ent_zero           ; the name's NUL padding and the unused tail
    mov word [dsk_ent+0], '..'  ; both fall out of it; then two bytes
    mov byte [dsk_ent+16], 3    ; type 3 = the parent link (SPEC.md 19) - a
                                ; BYTE: dsk_ent_zero zeroed its high one
                                ; (kernel size pass 21, -1)
%ifdef OS88_REDIR
    cmp byte [dsk_vkind], DVK_FILE
    mov ax, [dsk_fsup]          ; (loaded either way - `mov` writes no flag -
    je .have                    ; and dsk_dotdot_x answers over it: kernel
                                ; size pass 18, -2) a REDIRECTED volume
%endif                          ; carries no '..' entry on a disk to read
                                ; one out of, so FSV_CHDIR
    call dsk_dotdot_x           ; answered it and disk_mount banked it in
%ifdef OS88_FAT32
    jnc .hv                     ; [dsk_fsup] (SPEC.md 62.9.1). The handle is
    xor ax, ax                  ; opaque, so this is the ONLY source there is
    mov [dsk_ch], ax            ; (CLU_HI0, out of the 0 in hand)
.hv:
    push word [dsk_ch]          ; FAT32: the listing's high word is in the
    pop word [dsk_ent+14]       ; name's +14 (SPEC.md 19.12.6), and FAT12/16's
                                ; is 0: dsk_up_x's .u16 zeroes [dsk_ch] on its
                                ; one way to CF = 0, and every CF = 1 lands
                                ; above. A redirected volume's handle jumps
                                ; past, to the 0 dsk_ent_zero left (kern_mega
                                ; size pass 3, -10)
%else
    jnc .have
    xor ax, ax
    CLU_HI0
%endif
.have:
    mov [dsk_ent+18], ax
    pop di
    pop cx
    xor ax, ax                  ; ...at index 0
    call dsk_put_dir
    inc bp
.out:
    ret

; -----------------------------------------------------------------------------
; dsk_sortdir - sort synthesized directory entries, folders first, by name (19.4)
; in:       BX = the first entry's LOW_SEG offset, CX = how many from there,
;           ES = LOW_SEG
; out:      those entries with the folders first, each group in ascending
;           name order
; clobbers: AX, BX, CX, DX, SI, DI, flags - its one caller, disk_mount_x,
;           carries only BP and ES past it (kernel size pass 15)
;
; BX rather than disk_dir because the parent link (SPEC.md 19.5) is not part
; of the sort: it occupies slot 0 in a subdirectory and stays there, so the
; caller hands this the entry AFTER it.
;
; Called at the END of the directory scan and BEFORE the icon harvest, and
; that order is the whole reason this touches ONE array. disk_icons[i]
; belongs to disk_dir[i], so a sort run after the harvest would have to
; permute a second 2KB array in lockstep - twice the movement and a standing
; invitation for the two to drift apart. Harvesting afterwards fills slot i
; for whatever entry ended up at i, and the question never arises.
;
; kern_small: a selection sort, n <= DSK_NENT (32), so at most 31 exchanges
; of DSK_DE_STRIDE bytes whatever the input, where a bubble sort's worst case
; is 496. What it spends instead is comparisons - 496 of them at 16 bytes -
; and those are byte loads out of ES with nothing copied in or out. kern_big
; (DSK_BIGDIR) sorts up to DSK_NENT = 1,024 with a Shell sort (SPEC.md 19.4.1).
;
; DS never points at LOW_SEG (SPEC.md 2.1), so there is no rep cmpsb or
; movsb anywhere here: those want DS:SI, and this segment is the one thing
; the module refuses to give them. Both operands are read and written with
; es: overrides instead.
; -----------------------------------------------------------------------------
; (written at disk_mount_x's .sortall, its one caller: kernel size pass 17)

; -----------------------------------------------------------------------------
; dsk_upper - fold one name byte to upper case (module-internal)
; in:  AL = a byte
; out: AL = it, with 'a'..'z' folded
; clobbers: AL (the output), flags
; -----------------------------------------------------------------------------
dsk_upper:
    cmp al, 'a'
    jb .out
    cmp al, 'z'
    ja .out
    sub al, 'a'-'A'
.out:
    ret

; -----------------------------------------------------------------------------
; dsk_peek_x - the head of a file, whichever transport (SPEC.md 20.14.6.2)
; in:  AX = its first cluster on a FAT volume, or THE DRIVER'S OPAQUE HANDLE
;      on a redirected one (SPEC.md 62.9.1); CX = how many bytes, <= 512
; out: CF=0 - AX bytes of the file, from its byte 0, at LOW_SEG:dsk_secbuf,
;      with ES = LOW_SEG and BX = dsk_secbuf. AX is what ARRIVED and may be
;      less than CX. CF=1 - the transport refused.
; clobbers: AX (the output), BX, CX, ES, CF - DX, SI, DI and BP are all
;           preserved, which the icon harvest's entry index depends on
;
; THREE PLACES WANTED THE SAME NINE INSTRUCTIONS and each had written them
; out: the loader's header peek (SPEC.md 21 step 2), the icon harvest's
; (62.9.2.2) and the compression sniff's (20.14.6). They differ in ONE thing
; and it is not the transport - it is how much of a short answer each will
; take, so THE COUNT IS AN OUTPUT and the strictness stays at the call site.
;
; **THE FAT ARM READS A WHOLE SECTOR WHATEVER IT WAS ASKED FOR**, so it
; answers CX and the slack past EOF comes free - unrelated bytes that every
; caller's own magic test throws out. A redirected volume has no sectors and
; delivers exactly what is there, which is why the harvest and the sniff
; compare: a short answer would leave the PREVIOUS entry's bytes in the tail
; of the buffer, and those are VALID, so a 40-byte file would take the icon
; of the package above it in the sort. The LOADER deliberately does not
; compare - build/filler.o88 is 370 bytes, so a package shorter than the 512
; it asks for is an ordinary thing and `ld_check_hdr` is what judges it.
;
; It costs no extra `int 13h` on the FAT arm: the peek is a one-sector
; `disk_read`, SPEC.md 18.95's cache fills the slot to the end of the track,
; and the data read that follows comes straight back out of it.
; -----------------------------------------------------------------------------
dsk_peek_x:
%ifdef OS88_REDIR               ; DX, SI, DI and BP are preserved on BOTH
    push dx                     ; builds and only ONE has to work at it: the
    push si                     ; FAT arm below spends none of them
    push di                     ; (dsk_clus2lba_x and dsk_xfer both push what
    push bp                     ; they touch), so the four saves are the
%endif                          ; REDIRECTED arm's - DX is the segment it
                                ; hands the verb, DI:SI the 32-bit offset and
                                ; BP the verb itself. The contract is the same
                                ; sentence either way; it is 8 bytes of
                                ; kern_small that is not
    push cx                     ; ...and the asked count, which is the
                                ; driver's to spend and which both arms answer
    push ss                     ; ES = LOW_SEG, for BOTH arms and for the way
    pop es                      ; out (SPEC.md 2.1)
%ifdef OS88_REDIR
    cmp byte [dsk_vkind], DVK_FILE
    jne .fat
    mov dx, ss                  ; DX:BX and never ES:BX (SPEC.md 51.8) - this
    mov bx, dsk_secbuf          ; site wants LOW_SEG in a general register
    xor si, si                  ; DI:SI = offset 0, in 32 bits: the head of
    xor di, di                  ; the file
    mov bp, FSV_READAT
    call drv_fs_call            ; ...and it restores ES, so the way out below
    jmp short .out              ; needs only BX. AX is the count it delivered
.fat:
%endif
    DSK_C2LBA                   ; the first sector of the first cluster IS the
    jc .out                     ; file's first 512 bytes, so peek semantics
    call dsk_rd1_x              ; are exact (SPEC.md 21 step 2)
    pop ax                      ; ...and a whole sector arrived, so the answer
    push ax                     ; is the whole ask. CF is dsk_rd1_x's still
.out:
    mov bx, dsk_secbuf          ; the contract's other half, and neither this
    pop cx                      ; nor the pops touch a flag
%ifdef OS88_REDIR
    pop bp
    pop di
    pop si
    pop dx
%endif
    ret

; -----------------------------------------------------------------------------
; dsk_clus2lba - map a cluster number to its first LBA
; in:  AX = cluster number
; out: CF=0, AX = first LBA of that cluster;
;      CF=1 if AX < 2 or AX > [dsk_maxclus] (AX undefined)
; clobbers: AX (the output), CF
;
; LBA = dsk_datalba + (AX-2) * dsk_spc, in 32 BITS (SPEC.md 18.7.5): the
; high word goes to [dsk_c2hi], which is an ANSWER and not the transfer's -
; the caller copies it to [dsk_lbahi] (dsk_c2arm_x) at the moment it moves
; the sector, because a FAT lookup in between is a metadata transfer that
; must read [dsk_lbahi] as 0. Every register but AX is preserved, as it was.
; -----------------------------------------------------------------------------
dsk_clus2lba_x:
    push dx
%ifdef OS88_FAT32
    cmp byte [dsk_fattype], 2   ; FAT32: AX:[dsk_ch] (SPEC.md 19.12.3)
    jne .w16
    call dsk_f32_c2lba
    jmp short .out
.w16:
%endif
    cmp ax, 2
    jb .bad
    cmp ax, [dsk_maxclus]
    ja .bad
    dec ax
    dec ax
    mov dl, [dsk_spc]
    xor dh, dh
    mul dx                      ; DX:AX = (cluster-2) * spc
%ifdef OS88_BIGVOL
    add ax, [dsk_datalba]
    adc dx, 0
    mov [dsk_c2hi], dx          ; the high word, for dsk_c2arm_x
%else
    test dx, dx                 ; kern_small: rules 14/15 bound it inside
    jnz .bad                    ; TotSec16, and DX != 0 is CF=1 anyway
    add ax, [dsk_datalba]
    jc .bad
%endif
    SKIPF1                      ; CF = 0 on both arms: kern_small's from the
                                ; `jc`, and kern_big's `adc dx, 0` cannot carry
                                ; (test al, imm8 over .bad's stc keeps it -
                                ; kernel size pass 15; every caller reads CF)
                                ; - (cluster-2) * spc is under 2^22, so DX is
                                ; far below 0FFFFh
.bad:
    stc
.out:
    pop dx
    ret

%ifdef OS88_BIGVOL
; dsk_armp - AX:[dsk_lbahi] = the dword at BX (the two helpers' common half)
dsk_armp:
    mov ax, [bx+2]
    mov [dsk_lbahi], ax
    mov ax, [bx]
    ret

; -----------------------------------------------------------------------------
; dsk_c2arm_x - arm the next transfer with [dsk_c2hi] (SPEC.md 18.7.5)
; in:  nothing; out: nothing, every register AND THE FLAGS preserved
;
; What every data caller does between the answer and the transfer: the high
; word dsk_clus2lba_x (or the directory walker) produced becomes the one the
; very next dsk_xfer reads. Called IMMEDIATELY before that transfer, never
; earlier - a FAT lookup in between would carry it into the FAT.
; -----------------------------------------------------------------------------
; dsk_c2lba_arm_x - dsk_clus2lba_x, and on CF=0 dsk_c2arm_x: the pair every
; caller that moves the cluster's first sector NEXT was spelling out. A
; refused cluster arms nothing. DSK_C2LBA is the call, or the plain
; dsk_clus2lba_x on kern_small, which has no high word to arm
dsk_c2lba_arm_x:
    call dsk_clus2lba_x
    jc dsk_c2arm_ret            ; ...and on success, falls into the arm
dsk_c2arm_x:
    push ax
    mov ax, [dsk_c2hi]
    mov [dsk_lbahi], ax
    pop ax
dsk_c2arm_ret:
    ret
%endif

; -----------------------------------------------------------------------------
; dsk_fatw_park - bank the outgoing volume's window (SPEC.md 18.8.1)
; in:  [disk_drive] still names the volume being left
; out: nothing; clobbers AX and flags (disk_mount_x, its one caller, zeroes
;      AX next), every other register preserved - DX carries the new drive
;
; Called at the very top of disk_mount, before [disk_drive] moves. A volume
; with no window of its own has nothing to bank - its sectors are about to be
; overwritten by whatever mounts next, which is the old behaviour exactly.
;
; **A dirty window is flushed here.** Carrying dirt across a switch would mean
; dskw_flush later writing to a volume that is no longer current, and the LBAs
; are volume-relative (SPEC.md 18.7) - it would land on the wrong disk. In
; practice this never costs an I/O: every commit point already flushes, so the
; window is clean by the time a copy switches away.
; -----------------------------------------------------------------------------
dsk_fatw_park:
    push bx                     ; (AX: disk_mount_x zeroes it next, pass 15)
    cmp word [dsk_fatw0], 0xFFFF
    je .bank                    ; nothing resident: nothing to flush - but the
                                ; bank is still written below, because 0xFFFF
                                ; must OVERWRITE whatever the slot held. Skip
                                ; it and a window dskw_refat invalidated
                                ; (rolled-back FAT edits still in the claim's
                                ; bytes) is resurrected by the next quiet
                                ; pick under the sector number of an EARLIER
                                ; park - zombie allocations reach the disk,
                                ; and if the window slid in between, FAT
                                ; sectors are read and flushed under the
                                ; wrong LBA
    cmp word [dsk_fatd0], 0xFFFF
    je .bank
%ifdef DSK_STREAM
    call dws_hpark              ; A HELD STREAM'S FAT IS BANKED, NOT WRITTEN
    jnc .bank                   ; (SPEC.md 18.8.5): its window stays, so a hop
%endif                          ; costs no seek to the FAT and back
    call dskw_flush_x             ; CF is not propagated: a flush that fails has
                                ; already lost those bytes, and refusing the
                                ; mount would lose the volume as well
.bank:
    call dsk_fatw_slotd         ; BX = this volume's saved-sector word
    jc .out
    mov ax, [dsk_fatw0]
    mov [bx], ax                ; unconditional: banking 0xFFFF is what makes
%ifdef OS88_FAT32
    mov ax, [dsk_fatw0h]        ; ...and its high word (19.12.4)
    mov [bx+dsk_fatwwh-dsk_fatww], ax
%endif
                                ; an invalidate stick across a switch (the
                                ; pick reads it as "owe a load", one 9-sector
                                ; reload at worst)
    mov ax, [dsk_sigcur]        ; ...and WHICH DISK those bytes came off
    mov [bx+DVOL_MAX*4], ax     ; (18.8.2). [dsk_sigcur] still describes the
                                ; OUTGOING volume here - this runs at the top
                                ; of the mount, before the new boot sector is
                                ; read - which is exactly the one we are
                                ; banking
.out:
    pop bx
    ret

; -----------------------------------------------------------------------------
; dsk_fatw_pick - point the window at the incoming volume's (SPEC.md 18.8.1)
; out: CF=0 the window is already loaded and holds a valid sector; CF=1 = the
;      caller owes it a load
; clobbers: AX, BX, flags
;
; Only a QUIET mount (SPEC.md 18.9) may reuse a banked window. A full mount is
; a re-validation of the whole volume - the disk may have been swapped - so it
; takes the load, and "a torn mount is a failed mount" survives untouched.
; -----------------------------------------------------------------------------
dsk_fatw_pick:                  ; (no bank: disk_mount_x reads neither AX nor
                                ; BX after it - kernel size pass 15)
    mov word [dsk_fatseg], FAT_SEG
    call dsk_fatw_slotd
    jc .homeless
    mov ax, [bx+DVOL_MAX*2]     ; the claim, or FAT_SEG for the pin; the saved
    or ax, ax                   ; sector is at [bx]
    jz .homeless                ; no home at all - dsk_fatw_want makes this
    mov [dsk_fatseg], ax        ; unreachable, and .homeless is why that is
                                ; safe to rely on rather than to assert
    cmp byte [dsk_quiet], 0
    je .load
    cmp word [bx], 0xFFFF
    je .load
    mov ax, [bx+DVOL_MAX*4]     ; IS IT STILL THE SAME DISK? (SPEC.md 18.8.2)
    cmp ax, [dsk_sigcur]        ; the boot sector this mount just read - and
    jne .load                   ; a different disk: reload, do not trust it.
                                ; 0 = nothing banked needs no test of its own:
                                ; [dsk_sigcur] is NEVER 0 here (dsk_bpb_sig's
                                ; `inc` on a zero sum, and a bank row holds
                                ; only what a mount signed), so a 0 is a
                                ; different disk (kernel size pass 21, -4)
    mov ax, [bx]                ; (the equal compare left CF = 0, and `mov`
    mov [dsk_fatw0], ax         ; keeps it) still resident, and nothing can
%ifdef OS88_FAT32
    mov ax, [bx+dsk_fatwwh-dsk_fatww]
    mov [dsk_fatw0h], ax
%endif
%ifdef DSK_STREAM               ; have overwritten it: this window is ours
    jmp dws_hret                ; ...and so is a held stream's dirt (18.8.5):
%else                           ; its tail, CF = 0 as the equal compare left
    ret                         ; it (kernel size pass 20: -1, paired in the
%endif                          ; parity window with dsk_vol_drop_drv_x's -1;
                                ; the `ret` was a held -1 since pass 14, and
                                ; the odd byte this pass's window wanted)
.homeless:                      ; ABOUT TO WRITE THE KERNEL'S OWN WINDOW
    call dsk_fatw_evict         ; WITHOUT HOLDING THE PIN (SPEC.md 18.8.3), so
                                ; nobody may go on believing they hold it: the
                                ; holder's dsk_fatww would still say "sector N
                                ; resident" and its next quiet mount would
                                ; reuse another disk's FAT. dsk_fatw_want does
                                ; not let this happen; the invariant is
                                ; enforced here as well because THIS is the
                                ; routine that would do the damage
%ifdef DSK_STREAM
.load:                          ; ...and a homeless volume LOADS as well:
    call dws_hload              ; a held stream's volume, re-read or rehomed,
                                ; loses the hold (18.8.5). The same disk,
                                ; reused above, keeps its dirt
%else
.load:
%endif
    stc
.out:
    ret

; -----------------------------------------------------------------------------
; dsk_bpb_sig - which disk is this? (SPEC.md 18.8.2)
; in:  ES = LOW_SEG and dsk_secbuf holds LBA 0, just read and validated
; out: [dsk_sigcur] = a 16-bit signature, never 0
; clobbers: AX, CX, SI, flags - its one caller, disk_mount_x, runs
;      dsk_bpb_check next, which clobbers all three itself
;
; The whole 512 bytes, rotated between adds so the sum is position-sensitive
; rather than a plain checksum. The sector is already in RAM - the mount has
; just read and validated it - so this is arithmetic, not I/O, which is the
; entire reason the revalidation is affordable at every switch.
;
; **What it can and cannot tell apart, stated plainly.** It catches a disk
; swapped for one of a different size, format, label or contents-of-sector-0.
; It CANNOT tell apart two disks whose boot sectors still sum alike - a dd'd
; pair, or two serials that happen to sign the same. It used to be every pair
; of os8088-built disks of one geometry, while tools/os88disk.py pinned
; BS_VolID at 0x88000888; os88disk.py now derives the serial from the
; volume's content and slots every shipped image apart, and this machine's
; Format, Clone and Write Img stamp a fresh one (SPEC.md 18.8.2.1, 18.8.2.2).
; -----------------------------------------------------------------------------
dsk_bpb_sig:                    ; (no bank: dsk_bpb_check runs straight
    xor ax, ax                  ; after it and frames nothing - pass 15, -6)
    mov si, dsk_secbuf
    mov cx, 256
.sum:
    add ax, [es:si]
    rol ax, 1                   ; position-sensitive: two sectors holding the
    inc si                      ; same bytes in a different order differ
    inc si
    loop .sum
    or ax, ax
    jnz .ok
    inc ax                      ; 0 is the "nothing banked" value in
.ok:                            ; dsk_fatwsig, so a real sector must not be it
    mov [dsk_sigcur], ax
    ret

; -----------------------------------------------------------------------------
; dsk_fatw_want - give a FLOPPY its own FAT window too (SPEC.md 18.8.2)
; in:  [disk_drive] = the volume being mounted
; out: nothing; clobbers AX..DI and flags (its one caller is disk_mount_x)
;
; 18.8.1 gave the private window to driver-backed volumes only, on the
; reasoning that a floppy's window is its whole FAT and never moves - true,
; and beside the point: what costs is not the window MOVING, it is the nine
; sectors re-read every time the volume switches. Measured, a floppy mount is
; ~12 sectors of which the FAT is 9, and it does not vary with what is in the
; directory (SPEC.md 54.7's ASSOC.DAT already answers the icon harvest).
;
; Gated on DSK_FATW_MINK - twice the claim's KB, free at this cache's own
; rank (SPEC.md 18.8.4; it was once 128KB of FREE HEAP): this is a
; comfort, and a machine that is short of memory should spend what it has
; on the user's application. Retried at every mount rather than latched, so a
; machine that frees the heap later gets its window - one mem_avail walk
; (~1,000 cycles) against a floppy mount measured in seconds.
; -----------------------------------------------------------------------------
; **THE KERNEL'S OWN WINDOW IS TRIED FIRST AND HAS NO GATE** (SPEC.md 18.8.3).
; FAT_SEG is 4,608 bytes reserved on every machine whether anything uses them
; or not, so a volume that takes them spends nothing - where the same 4,608
; bytes bought out of the arena are a real claim. Only when it is already
; pinned does the gate below get asked, and only when the heap refuses as well
; does this volume EVICT the pin and take it - which is exactly what used to
; happen to those bytes when a claim was refused, except that the holder is
; now told.
;
; THERE IS NO THIRD STATE. This routine returns with the mounting volume
; holding a claim or holding the pin, never neither, and dsk_fatw_pick relies
; on it: a homeless volume would be pointed at FAT_SEG and mounted into it
; WITHOUT demoting whoever thinks they hold it, and 18.8.2's signature cannot
; be relied on to catch that - two disks of identical content still sign
; alike (SPEC.md 18.8.2.1).
%ifdef FATW_GATE
DSK_FATW_MINK equ FATW_GATE      ; ...moved by the knob, for the tests that
%else                            ; have to reach the steal (SPEC.md 18.8.3)
DSK_FATW_MINK equ ((DSK_FAT_SECS*512 + 1023) / 1024) * 2   ; ...and it is
                                ; TWICE THE CLAIM now, not 128KB (SPEC.md
                                ; 18.8.4). What the big number was defending is
                                ; defended by the tag instead: the window is a
                                ; cache, so a machine that needs the room back
                                ; TAKES it. What is left of the gate is the
                                ; part that was always right - mem_avail_lvl's
                                ; bottom rank, so a window is still only taken
                                ; out of memory that is free without shedding
                                ; anybody for it
%endif

dsk_fatw_want:                  ; (no frame: disk_mount_x, its one caller,
                                ; carries no register across it - pass 15)
    call dsk_fatw_slotd         ; EVERY volume, not just the two floppies:
                                ; the driver volumes' claim at osapi_vol_add
    jc .out                     ; is their only one, so a refusal there used
    cmp word [bx+DVOL_MAX*2], 0 ; to be PERMANENT where a floppy retried
    jne .out                    ; every mount (SPEC.md 18.8.3)
    call dsk_fatw_scan          ; the kernel's own window is free (CF=1)? Take it -
    jc .pin                     ; it is already paid for, so there is no gate
%ifdef KERN_MEGA
    cmp byte [ss:mega_pm], 0    ; kern_mega in protected mode: the claim is a
    jne .claim                  ; pool block (SPEC.md 50.6.14, item 86), so the
%endif                          ; conventional heap's figure is not the gate
    push bx                     ; mem_avail_lvl ANSWERS in BX, so the slot
    mov al, MEM_PG_MED          ; goes on the stack rather than being read
    call mem_avail_lvl_x          ; twice. ...AT OUR OWN RANK (SPEC.md 50.6.4),
    cmp bx, DSK_FATW_MINK       ; which is dsk_rah_want's rule and now ours: a
    pop bx                      ; CHEAPER cache counts as free and a dearer one
    jb .evict                   ; does not. So a FAT window may have the window
                                ; raise caches - one window redrawing when it
                                ; is raised, which is what every window did
                                ; before 11.96 - and MEM_P_DIRW at HIGH may
                                ; quietly have this. It asked at MEM_PG_MIN for
                                ; one commit, which counted NOTHING as free and
                                ; made the window more timid than its own rank
                                ; entitles it to be. AX = largest run KB, BX =
                                ; TOTAL free KB, and pop leaves the cmp's flags
%ifdef KERN_MEGA
.claim:
%endif
    mov al, [disk_drive]
    call dsk_fatw_claim         ; a refusal is a normal path (SPEC.md 50) and
    cmp word [bx+DVOL_MAX*2], 0 ; falls through to the pin below. BX survives:
    jne .out                    ; claim preserves it, and so does evict
.evict:                         ; the heap said no: TAKE THE PIN (18.8.3). The
    call dsk_fatw_evict         ; victim is never the volume being mounted -
.pin:                           ; that one has a home and never reaches here -
                                ; and never dirty, because dsk_fatw_park
                                ; flushes the outgoing volume at the top of
                                ; every mount
    mov word [bx+DVOL_MAX*2], FAT_SEG
    or word [bx], -1            ; nothing of OURS is in it yet, whatever the
.out:                           ; bytes hold
    ret

; -----------------------------------------------------------------------------
; dsk_fatw_evict - the kernel's own window (SPEC.md 18.8.3)
;
; (dsk_fatw_want asks "is it pinned" with dsk_fatw_scan below: CF=0 = some
; volume holds FAT_SEG, CF=1 = it is free - kernel size pass 15)
; evict:  out nothing (every register preserved, flags clobbered) - the holder
;         is demoted to homeless, which is where every volume stood before
;         18.8.1, and both its words go: a cleared dsk_fatwc with a live
;         dsk_fatww behind it is the zombie window dsk_fatw_park describes
;
; BY VALUE and not by a second index word, for dsk_fatw_reloc's reason: two
; words naming one fact is how a window ends up reading the right bytes from
; the wrong place. dsk_fatwc[v] IS the record, and FAT_SEG in it means the pin.
; Neither routine can collide with a heap base - the arena starts above
; LOW_SEG, which is above FAT_SEG - which is the same fact that lets
; dsk_fatw_reloc scan the array without a guard.
;
; evict re-scans rather than taking a pointer from the want's scan, so no register has
; to survive the mem_claim in between; that call can COMPACT, and reasoning
; about which pointers a compaction leaves alone is the kind of argument this
; file should not have to make twice.
; -----------------------------------------------------------------------------
dsk_fatw_evict:
    push cx
    push si
.again:
    call dsk_fatw_scan          ; one holder by design (18.8.3), but every
    jc .out                     ; one goes, as the old single sweep took them
    and word [si], 0                    ; homeless: no claim, and...
    or word [si-DVOL_MAX*2], -1         ; ...nothing of theirs resident
    jmp short .again
.out:
    pop si
    pop cx
    ret

; dsk_fatw_scan - the walk evict and dsk_fatw_want share (kernel size pass 15):
; out CF=0 SI -> the dsk_fatwc word holding FAT_SEG, CF=1 none; CX clobbered
dsk_fatw_scan:
    mov si, dsk_fatwc
    mov cx, DVOL_MAX
.scan:
    cmp word [si], FAT_SEG
    je .ret                     ; equal leaves CF=0
    inc si
    inc si
    loop .scan
    stc
.ret:
    ret

; -----------------------------------------------------------------------------
; dsk_fatw_demote - this volume's FAT window is being SHED (SPEC.md 18.8.4)
; in:  BX = the owner word, MEM_P_FATW + the volume
; out: nothing; AX and BX are SPENT - the one caller, mem_pg_forget, pops
;      both straight after, so the bank was dead and its two copies of the
;      pops with it (kernel hot-paths pass 1, size: -10 kern_big, -4
;      kern_small); every other register preserved
;
; mem_pg_forget hands the owner here instead of zeroing dsk_fatwc[v], because
; the purge protocol carries ONE naming word and the LIVE window has three.
; Clearing the record is still this routine's job - it just does the other two
; as well.
;
; A BANKED window stops at the clear: nothing else names it, and 18.8.3's
; dsk_fatw_want gives that volume a home again at its next mount - the pin if
; it is free, a fresh claim if the heap will fund one, the pin taken from its
; holder otherwise.
;
; THE LIVE ONE HANDS THE VOLUME THE PIN ON ITS WAY OUT. The bytes are lost
; either way, which is what a cache is; the HOME must not be, or 18.8.3's
; "there is no third state" ends right here - dsk_fatw_pick would point this
; volume at FAT_SEG and mount into it WITHOUT demoting whoever holds the pin,
; and 18.8.2's signature cannot catch that between two os8088-built floppies.
; [dsk_fatw0] going to 0xFFFF is the other half: dsk_fat_window would otherwise
; find the sector it wants already resident and return without loading it.
;
; It runs inside mem_shed_one's cli, so it is word stores and nothing else - no
; I/O, no claim, no flush. mem_fatw_dirty is what makes that safe: a window
; with FAT edits still in it never reaches here.
;
; **A COMPACTION CARRIES THE BYTES** (SPEC.md 18.8.4.1, kern_big). The
; compactor's walk dissolves a cache it passes (66.10) with IF as its caller
; had it - SET, under [sch_lock], the moves around it being tens of ms of
; `rep movsw` already - so the cli that made 18.8.4 drop the contents is not
; there, and the live window is copied into the pin before [dsk_fatseg] moves:
; [dsk_fatwn] sectors, 3.1 ms for a 720KB disk's three, against the reload
; that was 0.18-0.26 s of floppy on the next FAT access. IF is the test,
; read off the flags: clear is mem_shed_one, and that path drops as before.
; The claim's bytes are intact here - mem_pg_forget is called BEFORE its
; record goes, and the walk moves nothing over it until after.
; -----------------------------------------------------------------------------
%ifdef OS88_COMPACT
  %define DFD_OUT .out
%else
  %define DFD_OUT dsk_fatw_scan.ret
%endif
dsk_fatw_demote:
    lea ax, [bx + (0x10000 - MEM_P_FATW)]   ; AX = the volume this owner
                                ; names: BX - MEM_P_FATW in one instruction,
                                ; the displacement being the subtrahend's
                                ; complement (kernel size pass 21, -1; no
                                ; flag is read before slota writes its own)
    call dsk_fatw_slota
    jc DFD_OUT
    xor ax, ax                  ; the claim that is going, read and zeroed
    xchg ax, [bx+DVOL_MAX*2]    ; in one - mem_pg_forget's own store, done here
    or word [bx], -1            ; because it does not make the other two
    cmp ax, [dsk_fatseg]
    jne DFD_OUT                 ; BANKED: no other word ever named it
    call dsk_fatw_evict         ; LIVE: take the pin off whoever holds it -
    mov word [bx+DVOL_MAX*2], FAT_SEG   ; which is never this volume, its
%ifdef OS88_COMPACT                     ; record having just been cleared -
    pushf                               ; and move in, WITH ITS BYTES when IF
    pop bx                              ; is set (18.8.4.1). BX is spent: the
    test bh, 0x02                       ; record was its only use
    jz .home                    ; IF = 0: mem_shed_one's cli - drop them.
                                ; (Nothing resident is carried as it is:
                                ; the bytes are moved and [dsk_fatw0] still
                                ; says 0xFFFF, which costs ~3 ms and no test)
    push cx
    push si
    push di
    push ds
    push es
    mov ch, [dsk_fatwn]         ; CX = the resident sectors x 256 words,
    xor cl, cl                  ; read BEFORE DS moves (at most DSK_FAT_SECS)
    mov bx, FAT_SEG
    mov es, bx
    mov ds, ax                  ; DS:SI the window going, ES:DI the pin
    xor si, si
    xor di, di
    cld
    rep movsw
    pop es
    pop ds
    pop di
    pop si
    pop cx
    mov [dsk_fatseg], bx        ; ...and only THEN does the live word name
.out:                           ; the pin, [dsk_fatw0] kept as it stood - BX
                                ; still the FAT_SEG that was ES's (kernel size
                                ; pass 18: a register store, -2)
    ret
.home:                              ; IF = 0: falls into dsk_fatw_home below
%else                           ; ...and without a compactor it falls into
%endif                          ; dsk_fatw_home whatever IF is, its refusals
                                ; taking dsk_fatw_scan's `ret` just above
                                ; (kernel size pass 20, -4 there)

; dsk_fatw_home - the PIN is the live window again, with nothing resident in
; it: the two stores dsk_fatw_demote and dsk_fatw_drop both end on. Word
; stores and nothing else, so it is legal inside mem_shed_one's cli. The
; flags are nobody's: dsk_fatw_drop's next instruction is a `cmp` and
; dsk_fatw_demote's caller (mem_pg_forget) ends in a `popf`, so the 0xFFFF is
; an `or` (size pass vsp1, -1; `or` leaves IF alone)
dsk_fatw_home:
    mov word [dsk_fatseg], FAT_SEG
    or word [dsk_fatw0], -1
    ret

; -----------------------------------------------------------------------------
; dsk_fatw_slot - a volume's saved-sector word (module internal)
; in:  BL = a volume index
; out: CF=0 and BX -> dsk_fatww[BL]; the claim is BX + DVOL_MAX*2 away and
;      the disk signature (18.8.2) BX + DVOL_MAX*4
; clobbers: BX (the output), flags
; -----------------------------------------------------------------------------
; dsk_fatw_slotd / dsk_fatw_slota: the same, with the `mov bl, [disk_drive]`
; or the `mov bl, al` their callers spelt at the call (kernel size pass 14)
dsk_fatw_slotd:
    mov bl, [disk_drive]
    SKIPF2                      ; test ax, imm16 over `mov bl, al`: the cmp
dsk_fatw_slota:                 ; below sets every flag (kernel size pass 15)
    mov bl, al
dsk_fatw_slot:
    cmp bl, DVOL_MAX
    jae .bad
    xor bh, bh
    shl bx, 1
    add bx, dsk_fatww           ; CF = 0: the sum is an address INSIDE the
    ret                         ; table, so it cannot carry out of 16 bits
.bad:
    stc
    ret

; -----------------------------------------------------------------------------
; dsk_fatw_claim / dsk_fatw_drop - a volume's own window (SPEC.md 18.8.1)
; in:  AL = a volume index
; out: nothing (all registers preserved)
;
; DSK_FAT_SECS sectors of heap. Per driver-backed volume at osapi_vol_add,
; and per FLOPPY at mount time when the heap can spare it (dsk_fatw_want,
; SPEC.md 18.8.2) - which is where the gate, DSK_FATW_MINK, lives.
;
; A refused claim is not an error. The volume shares the window below the
; stacks and behaves exactly as it did before this existed, which is the
; SPEC.md 50 rule and the reason this is safe to want.
; -----------------------------------------------------------------------------
dsk_fatw_claim:
    call kentc_di               ; KENT: push ax..di (SI, DI for the rung)
    call dsk_fatw_slota
    jc .out
    or word [bx], -1            ; nothing resident in it yet
    lea si, [bx+DVOL_MAX*2]     ; SI = the claim's word: kentc_di banked SI
                                ; and mem_claimp_x keeps it, so it needs no
                                ; push of its own across BX's reuse below
%ifdef FATW_NONE
    xor dx, dx                  ; the knob: every heap window refused, so the
    jmp short .keep             ; whole machine runs on the pin and the
%endif                          ; ping-pong is what a test sees (18.8.3)
    mov bx, MEM_P_FATW          ; ONE OWNER PER VOLUME (SPEC.md 18.8.4): the
    add bl, al                  ; range's base plus the index, which is what
                                ; makes dsk_fatwc the array mem_pg_own names.
                                ; BEFORE THE SIZE GOES INTO AX, which is where
                                ; the volume still is - written the other way
                                ; round it tagged every window with the CLAIM'S
                                ; KB instead, and 5 KB is a legal volume index:
                                ; volume 1 carried owner FC25, so a shed would
                                ; have zeroed volume 5's record and left B:
                                ; naming freed memory (tests/fatwpin.py)
    mov ax, DSK_FAT_SECS * 32   ; ...in PARAGRAPHS, the sectors exactly: nine
    call mem_claimp_x           ; of them are 4.5KB, which a KB door made five
                                ; (SPEC.md 50.2.1). out: DX = the segment;
                                ; CF=1 = refused - and then 0 is the word's
    jnc .keep                   ; "no window", the refusal's DX not being 0
    cwd                         ; on every path: AX, which the claim keeps,
.keep:                          ; is the size and positive, so DX = 0 (kernel
                                ; size pass 16, -8)
%if DSK_FAT_SECS * 32 > 0x7FFF
  %error "dsk_fatw_claim's cwd needs the claim's paragraph count positive"
%endif
                                ; NOT mem_movable. mem_can_move refuses a
                                ; purgeable cache outright (SPEC.md 50.6.1), so
                                ; a relocation proc here was dead code the
                                ; moment the tag changed - and 66.5.6's reason
                                ; for wanting one is spent twice over: the
                                ; compactor's mem_cp_drop dissolves a cache
                                ; instead of moving it, and since 18.8.3 the
                                ; boot volume takes the PIN rather than a
                                ; claim, so there is no first bottom-up claim
                                ; of the boot to wall the arena's floor in
    mov [si], dx
.out:
    jmp kretc_di

; dsk_fatw_reloc lived here: MEM_K_FATW's relocation proc, deleted with the tag
; (SPEC.md 18.8.4). mem_can_move refuses a purgeable cache outright, so a
; relocation proc for a FAT window can never be reached - and 66.5.6's reason
; for having one is spent twice over: the compactor's mem_cp_drop dissolves a
; cache instead of moving it, and since 18.8.3 the boot volume takes the pin
; rather than a claim, so there is no first bottom-up claim of the boot walling
; in the arena's floor. What it knew that this file must not forget is that the
; live window has a SECOND naming word, [dsk_fatseg]; dsk_fatw_demote below is
; where that now lives.
; dsk_dseg_reloc lived here: the KERNEL's half of a DONATED claim's move
; (SPEC.md 66.5.10.2), later two rows of mem_rr_tab, and now one - SPEC.md
; 22.6 retired the donation, so no listing is ever in a DRIVER's claim and its
; row is out of mem_rr_tab. [dsk_dseg] is 0 at rest and the CALLER's store
; during a loud mount (SPEC.md 22.6.3), and keeps a MEM_RR_ONE row of its own
; (memory.inc).
section .cold                   ; ...and back, or every routine below joins it

; dsk_fatw_drop - give volume AL's FAT window back (SPEC.md 18.8.4). Its two
; callers are dsk_vol_del (OS88_DRIVERS, not kern_dos) and HIBER.DRV's sweep
; (kern_big), so kern_small and kern_dos carry no body (kernel size pass 13)
%ifdef OS88_DRIVERS
dsk_fatw_drop:
    push ax
    push bx
    push dx
    call dsk_fatw_slota
    jc .out
    or word [bx], -1
    add bx, DVOL_MAX*2
    xor dx, dx                  ; the claim, read and zeroed in one `xchg`
    xchg dx, [bx]               ; (a 0 written over a 0 changes nothing)
    or dx, dx
    jz .out
    cmp dx, [dsk_fatseg]        ; if the window in use was THIS one, the next
    jne .free                   ; mount must not read a freed segment
    call dsk_fatw_home
.free:
    cmp dx, FAT_SEG             ; THE PIN IS NOT A CLAIM (SPEC.md 18.8.3) and
    je .out                     ; there is no record to free. mem_free happens
                                ; to refuse it anyway - it scans mem_tab for
                                ; MC_SEG = DX and no record can hold a segment
                                ; below HEAP_SEG - but that is a coupling to
                                ; the ladder's layout, not a contract
    mov bx, MEM_P_FATW          ; the owner is the range's base plus the
    add bl, al                  ; volume (SPEC.md 18.8.4), and it has to be the
                                ; SAME arithmetic the claim did - AL is
                                ; untouched here, where in dsk_fatw_claim the
                                ; size very nearly took it
    call mem_free_x               ; DX = the segment, BX = the owner word
.out:
    pop dx
    pop bx
    pop ax
    ret
%endif                          ; OS88_DRIVERS (kern_small's PARITY PAD here,
                                ; kernel size pass 13's, went with
                                ; dsk_fat_window's odd -5 in pass 19:
                                ; dsk_next_clus_x keeps its odd shift)

; -----------------------------------------------------------------------------
; dsk_fc_bad - dsk_free_clus_x's first three refusals share this one near jump.
; An 8086 has no near conditional jump, so NASM spells one that cannot reach as
; `Jcc $+5 / jmp near` - five bytes instead of two - and `.bad` is past 240
; bytes of cluster walk.  From here each is two bytes and this is the ONE near
; jump: -6.  It sits after the routine above's `ret`, on a path nothing falls
; into, and it is a global rather than a `.local` because a NASM local here
; would belong to THAT routine; tools/stkbalance.py reads a global that is only
; ever jumped to as a continuation and does not walk it from depth zero.  The
; arms are cold: no mounted volume, a file-system driver refusing, and a FAT
; window that would not load.
; -----------------------------------------------------------------------------
dsk_fc_bad:
    jmp dsk_free_clus_x.bad

; -----------------------------------------------------------------------------
; dsk_free_clus - count the volume's free clusters (SPEC.md 18.4)
; in:  nothing (a successful mount)
; out: CF=0, AX = free clusters; CF=1 = no mounted volume
; clobbers: AX (the output), CF
;
; The same answer dskw_dfree's loop gives and about 9x cheaper, which is what
; makes a free-space figure affordable on EVERY mount, which is what let the
; Folder menu's on-demand item go away entirely (SPEC.md 22.7). The loop it replaces called
; dsk_next_clus per cluster, and that call is ~850 clocks of push/pop, window
; revalidation and variable shifts around ~15 clocks of actual FAT read - on
; a 4.77MHz 8088 a 1.44MB floppy's 2,846 clusters is over half a second, all
; of it overhead. Here the window is validated once per SECTOR and the entries
; are read where they lie - a FAT12 pair shares one word load, a FAT16 entry
; is a word out of an array - which is ~93 clocks a cluster (modelled on
; PERFORMANCE.md Part 2's instruction floor; not yet a field number).
;
; Only the FAT12 half is gated on the WHOLE FAT being resident, which is the
; degenerate window every floppy has (SPEC.md 18.8) and is what both shipped
; geometries are; a FAT12 volume whose FAT outruns DSK_FAT_SECS falls back to
; the per-cluster walk, which is correct there and no slower than it was. The
; FAT16 half is NOT gated, because on a hard-disk partition the windowed case
; is the normal one (SPEC.md 22.7).
; -----------------------------------------------------------------------------
dsk_free_clus_x:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    cmp byte [dsk_mntok], 1
    jne dsk_fc_bad
%ifdef OS88_REDIR
    cmp byte [dsk_vkind], DVK_FILE
    jne .fat

    ; --- a REDIRECTED volume: ASK, do not count (SPEC.md 62.9) --------------
    ; There is no FAT to walk, and FSV_DFREE answers in BYTES where this
    ; routine answers in CLUSTERS. Both of its consumers - fm_measure's status
    ; figure and dskw_dfree_x - multiply what comes back by [dsk_spc], so the
    ; redirected mount sets [dsk_spc] = 1 and this answers SECTORS. Neither
    ; consumer changes by a byte, and the two cannot drift, which is the whole
    ; reason there is one counting body (SPEC.md 22.7).
    push bp                     ; drv_fs_call clobbers BP, and this routine's
    mov bp, FSV_DFREE           ; contract is that it clobbers AX and CF
    call drv_fs_call            ; -> DX:AX = free bytes, BX = the granule
    pop bp
    jc dsk_fc_bad
    mov cx, 9                   ; bytes -> sectors, in 32 bits
.fsshr:
    shr dx, 1
    rcr ax, 1
    loop .fsshr
    neg dx                      ; CF = a high word left...
    sbb dx, dx                  ; ...DX = 0FFFFh then, 0 otherwise...
    or ax, dx                   ; ...so AX saturates: more free space than a
                                ; word of sectors can carry (pass 21, -1:
                                ; DX is popped by the shared six, and dead)
.fsok:                          ; carry. SATURATE rather than wrap: 32MB is
    mov di, ax                  ; already past what the status line's KB
                                ; figure means, and a wrapped one would read
                                ; as a nearly full volume on the emptiest
                                ; possible remote disk
.jcounted:                      ; (the arm above falls into this relay)
    jmp .counted
%ifdef OS88_FAT32
.slowj:                         ; ...and the FAT12 fast path's two vetoes:
    jmp .slow                   ; the window IS whole on every floppy, so
                                ; this is the arm that does not run (-3).
%endif                          ; kern_mega's alone: .f32 puts .slow out of
                                ; their reach there, and on every other
                                ; kernel both reach it short (pass 21, -3)
%endif                          ; kern_small and kern_dos: no redirected
                                ; volume can exist (SPEC.md 62.9.2.3), so the
                                ; relays sit at .c12 below, where nothing
                                ; jumps over them (kernel size pass 20, -6)
.fat:
    xor di, di                  ; DI = free clusters
    mov si, 2                   ; SI = cluster under test
%ifdef OS88_FAT32
    call dsk_is32               ; FAT32 (SPEC.md 19.12.7): the count is
    jne .w16                    ; AX:[dsk_ch], a window sector at a time
    jmp .f32
.w16:
    mov [dsk_ch], di            ; a FAT12/16 count is a word (DI = 0: kern
                                ; mega size pass 3, -2)
%endif
%ifdef DSK_FCC
    mov al, [disk_drive]        ; THE KEPT COUNT (SPEC.md 18.4.10.1), asked
    inc ax                      ; (kept as the volume + 1)
    cmp al, [dsk_fcvol]         ; before any window loads: on a FAT16 volume
    mov ax, [dsk_fcnt]          ; the walk below is the WHOLE FAT read again.
    je .fsok                    ; Only .f16's end keeps one, so the volume
                                ; is FAT16, and dskw_setfat has moved it with
                                ; every entry written since. (`mov` writes no
                                ; flag, and the walk writes AX before it reads
                                ; it; .fsok's `mov di, ax` is the redirected
                                ; arm's way to .counted - kernel size pass 23,
                                ; -4, even, so dsk_next_clus_x keeps its parity)
%endif
    mov cx, [dsk_maxclus]       ; CX = the last cluster, held through the FAT12
    cmp si, cx                  ; walk and .slow (dsk_next_clus_x keeps it);
                                ; .f16 spends CX and reads the word - pass 15
    ja .jcounted                ; a volume with no data clusters
    mov ax, si                  ; make the window cover cluster 2, so the
    call dsk_fat_ofs_x            ; residency test below reads a loaded window
    jc dsk_fc_bad               ; rather than the 0xFFFF of a fresh mount
    cmp byte [dsk_fattype], 0
    jne .f16

    ; --- FAT12: two entries per three bytes, one word load for both. Needs
    ;     the WHOLE FAT resident, because a pair straddles wherever it likes;
    ;     that is the degenerate window every floppy has (SPEC.md 18.8) ------
%ifdef OS88_FAT32
  %define DFC_SLOW .slowj       ; (the relay above, kern_mega's)
%else
  %define DFC_SLOW .slow        ; (short from here: pass 21)
%endif
    mov ax, [dsk_fatwn]
    cmp ax, [dsk_fatsz]
    jb DFC_SLOW
    cmp word [dsk_fatw0], 0     ; ...and the window actually sitting at 0
    jne DFC_SLOW
%undef DFC_SLOW
    inc byte [sch_lock]         ; **THE WINDOW IS A CACHE NOW** (SPEC.md
    mov es, [dsk_fatseg]        ; 18.8.4), and ES is banked for the whole walk
    mov bx, 3                   ; below. While it was MEM_K_FATW nothing could
                                ; move or shed it and the bank was safe; a
                                ; purgeable one is shed by an ordinary claim
                                ; from another task (kern_small; a compacting
                                ; kernel sheds and moves on the UI task alone,
                                ; SPEC.md 66.3.1), and mem_fatw_dirty does
                                ; not cover a COUNT - [dsk_fatd0] is 0xFFFF
                                ; here. So the count would be read out of
                                ; whatever took the paragraphs, and it is the
                                ; free-space figure the file manager prints and
                                ; FTPd answers with. dsk_xfer's own hold is the
                                ; same lock and nests; there is no I/O in this
                                ; loop, so the hold is arithmetic only. The
                                ; segment is read INSIDE the hold: it was read
                                ; one instruction before it, through CX, which
                                ; left a tick's window for the window to move
                                ; under a stale ES (and cost 2 bytes a site)
.pair:
    test word [es:bx], 0x0FFF   ; b0 | b1<<8 - the even entry's 12 bits are
    jnz .odd                    ; the bottom of it
    inc di
.odd:
    inc si
    cmp si, cx           
    ja .c12                     ; an odd cluster count ends on the even half
    test word [es:bx+1], 0xFFF0 ; b1 | b2<<8 - the odd entry is its top 12
    jnz .pnext                  ; bits, (b1 >> 4) | b2 << 4: a test of the
    inc di                      ; word each, nothing loaded (kernel size pass
.pnext:                         ; 20, -9)
    inc si
    add bx, 3
    cmp si, cx           
    jbe .pair
.c12:
    dec byte [sch_lock]         ; ...and ES is nobody's again
%ifndef OS88_REDIR
.jcounted:                      ; (this IS the relay: in reach of both)
%endif
    jmp short .counted          ; (.slowj's relay here went: the vetoes
                                ; reach .slow short - pass 21, -2)

    ; --- FAT16: a plain word array, and NOT gated on residency - a hard-disk
    ;     partition's FAT is 64 sectors against a 9-sector window (SPEC.md
    ;     18.8/52.3), so the windowed case IS the normal one here. An entry
    ;     never straddles, so the window is validated once per FAT SECTOR and
    ;     the 256 entries inside it are read where they lie. Same I/O as the
    ;     per-cluster walk, ~9x less CPU: 16,380 clusters on a 32MB partition
    ;     is the difference between a pause and a stall (SPEC.md 22.7).
.f16:
    mov ax, si
    call dsk_fat_ofs_x            ; BX = offset in the window, and the sector
    jc .counted                 ; holding cluster SI is now resident
    inc byte [sch_lock]         ; the same bank and the same reason, one FAT
    mov es, [dsk_fatseg]        ; SECTOR at a time - released below before the
    mov cx, si                  ; next dsk_fat_ofs_x, which does disk I/O and
                                ; must not run inside this hold
    not cx                      ; CX = 256 - (SI & 255), 1..256: the low byte
    mov ch, 0                   ; is 255 - it, the INC carries 255 to 256 (5
    inc cx                      ; bytes where and/sub/neg were 10, size pass 10)
    mov ax, [dsk_maxclus]       ; ...but never past the last cluster
    sub ax, si
    inc ax
    cmp cx, ax
    jbe .f16run
    mov cx, ax
.f16run:
    add si, cx                  ; bank the advance: the loop spends CX
.word:
    cmp word [es:bx], 0
    jne .wnext
    inc di
.wnext:
    inc bx
    inc bx
    loop .word
    dec byte [sch_lock]
%ifdef OS88_BIGVOL
    cmp di, [dsk_fcgoal]        ; ...and a caller that asked only "is there
    ja .counted                 ; room for this" has its answer (22.5.2.1):
                                ; the rest of the FAT is window loads for a
%endif                          ; number nobody reads
    cmp si, [dsk_maxclus]
    jbe .f16
%ifdef DSK_FCC
    mov al, [disk_drive]        ; A WHOLE COUNT, AND IT IS KEPT (SPEC.md
    cmp al, DVOL_MAX            ; 18.4.10.1) - for a volume whose head is
    jae .counted                ; banked for good, [dsk_bpbok] = 1: a fixed
    cbw                         ; disk or a driver's, which no hand swaps
    xchg bx, ax                 ; unseen (a Zip's 06h zaps the bank, and
    cmp byte [bx+dsk_bpbok], 1  ; this with it). The goal's early stop and a
    jne .counted                ; window that would not load both jump past
    inc bx                      ; here: neither is a count. (The volume + 1:
    mov [dsk_fcvol], bl         ; 0 is "none". AL < DVOL_MAX, so `cbw` is
    mov [dsk_fcnt], di          ; BH = 0, and .counted reloads AX - kernel
%endif                          ; size pass 23, -2)
.counted:
    mov ax, di
    SKIPF1                      ; test al, imm8 over .bad's stc: CF = 0, and
.bad:                           ; every caller reads CF alone (dskw_dfree_x,
    stc                         ; dwf_dskw_vstat, fm_freekb's `jc`), so the
                                ; test's other flags are nobody's: a byte under
                                ; pass 17's clc / SKIPBL1 pair (pass 21, -1).
                                ; SKIPF1 and not CLC_OR_STC, so .bad is a label
                                ; stkbalance sees: dsk_fc_bad jumps to it
.out:
    jmp dskw_find.out           ; the same six pops (a pop writes no flag)
%ifdef OS88_FAT32
; --- FAT32: SI:[dsk_fcih] the cluster under test, DI:[dsk_fcnh] the count.
; 128 entries a sector, free when the low 28 bits are 0; the early stop is
; .f16's, past [dsk_fcgoal] (a word: any count with a high word passes it)
.f32:
    xor ax, ax
    mov [dsk_fcih], ax
    mov [dsk_fcnh], ax
.f32s:
    mov ax, [dsk_fcih]          ; (the high word through AX: kern_mega size
    mov [dsk_ch], ax            ; pass 3)
    mov ax, si
    call dsk_f32_ent            ; ES:BX = cluster SI's entry, its sector in
    jc .f32n                    ; the window
    inc byte [sch_lock]         ; .f16's bank, for .f16's reason
    mov cx, si                  ; CX = 128 - (SI & 127), this sector's rest:
    not cx                      ; 127 - it, and the `inc` (.f16's shape)
    and cx, 127
    inc cx
    mov ax, [dsk_maxclus]       ; ...but never past the last cluster: the
    mov dx, [dsk_maxclus+2]     ; rest is max - SI + 1, which caps CX only
    sub ax, si                  ; when its high word is 0 and CX > AX + 1
    sbb dx, [dsk_fcih]          ; (SI <= max, so no borrow out; kern_mega
    jnz .f32r                   ; size pass 3, -11 with the `not`)
    cmp ax, cx
    jae .f32r
    xchg cx, ax
    inc cx
.f32r:
    add si, cx
    adc word [dsk_fcih], 0
.f32e:
    mov ax, [es:bx+2]
    and ah, 0x0F                ; the WHOLE high word (AH alone let 0001h
    or ax, [es:bx]              ; through as free), the top nibble reserved,
    jnz .f32x                   ; ORed with the low one: free when all 28
    inc di                      ; bits are 0 (pass 3, -5 and faster)
    jnz .f32x
    inc word [dsk_fcnh]
.f32x:
    add bx, 4
    loop .f32e
    dec byte [sch_lock]
    cmp word [dsk_fcgoal], 0xFFFF   ; 0FFFFh = COUNT IT ALL (DFREE, and a
    je .f32all                  ; copy past 65,535 clusters): no early stop
    cmp word [dsk_fcnh], 0
    jne .f32n
    cmp di, [dsk_fcgoal]
    ja .f32n
.f32all:
    mov ax, [dsk_fcih]
    cmp ax, [dsk_maxclus+2]
    jb .f32s
    ja .f32n
    cmp si, [dsk_maxclus]
    jbe .f32s
.f32n:
    mov ax, [dsk_fcnh]          ; the count's high word, and .counted's
    mov [dsk_ch], ax            ; AX = DI, CF = 0 (pass 3, -3; through AX,
    jmp .counted                ; which .counted reloads: -2)
%endif

; .slow - the per-cluster fallback: a windowed FAT12 bigger than DSK_FAT_SECS,
; where dsk_next_clus reloads the window as the scan crosses it, which is the
; I/O this walk exists to keep honest. Both ways here leave SI = 2 and DI = 0
; from .fat (dsk_fat_ofs_x spends BX and DX alone), so it walks from there and
; answers through .counted. It was dsk_free_slow, a routine of its own with
; one caller, its own SI/DI bank and its own copy of the start - all of which
; the frame above already is (kernel size pass 13)
.slow:
    cmp si, cx           
    ja .counted
    mov ax, si
    call dsk_next_clus_x
    jc .snext
    test ax, ax
    jnz .snext
    inc di
.snext:
    inc si
    jmp short .slow

; -----------------------------------------------------------------------------
; dsk_next_clus - read one FAT entry from the snapshot
; in:  AX = cluster number
; out: CF=0, AX = raw FAT entry value (FAT12: 12-bit);
;      CF=1 if the input is outside [2, dsk_maxclus]
; clobbers: AX (the output), CF
;
; The SINGLE reader of the FAT window (SPEC.md 2.1/18.8), via ES only. FAT12
; entry: off = clus + clus/2, then the word straddling that offset (an
; unaligned word load - legal on 8086; the 3-nibble problem dissolves against
; a windowed FAT because dsk_fat_ofs guarantees the sector after is resident
; too): odd cluster takes the top 12 bits, even the bottom. FAT16 entry: a
; plain word array - LIVE code on a driver-backed hard-disk volume (SPEC.md
; 18.7/52.4), where the window slides over a FAT far bigger than DSK_FAT_SECS;
; only a FLOPPY can never reach it (rule 10 turns a FAT16 floppy away).
; Rule 16 guarantees off+1 names a real FAT sector for every valid cluster.
; No EOC/bad-mark decoding lives here - dsk_read_chain's walk is size-driven
; (SPEC.md 18).
; -----------------------------------------------------------------------------
dsk_next_clus_x:
%ifdef DSK_RUN
    cmp ax, [dwr_c+FSEQ_RUN]    ; A CALLER'S RUN (18.4.8.3): inside a READ_SEQ
    jb .fat                     ; call that mapped its file, a cluster below
    cmp ax, [dwr_c+FSEQ_RUN+2]  ; its run's last links to the next, and the
    jae .fat                    ; FAT is not read. [dwr_c+18] is 0 at every
    inc ax                      ; other moment, so this never answers
    clc                         ; (CF was 1: AX below the last)
    ret
.fat:
%endif
    push bx
    push cx
    push dx
    push es
%ifdef OS88_FAT32
    cmp byte [dsk_fattype], 2   ; FAT32: AX:[dsk_ch] in and out (19.12.3)
    jne .w16
    call dsk_f32_next
    jmp short .out
.w16:
    mov word [dsk_ch], 0        ; a FAT12/16 answer's high word is 0 (a `mov`
                                ; and not the byte-shorter `and`: this runs
                                ; per cluster, and `and` is the slower store
                                ; - kern_mega size pass 3)
%endif
    cmp ax, 2
    jb .bad
    cmp ax, [dsk_maxclus]
    ja .bad
    call dsk_fat_ofs_x            ; BX = the offset INSIDE THE WINDOW, and the
    jc .bad                     ; window now holds it and the sector after
    mov es, [dsk_fatseg]        ; one load, 4 clocks and 2 bytes under the
                                ; `mov cx, [..] / mov es, cx` it replaced
    cmp byte [dsk_fattype], 0   ; CF = 0 out of this compare (nothing is
    jne .fat16                  ; below 0), which is .fat16's answer as it is
    mov bx, [es:bx]             ; the straddling word - legal on 8086 at any
    test al, 1                  ; offset, and the window guarantees both its
    jz .even                    ; bytes are here
    mov cl, 4                   ; odd cluster: top 12 bits...
    shr bx, cl                  ; ...whose top nibble is now 0, so FALLING
.even:                          ; INTO the even arm's mask changes no bit and
    and bh, 0x0F                ; clears the CF the shift left behind: even
    xchg ax, bx                 ; cluster, bottom 12 bits. One tail for both
    jmp short .out              ; arms, and no `clc` on any path
.bad:
    stc
    jmp short .out
.fat16:
    mov ax, [es:bx]             ; CF = 0 still, from the fattype compare
.out:
    pop es
    pop dx
    pop cx
    pop bx
    ret

%ifdef OS88_FAT32
; =============================================================================
; FAT32's entry access (SPEC.md 19.12.4) - kern_mega only, all of it here in
; .cold. A cluster is AX:[dsk_ch]; a FAT sector is 32-bit, DX:AX
; =============================================================================
; dsk_f32_next - AX:[dsk_ch] = cluster -> its entry, masked to 28 bits; CF=1
; outside [2, maxclus] or when the window will not load. Clobbers BX, DX, ES
; (dsk_next_clus_x's frame keeps them)
dsk_f32_next:
    call dsk_f32_clok
    jc .r
    call dsk_f32_ent
    jc .r
    mov ax, [es:bx]
    mov dx, [es:bx+2]
    and dh, 0x0F                ; the top four bits are reserved (19.12.4)
    mov [dsk_ch], dx            ; CF = 0 from the `and`
.r:
    ret

; dsk_f32_c2lba - dsk_clus2lba_x's FAT32 arm: AX:[dsk_ch] -> AX = the LBA's
; low word, [dsk_c2hi] its high; CF=1 out of range. Clobbers DX (the caller's
; frame keeps it); [dsk_ch] and the rest preserved
dsk_f32_c2lba:
    call dsk_f32_clok
    jc .r
    push bx
    push cx
    mov cx, [dsk_ch]
    sub ax, 2
    sbb cx, 0                   ; CX:AX = cluster - 2
    mov bl, [dsk_spc]
    xor bh, bh
    mul bx                      ; DX:AX = its low word x spc
    xchg ax, cx                 ; CX = that product's low word, AX = the
    push dx                     ; cluster's high word
    mul bx                      ; ...x spc: under 2^18, so DX = 0
    pop dx
    add dx, ax                  ; DX:CX = (cluster - 2) x spc
    mov ax, cx
    add ax, [dsk_datalba]
    adc dx, [dsk_datalbh]       ; CF = 1 only past 2^32 sectors, which rule
    mov [dsk_c2hi], dx          ; 14 refused: refused here as well
    pop cx
    pop bx
.r:
    ret

; dsk_is32 - ZF = 1 when the mounted volume is FAT32: `cmp byte
; [dsk_fattype], 2` as a near call, 3 bytes against 5, at the `.cold` sites
; that ask once an operation (never per cluster: dsk_next_clus_x,
; dsk_clus2lba_x, dsk_read_chain_x, dskw_clok, dskw_alloc, dskw_setfat and
; the dskw_raw* pair keep the compare inline). Flags only, the compare's own
; (kern_mega size pass 3)
dsk_is32:
    cmp byte [dsk_fattype], 2
    ret
; dsk_cltax - CLU_TAXC's body: ZF = 1 when AX:[dsk_ch] is 0, CF = 0, the
; other flags CLU_TAX's; every register kept (kern_mega size pass 3)
dsk_cltax:
    test ax, ax
    jnz .r
    cmp word [dsk_ch], 0
.r:
    ret
; dsk_f32_cl0 - CF=1 unless AX:[dsk_ch] is 0 (the root) or a cluster in
; range: a folder's test, dsk_goto's and dsk_up_x's, which spelt it as
; CLU_TAX before the call (kern_mega size pass 3). Every register kept
dsk_f32_cl0:
    call dsk_cltax
    jnz dsk_f32_clok
    ret                         ; CF = 0 out of the zero test
; dsk_f32_clok - CF=1 unless 2 <= AX:[dsk_ch] <= [dsk_maxclus] (a dword);
; preserves every register
dsk_f32_clok:
    push dx
    mov dx, [dsk_ch]
    cmp dx, [dsk_maxclus+2]
    ja .no
    jb .lo
    cmp [dsk_maxclus], ax
    jb .no                      ; past [dsk_maxclus]
.lo:
    or dx, dx
    jnz .ok
    cmp ax, 2
    jb .no                      ; 0 and 1 are not clusters
.ok:
    clc
    pop dx
    ret
.no:
    stc
    pop dx
    ret

; dsk_f32_ent - ES:BX -> the 4-byte entry of cluster AX:[dsk_ch] (already
; range-checked), resident in the window; CF=1 when it will not load.
; Preserves every other register
dsk_f32_ent:
    push ax
    push dx
    mov bx, ax
    and bx, 127                 ; 128 entries a sector...
    shl bx, 1
    shl bx, 1                   ; ...4 bytes each: BX = the offset in it
    mov dx, [dsk_ch]            ; DX:AX >> 7 is (DX:AX << 1) >> 8: one
    shl ax, 1                   ; shift and three byte moves
    rcl dx, 1
    mov al, ah
    mov ah, dl
    mov dl, dh
    mov dh, 0                   ; DX:AX = the FAT sector
    call dsk_f32_win            ; AX = its index in the window
    jc .out
    shl al, 1                   ; x512 is x2 into the high byte: the index
    add bh, al                  ; is under DSK_FAT_SECS, so it is all in AL
    mov es, [dsk_fatseg]        ; CF = 0 from the add (BX < 4,608)
.out:
    pop dx
    pop ax
    ret

; dsk_f32_win - make FAT sector DX:AX resident; out AX = its index in the
; window, CF=1 when the window will not load (then [dsk_fatw0] = 0FFFFh).
; Preserves every other register. The window starts at the sector asked for,
; clamped so it stays whole at the FAT's end, and NEVER at a low word of
; 0FFFFh: that is "nothing resident", so such a start moves down one sector,
; which still covers the sector asked for - or, when it was clamped, UP one,
; because down would not (SPEC.md 19.12.4)
dsk_f32_win:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    cmp word [dsk_fatw0], 0xFFFF
    je .load
    mov bx, ax
    mov cx, dx
    sub bx, [dsk_fatw0]
    sbb cx, [dsk_fatw0h]
    jc .load                    ; below the window
    jnz .load                   ; ...or 64K sectors and more above it
    cmp bx, [dsk_fatwn]
    jae .load
    xchg ax, bx                 ; AX = the index - and CF = 0 by hand: the
    clc                         ; `jae` falls through exactly when it is SET
    jmp .out
.load:
    push ax                     ; the sector asked for, for the index (DX
    call dskw_flush_x           ; is kept: kern_mega size pass 3, -2) -
                                ; anything dirty goes back before the window
                                ; moves (18.4), as dsk_fat_window does
    pop ax
    mov si, ax                  ; DX:SI = the start, first the sector itself
    mov di, dx
    mov bx, [dsk_fatsz]         ; CX:BX = the highest start that keeps the
    mov cx, [dsk_fatsz32]       ; window whole
    sub bx, [dsk_fatwn]
    sbb cx, 0
    cmp di, cx
    jb .st
    ja .clamp
    cmp si, bx
    jbe .st
.clamp:
    mov si, bx
    mov di, cx
    cmp si, 0xFFFF              ; ...and a CLAMPED start of 0FFFFh moves UP:
    jne .rd                     ; down would drop the FAT's last sector, the
    inc si                      ; one it was clamped for: 0FFFFh + 1 is 0
    inc di                      ; and the carry into DI, said as two `inc`s
    jmp short .rd               ; (size pass vsp1, -4). The sector past the
                                ; end is read and never addressed (rule 16
                                ; puts no entry in it)
.st:
    cmp si, 0xFFFF
    jne .rd
    dec si                      ; never a start whose low word is 0FFFFh
.rd:
    push ax                     ; the sector asked for, again
    push dx
    or word [dsk_fatw0], -1
    mov es, [dsk_fatseg]
    xor bx, bx
    mov cx, [dsk_fatwn]
    mov ax, si
    mov dx, di
    add ax, [dsk_fatlba]        ; FAT 1's LBA: Rsvd + the start, 32-bit
    adc dx, 0
    mov [dsk_lbahi], dx         ; armed for exactly this transfer (18.7.5)
    call disk_read_x
    jnc .ok
    cmp byte [dsk_nfats], 2     ; FAT 1 unreadable: FAT 2 is the format's
    jne .bad                    ; own redundancy (18.3)
    test byte [dsk_bpb+DSK_B_EXTF], 0x80
    jnz .bad                    ; ...unless mirroring is OFF: FAT 2 is then
                                ; stale, and a flush would write it over the
                                ; live FAT 1 (19.12.2)
    add ax, [dsk_fatsz]
    adc dx, [dsk_fatsz32]
    mov [dsk_lbahi], dx
    call disk_read_x
    jc .bad
.ok:
    mov [dsk_fatw0], si
    mov [dsk_fatw0h], di
    pop dx
    pop ax
    sub ax, si                  ; the index: the asked-for sector less the
    clc                         ; start, under DSK_FAT_SECS - the low words
    jmp short .out              ; are enough
.bad:
    pop dx
    pop ax
    stc
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; dsk_f32_fsi - FSInfo's free count and next-free hint written as 0FFFFFFFFh,
; "unknown", once per volume per boot, at the mount while dsk_secbuf is the
; mount's own (SPEC.md 19.12.7). Advisory: every failure is swallowed, and a
; sector without FSInfo's three signatures is not written. FIRST it records
; whether this volume is FAT32 at all, in [dsk_f32mask], on every mount and
; for every kind (the DOS gather's question, 19.12.9). Clobbers AX..DI
dsk_f32_fsi:
    and word [dsk_rover+2], 0   ; the mount reset the rover's low word to 2
    mov cl, [disk_drive]        ; and its high word is this kernel's to clear
    cmp cl, 8
    jae .r
    mov bl, 1
    shl bl, cl
    or [dsk_f32mask], bl        ; THIS volume's kind, for the DOS gather:
    call dsk_is32               ; set, then cleared unless it is FAT32
    je .f32
    not bl
    and [dsk_f32mask], bl
    ret
.f32:
    mov ax, [dsk_fsinfo]
    or ax, ax
    jz .r
    test [dsk_fsimask], bl
    jnz .r
    or [dsk_fsimask], bl        ; once, whatever happens below
    push es
    push ss
    pop es
    call dsk_rd1_x              ; AX = the sector, under Rsvd: a word
    jc .pop
    mov di, dsk_secbuf
    cmp word [es:di], 0x5252    ; 41615252h, 'RRaA'
    jne .pop
    cmp word [es:di+2], 0x4161
    jne .pop
    cmp word [es:di+484], 0x7272    ; 61417272h, 'rrAa'
    jne .pop
    cmp word [es:di+486], 0x6141
    jne .pop
    cmp word [es:di+510], 0xAA55    ; AA550000h's high word
    jne .pop
    add di, 488                 ; FSI_Free_Count, then FSI_Nxt_Free: all
    mov cx, 4                   ; four words 0FFFFh already is "already all
    xchg si, ax                 ; unknown", and nothing is written... (SI
    mov ax, -1                  ; holds the sector, dsk_wr1_x's AX)
    repe scasw                  ; (ES:DI, DF = 0 as SPEC.md 2 has it)
    je .pop
    mov di, dsk_secbuf+488      ; ...else all four are, which is what the
    mov cl, 4                   ; word-at-a-time loop left in them (CH = 0:
    rep stosw                   ; CX was at most 4) - kern_mega size pass 3,
    xchg si, ax                 ; -7
    call dsk_wr1_x
.pop:
    pop es
.r:
    ret

; -----------------------------------------------------------------------------
; THE 16-BIT DOORS' WAY IN on kern_mega (SPEC.md 19.12.8): a word that names a
; folder is a FAT12/16 cluster with a zero high word, and 0FFFFh is refused by
; name, because on FAT32 it could be a real folder the word cannot reach. Far
; entries beside the ones the doors called, so the doors' `.text` is the size
; it was: osapi_file_goto calls dkf_dsk_chdir16 (AX = the word; AX is the
; door's to restore), osapi_file_goto_q dskf_dsk_goto16 (BX; CF=1 and AX =
; FERR_NAME, the door's documented answer), osapi_file_here dsk_here16f.
; -----------------------------------------------------------------------------
dkf_dsk_chdir16:
    CLU_HI0
    inc ax                      ; 0FFFFh, refused: dsk_no16 answers its own AX
    jz dsk_no16                 ; (`inc / jz / dec`: size pass vsp1, -1)
    dec ax
    call dsk_chdir_x            ; dkf_dsk_chdir's body: a `jmp` to it across
    retf                        ; `.cold` would not settle (nasm's passes)
dskf_dsk_goto16:
    CLU_HI0
    cmp bx, 0xFFFF
    je dsk_no16
    call dsk_goto               ; dskf_dsk_goto's body, for the same reason
    retf
dsk_no16:
    mov ax, FERR_NAME
    stc
    retf

; dsk_farok - may a 32-bit form name this folder? in: BL = the volume, AX =
; the folder's HIGH word. CF = 1 when AX is not 0 and the volume is not known
; to be FAT32 ([dsk_f32mask], set at its mount): a FAT12/16 folder is a word,
; and a far form naming one with a high word would otherwise land in the
; folder its low half names (dsk_goto and the mount forgive a stale high word
; on FAT12/16, which internal callers rely on). Every register kept.
dsk_farok:
    or ax, ax
    jz .r                       ; (CF = 0 out of the `or`)
    push cx
    mov cl, bl
    cmp cl, 8
    jae .no
    mov ch, 1
    shl ch, cl
    test [dsk_f32mask], ch
    jnz .yes
.no:
    pop cx
    stc
    ret
.yes:
    pop cx
    clc
.r:
    ret

; dsk_here16f - OSAPI_FILE_HERE's body: BL = the drive, DX = the folder, CF=1
; and DX = 0FFFFh when its high word is not 0 (the 0FFFFh rule). AX and BH
; kept, DH spent as before
dsk_here16f:
    push bp
    push ax
    mov bp, inst_where          ; DL = the drive, AX:[dsk_ch] = the folder
    call ct_cw_mem_disp
    mov bl, dl
    xchg ax, dx
    pop ax
    pop bp
    cmp word [dsk_ch], 0        ; (CF = 0 out of it either way)
    je .r
    mov dx, 0xFFFF
    stc
.r:
    retf

; -----------------------------------------------------------------------------
; dsk_fpl_door - OSAPI_FILE_PLACE, the 32-bit forms (SPEC.md 19.12.8). An RN
; cell: SI = the staged name (FPL_STAT's), DS = KERNEL, and the calling
; instance's folder already entered. AL = the verb; a folder is DX = low, CX
; = high, BL = the volume. Far-called by the door, so `retf`.
; -----------------------------------------------------------------------------
dsk_fpl_door:
    push bp
    cmp al, DSK_FPL_STAT
    ja .bad
    je .stat
    cmp al, DSK_FPL_ARG
    je .arg
    or al, al
    jz .here
    push ax                     ; the GOTO forms: DX:CX - a high word only
    mov ax, cx                  ; where the volume is FAT32
    call dsk_farok
    pop ax
    jnc .farok
    mov ax, FERR_NAME
    jmp short .out
.farok:
    mov [dsk_ch], cx
    cmp al, DSK_FPL_GOTO_Q
    jae .q
    push ax                     ; FPL_GOTO: OSAPI_FILE_GOTO's - a listing, and
    push dx                     ; the instance follows
    mov ax, dx
    mov dl, bl
    call dsk_chdir_x
    pop dx
    jc .gout
    mov bp, inst_vol_mark
    call ct_cw_mem_disp
.gout:
    pop ax
    jmp short .out
.q:                             ; FPL_GOTO_Q / _QM: the quiet stand
    push bx
    push dx
    mov ah, al
    push ax                     ; (the verb, in AH)
    mov al, bl
    mov bx, dx
    call dsk_goto               ; CF = 1 and AX = FERR_*
    pop bx                      ; BH = the verb
    jc .qout
    cmp bh, DSK_FPL_GOTO_QM
    jne .q0
    mov bp, inst_vol_mark       ; ...and _QM moves the instance (74.1)
    call ct_cw_mem_disp
.q0:
    xor ax, ax
.qout:
    pop dx
    pop bx
    jmp short .out
.here:
    push ax
    mov bp, inst_where          ; DL = the drive, AX:[dsk_ch] = the folder
    call ct_cw_mem_disp
    mov bl, dl
    xchg ax, dx
    mov cx, [dsk_ch]
    pop ax
    clc
    jmp short .out
.arg:
%ifdef OS88_ASSOC
    mov dx, [assoc_dclus]       ; the pending document's folder, WHOLE,
    mov cx, [assoc_dcluh]       ; whether or not OSAPI_ARG_FILE has spent
    mov bl, [assoc_ddrv]        ; the document already
    clc
    jmp short .out
%endif
.bad:
    mov ax, 1
    stc
    jmp short .out
.stat:                          ; FPL_STAT: SI's first cluster, whole
    push bx
    call dskw_stat_x            ; AL = the attribute, BX:[dsk_ch]
    jc .sout
    mov dx, bx
    mov cx, [dsk_ch]
.sout:
    pop bx
.out:
    pop bp
    retf
%endif

; -----------------------------------------------------------------------------
; dsk_dirw_start / dsk_dirw_next - iterate a directory's sectors (SPEC 19.2)
;
; A FAT12/16 volume has TWO directory shapes: the root is a fixed region of
; [dsk_rootsecs] sectors at [dsk_rootlba], and every subdirectory is an
; ordinary cluster chain. Every directory scan in the kernel - the mount
; listing (SPEC.md 18.3), the write path's slot search (SPEC.md 18.4) -
; runs through this one iterator, so the two shapes are spelled out once
; and cannot drift apart.
;
; dsk_dirw_start  in: AX = the directory's first cluster, 0 = the root
;                 out: nothing (all registers preserved)
; dsk_dirw_next   out: CF=0 and AX = the next sector's LBA;
;                      CF=1 = the directory ends here
;                 clobbers: AX (the output), CF
;
; End-of-chain needs no EOC constants, exactly as in dsk_read_chain: any
; next-value outside [2, dsk_maxclus] ends the walk, which folds EOC marks,
; free entries and bad marks into one case. A cross-linked FAT could cycle
; forever, though - a directory walk has no file size to bound it the way
; dsk_read_chain does - so DSK_DIRW_MAX caps the sectors any one walk will
; visit. 256 sectors is 4,096 entries, past anything real and past the
; listing cap, DSK_NENT, on every build (1,024 on kern_big).
; -----------------------------------------------------------------------------
DSK_DIRW_MAX equ 256             ; hostile-FAT guard: max sectors per walk

%ifdef OS88_DRIVERS
dsk_dirw_cwd:                   ; ...of the CURRENT directory: the two
    CLU_LD dsk_cwd              ; callers that loaded it first (pass 17, -3)
%endif
dsk_dirw_start_x:
%ifdef OS88_FAT32
    ; kern_mega: AX:[dsk_ch], and on FAT32 cluster 0 IS RootClus (SPEC.md
    ; 19.12.5) - so the root is walked as the chain it is, [dsk_wlast] is
    ; set by its steps, and dskw_dirgrow grows it. Every register and
    ; [dsk_ch] preserved, as before - the high word in DX, banked, where
    ; it was [dsk_ch] itself banked and restored (kern_mega size pass 3, -29)
    push ax
    push dx
    xor dx, dx                  ; FAT12/16: a word, and 0 is the region
    call dsk_is32
    jne .st
    mov dx, [dsk_ch]
    push ax
    or ax, dx
    pop ax
    jnz .st
    mov ax, [dsk_rclus]
    mov dx, [dsk_rclus+2]
.st:
    mov [dsk_wclus], ax
    mov [dsk_wclus+2], dx
    xor ax, ax                  ; no step taken yet: 0 is no cluster
    mov [dsk_wlast], ax
    mov [dsk_wlast+2], ax
    mov [dsk_wsec], ax
    pop dx
    pop ax
%else
    mov [dsk_wclus], ax
    and word [dsk_wsec], 0
%endif
%ifndef OS88_FAT32
%ifndef KD_BUILD                ; (kern_dos grows no folder: KD_IMG_KB)
    and word [dsk_wlast], 0     ; no step taken yet: 0 is no cluster
%endif
%endif
    mov word [dsk_wguard], DSK_DIRW_MAX
    ret

dsk_dirw_next_x:
    cmp word [dsk_wguard], 0
    je .end                     ; a looped chain stops here, not never
    dec word [dsk_wguard]
    mov ax, [dsk_wclus]
    or ax, ax
%ifdef OS88_FAT32
    jnz .sub
    cmp [dsk_wclus+2], ax       ; ...and cluster 10000h is not the root
%endif
    jnz .sub

    mov ax, [dsk_wsec]          ; the root: a flat run of sectors
    cmp ax, [dsk_rootsecs]
    jae .end
%ifdef OS88_BIGVOL
    and word [dsk_c2hi], 0      ; ...inside the first 32MB, always (18.7.5);
%endif                          ; the flags are .step's `add` to set
    mov ax, [dsk_rootlba]       ; ...and from here on it is the cluster
    jmp short .step             ; arm's step: base + [dsk_wsec], one on

.sub:                           ; a subdirectory: spc sectors per cluster
    mov al, [dsk_spc]           ; AL is free (the cluster is reloaded either
    cmp [dsk_wsec], al          ; way), and a BYTE compare is exact: inside a
    jb .have                    ; cluster [dsk_wsec] runs 0..spc, and spc is
                                ; at most 64 (rule 4) - so BX is not borrowed
                                ; and the bank round the routine went (kernel
                                ; size pass 18, -5)
    CLU_LD dsk_wclus
    call dsk_next_clus_x          ; CF=1 only if the CURRENT link is invalid
    jc .end
%ifdef OS88_FAT32
    xchg ax, [dsk_wclus]        ; the one it came FROM is banked, whole,
    mov [dsk_wlast], ax         ; and the new link stored over it, a word
    mov ax, [dsk_ch]            ; at a time (.have reloads AX: kern_mega
    xchg ax, [dsk_wclus+2]      ; size pass 3, -10)
    mov [dsk_wlast+2], ax
%elifdef KD_BUILD
    mov [dsk_wclus], ax         ; the new link is validated by clus2lba
%else
    xchg ax, [dsk_wclus]        ; the new link is validated by clus2lba -
    mov [dsk_wlast], ax         ; and the one it came FROM is banked: at the
%endif                          ; chain's end it is the folder's LAST
                                ; cluster, which dskw_dirgrow links a new one
                                ; to (SPEC.md 18.5.2, BR-60)
    and word [dsk_wsec], 0
.have:
    CLU_LD dsk_wclus
    call dsk_clus2lba_x           ; CF=1 = outside [2, dsk_maxclus]: the end
    jc .end
.step:
    add ax, [dsk_wsec]
%ifdef OS88_BIGVOL
    adc word [dsk_c2hi], 0      ; (SPEC.md 18.7.5): an LBA's high word is a
%endif                          ; byte, so it cannot wrap
    inc word [dsk_wsec]
    SKIPF1                      ; over the stc - and CF = 0 out of it, the
.end:                           ; answer (kern_small's `clc` went with it);
    stc                         ; ZF/SF/PF are no caller's on this path
    ret

; =============================================================================
; THE SECTOR CACHE (SPEC.md 18.95)
;
; One cache, under `disk_read`, serving every read in the machine: directory
; walks, the FAT window's loads, file data, the loader, the icon harvest. On a
; miss it reads **to the end of the track** rather than the sectors asked for,
; and hands the surplus to whoever wants them next.
;
; **The unit the media charges in is the revolution, and the whole of this
; follows from that.** A CHS `int 13h` costs one to two revolutions near enough
; whatever it moves (PERFORMANCE.md), and a track is 9 sectors on the machine
; this project is calibrated against, so reading 4 sectors and reading 9 cost
; about the same and the other 5 are free until they are evicted. §18.4.2's
; "reading ahead can cost work rather than save it" is true in SECTORS and
; false in revolutions.
;
; **It replaces §19.2.3's directory-only window, which is where it started.**
; That version sat ABOVE disk_read inside dsk_dirw_get and could only ever
; help a directory walk; simulated against the same access pattern the two
; answer identically, so the one that also covers file data is the one to
; keep. Consolidating it also removes the question of which of two caches a
; sector is in.
;
; **Simulated before it was built** (§18.94.3): the whole install's 316 calls
; were replayed on the host against several policies, and the answer is
; monotone in the chunk length - a 2-sector chunk is 446 calls, WORSE than no
; cache; 4 is 273; 6 is 190; a full track is **102**. Eight slots is the knee
; (16 buys 4 more calls for twice the memory). Measured afterwards on the
; guest, so the simulation is checkable rather than a story.
;
; Five rules hold it up.
;
; **The cache mirrors the DISK, and every disk write invalidates it.** Not the
; FAT window, not a listing, not anything held in RAM above it: `dsk_rah_wr`
; hangs off `disk_write` - the one routine every sector that changes on the
; platter passes through - so there is no invalidation for a future write to
; forget. A RAM-side buffer that is dirty and unflushed is not this layer's
; business; when it is flushed, the flush is a write and the write invalidates.
;
; **The key is §18.8.1's**: the volume index plus `[dsk_sigcur]`, the
; position-sensitive sum of the boot sector this mount read (§18.8.2). A
; switch to another volume and back therefore keeps the cache, a disk swapped
; for a different one loses it, and the residual - two disks whose boot
; sectors still sign alike, such as a dd'd pair (SPEC.md 18.8.2.1) - is the
; one that section states.
;
; **A full mount drops everything and a quiet one does not.** A full mount is
; a navigation or a Refresh, and Refresh answered out of a cache is a no-op,
; which is the one thing it must never be.
;
; **The fill re-enters `dsk_xfer`**, with `[dsk_rah_busy]` stopping it caching
; its own fill. That is why the fill needs no CHS conversion, no retry ladder
; and no EOT handling of its own: it asks for a normal read into the cache's
; own claim, and the one transfer routine does what it always did. That
; includes `dsk_runcap`: the claim takes NO 64KB page head (§18.95.7), so a
; slot can straddle a physical page, and a fill into one is then TWO calls
; cut at the boundary - which slots do is wherever the heap put the claim.
;
; **Reads only, BIOS volumes only.** A write must reach the platter. And a
; `DVK_DRV` volume leaves `dsk_xfer` before the run loop for its driver, which
; splits its own runs (§52.1) and has no revolution to save.
; =============================================================================
DSK_RAH_SECS equ 9               ; sectors per chunk: ONE REVOLUTION on the
                                 ; 9-sector floppies this project is
                                 ; calibrated against. The simulation is
                                 ; monotone in this and the track is the
                                 ; ceiling - a CHS call cannot cross one
DSK_RAH_RUNS equ 7               ; ...and how many chunks are kept. IT WAS 14,
                                 ; the segment-offset ceiling the assert below
                                 ; derives, chosen on the INSTALL trace alone:
                                 ; 1 slot is 156 calls, 2 is 123, 4 is 108, 8
                                 ; is 102, 14 is 93. §18.95.6 measured a
                                 ; SECOND workload of a different shape - a DOS
                                 ; program loading off a floppy, which opens
                                 ; few files and reads them in big pieces - and
                                 ; the curve there is FLATTER: 4 slots is 71%
                                 ; of the saving where the install trace's own
                                 ; low end reads 93%, and 7 is 87%.
                                 ;
                                 ; So the five calls between 7 and 14 buy 31KB,
                                 ; and three things want them more. The DOS
                                 ; program, whose arena this comes straight out
                                 ; of (§96.24's heap map is 419.0K of arena
                                 ; with the full cache sitting under it). Every
                                 ; machine between the old 126KB free-run bar
                                 ; and the new 64KB one, which got NO cache at
                                 ; all - §18.95.4 named that band as what the
                                 ; ceiling costs. And the PLACEMENT: the whole
                                 ; claim is its own 64KB DMA head, so a 63KB
                                 ; block may only begin in the first 1KB of a
                                 ; physical page - ten legal bases in a 640KB
                                 ; machine - where a 32KB one may begin
                                 ; anywhere in the first half of one.
                                 ;
                                 ; §18.95.4, §18.95.6
DSK_RAH_KB   equ (DSK_RAH_SECS * 512 * DSK_RAH_RUNS) / 1024   ; the CEILING's
                                 ; size. The live width is [dsk_rah_runs],
                                 ; solved for from the machine (SPEC.md
                                 ; 18.95.5) - this is what n = 14 costs
DSK_RAH_MIN  equ 2               ; ...and the FLOOR, in slots. Below this the
                                 ; walk's own metadata - a directory sector,
                                 ; the FAT window's loads - takes so much of
                                 ; the cache that little is left for the file:
                                 ; sysbench measures the EFFECTIVE width at 12
                                 ; against a compiled 14, and that overhead
                                 ; does not shrink with the cache.
                                 ;
                                 ; **IT WAS FOUR AND IS TWO** (SPEC.md
                                 ; 18.95.5.3): four is 18KB of claim behind a
                                 ; 36KB bar and 93% of what the ceiling saves,
                                 ; and TWO is 9KB behind an 18KB bar and 87%
                                 ; - 18.95.4's own simulation, which the floor
                                 ; was chosen off and which says the rung
                                 ; below it is worth having. `kern_dos` has
                                 ; said so for a cycle: KD_RAH_L2 is 2 and its
                                 ; comment is *"a cache that is not worth
                                 ; having beats one that is not there"*
                                 ; (96.44.11.4), a judgement the kernel's own
                                 ; floor was making the other way on the
                                 ; machines that need it most.
                                 ; tests/dirwsize.py is the row
%if DSK_RAH_MIN < 2 || DSK_RAH_RUNS * DSK_RAH_SECS * 512 >= 65536
  %error "dsk_rah_fill skips the one slot a 64KB page boundary crosses and takes the next (SPEC.md 18.95.7.1): that needs a claim under 64KB, so at most ONE slot straddles, and a width of at least two, so the next slot is a different one - or the pick loops for ever"
%endif
DSK_RAH_SHARE equ 4              ; ...and the OTHER bound: the cache may be at
                                 ; most 1/DSK_RAH_SHARE of the WHOLE ARENA,
                                 ; not merely half of what happens to be free
                                 ; (SPEC.md 18.95.5.2). The free-run rule
                                 ; alone reads the machine at ONE INSTANT -
                                 ; the mount that finds no claim, which on a
                                 ; big machine is the one at boot - so it was
                                 ; effectively asking how much RAM the machine
                                 ; HAS. This asks that question on purpose and
                                 ; bounds the answer
%if DSK_RAH_SHARE != 4
  %error "dsk_rah_want halves the arena and then divides by 9, which is \
n <= heap / (SHARE * 4.5) for SHARE = 4 alone. Another share wants another \
shift, and a constant nothing reads is worse than no constant"
%endif
DSK_RAH_AUTO equ 0xFF            ; ...and the THIRD bound, which is not the
                                 ; kernel's at all: OSAPI_DSK_CACHE (SPEC.md
                                 ; 18.95.8) lets a program that is about to
                                 ; take the machine say how much of the cache
                                 ; it is willing to leave standing. This value
                                 ; in [dsk_rah_cap] means NOBODY HAS, and it
                                 ; is 0xFF rather than 0 because 0 is a real
                                 ; command - "hold nothing" - and the
                                 ; do-nothing default may not collide with an
                                 ; instruction. It is deliberately ABOVE
                                 ; DSK_RAH_RUNS so the solve needs no special
                                 ; case: an uncommanded cap loses every
                                 ; compare it is in
%if DSK_RAH_AUTO <= DSK_RAH_RUNS
%error "DSK_RAH_AUTO is the no-command sentinel in [dsk_rah_cap] and is read \
as a plain ceiling, so it has to sit strictly above the widest legal width or \
an uncommanded machine silently caps itself at the sentinel"
%endif

RAH_LBA equ 0                    ; one slot: the chunk's first LBA, how many
RAH_N   equ 2                    ; sectors of it are here (0 = the slot says
RAH_SIG equ 4                    ; nothing), and §18.8.1's key - the mount
RAH_VOL equ 6                    ; signature and the volume index
RAH_HIT equ 7                    ; ...and 1 when a read has COME BACK to it
                                 ; since it was filled or last spared: the
                                 ; pick's second chance (SPEC.md 18.95.10).
                                 ; The fill zeroes it with the VOL byte's word
                                 ; store, so a fill's own copy-out is not a hit
RAH_END equ 8                    ; ...and the sector index just past the
                                 ; chunk's LAST read. A read starting exactly
                                 ; there is a stream moving on and marks
                                 ; nothing; any other is a visit, which is what
                                 ; RAH_HIT is for (18.95.10.1). Every copy
                                 ; writes it, the fill's included, so it needs
                                 ; no clearing of its own
RAH_REC equ 9
%if RAH_HIT != RAH_VOL + 1 || RAH_HIT >= RAH_REC
%error "dsk_rah_fill clears RAH_HIT with the word store that writes RAH_VOL"
%endif
%if RAH_END != RAH_HIT + 1 || RAH_END >= RAH_REC
%error "RAH_END is the record's ninth byte: the stride is fixed at DSK_RAH_SECS"
%endif
%if RAH_REC != DSK_RAH_SECS
%error "dsk_rah_serve derives a slot's byte offset with ONE shift, which needs \
the record stride and the chunk length to be the same number"
%endif
%if DSK_RAH_SECS * 512 != 4608
%error "dsk_rah_want sizes the claim as (n*9+1)>>1 KB and solves the gate as \
n = free/9, and BOTH assume a chunk is 4,608 bytes - ceil(n * 4.5KB) and \
2 x n x 4.5KB. Change DSK_RAH_SECS and those two lines are silently wrong in \
the direction that matters: a claim SHORTER than the width it was told to \
hold, so dsk_rah_fill writes past the end of it (SPEC.md 18.95.5)"
%endif
%if DSK_RAH_MIN < 1 || DSK_RAH_MIN > DSK_RAH_RUNS
%error "DSK_RAH_MIN is the floor in SLOTS and has to sit inside [1, \
DSK_RAH_RUNS]: at 0 dsk_rah_want would claim nothing and then scan it, and \
above the ceiling it can never be satisfied so the cache is dead code"
%endif
%if DSK_RAH_RUNS * DSK_RAH_SECS > 128
%error "the WHOLE cache is addressed by one 16-bit offset from dsk_rah_seg \
(dsk_rah_serve shifts slot*SECS+delta left by 9), so RUNS*SECS*512 must fit a \
segment: RUNS*SECS <= 128. At SECS=9 that is 14 runs, and 15 would wrap the \
offset silently - dsk_rah_serve would copy a sector from the front of the \
cache and nothing would report it. More than 63KB needs a segment per slot. \
THE SHIPPED WIDTH IS BELOW THIS CEILING AND IS A DECISION (§18.95.6), so this \
assert no longer picks it: putting DSK_RAH_RUNS back to 14 would assemble, and \
would spend 31KB of every machine to save five int 13h"
%endif
section .text                   ; DATA, so back to the kernel segment
                                ; (SPEC.md 2.6 rule 1)


dsk_rah_runs: dw 0               ; how many slots the LIVE claim has (SPEC.md
                                 ; 18.95.5), <= DSK_RAH_RUNS. Meaningful only
                                 ; while dsk_rah_seg is non-zero, and .text
                                 ; with a real initialiser for its neighbour's
                                 ; reason: -f bin zeroes no .bss and this
                                 ; bounds a write
%ifndef KD_BUILD
ico_seg:     dw 0               ; THE ICON STORE's claim (below), 0 = none
                                ; (refused, or no listing has wanted a body
%endif                          ; yet) - here so that it is ADJACENT to...
dsk_rah_seg:  dw 0               ; the claim, 0 = none. In .text with a real
                                 ; initialiser: -f bin zeroes nothing, this is
                                 ; read before anything sets it, and it is the
                                 ; word mem_pg_own names
%ifndef KD_BUILD                ; ...which mem_rr_tab names as ONE row (kernel
%if dsk_rah_seg - ico_seg != 2  ; size pass 15)
  %error "ico_seg and dsk_rah_seg must stay adjacent (mem_rr_tab names them as one row)"
%endif
%endif
dsk_rah_busy: db 0               ; ...and nonzero while a read stands the cache
                                 ; aside: DSK_RAH_SPEC for a SPECULATIVE one (a
                                 ; fill, the loader's prefetch), which is also
                                 ; tried once and not laddered (SPEC.md
                                 ; 18.95.14); `inc` to 1 for every real one
                                 ; (the swap detector, the cloner, the probes)
DSK_RAH_SPEC equ 0x80
%ifdef OS88_BIGVOL
dsk_lbahi:   dw 0                ; the HIGH word of the next transfer's LBA
                                ; (SPEC.md 18.7.5): one-shot, armed by a data
                                ; caller just before its dsk_xfer and zeroed
                                ; by dsk_xfer on the way out, so every
                                ; metadata transfer - boot sector, FAT, root -
                                ; reads it as 0 without saying anything.
                                ; .text with a real initialiser: -f bin
                                ; zeroes nothing, and a stale word here moves
                                ; the very first read of a boot.
                                ; RIGHT BEHIND dsk_rah_busy ON PURPOSE: the
                                ; cache's gate reads the pair as ONE word, and
                                ; a volume-relative LBA is under 2^24 (a
                                ; 24-bit TotSec, 18.7.5), so this word's low
                                ; byte is zero exactly when the word is
%endif
%ifdef OS88_BIGVOL
%if dsk_lbahi - dsk_rah_busy != 1
    %error "dsk_lbahi must follow dsk_rah_busy: dsk_xfer's cache gate reads them as one word"
%endif
%endif
%ifdef DSK_RAHINT
dsk_rah_lim: dw DSK_RAH_SECS     ; A FILL'S CEILING, in sectors: the chunk,
                                 ; except across a LISTING MOUNT's LBA 0 read
                                 ; (disk_mount_x step 1), which lowers it to 8
                                 ; and puts it back. That read fills under the
                                 ; fallback 9/2, before the BPB says what the
                                 ; disk is, and 8 is the most every floppy
                                 ; geometry SPEC.md 18.2 rule 11 admits has on
                                 ; track 0 (kernel hot-paths pass 1, SPEC.md
                                 ; 18.95.11). .text with a real initialiser:
                                 ; -f bin zeroes nothing. A WORD whose high
                                 ; byte stays 0, because dsk_rah_fill compares
                                 ; it with AX and the mount writes its low byte
%if DSK_RAH_SECS != 9
  %error "disk_mount_x disarms dsk_rah_lim's listing cap of 8 with an `inc`: DSK_RAH_SECS is assumed 9, one above it"
%endif
%endif
dsk_rah_cap:  db DSK_RAH_AUTO    ; A CEILING SOMEBODY ELSE SET (SPEC.md
                                 ; 18.95.8): DSK_RAH_AUTO = nobody has, which
                                 ; is the behaviour every machine that never
                                 ; calls the slot has. Otherwise it is a width
                                 ; in SLOTS and dsk_rah_want's solve takes it
                                 ; as a third minimum beside the free run and
                                 ; the arena's share - 0 meaning "hold
                                 ; nothing", which is below DSK_RAH_MIN and so
                                 ; refuses at the same compare the floor does.
                                 ; .text with a real initialiser for its two
                                 ; neighbours' reason, and STICKY on purpose:
                                 ; the command has to survive the mounts that
                                 ; happen while the commander is away, or the
                                 ; next mount hands the cache straight back
%ifdef KERN_MEGA
DSK_BNC_SECS equ 18              ; THE LANDING'S SECTORS (KERN-MEGA-PLAN
                                 ; 14.167): a bounce's run through it is one
                                 ; reflected int 13h - on a 286 one CPU reset
                                 ; - so it is sized for the BIOS's call and
                                 ; not for the read-ahead's nine-sector chunk.
                                 ; MEASURED on the mr286 profile, a 60KB read
                                 ; off the BIOS path: 9 72.8 ms, 18 68.4, 36
                                 ; 66.2, 63 67.8 (conventional 60.0) - past
                                 ; 18 it is the copy, not the calls
%if DSK_BNC_SECS < DSK_RAH_SECS || DSK_BNC_SECS > 127
  %error "the landing carries a read-ahead chunk (DSK_RAH_SECS) and a bounce's run counts in a byte of n x 512 under 64KB"
%endif
dsk_rah_bnc:  dw 0               ; kern_mega, the store ABOVE 1MB (KERN-MEGA-
                                 ; PLAN 13.3): the low LANDING every fill
                                 ; reads into and copies up from, a page-safe
                                 ; MEM_P_RAHB claim - purgeable, so a shed
                                 ; zeroes this word and the fills stop until
                                 ; the next mount re-takes it
dsk_rah_hi:   db 0               ; 1: [dsk_rah_seg] is an LDT DATA SELECTOR
                                 ; above 1MB (mega_claimkf), only ever
                                 ; loaded, never added to. 0: a conventional
                                 ; segment, as on every other kernel
%endif
section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own. DS is still KERNEL_SEG,
                                ; so the DATA stays in .text at every toggle


; THE PICK (SPEC.md 18.95.10), spelled once for its two homes: inline in
; dsk_rah_fill where there is no prefetch (kern_dos), and as
; dsk_rah_pick where the loader's prefetch spends its first slot the same way
; a fill does. Out: SI = the slot's record, BX = its run's offset in the
; claim, CX = 9; [dsk_rah_next] past it. Clobbers AX, DX. %1 is the loop's
; label, the site's own.
%macro RAH_PICK 1
%1:
    mov ax, [dsk_rah_next]
    mov bx, ax
    inc bx
    cmp bx, [dsk_rah_runs]      ; THE ONE BOUND THAT MUST BE DYNAMIC (SPEC.md
    jb %%picked                  ; 18.95.5): this decides which slots are ever
    xor bx, bx                  ; WRITTEN. The scans elsewhere are safe at any
%%picked:                        ; width, because dsk_rah_flush clears all
    mov [dsk_rah_next], bx      ; DSK_RAH_RUNS records and the ones above the
                                ; live width then stay RAH_N = 0
    mov cx, 9
    mul cl                      ; AX = slot * RAH_REC, RAH_REC being 9 - a
    mov bx, ax                  ; byte multiply, the slot being under 14
%ifdef KERN_MEGA
    cmp byte [dsk_rah_hi], 0    ; a store above 1MB is never a transfer's
    jne %%slotok                 ; target - the landing is - so no slot of it
%endif                          ; can straddle anything that matters
    mov ah, 32                  ; **A SLOT ACROSS A 64KB PAGE IS NOT FILLED**
    mul ah                      ; (SPEC.md 18.95.7.1). The claim has no page
    add ax, [dsk_rah_seg]       ; head, so a boundary can fall inside ONE slot,
    and ah, 0x0F                ; and dsk_runcap then splits that fill into two
    cmp ax, 0x1000 - 287        ; int 13h - the whole point of a fill being
    jae %1                      ; that it is one. The slot's first paragraph
                                ; (slot * 9 * 32 = slot * 288), as an offset
                                ; into its page: 287 more past it is the next
                                ; page (mem_dmaok's own test). The claim is
                                ; under 64KB, so at most one slot straddles,
                                ; and the width is at least DSK_RAH_MIN = 2,
                                ; so the next one does not
%ifdef KERN_MEGA
%%slotok:
%endif
    lea si, [bx+dsk_rah_tab]    ; SI = the slot's record (the output)
    shr byte [si+RAH_HIT], 1    ; **A CHUNK A READ HAS COME BACK TO SINCE ITS
    jc %1                       ; FILL IS SPARED ONCE** (SPEC.md 18.95.10): its
                                ; mark (0 or 1) is spent by the shift and the
                                ; pick moves on. Every slot spared clears its
                                ; own, so the walk ends within one turn of the
                                ; table (kernel size pass 20: the shift is the
                                ; test and the clear, -7, and the paragraph
                                ; test multiplies slot * 9 by 32, -3)
    shl bx, cl                  ; ...and BX = its own run of the claim, RAH_REC
                                ; == DSK_RAH_SECS making slot*512 it, with CL
                                ; still the 9 the multiply was given
%endmacro

; THE SCAN (SPEC.md 18.95.10.1), spelled once for its two homes: inline in
; dsk_rah_serve where there is no prefetch (kern_dos), and as
; dsk_rah_find where the loader's prefetch asks the same question. In: DI =
; the LBA. A HIT leaves SI on the record and AX = the delta, and reaches %2
; with ZF=1 when the read is a stream moving on (no mark), or falls out of the
; macro, the chunk marked, on a VISIT; a slot that does not hold DI goes to
; %3, whose `add si, RAH_REC` / `loop %1` is the site's own.
%macro RAH_SCAN 3
    mov si, dsk_rah_tab
    mov cx, [dsk_rah_runs]      ; the LIVE width. Reached only with a claim
%1:                             ; live, so the count is never 0 here. A
    mov al, [disk_drive]        ; slot that says nothing (RAH_N = 0) needs no
                                ; test of its own: the extent's `jae` below
                                ; refuses every delta against a 0 length
                                ; (kernel size pass 20, -6, and a filled
                                ; slot - the cache's steady state - is a test
                                ; and a branch cheaper)
    cmp al, [si+RAH_VOL]
    jne %3
    mov ax, [dsk_sigcur]
    cmp ax, [si+RAH_SIG]
    jne %3
    mov ax, di
    sub ax, [si+RAH_LBA]        ; AX = the sector's index inside the chunk
    jc %3                       ; below this chunk (the subtract wrapped)
    cmp ax, [si+RAH_N]
    jae %3                      ; ...and inside it: a HIT
    cmp al, [si+RAH_END]        ; EXACTLY where its last read ended is a stream
    je %2                       ; moving on - the fill served the head, this is
    mov byte [si+RAH_HIT], 1    ; the next sector - and marks nothing. Anything
                                ; else is a VISIT - back, the same sector again
                                ; or across a gap - so mark the chunk, and the
%endmacro

%ifdef DSK_RAHINT
; -----------------------------------------------------------------------------
; dsk_rah_find - is LBA DI in the cache? (the scan, for serve and the prefetch)
; in:  DI = the LBA
; out: CF=0 a HIT: SI = its record, AX = DI's index inside the chunk, and the
;      chunk marked as a VISIT unless the read is a stream moving on;
;      CF=1 no live chunk holds it
; clobbers: AX, CX, SI, flags
; Reached only with a claim live ([dsk_rah_seg] non-zero).
; -----------------------------------------------------------------------------
dsk_rah_find:
    RAH_SCAN .slot, .hit, .next
    clc                         ; (a VISIT: the mov kept the compare's CF)
.hit:                           ; (a stream: `je` came on equal, CF = 0)
    ret
.next:
    add si, RAH_REC
    loop .slot
    stc
    ret

; -----------------------------------------------------------------------------
; dsk_rah_pick - spend a slot: the round robin, sparing a visited chunk once
; out: SI = the slot's record, BX = its run's offset in the claim, CX = 9,
;      and [dsk_rah_next] past it
; clobbers: AX, DX, flags
; dsk_rah_fill's pick, and the loader prefetch's first slot (SPEC.md
; 18.95.13). Reached only with a claim live.
; -----------------------------------------------------------------------------
dsk_rah_pick:
    RAH_PICK .pick
    ret
%endif

; -----------------------------------------------------------------------------
; dsk_rah_serve - serve dsk_xfer's run out of the cache, filling if it pays
; in:  DI = the LBA wanted, SI = sectors still wanted, ES:BX = destination
; out: CF=0 with AX = sectors copied (>= 1); CF=1 = read it off the platter
; clobbers: AX (the output), CX, DX, flags - dsk_xfer, the one caller, loads
;      CX at .count and both at .nocache before reading either (kernel size
;      pass 20: the three banks went, -3, and BX is never written here)
;
; ONE SCAN. This was `dsk_rah_have` + `dsk_rah_take` + four instructions at the
; call site, and the shape cost two table walks on every miss that filled: the
; fill picked a slot, wrote it, and threw the address away, and `dsk_rah_take`
; was then called a second time to find it again "by construction". The slot is
; held in SI across the fill instead, so the post-fill copy is entered with the
; record already in hand and the delta known to be 0.
;
; The scan itself is §18.8.1's key - the volume index and the mount signature -
; and then a containment test against the chunk's own extent. Only the LIVE
; width is walked: the slots above it hold RAH_N = 0 for ever (18.95.5), so
; scanning them would be correct and wasted.
;
; Registers, because there are six values and six registers: SI walks the
; table, CX counts the slots, DX is the caller's run length, DI is the LBA and
; then the copy's length, BX is the caller's destination all the way through,
; and AX is the scratch every compare needs.
; -----------------------------------------------------------------------------
dsk_rah_serve:
    push si
    push di
    mov dx, si                  ; DX = sectors still wanted
%ifdef DSK_RAHINT
    call dsk_rah_find           ; THE SCAN, a routine of its own because the
    jnc .copy                   ; loader's prefetch asks it too (SPEC.md
                                ; 18.95.13): CF=0 a HIT, SI = the record and
                                ; AX = the delta
%else
    RAH_SCAN .slot, .copy, .next
    jmp short .copy             ; ...round robin passes it over once
.next:
    add si, RAH_REC
    loop .slot
%endif

    ; --- a miss: would a fill create any SURPLUS, and does it read? ---------
    call dsk_rah_fill           ; DX in, and it answers CF=1 to BOTH questions
    jc .fin                     ; - no surplus to cache, or the read failed.
                                ; Either way the caller reads exactly the
                                ; sectors it asked for, with the retry ladder
                                ; it always had (18.91: one bad sector costs
                                ; its own 512 bytes, not the good ones beside
                                ; it)
    xor ax, ax                  ; a fill begins AT the LBA that missed, so the
                                ; delta into the fresh chunk is 0

    ; --- copy: AX = the delta, SI = the slot's record, BX = the destination -
.copy:
    mov di, [si+RAH_N]
    sub di, ax                  ; DI = sectors of this chunk from here on
    cmp di, dx
    jbe .n
    mov di, dx                  ; ...and never more than were asked for
.n:
    mov cx, ax                  ; CX is the spent slot count: where this read
    add cx, di                  ; ENDS, for the next one's test (a fill's
    mov [si+RAH_END], cl        ; included - its next sector is the stream's)
    push di                     ; the answer, in sectors
    sub si, dsk_rah_tab         ; slot * RAH_REC, and RAH_REC == DSK_RAH_SECS
    add si, ax                  ; (asserted above), so one shift is
    mov cl, 9                   ; slot*9*512 + delta*512
    shl si, cl                  ; SI = the source offset inside the claim
    shl di, cl                  ; DI = bytes, a chunk being 4,608 at most
    mov cx, di
    mov di, bx                  ; ES:BX is the destination
    mov dx, [dsk_rah_seg]
    call dsk_copy_seg_es        ; ~1.6 ms a sector against the ~400 ms call it
                                ; is standing in for
    pop ax                      ; sectors copied
    clc
.fin:                           ; a pop leaves CF alone, so both answers share
    pop di                      ; one epilogue
    pop si
    ret

; -----------------------------------------------------------------------------
; dsk_rah_fill - cache the rest of LBA DI's track, if a fill would pay
; in:  DI = the LBA that missed, DX = sectors the caller still wants
; out: CF=0 the chunk is cached and SI = its record; CF=1 there is nothing to
;      serve - no surplus, or the read failed
; clobbers: SI (the output), AX, CX, DI, flags - dsk_rah_serve, the one
;      caller, reads BX, DX and ES after it and loads the other three
;      (kernel size pass 20, -4)
;
; The length is the track's remainder from DI, capped by the chunk and by the
; volume's extent. Not the track's START: a chunk that begins before the sector
; asked for buys nothing a forward-only walk will use, and §19.2.3.1 measured
; that exact mistake at 3 calls WORSE than no cache at all.
;
; **THE POLLUTION GATE IS THE SAME QUESTION AND IS NOW THE SAME ROUTINE.** It
; used to be `dsk_rah_len` called from the call site and then called again from
; here - one divide asked twice, and a routine whose own header said its "OTHER
; caller is the pollution gate". A request already covering the whole chunk
; creates no surplus, so a fill would read exactly what the direct path reads,
; copy it out again, and evict a slot for sectors nobody will ask for twice.
; That is what keeps a streaming file read from flushing the directory chunks
; out from under a copy, and it is why the payload pays no copy at all
; (SPEC.md 18.95.1).
;
; **The read re-enters `dsk_xfer`**, with `[dsk_rah_busy]` stopping it caching
; its own fill - so no CHS conversion, no retry ladder and no EOT handling of
; its own. Raised to DSK_RAH_SPEC, it also stops dsk_xfer's ladder after the
; first failure (SPEC.md 18.95.14): a fill is a guess, and the real read
; behind a failed one retries for itself.
; -----------------------------------------------------------------------------
dsk_rah_fill:
    push bx
    push dx
    push es
    mov bx, dx                  ; BX = what the caller still wants: the divide
                                ; below wants DX and the gate wants this
    mov ax, di
    xor dx, dx
    div word [disk_spt]
    mov ax, [disk_spt]
    sub ax, dx                  ; sectors left in DI's track, >= 1
%ifdef DSK_RAHINT
    cmp ax, [dsk_rah_lim]       ; ...and no more than the CEILING: the chunk,
    jbe .vol                    ; DSK_RAH_SECS - or 8 across a listing mount's
    mov ax, [dsk_rah_lim]       ; LBA 0 (kernel hot-paths pass 1), whose fill
                                ; runs under the fallback 9/2, where an
                                ; 8-sector track 0 would refuse a ninth. ONE
                                ; word, so the cap and the chunk are one
                                ; compare where they were two (kernel size
                                ; pass 18, -11, and faster on every fill)
%else
    cmp ax, DSK_RAH_SECS
    jbe .vol
    mov ax, DSK_RAH_SECS
%endif
.vol:
    mov cx, [dsk_totsec]
    sub cx, di                  ; ...and how many the volume has left. At or
    ja .cap                     ; past the end the subtract is 0 or borrows,
    mov cx, 1                   ; and BOTH mean: ask for one and let dsk_xfer
.cap:                           ; refuse it exactly as it does today, which is
    cmp ax, cx                  ; the same MINIMUM the extent takes anyway - so
    jbe .gate                   ; one cap serves both where two branches did
    xchg ax, cx
.gate:
    cmp bx, ax
    jae .nofill                 ; no surplus: there is nothing to cache
%ifdef DSK_PMHD
    mov cl, [dsk_pmhd]          ; ...and NO FILL OFF A PICOMEM 2 (18.95.12):
    and cl, 0xBF                ; an SD card has no revolution to save, and
    cmp [dsk_unit], cl          ; a fill there is a second call and a copy
    jae .nofill                 ; the 8088 makes itself - our firmware's too
%endif                          ; (its unit + 40h, 18.91.7.1). CX is dead here
%ifdef KERN_MEGA
    cmp byte [dsk_rah_hi], 0
    je .land
    cmp word [dsk_rah_bnc], 0   ; the store is above 1MB and its landing was
    je .nofill                  ; shed: serve what it holds, fill nothing
.land:
%endif

    ; --- spend a slot: round robin, a chunk having no better claim than its
    ;     neighbours. [dsk_rah_next] is a SLOT INDEX, so the wrap is a compare
    ;     against [dsk_rah_runs] itself and no width is mirrored anywhere -
    ;     which matters, because kd_shed (96.44.11) narrows that word from
    ;     outside this file and a stale bound fills a slot no memory backs
    push ax                     ; the chunk length, over the multiply below -
                                ; `mul` writes DX:AX and there is no third
                                ; register free to keep it in
%ifdef DSK_RAHINT
    call dsk_rah_pick           ; the round robin's pick, a routine of its own
                                ; because the loader's prefetch picks the
                                ; same way (SPEC.md 18.95.13)
%else
    RAH_PICK .pick
%endif
    pop dx                      ; DX = the chunk length again
    mov [si+RAH_N], ch          ; it holds nothing until the read works: CH
                                ; is 0 (CX = 9, the multiply's), and a byte is
                                ; the whole count - RAH_N is a length of at
                                ; most DSK_RAH_SECS, its high byte 0 from the
                                ; flush every claim starts with to every word
                                ; store below (kernel size pass 18, -1)
%if DSK_RAH_SECS > 255
  %error "dsk_rah_fill clears RAH_N with a BYTE store: a chunk must stay under 256 sectors"
%endif
%ifndef DSK_RAHINT
    mov [si+RAH_LBA], di        ; (dsk_rah_rdst stamps it, where there is one)
%endif
    mov cx, dx
    mov es, [dsk_rah_seg]
%ifdef DSK_RAHINT
    call dsk_rah_rdst           ; THE READ AND THE STAMP, shared with the
                                ; loader's prefetch (SPEC.md 18.95.13): one
                                ; record here, DX being at most DSK_RAH_SECS.
                                ; CF is the read's, and 0 out of the stamp
    SKIPBL1                     ; over the stc (BL is the epilogue's to restore)
%else                           ; (kern_dos alone: kern_mega's store above
                                ; 1MB is filled through dsk_xfer's bounce)
    mov ax, di
    mov byte [dsk_rah_busy], DSK_RAH_SPEC   ; ...so this read is not itself
    call disk_read_x            ; cached, and is tried ONCE (18.95.14)
    mov byte [dsk_rah_busy], 0  ; (`mov` leaves CF alone)
    jc .out
    mov [si+RAH_N], dx          ; DX still holds the length: only now is the
    mov al, [disk_drive]        ; slot allowed to claim it has anything
    cbw                         ; AH = 0 (a volume index is under 80h)...
    mov [si+RAH_VOL], ax        ; ...so one word store is VOL and a clear
                                ; RAH_HIT: the fill's own copy-out is no hit
    mov ax, [dsk_sigcur]
    mov [si+RAH_SIG], ax        ; (CF = 0: the `jc .out` above, and a `mov`
    SKIPBL1                     ; keeps it - and so does `mov bl`, over the
%endif                          ; stc, BL being the epilogue's to restore: pass
.nofill:                        ; 17, -1)
    stc
.out:
    pop es
    pop dx
    pop bx
    ret

%ifdef DSK_RAHINT
; -----------------------------------------------------------------------------
; dsk_rah_rdst - read a run into the cache and stamp its records
; in:  DI = the run's first LBA, CX = DX = its sectors, ES:BX = where in the
;      claim, SI = the record of the slot BX is (slot n's run is n * 4,608
;      bytes in, so the records of consecutive slots are consecutive)
; out: CF=0 read, and every record from SI on stamped with its own nine
;      sectors (the last with what is left); CF=1 the read failed and no
;      record was touched
; clobbers: AX, BX, CX, DX, DI, flags
;
; dsk_rah_fill's one slot and the loader's prefetch (SPEC.md 18.95.13), which
; reads up to a cylinder into several slots in ONE int 13h. Each record still
; describes its own slot alone, so a later fill evicts any of them on its own
; and no record ever names storage another one owns. HIT and END are cleared
; with the stamp: the stream's next sector is each chunk's first.
; -----------------------------------------------------------------------------
dsk_rah_rdst:
    mov ax, di
    mov byte [dsk_rah_busy], DSK_RAH_SPEC   ; ...so this read is not itself
    call disk_read_x            ; cached, and is tried ONCE (18.95.14): a
    mov byte [dsk_rah_busy], 0  ; fill and the prefetch are both guesses.
                                ; (`mov` leaves CF alone.) The byte is 0
                                ; here: the cache's gate refuses a fill
                                ; while anything has raised it
    jc .r
    mov bx, si
.st:
    mov [bx+RAH_LBA], di
    mov cx, DSK_RAH_SECS
    cmp dx, cx
    jae .n
    mov cx, dx                  ; the last slot's share
.n:
    mov [bx+RAH_N], cx          ; only now may the slot say it holds anything
    mov al, [disk_drive]
    cbw                         ; AH = 0 (a volume index is under 80h)...
    mov [bx+RAH_VOL], ax        ; ...so one word store is VOL and a clear HIT
    mov [bx+RAH_END], ah
    mov ax, [dsk_sigcur]
    mov [bx+RAH_SIG], ax
    add di, cx
    add bx, RAH_REC
    sub dx, cx
    jnz .st                     ; (CF = 0 out of the last sub)
.r:
    ret

; -----------------------------------------------------------------------------
; dsk_rah_pre - PREFETCH a package to its first cylinder's end (SPEC.md
; 18.95.13): the loader's call, made just before its header peek
; in:  AX = the file's first cluster, [ld_fsz] its byte size
; out: nothing; every register but ES preserved, flags clobbered
;
; A launch peeks one sector and then reads the whole file. The peek's miss
; FILLS only to the TRACK's end (a fill is a guess), so the read behind it
; began a fresh int 13h on the next head, where its own direct path would
; have run to the cylinder's end. This is not a guess - the loader is about
; to read these sectors - so it reads from the file's first sector to the
; CYLINDER's end, no further than the file and no more than the claim's
; slots hold, in ONE int 13h into slots 0 .. m-1.
; The peek and the read are then served, and the read goes on from the next
; cylinder.
;
; BIOS floppies only ([dsk_vflop] 1: no partition base, no high LBA word, no
; PicoMEM, no driver or redirected volume), and nothing when the first
; sector is cached already - a re-launch reads it there - nor when the run
; would cross a 64KB page (dsk_runcap would make it two calls). A failed
; read forgets the whole cache (it may have landed in any of the slots). No
; state is left armed: this is one call and it is done.
; -----------------------------------------------------------------------------
dsk_rah_pre:
    call kentc_bp
    cmp byte [dsk_vflop], 1
    jne .out
    cmp word [dsk_rah_seg], 0   ; no claim, no cache
    je .out
%ifdef KERN_MEGA
    cmp byte [dsk_rah_hi], 0    ; A STORE ABOVE 1MB is reached through
    je .lo                      ; dsk_xfer's bounce, a run at a time through
    cmp word [dsk_rah_bnc], 0   ; the landing - and without one a sector a
    je .out                     ; call: no prefetch then, as no fill
.lo:
%endif
    call dsk_clus2lba_x
    jc .out
    xchg ax, di                 ; DI = the file's first LBA
    call dsk_rah_find
    jnc .out                    ; cached already: the peek will hit
    mov ax, [disk_spt]
    mul word [disk_heads]       ; AX = a cylinder's sectors
    xchg ax, cx
    mov ax, di
    xor dx, dx
    div cx
    sub cx, dx                  ; CX = from DI to the cylinder's end. Not
                                ; the track's on a machine whose FDC was not
                                ; seen to cross a head ([dsk_cylrun] 0):
                                ; dsk_xfer then cuts the read at the head,
                                ; two calls, which is what the peek's fill
                                ; and the read behind it cost there anyway
    mov ax, [ld_fsz+1]          ; ...and no further than the file:
    shr ax, 1                   ; floor(size / 512) + 1, bits 8..23 of the
    inc ax                      ; size, so at most one sector over
    cmp cx, ax
    jbe .f
    xchg ax, cx
.f:
    push cx                     ; THE RUN STARTS WHERE A FILL WOULD: the
    call dsk_rah_pick           ; round robin's slot, a visited chunk spared
                                ; once (18.95.10). It used to be slot 0
                                ; whatever slot 0 held, which took a chunk a
                                ; read had come back to and left the cursor
                                ; where it was - and two fills on, the cursor
                                ; then reached the chunk of the DOCUMENT the
                                ; package was launched to open, which DOS read
                                ; again as a bar of its own (dosbar). SI = the
                                ; record, BX = its run, CX = 9
    mov al, [dsk_rah_runs]      ; ...and it runs on through the slots after
    mul cl                      ; it, up to the width: 9 x (runs - slot) is
    add ax, dsk_rah_tab         ; the live table's end less the record's
    sub ax, si                  ; offset, a record being 9 bytes (kernel size
                                ; pass 20, -8 against the cursor's arithmetic)
                                ; AX = 9 x the slots from the pick on
    pop cx
    cmp cx, ax
    jbe .g
    xchg ax, cx
.g:
%ifdef KERN_MEGA
    mov es, [dsk_rah_seg]
    cmp byte [dsk_rah_hi], 0
    je .pg
    cmp cx, DSK_BNC_SECS        ; ...a store above 1MB: ONE int 13h is the
    jbe .go                     ; landing's run, DSK_BNC_SECS (the bounce
    mov cx, DSK_BNC_SECS        ; would cut a longer one into two), and no
    jmp short .go               ; DMA page to keep - the landing is page-safe
.pg:
    cmp byte [mega_on], 0       ; ...and a conventional store in protected
    jne .go                     ; mode is a SELECTOR: dsk_runcap's page test
%endif                          ; reads its base, and caps the run there
    mov ax, 32                  ; NOT ACROSS A 64KB PAGE (18.95.7.1): the run's
    mul cx                      ; paragraphs, from its first - the claim's
    xchg ax, dx                 ; plus BX / 16, BX being the slot x 4,608, so
    mov al, bh                  ; BH x 16 - and when its end is in another
    mov ah, 16                  ; page than its start, no prefetch:
    mul ah                      ; dsk_runcap would cut it into two calls,
    mov es, [dsk_rah_seg]       ; one more than a short package's peek costs.
    add ax, [dsk_rah_seg]       ; (An end exactly AT a page counts as across
    add dx, ax                  ; it: one placement in 4,096)
    xor ax, dx
    test ah, 0xF0
    jnz .out
%ifdef KERN_MEGA
.go:
%endif
    mov dx, cx
    call dsk_rah_rdst
    jnc .out
    call dsk_rah_flush
.out:
    jmp kretc_bp
%endif

; -----------------------------------------------------------------------------
; dsk_rah_flush - forget every cached chunk
; out: nothing; clobbers BX, CX and the flags. Every caller holds neither
;      across it - disk_mount_x's listing arm, dsk_rah_pre's failed fill
;      (which kretc_bp unbanks), dsk_rah_want's and dsk_rah_wanthi's fresh
;      claim, CLO_KCALL's cmz_jfresh ("clobbers: BX CX, flags") and HIBER.DRV
;      through hbm_cb - so they were banked for nobody (kernel size pass 21,
;      -7: it preserved every register and the flags) - except kern_dos's
;      ladder (kerndos/kdshim.inc), whose CX is the rung it releases: it
;      banks CX itself, which the pass first missed (kdbigexe never READY)
;
; ALL DSK_RAH_RUNS RECORDS, not [dsk_rah_runs] of them, and that is what makes
; every other loop in this file safe at any width (SPEC.md 18.95.5): the table
; is 63 bytes of .bss whatever the claim is, dsk_rah_fill never writes a slot
; at or above the live width, so the ones above it stay RAH_N = 0 for ever and
; a scan that over-runs finds nothing rather than garbage. It also means the
; count can shrink between claims without leaving a record behind that names a
; chunk in memory somebody else now owns.
; -----------------------------------------------------------------------------
dsk_rah_flush:
    mov bx, dsk_rah_tab + RAH_N ; (the field's offset folded into the base:
    mov cx, DSK_RAH_RUNS        ; a byte of displacement less a row)
.slot:
    and word [bx], 0
    add bx, RAH_REC
    loop .slot
    ret

; -----------------------------------------------------------------------------
; dsk_rah_wr - drop any cached chunk this WRITE lands in
; in:  AX = the run's first LBA, CX = its sector count, [disk_drive] = whose
; out: nothing; every register AND the flags preserved
;
; The cache mirrors the disk, so this is the whole coherence rule and it is in
; the one place every changing sector passes through. A RANGE test and not a
; blanket drop, because in a copy the writes are file DATA and dropping on
; those would evict the source's sectors on every chunk. The volume test comes
; first: a write to another volume cannot change this one's sectors, and
; without it the destination's data, whose LBAs are small numbers like
; anybody's, would evict the source's anyway.
;
; The overlap is two unsigned subtracts rather than two sums: the write starts
; inside the chunk when `first - chunk_start < chunk_n`, and the chunk starts
; inside the write when `chunk_start - first < count`. Either is an overlap,
; both wrap harmlessly the wrong way round, and neither touches AX or CX - so
; the caller's two inputs stay put and the scratch is one register instead of
; the save-and-restore dance a sum needed.
; -----------------------------------------------------------------------------
dsk_rah_wr:
    pushf
    push bx
    push dx
    push di
    cmp word [dsk_rah_seg], 0
    je .out                     ; no claim: the table means nothing yet
    mov bx, dsk_rah_tab
    mov dh, [disk_drive]        ; DH = the volume and DL = the slots left: the
    mov dl, [dsk_rah_runs]      ; width is a byte (<= DSK_RAH_RUNS), which buys
.slot:                          ; the volume a register it can keep. An
    cmp dh, [bx+RAH_VOL]        ; empty slot (RAH_N = 0) needs no test of its
                                ; own: the first overlap test cannot pass a 0
                                ; length, and the second only DROPS it again
                                ; - an `and` of 0 into 0 (kernel size pass
                                ; 20, -6)
    jne .next
    mov di, ax
    sub di, [bx+RAH_LBA]
    cmp di, [bx+RAH_N]
    jb .drop                    ; the write starts inside this chunk...
    mov di, [bx+RAH_LBA]
    sub di, ax
    cmp di, cx
    jae .next                   ; ...or the chunk starts inside the write
.drop:
    and word [bx+RAH_N], 0
.next:
    add bx, RAH_REC
    dec dl
    jnz .slot
.out:
    pop di
    pop dx
    pop bx
    popf
    ret

; -----------------------------------------------------------------------------
; dsk_rah_reloc - the compactor moved the window (§66.2, §50.6.7)
;
; ONE WORD, asc_reloc's shape exactly: mem_pg_own names [dsk_rah_seg] and
; nothing else, dsk_rah_tab holds LBAs and lengths rather than addresses, and
; the one disk read that targets the cache is the fill - which dsk_xfer pins
; for its duration (§66.3 rule 5), so mem_can_move has already refused by then.
; -----------------------------------------------------------------------------
section .text                   ; **.text AND NOT .cold**, and nothing static
                                ; can catch it if this is wrong: mem_reloc_call
                                ; reaches a kernel proc through cw_mem_disp,
                                ; which is `call bp` in KERNEL_SEG, and the
                                ; offset comes out of MC_RLOC at run time - so
                                ; a .cold body here is executed against the
                                ; kernel segment and the machine walks into
                                ; whatever is at that offset. os88ovlchk reads
                                ; CALL SITES and there is no call site to read.
                                ; Measured: the 192KB floor machine stopped
                                ; reaching a desktop at all, because mem_unblob
                                ; compacts at the end of kmain and the window
                                ; is the first thing it moves
%ifdef OS88_COMPACT             ; (kern_small and kern_dos move nothing,
%ifdef KERN_MEGA                ; SPEC.md 66.0: no proc to declare)
dsk_rah_reloc:                  ; ...and only kern_mega keeps a proc: its
    cmp bx, [dsk_rah_seg]       ; word can hold an LDT SELECTOR ([dsk_rah_hi]),
    jne .out                    ; which a table walk comparing every word with
    mov [dsk_rah_seg], dx       ; every moved base must not see. Elsewhere it is
.out:                           ; a mem_rr_tab row (memory.inc, kernel size
    ret                         ; pass 14) - exact, because the word is zeroed
%else                           ; at its one free (dsk_rah_redo) and by the
dsk_rah_reloc equ mem_rr_none   ; shed's mem_pg_own protocol
%endif
%endif
section .cold                   ; ...and back, or every routine below joins it

; -----------------------------------------------------------------------------
; dsk_rah_redo - give the cache back and solve for it again (SPEC.md 18.95.8)
; preserves every register but AX (kern_mega's dsk_rah_dropf alone reads it
; back, and only kern_mega keeps it), and the flags
;
; mem_shed_one's ending without its scan, and NOT reached through it: the shed
; picks the cheapest cache the CLAIMANT outranks, and this is a named block
; being given up rather than a claim being made room for.
;
; The order is free-then-forget, which is mem_shed_one's the other way round,
; and the `cli` is what makes that safe: the rule there is that the naming word
; must never point at memory somebody else already holds, and with interrupts
; off there is nobody to hold it - the only claimants are tasks, and no ISR
; allocates. Doing it this way means a refusal leaves the word, the width and
; the block all still agreeing with each other, where forget-then-free would
; have to put them back.
;
; **IT FALLS THROUGH INTO dsk_rah_want**, which is the only thing its one
; caller ever wanted: a drop whose CF nobody read, followed by a solve. A
; refusal here therefore costs nothing extra - `dsk_rah_want` returns at its
; own "already held" guard - and the pair is one `call` at the call site
; rather than two.
; -----------------------------------------------------------------------------
dsk_rah_redo:
    pushf
%ifdef KERN_MEGA                ; (AX is read after the call by dsk_rah_dropf
    push ax                     ; alone - osapi_dsk_cache_x loads it - kernel
%endif                          ; size pass 20, -2 elsewhere)
    push bx
    push dx
    cli
    cmp byte [dsk_rah_busy], 0
    jne .out                    ; A FILL IS IN FLIGHT. It cannot be OURS - the
                                ; transfer holds [sch_lock] - but dsk_rah_fill
                                ; sets this two instructions before the lock is
                                ; taken, and a tick landing in that window
                                ; leaves a task which is about to write into
                                ; the claim. Five bytes to make the question
                                ; not arise, rather than an argument about it
    mov dx, [dsk_rah_seg]
    or dx, dx
    jz .out                     ; nothing held: already what was asked for
%ifdef KERN_MEGA
    cmp byte [dsk_rah_hi], 0
    je .conv
    xchg ax, dx                 ; the store above 1MB: its block and its
    call MEGA_SEL_CODE:mega_hifreef ; selector, and then the landing below,
    mov byte [dsk_rah_hi], 0    ; if a shed has not had it already
    mov bx, MEM_P_RAHB
    xor dx, dx
    xchg dx, [dsk_rah_bnc]
    call mem_free_x             ; (a 0 - the landing shed already - is
    jmp short .gone             ; mem_find_own's refusal: mega_ishif(0) is
                                ; CF = 1. Rare, and .gone writes the flags:
                                ; kernel size pass 21, -4)
.conv:
%endif
    mov bx, MEM_P_DIRW
    call mem_free_x             ; the record IS the allocator (SPEC.md 50.3),
    jc .out                     ; so this is one word - and it refuses while a
                                ; relocation proc is standing on the table
                                ; (66.3 rule 3), which is a real answer and not
                                ; a formality
%ifdef KERN_MEGA
.gone:
%endif
    xor ax, ax
    mov [dsk_rah_seg], ax
    mov [dsk_rah_runs], ax      ; no claim, so no width either - and this pair
.out:                           ; is the whole of what a shed leaves behind
    pop dx                      ; too (mem_pg_forget zeroes the seg; the width
    pop bx                      ; is stale after one, which is why everything
%ifdef KERN_MEGA                ; that reads it tests the seg first)
    pop ax
%endif
    popf
                                ; ...and falls through

; -----------------------------------------------------------------------------
; dsk_rah_want - take the cache if we do not hold it
; preserves every register and the flags
;
; Called from disk_mount, so a shed is repaired at the next mount rather than
; never. A machine with no room refuses here every time, which costs a
; mem_avail scan - no I/O - per mount, against a mount whose cheapest possible
; outcome is several ~24 ms sectors.
; -----------------------------------------------------------------------------
dsk_rah_want:
    pushf
    push ax
    push bx
    push cx
    push dx
%ifdef DIRW_ONE
    jmp .out                    ; DIRW1=1: never claim, so every read is
%endif                          ; exactly the sectors asked for (SPEC.md 18.95);
                                ; NOT `short`: kern_mega's arm below puts
                                ; .out past a short jump's reach, and nasm
                                ; still picks the short form where it fits
%ifdef KERN_MEGA
    cmp byte [dsk_rah_hi], 0    ; the store above 1MB is held: only its
    je .lo                      ; landing can have been shed, and a mount is
    cmp word [dsk_rah_seg], 0   ; where it comes back (dsk_rah_want's note)
    je .hgone
    cmp word [dsk_rah_bnc], 0
    jne .out
    call dsk_rah_land
    jmp short .lo               ; ...whose `jne .out` is taken, the store being
                                ; held: `.out` itself is past a short jump's
                                ; reach since the claim went to paragraphs
                                ; (SPEC.md 50.2.1), and this costs no byte
.hgone:                         ; ...OR THE STORE WAS: mx_shedf's forget
    mov byte [dsk_rah_hi], 0    ; zeroes the word and nothing else, so the
    mov bx, MEM_P_RAHB          ; landing stood low with nothing to land for
    xor dx, dx                  ; and this branch never took a store again
    xchg dx, [dsk_rah_bnc]      ; (KERN-MEGA-PLAN 14.121). The landing goes,
    call mem_free_x             ; and the solve below takes both afresh - a
.lo:                            ; 0 is mem_free's refusal (pass 21, -4)
%endif
    cmp word [dsk_rah_seg], 0
    jne .out                    ; already held
%ifdef KERN_MEGA
    cmp byte [ss:mega_pm], 0    ; protected mode: ABOVE 1MB first, and the
    je .conv                    ; conventional claim below only if that is
    call dsk_rah_wanthi         ; refused (KERN-MEGA-PLAN 13.3 step 2)
    jnc .out
.conv:
%endif
    mov al, MEM_P_DIRW >> 8     ; ...at OUR OWN rank (SPEC.md 50.6.4), so a
    call mem_avail_lvl_x          ; cheaper cache counts as free and a dearer one
                                ; does not. This window is the most expensive
                                ; cache in the system to lose and the raise
                                ; cache is the cheapest, so it may have that
                                ; one and nothing may quietly have this.
                                ; AX = the largest free RUN, which is the one
                                ; that matters: the claim has to be one
                                ; page-safe run, not scattered KB
                                ;
                                ; SOLVE FOR THE WIDTH (SPEC.md 18.95.5). The
                                ; old rule was "twice DSK_RAH_KB or nothing",
                                ; on fr_cache_row's terms (SPEC.md 40.1) - an
                                ; OPTIMISATION must not be why something else
                                ; fails. Asking outright would be worse than a
                                ; refusal: mem_claim SHEDS and retries, so a
                                ; mount on a tight machine would take the
                                ; window raise cache (11.96) away, and take it
                                ; every mount. Keep the rule and move the
                                ; unknown: 2 x n x 4.5KB <= AX is 9n <= AX, so
    ; --- ...AND WHAT THE MACHINE HAS, not only what is free (18.95.5.2) ----
    ; The free-run rule alone reads the machine at ONE INSTANT - `.out` above
    ; means the width is solved once and never re-negotiated, and on a big
    ; machine that instant is the mount at BOOT with the whole arena free. So
    ; it was effectively asking how much RAM the machine HAS, and answering
    ; the ceiling every time. This asks BOTH and takes the smaller.
    ;
    ; `n <= heap / (SHARE * 4.5)` is `(heap / 2) / 9` at SHARE = 4, which is
    ; the SAME divide the free run already needs - so the whole bound is a
    ; subtract, one shift and a compare, and no second division.
    mov bx, [mem_top]
    sub bx, [mem_base]
    mov cl, 7
    shr bx, cl                  ; BX = HALF the whole arena in KB: paragraphs
                                ; to KB is >> 6 and the half is one more, a
                                ; quarter once the 9 has had its turn
    cmp ax, bx
    jbe .solve
    xchg ax, bx                 ; the machine's share binds before the moment's
.solve:
    mov cl, 9                   ; n = AX/9 - and n = 14 still wants the same
    div cl                      ; 126KB it always did, while 40KB of free run
    cbw                         ; now buys four slots instead of nothing. A
                                ; BYTE divide: AX is at most BX here, half the
                                ; arena in KB (<= 511), so the quotient is
                                ; under 57 and AL holds it; `cbw` is AH = 0
                                ; over the remainder (kernel size pass 20, -4
                                ; with the byte compares and `mul cl` below)
    cmp al, DSK_RAH_RUNS
    jbe .cap
    mov al, DSK_RAH_RUNS        ; the ceiling: 18.95.4's segment-offset bound
.cap:
    cmp al, [dsk_rah_cap]       ; ...and A CEILING SOMEBODY ELSE SET (18.95.8),
    jbe .width                  ; which is a third minimum and needs no
    mov al, [dsk_rah_cap]       ; special case: DSK_RAH_AUTO is above every
.width:                         ; legal width, so an uncommanded machine loses
                                ; this compare and carries on
    cmp al, DSK_RAH_MIN
    jb .out                     ; ...and the floor, below which the metadata
    push ax                     ; eats the cache. THE WIDTH THIS CLAIM WANTS -
                                ; banked, because it is only WRITTEN once the
                                ; memory is really there (below)
    mul cl                      ; AX = n*9, CL being the 9 the divide left
                                ; there and nothing between having touched it
    mov cl, 5
    shl ax, cl                  ; ...and PARAGRAPHS = n * 288, a chunk being
                                ; 4,608 bytes - exact, where the KB door took
                                ; ceil(n * 4.5) KB and an odd n paid 512 bytes
                                ; for it (SPEC.md 50.2.1). CX is spent: nothing
                                ; below reads the 9
    mov bx, MEM_P_DIRW          ; NO 64KB PAGE HEAD (§18.95.7). It used to
    call mem_claimp_lo_x           ; claim the WHOLE block as one, so that
    pop ax                      ; dsk_runcap never split a fill - and that is
    jc .out                     ; an OPTIMISATION and not a rule: dsk_runcap
                                ; caps a run at the page boundary and dsk_xfer
                                ; carries on from there, so a straddling fill
                                ; is two int 13h and the right data either way.
                                ;
                                ; What it cost was the PLACEMENT. A block that
                                ; must sit inside one physical page may only
                                ; begin in the part of a page it fits in, so
                                ; first fit skipped every hole below the next
                                ; page boundary - measured on the 192KB floor
                                ; machine, 19KB of a 77KB heap walled off at
                                ; the desktop with nothing yet open, and the
                                ; largest free run 32KB where 46 was there
                                ; (§18.95.7). Prince of Persia pays 8 int 13h
                                ; of 148 for it, and no measurable time
    mov [dsk_rah_runs], ax      ; **THE WIDTH, AND ONLY NOW.** It used to be
                                ; stored before the claim and zeroed again on
                                ; the refusal, which is two stores and a jump
                                ; to end where a refusal already ends - and it
                                ; left a window in which the word described a
                                ; cache that did not exist. kerndos/kdshim.inc
                                ; has a paragraph about keeping this routine
                                ; off its own floor test for exactly that
                                ; reason; the order here makes it structural
    mov [dsk_rah_seg], dx
%ifdef OS88_COMPACT             ; (kern_small: mem_movable is `stc / ret`)
    mov ax, dsk_rah_reloc       ; ...AND MOVABLE (§66.2, §50.6.7), asc_reloc's
    call mem_movable_x          ; shape and for its reason: this claim is taken
                                ; at a MOUNT, so after a shed it comes back
                                ; wherever the arena had room and stands there
                                ; pinned for the session. ONE WORD names it
                                ; (mem_pg_own says so), the slot table holds
                                ; LBAs and not addresses, and a fill in flight
                                ; is already pinned by mem_in_xfer. BX is still
                                ; MEM_P_DIRW - mem_claim preserves it
%endif
    call dsk_rah_flush          ; ...and it holds nothing yet. THE ONLY place
                                ; that is established: the table is not
                                ; trusted to arrive empty, and dsk_rah_serve
                                ; would read stale records as chunks. It clears
                                ; all DSK_RAH_RUNS records and not just the
                                ; live ones, which is what makes every scan
                                ; below safe at any width (18.95.5)
    xor ax, ax
    mov [dsk_rah_next], ax      ; ...and no cursor may point past the width
.out:
    pop dx
    jmp dsk_bpb_zap.pcx         ; the other four pops and the popf are
                                ; dsk_bpb_zap's own, in the same order
                                ; (kernel size pass 21, -2; a mount's 15
                                ; clocks)

%ifdef KERN_MEGA
; -----------------------------------------------------------------------------
; dsk_rah_wanthi - kern_mega in protected mode: the read-ahead STORE above 1MB
; (KERN-MEGA-PLAN 13.3 step 2), behind an LDT data selector of its own
; (mega_claimkf), and one chunk's LANDING below it, which every fill reads
; into: a reflected int 13h reaches only a real-mode ES:BX, and on the Victory
; every C: transfer is one (plan 13.2). The landing is 5KB of conventional
; heap against the up-to-32KB store, page-safe so a fill is one transfer.
;
; The width is the ceiling, DSK_RAH_RUNS, under [dsk_rah_cap]: the free-run
; and arena-share bounds of the conventional solve are about CONVENTIONAL
; memory, which this does not spend.
; out: CF = 0 held; CF = 1 nothing taken. Clobbers AX, BX, CX, DX
; -----------------------------------------------------------------------------
dsk_rah_wanthi:
    mov al, DSK_RAH_RUNS
    cmp al, [dsk_rah_cap]
    jbe .w
    mov al, [dsk_rah_cap]
.w:
    cmp al, DSK_RAH_MIN
    jb .no                      ; commanded below the floor: nothing, here
    xor ah, ah                  ; or below (the solve there asks the same)
    mov bx, ax                  ; BX = the width
    mov cl, DSK_RAH_SECS
    mul cl                      ; AX = the store's sectors (<= 63)...
    inc ax
    shr ax, 1                   ; ...and its KB, two to a KB, rounded up
    push bx
    mov bx, MEM_P_DIRW          ; its tag: purgeable, as the conventional
    COLDCALL mega_claimkf       ; store is (DX = its selector)
    pop bx                      ; (KERN-MEGA-MEMORY-PLAN MC1)
    jc .no
    xchg ax, dx                 ; (AX = it, as below)
    call dsk_rah_land
    jnc .got
    call MEGA_SEL_CODE:mega_hifreef ; no landing: the store goes back
.no:
    stc
    ret
.got:
    mov byte [dsk_rah_hi], 1
    mov [dsk_rah_runs], bx
    mov [dsk_rah_seg], ax       ; the gate, last: every reader tests it
    call dsk_rah_flush
    and word [dsk_rah_next], 0  ; (CF = 0)
    ret

; dsk_rah_land - claim the landing into [dsk_rah_bnc]: CF = 0 held, CF = 1
; refused. Purgeable at the store's own rank, and page-safe so a fill is one
; transfer (a page-safe claim is pinned, which a shed makes harmless).
; Clobbers nothing else
dsk_rah_land:
    push ax
    push bx
    push cx
    push dx
    mov ax, DSK_BNC_SECS * 32   ; the sectors in PARAGRAPHS, exactly (a KB
    mov cx, ax                  ; door rounds up, SPEC.md 50.2.1) - all of it
    mov bx, MEM_P_RAHB          ; inside one 64KB page
    call mem_claimp_dma_x
    jc .out
    mov [dsk_rah_bnc], dx
.out:
    jmp kretc_dx

; dsk_bnc_want - dsk_xfer's head on kern_mega: a transfer whose buffer is
; ABOVE 1MB has the landing to bounce through, taken back if a shed had it
; (KERN-MEGA-PLAN 14.167). Asked BEFORE [sch_lock] is raised and only when
; it is 0 - the caller's own task, where any claim may be made - and only
; for an LDT selector whose base is past 1MB in protected mode: a selector
; below it (a 1MB machine's claims, a low alias) goes native or straight to
; its driver and wants no landing. Refused, the bounce goes a sector a call
; through dsk_secbuf, as it always could. Every register kept; flags not
dsk_bnc_want:
    push ax
    mov ax, es
    test al, 4                  ; an LDT selector (bit 2 is clear on every
    jz .out                     ; identity selector: 32-paragraph bases)
    cmp word [dsk_rah_bnc], 0
    jne .out                    ; held: the common case, three tests
    cmp byte [mega_on], 0
    je .out                     ; real mode: ES is a segment
    cmp byte [sch_lock], 0
    jne .out                    ; nested (a fill), or a caller holding the lock
    push dx
    call MEGA_SEL_CODE:mega_selbasef ; DX:AX = its base
    cmp dx, 0x0F
    pop dx
    jbe .out
    call dsk_rah_land
.out:
    pop ax
    ret

; dsk_fatw_lowf lived here - mega_enter's drop of the boot's idle FAT
; windows (item 38). It ran before mem_xlatf and freed by PARAGRAPH, which
; mem_find_own no longer matches once mega_on is set, so it zeroed the slot and
; LEAKED the claim; mem_hicaches_f now moves each window above 1MB with its
; sectors instead (KERN-MEGA-PLAN 14.121).

; dsk_rah_dropf - FAR, from the DOS park's claim (mega_dosclaimf): the store
; and its landing given back and NOT re-solved, so a park sized from what the
; pool can hold gets the store's KB too - on a 1MB AT the difference between
; a park and a refusal (KERN-MEGA-DOS-PLAN 10.2). dsk_rah_redo with the
; ceiling held at 0 for the one call: its drop is the whole of what is
; wanted, and the solve it falls into then refuses at the floor. The next
; mount after the return takes the store again. Every register preserved
dsk_rah_dropf:
    push ax
    xor al, al
    xchg al, [dsk_rah_cap]
    call dsk_rah_redo
    mov [dsk_rah_cap], al       ; the ceiling as it was: nothing COMMANDED
    pop ax
    retf

; dsk_rah_redof lived here, mega_enter's re-solve of the read-ahead store:
; the same paragraph free, so it refused and the boot's 32KB stayed low.
; mem_hicaches_f moves the store, chunks and all (KERN-MEGA-PLAN 14.121)
%endif

; -----------------------------------------------------------------------------
; osapi_dsk_cache - COMMAND the read-ahead cache's width (SPEC.md 18.95.8)
; in:  AL = 0                 hold nothing: give the claim back now
;      AL = 1..DSK_RAH_RUNS   hold at most this many chunks (4.5KB each)
;      AL = DSK_RAH_AUTO      no ceiling of mine: the kernel solves it
; out: CF = 0 with AX = the width held NOW, in chunks (0 = none)
;      CF = 1 - AL was neither a legal width nor the sentinel; nothing changed
;
; For a program that is about to take the machine. The cache is an OPTIMISATION
; (SPEC.md 40.1's rule) and it is the most expensive one in the system to lose,
; so nothing sheds it lightly - which is exactly the wrong answer for a caller
; whose next act is to claim every byte of the arena: mem_claim would shed it
; anyway, one 64KB page later, having first failed a claim the machine could
; have satisfied.
;
; **THE CEILING IS WHY THIS IS A SLOT AND NOT A VERB.** A drop alone would be a
; one-way door: the cache is re-taken at a MOUNT, and a DOS session mounts
; nothing, so "give it back" has to be sayable too. And once the door swings
; both ways the width may as well cross it - the caller knows how much RAM it
; needs and the kernel does not, so a session that wants 9KB of cache standing
; and one that wants none are the same call with a different AL.
;
; [dsk_rah_cap] is STICKY, and that is the feature: it survives every mount
; until somebody says otherwise, so the commander can leave and the width
; stays commanded. Putting it back to DSK_RAH_AUTO is the other half of the
; bracket and is the caller's to do.
; -----------------------------------------------------------------------------
osapi_dsk_cache_x:
    cmp al, DSK_RAH_AUTO
    je .legal
    cmp al, DSK_RAH_RUNS
    ja .bad                     ; a width nothing can hold. Refusing is the
                                ; honest answer: silently clamping would report
                                ; success for a ceiling that was never set
.legal:
    cmp al, [dsk_rah_cap]
    je .done                    ; **THE CEILING ALREADY IN FORCE**, so nothing
                                ; happens at all - which is what makes asking
                                ; free (dos_cache_give asks on every paint of a
                                ; page) and what makes an idempotent re-arm
                                ; cost nothing
    mov [dsk_rah_cap], al
    call dsk_rah_redo           ; ...otherwise RE-SOLVE, and the drop is owed
                                ; WHICHEVER WAY THE CAP MOVED. Narrowing needs
                                ; it because a claim cannot shrink in place;
                                ; WIDENING needs it because there is no grow
                                ; path (18.95.5.3) and without one the release
                                ; would hand back the PERMISSION and leave the
                                ; narrow cache standing for the rest of the
                                ; session - a machine that ran one DOS program
                                ; on `9K` keeping 9K for ever. What it costs is
                                ; the cache's CONTENTS, which is the right
                                ; price: the caller that commanded it down is
                                ; the one whose program has just been all over
                                ; the disk.
                                ;
                                ; A REFUSED DROP (a fill in flight) leaves the
                                ; old width standing, the solve it falls into
                                ; returns at its own guard, and AX below
                                ; reports what is really there rather than what
                                ; was asked for
.done:
    mov ax, [dsk_rah_runs]
    cmp word [dsk_rah_seg], 0
    jne .say
    xor ax, ax                  ; A SHED LEAVES THE WIDTH STALE (mem_pg_forget
.say:                           ; zeroes the naming word and nothing else), so
    retf                        ; the seg is what says whether there is a cache
                                ; and the width is only meaningful under it.
                                ; CF = 0 out of the compare and out of the xor
.bad:
    stc
    retf

; -----------------------------------------------------------------------------
; dsk_dirw_get - the next directory sector's CONTENTS (SPEC.md 19.2)
;
; out: CF=0 - AX = the sector's LBA, and dsk_secbuf holds its 512 bytes
;      CF=1, ZF=1, AX = 0 - the directory ends here (dsk_dirw_next's own CF)
;      CF=1, ZF=0, AX != 0 - a read failed; [dsk_ioerr] is int 13h's status
; clobbers: AX (the output), flags
;
; ZF IS PART OF THE ANSWER, so a caller that tells the two failures apart
; writes `jnc` / `jz end` and no `or ax, ax` between them - five walks did,
; at two bytes each.
;
; Every directory walk in the kernel used to be dsk_dirw_next followed by a
; one-sector disk_read into dsk_secbuf, spelled out at seven call sites. This
; is that pair, once - and it is ALL it is: §19.2.3's private window lived
; here and has moved under disk_read (§18.95), where the same mechanism also
; covers file data, the FAT window's loads and the icon harvest. What is left
; is the deduplication, which was worth having on its own.
; -----------------------------------------------------------------------------
dsk_dirw_get_x:
    push bx
    push cx
    push dx
    push es
    call dsk_dirw_next_x
    jc .end
    push ax
    push ss                     ; the buffer is in .lowbss, reached through ES
    pop es                      ; - and SS names LOW_SEG (SPEC.md 2.1)
%ifdef OS88_BIGVOL
    call dsk_c2arm_x            ; the walker's high word (SPEC.md 18.7.5)
%endif
    call dsk_rd1_x
    pop ax
    jnc .out
    or al, 1                    ; a read failed: AX != 0 and ZF = 0
    SKIPF2                      ; test ax, imm16 over the xor: AL's bit 0 is
.end:                           ; set, so ZF stays 0, and the stc below sets CF
    xor ax, ax                  ; the chain ended: AX = 0 and ZF = 1 (pass 15)
.stc:
    stc                         ; (and no pop below writes a flag)
.out:
    jmp dsk_next_clus_x.out     ; the same four pops (size pass 10, -2)


%ifdef DSK_DSCAN
; -----------------------------------------------------------------------------
; dsk_dscan - the directory walk dsk_find and the copy engine's fcp_scan share
; in:  AX = the folder (its first cluster, or on a redirected volume its
;      handle); CX = where to START, a RAW slot (sector * 16 + slot) on a FAT
;      volume and a dense row on a redirected one; BP = live entries to step
;      over before the one wanted; DL = 1 if hidden and system entries count,
;      0 if not (nothing else: the test is `test dl, dl`)
; out: CF=0 with dsk_ent staged (SPEC.md 19.1), CX = where the NEXT call
;      should start, and on a FAT volume SS:SI -> the raw 32-byte entry;
;      CF=1 with AX = FERR_NOENT at the end of the directory or FERR_IO on
;      a read (or driver) failure
; clobbers: AX, BX, CX, DX, SI, BP, flags; DI and ES are kept - both callers
;      bank the rest, and DI and ES are what each needs back (a frame, a buffer)
;
; ONE walk where there were two. fcp_scan resumed from a raw slot, skipping
; whole sectors with dsk_dirw_next (an LBA computation, no read) and reading
; one; dsk_find started at slot 0 and counted live entries. Both are this
; routine with different arguments - (slot, 0) and (0, ordinal) - so each
; keeps its own I/O shape exactly: fcp_scan still reads ONE sector a call,
; dsk_find still walks from the front, and neither got the other's
; quadratic term. Both re-seek on every call (dsk_find's header says why),
; which is what SPEC.md 19.2.3's directory window is for.
;
; The species filter is disk_mount's (SPEC.md 19): the end mark, deleted
; entries, the dot links, the volume label and long-name fragments (whose
; 0x0F carries the label bit) are never answered; hidden and system only
; with DL = 1. fcp_scan asks with DL = 0, which is the listing's rule - what
; the window shows is what gets copied.
;
; A REDIRECTED volume has no sectors and no raw entries, so it is one
; FSV_ENUM for row CX + BP (SPEC.md 62.9.7); its ordinal is dense, and both
; callers treat CX as opaque. The driver owns every register the FSV ABI does
; not reserve, which is why DI and ES are banked here and not by the callers.
; -----------------------------------------------------------------------------
dsk_dscan:
    push di
    push es
    push ss                     ; ES = LOW_SEG for the raw sector (SPEC.md
    pop es                      ; 2.1) and for dsk_synth
    mov di, cx                  ; DI = the slot being looked at
%ifdef OS88_REDIR
    cmp byte [dsk_vkind], DVK_FILE
    je .fsenum
%endif
    call dsk_dirw_start_x
    mov bx, cx                  ; BX = whole sectors to skip - the dirw trio
    mov cl, 4                   ; keeps BX and DX, and DL is the flag
    shr bx, cl
.skipsec:
    dec bx                      ; (at most 4,095, so the sign is the end)
    js .readsec
    call dsk_dirw_next_x        ; skipping a whole sector reads nothing
    jc .end
    jmp short .skipsec
.readsec:
    call dsk_dirw_get_x         ; dsk_secbuf = the sector holding slot DI
    jnc .secok
.rderr:                         ; ZF = 1: the chain ended (FSV_ENUM's "none"
    mov ax, FERR_IO             ; joins here too); ZF = 0: a read failed.
    jnz .stc                    ; (`mov` writes no flag)
.end:
    mov ax, FERR_NOENT          ; dsk_find's own answer, so it passes it on
.stc:
    stc
.out:
    pop es
    pop di
    ret

%ifdef OS88_REDIR
.fsenum:
    add cx, bp                  ; the row: start + live entries to step over
    push cx
    mov bp, FSV_ENUM
    mov dx, ds                  ; DX:BX and not ES:BX (SPEC.md 51.8), and DS
    mov bx, dsk_ent             ; because dsk_ent is `.bss`
    call drv_fs_call            ; AX = 0 with CF is "no FSV_ENUM" - the same
    pop cx                      ; word an empty folder gives, so it is the end
    inc cx                      ; and never an error (62.9.7)
    jnc .out                    ; (`inc` keeps CF: CF = 0 is the answer)
    or ax, ax
    jmp short .rderr            ; ZF = 1 the end, ZF = 0 FERR_IO
%endif
.secok:
    mov si, di
    and si, 15
    mov cl, 5
    shl si, cl                  ; slot * 32
    add si, dsk_secbuf
.entry:
    mov al, [es:si]
    test al, al
    jz .end                     ; 0x00: the end of the directory, per spec
    inc di                      ; consumed, whatever it turns out to be
    cmp al, 0xE5
    je .next                    ; deleted
    cmp al, '.'
    je .next                    ; the on-disk dot links (SPEC.md 19)
    cmp al, 0x20
    je .next
    mov ah, [es:si+DSK_R_ATTR]
    test ah, 0x08               ; the volume label, and a long-name fragment
    jnz .next
    test ah, 0x06
    jz .live                    ; neither hidden nor system: always live
    test dl, dl                 ; ...and the rest only when DL says so (0 or
    jz .next                    ; 1 from every caller: `test` is a byte and
.live:                          ; a clock under `cmp dl, 1`)
    or bp, bp
    jz .take
    dec bp                      ; still stepping over
.next:
    add si, DSK_DE_SIZE
    test di, 15
    jnz .entry
    jmp short .readsec          ; the sector is spent; the cursor is already
                                ; on the next one
.take:
    call dsk_synth_x            ; ES:SI = the raw entry -> dsk_ent
    mov cx, di                  ; the slot after it
    clc
    jmp short .out
%endif

; -----------------------------------------------------------------------------
; dsk_find - one entry of the CURRENT directory, by ordinal (SPEC.md 19.7.1)
; in:  CX = the ordinal to fetch, 0 to start; ES:DI = a DSK_FIND_SZ buffer;
;      AL = 1 if the caller may see hidden and system entries
; out: CF=0 and the buffer filled, CX = the ordinal to ask for next;
;      CF=1 and AX = FERR_NOENT at the end of the directory, or FERR_* on a
;      read that failed (CX is the next ordinal on that path too - nothing
;      reads it there, and it costs nothing to answer)
; clobbers: AX, CX (the outputs), flags. ES:DI comes back UNCHANGED, which is
;      what makes SPEC.md 19.7.1's loop - set the buffer once, iterate on CX -
;      correct rather than a walk through the caller's segment
;
; **STATELESS BETWEEN CALLS, AND THAT IS THE WHOLE DESIGN.** The obvious
; shape is find-first / find-next over dsk_dirw_start's cursor, and it would
; be wrong here: that cursor is three module words shared with fcp_scan and
; the file manager, and EVERY file operation walks directories through
; dskw_find. The caller this exists for is an installer, whose loop is
; find -> read -> write -> find, so a cursor living in the kernel would be
; destroyed by the very operations the walk is feeding. Re-seeking from the
; ordinal costs a directory re-read per entry and cannot be corrupted by
; anything the caller does between calls.
;
; A directory here is at most a few hundred entries and each seek reads whole
; sectors without decoding them, so the quadratic term is a few extra sector
; reads over a whole listing - against a copy that is spending ~24 ms per 512
; bytes moving file data (PERFORMANCE.md Part 2, Set 24).
;
; The species filter is disk_mount's (SPEC.md 19), one rule at a time: the end
; of the directory, deleted entries, the on-disk dot links, long-name
; fragments and the volume label are never reported. Hidden and system are
; reported only to a DRIVER (AL = 1, set by the API cell's fence, SPEC.md
; 19.6.1) - the same boundary that governs writing one, so a package can
; neither see a system file here nor create one there.
; -----------------------------------------------------------------------------
dsk_find_x:
    push bx
    push dx
    push si
    push bp
    push di                     ; DI is the caller's BUFFER and not a cursor.
                                ; The .name loop below walks it 14 bytes
                                ; forward, and SPEC.md 19.7.1's published loop
                                ; sets ES:DI once and iterates on CX - so a
                                ; returned DI+14 makes the write cursor march
                                ; through the package's own segment. Every
                                ; in-tree caller reloads DI and so is unharmed;
                                ; this slot's contract freezes at merge, and no
                                ; caller can depend on RECEIVING DI+14
    mov dl, al                  ; DL = may this caller see hidden and system
                                ; entries (SPEC.md 19.6.1's fence) - DX is
                                ; banked and nothing in the sector walk
                                ; touches it, so the flag needs no .bss byte
    mov bp, cx                  ; BP counts the ordinals still to skip...
    inc cx                      ; ...and the NEXT ordinal, the answer, is
    push cx                     ; banked on the stack for .out to pop - it
                                ; was a .bss word stored here and reloaded at
                                ; the success tail (and a failure now answers
                                ; it too, where CX was whatever the walk left)
%ifdef DSK_DSCAN
    xor cx, cx                  ; from the front, stepping over BP live
    or ah, ah                   ; entries (the walk is dsk_dscan's, shared
    jz .ord                     ; with fcp_scan) - unless AH = 1, FILE_FIND_SEQ
    xchg cx, bp                 ; (SPEC.md 19.7.1.1): CX is then a TOKEN, the
    pop bx                      ; slot to resume at, BP = 0 entries to step
    push bp                     ; over, and the banked answer 0 - which no
.ord:                           ; ordinal's successor is - until the walk
    CLU_LD dsk_cwd              ; says where the next call starts
    call dsk_dscan              ; FERR_NOENT or FERR_IO
    jc .fail
    pop bx                      ; the token walk answers dsk_dscan's own CX,
    or bx, bx                   ; the slot after this entry: linear, where
    jnz .ordn                   ; the ordinal walk is N(N+1)/2 visits. BX is
    mov bx, cx                  ; nobody's from here (kernel size pass 20: a
.ordn:                          ; pop and a push where the frame was addressed
    push bx                     ; through SP, -6)
%ifdef OS88_REDIR
    cmp byte [dsk_vkind], DVK_FILE
    je .stage                   ; FSV_ENUM's answer: no raw entry behind it
%endif
%else
    CLU_LD dsk_cwd
%ifdef OS88_REDIR
    cmp byte [dsk_vkind], DVK_FILE
    je .fsenum                  ; A REDIRECTED VOLUME (SPEC.md 62.9.17): no
                                ; sectors to walk, so the driver is asked for
                                ; the Nth entry instead
%endif
    call dsk_dirw_start_x
.sector:
    call dsk_dirw_get_x           ; dsk_secbuf = the next directory sector, and
    jnc .secok                  ; ES:DI stays the CALLER's buffer throughout
.jzsel:                         ; ZF picks: the end, or an I/O error - and
    jz .jend                    ; .fsenum's refusal comes back to ask it too
    jmp .ioerr
.jend:                          ; a relay, .jfail1's device one routine along:
    jmp .end                    ; nothing falls into it, and .end is out of
                                ; short range from both of the jumps that
                                ; would otherwise pay five bytes each
.secok:
    mov si, dsk_secbuf
    mov cx, 16                  ; entries to a 512-byte sector
.entry:
    mov al, [ss:si]             ; SS is LOW_SEG (SPEC.md 2.1) and dsk_secbuf
    mov ah, [ss:si+DSK_R_ATTR]  ; is `.lowbss`, so the two reads reach it
                                ; without disturbing ES:DI, which is the
                                ; CALLER's buffer and the reason the pair used
                                ; to be bracketed in a push/pop dance
    test al, al
    jz .jend                    ; 0x00: the end of the directory, per spec
    cmp al, 0xE5
    je .skip                    ; deleted
    cmp al, '.'
    je .skip                    ; the on-disk dot links (SPEC.md 19)
    cmp al, 0x20
    je .skip
    test ah, 0x08               ; the volume label - and a long-name
    jnz .skip                   ; fragment, whose attribute 0x0F carries the
                                ; label bit, so it needs no test of its own
    test ah, 0x06
    jz .live                    ; neither hidden nor system: everybody sees it
    test dl, dl                 ; ...and only a driver sees the rest (DL is
    jz .skip                    ; the fence's 0 or 1, every caller's)
.live:
    or bp, bp
    jz .take
    dec bp                      ; still seeking: this one is somebody else's
.skip:
    add si, DSK_DE_SIZE         ; the ON-DISK stride, 32 by FAT12. The staged
    loop .entry                 ; listing's is DSK_DE_STRIDE and is narrower
    jmp short .sector

%ifdef OS88_REDIR
.fsenum:
    ; --- A REDIRECTED VOLUME: ONE FSV_ENUM, BY ORDINAL (SPEC.md 62.9.17) ----
    ; fcp_scan's arm, one cell along and for the same reason: there are no
    ; directory sectors here, no raw 32 bytes to filter and no dsk_synth to
    ; run, so the driver is asked for the Nth entry of this folder and answers
    ; with the same SPEC.md 19.1 staged entry dsk_synth would have built. That
    ; is why this joins the sector arm at .stage rather than repeating its
    ; tail: one copy of "what does the caller's buffer take from an entry".
    ;
    ; THE SPECIES FILTER ABOVE IS THE SECTOR ARM'S AND DOES NOT APPLY: deleted
    ; entries, the dot links, long-name fragments and the volume label are
    ; things a FAT directory holds and a driver's row array does not. Hidden
    ; and system are the exception, and their fence is api_file_find's, above
    ; BOTH arms - so a package still cannot find a system file on either.
    mov cx, bp                  ; the ordinal (BP is this routine's own copy)
    mov bp, FSV_ENUM
    mov dx, ds                  ; DX:BX and not ES:BX (SPEC.md 51.8), and DS
    mov bx, dsk_ent             ; because dsk_ent is `.bss`
    push es                     ; **ES:DI IS THE CALLER'S BUFFER AND A DRIVER
    push di                     ; OWNS EVERY REGISTER THE FSV ABI DOES NOT
    call drv_fs_call            ; RESERVE** (SPEC.md 62.9). RAMDISK.DRV happens
    pop di                      ; to preserve both and the cable's need not;
    pop es                      ; `pop` leaves the flags, so the answer below
    jnc .stage                  ; is still drv_fs_call's
    or ax, ax                   ; AX = 0 is "the driver publishes no FSV_ENUM"
    jmp short .jzsel            ; and is drv_fs_call's answer for an absent
                                ; verb rather than the driver's - the same word
                                ; an empty folder gives (62.9.7), so it becomes
                                ; the end of the directory and never an error;
                                ; anything else is the driver's own FERR_*,
                                ; passed through. The sector arm's own
                                ; end-or-error pair asks the same ZF, so this
                                ; joins it (2 bytes where two relays were 8)
%endif                          ; OS88_REDIR

%endif
.take:
    ; dsk_synth stages the display name, the type and the cluster into the
    ; kernel's own dsk_ent (SPEC.md 19) - the dsk_get_dir idiom, so the copy
    ; out to the caller is a plain move with no raw-field decoding here.
%ifdef DSK_DSCAN
    ; dsk_dscan staged it already and left SS:SI on the raw entry - SS is
    ; LOW_SEG (SPEC.md 2.1), so the raw reads below take an SS override and
    ; ES, the CALLER's buffer, is never moved off it (kernel size pass 14:
    ; the ES bank round them and a BX copy of SI were 6 bytes)
%define DSKF_RAW ss:si
%else
    push es
    push ss                     ; ES = LOW_SEG, which SS always is (SPEC.md
    pop es                      ; 2.1): two bytes where the immediate was five
    call dsk_synth_x              ; ES:SI = the raw entry -> dsk_ent, and it
                                ; banks DI itself
    mov bx, si                  ; ...and the raw entry again
%define DSKF_RAW es:bx
%endif
    mov al, [DSKF_RAW+DSK_R_CZM]   ; whether it is COMPRESSED, which is the +22
%ifdef OS88_FAT32
    call dsk_is32               ; FAT32: the hint is never written there and
    jne .czok                   ; never trusted, @20 being FstClusHI (SPEC.md
    mov al, 0                   ; 19.12.6): a mark that fails the test below
.czok:
%endif
    sub al, DSK_CZ_MARK         ; word: the mark LESS its format (20.14.2.4),
    cmp al, LZ_LZB              ; so 0xA4 and 0xA5 both pass and nothing else.
                                ; Asked FIRST, so the flags ride the four
                                ; moves below and AX needs no bank around it
                                ; (size pass 10, -2)
    mov ax, [DSKF_RAW+DSK_R_SIZE]      ; the 32-bit size, which dsk_ent CLAMPS
    mov dx, [DSKF_RAW+DSK_R_SIZE+2]    ; to a word and a copy cannot work from
    mov cl, [DSKF_RAW+DSK_R_ATTR]      ; ...and the attribute, for the caller
    mov ch, 0                   ; (`mov` writes no flag)
    ja .plain                   ; the SIZE this cell answers: an application
    mov ch, 1                   ; sizes its claim off +18 and must be told
    cmp byte [dsk_fdraw], 0     ; what the file becomes, not what it occupies
    jne .plain                  ; (SPEC.md 20.14.3) - unless the caller asked
                                ; through api_file_find_raw, which is a COPIER
                                ; and wants the length of what it is about to
                                ; move. The FLAG is set either way: bit 0 of
                                ; +22 is a fact about the file, not about which
                                ; of its two sizes was reported
    mov ax, [DSKF_RAW+DSK_R_CZL]   ; The hint is read from a
    mov dl, [DSKF_RAW+DSK_R_CZH]   ; sector this walk is holding anyway, so a
    mov dh, 0                   ; listing costs exactly what it cost before
%undef DSKF_RAW
.plain:
%ifndef DSK_DSCAN
    pop es
%endif
%ifdef OS88_REDIR               ; (.stage's two ways in, the FSV_ENUM arm and
    jmp short .staged           ; DSK_DSCAN's redirected test, are both
.stage:                         ; OS88_REDIR's: kern_small has neither, so
                                ; this falls into .staged - kernel size pass
                                ; 20, -13)
    ; ...AND FSV_ENUM's ANSWER ARRIVES HERE (SPEC.md 62.9.17), with dsk_ent
    ; already staged by the driver. There is no raw entry behind it, so the
    ; two fields the sector arm reads out of one come from the staged form
    ; instead: the size is dsk_ent's own dword, and the attribute is +24,
    ; the first of the eight bytes SPEC.md 19.1 declares zero (62.9.17.1).
    ; Every driver stages a zeroed 32 bytes, so one with no species bits
    ; answers 0 as before - and one that has them (HTTPFS.DRV, whose index
    ; carries the disk's own) lets the installer see that KERNEL.SYS is a
    ; SYSTEM file, which it copies through the _SYS verbs (52.10.12)
    mov ax, [dsk_ent+20]
    mov dx, [dsk_ent+22]
    mov cl, [dsk_ent+24]
    mov ch, 0                   ; +22, the flags: none on a redirected entry.
                                ; CH was the walk's - dsk_dscan's next row, or
                                ; the driver's - so from row 255 a listing
                                ; read OSAPI_FIND_CZ and from 511 _FAR
                                ; (kernel size pass 21: a defect, +2)
%endif
.staged:
    push cx                     ; (AX and DX ride through: nothing below
    mov si, dsk_ent             ; writes them until the size is stored)
    mov cx, 13                  ; the name, 13 bytes with its NUL: DS:SI ->
    cld                         ; ES:DI, which is exactly what a string move
    rep movsb                   ; is (and faster than the byte loop it was)
    pop cx
    ; **THE REST OF THE RECORD IS SEQUENTIAL, so it is STORED in order**
    ; (kernel size pass 21, -20): +13 the attribute, +14 the type word (1
    ; file, 2 dir, 3 parent) and +16 the first cluster straight out of
    ; dsk_ent, +18 the size's 32 bits, +22 the flags word. DI walks to +24 and
    ; .out's `pop di` hands the caller its buffer back - it was addressed as
    ; [es:di+n] off a frozen DI, with AX and DX banked round the two loads.
    xchg ax, cx                 ; AL = the attribute, AH = the flags; CX =
    stosb                       ; the size's low word  (+13)
    mov si, dsk_ent+16
    movsw                       ; +14 the type word
    movsw                       ; +16 the first cluster
    xchg ax, cx
    stosw                       ; +18 the size, all 32 bits of it...
    xchg ax, dx
    stosw                       ; ...+20
    mov al, ch                  ; +22 the flags word, CH zero-extended
    mov ah, 0
    stosw
%ifdef OS88_FAT32
    call dsk_is32               ; ...and the first cluster is one a word cannot
    jne .near                   ; always name: past 0FFFFh it reads 0FFFFh, a
    cmp word [dsk_ent+14], 0    ; folder every GOTO refuses, and the flags say
    jne .far                    ; FAR (SPEC.md 19.12.8) - OSAPI_FILE_PLACE's
    cmp word [dsk_ent+18], 0xFFFF   ; FPL_STAT names it whole. Cluster 0FFFFh
    jne .near                   ; itself is FAR too: the word cannot name it
.far:                           ; either
    mov word [es:di-8], 0xFFFF  ; +16
    or byte [es:di-2], 2        ; OSAPI_FIND_FAR, +22 bit 1
.near:
%endif
    clc                         ; (CX, the ordinal to ask for next, is .out's)
%ifndef DSK_DSCAN
    jmp short .out
.ioerr:
    mov al, FERR_IO
    SKIPF2                      ; over .end's `mov al` (pass 17, -2 on
.end:                           ; kern_small)
    mov al, FERR_NOENT
    cbw                         ; AH = 0: both are under 80h
.fail:
    stc
%else                           ; DSK_DSCAN: dsk_dscan answers the FERR_*
.fail:                          ; itself and its `jc` is the one way here, CF
%endif                          ; already 1 - so success falls in as well
.out:                           ; (kernel size pass 20, -6)
    pop cx                      ; the next ordinal, banked at entry
    pop di
    pop bp
%ifndef KERN_SMALL
    jmp dsk_path_x.psi          ; ...and dsk_path_x's `pop si / dx / bx /
%else                           ; retf` is this one's, a far return both
    pop si                      ; (kernel size pass 21, -1; kern_small has no
    pop dx                      ; dsk_path_x)
    pop bx
    retf
%endif

; -----------------------------------------------------------------------------
; dsk_chdir - make a directory the current one and re-list the volume
; in:  AX = the directory's first cluster (0 = the root),
;      DL = drive (0 = A:, 1 = B:)
; out: CF=0 listed; CF=1 = the mount failed (the volume is back at the root
;      and [dsk_mntok] is closed, exactly as after any failed mount)
; clobbers: nothing else (flags)
;
; Navigation is a REMOUNT (SPEC.md 19.2), which is the same choice
; SPEC.md 18.4 already made for metadata writes: rather than a second way
; to fill disk_dir/disk_icons, entering a folder re-runs the one validated
; pipeline - BPB re-checked, FAT re-snapshotted, listing and icon harvest
; rebuilt - with [dsk_keepcwd] the single instruction's worth of difference.
; It costs a floppy's worth of sectors per navigation and buys the property
; that disk_dir is ALWAYS exactly a mount snapshot, with no third staleness
; rule anywhere in the kernel.
;
; DL is an INPUT rather than a read of [disk_drive] so a caller can name the
; drive it means. Every caller today passes [disk_drive] and the two forms
; are identical - but the day a file-manager window carries its own drive,
; the version that read the global would let a background window navigate
; the OTHER drive's directory, and that is a bug you find by data loss.
; -----------------------------------------------------------------------------
dsk_chdir_x:
    CLU_ST dsk_cwd              ; AX:[dsk_ch] (SPEC.md 19.12.3)
    mov byte [dsk_keepcwd], 1
    call disk_mount_x
    mov byte [dsk_keepcwd], 0
    ret

; -----------------------------------------------------------------------------
; dsk_chdir_q - dsk_chdir without rebuilding the listing (SPEC.md 18.9)
; in:  DL = the volume index, AX = the directory's first cluster
; out: CF as dsk_chdir; [dsk_lstale] = 1
; clobbers: flags
;
; For a caller that is going to READ OR WRITE A FILE here, not show one. It
; leaves the listing empty and stale ([dsk_lstale] = 1); dsk_relist, which
; paid that debt, is gone, and a loud mount is what clears the flag now.
; -----------------------------------------------------------------------------
dsk_chdir_q_x:
    cmp byte [dsk_mntok], 0     ; already standing here, on media that cannot
    je .go                      ; have changed under us? (SPEC.md 18.9.1) -
    cmp dl, [disk_drive]        ; dsk_here_ok, written at its one call (pass
    jne .go                     ; 17, -3): the last mount worked, it is this
    cmp ax, [dsk_cwd]           ; volume and this directory...
    jne .go
%ifdef OS88_FAT32
    push ax                     ; ...all of it: a FAT32 folder's high word
    mov ax, [dsk_ch]            ; (a FAT12/16 one's is 0 on both sides, the
    cmp ax, [dsk_cwd+2]         ; mount sees to [dsk_cwd]'s)
    pop ax
    jne .go
%endif
    call dsk_media_ok           ; ...and the MEDIA half answers the rest
    jnc .here
.go:
    mov byte [dsk_quiet], 1
    call dsk_chdir_x
    mov byte [dsk_quiet], 0
.here:                          ; CF = 0, the `jnc`'s: nothing read, nothing
    ret                         ; published, no debt added: the listing keeps
                                ; whatever state it
                                ; already had, which is what it describes

; -----------------------------------------------------------------------------
; dsk_mquiet - is this mount QUIET? (SPEC.md 18.9, 22.6.3.1: 2b's gate)
; out: CF = 1 when [dsk_quiet] is raised OR there is no listing to write
;      ([dsk_dseg] = 0); CF = 0 a listing mount. Every register kept.
;
; disk_mount_x asks it three times - the read-ahead's listing cap, 2b, and
; the redirected arm's own copy of 2b - and spelt it out each time: fourteen
; bytes a site, five as a call (kernel size pass 21).
; -----------------------------------------------------------------------------
dsk_mquiet:
    cmp byte [dsk_quiet], 1     ; CF = 1 exactly when it is 0...
    cmc                         ; ...so CF = 1 now when it is raised
    jc .r
    cmp word [dsk_dseg], 1      ; CF = 1 exactly when there is no home
.r:
    ret

; -----------------------------------------------------------------------------
; dsk_here_ok - is a quiet chdir to (DL, AX) a no-op? (SPEC.md 18.9.1)
; in:  DL = volume, AX = the directory cluster
; out: CF=0 = we are already there AND the media cannot have changed, so the
;      mount may be skipped entirely; CF=1 = mount
; clobbers: CF only (every register preserved, including the flags' other bits
;      being irrelevant to the one caller)
;
; The compare alone is NOT the test, and that is the whole of why this is a
; routine rather than three lines inside dsk_chdir_q. "We are already on this
; volume" says nothing about whether it is the same DISK: an app writes a
; file, the user swaps the floppy, the app writes another - both writes are
; "already here" and the second one lands on the new disk with the old FAT.
; What makes it safe is the second half.
;
; A DRIVER volume (SPEC.md 18.7) is not removable, so the question does not
; arise: an ST-225 cannot be swapped between two writes.
;
; A FLOPPY is answered by the BIOS's own MOTOR TIMEOUT, which is a physical
; fact rather than a heuristic. 0040:0040 is the motor-off countdown, ticked
; down by int 08h - which our own ISR chains precisely so this keeps running
; - and the DPT's byte 2 sets it to 0x25 = 37 ticks = 2.03 seconds. So a
; non-zero count means a floppy motor is STILL SPINNING, and nobody opens a
; drive door, swaps a disk and closes it inside two seconds while the spindle
; is turning. That is exactly the batch case: consecutive reads of one
; operation are milliseconds apart and the motor never stops, while two
; operations separated by a human are always a fresh validation.
;
; It fails SAFE in the direction that matters: a BIOS that does not maintain
; the byte reads 0, which means "validate", which is what we do today.
; -----------------------------------------------------------------------------
; (written at dsk_chdir_q_x, its one caller: kernel size pass 17)

; -----------------------------------------------------------------------------
; dsk_media_ok - can the MEDIUM under this mounted volume have changed?
; in:  DL = volume
; out: CF=0 = it cannot have, so a mount may be skipped; CF=1 = it might have
; clobbers: CF only (every register preserved)
;
; SPEC.md 18.9.1's second half, named. It was the tail of dsk_here_ok and is
; split out because the IDENTITY half and the MEDIA half are two questions and
; only one caller wants both: `dsk_goto` (SPEC.md 18.9.1.1) moves between
; folders INSIDE one mounted volume with no I/O, which is what makes
; OSAPI_FILE_PATH's walk cost one mount and then nothing - so it may not ask
; "are we at the same cluster", and it absolutely must ask "is it the same
; disk". It had been asking neither, and a floppy swapped under a running
; package was served the old disk's directory out of SPEC.md 18.95's cache
; until the package was closed and reopened.
; -----------------------------------------------------------------------------
dsk_media_ok:
    push ax
    push bx
    push es
    call dsk_vol_row_dl
    jc .no
%ifdef OS88_IMG
    call dsk_vol_rmv            ; the test below, and A MOUNTED IMAGE asks it
    jnc .yes                    ; of its HOST (SPEC.md 18.101.7): an image on
                                ; a floppy gets that drive's motor test, and
                                ; BL = the unit, 0xFF for an orphan (-> .no)
%else
    cmp byte [bx+DV_KIND], DVK_BIOS
    jne .yes                    ; not removable: nothing to re-validate. Both
                                ; non-BIOS kinds, and a REDIRECTED volume
                                ; (SPEC.md 62.9) is the clearer case of the
                                ; two - there is no BPB behind it to go stale
    mov bl, [bx+DV_UNIT]        ; the int 13h drive, for the motor bit
    test bl, 0x80               ; ...and a FIXED disk reached through the BIOS
    jnz .yes                    ; is not removable either (SPEC.md 52.10.3's
                                ; boot partition). DV_KIND says the TRANSPORT
                                ; and only the UNIT says the medium - they
                                ; were the same question until a hard disk
                                ; became a DVK_BIOS row, and asking the kind
                                ; alone sends an ST-225 to the floppy motor
                                ; test below. It FAILS SAFE (drive 0x80 has no
                                ; bit in 0040:003F, so `cmp bl, 4` refuses and
                                ; it mounts) - the cost is correctness kept
                                ; and the whole optimisation lost on the one
                                ; volume an installed machine uses most
    xor bh, bh                  ; BL was the row pointer's low half a moment
                                ; ago, so the index needs its top clearing.
                                ; THIS ARM'S ALONE: dsk_vol_rmv answers CF = 1
                                ; only for BX = unit:kind below 80h - BH 0 -
                                ; or its orphan's 0FFFFh, which the `cmp bl`
                                ; refuses (kernel size pass 21, -2)
%endif
    cmp bl, 4
    jae .no                     ; only drives 0..3 have a bit in 0040:003F
    mov al, [dsk_mbit+bx]       ; a TABLE, not `shl al, cl`: this preserves
                                ; every register by contract and CX is not
                                ; ours to spend (SPEC.md 18.9.1)
    mov bx, 0x0040
    mov es, bx
    cmp byte [es:0x0040], 0     ; the motor-off countdown: 0 = spun down, so
    je .no                      ; the last two seconds are unaccounted for
    test [es:0x003F], al        ; is THIS drive's motor one of the running
    jnz .yes                    ; ones? (a two-drive machine may be mid-copy)
.no:
    stc
.yes:                           ; EVERY WAY IN ARRIVES WITH CF = 0, which is why
    pop es                      ; there is no `clc`: `cmp [DV_KIND], DVK_BIOS`
    pop bx                      ; is a compare with 0 and cannot borrow, and
    pop ax                      ; both `test`s clear CF. `pop` writes no flags,
    ret                         ; so .no's `stc` survives the shared tail
%if DVK_BIOS != 0
  %error "dsk_media_ok: .yes takes CF=0 from `cmp [DV_KIND], DVK_BIOS` - 0 only"
%endif


%ifndef KD_BUILD                ; kern_dos changes no folder by cluster
; -----------------------------------------------------------------------------
; dsk_goto - make (AL = drive, BX = folder cluster) the current directory
;
; It was dsk_goto, in filecp.inc, because the copy engine was its first
; caller; assoc, the ASSOC.DAT writer, the desk shortcuts, the Sticky Apps
; menu, DISKOPS.DRV, the compressor and OSAPI_FILE_GOTO_Q all called it there
; too, so it moved here beside the dsk_chdir_q it wraps and stopped being
; billed to Cut/Copy/Paste (docs/reports/FILECP-SIZE-2026-10-18.md 5.1).
; out: CF=1 = the move failed (AX = FERR_*)
; clobbers: AX, flags
;
; TWO quiet paths, and between them they are why a copy is not a sequence of
; mounts. Nothing its callers read is the LISTING - dskw_* resolve names by
; walking [dsk_cwd]'s raw directory sectors and so does fcp_scan - while the
; FAT window and every derived geometry belong to the VOLUME, not the folder.
;
; So a move inside one volume is a word. And crossing to the other drive is
; a dsk_chdir_q (SPEC.md 18.9): the BPB, the FAT window and the cwd, and NOT
; the directory scan, the sort or the per-file icon harvest. That last one is
; what made a copy quadratic - every switch back to the destination
; re-harvested an icon for each file already copied, and the harvest was 23%
; of all sectors read.
;
; The debt is [dsk_lstale], and fcp_step settles it with dskw_sync on every
; path that can return to the event loop.
;
; The cluster is range-checked here rather than trusted, because the quiet
; path skips disk_mount's own .cwd_lost validation.
;
; Its three callees are reached with a PLAIN `call` on both builds, not FCPX:
; this body is resident `.cold` on kern_small too, so they are near - FCPX
; there was a far call through a resident `xf_` thunk into its own segment,
; two bytes a site and a four-byte thunk apiece for nothing.
; -----------------------------------------------------------------------------
dsk_goto:
    push dx
    mov dl, al                  ; DL = the volume, for dsk_media_ok and for
                                ; .full's dsk_chdir_q alike: the media test
                                ; keeps every register, so it is loaded once
    cmp byte [dsk_mntok], 0     ; IS ANYTHING MOUNTED? dsk_here_ok asks this
    je .full                    ; first and for the same reason (SPEC.md
                                ; 18.9.1): [disk_drive] is where the machine
                                ; BELIEVES it stands, and dsk_vol_del sets it
                                ; to 0 when the volume under it is unmounted -
                                ; without mounting A:, which is what the
                                ; cleared [dsk_mntok] beside it says. The
                                ; compare below then reads "already on A:" off
                                ; a machine whose BPB, FAT window and geometry
                                ; still describe the dead volume, and this
                                ; answers CF = 0 having done nothing at all.
                                ; Every read after it fails, which on the
                                ; hard-disk installer's path is a copy that
                                ; stops on its first file (SPEC.md 52.10.8.1).
                                ; It came from osapi_file_goto_q, which had it
                                ; and was otherwise this body twice over
    cmp al, [disk_drive]
    jne .full
                                ; **...AND IS IT STILL THE SAME DISK?** (SPEC.md
    call dsk_media_ok           ; 18.9.1.1) The compare above says only that the
    jc .full                    ; VOLUME has not changed, and a floppy is the
                                ; thing that can be swapped under it. Without
                                ; this the quiet arm wrote [dsk_cwd] and
                                ; returned, so no boot sector was read, so
                                ; [dsk_sigcur] never moved - and 18.95's cache
                                ; is keyed on exactly that, so it went on
                                ; serving the OLD disk's directory until the
                                ; package was closed. MEASURED: three DIRs four
                                ; seconds apart cost reads=0 and listed a disk
                                ; that was no longer in the drive.
                                ;
                                ; The MEDIA half alone - dsk_here_ok also asks
                                ; whether the DIRECTORY has moved, and moving
                                ; between folders of one mounted volume with no
                                ; I/O is what this routine is FOR. DX is banked
                                ; at the top
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3
    cmp byte [dsk_vkind], DVK_FILE
    je .fsgo                    ; a REDIRECTED volume: below
%endif
%ifdef OS88_FAT32
    call dsk_is32               ; FAT32: BX:[dsk_ch], 0 the root or a
    jne .g16                    ; cluster in range (SPEC.md 19.12.3)
    push ax
    mov ax, bx
    call dsk_f32_cl0            ; the root, or a cluster in range
    pop ax
    jc .bad
    mov [dsk_cwd], bx
    push word [dsk_ch]
    pop word [dsk_cwd+2]
    jmp short .ok
.g16:
%endif
    cmp bx, 1                   ; 1 is never a cluster; 0 is the root and
    je .bad                     ; always legal, which the unsigned compare
    cmp [dsk_maxclus], bx       ; below lets through as it lets 2 and up -
    jb .bad                     ; one test where `or`/`jz`/`cmp 2`/`jb` were
                                ; three (kernel size pass 14, -4). Asked
                                ; this way round it falls on with CF = 0,
                                ; which every way into .ok has, so .ok
                                ; needs no `clc` (kernel size pass 21, -1)
.quiet:
    mov [dsk_cwd], bx
%ifdef OS88_FAT32
    mov word [dsk_cwd+2], 0     ; a FAT12/16 folder, or a driver's handle
%endif
.ok:
    pop dx
    ret

    ; --- a REDIRECTED volume: TELL THE DRIVER, do not just store the word ---
    ; The quiet path above exists precisely to avoid a mount for a move inside
    ; one volume - and a mount is the only thing that would have called
    ; FSV_CHDIR. A DRVC_FILE driver keeps its own idea of where it is standing
    ; (it has to: FSV_STAT resolves a name in the CURRENT folder), so writing
    ; [dsk_cwd] behind its back leaves the two disagreeing and every name the
    ; copy then asks about is looked up in the folder it came FROM. It
    ; presented as FERR_NOENT for a file that is plainly listed.
    ;
    ; The range checks go with it: that word is an OPAQUE HANDLE (SPEC.md
    ; 62.9.1), `>= 2` rejects the first folder such a driver ever hands out,
    ; and [dsk_maxclus] belongs to the last FAT volume mounted.
%ifdef OS88_REDIR
.fsgo:
    push bp
    mov ax, bx                  ; the handle, or 0 for the root
    mov bp, FSV_CHDIR
    call drv_fs_call
    pop bp
    jnc .quiet                  ; (a refusal falls into .bad)
.bad:
    mov ax, FERR_IO
    jmp short .eout
%endif
.full:
    mov ax, bx                  ; (DL = the volume, from the top)
    call dsk_chdir_q_x
    jnc .ok
.ferr:
%ifdef OS88_REDIR
    mov ax, FERR_NODISK
%else                           ; ...and with nothing falling into .bad, it
    mov al, FERR_NODISK         ; follows .full here: SKIPF2 is `test ax,
    SKIPF2                      ; imm16` over its `mov al`, and `cbw` AH = 0
.bad:                           ; for both (kernel size pass 20, -2)
    mov al, FERR_IO
    cbw
%endif
.eout:
    pop dx
    stc
    ret
%endif

; -----------------------------------------------------------------------------
; dsk_dest - say WHERE the next loud mount writes its listing (SPEC.md 22.6,
;            docs/plans/LISTING-HOME-PLAN.md 13)
; in:  DX = the store's segment, 0 = there is nowhere; BX = entry 0's offset
;      in it (ignored when DX is 0)
; out: nothing (all registers preserved)
;
; A listing has no home of its own: it is written where its CALLER keeps one,
; which for a Disk window is the FS_VSEG claim it already holds and for the
; Standard File dialog is one claimed for as long as the dialog is up. A
; caller with nowhere for a listing passes DX = 0 and gets a QUIET mount -
; the volume, the geometry, the FAT window and the current directory, and no
; scan, sort or icon harvest.
;
; **[dsk_ioff] IS DERIVED HERE AND NOWHERE ELSE**, so a store has ONE shape:
; DSK_NENT entries of DSK_DE_STRIDE, then one reference byte each. Passing it
; would let two callers disagree about a layout `fmv_iofs` and the harvest
; both have to read the same way.
; -----------------------------------------------------------------------------
; dsk_dest_b0: the same, with the `xor bx, bx` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
%ifdef DSK_BIGDIR
; ON THIS BUILD THE SHAPE IS THE CALLER'S TOO (SPEC.md 22.6.4): a store is as
; big as the folder it was sized for, so AX = how many entries it holds -
; [dsk_nmax], the scan's cap - and the reference index starts on the first
; 128-byte boundary at or past the entries, wherever that falls. The boundary
; is what FS_IOFH's one byte can carry (in 128-byte units, so 32KB of claim);
; the bitmap ahead of entry 0 keeps an empty listing's index off offset 0,
; which FS_IOFH spends on "none".
; dsk_ioffx is the second half alone: the scan calls it with its own count
; once the entries are in, so the index follows THEM rather than the room.
; [dsk_nover] starts again at every aim, because every loud mount is aimed.
; in:  DX = the store's segment (0 = none), BX = entry 0's offset in it,
;      AX = the entries it can hold (or holds, for an existing listing)
; dsk_dest_0 - the same with DX = 0: NOWHERE, the retire every fmv_* aim
; ends in, which its three sites spelt `xor dx, dx` at the call (kernel size
; pass 18). DX is 0 on the way out too, as it was
dsk_dest_0:
    xor dx, dx
dsk_dest_x:
    mov [dsk_dseg], dx
    mov [dsk_doff], bx
    and word [dsk_nover], 0
dsk_ioffx:
    push ax
    push dx
    mov [dsk_nmax], ax
    mov dx, DSK_DE_STRIDE
    mul dx                      ; DX:AX, DX 0: the count is <= DSK_NENT
    add ax, [dsk_doff]
    add ax, 127                 ; the 128-byte boundary at or past the
    and al, 80h                 ; entries (flags are nobody's here)
    mov [dsk_ioff], ax
    pop dx
    pop ax
    ret
%else
dsk_dest_0:                     ; (dsk_dest_0: DX = 0, as above - a jump here,
    xor dx, dx                  ; because dsk_dest_b0 is the fall-through)
    jmp short dsk_dest_x
dsk_dest_b0:
    xor bx, bx
dsk_dest_x:
    push ax
    push dx
    mov [dsk_dseg], dx
    mov [dsk_doff], bx
    mov ax, [dsk_nmax]          ; the index sits just past the entries
    mov dx, DSK_DE_STRIDE
    mul dx                      ; DX:AX, and DX comes back 0: nmax caps at
    add ax, bx                  ; DSK_NENT and the product is 1,536
    mov [dsk_ioff], ax
    pop dx
    pop ax
    ret
%endif

; -----------------------------------------------------------------------------
; dsk_relist lived here: a loud mount is what clears [dsk_lstale] now
; -----------------------------------------------------------------------------

; -----------------------------------------------------------------------------
; dsk_path - the calling directory's path from the volume root (SPEC.md 19.2.4)
; in:  ES:DI = the caller's buffer, CX = its size in bytes (>= 2)
; out: CF=0, a NUL-terminated `\DIR\DIR` written there, CX = its length not
;      counting the NUL, DI unchanged. The root answers `\` and CX=1.
;      CF=1 and AX = FERR_*: FERR_BIG (the buffer cannot hold it - which is
;      also what a CYCLIC '..' chain turns into, see below), FERR_NAME (a
;      '..' link is missing, wild, or would not read), FERR_NOENT (a parent
;      does not name its own child, which is a cross-linked disk).
; clobbers: AX, CX (the outputs), BP, flags.
;
; **WHY THIS IS KERNEL CODE** (docs/plans/PATH-WAVE-PLAN.md). SPEC.md 19.2 says
; going up needs no path stack *because the disk records the parent* - true of
; this file and of nothing outside it, because dsk_find drops the on-disk dot
; links outright (`cmp al, '.'` / `je .skip`) so no package can see '..'.
; Three have each built a descent stack for want of this one answer:
; apps/ftpd's 16-level FD_CDMAX, DOS's self-maintained AH=47h string,
; and apps/tank's walk to SYSTEM\APPDATA.
;
; **AND THE READ COUNT IS THE POINT.** A package-side walk would name each
; level with OSAPI_FILE_FIND, which is ordinal-based and restarts the
; directory walk on every call - K far calls for a parent of K entries, each
; re-walking from entry 0. This walks with dsk_dirw_start/dsk_dirw_get, which
; take a CLUSTER and stand nowhere - so there is no chdir and no mount at any
; level, each directory is read ONCE, and the sectors it does read come
; through 19.2.3's cached window (SPEC.md 19.2.4.1 has the measurement, and
; the argument that did not survive it).
;
; **IT IS THREE ROUTINES THIS FILE ALREADY HAD, IN A LOOP**: dsk_up (the
; '..' read dsk_dotdot is, against an argument), dsk_byclus (the by-cluster
; search dskw_rmtree re-finds an emptied folder with) and dsk_synth_name (the
; listing's own formatter). The slot shipped with a private copy of each -
; 189 bytes of second walkers - which is the classic finding (CLAUDE.md,
; docs/INDEX.md's first rule).
;
; It builds BACKWARDS into the tail of the caller's buffer and shuffles the
; result down at the end, because the walk discovers names deepest-first and a
; path reads root-first. Banking the cluster chain and walking down it instead
; would cost a second read of every directory and a resident array.
;
; REGISTERS, NOT MEMORY. BX is the NUL's home, AX and DX are the parent and
; the child, the name stages in dsk_ent, and the buffer's BASE is the DI
; pushed at entry, read through BP = SP - reloaded right before the read,
; because dsk_dirw_get does not preserve BP. (Held in BP across a level, the
; base once went to garbage and the shuffle wrote the path into the middle
; of the CALLER's image, which presented as a window title that read as
; machine code.) The walk used to own five words of .bss for these.
;
; NO DEPTH COUNTER. A '..' that points at a descendant walks in a circle, and
; a DSK_PATH_MAX of 32 levels used to be the bound. The buffer is the bound:
; every level prepends at least `\X`, so a cycle refuses with FERR_BIG within
; size/2 levels, each of them a sector the window already holds - and the
; answer is the same refusal an honest chain that deep would have got.
;
; SEGMENTS: ES is the CALLER's throughout and is never reloaded - dsk_secbuf
; is `.lowbss` and reached through SS (SPEC.md 2.1), the staged name is the
; kernel's own and reached through DS, and the one copy that crosses is a
; plain `rep movsb`, DS:SI -> ES:DI. The shuffle's two ends are BOTH the
; caller's, so it points DS at ES for the one instruction rather than
; overriding movsb's source - see the shuffle for why that is not a style
; choice on this CPU.
; -----------------------------------------------------------------------------
%ifndef KERN_SMALL              ; NO CALLER ON THE SMALL DISKS (SPEC.md 24.5):
                                ; DOS is the slot's consumer and
                                ; DOS.O88 ships on kern_big's system disk
                                ; alone, so kern_small carries the cell and
                                ; no body - gfx_spans' precedent
dsk_path_x:
    push bx
    push dx
    push si
    push di                     ; the base: DI's way back, and [bp] below
    cld
    cmp cx, 2
    jb .toobig                  ; cannot hold even `\` and its NUL
    mov bx, di
    add bx, cx
    dec bx                      ; BX = the NUL's home, and the result's end
    mov di, bx
    mov byte [es:di], 0
    CLU_LD dsk_cwd
.level:
    CLU_TAXC or
    jz .done                    ; 0 is the root: the walk is over
    mov dx, ax                  ; DX = the child being named...
%ifdef OS88_FAT32
    push word [dsk_ch]          ; ...whole: DX:[dsk_vh] (dsk_byclus_x)
    pop word [dsk_vh]
%endif
    call dsk_up_x               ; ...AX = its parent, without standing there
    jc .corrupt
    call dsk_byclus_x           ; dsk_ent = the child's name, CX = its length
    jc .noname
    mov si, di                  ; room for the name and its separator?
    sub si, cx
    dec si                      ; SI = where the separator would go...
    mov bp, sp
    cmp si, [bp]                ; ...against the base (the DI pushed at entry)
    jb .toobig                  ; REFUSED, never truncated (SPEC.md 47)
    mov byte [es:si], '\'
    lea di, [si+1]
    push si
    mov si, dsk_ent
    rep movsb                   ; DS:SI is ours, ES:DI is the caller's
    pop di                      ; DI = the separator: the next level goes in
    jmp short .level            ; front of it

.done:
    cmp di, bx
    jne .shuffle
    dec di                      ; standing at the root and nothing was
    mov byte [es:di], '\'       ; prepended: the answer is the one separator
.shuffle:
    mov si, di                  ; [SI .. BX] -> the base, NUL included
    pop di                      ; the base...
    push di                     ; ...which is also DI's way back
    mov cx, bx
    sub cx, si                  ; BX >= SI always, so this leaves CF=0 - and
    inc cx                      ; nothing between here and the retf writes a
    push cx                     ; flag, so that IS the success answer
    push ds                     ; BOTH ends are the caller's (see SEGMENTS),
    push es                     ; so DS = ES for the one copy, and never
    pop ds                      ; `rep es movsb`: an 8086/8088 interrupted
    rep movsb                   ; mid-string resumes with only the prefix
    pop ds                      ; NEXT TO the opcode, and loses the other.
                                ; nasm 2 emits F3 26 (REP lost: the path is
                                ; cut short) and nasm 3 emits 26 F3 (ES lost:
                                ; the rest is read out of the kernel). IRQ0
                                ; alone lands in one 18.2 times a second.
                                ; tests/unit/t_asmrules.py rule 5 refuses it
    pop cx
    dec cx                      ; the length the caller is told excludes the NUL
.out:
    pop di                      ; ...and DI comes back as it arrived
.psi:                           ; (dsk_find_x's tail too, also far: pass 21)
    pop si
    pop dx
    pop bx
    retf                        ; FAR: the only entry here reached from the
                                ; kernel segment (SPEC.md 2.6.1)

.corrupt:                       ; one tail for the three verdicts: each
    mov al, FERR_NAME           ; SKIPF2 is `test ax, imm16` over the next
    SKIPF2                      ; `mov al`, so the label entered is the code
.noname:                        ; that stands, and cbw is AH = 0 for all
    mov al, FERR_NOENT          ; three (kernel size pass 17, -4)
    SKIPF2
.toobig:
    mov al, FERR_BIG
    cbw
.fail:
    stc
    jmp short .out
%endif                          ; KERN_SMALL

; -----------------------------------------------------------------------------
; dsk_byclus - the subdirectory of directory AX whose first cluster is DX
; in:  AX = a directory's first cluster (0 = the root), DX = the cluster sought
; out: CF=0: SI -> its raw 32-byte entry in dsk_secbuf (SS:SI), and dsk_ent
;      holds its display name with CX = the name's length (dsk_synth_name);
;      CF=1: no such entry, or the directory would not read
; clobbers: CX, SI (the outputs), BP, flags - and on kern_small AX, BX and DI
;      as well (its one caller there banks them)
;
; ONE PASS over the directory's sectors, which is the difference from asking
; across the API: OSAPI_FILE_FIND is ordinal-based and restarts the walk on
; every call, so a parent of K entries would cost K far calls each re-walking
; from entry 0. Here the directory is read once - through 19.2.3's window,
; so a second walk of the same chain costs no read at all (tests/pathcost.py).
;
; TWO CALLERS: dskw_rmtree, which re-finds the folder it just emptied in the
; parent by the cluster it holds rather than by a name it would have had to
; carry down (diskw.inc's dskw_rt_byclus), and dsk_path, which names each
; level of a path the same way. The name is formatted HERE rather than by
; the caller because the raw entry is in the sector window and the formatter
; wants ES = LOW_SEG: one push and pop of ES here rather than at each site.
; -----------------------------------------------------------------------------
dsk_byclus_x:
%ifndef KERN_SMALL              ; (kern_small has no dsk_path_x, and its other
    push ax                     ; caller, dskw_rt_byclus, banks AX..DI under
    push bx                     ; its own KENT frame: only ES is owed there -
    push di                     ; kernel size pass 20, -6)
%endif
%ifdef OS88_FAT32
    push word [dsk_ch]          ; AX is preserved, so its high word is too
%endif                          ; (the walk below moves [dsk_ch], 19.12.3)
    push es
    call dsk_dirw_start_x
.sector:
    call dsk_dirw_get_x         ; either failure is "not found"; it banks
    jc .none                    ; BX/CX/DX/ES itself
    mov si, dsk_secbuf
    mov cx, 512 / DSK_DE_SIZE
.entry:
    mov al, [ss:si]
    test al, al
    jz .none                    ; 0x00 ends the directory, per spec
    cmp al, 0xE5
    je .next                    ; deleted
    cmp al, '.'
    je .next                    ; the dot links, whatever they point at
    test byte [ss:si+DSK_R_ATTR], 0x10
    jz .next                    ; only a subdirectory can be the one
    cmp dx, [ss:si+DSK_R_CLUS]
%ifdef OS88_FAT32
    jne .next                   ; FAT32: DX:[dsk_vh] is the cluster sought,
    call dsk_is32               ; and FstClusHI @20 is its high word (SPEC.md
    jne .found                  ; 19.12.6)
    mov al, [ss:si+DSK_R_CZL+1]
    and al, 0x0F
    cmp al, [dsk_vh+1]
    jne .next
    mov al, [ss:si+DSK_R_CZL]
    cmp al, [dsk_vh]
%endif
    je .found
.next:
    add si, DSK_DE_SIZE
    loop .entry
    jmp short .sector
.found:
    push ss
    pop es                      ; the formatter reads the entry through ES
    call dsk_synth_name         ; dsk_ent = stem[.ext], DI -> its end
    mov cx, di
    sub cx, dsk_ent             ; CX = the length, and CF=0 with it, which
    SKIPF1                      ; test al, imm8 over the stc keeps (pass 15)
.none:
    stc
.out:
    pop es
%ifdef OS88_FAT32
    pop word [dsk_ch]
%endif
%ifndef KERN_SMALL
    pop di
    pop bx
    pop ax
%endif
    ret

; -----------------------------------------------------------------------------
; dsk_up - the parent of directory AX, WITHOUT standing there (SPEC.md 19.2)
; dsk_dotdot - the same for the CURRENT directory
; in:  AX = a subdirectory's first cluster (non-zero); dsk_dotdot takes
;      nothing, and [dsk_cwd] must be non-zero (inside a subdirectory)
; out: CF=0, AX = the parent's first cluster, 0 = the root; CF=1 = the '..'
;      link is missing, wild, or would not read
; clobbers: AX (the output), flags
;
; Every subdirectory carries '.' and '..' as its first two entries by spec,
; and '..' holds the parent's first cluster - with the FAT convention that
; a parent OF the root is written as cluster 0, which is exactly the value
; this kernel already uses for "the root". So going up needs no path stack
; and no memory of how we got here: the disk itself records it.
;
; ONE BODY. dsk_dotdot is the navigation's (three callers, one of them the
; copy engine's through FCPX) and dsk_up is OSAPI_FILE_PATH's, which needs
; the parent of a cluster it is NOT standing in - standing there is the
; whole cost that slot exists to avoid. They were two routines for one
; cycle: 89 bytes for 32 bytes of work.
;
; The entry is read through SS - dsk_secbuf is `.lowbss` (SPEC.md 2.1) - so
; ES is left alone and no register is borrowed: the '..' test is one word
; compare at a fixed address, and `cmp [dsk_maxclus], ax` is written that
; way round so that CF IS the answer, with no clc.
; -----------------------------------------------------------------------------
dsk_dotdot_x:
    CLU_LD dsk_cwd              ; ...and fall into dsk_up
dsk_up_x:
    call dsk_dirw_start_x
    call dsk_dirw_get_x         ; the directory's very first sector - the
    jc .bad                     ; walk-then-read PAIR, which this file already
                                ; owns and three callers in diskw.inc already
                                ; use. Both of its failures (end, and I/O) are
                                ; .bad here, so the merge is exact
    cmp word [ss:dsk_secbuf + DSK_DE_SIZE], '..'   ; entry 1 is '..' by spec
    jne .bad
    mov ax, [ss:dsk_secbuf + DSK_DE_SIZE + DSK_R_CLUS]
%ifdef OS88_FAT32
    call dsk_is32               ; FAT32: AX:[dsk_ch], FstClusHI @20, and a
    jne .u16                    ; '..' naming RootClus names the root, 0
    mov ax, [ss:dsk_secbuf + DSK_DE_SIZE + DSK_R_CZL]   ; (SPEC.md 19.12.5)
    and ah, 0x0F                ; the high word first, through AX, and the
    mov [dsk_ch], ax            ; low one loaded again after it (`mov`
    cmp ax, [dsk_rclus+2]       ; writes no flag): kern_mega size pass 3, -5
    mov ax, [ss:dsk_secbuf + DSK_DE_SIZE + DSK_R_CLUS]
    jne .nr
    cmp ax, [dsk_rclus]
    jne .nr
    xor ax, ax
    mov [dsk_ch], ax
.nr:
    jmp dsk_f32_cl0             ; the root, or a cluster in range: CF
.u16:
    and word [dsk_ch], 0        ; (`and`: the `cmp` writes the flags it does,
%endif                          ; kern_mega size pass 3, -1)
    cmp [dsk_maxclus], ax       ; ...and CF IS the answer, so a jb to .bad's
    ret                         ; stc only said it again (kernel size pass 16)
.bad:
    stc
    ret

; -----------------------------------------------------------------------------
; dsk_read_chain - read a file's cluster chain (SPEC.md 18)
; in:  AX = first cluster, DX = sectors to read (= ceil(fsize/512), >= 1),
;      ES:BX = destination (advances 512/sector, exactly DX sectors)
; out: CF=0 all read, and [dsk_chain_end] = the LAST cluster it touched;
;      CF=1 with AL = 1 (disk error) / 2 (chain corrupt)
; clobbers: CF; AL on failure (everything else preserved)
;
; [dsk_chain_end] is what makes this RESUMABLE, and it is a variable rather
; than a register because the loader - the caller this was written for -
; reads a whole file in one go and would only have to preserve it. A caller
; that reads a file in chunks (fcp_rdnext, SPEC.md 22.5) steps it once with
; dsk_next_clus and calls again. The last cluster and not the next one,
; because stepping costs a FAT lookup that a whole-file read never needs.
;
; Size-driven walk with run coalescing: contiguous clusters accumulate into
; one (run_lba, run_len) pending run, flushed through the unmodified
; single-sector disk_read - a freshly built (contiguous) image flushes as
; ONE call. The walk consumes >= 1 sector per pass, so a looped or
; cross-linked chain cannot hang it - it just yields wrong bytes, which
; the loader's in-region header recheck rejects (SPEC.md 21). No EOC
; constants exist: ANY next-value outside [2, dsk_maxclus] while sectors
; remain is corruption (the FAT spec keeps bad/EOC marks clear of valid
; cluster numbers under correct type detection).
; -----------------------------------------------------------------------------
; --- dsk_write_chain - dsk_read_chain, the other way (SPEC.md 18.4.7) -------
; in/out: dsk_read_chain's exactly, with ES:BX the SOURCE of the bytes.
;
; ONE BYTE OF STATE AND ONE BRANCH, because the walk below is already
; direction-agnostic: the run coalescing, the corruption tests, the progress
; widget and [dsk_chain_end] are all about the CHAIN, and the only
; read-specific instruction in it is the `call` inside `.flush`. A write gets
; the coalescing a read already had - a contiguous span goes out as one
; dsk_xfer either way.
;
; IT DOES NOT ALLOCATE. The chain has to be long enough already; a link past
; the end is the same corruption a read would report. Growing a file is
; dskw_wabody's AT-END arm, where §18.4's commit order lives (18.4.7.3).
; (dsk_write_chain_x is written at its one caller, dskw_wabody's INSIDE arm,
; which is kern_big's (SPEC.md 18.4.7.4): kernel size pass 17)

dsk_read_chain_x:
    call kentc_bp               ; KENT: push ax..bp
                                ; (DRC_TAIL is defined HERE, inside the
                                ; routine whose labels it carries, so a
                                ; reader scoping locals by the label above
                                ; finds .fail1's jumps: t_asmrules)
%macro DRC_TAIL 0               ; dsk_read_chain_x's shared tail: AFTER the
                                ; walk everywhere but kern_mega, where it sits
                                ; between the redirected arm and the walk so
                                ; both reach it short (kern_mega size pass 3)
.done2:                         ; ...and where the redirected read above joins,
    clc                         ; having stored its handle already
.fin:
%ifndef KERN_SMALL
    mov byte [dsk_csk], 0       ; (a refusal before it was spent: the next
                                ; caller's chain starts at its cluster's start;
                                ; `mov` leaves CF alone)
%endif
    call ct_fpg_end             ; preserves CF, so it sits either side of the
                                ; clc without comment (SPEC.md 12.8) - and a
                                ; failed read owes the bar back exactly as a
                                ; successful one does
    jmp kretc_bp
.fail1:
    mov al, 1                   ; disk_read failed
    SKIPF2                      ; (test ax, imm16 over the mov: AL kept; the
.fail2:                         ; stc below is the flag - pass 15)
    mov al, 2                   ; chain corrupt
.failc:
    mov bp, sp                  ; THE CODE GOES STRAIGHT INTO THE BANKED AX:
    mov [bp+12], al             ; kentc_bp's frame is bp di si dx cx bx ax, so
    stc                         ; the ladder's `pop ax` is what hands it back
    jmp short .fin              ; with AH the caller's. It used to ride across
%endmacro







    push ax                     ; the whole file's extent IS the widget's
    push dx                     ; scale, and this is the only place that knows
    mov ax, dx                  ; it: dsk_xfer sees one coalesced run at a time
    mov cx, 512                 ; (SPEC.md 12.8). This caller is handed SECTORS
    mul cx                      ; and holds no finer figure, so the byte count
    mov cx, ax                  ; is exact to the sector and the last partial
    call ct_fpg_begin                         ; one rounds up here exactly as it used to
                                ; round up inside the widget (12.8.1) - and
                                ; fpg_begin keeps every register, so DX:CX is
                                ; still the byte count below

    ; --- a REDIRECTED volume: ONE FSV_READ, by the handle in AX (62.9.1) ----
    ; This is the loader's and assoc's path, and it is the one caller that
    ; arrives holding a handle rather than a name - the staged entry's
    ; first-cluster word IS the driver's handle on such a volume - so it reads
    ; directly and never resolves. fpg_begin above has already taken the
    ; sector count as its scale, which is as true of a cable as of a floppy.
%ifdef OS88_REDIR               ; SPEC.md 62.9.2.3: the chain reader's
    mov di, dx                  ; DI:CX = the 32-bit capacity: the scale's own
                                ; DX:CX, exactly DX sectors, so the driver can
                                ; clamp against it and can never overrun (it
                                ; was multiplied out a second time here:
                                ; kernel size pass 18, -9). Taken for BOTH
                                ; arms, the walk setting its own DI, so the
                                ; pops below are one pair (pass 21, -2)
%endif
    pop dx                      ; DX = the sectors (spent on the redirected
    pop ax                      ; arm), AX the first cluster - the HANDLE there
%ifdef OS88_REDIR
    cmp byte [dsk_vkind], DVK_FILE
    jne .walk
    mov [dsk_chain_end], ax     ; the handle, where .done's own store would
%ifdef OS88_FAT32
    mov word [dsk_chain_end+2], 0
%endif
                                ; have put it: SI is READAT's OFFSET below,
                                ; so it cannot bank it any more. Nothing has
                                ; ever read it on this arm - fcp_rdnext is
                                ; the one caller that resumes a chain and it
                                ; branches to its own redirected arm long
                                ; before here - and it is kept rather than
                                ; dropped at three bytes (SPEC.md 62.9.18)
    mov dx, es                  ; DX:BX = the destination - DX and not ES,
                                ; because ES is KERNEL_SEG inside a driver
    push bp
    ; **THE VERB IS READAT AND NOT READ** (SPEC.md 62.9.18). This routine's
    ; contract is `read DX SECTORS`, which the FAT walk below does by simply
    ; stopping; FSV_READ is `the WHOLE file` and a driver serving it must
    ; REFUSE a file longer than the buffer rather than truncate, because
    ; OSAPI_FILE_READ sits on the same verb. The two agree for every file at
    ; most as long as the ask and disagree for exactly one species - a
    ; package carrying PARTS, whose file is bigger than the image step 6 asks
    ; for (SPEC.md 20.12) - which is why every package on a RAM disk loaded
    ; until one had parts. READAT at offset 0 is the same bytes, CLAMPED.
    mov bp, FSV_READ            ; over 64KB there is no 16-bit verb to ask
    or di, di                   ; with, and no caller of THIS arm can ask it:
    jnz .fsgo                   ; the loader's is a region (APP_MAX_SIZE) and
    mov bp, FSV_READAT          ; assoc's is ASC_KB*2 sectors (54.7.1)
    xor si, si                  ; DI:SI = offset 0, DI being zero already
.fsgo:
    call drv_fs_call
    pop bp
    jc .fail1                   ; a refusal is LD_EDISK, the same verdict a
                                ; failed sector read gets - the loader has no
                                ; finer question to ask about a wire
%ifndef OS88_FAT32
    jmp short .done2            ; the shared tail: fpg_end, the pops, CF=0 -
                                ; joined BELOW the chain-end store, which
                                ; this arm has already made
%endif
%endif                          ; OS88_REDIR
%ifdef OS88_FAT32
 %ifndef OS88_REDIR
    jmp short .walk
 %endif
    DRC_TAIL                    ; (kern_mega: the redirected arm falls in)
%endif
.walk:
    ; THE RUN IS KEPT IN CLUSTERS, NOT LBAs (SPEC.md 18.7.5). A run is
    ; contiguous exactly when each cluster is the one after the last - every
    ; cluster but the final one is taken WHOLE, so no gap can hide inside one
    ; - and a cluster is a word on any volume where an LBA stopped being. The
    ; LBA is asked for once, at the flush, where the transfer is.
%ifndef KERN_SMALL
    add dl, [dsk_csk]           ; READ_AT's sectors into the first cluster
    adc dh, 0                   ; (18.4.4.2): walked as read, not moved
%endif
%ifdef OS88_FAT32
    ; --- kern_mega: ONE walk for every FAT type, 32-bit (SPEC.md 19.12.3).
    ; SI:[dsk_ch] is the cluster under test, BP:[dsk_rcph] the one before it,
    ; DI:[dsk_rcdh] the run's first - and a FAT12/16 cluster's high word is 0,
    ; which dsk_next_clus_x's .w16 writes and the entry below starts from, so
    ; the 32-bit compares answer exactly the word ones. dskw_clok is the range
    ; test for both, and dsk_clus2lba_x's (with its multiply) was FAT12/16's.
    ; The FAT12/16 walk and FAT32's own copy were two (kern_mega size pass 3)
    mov si, ax
    xor cx, cx                  ; CX = run_len (0 = no pending run)
    cmp byte [dsk_fattype], 2
    je .n32
    mov [dsk_ch], cx            ; FAT12/16: AX names it alone (CX's 0:
.n32:                           ; kern_mega size pass 3, -2)
    mov ax, si
    call dskw_clok              ; [2, dsk_maxclus], AX:[dsk_ch]: corruption
    jc .fail2                   ; outside it
    mov al, [dsk_spc]           ; take = min(spc, sectors remaining)
    cbw
    cmp ax, dx
    jbe .t32
    mov ax, dx
.t32:
    jcxz .nr32                  ; no pending run yet
    push ax                     ; contiguous when the one before, plus one,
    push dx                     ; is this one - all 32 bits
    mov ax, bp
    mov dx, [dsk_rcph]
    add ax, 1
    adc dx, 0
    cmp ax, si
    jne .nc32
    cmp dx, [dsk_ch]
.nc32:
    pop dx
    pop ax
    je .ex32
    call .flush32               ; discontiguous: flush, then start anew
    jc .fail1
.nr32:
    mov di, si
    push word [dsk_ch]
    pop word [dsk_rcdh]
    mov cx, ax
    SKIPF2                      ; test ax, imm16 over the add
.ex32:
    add cx, ax
    mov bp, si                  ; ...which the next cluster is asked about
    push word [dsk_ch]
    pop word [dsk_rcph]
    sub dx, ax
    jz .fn32                    ; exactly DX sectors consumed: done
    mov ax, si
    call dsk_next_clus_x        ; AX:[dsk_ch] -> the link, AX:[dsk_ch]
    jc .fail2
    mov si, ax
    jmp short .n32
.fn32:
    call .flush32
    jc .fail1
    mov [dsk_chain_end], si     ; where a chunked caller resumes from
    push word [dsk_ch]
    pop word [dsk_chain_end+2]
    jmp .done2
%else
    mov si, ax                  ; SI = current cluster
    xor cx, cx                  ; CX = run_len (0 = no pending run)
    xor di, di                  ; DI = the run's FIRST CLUSTER (dead while 0)
.next:
    mov ax, si
    call dsk_clus2lba_x         ; for its RANGE test, which is all this pass
    jc .fail2                   ; still wants of it: an out-of-range link is
    mov al, [dsk_spc]           ; corruption. The LBA is asked again at .flush.
                                ; take = min(spc, sectors remaining) -
    cbw                         ; the final cluster may be partial (spc is a
                                ; validated power of two <= 64, so the sign
                                ; extension is a zero one: a byte and a
                                ; cycle under `xor ah, ah`)
    cmp ax, dx
    jbe .take
    mov ax, dx
.take:
    jcxz .newrun                ; no pending run yet
    inc bp                      ; BP = the cluster before this one: is this
    cmp bp, si                  ; its successor?
    je .extend                  ; contiguous: grow the run
    call .flush                 ; discontiguous: flush, then start anew
    jc .fail1
.newrun:
    mov di, si
    mov cx, ax
    SKIPF2                      ; test ax, imm16 over the add: .consume's sub
.extend:                        ; sets every flag (kernel size pass 15)
    add cx, ax
.consume:
    mov bp, si                  ; ...which the next cluster is asked about
    sub dx, ax
    jz .final                   ; exactly DX sectors consumed: done
    mov ax, si
    call dsk_next_clus_x
    jc .fail2
    mov si, ax                  ; the next link must itself be a valid
    jmp short .next             ; cluster - EOC/bad/free while sectors remain
                                ; is corruption - and .next's dsk_clus2lba_x
                                ; IS that test, [2, dsk_maxclus] to .fail2.
                                ; It was asked here as well, inline: eleven
                                ; bytes and ~40 clocks a cluster for a verdict
                                ; the very next instruction group gives again
.final:
    call .flush
    jc .fail1
.done:
    mov [dsk_chain_end], si     ; where a chunked caller resumes from
    DRC_TAIL
%endif                          ; OS88_FAT32
%ifdef OS88_FAT32
.flush32:                       ; .flush with DI's high word in [dsk_ch] for
    push word [dsk_ch]          ; DSK_C2LBA, and the walk's own [dsk_ch] -
    push word [dsk_rcdh]        ; the cluster under test - kept round it
    pop word [dsk_ch]
    call .flush
    pop word [dsk_ch]           ; (pop writes no flag: CF is .flush's)
    ret
%endif
.flush:                         ; move the pending run (DI = its first
    push ax                     ; CLUSTER, CX = len) to or from ES:BX; advance
    mov ax, di                  ; BX; CF through. AX is the caller's take count
    DSK_C2LBA                   ; - preserved. DI was range-checked when the
                                ; run began, so this cannot refuse, and its
                                ; high word is armed (18.7.5)
%ifndef KERN_SMALL
    add al, [dsk_csk]           ; THE FIRST RUN starts that many sectors in
    adc ah, 0                   ; and is that many shorter (18.4.4.2) - the
  %ifdef OS88_BIGVOL            ; walk counted them as read - and only the
    adc word [dsk_lbahi], 0     ; first: the byte is spent here, once a run
  %endif                        ; and never a cluster
    sub cl, [dsk_csk]
    sbb ch, 0
    mov byte [dsk_csk], 0
%endif
%ifndef KERN_SMALL
    cmp byte [dsk_chwr], 0      ; THE ONE DIRECTION-SPECIFIC INSTRUCTION in
    jne .flwr                   ; this whole routine (SPEC.md 18.4.7.1)
%endif
    call disk_read_x              ; in: AX=LBA, CX=count, ES:BX
%ifndef KERN_SMALL
    jmp short .flgot
.flwr:
    call disk_write_x
.flgot:
%endif
    jc .flret
    mov ah, cl                  ; BX += len*512 (disk_read preserves BX;
    shl ah, 1                   ; only its internal pointer advanced) - and
    mov al, 0                   ; len*512 mod 64K is (len mod 128)*512, CL's
    add bx, ax                  ; low seven bits, so AH = CL*2 is ALL of it
    clc                         ; at any CX: no push, no `shl ax, cl` (kernel
.flret:                         ; size pass 21, -2 and ~50 clocks a run)
    pop ax                      ; pop leaves CF alone
    ret

; -----------------------------------------------------------------------------
; dsk_copy_seg - copy CX bytes between two arbitrary segments
;
; The one body that reaches outside the kernel segment for data. DS is the
; SOURCE segment for the duration, so NO kernel variable is readable between
; the segment loads - keep the body to the string move, and pass everything
; in registers. The three wrappers below name the segment pairs the kernel
; actually uses; nothing else may call this with DS left dangling.
;
; in:       DX = source segment, AX = destination segment,
;           SI = source offset, DI = destination offset, CX = bytes (even)
; out:      nothing
; clobbers: flags
; -----------------------------------------------------------------------------
; dsk_copy_seg_es: the same, with the `mov ax, es` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
dsk_copy_seg_es:
    mov ax, es
dsk_copy_seg_x:
    push ax
    push cx
    push si
    push di
    push ds
    push es
%ifdef KERN_MEGA
    cmp ax, KERNEL_SEG          ; kern_mega: KERNEL_SEG (0060h) is the kernel's
    jne .mdst                   ; CODE selector in protected mode, read-only,
    KDATAR_C ax                 ; so a copy INTO the kernel takes its data
.mdst:                          ; alias. Callers name the kernel segment as
%endif                          ; KERNEL_SEG or CS and every one is right here
    mov es, ax
    mov ds, dx                  ; last: no kernel variable is legible below
    shr cx, 1
    cld
    rep movsw
    pop es
    pop ds
    pop di
    pop si
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; dsk_copy_in - copy CX bytes from LOW_SEG:SI into the kernel segment at DI
; in:       SI = LOW_SEG offset, DI = kernel offset, CX = byte count (even)
; out:      nothing
; clobbers: flags
; -----------------------------------------------------------------------------
dsk_copy_in_x:
    push ax
    push dx
    mov dx, ss                  ; source = LOW_SEG, which SS always is (SPEC.md
                                ; 2.1; kernel size pass 21, -1)
    mov ax, ds                  ; destination = the kernel segment. NOT taken
                                ; from CS: this code is .cold now, where CS is
                                ; COLD_SEG - SPEC.md 2.6 rule 2. Out of DS,
                                ; which cold code still keeps, a byte under
                                ; the immediate - and kern_mega's writable
                                ; alias as it stands (kernel size pass 21, -1)
    call dsk_copy_seg_x
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; dsk_copy_low lived here: every copy goes through dsk_copy_seg_x above
; -----------------------------------------------------------------------------

; dsk_streq lived here, the .cold segment's NUL string compare; its last
; caller was the Disk window's rename, which compares in line since kernel size
; pass 14 (files.inc, fm_edit_commit's .ren).

; -----------------------------------------------------------------------------
; dsk_ncopy - CX bytes from DS:SI to DS:DI, one at a time (SPEC.md 4)
; in:       SI = source, DI = destination, CX = count
; out:      nothing (all registers preserved)
;
; The .cold segment's counted copy. ES belongs to the caller's buffer at
; three of the sites (dskw_copy11's reason), so it is BANKED around the
; string move rather than left alone by a byte loop: the push/pop pair is
; shorter than the loop was, and `rep movsb` is the faster move besides.
;
; It lives HERE because disk.inc is the first `.cold` %include, so every one
; of the thirteen sites in diskw.inc, filecp.inc, files.inc and fdlg.inc is a
; BACKWARD near reference inside one section. It was four separate copies of
; this body, one per file. NOT to be confused with fm_ncpy, which is a
; NUL-stopping bounded copy and answers a different question.
; -----------------------------------------------------------------------------
; dsk_ncopy8: the same, with the `mov cx, 8` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
dsk_ncopy8:
    mov cx, 8
dsk_ncopy:
    push cx
.held:                          ; dskw_copy11 enters here, its own CX banked
    push si                     ; and CX = 11 (kernel size pass 17)
    push di
    push es
    push ds
    pop es
    cld
    rep movsb
    pop es
.pdi:                           ; (ico_key_stem's tail too: pass 21)
    pop di
    pop si
    pop cx
    ret


%ifdef DSK_WANT_ICONS           ; the store's gate (SPEC.md 25.9): with no icon
                                ; family there is no reference to settle
; -----------------------------------------------------------------------------
; dsk_icopass - settle every entry's icon REFERENCE with no sector read at all
; in:  BP = the entry count; the listing standing in [dsk_dseg]/[dsk_doff]
; out: nothing (AX, DX and SI are spent)
;
; SPEC.md 18.3 step 4a'. `ico_ref_try` per entry: a folder references the
; built-in body in `.text`, a package already in the store takes its row, and
; a document is `dsk_docpass`'s business. A MISS is simply not tested - there
; is no sector to go and read on either of this routine's two paths.
;
; **IT HAS TWO CALLERS AND THEY ARE DIFFERENT KINDS OF THING** (SPEC.md
; 25.9.5). One is the mount's own pass over a REDIRECTED volume, which has no
; sectors to peek at; the other is the repair after a shed, walking a WINDOW's
; own listing to re-resolve reference bytes whose rows went with the store.
; What makes one body serve both is that the reference index follows the
; listing into whatever store `dsk_dest_x` was given, so neither caller names
; a segment and the walk is the same instruction either way.
; -----------------------------------------------------------------------------
dsk_icopass:                    ; NO PROLOGUE, and the header above is where
                                ; that was always written down: AX, DX and SI
                                ; are SPENT. Both callers are already past
                                ; needing them - the mount's `.fsicons` arm
                                ; goes straight to `.done`, which reads BP
                                ; alone, and `fm_focus_x` banks AX, CX, DX and
                                ; SI itself before it ever reaches the repair
    xor dx, dx
.ip:
    cmp dx, bp
    jae .ip_done
    call dsk_get_dir_dx         ; SI -> dsk_ent
    call ico_ref_try
    inc dx
    jmp short .ip
.ip_done:
    ret

%ifdef OS88_ASSOC
; -----------------------------------------------------------------------------
; dsk_docpass - compose a document body for every type-0 entry (SPEC.md 54.3)
; in:  BP = the entry count; the listing standing in [dsk_dseg]/[dsk_doff]
; out: nothing (AX, BX, DX and SI are spent)
;
; The SECOND pass, and the order is the whole reason it is one - see the body.
; Factored for `dsk_icopass`'s reason: the repair after a shed has to compose
; these again too, and a document body costs no I/O, so the two passes are
; exactly what a repair may run and a re-list is exactly what it need not.
; -----------------------------------------------------------------------------
dsk_docpass:                    ; `dsk_icopass`'s reason for having no
                                ; prologue, one register wider: the header
                                ; says AX, BX, DX and SI are spent and no
                                ; caller wants them back
    ; --- 4b. document icons (SPEC.md 54.3) ------------------------------
    ; A SECOND pass, and the order is the whole reason it is one: pass A is
    ; what teaches assoc_note_app where each program is and what it looks
    ; like, and the listing is sorted by name (SPEC.md 19.4), so a document
    ; can perfectly well precede its program - BEACH.BMP before PAINT.O88.
    ; Composing in pass A would draw the page bare for everything above the
    ; program in the sort. No I/O here at all: both passes read data already
    ; in hand.
    xor dx, dx
.dp:
    cmp dx, bp
    jae .dp_done
    call dsk_get_dir_dx
    cmp word [si+16], 0         ; type 0 alone: a package draws its own icon
    jne .dp_next               ; and a folder has dsk_folder_ico
    pushf                       ; dsk_ico has FIVE tenants (below)
    cli                         ; and this one stages it with the gfx lock
                                ; FREE, so a tick here could switch to a
                                ; package worker whose wm_show repaints the
                                ; dock through inst_icon_ptr - the fifth
                                ; tenant - and the document would cache 64
                                ; bytes of that package's icon. A compose
                                ; and a 64-byte copy, well under one tick
    ; ASSOC_DOCICON: a document icon composed for this entry (it was
    ; assoc_docicon_x in assoc.inc, written here at its one call - kernel
    ; size pass 14: AX, BX, DI are this pass's to spend - dsk_img_icon below
    ; spends DI and CX anyway - and assoc_slot_of preserves SI). dsk_ico is
    ; dsk_get_icon's staging buffer and has FIVE tenants: dsk_get_icon
    ; (fdlg_icon), fmv_get_icon (fm_draw_icon16), this one (mount pass 4b),
    ; asc_take (mount pass 4a) and inst_icon_ptr (the dock). The first four
    ; run on task 0 - one on the repaint path, two inside disk_mount, one in
    ; the modal dialog - and NO tenant's live range contains a yield, a claim
    ; or a drawing call that reaches another; disk_mount_x DRAWS NOTHING AT
    ; ALL, which is what makes "no tile is composed during a mount"
    ; structural. A new tenant must state which task it runs on and prove it
    ; cannot be entered from inside another's stage-to-consume window. The
    ; fifth is why the cli above exists
    call assoc_slot_of          ; AL = the app slot the extension names
    jc .dp_noasc
    mov [assoc_docslot], al     ; WHICH SLOT IT COMES FROM (SPEC.md 25.9),
                                ; stored first: the compose spends AL and the
                                ; cli above keeps every reader out. The body
                                ; is a pure function of the slot's glyph, so
                                ; every document of one association composes
                                ; the same 64 bytes - which is the whole
                                ; reason the store keys them by slot
    ; --- ASSOC_COMPOSE: the page frame, then the app's glyph OR'd into the
    ; interior the frame has already cleared to white (SPEC.md 54.3). An
    ; UNRESOLVED glyph is eight zero bytes and composes to the bare page,
    ; which is a correct document icon and not a placeholder - the SPEC.md
    ; 50 degradation rule, applied to an icon. It was assoc_compose in
    ; assoc.inc with this one call (kernel size pass 21, -10): CX, DI and SI
    ; are this pass's to spend, and ES is banked round it
    push es
    push ds
    pop es                      ; ES = DS = KERNEL_SEG for the frame copy
    mov bl, al                  ; the slot, for assoc_glyph_di: the runs spend
    mov di, dsk_ico             ; AX. DI = the body (dsk_get_icon's buffer)
    mov si, assoc_pg_seed       ; the page frame, composed rather than copied
    cld
    mov cx, 3
    rep movsw                   ; ...and every run leaves CX = 0, so the next
    mov ax, ASSOC_PGMASK        ; three counts are one byte shorter (CH is 0)
    mov cl, 13
    rep stosw
    mov cl, 4
    rep movsw
    mov ax, ASSOC_PGBODY
    mov cl, 11
    rep stosw
    mov ax, ASSOC_PGMASK        ; the second run left ASSOC_PGBODY in AX
    stosw                       ; ...and the bottom edge is solid
    call assoc_glyph_di         ; DI -> the app's glyph (BL; AX..CX kept)...
    mov si, di
    mov di, dsk_ico + ASSOC_INSET ; ...into the page frame just laid down
    mov cl, ASSOC_INSHL         ; CL = the shift, set once, and BH counts:
    mov bh, 8                   ; BL is spent once assoc_glyph_di has read it
.dp_inset:
    lodsb                       ; ES = DS here and DF = 0 from the cld above,
    xor ah, ah                  ; so the string forms are free: lodsb the
    shl ax, cl                  ; glyph byte, scasw past the word just ORed
    or [di], ax                 ; (its compare only writes flags, and dec
    scasw                       ; rewrites those)
    dec bh
    jnz .dp_inset
    pop es                      ; dsk_ico holds the composed body
    clc
.dp_noasc:
%ifdef OS88_IMG
    mov al, [assoc_docslot]     ; ...keyed by the SLOT it composed from, so
    jnc .dp_key                 ; every document of one association is one row
    call dsk_is_img             ; ...or a *.IMG, which no program opens and
    jne .dp_skip                ; which draws the desktop's diskette
    call dsk_ico_img            ; (dsk_img_icon, written at its one call in
                                ; pass 17 - and its run decoder is
                                ; dsk_ico_stage's now, the table in that
                                ; decoder's (count, word) shape: pass 21, -12)
    mov al, ASSOC_NAPP
                                ; (SPEC.md 18.101.6). AL = its key, over the
                                ; slot read above for nothing (`mov` writes
                                ; no flag, so it costs the doc arm no branch)
%else
    jc .dp_skip
    mov al, [assoc_docslot]     ; ...keyed by the SLOT it composed from, so
%endif                          ; every document of one association is one row
.dp_key:
    call ico_key_doc
    mov ax, dx
    mov bx, dsk_ico
    push dx
    mov dx, ds                  ; ...the kernel segment, out of DS (SPEC.md 2.6
    call ico_put                ; rule 2: CS is COLD_SEG here; pass 21, -1)
    pop dx
.dp_skip:
    popf
.dp_next:
    inc dx
    jmp .dp
.dp_done equ dsk_icopass.ip_done   ; its neighbour's ret (kernel size pass 16)

%ifdef OS88_IMG
; -----------------------------------------------------------------------------
; dsk_img_icon - a *.IMG's 16x16 icon: the desktop's 3.5" diskette at half
;                size (SPEC.md 18.101.6)
; in:  SI -> the staged entry (its display name NUL-padded at +0)
; out: ZF = 0 not a *.IMG; ZF = 1 dsk_ico = the body and AL = ASSOC_NAPP, the
;      key ico_key_doc stores it under. AX, CX, SI and DI clobbered - dsk_docpass
;      spends them all - and DX and BP, its index and its count, kept. ZF and
;      not CF because both arms already leave it: dsk_is_img's compare, and
;      the fill's last `cmp`, EQUAL at dsk_ico+64 (kernel size pass 12)
;
; STORED, not derived: OR-folding ico_disk32 at run time was 109 bytes and
; this is the fold's OUTPUT, as (row, count) runs - seven of them, the mask
; being one row sixteen times over, the diskette's silhouette, and the
; picture's first row the same word, so one run lays all seventeen.
; tests/imgmount.py computes the fold from ico_disk32's pool rows on the host and compares the
; drawn pixels with it, so the two pictures cannot drift apart unseen. It is
; keyed as the slot one PAST the last app slot: a real document's key carries
; a slot below ASSOC_NAPP, so the two cannot meet, and the eight bytes
; ico_key_doc reads past the glyph table are assoc_ext's first row - stable but
; for a registration, which costs one re-cached row and never a wrong picture.
; -----------------------------------------------------------------------------
; (dsk_img_icon is written at dsk_docpass, its one caller: pass 17)

section .text                   ; DATA: read through DS (SPEC.md 2.6 rule 1)
dsk_img16:                      ; (count, row) runs and a zero count, which
                                ; is dsk_folder_ico's shape, so dsk_ico_stage
                                ; decodes it (kernel size pass 21: it was
                                ; (row, count) to a 64-byte end, with a
                                ; decoder of its own): 16 mask rows then 16
    db 17                       ; data - the mask the silhouette, every row,
    dw 0x7FFE                   ; .##############.  and the label's top edge,
                                ; the picture's first row, the SAME word, so
                                ; one run lays both (pass 12: they were two)
    db 7
    dw 0x6006                   ; .##..........##.
    db 1
    dw 0x7FFE                   ; .##############.  ...and its bottom one
    db 1
    dw 0x4002                   ; .#............#.
    db 1
    dw 0x4FF2                   ; .#..########..#.  the shutter
    db 4
    dw 0x48D2                   ; .#..#...##.#..#.
    db 1
    dw 0x7FFE                   ; .##############.
    db 0
%if 17+7+1+1+1+4+1 != DSK_ICO_SIZE / 2
  %error "dsk_img16's runs must cover exactly DSK_ICO_SIZE / 2 rows"
%endif
    align 2                     ; ...nothing now, the table being 22 bytes:
                                ; it stands for the 435 `.text` routines
                                ; after it, which an odd shift costs a
                                ; 16-bit bus a wait on every word they fetch
section .cold

; dsk_is_img - is the NUL-terminated name at SI a *.IMG? ZF = 1 if it is.
; Every register kept. fm_open_sel's double-click asks it too (SPEC.md 18.101)
dsk_is_img:
    push si
.end:
    inc si                      ; (inc writes ZF, so it goes FIRST)
    cmp byte [si-1], 0
    jne .end                    ; SI -> one past the name's NUL
    cmp word [si-5], '.I'
    jne .out
    cmp word [si-3], 'MG'
.out:
    pop si
    ret
%endif                          ; OS88_IMG
%endif                          ; OS88_ASSOC
%endif                          ; DSK_WANT_ICONS

; -----------------------------------------------------------------------------
; dsk_copy_out lived here: every copy goes through dsk_copy_seg_x
; -----------------------------------------------------------------------------

; -----------------------------------------------------------------------------
; dsk_get_dir - stage one synthesized directory entry in the kernel segment
; in:       AX = entry index (below disk_nfiles, which the caller validates)
; out:      SI -> dsk_ent, holding that entry's DSK_DE_STRIDE bytes from the
;           listing at [dsk_dseg]:[dsk_doff] (24..31 left as they were)
; clobbers: SI (the output), flags
; -----------------------------------------------------------------------------
; dsk_get_dir_dx: the same, with the `mov ax, dx` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
dsk_get_dir_dx:
    mov ax, dx
dsk_get_dir_x:
    push ax
    push cx
    push dx
    push di
    call dsk_ent_ofs            ; SI = the entry's offset in [dsk_dseg], and
    mov di, dsk_ent             ; CX = DSK_DE_STRIDE: what the LISTING holds;
    mov dx, [dsk_dseg]          ; dsk_ent is wider and its 24..31 are left as
                                ; they were, which no reader of a staged
                                ; entry looks at
    mov ax, ds                  ; ...the kernel segment, out of DS (SPEC.md 2.6
                                ; rule 2: CS is COLD_SEG here; pass 21, -1)
    call dsk_copy_seg_x
    pop di
    pop dx
    pop cx
    pop ax
    mov si, dsk_ent
    ret

; -----------------------------------------------------------------------------
; dsk_ent_ofs - one listing slot's offset (module internal)
; in:       AX = entry index
; out:      SI = its offset inside [dsk_dseg], CX = DSK_DE_STRIDE
; clobbers: AX, DX, SI and CX (the outputs), flags. Both callers bank all
;           three and wanted CX = DSK_DE_STRIDE next: the bank and the reload
;           were here twice over (size pass 10, -12)
;
; A multiply and not a shift: DSK_DE_STRIDE is 24 and no longer a power of
; two. Writing it as one operation is what stops the two halves of the pair
; from disagreeing when the cap changes.
; -----------------------------------------------------------------------------
dsk_ent_ofs:
    mov cx, DSK_DE_STRIDE
    mul cx
    add ax, [dsk_doff]
    mov si, ax
    ret

; -----------------------------------------------------------------------------
; dsk_put_dir - dsk_ent -> one listing slot (module internal, the mount's)
; in:       AX = entry index
; out:      nothing (all registers preserved)
; -----------------------------------------------------------------------------
dsk_put_dir:
    call kentc_di               ; KENT: push ax..di (BX for the rung)
    call dsk_ent_ofs            ; CX = DSK_DE_STRIDE: the meaningful prefix;
    mov di, si                  ; 19.1's 24..31 are zero and the listing has
    mov si, dsk_ent             ; no room for them
    mov ax, [dsk_dseg]
    mov dx, ds                  ; ...the kernel segment, out of DS (SPEC.md 2.6
                                ; rule 2: CS is COLD_SEG here; pass 21, -1)
    call dsk_copy_seg_x
    jmp kretc_di

; -----------------------------------------------------------------------------
; dsk_put_icon / dsk_put_icon_k lived here: a listing holds a reference
; byte per entry (ico_ref_set) and the bodies are the store's (SPEC.md 25.9)
; -----------------------------------------------------------------------------
%ifdef DSK_WANT_ICONS           ; **THE DISK WINDOW'S, AND kern_dos HAS NO
                                ; WINDOW** (SPEC.md 96.44.7). It is also the
                                ; only thing in this file that claims heap,
                                ; and kerndos/kdos.asm includes disk.inc
                                ; without memory.inc - so MEM_K_ICO,
                                ; mem_claim_x and mem_movable_x are not
                                ; symbols there at all
; =============================================================================
; THE MACHINE-WIDE ICON STORE (SPEC.md 25.9)
; =============================================================================
; One 64-byte body per DISTINCT icon, for the whole machine rather than per
; listing and per window. A listing holds a one-byte REFERENCE per entry and
; owns no bodies at all.
;
; **THE IDENTITY IS THE DIRECTORY'S OWN (name, size)**, which costs nothing to
; read and is the same on every volume - so the copy of a package on the system
; disk and the copy on the apps disk are ONE row. Measured over the six shipped
; 360KB disks: 53 package copies, 29 distinct keys, 24 copies collapsed and no
; false merge (docs/plans/ICON-IDENTITY-PLAN.md 4). A CONTENT HASH was refused
; because it costs the very sector read SPEC.md 54.7's cache exists to avoid,
; and an id in the .o88 header because SPEC.md 20.2 fills all 32 bytes.
;
; Two entry kinds never take a row at all. A FOLDER references ICO_R_FOLDER,
; the built-in body in `.text`, which is why a DOS game directory - LEMMINGS 68
; entries, F15 66, TD1 41 - costs the store NOTHING. And a DOCUMENT's composed
; body (SPEC.md 54.3) is a pure function of its APP SLOT, so its key is a
; synthetic one and every document of one association shares a row.
;
; SIZED FOR THE MACHINE AND NOT FOR A VOLUME. Distinct package icons demandable
; at once, measured: 9 with the system disk alone, 26 with system + apps, 29
; with all six mounted, plus at most ASSOC_NAPP composed bodies. The file's own
; cap (ASC_NAPP) stays 32 because that is a VOLUME's question and the busiest
; holds 15.
ICO_R_NAME  equ 0               ; WHAT NAMES THE PACKAGE...
%ifdef OS88_ASSOC
ICO_R_SIZE  equ 8               ; ...the 8-BYTE SPACE-PADDED STEM on this
ICO_KEY     equ 10              ; kernel, which is SPEC.md 54.2's own shape -
                                ; the shape `ASSOC.DAT` stores and
                                ; `assoc_stem_of` answers - and the low word
                                ; of the size beside it.
                                ;
                                ; **IT LOSES NO IDENTITY.** A key is built for
                                ; a TYPE-1 entry and for nothing else
                                ; (`ico_ref_try` asks the type first), and
                                ; every package is a `.O88` (SPEC.md 20.1) -
                                ; so `<stem>` and `<stem>.O88` name exactly
                                ; the same set and the four extension bytes
                                ; carry no information at all.
                                ;
                                ; What it buys is that the two builders AGREE
                                ; BY CONSTRUCTION rather than by composition:
                                ; `ico_key_stem` copies the cache row's eight
                                ; bytes verbatim where it used to rebuild
                                ; `<STEM>.O88` and NUL-pad it, and
                                ; `ico_key_of` takes `assoc_stem_of`'s answer,
                                ; which is the same eight bytes from the other
                                ; end. 121 bytes of key builder against 84,
                                ; and ICO_ROW 86 -> 82 takes ICO_KB from 5 to
                                ; 4 - a KILOBYTE off a claim that stands
                                ; in front of a DOS program
%else                           ; ...and the 12-byte 8.3 NAME as SPEC.md 19.1
ICO_R_SIZE  equ 12              ; staged it on kern_small, which has no
ICO_KEY     equ 14              ; `ASSOC.DAT` (SPEC.md 54.0) and so ONE key
                                ; builder, nothing to agree with, and no
                                ; `assoc_stem_of` to call: measured, the stem
                                ; walk it would have to grow for itself is
                                ; **45 bytes against 22**, so the same change
                                ; that is worth 37 on the machine with memory
                                ; costs 23 on the machine with 128KB. That is
                                ; CLAUDE.md's own rule about `gfx_points`,
                                ; one feature along: the answer may differ per
                                ; build, and here it does
%endif
ICO_R_BODY  equ ICO_KEY         ; ...and THE BODY STRAIGHT BEHIND IT. It was
                                ; 16, two pad bytes past a 14-byte key, and
                                ; the only alignment that binds here is
                                ; dsk_copy_seg_x's `rep movsw` - which wants
                                ; an even offset, and ICO_KEY is one. Two
                                ; bytes a row, and one `add` in ico_add, which
                                ; now walks on from where the key left DI
%ifdef OS88_ASSOC
ICO_R_GLYPH equ ICO_R_BODY + DSK_ICO_SIZE   ; ...AND THE 8-BYTE SHIPPED GLYPH
ICO_ROW     equ ICO_R_GLYPH + 8 ; (SPEC.md 54.3.2), which is here because
                                ; SPEC.md
                                ; 54.7.4 freed the cache's claim: the glyph a
                                ; package SHIPS used to be read off the cache
                                ; ROW at a hit, and a hit has no row now. It
                                ; is not derivable from the body either -
                                ; that is the whole point of 54.3.2, the
                                ; reduction of a CRT icon being an empty
                                ; block - so a store that carried only the
                                ; body would answer a hit with the reduction
                                ; and DOWNGRADE a slot the seed had resolved.
                                ; 8 bytes x 60 rows = 480, against the 5,120
                                ; the cache's claim gives back
%if ASC_ROWGLY - ASC_ROWICO != ICO_R_GLYPH - ICO_R_BODY
%error "asc_gly_pair walks an ASSOC.DAT row and a store row with ONE body of \
code: the body-to-glyph delta has to be the same in both"
%endif
%else                           ; ...and kern_small has no glyphs at all
ICO_ROW     equ ICO_R_BODY + DSK_ICO_SIZE   ; (SPEC.md 54.0), so it carries no
%endif                          ; column for them
%ifdef OS88_ASSOC
; THE CAPTURE (SPEC.md 54.7.6.2): the harvest keeps in the store's claim the
; one thing an ASSOC.DAT row needs that the store does not hold - a declaring
; package's association block - so the flush never reads a package a second
; time for it. It sits at the HEAD of the claim and the rows follow it, so
; the claim can grow off its end (SPEC.md 25.9.6) without the capture moving.
ICO_CAP      equ 0              ; assoc.inc's asc_learn adds NOTHING for it
ICO_CAP_MAX  equ 11                 ; records: one action's worth. HOW MANY
                                    ; are held is [ico_capn], beside [ico_n],
                                    ; so the two words that empty the store
                                    ; empty the capture too
ICO_CAP_RSZ  equ 17                 ; a RECORD: the store row it is for, then
                                    ; the header's 16-byte block - one stride,
                                    ; so a record is one `mul` and its row byte
                                    ; one `stosb` (kernel size pass 13: it was
                                    ; a row array and a 16-byte record array)
ICO_RBASE    equ (ICO_CAP + ICO_CAP_MAX * ICO_CAP_RSZ + 1) & ~1
                                    ; ...and row 0, EVEN: dsk_copy_seg_x's
                                    ; `rep movsw` is the one alignment that
                                    ; binds here, and ICO_ROW is even too
; THE STORE GROWS (SPEC.md 25.9.6). It is claimed at ICO_KB and taken up a
; kilobyte at a time by mem_regrow when a body finds it full - so a machine
; with a few programs pays for a few, and an install of everything pays for
; everything. ICO_NROW is the FIRST claim's rows and [ico_max] the current
; claim's; ICO_KBMAX keeps a row number a byte with 0xFE/0xFF free, and
; `div bl`'s quotient inside AL: (20 x 1024 - 188) / 82 = 247.
ICO_KB       equ 5
ICO_KBMAX    equ 20
ICO_NROW     equ (ICO_KB * 1024 - ICO_RBASE) / ICO_ROW
%if (ICO_KBMAX * 1024 - ICO_RBASE) / ICO_ROW > 253
  %error "the icon store's largest claim holds more rows than a row byte can name (0xFE and 0xFF are ICO_R_FOLDER and ICO_R_NONE)"
%endif
%else
ICO_RBASE   equ 0               ; kern_small: no capture, and a FIXED store -
ICO_NROW    equ 24              ; SPEC.md 51.0 leaves this kernel no
                                ; driver-backed volume and fewer packages,
                                ; and its diet spends no byte on growing it
ICO_KB      equ (ICO_NROW*ICO_ROW + 1023) / 1024
%endif

ICO_R_FOLDER equ 0xFE           ; not a row: the built-in folder body
ICO_R_NONE   equ 0xFF           ; ...and SPEC.md 25's generic icon

; -----------------------------------------------------------------------------
; ico_need - the store's claim, made on the first body that wants one
; out:      CF = 0 and ES = the claim; CF = 1 = no store, every lookup misses
; clobbers: ES (an output) and the flags
;
; LAZY on purpose: a machine that never opens a Disk window never claims it,
; and a refusal is the documented fallback rather than an error - every entry
; then references ICO_R_NONE and draws the generic icon (SPEC.md 25).
; -----------------------------------------------------------------------------
ico_need:
    push ax
    push bx
    push dx
    mov dx, [ico_seg]
    or dx, dx
    jnz .have
    mov ax, ICO_KB
    mov bx, MEM_P_ICO
    call mem_claim_x
    jc .out                     ; CF = 1 is the refusal, as it arrives
    mov [ico_seg], dx
%ifdef OS88_ASSOC
    mov word [ico_max], ICO_NROW | (ICO_KB << 8)    ; ...and [ico_kb] with it:
                                ; a shed leaves both describing the claim it
                                ; took, so every fresh claim says its own size
%endif
                                ; ([ico_n] is ALREADY 0 here on both kernels:
                                ; .bss starts zeroed, and ico_demote, the only
                                ; thing that zeroes [ico_seg], zeroes the WORD
                                ; [ico_n] - and so [ico_capn], the capture's
                                ; count (SPEC.md 54.7.6.2) - in the same
                                ; breath. Kernel size pass 13 dropped the store)
%ifdef OS88_COMPACT             ; (kern_small: nothing moves, SPEC.md 66.0)
    mov ax, ico_reloc           ; ...and a refusal here only PINS it, which is
    call mem_movable_x          ; a compaction that achieves less rather than
                                ; anything wrong (SPEC.md 66.2). BX is still
                                ; MEM_P_ICO and DX the claim: mem_claim keeps
                                ; every register but DX, and mem_movable
                                ; clobbers nothing but the flags (kernel size
                                ; pass 15: -5, the tag and the bank)
%endif
.have:
    mov es, dx
    clc
.out:
%ifdef OS88_DRIVERS
    jmp dsk_fatw_drop.out       ; its `pop dx / bx / ax / ret` is this one's,
%else                           ; three bytes for four (kernel size pass 21;
    pop dx                      ; kern_small has no dsk_fatw_drop)
    pop bx
    pop ax
    ret
%endif

; -----------------------------------------------------------------------------
; ico_demote - the shed took the machine-wide icon store (SPEC.md 25.9.5)
; out: nothing; DI is spent and so are the flags. **THAT IS THE CALLER'S
;      CONTRACT AND NOT A RELAXATION OF IT**: the only way in is
;      `mem_pg_forget`'s `.ico` arm, and that routine brackets every demoter
;      arm with its own `pushf` and `push ax / bx / cx / si` - so banking any
;      of those again here restores values its `.out` restores a second time
;
; `mem_pg_forget`'s `.ico` arm, `dsk_fatw_demote`'s twin and `fmv_demote`'s:
; this claim has MORE NAMING WORDS THAN THE PROTOCOL CARRIES, so the holder
; is handed the owner and clears them itself.
;
; **THE COUNT IS THE ONE THAT WAS MISSED.** The protocol zeroes `[ico_seg]`
; alone, and `[ico_n]` sits beside it saying how many rows the store holds -
; so after a shed the store was gone and still claiming to hold 28 bodies.
; That is not cosmetic: SPEC.md 54.7.4 put a second half on `asc_use`'s
; re-entry compare *for exactly this case* - `cmp byte [ico_n], 0`, so that a
; stamp still vouching for the volume cannot make the next mount skip the
; three-sector `ASSOC.DAT` re-read - and the byte it reads was never cleared,
; so the guard could not fire. The mount skipped the one read and then paid a
; sector per package instead, ~400 ms of `int 13h` each on the target machine.
; `ico_need` does zero it, but not until the first body the harvest wants,
; which is AFTER `asc_use` has already declined.
;
; And the reference bytes are the other half: every listing in the machine
; holds row numbers into what just went, which is `fmv_icostale`'s business.
; -----------------------------------------------------------------------------
ico_demote:
    xor ax, ax                  ; NEITHER A FRAME NOR A `pushf` HERE - see the
    mov [ico_seg], ax           ; header: `mem_pg_forget` has banked the lot,
%ifdef OS88_ASSOC               ; AX included (fmv_icostale's own contract)
    mov [ico_n], ax             ; (A WORD: [ico_capn] goes with the store,
%else                           ; SPEC.md 54.7.6.2)
    mov [ico_n], al
%endif
    jmp fmv_icostale            ; already. And `fmv_icostale` ENDS IN A `ret`
                                ; whose caller is this routine's caller, so it
                                ; IS this routine's epilogue and the tail jump
                                ; is the whole of it. Both are `.cold`, so the
                                ; jump is near (SPEC.md 2.6); `fmv_icostale`
                                ; is a plain callable routine and not a
                                ; continuation, which is what SPEC.md
                                ; 22.3.0.1 rule 3 makes the difference about

; -----------------------------------------------------------------------------
; ico_find - which row holds ico_keyb's key? (module internal)
; in:       ico_keyb holds the key (ico_key_of, ico_key_stem or ico_key_doc)
; out:      CF = 0 and AL = the row; CF = 1 = not stored
; clobbers: AL (an output) and the flags
;
; **THE KEY IS ALWAYS ico_keyb, so it is not an argument.** It was SI, with a
; nine-byte `ico_have` in front of it whose whole body was `mov si, ico_keyb`,
; and `ico_put` and the absorb each writing that same load before their own
; `ico_add`. Three loads of one constant for a routine no caller can pass
; anything else to - the key builders write THERE and nowhere else.
;
; TWO OTHER THINGS CAME OUT WITH IT. `[ico_n]` is compared in place rather
; than staged into DL, which deletes the load AND the DX the load had to be
; preserved in; and a full `repe cmpsb` that ends EQUAL leaves CF = 0 from its
; own last compare, so the hit arm needs no `clc` and no jump over the miss.
; -----------------------------------------------------------------------------
ico_find:
    push di
    push es
    call ico_scan
    pop es
    pop di
    ret

; -----------------------------------------------------------------------------
; ico_scan - ...and WHERE it is, which ico_add wants and nobody else does
; in:       ico_keyb holds the key
; out:      CF = 0 and AL = the row, with ES:DI standing ON it;
;           CF = 1 and AL = [ico_n], ES:DI standing on the first FREE row -
;           which is past the end when the store is full, so `cmp al,
;           ICO_NROW` is the whole of that test. With NO store at all AL is
;           0xFF and ES:DI mean nothing, and the same compare refuses that too
; clobbers: AL, ES and DI (outputs) and the flags
;
; **ico_add RE-DERIVED ALL THREE OF THESE.** It called `ico_need` a second
; time, read `[ico_n]` a second time and ran `ico_rowoff` over it - when the
; scan that had just missed ended standing exactly on the row it was about to
; take. The walk is the same walk; only the two answers past AL were being
; thrown away.
; -----------------------------------------------------------------------------
ico_scan:
    push cx
    push si
    call ico_need
    jc .nostore
    xor al, al
%if ICO_RBASE
    mov di, ICO_RBASE           ; row 0 is past the capture (SPEC.md 25.9.6)
%else
    xor di, di
%endif
    mov si, ico_keyb
    cld                         ; ...ONCE, not per row: nothing below sets DF
.row:
    cmp al, [ico_n]
    jae .no
    push si
    push di
    mov cx, ICO_KEY
    repe cmpsb                  ; DS:SI is the key, ES:DI the row - DS is the
    pop di                      ; kernel segment (SPEC.md 1) and ES the claim
    pop si
    je .out                     ; ...and CF = 0 already, from the compare that
    add di, ICO_ROW             ; made them equal. `pop` writes no flag
    inc al
    jmp short .row
.nostore:
    mov al, 0xFF                ; no claim: past ICO_NROW, so the "is it full"
.no:                            ; test refuses this without a second question
    stc
.out:
    pop si
    pop cx
    ret

; -----------------------------------------------------------------------------
; ico_rowoff - DI = row AL's offset in the claim (module internal)
; in:       AL = the row
; out:      DI = its offset; clobbers DI and the flags
;
; **THE 8-BIT MULTIPLY, NOT A SHIFT LADDER.** It was three shifts and two adds
; keyed on ICO_ROW's value - which meant a `%if` arm per row width, and 80 and
; 88 needed different ones. `mul ah` takes ANY width in two bytes: 9 bytes
; against 23, and the product cannot leave AX because the store's widest row
; is ICO_NROW-1 = 59 of them (4,838, and 255 x 88 would still fit). The
; 8088 prices `mul r8` at ~70 clocks against the ladder's ~50, and this is
; called once per icon RESOLVED - 32 of them on a full listing, so 0.2 ms of
; a repaint that spends 71 ms on one row of text (PERFORMANCE.md part 2).
; assoc.inc's asc_row already uses this form and says so in as many words.
; -----------------------------------------------------------------------------
; (written at ico_body, its one caller: kernel size pass 17)

%ifdef OS88_ASSOC
; -----------------------------------------------------------------------------
; ico_glyph_put - a row's SHIPPED glyph, from wherever it was read
; in:       AL = the row, DX:SI -> eight glyph bytes
; out:      nothing (all registers preserved)
;
; Separate from ico_add rather than a fifth argument to it, because the two
; have different sources and only sometimes both: a body comes off a package
; header or a cache row, a glyph only off a version 2 cache row or a v3 image
; that ships one. A row whose glyph is never put keeps the zeros ico_add
; wrote, which is exactly SPEC.md 54.2's unresolved sentinel.
; -----------------------------------------------------------------------------
ico_glyph_put:
    call kentc_di               ; KENT: push ax..di
    push es
    call ico_body               ; ...WHICH IS THIS ROUTINE'S OWN ADDRESSING,
    jc .out                     ; and it was written out a second time here:
    add di, ICO_R_GLYPH - ICO_R_BODY    ; the claim, the stale-row guard and
    mov cx, 8                   ; the row offset are three things `ico_body`
    call dsk_copy_seg_es        ; already does, and the glyph is a fixed
                                ; distance past what it answers. DX = source
.out:                           ; segment, AX = the claim
    pop es
    jmp kretc_di

%endif                          ; OS88_ASSOC

; -----------------------------------------------------------------------------
; ico_add - store a body under ico_keyb's key, or find the row that has it
; in:       ico_keyb holds the key, DX = the body's segment, BX = its offset
; out:      CF = 0 and AL = the row; CF = 1 = no store, or it is full
; clobbers: AL (an output) and the flags
; -----------------------------------------------------------------------------
ico_add:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    call ico_scan               ; IDEMPOTENT: the second copy of a package is
    jnc .fin                    ; the same row, which is the whole point - and
                                ; a MISS leaves ES:DI standing on the row this
                                ; would take, which is the whole of why the
                                ; claim, the count and the row offset are not
                                ; asked for again here
%ifdef OS88_ASSOC
    cmp al, [ico_max]
    jb .room                    ; full, or no store at all (AL = 0xFF, which
                                ; no claim's [ico_max] reaches): GROW it
                                ; (SPEC.md 25.9.6), and a refusal is SPEC.md
                                ; 25's generic icon - the caller reads CF=1
                                ; as exactly that. ES is the grown claim and
                                ; DI is where it was: rows never move inside
                                ; it, which is why the capture went first.
    ; --- ico_grow, INLINE (its one caller; kernel size pass 15): take the
    ; full store up a kilobyte. mem_regrow is the whole of it: in place when
    ; the run above is free, else a new block and a copy. NOTHING ELSE MOVES
    ; OR GOES - it compacts nothing, and it sheds only what ranks strictly
    ; below the claim, which for MEM_PG_TRIV is nothing at all - so the
    ; harvest and asc_seed, which hold other claims' segments across an
    ; ico_add, hold good ones. A row's OFFSET never changes; only the base
    ; can, and [ico_seg] is re-read by everything that names it. BX and DX
    ; are this routine's inputs (the body), so they are banked; the row
    ; rides in CX, which .fin restores
    push bx
    push dx
    xchg ax, cx                 ; CL = the row
    mov dx, [ico_seg]
    mov al, [ico_kb]
    cmp al, ICO_KBMAX           ; CF = 1 below the ceiling...
    cmc                         ; ...and CF = 1 AT it, the refusal
    jc .gout
    or dx, dx
    stc
    jz .gout                    ; no store: nothing to grow
    inc ax
    cbw                         ; AX = the new size in KB (<= ICO_KBMAX)
    mov bx, MEM_P_ICO
    call mem_regrow             ; DX = the base now; AX kept
    jc .gout
    mov [ico_seg], dx
    mov es, dx
    mov [ico_kb], al
    xchg ah, al                 ; AX = KB x 256 (AH was 0)...
    shl ax, 1
    shl ax, 1                   ; ...x 4 = the claim's bytes (<= 20,480)
    sub ax, ICO_RBASE
    mov bl, ICO_ROW
    div bl                      ; AL = the rows it holds (ICO_KBMAX keeps it
    mov [ico_max], al           ; a byte)
    clc                         ; (`div` leaves the flags undefined)
.gout:
    xchg ax, cx                 ; the row back (`xchg` writes no flag)
    pop dx
    pop bx
    jc .fin                     ; CF = 1 is the refusal already (kernel size
.room:                          ; pass 15: no `stc` of its own on this arm)
%else
    cmp al, ICO_NROW
    jae .no
%endif
    push ax
    mov si, ico_keyb
    mov cx, ICO_KEY
    cld
    rep movsb                   ; the KEY, DS:SI -> ES:DI
%if ICO_R_BODY != ICO_KEY
    add di, ICO_R_BODY - ICO_KEY
%endif                          ; ...AND DI IS ALREADY THERE: `rep movsb` left
                                ; it ICO_KEY along and the body starts at
                                ; ICO_KEY, so no row base is re-derived and no
                                ; `add` is emitted. The `%if` is what keeps
                                ; that true if the layout ever gains a pad
    mov si, bx                  ; ...then the BODY, out of its own segment
    mov cx, DSK_ICO_SIZE
    call dsk_copy_seg_es        ; DX = source segment, AX = the claim
%ifdef OS88_ASSOC
    add di, DSK_ICO_SIZE        ; ...and the glyph column CLEARED - STRAIGHT
    mov cx, 8                   ; PAST THE BODY, dsk_copy_seg_x having
    xor al, al                  ; preserved DI - because mem_claim does not
    rep stosb                   ; clear the block and an UNRESOLVED glyph is
                                ; all-zero by definition (SPEC.md 54.2):
                                ; whatever the heap handed out last would
                                ; otherwise read as a shipped one. ES:DI is
                                ; the claim and DF is clear from the `cld`
                                ; above, so it is a string store - and the
                                ; `xor` has cleared CF, which is the success
                                ; answer below (`inc` leaves CF alone)
%else
    clc
%endif
    pop ax
    inc byte [ico_n]
%ifndef OS88_ASSOC
    jmp short .fin              ; (kern_small's `jae` arrives with CF = 0)
.no:
    stc
%endif
.fin:
    jmp dskw_find.out           ; the same six pops (a pop writes no flag)

; -----------------------------------------------------------------------------
; ico_body - where row AL's body lives
; in:       AL = the row
; out:      CF = 0, ES = the claim and DI = the body's offset in it;
;           CF = 1 = no store
; clobbers: ES and DI (outputs) and the flags
; -----------------------------------------------------------------------------
ico_body:
    call ico_need
    jc .out
    cmp al, [ico_n]             ; **A STALE REFERENCE AFTER A SHED** (SPEC.md
    cmc                         ; 50.6): the claim is purgeable, so a listing
    jc .out                     ; staged before it went holds row numbers that
    push ax                     ; no longer exist - and ico_need has just
    mov ah, ICO_ROW             ; re-claimed an EMPTY store, where row N's
    mul ah                      ; (ico_rowoff, written at its one call with
    add ax, ICO_RBASE + ICO_R_BODY  ; the body's add folded in: pass 17)
    mov di, ax
    pop ax
                                ; offset is 64 bytes of whatever the heap
.out:                           ; handed out. CF=1 draws the generic icon,
    ret                         ; which is what every other refusal here
                                ; already means - and the compare ALREADY
                                ; answers it: `cmp` borrows when the row is in
                                ; range, so one `cmc` is the arm that was a
                                ; branch, a `stc` and a jump. (The add's CF
                                ; is the success answer: a row's offset
                                ; cannot carry out of 16 bits)

section .text                   ; ...AND THE KERNEL SEGMENT FOR BOTH OF THESE
                                ; (SPEC.md 2.6 rule 1 for the data, and
                                ; SPEC.md 66.2 for the proc)
; -----------------------------------------------------------------------------
; ico_reloc - the store is MOVABLE (SPEC.md 66.2)
;
; **IT HAS TO BE IN `.text` AND IT WAS IN `.cold`.** mem_compact loads
; `[ss:si+MC_RLOC]` into BP and calls it THROUGH THE OWNER'S SEGMENT, which for
; a MEM_K_* tag is the kernel's - so a COLD_SEG offset called there lands on
; whatever kernel code happens to sit at that offset. Silent, and only on a
; compaction: `tests/regpin.py` caught it as *"the pass moved nothing"*, which
; is what a jump into the middle of an unrelated routine looks like from
; outside. assoc.inc's asc_reloc is in `.text` for exactly this reason.
; -----------------------------------------------------------------------------
%ifdef OS88_COMPACT
%ifdef KERN_MEGA                ; kern_mega alone keeps the proc: its
ico_reloc:                      ; mem_hicaches_f swaps [ico_seg] for a pool
    cmp bx, [ico_seg]           ; SELECTOR, which a table row must not compare.
    jne .out                    ; Elsewhere the word is a mem_rr_tab row
    mov [ico_seg], dx           ; (memory.inc, kernel size pass 14) - exact:
.out:                           ; the store is never freed but by a shed, and
    ret                         ; ico_demote zeroes the word in that same
%else                           ; protocol
ico_reloc   equ mem_rr_none   ; (its PARITY PAD went in kernel size pass
%endif                          ; 15: sc_reloc's odd 5, after it, evens
%endif                          ; `.text` out again)

%ifdef OS88_IMG
%ifdef OS88_COMPACT
; -----------------------------------------------------------------------------
; img_reloc - a MOUNTED IMAGE's run table moved (NO-PINNING-PLAN K2, SPEC.md
; 18.101): every live image row naming the old base names the new one. In
; `.text` for ico_reloc's reason above. IMG_DVSEG is the one word that names
; the claim between operations; DISKOPS.DRV's [clo_mseg] is re-read from it at
; the start of each, and while an operation or a transfer holds the segment
; [mem_pinimg] keeps it still, so this is the whole of the move.
; -----------------------------------------------------------------------------
img_reloc:                      ; (SI and CX are ours to spend:
    mov si, dsk_vtab + IMG_DVSEG    ; mem_reloc_call banks every register,
    mov cx, DVOL_MAX            ; SPEC.md 66.3 rule 1 - so a `loop` and not a
.r:                             ; bound, -1, and the parity pad that was here
                                ; goes with it: kernel size pass 14)
                                ; THE CLASS ALONE, dsk_vol_rmv's test: a live
    cmp byte [si+DV_CLASS-IMG_DVSEG], DRVC_IMG  ; row of any other kind never
    jne .n                      ; carries it, and a FREE row that does names a
    cmp [si], bx                ; freed claim - re-pointing it is harmless
    jne .n
    mov [si], dx
.n:
    add si, DV_SIZE
    loop .r
    ret
%endif
%endif

                                ; (ico_seg, the store's claim, is beside
                                ; dsk_rah_seg above: one mem_rr_tab row)
ico_n:      db 0                ; rows in use. It only grows: the store is
                                ; retired by a PURGE and not by a mount, which
                                ; is what makes it machine-wide
%ifdef OS88_ASSOC
ico_capn:   db 0                ; ...and the capture's records (SPEC.md
                                ; 54.7.6.2). RIGHT BEHIND [ico_n]: every
                                ; store that empties the one is a word store
                                ; that empties both
ico_max:    db 0                ; the rows the CURRENT claim holds...
ico_kb:     db 0                ; ...and its KB (SPEC.md 25.9.6). One word,
                                ; written whole by ico_need's claim
%endif
section .cold

; -----------------------------------------------------------------------------
; ico_key_of - bank this entry's identity before the harvest overwrites it
; in:       SI -> the staged 19.1 entry
; out:      ico_keyb holds it; nothing else (all registers preserved)
; -----------------------------------------------------------------------------
ico_key_of:
    call kentc_di               ; nothing out: the ladder's frame (pass 16)
%ifdef OS88_ASSOC
    mov ax, [si+20]             ; the size FIRST, while SI is still the entry
    mov [ico_keyb+ICO_R_SIZE], ax
    call assoc_stem_of          ; ...and SPEC.md 54.2's stem of its name, which
                                ; is `assoc_stemb` and leaves SI alone. THE
                                ; SAME EIGHT BYTES `ico_key_stem` reads out of
                                ; a cache row, which is the whole of why an
                                ; absorbed body and a harvested one land on
                                ; one row
    mov si, di
    mov di, ico_keyb
    call dsk_ncopy8             ; DS:SI -> DS:DI, SPEC.md 4's counted copy
%else
    mov di, ico_keyb
    mov cx, 12                  ; the 8.3 name as 19.1 staged it, NUL-padded
    call dsk_ncopy              ; DS:SI -> DS:DI, THROUGH DS BOTH WAYS and not
                                ; `rep movsb`: ico_keyb is `.bss` and so the
                                ; KERNEL segment, while the harvest runs with
                                ; ES = SS (it does `push ss / pop es` before
                                ; the loop). A string move here wrote twelve
                                ; bytes into `.lowbss` instead - measured, it
                                ; corrupted the very reference array it was
                                ; meant to feed. THAT IS SPEC.md 4's OWN
                                ; COUNTED COPY, which preserves SI as well as
                                ; DI - so the entry is still addressable below
                                ; and this routine banks SI not at all, where
                                ; the hand-rolled loop had to and got the pop
                                ; order wrong once doing it
    mov ax, [si+20]
    mov [ico_keyb+ICO_R_SIZE], ax
%endif
    jmp kretc_di

%ifdef OS88_ASSOC               ; kern_small composes no document icon at all
                                ; (SPEC.md 54.0), so its only caller is out
; -----------------------------------------------------------------------------
; ico_key_doc - the SYNTHETIC key a composed document body is stored under
; in:       AL = the app slot it was composed from
; out:      ico_keyb holds it; nothing else (all registers preserved)
;
; A real SPEC.md 19.1 name is a NUL-terminated 8.3 of printable characters, so
; a leading 0xFF cannot collide with one.
; -----------------------------------------------------------------------------
ico_key_doc:
    call kentc_di               ; KENT: push ax..di, DX only for kretc_di's
                                ; rung
    mov byte [ico_keyb], 0xFF
    mov [ico_keyb+1], al
    mov bl, al                  ; ...AND THE GLYPH IT COMPOSED FROM, which is
    call assoc_glyph_di         ; the half that was missing (BH is zeroed
                                ; there, so BL alone is enough). The body this
                                ; key names is assoc_compose's OUTPUT, so it is
                                ; derived from state that MOVES - the baked
                                ; table, the seed, a hit and a harvest all
                                ; write assoc_glyph - and a row keyed on the
                                ; SLOT alone goes on answering with the
                                ; picture composed from whatever the glyph
                                ; used to be. SPEC.md 54.7.3's own complaint,
                                ; one layer along: a slot assoc_app_new
                                ; created UNRESOLVED composes the bare page,
                                ; and without this the documents of that
                                ; association keep drawing it for the rest of
                                ; the session even after the folder their
                                ; program lives in is browsed. Keyed on the
                                ; glyph, a changed glyph is simply a different
                                ; row and the stale one is never asked for
                                ; again - it costs a row rather than a wrong
                                ; picture, and the shed reclaims it.
                                ;
                                ; WHERE a slot's glyph lives is
                                ; `assoc_glyph_di`'s question, and it was
                                ; asked again here, shift and all; the copy is
                                ; SPEC.md 4's counted one, which is DS to DS
                                ; and so right for a harvest running with
                                ; ES = SS
    mov si, di
    mov di, ico_keyb+2
    call dsk_ncopy8
%if ICO_KEY > 10
    xor ax, ax                  ; ...and the tail, to the end of the key: a
    mov [ico_keyb+10], ax       ; composed body reports no size, and two word
    mov [ico_keyb+12], ax       ; stores are shorter than the loop that was
%endif                          ; here - which needed no string op either, for
                                ; the ES = SS reason above. AND THERE IS NO
                                ; TAIL on a 10-byte key: 0xFF, the slot and
                                ; eight glyph bytes ARE the whole of it
    jmp kretc_di
%endif                          ; OS88_ASSOC

%ifdef OS88_ASSOC               ; its only caller is asc_row_take, and kern_small
                                ; has no ASSOC.DAT to absorb (SPEC.md 54.0)
; -----------------------------------------------------------------------------
; ico_key_stem - the key an ASSOC.DAT row's body is stored under (SPEC.md 25.9.4)
; in:       ES:SI -> the row's 8-byte space-padded stem, DX = the size it
;           reports
; out:      ico_keyb holds it; nothing else (all registers preserved)
;
; THE SAME TWELVE BYTES ico_key_of BUILDS, composed from the other end, and
; that identity is the whole of why ASSOC.DAT's buffer can be given back. A
; row names a package by STEM (SPEC.md 54.2) and every package is a `.O88`
; (20.1), so `<STEM>.O88` NUL-padded to twelve is exactly what the listing
; will ask with when it reaches that entry. Composing it means an ABSORBED
; body and a HARVESTED one land on one row and answer one another's lookups -
; where a second key shape would have made them two rows holding one picture,
; which is the duplication this whole design is against.
; -----------------------------------------------------------------------------
ico_key_stem:
    push cx
    push si
    push di
    mov di, ico_keyb
    call assoc_stage8           ; ES:SI -> DS:DI, SPEC.md 20.2's staging idiom.
                                ; VERBATIM, where this used to walk the stem to
                                ; its first space, write `.O88` after it and
                                ; NUL-pad the rest to the size word - a
                                ; reconstruction of what `ico_key_of` would
                                ; build, which had to be got exactly right or
                                ; the two keys for one package differed in
                                ; their tail and the cache silently did not
                                ; work. Both sides copy the same eight bytes
                                ; now, so there is nothing left to get wrong
    mov [ico_keyb+ICO_R_SIZE], dx
    jmp dsk_ncopy.pdi           ; ...and dsk_ncopy's `pop di / si / cx / ret`
                                ; is this one's (kernel size pass 21, -1)
%endif                          ; OS88_ASSOC

; -----------------------------------------------------------------------------
; ico_ref_set - entry AX references body BL (module internal)
; in:       AX = entry index, BL = a row, ICO_R_FOLDER or ICO_R_NONE
; out:      nothing (all registers preserved)
; -----------------------------------------------------------------------------
ico_ref_set:
    push si
    push es
    mov si, ax
    add si, [dsk_ioff]          ; THE INDEX FOLLOWS THE LISTING into whatever
    mov es, [dsk_dseg]          ; store the caller supplied (13.1). It was
    mov [es:si], bl             ; `[ss:si+dsk_icoix]` while every listing was
    pop es                      ; in `.lowbss`; the entries and their
    pop si                      ; reference bytes are one block now, so the
    ret                         ; two halves cannot name different segments

; -----------------------------------------------------------------------------
; ico_put - store this entry's body and record the reference
; in:       AX = entry index, DX = the body's segment, BX = its offset,
;           ico_keyb = the key
; out:      AL = the row it took, or ICO_R_NONE; clobbers AX
;
; THE ROW IS AN OUTPUT because a caller may have more to say about this
; package than its body - the 8-byte glyph it SHIPS (SPEC.md 54.3.2) - and
; nothing else here can tell it which row to say it about.
;
; AX is pushed LAST so it pops FIRST, after ico_add's answer has been banked
; into BL - the entry index and the row number both want AL, and unwinding in
; the other order silently stores the index as the reference.
; -----------------------------------------------------------------------------
ico_put:
    push bx                     ; TWO REGISTERS, where it banked six: `ico_add`
    push ax                     ; clobbers AL alone and `ico_ref_set` nothing
                                ; at all, so CX, DX, SI and DI were pushed and
                                ; popped here against callees that already
                                ; promise them
    call ico_add                ; DX:BX is the body, and ico_keyb the key
    mov bl, ICO_R_NONE
    jc .set                     ; no store, or full: SPEC.md 25's generic icon
    mov bl, al
.set:
    pop ax                      ; ...the entry index, and AL is free again
    call ico_ref_set
    mov al, bl                  ; ...and the row is what the caller is told
    pop bx
    ret

; -----------------------------------------------------------------------------
; ico_ref_try - settle entry DX's reference WITHOUT reading a sector
; in:       DX = the entry index, SI -> its staged SPEC.md 19.1 entry
; out:      CF = 0 = the reference is set and this entry is done;
;           CF = 1 = a package whose body is NOT in the store, so the caller
;           reads its first sector or gives the entry up
; clobbers: AL and the flags
;
; **THE MOUNT HAS TWO ICON PASSES AND THIS IS THE HALF THEY SHARE.** Step 4
; walks a real volume and step 4a' a REDIRECTED one (SPEC.md 62.9.2.1), and
; the classification in front of both is identical to the instruction: bank
; the identity before `.h_read` can stage a package header over it, send a
; folder to the built-in body in `.text`, leave a document to pass 4b, and
; spend a store hit. They differed only in what a MISS means - a sector read
; on one pass, nothing at all on the other - which is exactly what a carry
; says, so the second pass ignores it and the first branches on it.
; -----------------------------------------------------------------------------
ico_ref_try:
    push ax
    push bx
    mov ax, [si+16]             ; the type, read ONCE (SPEC.md 19.5)
    cmp ax, 2                   ; a folder or the parent link: the one icon
    jae .folder                 ; that is not harvested off the disk but is
    dec ax                      ; built in. Below it, 1 is a package and 0 a
    jnz .done                   ; document, whose blank slot already IS
                                ; SPEC.md 25's generic icon and which pass 4b
                                ; may compose over - and `dec` is one byte
                                ; where a second `cmp` is four
    call ico_key_of             ; BANK ITS IDENTITY NOW (SPEC.md 25.9):
                                ; .h_read stages the package's own header over
                                ; dsk_ent, so this is the last moment the name
                                ; is here - and AFTER the type tests, not in
                                ; front of them: it is the PACKAGE arm that
                                ; needs it, and a DOS directory of 68 entries
                                ; with no package in it was banking twelve
                                ; bytes and a size word sixty-eight times for
                                ; nobody
    call ico_find               ; already in the store (SPEC.md 25.9)? -
    jc .out                     ; absorbed from this volume's ASSOC.DAT
                                ; (54.7.4), or harvested on an earlier mount,
                                ; or the same package on a disk already
                                ; browsed. Then it costs NO sector read, and
                                ; that is BOTH kernels now: the question is
                                ; the store's and kern_small has a store
%ifdef OS88_ASSOC
    call asc_take_x             ; ...and the location and glyph the read would
%endif                          ; have given (54.7)
    mov bl, al
    SKIPF2                      ; (test ax, imm16 over the mov bl: BL kept, and
.folder:                        ; no flag is read at .set - pass 15)                        ; every folder REFERENCES the built-in body,
    mov bl, ICO_R_FOLDER        ; which is already in `.text` - so it takes no
.set:                           ; row, no copy and no byte of the store, and a
    mov ax, dx                  ; DOS game directory costs it nothing at all
    call ico_ref_set
.done:
    clc
.out:                           ; (a miss arrives with the `jc`'s CF = 1)
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; dsk_ico_stage - stage the body a REFERENCE names into dsk_ico
; in:       AL = a row, ICO_R_FOLDER or ICO_R_NONE
; out:      SI -> dsk_ico, holding 64 bytes (all-zero = no icon)
; clobbers: SI (the output), AX and the flags. AX is not banked: both callers
;           (dsk_get_icon_x, fmv_get_icon) pop their own straight after
;           (kernel hot-paths pass 1, size: -2)
;
; THREE PLACES A BODY CAN BE, which is what the reference byte buys: the
; store's claim, the kernel segment for the one built-in body every folder
; shares, and nowhere at all for the generic icon. It takes a REFERENCE rather
; than an entry index because a WINDOW holds its own reference bytes (SPEC.md
; 22.6.1): a background window's listing may be a volume the global snapshot
; has since replaced, so it answers from its OWN byte and then resolves that
; byte against the one store, which is exactly what makes the store
; machine-wide rather than per volume.
;
; **IT WAS TWO ROUTINES WITH A CARRY BETWEEN THEM** - one answering *where*
; and one *stage it, or blank it* - for a single caller six instructions
; along: a whole frame, a call and a flag to hand over an address.
; -----------------------------------------------------------------------------
%ifdef OS88_IMG
; dsk_ico_img - dsk_ico = a *.IMG's diskette (dsk_img16's runs, SPEC.md
; 18.101.6): dsk_ico_stage's frame and its decoder, for dsk_docpass's IMG arm.
; out: SI -> dsk_ico; AX clobbered, CX DX DI ES kept (kernel size pass 21)
dsk_ico_img:
    push cx
    push dx
    push di
    push es
    mov si, dsk_img16
    jmp short dsk_ico_stage.runs
%endif
dsk_ico_stage:
    push cx
    push dx
    push di
    push es
    cmp al, ICO_R_FOLDER        ; ONE COMPARE FOR BOTH SENTINELS: 0xFE and
    jae .built                  ; 0xFF are the top two values, so everything
    call ico_body               ; below them is a store row
    jc .none
    mov si, di
    mov dx, es
    mov di, dsk_ico             ; (the copy falls in from the row arm now,
    mov cx, DSK_ICO_SIZE        ; .built below it: pass 17, -2)
    mov ax, ds                  ; the kernel's, out of DS (`.cold`: CS is
    call dsk_copy_seg_x         ; COLD_SEG) - a byte under the immediate, and
                                ; kern_mega's writable alias as it stands
                                ; (kernel size pass 18, -1)
    jmp short .out
.built:
    mov si, dsk_folder_ico      ; every folder shares the one built-in body,
    je .runs                    ; and it is RUNS (see dsk_folder_ico); 0xFF,
                                ; SPEC.md 25's generic icon, falls on (`mov`
                                ; writes no flag: kernel size pass 21, -2)
.none:                          ; SPEC.md 25.8: no body, so hand back the
    mov si, dsk_ico_blank       ; all-zero every caller already reads as "no
.runs:                          ; icon" - one run of every row, through the
    push ds                     ; folder's own decoder: each run is a count
    pop es                      ; and a row, stored count times. ES is banked
    mov di, dsk_ico             ; above, and dsk_ico is `.bss`, so DS is its
    cld                         ; segment as well
.run:
    lodsb
    cbw
    xchg ax, cx                 ; CX = the run (a zero one ends the body)
    jcxz .out
    lodsw
    rep stosw
    jmp short .run
.out:
    pop es
    pop di
    pop dx
    pop cx
    mov si, dsk_ico
    ret

; -----------------------------------------------------------------------------
; dsk_get_icon - stage one harvested icon slot in the kernel segment
; in:       AX = entry index (below disk_nfiles)
; out:      SI -> dsk_ico, holding that entry's 64 bytes (all-zero = no icon)
; clobbers: SI (the output), flags
;
; The INDEX form of the routine above, and the whole of the difference: the
; GLOBAL reference array answers for this entry, where a window with a cache
; of its own reads its own byte (SPEC.md 22.6.1) and hands it over directly.
; -----------------------------------------------------------------------------
dsk_get_icon_x:
    push ax
    push es
    mov si, ax
    add si, [dsk_ioff]          ; ...and reads it back out of the same store
    mov ax, [dsk_dseg]          ; (ico_ref_set above), the segment tested in
    mov es, ax                  ; the register it came through (kernel size
    or ax, ax                   ; pass 18, -2: `mov` writes no flag)
    mov al, ICO_R_NONE          ; **NO STORE, NO REFERENCE**: a mount with no
    jz .none                    ; destination built no listing, so there is
                                ; nothing to have a reference IN - and the
    mov al, [es:si]             ; segment this would read is 0, which is the
.none:                          ; interrupt vector table drawn as an icon
    pop es
    call dsk_ico_stage
    pop ax
    ret
%endif                          ; DSK_WANT_ICONS

; =============================================================================
; Far entries (SPEC.md 2.6): the resident thunks in kernel.asm far-call these,
; and these near-call the bodies above, so every routine here keeps its
; ordinary near `ret`.
; =============================================================================
dkf_dsk_batch_begin: call dsk_batch_begin_x
                 retf
dkf_dsk_chdir:       call dsk_chdir_x
                 retf
dkf_dsk_chdir_q:     call dsk_chdir_q_x
                 retf
dkf_dsk_copy_seg:    call dsk_copy_seg_x
                 retf
%if %isdef(KD_BUILD) || %isdef(KERN_BIG) ; kern_dos's (kerndos/kdentry.inc)
dkf_dsk_vol_fixed:   call dsk_vol_fixed_x    ; and STIKMENU.DRV's (stm_isfixed,
                 retf                        ; kern_big): kern_small has no
%endif                                       ; caller (kernel size pass 13)
; (dkf_dsk_vol_slot went in kernel size pass 13: desk_init, its one caller,
; is boot-only and reaches dsk_vol_slot_x through wm_cbd with BP, which kmain
; holds nothing in)


; =============================================================================
; PARKING THE HEADS ON THE WAY OUT (SPEC.md 18.100)
;
; `int 19h` RESETS NO HARDWARE, and §18.97's probe decides on a LEVEL READ of
; the drive's own TRACK 0 line - so the next boot reads the head where this
; session left it. A session that touched drive B: leaves it off track 0, the
; probe's one-instruction fast path is missed on every restart after that, and
; a head parked above cylinder 77 hands the probe the exact ST0 signature
; §18.97.4 retires a drive on. §18.97.4 recorded that as a warm-restart
; property and fixed the READ; this fixes the STATE, one step earlier.
;
; It is the ROM's own `int 13h AH=00h` - RESET DISK SYSTEM, which recalibrates
; the head to track 0 - once per claimed unit. The BIOS does the handshake,
; the wait and the retry; this reads no result, because the `int 19h` two
; instructions along resets the FDC whatever state it is left in. Verified to
; move the head from `ST3 = 29` (TRK0 clear) to `39` (set) on BOTH the field
; GLaBIOS and the genuine IBM 5150 27-Oct-82 ROM §18.97.4 was reported on.
;
; A recalibrate needs no MEDIA - it is a head-carriage move, not a read - so a
; Restart whose dialog has just told the user to take the floppy OUT (§52.10.6)
; parks the empty drive's head all the same, which an `AH=02h` read could not.
;
; Reached only from `ui_cmd_reboot`, AFTER `sched_unhook`: the scheduler is
; down by then, so no task can be switched onto a different stack in the middle
; of the BIOS call - which is the one thing `dsk_dbg_raw`'s `sch_lock` guards
; and this does not need. In .cold (§2.6): resident, outside KERN_CODE_MAX, run
; once per session, and small enough that no rung moves.
;
; IT CANNOT BE AN ON-DEMAND MODULE (§2.8): a module is read off the system
; disk, and the caller has just asked for the floppy to come OUT.

; -----------------------------------------------------------------------------
; dsk_fdd_park_x - FAR: recalibrate every claimed floppy head to track 0.
; in:  nothing;  out: DOES NOT RETURN - the `int 0x19` at its tail is the
;      last instruction of the GUI, or on a PicoMEM machine the warm reset
;      at its head.  clobbers: AX, CX, DX, ES, flags
;      NOT IN kern_dos: kd_leave parks with its own loop and nothing there
;      reaches this one (kernel size pass 11, 60 bytes of the DOS program)
;
; EVERY UNIT THE EQUIPMENT WORD CLAIMED, not every unit with a volume row - so
; a drive §18.97.2 wrongly retired, which has no row, is still recalibrated and
; handed back on the next boot rather than lost on every restart after. int 11h
; claims it afresh each boot; park what int 11h claims.
; -----------------------------------------------------------------------------
; DSK_PMEM_WARM <not-a-picomem> - the PicoMEM warm reset (SPEC.md 18.100.1),
; written ONCE and expanded twice: here, and in kern_dos's kd_leave
; (kerndos/kdentry.inc), which hands the machine to the ROM by the same
; `int 19h` and so hangs on a PicoMEM the same way. The caller has IF = 0
; (the ramp is stateful: nobody between reads). Reads the card's counting
; register at 2A3h, which a machine without one fails on its second read
; having written nothing (dsk_fdd_pmemu's ramp, SPEC.md 18.97.6): then it
; jumps to %1 with AX, CX, DX spent. On a PicoMEM it does not come back - CX
; is 0 out of a whole ramp, so ES:0472h IS 0040:0072h, the ROM's warm-boot
; flag (skip the RAM test), and then the reset vector.
%macro DSK_PMEM_WARM 1
    mov dx, 0x2A3
    in  al, dx
    mov ah, al
    mov cx, 8
%%pm:
    in  al, dx
    inc ah
    cmp al, ah
    jne %1
    loop %%pm
    mov es, cx
    mov word [es:0x472], 0x1234
    jmp 0xFFFF:0x0000
%endmacro

%ifndef NO_FDDPARK
%ifndef KD_BUILD
dsk_fdd_park_x:
    ; --- A PICOMEM IS WARM-RESET, NOT int 19h'd (SPEC.md 18.100.1) ----------
    ; On a PicoMEM machine `int 19h` boots into a card whose emulated devices
    ; are as this session left them - and the field machine never came back
    ; from it, where the ROM's own warm reset (Ctrl-Alt-Del: 1234h at
    ; 0040:0072, then the reset vector) runs POST, which runs the card's
    ; option ROM, and boots every time. So that is what Restart does there,
    ; and the park with it: POST resets the FDC itself. The test is the card's
    ; counting register at 2A3h, which a machine without one fails on its
    ; second read having written nothing (dsk_fdd_pmemu's ramp, SPEC.md 18.97.6)
%ifdef KERN_MEGA
    cmp byte [ss:mega_pm], 0    ; protected mode: EVERY machine is warm-reset
    jne .parked                 ; once the heads are parked - the int 19h at
                                ; dsk_rb_go is mega_svc's 8042 reset there
                                ; (one jcc, kernel size pass 21: -2).
.rmode:                         ; The PicoMEM's own `jmp FFFF:0` is a SELECTOR
%endif                          ; in protected mode: the Victory hung on it
    pushf
    cli                         ; the ramp is stateful: nobody between reads
    DSK_PMEM_WARM .park         ; IF = 0 from the cli to the reset vector, and
                                ; the pushf'd word goes with the rest of the
                                ; stack (tools/stkbalance ends a path at a far
                                ; jump to a literal address; kernel size pass
                                ; 11, -5)
.park:
    popf                        ; (the pushf above's: kern_mega's protected
.parked:                        ; arm, which made none, comes in below it)
    mov cl, [fdd_dbg_eqp]       ; drives int 11h claimed (0..4), banked by
                                ; desk_init before anything contested it (§57.5)
.unit:
    dec cl                      ; ...counted DOWN, so 0 claimed falls straight
    js  dsk_rb_go               ; through the same test the last unit exits on
    mov dl, cl                  ; this unit; DH is irrelevant to AH=00
    xor ah, ah                  ; AH=00 RESET DISK SYSTEM = recalibrate to trk0
    int 0x13                    ; the ROM handshakes, waits and retries. No
                                ; result is read: the int 19h below resets the
                                ; FDC whatever this leaves behind (§18.100)
    jmp short .unit             ; the ORDER units are parked in does not matter
dsk_rb_go:                      ; the last instruction of the GUI, in .cold
    int 0x19                    ; (kern_mega: mega_svc makes it a warm reset)
    jmp $
%endif                           ; KD_BUILD
%endif                           ; NO_FDDPARK

; =============================================================================
; THE FLOPPY-PRESENCE PROBE (SPEC.md 18.97)
;
; In the BOOT OVERLAY (SPEC.md 2.5), which is where this belongs twice over:
; it is asked once and never again, and the overlay costs no footprint and no
; KERN_CODE_MAX at all - it is read into the FAT window and written over by
; drv_boot's first mount. clk_init's RTC ladder and drv_sniff's OPL2 dance
; are the precedents; this is the same shape, a cheap port-level probe run
; before the first paint to settle a default the machine can answer better
; than a configuration byte can.
;
; Reached by a near call from desk_init, which is also .boot2 (same section, same
; vstart), and disk.inc is %included first so it is a backward reference.
; =============================================================================
%ifndef KD_BUILD                    ; **THE BOOT OVERLAY IS NOT IN kern_dos**
                                    ; (SPEC.md 96.43.2): there is no kmain to
                                    ; run it, the DPT arrives in the launch
                                    ; block (96.40.2) and the volume the
                                    ; program came off is named rather than
                                    ; enumerated - so nothing in that root
                                    ; calls one of these and they are 762
                                    ; bytes of a build whose every byte is a
                                    ; byte off the DOS program
section .ovl
%ifndef NO_FDDPROBE              ; `make FDDPROBE=0` takes the BODY out too, not
                                 ; just desk_init's call: the A/B is meant to be
                                 ; the pre-18.97 kernel, and 381 bytes of
                                 ; uncallable overlay is 381 bytes the boot
                                 ; sector still reads off the floppy

FDC_DOR      equ 0x3F2           ; digital output: motors, select, reset, DMA
FDC_MSR      equ 0x3F4           ; main status
FDC_FIFO     equ 0x3F5           ; data
FDC_M1       equ 0x20            ; DOR bit 5: unit 1's motor
fdd_mbit:    db 0x10, 0x20, 0x40, 0x80  ; ...and one per unit (SPEC.md 18.98):
                                 ; DOR bits 4..7 are motor enable for A..D,
                                 ; which is the same four the BIOS drives

FDD_HANDTO   equ 12000           ; spins waiting for RQM on one byte. Each is
                                 ; an `in`, a mask, a compare and a branch -
                                 ; call it 4us on a 4.77MHz 8088, so ~50ms,
                                 ; against a handshake that really takes
                                 ; microseconds. A ceiling, not a delay
FDD_SEEKW    equ 20              ; ticks (~1.1s) to let the recalibrate finish.
                                 ; 77 steps at the DPT's rate is about half a
                                 ; second, so this is generous on purpose - and
                                 ; only a machine heading for the absent verdict
                                 ; ever waits it out
FDD_SIN      equ 6               ; sense-interrupt results to drain before
                                 ; giving up on the queue ever emptying: four
                                 ; is one per drive after a reset, and the
                                 ; bound is what stops a controller answering
                                 ; 0FFh from spinning here for ever
FDD_MOTORW   equ 12              ; ticks (~660ms) for the motor line to take
                                 ; effect. NOT dsk_dpt+10's 8 x 1/8 s: nothing
                                 ; here reads a disk, so what this waits for is
                                 ; a gate coming off, not a spindle reaching
                                 ; speed - and only a machine heading for the
                                 ; absent verdict ever pays it
FDD_SELW     equ 4000            ; a short settle after the select reaches the
                                 ; cable, before ST3 means anything
%endif                           ; NO_FDDPROBE - paused, not ended: drv_sniff's
                                 ; DSK_PMHD branch (driver.inc) calls
                                 ; dsk_fdd_pmemu too, so FDDPROBE=0 keeps the
                                 ; routine and drops only the probe

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; dsk_fdd_pmemu - does a PicoMEM serve attribute slot AL from an image?
; (SPEC.md 18.97.6, 18.91.7)
; in:  AL = the slot: 0, 1 floppy units A: and B:; 2..5 HDD0..3 (unit 80h
;      + AL - 2), the card's table running straight on
; out: CF = 0 yes, ES = the PM BIOS's segment; CF = 1 no, or no PicoMEM.
;      AL = the slot again either way.
; clobbers: AH, BX, CX, DX, ES, flags - its two callers bank what they need
;      (dsk_fdd_probe, under its own saves; drv_sniff's DSK_PMHD branch;
;      kernel size pass 11 took the routine's second set off, -11 of `.ovl`)
;
; THREE QUESTIONS, EACH ONLY ASKED IF THE ONE BEFORE ANSWERED. Port 2A3h is
; the card's test register and counts one up per read - a ramp nothing else
; on an ISA bus produces, and an EMPTY 8088 bus answers a stale byte that
; repeats rather than counts (SPEC.md 72.2) - so a machine without the card
; leaves after two reads and writes nothing. Only then int 13h AX=6000h
; DX=1234h, the PicoMEM BIOS's own detect (undefined on any other machine,
; which is why it waits on the ramp), answers BX = its segment; and the
; card's configuration struct sits 16KB above that, FDDn_Attribute at +B2h
; per unit, BIT 7 meaning "the PicoMEM disk code serves this drive"
; (pmbios/pm_vars.asm; its order is the config file's, so the card keeps it).
; HDD0..3's attributes follow FDD1's, which is why slots 2..5 are theirs -
; and why this no longer refuses AL >= 2: floppy units 2 and 3 have no slot,
; and dsk_fdd_probe asks only about unit 1.
;
; KERN_BIG ONLY, beside its caller in the window half. kern_big's blob is full
; and its `.ovl` had ~90 bytes; kern_small's `.ovl` has 30 (the two guards at
; the foot of kernel.asm), and putting the body in its blob instead makes the
; one routine live in a different section per build, which tools/os88ovlchk.py
; - reading the source as kern_small lays it out - rightly cannot follow. A
; PicoMEM-emulated B: on the 128KB machine keeps the Control Panel's force
; (SPEC.md 18.97.6).
; -----------------------------------------------------------------------------
dsk_fdd_pmemu:
    mov bl, al                  ; the unit, through int 13h's clobbers
    mov dx, 0x2A3
    pushf
    cli                         ; the ramp is stateful: nobody between reads
    in  al, dx
    mov ah, al
    mov cx, 8
.ramp:
    in  al, dx
    inc ah
    cmp al, ah
    jne .noramp
    loop .ramp
    popf
    push bx
    mov ax, 0x6000
    mov dx, 0x1234
    int 0x13
    pop ax                      ; AL = the unit again
    cmp dx, 0xAA55
    jne .no
    mov es, bx                  ; the PM BIOS's segment, and the card's shared
    mov bl, al                  ; RAM 16KB above it: 4000h+B2h is the unit's
    xor bh, bh                  ; FDDn_Attribute without a segment add
    test byte [es:bx+0x40B2], 0x80
    jnz .out                    ; CF = 0: `test` clears it
.no:
    stc
.out:
    ret
.noramp:
    popf
    mov al, bl                  ; the unit, which the ramp read over
    stc
    ret
%endif                          ; KERN_BIG
%ifndef NO_FDDPROBE              ; ...and the probe's own body resumes

; -----------------------------------------------------------------------------
; dsk_fdd_probe - is unit AL really there? (SPEC.md 18.97, 18.98)
; in:  AL = the unit, 1..3
; out: AL = 0 the drive is ABSENT, 1 keep it
; clobbers: AX, flags
;
; THE DISCRIMINATOR IS TRACK 0, and the reason is mechanical: every
; media-dependent signal answers the same for "no drive" and "drive with no
; disk in it" - an empty 5.25" DD drive delivers no index pulses, so a read or
; a verify times out identically either way. TRK0 is a position sensor on the
; head carriage, so a drive that is there asserts it with or without media,
; and a select line with nothing on the end of it is held inactive by the
; controller's own pull-up.
;
; EVERY FAILURE KEEPS THE DRIVE. The two errors are not symmetric - a phantom
; icon costs a wasted click, a hidden real drive costs the user their second
; floppy - so this can only ever remove what int 11h claimed, never add one,
; and it is never asked about unit 0, which is where the kernel just came
; from and is not a question; only unit 1's answer can retire a drive
; (SPEC.md 18.98.1).
;
; THE MOTOR IS THE SECOND STEP AND NOT THE FIRST, which is the whole of why a
; correctly-switched two-drive machine pays nothing: a drive parked at track 0
; answers ST3 with no motor at all, in microseconds. Only an inconclusive read
; spins one up and asks again - so the machine about to make the DESTRUCTIVE
; decision is the one that pays for the most favourable conditions to make it
; under, and a drive that (against every datasheet) needs its spindle turning
; before it will report TRK0 still gets a second chance.
;
; IT DISTURBS NOTHING THE BIOS BELIEVES: no controller reset (that would
; invalidate unit 0's calibration and cost the next read a recalibrate), the
; DOR restored with the motor bits it was found with, and the only BIOS
; variable written is 0040:003E - bit 1, so unit 1 is re-seeked if it is ever
; used, and bit 7, which our own recalibrate's IRQ6 set.
; -----------------------------------------------------------------------------
dsk_fdd_probe:
%ifdef FDD_FORCE_ABSENT
    ; `make FDDABSENT=1` (SPEC.md 18.97.2): answer ABSENT for unit 1 with no
    ; port touched at all. NOT shipped, and it stubs the CONVERSATION only -
    ; the block is filled exactly as the real absent path fills it, so
    ; desk_init's decision, the retire, the published bytes and sysbench's
    ; report are all the genuine article. It exists because no emulator here
    ; can produce an absent verdict, so without it the one path that removes a
    ; drive - and 18.97.2's tier test on top of it - can only ever be reasoned
    ; about, which is what put this bug in the field in the first place.
    cmp al, 1                   ; unit 1 only: the externals are 18.98.1's and
    jne .real                   ; are never judged, so forcing them proves
                                ; nothing and would hide their real answers -
                                ; and having branched on it, this addresses
                                ; unit 1's row by NAME rather than deriving it
                                ; again, which is the encoding 18.98 spent a
                                ; paragraph removing
    or byte [fdd_dbg_ran], 2    ; bit 1 = unit 1 was asked
    mov byte [fdd_dbg_u+FDU_ST3],  0x21 ; ST3 is 21 on BOTH field machines -
    mov byte [fdd_dbg_u+FDU_ST3B], 0x21 ; that is 18.97.3's whole point - so
                                        ; only ST0 below differs between them
%if FDD_FORCE_ABSENT == 2
    mov byte [fdd_dbg_u+FDU_ST0],  0x21 ; FDDABSENT=2: the PACKARD BELL's
                                        ; present 1.2MB drive - IC 00, SE, no
    mov byte [fdd_dbg_u+FDU_STEP], FDD_S_SEEKST0    ; EC, unit 1. Kept on EVERY
    mov byte [fdd_dbg_u+FDU_VRD],  1                ; tier, 18.97.3's branch
    mov al, 1
%else
    mov byte [fdd_dbg_u+FDU_ST0],  0x71 ; FDDABSENT=1: the 5150's genuinely
                                        ; absent drive - IC 01, SE, EC, unit 1
    mov byte [fdd_dbg_u+FDU_STEP], FDD_S_NOTRK0
    mov byte [fdd_dbg_u+FDU_VRD],  0
    xor al, al
%endif
    ret
.real:
%endif
    push bx
    mov [fdd_unit], al          ; SPEC.md 18.98: which unit. It was unit 1 by
                                ; construction - three encodings of it, in the
                                ; DOR select, the motor bit and RECALIBRATE's
                                ; argument, plus a fourth inside fdd_st3
    push cx
    push dx
    push si
    push es
%ifdef KERN_BIG
    call dsk_fdd_pmemu          ; A PICOMEM'S IMAGE IS NOT ON THE FDC (SPEC.md
    jc  .fdc                    ; 18.97.6): the card serves the unit through
    mov al, 1                   ; its int 13h hook, so there is no carriage
    jmp .pops                   ; to ask about TRACK 0 - keep it, unasked
.fdc:                           ; (AL = the unit again)
%endif

    ; SI = this unit's row in the published block, for the whole routine
    ; (SPEC.md 57.5). Held in a register rather than recomputed because every
    ; store below used to be an absolute address and a fifth encoding of "unit
    ; 1" is exactly what 18.98 spent a paragraph removing. None of fdd_dor /
    ; fdd_st3 / fdd_put / fdd_get / fdd_res / fdd_sidrain / fdd_wait touches SI.
    mov bl, al
    xor bh, bh
    mov si, bx
    shl si, 1
    shl si, 1
    add si, bx                  ; unit * FDU_SIZE...
    add si, fdd_dbg_u - FDU_SIZE    ; ...and unit 1 is the first row
    mov cl, al
    mov al, 1
    shl al, cl                  ; a BITMAP: this unit was asked
    or [fdd_dbg_ran], al

    mov ax, 0x40                ; there is no readable DOR, so the BIOS's own
    mov es, ax                  ; MOTOR_STATUS is the only place the current
    mov al, [es:0x3F]           ; motor state exists
    and al, 0x0F
    mov cl, 4
    shl al, cl                  ; ...and the DOR keeps them in 4..7
    mov bh, al                  ; BH = the motor bits, for the duration

    mov al, bh
    or  al, 0x0C                ; not-reset (2) + DMA/IRQ (3)...
    or  al, [fdd_unit]          ; ...and DOR bits 0..1 select the unit
    call fdd_dor
    call fdd_st3                ; --- step 1: no motor, and usually enough ---
    jc .nordy
    mov [si+FDU_ST3], al       ; fdd_st3 ANSWERS in AL and banks nothing - it
                                ; is called twice and the two reads are two
                                ; different fields
    test al, 0x10               ; TRACK 0
%ifdef FDD_NO_FAST
    jmp .recal                  ; `make FDDSLOW=1` (SPEC.md 18.97.5): take the
                                ; SLOW path whatever ST3 says. Neither emulator
                                ; can reach it naturally - MartyPC synthesizes
                                ; TRK0 set and QEMU derives it from a track
                                ; that is 0 for an absent drive (18.97.2) - so
                                ; without this the reorder that moved the motor
                                ; wait could only ever be tested in the field
%else
    jz .recal
%endif
    mov byte [si+FDU_STEP], FDD_S_TRK0
    jmp .keep                   ; near: .recal below is longer than a short
                                ; displacement reaches

.recal:                         ; --- step 2: make it step, then ask the LINE
    call fdd_sidrain            ; whatever the controller still has queued is
                                ; not ours - see fdd_sidrain, and SPEC.md
                                ; 18.97.1 for the field run that found it
    mov al, 0x07                ; RECALIBRATE
    call fdd_put
    jc .nordy
    mov al, [fdd_unit]          ; ...this unit
    call fdd_put
    jc .nordy
    mov cx, FDD_SEEKW           ; 77 steps at the DPT's rate is about half a
    call fdd_wait               ; second. A FIXED bound and not a poll: MSR's
                                ; drive-busy bit is a promise about a seek the
                                ; controller accepted, and the case this exists
                                ; for is the one where there is no drive to
                                ; accept it
    call fdd_st3                ; ...and ask the SAME LINE step 1 asked
    jc .nordy
    mov [si+FDU_ST3B], al
    push ax
    call fdd_res                ; our recalibrate's own interrupt, taken so the
    jc .nores                   ; next BIOS floppy operation does not find it
    mov [si+FDU_ST0], al       ; waiting. Reported, never branched on
.nores:
    call fdd_sidrain
    pop ax
    test al, 0x10               ; TRACK 0: did the head reach it?
    jnz .seekok
                                ; ...ST3 says no, and SPEC.md 18.97.3 says ask
                                ; ST0 before believing it. The Packard Bell's
                                ; present 1.2MB drive and the 5150's absent one
                                ; give the SAME ST3 - 21 both, twice each - and
                                ; ST0 tells them apart outright: 21 there
                                ; against 71 here. A recalibrate that ended
                                ; NORMALLY is the controller saying it found
                                ; track 0, which is positive evidence of a
                                ; drive whatever the status line does
                                ;
                                ; **THE TEST IS FOR ABSENCE, NOT FOR PRESENCE
                                ; (SPEC.md 18.97.4).** It read the other way -
                                ; keep on exactly 20 and retire on everything
                                ; else - so a sense that answered NOTHING
                                ; USEFUL retired a drive, which is the one
                                ; thing this routine's header forbids. That is
                                ; not a corner: measured on two cycle-accurate
                                ; machines with a present, working drive B and
                                ; the branch forced, the drained ST0 reads 04
                                ; and 01. Both fail `cmp al, 0x20`, and only
                                ; TRK0 coming up first kept the drive.
    mov al, [si+FDU_ST0]
    and al, 0xF8                ; IC (7-6), SE (5), EC (4), NR (3)
    cmp al, 0x70                ; IC=01 ABNORMAL + seek end + EQUIPMENT CHECK,
    jne .keepst0                ; drive ready: the 765 saying it stepped 77
                                ; times and never saw TRK0, which is the only
                                ; positive evidence of absence anybody has
                                ; recorded (the field 5150's missing drive B,
                                ; ST0 = 71). FF - a sense that never answered -
                                ; is IC=11 and fails this, so a failure keeps
                                ; the drive the way everything else here does
    mov al, [si+FDU_ST0]
    and al, 3                   ; ...and it is THIS unit's result, not one the
    cmp al, [fdd_unit]          ; queue was still holding (18.97.1's whole
    je .lastchance              ; lesson - the drain makes it ours, this proves
                                ; ...and NOT straight to .gone: the motor has
                                ; not had its say yet, and this is the one
                                ; path that reaches it (SPEC.md 18.97.5)
.keepst0:
    mov byte [si+FDU_STEP], FDD_S_SEEKST0
    jmp short .keep
.lastchance:                    ; --- step 3: spin it up before REMOVING it ---
    mov al, bh                  ; NOT to read ST3 again - the recalibrate below
    or  al, 0x0C                ; searches for the same TRK0 and answers the
    or  al, [fdd_unit]          ; same question, so a second read would only
    push bx
    mov bl, [fdd_unit]
    xor bh, bh
    or  al, [cs:fdd_mbit+bx]    ; ...this unit's motor, not unit 1's. Read
                                ; through CS: this table is .boot2 DATA, and the
                                ; overlay cannot reach its own data through DS
                                ; (SPEC.md 2.5) - DS is still KERNEL_SEG here
    pop bx
    call fdd_dor
    mov cx, FDD_MOTORW          ; ...and NOW pay it, on the one path that can
    call fdd_wait               ; remove a drive - which is what 18.97 wanted
                                ; the wait for: the removal decision running
                                ; under the most favourable conditions the
                                ; probe can arrange, against the (undocumented,
                                ; and on every datasheet untrue) possibility of
                                ; a drive that gates TRK0 on its spindle.
                                ;
                                ; RE-READ rather than re-STEP. The recalibrate
                                ; above already ran; the head is wherever it
                                ; left it, and the hypothetical this defends
                                ; against is about REPORTING TRK0 and not about
                                ; reaching it. A second recalibrate would cost
                                ; another FDD_SEEKW and answer the same
                                ; question, which is what would have made this
                                ; a regression for the one machine the probe
                                ; exists for (18.97.5).
    call fdd_st3
    jc .nordy                   ; 18.97's rule: every failure keeps the drive
    mov [si+FDU_ST3B], al       ; the read the VERDICT is taken on, which is
                                ; what 57.5's `ST3 after seek` should carry
    test al, 0x10
    jnz .seekok
                                ; ...and only now may it fall into .gone
.gone:
    mov byte [si+FDU_STEP], FDD_S_NOTRK0
    mov byte [si+FDU_VRD], 0
    xor al, al                  ; THE one path that removes a drive
    jmp short .out
.seekok:
    mov byte [si+FDU_STEP], FDD_S_SEEKOK
    jmp short .keep
.nordy:
    mov byte [si+FDU_STEP], FDD_S_NORDY
.keep:
    mov byte [si+FDU_VRD], 1
    mov al, 1
.out:
    push ax
    mov al, bh                  ; the DOR back: the motor bits it was found
    or  al, 0x0C                ; with, unit 0 selected, ours off
    call fdd_dor
    and byte [es:0x3E], 0x7D    ; re-seek unit 1 (bit 1); forget the interrupt
    pop ax                      ; our recalibrate raised (bit 7)

.pops:
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; dsk_fdd_retire - unit 1 is not there: take the whole ROW out (SPEC.md 18.97)
; in:  nothing
; out: nothing (all registers preserved)
;
; DV_KIND and not merely DV_FLAGS, which is the difference between this and
; what desk_init has always done to a floppy the equipment word did not claim:
; the flag governs the DESKTOP alone, and fdlg_nextvol's Drive button walks
; DV_KIND - so a zone-only retirement leaves the Standard File dialog still
; cycling the user onto a drive that is not there.
;
; This is dsk_vol_del's "the mounted volume just went away" ending (SPEC.md
; 18.7) reached from the one place a BIOS row may be dropped. dsk_vol_del
; itself still refuses one and must: a DRIVER may not unmount a floppy. Only
; the flag, the kind, the label and the two words a mount would fill are
; touched - DV_UNIT stays, because a free row's unit is not read.
;
; [disk_drive] IS 1 here, so the fallback is the live case rather than a
; hypothetical: it is initialised to B: and drv_boot's drv_mounted, which is
; what moves it to the boot volume, has not run yet.
; -----------------------------------------------------------------------------
dsk_fdd_retire:
    push bx
    mov bx, dsk_vtab + DV_SIZE  ; row 1 - a compile-time constant, so this
                                ; needs no ovw_dsk_vol_slot shim out here
    mov byte [bx+DV_KIND], DVK_FREE
    mov byte [bx+DV_FLAGS], 0
    mov byte [bx+DV_LBL], 0     ; DV_SECS is left alone: it still reads 0 from
                                ; the initialiser here, and a row dsk_vol_add
                                ; later takes is filled by it
    cmp byte [disk_drive], 1
    jne .out
    mov byte [disk_drive], 0    ; nothing may be left naming a free row
.out:
    pop bx
    ret

; fdd_dor - AL to the digital output register, then let the cable settle.
;           Preserves everything but the flags.
fdd_dor:
    push cx
    push dx
    mov dx, FDC_DOR
    out dx, al
    mov cx, FDD_SELW
.w: dec cx
    jnz .w
    pop dx
    pop cx
    ret

; fdd_st3 - SENSE DRIVE STATUS on [fdd_unit] -> AL. CF = 1: no answer.
;
; A LEVEL READ of the selected drive's own status lines, which is the whole
; reason the decision hangs off it rather than off SENSE INTERRUPT STATUS: it
; has no queue, no ordering and no unit ambiguity - the unit is in the command
; byte and the answer is whatever that drive is putting on the bus right now.
fdd_st3:
    mov al, 0x04
    call fdd_put
    jc .bad
    mov al, [fdd_unit]          ; this unit, head 0
    call fdd_put
    jnc fdd_get                 ; ...whose CF and AL are ours
.bad:
    stc
    ret

; fdd_res - ONE SENSE INTERRUPT STATUS result. AL = ST0, CF = 1 = no answer.
;
; The second result byte (PCN) is taken only if the controller offers one: a
; sense with nothing pending answers with ST0 alone, so a blind second read
; sits out a whole handshake timeout for a byte that is not coming.
fdd_res:
    push cx
    push dx
    mov al, 0x08
    call fdd_put
    jc .bad
    call fdd_get
    jc .bad
    push ax
    mov cx, FDD_SELW
.w: dec cx
    jnz .w                      ; let the MSR settle before asking again
    mov dx, FDC_MSR
    in al, dx
    and al, 0xC0
    cmp al, 0xC0                ; is a second byte on offer?
    jne .one
    mov dx, FDC_FIFO
    in al, dx                   ; PCN, discarded
.one:
    pop ax
    pop dx
    pop cx
    clc
    ret
.bad:
    pop dx
    pop cx
    stc
    ret

; fdd_sidrain - take every queued SENSE INTERRUPT STATUS result and drop it.
;
; SPEC.md 18.97.1: a controller reset leaves one status-change result PER
; DRIVE and the 765 hands them out in order, so a single sense answers the
; question the QUEUE is on rather than the one you asked. Measured on the
; field 5150: a sense issued after a recalibrate of unit 1 returned ST0 = C2 -
; interrupt code 11, and unit TWO. Nothing branches on ST0 any more, but the
; queue is still drained: at both ends, so the one this probe publishes is its
; own, and so the next BIOS floppy operation does not inherit ours.
fdd_sidrain:
    push ax
    push cx
    mov cx, FDD_SIN
    call fdd_res
    jc .out
.next:
    and al, 0xC0
    cmp al, 0x80                ; interrupt code 10 = invalid, i.e. the
    je .out                     ; controller has nothing left to hand over
    dec cx
    jz .out
    call fdd_res
    jnc .next
.out:
    pop cx
    pop ax
    ret

; fdd_put - hand one byte to the FDC, MSR-handshaked and BOUNDED: the one way
;           to hang here is to wait forever for a bit that never changes on a
;           machine where every read is 0FFh (SPEC.md 37.90's rule).
; in:  AL = the byte.  out: CF = 1 = it was never asked for.
fdd_put:
    push ax
    push cx
    push dx
    mov ah, al
    mov dx, FDC_MSR
    mov cx, FDD_HANDTO
.wait:
    in al, dx
    and al, 0xC0                ; RQM (7) and DIO (6)
    cmp al, 0x80                ; ready, and expecting a byte FROM us
    je .go
    dec cx
    jnz .wait
    pop dx
    pop cx
    pop ax
    stc
    ret
.go:
    mov dx, FDC_FIFO
    mov al, ah
    out dx, al
    pop dx
    pop cx
    pop ax
    clc
    ret

; fdd_get - take one result byte.  out: AL = it, CF = 1 = none came.
fdd_get:
    push cx
    push dx
    mov dx, FDC_MSR
    mov cx, FDD_HANDTO
.wait:
    in al, dx
    and al, 0xC0
    cmp al, 0xC0                ; ready, and the byte is coming TO us
    je .go
    dec cx
    jnz .wait
    pop dx
    pop cx
    stc
    ret
.go:
    mov dx, FDC_FIFO
    in al, dx
    pop dx
    pop cx
    clc
    ret

; fdd_wait - CX ticks, and nothing else. The scheduler is live by now but
;            task 0 is the only task there is (inst_init: a clean boot has no
;            instances), so there is nobody to yield to.
fdd_wait:
    push ax
    push cx
    add cx, [ticks]
.spin:
    mov ax, [ticks]
    sub ax, cx
    js .spin
    pop cx
    pop ax
    ret

%endif                           ; NO_FDDPROBE
%endif                              ; KD_BUILD
section .text

%ifdef DSK_STREAM
; [dsk_mgen] - the MEDIA GENERATION (SPEC.md 18.4.8, 18.4.9): +2 on every
; write dskw_sync closes and every mount that READS a boot sector - not on a
; mount that trusts a banked one, which is a quiet hop a batch vouches for or
; a fixed disk, whose bytes nothing but a write can change. So a READ_SEQ
; cursor or a WRITE_SEQ token stamped with it is trusted exactly while the
; disks under it are the disks it saw; the join's C: -> A: -> C: every block
; keeps both. (WRITE_SEQ moves it twice more: a new HOLD, the one call that
; writes nothing the disk shows, and a LOST one.) ODD FOR EVER, seeded 1 in
; .text: a cursor the caller zeroed carries 0, which it can then never match,
; and the add needs no wrap test. Not .bss - its resting value is not zero
; (SPEC.md 12.8.5.1)
dsk_mgen:   dw 1
%ifdef DSK_RUN
dwr_c:      times 22 db 0       ; READ_SEQ's cursor, the kernel's copy for the
%else
dwr_c:      times 16 db 0
%endif
%endif                          ; call (18.4.8). dwr_stat reads it on EVERY
                                ; READ_AT, so .text and seeded: generation 0
                                ; is no cursor, and the wrapper leaves it so

; -----------------------------------------------------------------------------
; disk_dir, disk_icons and dsk_secbuf were HERE, and are in kernel/dskwin.inc
; now. Nothing about them changed except where in `.lowbss` they land: they are
; the rung's first bytes rather than its last, so that they and the FAT window
; under them are one contiguous 8,192-byte region that is dead until the first
; mount (SPEC.md 2.1.2). Reached exactly as before, through SS.

section .bss
; --- the per-volume banked BPB (SPEC.md 18.9.2) ------------------------------
; A FIXED disk cannot be swapped, so a boot sector that validated once is still
; the same boot sector on every later switch to that volume - and re-reading it
; is a seek to cylinder 0, a revolution, and a seek back, per switch. dsk_bpbv
; keeps the 64-byte staged head so dsk_bpb_check can re-run against it with no
; I/O at all; dsk_bpbsg keeps the signature dsk_fatw_pick needs to decide window
; reuse, which is otherwise computed off the sector we would have read.
;
; **FLOPPIES BANK HERE TOO, and this comment used to say they did not.** It was
; written before SPEC.md 18.9.3 landed and left in the future tense - "the batch
; bracket is what WILL let one skip this" - so it read as a statement that rows
; 0 and 1 never touch this array. They are its HEAVIEST users: inside a batch a
; floppy banks with [dsk_bpbok] = 2, and that is the whole of 18.9.3's measured
; win (an install's BPB reads 41 -> 2, the floppy side 356 -> 163 sectors).
;
; So this is DVOL_MAX * 64 and cannot be indexed from volume 2 to save the two
; rows 18.98 added. That was proposed, on the strength of the stale comment
; above, and it would have taken the bracket away from A: and B: - the two
; volumes it was written for. The split 18.9.2 makes is between PERMANENT
; (fixed, 1) and BATCH-SCOPED (floppy, 2), not between volumes that use this
; and volumes that do not.
dsk_bpbv:     resb DVOL_MAX * DSK_BPB_BANK
dsk_bpbsg:    resw DVOL_MAX
dsk_bpbok:    resb DVOL_MAX     ; 0 = nothing banked, 1 = banked and good
                                ; for ever (a fixed disk), 2 = good only until
                                ; this batch ends (SPEC.md 18.9.3), and 3 the
                                ; same for an image on a floppy (18.101.7)
dsk_bpbpre:   resb 1            ; dsk_bpb already holds a banked head

%ifdef DSK_BIGDIR
dsk_nover:  resw 1              ; entries the last loud mount ACCEPTED but had
                                ; no room for - past [dsk_nmax], counted and not
                                ; stored (SPEC.md 22.6.4). Zeroed by dsk_dest_x,
                                ; which every loud mount's caller calls first;
                                ; fmv_load grows the claim and lists again
                                ; while it is not 0
dsk_hbud:   resw 1              ; the icon peeks this LISTING has left
                                ; (DSK_HARV_MAX), set once per fmv_load so a
                                ; grow-and-relist does not spend it twice
%endif
dsk_ent:    resb DSK_DE_SIZE    ; one staged directory entry (dsk_get_dir);
                                ; also the mount's synthesis/harvest scratch.
                                ; DSK_DE_SIZE and NOT DSK_DE_STRIDE, and the
                                ; difference is not slack: osapi_fs_ent copies
                                ; a driver's whole 32-byte record in here, and
                                ; the harvest stages a package's 32-byte
                                ; HEADER over it (a bare `mov cx, 32`, which
                                ; no grep for the constant finds). The LISTING
                                ; is what got narrower; this did not
dsk_ico:    resb DSK_ICO_SIZE   ; one staged icon slot (dsk_get_icon)
%ifdef DSK_WANT_ICONS           ; ICO_KEY is gated with the store (SPEC.md 25.9)
ico_keyb:   resb ICO_KEY        ; THIS ENTRY'S (name, size), taken at the top
                                ; of the harvest loop and used by every path
                                ; below it (SPEC.md 25.9). It is taken THERE
                                ; because .h_read stages the package's own
                                ; HEADER over dsk_ent, so by the time a body
                                ; exists the name is gone - the bug that
                                ; costs is reading dsk_ent after that and
                                ; getting four characters of a header
%endif                          ; DSK_WANT_ICONS

; mount-derived FAT state (SPEC.md 18.1) - valid only after a successful
; mount; every consumer is already gated by disk_nfiles != 0
dsk_bpbh:     resb DSK_BPB_SZ   ; staged BPB fields 11..28 (mount scratch)
dsk_bpb       equ dsk_bpbh - DSK_B_BPS  ; ...addressed as sector offsets, so
                                ; [dsk_bpb+DSK_B_*] is the field for every
                                ; DSK_B_* from DSK_B_BPS up. DSK_B_JMP is
                                ; asked of dsk_secbuf and never through this
; FOUR OF THE 18.1 VARIABLES ARE THE STAGED BPB ITSELF, and not copies of it:
; dsk_bpbh is written by nothing but disk_mount_x (the read, the bank and
; dsk_bpb_check's TotSec32 fold), so after a mount it holds the mounted
; volume's fields until the next mount - exactly the lifetime these had as
; copies, which dsk_bpb_check's rule 14 used to make at 24 bytes of .cold
; and six of .bss. A failed mount leaves them the new disk's rather than the
; last one's, and every consumer is gated on the mount either way (above).
dsk_spc       equ dsk_bpb + DSK_B_SPC   ; BPB_SecPerClus (validated power of two)
dsk_fatlba    equ dsk_bpb + DSK_B_RSVD  ; = RsvdSecCnt (FAT1 start LBA)
%ifdef OS88_FAT32
dsk_fatsz:    resw 1            ; on kern_mega a COPY, FATSz16 or FATSz32's
                                ; low word, because FAT32's is not the staged
                                ; FATSZ16 (which is 0, and is what tells the
                                ; mount it is FAT32 - so it cannot be written)
%else
dsk_fatsz     equ dsk_bpb + DSK_B_FATSZ ; = FATSz16 (SPEC.md 18.2 rule 10
%endif
                                ; caps a BIOS floppy's by refusing it)
dsk_nfats     equ dsk_bpb + DSK_B_NFATS ; 1 or 2
dsk_fattype:  resb 1            ; 0 = FAT12, 1 = FAT16 (SPEC.md 19), 2 =
                                ; FAT32 (kern_mega, SPEC.md 19.12)
%ifdef DSK_FCC
dsk_fcnt:     resw 1            ; [dsk_fcvol]'s free clusters (SPEC.md
dsk_fcvol:    resb 1            ; 18.4.10.1), and the volume they are kept
%endif                          ; for, PLUS ONE: .bss's zero is "none". (In
                                ; .bss rather than an 0FFh in .text: a byte
                                ; less of kern_mega's image rung, for an
                                ; `inc` at each reader)
%ifdef OS88_FAT32
dsk_ch:       resw 1            ; A CLUSTER'S HIGH WORD, beside AX (19.12.3)
dsk_vh:       resw 1            ; ...and dskw_setfat's VALUE's (19.12.7)
dsk_fatw0h:   resw 1            ; [dsk_fatw0]'s high word: FAT32 sectors are
                                ; 32-bit (19.12.4); valid while fatw0 is not
                                ; 0FFFFh, which on FAT32 no window starts at
dsk_fatsz32:  resw 1            ; the FAT's size's HIGH word; the low is
                                ; [dsk_fatsz]'s, a copy on kern_mega (below)
dsk_datalbh:  resw 1            ; [dsk_datalba]'s high word
dsk_rclus:    resd 1            ; RootClus: what cluster 0 means (19.12.5)
dsk_fsinfo:   resw 1            ; FSInfo's sector, 0 = none (19.12.7)
%endif
dsk_fatwn:    resw 1            ; ...and how many are resident. On a floppy
                                ; this is the whole FAT and the window never
                                ; moves - the degenerate case, byte for byte
%ifdef OS88_DRIVERS
dsk_vcls:     resb 1            ; the class osapi_vol_fence matched, for
                                ; dsk_vol_add to stamp into DV_CLASS
%endif
%ifdef DSK_VKIND
dsk_vkind:    resb 1            ; the mounted volume's DVK_* (SPEC.md 18.7):
                                ; its TRANSPORT, which is what dsk_xfer needs
%endif
dsk_vflop:    resb 1            ; ...and whether it is a FLOPPY, which is what
                                ; BPB rules 10..13 need and is no longer the
                                ; same question (SPEC.md 52.10.3): a boot
                                ; partition is a DVK_BIOS row with a 64-sector
                                ; FAT, and rule 10 caps a floppy's at 9. 2 on
                                ; kern_big = a mounted image ON a floppy: a
                                ; floppy's bank, an image's rules (18.101.7)
dsk_vsecs:    resw 1            ; ...and the sector count its driver declared,
                                ; which is rule 13's replacement
%ifdef OS88_REDIR
dsk_fslist:   resb 1            ; --- a REDIRECTED volume's mount (SPEC.md
                                ; 62.9.1) --- 1 = we are inside FSV_LIST, and
                                ; that is the whole gate on OSAPI_FS_ENT: an
                                ; append outside a mount would leave
                                ; disk_nfiles describing a listing the sort
                                ; never saw
dsk_fsn:      resw 1            ; how many entries have been appended, parent
                                ; link included. THE KERNEL COUNTS, because
                                ; the count is disk_nfiles' and a driver has
                                ; no business holding it
dsk_fsup:     resw 1            ; the current folder's PARENT handle, answered
                                ; by FSV_CHDIR and spent by dsk_up_open.
                                ; Opaque: only the driver knows what it means,
                                ; and there is no '..' on a disk to read it
                                ; from
%endif
dsk_totsec:   resw 1            ; TotSec16, the volume's extent in sectors
dsk_rootlba:  resw 1            ; first root-dir LBA
dsk_rootsecs: resw 1            ; root-dir sector count (<= 32)
dsk_datalba:  resw 1            ; FirstDataSec
%ifdef OS88_BIGVOL
dsk_c2hi:     resw 1            ; dsk_clus2lba_x's answer's HIGH word, and
                                ; the directory walker's (SPEC.md 18.7.5)
%endif
dsk_maxclus:  CLURES 1          ; CountOfClusters+1 = highest valid cluster
dsk_chain_end: CLURES 1          ; dsk_read_chain: the last cluster it touched,
                                ; so a chunked read can resume (SPEC.md 18)
%ifndef KERN_SMALL
dsk_csk:      resb 1            ; READ_AT's sectors into the first cluster,
                                ; until the first run's flush (18.4.4.2)
dsk_chwr:     resb 1            ; ...and which way it is moving (SPEC.md
                                ; 18.4.7.1). Zero is a READ, which is what
                                ; .bss already is and what every existing
                                ; caller means
%endif

; --- the directory walker's scratch (SPEC.md 19.2) --------------------------
; Safe in .bss: dsk_dirw_start writes all four before any walk reads them.
; [dsk_cwd] and [dsk_keepcwd] are NOT - see the module data block up top.
dsk_wclus:    CLURES 1          ; dirw: the cluster being walked, 0 = root
%ifdef OS88_FAT32
dsk_rcsh:     resw 1            ; dsk_read_chain_x's FAT32 walk: the high
dsk_rcdh:     resw 1            ; words of SI, DI and BP's clusters
dsk_rcph:     resw 1
dsk_fcih      equ dsk_rcsh      ; dsk_free_clus_x's FAT32 cluster, high word,
dsk_fcnh      equ dsk_rcdh      ; ...and its count's: THE SAME TWO WORDS
                                ; (kernel size pass 21, -4 kern_mega). Each
                                ; routine writes them before it reads them
                                ; and neither reads them past its own return;
                                ; neither reaches the other - the free count
                                ; walks the FAT through dsk_fat_ofs_x and the
                                ; window, the chain read through dsk_xfer,
                                ; and dsk_xfer calls neither - and a file
                                ; operation is the UI task's alone (SPEC.md
                                ; 20.6 rule 7: a worker touches no file), so
                                ; two cannot interleave either
%endif
dsk_wsec:     resw 1            ; dirw: sector index inside it
dsk_wguard:   resw 1            ; dirw: sectors left before the walk gives up
%ifndef KD_BUILD
dsk_wlast:    CLURES 1          ; dirw: the cluster the last step LEFT, 0 =
                                ; none yet - at a subdirectory's end, its last
                                ; one (BR-60). A step is taken only from a
                                ; cluster dsk_next_clus_x accepted, so a
                                ; non-zero value is in range; the root, and a
                                ; folder whose first cluster is not, stay 0
%endif

; --- the read-ahead cache's bookkeeping (SPEC.md 18.95) ---------------------
; Safe in .bss because nothing reads any of it while [dsk_rah_seg] is 0, and
; the claim that sets that word non-zero (dsk_rah_want) flushes the table and
; zeroes dsk_rah_next before anything can look. [dsk_rah_seg] itself is NOT -
; it is in .text with a real initialiser, because a shed reads it and
; mem_pg_own names it.
dsk_rah_tab:  resb DSK_RAH_RUNS * RAH_REC   ; one record per cached chunk
dsk_rah_next: resw 1            ; the next slot to spend (round robin), as a
                                ; SLOT INDEX - so the fill's wrap is a compare
                                ; against [dsk_rah_runs] itself and no second
                                ; copy of the width exists to go stale. It was
                                ; a byte offset, with `runs * 9` recomputed at
                                ; every fill to bound it. THREE more words
                                ; stood here - the slot being filled, and the
                                ; two words the scan-and-copy halves used to
                                ; pass an answer through before they became
                                ; dsk_rah_serve - and all three went with the
                                ; routines that passed them (18.95.1)
dsk_op:       resb 1            ; int 13h function for dsk_xfer: 02h / 03h
dsk_run:      resw 1            ; sectors in the int 13h call being issued
                                ; (SPEC.md 18.91). A module word for the same
                                ; reason dsk_op is one: dsk_xfer holds
                                ; sch_lock across the whole transfer, so
                                ; nothing can be inside it twice
dsk_ioerr:    resb 1            ; status (AH) of the last FAILED transfer;
                                ; 03h = write-protected media (SPEC.md 18.4)
%ifdef KERN_MEGA
dsk_bnc_n:    resw 1            ; sectors the bounce is moving: 1 through
                                ; dsk_secbuf, or a run through the landing
%endif
dsk_bnc_si:   resw 1            ; non-zero = .sector is moving ONE sector
                                ; through dsk_secbuf for a caller buffer that
                                ; straddles a 64KB page (SPEC.md 18.91.4), and
                                ; it is the caller's count, put back with...
dsk_bnc_bx:   resw 1            ; ...its ES:BX when that pass is done, as a
dsk_bnc_es:   resw 1            ; FAR POINTER (lds/les read the pair). Module
                                ; scratch on dsk_op's terms: sch_lock is held
                                ; across the whole transfer
%if dsk_bnc_es - dsk_bnc_bx != 2
  %error "dsk_xfer's bounce reads dsk_bnc_bx/dsk_bnc_es with lds/les: offset, then segment"
%endif
; --- the transfer's volume, banked once per dsk_xfer (SPEC.md 52.10.3) -------
; Module scratch on dsk_op's terms exactly: sch_lock is held across the whole
; transfer, so nothing can be inside dsk_xfer twice and one copy of each is
; enough. .bss and not .text because every one of them is WRITTEN at the top
; of the transfer that reads them.
dsk_fdraw:    resb 1            ; dsk_find: report the ON-DISK size rather
                                ; than the unpacked one (SPEC.md 20.14.3) -
                                ; api_file_find_raw's whole difference, and a
                                ; byte rather than a register because both
                                ; cells reach the body through one fence
dsk_unit:     resb 1            ; the row's int 13h drive - 0/1 for A:/B:, 80h
                                ; for a boot partition. NOT the volume index
dsk_cylmax:   resw 1            ; 80 on a floppy, 1024 on a hard disk
dsk_base:     resd 1            ; the partition base added to every LBA; 0
                                ; everywhere except a boot partition

; --- write-path state (SPEC.md 18.4), all reset by disk_mount ---------------
dsk_mntok:    resb 1            ; 1 only between a fully successful mount and
                                ; the next mount attempt - the write gate
%ifndef KERN_SMALL
dsk_mvok:     resb 1            ; ADJACENT to dsk_mntok (.publish sets both
                                ; with one word): 1 = no transfer has run on
                                ; this volume with its floppy motor stopped
                                ; since the mount - dskw_wck's question
                                ; (SPEC.md 18.9.1.3)
%endif
                                ; (a dsk_wpad was here to keep the words below
                                ; even-aligned. The target is an 8088 and its
                                ; bus is EIGHT BITS WIDE, so a word costs two
                                ; cycles at either parity and the byte bought
                                ; nothing; dsk_mntok above is `mov byte` /
                                ; `cmp byte` at all six sites, so nothing
                                ; wider was writing through it either)
dsk_rover:    CLURES 1          ; next cluster the allocator examines
dsk_fatd1:    resw 1            ; the dirty range's high end; the low end is
                                ; dsk_fatd0 in .text (it must read CLEAN before
                                ; the first mount, and .bss reads as 0)

section .text

section .cold                   ; ...the far entries themselves live HERE, or
                                ; their `call <body>` would cross too
%ifndef KD_BUILD
; -----------------------------------------------------------------------------
; dsk_goto's far entry (SPEC.md 2.6), and it is for the ON-DEMAND MODULES
; rather than for the kernel: DISKOPS.DRV has a FILE at one end
; of a sector copy (SPEC.md 18.99.8), so between two raw transfers it has to
; put the machine back where the file lives - which is exactly what dsk_goto
; is, including the free case where the volume has not moved and only
; [dsk_cwd] has to be re-aimed.
; -----------------------------------------------------------------------------
dskf_dsk_goto:          call dsk_goto
                    retf
%endif

; -----------------------------------------------------------------------------
; Far entries for the ON-DEMAND MODULES (SPEC.md 2.8)
;
; The floppy formatter is a module now (SPEC.md 18.96), and sectors are what
; it is FOR: its whole outbound surface is these three plus a duplicated error
; mapper. A module runs from a heap claim with a CS of its own, so a near call
; from `.modf` into this segment is the bug tools/os88ovlchk.py refuses - the
; same one SPEC.md 2.6 refuses between `.text` and `.cold`.
; -----------------------------------------------------------------------------
dskf_disk_read:          call disk_read_x
                    retf
dskf_disk_write:         call disk_write_x
                    retf
dskf_dsk_vol_row:        call dsk_vol_row_x
                    retf

section .text
