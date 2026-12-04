; =============================================================================
; os8088 - HDD.DRV / hddabi.inc
;
; What HDD.DRV and HDDTOOL.DRV both have to agree about (SPEC.md 52.11).
;
; The hard-disk driver is two images. HDD.DRV is resident from the moment the
; Drivers page is ticked and holds the probe, the transport, the volume table
; and the Control Panel page; HDDTOOL.DRV is read off the system volume when
; the user clicks Format or Install, and holds the partitioner, the formatter
; and the installer. Neither is a driver of the other's class - the tool is
; not in drv_tab at all and the kernel never sees it - so everything that
; crosses between them crosses through this file.
;
; Three kinds of thing are in here and the distinction matters:
;
;   CONSTANTS   are simply duplicated. An `equ` costs no bytes in either
;               image, so the on-disk shapes and table strides live here and
;               both sides assemble their own copy. Nothing to keep in step.
;   VERBS       are the two dispatch vocabularies - HDT_* is what the resident
;               may ask the tool to do, HSV_* what the tool may ask of the
;               resident. Each is one far call.
;   THE REQUEST BLOCK is how a verb carries more than the registers hold.
;
; **A NUMBER IN HERE IS AN ABI AND MUST NOT BE RE-USED.** The two images are
; separate files on the disk and there is nothing that makes a machine's
; HDDTOOL.DRV the same vintage as its HDD.DRV - an old tool beside a new
; resident is exactly what a half-copied floppy leaves. HD_ABI_VER is checked
; at load and a mismatch refuses, so add verbs at the end and bump the
; version; never renumber one. This is SPEC.md 20.8 rule 4's reasoning applied
; to a private interface, for the same reason and not by analogy.
; =============================================================================

HD_ABI_VER   equ 9              ; bumped whenever a verb changes meaning -
                                ; or a row field does: 5 is HDD_BIOS set on
                                ; EVERY row the ROM reads, which a 4 tool's
                                ; hd_kvol would not know a BIOS row by; 6 is
                                ; HDT_INIT's CX, the resident's dispatcher,
                                ; which a 5 tool took to be PKG_DISP and
                                ; is not from the HMA (SPEC.md 2.10.8);
                                ; 7 is HDT_PKG, the installer's package verb
                                ; (SPEC.md 117.4), which a 6 tool refuses; 8 gives HDT_INIT
                                ; separate code and data segments (117.11.4);
                                ; 9 is HSV_DETECT, the page's Detect button
                                ; (SPEC.md 52.13.5.2), which an 8 resident
                                ; would refuse as a verb it does not know
HD_TOOLFILE  equ 0              ; (the name itself is in the resident: a
                                ; string is not an ABI number)

HD_MAXDEV    equ 4              ; devices the probe will report
HD_MAXVOL    equ 6              ; volumes mountable at once: ONE PER FAT
                                ; PARTITION, primary or logical, each its own
                                ; drive letter and desktop icon (SPEC.md 52.4,
                                ; 52.4.1). Six is the kernel's DVOL_MAX (8)
                                ; less the two floppies: a seventh could never
                                ; be registered, so its row would be dead
HD_MAXLOG    equ 24             ; links an extended partition's chain is
                                ; followed for (SPEC.md 52.4.1): DOS letters
                                ; D: to Z: are 23 logical drives, and the cap
                                ; is what ends a chain that points at itself

; --- one device row, stride HDD_SIZE ----------------------------------------
HDD_KIND     equ 0              ; db: HDK_*
HDD_UNIT     equ 1              ; db: int 13h drive (80h/81h), or 0/1 on the
                                ; IDE channel in HDD_BASE (rung 0 transfers
                                ; read HDD_BIOS, which a BIOS row also holds)
HDD_FLAGS    equ 2              ; db: bit 0 = geometry known, bit 1 typed by
                                ; hand; HDF_CYLASK/HDF_CYLOK below
HDF_LBA      equ 0x04           ; ...rung 1: IDENTIFY word 49 bit 9 said the
                                ; drive takes LBA addressing, so a sector its
                                ; CHS geometry cannot name goes out in LBA mode
                                ; (SPEC.md 52.1.5)
HDF_EBIOS    equ 0x08           ; ...rung 0: AH=41h said the ROM has the
                                ; packet calls, so a sector past cylinder
                                ; 1,023 goes out as AH=42h/43h (SPEC.md 52.1.6)
HDF_XCYL     equ 0x10           ; ...rung 1: this IDE drive may be addressed
                                ; past cylinder 1,023, because no unpaired BIOS
                                ; row could be the same disk under a BIOS's
                                ; translation (SPEC.md 52.1.5) - without it a
                                ; drive past 504MB keeps the 1,024 bound and
                                ; stays unusable, as it always was
HDF_CYLASK   equ 0x40           ; ...rung 0's ROM has been ASKED whether one
                                ; int 13h may carry a read across a head
HDF_CYLOK    equ 0x80           ; ...and it may (SPEC.md 18.91.5): hd_bios_run
                                ; then bounds a read at the cylinder
HDD_BIOS     equ 3              ; db: the int 13h drive (80h/81h) of EVERY
                                ; row the ROM reads, else 0: a BIOS row's
                                ; (= HDD_UNIT), and an IDE row's when rung 1
                                ; took a drive the BIOS also knows (SPEC.md
                                ; 52.1.1). What DSV_GEOM, the kernel's
                                ; boot-volume question and rung 0's own int
                                ; 13h all ask by - so during the probe a BIOS
                                ; row hd_at_dup paired may carry the IDE unit
                                ; in HDD_UNIT and its port in HDD_BASE, for
                                ; hd_twins to prove at DRVV_READY
HDD_CYL      equ 4              ; dw: cylinders
HDD_HEADS    equ 6              ; dw: heads      } 1..255
HDD_SPT      equ 8              ; dw: sectors    } 1..63
HDD_BASE     equ 10             ; dw: the IDE task file's base port
HDD_SIZE     equ 12

HDK_NONE     equ 0
HDK_BIOS     equ 1              ; int 13h (an ST-11M's ROM, or an AT BIOS)
HDK_IDE      equ 2              ; the task file, directly

; What [hd_mbrok] says about hd_mbr. HMB_BAD and HMB_NONE are NOT the same
; answer: one means the disk has no partitions, the other means we do not know
; what it has, and only the first makes writing a blank table safe.
HMB_BAD      equ 0              ; the read failed - hd_mbr is a fabrication
HMB_OK       equ 1              ; it came off the disk with a signature
HMB_NONE     equ 2              ; it read fine and is unpartitioned

; --- one mounted volume, stride HDV_SIZE ------------------------------------
HDV_USED     equ 0              ; db: 1 = live
HDV_DEV      equ 1              ; db: which device row
HDV_VOL      equ 2              ; db: the kernel's volume index
HDV_PART     equ 3              ; db: which partition slot: 0..3 a primary,
                                ; 4 + n the n-th record of the extended
                                ; partition's chain (SPEC.md 52.4.1)
HDV_BASE     equ 4              ; dd: its first LBA on the device
HDV_SECS     equ 8              ; dw: its length, 0 = past 32MB (SPEC.md 18.7.5)
                                ; HDV_LSEG WAS HERE - the 6KB listing claim
                                ; this driver funded for the volume, retired
                                ; with the donation itself (SPEC.md 22.6)
HDV_VOLH     equ 10             ; db: OUR handle for it - the row's own index,
                                ; which is what comes back in DSV_BLK's AH
HDV_PARENT   equ 11             ; db: the PRIMARY slot it lives in: its own
                                ; for a primary, the extended partition's for
                                ; a logical drive - what hd_vol_find matches a
                                ; slot by as well, so dropping the extended
                                ; slot drops every drive inside it (52.4.1)
HDV_LEN      equ 12             ; dd: its WHOLE length, which hd_blk bounds
                                ; every transfer by: past 32MB HDV_SECS says
                                ; 'unknown' and rule 13 checks nothing, so
                                ; this is the one fence (SPEC.md 18.7.5)
HDV_SIZE     equ 16             ; ...and the stride follows it down: hd_vol_row
                                ; reaches a row with `mul ah`, so this has
                                ; never had to be a power of two

; --- the partition table's on-disk shape, at LBA 0 --------------------------
HP_TBL       equ 446            ; where the four entries start
HP_ESZ       equ 16
HP_STATUS    equ 0
HP_SHEAD     equ 1
HP_SSEC      equ 2
HP_SCYL      equ 3
HP_TYPE      equ 4
HP_EHEAD     equ 5
HP_ESEC      equ 6
HP_ECYL      equ 7
HP_LBA       equ 8
HP_SECS      equ 12
HD_MBRCODE   equ 446            ; the space in front of the table

HPT_NONE     equ 0x00
HPT_FAT12    equ 0x01
HPT_FAT16S   equ 0x04           ; FAT16 under 32MB - what DOS 3.3 wrote, and
                                ; what this driver writes up to 32MB
HPT_FAT16B   equ 0x06           ; FAT16 at or over 32MB - what it writes past
                                ; that since SPEC.md 52.3.1 - and
HPT_EXT      equ 0x05           ; an EXTENDED partition: a chain of logical
HPT_EXTL     equ 0x0F           ; drives, CHS- or LBA-flavoured (52.4.1)
HPT_FAT16L   equ 0x0E           ; ...the LBA-addressed flavour of it, which is
                                ; MOUNTABLE even though this driver never
                                ; writes one: another machine's FDISK did, and
                                ; the volume inside is the same FAT16
HPT_FAT32    equ 0x0B           ; FAT32, CHS- and LBA-flavoured: offered to
HPT_FAT32L   equ 0x0C           ; the kernel's mount on every kernel, which
                                ; reads it only on kern_mega (SPEC.md
                                ; 19.12.10), and never bounded by HP_MAX
HPT_NOTFAT   equ 0xFFFF & ~((1 << HPT_FAT12) | (1 << HPT_FAT16S) | (1 << HPT_FAT16B) | (1 << HPT_FAT16L) | (1 << HPT_FAT32) | (1 << HPT_FAT32L))
                                ; hd_part_isfat's table: bit n SET = type n
                                ; (< 16) is not a FAT volume
HP_MAXHI     equ 0x003F         ; the volume ceiling since SPEC.md 18.7.5 (it
                                ; was 65,535 sectors while an LBA was a word),
                                ; the
HP_MAXLO     equ 0xFED0         ; largest FAT16 there is: 65,524 clusters of
                                ; 32KB plus the metadata is 4,194,081 sectors,
                                ; and 4,194,000 (3FFED0h, 2,047.9MB) is that
                                ; with room for the root and a cylinder trim.
                                ; hd_part_big asks it of an entry

; =============================================================================
; HDT_* - what the RESIDENT asks the TOOL to do
;
; One far call to the tool's dispatcher at PKG_DISP with **BP = the tool's
; ENTRY OFFSET, out of its own header at +6, and the verb in AL** - which is
; drv_call's shape exactly (SPEC.md 51.2), and it is drv_call's shape because
; the dispatcher is `call bp / retf`: BP is an ADDRESS the dispatcher jumps
; to, never a number it passes on. Getting that wrong calls offset 1 of the
; image, runs through the header into its own `retf` byte, and returns having
; done nothing - no crash, no window, and nothing on screen to say so.
; =============================================================================
HDT_INIT     equ 0              ; in: DX = resident code segment, SI = its data
                                ; segment, BX = hd_svc's
                                ; offset in it, CX = its DISPATCHER's offset
                                ; in it (DRV_ORG + PKG_DISP: C00Ch from the
                                ; HMA). DX and not AX, because AL is
                                ; the verb. Called once
                                ; immediately after the image is read, before
                                ; anything else. out: CF = 1 = refuse (an ABI
                                ; mismatch), and the resident frees the image
HDT_FORMAT   equ 1              ; open the disk tool  (SPEC.md 52.2)
HDT_INSTALL  equ 2              ; open the installer  (SPEC.md 52.10.4)
HDT_SHUT     equ 3              ; close every window, free every claim. Must
                                ; leave NOTHING of the tool on screen: the
                                ; resident frees this image the moment it
                                ; returns, and a window whose W_SEG names
                                ; freed memory is a paint into whatever
                                ; claims it next
; --- and the four the PAGE is reached through (SPEC.md 52.13) ---------------
; The page lives in this image now, so DSV_CPPAINT and its three companions
; arrive as verbs. The kernel's own register contract is carried through
; UNCHANGED - DI = pane left, DX = pane top, CX/BX = the pane-relative point -
; because hd_tool_call touches none of them, so a thunk is a verb in AL and
; nothing else.
HDT_PAINT    equ 5              ; DSV_CPPAINT
HDT_CLICK    equ 6              ; DSV_CPCLICK, the press
HDT_UP       equ 7              ; DSV_CPUP, the release
HDT_DRAG     equ 8              ; DSV_CPDRAG
HDT_KEY      equ 9              ; DSV_CPKEY: BL = ASCII, BH = scan code (AL
                                ; being the verb), CF = 0 taken. It carries NO
                                ; pane origin - the panel's W_ONKEY has a key
                                ; and nothing else - so the page draws at the
                                ; origin its last PAINT banked
HDT_PKG      equ 10             ; HDD.DRV's HDV_TOOL, forwarded (SPEC.md
                                ; 117.4): CL = an HDI_* (apps/os88api.inc),
                                ; ES = THE CALLING PACKAGE'S segment and every
                                ; buffer in it. out CF = 0 and AL = the answer
HDT_BUSY     equ 4              ; out: CF = 1 = a window of mine is still
                                ; VISIBLE, so do not unload me. Visible and not
                                ; merely allocated: closing one of these is a
                                ; hide (SPEC.md 38.1), so a non-zero handle
                                ; outlives the window the user shut and would
                                ; pin this image for the session

; =============================================================================
; HSV_* - what the TOOL asks of the RESIDENT
;
; One far call the other way, AL = the verb and SI = a request block in the
; TOOL's segment (the resident knows that segment: it loaded it). The block
; rather than the registers, because HSV_RAW alone wants an op, a device, a
; 32-bit LBA, a far buffer and a count - and a uniform shape means a verb
; added later needs no new calling convention.
;
; Every verb preserves what a near proc would and answers in CF.
; =============================================================================
HSV_RAW      equ 0              ; a raw transfer to a DEVICE, outside any
                                ; volume. The request block below
HSV_SYNC     equ 1              ; copy the device table, [hd_ndev] and
                                ; [hd_sel] into the tool's own copies, which
                                ; is what lets hd_dev_row and hd_chs stay
                                ; ordinary near code in both images
HSV_MOUNT    equ 2              ; in: HRQ_DEV/HRQ_SLOT -> mount that partition
                                ; out: CF, AL = the kernel volume index
HSV_UNMOUNT  equ 3              ; in: HRQ_DEV/HRQ_SLOT -> drop EVERY volume
                                ; mounted on that partition (it subsumes the
                                ; volume-table walk the tool used to do, so
                                ; hd_vols need not be shared at all)
HSV_CFGMARK  equ 4              ; stage the settings blob (SPEC.md 52.6). No
                                ; disk I/O - the panel's close writes it
HSV_MSG      equ 5              ; in: AH = an HDM_* -> the page's caption.
                                ; A CODE AND NOT A POINTER: font_str reads
                                ; through DS and the page is drawn with DS =
                                ; the RESIDENT, so a string in the tool's
                                ; segment would render that image's own bytes
HSV_PAGE     equ 6              ; the Control Panel owes its page a repaint
; --- what the PAGE pushes back (SPEC.md 52.13) ------------------------------
; The page edits ITS copy of the device table and the resident owns the real
; one, so every change it makes crosses as a verb. None of them is a
; convenience: hd_devs over there is what the transport addresses, hd_vols is
; the volume table the kernel registered against, and neither may be written
; from this side.
HSV_SEL      equ 8              ; in: HRQ_DEV -> the panel's highlight, which
                                ; hd_mount and hd_cfg_automount read
HSV_GEOM     equ 9              ; in: HRQ_DEV + HRQ_CYL/HEADS/SPT/FLAGS -> the
                                ; typed geometry, stored and pushed to the
                                ; drive with SET PARAMETERS where the rung
                                ; has one
HSV_MOUNTDEV equ 10             ; in: HRQ_DEV -> mount every FAT partition on
                                ; it, which is the page's Mount button
HSV_UNMOUNTDEV equ 11           ; in: HRQ_DEV -> ...and its Unmount
HSV_STATE    equ 12             ; out: HRQ_RES = [hd_msgc], HRQ_VOL = a MASK
                                ; of which devices have a mounted volume.
                                ; Separate from HSV_SYNC because hd_svc banks
                                ; BX..ES and AX is spent on that verb's two
                                ; counts - so a second answer needs the block
HSV_VOLOF    equ 13             ; in: HRQ_DEV/HRQ_SLOT -> HRQ_RES = the kernel
                                ; volume index mounted on that partition, 0FFh
                                ; = none. What lets the installer's State
                                ; column print a drive LETTER (SPEC.md
                                ; 52.10.4.2) without a sight of hd_vols
HSV_DETECT   equ 14             ; in: HRQ_DEV -> HRQ_CYL/HEADS/SPT = what
                                ; the PROBE said about that device, before any
                                ; saved or typed geometry replaced it (all 0 =
                                ; it could not say). The page's Detect button
                                ; puts it back with HSV_GEOM (SPEC.md 52.13.5.2)
HSV_CTRS     equ 7              ; SPEC.md 52.10.9's DEVICE counters into
                                ; HRQ_C0..C2. Implemented only in an INSTBENCH
                                ; build - the number is allocated here
                                ; unconditionally all the same, because an
                                ; `equ` costs no bytes and a verb number that
                                ; existed in one build and not another is
                                ; exactly the ABI drift this file forbids

; --- HDM_*: THE PAGE'S CAPTION, AS A CODE ------------------------------------
; `[hd_msgc]` is one of these and never a pointer, and the reason is the one
; HSV_MSG already gives one image out: `font_str` reads through DS, so a
; caption is only ever a pointer in the image that RENDERS it. The resident
; sets a code from a mount, a config load or a failed tool open; the page - in
; whichever image it lives - owns the strings and resolves the code against
; its own. Getting that wrong does not fault: it letters whatever the other
; image happens to hold at that offset.
;
; HDM_MOUNTED is the one that is BUILT rather than looked up ('Mounted 3
; volumes'), off `[hd_nmnt]`, which the resident keeps for it.
HDM_PICK      equ 0             ; 'Pick a drive, then a button'
HDM_NOSYS     equ 1             ; 'Need the system disk'
HDM_NOTOOL    equ 2             ; 'Tool would not open'
HDM_TYPED     equ 3             ; 'Geometry set by hand'
HDM_NOGEOM    equ 4             ; 'Geometry unknown: type it'
HDM_NODEV     equ 5             ; 'No hard disk found'
HDM_MNOTAB    equ 6             ; 'No partition table yet'
HDM_MNOFAT    equ 7             ; 'No FAT partition on it'
HDM_MHAVE     equ 8             ; 'Already mounted'
HDM_MBIG      equ 9             ; 'Partition is over 2GB'
HDM_MFULL     equ 10            ; 'No free volume'
HDM_UNMOUNTED equ 11            ; 'Unmounted'
HDM_MOUNTED   equ 12            ; ...and 'Mounted N volume(s)', BUILT
HDM_DETECTED  equ 13            ; 'Geometry as detected'
HDM_N         equ 14            ; the table's length, asserted where it is

; --- the request block, in the TOOL's segment --------------------------------
HRQ_DEV      equ 0              ; db: a device index (not a row pointer - the
                                ; row is in the resident's table)
HRQ_SLOT     equ 1              ; db: a partition slot, 0..3
HRQ_OP       equ 2              ; db: HSV_RAW: 0 = read, 1 = write
HRQ_RES      equ 3              ; db: what a verb answers, where a byte is
                                ; the whole answer - HSV_MOUNT's volume index,
                                ; HSV_UNMOUNT's did-anything-go
HRQ_LBA      equ 4              ; dd: HSV_RAW: the device-absolute LBA
HRQ_SEG      equ 8              ; dw: HSV_RAW: the buffer, in the TOOL's
HRQ_OFS      equ 10             ; dw: segment
HRQ_CNT      equ 12             ; dw: HSV_RAW: sectors
HRQ_VOL      equ 14             ; db: HSV_UNMOUNT: the LAST kernel volume
                                ; index it dropped, 0xFF = none. HRQ_RES
                                ; already says whether anything went; the
                                ; installer needs to know WHICH, because the
                                ; volume that goes away may be the one the
                                ; user is standing on and both halves of
                                ; SPEC.md 51.5.2's bank name it (52.10.8)
HRQ_PAD      equ 15
HRQ_C0       equ 16             ; dw: HSV_CTRS: device commands issued,
HRQ_C1       equ 18             ; dw: ...sectors they carried,
HRQ_C2       equ 20             ; dw: ...and controller resets
HRQ_CYL      equ 22             ; dw: HSV_GEOM: the typed geometry, and it
HRQ_HEADS    equ 24             ; dw: gets THREE fields of its own rather than
HRQ_SPT      equ 26             ; dw: borrowing HRQ_C0..C2 - those are an
HRQ_FLAGS    equ 28             ; db: INSTBENCH build's, so sharing the bytes
                                ; would make this verb's meaning depend on a
                                ; knob nobody building it would think to check
HRQ_SIZE     equ 30
