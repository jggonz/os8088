; =============================================================================
; os8088 - driver.inc
;
; Loadable drivers (SPEC.md 51): the table, the loader, the settings file and
; the deferred boot notice. Prefix `drv_`.
;
; A driver is a package that is not an application. Same 32-byte header, same
; org 0, same paragraph-aligned heap claim, same three-byte dispatcher at
; PKG_DISP - so `drv_call` is `wm_pkgcall` with the far pointer taken out of
; a driver row instead of a window record, and a driver author writes near
; procs with near `ret`s exactly as a package author does. Four things
; differ:
;
;   - It is a **.DRV file**, and the mount types an entry as an application
;     only when its extension is O88 (SPEC.md 19), so a driver can never be
;     double-clicked into the loader. To the file manager it is data.
;   - Its header version is **4**, so if one ever did reach ld_check_hdr it
;     would be refused there too. Two independent gates, because "the kernel
;     ran a driver as an application" is not a failure mode worth one gate.
;   - It has **no instance record**: no dock tile, no Task Manager row, no
;     window, no I_CYC billing. Its memory is a kernel claim (MEM_K_DRV), so
;     the Task Manager counts it as system RAM, which is what it is.
;   - **Its bss ships inside its image**, zero-filled on the floppy by
;     tools/os88drv.py. A package's bss is claimed by the loader because a
;     package's is large and its file is read by a peek-then-size dance; a
;     driver's is a few hundred bytes, and paying for them on disk buys a
;     load path with exactly one claim in it - claimed at the size the
;     directory entry already reported, before a byte is read. Bulk buffers
;     are a driver's own OSAPI_MEM_CLAIM at attach, not bss.
;
; THE OS DISK MAY BE ABSENT. Every path here treats "no readable system disk"
; as an ordinary answer and never as a failure to recover from: at boot the
; machine comes up without the driver and says so afterwards (drv_notice), and
; at runtime the Control Panel refuses the click with the reason in prose.
; That is the sw_avail idiom (SPEC.md 32) pointed at a floppy drive.
;
; Boot ordering, binding: drv_boot runs BEFORE the desktop's first paint, so a
; machine whose sound driver loads has sound from the first frame - and
; drv_notice runs AFTER it, because a window cannot go up on a screen that has
; not been painted. A failure is banked in the row, never reported where it
; happens.
; =============================================================================

; DRV_PCIETH, the PCI Ethernet row (SPEC.md 125.5), is NOT DEFINED on any
; build: ETHER.DRV drives the RTL8139 as a backend (72.25) and row 2 finds it,
; so a second row loading the same file was a second tick box for one choice.
; Its SYSTEM.CFG bit 11 is read as row 2's (CFG_BOOT, below) and never written.
DRV_CFG_PCIBIT equ 1 << 11      ; the retired row's bit...
DRV_CFG_ETHBIT equ 1 << 4       ; ...and the Ethernet row's (drv_cfgbit)
%ifdef VID_EXT
DRV_VX      equ 1               ; ...plus VESA.DRV's row, LAST on both big
%else                           ; builds (SPEC.md 120.1): a DRVC_OVL row like
DRV_VX      equ 0               ; the absolute mouse's, with a SYSTEM.CFG bit
%endif                          ; (drv_cfgbit's 9) and a Drivers-page tick.
                                ; An `equ` and not a %define, so that
                                ; tests/unit/t_drvmem.py's expression reader
                                ; can evaluate DRV_MAX
%ifdef DRV_PEN
DRV_LP      equ 1               ; ...plus LIGHTPEN.DRV's row (SPEC.md 9.17),
%else                           ; after PC1MOUSE.DRV's, on kern_big and
DRV_LP      equ 0               ; kern_emu: not kern_mega's (kernel.asm)
%endif
%ifdef DRV_INP
DRV_IP      equ 1               ; ...plus INPORT.DRV's row (SPEC.md 9.18),
%else                           ; after the pen's, on kern_big and kern_mega:
DRV_IP      equ 0               ; not kern_emu's (kernel.asm)
%endif
%ifdef KERN_EMU
DRV_MAX     equ 11 + DRV_VX + DRV_LP ; rows in drv_tab. The FIFTH is SPEC.md 72's
                                ; Ethernet card and the SIXTH is SPEC.md
                                ; 9.11's absolute mouse - the one DRVC_OVL row
                                ; in the table, which takes no publication
                                ; class and exists only so SYSTEM.CFG carries
                                ; a bit for it and the page can untick it.
                                ; **kern_emu ALONE** (SPEC.md 9.11.7): the row
                                ; is the sixth on that build and does not
                                ; exist on the other two. The SEVENTH is
                                ; kern_big's sixth, the CH375 USB mouse
                                ; (SPEC.md 9.12) - after the absolute mouse
                                ; here so that row keeps index 5. The EIGHTH
                                ; is kern_big's seventh, EMS.DRV (SPEC.md 107)
                                ; and the NINTH its eighth, CDROM.DRV (SPEC.md
                                ; 119), the TENTH its ninth, HTTPFS.DRV
                                ; (SPEC.md 122), and PC1MOUSE.DRV is appended
                                ; after the optional VESA/PCI rows. NO
                                ; JOYSTICK.DRV here (SPEC.md 137.1, DRV_JOY)
%elifdef KERN_BIG
DRV_MAX     equ 12 + DRV_VX + DRV_LP + DRV_IP ; ...and kern_big stops at ZIP.DRV (SPEC.md
                                ; 138.1; kern_emu has none), after
                                ; JOYSTICK.DRV (SPEC.md 137.1; nor has
                                ; kern_emu), after PC1MOUSE.DRV
                                ; and HTTPFS.DRV (SPEC.md
                                ; 121), after CDROM.DRV (SPEC.md 119), after
                                ; EMS.DRV (SPEC.md 107), after the
                                ; CH375 USB mouse (SPEC.md
                                ; 9.12), appended after the parallel link so
                                ; rows 0-4 keep their indices.
                                ; The absolute mouse's row was HERE until
                                ; SPEC.md 9.11.7 and the machine this project
                                ; is calibrated against could never use it:
                                ; the probe is 386 code, so on an XT the row,
                                ; its two strings, its drv_memk word and the
                                ; whole of vmmouse.inc were bytes spent to
                                ; carry a tick box that must stay unticked.
                                ;
                                ; **ROWS 0-4 DO NOT MOVE, so the SYSTEM.CFG
                                ; BITMAP DOES NOT EITHER** (drv_cfgbit): the
                                ; row that went was the LAST one, which is the
                                ; whole reason this subtraction is free where
                                ; kern_small's is not. A settings file written
                                ; by a kern_emu machine and read on a kern_big
                                ; one has bit 5 set for the absolute mouse,
                                ; and bit 5 is INPORT.DRV's here (SPEC.md
                                ; 9.18.1): the other pointer driver is tried,
                                ; finds no chip, and refuses. The reverse is
                                ; the same, VMMOUSE.DRV refusing.
                                ; That is the SAME disk being readable by both
                                ; builds, which kern_small's row COUNT change
                                ; once could not manage - before SPEC.md 51.0
                                ; took its driver layer out (below).
                                ;
                                ; The settings word carries one bit per row, so
                                ; the FILE FORMAT allows 16 - and the CONTROL
                                ; PANEL allows any number too: the Drivers page
                                ; fits CP_DVIS rows and SCROLLS (SPEC.md
                                ; 31.1.1), which is what SPEC.md 31.1 named as
                                ; the answer the first time a fifth driver was
                                ; wanted. Row 2's note about a fifth row
                                ; falling off the bottom is what that work
                                ; fixed.
%else
DRV_MAX     equ 4               ; **kern_small HAS NO RAM DISK** (SPEC.md
                                ; 62.9.15): a 128-256KB machine has nothing to
                                ; spare for a store made of the memory it is
                                ; short of. SINCE SPEC.md 51.0 kern_small HAS
                                ; NO DRIVER LAYER AT ALL: no drv_tab, no
                                ; drv_cfgbit and no SYSTEM.CFG are assembled
                                ; (they are OS88_DRIVERS's, which is kern_big's),
                                ; so the row-move and settings-bit divergence
                                ; this note used to describe no longer exists.
                                ; This constant survives only for the few
                                ; kern_small sites that still name it
%endif

; --- driver classes (SPEC.md 51.2) -------------------------------------------
; A class is also a PUBLICATION SLOT. Every table below that says "the driver
; whose services are published" is per class, because two drivers of different
; classes are attached at once the moment a machine has a sound card and a hard
; disk - and a single publication made the second attach silently disconnect
; the first (SPEC.md 51.2.1).
DRVC_SOUND  equ 1               ; fills the FM and STREAM tiers (SPEC.md 34)
DRVC_DISK   equ 2               ; block volumes: hard disks (SPEC.md 51.8)
DRVC_NET    equ 4               ; **THE ETHERNET CARD** (SPEC.md 72) - and
                                ; not the parallel link, which this line said
                                ; for a cycle after the cable moved to
                                ; DRVC_FILE (62.9) to serve a volume. It serves
                                ; SOCKETS through DSV_PKGCALL (SPEC.md 72) and
                                ; no blocks: its DSV_BLK is 0
DRVC_RETIRED3 equ 3             ; WAS the serial monitor's, and the driver is
                                ; gone (SPEC.md 58). THE NUMBER STAYS: a class
                                ; is an index into drv_fptr* below, which
                                ; drv_cls_fp walks contiguously, so reusing 3
                                ; renumbers DRVC_NET and DRVC_FILE - both of
                                ; them shipped ABI, both of them named in a
                                ; SYSTEM.CFG somebody already has. The slot
                                ; below is kept beside it for the same reason
                                ; and is never published: a class IS the
                                ; publication slot, and handing a driver
                                ; somebody else's would disconnect a sound card
                                ; or a hard disk the moment the user ticked it
                                ; (SPEC.md 51.2.1)
DRVC_FILE   equ 5               ; a volume served by somebody ANSWERING
                                ; QUESTIONS ABOUT FILES rather than about
                                ; sectors (SPEC.md 62.9). Deliberately not
                                ; named for the cable: a serial redirector, a
                                ; RAM disk and a host-filesystem passthrough
                                ; under an emulator are the same shape, and
                                ; the last of those is the only one of the
                                ; four that can be tested in a container
DRVC_POINT  equ 6               ; a POINTING DEVICE the kernel does not
                                ; drive itself (SPEC.md 9.12): the CH375 USB
                                ; mouse. A real class and not DRVC_OVL because
                                ; the driver needs a WORKER, and drv_task's
                                ; spawn fence - like every driver fence - asks
                                ; whether the caller is a PUBLISHED driver.
                                ; APPENDED, never slotted into the retired 3:
                                ; a class number is ABI (DRVC_RETIRED3 above)
DRVC_EMS    equ 7               ; EXPANDED MEMORY: a LIM EMS board's page
                                ; registers (SPEC.md 107). A real class, its
                                ; table read in place like every class's but
                                ; SOUND's (kernel size pass 19): its one live
                                ; cell is DSV_PKGCALL, which rode drv_fptr7's
                                ; offset half from pass 11 until then
DRVC_FILE2  equ 8               ; a SECOND file-redirector class (SPEC.md
                                ; 62.9.19), so two can be attached at once:
                                ; RAMDISK.DRV's, with NET.DRV - the cable -
                                ; keeping DRVC_FILE. One publication slot per
                                ; class is the model (51.2.1), and until this
                                ; the two shipped drivers shared one and were
                                ; mutually exclusive. It KEEPS A COPY of its
                                ; table, unlike the two classes before it, so
                                ; drv_cls_svc_x and drv_pkg_call_x each step
                                ; over POINT and EMS to reach its slot
DRVC_CD     equ 9               ; the THIRD file-redirector class (SPEC.md
                                ; 119.1): CDROM.DRV's, an ATAPI CD-ROM's
                                ; ISO 9660 volume answered as FSV_* verbs and
                                ; its audio as a package door. Appended after
                                ; DRVC_FILE2 because a class number is ABI; it
                                ; KEEPS A COPY of its table, like class 8
DRVC_HTTP   equ 10              ; the FOURTH file-redirector class (SPEC.md
                                ; 122.1): HTTPFS.DRV's, a read-only volume
                                ; whose files are fetched over HTTP. Its own
                                ; class and not DRVC_FILE's because the cable
                                ; is one of the two transports it runs over,
                                ; and a class is one publication slot. KEEPS
                                ; A COPY of its table, like classes 8 and 9
DRVC_JOY    equ 11              ; THE GAME PORT (SPEC.md 137.1): JOYSTICK.DRV's.
                                ; A class of its own because a PACKAGE finds
                                ; it by class (apps/os88joy.inc's joy_find),
                                ; appended because a class number is ABI. Its
                                ; table is read in place like every class's
                                ; but SOUND's; its one live cell is
                                ; DSV_PKGCALL (and the page's, J5)
DRVC_ZIP    equ 12              ; the SECOND BLOCK class (SPEC.md 138.1):
                                ; ZIP.DRV, an Iomega Zip drive on the parallel
                                ; port - kern_big's and kern_mega's alone
                                ; (OS88_ZIP, kernel.asm). Its volume is DVK_DRV
                                ; and dispatched through DSV_BLK like
                                ; DRVC_DISK's - dsk_vol_add's kind derivation
                                ; already says so, its file range being CLOSED
                                ; at DRVC_HTTP - but REMOVABLE
                                ; (dsk_vol_fixed_x), and lettered from D:
                                ; (18.7.4). No copy of its table: dsk_xfer
                                ; reads DSV_BLK in place, through
                                ; [drv_blkcls], as for every class since
                                ; kernel size pass 19
EMSV_GONE   equ 8               ; ...and the one EMS verb the kernel sends:
                                ; an instance is torn down (SPEC.md 107.1,
                                ; xm_release_rec). Mirrored from os88api.inc
NETV_GONE   equ 0x42            ; ...and the one NET verb it sends, for the
                                ; same reason: ETHER.DRV holds its ring pool
                                ; while an instance that has spoken to it
                                ; lives (SPEC.md 72.13.4). Clear of every
                                ; door's own verbs, WZV_PAINT and DRV_ICONV.
                                ; Mirrored from drivers/net/netpkg.inc
%ifdef OS88_DRIVERS
%ifndef KERN_EMU
%define DRV_JOY                 ; JOYSTICK.DRV's row, class slot and blob:
%endif                          ; kern_big and kern_mega, NOT kern_emu - the
                                ; owner's decision (SPEC.md 137.1): it is the
                                ; virtual-machine kernel, no VM emulates a
                                ; game port, and its rung had 16 bytes left
%endif
%ifdef OS88_ZIP
DRVC_MAX    equ 12              ; classes, and so publication slots - 11
                                ; (DRVC_JOY's, SPEC.md 137.1) and 12
                                ; (DRVC_ZIP's, SPEC.md 138.1) appended...
%elifdef DRV_JOY
DRVC_MAX    equ 11              ; ...(a build with the game port and no Zip)...
%elifdef OS88_DRIVERS
DRVC_MAX    equ 10              ; ...and TEN on kern_emu, which has neither:
                                ; DRVC_JOY is a number a package may still
                                ; pass, and drv_cls_idx refuses it by range
%else
DRVC_MAX    equ 5               ; ...and FIVE where there is no driver layer at
                                ; all (SPEC.md 51.0), because the only thing
                                ; this constant sizes there is the `drv_owner`
                                ; table of permanent zeros below, and a sixth
                                ; class that can never be published is a word
                                ; of a kernel with three bytes left in its
                                ; image rung. It is safe to diverge because
                                ; DRVC_MAX is NOT published: `apps/os88api.inc`
                                ; mirrors the class NUMBERS a package passes to
                                ; OSAPI_DRV_CALL and not the ceiling, so what a
                                ; kern_small package asking for DRVC_POINT gets
                                ; is `cmp al, DRVC_MAX`'s refusal, which is the
                                ; true answer on a machine that can load no
                                ; driver (SPEC.md 9.12.5)
%endif

; HB_KEEPSET - the classes a hibernate KEEPS across the picture (SPEC.md 87.4
; step 1: hbm_sweep's skip list, the same set - the Zip drive joined both
; where OS88_ZIP is, SPEC.md 138.1) and so the only drivers a
; resume can need to reach its image: drv_boot_x's PASS 1 on kern_big and
; kern_emu, before the hibernation probe; everything else is pass 2
; (drv_boot2_x, SPEC.md 51.3.4). A row's class as a bit.
%ifdef OS88_ZIP                ; ...and the Zip drive where there is one: the
                                ; skip list keeps it too (SPEC.md 138.1)
HB_KEEPSET  equ (1 << DRVC_DISK) | (1 << DRVC_FILE) | (1 << DRVC_FILE2) | (1 << DRVC_CD) | (1 << DRVC_EMS) | (1 << DRVC_ZIP)
%else
HB_KEEPSET  equ (1 << DRVC_DISK) | (1 << DRVC_FILE) | (1 << DRVC_FILE2) | (1 << DRVC_CD) | (1 << DRVC_EMS)
%endif

DRVC_OVL    equ 0x40            ; NOT A CLASS, and mirrored from
                                ; drivers/os88drv.inc: a driver-shaped image
                                ; its OWNER loads and attaches, with no row in
                                ; drv_tab, no publication slot and no Control
                                ; Panel tick (SPEC.md 52.11). Well clear of
                                ; DRVC_MAX, so drv_cls_idx refuses it by range
                                ; alone and it can never take a class by
                                ; accident. HDDTOOL.DRV's owner is HDD.DRV;
                                ; XMEM.DRV's is the kernel (SPEC.md 41.12)

; --- driver table row, stride DRVR_SIZE --------------------------------------
; DRVR_DISP and DRVR_SEG are adjacent, in that order, ON PURPOSE: together
; they are the far pointer `call far [bx+DRVR_DISP]` reads, so arming the row
; is one word written and disarming it is one word cleared.
DRVR_DISP   equ 0               ; dw: PKG_DISP - the dispatcher's offset
DRVR_SEG    equ 2               ; dw: the segment it runs in, 0 = not loaded
DRVR_FILE   equ 4               ; dw: -> its NUL 8.3 file name (.text)
DRVR_TITLE  equ 6               ; dw: its display name, an OFFSET into DRV_TITLES
                                ; (the blob's and CTRL.DRV's copies, not resident)
DRVR_PARA   equ 8               ; dw: PARAGRAPHS its claim took, 0 = not
                                ; loaded (a whole number of granules,
                                ; SPEC.md 50.2.1; it was KB)
DRVR_ENT    equ 10              ; dw: its entry offset, banked at load
DRVR_CLASS  equ 12              ; db: the DRVC_* this row expects
DRVR_WANT   equ 13              ; db: 1 = the user wants it loaded
DRVR_ERR    equ 14              ; db: DRVE_* from the last attempt
DRVR_ANS    equ 15              ; db: 1 = the USER has answered this row - a
                                ; Drivers page click, or SYSTEM.CFG's 'DA'
                                ; key - so DRVR_WANT is theirs. 0 = the
                                ; MACHINE's: a sniff's default, or nothing,
                                ; decided again on every boot and never
                                ; written back as an answer (SPEC.md 51.5.4).
                                ; It was DRVR_PAD; the two rows that live
                                ; outside drv_tab (blank.inc, xmem.inc) carry
                                ; no such byte and nothing walks them for it
DRVR_SIZE   equ 16
%if DRVR_SIZE != 16 || DRV_MAX > 15
%error "driver task owner tags need 16-byte rows and at most 15 rows"
%endif

; --- load failures (SPEC.md 51.3). Every one of them is survivable. ----------
DRVE_OK     equ 0
DRVE_DISK   equ 1               ; no readable system disk in A:
DRVE_NOENT  equ 2               ; it is not on that disk
DRVE_BAD    equ 3               ; not a driver image
DRVE_MEM    equ 4               ; the heap cannot fund it
DRVE_HW     equ 5               ; it loaded and found no hardware
DRVE_BUSY   equ 6               ; ...or found it and cannot have it, because
                                ; something the kernel owns is already using
                                ; the line. DISTINCT from DRVE_HW on purpose:
                                ; "no hardware found" sends the user looking
                                ; for a card that is sitting right there, and
                                ; the fix for the two is not the same one -
                                ; DRVE_HW wants a card, this wants a jumper
                                ; or a different port
DRVE_TWICE  equ 7               ; a driver was asked to attach while it was
                                ; already attached. THE ONLY CODE HERE THAT
                                ; BLAMES THE SOFTWARE: every other value is a
                                ; fact about the machine the user might act on,
                                ; and this one says the machine is fine and the
                                ; code is wrong. It exists because that bug is
                                ; otherwise SILENT and expensive - snd_entry
                                ; let DRVV_READY fall into its attach body and
                                ; re-attached on every single load, which
                                ; succeeded (the hardware is still there and
                                ; answers the second probe) while orphaning a
                                ; 12KB DMA claim, so the only symptom was a
                                ; heap 12KB short. A second attach now refuses
                                ; and SAYS SO, on the Drivers page and in the
                                ; boot notice, next to the driver's own name
                                ; (SPEC.md 51.2.2)
DRVE_NOVOL  equ 8               ; DRVV_READY's answer, never attach's: the
                                ; driver is up and found NOTHING TO DO - a
                                ; disk driver that mounted no volume. A row
                                ; the user ticked stays loaded and reads it on
                                ; the Drivers page; a row the MACHINE chose
                                ; is taken down again by drv_boot (51.3.2)
DRVE_NERR   equ 9               ; how many strings drv_errstr has

; OSAPI_DRV_USE's verbs in AH (SPEC.md 117.3), MIRRORED in apps/os88api.inc
DRVU_UP     equ 0               ; bring a class's driver up: the tick's load
DRVU_DONE   equ 1               ; the panel close's notifier, with no panel
DRVU_CALL   equ 2               ; OSAPI_DRV_CALL_AT, asked as the machine

; --- .drv header: the .o88 header's shape with a different version -----------
DRV_H_MAGIC equ 0               ; word: 0x384F ('O','8')
DRV_H_VER   equ 2               ; byte: DRV_VER = driver (a package is PKG_FMT)
DRV_H_CLASS equ 3               ; byte: DRVC_*
DRV_H_LINK  equ 4               ; word: 0 (org 0, like every v3 package)
DRV_H_KEEP  equ 4               ; = DRV_H_LINK: once ATTACH has answered, the byte
                                ; offset the driver still needs: %1_att
                                ; shrinks the claim to it (SPEC.md 51.1.3).
                                ; ld_hdr_ok has held it to 0 at the read, so
                                ; only a driver that MEANT it can say so
DRV_H_ENTRY equ 6               ; word: entry offset
DRV_H_IMG   equ 8               ; word: image size = the file's whole size
DRV_H_FSV   equ 10              ; word: THE FSV_* TABLE LENGTH THIS DRIVER WAS
                                ; BUILT WITH (SPEC.md 62.9.1.1). Not read
                                ; since kernel size pass 19: FSV_FLOOR
DRV_H_DISP  equ PKG_DISP        ; 12: `call bp / retf`, exactly as a package
DRV_H_DSV   equ 15              ; byte: THE DSV_* TABLE LENGTH THIS DRIVER WAS
                                ; BUILT WITH (SPEC.md 51.2), DSV_FLOOR, in bits
                                ; 0-5 - which nothing reads since kernel size
                                ; pass 19 - and OS88_DRV_HIGHOK / _HICLAIM in
                                ; bits 7 and 6, which kern_mega's loader does
DRV_H_BSSP  equ 31              ; byte: THE BSS SIZE IN PARAGRAPHS
                                ; (docs/plans/O88-COMPRESSION-PLAN.md 12.6). This
                                ; file's banner used to say a driver has no
                                ; bss and its zeroed data ships on the floppy,
                                ; and measured that was 6,722 bytes of
                                ; TRAILING ZEROS across the twelve shipped
                                ; drivers - ether.drv alone had a single
                                ; 4,066-byte run - every one of them a byte
                                ; read off a floppy to be told it is zero.
                                ; os88drv.py strips them and writes the count
                                ; here; drv_check below zeroes them again.
                                ; THE BYTE IS FREE because the name at +16 is
                                ; capped at 15 characters, so every driver ever
                                ; built has a NUL here - and 0 reads as "no
                                ; bss", which is why this needed no version
                                ; bump and no driver source change
                                ; **NOTHING IS RESERVED FOR IT IN ADVANCE**
                                ; (SPEC.md 51.1.2). A `DRV_BSS_KB equ 4` used
                                ; to pad the claim - 255 paragraphs being
                                ; 4,080 bytes, so 4KB covered the largest
                                ; declarable bss - and drv_bss handed the
                                ; remainder back with a shrink, the note here
                                ; pricing that at "a few hundred transient
                                ; bytes". It was 14,336 permanent ones:
                                ; mem_regrow's shrink keeps the BASE and frees
                                ; the TAIL, and the tail of a top-down claim
                                ; is walled in between this driver and the one
                                ; loaded before it. The claim is exact now and
                                ; drv_check REFUSES an image whose bss the claim
                                ; does not cover: os88drv.py strips the zero
                                ; run only to the 512-byte rung, so a driver
                                ; this tree built always fits (SPEC.md 51.1.2)
DRV_HDR_SZ  equ 0x20
DRV_VER     equ 14              ; 4 until the API table moved, 7 until two
                                ; cells were re-contracted, 9 until the RAM
                                ; disk's class moved, 11 until the heap's
                                ; granule became 512 bytes and a driver's
                                ; strip rung with it (SPEC.md 20.2.0,
                                ; 50.2.1): a driver far-calls the table too.
                                ; Mirrored in drivers/os88drv.inc and
                                ; tools/os88drv.py
DRV_MAX_KB  equ 40              ; the biggest driver image we will claim
DRV_BLOB_SZ equ 34              ; a driver's own settings, carried in
                                ; SYSTEM.CFG (SPEC.md 51.9). 34 bytes is what
                                ; the disk driver needs for four devices, and
                                ; it is reserved on every machine - which is
                                ; the price of not making the ONE file the
                                ; boot already reads into two
DRV_RBLOB_SZ equ 24             ; ...and the RAM disk's (SPEC.md 51.9.1), which
                                ; is a SECOND blob and not a share of the first.
                                ; A BLOB BELONGS TO A drv_tab ROW, never to a
                                ; class: the RAM disk and the parallel link are
                                ; BOTH DRVC_FILE, so a class-keyed blob would
                                ; have handed one driver's settings to the
                                ; other the moment the cable learned to want
                                ; any - a collision with nothing between the
                                ; cause and the symptom, which is exactly the
                                ; shape SPEC.md 18.7.3 records for DV_CLASS.
                                ; 24 bytes is a size, a location, a flag byte
                                ; and the 8.3 name + volume + folder of the
                                ; image to restore at boot

; --- entry verbs (SPEC.md 51.2) ----------------------------------------------
DRVV_ATTACH equ 0               ; probe + hook. out CF=1 = no hardware, and
                                ; the contract is that NOTHING was hooked
DRVV_DETACH equ 1               ; silence, unhook, restore. Cannot fail.
DRVV_READY  equ 3               ; "your services are published and the kernel
                                ; can take your calls now". Sent once, right
                                ; after drv_publish, and the ONLY point at
                                ; which a driver may do anything that comes
                                ; back through the API - a slot's fence tests
                                ; the publication slot, and attach runs before
                                ; it is armed (SPEC.md 51.2.2). Optional: a
                                ; driver with nothing to do answers CF = 0.
                                ; Every verb a driver does NOT implement it
                                ; answers CF = 1 (SPEC.md 51.2.2), so CF = 0
                                ; off any verb here is never a false yes
; --- the record drv_suspend fills, one per driver that answered ---------------
DQ_CLASS    equ 0               ; db: the DRVC_* this row is about
DQ_FLAGS    equ 1               ; db: bit 0 = it went
DQ_A        equ 2               ; dw: the CLASS's own three words - for
DQ_B        equ 4               ; dw: DRVC_SOUND, the DSP base port, then
DQ_C        equ 6               ; dw: (IRQ | DMA<<8), then the DSP version
DQ_SIZE     equ 8
DQ_MAXREC   equ 14              ; shipped caller buffer size (apps/os88api.inc)
; LIGHTPEN, PC1MOUSE, INPORT and USBMOUSE share one DRVC_POINT publication
; slot, so all but one of those rows are always unloaded and hbm_sweep writes
; no record for an unloaded row.
%if DRV_MAX - DRV_LP - DRV_IP > DQ_MAXREC
%error "too many concurrently loaded rows for the DQ_MAXREC handoff buffer"
%endif

DRVV_HWINFO equ 4               ; "WHERE IS YOUR HARDWARE?" (SPEC.md 51.11).
                                ; No inputs. out CF=0 with AX/BX/CX the
                                ; CLASS's own three words - for DRVC_SOUND,
                                ; AX = the DSP base port, BL = its IRQ,
                                ; BH = its DMA channel, CX = the DSP version
                                ; - or CF=1 for a driver with nothing to say.
                                ; Optional, and asked ONLY by drv_suspend, on
                                ; the way past: a driver that is about to be
                                ; unloaded is the last thing that knows.
DRVV_SLEEP  equ 5               ; ...and the two a hibernate and a DOS handoff
DRVV_WAKE   equ 6               ; send a driver whose header says
DRV_H_WAKES equ DRV_H_FSV + 1   ; OS88_DRV_WAKES - bit 7 of this byte, +10's
                                ; bit 15 (SPEC.md 51.2.5). HIBER.DRV is their
                                ; one sender: equs, so no resident byte
DRVV_TIER   equ 2               ; in AH = SND_RT_*: how much of itself the
                                ; user wants (SPEC.md 34.8). out CF=0 and
                                ; SI = its service table, RE-COPIED because
                                ; the tier changes what it publishes; CF=1
                                ; and AL = a DRVE_* saying why not, with
                                ; nothing moved. Optional - sent only when a
                                ; setting asks for it

; --- the service table an attached driver returns in SI ----------------------
; Offsets into the DRIVER'S segment. This is the whole of what a driver
; publishes; the kernel takes a copy at attach so every later dispatch is a
; near read plus one far call.
DSV_CAPS    equ 0               ; dw: capability bits it ADDS (SND_CAP_*)
                                ; ...OR, on a DRVC_FILE driver, FSCAP_* below:
                                ; one word, read per class, and the two
                                ; classes can never both own it
DSV_FM      equ 2               ; dw: near proc behind slot 0x00C5, 0 = none
DSV_STREAM  equ 4               ; dw: near proc behind slot 0x00CC, 0 = none
DSV_TICK    equ 6               ; dw: near proc called from snd_tick, 0 = none
DSV_RELINST equ 8               ; dw: near proc, release one instance's grants
DSV_NAME    equ 10              ; dw: -> a NUL sink name, in ITS segment
DSV_TONE    equ 12              ; dw: near proc, the tone tier's sink while
                                ; this driver is loaded (0 = leave it on the
                                ; speaker). An OPL2 publishes it, a Sound
                                ; Blaster does not.
DSV_TIERS   equ 14              ; dw: bitmap of 1 << SND_RT_* saying which
                                ; tiers this driver COULD provide. Every cell
                                ; above says what the driver IS; this one says
                                ; what it could BE, so DRVV_TIER never touches
                                ; it - only attach and detach do. 0 = the
                                ; driver did not answer the question, and the
                                ; Control Panel then assumes it can (SPEC.md
                                ; 34.8/31.7)
DSV_BLK     equ 16              ; dw: DRVC_DISK only - the block transport
                                ; behind a driver-backed volume (SPEC.md
                                ; 51.8). in AL = 0 read / 1 write, AH = the
                                ; driver's own volume handle, SI = the
                                ; VOLUME-RELATIVE LBA, CX = sectors,
                                ; DX:BX = the buffer. DX and not ES, because
                                ; the buffer is in LOW_SEG, the FAT window or
                                ; a heap claim and never in KERNEL_SEG - so
                                ; ES cannot carry its usual meaning here and
                                ; pretending otherwise is how a driver reads
                                ; its own image as a sector buffer.
                                ; out CF=0 done; CF=1 and AL = the int 13h
                                ; status byte convention: 03h = write
                                ; protected, anything else = a hard error
DSV_CPNAME  equ 18              ; dw: -> a NUL Control Panel page name in ITS
                                ; segment, 0 = this driver has no page. The
                                ; kernel STAGES it (SPEC.md 31.9), because
                                ; cp_list draws it with font_str and font_str
                                ; reads through DS
DSV_CPPAINT equ 20              ; dw: near proc, that page's paint - in
                                ; DI = pane left, DX = pane top, lock held
DSV_CPCLICK equ 22              ; dw: near proc, that page's click - in
                                ; DI/DX as above, CX/BX = pane-relative x/y
DSV_CPCLOSE equ 24              ; dw: near proc, "the Control Panel has been
                                ; closed" - no arguments, no answer, and the
                                ; gfx lock is HELD (app_close_win's contract),
                                ; so a driver may draw and may destroy its own
                                ; windows here. 0 = do not tell me.
                                ;
                                ; For page-only state that is worth holding
                                ; while the panel is up and not after it:
                                ; HDD.DRV frees the 11KB disk-tool image here
                                ; (SPEC.md 52.11.7). It is NOT a detach and
                                ; must not be treated as one - the driver is
                                ; still loaded, its volumes are still mounted,
                                ; and the panel may be opened again in a
                                ; second
DSV_FS      equ 26              ; dw: DRVC_FILE only - the FSV_* verb table,
                                ; an offset IN THE DRIVER'S OWN SEGMENT
                                ; (SPEC.md 62.9.1). A pointer and not thirteen
                                ; more cells here: thirteen would cost
                                ; 13 x 2 x DRVC_MAX bytes of .bss on every
                                ; machine including the ones with no driver at
                                ; all, and this costs 2 x DRVC_MAX = 10
DSV_CPKEY   equ 28              ; dw: that page's KEY (SPEC.md 31.9.2), 0 =
                                ; this page does not take any
DSV_CPUP    equ 30              ; dw: near proc, that page's RELEASE - the
                                ; same DI/DX/CX/BX as DSV_CPCLICK, and 0 for a
                                ; driver that never asked (SPEC.md 13.8.4)
DSV_CPDRAG  equ 32              ; dw: ...and the tracking edge, arriving while
                                ; the press is still down, same arguments
DSV_PKGCALL equ 34              ; dw: THE FENCE for OSAPI_DRV_CALL. A driver
                                ; that publishes this near proc can be reached
                                ; by a PACKAGE; one that leaves it 0 cannot.
                                ; Not optional and not a formality: without it
                                ; a package could name DRVC_DISK and arrive at
                                ; DSV_BLK, which is a raw sector write to the
                                ; hard disk from any .O88 on the floppy
DSV_GEOM    equ DSV_BLK         ; == DSV_BLK: the transport facts are that
                                ; verb's SUB-FUNCTION 2 (AL = 2), not a cell of
                                ; their own - one volume's TRANSPORT
                                ; FACTS (SPEC.md 51.8, 87.5): in AH = the
                                ; driver's handle; out CF = 0 and DL = the
                                ; int 13h drive, CX:BX = the partition's first
                                ; LBA, SI = sectors per track, DI = heads; or
                                ; CF = 1 for a volume the ROM does not reach.
                                ; For the resume stub, which runs after every
                                ; driver has been detached and speaks CHS
DSV_SIZE    equ 36              ; ...and it must stay EVEN: drv_publish copies
                                ; the table DSV_SIZE/2 WORDS at a time
%if DSV_SIZE > 0x3F
  %error "driver: DRV_H_DSV's length is 6 bits - bits 7 and 6 are OS88_DRV_HIGHOK and OS88_DRV_HICLAIM"
%endif
DSV_FLOOR   equ 36              ; ...and THE FLOOR every driver DRV_VER 14
                                ; admits carries (drivers/os88drv.inc,
                                ; mirrored; OS88_DRV_END refuses a shorter
                                ; table - ABI-BREAK-LIST D4). It is why no
                                ; read of a class's table is length-tested:
                                ; drv_publish copies class 1's whole and every
                                ; other class is read IN PLACE (histsys-7,
                                ; kernel size pass 19). DSV_TAB0 (28, the
                                ; pre-length drivers' table) went with it
%if DSV_SIZE != DSV_FLOOR
  %error "driver: a DSV cell past the floor - drv_publish's copy and every in-place read below need DRV_H_DSV's length test back for it, or a DRV_VER bump raises DSV_FLOOR"
%endif
; ...and THE ONE CELL PAST IT, which is exactly that: DSV_CPTICK, a driver
; page's live tick (SPEC.md 31.9.4). NOT in DSV_SIZE - class 1's copy stays
; DSV_FLOOR long and the sound class's page (it has none) cannot tick - and
; read ONLY by CTRL.DRV's cp_dtick, after the header's +15 length says the
; table holds it. A driver built before it has a 36-byte table and is never
; asked. Mirrored in drivers/os88drv.inc
DSV_CPTICK  equ 36
DRV_CPW_BIT equ 0x40            ; OS88_DRV_CPWIDE: bit 6 of DRV_H_WAKES, +10's
                                ; bit 14 - "my page lays itself out from the
                                ; CX/BX it is painted with" (31.9.4, 135.3.1)

; --- the FSV_* verbs behind DSV_FS (SPEC.md 62.9.1) --------------------------
; A DRVC_FILE volume has NO SECTORS - dsk_xfer refuses one outright - so what
; the kernel asks instead is these, through drv_fs_call with the verb in BP.
; The staged SPEC.md 19.1 entry's first-cluster word at offset 18 is AN OPAQUE
; HANDLE THE DRIVER ASSIGNS: only dsk_chdir and the loader ever interpret it,
; and both were already redirect points.
;
; Mirrored in drivers/os88drv.inc, which is the DRIVER's copy of the same
; numbers - the two are a published ABI and a %error would be better than a
; mirror, except that a driver never includes a kernel header and the kernel
; never includes a driver one. Change both.
FSV_LIST    equ 0               ; append this folder's entries through
                                ; OSAPI_FS_ENT. The kernel SORTS and
                                ; synthesizes '..' itself (19.4/19.5)
FSV_CHDIR   equ 2               ; AX = a handle out of an entry, 0 = the root.
                                ; out CF=1 refuses; CF=0 and DX = THE PARENT'S
                                ; HANDLE, which is what pays for '..' - there
                                ; is no directory sector here to read one from
FSV_STAT    equ 4               ; SI = a NUL 8.3 name, in KERNEL_SEG. out
                                ; CF=0, AX = THE HANDLE, DX:CX = size, BL = a
                                ; FAT-style attribute byte (0x10 = directory,
                                ; so dskw_rbody's existing 0x18 test stands)
FSV_READ    equ 6               ; AX = a handle, DX:BX = buffer (DSV_BLK's
                                ; rule: ES is KERNEL_SEG on entry so it cannot
                                ; also be the buffer's segment, SPEC.md 51.8),
                                ; DI:CX = the 32-bit capacity.
                                ; out CF=0 and DX:AX = bytes read
FSV_WRITE   equ 8               ; SI = name, DX:BX = bytes
FSV_APPEND  equ 10              ; the chunked pair (SPEC.md 18.4.4)
; --- what a DRVC_FILE driver says about ITSELF, in DSV_CAPS (SPEC.md 62.9.2.2)
; ONE BIT, and it is about the COST of a read rather than about the medium.
; SPEC.md 62.9.2.1's pass is cache-only because the class contains a volume on
; the other end of a PARALLEL CABLE, where a header peek per package is real
; traffic. It also contains the RAM disk, where the same peek is a `rep movsw`
; between two heap claims - so the pass was refusing, on one member's grounds,
; a read the other can serve faster than the FAT path it is being denied.
;
; A driver sets it when its FSV_READAT is a MEMORY read: no wire, no seek, no
; motor. Nothing else in the kernel branches on it, and a driver that leaves
; it clear gets exactly the behaviour every DRVC_FILE driver had before it.
FSCAP_LOCAL equ 1               ; ...my reads cost what a memcpy costs
%if FSCAP_LOCAL != 1
  %error "assoc_sweep makes FSCAP_LOCAL its pass, 2, by one shift (kernel/assoc.inc)"
%endif
FSCAP_ICON  equ 2               ; ...and my VOLUME DRAWS ITS OWN desktop
                                ; picture (SPEC.md 26.4.2): desk_pic asks my
                                ; door's DRV_ICONV at the picture's origin
                                ; instead of drawing the hard-disk icon
FSCAP_SEL   equ 4               ; ...and my TRANSFER verbs take a pool
                                ; SELECTOR as their buffer's DX as it is - no
                                ; paragraph arithmetic on it, the offset
                                ; walking alone - so kern_mega hands me a
                                ; buffer above 1MB rather than bouncing it
                                ; 512 bytes a call (drv_fs_hi, SPEC.md
                                ; 62.9.2.4). Read by kern_mega alone
BLKCAP_SEL  equ 4               ; ...and a DRVC_DISK driver's, about its
                                ; DSV_BLK (SPEC.md 51.8.1): a buffer's DX is
                                ; loaded as it is, so kern_mega hands it a
                                ; SELECTOR above 1MB rather than bouncing it
                                ; through the landing, and an answer of 09h
                                ; (nothing moved) is bounced after all
                                ; (dsk_xfer's .drvhi, KERN-MEGA-PLAN 14.167).
                                ; Read by kern_mega alone. Mirrored in
                                ; drivers/os88drv.inc
DRV_ICONV   equ 0x41            ; that verb - clear of every door's own
                                ; verbs, and of WZV_PAINT (0x40). Mirrored in
                                ; drivers/os88drv.inc

FSV_READAT  equ 12              ; AX = a handle, DX:BX = buffer, CX = capacity,
                                ; DI:SI = the 32-bit offset. out DX:AX =
                                ; delivered, 0 = at or past the end
FSV_DELETE  equ 14              ; SI = name
FSV_RENAME  equ 16              ; SI = old, DI = new
FSV_MKDIR   equ 18              ; SI = name
FSV_RMDIR   equ 20              ; SI = name
FSV_DFREE   equ 22              ; -> DX:AX = free BYTES, BX = the granule
FSV_ENUM    equ 24              ; AX = a folder's handle, CX = the ordinal,
                                ; DX:BX = a 32-byte buffer -> one SPEC.md
                                ; 19.1 staged entry (SPEC.md 62.9.7). NOT
                                ; FSV_LIST: that appends into the kernel's
                                ; one global listing, and a folder COPY walks
                                ; a folder that is not the one on screen
FSV_COPY    equ 26              ; AX = source folder, DX = destination folder,
                                ; SI = the name (both ends), in KERNEL_SEG.
                                ; out CF=0; CF=1 and AX = FERR_*
                                ;
                                ; BOTH ENDS ON ONE VOLUME, so the bytes never
                                ; cross the transport (SPEC.md 62.9.8). A
                                ; driver that does not publish it is refused
                                ; by drv_fs_call like any other absent verb,
                                ; and fcp_xfer streams as before - which is
                                ; what makes this an optimisation rather than
                                ; a contract every DRVC_FILE driver owes
FSV_RMTREE  equ 28              ; SI = a folder's name, in the CURRENT folder:
                                ; remove it AND EVERYTHING IN IT (SPEC.md
                                ; 62.10.7). out CF=0; CF=1 and AX = FERR_*
                                ;
                                ; The far side recurses with its own file
                                ; calls, for FSV_COPY's reason in the other
                                ; direction: a kernel-side walk is one
                                ; FSV_ENUM plus one FSV_DELETE per file and an
                                ; FSV_CHDIR per level, each a full command
                                ; frame, where this is one frame and one
                                ; status. A driver that does not publish it is
                                ; refused by drv_fs_call with AX = 0 and
                                ; dskw_rtbody falls back to the empty-only
                                ; FSV_RMDIR - which is what a redirected
                                ; volume did before this existed
FSV_SIZE    equ 30
FSV_FLOOR   equ 30              ; ...and the FLOOR, DSV_FLOOR's rule: every
                                ; file driver's table reaches FSV_SIZE, so
                                ; drv_fs_has reads a verb's cell with no test
                                ; against DRV_H_FSV (N1 and D4, kernel size
                                ; pass 19). FSV_TAB0 (28) went with the test
%if FSV_SIZE != FSV_FLOOR
  %error "driver: an FSV verb past the floor - drv_fs_has needs DRV_H_FSV's length test back for it, or a DRV_VER bump raises FSV_FLOOR"
%endif

; --- SYSTEM.CFG: a KEYED record file (SPEC.md 51.5) --------------------------
; It is the whole Control Panel's file, not just the driver list: every
; setting the panel offers is here, so a machine boots in the state it was
; left in.
;
; **Nothing in it is positional.** It was a fixed 32-byte struct, which is
; the cheapest thing that works and the wrong thing to have: adding a setting
; is fine, but REMOVING one leaves a hole every later version has to keep
; reserving, and any rearrangement silently reinterprets an old file's bytes
; as the wrong settings. So every value now travels with a KEY that says what
; it is, and the file is a list of records rather than a layout:
;
;     0..7    the signature, byte for byte (drv_cfgsig)
;     8       word: the CONTAINER generation - the shape BELOW, not the
;             settings above it
;     10..    records: key(word) ver(byte) len(byte) data[len]
;             ...terminated by a key of 0
;
; Three properties follow, and they are the point:
;
;   1. **A key this kernel does not know is skipped**, by its own len, and is
;      NOT carried over - drv_cfg_ser writes what the table holds and nothing
;      else, so a setting written by a newer kernel survives being read by an
;      older one exactly until that older one saves. That is the intended
;      behaviour and not a bug: the alternative is preserving bytes whose
;      meaning we cannot check.
;   2. **A key whose MEANING changed carries a new ver**, so an old record
;      does not match and the DEFAULT stands. This is the case a plain struct
;      cannot express at all - same name, different encoding, and no way to
;      tell the two apart.
;   3. **Anything absent falls back to the default**, because drv_cfg_load
;      packs the LIVE state into the struct before deserializing over it -
;      and at boot the live state is exactly the defaults.
;
; The keys are two ASCII characters each so a hex dump of the file reads as
; the list of settings it is.
CFG_SIGN    equ 8               ; the signature, and where the generation sits
CFG_GEN     equ 8               ; word: the container generation
CFG_REC0    equ 10              ; ...and where the first record begins
CFG_GEN_V   equ 3               ; what this kernel writes, and the only one it
                                ; reads: generation 2 was the positional
                                ; struct, and a struct read as records is
                                ; nonsense, so it falls back to the defaults
CFR_KEY     equ 0               ; one record
CFR_VER     equ 2
CFR_LEN     equ 3
CFR_DAT     equ 4
DRV_JBLOB_SZ equ 20             ; ...and the GAME PORT's (SPEC.md 137.5): a
                                ; third opaque blob, its own key ('JS') and
                                ; its own bytes for DRV_RBLOB_SZ's reason.
                                ; drivers/joy/joypkg.inc's JOYB_SZ, and
                                ; tests/unit/t_mirror.py holds the two equal
DRV_PBLOB_SZ equ 1              ; ...and the PORT PIN, the sound row's and the
                                ; Ethernet row's (SPEC.md 51.9.2): one byte,
                                ; (port - 200h) / 2, 0 = find it yourself and
                                ; FFh = do not look. Two more blobs of one byte
                                ; each rather than a field in somebody else's,
                                ; for DRV_RBLOB_SZ's reason
DRV_SLVL_SZ equ 20              ; ...and the MIXER's levels (SPEC.md 34.15.2):
                                ; left, right for channels 0..MIX_NCHAN-1,
                                ; bit 7 of the left byte set once saved. Its
                                ; own key ('SL') but the SOUND ROW's blob,
                                ; after the pin. drivers/sound/mixer.inc's
                                ; MIX_LVL_SZ, held equal by t_mirror
CFR_HDR     equ 4

; The settings themselves, staged in a struct that is KERNEL-PRIVATE: only
; the FILE has to be self-describing, and a positional struct in RAM costs
; nothing and is never written to disk in this shape.
CFG_WANT    equ 0               ; word: bit n = drv_tab row n is wanted
CFG_RT      equ 2               ; db: [snd_route]  (SPEC.md 34.8)
CFG_H12     equ 3               ; db: [clk_h12]    (SPEC.md 31.5)
CFG_SEC     equ 4               ; db: [clk_secs]
CFG_SCH     equ 5               ; db: the scheduler mode (SPEC.md 8.2)
CFG_VID     equ 6               ; db: the display adapter (SPEC.md 39.11.3) -
                                ; a VID_* kind, not a bitmap. Applied by
                                ; drv_boot and NOT by drv_cfg_unpack, because
                                ; it is not a store: it sets a video mode, and
                                ; it is
                                ; refused outright when the machine no longer
                                ; has that card - which is what stops a disk
                                ; carried from a machine with a Hercules in it
                                ; booting this one to a dead monitor
CFG_VDM     equ 7               ; db: [vid_dmode], Single or Extend (39.19)
CFG_VGC     equ CFG_VDM         ; ...and its BIT 7, CFG_VGCB, is FORCE COLOR
CFG_VGCB    equ 0x80            ; (SPEC.md 39.28): a VGA BIOS's POST verdict of
                                ; "monochrome display" overridden. Not a plain
                                ; store and not in _map: drv_boot_x reads it
                                ; once at boot and the panel edits it here. It
                                ; was a byte and a key of its own, 'VC', until
                                ; kernel size pass 19 (ABI-BREAK-LIST F1): the
                                ; mode byte is 0 or 1, the boot's read masks
                                ; the bit off it, and an older file's 'VM'
                                ; carries the bit clear - so its ver stands,
                                ; and what a flag day costs is a Force Color
                                ; set ONCE more
CFG_VDL     equ 8               ; db: [vid_dlay], where display 1 sits. Both
CFG_VEL     equ 1 * DRV_VX      ; ...AND THE PACKED DISPLAY'S MODE CLASS RIDES
                                ; THE 'VM' RECORD (SPEC.md 120.2.3): ONE byte
                                ; after the arrangement (vxabi.inc's VXC_*, 0
                                ; = Auto) on a build with the external
                                ; renderer, none without. 'VM' is ver 3 for
                                ; it, as it went to 2 when the arrangement
                                ; joined (39.11.3): an old record stops
                                ; matching and the defaults stand ONCE. A key
                                ; of its own was written first and refused by
                                ; the blob, which had two bytes left; then four
                                ; bytes here, refused by the same blob - the
                                ; file buffer ovc_buf is blob bytes, and ONE
                                ; was what it had (docs/plans/VESA-PLAN.md)
CFG_VE      equ 9               ; db (none without VID_EXT): CFG_VGC's shape -
                                ; no kernel byte holds it, the Display page
                                ; edits it here, vx_boot_x hands it to the
                                ; driver at attach
                                ; range-checked before they are stored, on
                                ; CFG_SCH's terms: a byte from a future
                                ; version leaves the default alone rather
                                ; than selecting nonsense
CFG_THM     equ 9 + CFG_VEL               ; db: [thm_kind], the theme (SPEC.md 76). A
                                ; plain store like CFG_RT, but the unpack
                                ; re-resolves the two chrome pens from it
CFG_ANIM    equ 10 + CFG_VEL              ; db: [wm_animon], SPEC.md 11.99's zoom
                                ; (SPEC.md 76.11). Carried in EVERY build,
                                ; including one with no animation in it, so a
                                ; kernel swap does not silently turn it back on
CFG_SSM     equ 11 + CFG_VEL              ; db: [ss_modes], which screen-saver modes the
                                ; picker may choose from (SPEC.md 79.4)
CFG_SSS     equ 12 + CFG_VEL              ; db: [ss_secs], seconds one of them runs
CFG_SSN     equ 13 + CFG_VEL              ; db: [ss_mins], minutes of idle before any of
                                ; it starts, 0 = never. ALL THREE ARE CARRIED
                                ; IN EVERY BUILD, CFG_ANIM's rule one setting
                                ; over: kern_small has no SAVER.DRV and still
                                ; honours the period, and a floppy carried
                                ; between the two kernels must not come back
                                ; with the modes silently re-ticked
%ifdef DOCK_OPT
CFG_DOCK    equ 14 + CFG_VEL              ; db: [dock_cfg], where the dock stands and
                                ; whether it hides (SPEC.md 30.5). A plain
                                ; store, and the unpack re-derives the
                                ; geometry from it, because that is not one
CFG_DBLOB   equ 15 + CFG_VEL              ; DRV_BLOB_SZ bytes: A DRIVER'S OWN SETTINGS,
%else
CFG_DBLOB   equ 14 + CFG_VEL              ; DRV_BLOB_SZ bytes: A DRIVER'S OWN SETTINGS,
%endif
                                ; and the kernel does not know what is in
                                ; them (SPEC.md 51.9). It knows the NAME and
                                ; the LENGTH, carries them to disk and back,
                                ; and hands them over when a driver asks -
                                ; which is why they round-trip untouched on
                                ; a machine whose driver never loads, rather
                                ; than being dropped like a key this kernel
                                ; does not know (rule 1 above)
%ifdef KERN_BIG
CFG_RBLOB   equ CFG_DBLOB + DRV_BLOB_SZ     ; DRV_RBLOB_SZ bytes: the SECOND
                                ; opaque blob, the RAM disk's (SPEC.md 51.9.1).
                                ; Everything said about CFG_DBLOB applies to it
                                ; word for word - the kernel knows its name and
                                ; its length and nothing about its contents,
                                ; and it round-trips untouched on a machine
                                ; whose driver never loads
CFG_FDD     equ CFG_RBLOB + DRV_RBLOB_SZ    ; db: the Floppy page's four
                                ; drives, two bits each, unit n at bits
                                ; 2n..2n+1: 0 Auto, 1 None, 2 5.25", 3 3.5"
                                ; (SPEC.md 31.14). NOT a plain store and not in
                                ; _map: nothing resident reads it. It lives in
                                ; this struct and nowhere else, like a blob -
                                ; the overlay applies it once at boot and the
                                ; panel's module edits it here
CFG_FDR     equ CFG_FDD + 1     ; db: ...and the READ bound, 0 Auto, 1 Track,
                                ; 2 reserved: read as Auto (SPEC.md 31.14)
CFG_ANS     equ CFG_FDR + 1     ; word: the rows the USER has answered, in
                                ; CFG_WANT's bit order (SPEC.md 51.5.4). A
                                ; row with its bit clear takes the machine's
                                ; default every boot, so a panel closed on a
                                ; machine with no card or disk never saves
                                ; that row as "off" for the next machine
                                ; (the two port pins were here: they are
                                ; the struct's TAIL now, CFG_EPIN below)
CFG_THMP    equ CFG_ANS + 2     ; db: Color's preset, 0..7 (SPEC.md
                                ; 76.14.14). CFG_FDD's shape - not a plain store
                                ; and not in _map: NO KERNEL BYTE HOLDS IT.
                                ; The boot reader installs its row into the
                                ; Color row once and THMPAL.DRV edits it here
CFG_THMS    equ CFG_THMP + 1    ; db: Color's title style, [thm_cstrp] - in
                                ; _map (76.14.13)
CFG_THMC    equ CFG_THMS + 1    ; 5 bytes: the Color row's colours a preset
                                ; varies - active title, desktop, inactive
                                ; pair, menu XOR mask (SPEC.md 76.14.14). In
                                ; _map byte by byte ONTO THE ROW, so the boot
                                ; restores a preset with the loop that restores
                                ; everything else and no table of presets
CFG_KL      equ CFG_THMC + 5    ; staged keyboard ID, not a live-state copy
%ifdef DRV_JOY
CFG_JBLOB   equ CFG_KL + 1      ; DRV_JBLOB_SZ bytes: JOYSTICK.DRV's blob -
                                ; its type, flags, dead zone and calibration
                                ; (SPEC.md 137.5). CFG_RBLOB's shape word for
                                ; word: known, carried, never read here
CFG_JEND    equ CFG_JBLOB + DRV_JBLOB_SZ
%else
CFG_JEND    equ CFG_KL + 1      ; kern_emu has no game port blob (137.1)
%endif
%ifdef OS88_ZIP
CFG_ZPIN    equ CFG_JEND        ; DRV_PBLOB_SZ: the Zip drive row's blob -
                                ; WHICH PRINTER PORT (SPEC.md 138.5): the
                                ; 51.9.2 pin, (port - 200h) / 2, so 378h, 278h
                                ; and 3BCh are each a value and 0 is Auto. Read
                                ; by ZIP.DRV at attach, written by its page
CFG_PC1     equ CFG_ZPIN + DRV_PBLOB_SZ
%else
CFG_PC1     equ CFG_JEND
%endif
                                ; ...and CFG_PC1: 0 BIOS default, 50/60 Hz
                                ; (SPEC.md 31.10.5)
CFG_WP      equ CFG_PC1 + 1     ; db: the wallpaper, 0 none / 1 shown (SPEC.md
                                ; 136.4) - 'TP''s shape: NOT in _map, no kernel
                                ; byte holds it. The boot reads it once and
                                ; CPG_WALL edits it here. After the stick's
                                ; blob, the Zip pin and the PC1 refresh byte
                                ; (main's keys keep their place, the
                                ; wallpaper's follows them)
CFG_CGAINK  equ CFG_WP + 1      ; saved mode-6 RGBI, independent of the adapter
CFG_EPIN    equ CFG_CGAINK + 1  ; DRV_PBLOB_SZ: the Ethernet row's blob -
                                ; where its card is (SPEC.md 51.9.2)
CFG_SPIN    equ CFG_EPIN + DRV_PBLOB_SZ     ; ...and the sound row's - where
                                ; its MPU-401 is. Both edited by the Drivers
                                ; page's Ports view, read by the drivers AT
                                ; ATTACH, before they probe
CFG_SLVL    equ CFG_SPIN + DRV_PBLOB_SZ     ; DRV_SLVL_SZ: the mixer's levels
                                ; (SPEC.md 34.15.2), key 'SL'. The sound
                                ; row's blob is its pin AND these, so a driver
                                ; reads its pin with CX = 1 as before and its
                                ; levels at blob offset 1. LAST in the struct:
                                ; a key's OFFSET must sit under 128 (the cbw
                                ; in %1_deser), and only this one's bytes run
                                ; past it, which no table ever names
CFG_NB      equ CFG_SLVL + DRV_SLVL_SZ  ; (SPEC.md 31.16, 9.16.4, 137.5,
                                ; 138.1, 31.10.5, 136.4, 34.15.2)
%if DRV_PBLOB_SZ != 1 || CFG_SPIN != CFG_EPIN + 1
  %error "driver: ctrl.inc's cp_ppin finds the sound row's pin ONE byte above the Ethernet row's"
%endif
%define CFG_LASTKEY CFG_SLVL
%else
CFG_THMP    equ CFG_DBLOB + DRV_BLOB_SZ     ; db: Color's preset - same field,
                                ; appended last on this struct too, and only
                                ; CARRIED here: kern_small has no Color
                                ; (SPEC.md 76.13, 76.14.14)
CFG_THMS    equ CFG_THMP + 1    ; Color title stripes, appended without moving TP
CFG_THMC    equ CFG_THMS + 1    ; ...and its five colours, carried the same way
CFG_NB      equ CFG_THMC + 5    ; no RAM disk here, so no second
%define CFG_LASTKEY CFG_THMC
%endif                          ; blob and 24 fewer bytes of settings struct
                                ; carried on the machine that has least of it
                                ; (SPEC.md 62.9.15)

; key, ver, len, offset into the struct. ONE table drives the reader and the
; writer both, so a new setting is five bytes here and nothing else - and the
; reader can never disagree with the writer about what a key means.
;
; TO CHANGE WHAT A KEY MEANS, BUMP ITS ver. That is the whole compatibility
; story: old records stop matching and the default stands, which is the
; documented outcome rather than a misread value.
;
; **IT IS A MACRO AND IT IS NOT RESIDENT** (SPEC.md 51.5.3). Every byte of it
; is read by the parser and by nothing else, and since the parser lives in the
; boot overlay and in CTRL.DRV there are two images to put it in and no reason
; to keep a third copy in .text. Emitted with a prefix so the two do not
; collide, read `cs:` in both, and edited ONCE here - which is the property
; the paragraph above claims for it and the one thing a hand-copied second
; table would destroy.
%macro CFG_MAP 1
; The plain scalar settings, as (struct offset, kernel byte) pairs: one loop
; packs and another unpacks, so a new setting is three bytes of table rather than
; two more hand-written copies that can drift apart. The scheduler and the
; adapter is NOT here - it is not a plain store (SPEC.md 8.2/39.11.3).
;
; The ADDRESSES are the kernel's and stay the kernel's: both images run with
; DS = KERNEL_SEG (SPEC.md 2.5/2.8), so `mov di, [cs:si+1]` then `mov [di], al`
; is the same pair of stores it always was. Only the TABLE moved.
%1 %+ _map:
%ifdef KERN_BIG
    db CFG_CGAINK
    dw vid_cgaink
%endif
    db CFG_RT
    dw snd_route
    db CFG_H12
    dw clk_h12
    db CFG_SEC
    dw clk_secs
    db CFG_THM
    dw thm_kind
    db CFG_ANIM
    dw wm_animon
    db CFG_SSM
    dw ss_modes
    db CFG_SSS
    dw ss_secs
    db CFG_SSN
    dw ss_mins
%ifdef KERN_BIG
    db CFG_THMS                 ; Color's title style - stripes, 95, Windows
    dw thm_cstrp                ; (76.14.13) - and then its PRESET, byte by
    db CFG_THMC                 ; byte onto the Color row: the five colours
    dw THM_CROW + 3             ; that differ between presets. The pack loop
    db CFG_THMC + 1             ; reads them back, so THMPAL.DRV writes the
    dw THM_CROW + 5             ; ROW and the file follows; the preset's
    db CFG_THMC + 2             ; NUMBER ('TP' byte 0) is not mapped - no
    dw THM_CROW + 7             ; kernel byte holds it (76.14.14)
    db CFG_THMC + 3
    dw THM_CROW + 8
    db CFG_THMC + 4
    dw THM_CROW + 9
%endif
%ifdef DOCK_OPT
    db CFG_DOCK
    dw dock_cfg
%endif
DRV_CFG_MAPN equ ($ - %1 %+ _map) / 3

%endmacro

%macro CFG_DATA 1
%1 %+ _keys:
    dw 'DW'                     ; Driver Wanted, the row bitmap
    db 1, 2, CFG_WANT
    dw 'SR'                     ; Sound Route
    db 1, 1, CFG_RT
    dw 'CH'                     ; Clock Hours, 12/24
    db 1, 1, CFG_H12
    dw 'CS'                     ; Clock Seconds
    db 1, 1, CFG_SEC
    dw 'SM'                     ; Scheduler Mode
    db 1, 1, CFG_SCH
    dw 'VM'                     ; Video Mode - which adapter, then SPEC.md
%ifdef VID_EXT
    db 3, 4, CFG_VID            ; 39.19's two arrangement bytes, then the
                                ; packed display's mode class (SPEC.md
                                ; 120.2.3, CFG_VE) - ver 3 for the widening,
                                ; the ver-2 story below used once more
%else
    db 2, 3, CFG_VID            ; 39.19's two arrangement bytes. ver 2 because
%endif
                                ; it WAS one byte: an old record's VM stops
                                ; matching and the defaults stand, which is
                                ; this table's whole compatibility story used
                                ; as written - and every other key in the file
                                ; still loads, keys being matched by name one
                                ; at a time
    dw 'TH'                     ; THeme - Bright or Dark, SPEC.md 11.99's zoom
    db 3, 5, CFG_THM            ; (SPEC.md 76.11), and the screen saver's three
                                ; (SPEC.md 79.4). ver 3 because it WAS two
                                ; bytes and ONE before that: an old record's TH
                                ; stops matching and the defaults stand, which
                                ; is this table's whole compatibility story
                                ; used as written - and every other key still
                                ; loads, keys being matched by name one at a
                                ; time. What an upgrade costs is the theme and
                                ; the zoom going back to their defaults ONCE,
                                ; which is the price of not spending a key
                                ; entry and a record header (nine bytes of a
                                ; rung with 49 in it) on a setting that is
                                ; reached from the Theme page and belongs to
                                ; the same question: what the machine spends
                                ; on looking like itself.
                                ; apps/browser/brcolor_body.inc parses this
                                ; record too: a ver bump changes it there
%ifdef DOCK_OPT
    dw 'DK'                     ; DocK - its edge and Auto-hide (SPEC.md 30.5).
    db 1, 1, CFG_DOCK           ; A key of its own rather than a byte on 'TH':
                                ; growing that record would bump its ver and
                                ; put everybody's theme back to Bright once.
                                ; kern_big's alone, like the feature
%endif
    dw 'HD'                     ; Hard Disk - the DRIVER's own blob (51.9)
    db 1, DRV_BLOB_SZ, CFG_DBLOB
%ifdef KERN_BIG
    dw 'RD'                     ; Ram Disk - the second one (51.9.1)
    db 1, DRV_RBLOB_SZ, CFG_RBLOB
    dw 'FD'                     ; Floppy Drives - the Floppy page (31.14): ONE
    db 1, 2, CFG_FDD            ; record for both of its bytes, so the page
                                ; costs one key entry and one record header
    dw 'DA'                     ; Drivers Answered (SPEC.md 51.5.4). A key of
    db 1, 2, CFG_ANS            ; its own and NOT a ver bump on 'DW': a new
                                ; 'DW' ver would drop every old file's ticks
                                ; to the defaults, and an old file must keep
                                ; the rows it turned ON
    dw 'SP'                     ; Sound Port and Ethernet Port - the two port
    db 1, DRV_PBLOB_SZ, CFG_SPIN    ; pins (51.9.2), a key each because a blob
    dw 'EP'                     ; belongs to a ROW (51.9.1)
    db 1, DRV_PBLOB_SZ, CFG_EPIN
    dw 'TP'                     ; Theme Preset - which of Color's eight, its
    db 1, 7, CFG_THMP           ; stripes and the five colours it puts in the
                                ; Color row (SPEC.md 76.14.14): ONE record, so
                                ; the three cost one header. Its OWN key rather
                                ; than bytes on 'TH': growing THAT record
                                ; bumps its version and resets the theme and
                                ; the screen saver's three settings once, for
                                ; a feature that touches neither (76.11's own
                                ; 'DK' precedent, word for word)
    dw 'KL'                     ; Keyboard Layout: explicit map or BIOS default
    db 1, 1, CFG_KL
%ifdef DRV_JOY
    dw 'JS'                     ; JoyStick - JOYSTICK.DRV's blob (SPEC.md
    db 1, DRV_JBLOB_SZ, CFG_JBLOB   ; 137.5), a key of its own (51.9.1).
%endif
%ifdef OS88_ZIP
    dw 'ZP'                     ; Zip Port - the Zip drive's port pin (SPEC.md
    db 1, DRV_PBLOB_SZ, CFG_ZPIN    ; 138.5), 'SP'/'EP''s shape (51.9.2).
%endif
    dw 'P1'                     ; PC1 refresh override, carried on other PCs
    db 1, 1, CFG_PC1            ; (SPEC.md 31.10.5) - but not by kern_emu out
                                ; of a big kernel's file: it ends inside 'JS'
    dw 'WP'                     ; WallPaper shown (SPEC.md 136.4): its own key,
    db 1, 1, CFG_WP             ; 'TP''s and 'DK''s reason - no record grows
    dw 'CI'                     ; mode-6 desktop ink (39.6)
    db 1, 1, CFG_CGAINK
    dw 'SL'                     ; Sound Levels - the mixer's (34.15.2), the
    db 1, DRV_SLVL_SZ, CFG_SLVL ; tail of the sound row's blob. Its own key,
                                ; so an older file keeps its 'SP' pin. LAST,
                                ; as every new key is: _ser writes in this
                                ; order, and a kernel from before it reads
                                ; its own CFG_FBUF (208) - a record put above
                                ; 'JS' pushed JS..CI past that and an older
                                ; boot lost all five
%ifdef OS88_ZIP
 %ifdef DRV_JOY
CFG_NKEY    equ 22              ; Neither 'JS' nor 'ZP' is kern_emu's, which
 %else                          ; DROPS an unknown key (51.5 rule 1): a big
CFG_NKEY    equ 21              ; disk's stick settings and Zip pin do not
 %endif                         ; survive a save there
%elifdef DRV_JOY
CFG_NKEY    equ 21
%else
CFG_NKEY    equ 20              ; ...and 'DK' (DOCK_OPT is kern_big's); 'VC'
                                ; went into 'VM' (CFG_VGCB)
%endif
%else
    dw 'TP'                     ; same key, same reason, on kern_small too -
    db 1, 7, CFG_THMP           ; an arm no build assembles: CFG_DATA is
                                ; expanded only under OS88_DRIVERS (ovc, cpc),
                                ; and kern_small reads no SYSTEM.CFG (51.0)
CFG_NKEY    equ 9               ; no 'RD' key: kern_small has no RAM disk, and
%endif                          ; an unknown key is DROPPED rather than carried
                                ; (SPEC.md 51.5 rule 1), which is the honest
                                ; answer for a build with nothing to give it to
CFG_KESZ    equ 5               ; bytes per table entry

; The file buffer, DERIVED rather than guessed: drv_cfg_ser emits the header,
; one CFR_HDR-byte header per key, that key's bytes, and a 2-byte terminator -
; and the keys TILE THE STRUCT EXACTLY (every byte of drv_cfg belongs to one
; key and no key overlaps another), so the bytes come to CFG_NB. 81 today, and
; it follows a new key automatically. It used to be a round number chosen by
; hand with slack under it, and slack in the one buffer that is sized by an
; expression anyone can evaluate is just .bss nothing can use - which, with
; KERN_CODE_MAX as tight as it now is, is memory somebody else needs.
CFG_FBUF    equ CFG_REC0 + CFG_NKEY * CFR_HDR + CFG_NB + 2
%ifdef KERN_BIG
CFG_SC_MIN  equ CFG_FBUF - (CFR_HDR + 1) - (CFR_HDR + DRV_SLVL_SZ) ; the smallest old trailer cleared the pre-CI head
%else                           ; (...and the pre-'SL' one, SPEC.md 34.15.2)
CFG_SC_MIN  equ CFG_FBUF - (CFR_HDR + 1) ; the smallest old trailer cleared the pre-CI head
%endif
; BOOT2_RES WAS HERE: the heap's floor while stage 2 lives, the blob's sectors
; plus, past them, SYSTEM.CFG's file buffer ovc_buf rounded up to a sector
; (kernel size pass 14). BOOT3-PLAN wave 2 took the buffer's readers into
; `.boot3` and the buffer with them, into `.boot3b` UNDER the blob, which the
; derived lift (kernel.asm's BLOB_LIFT) holds clear - so the floor is the blob
; alone, BOOT2_PAD, on every kernel, and mem_init_x's one `add` says so
; (memory.inc, where the floor's 512-byte rule now lives).

; --- whose blob is whose (SPEC.md 51.9.1) ------------------------------------
; row index, size, offset into the struct. The ROW and not the class, for the
; reason DRV_RBLOB_SZ's comment gives: two rows share DRVC_FILE, so a class
; would name two drivers and hand each the other's settings. A driver with no
; row here is refused by osapi_drv_cfg exactly as an unpublished one is -
; which is what every driver but these two got before there was a second blob.
; **KEYED ON THE ROW, so it moves when the rows do** (SPEC.md 51.9.1). The
; hard disk did not move; the RAM disk went from row 2 to row 3 when the
; Ethernet card was brought forward. The BLOB's own bytes and its CFG_ offset
; are untouched - it is a driver's private 34 or 24 bytes and the kernel knows
; nothing about them - so this is a key change and not a format one.
; --- the driver word's bits, and the file's own head (SPEC.md 51.5) ---------
; drv_want_set says why the bitmap is not the row order. Both of these are the
; parser's alone, so both ride the images with the tables above; the two NAMES
; below do not, and cannot - dskw_read, dskw_stat and dskw_write_sys all read
; a filename through DS, so a name in an image would be a filename read out of
; the kernel at the image's offset.
%1 %+ _bit:
%ifdef KERN_EMU
    db 0, 1, 4, 2, 3, 5, 6, 7, 8, 10 ; sound, hdd, ether, ramdisk, net,
                                ; vmmouse, usbmouse, ems, cd-rom, http
%ifdef VID_EXT
    db 9                        ; ...and VESA.DRV: BIT 9 ON BOTH BUILDS (8 is
%endif                          ; the CD-ROM's, SPEC.md 119.1, 10 HTTPFS.DRV's)
%elifdef KERN_BIG
    db 0, 1, 4, 2, 3, 6, 7, 8, 10 ; sound, hdd, ether, ramdisk, net,
                                ; usbmouse, ems, cd-rom (bit 8 on both:
                                ; SPEC.md 119.1), http (bit 10, 122.1)
                                ; - BIT 6 ON BOTH BUILDS, row 5 here and
                                ; row 6 there: bit 5 is the absolute mouse's
                                ; even on a build that has no such row (SPEC.md
                                ; 9.12). And EMS is bit 7 on both (SPEC.md 107)
%ifdef VID_EXT
    db 9                        ; ...and VESA.DRV, bit 9 (SPEC.md 120.1): 8
                                ; is the CD-ROM's
%endif
%else
    db 0, 1, 3, 2               ; sound, hdd, ether, net
%endif
                                ; being taken on every build (5 is the absolute
                                ; mouse's even where this build has no such row)
    db 12                       ; PC1MOUSE.DRV (SPEC.md 9.15): bit 12 stays
                                 ; stable when the optional VESA row is absent.
                                 ; Bit 11 was the PCI Ethernet row's and is
                                 ; read as the Ethernet row's (CFG_BOOT)
%ifdef DRV_PEN
    db 15                       ; LIGHTPEN.DRV, independent of optional rows
%endif                          ; (SPEC.md 9.17; reserved on kern_mega)
%ifdef DRV_INP
    db 5                        ; INPORT.DRV (SPEC.md 9.18.1): the last free
%endif                          ; bit, which is VMMOUSE.DRV's on kern_emu
%ifdef DRV_JOY
    db 13                       ; JOYSTICK.DRV (SPEC.md 137.1), the same way;
%endif                          ; bit 13 stays the game port's on kern_emu too
%ifdef OS88_ZIP
    db 14                       ; ZIP.DRV (SPEC.md 138.1): bit 13 is the
                                ; joystick's, so the Zip drive is 14
%endif
%if ($ - %1 %+ _bit) != DRV_MAX
  %error "drv_cfgbit has drifted from drv_tab: one byte per row, same order"
%endif
                                ; ...WHICH drv_memk HAS HAD SINCE IT WAS
                                ; WRITTEN AND THIS TABLE HAS NOT. %1_pack's bit
                                ; walk takes DRV_MAX entries, so a table SHORTER
                                ; than the row count reads whatever follows it
                                ; as a shift amount - a silent wrong bit in a
                                ; file on the user's floppy - and a LONGER one
                                ; is a byte carried in two images (the boot
                                ; overlay and CTRL.DRV, SPEC.md 51.5.3) that
                                ; nothing can ever read. The kern_big arm was
                                ; the long kind for exactly as long as the
                                ; absolute mouse's row was kern_big's
%1 %+ _sig:  db 'O88CFG', 0, 0  ; 8 bytes, byte for byte the file's head

%endmacro

; =============================================================================
; NOT ON `kern_small` FROM HERE DOWN - SPEC.md 51.0
; =============================================================================
; Everything above is `equ`s and macros, which cost nothing on either build
; and which the rest of the kernel names freely (DRVC_*, DSV_*, FSV_*, the
; DRVR_ record offsets). Everything BELOW is the loadable-driver mechanism
; itself, and `kern_small` does not have it: no `.DRV` of any kind can be
; loaded there, `SYSTEM.CFG` is not read, and the Control Panel has no
; Drivers page. drvvol.inc is the part that had to stay - see its banner.
;
; The gate is INSIDE the file and not around the %include, which is band.inc's
; and assoc.inc's idiom and is `tools/kernsize.py`'s requirement: it brackets
; kernel.asm's own %include lines to attribute bytes per module, so an include
; inside an %ifdef puts the opening marker where the tool cannot see it and
; `--bless` fails naming a symbol nobody edited.
%ifdef OS88_DRIVERS

; drv_blob_map - each driver row's slice of drv_cfg, IN ROW ORDER: the first
; DRV_NBLOB rows of drv_tab own one each, so osapi_drv_cfg_x indexes this by the
; row rather than searching it for the row's number. It was a searched table
; of (row, size, offset) until SPEC.md 51.9.2's two port pins filled rows 0
; and 2, and every row from 0 to 3 had one (kernel size pass 12). The
; offset is the blob's ADDRESS, drv_cfg's base folded in at assembly, which
; is what osapi_drv_cfg_x wanted. This is kern_big's alone
; (OS88_DRIVERS), which is the build that has all four.
drv_blob_map:
    db DRV_PBLOB_SZ + DRV_SLVL_SZ
    dw drv_cfg + CFG_SPIN       ; row 0: the sound driver's MPU-401 port,
                                ; then its mixer's levels (34.15.2)
    db DRV_BLOB_SZ
    dw drv_cfg + CFG_DBLOB      ; row 1: the hard disk
    db DRV_PBLOB_SZ
    dw drv_cfg + CFG_EPIN       ; row 2: the Ethernet card's port
    db DRV_RBLOB_SZ
    dw drv_cfg + CFG_RBLOB      ; row 3: the RAM disk
DRV_BLOBE   equ 3               ; bytes per row above: size, then offset
DRV_NBLOB   equ ($ - drv_blob_map) / DRV_BLOBE
%ifdef OS88_ZIP
    db DRV_JBLOB_SZ             ; ...and TWO MORE, NOT IN ROW ORDER: the LAST
    dw drv_cfg + CFG_JBLOB      ; row but one's, JOYSTICK.DRV's blob (SPEC.md
    db DRV_PBLOB_SZ             ; 137.5), then the LAST row's, ZIP.DRV's port
    dw drv_cfg + CFG_ZPIN       ; (138.5). osapi_drv_cfg_x renumbers those rows
                                ; to DRV_NBLOB and DRV_NBLOB + 1, these
                                ; entries' indices - one `sub` and one `add`,
                                ; where filler entries for the rows between
                                ; would be three bytes a row. (The stick's row
                                ; was a named compare of its own, 10 bytes
                                ; against this entry's 3: kernel size pass
                                ; 23, -7)
 %ifndef DRV_JOY
  %error "driver: drv_blob_map's Zip entry follows the game port's"
 %endif
%endif
%ifndef KERN_BIG
  %error "driver: drv_blob_map's four rows are kern_big's table"
%endif

; =============================================================================
; Initialised .text data. The table is .text and not .bss for the reason
; every other boot-reachable table is: -f bin zeroes nothing, and the defaults
; below have to be right on a machine with no settings file at all.
; =============================================================================

; THE ROWS' TITLES ARE NOT HERE (kernel size pass 14): a title has two
; readers, the boot's 'Loading Driver n/N (Title)' in the blob and the Drivers
; page in CTRL.DRV, and neither is resident - so each carries the table
; (DRV_TITLES, below) and a row's DRVR_TITLE is an OFFSET into it, the same
; in both because they are one macro. 77 resident bytes on kern_big, 92 on
; kern_emu, against the same bytes in a blob that is given back and a module
; the Drivers page already needs.
drv_f_sound: db 'SOUND.DRV', 0
drv_f_hdd:   db 'HDD.DRV', 0
fdlg_s_drive: db 'Drive', 0     ; the Standard File dialog's Drive button - it
                                ; was the tail of 'Hard Drive', whose head is
                                ; in DRV_TITLES now
                                ; DEBUG.DRV's pair went with its row, and the
                                ; monitor itself is gone now too (SPEC.md 58):
                                ; nothing in the kernel named it and nothing
                                ; shipped it
drv_f_net:   db 'NET.DRV', 0
%ifdef KERN_BIG
drv_f_ram:   db 'RAMDISK.DRV', 0
%endif
%ifdef KERN_EMU
drv_f_vmm:   db 'VMMOUSE.DRV', 0 ; SPEC.md 9.11's absolute pointer, kern_emu
                                ; ALONE (SPEC.md 9.11.7) - 27 bytes that
                                ; kern_big was paying for a row it no longer
                                ; has. kern_small never saw them either way:
                                ; the whole of this block is inside
                                ; %ifdef OS88_DRIVERS, which SPEC.md 51.0
                                ; defines on kern_big alone, so the strings
                                ; were already unreachable AND unassembled
                                ; there. The guard is needed for the build in
                                ; between - the one that HAS the driver
                                ; mechanism and has no use for this driver
%endif
%ifdef KERN_BIG
%ifdef VID_EXT
drv_f_vesa:  db 'VESA.DRV', 0    ; SPEC.md 120's packed-pixel display: kern_big's
                                ; and kern_emu's, never kern_small's
%endif
drv_f_ems:   db 'EMS.DRV', 0     ; SPEC.md 107's expanded memory: kern_big's
                                ; for the reason the USB mouse's line gives
drv_f_cd:    db 'CDROM.DRV', 0   ; SPEC.md 119's CD-ROM, kern_big's for the
                                ; same reason
drv_f_http:  db 'HTTPFS.DRV', 0  ; SPEC.md 122's HTTP drive, likewise
drv_f_usbm:  db 'USBMOUSE.DRV', 0 ; SPEC.md 9.12's CH375 mouse. kern_big's and
                                ; not kern_small's: the whole driver mechanism
                                ; is OS88_DRIVERS already, and a 128KB machine
                                ; with a CH375 has no disk that carries the file
%ifdef DRV_PEN
drv_f_pen:   db 'LIGHTPEN.DRV', 0 ; SPEC.md 9.17 (not kern_mega's)
%endif
%ifdef DRV_INP
drv_f_inp:   db 'INPORT.DRV', 0  ; SPEC.md 9.18 (not kern_emu's)
%endif
drv_f_pc1:   db 'PC1MOUSE.DRV', 0 ; SPEC.md 9.15's Olivetti Prodest PC1 mouse
%ifdef DRV_JOY
drv_f_joy:   db 'JOYSTICK.DRV', 0 ; SPEC.md 137's game port (not kern_emu's)
%endif
%ifdef OS88_ZIP
drv_f_zip:   db 'ZIP.DRV', 0     ; SPEC.md 138's parallel-port Zip drive
%endif
%endif
drv_f_eth:   db 'ETHER.DRV', 0   ; ...and the card's, on BOTH builds: the store
                                ; a RAM disk is made of is what kern_small has
                                ; none of, and a network card is not

; DRV_TITLES - every row's display name, as ONE block whose offsets are the
; rows' DRVR_TITLE (DRVT_*, below). Expanded TWICE and nowhere resident: in
; CTRL.DRV's image beside drv_memk (the Drivers page, `cs:` and cp_stage), and
; in the blob beside drv_boot_x (the loading screen's 'Loading Driver n/N
; (Title)', spl_mcs). One macro, so the two copies cannot disagree about an
; offset. The Control Panel's Sound page heading is the class's name and so
; this row's title to the byte - and since driver size pass 2 IS it: ctrl.inc's
; cp_s_snd is `drvt_sound`, and its Display heading cp_s_vid is the last seven
; bytes of `drvt_vesa`. A retitle of either row retitles that page.
%macro DRV_TITLES 1
%1_base:
%1_sound:   db 'Sound', 0
%1_hdd:     db 'Hard Drive', 0
%1_net:     db 'os88net', 0
%1_ram:     db 'Ram Disk', 0
%ifdef KERN_EMU
%1_vmm:     db 'Absolute mouse', 0
%endif
%ifdef VID_EXT
%1_vesa:    db 'VESA Display', 0
%endif
%1_ems:     db 'EMS', 0
%1_cd:      db 'CD-ROM', 0
%1_http:    db 'HTTP Drive', 0
%1_usbm:    db 'USB Mouse', 0
%ifdef DRV_PEN
%1_pen:     db 'CGA Light Pen', 0
%endif
%1_pc1:     db 'PC1 Mouse', 0
%ifdef DRV_INP
%1_inp:     db 'InPort Mouse', 0
%endif
%ifdef DRV_JOY
%1_joy:     db 'Joystick', 0
%endif
%ifdef OS88_ZIP
%1_zip:     db 'Zip Drive', 0
%endif
%1_eth:     db 'Ethernet', 0
%endmacro
DRVT_SOUND  equ drvt_sound - drvt_base  ; (CTRL.DRV's copy names them)
DRVT_HDD    equ drvt_hdd - drvt_base
DRVT_NET    equ drvt_net - drvt_base
DRVT_RAM    equ drvt_ram - drvt_base
%ifdef KERN_EMU
DRVT_VMM    equ drvt_vmm - drvt_base
%endif
%ifdef VID_EXT
DRVT_VESA   equ drvt_vesa - drvt_base
%endif
DRVT_EMS    equ drvt_ems - drvt_base
DRVT_CD     equ drvt_cd - drvt_base
DRVT_HTTP   equ drvt_http - drvt_base
DRVT_USBM   equ drvt_usbm - drvt_base
%ifdef DRV_PEN
DRVT_PEN    equ drvt_pen - drvt_base
%endif
DRVT_PC1    equ drvt_pc1 - drvt_base
%ifdef DRV_INP
DRVT_INP    equ drvt_inp - drvt_base
%endif
%ifdef DRV_JOY
DRVT_JOY    equ drvt_joy - drvt_base
%endif
%ifdef OS88_ZIP
DRVT_ZIP    equ drvt_zip - drvt_base
%endif
DRVT_ETH    equ drvt_eth - drvt_base

; The published drivers' dispatchers, as FAR POINTERS - ONE PAIR PER CLASS.
; Adjacent and in this order because together they ARE the dword
; `call far [drv_fptr]` reads, and in .text because drv_svc_call tests the
; segment half on the machine's first beep. drv_publish arms one, drv_release
; clears one - so "is a service dispatchable" is one word test and the call
; itself needs NO REGISTER, which is the whole point: every general register
; is an argument to something in the sound ABI (SPEC.md 34.2), and BX in
; particular is the FM verb's frequency.
;
; **Per class, and that is a fix rather than a generalisation.** There used to
; be one pair, one [drv_owner] and one drv_svc, overwritten by whichever
; driver attached last - so on a machine with a sound card AND a hard disk the
; second attach silently disconnected the first, and the symptom (sound stops
; when the disk driver is enabled) is nowhere near the cause. Class 1 is index
; 0, so every `[drv_svc+DSV_*]` in snd.inc still names the sound driver's copy
; and not one line of it changed.
DRV_FPSZ    equ 4               ; bytes per class: offset + segment
DRV_CPNSZ   equ 12              ; a staged Control Panel page name: the list
                                ; column is 9 glyphs wide (SPEC.md 31.1). The
                                ; panel stages it into its own cp_sbuf now
                                ; (ctrl.inc, cp_drv_name)
; THE OFFSET WORDS: without HMA_DRV nothing writes them, so every one holds
; PKG_DISP for the life of the machine. WITH it, drv_publish writes each from the row's DRVR_DISP ahead of
; the segment - DRV_HMA_ORG + PKG_DISP for a driver in the HMA - and
; drv_release leaves it. Nothing that dispatches by SEGMENT alone may read
; one: drv_pkg_disp takes PKG_DISP from ld_fp, and the HMA's from its own
; word, for exactly that reason.
drv_fptr:    dw PKG_DISP        ; class 1 (DRVC_SOUND)
drv_fseg:    dw 0
drv_fptr2:   dw PKG_DISP        ; class 2 (DRVC_DISK)
drv_fseg2:   dw 0
drv_fptr3:   dw PKG_DISP        ; class 3 (DRVC_RETIRED3, SPEC.md 58 - kept so
                                ; the indexing does not shift). drv_cls_fp indexes
drv_fseg3:   dw 0               ; these contiguously, so a class is appended
drv_fptr4:   dw PKG_DISP        ; here and nowhere else
drv_fseg4:   dw 0               ; class 4 (DRVC_NET)
drv_fptr5:   dw PKG_DISP
drv_fseg5:   dw 0               ; class 5 (DRVC_FILE)
drv_fptr6:   dw PKG_DISP
drv_fseg6:   dw 0               ; class 6 (DRVC_POINT). osapi_mou_feed's
                                ; fence reads this segment word by name
                                ; (SPEC.md 9.12.1)
drv_fptr7:   dw PKG_DISP        ; class 7 (DRVC_EMS, SPEC.md 107). Its
drv_fseg7:   dw 0               ; DSV_PKGCALL rode this offset half until
                                ; kernel size pass 19 gave EMS.DRV a table
%ifdef OS88_DRIVERS
drv_fptr8:   dw PKG_DISP        ; class 8 (DRVC_FILE2, SPEC.md 62.9.19) -
drv_fseg8:   dw 0               ; kern_big's, the build with a ninth row
drv_fptr9:   dw PKG_DISP        ; class 9 (DRVC_CD, SPEC.md 119.1)
drv_fseg9:   dw 0
drv_fptr10:  dw PKG_DISP        ; class 10 (DRVC_HTTP, SPEC.md 122.1)
drv_fseg10:  dw 0
%ifdef OS88_ZIP
drv_fptr11:  dw PKG_DISP        ; class 11 (DRVC_JOY, SPEC.md 137.1)
drv_fseg11:  dw 0
drv_fptr12:  dw PKG_DISP        ; class 12 (DRVC_ZIP, SPEC.md 138.1)
drv_fseg12:  dw 0
%elifdef DRV_JOY
drv_fptr11:  dw PKG_DISP        ; class 11 (DRVC_JOY, SPEC.md 137.1) - not
drv_fseg11:  dw 0               ; on kern_emu (DRV_JOY)
%endif

%endif

; SYSTEM.CFG's and KERNEL.SYS's NAMES are not resident (kernel size pass
; 16): the file API reads a name through DS, so each image STAGES its own copy
; into cp_sbuf - CTRL.DRV through cp_stage (cpc_cfgname, cpc_sysname) and the
; boot through CFGN_STAGE below, in `.boot3` where there is one.
;
; CFGN_STAGE <label>, <ret|retf> - 'SYSTEM.CFG' into cp_sbuf; out: SI =
; cp_sbuf. DS = KERNEL_SEG; every other register and DF kept, flags not. The
; name is read `cs:`, so it is the expanding image's own
%macro CFGN_STAGE 2
%1:
    push ax
    push di
    mov si, %%s
    mov di, cp_sbuf
%%c:
    mov al, [cs:si]
    inc si
    mov [di], al
    inc di
    or al, al
    jnz %%c
    pop di
    pop ax
    mov si, cp_sbuf
    %2
%%s: db 'SYSTEM.CFG', 0
%endmacro

drv_tab:
    dw PKG_DISP, 0              ; row 0: the sound driver (SPEC.md 34/51.4)
    dw drv_f_sound, DRVT_SOUND
    dw 0, 0
    db DRVC_SOUND
    db 0                        ; 0 IN THE TABLE: the WANT is the BOOT'S to
                                ; set. It was 1, so a fresh image - which
                                ; carries no SYSTEM.CFG at all - read the
                                ; whole 5.5KB driver off the floppy on every
                                ; boot to be told there was no card (~two
                                ; thirds of a second on the 5150, PERFORMANCE.md
                                ; Part 2, Set 24) and then opened the Control
                                ; Panel to report a failure nobody had asked
                                ; for. Now CFG_BOOT's sniff (%1_want_set, SPEC.md
                                ; 51.3.2) sets it to 1 where an OPL2 answers -
                                ; the MACHINE'S default, DRVR_ANS left 0 - and
                                ; SYSTEM.CFG overrides only a row the user
                                ; answered in the Drivers page (51.5.4)
    db DRVE_OK
    db 0

    dw PKG_DISP, 0              ; row 1: the hard-disk driver (SPEC.md 51.8)
    dw drv_f_hdd, DRVT_HDD
    dw 0, 0
    db DRVC_DISK
    db 0                        ; 0 IN THE TABLE, as sound's: the boot's sniff
                                ; (SPEC.md 51.3.2) sets the want where the
                                ; BIOS reports a fixed disk - int 13h AH=08h
                                ; on 80h, hd_at_bios's own test - and on a 286
                                ; or better HDD.DRV then takes an IDE drive the
                                ; BIOS also knows onto its task file (52.1.1).
                                ; What the sniff will NOT do is probe a
                                ; controller the BIOS does not know - an IDE
                                ; task file at 1F0h, later an XT DCB - on
                                ; every boot to be told there is none: that
                                ; machine ticks the row in the Drivers page,
                                ; and SYSTEM.CFG remembers
    db DRVE_OK
    db 0

    dw PKG_DISP, 0              ; row 2: the Ethernet card (SPEC.md 72).
    dw drv_f_eth, DRVT_ETH     ; BROUGHT FORWARD from the end of the table
    dw 0, 0                     ; (SPEC.md 31.1: the page shows four rows
                                ; without scrolling, so the four most-used
                                ; drivers go in them) - and drv_cfgbit is what
                                ; made that a layout change rather than a
                                ; format one: it keeps the card on the bit it
                                ; was appended at, so no saved SYSTEM.CFG
                                ; changed meaning.
    db DRVC_NET                 ; ...AND THE CLASS IS DRVC_NET, which is
                                ; vacant: block mode left it when NET.DRV
                                ; became the file redirector (SPEC.md 62.10),
                                ; and a card serves neither files nor sectors.
                                ; So the cable and the card can be attached AT
                                ; ONCE - two publication slots, two drivers,
                                ; and a package chooses which by naming a
                                ; class (SPEC.md 20.11.1)
    db 0                        ; NOT wanted by default (SPEC.md 51.3): the
                                ; probe writes to an unknown card's registers
    db DRVE_OK
    db 0

%ifdef KERN_BIG                 ; ROW 3 IS kern_big's ALONE (SPEC.md 62.9.15).
                                ; On kern_small the parallel link below takes
                                ; index 3 and DRV_MAX is 4
    dw PKG_DISP, 0              ; row 3: the RAM disk (SPEC.md 62.9), which is
    dw drv_f_ram, DRVT_RAM     ; the FILE REDIRECTOR'S HARNESS as much as it
    dw 0, 0                     ; is software: a DRVC_FILE volume backed by no
    db DRVC_FILE2               ; hardware at all, so every branch site the
    db 0                        ; redirector added to the kernel runs on a
                                ; cycle-accurate 8088 in a container - which
                                ; block mode never had, and which is why two of
                                ; ITS bugs reached the field instead of the
                                ; build. NOT wanted by default (SPEC.md 51.3).
                                ;
                                ; IT TOOK THE SERIAL MONITOR'S ROW, and that is
                                ; the one thing here that is not free. DEBUG.DRV
                                ; was row 2 as the table then stood. It was
                                ; de-listed here first and has since been
                                ; removed outright (SPEC.md 58), so what
                                ; follows is now history rather than a
                                ; standing cost - kept because the SETTINGS
                                ; FILE remembers. THE ROW WAS REUSED RATHER THAN
                                ; APPENDED because the Drivers page was FULL at
                                ; the time: rows are CP_DROWH (26) apart from
                                ; CP_DR0Y (24) in a CP_CH (132) pane, so a
                                ; FIFTH row's glyphs started at 128 and its
                                ; caption fell off the bottom - and the panel
                                ; cannot grow, because CGA is 200 rows and
                                ; wm_fit's ceiling is 155 against a frame that
                                ; is already 151 (SPEC.md 31.1). **THAT IS NO
                                ; LONGER TRUE**: the list SCROLLS now (SPEC.md
                                ; 31.1.1), which is what that section named as
                                ; the answer, and row 4 below is the fifth
                                ; driver it was built for. What the reuse still
                                ; costs is the paragraph after this one.
                                ;
                                ; The cost of reusing an index rather than
                                ; appending was SYSTEM.CFG's driver bitmap,
                                ; which was one bit per row BY INDEX (it is
                                ; drv_cfgbit's now): a settings
                                ; file written before this comes up with the
                                ; RAM disk ticked where Debug was. That is
                                ; survivable in a way the reverse would not be
                                ; - this row probes nothing, writes to no port
                                ; and hooks no vector, so the worst it does is
                                ; mount a volume nobody asked for - and it is
                                ; why the RAM DISK took the free index rather
                                ; than the parallel link being shuffled down
                                ; into it
    db DRVE_OK
    db 0
%endif

    dw PKG_DISP, 0              ; row 4: the parallel link (docs/plans/completed/NET-PLAN.md).
    dw drv_f_net, DRVT_NET     ; LAST, because it is the least used of the
    dw 0, 0                     ; five and the page shows four (SPEC.md 31.1);
    db DRVC_FILE                ; it keeps bit 3, which is where appending put
                                ; it (drv_cfgbit).
                                ; DRVC_FILE and no longer DRVC_NET: the cable
                                ; answers questions about FILES now (SPEC.md
                                ; 62.10), and drv_check compares this byte
                                ; against the image header's, so the row and
                                ; net.asm's OS88_DRIVER move together or the
                                ; driver is refused at load
    db 0                        ; NOT wanted by default, like every other row
                                ; (SPEC.md 51.3). This one WRITES to parallel
                                ; ports to find its cable, and a port with a
                                ; printer on it is a real machine
    db DRVE_OK
    db 0

%ifdef KERN_EMU
vmm_row:                        ; row 5: the VMware absolute pointer (SPEC.md
    dw PKG_DISP, 0              ; 9.11) - THE ONE DRVC_OVL ROW IN drv_tab, and
    dw drv_f_vmm, DRVT_VMM     ; the combination is deliberate. DRVC_OVL means
    dw 0, 0                     ; it takes no publication slot, so DRVC_MAX
    db DRVC_OVL                 ; stays 5: a class is how a PACKAGE finds a
                                ; driver (SPEC.md 51.2.1) and the kernel is
                                ; this one's only caller. drv_load_row already
                                ; stops a DRVC_OVL row after drv_check with
                                ; DRVR_SEG and DRVR_ENT live and nothing
                                ; called, which is the path XMEM.DRV takes
                                ; through drv_load_at; here the same stop is
                                ; reached by index, and vmm_boot_x is the
                                ; owner that attaches it.
                                ;
                                ; The ROW is what XMEM deliberately does NOT
                                ; have, and SPEC.md 41.12 gives the reason it
                                ; declined one: "a machine either has memory
                                ; up there or it does not", so a tick box
                                ; "would only ever be a way to break a working
                                ; machine". Half of that holds here. Whether
                                ; the backdoor answers is likewise not a
                                ; matter of opinion - but the PROBE IS 386
                                ; CODE, so unlike xm_sniff there is no
                                ; resident test that could ask it, and
                                ; whether a user wants the pointer ungrabbed
                                ; is a decision in a way that "is there RAM
                                ; above 1MB" is not
    db 0                        ; NOT wanted by default, like every other row.
                                ; The browser and hypervisor images ship a
                                ; SYSTEM.CFG with bit 5 set; a floppy that
                                ; carries no settings file at all reads no
                                ; sector of this driver, which is exactly what
                                ; the XT should pay
    db DRVE_OK
    db 0
%endif

%ifdef KERN_BIG
usbm_row:                       ; ...a label for tests/usbmouse.py, which finds
                                ; the driver's segment here
    dw PKG_DISP, 0              ; row 5 (row 6 on kern_emu, after the absolute
    dw drv_f_usbm, DRVT_USBM   ; mouse): the CH375 USB mouse (SPEC.md 9.12).
    dw 0, 0                     ; DRVC_POINT - a real class, because its
    db DRVC_POINT               ; worker needs drv_task's publication fence
    db 0                        ; NOT wanted by default (SPEC.md 51.3): attach
                                ; writes to port 0x260, and on anything but a
                                ; machine with a CH375 there that is somebody
                                ; else's card
    db DRVE_OK
    db 0
    dw PKG_DISP, 0              ; row 6 (row 7 on kern_emu): EMS.DRV, a LIM
    dw drv_f_ems, DRVT_EMS     ; EMS board's page registers (SPEC.md 107)
    dw 0, 0
    db DRVC_EMS
    db 0                        ; NOT wanted by default: its probe writes I/O
                                ; ports, and 260h is the CH375's on a Book8088
    db DRVE_OK
    db 0
    dw PKG_DISP, 0              ; row 7 (row 8 on kern_emu): CDROM.DRV, an
    dw drv_f_cd, DRVT_CD       ; ATAPI CD-ROM (SPEC.md 119)
    dw 0, 0
    db DRVC_CD
    db 0                        ; NOT wanted by default (SPEC.md 51.3): attach
                                ; selects a device on every IDE channel it
                                ; probes
    db DRVE_OK
    db 0
    dw PKG_DISP, 0              ; row 8 (row 9 on kern_emu): HTTPFS.DRV, a
    dw drv_f_http, DRVT_HTTP   ; read-only drive over HTTP (SPEC.md 122)
    dw 0, 0
    db DRVC_HTTP
    db 0                        ; NOT wanted by default (SPEC.md 51.3), like
                                ; every row - though this one probes nothing
                                ; and fetches nothing until a drive is opened
    db DRVE_OK
    db 0
%ifdef VID_EXT
vesa_row:                       ; ...a label for vx_boot_x (vidext.inc) and
    dw PKG_DISP, 0              ; tests/vesa.py. Row 9 (10 on kern_emu):
    dw drv_f_vesa, DRVT_VESA   ; VESA.DRV, the packed-pixel display's renderer
    dw 0, 0                     ; (SPEC.md 120). DRVC_OVL WITH A ROW, the
    db DRVC_OVL                 ; absolute mouse's shape and for its reason:
                                ; the kernel is its only caller (vx_ep) so no
                                ; class is needed, and the tick is the user's
                                ; decision to put the desktop on the VBE
    db 0                        ; NOT wanted by default (SPEC.md 51.3): the
                                ; probe is an int 10h on every boot otherwise
    db DRVE_OK
    db 0
%endif
pc1_row:                         ; PC1MOUSE.DRV is a pointing-device alternative
    dw PKG_DISP, 0              ; Olivetti PC1 mouse (SPEC.md 9.15): the last
                                ; row on kern_emu, ZIP.DRV's after it elsewhere
    dw drv_f_pc1, DRVT_PC1
    dw 0, 0
    db DRVC_POINT               ; alternative to USBMOUSE.DRV; one publisher
    db 0                        ; wanted only when selected by the user
    db DRVE_OK
    db 0
%ifdef DRV_PEN
pen_row:                        ; LIGHTPEN.DRV (SPEC.md 9.17), SYSTEM.CFG bit 15
    dw PKG_DISP, 0
    dw drv_f_pen, DRVT_PEN
    dw 0, 0
    db DRVC_POINT
    db 0                        ; opt in on the Drivers page
    db DRVE_OK
    db 0
%endif
%ifdef DRV_INP
inp_row:                        ; INPORT.DRV (SPEC.md 9.18), SYSTEM.CFG bit 5
    dw PKG_DISP, 0
    dw drv_f_inp, DRVT_INP
    dw 0, 0
    db DRVC_POINT               ; the fourth alternative; one publisher
    db 0                        ; opt in on the Drivers page
    db DRVE_OK
    db 0
%endif
%ifdef DRV_JOY
joy_row:                        ; ...a label for drv_sniff. JOYSTICK.DRV,
    dw PKG_DISP, 0              ; the game port (SPEC.md 137), SYSTEM.CFG bit
    dw drv_f_joy, DRVT_JOY      ; 13, kern_big and mega. LAST BUT ONE IS
                                ; LOAD-BEARING: osapi_drv_cfg_x finds its 'JS'
                                ; blob as row DRV_MAX - 2
    dw 0, 0
    db DRVC_JOY
    db 0                        ; NOT wanted by default (SPEC.md 137.2): the
                                ; boot's sniff ticks it as the MACHINE's
                                ; default when a stick answers, and the user
                                ; otherwise
    db DRVE_OK
    db 0
%endif
%ifdef OS88_ZIP
zip_row:                        ; ...and after it, LAST on kern_big and
    dw PKG_DISP, 0              ; kern_mega: ZIP.DRV, an Iomega Zip drive on a
    dw drv_f_zip, DRVT_ZIP      ; printer port (SPEC.md 138.1), SYSTEM.CFG bit
    dw 0, 0                     ; 14. LAST IS LOAD-BEARING: osapi_drv_cfg_x finds
    db DRVC_ZIP                 ; its 'ZP' pin as row DRV_MAX - 1
    db 0                        ; NOT wanted by default (SPEC.md 51.3): attach
                                ; writes the connect sequence to a printer
                                ; port, and a printer on that port may print
                                ; a few characters of it
    db DRVE_OK
    db 0
%if zip_row - drv_tab != (DRV_MAX - 1) * DRVR_SIZE || joy_row - drv_tab != (DRV_MAX - 2) * DRVR_SIZE || DRV_MAX - 2 <= DRV_NBLOB
  %error "driver: JOYSTICK.DRV's and ZIP.DRV's rows must be drv_tab's last two (osapi_drv_cfg_x's JS blob and ZP pin)"
%endif
%endif
%if $ - drv_tab != DRV_MAX * DRVR_SIZE
  %error "driver: thmv_row must follow drv_tab's last row (drv_call's bound)"
%endif
; ...and ONE ROW PAST THE TABLE, not in it: THMPAL.DRV's (SPEC.md 76.14.14), the
; Customize window. DRV_MAX does not count it, so nothing that walks the rows
; meets it - no Drivers tick, no publication slot, no SYSTEM.CFG bit. It sits
; HERE so drv_call's one range test reaches it (DRV_CALLMAX below): xm_row and
; ss_row each cost a compare in .cold, and .cold has no byte to give
thmv_row:
    dw PKG_DISP, 0               ; DRVR_DISP, DRVR_SEG
    dw 0, 0                      ; DRVR_FILE, DRVR_TITLE - the name is CTRL.DRV's,
                                  ; staged into FILE before each load (kernel/
                                  ; ctrl.inc, cp_thmv_open); nothing reads TITLE
    dw 0, 0                      ; DRVR_PARA, DRVR_ENT
    db DRVC_OVL                  ; DRVR_CLASS - not a class the kernel loads,
                                  ; so this can never take a publication slot
    db 0                         ; DRVR_WANT - no settings bit can reach it
    db DRVE_OK                   ; DRVR_ERR
    db 0                         ; DRVR_PAD: a whole row, for the bound
DRV_CALLMAX equ DRV_MAX + 1      ; rows drv_call accepts on kern_big
%else
DRV_CALLMAX equ DRV_MAX
%endif


; =============================================================================
; What a driver costs to RUN, in KB (SPEC.md 31.6.2)
;
; A table PARALLEL to drv_tab rather than a field inside it, for two reasons
; that point the same way: DRVR_SIZE is 16 and drv_row reaches a row with
; `shl` by 4 (a 17th byte would cost a multiply on every single dispatch), and
; every value here is a COMPILE-TIME CONSTANT where every field in the row
; proper is state the machine writes. Nothing at runtime ever stores here.
;
; The figure is what the driver holds while performing its PRIMARY FUNCTION:
; its image, which is a heap claim like any other (DRVR_PARA), plus the claims it
; takes to do the job. It is NOT what it holds while being configured - the
; hard disk's Install path claims up to HIW_KMAXKB and pulls HDDTOOL.DRV in
; beside it, and pricing a driver at what its dialogs cost is not the question
; the user is asking - and it is not a purgeable claim either (SPEC.md 50.6),
; which the heap can take back and so is not a cost. A claim the driver sizes
; to the machine is at its CEILING, because the number is read by somebody
; deciding whether the machine can afford the tick.
;
; The IMAGE terms are named separately below because tests/unit/t_drvmem.py
; checks each of them against the .drv the build just produced, and each claim
; term against the constant in the driver's own source. There is no linker
; here (SPEC.md 1): a driver that grows a kilobyte is otherwise a number on
; screen that quietly stops being true.
; =============================================================================
; EVERY FIGURE HERE IS IN HALF-KB (SPEC.md 31.6.2, 50.2.1): a driver's image
; is claimed to the heap's 512-byte granule, so a whole KB was a figure up to
; half a KB high, and the column prints `~34.5K` where the half is real.
DRVM_PLUS    equ 0x8000         ; "...and the store you size on its own page",
                                ; drawn as a '+'. The RAM disk's alone: its
                                ; arena is [rd_kb], which is the USER's number
                                ; and not the driver's or the machine's, and
                                ; RD_MAXKB is 16,384 - a column showing that
                                ; would be arithmetic rather than advice

DRVM_IMG_SND equ 22             ; ceil(build/sound.drv / 512) - t_drvmem
                                ; (as LOADED it holds less: DRV_H_KEEP hands
                                ; the tail back, with a mixer or without -
                                ; SPEC.md 34.15.1)
DRVM_IMG_HDD equ 9              ; ceil(build/hdd.drv / 512)   checks
DRVM_IMG_ETH equ 37             ; ceil(build/ether.drv / 512)   every one
DRVM_IMG_RAM equ 11              ; ceil(build/ramdisk.drv / 512)   of these
DRVM_IMG_NET equ 9              ; ceil(build/net.drv / 512) - 4.5K
                                ; since SPEC.md 62.11.3's size pass, the
                                ; Wire's desktop icon (drivers/wirezone.inc,
                                ; SPEC.md 26.7) included
DRVM_IMG_VMM equ 1              ; ceil(build/vmmouse.drv / 512)
DRVM_IMG_USBM equ 3             ; ceil(build/usbmouse.drv / 512)
DRVM_IMG_PEN equ 1              ; one 512-byte claim, worker stack is the kernel's
DRVM_IMG_PC1 equ 1              ; ceil(build/pc1mouse.drv / 512)
DRVM_IMG_INP equ 2              ; ceil(build/inport.drv / 512)
DRVM_IMG_JOY equ 22             ; ceil(build/joystick.drv / 512) - the page (J5) included
DRVM_IMG_ZIP equ 10             ; ceil(build/zip.drv / 512), bss included:
                                ; 4,628 bytes with both transports (SPEC.md
                                ; 138.9; the budget's ceiling is 13)
DRVM_IMG_EMS equ 2              ; ceil(build/ems.drv / 512)
DRVM_IMG_CD  equ 17              ; ceil(build/cdrom.drv / 512)
DRVM_IMG_HTTP equ 11             ; ceil(build/httpfs.drv / 512)
DRVM_IMG_VESA equ 22             ; ceil(build/vesa.drv / 512)

DRVM_SND     equ DRVM_IMG_SND + 16*2      ; SBL_PLAYKB: what it holds PLAYING -
                                ; a 16KB ring the card reads in place, and no
                                ; double buffer (SPEC.md 34.5.2). It was
                                ; image + 8 + 20, the worst case no shipped
                                ; program reaches; recording is image + 16
                                ; + 8 (the capture buffer), and an idle card
                                ; holds its image alone (31.6.2, 34.6.3)
DRVM_HDD     equ DRVM_IMG_HDD ; the hard disk claims NOTHING while doing its
                                ; job. It was `+ 4 * 6` - HD_MAXVOL listing
                                ; claims of HDD_LISTKB, one per mounted volume
                                ; - and SPEC.md 22.6 retired the donation, so
                                ; a mounted partition costs this driver a row
                                ; of its own bss and not a byte of heap
DRVM_RAM     equ (DRVM_IMG_RAM + 13 + 8*2) | DRVM_PLUS
                                ; RD_TABMAXB (the directory AND the chain
                                ; table, one claim since SPEC.md 62.9.13.1 -
                                ; the 2,304-byte directory left the image for
                                ; it, so a loaded idle driver is 6K and a
                                ; mounted one is priced with its rows here;
                                ; 6,400 bytes, 13 halves since rd_claimp asks
                                ; in paragraphs, SPEC.md 50.3.7, where the KB
                                ; door's RD_TABMAXKB was 7KB) +
                                ; RD_EXTMAXKB (the bounce, which the extended
                                ; store lends as its image block). The two
                                ; paths are exclusive - conventional takes an
                                ; arena instead of a bounce - so this is the
                                ; larger, and the arena is what the '+' is
DRVM_RT_PCIETH equ 23           ; the RTL8139 backend's rt_claim, attach to
                                ; detach: the RTL8139's 8KB receive ring, its
                                ; 16 of slack, the 1,536-byte overrun and one
                                ; transmit buffer - RT_CLAIM, 11,280 bytes,
                                ; 11,776 at the heap's granule
DRVM_SK_PCIETH equ 21           ; ...and ETHER.DRV's socket pool, but at the
                                ; MIDDLE rung: sk_cardcap holds a rung to the
                                ; ring less SK_RINGSLK (8,192 - 1,536), so
                                ; SK_RXMAX is never taken on this card -
                                ; 4,096 + 2,048 + the lean rings' 4,608
DRVM_ETH     equ DRVM_IMG_ETH + DRVM_RT_PCIETH + DRVM_SK_PCIETH
                                ; ETHER.DRV at its LARGEST backend (SPEC.md
                                ; 72.25): an RTL8139's ring and the middle
                                ; rung (44 halves) weigh more than an
                                ; NE2000's ring pool at the top rung (33 -
                                ; the bulk pair plus three lean ones, 72.21)
DRVM_PCIETH  equ DRVM_ETH       ; the retired PCI row's price, kept for the
                                ; SDK's DRVM_CEIL_NET_PCI
                                ; (t_drvmem re-derives the terms)
DRVM_VMM     equ DRVM_IMG_VMM   ; the absolute mouse claims nothing either: it
                                ; hooks no vector, owns no port and keeps no
                                ; buffer. The image IS the whole footprint
DRVM_VESA    equ DRVM_IMG_VESA  ; VESA.DRV claims nothing: its probe buffers,
                                ; its mode table and the arrow's save-under
                                ; are bss, inside the image
DRVM_EMS     equ DRVM_IMG_EMS   ; EMS.DRV claims nothing: its tables are its
                                ; bss, and the board's memory is not the heap's
DRVM_HTTP    equ DRVM_IMG_HTTP + 16*2 ; HTTPFS.DRV: its image, and the index it
                                ; holds while a drive is mounted - HF_MAXREC
                                ; records at most, one 16 KB claim (121.3)
DRVM_CD      equ DRVM_IMG_CD    ; CDROM.DRV claims nothing: its sector
                                ; buffer, TOC and handle cache are its bss
                                ; (SPEC.md 119.3.4)
DRVM_USBM    equ DRVM_IMG_USBM  ; the USB mouse claims nothing: its one
                                ; buffer is the 64-byte descriptor, in the
                                ; image. Its worker's stack is SCH_DRV_STK of
                                ; the kernel's, not a claim
DRVM_JOY     equ DRVM_IMG_JOY   ; the game port claims nothing: its state
                                ; and calibration are in its image, and it
                                ; has no worker (SPEC.md 137.1)
DRVM_PEN     equ DRVM_IMG_PEN
DRVM_INP     equ DRVM_IMG_INP   ; the InPort mouse claims nothing and has no
                                ; worker: its interrupt does the work
DRVM_PC1     equ DRVM_IMG_PC1   ; PC1 counters and buttons are in its image;
                                 ; its worker uses SCH_DRV_STK
DRVM_ZIP     equ DRVM_IMG_ZIP   ; ZIP.DRV claims nothing: a transfer goes
                                ; straight into the caller's buffer (DX:BX,
                                ; BLKCAP_SEL) and its CDB, sense and medium
                                ; state are bss (SPEC.md 138.3, 138.9)
DRVM_NET     equ DRVM_IMG_NET   ; the parallel link claims NOTHING: its packet
                                ; buffers are bss, and a driver's bss ships
                                ; INSIDE its image (DRV_H_IMG)

section .modu                   ; CTRL.DRV's: the Drivers page is the only
                                ; reader, `cs:` from its own image (kernel size
                                ; pass 13 - 14 bytes that were resident `.text`)
drv_memk:                       ; one word per drv_tab row, in the same order
    dw DRVM_SND                 ; row 0: sound
    dw DRVM_HDD                 ; row 1: hard disk
    dw DRVM_ETH                 ; row 2: the Ethernet card
%ifdef KERN_BIG
    dw DRVM_RAM                 ; row 3: the RAM disk (kern_big alone)
%endif
    dw DRVM_NET                 ; the parallel link, last on both builds
%ifdef KERN_EMU
    dw DRVM_VMM                 ; row 5: the absolute mouse (kern_emu alone)
%endif
%ifdef KERN_BIG
    dw DRVM_USBM                ; the CH375 USB mouse,
    dw DRVM_EMS                 ; EMS.DRV,
    dw DRVM_CD                  ; CDROM.DRV, and
    dw DRVM_HTTP                ; HTTPFS.DRV, last on both big builds...
%ifdef VID_EXT
    dw DRVM_VESA                ; ...until VESA.DRV (SPEC.md 120)
%endif
    dw DRVM_PC1
%ifdef DRV_PEN
    dw DRVM_PEN
%endif
%ifdef DRV_INP
    dw DRVM_INP
%endif
%ifdef DRV_JOY
    dw DRVM_JOY                 ; ...and JOYSTICK.DRV (SPEC.md 137)
%endif
%ifdef OS88_ZIP
    dw DRVM_ZIP                 ; ...and ZIP.DRV, last (SPEC.md 138.1)
%endif
%endif
%if ($ - drv_memk) / 2 != DRV_MAX
  %error "drv_memk has drifted from drv_tab: one word per row, same order"
%endif
    DRV_TITLES drvt             ; ...and the rows' names, for the same page
section .text

; --- ...AND THE OTHER QUESTION A CLASS CAN BE ASKED (SPEC.md 51.12.1) -------
; What a class COULD cost - the ceiling `Hard drives (Up to 4K)` quotes - is
; the sum of the table above over the rows of that class, and every term of it
; is fixed at ASSEMBLY TIME. It used to be a runtime form of
; OSAPI_DRV_CLASSK (`DRVCK_ALL`, bit 7 of the class byte), which walked a
; table of constants to add up constants: thirty-five resident bytes spent
; re-deriving a number nasm already knew.
;
; So it is an `equ` MIRRORED into apps/os88api.inc, and three separate things
; hold it honest - which is what SPEC.md 51.12.1's refusal of "a copy of the
; constants in the package" was asking for and could not name. This is not a
; third derivation: the package copies the ANSWER and derives nothing.
;   1. the `%if` below - nasm itself, so DRVM_HDD moving fails the build
;   2. tests/unit/t_drvmem.py - re-derives the sum from drv_tab's own class
;      bytes, so a SECOND row of either class is caught as well
;   3. tests/unit/t_mirror.py - the SDK's copy, for free and for ever
;
; A LITERAL and not `equ DRVM_HDD`, because t_mirror compares the text when it
; is not a number and the SDK cannot see DRVM_HDD. The %if is what makes the
; literal safe, and it is the half a package could never have had.
DRVM_CEIL_DISK equ 5            ; MIRRORED in apps/os88api.inc - t_mirror
DRVM_CEIL_NET  equ 41           ; ...ditto: ETHER.DRV's row alone (the %if)
DRVM_CEIL_NET_PCI equ 41        ; ...and the one DOS.O88 quotes, which was
                                ; the larger of ETHER.DRV's row and the PCI
                                ; row's (SPEC.md 125.5). The PCI row is gone
                                ; (72.25), so it equals DRVM_CEIL_NET; the
                                ; name stays because the SDK carries it
%if DRVM_CEIL_DISK != (DRVM_HDD + 1) / 2 || DRVM_CEIL_NET != (DRVM_ETH + 1) / 2
                                ; (the ceilings are KB, drv_memk half-KB:
                                ; a ceiling is rounded UP)
  %error "a class ceiling has drifted from drv_memk - apps/os88api.inc too"
%endif
%if DRVM_PCIETH > DRVM_ETH
  %if DRVM_CEIL_NET_PCI != (DRVM_PCIETH + 1) / 2
    %error "the big builds' DRVC_NET ceiling has drifted from the PCI row - apps/os88api.inc too"
  %endif
%elif DRVM_CEIL_NET_PCI != DRVM_CEIL_NET
  %error "the big builds' DRVC_NET ceiling has drifted from ETHER.DRV's row - apps/os88api.inc too"
%endif

; The loader's words for each DRVE_* code (drv_errstr) are in CTRL.DRV's
; image, beside drv_status and drv_errstg - every reader of them is a Control
; Panel page (kernel size pass 8, -173 resident). DRVE_DISK's drive letter is
; stamped into the panel's own cp_s_nodrv at boot and copied in at staging.
drv_e1_l    equ cp_s_nodrv      ; disk.inc's stamp still names this label
section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own. DS is still KERNEL_SEG,
                                ; so the DATA stays in .text at every toggle

                                ; the Drivers page caption takes

; -----------------------------------------------------------------------------
; drv_init - the state the table cannot carry as initialised data
; in:  nothing
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
section .ovl                  ; THE BOOT OVERLAY (SPEC.md 2.5.2,
                                ; docs/plans/LAST-DROP-BYTES.md row 8): kmain seeds
                                ; the driver table once and nothing re-seeds it
                                ; - drv_unload clears ONE row
drv_init_x:
    push ax
    push bx
    push cx
    mov byte [drv_nerr], 0
    mov byte [drv_wcnt], 0
    push di
    push es
    push ds
    pop es
    xor ax, ax                  ; the WHOLE register, at the same two bytes:
    cld                         ; the zero is wanted below as well
    mov di, drv_owner           ; every class's services FORGOTTEN: drv_owner
    mov cx, drv_cfg + CFG_NB - drv_owner ; and the drv_svc copies are one run
    rep stosb                   ; of .bss with drv_cfg (the %ifs beside them),
                                ; and drv_fptr's segment halves ship as 0 in
                                ; .text. This was drv_svc_clear_all, a loop
                                ; of five far calls to drv_svc_clear through
                                ; a thunk that existed for it alone (kernel
                                ; size pass 9: -4 resident, -12 .ovl). The
                                ; SETTINGS start empty in the same run, stated
                                ; rather than assumed: a driver blob is one
                                ; a driver would be entitled to believe
                                ; (SPEC.md 51.9), and a key a SYSTEM.CFG has
                                ; no record for and _map does not seed - 'VC',
                                ; 'FD' - must read 0 (.bss arrives zero, and
                                ; a restart reloads it - SPEC.md 39.28)
    pop es
    pop di
    xor cx, cx                  ; nothing is loaded on a cold boot, and .bss
    mov bx, drv_tab             ; is not what these live in - clear the three
.next:                          ; per-load words the table ships non-zero.
    mov [bx+DRVR_SEG], ax       ; `mov word [bx+d8],0` is five bytes and
    mov [bx+DRVR_PARA], ax        ; `mov [bx+d8],ax` is three
    mov [bx+DRVR_ENT], ax
    add bx, DRVR_SIZE
    inc cx
    cmp cx, DRV_MAX
    jb .next
    pop cx
    pop bx
    pop ax
    retf

; -----------------------------------------------------------------------------
; drv_cls_fp / drv_cls_svc - one class's publication slot (module internal)
; in:  AL = class (1..DRVC_MAX)
; out: drv_cls_fp:  DI = &drv_fptr for that class
;      drv_cls_svc: ES:DI = that class's PUBLISHED SERVICE TABLE - the
;      driver's own, IN PLACE in its segment (ES = [drv_fsegN], a selector on
;      kern_mega, FFFFh for a driver in the HMA), or for class 1 the kernel's
;      copy, drv_svc (ES = DS = KERNEL_SEG)
;      CF = 1 if the class is out of range, and drv_cls_svc ALSO refuses a
;      class with no table published: nothing attached, DRVC_RETIRED3, and
;      DRVC_POINT, which has an fptr and an owner and no table (USBMOUSE.DRV,
;      SPEC.md 9.12.5.4). DI and ES are NOT defined on a refusal -
;      every caller tests CF, and tests/unit/t_clscf.py fails the build on one
;      that does not (docs/plans/LAST-DROP-BYTES.md 7.7.8).
; clobbers: DI (the output), drv_cls_svc ES as well, flags
;
; IN PLACE SINCE KERNEL SIZE PASS 19 (histsys-7): there was a 36-byte copy
; per class, seven of them - 252 bytes of .bss that were mostly zeros, DSV_*
; being the union of every class's cells - and only the SOUND copy is read on
; a path that cannot point a segment register somewhere first (snd_tick,
; inside IRQ0). Every other class keeps the OFFSET DRVV_ATTACH answered,
; drv_svco, and is read through its segment. No length test: every driver
; DRV_VER admits carries the whole table (DSV_FLOOR, D4), and a driver keeps
; it where it said until its detach (drivers/os88drv.inc).
; -----------------------------------------------------------------------------
section .cold                   ; ...and back to resident cold code
drv_cls_fp_x:
    call drv_cls_idx            ; DI = class-1, CF set if bad - and DI is
    jc .out                     ; ALREADY 0 on that path, and CF already 1
    shl di, 1
    shl di, 1                   ; * DRV_FPSZ
    add di, drv_fptr            ; ...whose CF = 0 is the answer: no carry out
.out:                           ; of a .text offset. NO AX BANK - drv_cls_idx
    ret                         ; does not touch AX (kernel size pass 9)

drv_cls_svc_x:
    call drv_cls_idx            ; ...same: CF = 1 on a refusal
    jc .out
    shl di, 1                   ; DI = (class-1) * 2, and ZF = 1 for class 1,
    jz .snd                     ; whose table is the kernel's copy (CF = 0)
    cmp word [di+drv_owner], 1  ; nobody published - drv_release clears the
    jc .out                     ; owner and leaves the offset - borrows
    shl di, 1
    mov es, [di+drv_fptr+2]     ; the driver's segment...
    shr di, 1
    mov di, [di+drv_svco]       ; ...and the offset, 0 for DRVC_POINT,
    cmp di, 1                   ; which publishes no table: it borrows
.out:                           ; exactly then, and CF is the answer
    ret
.snd:
    push ds
    pop es
    mov di, drv_svc             ; (a mov writes no flag: CF = 0 from the shl)
    ret

; drv_cls_idx - AL = class -> DI = class-1, CF=1 if out of range (internal)
drv_cls_idx:
    mov di, ax                  ; AH is the caller's and must never reach the
    and di, 0x00FF              ; index, so zero-extend AL by hand
    dec di                      ; ...and class 0 wraps to FFFF, so ONE unsigned
    cmp di, DRVC_MAX            ; compare is both range tests: CF = 1 iff the
    cmc                         ; index is 0..DRVC_MAX-1, complemented into
    jnc .ret                    ; the answer (kernel size pass 17, -3)
    xor di, di                  ; ...and load-bearing: drv_cls_fp_x and
    stc                         ; drv_cls_svc_x both publish "CF = 1 and DI =
.ret:                           ; 0 if the class is out of range" and neither
    ret                         ; has a .bad tail of its own

; -----------------------------------------------------------------------------
; drv_owns_seg - is BX the image segment of a driver that is loaded RIGHT NOW?
; in:  BX = a claim's owner word
; out: CF = 0 yes (a loaded driver's segment), CF = 1 no
; clobbers: nothing else (flags)
;
; The Task Manager's question, and only its question (SPEC.md 50.5/51.3). A
; driver's IMAGE is claimed under MEM_K_DRV and so is counted with the
; kernel's own tags; the bulk buffers the driver then claims for itself are
; owned by the segment it runs in, exactly as a package's data claims are
; owned by its region - because mem_own answers with ES either way and the
; driver has no instance to name instead.
;
; That left them billed to NOBODY: not a 0xFFxx tag, not an instance slot, so
; every per-row column skipped them while the HEAP and RAM totals counted them
; correctly. On a 128KB machine with a Sound Blaster the effect was 32KB of
; heap - the DMA buffer - visible in the totals and in the map's bands, and
; attributable to no row in the list. This is what closes that hole.
;
; A zero owner word can never match, because DRVR_SEG is 0 exactly when the
; row is not loaded, and the test skips those rows.
; -----------------------------------------------------------------------------
; drv_pub_seg - is BX the segment of a driver whose services are PUBLISHED?
; in:  BX = a segment
; out: CF = 0 yes (some class's publication slot names it), CF = 1 no
; clobbers: nothing else (flags)
;
; drv_owns_seg's stricter sibling, and the spawn fence (SPEC.md 51.7): loaded
; is not enough, because drv_publish arms a slot only after DRVV_ATTACH
; returns and a worker spawned from inside attach would outlive a refusal.
drv_pub_seg:
    call kentc_di
    mov al, 1
.scan:
    call drv_cls_fp_x           ; (AX survives it)
    jc .next
    mov cx, [di+2]
    jcxz .next                  ; (kernel size pass 17, -2: `or cx, cx / jz`)
    cmp cx, bx
    je .out                     ; ...equal, so CF = 0 already: the answer
.next:
    inc al
    cmp al, DRVC_MAX
    jbe .scan
    stc
.out:
    jmp kretc_di

drv_owns_seg_x:
    push ax
    push bx                     ; BX is banked because the second pass BELOW
    push cx                     ; rewrites it, and this is an input-only
    push si                     ; register to every caller
    call drv_row_ix_of          ; the drv_tab walk - which answers the ROW as
    jnc .out                    ; well, and this caller does not want it
    call mem_owner_of_x           ; SPEC.md 52.11.6: not a driver image itself -
    jc .out                     ; is it a claim OWNED by one? A driver's SECOND
    call drv_row_ix_of          ; image (52.11) is exactly that, and it is not
.out:                           ; in drv_tab by design. ONE level, like
    pop si                      ; mem_own_drv's
    jmp kretc_cx

; -----------------------------------------------------------------------------
; drv_status - the sentence describing one row's state right now
; in:  BX = row ptr
; out: SI -> a NUL string
; clobbers: SI (the output), flags
;
; ONE answer, so the Control Panel's caption and the boot notice can never
; disagree with the checkbox next to them. It is derived and not stored,
; because two of the three cases are: "loaded" is DRVR_SEG, and "not loaded,
; nothing went wrong" is the absence of both. Only a FAILURE has a stored
; code, which is the only one of the three that could not be re-derived.
; -----------------------------------------------------------------------------
section .modu                   ; CTRL.DRV's image (SPEC.md 2.8): the Drivers
                                ; page is this routine's only caller, twice,
                                ; and the page is `.modc` on BOTH builds. It
                                ; calls NOTHING out - every operand is either a
                                ; register or DS-relative kernel data, and DS
                                ; is still KERNEL_SEG inside an image - so it
                                ; takes no shim with it and the whole 40 bytes
                                ; leave `.cold` rather than a net share of it.
                                ; The strings are this image's own (.modu):
                                ; drv_errstg reads them `cs:` and STAGES them
                                ; into cp_sbuf, which is the address it
                                ; answers (SPEC.md 2.8.6).
drv_status_x:
    push ax
    mov al, [bx+DRVR_ERR]       ; A REPORTED REASON OUTRANKS 'Loaded', which is
    cmp al, DRVE_NERR           ; the one thing that changed here: a driver can
    jae .noerr                  ; now be up AND have said something went wrong
    or al, al                   ; (DRVE_TWICE, banked by drv_attach off the
    jnz .say                    ; DRVV_READY call), and 'Loaded' would be true
.noerr:                         ; and useless. Nothing else reaches that state
    mov al, DRVE_OK             ; - every success path stores DRVE_OK - so no
    cmp word [bx+DRVR_SEG], 0   ; existing row's caption moves. A code from a
    jne .say                    ; future version still says nothing rather
    mov al, DRVE_NERR           ; than indexing past the table: 'Not loaded'
.say:
    call drv_errstg
    pop ax
    ret

; -----------------------------------------------------------------------------
; drv_errstg - a DRVE_* code's words, STAGED (SPEC.md 51.3, 2.8.6)
; in:  AL = DRVE_OK .. DRVE_NERR (the last is 'Not loaded', drv_status's)
; out: SI -> cp_sbuf, the words with DRVE_DISK's drive letter in place
; clobbers: SI (the output), flags
;
; The strings are the image's, so they are staged like every page string;
; the letter is the boot volume's, which dsk_bootltr stamps into the resident
; cp_s_nodrv at boot (SPEC.md 52.10.3), and is copied in here - the image is
; loaded long after that stamp and could not have taken it.
; -----------------------------------------------------------------------------
drv_errstg:
    push ax
    CPSTAGEN drv_errstr         ; SI = cp_sbuf (ctrl.inc; it spends AX)
    pop ax
    cmp al, DRVE_DISK
    jne .out
    push ax
    mov ax, [cp_s_nodrv]        ; 'A:' - letter and colon
    mov [cp_sbuf + DRV_E1L], ax
    pop ax
.out:
    ret

drv_errstr:                     ; DRVE_* -> what the user is told
    dw drv_e0, drv_e1, drv_e2, drv_e3, drv_e4, drv_e5, drv_e6, drv_e7
    dw drv_e8
    dw drv_s_off                ; [DRVE_NERR]: what a row that never failed
                                ; and is not up says instead (drv_status)
TOASTSTR drv_e0, 'Loaded'
TOASTSTR drv_s_off, 'Not loaded'
TOASTSTR drv_e1, 'No system disk in A:' ; the letter is copied in at staging
DRV_E1L equ 18                  ; ...here (SPEC.md 52.10.3): this is the
                                ; string an installed machine showed as "No
                                ; system disk in A:" about a driver on C:
TOASTSTR drv_e2, 'Not on the system disk'
TOASTSTR drv_e3, 'Not a valid driver'
TOASTSTR drv_e4, 'Not enough memory'
TOASTSTR drv_e5, 'No hardware found'
TOASTSTR drv_e6, 'Port or IRQ in use'
TOASTSTR drv_e7, 'Attached twice (bug)' ; 20 chars, drv_e1's width - the widest
TOASTSTR drv_e8, 'Nothing to mount'     ; DRVE_NOVOL (SPEC.md 51.3.2)
DRV_E1LEN equ drv_e2 - drv_e1
%if DRV_E1LEN != DRV_E1L + 3 || DRVE_DISK != 1
%error "driver: DRV_E1L must index the DRVE_DISK string's drive letter"
%endif
section .cold


; -----------------------------------------------------------------------------
; osapi_drv_classk_x - WHAT ONE CLASS IS HOLDING, in KB (SPEC.md 51.12)
; in:  AL = a DRVC_* class
; out: CF = 0, AX = the KB the loaded drivers of that class hold; CF = 1 with
;      AX = 0 - nothing of that class is loaded
; clobbers: AX (the output), flags. A SLOT: everything else is kept
;
; The Drivers page has priced a driver since drv_memk was written (SPEC.md
; 51.2.4), and it prices it PER ROW because that is what it draws. The
; question a PACKAGE asks is the other one - "what would I get back if this
; class went away", which DOS's memory page puts on screen beside a
; checkbox that makes it happen (SPEC.md 96.32.3) - and that is per CLASS,
; because OSAPI_DRV_SUSPEND's mask is per class.
;
; It answers the loaded rows and not the table, so it is BOTH halves of what
; the caller needs: CF is the greying predicate (SPEC.md 47 rule 5 - grey a
; fact) and AX is the figure beside it, out of one walk. A class with a row
; that is present and not loaded answers CF=1, which is the truth the
; checkbox wants: there is nothing to unmount and nothing to get back.
;
; **IT WEIGHS THE HEAP AND NOT drv_memk** (SPEC.md 51.12.2): a driver's IMAGE
; is owned by MEM_K_DRV, so it is named by its own base and DRVR_PARA is the KB
; drv_load claimed for it; everything the driver then claims for ITSELF
; carries that base as its owner word (mem_own's `mov bx, es`), which is
; exactly what mem_owned_kb sums. Two lookups a row, no probe, and nothing
; that can drift.
;
; **THE ANSWER IS ITS OWN PREDICATE**, which is where the count went (SPEC.md
; 51.12.3). `CX = how many rows answered` was published, returned and read by
; nobody, and it was carried only to reach `jcxz` - so the refusal is
; `cmp ax, 1` instead: CF = 1 exactly when AX = 0, and AX = 0 exactly when no
; row of the class is loaded, because drv_load writes DRVR_SEG and DRVR_PARA
; together, a driver image is never empty (drv_load's own `cmp ax,
; DRV_HDR_SZ / jb .bad`) and .row rounds its paragraphs UP to the KB. Four
; bytes for eight, and one fewer
; register in the contract. **NOT where an image has left the heap**: kern_big's
; %1_hma and kern_mega's drv_hi_move both zero DRVR_PARA on a loaded row, so
; the KB can be 0 for a class that is up. kern_mega counts rows for that
; (below); kern_big, which assembles the `cmp ax, 1`, answers CF = 1 there.
; -----------------------------------------------------------------------------
osapi_drv_classk_x:
    push bx
    push dx
    push si
%ifdef KERN_MEGA
    push cx                     ; CX = the rows that answered (see below)
    xor cx, cx
%endif
    mov dl, al                  ; DL = the class asked for
    xor dh, dh                  ; DH = the row index
    xor si, si                  ; SI = the KB so far
.row:
    mov al, dh
    call drv_row_x              ; BX = the row (AL preserved)
    cmp word [bx+DRVR_SEG], 0
    je .next                    ; not loaded: it holds nothing
    cmp [bx+DRVR_CLASS], dl     ; ...and the compare is against the ROW rather
    jne .next                   ; than a register, DL being the only bank here
%ifdef KERN_MEGA
    inc cx
%endif
    mov ax, [bx+DRVR_PARA]      ; the image drv_load claimed, in paragraphs
    add ax, 63                  ; and ROUNDED UP to the KB (EMS.DRV is
                                ; under one: truncated, a
                                ; loaded class would answer 0, which is "not
                                ; loaded")...
    mov bx, [bx+DRVR_SEG]       ; ...and everything that names it as owner,
    call mem_owned_kba          ; summed with it in paragraphs before the one
    add si, ax                  ; shift. BX is the row pointer and this spends
                                ; it, which costs nothing: .row rebuilds it
.next:
    inc dh
    cmp dh, DRV_MAX
    jb .row
    mov ax, si
%ifdef KERN_MEGA
    ; **NOT `cmp ax, 1` HERE**: drv_hi_move puts a driver's image above 1MB
    ; and zeroes its DRVR_PARA ("no heap held"), and its claims follow it into
    ; the pool - so a LOADED class could weigh 0 conventional KB and answer
    ; "nothing of that class is loaded". INSTALL's network check
    ; (in_netck) read ETHER.DRV as absent and never asked the network
    ; (KERN-MEGA-PLAN 14.88). The predicate is the rows; AX the KB, 0 or not
    cmp cx, 1                   ; CF = 1 iff no row of the class is loaded
    pop cx
%else
    cmp ax, 1                   ; CF = 1 iff AX = 0 - see the header
%endif
    pop si
    pop dx
    pop bx
    retf

; -----------------------------------------------------------------------------
; osapi_drv_use_x - OSAPI_DRV_USE (SPEC.md 117.3): the Drivers page's tick, as
; a door a package can open
; in:  AL = a DRVC_* class, AH = DRVU_UP (0) / DRVU_DONE (1); the UI task, in
;      a callback (gfx lock HELD)
; out: UP - CF = 0 the class's driver is up (or was); CF = 1, AX = the DRVE_*
;      its row banked. DONE - CF = 0. Every register but AX preserved
;
; UP IS THE TICK'S CODE AND NOT A COPY OF IT. The attach half of a load lives
; in the images that load drivers (kernel size pass 13), so the cell brings
; CTRL.DRV in and calls its CPE_DRVUP, which is cdl_load - the very routine
; cp_drv_click runs - and then gives CTRL.DRV back unless a Control Panel is
; open: cpf_shutdown's three lines. It loads and RECORDS NOTHING: no want, no
; answer, no SYSTEM.CFG staged, because the user never answered the Drivers
; page and a door that wrote an answer for them is the kernel guessing (51.3).
;
; DONE is the Control Panel's close, sent when there IS no Control Panel:
; drv_cp_closed_x itself, so every loaded driver hears DSV_CPCLOSE exactly as
; it would at a close - for HDD.DRV that is hd_tool_reap, HDDTOOL.DRV's ~19KB
; back. With a panel open it is skipped: that panel's own close will send it,
; and until then "the panel has closed" would be untrue.
; -----------------------------------------------------------------------------
osapi_drv_use_x:
    call kentc_bp               ; KENT: push ax..bp - and the answer is
    cmp ah, DRVU_DONE           ; written over the banked AX at .out
    je .done
    ja .call
    call cpf_need               ; CTRL.DRV resident, or CF = 1 because it
    jnc .up                     ; could not be read
    mov ax, DRVE_DISK
    jmp short .out
.up:
    call far [CPFP + CPE_DRVUP*4]   ; CF, AX = the row's DRVE_*
    pushf
    push ax
    call cp_unpin               ; ...unless an open panel still owns CTRL.DRV
    pop ax
    popf
    jmp short .out
.done:
    call cp_live
    jnc .ok
    call drv_cp_closed          ; the panel close's own notifier, near
.ok:
    xor ax, ax                  ; (CF = 0)
    jmp short .out
.call:                          ; CALL: OSAPI_DRV_CALL_AT ASKED AS THE MACHINE
    mov ax, [snd_inst]          ; (SPEC.md 51.2.3) - drv_call's bracket, which
    push ax                     ; the package door does not take: a door verb
    cmp ah, [sch_cur]           ; of SOUND.DRV's or the sockets' may answer
    jne .asis                   ; FOR the caller, so the door stays as it is
    call drv_nostamp            ; and the caller who wants a driver to act as
.asis:                          ; the machine - file names, the system volume -
    call KERNEL_SEG:apic_drv_call_at    ; asks here. Only the task that SET the
    pop word [snd_inst]         ; stamp clears it: a worker's inst_caller
                                ; already answers its own instance, and
                                ; clearing a callback's stamp under it is a
                                ; race (snd_disp_set's own reason). BX, CX,
                                ; DX, SI, DI and ES reach the driver as the
                                ; caller left them; `pop` writes no flag
.out:
    mov bp, sp                  ; THE ANSWER OVER THE BANKED AX - KENT's frame
    mov [bp+12], ax             ; is [bp][di][si][dx][cx][bx][ax] - and the
    jmp kretfc_bp               ; ladder pops it back with CF untouched

; cp_unpin - give CTRL.DRV back unless an open Control Panel still owns it:
; cpf_shutdown's tail and OSAPI_DRV_USE's UP, written once. Spends AL, DI and
; the flags. cp_live - CF = 0 a Control Panel is open, DI = its instance
; record; spends AL. FIVE sites asked that question in seven bytes each; it is
; three now (kernel size pass 14: they were drv_use_panel and four copies)
cp_unpin:
    call cp_live
    jnc cp_live.ret             ; an open panel still owns the image
    mov al, MOD_CTRL
    jmp mod_drop
cp_live:
    mov al, KIND_CTRL
    KDOOR inst_find_kind
.ret:
    ret

; -----------------------------------------------------------------------------
; drv_row - row index to row pointer (module internal)
; in:  AL = row index
; out: BX = drv_tab + index*DRVR_SIZE
; clobbers: nothing else (flags)
; -----------------------------------------------------------------------------
drv_row_x:
    push ax
    mov ah, DRVR_SIZE           ; the BYTE multiply: AX = AL * DRVR_SIZE and
    mul ah                      ; nothing else written, so CX needs no bank
    add ax, drv_tab             ; and no shift count is loaded (kernel size
    xchg bx, ax                 ; pass 10, -5) - and the xchg hands the old BX
    pop ax                      ; to the pop that throws it away
    ret

; -----------------------------------------------------------------------------
; drv_nostamp - "the DRIVER is asking, not the app that happened to be
;               dispatching" (SPEC.md 51.2.3)
; in:  nothing
; out: nothing (every register preserved)
; clobbers: flags
;
; A driver is not an instance. inst_caller answers with the dispatched
; callback's stamp, though, and the kernel enters a driver from inside one:
; ticking a row on the Drivers page is a Control Panel CLICK, so DRVV_READY -
; and every API cell the driver calls from it - was answered as the CONTROL
; PANEL. That is a lie in the one direction that costs a disk: osapi_file_here
; then reports where the PANEL thinks it is standing rather than where the
; machine is, and drv_load has just stood the machine on the system volume
; precisely so the driver can read from it (SPEC.md 51.2.2/52.11).
;
; So the stamp is cleared for the length of the call, which is what makes
; osapi_file_here's own sentence - "a caller with no instance behind it, the
; kernel, a driver, gets the machine's own position" - true rather than
; merely intended. The caller banks [snd_inst] and puts it back, which is
; ui_task's and loader_run's bracket (SPEC.md 34.3), so nested dispatches
; unwind correctly: a driver's page click that repaints a package's window
; restores that package's stamp on the way out.
;
; DI is saved because it is snd_disp_set's argument AND drv_cp_call's (the
; pane's left edge), and this routine is documented to preserve everything.
; -----------------------------------------------------------------------------
drv_nostamp:
    push di
    xor di, di                  ; 0 = no instance record, which snd_disp_set
    KDOOR snd_disp_set               ; stores as 0xFF - inst_caller's "the
                                ; kernel". FAR, because this module is .cold
                                ; and snd.inc is resident (SPEC.md 2.6)
    pop di
    ret

; -----------------------------------------------------------------------------
; drv_call - call into a loaded driver (SPEC.md 51.2)
; in:  BX = row ptr (loaded), BP = the near offset in ITS segment, every
;      other register = that proc's own arguments
; out: whatever it returns, CF included
; clobbers: BP (it is the input); DS and ES are restored
;
; wm_pkgcall's shape, and for wm_pkgcall's reasons: DS becomes the driver's
; segment, ES is pointed at KERNEL_SEG (everything the kernel hands it lives
; there), and the far call lands on the three-byte dispatcher inside the
; driver's own header. The far pointer comes out of the ROW, so this is
; re-entrant across drivers, and clearing DRVR_SEG disarms it.
;
; The stamp comes off for the duration (SPEC.md 51.2.3). `pop word [mem]`
; touches no flag, so CF still comes back out of the driver.
;
; **THE STAMP IS PUSHED FIRST AND POPPED LAST, BECAUSE `pop word [mem]` GOES
; THROUGH DS AND DS IS THE DRIVER'S UNTIL `pop ds` RUNS** (SPEC.md 51.2.4).
; It used to sit inside the pair, so the restore wrote `[snd_inst]`'s offset
; into the DRIVER'S segment: two bytes 0xD5F9 past the driver's base, which
; on a 640KB machine is past the top of the heap and lands in the VGA
; framebuffer - a 16px black run on one scan line of the desktop, redrawn on
; every dispatch. On the two mono adapters the same address is the unused
; hole below B000 and nothing shows at all, which is why it was reported as
; a VGA defect; on a smaller machine it is two bytes of somebody else's claim
; and shows as nothing until it shows as something else entirely. The stamp
; was not restored either, so every sound grant after a driver call was
; attributed to the kernel. loader.inc's package entry is the shape that was
; always right: restore the segment, THEN the word.
; -----------------------------------------------------------------------------
drv_call_ent:                   ; ...and the same thing for a caller that has
    mov bp, [bx+DRVR_ENT]       ; the ROW and not the entry proc: drv_unload_x,
                                ; drv_cp_closed's THMPAL leg and blank.inc's
                                ; ss_call. It FALLS THROUGH; drv_nostamp above
                                ; ends in a `ret` and does not reach here.
                                ; drv_call's own NASM locals are all below its
                                ; label, so nothing is re-parented. DRV_ATTACH's
                                ; %1_call loads BP itself and enters at drv_call
                                ; through its image's hop, as do hiber.inc,
                                ; vidext.inc, vmmouse.inc, xmem.inc and
                                ; drv_dlg_done_x (which passes [drv_dlg_cb]
                                ; in BP)
drv_call:
    cmp bx, drv_tab             ; ...AND BX MUST BE A ROW AT ALL. This one is
    jb .stray                   ; checked FIRST and on BX itself, because it is
    cmp bx, drv_tab + DRV_CALLMAX * DRVR_SIZE   ; the only test here that does not
    jb .row                     ; go through DS - and DS is exactly what cannot
                                ; be trusted when this fires. Measured in the
                                ; field chase: drv_call entered with BX = 0x157D
                                ; and DS = 0x007C, so the row read below was a
                                ; garbage segment out of a garbage address, and
                                ; the far call went into zeroed memory
                                ; (docs/plans/completed/DUAL-DISPLAY-VGA.md 8(11)). A range test
                                ; on BX turns that into a refusal whatever DS
                                ; holds. It does not FIX the caller - something
                                ; is violating SPEC.md 2.6's "DS still
                                ; KERNEL_SEG" on the way into .cold - it stops
                                ; the kernel executing zeros because of it
.stray:
%ifdef KERN_BIG
 %ifndef KERN_MEGA              ; (kern_mega has no xm_row: its pool is its own)
    cmp bx, xm_row              ; **...AND drv_tab IS NOT THE WHOLE LIST OF
    je .row                     ; LEGITIMATE ROWS** (SPEC.md 41.12.5). xm_row
 %endif
    cmp bx, ss_row              ; ...and ss_row is the SECOND (SPEC.md 79.2),
    jne .none                   ; which is why this is a list and not a pair of
                                ; compares somebody has to remember to widen
                                ; (`je .row / jmp short .none`, kernel size
                                ; pass 21: -2 - and .row is the next line)
%else
    jmp short .none
%endif
                                ; (THMPAL.DRV's thmv_row, the third, sits one
                                ; row past drv_tab instead, inside the range
                                ; test above - SPEC.md 76.14.14)
                                ; xm_row is a DRVR_-shaped record with no drv_tab
                                ; entry by design - no Drivers tick, no
                                ; publication slot, drv_load_at's whole reason
                                ; for existing - so the range test above
                                ; refused the ONE call that reaches it and
                                ; XMEM.DRV was loaded, refused and freed on
                                ; every machine that had a store. The guard
                                ; and the caller landed one PR apart and the
                                ; failure is SILENT by contract (41.12.4), so
                                ; nothing said so: the Task Manager's XMS line
                                ; simply read 0 for ever.
                                ;
                                ; It names the row rather than widening the
                                ; range, because the guard's strength is that
                                ; it is exact - a range grown to cover this
                                ; would cover 40KB of unrelated .text with it
.row:
    cmp word [bx+DRVR_SEG], 0   ; NOT LOADED IS A REFUSAL, NOT A FAR CALL
    jne .go                     ; (SPEC.md 51.2). DRVR_SEG's own declaration
.none:                          ; says "0 = not loaded" and this read it
    xor ax, ax                  ; straight past that into `call far`, so a row
    stc                         ; nothing had attached to sent the CPU to
    ret                         ; 0000:0000 - and a bad BX to somewhere worse.
                                ; 0000:0000 - or to whatever a detached row
                                ; left behind. It executes zeros from there,
                                ; scribbling memory as it goes, and the machine
                                ; dies somewhere unrelated: caught in the field
                                ; as a reboot, because one of the bytes the
                                ; wild run happened to write was ui_rebootq
                                ; (docs/plans/completed/DUAL-DISPLAY-VGA.md 8(11)).
                                ;
                                ; CF = 1 with AX = 0 is drv_svc_call's own
                                ; "nothing publishes it", so the answer a
                                ; caller gets for an absent driver is the same
                                ; whichever door it came in by. BX is a kernel
                                ; offset and DS is KERNEL_SEG at entry - ES is
                                ; not yet, which is why this reads through DS
                                ; and the body below reads through ES.
.go:
    push word [bx+DRVR_SEG]     ; ...read while DS still names the kernel
    call drv_stamped            ; the far call, stamp off, segment popped
    ret

; -----------------------------------------------------------------------------
; drv_stamped - the far call into a driver, with the stamp off for its length
; in:  the DRIVER'S SEGMENT pushed by the caller just before the call; BP =
;      the near proc in it; DS = KERNEL_SEG; every other register is the
;      proc's own arguments
; out: whatever the proc returns, CF included; the segment word is gone
;      (`ret 2`); DS and ES the caller's
;
; drv_call, drv_fs_call and drv_cp_call were three copies of this body that
; differed only in where they read the segment - a row, a fixed pair, a
; pointer in SI - and none of them could take it in a register, because every
; general register is an argument to some driver ABI (drv_svc_call's banner
; has the history). So the SEGMENT comes on the stack, which is per task and
; so re-entrant where a staged word is not, and it is read through BP banked
; for three instructions. The far target is drv_pkg_disp's synthesised frame:
; every row's offset half is PKG_DISP and DS already holds the segment half,
; so nothing names a far pointer at all (kernel size pass 9).
;
; The stamp is pushed FIRST and popped LAST for drv_call's reason above:
; `pop word [mem]` goes through DS, and DS is the driver's until `pop ds`
; (SPEC.md 51.2.4). ES = KERNEL_SEG is taken from DS and NOT from CS: this
; module is .cold, and CS is COLD_SEG there (SPEC.md 2.6 rule 2). Pop, mov
; and `ret 2` write no flag, so the driver's CF is the answer.
; -----------------------------------------------------------------------------
drv_stamped:
    ; STKBALANCE-NET: -1 - `ret 2` takes the segment word its caller pushed
    push word [snd_inst]
    push ds
    push es
    call drv_nostamp            ; ...and it preserves DS, which the next two
    push ds                     ; lines depend on
    pop es
    push bp
    mov bp, sp                  ; [bp] BP, +2 ES, +4 DS, +6 the stamp,
    mov ds, [bp+10]             ; +8 the return, +10 THE SEGMENT (SS-relative,
    pop bp                      ; which is where it is); BP the proc again
    call wm_nest_pushd          ; SPEC.md 66.6.3
    call KERNEL_SEG:drv_pkg_disp    ; -> DS:PKG_DISP, back here
    pop es
    pop ds                      ; DS names the kernel again, which is what
    call wm_nest_pop            ; the pop reads, so it needs no segment of
    pop word [snd_inst]         ; its own; and the stamp lands in the kernel
    ret 2

; -----------------------------------------------------------------------------
; drv_svc_call - dispatch one of the published service procs
; in:  BP = the published near offset (0 = nothing publishes it), every other
;      register = that proc's own arguments
; out: CF = 1 and AX = 0 when nothing publishes it; else whatever it returns
; clobbers: BP; DS and ES restored
;
; The one place that turns "a service exists" into a far call, so each API
; slot and snd_tick stay one test and one jump.
;
; **It takes NO GENERAL REGISTER, and that is a contract, not a convenience.**
; Every one of them is an argument to something in the sound ABI (SPEC.md
; 34.2/34.5) - AL the verb, AH a handle, BX the FM frequency or the caller's
; segment, CX a length, DH the requesting instance, DX a rate, SI and DI the
; two ends of a staging copy. This routine ate two of them in turn before the
; gate packages caught it: the driver ROW in BX, which silently became the FM
; frequency (every note refused, while tones - which pass AX - worked
; perfectly), and then the service SELECTOR in DI, which silently became the
; staging destination (every verb-5/6 copy refused as out of range). So the
; far pointer lives in memory and the selector arrives in BP, which nothing
; in the ABI uses and which this routine is documented to clobber anyway.
; -----------------------------------------------------------------------------
drv_svc_call_x:
    or bp, bp
    jz .none
    cmp word [drv_fseg], 0
    je .none
    push ds
    push es
    push ds
    pop es                      ; ES = KERNEL_SEG: what the driver reads the
    mov ds, [es:drv_fseg]       ; things it was handed through
    call wm_nest_pushd          ; SPEC.md 66.6.3
%ifdef KERN_MEGA
    MEGA_PCALLC .pcf            ; the CODE alias (kernel/mega.inc), at .pcf
%else
    call far [es:drv_fptr]
%endif
    pop es
    pop ds                      ; ...and DS names the kernel again, which is
    call wm_nest_pop            ; the segment the pop reads
    retf
%ifdef KERN_MEGA
.pcf:                           ; (MEGA_PCALLC's frame half, behind the exit
    MEGA_PCFRAME [es:drv_fptr], [es:drv_fseg] ; above: fix8088, D3b)
%endif
.none:                          ; ITS OWN REFUSAL, not drv_svc_none's (SPEC.md
    xor ax, ax                  ; 2.6.1.1). This body is FAR-entered - the
    stc                         ; thunk in .text far-calls it - and the shared
    retf                        ; tail is a near `ret`, because drv_fs_call
                                ; and drv_blk_call_x are near-called. Four
                                ; bytes here, or a refusal returns to the
                                ; caller's OFFSET with CS still COLD_SEG: a
                                ; wild jump, taken with the graphics lock
                                ; held, on any OSAPI_SND_FM with no sound
                                ; driver loaded

; -----------------------------------------------------------------------------
; drv_blk_call - the same, for the DRVC_DISK publication slot
; in / out: exactly drv_svc_call's, on the disk class's far pointer
;
; A SECOND BODY rather than a class argument, and that is the register
; contract above taken seriously: the disk ABI (SPEC.md 51.8) spends AL, AH,
; BX, CX, DX and SI on the transfer itself, so there is no register left to
; say which class this is.
;
; SO THE CLASS ARRIVES IN MEMORY, in [drv_blkcls], written by dsk_xfer out of
; the volume row while BX still points at it. It was drv_fptr2/drv_fseg2 -
; the DISK class - named outright, which is right while one class serves
; blocks and silently wrong the moment two do: a network volume's sectors
; would have gone to the hard-disk driver (docs/plans/completed/NET-PLAN.md 2.1).
; -----------------------------------------------------------------------------
drv_blk_call_x:
    or bp, bp
    jz drv_svc_none
    push di
    push ax
    mov al, [drv_blkcls]
    call drv_cls_fp_x             ; DI = &drv_fptr for that class
    jc .none
%ifdef HMA_DRV
    mov ax, [di]                ; ...and the offset, which is not PKG_DISP for
    mov [drv_blkfp], ax         ; a driver in the HMA (drv_publish): through
%endif                          ; AX, spent and banked (kern_mega size pass 3,
                                ; -1 against a push / pop)
    mov di, [di+2]              ; ...of which only the SEGMENT varies: the
    or di, di                   ; offset is always PKG_DISP, the three-byte
    jz .none                    ; dispatcher, and BP is the near proc it calls
    mov [drv_blkseg], di        ; stage it where a far call can reach it
    pop ax
    pop di
    push ds
    push es
    push ds
    pop es
    mov ds, [es:drv_blkseg]
    call wm_nest_pushd          ; SPEC.md 66.6.3
%ifdef KERN_MEGA
    MEGA_PCALLC .pcf            ; the CODE alias (mega.inc), at .pcf
%else
    call far [es:drv_blkfp]
%endif
    pop es
    pop ds                      ; ...and DS names the kernel again, which is
    jmp wm_nest_pop             ; the segment the pop reads
%ifdef KERN_MEGA
.pcf:                           ; (MEGA_PCALLC's frame half, behind the jmp
    MEGA_PCFRAME [es:drv_blkfp], [es:drv_blkseg] ; above: fix8088, D3b)
%endif
.none:
    pop ax
    pop di                      ; ...and FALLS INTO drv_svc_none: the next
.fall:                          ; .cold bytes, past the .text data below
section .text                   ; DATA, so back to the kernel segment
                                ; (SPEC.md 2.6 rule 1)


; The staged far pointer drv_blk_call assembles per call. Adjacent and in this
; order because `call far [mem]` takes the offset from the word and the segment
; from the one after it.
                                ; (drv_blkfp and drv_blkseg are memory.inc's
                                ; now, the segment half the first word of
                                ; mem_rr_lone - kernel size pass 15)
section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own. DS is still KERNEL_SEG,
                                ; so the DATA stays in .text at every toggle


; The shared refusal, and it is the NEAR one: every routine that ends here -
; drv_fs_call and drv_blk_call_x - is near-called. drv_svc_call_x used to ride
; it too and is far-entered, so it popped two bytes of a four-byte frame and
; ran off into the cold segment; it has a `retf` of its own (SPEC.md 2.6.1.1).
; A shared epilogue belongs to every routine that jumps to it, so it can only
; serve one return kind - check how a new caller was ENTERED before adding it.
drv_svc_none:
    xor ax, ax
    stc
    ret
%if drv_svc_none - drv_blk_call_x.fall != 0
%error "driver: drv_blk_call's refusal falls into drv_svc_none, so nothing may sit between them in .cold"
%endif

; -----------------------------------------------------------------------------
; drv_fs_call - dispatch one FSV_* verb of the DRVC_FILE driver (SPEC.md 62.9)
; in:  BP = the FSV_* verb; every other register = that verb's own arguments
; out: CF = 1 and AX = 0 when no DRVC_FILE driver is published, when it
;      publishes no DSV_FS table, or when that table's cell for this verb is 0;
;      otherwise whatever the verb answers
; clobbers: BP; DS and ES restored, and every other register is the verb's
;
; A THIRD BODY beside drv_svc_call and drv_blk_call, and it NAMES ITS CLASS
; the way drv_svc_call does rather than taking one the way drv_blk_call does.
; That is not an inconsistency and the distinction is worth keeping straight:
; drv_blk_call has to be told, because TWO classes serve blocks - DRVC_DISK
; and DRVC_NET, which is the whole reason DV_CLASS exists (SPEC.md 18.7.3) -
; and exactly ONE class serves files. The day a second one does, this grows a
; [drv_fscls] written out of the volume row, not an argument: BP is the only
; register the FSV ABI leaves free and it is already the verb.
;
; THE VERB TABLE LIVES IN THE DRIVER'S SEGMENT, and that is what DSV_FS being
; a POINTER costs here (SPEC.md 62.9.1: thirteen cells would be charged to
; every machine, including the ones with no driver at all). So the cell cannot
; be read with a plain [drv_svc+DSV_*] the way every other published service
; is - it takes a segment register for one word. ES is borrowed and put
; straight back, which is what makes it safe to borrow at all: ES is an
; ARGUMENT to the verbs that move bytes, and DX:BX rather than ES:BX is only
; the BUFFER's half of that rule (SPEC.md 51.8).
; -----------------------------------------------------------------------------
%ifdef KERN_MEGA
; -----------------------------------------------------------------------------
; drv_fs_hi - drv_fs_call for a transfer verb whose buffer DX:BX is a POOL
; selector (kern_mega, KERN-MEGA-PLAN 13.6): the bytes go 512 at a time
; through LOW_SEG's dsk_secbuf, where a redirector's paragraph arithmetic is
; right. The verbs are reduced to the two chunkable ones: READ and READAT
; become READATs from the offset (0 for READ), WRITE becomes one WRITE of the
; first piece - so an empty file is still made - and APPENDs of the rest,
; APPEND becomes APPENDs. A driver missing the verb it reduces to refuses, as
; it would have for that verb. out: as the verb's own - CF and AX, and DX:AX
; the bytes for the two reads. The file layer is the UI task's (SPEC.md 20.6
; rule 7), so the state is one copy in .bss
; -----------------------------------------------------------------------------
drv_fs_hi:
    push bx
    push cx
    push si
    push di
    push bp
    mov [dfh_verb], bp
    mov [dfh_sel], dx
    mov [dfh_buf], bx
    mov [dfh_h], ax
    mov [dfh_name], si
    lea ax, [bp - FSV_WRITE]    ; [dfh_nf] = 0 exactly while a WRITE's first
    mov [dfh_nf], al            ; call is still owed (the verb's low byte
    xor ax, ax                  ; less WRITE's: 0 for WRITE, FEh/2/4 for
    mov [dfh_done], ax          ; the other three) - so the empty-file test
    mov [dfh_done+2], ax        ; below is one compare (kern_mega size pass 3)
    mov [dfh_off], ax           ; READ: from 0
    mov [dfh_off+2], ax
    cmp bp, FSV_APPEND
    jb .r32                     ; READ / WRITE: DI:CX bytes
    cmp bp, FSV_READAT
    jne .r16
    mov [dfh_off], si           ; READAT's offset is DI:SI...
    mov [dfh_off+2], di
.r16:
    xor di, di                  ; ...and APPEND / READAT count CX bytes
.r32:
    mov [dfh_rem], cx
    mov [dfh_rem+2], di
.loop:
    mov cx, 512
    cmp word [dfh_rem+2], 0
    jne .n
    cmp [dfh_rem], cx
    jae .n
    mov cx, [dfh_rem]
.n:
    or cx, cx
    jnz .go
    cmp byte [dfh_nf], 0        ; nothing left - except a WRITE's first call,
    jne .done                   ; which makes the file even when it is empty
.go:
    mov [dfh_n], cx
    mov bp, [dfh_verb]
    test bp, 4                  ; THE VERB'S BIT 2 is the read: READ (6) and
    jnz .in                     ; READAT (12) have it, WRITE (8) and APPEND
                                ; (10) do not - one test for the two
                                ; compares, here and twice below
    call .mv                    ; a write: the piece into the scratch first
                                ; (CF = 0 out of the `test`)
    mov si, [dfh_name]
    xor di, di                  ; (WRITE's DI:CX)
    cmp byte [dfh_nf], 0
    je .call                    ; WRITE's first piece is a WRITE...
    mov bp, FSV_APPEND          ; ...and every later one an APPEND
    jmp short .call
.in:
    mov bp, FSV_READAT
    mov ax, [dfh_h]
    mov si, [dfh_off]
    mov di, [dfh_off+2]
.call:
    mov dx, ss
    mov bx, dsk_secbuf
    call drv_fs_call            ; (a LOW buffer: no recursion past this)
    jc .fail
    mov byte [dfh_nf], 1        ; (no first call owed any more)
    mov cx, [dfh_n]
    test byte [dfh_verb], 4
    jz .adv                     ; a write: the whole piece went
    mov cx, ax                  ; a read: what it delivered (512 at most)
    jcxz .done
    stc                         ; ...out of the scratch into the buffer
    call .mv
.adv:
    add [dfh_buf], cx
    add [dfh_off], cx
    adc word [dfh_off+2], 0
    add [dfh_done], cx
    adc word [dfh_done+2], 0
    sub [dfh_rem], cx
    sbb word [dfh_rem+2], 0
    cmp cx, [dfh_n]
    jae .loop                   ; a short read is the file's end
.done:
    mov ax, [dfh_done]          ; the reads' DX:AX...
    mov dx, [dfh_done+2]
    test byte [dfh_verb], 4     ; (CF = 0, and mov / xor keep it so)
    jnz .ret
    xor ax, ax                  ; ...and a write's AX = 0, its DX what it
.fail:                          ; was - which a refusal answers too, CF = 1
    mov dx, [dfh_sel]
.ret:
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    ret

; .mv - CX bytes between the buffer ([dfh_sel]:[dfh_buf]) and the scratch
; (SS:dsk_secbuf): CF = 0 into the scratch (a write's), CF = 1 out of it (a
; read's). CX and AX kept; SI, DI clobbered. The two directions' copies were
; written out twice (vsp1, -7)
.mv:
    push cx
    push ds
    push es
    mov si, [dfh_buf]           ; (both words read while DS is the kernel's)
    mov di, dsk_secbuf
    push ss
    pop es
    mov ds, [dfh_sel]
    jnc .mvgo
    xchg si, di                 ; a read: the other way round - DS:SI the
    push ds                     ; scratch, ES:DI the buffer
    push es
    pop ds
    pop es
.mvgo:
    cld
    rep movsb
    pop es
    pop ds
    pop cx
    ret

section .bss
dfh_verb    resw 1
dfh_sel     resw 1
dfh_buf     resw 1
dfh_h       resw 1
dfh_name    resw 1
dfh_n       resw 1
dfh_off     resw 2
dfh_rem     resw 2
dfh_done    resw 2
dfh_nf      resb 1          ; 0 = a WRITE's first call is still owed
section .cold
%endif

drv_fs_call:
%ifdef KERN_MEGA
    cmp bp, FSV_READ            ; kern_mega: a TRANSFER verb (6 to 12: READ,
    jb .lowbuf                  ; WRITE, APPEND, READAT) whose buffer is a
    cmp bp, FSV_READAT          ; POOL selector - an OS88_HIGH package's own
    ja .lowbuf                  ; segment, an OS88_HIGHMEM claim, an
    test dl, 4                  ; OSAPI_XMEM_SEL window - is above 1MB, and
    jz .lowbuf                  ; a redirector does PARAGRAPH arithmetic on
    cmp dx, MEGA_LDT_FREE0 * 8  ; DX (RAMDISK.DRV, NET.DRV). drv_fs_hi moves
    jb .lowbuf                  ; it 512 bytes a call through dsk_secbuf -
    push es                     ; UNLESS the driver says FSCAP_SEL: it walks
    push di                     ; the offset alone and takes the selector as
    call drv_fs_seg             ; it is (HTTPFS.DRV). Through the bounce a
    je .sel                     ; READAT is one call a sector, and on a wire
    test byte [es:di+DSV_CAPS], FSCAP_SEL ; that is one GET - a connection -
.sel:                           ; a sector (SPEC.md 62.9.2.4). No driver: ZF =
    pop di
    pop es
    jnz .lowbuf                 ; 1, and drv_fs_hi's own call refuses
    jmp drv_fs_hi
.lowbuf:
%endif
    call drv_fs_has             ; the MOUNTED volume's driver, resolved per
    jc drv_svc_none             ; call (drv_fs_seg, SPEC.md 62.9.19), and this
                                ; verb in its table - asked FIRST since 62.9.19,
                                ; so an absent verb arms no busy hatch either -
                                ; and BP = the near proc, in the driver's
                                ; segment: drv_fs_has read the cell to test
                                ; it, so this no longer reads it again
                                ; (kernel size pass 12)
                                ; Nothing attached, or attached and not yet published (SPEC.md
                                ; 51.2.1: the slot is armed after DRVV_ATTACH)
    push cx                     ; **THE REDIRECTOR'S HALF OF SPEC.md 12.8.3.**
    mov cx, FPG_WARM            ; The threshold, already met: there is nothing
    call KERNEL_SEG:fpg_busy    ; to warm up to when the first verb is already
    pop cx                      ; the slowest thing in the machine, so this
                                ; site sets CX itself rather than costing the
                                ; kernel segment an entry point of its own.
                                ; A DVK_FILE volume has no sectors, so it never
                                ; reaches dsk_xfer and the choke point there
                                ; cannot see it - and everything it does is
                                ; slow: a STAT, a FIND, a directory listing
                                ; and a mount are each a round trip over a
                                ; wire that measured 3,741 bytes/second
                                ; (PERFORMANCE.md Set 39). Only FSV_READ/FSV_WRITE ever
                                ; arm a SCALE (12.8.1); the rest get the icon
                                ; and the busy hatch, which is exactly what
                                ; they can honestly claim.
                                ;
                                ; Every register and the flags are preserved,
                                ; which this site needs both ways round: BP is
                                ; the verb and SI the name on the way in, and
                                ; CF plus AX are the driver's answer on the
                                ; way out
                                ; ...and drv_fs_has above was: a table, a
                                ; verb inside its length and a
                                ; non-zero cell - or the refusal. drv_fs_has
                                ; IS that test, written once: what the two
                                ; answer must agree, or a caller that probes
                                ; and then calls would reach a cell the call
                                ; refuses (SPEC.md 62.9.1.1). An absent verb
                                ; is an ordinary answer and not a fault: a
                                ; read-only volume publishes no FSV_WRITE
                                ; **THE DRIVER IS ASKING, NOT THE APP THAT
                                ; HAPPENED TO BE DISPATCHING** (SPEC.md
                                ; 51.2.3). drv_call and drv_cp_call both
                                ; cleared the stamp and this did not, which was
                                ; not a distinction anybody made - it was an
                                ; omission, and it cost SPEC.md 62.9.10.2: a
                                ; redirector calling OSAPI_XMEM_COPY was fenced
                                ; against the block ITS OWN mount had claimed,
                                ; because the mount ran inside drv_cp_call (so
                                ; the block is the kernel's, 0xFF) and the file
                                ; verb did not (so the copy was asked for as
                                ; whichever instance was on screen). Every
                                ; stage refused, and an extended-memory RAM
                                ; disk returned somebody else's bytes.
                                ;
                                ; FIRST in and LAST out, for drv_call's reason:
                                ; the restore addresses DS and DS is the
                                ; driver's until `pop ds` (SPEC.md 51.2.4)
    push word [drv_fscur]       ; ...and drv_stamped takes it off, around a
    call drv_stamped            ; far call to the DRVC_FILE driver's segment
    ret

; -----------------------------------------------------------------------------
; drv_fs_seg - WHICH file driver: the mounted volume's (SPEC.md 62.9.19)
; out: [drv_fscur] = its driver's segment and ES:DI = its service table, in
;      place (drv_cls_svc_x); ZF = 1 when no driver serves it (none attached,
;      not yet published, or a class with no table), and ES:DI are then
;      undefined. Every other register preserved; ES is the OUTPUT now, not
;      banked (kernel size pass 19). DI was a [drv_fssv] word that every
;      caller read straight back into DI (kernel size pass 12)
;
; THERE ARE TWO FILE CLASSES NOW, so the class comes off the VOLUME's row,
; which drv_fs_call's header always said it would ("a [drv_fscls] written out
; of the volume row"). Every caller of drv_fs_call and drv_fs_has has just
; tested [dsk_vkind] for DVK_FILE on the MOUNTED volume, so [disk_drive] is
; the row to ask. Per call and not banked at mount: a detach between the two
; would leave a banked segment naming freed memory, and this is a dozen
; instructions against a verb that crosses a cable or walks a store.
; -----------------------------------------------------------------------------
drv_fs_seg:
    push ax
    push bx
    mov bl, [disk_drive]
    call dsk_vol_row_x          ; BX = the mounted volume's row
    jc .none
    mov al, [bx+DV_CLASS]
    call drv_cls_svc_x          ; ES:DI = the class's table, and ES its
    mov bx, es                  ; segment - CF = 1 "no driver", which is what
    jnc .set                    ; every caller tests (a mov writes no flag)
.none:
    xor bx, bx
.set:
    mov [drv_fscur], bx
    or bx, bx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; drv_fs_has - does the DRVC_FILE driver publish this verb? (SPEC.md 62.9.1)
; in:  BP = the FSV_* verb
; out: CF = 0 when drv_fs_call would reach a proc for it, and BP = that near
;      proc, in [drv_fscur]; CF = 1 when it would answer drv_svc_none, and BP
;      is then undefined. Every other register preserved. BP is drv_fs_call's
;      own read of the cell, which it made a second time after this one
;      until kernel size pass 12; the copy engine's caller banks BP round it
;
; THE SAME DSV_FS READ AS ABOVE, WITHOUT THE FAR CALL, and it exists because
; drv_fs_call's refusal is ambiguous by design: an absent verb answers CF=1
; with AX=0, and so does FSV_ENUM at the end of a folder (SPEC.md 62.9.1's
; table). A caller that RECURSES cannot tell those apart - "this folder is
; empty" and "this driver cannot enumerate" build the same empty tree - so
; the copy engine asks BEFORE it believes the first one (SPEC.md 62.9.7).
; -----------------------------------------------------------------------------
drv_fs_has:
    push es
    push di
    call drv_fs_seg             ; the mounted volume's class, as above: ES:DI
    je .no                      ; = its table, in the driver's segment
    mov di, [es:di+DSV_FS]
    or di, di
    jz .no                      ; a file driver that published no table
    mov bp, [es:bp+di]          ; ...and the verb's cell. NO LENGTH TEST: the
    cmp bp, 1                   ; table reaches FSV_FLOOR (N1, D4 - kernel
    jnc .out                    ; size pass 19). BP = the proc, and 0 is
.no:                            ; unpublished: the compare BORROWS exactly
    stc                         ; then, so CF is already the answer
.out:
    pop di
    pop es
    ret

; -----------------------------------------------------------------------------
; drv_cp_call - dispatch one class's Control Panel page proc (SPEC.md 31.9)
; in:  AL = class, BP = the published near offset, and DI/DX (+ CX/BX for a
;      click) = the page ABI's own arguments
; out: whatever the page returns
; clobbers: AX, BP; DS and ES restored
;
; A CLASS ARGUMENT is affordable here and nowhere else: the page ABI spends
; DI, DX, CX and BX and leaves AX alone, where the sound ABI spends every
; register there is. That is why drv_svc_call and drv_blk_call are two bodies
; and this is one.
;
; The stamp comes off here for drv_call's reason (SPEC.md 51.2.3), and this is
; the site that matters most: a driver's page is drawn and clicked from inside
; the Control Panel's own callback, so it is where a page that opens a file -
; the hard disk's Format and Install, which read HDDTOOL.DRV off the system
; volume (SPEC.md 52.11) - would otherwise resolve names in whatever folder
; the PANEL was launched in.
; -----------------------------------------------------------------------------
drv_cp_call_x:
    push di                     ; DI is the PAGE's argument (the pane left)
    or bp, bp                   ; and drv_cls_fp answers in it, so it has to
    jz .out                     ; come back before the call
    call drv_cls_fp_x
    jc .out
    mov ax, [di+2]              ; AX = the segment: the page ABI leaves AX
    or ax, ax                   ; alone (the banner above), so it is the one
    jz .out                     ; register free to carry it - SI was, at two
    pop di                      ; more bytes of push and pop
    push di                     ; ...and DI is the pane left again
    push ax
    call drv_stamped            ; stamp off, far call, segment popped
.out:
    pop di
    ret

; -----------------------------------------------------------------------------
; drv_cp_closed - tell every loaded driver the Control Panel has closed
; in:  nothing; the gfx lock is HELD and this is the UI task
; out: nothing (all registers preserved)
;
; One call, from the panel instance's own teardown (SPEC.md 31.9.1). It walks
; the classes rather than the selected page, because "the panel is gone" is
; true for every driver that has one and not only for the row on screen.
;
; A class with no driver has a zeroed table, so the published-or-not test is
; the cell itself and there is no second thing to keep in step.
;
; It is deliberately NOT sent on the reboot path, which is the other way
; cp_flush_close is reached: drv_shutdown detaches every driver a few
; instructions later, and a detach frees strictly more than this does.
; -----------------------------------------------------------------------------
drv_cp_closed_x:                ; the FAR entry, for instance.inc's teardown
    call drv_cp_closed          ; ...and the near body, which OSAPI_DRV_USE's
    retf                        ; DONE calls from .cold (SPEC.md 117.3)
drv_cp_closed:
    call kentc_bp               ; KENT: push ax..bp
    push es                     ; ...and ES, drv_cls_svc_x's output
    mov cl, 1                   ; classes are 1..DRVC_MAX
.cls:
    mov al, cl                  ; (and still the class at drv_cp_call_x: the
    call drv_cls_svc_x          ; walk banks AX) ES:DI = that class's table
    jc .next
    mov bp, [es:di+DSV_CPCLOSE] ; 0 = no driver, or one that does not want
                                ; telling - which drv_cp_call_x refuses itself,
                                ; first thing (kernel size pass 14, -6)
    xor di, di                  ; the page ABI's pane origin means nothing
    xor dx, dx                  ; here, and a driver must not read it
    call drv_cp_call_x
.next:
    inc cl
    cmp cl, DRVC_MAX
    jbe .cls
%ifdef OS88_THEME
    ; ...and THEN the Customize window (SPEC.md 76.14.14): destroy THMPAL.DRV's
    ; child first - its W_PAINT names the image - and give the image back.
    ; This is what thmv_reap_x was, a far body of its own behind one far call
    ; from app_close_win's panel branch, which calls this routine immediately
    ; before; written here it needs neither its own bank nor the call (kernel
    ; size pass 13). NO "IS IT LOADED?" TEST: drv_call refuses a row whose
    ; DRVR_SEG is 0 (CF = 1, AX = 0) before reading anything else of it, and
    ; drv_release returns at once for one, so the never-loaded close does
    ; nothing either way. drv_call_ent reads BP off the row itself.
    mov bx, thmv_row
    mov al, THMV_CLOSE
    call drv_call_ent
    call drv_release
%endif
    pop es
    jmp kretc_bp

; -----------------------------------------------------------------------------
; osapi_drv_cfg - a driver's own settings, in the kernel's file (SPEC.md 51.9)
; in:  AL = 0 get / anything else set
;      ES:SI = the driver's buffer, CX = its size
; out: get: CX = bytes handed over (never more than either side's size)
;      set: CF = 1 = CX is bigger than THIS DRIVER'S blob and nothing was
;      stored, or the caller has no blob of its own
; clobbers: CX (an output), flags
;
; **WHICH blob is decided by the CALLER'S drv_tab ROW** (SPEC.md 51.9.1), and
; there are two. It was one, with the size an assembly-time constant, which
; was right for exactly as long as one driver wanted settings; a second one
; asking would have read and overwritten the first's bytes, and neither side
; could have seen it happen - the kernel does not know what is in either.
;
; **The kernel does not know what is in it.** It knows the key, the length and
; how to get it to the disk and back; the driver owns the content and versions
; it itself, which is the only split that lets a setting belong to a driver
; and still ride in the one file the boot already reads.
;
; That matters most on the machine where the driver is NOT loaded: the blob
; comes off the disk at boot, sits in the struct, and is written back out
; unchanged. It is not dropped the way an unknown key is (SPEC.md 51.5 rule
; 1), and the difference is that this key is known - only its meaning is not.
;
; **A set never touches the disk**, and there is no verb that does. There was
; one - verb 2, "set and write NOW" - taken because a MOUNT is not a
; preference: a machine powered off with the panel still open comes back with
; a hard disk it had been told to mount and has not. That is the argument
; every page makes for being SPEC.md 31.8's exception, and it is refused here
; for the same reasons it is refused there, plus one this cell had to itself -
; the write remounts A: to reach the file, so a driver that had just made its
; own volume current silently lost it mid-click.
;
; AL = 2 is still ACCEPTED and means exactly what AL = 1 means, so a .DRV
; built against the old contract stores its blob and defers rather than
; failing (SPEC.md 20.8 rule 4: a shipped slot keeps its contract; this is a
; narrowing of when the bytes reach the disk, not of what the call does).
; -----------------------------------------------------------------------------
osapi_drv_cfg_x:
    push bx
    push dx
    push si
    push di
    push ax                     ; LAST, so the row's AL below is one `pop` /
                                ; `push` from the caller's again
    mov bx, es                  ; THE ROW IS THE FENCE (SPEC.md 51.9.2), and
    call drv_row_ix_of          ; the row names the blob: DI = this driver's
    jc .no                      ; blob, DX = how big. A segment no loaded row
                                ; names - a package, a freed image - has
                                ; none. It used to ask drv_pub_seg first, the
                                ; spawn fence, which refuses a driver INSIDE
                                ; ATTACH; that fence exists because a worker
                                ; created there would outlive a refusal, and
                                ; a blob read creates nothing. ATTACH is where
                                ; a port pin is needed: before the probe, not
                                ; after. (This was drv_blob_of, this cell its
                                ; one caller: written in here with AX pushed
                                ; last, kernel size pass 23, -6)
%ifdef OS88_ZIP
    cmp al, DRV_NBLOB           ; ...one of the rows that own a blob, which
    jb .idx                     ; are the first DRV_NBLOB (drv_blob_map)...
    sub al, DRV_MAX - 2         ; ...or THE GAME PORT'S and THE ZIP DRIVE'S,
    jc .no                      ; the last two rows (SPEC.md 137.5, 138.1),
    add al, DRV_NBLOB           ; whose entries follow theirs: 0 and 1 here,
.idx:                           ; and any other row is below DRV_MAX - 2, so
                                ; the `sub` borrows - CF = 1, no blob
                                ; (kernel size pass 23, -7). (CF on the way
                                ; to .idx is not the answer: `xor dh, dh` is)
%else
    cmp al, DRV_NBLOB           ; ...one of the rows that own a blob, which
    cmc                         ; are the first DRV_NBLOB (drv_blob_map):
    jc .no                      ; CF = 1 AT or past the count
 %ifdef DRV_JOY
  %error "driver: osapi_drv_cfg_x reaches the game port's blob through the Zip arm's renumbering"
 %endif
%endif
    cbw                         ; (AL <= DRV_NBLOB + 1, so AH = 0)
    mov di, ax
    add di, di
    add di, ax                  ; DI = the row * DRV_BLOBE
%if DRV_BLOBE != 3
  %error "driver: osapi_drv_cfg_x multiplies by 3"
%endif
    mov dl, [di+drv_blob_map]
    xor dh, dh
    mov di, [di+drv_blob_map+1]
    pop ax                      ; AL = the caller's get/set again, and still
    push ax                     ; banked for .out
    cmp cx, dx
    jbe .size
    or al, al
    jnz .no                     ; a set bigger than the blob stores nothing
    mov cx, dx                  ; ...a get just hands over what there is
.size:
    cld
    push cx                     ; rep eats it, and it is the get's answer
    or al, al                   ; DI = the blob, resolved above BEFORE
                                ; either branch spends a segment register
    jnz .set
    xchg si, di                 ; get: the store -> the caller's buffer. DS is
    rep movsb                   ; the kernel and ES the caller already, so this
    jmp short .copied           ; is one rep movsb with no override
.set:                           ; ...and a set is the SAME copy with the two
    push ds                     ; segments swapped, rather than a second loop
    push es
    push ds
    pop es                      ; ES = the kernel...
    mov ds, bx                  ; ...DS = the caller, whose segment is BX
    rep movsb
    pop es
    pop ds
    mov byte [cp_wdirty], 1     ; the file is OWED a write, and the panel's
                                ; teardown is the only thing that pays it -
                                ; there is no reachable flush from here now
                                ; (SPEC.md 31.8)
.copied:                        ; CF = 0 on both arms: the `or al, al` that
    pop cx                      ; chose between them cleared it, and nothing
.out:                           ; since writes a flag
    pop ax
    pop di
    pop si
    pop dx
    pop bx
    retf
.no:
    xor cx, cx
    stc
    jmp short .out

; -----------------------------------------------------------------------------
; drv_row_ix_of - which drv_tab row is running in this segment? (internal)
; in:  BX = a segment
; out: CF = 0 and AL = the row index; CF = 1 = no loaded row is there
; clobbers: AL (the output), flags
;
; It used to have a twin, drv_seg_scan, that asked the same question and threw
; the row away - which was all any caller wanted until a setting had to belong
; to one. Both of that twin's callers were inside drv_owns_seg_x's own
; `push ax`, so the AL this answers in disturbs nothing.
; -----------------------------------------------------------------------------
drv_row_ix_of:
    push cx
    push si
    mov si, drv_tab
    mov cx, DRV_MAX
    xor al, al
.scan:
    cmp word [si+DRVR_SEG], 0
    je .next                    ; not loaded: a stale segment is not an owner,
    cmp [si+DRVR_SEG], bx       ; and 0 would match a zeroed caller
    je .out                     ; ...equal, which is CF = 0: the answer
.next:
    inc al
    add si, DRVR_SIZE
    loop .scan
    stc
.out:
    pop si
    pop cx
    ret

; -----------------------------------------------------------------------------
; osapi_drv_dlg - the Standard File dialog, for a driver's page (SPEC.md 51.11)
; in:  AL = FDLG_OPEN / FDLG_SAVE, ES:SI = a NUL default name in the CALLER'S
;      segment (0 = none), DI = the caller's own near completion proc
; out: CF = 0 the dialog is up; CF = 1 refused - not a published driver, no
;      Control Panel on screen, or a dialog is already up
; clobbers: flags
;
; **A DRIVER CANNOT OPEN ONE ITSELF, AND THE REASON IS NOT AN OVERSIGHT.**
; fdlg_open fences on inst_win_owner (SPEC.md 38.1): the window handed to it
; must belong to a LIVE INSTANCE, because the staleness triple it banks -
; record, I_WIN, I_SPTR - is what stops a commit calling into a region that
; has been freed since. A driver has no instance and no window of the kind
; that test accepts, so every driver-side call was refused, and a page could
; ask the user for a file only by growing a typed name box of its own.
;
; The window this borrows is THE CONTROL PANEL'S, which is the honest answer
; rather than a way round the fence: a driver's page IS the panel's window
; (SPEC.md 31.9), the panel is a KIND_CTRL instance, and its folder memory
; (SPEC.md 38.10) is the one a page's dialog should open in. So the triple is
; real, the modal gate is the ordinary one, and nothing about fdlg changed.
;
; What this adds is the second half of the round trip: the completion proc
; fdlg calls is the KERNEL's - a driver's near offset would be dispatched as
; a near call in KERNEL_SEG, since the panel's window is a kernel window with
; W_SEG 0 - and it is drv_dlg_done, which far-calls the DRIVER through
; drv_call. The row AND the segment it was in are both banked, so a driver
; unticked while its own dialog is up cannot have a stranger's near offset
; called in the image that took its place.
; -----------------------------------------------------------------------------
%ifdef KERN_BIG                 ; **THE ONLY CALLER IS THE RAM DISK'S PAGE**,
                                ; and kern_small has no RAM disk (SPEC.md
                                ; 62.9.15). The SLOT stays in both builds at
                                ; the same offset - docs/history/KERN-SPLIT-PLAN.md 3's
                                ; rule, one API table for one set of packages -
                                ; and answers CF = 1 here, which is what it
                                ; already answers for a caller with no drv_tab
                                ; row. The hard disk's Format and Install do
                                ; NOT use it: they type their own names
osapi_drv_dlg_x:                ; THE BODY IS CTRL.DRV's, modc_e_dlg (ctrl.inc,
    jmp far [CPFP + CPE_DLG*4]  ; kernel size pass 14): it can only succeed
                                ; with the panel's window up, and with no
                                ; image the slot is mod_gone's CF = 1. FAR: the
                                ; only entry is kernel.asm's door (its RCX kind), and the
                                ; body's (or mod_gone's) retf answers it

; -----------------------------------------------------------------------------
; drv_dlg_done - the dialog committed; hand the answer to the driver
; in:  AL = the mode it ran in, SI = the panel's window, ES:DI = the chosen
;      name in KERNEL_SEG, DX:CX = its size (SPEC.md 38.6)
; out: nothing
;
; Called by fdlg_reap_x's commit half as an ordinary kernel near proc:
; wm_pkgcall takes a W_SEG 0 window into `.cold` (SPEC.md 2.6.3), so no
; thunk stands between (kernel.asm, beside drv_svc_call). The gfx lock is
; held and the dialog is already down.
;
; DISARMED BEFORE THE CALL, not after: a page may legitimately open the next
; dialog from inside this one's completion, and clearing afterwards would
; throw that away.
; -----------------------------------------------------------------------------
drv_dlg_done_x:
    call kentc_bp
    mov bx, [drv_dlg_row]
    or bx, bx
    jz .out
    mov si, [drv_dlg_seg]
    or si, si
    jz .out
    cmp [bx+DRVR_SEG], si       ; the same image that asked, still loaded?
    jne .out
    mov bp, [drv_dlg_cb]
    or bp, bp
    jz .out
    and word [drv_dlg_row], 0   ; (`and`: flags are dead, -1)
    call drv_call               ; BX = the row, BP = its near proc; AL, DX:CX
.out:                           ; and ES:DI are the page's own arguments
    jmp kretc_bp
%else
osapi_drv_dlg_x:                ; the cell exists, the body does not
    stc
    retf
%endif

; -----------------------------------------------------------------------------
; drv_cp_count / drv_cp_class - the pages loaded drivers publish
; drv_cp_count  out: AL = how many classes publish a page
; drv_cp_class  in:  AL = a 0-based ordinal; out CF = 0 and AL = its class
; clobbers: AL (the output), flags
;
; Derived and not stored, so a page can never outlive the driver that owns it:
; the answer is a walk of the publication slots, and drv_release clears one.
;
; ONE walk serves both. `drv_cp_count` is `drv_cp_class` asked for an ordinal
; no class can have (0xFF against a tally bounded by DRVC_MAX), so the hit is
; unreachable and what comes back is the tally - which is the count. Its one
; caller, ctrl.inc's cp_nitems, asks exactly that through drvf_drv_cp_class:
; the far entry of its own it had was six resident bytes for a `mov al`
; (kernel size pass 13), and kern_small's stub, which answered 0, is cp_nitems
; reading [cp_nst] alone.
; -----------------------------------------------------------------------------
drv_cp_class_x:
    push bx
    push di
    push es
    mov bl, al                  ; BL = the ordinal wanted, BH the tally so far
    xor bh, bh
    mov al, 1                   ; AL = the class, counted in AL itself: it is
.next:                          ; drv_cls_svc_x's argument, which banks AX,
    call drv_cls_svc_x          ; and the hit's answer as well (kernel size
                                ; pass 17, -9: CL was the class, copied into
                                ; AL every pass and back out at .hit)
    jc .skip                    ; class 3, DRVC_POINT and DRVC_EMS publish no table
    cmp word [es:di+DSV_CPNAME], 0
    je .skip
    cmp bl, bh                  ; equal: CF = 0 already, and AL is the class
    je .out
    inc bh
.skip:
    inc ax                      ; (AL <= DRVC_MAX + 1: no carry reaches AH)
    cmp al, DRVC_MAX
    jbe .next
    mov al, bh                  ; ...which is the COUNT, for the entry above.
    stc                         ; Both ctrl.inc callers test CF, so AL on the
.out:                           ; refusal path changing is invisible
    pop es
    pop di
    pop bx
    ret


; --- the volume plumbing moved to drvvol.inc (SPEC.md 51.0) -----------------
; drv_mounted, drv_vol_bank/_back and drv_find are NOT driver code: mod.inc
; needs all four and needs them MORE on kern_small, so they are OUTSIDE this
; file's gate - which is why the gate closes here and reopens below.
;
; INCLUDED FROM THE POINT THE CODE LEFT, and not from kernel.asm beside every
; other %include, for one reason: it keeps kern_big BYTE-IDENTICAL. The four
; bodies are `.cold`, and moving them to the end of the segment changes no
; behaviour and no byte count - but it changes every address after them, so
; "kern_big is untouched" would stop being a thing a checksum could say. It
; is worth three lines to keep the A/B exact.
%endif                          ; OS88_DRIVERS - drvvol.inc is outside it
%include "drvvol.inc"
%ifdef OS88_DRIVERS
section .cold                   ; ...and the section drvvol.inc left us in is
                                ; .text (SPEC.md 1), so back to cold code


; -----------------------------------------------------------------------------
; drv_load_at - bring one driver up: load into a row-shaped record (SPEC.md 51.3)
; in:  BX = a 16-byte DRVR_-shaped record, DRVR_FILE and DRVR_CLASS live;
;      for any row that is NOT DRVC_OVL, DI:SI = a FAR proc - the caller's
;      attach half (DRV_ATTACH below) - which this calls once the image is
;      read, checked and its bss zeroed: in BX = the row, ES = the image's
;      claim; out CF = 0 attached, CF = 1 and AL = the DRVE_* to bank
; out: CF = 0 loaded (or already was); CF = 1 and [row+DRVR_ERR] = DRVE_*
; clobbers: nothing else (flags)
;
; The loader's order (SPEC.md 21) with the instance half removed: mount, size
; the file, claim exactly that, read, validate the header against the image
; that actually arrived, attach. Anything that fails after the claim frees it,
; so a refused driver costs nothing but the time.
;
; There is no peek-then-size dance and no second claim, because a driver's bss
; is inside its image (see the header comment). One claim, one read.
;
; DI and BP are saved for drv_tier's reason: the attach at the end of this is a
; far call into code the kernel did not write, and the Control Panel's Drivers
; page calls this holding both as its pane origin.
;
; THE RESIDENT HALF IS THE LOAD AND THE ATTACH IS NOT (kernel size pass 13).
; Every caller that brings up a CLASS driver - drv_boot, the Drivers and Sound
; pages, HIBER.DRV's reload - is in the blob or a module, and the resident
; caller, the screen saver, loads an OVERLAY (ss_row, DRVC_OVL), which stops
; after the bss exactly as XMEM.DRV's and THMPAL.DRV's do. So the attach half -
; the HMA placement, drv_attach, drv_tier and drv_publish, 266 bytes - is
; DRV_ATTACH below, expanded in each of those three images, and reached from
; here through the far pointer the caller passes in DI:SI. That is
; SPEC.md 51.5.3's trade again: copies in images that come and go, against one
; in a segment every machine pays for.
;
; An OVERLAY stops after drv_check: it has no class, so it can neither
; publish nor be sent DRVV_TIER or DRVV_READY, and ITS OWNER ATTACHES IT. That
; is the same division HDD.DRV and HDDTOOL.DRV already run on; here the owner
; is the kernel (SPEC.md 52.11) - XMEM.DRV, SAVER.DRV and THMPAL.DRV. On that
; path DRVR_SEG and DRVR_ENT come back live with nothing yet called, and the
; owner owes drv_release if it refuses.
; -----------------------------------------------------------------------------
drv_load_at:
    call kentc_bp               ; KENT: push ax..bp
    push es
    call drv_vol_bank           ; this goes to A: to find the .DRV, and the
                                ; user may have been anywhere (SPEC.md 51.5.2)
    DDG 1
    mov al, [bx+DRVR_CLASS]     ; ONE DRIVER PER CLASS AT A TIME, and this is
    call drv_cls_idx            ; the only place that can say so: a class IS
    jc .clsfree                 ; the publication slot (SPEC.md 51.2.1), so a
    shl di, 1                   ; second driver in one class does not share the
    mov ax, [di+drv_owner]      ; slot - drv_publish OVERWRITES it, and every
    or ax, ax                   ; later dispatch goes to whoever attached last
    jz .clsfree                 ; while the first driver's volumes stay mounted
    cmp ax, bx                  ; and browsable. RAMDISK.DRV and NET.DRV are
    je .clsfree                 ; both DRVC_FILE, so the user can ask for it
    mov al, DRVE_TWICE          ; from the Drivers page. REFUSE AND SAY SO
    jmp .fail                   ; instead: 'Attached twice (bug)' beside the
                                ; second row, and the image never claimed.
                                ; Genuine coexistence is a [drv_fscls]
                                ; resolved from the VOLUME's row, which
                                ; drv_fs_call's own header already names.
                                ; FIRST, before the disk is asked anything:
                                ; DRVR_CLASS is the ROW's expectation
                                ; (drv_check holds the header to it), so the
                                ; answer is known before a byte is read - and
                                ; from up here the five refusals below reach
                                ; their answers SHORT (kernel size pass 11). A
                                ; DRVC_OVL row is out of drv_cls_idx's range
.clsfree:                       ; and passes
    cmp word [bx+DRVR_SEG], 0
    jne .already
    cmp word [bx+DRVR_FILE], 0
    je .bad                     ; an empty table row

    call drv_mounted
    jc .nodisk
    DDG 2
    mov si, [bx+DRVR_FILE]
    call drv_find               ; AX = the file's size
    jc .noent
    DDG 3
    cmp ax, DRV_HDR_SZ
    jb .bad
    mov bp, ax                  ; THE FILE'S BYTE SIZE, in the register both
                                ; entries already bank and neither spends: it
                                ; was a .bss word read four times, three of
                                ; them through a disp16 operand. drv_attach's
                                ; own `mov bp, [bx+DRVR_ENT]` is inside its
                                ; own push bp/pop bp and after the last read.
                                ; mod_need does the identical thing with
                                ; mod_fsz - one register audit, both files

    cmp ax, DRV_MAX_KB * 1024   ; the bound FIRST, on the bytes: the round-
    ja .big                     ; up below carries for a size near 64KB
    call mem_bytes_gp_x         ; -> paragraphs, a whole number of granules
                                ; (SPEC.md 50.2.1): the claim is the file to
                                ; 512 bytes, where it was to a whole KB
    push bx                     ; ...AT THE SIZE THE DIRECTORY REPORTED, and
                                ; not a byte more (SPEC.md 51.1.2). This used
                                ; to add a DRV_BSS_KB of 4 for a bss the
                                ; header has not been read yet to declare,
                                ; and drv_bss handed the remainder back with
                                ; a shrink - which cannot return it, the tail
                                ; of a top-down claim being walled in above
                                ; the image. drv_check checks the bss against
                                ; this exact claim instead, and refuses one
                                ; it does not cover (SPEC.md 51.1.2)
    mov bx, MEM_K_DRV
    call mem_claimp_hi_x        ; a driver's base IS its CS - top-down, like
    pop bx                      ; a package's region, and movable for the same
    jc .nomem                   ; reason (SPEC.md 66.6.3)
    DDG 4
    mov [bx+DRVR_SEG], dx       ; ...which also arms drv_call
    mov [bx+DRVR_PARA], ax

    push bx                     ; ...AND IT MAY MOVE. The proc is the KERNEL's,
    mov bx, MEM_K_DRV           ; because every word that names a driver image
    mov ax, mem_region_reloc    ; is the kernel's - mem_region_reloc's table
    call mem_movable_x          ; walk is all of them - and the claim's owner is
                                ; a kernel tag, so mem_reloc_call dispatches it
                                ; through cw_mem_disp and not through a driver's
                                ; dispatcher. NO DECLARATION IS ASKED OF THE
                                ; DRIVER: mem_can_move asks the three facts
                                ; instead, of which the IVT scan is the one a
                                ; declaration would have got wrong. NO BANK of
                                ; DX or AX round it (kernel size pass 17, -4):
                                ; mem_movable_x writes neither (mem_find_own
                                ; READS DX, and both exits are mem_free_x's
                                ; pushf/si frame), and AX is spent - the
                                ; PARA store above was its last reader and
                                ; dskw_read_x below takes no AX

                                ; THE ROW STAYS BANKED from the push above to
                                ; the pop past the read (kernel size pass 20:
                                ; its `pop bx / push bx` here, -2) - BX is the
    mov es, dx                  ; read's own destination offset, and the claim
                                ; starts at ES:0000.
    mov cx, bp                  ; ...and NO second `mov si, [bx+DRVR_FILE]`:
    xor bx, bx                  ; SI is still the one loaded for drv_find, and
                                ; mem_claim_x banks SI/DI around everything
                                ; including the compaction
    xor dx, dx                  ; DX:CX = the capacity, DX:AX the answer -
    DDG 5
    call dskw_read_x              ; the whole file, by name, in A:'s root
    pop bx
    jc .ioerr
    cmp ax, bp                  ; DX is 0 or the read would have refused: a
    jne .ioerr                  ; driver is DRV_MAX_KB at the outside

    call drv_check              ; the header, against the image that arrived
    jc .badfree                 ; - which a compressed driver already IS: a
                                ; .DRV is a 'CZ' file (SPEC.md 20.13.3.1) and
                                ; dskw_read_x expanded it into the claim -
                                ; ...and the zeros it did NOT ship, drv_bss's
                                ; job, which drv_check now falls into. IT CAN
                                ; REFUSE NOW (SPEC.md 51.1.2): the pad that
                                ; used to make the zeroing safe by
                                ; construction is gone, so a header claiming
                                ; more bss than the claim holds is turned away
                                ; here rather than writing past it
%ifdef KERN_MEGA
    call drv_hi                 ; ...and ABOVE 1MB if it says it may (item 82):
%endif                          ; nothing of it has run, so nothing names it

    mov byte [bx+DRVR_ERR], DRVE_OK ; the last attempt's code cleared HERE,
                                ; for both kinds of row: an overlay's answer
                                ; as it stands, and the attach half's own
                                ; stamp (%1_att) repeats it before it calls
                                ; the driver - nothing between reads the byte
                                ; (kernel size pass 21: the `.ovl` block and
                                ; the `.already` hop, -3 with the tail below)
%ifdef KERN_BIG
    cmp byte [bx+DRVR_CLASS], DRVC_OVL
    je .out                     ; an OVERLAY stops here: no class, so nothing
                                ; to publish and no verb the kernel may send.
                                ; Its owner attaches it (drv_load_at above).
                                ; `je` off an equal compare: CF = 0
%endif
.attach:                        ; (named: tests/lzdrv.py stops HERE, the image
                                ; read, checked and zeroed and nothing run)
    mov bp, sp                  ; THE ATTACH IS THE CALLER'S (kernel size pass
    call far [bp+4]             ; 13): the KENT above banked its DI:SI at
                                ; SS:SP+4, and a CLASS row's caller - drv_load,
                                ; written once per image that loads one (the
                                ; blob, CTRL.DRV, HIBER.DRV) - passed its own
                                ; attach half there: the HMA placement, the
                                ; DRVE_OK stamp, the attach and the READY call,
                                ; answering CF and AL = the DRVE_* to bank.
                                ; INSIDE the volume bracket, as it always ran.
                                ; BP is the file size and is spent by now
    jnc .out                    ; ...and a refusal FALLS INTO the one tail
.fail:                          ; ONE TAIL, and drv_release runs on every arm.
    call drv_release            ; It is a NO-OP when DRVR_SEG is 0 - its own
                                ; first three instructions test exactly that -
                                ; and at every pre-claim refusal DRVR_SEG is
                                ; provably 0, because this routine's FIRST
                                ; instruction is `cmp word [bx+DRVR_SEG], 0 /
                                ; jne .already`. It also preserves AX itself
                                ; ("out: nothing - all registers preserved"),
                                ; so the bank the .fail arm used to put
                                ; round it was dead as well
    mov [bx+DRVR_ERR], al
    stc
.already:                       ; ...and `jne` here off `cmp word [x], 0`,
.out:                           ; which cannot borrow: CF = 0 both ways in
    call drv_vol_back           ; every exit, including .already, which never
                                ; mounted - the compare makes that free. It
    jmp kretc_es
.nodisk:
    mov al, DRVE_DISK
    jmp short .fail
.noent:
    mov al, DRVE_NOENT
    jmp short .fail
.bad:
.ioerr:                         ; three names, one answer: DRVE_BAD
.badfree:
    mov al, DRVE_BAD
    SKIPF2                      ; (test ax, imm16 over the mov: AL kept, and
.nomem:                         ; .fail reads no flag - kernel size pass 15)
.big:                           ; ...and two for DRVE_MEM
    mov al, DRVE_MEM            ; the attach's refusal map that sat here is
    jmp short .fail             ; %1_att's

; -----------------------------------------------------------------------------
; drv_check - validate a loaded driver image, then zero its bss (module
;             internal)
; in:  BX = row ptr with DRVR_SEG live, BP = the bytes that arrived
; in:  ...and ES = the image already: drv_load_at, the one caller, read the
;      file into ES:0 and dskw_read_x keeps ES (kernel size pass 17, -3: the
;      `mov es, [bx+DRVR_SEG]` that reloaded it is gone)
; out: CF = 0, [bx+DRVR_ENT] filled and the bss zeroed; CF = 1 malformed, or
;      `image + bss` does not fit the claim (nothing zeroed) - and ES = the
;      image either way, which drv_hi and the attach half's HMA placement
;      both take it in (kernel size pass 15: no bank, -3; its kretc_es
;      restores the caller's)
; clobbers: AX, CX, SI, DI, flags
;
; ld_check_hdr's tests, on a driver - and it is now literally them: the
; magic, the version, the link word and the dispatcher pair are ld_hdr_ok
; (loader.inc, .cold, so the call is near), because SPEC.md 51.1 defines a
; driver header as a package header with a different version byte and these
; offsets are identical by construction. What stays here is what is a
; DRIVER's: DRV_VER instead of PKG_FMT is the argument, and the row's own class,
; the image-is-the-file rule and the entry bound are the rest.
;
; SI is the header cursor the shared body wants, and it is zero throughout -
; [es:si+n] is a byte shorter than [es:n] for every one of these fields.
; -----------------------------------------------------------------------------
drv_check:
    xor si, si
    mov al, DRV_VER
    call ld_hdr_ok
    jc .bad
    mov al, [bx+DRVR_CLASS]
    cmp [es:si+DRV_H_CLASS], al
    jne .bad
    mov ax, [es:si+DRV_H_IMG]
    cmp ax, bp
    jne .bad                                ; the image IS what arrived - and
                                            ; what arrived is the image even
                                            ; for a compressed driver, the read
                                            ; having expanded it (SPEC.md
                                            ; 20.13.3.1), so a header saying
                                            ; otherwise is talking about
                                            ; another file
    mov ax, [es:si+DRV_H_ENTRY]
    cmp ax, DRV_HDR_SZ
    jb .bad
    cmp bp, ax                              ; ...and the entry is inside the
    jbe .bad                                ; image - BP, which the compare
                                            ; above has just made the header's
                                            ; DRV_H_IMG, and the operands the
                                            ; other way round so the success
                                            ; path leaves with CF = 0 and no
                                            ; `clc` (kernel size pass 17, -3)
    mov [bx+DRVR_ENT], ax                   ; banked: an unload must not be
                                            ; steerable by a driver that has
                                            ; since scribbled on its own
                                            ; header
    DDG 6
    ; --- ...THEN THE BSS: zero what the file did not carry, inside the claim
    ; the directory already sized for it (SPEC.md 51.1.2,
    ; docs/plans/O88-COMPRESSION-PLAN.md 12.6). This was drv_bss, drv_load_at
    ; its one caller straight after this one, so drv_check falls into it now
    ; (kernel size pass 23, -6: the caller's `call` and `jc`, this `ret`). A
    ; CF = 1 here has zeroed NOTHING; the row still names the claim the
    ; caller's .badfree releases.
    ;
    ; IT NO LONGER RESIZES ANYTHING, and that is the change. It used to zero into
    ; a claim padded by a DRV_BSS_KB of 4 and hand the remainder back with a
    ; shrink, and the shrink could not give it back - see the constant's own note
    ; above. **GROWING INSTEAD WAS BUILT AND MEASURED AND IS WORSE**: the claim is
    ; exact and the grow is at most 4,080 bytes, but a grow that cannot extend in
    ; place takes SPEC.md 50.3 path 3, and `mem_hifit` then puts an 18KB driver
    ; image at the BOTTOM of the free middle - a pinned barrier under the read-
    ; ahead cache, so its 63K stops rejoining at all. Largest contiguous 361.0K ->
    ; 375.0K and the COMPACTED figure 439.0K -> 375.0K, which is the number that
    ; decides a refusal. 50.3's own warning, earned: "one long-lived data claim
    ; landing mid-heap permanently splits the space a package can be loaded into".
    ;
    ; So the size is made exact WHERE IT IS KNOWN, which is the build: os88drv.py
    ; strips the trailing zero run only as far as the 512-byte rung the driver's
    ; footprint needs, so the size the DIRECTORY reports already covers the bss
    ; and this routine has nothing to resize. On a packed disk those zeros cost
    ; almost nothing - they are what LZ4 is best at - which is the half that was
    ; not true when the stripping was written.
    ;
    ; The header is validated above, so DRV_H_BSSP is at most 255. The bound
    ; test below is what makes the zeroing safe against a header some other
    ; tool wrote.
    mov al, [es:DRV_H_BSSP]     ; (ES = the image; no frame - drv_load_at
                                ; carries only BX and ES past it to the
                                ; attach - kernel size pass 15, -11)
    mov ah, 16                  ; the BYTE multiply: AX = AL * 16, nothing
    mul ah                      ; else written (drv_row_x's form; once a
                                ; driver load, against `xor ah, ah / mov cl,
                                ; 4 / shl ax, cl` - kernel size pass 21, -2)
                                ; AX = the bss in BYTES, at most 4,080
    mov si, ax                  ; ...banked, because the test spends AX
    mov di, bp                  ; the bss begins where the image ends, which
    add ax, di                  ; drv_check has just made equal to BP - so BP
                                ; it is (kernel size pass 17, -3)
    call mem_bytes_gp_x         ; -> the granules of image + bss (at most
                                ; DRV_MAX_KB + 4,080 bytes: no carry)
    cmp ax, [bx+DRVR_PARA]      ; THE ONE BOUND TEST, and it is about a byte
    ja .bad                     ; read off a disk. os88drv.py leaves enough of
                                ; the trailing zero run in the image that the
                                ; directory's own size already covers the bss
                                ; (SPEC.md 51.1.2), so a driver this tree
                                ; built can never fail it - but the header is
                                ; a FILE, a foreign tool may write any BSSP it
                                ; likes, and the pad this replaced is what
                                ; used to make the zeroing safe by
                                ; construction. Refusing costs a driver that
                                ; was already malformed
    mov cx, si
    xor al, al
    cld
    rep stosb                   ; the bytes that used to ride on the floppy -
                                ; and CF = 0 from the `xor al, al` above:
                                ; neither `cld` nor a string op writes it
    ret
.bad:
    stc
    ret

%ifdef HMA_DRV
; -----------------------------------------------------------------------------
; drv_hma_door - the HMA tail's door, when there is one (module internal;
;                docs/plans/HMA-PLAN.md 5)
; in:  AL = a ROMF_H* function, and that function's own registers
; out: the function's answer - or CF = 1, nothing called, when `.cold` is not
;      in the HMA: [rom_mfp] is then 0:0 or a ROM's door, and neither knows
;      the HMA's functions
;
; The guard every caller wrote out for itself (drv_load_row's placement,
; drv_release's sweep, OSAPI_MEM_HMA), once. `cmp` against FFFF is CF = 1 for
; every other segment, so the refusal needs no `stc` of its own.
; -----------------------------------------------------------------------------
drv_hma_door:
    cmp word [api_coldseg], HMA_SEG
    jne .no                     ; ...which is below FFFF: CF = 1 already
    call far [rom_mfp]
.no:
    ret

%endif

section .modc                   ; IMAGE CODE (see VGC_FORCE's banner below):
                                ; the macro emits nothing here; each expansion
                                ; lands in the blob, CTRL.DRV or HIBER.DRV
; =============================================================================
; DRV_ATTACH - drv_load and the ATTACH HALF of a load, written once per image
;              that brings up a CLASS driver (kernel size pass 13)
; in:  %1 = the image's label prefix
;
; Expanded in the boot blob (bdl, drv_boot), CTRL.DRV's panel (cdl, the
; Drivers and Sound pages) and HIBER.DRV (hdl, the reload after a wake or a
; suspend). drv_load_at above is the resident half and calls %1_att back
; through DI:SI. Every resident body these reach is a far entry that already
; existed for a module or the blob: drvf_drv_row, drvf_drv_load_at,
; drvf_drv_call, drvf_drv_cls_svc and mmf_mem_free. drv_cls_idx and
; drv_cls_fp_x are eight instructions between them, so they are written out
; here (%1_clsidx) rather than given a resident far entry each.
; =============================================================================
%macro DRV_ATTACH 2              ; %2: THIS image's far hop into `.cold`

; %1_load - drv_load: bring one drv_tab row up (SPEC.md 51.3)
; in:  BX = the row - every caller has it in hand (drv_boot_want, cp_drvrow;
;      hbm_reload_m asks drvf_drv_row), so the index entry went with drv_load_x
; out: CF = 0 loaded (or already was); CF = 1 and [row+DRVR_ERR] = DRVE_*
; clobbers: nothing else (flags)
%1 %+ _load:
    push si
    push di
    mov di, %1 %+ _att          ; THIS image's attach half, which drv_load_at
    mov si, cs                  ; far-calls through DI:SI
    call %2                     ; (the image's own hop - drvf_drv_load_at
    dw drv_load_at              ; went, kernel size pass 14)
    pop di
    pop si
    ret

; %1_att - drv_load_at's hook for a CLASS row: drv_attach, at its one call
; in:  BX = the row, DRVR_SEG and DRVR_ENT live; ES = the checked image's
;      claim. FAR - drv_load_at reaches it through its caller's DI:SI
; out: CF = 0 attached and its services published; CF = 1 refused, AL = the
;      DRVE_* to bank - and the contract is that the driver hooked NOTHING
; clobbers: everything but BX - drv_load_at's own bank (KENT and ES) is what
;      its caller gets back, so neither drv_attach's four pushes nor its
;      write of a refusal's AL into the banked AX survive the merge
%1 %+ _att:
%ifdef HMA_DRV
    call %1 %+ _hma             ; ...and a DRIVER may go up into the HMA now,
%endif                          ; before a byte of it has run (HMA-PLAN 5)

    mov byte [bx+DRVR_ERR], DRVE_OK ; the previous attempt's code is cleared
                                ; BEFORE the attach and not after it, because
                                ; the READY call below may BANK one of its own
                                ; (DRVE_TWICE) - stamped afterwards, this line
                                ; wiped it and the row read 'Loaded' about a
                                ; driver that had just reported a bug. Every
                                ; earlier failure path returns before here
                                ; with its own code, and .nohwal below still
                                ; overwrites this one
    DDG 8
    mov al, DRVV_ATTACH         ; the far call into the driver itself
    call %1 %+ _call            ; out: CF, and SI = its service table
    jc .nohwal                  ; ...which may say WHY in AL (SPEC.md 51.2)
    mov es, [bx+DRVR_SEG]
    call %1 %+ _publish         ; SI is an offset in ES, so copy it now
%ifdef KERN_BIG
    mov es, [bx+DRVR_SEG]       ; ...THEN GIVE BACK THE TAIL IT DISOWNED
    mov ax, [es:DRV_H_KEEP]     ; (SPEC.md 51.1.3): SOUND.DRV's attach-only
    add ax, 511                 ; code, 11KB becoming 10 - and with no mixer
    and ax, -512                ; its popup too, 7. Before tier and READY, so
    mov cl, 4                   ; no verb after the attach is ever sent to a
    shr ax, cl                  ; driver holding more than it said it needs -
                                ; to the 512-byte rung an image is claimed in
                                ; (SPEC.md 50.2.1, mem_bytes_gp_x), not the KB.
                                ; NO CARRY TEST: the word is the driver's own,
                                ; written by its attach - it is not read off
                                ; a disk - and the BOOT BLOB this expands into
                                ; is full to the byte. A driver writing more
                                ; than 0xFE00 here is a driver that lies in
                                ; kernel code anyway
    jz .keepall                 ; 0 = it said nothing: every driver built
    cmp ax, [bx+DRVR_PARA]      ; before the word, and every one that keeps
    jae .keepall                ; it all. DRVR_PARA 0 is the HMA or kern_mega's
    mov dx, es                  ; pool, which no claim holds, and `jae` takes
    push bx                     ; that too. mem_regrow's shrink keeps the
    mov bx, MEM_K_DRV           ; BASE, so no CS and no hooked vector moves -
    call %2                     ; and costs no resident byte, being reached
    dw mem_regrowp              ; through THIS image's own hop into .cold
    pop bx                      ; (the PARAGRAPH door, SPEC.md 50.2.1)
    jc .keepall                 ; refused: it keeps what it has, as before
    mov [bx+DRVR_PARA], ax      ; the Drivers page weighs the claim it HOLDS
.keepall:
%endif
    cmp byte [bx+DRVR_CLASS], DRVC_SOUND
    jne .notier                 ; a tier is SND_RT_*: it means nothing to a
                                ; class that is not sound, and sending it
                                ; would hand the SOUND driver's own row a
                                ; verb on the disk driver's attach
    mov ah, [snd_route]         ; ...then hand it the persisted tier, which
    call %1 %+ _tier            ; may take memory back off it (SPEC.md 34.8).
.notier:
    mov al, DRVV_READY          ; ...and only now, when the slot is armed and
    call %1 %+ _call            ; every API cell will answer it, tell the
                                ; driver so (SPEC.md 51.2.2). This is where a
                                ; disk driver re-mounts what its settings say
                                ; it had mounted last time
    jnc .rdy                    ; ...and if it complained, BANK WHAT IT SAID.
    mov [bx+DRVR_ERR], al       ; This answer used to be dropped on the floor,
                                ; which is fine for "I could not re-mount" and
                                ; useless for DRVE_TWICE: a driver reporting
                                ; that it was attached twice would have been
                                ; told nobody, and the row would read 'Loaded'
                                ; because it IS loaded. drv_status prefers a
                                ; reported reason over 'Loaded' now, so the
                                ; sentence arrives beside the driver's name
.rdy:
    DDG 9
    clc                         ; A refusal is STILL not a failed attach: the
    retf                        ; driver is up at whatever tier it could reach,
                                ; and the Sound page shows which
.nohwal:
    ; A REFUSAL KEEPS ITS AL - DRVE_BUSY is "found it and cannot have it".
    ; A refusing attach MAY hand back a DRVE_* in AL, and most do not: the
    ; verb's contract was CF alone for a long time, so anything outside the
    ; table - DRVE_OK included, since a refusal is not OK - means "no
    ; hardware" and the driver simply did not say. That is the whole
    ; compatibility rule, and it is why the two drivers that predate this now
    ; set AL explicitly rather than leaving it to whatever their last compare
    ; happened to load.
    cmp al, DRVE_OK
    je .nohw
    cmp al, DRVE_NERR
    jb .no
.nohw:
    mov al, DRVE_HW
.no:                            ; (CF = 1 already off the `jb`; the
    stc                         ; DRVE_HW arm needs it set)
    retf

%ifdef HMA_DRV
; -----------------------------------------------------------------------------
; %1_hma - drv_hma_try: run a just-loaded driver from the HMA instead (image
;          internal; docs/plans/HMA-PLAN.md 5)
; in:  BX = the row: DRVR_SEG/DRVR_PARA/DRVR_ENT live, the image checked and its
;      bss zeroed, and NOTHING of it run yet; ES = that image's claim, which
;      drv_load_row loaded for the read and dskw_read_x and drv_check
;      both keep
; out: nothing. Either the row names a segment in the HMA, the claim is freed
;      and DRVR_DISP/DRVR_ENT are offsets from DRV_HMA_ORG - or nothing at all
;      changed and the driver runs from the heap as it always did
; clobbers: AX, DX, ES - its one caller, %1_att, runs inside drv_load_at's
;      bank of AX..BP and ES, which spends none of the three after
;
; COLDHMA.SYS's tail decides, and it decides on the BYTES: it carries a
; relocation table for each driver the build assembled twice, keyed by a hash
; of the org-0 image - which covers the header's bss byte, so the table's own
; image + bss is the length it copies - and copies, reads back and relocates
; in the HMA. A driver it has no table for, a pool with no room and a copy
; that does not read back all leave the claim exactly as drv_load filled it.
; That is what lets this be the last step of a load rather than a load of its
; own.
; -----------------------------------------------------------------------------
%1 %+ _hma:
    cmp word [api_coldseg], HMA_SEG ; drv_hma_door, written out: .cold is
    jne .out                    ; not up there, so neither is the pool
    mov al, ROMF_HPLACE         ; ES = the checked image, its bss zeroed
    call far [rom_mfp]          ; CF = 0: AX = the segment it runs at now
    jc .out
    xchg ax, [bx+DRVR_SEG]      ; the row names the HMA from here...
    xchg dx, ax                 ; ...and DX the claim it was read into
    and word [bx+DRVR_PARA], 0    ; no heap held
    mov word [bx+DRVR_DISP], DRV_HMA_ORG + PKG_DISP
    add byte [bx+DRVR_ENT+1], DRV_HMA_ORG >> 8  ; (the low byte is the same)
    push bx
    mov bx, MEM_K_DRV
    call COLD_SEG:mmf_mem_free  ; the claim: nothing points into it
    pop bx
.out:
    ret
%endif

; -----------------------------------------------------------------------------
; %1_tier - drv_tier: tell the published driver which tier the user wants (SPEC.md 34.8)
; in:  AH = SND_RT_*
; out: CF = 0 it took (or there was nothing to tell); CF = 1 it refused, and
;      AL = the DRVE_* saying why
; clobbers: AL (flags)
;
; The tier arrives in AH rather than being read out of [snd_route], because the
; two callers disagree about what that byte means at the moment they call.
; Boot has already loaded the setting and is telling the driver about it;
; the Control Panel is asking WHETHER a tier can be had and only stores it if
; the answer is yes. Passing the candidate keeps the panel from having to set
; the setting and roll it back - a rollback that has to run on a path that
; already failed.
;
; SND_RT_AUTO means a fresh SYSTEM.CFG and "whatever answered", which is what
; attach already left, so it is not sent. A driver that does not implement
; DRVV_TIER answers CF=1 and its caller reports that - there is nothing to
; undo, since the verb's contract is that a refusal changes nothing.
;
; The row comes from [drv_owner] - the row whose services are published, which
; is the only driver a tier could be about. At boot that is the row drv_publish
; has just armed, so the attach path needs to pass nothing.
;
; The re-publish is not optional: a tier change alters the service table, and
; the kernel's copy is what every later dispatch reads.
;
; EVERYTHING IS SAVED, AH INCLUDED, because drv_call is a far call into code
; the kernel did not write: a driver may clobber any register it likes and the
; two callers here are mid-something. The Control Panel calls this holding DI
; and BP as its pane origin and then redraws with them; with DI eaten by the
; driver's DMA claim the redraw went to an off-screen x and the page simply did
; not change, which reads exactly like a click that never arrived. AH is saved
; for the same reason and gives this the clobber list its header claims - the
; caller's requested tier is what it stores on the way out.
; -----------------------------------------------------------------------------
%1 %+ _tier:
    push ax                     ; AH, the tier, among them
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    cmp ah, SND_RT_AUTO
    je .ok                      ; unset: leave attach's answer alone
    mov bx, [drv_owner]
    or bx, bx
    jz .ok                      ; nothing is published: nothing to tell
    mov al, DRVV_TIER
    call %1 %+ _call            ; out: CF, AL = why not, SI = the table it
    jc .no                      ; now has
    mov es, [bx+DRVR_SEG]
    call %1 %+ _publish
.ok:
    clc
.no:
    mov bp, sp                  ; AL IS THE OUTPUT and only AH comes back: AL
    mov [bp+14], al             ; is written over the banked AX's low byte
    pop es                      ; (SS:SP+14, over es, bp, di, si, dx, cx and
    pop bp                      ; bx), and the pops put the rest back -
    pop di                      ; `mov` and `pop` write no flag, so CF is the
    pop si                      ; driver's
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; %1_publish - drv_publish: publish an attached driver's service table
; in:  ES = the driver's segment, SI = its service table offset, BX = the row
; out: nothing (all registers preserved)
;
; THE TABLE STAYS IN THE DRIVER (kernel size pass 19, histsys-7): what is
; published is its OFFSET, [drv_svco] for the class, read in place through the
; class's segment by drv_cls_svc_x - every DRV_VER-14 driver's table is whole
; (DSV_FLOOR), so there is nothing to clamp or zero-fill. Class 1 alone is
; still COPIED, all DSV_SIZE bytes, for the reason dsk_get_dir stages a
; directory entry: snd_tick runs inside IRQ0 and does not point a segment
; register anywhere to find out whether it has work, and snd.inc's twenty
; `[drv_svc+DSV_*]` reads are each a near read. DRVC_POINT publishes no table
; (offset 0). DRVC_EMS DOES since kernel size pass 19: its one live cell,
; DSV_PKGCALL, rode its far pointer's offset half, which cost .text in every
; reader and EMS.DRV 34 bytes of zeros to stop.
; -----------------------------------------------------------------------------
%1 %+ _publish:
    push ax
    push cx
    push si
    push di
    mov al, [bx+DRVR_CLASS]
    cmp al, DRVC_POINT          ; USBMOUSE.DRV publishes no table (SPEC.md
    je .notab                   ; 9.12.5.4). EMS.DRV does, since pass 19
    cmp al, DRVC_SOUND
    jne .owner
    push si                     ; CLASS 1: THE COPY, whole - the driver's
    mov di, drv_svc             ; table is DSV_FLOOR = DSV_SIZE long, so no
    mov cx, DSV_SIZE / 2        ; cell of it is the name string after it
.copy:
    mov ax, [es:si]
    mov [di], ax
    inc si
    inc si
    inc di
    inc di
    loop .copy
    pop si                      ; (its drv_svco word is never read)
    jmp short .owner
.notab:
    xor si, si                  ; offset 0: drv_cls_svc_x refuses the class
.owner:
    mov al, [bx+DRVR_CLASS]     ; which row these belong to, so a detach can
    xor ah, ah                  ; take them away again... drv_cls_idx and
    dec ax                      ; drv_cls_fp_x, written out WITHOUT their range
    shl ax, 1                   ; test: every row that reaches here has a class
    xchg di, ax                 ; in 1..DRVC_MAX - a drv_tab row whose header
    mov [di+drv_owner], bx      ; drv_check held to it, or the [drv_owner] row
    or di, di                   ; this wrote - and DRVC_OVL rows stop before
    jz .fp                      ; the attach. CLASS 1 HAS NO OFFSET WORD
    mov [di+drv_svco], si       ; (drv_svct starts at class 2, so its would be
.fp:                            ; drv_owner's last), and the table's offset
    shl di, 1                   ; goes BEFORE the segment: the segment is what
    add di, drv_fptr            ; arms the class
%ifdef HMA_DRV
    mov ax, [bx+DRVR_DISP]      ; THE OFFSET HALF FIRST, from the row: PKG_DISP
    mov [di], ax                ; for a heap driver, DRV_HMA_ORG + PKG_DISP
%endif                          ; for one in the HMA, DRVC_EMS's door. Ahead
    mov ax, [bx+DRVR_SEG]       ; of the segment because the segment is what
    mov [di+2], ax              ; arms the pair: snd_tick far-calls through
                                ; it inside IRQ0, and with the segment first
                                ; a tick between the two stores reached an
                                ; HMA driver at its segment's 000Ch - the
                                ; BIOS ROM (kernel size pass 12)
    pop di
    pop si
    pop cx
    pop ax
    ret

; %1_call - AL = the verb, BX = the row -> the driver's answer: BP from
;           DRVR_ENT, then drv_call through this image's hop
%1 %+ _call:
    mov bp, [bx+DRVR_ENT]
    call %2                     ; drv_call, through this image's KGO_PAIR
    dw drv_call                 ; hop (it keeps BP)
    ret
%endmacro

section .cold

; -----------------------------------------------------------------------------
; drv_unload - take one driver back down (SPEC.md 51.3)
; in:  AL = row index
; out: nothing (all registers preserved)
;
; Detach first, free second, and never the other way round: the detach verb is
; what silences the chip and unhooks the IRQ, and freeing the claim under a
; live interrupt vector points that vector at whatever claims the memory next.
; Detach cannot fail - a driver able to refuse to let go would be a driver the
; user cannot turn off.
;
; Everything is saved for drv_tier's reason: the detach verb is a far call into
; code the kernel did not write, and the Drivers page calls this holding DI and
; BP as its pane origin.
; -----------------------------------------------------------------------------
drv_unload_x:
    call kentc_bp               ; KENT: push ax..bp






    call drv_row_x
    cmp word [bx+DRVR_SEG], 0
    je .out
    cmp word [bx+DRVR_ENT], 0
    je .free                    ; never attached: nothing could have spawned
    mov al, DRVV_DETACH
    call drv_call_ent           ; ...which loads the BP the test above read
                                ; (kernel size pass 17, -1)
    ; Other drivers (including a pen at rest) may keep a worker for the
    ; whole session. Only this row's workers can still return into its image.
    mov dx, bx                  ; row * 16 is its T_FLAGS owner tag, and
    sub dx, drv_tab - (TF_SERVICE | TF_FSX) ; +3 is the `or` of both bits
                                ; into its low nibble: a worker's T_FLAGS is
                                ; that or that less TF_FSX, which drv_task_x
                                ; alone writes. The tag in DL and the tick in
                                ; AX, whose `mov ax, [moffs]` is a byte under
                                ; DX's (kernel size pass 23, -3)
    mov cx, 91                  ; ~5s: dozens of wakes for a worker that
    mov ax, [ticks]             ; needs one
.wait:                          ; ONE scan site, inline (kernel size pass 23)
    pushf
    cli                         ; the slot cannot exit and be reused mid-scan
    mov di, sch_tasks
.scan:
    mov dh, [di+T_FLAGS]
    or dh, TF_FSX
    cmp dh, dl
    jne .next
    cmp byte [di+T_STATE], 0
    jne .live
.next:
    add di, T_SIZE
    cmp di, sch_tasks + MAX_TASKS * T_SIZE
    jb .scan
    popf                        ; no live worker of this row: into .free
.free:                          ; (the wait is below the tail now, so this
    call drv_release            ; falls where it jumped - kernel size pass
.out:                           ; 23, -2)
    jmp kretc_bp
.live:
    mov [di+T_FLAGS], dl        ; TF_FSX on: allow final cleanup on a
                                ; fullscreen suspend (the tag's own bits,
                                ; kernel size pass 23, -1)
    popf
    call KERNEL_SEG:cw_task_yield
    cmp ax, [ticks]
    je .wait                    ; same tick: let the others run again
    mov ax, [ticks]
    loop .wait
    jmp short .out              ; a worker that never died is a driver bug.
                                ; The row stays loaded and the image stays
                                ; claimed - a leak, never a free under a CS
                                ; that still points into it

; -----------------------------------------------------------------------------
; drv_shutdown - take every loaded driver down, for reboot (SPEC.md 51.2)
; in:  nothing
; out: nothing (all registers preserved)
;
; int 19h resets no hardware: a hooked Sound Blaster would ride across it
; with its IRQ vector pointing into a heap segment the next boot reuses, the
; line unmasked at the 8259, and an auto-init DSP+8237 transfer still moving
; memory. The full drv_unload per row rather than a bare quiesce verb, so
; there is exactly ONE teardown path - main's snd_unhook did this for the
; resident card code, and the obligation moved here with the code.
; -----------------------------------------------------------------------------
drv_shutdown_x:
    push ax
    xor ax, ax                  ; AL = the row, counted in AL itself: drv_unload_x
.next:                          ; is a KENT routine and hands AX back as it
                                ; was given (kernel size pass 17, -5: CX was
                                ; the counter, copied into AL every pass).
                                ; NO loaded-row pre-check: drv_unload_x's own
    call drv_unload_x           ; first three instructions are drv_row_x and
    inc ax                      ; `cmp word [bx+DRVR_SEG],0 / je .out`, so an
    cmp al, DRV_MAX             ; unloaded row already returns having done
    jb .next                    ; nothing. It costs one extra prologue per
                                ; unloaded row, at most five, once, on the way
    pop ax                      ; to int 19h - and it frees BX with it
    retf

; -----------------------------------------------------------------------------
; drv_release - give the image's claim back and disarm the row (internal)
; in:  BX = row ptr
; out: nothing (all registers preserved)
;
; The KENT ladder's frame (kernel size pass 17, -7): it banks CX and BX as
; well as the four this used to push, so the table clear's CX and the owner
; sweep's BX need no bank of their own and the tail is one rung.
; -----------------------------------------------------------------------------
drv_release:
    call kentc_di               ; KENT: push ax..di
    mov dx, [bx+DRVR_SEG]
    or dx, dx
    jz .out
%ifdef KERN_MEGA
    push bx                     ; ITS CLAIMS ABOVE 1MB (OS88_DRV_HICLAIM,
    mov bx, dx                  ; item 83), owned 0C0h | row in the pool's
    call drv_row_ix_of          ; table and not in mem_tab, go back with it
    jc .nohc
    or al, 0xC0
    call KERNEL_SEG:mx_relallf
.nohc:
    pop bx
%endif
    mov al, [bx+DRVR_CLASS]     ; disarm DISPATCH before a byte is freed:
    call drv_cls_idx            ; snd_tick far-calls through drv_fseg inside
    jc .novol                   ; IRQ0, and a tick landing between the free
    shl di, 1                   ; and a later disarm ran freed code. The
    cmp bx, [di+drv_owner]      ; single word store is atomic against it
    jne .novol                  ; ...AND A ROW THAT DOES NOT OWN THE SLOT HAS
                                ; NO VOLUMES TO DROP: osapi_vol_fence only
                                ; answers the driver whose class is published,
                                ; so a row that never published can never have
                                ; registered one - while the class ladder
                                ; below, reached with the row's class in AL,
                                ; would drop the volumes of whoever DOES own
                                ; it. That is a refused second DRVC_FILE
                                ; driver (51.2.1) unmounting the RAM disk on
                                ; its way back out, and it was visible: the
                                ; drive zone left the desktop the moment the
                                ; cable was ticked
    push di                     ; (the owner slot, for the store below)
    call drv_cls_fp_x           ; CLSCF: a loaded row's class - every class has an fptr
                                ; AL survives drv_cls_idx, which writes DI
    and word [di+2], 0          ; alone. (The OFFSET half is left as it is:
                                ; with HMA_DRV drv_publish writes it ahead of
                                ; the segment on every load, so nothing reads
                                ; it while the segment is 0)
    pop di                      ; --- what was drv_svc_clear, written at its
    and word [di+drv_owner], 0  ; one call (kernel size pass 15, -19): the
    or di, di                   ; owner - which is what drv_cls_svc_x refuses
    jnz .nosvc                  ; an unpublished class by, its offset word
    mov di, drv_svc             ; left as it is (kernel size pass 19) - and
    mov cx, DSV_SIZE / 2        ; for CLASS 1 the copy, which snd.inc reads
    call dsk_ent_zero.zero      ; without asking: a word at a time through
                                ; DS:DI - disk.inc's loop, which touches DI,
                                ; CX and nothing else, so AX and ES need no
                                ; bank (kernel size pass 16, -8), and CX is
                                ; the ladder's (pass 17). AL the class still
.nosvc:
    call cp_drv_gone_x            ; a page this driver owned is on screen no
                                ; longer, and [cp_sel] must not name it
                                ; (SPEC.md 31.9)
                                ; A VOLUME BELONGS TO A CLASS, and AL still
                                ; holds it, the table clear above and cp_drv_gone_x
                                ; both banking AX. dsk_vol_drop_drv takes it
                                ; and drops only THAT class's rows, or
                                ; unticking the network driver would unmount
                                ; the hard disk - which unticking SOUND once
                                ; did, on a machine with both. **IT IS ASKED
                                ; FOR EVERY CLASS** (kernel size pass 12). It
                                ; was asked for a LIST of them, and the list
                                ; was a second opinion about which drivers
                                ; serve volumes that went stale twice: the
                                ; DRVC_FILE arm was missing (unticking the RAM
                                ; disk left a mounted volume whose image had
                                ; been freed), and SPEC.md 62.9.19's second
                                ; file class had to be taught it again. A row
                                ; carries the class dsk_vol_add found its
                                ; driver published under, so a class that
                                ; registers no volume has no row to match and
                                ; the walk drops nothing - once per unload
    call dsk_vol_drop_drv_x       ; every volume this driver registered goes
                                ; BEFORE its claims do (SPEC.md 51.8): a
                                ; mounted volume whose transport has been
                                ; freed is a read into whatever claims that
                                ; memory next
.novol:
    xor ax, ax                  ; ...and drv_call is disarmed the same way.
    mov [bx+DRVR_ENT], ax       ; ENT FIRST: KBM_SCAN reads PC1MOUSE's image
                                ; only while ENT is set, so it goes before
                                ; SEG, and a reload cannot pair a stale ENT
                                ; with a fresh claim it has not read yet
    mov [bx+DRVR_SEG], ax       ; The class byte AL was spent above, and two
    mov [bx+DRVR_PARA], ax        ; register stores beat two immediate ones by
                                ; four bytes against the two the zero costs
%ifdef HMA_DRV
    mov [bx+DRVR_DISP+1], al    ; ...and a row that ran from the HMA is a
%endif                          ; heap row again: E00C -> PKG_DISP, AL is 0
    mov bx, dx                  ; anything the DRIVER itself claimed is owned
                                ; by its segment (mem_own), so sweep those
    call mem_free_owner_x         ; FIRST - the image's own free below takes
%ifdef HMA_DRV                  ; that segment out of existence, and a claim
    mov al, ROMF_HDROP          ; whose owner word no longer names anything
    call drv_hma_door           ; could never be found again. The mem_free_rec
    jnc .hma                    ; fence (SPEC.md 50.4), for a driver. ...AND
%endif                          ; ITS BLOCKS IN THE HMA, by the same owner
                                ; (HMA-PLAN 5): its buffers, and its image if
                                ; that is where it ran - CF = 0 then, which
                                ; leaves no claim to free
%ifdef KERN_MEGA
    call mem_ishidx             ; an image ABOVE 1MB (drv_hi): its pool block
    jc .lowimg                  ; and its selector pair go back, there being
                                ; no claim
    xchg ax, dx
    call MEGA_SEL_CODE:mega_drvhifree
    xchg ax, dx
    jmp short .hma
.lowimg:
%endif
    mov bx, MEM_K_DRV
    call mem_free_x
.hma:                           ; BX is the ladder's to restore
.out:
    jmp kretc_di

%ifdef KERN_MEGA
; -----------------------------------------------------------------------------
; drv_hi - a just-loaded driver ABOVE 1MB (kern_mega, KERN-MEGA-PLAN item 82)
; in:  BX = the row, ES = its image: checked, bss zeroed, nothing of it run
; out: nothing; ES = the image wherever it now is. Either the row names a
;      selector pair over a copy in the extended pool and the claim is gone,
;      or nothing changed. Only in protected mode, and only for an image whose
;      header says OS88_DRV_HIGHOK (bit 7 of DRV_H_DSV)
; -----------------------------------------------------------------------------
drv_hi:
    cmp byte [mega_on], 0
    je .out
%ifdef VID_EXT
    cmp bx, vesa_row            ; VESA.DRV loaded in protected mode (a run-time
    je .out                     ; attach) stays low: vx_attach's 4F00h/4F01h
%endif                          ; write the image's own buffers through a
                                ; reflection, which reaches nothing above 1MB
                                ; (SPEC.md 120.17)
    test byte [es:DRV_H_DSV], 0x80
    jnz drv_hi_move             ; (a tail jump: drv_hi_move's ret is this
.out:                           ; one's - kern_mega size pass 3, -3)
    ret

; drv_hi_move - BX = a row whose image (at ES, a conventional claim) may move
; now -> copied into a pool block owned MX_KDRV under a code/data pair, every
; word that named it re-pointed at the DATA half by mem_region_reloc - the
; compactor's own walk, so drv_tab, the class fast paths, ss_row, the claim
; owners and the IRQ vectors (and through them the IDT) all follow - and the
; claim freed. Or, with no room or no entry, nothing changed. ES = the image
; after. Clobbers nothing else
drv_hi_move:
    push ax
    push cx
    push dx
    mov al, [es:DRV_H_BSSP]     ; the bss's paragraphs x 16 by a byte mul
    mov ah, 16                  ; (kern_mega size pass 3, -2)
    mul ah
    add ax, [es:DRV_H_IMG]
    xchg ax, cx                 ; CX = image + bss, the bytes it runs in
    mov ax, es
    push bx
    mov bl, MX_KDRV             ; (moved by the compactor, 14.37)
    call MEGA_SEL_CODE:mega_imghif ; AX = the pair's DATA selector
    pop bx
    jc .out
    push bx
    push bp
    mov dx, ax
    call drv_hi_ivt             ; (the vectors a real-mode attach hooked)
    mov bx, es                  ; every holder: the old segment -> the pair
    mov bp, mem_region_reloc
    call ct_cw_mem_disp         ; (the `.cold` door, vsp1, -2)
    pop bp
%ifdef VID_EXT
    lea ax, [bx-8]              ; VESA.DRV's hook names the image's CODE half
    cmp ax, [vx_ep+2]           ; (mega_vxpm), which the walk - asked about
    jne .novx                   ; the DATA half - never matches: it follows
    xchg ax, dx                 ; here, inside the boot's cli (SPEC.md 120.17)
    sub ax, 8                   ; DX = the new pair's DATA half, spent: the
    mov [vx_ep+2], ax           ; `mov dx, bx` below reloads it (vsp1, -1)
.novx:
%endif
    mov dx, bx                  ; ...and the claim it was read into, which
    mov bx, MEM_K_DRV           ; nothing names now
    call mem_free_x
    pop bx
    mov word [bx+DRVR_PARA], 0    ; no heap held
    mov es, [bx+DRVR_SEG]
%ifdef MEGA_E9
    call MEGA_SEL_CODE:mega_drvsayf ; its name to the debug port
%endif
.out:
    pop dx
    pop cx
    pop ax
    ret

; drv_hi_ivt - DX = the pair's DATA selector, ES = the image (a conventional
; claim): every hardware IRQ vector (08h-0Fh, 70h-77h) naming the image's
; PARAGRAPH re-pointed at the pair's CODE half (DX - 8). A driver that hooks
; its line at a REAL-MODE attach - the boot's, before mega_enter: SOUND.DRV
; since its IRQ is the attach's (SPEC.md 34.5.7) - wrote that paragraph, and
; mem_region_reloc, which is asked about the SELECTOR, never matches it: the
; vector stayed on the freed claim and the card's first block IRQ ran there
; (KERN-MEGA-PLAN 14.130). The reloc's own mega_ivt_syncf then rebuilds the
; gates. Every register kept
drv_hi_ivt:
    push ax
    push cx
    push si
    push es
    push dx
    mov ax, es
    KPARA                       ; AX = its paragraph, off its descriptor
                                ; (mega_s2segc: DX kept - kern_mega size
                                ; pass 3, -12)
    sub dx, 8                   ; DX = the CODE half
    MEGA_SEG0 es
    mov si, 0x08 * 4 + 2
    call .w
    mov si, 0x70 * 4 + 2
    call .w
    pop dx
    pop es
    pop si
    pop cx
    pop ax
    ret
.w:
    mov cx, 8
.l:
    cmp [es:si], ax
    jne .n
    mov [es:si], dx
.n:
    add si, 4
    loop .l
    ret

; drv_row_ixf - drv_row_ix_of for a FAR caller (mega.inc's claim arm)
drv_row_ixf:
    call drv_row_ix_of
    retf

%endif

; -----------------------------------------------------------------------------
; drv_task - a driver's worker task, spawned and ended (SPEC.md 51.7)
;
; in:  AX = the near entry offset in the driver's OWN segment, or 0 meaning
;      "this IS the worker, and it is exiting"; DH = an argument word's high
;      half, which lands in the new task's DH; ES = the caller's DS, stamped
;      by the slot's X stub
; out: spawn: CF = 0 and AL = the task slot; CF = 1 refused.
;      exit:  NEVER RETURNS.
; clobbers: AX (an output), CX (the spawn's stack size, which it always
;           was), flags
;
; A driver cannot use OSAPI_TASK_SPAWN, and the reason is the thing that makes
; that call safe: inst_pkg_spawn's fence is a chain of five tests all keyed on
; an INSTANCE RECORD (SPEC.md 20.6), and a driver has none - no window, no
; record, no I_SPTR to be identical to. So this is its own slot with its own
; fence, rather than a sixth branch blunting that one.
;
; The fence is the same SHAPE: the caller's segment must be the segment of a
; driver whose services are currently published, in any class. ES is the
; caller's DS and a driver's DS is its own segment, so `ES == some class's
; published segment` (drv_pub_seg) is an identity test, not an
; approximation. One consequence to know: a driver cannot spawn from ATTACH,
; because drv_publish arms the class's slot only after attach returns. Spawn
; from DRVV_READY or a service call, which is where a stream opens anyway.
;
; T_INST is 0xFF - a driver has no instance, so the Task Manager bills its
; worker to System, where its memory already is (MEM_K_DRV). That is why DL
; is not the caller's to set and DH is: task_spawn's argument word puts DL in
; T_INST and hands the whole of DX to the task. DH is how a driver gives its
; worker something PER-TASK - a stream generation, say - which a variable
; cannot do: a close and a re-open between the spawn and the worker's first
; instruction would leave both workers reading the second stream's value.
;
; **The exit half is not a convenience.** drv_unload FREES THE DRIVER'S IMAGE,
; so a worker still on the run queue would leave the scheduler holding a stack
; frame whose CS points at memory the next claim takes. A driver's DRVV_DETACH
; tells its workers to die, and AX = 0 is how each one says it has - but the
; authoritative wait is the KERNEL'S, in drv_unload, on [drv_wcnt]: the count
; goes up inside the spawn's IF=0 window and comes down inside task_exit's, so
; zero means no task's CS points into the image - there is no instant at which
; a worker has "said" it is gone and still has instructions left to run there,
; which is exactly the gap a driver-side flag cannot close. task_exit takes no
; release byte (BX = 0): a driver owns no instance record for one to live in.
;
; The exit half must NEVER be refusable for a real worker: a never-returns
; call that returns falls off the end of the caller's die path into whatever
; bytes follow it. So exit is fenced on "ES is a loaded driver's image
; segment" (drv_owns_seg), not on [drv_fseg] alone - a second driver's worker
; exiting while another driver's services are published still dies cleanly.
; -----------------------------------------------------------------------------
drv_task_x:
    push bx
    push dx
    mov bx, es
    or bx, bx
    jz .fail
    or ax, ax
    jz .exit
    call drv_pub_seg            ; spawn: only a PUBLISHED driver, and only its
    jc .fail                    ; own segment, may ask - published and not
                                ; merely loaded, because drv_publish arms the
                                ; fence after attach returns and a worker
                                ; spawned from attach outlives a refusal
    cmp ax, DRV_HDR_SZ          ; an entry inside its own image, past the
    jb .fail                    ; header - the ld_check_hdr test
    mov dl, 0xFF                ; DL -> T_INST: no instance (SPEC.md 8/28);
                                ; DH is the caller's, and reaches the task
    mov cx, SCH_DRV_STK         ; ...and the stack every driver worker gets
                                ; (SPEC.md 8.7): a driver has no header to
                                ; declare one in, so the kernel picks, and the
                                ; number is cut from the only driver worker in
                                ; the tree
    pushf
    cli                         ; count-then-spawn in one IF=0 window: counted
    inc byte [drv_wcnt]         ; BEFORE the task can run, so the count never
    KDOOR task_spawn                          ; lags a worker that spawned and died at once
    jc .spfail                  ; (task_spawn preserves IF, so nothing runs
                                ; until our popf)
    xchg ax, dx                 ; DX = the slot task_spawn answered, AH = 0
                                ; with it (DX is the caller's again at .out).
                                ; BX is still ES: drv_pub_seg and the door
                                ; both keep it (kernel size pass 23, -2)
    call drv_row_ix_of          ; a published driver necessarily has a row
    mov cl, 4                   ; (CX is SCH_DRV_STK's already: CL is free)
    shl al, cl                  ; high nibble = owning drv_tab row: a driver's
    or al, TF_SERVICE | TF_FSX  ; worker is service plumbing and survives the
%ifdef DRV_PEN                  ; fsx freeze (SPEC.md 53.2)...
    cmp al, (pen_row - drv_tab) | TF_SERVICE | TF_FSX ; (row * 16 is its tag)
    jne .flags                  ; ...except the pen's, which reads the
    xor al, TF_FSX              ; desktop's mode 6 CRTC. Its row by the tag
.flags:                         ; rather than by DRVR_SEG: a loaded row's
%endif                          ; segment names no other row, and a segment
                                ; no row has is tag DRV_MAX, which is no
                                ; row's (kernel size pass 23, -2)
    mov bx, dx                  ; stamped inside the same IF=0 window, so no
    mov cl, 3                   ; tick can scan the record before the bits
    shl bx, cl                  ; are on. (BX = the slot: AH was 0)
    mov [bx+sch_tasks+T_FLAGS], al
    xchg ax, dx                 ; AX = task_spawn's answer again
    popf                        ; (no bank of BX round the stamp: .out pops
                                ; the caller's, and nothing between reads it -
                                ; kernel size pass 17, -2)
    CLC_OR_STC .fail            ; CF = 0 spawned, or (.fail) CF = 1 - the
.out:                           ; refusals are BELOW the exit now, so the
    pop dx                      ; success falls into it (kernel size pass
    pop bx                      ; 20, -2: its `clc` / `jmp short .out`)
    retf
.spfail:
    dec byte [drv_wcnt]         ; refused: no task was made
    popf
    jmp short .fail             ; ...and .fail's `stc` is the answer
.exit:
    call drv_owns_seg_x           ; CF = 0: ES is some loaded row's image
    jc .fail
.die:
    cli                         ; IF=0 through task_exit (it would cli again
    dec byte [drv_wcnt]         ; anyway): the count moves in the SAME window
    xor bx, bx                  ; as the death publish, and this NEVER
    call KERNEL_SEG:cw_task_exit ; RETURNS - the two pushes above die with the
                                ; task's stack, and so does the return address
                                ; this call leaves. A `jmp` to a cw_ shim
                                ; happens to work only while the target never
                                ; comes back; a call works either way

drv_cfg_macros:                 ; NOT CALLED, and not a routine: it ENDS
                                ; drv_task_x's extent. tools/os88ovlchk.py
                                ; classifies a proc by the returns between its
                                ; label and the next TOP-LEVEL one, and the
                                ; next one here is 600 lines away past the
                                ; CFG_* macro bodies below - whose eleven
                                ; near `ret`s mixed with this `retf` made
                                ; drv_task_x unjudgeable, so the far call in
                                ; kernel.asm went unchecked. A macro-pasted
                                ; label is one the tool cannot see; see
                                ; ovl_cfg_load for the same problem

; =============================================================================
; The settings file (SPEC.md 51.5), AS TWO MACROS AND NO RESIDENT BYTES (51.5.3)
;
; SYSTEM.CFG in the system disk's root: signature + container generation + one
; keyed record per setting. It goes through the ordinary file API, so it is an
; ordinary file - deletable, copyable and readable from DOS - and a missing or
; malformed one means "the defaults in drv_tab", never an error.
;
; **IT IS PARSED TWICE IN A MACHINE'S LIFE AND WAS RESIDENT FOR ALL OF IT.**
; drv_boot reads it before the first paint and the Control Panel writes it when
; it closes; nothing else in the kernel, in a package or in a driver names one
; of these routines. So the code lives where its callers do and nowhere else:
; the BOOT half in the overlay (SPEC.md 2.5.1, which is what lets an overlay
; entry run after the mount at all) and the SAVE half in CTRL.DRV's image
; beside cp_flush_x. Both run with CS = their own image and DS = KERNEL_SEG,
; which is why one macro serves both: every kernel reference is unchanged and
; only the parser's OWN tables need `cs:`.
;
; THE TWO THINGS THAT STAY, and each is a rule rather than an oversight (the
; two filenames are STAGED by each image since kernel size pass 16):
;   * `drv_cfg`, the settings struct - osapi_drv_cfg hands a driver its blob
;     out of it at any moment in the session (SPEC.md 51.9), so it is live
;     state and not scaffolding;
;   * the far entries below, four bytes each, because a call out of an image is
;     a far call.
;
; WHAT IT COST TO WRITE IT ONCE: the two instantiations differ by a prefix and
; by which macro is expanded. A hand-copied second parser would be the thing
; SPEC.md 51.5 exists to prevent, one level up - a reader and a writer that can
; disagree about what a key means.
; =============================================================================

section .modc                   ; **THE MACROS BELOW ARE IMAGE CODE, AND THIS
                                ; LINE IS WHAT SAYS SO.** They emit nothing
                                ; here - a %macro is preprocessor - but
                                ; tools/os88ovlchk.py reads SOURCE, so a body
                                ; defined inside a `.cold` block is linted
                                ; against .cold's rules and every `cs:` in it
                                ; is reported as rule 2's assumption. The
                                ; contract these bodies actually run under is
                                ; a module's and an overlay's, which is the
                                ; same contract (CS = the image, DS =
                                ; KERNEL_SEG), and `.modc` is the stricter of
                                ; the two - it keeps the `lods` refusal
                                ; (SPEC.md 2.8.6) that .boot2 does not have, and
                                ; that is exactly the rule this code has to
                                ; obey. Back to .cold below the last %endmacro.

; -----------------------------------------------------------------------------
; VGC_FORCE - Force Color (SPEC.md 39.28): undo a VGA BIOS's POST verdict of
;             "monochrome display", in its record and on the glass
; in:  nothing (DS is banked: nothing of the kernel's is read)
; out: nothing; every register preserved
;
; A macro only so it sits beside the settings it serves: it is expanded ONCE,
; as cp_vgc_force in CTRL.DRV's SETTINGS CORE (SPEC.md 2.8.7), which the boot
; reaches through SC_OP_VGC (drv_boot_x) and the panel near. Not in the boot
; overlay, which had 25 bytes for it, and not resident.
;
; The equipment word 40:10h is NOT touched: vid_cga_equip owns it around
; every mode set the kernel makes (SPEC.md 39.6, 39.28).
; -----------------------------------------------------------------------------
%ifdef KERN_BIG
%macro VGC_FORCE 0
    push ax
    push bx
    push cx
    push dx
    push ds
    mov ax, 0x1A00              ; a VGA BIOS answers the DCC call; anything
    int 0x10                    ; else leaves AL as it was, and is left alone
    cmp al, 0x1A
    jne %%out
%ifdef KERN_MEGA
    MEGA_SEG0 ds                  ; segment 0 is the NULL selector (no zero:
%else                           ; AX is reloaded below before it is read)
    xor ax, ax                  ; DS = 0: the BIOS's records at 0:487h..489h
    mov ds, ax                  ; need no prefix, and nothing below reads the
%endif
    pushf                       ; kernel's own (kernel size pass 12)
    cli
    and byte [0x487], 0xFD      ; EGA info: not a monochrome monitor
    mov al, [0x488]
    and al, 0xF0
    or al, 0x09                 ; switches: colour enhanced display
    mov [0x488], al
    and byte [0x489], 0xF9      ; no grey-scale summing, no mono display
    popf
    mov ax, 0x1A01              ; DCC: VGA with an analog COLOUR display
    mov bx, 0x0008
    int 0x10
    mov ax, 0x1201              ; summing off for every later mode set
    mov bl, 0x33
    int 0x10
    ; ...and the palette on the glass now, which was loaded grey and which
    ; nothing will load again: DAC 0..63 = the EGA-compatible table a colour
    ; BIOS loads for 10h/12h. Gun bit k at 2Ah, gun bit k+3 at 15h, 6-bit.
    ; Under the lock of no interrupt so the index and its 192 data writes
    ; are one sequence; ~4 ms of IF=0 at 4.77 MHz, inside a serial byte
    pushf
    cli
    mov dx, 0x3C8
    xor bx, bx                  ; BL = the entry
    mov al, bl
    out dx, al
    inc dx                      ; 3C9h, auto-incrementing R, G, B
%%ent:
    mov bh, bl                  ; 10h/12h use the full six-bit EGA palette
    cmp byte [0x449], 6         ; the BIOS mode (DS still addresses the BDA)
    jne %%guns
    and bh, 7                   ; mode 6 uses RGB plus intensity on bit 4
    test bl, 0x10
    jz %%dim
    or bh, 0x38                 ; bright RGBI adds one third to every gun
    jmp short %%guns
%%dim:
    cmp bh, 6
    jne %%guns
    mov bh, 0x14                ; IBM RGBI brown: full red, half-strength green
%%guns:
    mov cl, 3                   ; red: bits 2 and 5, then green, then blue
%%gun:
    mov ah, bh
    shr ah, cl                  ; CF = the 2/3 bit (bit CL-1), and the 1/3
    sbb al, al                  ; bit (CL+2) lands on bit 2
    and al, 0x2A
    test ah, 4
    jz %%put
    add al, 0x15
%%put:
    out dx, al
    dec cl
    jnz %%gun
    inc bx
    cmp bl, 64
    jb %%ent
    popf
%%out:
    pop ds
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%endmacro
%endif

; -----------------------------------------------------------------------------
; CFG_SHARED - what both halves need: the struct <- the live state, and the
;              WANT bytes as one bitmap word
; in:  %1 = the image's label prefix
; -----------------------------------------------------------------------------
%macro CFG_SHARED 1

; %1_pack - the live settings into the struct. The cpc writer preserves all
; registers. The boot reader keeps AX (the read byte count); its sole caller
; %1_load already banks every other register this helper spends.
;
; The struct is KERNEL-PRIVATE and positional: only the FILE has to be
; self-describing. What a key the file does not carry falls back to is
; whatever this left behind, and at boot the live state IS the defaults - so
; there is no second copy of them to keep in step.
%if CFG_LASTKEY >= 128
  %error "%1_pack/_unpack/_deser read a struct offset with cbw: every key's CFG_* offset must sit under 128"
%endif
%1 %+ _pack:
    push ax
%ifidn %1, cpc
    push bx
    push cx
    push si
    push di
%endif                          ; writer keeps its complete register bank
%ifdef KERN_BIG
    xor ax, ax
%ifidn %1, cpc                  ; writer queries; boot seeds the default only
    call COLD_SEG:kl_control_x  ; QUERY has no file I/O or module activation
%endif
    mov [drv_cfg+CFG_KL], al
%endif
    mov si, %1 %+ _map          ; the table is the IMAGE's (51.5.3); the
    mov cx, DRV_CFG_MAPN        ; ADDRESSES in it are the kernel's, and DS
%%p:                            ; still names the kernel - so the `mov [di]`
    cs lodsb                    ; below is the store it always was. The row
    cbw                         ; is READ `cs lodsb` / `cs lodsw`: the
    xchg bx, ax                 ; struct offset (under 128, the %if below:
    cs lodsw                    ; so cbw is BH = 0) and then the live byte's
    xchg di, ax                 ; address - 4 bytes under the indexed loads
    mov al, [di]                ; and `add si, 3` (kernel size pass 18; the
    mov [bx+drv_cfg], al        ; blob's copy is the one that had to shrink)
    loop %%p

    ; The WANT bytes as one bitmap word, bit %1_bit[row] set = that row is
    ; wanted - and on kern_big the ANS bytes as a second, bit set = the USER
    ; answered that row (SPEC.md 51.5.4) - in ONE walk, inline: it was a
    ; routine per field sharing a body, called once each (kernel size pass
    ; 12: -13 bytes an instance, the boot blob's and CTRL.DRV's).
    ;
    ; **THE BIT IS NOT THE ROW, AND THAT IS THE WHOLE POINT OF THAT TABLE.** It
    ; was bit n = row n, which is why every row until then was APPENDED: the
    ; settings word is on the USER'S floppy and reordering drv_tab silently
    ; re-ticked it - a machine that had Ethernet on would come back with the
    ; Ram Disk on instead, with nothing on screen saying so. %1_bit gives each
    ; row a bit that does not move when the row does, so the PAGE's order
    ; (SPEC.md 31.1: most used first) and the FILE's format are independent
    ; things.
    ;
    ; The historical assignment is the order the rows were added in, which is
    ; what every SYSTEM.CFG in existence was written with:
    ;
    ;       sound 0   hard disk 1   ram disk 2   parallel link 3   ethernet 4
    ;
    ; **kern_small's differs and always did**, because its table never had the
    ; RAM disk row (SPEC.md 62.9.15) so the two after it sat one lower.
%ifidn %1, cpc
    push dx
%endif
    xor ax, ax                  ; AX = WANT
%ifdef KERN_BIG
    cwd                         ; DX = ANS (AX is 0, so its sign is)
%endif
    mov si, %1 %+ _bit
    mov cx, DRV_MAX
    mov bx, drv_tab
%%next:
    push cx
    mov cl, [cs:si]
    mov di, 1
    shl di, cl                  ; DI = this row's bit
    pop cx
    cmp byte [bx+DRVR_WANT], 0
    je %%nw
    or ax, di
%%nw:
%ifdef KERN_BIG
    cmp byte [bx+DRVR_ANS], 0
    je %%na
    or dx, di
%%na:
%endif
    inc si
    add bx, DRVR_SIZE
    loop %%next
    mov [drv_cfg+CFG_WANT], ax
%ifdef KERN_BIG
    mov [drv_cfg+CFG_ANS], dx
%endif
%ifidn %1, cpc
    pop dx
%endif
    mov al, [sch_coop]          ; the live mode, through DS (kernel size
    mov [drv_cfg+CFG_SCH], al   ; pass 20: the far call to sched_mode_get, -2)
    mov al, [vid_kind]          ; the adapter the machine is RUNNING as, which
    mov [drv_cfg+CFG_VID], al   ; on a machine that has never been asked is
                                ; exactly what vid_detect chose - so the file
                                ; records the probe's answer and a first save
                                ; changes nothing about the next boot
%ifdef KERN_BIG
    and byte [drv_cfg+CFG_VDM], CFG_VGCB ; ...and SPEC.md 39.19's arrangement
    mov al, [vid_dmode]         ; with it, under Force Color's bit, which no
    or [drv_cfg+CFG_VDM], al    ; kernel byte holds (CFG_VGCB)
    mov al, [vid_dlay]
    mov [drv_cfg+CFG_VDL], al
%ifdef OS88_THEME
%ifidn %1, cpc                  ; the WRITER's alone: the boot's pack only seeds
                                ; the struct before the file is read
    cmp byte [thm_kind], THM_WIN ; persist the selected Color preset as the
    jne %%theme_kind_saved      ; theme; Windows is a title-bar style only
    test byte [thm_cstrp], 4    ; old settings remain compatible until edited
    jz %%theme_kind_saved
    mov byte [drv_cfg+CFG_THM], THM_COLOR
%%theme_kind_saved:
%endif
%endif
%endif
%ifidn %1, cpc
    pop di
    pop si
    pop cx
    pop bx
%endif
    pop ax
    ret

%endmacro

; -----------------------------------------------------------------------------
; CFG_BOOT - read SYSTEM.CFG and apply it. The OVERLAY's half (SPEC.md 2.5.1),
;            reached once from drv_boot and never again
; in:  %1 = the image's label prefix
; -----------------------------------------------------------------------------
%macro CFG_BOOT 1

; %1_want_set - in AX = the bitmap. See %1_pack's walk for why the bit is not the
; row. Private to %1_unpack: AX/BX/CX/DX/SI and flags are spent. That
; caller reads none of them before reloading them, and %1_load owns the bank.
;
; **ONLY AN ANSWERED ROW TAKES THE FILE'S BIT** (SPEC.md 51.5.4): [drv_cfg+
; CFG_ANS] is stored into every row's DRVR_ANS here, and a row with it clear
; keeps whatever the boot already put in DRVR_WANT - a sniff's default, or 0.
; So a file saved on a machine with no disk cannot switch the next machine's
; disk off, and a file saved on one that had it cannot switch it on where
; there is none: that row was never the user's choice.
%1 %+ _want_set:
    mov si, %1 %+ _bit
    mov cx, DRV_MAX
    mov bx, drv_tab
%%ws_next:
    push cx
    mov cl, [cs:si]             ; CL = THIS ROW'S BIT, not its index
%ifdef KERN_BIG
    mov dx, [drv_cfg+CFG_ANS]
    shr dx, cl
    and dl, 1
    mov [bx+DRVR_ANS], dl
    jz %%ws_no                  ; unanswered: the machine's default stands
%endif
    mov dx, ax
    shr dx, cl
    and dl, 1
    mov [bx+DRVR_WANT], dl
%%ws_no:
    pop cx
    inc si
    add bx, DRVR_SIZE
    loop %%ws_next
    ret

; %1_unpack - the struct back out into the live bytes. Private to %1_load:
; its outer frame restores the reader's inputs, and no helper result is read.
%1 %+ _unpack:
    mov si, %1 %+ _map
    mov cx, DRV_CFG_MAPN
%%up_u:
    cs lodsb                    ; the row, as %1_pack reads it
    cbw
    xchg bx, ax
    cs lodsw
    xchg di, ax
    mov al, [bx+drv_cfg]
    mov [di], al
    loop %%up_u
%ifdef OS88_THEME
    mov al, [thm_kind]          ; the map above stored the theme; resolving
    call COLD_SEG:thm_set       ; the palette from it is not a store (76.5).
                                ; NO RANGE TEST HERE: thm_set owns both
                                ; refusals - an unknown kind and Color on a
                                ; machine with no colour - and a second
                                ; opinion at the caller is a second thing to
                                ; keep in step (SPEC.md 76.12.1). The byte is
                                ; still STORED on a build with no theme - the
                                ; map above did that - so the choice survives
                                ; a kernel swap (SPEC.md 76.13)
%endif
    mov ax, [drv_cfg+CFG_WANT]
%ifdef KERN_BIG
    cmp word [drv_cfg+CFG_ANS], byte -1
    jne %%ansok                 ; NO 'DA' RECORD - every file written before
    mov [drv_cfg+CFG_ANS], ax   ; SPEC.md 51.5.4: the rows it turned ON are
%%ansok:                        ; its answers, and every other row is the
                                ; machine's to decide (_load's sentinel)
    test ah, DRV_CFG_PCIBIT >> 8 ; BIT 11 WAS THE PCI ETHERNET ROW (SPEC.md
    jz  %%nopci                 ; 125.5), retired when ETHER.DRV took the
    or  al, DRV_CFG_ETHBIT      ; RTL8139 as a backend (72.25): a file that
    or  byte [drv_cfg+CFG_ANS], DRV_CFG_ETHBIT ; ticked it wants the
%%nopci:                        ; Ethernet row, answered. The next save
%endif                          ; writes bit 4 alone, and 11 stays unused
    call %1 %+ _want_set
    mov bp, ss_mins2idle        ; (wm_cbd: the boot's reader holds nothing
    call COLD_SEG:wm_cbd        ; in BP) the map above stored [ss_mins]; the
                                ; TICKS blk_pass compares against are derived
                                ; from it and clamped (SPEC.md 79.4), which is
                                ; not a store and so cannot be a map row
%ifdef KERN_BIG
    mov ah, [drv_cfg+CFG_KL]
    cmp ah, 4
    jbe %%klvalid
    xor ah, ah                  ; malformed/future ID keeps usable BIOS input
    mov [drv_cfg+CFG_KL], ah
%%klvalid:
%ifndef KERN_MEGA               ; mega activates after its font-pointer fixup
    or ah, ah
    jz %%klready                ; BIOS default reads no optional module
    mov al, 1                   ; SET, AH = validated saved layout
    call COLD_SEG:kl_control_x
%%klready:
%endif
%endif
    mov al, [drv_cfg+CFG_SCH]
    cmp al, 1
    ja %%up_out                    ; a byte from a future version: leave the
    pushf                       ; mode alone rather than pick nonsense. Else
    cli                         ; sched_mode_set's two stores, written out
    mov [sch_coop], al          ; (kernel size pass 13): the compare above has
    mov byte [sch_hold], SCH_WD_TICKS ; already made AL 0 or 1, which is the
    popf                        ; normalising it did, and a call to a far
                                ; entry was five bytes against these thirteen
%%up_out:
    ret

; %1_key - in AX = a key; out CF=0 and DI = its entry in %1_keys (read `cs:`),
; CF=1 = this kernel does not know it. Clobbers CX/DI and flags. The sole
; caller reloads CX with the table's expected length, or starts the next record.
%1 %+ _key:
    mov di, %1 %+ _keys
    mov cx, CFG_NKEY
%%scan:
    cmp [cs:di], ax
    je %%hit                    ; ...where CF = 0 already: the compare was
    add di, CFG_KESZ            ; EQUAL (kernel size pass 18: the `clc` and
    loop %%scan                 ; the second `pop cx / ret` went, -3)
    stc
%%hit:
    ret

; %1_deser - the file's records into the struct.
; in:  AX = bytes read into %1_buf
; out: CF = 0 the struct holds this file's settings; CF = 1 nothing usable
; clobbers: AX/BX/CX/DX/SI/DI and flags. %1_load owns their bank; after
; this call it tests CF alone, then %1_unpack reloads every input it needs.
;
; **Defaults first, records second.** %1_load packs the LIVE state before this
; runs, so a key that is absent - or present with a ver this kernel does not
; accept - leaves the DEFAULT in place rather than whatever the struct held.
;
; Every step is bounded by the byte count the read actually returned: a record
; header that would run past the end, or a len that would, ends the walk. A
; truncated or corrupt file therefore costs the settings it did not carry and
; nothing else - the same shape as every other hostile-input path here.
;
; THE BUFFER IS THE IMAGE'S, so every read of it takes `cs:` and the record
; copy at the bottom is hand-rolled: `movsb` reads DS:SI, which is the KERNEL,
; and a segment override on a string instruction says the opposite of what is
; meant (SPEC.md 2.8.6). The destination stays DS - it is drv_cfg - so ES is
; not touched at all and no longer has to be banked.
%1 %+ _deser:
    cmp ax, CFG_REC0            ; too short to hold even a header
    jb %%bad
    mov dx, ax                  ; DX = the file's length, the only bound
    mov si, %1 %+ _buf
    mov di, %1 %+ _sig
    mov cx, CFG_SIGN
    push ds                     ; the signature against the image's own copy,
    push es                     ; ONE `repe cmpsb`: both are the image's, and
    pop ds                      ; ES IS the image's data here - %1_load set it
    repe cmpsb                  ; (PUSH_CSDATA) and is the only caller - so
    pop ds                      ; DS borrows it for the compare (pass 18, -4)
    jne %%bad                   ; a foreign file of that name: left alone
    cmp word [cs:%1 %+ _buf+CFG_GEN], CFG_GEN_V
    jne %%bad                   ; another generation's SHAPE: the records are
                                ; not records. Defaults, and the next save
                                ; rewrites the file in this one
    mov si, CFG_REC0            ; SI = offset of the next record
%%rec:
    mov ax, si
    add ax, CFR_HDR
    cmp ax, dx
    ja %%ds_done                   ; no room for another header: end of file
    mov bx, si
    cmp word [cs:bx+%1 %+ _buf+CFR_KEY], 0
    je %%ds_done                   ; the terminator. Tested IN MEMORY, because AX
                                ; is still si+CFR_HDR from the bound check
                                ; above and the next one needs it
    mov cl, [cs:bx+%1 %+ _buf+CFR_LEN]
    xor ch, ch
    add ax, cx                  ; AX = where the NEXT record starts
    cmp ax, dx
    ja %%ds_done                   ; its data would run past the end
    push ax
    mov ax, [cs:bx+%1 %+ _buf+CFR_KEY]
    call %1 %+ _key             ; DI = table entry, or CF=1 = not ours
    jc %%ds_next
    mov cl, [cs:di+3]           ; the length THIS kernel expects
    xor ch, ch
    cmp cl, [cs:bx+%1 %+ _buf+CFR_LEN]
    jne %%ds_next                  ; right key, wrong size: not our record
    mov al, [cs:di+2]
    cmp al, [cs:bx+%1 %+ _buf+CFR_VER]
    jne %%ds_next                  ; right key, DIFFERENT MEANING: the default
                                ; stands, which is the whole point of ver
    mov al, [cs:di+4]           ; where it lives in the struct: under 128
    cbw                         ; (the %if at %1_pack), so AH = 0
    mov di, ax
    add di, drv_cfg
    lea si, [bx+%1 %+ _buf+CFR_DAT]
%%cp:                           ; image -> kernel, a byte at a time (above)
    mov al, [cs:si]
    mov [di], al
    inc si
    inc di
    loop %%cp
%%ds_next:
    pop si                      ; ...the next record, bounded above
    jmp %%rec
%%bad:
    stc                         ; (a `jb` reaches here with CF = 1 already,
                                ; the two `jne`s with it either way)
%%ds_done:                      ; CF = 0 on all three ways in: two `ja`s
%%dout:                         ; and the terminator's EQUAL compare (pass
                                ; 18: the `clc / jmp short` went, -3)
    ret

; %1_load - read SYSTEM.CFG and apply everything in it but the buffer
; in:  the boot volume already mounted
; out: CF = 0 a valid record was read and applied; CF = 1 the defaults stand
; clobbers: flags
%1 %+ _load:
    push ax
    push bx
    push cx
    push dx                     ; DX is the read's capacity high word going in
    push si                     ; and its size high word coming back (18.4.1)
    push di
    push es
    PUSH_CSDATA
    pop es                      ; the file buffer is the IMAGE's (51.5.3) and
    mov bx, %1 %+ _buf          ; the read takes ES:BX, which is what makes
    mov cx, CFG_FBUF            ; that free rather than awkward
    xor dx, dx
    B3CALL cfx_cfgname          ; ...but the NAME is read through DS, so it is
                                ; STAGED, into cp_sbuf: the copy is in `.boot3`
                                ; (kernel size pass 16; kern_mega's too since
                                ; BOOT3-PLAN wave 1)
%ifdef OS88_SHORTCUTS
    call ovl_sc_load            ; a file with SHORTCUTS after its terminator
    jnc %%have                  ; is read whole into their claim and its head
%endif                          ; staged here (SPEC.md 26.8.6); AX = the head
    call COLD_SEG:dwf_dskw_read ; AX = bytes actually read (DX = 0: CFG_FBUF)
    jc %%ld_out                    ; no file: the defaults stand
%ifdef OS88_SHORTCUTS
%%have:
%endif
    call %1 %+ _pack            ; the LIVE state into the struct first: that
                                ; is what a key the file does not carry - or
                                ; carries at a ver we do not accept - falls
                                ; back to, and at boot the live state IS the
                                ; defaults (SPEC.md 51.5)
%ifdef KERN_BIG
    mov word [drv_cfg+CFG_ANS], -1  ; ...except 'DA', whose absence means
                                ; something the live state cannot say: an
                                ; OLD file, whose ON rows are answers. No
                                ; real record is FFFF - the writer emits row
                                ; bits only - so _unpack can tell (51.5.4)
%endif
    call %1 %+ _deser
    jc %%ld_out
    call %1 %+ _unpack
    clc
%%ld_out:                       ; CF = 1 already on both ways in (two `jc`s:
%%ld_done:                      ; pass 18, the `jmp short / stc` went, -3)
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%endmacro

; -----------------------------------------------------------------------------
; CFG_SAVE - write the settings back. CTRL.DRV's half, reached from cp_flush_x
;            and from nothing else
; in:  %1 = the image's label prefix
; -----------------------------------------------------------------------------
%macro CFG_SAVE 1

; %1_ser - the struct out as records.
; in:  nothing (drv_cfg current).  out: CX = the file's length in bytes
; clobbers: CX (the output), flags
;
; Writes the signature, this kernel's container generation, one record per
; table entry and a zero terminator - so what it emits is exactly what this
; kernel understands. A record read from a NEWER kernel's file is therefore
; gone after the first save, which is the documented behaviour: keeping bytes
; whose meaning cannot be checked is worse than losing them.
;
; ES is the IMAGE's for the whole of it, because the buffer it fills is - so
; `stosb` is right and the signature copy is hand-rolled for %1_deser's reason:
; `movsb` would read the signature out of the kernel at the image's offset.
%1 %+ _ser:
    push ax
    push bx
    push dx
    push si
    push di
    push es
    CP_ESIMG                    ; (CFG_SAVE is CTRL.DRV's alone)
    cld
    mov si, %1 %+ _sig
    mov di, %1 %+ _buf
    mov cx, CFG_SIGN
%%sig:
    cs lodsb                    ; (`cs`: the image's, as above)
    stosb
    loop %%sig
    mov ax, CFG_GEN_V
    stosw
    mov si, %1 %+ _keys
    mov dx, CFG_NKEY
%%rec:                          ; CH = 0 throughout: every loop runs CX out
    cs lodsw                    ; key
    stosw
    cs lodsw                    ; AL = ver, AH = len
    stosw
    mov bl, [cs:si]             ; ...and the bytes themselves (+4), which ARE
    xor bh, bh                  ; the kernel's: drv_cfg is .bss and stays
    add bx, drv_cfg
    mov cl, ah
%%cp:
    mov al, [bx]
    stosb
    inc bx
    loop %%cp
    add si, CFG_KESZ - 4        ; (the two lodsw took four)
    dec dx
    jnz %%rec
    xor ax, ax
    stosw                       ; the terminator
    mov cx, di
    sub cx, %1 %+ _buf          ; CX = what to write
    pop es
    pop di
    pop si
    pop dx
    pop bx
    pop ax
    ret

; %1_save - write the settings back to SYSTEM.CFG
; in:  nothing
; out: CF = 0 written; CF = 1 and AX = FERR_* (the caller says so in prose)
; clobbers: AX (the output), flags
;
; Mounts first, because this is reached from a Control Panel click and the
; disk in A: may not be the one that booted. UI-task context only, like every
; other write (SPEC.md 18.4).
;
; **And it may not be the SYSTEM disk at all** (SPEC.md 51.5.1), which is the
; other half of that sentence and used to go unsaid. A single-floppy machine
; swaps to the apps disk to launch anything - `ui_tm_open` is built around
; exactly that - so a Control Panel change made afterwards wrote SYSTEM.CFG to
; whatever was in the drive. Two things went wrong at once: the setting never
; reached the system disk, and the user's data disk gained a hidden + system
; file that SPEC.md 19.6's own protection makes IMPOSSIBLE to list or delete
; from inside os8088.
;
; So the volume is identified before it is written: KERNEL.SYS in the root is
; what makes a disk the system disk, and dskw_stat answers that off the
; directory sectors, which is where a hidden + system entry can be seen at all.
;
; **dskw_stat and not drv_find**, deliberately: drv_find answers a SIZE and
; refuses one whose high word is non-zero, and KERNEL.SYS is past 64KB today
; (over 80KB on kern_big) - so it would report that the system disk is not
; the system disk. Existence is the question here.
%ifdef OS88_SHORTCUTS
; %1_comp - the file a save writes, composed: the live settings packed and
; serialised into %1_buf - a settings file is small and a partial one is a
; bug waiting for the next format change - then ES:BX the claim sc_m_ser
; builds when there are desktop SHORTCUTS, holding these settings AND their
; trailer (SPEC.md 26.8.6), else the buffer itself. out: ES:BX, CX = the
; file; CF = 1 no memory for that claim. %1_save's, and the Backup page's
; Back Up... (cpbak.inc), which writes the same file under another name
%1 %+ _comp:
    call %1 %+ _pack
    call %1 %+ _ser             ; CX = its length
    CP_ESIMG                    ; the buffer is the image's, and this is where
    mov bx, %1 %+ _buf          ; dskw_write_sys reads it from
    jmp sc_m_ser
%endif

; %1_sysv - the BOOT VOLUME banked (drv_vol_bank: the caller's drv_vol_back
; puts the user's back, whatever this answers), mounted, and THE SYSTEM DISK:
; KERNEL.SYS in its root (below). out: CF = 0 it is; CF = 1 and AX =
; FERR_NODISK, nothing mounted there, or FERR_NOENT, a disk but not ours -
; which [cp_dsave] carries to the Drivers page, whose caption already says
; 'Not Saved: No Sys in A:', exactly the truth in that case. SI = cp_sbuf.
; %1_save's, and the Backup page's restore (cp_bk_sys, cpbak.inc)
%1 %+ _sysv:
    call COLD_SEG:drvf_drv_vol_bank
    call COLD_SEG:drvf_drv_mounted
    mov ax, FERR_NODISK         ; (a `mov` keeps CF)
    jc %%sv_r
    CPSTAGE %1 %+ _sysname      ; through DS: a filename always is, so it
    call COLD_SEG:dwf_dskw_stat ; is staged (kernel size pass 16)
    jnc %%sv_r
    mov ax, FERR_NOENT
    stc
%%sv_r:
    ret

%1 %+ _save:
    push bx
    push cx
    push dx                     ; DX is the write's count high word (18.4.1)
    push si
    push di
    push es
    call %1 %+ _sysv            ; the panel is closing on top of whatever
    jc %%out                    ; the user was doing; this write goes to the
                                ; BOOT VOLUME - A: on a floppy machine and the
                                ; installed partition otherwise (SPEC.md
                                ; 52.10.3) - and must not move them (51.5.2)

    call %1 %+ _fdtest          ; a Cylinder the machine cannot do goes back
                                ; to Auto BEFORE the file is composed (31.14)
%ifdef OS88_SHORTCUTS
    call %1 %+ _comp            ; the whole file, shortcuts and all (below)
    jc %%nomem
%else
    call %1 %+ _pack            ; rebuild the whole file: a settings file is
    call %1 %+ _ser             ; small and a partial one is a bug waiting for
                                ; the next format change. CX = its length
    CP_ESIMG                    ; the buffer is the image's, and this is where
    mov bx, %1 %+ _buf          ; dskw_write_sys reads it from
%endif
    xor dx, dx                  ; DX:CX = the count; a settings file is bytes
    CPSTAGE %1 %+ _cfgname      ; (cp_stage keeps ES:BX, CX and DX)
    call COLD_SEG:dwf_dskw_write_sys
                                ; _sys: SYSTEM.CFG is hidden + system, so it
                                ; is neither listed nor deletable, and only
                                ; that entry point may rewrite one (19.6)
%ifdef OS88_SHORTCUTS
    call sc_m_serx              ; ...and that claim back; CF and AX survive
%endif
    jc %%out
    call %1 %+ _fdbs            ; ...and the boot sector's Cylinder byte, while
                                ; this is the mounted, verified system disk
                                ; (SPEC.md 31.14). CF and AX are its verdict
    jmp short %%out
%ifdef OS88_SHORTCUTS
%%nomem:                        ; no room to compose them: a write WITHOUT the
    mov ax, FERR_FULL           ; shortcuts would delete them at the next
%endif                          ; boot, so it is refused - CF is still set -
                                ; and [cp_wdirty] keeps it owed
%%out:
    call COLD_SEG:drvf_drv_vol_back   ; CF and AX are this routine's result and
                                ; drv_vol_back preserves both - a remount
                                ; that failed must not read as a write that did
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret
%endmacro

section .cold                   ; ...and back to cold code

; =============================================================================
; Boot (SPEC.md 51.3) and the notice that follows it
; =============================================================================

B3SECT                          ; THE THIRD BOOT-ONLY HOME (SPEC.md 2.9.15,
                                ; BOOT3-PLAN wave 2; the blob until then): this
                                ; runs ONCE, from drv_boot_x, so it costs no
                                ; RAM and nothing at all against KERN_BUDGET -
                                ; and since wave 2 no blob byte either. It
                                ; rides KERNEL.SYS's packed tail, which the
                                ; splash is already up for, and is dropped at
                                ; mem_unblob with the blob.

DRVP_OPL    equ 0x388           ; the OPL2's address/status port; +1 is data

; --- SYSTEM.CFG's reader, in `.boot3` (SPEC.md 51.5.3, 2.9.15) --------------
; It is here rather than in .cold because it is read ONCE, before the first
; paint, and because `.boot3` outlives the mount that drv_cfg_load needs (the
; blob's reason, SPEC.md 2.5.1, until BOOT3-PLAN wave 2 gave the blob its
; bytes back). 431 bytes of code and 202 of tables and buffer that do not sit
; in the kernel's own segment, and thirteen of the fourteen bytes a new
; setting used to cost.
CFG_MAP    ovc
CFG_DATA   ovc
; ovc_buf - boot-only scratch, and NOT FILE BYTES (kernel size pass 14).
; Nothing reads it before %1_load/%1_ser write it - _deser is bounded by the
; count the read returned - so the zeros it carried as 164 bytes of every
; boot's sector read bought nothing (docs/plans/completed/ksp13/xfile.md WANTS
; 3). Its readers - ovc_load's read, ovc_deser and ovl_sc_load's copy - all
; reach it THROUGH CS, so it is `.boot3b`'s (boot3.inc): the nobits scratch
; past `.boot3`'s last byte on a LINEAR 512-byte boundary (a read target),
; under the blob, where the derived lift keeps it and mem_unblob gives it back
; (BOOT3-PLAN wave 2; until then the paragraphs past the blob, BOOT2_RES)
section .boot3b
ovc_buf:    resb ((CFG_FBUF + 511) / 512) * 512
B3SECT
CFG_SHARED ovc
CFG_BOOT   ovc
%ifdef KERN_BIG
    PC1_VIDEO bpc1
%endif
                                ; (the name's staging is `.boot3`'s
                                ; cfx_cfgname on every kernel that reads one)

; -----------------------------------------------------------------------------
; ovl_cfg_load - the entry drv_boot reaches through SPLCALL (SPEC.md 2.5.1)
; out: CF = 0 a valid record was read and applied; CF = 1 the defaults stand
;
; A PLAIN LABEL AND NOT `ovc_load` ITSELF, on purpose: tools/os88ovlchk.py maps
; a label to its section by reading the source, and a label a macro pastes
; together is one it cannot see. Every call between the ovc_ routines is inside
; this one section by construction; this is the only one that crosses, so this
; is where the gate is given something to look at.
; -----------------------------------------------------------------------------
ovl_cfg_load:
    call ovc_load               ; NEAR, since SPEC.md 2.5.2: drv_boot_x is its
    ret                         ; only caller and is in this section (`.boot3`
                                ; with it since BOOT3-PLAN wave 2), so the
                                ; SPLCALLC that used to reach it - the one form
                                ; that does NOT bank the flags, because this
                                ; answers in CF - is three bytes of near call
                                ; that never touched them

; -----------------------------------------------------------------------------
; ovl_fdd_apply - SYSTEM.CFG's 'FD' record over the boot's own detection
;                 (SPEC.md 31.14)
; in:  [drv_cfg+CFG_FDD], [drv_cfg+CFG_FDR], just read; DS = KERNEL_SEG
; out: nothing
; clobbers: AX, BX, CX, DX, SI - drv_boot_x's one caller sets each before it
;           reads it again, CH last, and the blob has no byte for the pushes
;
; **HERE, AND NOT IN desk_init, BECAUSE OF WHEN THE FILE IS READABLE.**
; desk_init is `.ovl` and runs at MARK 20; SYSTEM.CFG is read by NAME, so it
; needs the mount, and the mount is what takes the FAT window `.ovl` lives
; in. So the detection runs first and this corrects it - which costs nothing,
; because every answer desk_init reaches is a byte in a dsk_vtab row and a
; byte is as easy to overwrite as to write. `.boot3`, so no resident byte: it
; dies at kmain's mem_unblob like the rest of drv_boot.
;
; Per unit, 0 Auto leaves the row exactly as detected. 1 None takes the ZONE
; away and leaves the ROW - the state a drive the equipment word never claimed
; has always been in (desk_init's .zloop), so a hidden B: keeps its letter and
; its volume, and [disk_drive] may go on naming it. 2 and 3 force the zone on
; and the drive's KIND (SPEC.md 26.4.1), clearing DVF_GUESS so desk_learn_x's
; first mount does not take it back: the user said what the drive is, and a
; medium is weaker evidence about a drive than that. A forced unit with no row
; gets one, on dsk_flop_add_x's rules - that body is `.ovl` and dead by now,
; so its walk is repeated rather than reached.
;
; The read bound overwrites boot_cylrun's LOW BYTE, which is the finding every
; mount re-reads (dsk_bpb_check) and the one hiber.inc carries to kern_dos:
; overriding the finding, rather than adding a test beside it, is what makes
; this free at every reader. The loader stores the RUN BOUND there, at most 36,
; so the high byte is always 0 and the byte decides the word. Track writes 0
; and Cylinder 1 - which is the whole reason the page HAS a Cylinder: a 286
; and up never runs the canary (SPEC.md 18.93.2's gate) and a hard-disk boot
; has no floppy loader, so without it nothing turns the cylinder run on for
; the great majority of those machines, whose FDC crosses a head correctly.
; EXCEPT over a canary that FAILED this boot (b2_cylok, SPEC.md 31.14): that
; ROM returns the other head's sectors with CF=0 for a crossing READ (18.93.1),
; so Cylinder reads as Track for the session. The record is left alone - the
; disk that met a bad ROM here may be carried back to the machine it was
; chosen on, and this ROM fails the canary again at every boot.
; -----------------------------------------------------------------------------
ovl_fdd_apply:
    mov dx, [drv_cfg+CFG_FDD]   ; DL = the four drives, DH = the read bound
    mov al, dh
    dec ax                      ; 1 Track -> 0, 2 Cylinder -> 1, 0 Auto -> FF
    cmp al, 2
    jae .drives                 ; Auto or a future byte: the canary's finding
    B2CALL ovl_fdd_cylok        ; Cylinder over a FAILED canary -> 0, Track
                                ; (the loader's byte, read in the blob: it is
                                ; a label past boot2_entry, which moves
                                ; between the two passes and is the blob's
                                ; CS's - SPEC.md 2.9.13.4, os88ovlchk B5/B6)
    mov [boot_cylrun], al       ; ...for every mount after this one
    mov [dsk_cylrun], al        ; ...and the one drv_boot is standing on
.drives:
    xor cx, cx                  ; CX = a DV_KIND:DV_UNIT word - CL = DVK_BIOS,
.unit:                          ; CH = the unit
    mov al, dl
    and al, 3
    jz .next                    ; Auto: what desk_init found stands
    ; ONE walk, top row down, for both questions: the unit's own row, and
    ; failing that the LOWEST free one - walking down, the last free row seen
    ; is it. Row 0 is never free, and C: is the hard disk's (dsk_flop_add_x)
    mov bx, dsk_vtab + (DVOL_MAX-1)*DV_SIZE
    xor si, si                  ; SI = the free row, 0 = none
.walk:
    cmp [bx+DV_KIND], cx        ; DVK_BIOS AND this unit, in one compare
    je .have
    cmp byte [bx+DV_KIND], DVK_FREE
    jne .down
    cmp bx, dsk_vtab + 2*DV_SIZE
    je .down
    mov si, bx
.down:
    sub bx, DV_SIZE
    cmp bx, dsk_vtab
    jae .walk
    cmp al, 1
    je .next                    ; None, and no row to hide
    xchg bx, si
    or bx, bx
    jz .next                    ; the table is full: detection stands
    mov [bx+DV_KIND], cx        ; dsk_flop_add_x's stores, less the two
                                ; zeros: no row has been freed by anything
                                ; that leaves DV_SECS or DV_LBL set by the time
                                ; drv_boot runs - a free row is the
                                ; initialiser's, or dsk_fdd_retire's, which
                                ; zeroes both. ONE word store, so no interrupt
                                ; can see the kind without the unit
.have:
    and byte [bx+DV_FLAGS], ~(1 | DVF_525 | DVF_GUESS) & 0FFh
    shr al, 1                   ; 1 None -> 0; 2 5.25" -> 1, CF 0; 3 3.5" -> 1, CF 1
    jz .next                    ; None: no zone
    sbb al, al
    add al, al
    add al, 1 | DVF_525         ; 5.25" -> a zone and DVF_525; 3.5" -> a zone
    or [bx+DV_FLAGS], al
.next:
    inc ch
    shr dl, 1
    shr dl, 1
    jnz .unit                   ; the units left are all Auto once DL is 0
    ret
%if DV_UNIT != DV_KIND + 1 || DVK_BIOS != 0 || CFG_FDR != CFG_FDD + 1 || DVF_525 != 2
%error "ovl_fdd_apply compares DV_KIND:DV_UNIT as one word against CL = DVK_BIOS = 0, loads CFG_FDD:CFG_FDR as one, and builds 1|DVF_525 as 3 - 2*CF"
%endif

; -----------------------------------------------------------------------------
; drv_sniff - is there an FM chip in this machine, or a hard disk? (SPEC.md
;             51.3.1, 51.3.2)
; in:  nothing (kmain, after drv_init and BEFORE drv_boot's first mount)
; out: nothing (all registers preserved). On a hit, row 0's DRVR_WANT is set,
;      and row 1's for a hard disk the BIOS knows
;
; Called before drv_cfg_load rather than after, because the overlay is dead by
; then - drv_boot's own mount is what writes over it. Setting DRVR_WANT is
; therefore a DEFAULT and not an override, and no test of "did the file exist"
; is needed anywhere: a SYSTEM.CFG that deserialises calls drv_want_set, which
; overwrites every row's WANT byte with the file's bitmap, so the user's answer
; always wins. A missing or malformed file leaves the defaults standing, and
; on a machine with a card the default is now "load it".
;
; SPEC.md 51.3 says the kernel does not GUESS, and it still does not: what it
; refused to do was read 5.5KB of driver off a floppy - 27 sectors, ~6.4 s on
; the field machine - to be told there was no card. This costs about a
; millisecond of port I/O and only ever asks for the read on a machine that
; answered.
;
; ONE probe covers both cards. Every Sound Blaster ever made carries an OPL2
; of its own at 388h - which is why the driver's own attach probes the FM half
; FIRST and lets the SB rename the Control Panel row afterwards (SPEC.md 34.2).
; The DSP reset scan is six bases x ~10ms plus a ~100ms slow retry, all of it
; paid on every boot of every machine with no card, and it would find nothing
; the timer-flag dance below has not already found on any real hardware.
;
; The dance is SPEC.md 34.2's, exactly: mask + reset the timers, read the flags
; (they must be clear), run timer 1 for >= 80us, read them again (they must
; have fired), and clean up so the chip is left as it was found. That last part
; is what makes this safe to run ahead of the driver's own probe.
; -----------------------------------------------------------------------------
section .ovl                   ; ...AND THE REST OF THIS BLOCK IS THE WINDOW
                                ; HALF (SPEC.md 2.5.2). ovl_cfg_load above
                                ; is drv_boot's, reached AFTER the mount, so
                                ; it is `.boot3`'s (BOOT3-PLAN wave 2; the
                                ; blob's until then); the sniff and its
                                ; port helpers run at MARK 25, before
                                ; drv_boot is called at all.
drv_sniff:
    push ax
    push bx
    push cx
    push dx
    mov ax, 0x0460              ; 04h <- 60h: mask both timers
    call drvp_wr
    mov ax, 0x0480              ; 04h <- 80h: reset the IRQ flags
    call drvp_wr
    mov dx, DRVP_OPL
    in al, dx
    mov bl, al                  ; s1: the flags must read clear
    mov ax, 0x02FF              ; timer 1 count FFh (overflows in 80us)
    call drvp_wr
    mov ax, 0x0421              ; start timer 1, timer 2 masked
    call drvp_wr
    mov cx, 200                 ; >= 80us of counted status reads on any bus
.wait:
    in al, dx
    loop .wait
    in al, dx
    mov bh, al                  ; s2: overflow + timer-1 flags must be set
    mov ax, 0x0460              ; clean up: mask + reset, leaving the flags
    call drvp_wr                ; clear for the driver's own probe
    mov ax, 0x0480
    call drvp_wr
    and bl, 0xE0
    jnz .nofm                   ; an absent bus floats, so a NON-zero s1 is
    and bh, 0xE0                ; the commonest way this ends
    cmp bh, 0xC0
    jne .nofm
    mov byte [drv_tab+DRVR_WANT], 1   ; row 0 is the sound driver. Through DS,
                                ; which is KERNEL_SEG in here (SPEC.md 2.5)
%ifdef SND_SNIFF_SB
    jmp short .out              ; (without the scan below, .out IS the next
%endif                          ; instruction)
.nofm:                          ; No OPL2. On real hardware that settles it -
                                ; every Sound Blaster has one - so what follows
                                ; is built only under SNDSNIFF=sb, and with the
                                ; knob unset this label simply falls into .out
%ifdef SND_SNIFF_SB
    push si                     ; --- the DSP reset scan (SPEC.md 34.2) ------
    mov si, drvp_sbbase         ; ...read through CS: the overlay may not reach
    cld                         ; its own data through DS (SPEC.md 2.5)
.base:
    cs lodsw
    or ax, ax
    jz .sbno                    ; list exhausted: no card
    mov bx, ax
    mov cx, 2000                ; ~10ms of ISA status reads per base
    call drvp_reset
    jc .base
    mov byte [drv_tab+DRVR_WANT], 1
.sbno:
    pop si
%endif
.out:
    ; --- ...AND IS A STICK PLUGGED IN? (SPEC.md 137.2) ------------------------
    ; 51.3.1's trade for the game port: ask the hardware once, and on a
    ; machine with a stick in it the row starts ticked as the MACHINE's
    ; default (DRVR_ANS stays 0, so the user's answer in SYSTEM.CFG wins).
    ; The BIOS asks first: POST sets the equipment word's bit 12 when 201h's
    ; one-shots read idle (0) - a floating bus reads FFh - so a machine with
    ; no game port, QEMU's among them, pays one int 11h and nothing else.
    ; Then the port is fired and stick A's X or Y must FALL within the count:
    ; ~1.1 ms for a 100 kOhm stick against 4000 reads (>= 2 ms on any ISA
    ; bus, ~32 ms on the XT with nothing plugged in)
%ifdef DRV_JOY
    int 0x11
    test ah, 0x10
    jz .nojoy
    mov dx, 0x201
    out dx, al                  ; fire
    mov cx, 4000
.jw:
    in al, dx
    and al, 3
    cmp al, 3
    loope .jw                   ; while both of stick A's still time
    je .nojoy                   ; ...to the end: nothing answered
    mov byte [joy_row+DRVR_WANT], 1   ; through DS, KERNEL_SEG here
.nojoy:
%endif
    ; --- ...AND IS THERE A HARD DISK? (SPEC.md 51.3.2) ------------------------
    ; HDD.DRV's own rung 0 test, word for word (hd_at_bios): int 13h AH=08h on
    ; 80h answers CF clear, a non-zero COUNT of fixed disks in DL, a non-zero
    ; sectors/track and heads short of 256. Asking exactly what attach asks is
    ; the point - the sniff and the driver cannot disagree about whether there
    ; is a disk. RUNG 0 ONLY: an IDE drive the BIOS does not know is SPEC.md
    ; 52's "poking at 1F0h every boot", still refused; that machine ticks the
    ; row as before. A diskette-only ROM refuses drive 80h and function 08h as
    ; a bad command, before touching the controller.
    push es                     ; some BIOSes answer AH=08h in ES:DI as well
    push di
    mov ah, 0x08
    mov dl, 0x80
    int 0x13
    pop di
    pop es
    jc .nohd
    or dl, dl                   ; DL = the BIOS's count of fixed disks
    jz .nohd
    and cl, 0x3F                ; no sectors = a BIOS saying no without CF
    jz .nohd
    inc dh                      ; heads 0FFh, the case hd_at_bios refuses
    jz .nohd
    mov byte [drv_tab+DRVR_SIZE+DRVR_WANT], 1    ; row 1 is the hard disk.
                                ; A DEFAULT, and the machine's: DRVR_ANS
                                ; stays 0, so the boot drops it again if it
                                ; mounts nothing (51.3.2) and a settings file
                                ; overrides it only where the USER answered
                                ; (51.5.4)
%ifdef DSK_PMHD
    ; --- ...AND IS IT A PICOMEM 2's? (SPEC.md 18.91.7) ----------------------
    ; dsk_fdd_pmemu answers for the card's attribute slots in order - FDD0,
    ; FDD1, then HDD0..3 as 2..5, bit 7 = the card serves the unit - so the
    ; first hard slot that answers is unit 80h + (slot - 2). Then the card's
    ; BIOS function 3: AL = the board, 11 a PicoMEM 2.0, and DX = FFFFh
    push es                     ; (dsk_fdd_pmemu spends ES, BX, CX, DX, AH)
    mov al, 2
.pms:
    call dsk_fdd_pmemu          ; near: both are the window half; AL kept
    jnc .pmy
    inc ax
    cmp al, 6
    jb .pms
    jmp short .pmx
.pmy:
    push ax
    mov ax, 0x6003
    mov dx, 0x1234
    int 0x13
    cmp al, 11                  ; (a BIOS without function 3 hands AX back,
    pop ax                      ; AL = 3: no DX test needed)
    jne .pmx
    add al, 0x80 - 2
    cmp bx, 0x8088              ; BX = 8088h: OUR firmware, which mixes while
    jne .pmst                   ; it waits on the PC (18.91.7.1) - the unit
    or al, 0x40                 ; + 40h, which no transfer is at or above:
.pmst:                          ; no hold, no cap, and still no fill (18.95.12)
    mov [dsk_pmhd], al          ; through DS, KERNEL_SEG here (SPEC.md 2.5)
.pmx:
    pop es
%endif
.nohd:
    pop dx
    pop cx
    pop bx
    pop ax
    retf                        ; FAR: kmain reaches this through OVLCALL,
                                ; `call FAT_SEG:` - it is window-half code


; -----------------------------------------------------------------------------
; drvp_wr - write one OPL2 register (overlay-local; SPEC.md 34.1)
; in:  AH = register index, AL = value
; out: nothing (all registers preserved)
;
; The driver owns 388h/389h and opl_wr is the only routine allowed to touch
; them (SPEC.md 34.1) - this is the one exception, and it is bounded: it runs
; before any driver exists, it is a byte-for-byte copy of that protocol, and
; the overlay it lives in is gone before the driver can be loaded. Select via
; 388h, 6 counted status reads, data to 389h, 35 more.
; -----------------------------------------------------------------------------
drvp_wr:
    push ax
    push cx
    push dx
    pushf
    cli
    mov dx, DRVP_OPL
    xchg al, ah                 ; AL = register (value parked in AH)
    out dx, al
    mov cx, 6
.post_addr:
    in al, dx
    loop .post_addr
    mov al, ah
    inc dx                      ; 389h
    out dx, al
    popf                        ; the long delay runs at the caller's IF
    dec dx
    mov cx, 35
.post_data:
    in al, dx
    loop .post_data
    pop dx
    pop cx
    pop ax
    ret

%ifdef SND_SNIFF_SB
drvp_sbbase: dw 0x220, 0x240, 0x210, 0x230, 0x250, 0x260, 0
                                ; the pinned scan order (SPEC.md 34.2), read
                                ; through CS - see the overlay contract

; -----------------------------------------------------------------------------
; drvp_reset - reset the DSP at BX and wait for 0AAh (overlay-local)
; in:  BX = the card's base, CX = poll budget
; out: CF = 0 a DSP answered; CF = 1 nothing there
; clobbers: AL, CX (flags)
; -----------------------------------------------------------------------------
drvp_reset:
    push dx
    mov dx, bx
    add dx, 6                   ; 2x6h: reset
    mov al, 1
    out dx, al
    push cx
    add dx, 8                   ; hold >= 3us: 8 ISA reads of 2xEh
    mov cx, 8
.dly:
    in al, dx
    loop .dly
    sub dx, 8
    pop cx
    xor al, al
    out dx, al
    add dx, 8                   ; 2xEh: data-available status
.poll:
    in al, dx
    test al, 0x80
    jz .next
    sub dx, 4                   ; 2xAh: read the identity byte
    in al, dx
    add dx, 4
    cmp al, 0xAA
    je .yes
.next:
    loop .poll
    stc
    jmp short .ret
.yes:
    clc
.ret:
    pop dx
    ret
%endif

section .cold                   ; ...and back to cold code: drv_boot and
                                ; drv_notice are the boot-time half, run once
                                ; from kmain, and could not be more cold

; =============================================================================
; THE BOOT OVERLAY (SPEC.md 2.5.2, docs/plans/LAST-DROP-BYTES.md row 1)
;
; drv_boot_x is the best row in the register and the only one better than 1:1,
; because moving it COLLAPSES four gates rather than adding any. Four of its
; five overlay entries - ovl_spl_msg_cfg, ovl_cfg_load, ovl_spl_msg_drv,
; ovl_spl_msg_boot - have this body as their ONLY caller, so once the caller is
; inside `.boot2` they are near calls in one address space and four 20-byte
; SPLCALL/SPLCALLC sites become three bytes each. Their `retf` becomes `ret` in
; the same edit, which is what SPEC.md 2.6.1 says about a thunk with nothing
; left to thunk.
;
; The fifth, SPLCALL spl_reset, points into `.boot2` and stays as it is: the
; two sections are one segment in practice and the gate refuses the crossing
; anyway, deliberately (docs/plans/LAST-DROP-BYTES.md 6.1).
;
; Outbound it needs NO new shim. drvf_drv_row, drvf_drv_load and
; drvf_drv_mounted are already in `.cold` below, built for CTRL.DRV, and a far
; call from the overlay is the same instruction the module makes.
;
; ...AND SINCE BOOT3-PLAN WAVE 2 IT IS `.boot3`'s, with its whole cone - the
; SYSTEM.CFG reader above, the shortcuts' read (desksc.inc), DRV_ATTACH's bdl
; instance, bxf_sync and a KGO pair of its own (b3_, below: KGO_PAIR's hop
; reads its inline word through CS, so it must be in its CALLER'S segment).
; What stays in the blob is what reads `[cs:]` there: the status line
; (ovl_spl_msg_*, whose spl_mcs reads the driver titles bdt_* through the
; blob's CS - so the titles stay too, and drv_boot_x hands over a BLOB
; offset) and the loader's b2_cylok (ovl_fdd_cylok's door). Each is B2CALL
; from here. xm_boot_x and the adapter switch's instance (bvs_switch,
; bvs_disp_init) followed in wave 4, with kmain_o, and are
; B3CALL or near calls now.
; =============================================================================
B3SECT

; -----------------------------------------------------------------------------
; drv_boot - load every driver the settings file asks for
; in:  nothing
; out: nothing (all registers preserved)
;
; Runs before the desktop's first paint. Nothing here can stop the boot: a
; disk that is not there, a file that is not on it and a card that is not in
; the machine are all recorded in the row and reported afterwards.
; -----------------------------------------------------------------------------
drv_boot_x:
    push ax
    push bx
    push cx
    push dx
    push si

    ; --- SAY SO (SPEC.md 15.6) -----------------------------------------------
    ; Everything below this line is floppy, and on the field machine it is
    ; seconds of it with the bar as the only sign of life. The mount and the
    ; settings read are one phase from the user's side, so they get one line;
    ; it goes up BEFORE drv_mounted rather than after, because the mount is
    ; most of what it is announcing.
    B2CALL ovl_spl_msg_cfg      ; (the status line stays in the blob)

    xor ch, ch                  ; CH = 1 once a settings RECORD has been read
    call COLD_SEG:drvf_drv_mounted
    jc .nodisk
%ifdef KERN_BIG
 %ifndef KERN_MEGA              ; (kern_mega: the store is mega_xminit's)
    B3CALL xm_boot_x            ; THE STORE ABOVE 1MB FIRST, before any driver
                                ; (SPEC.md 41.12): it is what puts `.cold` in
                                ; the HMA, and a driver loaded after it may go
                                ; up there too (docs/plans/HMA-PLAN.md 5). It
                                ; needs the mount just made and nothing else;
                                ; every register is kept
 %endif
%endif
%ifdef DOCK_OPT
    ; _pack seeds absent records from the live defaults. Reserve an invalid
    ; edge byte until the saved display selection has finished below.
    mov byte [dock_cfg], 0FFh
%endif
    call ovl_cfg_load       ; CF = 1: no file, so every default stands -
    jc .load                    ; and every default is now "not wanted", so
    call ovl_fdd_apply          ; the Floppy page OVER desk_init's detection
                                ; (SPEC.md 31.14) - BEFORE the driver loop, so
                                ; a floppy row it makes lands where desk_init
                                ; would have put it, ahead of any partition.
                                ; It spends every register, CH included, so
                                ; it goes ahead of the one CH carries
    mov ch, 1                   ; the loop below correctly loads nothing.
                                ; SPLCALLC and never SPLCALL: the plain form
                                ; banks the flags, which swallows this answer
                                ; whole (SPEC.md 2.9.5.4)
%ifdef KERN_BIG
    mov al, [vid_cgaink]        ; an invisible ink must never blank the desktop
    dec al                      ; 1..14 is an ink to apply; 0 and 16 up are
    cmp al, 14                  ; made 15, and 15 is the mode-set default
    jb .inkvalid                ; already - so all three skip the apply here
    mov byte [vid_cgaink], 15   ; (one compare where a range check and a
    jmp short .inkdone          ; `cmp [vid_cgaink], 15` were two, vsp1, -5)
.inkvalid:
    mov al, [vid_kind]
    cmp al, VID_CGA
    je .inkchk
    cmp al, VID_MCGA            ; an MCGA's mode 11h has the ink too (39.35.2)
    jne .inkdone
.inkchk:
    call b3_kgo                 ; vid_switch won't reset an already-running CGA
    dw vid_ink_apply
.inkdone:
    test byte [drv_cfg+CFG_VGC], CFG_VGCB ; Force Color (SPEC.md 39.28), BEFORE the
    jz .novgc                   ; adapter switch below, so a switch onto the
    mov ax, (SC_OP_VGC << 8) | MOD_SETS ; VGA finds the BIOS's record colour
    call b3_cgo                 ; already. It was vgcf_boot, a resident far
    dw mod_need                 ; body with this one caller - in the blob
    call far [SETFP]            ; since kernel size pass 14, its hops this
    call b3_cgo                 ; image's own (KGO_PAIR b3). mod_need's CF is
    dw mod_drop                 ; NOT tested: a core that could not be read
.novgc:                         ; leaves SETFP on mod_gone and its row empty,
                                ; which mod_drop passes over - and there is no
                                ; desktop yet to say it on, so a refusal boots
                                ; grey exactly as a clear box does. AX is
                                ; spent; CH is the loop's and AL is reloaded
                                ; on the next line. CPE_SC's SC_OP_VGC keeps
                                ; AL (modc_e_sc counts AH down, cp_vgc_force
                                ; banks AX), so AL is still MOD_SETS for the
                                ; drop
%endif

    ; --- the display adapter, FIRST (SPEC.md 39.11.3) ------------------------
    ; Before the driver loads, at the bottom of
    ; this routine, because everything after it draws: the splash bar is
    ; ticked once per sector by dsk_xfer (SPEC.md 15.3), and vid_setmode
    ; CLEARS the framebuffer - so the switch has to happen while there is the
    ; least possible loading screen to put back, and spl_chrome puts that back
    ; immediately. vid_switch refuses a card this machine does not have, which
    ; is the whole safety story for a settings disk carried between machines.
%ifdef KERN_BIG
    ; SPEC.md 39.19's two bytes go in FIRST and survive a refused switch:
    ; vid_switch calls vid_disp_init, so a switch that takes carries them for
    ; free - and one that does not still has to honour them, which is what the
    ; .vnosw path below is. Both are range-checked on CFG_SCH's terms.
    mov al, [drv_cfg+CFG_VDM]
    and al, ~CFG_VGCB & 0FFh    ; (Force Color's bit is not the mode's)
    cmp al, 1
    ja .vdone
    mov [vid_dmode], al
.vdone:
    mov al, [drv_cfg+CFG_VDL]
    cmp al, VID_L_BELOW
    ja .vdone2
    mov [vid_dlay], al
.vdone2:
    call bxf_sync               ; EXTD.DRV before the switch can extend
%endif                          ; (SPEC.md 39.19.6): a refusal is Single,
                                ; SYSTEM.CFG untouched until the panel writes
    ; THE ADAPTER, AND THEN WHATEVER THE SWITCH DID NOT DO. vid_switch answers
    ; CF = 0 both for a switch that HAPPENED and for one that was not needed,
    ; and only the first re-runs vid_disp_init - so [vid_kind] is banked and
    ; compared afterwards, which asks the machine what changed instead of
    ; predicting it. A second copy of vid_switch's own "am I already that
    ; adapter" test here could only ever disagree with it; this cannot.
    mov al, [drv_cfg+CFG_VID]
%ifdef KERN_BIG
    mov ah, [vid_kind]
%endif
    B3CALL bvs_switch           ; (the boot's own vid_switch, FAR-bodied as
                                ; the panel's is - KSW_SECT, kernel.asm)
    jc .vnosw                   ; no such adapter here: stay on the probe's
%ifdef KERN_BIG                 ; answer
    cmp ah, [vid_kind]
    je .vnosw                   ; already that adapter: nothing was cleared
%endif
    SPLCALL spl_reset                 ; ...otherwise redraw the loading screen onto
    jmp short .load             ; the framebuffer the mode set just wiped
.vnosw:
%ifdef KERN_BIG
    ; ...and SPEC.md 39.19's ARRANGEMENT, which nothing else on this path
    ; applies: the adapter was already right, or was refused, and neither is a
    ; statement about the desktop. No spl_reset - the primary's card is never
    ; re-programmed here, so the loading screen is untouched.
    call bvs_disp_init          ; (the boot's own, KSW_SECT, kernel.asm:
%endif                          ; `.boot3` with this since wave 4, so NEAR)
.load:
%ifdef DOCK_OPT
    mov al, [dock_cfg]
    cmp al, 0FFh
    jne .dock_set
    mov al, DOCK_P_BOTTOM
    cmp byte [vid_kind], VID_CGA
    jne .dock_set
    mov al, DOCK_F_AUTO | DOCK_P_BOTTOM
.dock_set:
    mov [dock_cfg], al
    test al, DOCK_P_MASK | DOCK_F_AUTO
    jz .dock_done               ; vid_init already installed the basic strip
    mov al, MOD_DOCK
    call b3_cgo
    dw mod_need
    jnc .dock_hook
    mov byte [dock_cfg], DOCK_P_BOTTOM
    jmp short .dock_done
.dock_hook:
    call far [DKFP]             ; dkx_hook installs DOCK.DRV's entry points
    call b3_kgo
    dw dock_geom                ; kmain_o recalculates the desktop grid after drivers
.dock_done:
%endif
%ifdef KERN_BIG
    call bpc1_probe
    jc .nopc1
    ; A PC1 has a real display setting even with one adapter (31.10.5).
    test byte [cp_hide], 1 << CP_IVID
    jz .pc1visible
    and byte [cp_hide], ~(1 << CP_IVID) & 0xFF
    inc byte [cp_nst]
.pc1visible:
    mov al, [drv_cfg+CFG_PC1]
    call bpc1_apply              ; missing/invalid record makes no write
.nopc1:
%endif
    ; --- HOW MANY are we about to read? (SPEC.md 15.6) -----------------------
    ; The status line names an ordinal out of a total, so the total has to be
    ; known before the first one is read. It is a walk of the same two tests
    ; the loop below applies, which is the only way the two can agree about
    ; what counts as a driver being loaded; DRVR_WANT is settled by now, the
    ; settings file having been read above.
%ifndef KERN_MEGA               ; (HB_EARLY: kern_big and kern_emu)
    mov byte [cs:bdb_st], 1     ; PASS 1 OF TWO (SPEC.md 51.3.4): the loop
%endif                          ; below takes the keep-set classes alone
    xor dh, dh                  ; DH = how many, DL = how many so far
    xor cl, cl
.count:
    call drv_boot_want          ; a row with a file that is wanted?
    je .cskip
    inc dh
.cskip:
    inc cl
    cmp cl, DRV_MAX
    jb .count
    xor dl, dl

.pass:                          ; (drv_boot2_x enters here, DX its own)
    xor cl, cl
.next:
    call drv_boot_want          ; a row with a file that is wanted?
    je .skip
%ifndef KERN_MEGA
    call bdb_pass               ; ZF = 1: a row of THIS pass's classes
    jne .skip
%endif
    inc dl                      ; ...and NAME it, before the sectors start
    mov al, dl
    mov ah, dh
    mov si, [bx+DRVR_TITLE]     ; an offset into the blob's own copy of
    add si, bdt_base            ; ovlchk: B5 blob offset - DRV_TITLES, read by ovl_spl_msg_drv's spl_mcs through the BLOB's CS, which B2CALL makes it
    B2CALL ovl_spl_msg_drv      ; (kernel size pass 14: no title is resident)
%ifdef DRV_DIAG
    mov [ddg_row], cl
    mov byte [ddg_step], 0
%endif
    call bdl_load               ; DRV_ATTACH's, in `.boot3` with this loop
                                ; (below): BX is the row drv_boot_want left
    jnc .ok
    cmp byte [bx+DRVR_ANS], 0   ; A DEFAULT THE MACHINE CHOSE that failed
    je .drop                    ; (SPEC.md 51.3.2): say nothing and stop
                                ; wanting it - nobody asked for it, and the
                                ; next boot detects again (51.5.4)
    mov byte [drv_nerr], 1      ; something to say once there is a screen
    jmp short .skip
.ok:
    cmp byte [bx+DRVR_ANS], 0
    jne .skip                   ; the USER's choice stays up whatever it
    cmp byte [bx+DRVR_ERR], DRVE_NOVOL  ; says - they ticked it to reach the
    jne .skip                   ; disk tool, say - but a default that came
    mov al, cl                  ; up with NOTHING TO DO is taken down again
    call b3_cgo                 ; and its memory given back. DRVR_ERR
    dw drv_unload_x
.drop:                          ; stays, so the page says why the row is
    mov byte [bx+DRVR_WANT], 0  ; unticked. RAM only: DRVR_ANS is 0, so the
.skip:                          ; file never records it as an answer
    inc cl
    cmp cl, DRV_MAX
    jb .next
%ifndef KERN_MEGA
    cmp byte [cs:bdb_st], 1     ; the end of PASS 1: the ordinal and the total
    jne .p2end                  ; wait for pass 2, and the status line still
    mov [cs:bdb_dx], dx         ; names the last driver read - the probe and
    jmp short .out              ; the mouse come between (SPEC.md 87.5)
.p2end:
%endif

    DDG 0x0F                    ; DRVDIAG: every load returned
    B2CALL ovl_spl_msg_boot     ; the loads are done and the desktop is not up
                                ; yet: xm_boot, the palette and the first
                                ; wm_paint_all are still to come, and a line
                                ; left naming a driver it has finished with is
                                ; worse than no line at all
    jmp short .out              ; THE LOADS ARE DONE - and .nodisk is below,
                                ; so without this the successful path walks
                                ; straight into the failure path and stamps
                                ; DRVE_DISK over every row it just loaded.
                                ; That is exactly what happened: SPEC.md 32's
                                ; double-buffering removal took out a bb_set
                                ; call whose `jmp short .out` was this one,
                                ; and the orphaned comment it left behind -
                                ; about a 150KB buffer seeded from VRAM - was
                                ; the tell. Anything added between the loop
                                ; and .nodisk needs this to stay last

.nodisk:
    ; No system disk at all. Only a row the user actually wanted counts as a
    ; failure: a machine that has never enabled a driver must not be told
    ; about a floppy it does not need.
    xor cx, cx
.dnext:
    call drv_boot_want          ; a row with a file that is wanted?
    je .dskip
    mov byte [bx+DRVR_ERR], DRVE_DISK
    mov byte [drv_nerr], 1
.dskip:
    inc cx
    cmp cx, DRV_MAX
    jb .dnext
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    retf
%ifndef KERN_MEGA
; -----------------------------------------------------------------------------
; drv_boot2_x - PASS 2: every wanted row drv_boot_x's pass 1 left (SPEC.md
;               51.3.4). kmain_o calls it after the hibernation probe that
;               follows pass 1 (87.5), so a boot that resumes never loads a
;               driver the image would only shut down: pass 1 is the KEEP-SET,
;               the classes a hibernate keeps across the picture (HB_KEEPSET,
;               87.4 step 1) and so the only ones a resume can need to reach
;               its image; pass 2 is sound, the network, pointing devices,
;               the display's helpers - everything the wake loads from its own
;               [hb_drvmask] anyway. kern_big and kern_emu only (HB_EARLY);
;               kern_mega loads in one pass and probes late.
; in:  nothing; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
drv_boot2_x:
    push ax
    push bx
    push cx
    push dx
    push si
    cmp byte [cs:bdb_st], 1     ; pass 1 MOUNTED and walked: anything else
    jne .q                      ; (no system disk) is .nodisk's, already said
    inc byte [cs:bdb_st]        ; 2: the rest
    mov dx, [cs:bdb_dx]         ; the status line's ordinal and total, on
    jmp drv_boot_x.pass         ; from pass 1's
.q:
    jmp drv_boot_x.out

; bdb_pass - is row BX this pass's? out: ZF = 1 yes. Clobbers AX
; The class as a BIT, so the keep-set is one constant: DRVC_OVL (40h) shifts
; out to 0 on an 8086, and on a 286+ the count is taken mod 32, leaving bit
; 0 or 1, which no class uses - a non-class row is "the rest" either way
bdb_pass:
    push cx
    mov cl, [bx+DRVR_CLASS]
    mov ax, 1
    shl ax, cl
    test ax, HB_KEEPSET
    mov al, [cs:bdb_st]         ; 1 or 2 (a `mov` keeps the test's ZF)
    jz .r
    inc ax                      ; keep-set: 2 in pass 1, 3 in pass 2
.r:
    cmp al, 2                   ; rest: 1 in pass 1, 2 in pass 2
    pop cx
    ret
bdb_st:     db 0                ; 0 unrun, 1 pass 1 (mounted), 2 pass 2
bdb_dx:     dw 0                ; pass 1's DL (so far) and DH (the total)
%endif
drv_boot_want:                  ; CL = a row: ZF = 1 when it has no file or is
    mov al, cl                  ; not wanted, else BX = it - the one question
    call b3_cgo                 ; all three walks above ask (only CL is read).
    dw drv_row_x
    cmp word [bx+DRVR_FILE], 0  ; A ROUTINE OF ITS OWN and not a local of
    je .wret                    ; drv_boot_x: a near `ret` inside a far
    cmp byte [bx+DRVR_WANT], 0  ; routine's extent makes os88ovlchk read its
.wret:                          ; return kind as mixed and skip the check
    ret

; -----------------------------------------------------------------------------
; drv_notice - tell the user, once the screen exists (SPEC.md 51.3)
; in:  nothing
; out: nothing (all registers preserved)
;
; It opens the CONTROL PANEL on its Drivers page rather than putting up a
; notice of its own, and that is not a saving dressed up as a design: the
; page already names every driver, already says what its last load attempt
; answered - out of the same drv_errstr the notice would have used - and is
; the one place the user can actually DO something about it. A notice window
; would have said the same words and then made them go and find this page.
;
; The [cp_sel]-before-KIND_CTRL precedent is the menu bar clock's
; (SPEC.md 31.5): app_launch takes its own locks, so this must run with none
; held - which is why it is the last thing kmain does before ui_task.
; -----------------------------------------------------------------------------
DRV_ATTACH bdl, b3_cgo                  ; drv_load and the attach half, for drv_boot
                                ; (kernel size pass 13) - given back with the
                                ; rest of `.boot3` (the blob's until wave 2)
%macro B3SWC 1                  ; BSWC's shape through `.boot3`'s own pair
    call b3_cgo
    dw %1
%endmacro
%ifdef KERN_BIG
EXF_SYNC bxf, B3SWC             ; EXTD.DRV's sync (extmod.inc), drv_boot_x's
%endif                          ; alone: `.boot3` with it since wave 2
KGO_PAIR b3                     ; ovlchk: B3 hand-down - the far return's CS (`mov [bp+10], cs`), spent by the hop's own retf before the call it builds returns
%ifdef KERN_BIG
; ...AND THE BOOT'S ADAPTER SWITCH, the same trade (KSW_SECT, kernel.asm): the
; Display page's vid_switch and vid_disp_init also run at boot to apply
; SYSTEM.CFG's adapter and display arrangement. Windows start later, so the
; boot copy needs no refit, save-under purge or live dock reflow. So the boot carries its own expansion of each, `bvs_`,
; reaching the kernel through BSWK/BSWC, given back at mem_unblob with the rest
; of it. The text is the panel's, macro for macro. In `.boot3` beside its
; callers (drv_boot_x, kmain_o, vx_boot_x) since BOOT3-PLAN wave 4 - the blob's
; before, with a pair of its own, KGO_PAIR bvs - so the hop is `.boot3`'s b3_
; pair above and the blob's pair is gone. The one body it reaches that stays
; in the blob is bvs_apply, the splash's first tick's (B2CALL bvs_apply; it ends in retf, BOOT3-PLAN 16.17).
%define BSW_GO b3_kgo           ; KSWK's and KSWC's shape through `.boot3`'s
%define BSW_CGO b3_cgo          ; own pair (KGO_PAIR b3, above)
%macro BSWK 1
    call BSW_GO
    dw %1
%endmacro
%macro BSWC 1
    call BSW_CGO
    dw %1
%endmacro
VSW_AVAIL bvs
VSW_EQUIP bvs
VSW_SWITCH bvs, BSWK, bvw
VSW_DISP bvs, BSWK
VSW_UNION bvs, BSWK
bvw_rowcalc:                    ; ...and the desktop grid's (desk.inc): the
    B3CALL cfx_grid             ; geometry (cfx_grid, boot3.inc) and the
    BSWC desk_reflow            ; reflow - desk_rowcalc's two halves, in its
    ret                         ; order
%endif
section .boot2                  ; ...and the blob keeps what reads its own CS:
ovl_fdd_cylok:                  ; ovl_fdd_apply's door onto the loader's byte
    and al, [cs:b2_cylok]       ; (boot2.asm): AL &= it, through the BLOB's CS
    retf
DRV_TITLES bdt                  ; the rows' names, for drv_boot_x's 'Loading
                                ; Driver n/N (Title)' - the blob's own copy

section .modu                   ; ...and for the Drivers and Sound pages, in
DRV_ATTACH cdl, cp_cgo                  ; CTRL.DRV's panel half: cp_drv_click and
                                ; cp_snd_click are both .modu
section .modh                   ; ...and for HIBER.DRV's reload after a wake or
DRV_ATTACH hdl, hbg_cgo                  ; a suspend (hbm_reload_m). Here and not in
                                ; hiber.inc because that file is %included
                                ; before this one, and the macro is defined here
section .cold                   ; ...and back: drv_notice_x runs AFTER the first
                                ; desktop paint and opens the Control Panel, so
                                ; it is resident cold code and not this
drv_notice_x:
%ifdef OS88_SHORTCUTS
%ifndef KERN_MEGA               ; (kern_mega relaunches them after mega_enter:
    call stik_boot              ; the widgets FIRST (SPEC.md 110.4), so a
%endif                          ; driver's panel opens IN FRONT of them
%endif                          ; KERN-MEGA-PLAN 14.78 and stik_bootf)
    shr byte [drv_nerr], 1      ; CF = the byte (only ever 0 or 1), and the
    jnc .out                    ; byte 0 after: the test and the clear in one
    mov byte [cp_sel], CP_IDRV
    jmp cp_open_x               ; SPEC.md 2.8.4. drv_notice runs BEFORE
                                ; ui_task starts, so the system disk is still
                                ; the one the machine booted from and this
                                ; load is as reliable as the boot was - which
                                ; is what makes the panel affordable as a
                                ; module at all (docs/plans/completed/ONDEMAND-PLAN.md 2.2).
                                ;
                                ; A TAIL into the body, which is its own far
                                ; entry (ctrl.inc), so its `retf` is ours; it
                                ; keeps AX itself, which is why the bank this
                                ; had went (kernel size pass 21, -8)
.out:
    retf

; =============================================================================
; Far entries (SPEC.md 2.6): the resident thunks in kernel.asm far-call these,
; and these near-call the bodies above, so every routine here keeps its
; ordinary near `ret`.
;
; THERE ARE TWO OF THESE BLOCKS AND NOTHING DISTINGUISHES THEM. A far entry
; does not know who far-called it, so `dvf_*` here and `drvf_*` below the .bss
; are the same four bytes twice - `call <body>` / `retf` - and the only reason
; the second set exists is that it was written when the Control Panel became a
; module (SPEC.md 2.8) and its callers had to become far. What nobody did was
; delete the `dvf_` half those callers had just stopped using: ELEVEN of the
; thirteen were left with no caller at all, nine of them exact duplicates of a
; `drvf_` entry four hundred lines away and two (`drv_blk_call`, `drv_cls_fp`)
; dead outright - their bodies are near-called from inside the cold segment.
; 44 bytes of `.cold`, and SPEC.md 2.6.1 had already named this exact defect
; twice (`drv_status_x`, `drv_cp_count_x`) without the set being swept.
;
; The one that survives is the one with a resident caller: kernel.asm's
; `drv_owns_seg` thunk (`drv_dlg_done`'s went with SPEC.md 2.6.3, the Control
; Panel's window dispatching its completion proc into `.cold` directly).
; Every other `.text` thunk in that
; file far-calls the `_x` BODY directly, which is SPEC.md 2.6.1's deleted
; middle pair - so a new `dvf_` entry is wanted only when the body it wraps
; ends in a near `ret` and something in `.text` has to reach it.
; =============================================================================
dvf_drv_owns_seg:  call drv_owns_seg_x
               retf


; -----------------------------------------------------------------------------
section .bss

drv_nerr:   resb 1              ; 1 = drv_notice owes the user a window
drv_blkcls: resb 1              ; the class whose DSV_BLK drv_blk_call is to
                                ; dispatch, set by dsk_xfer from DV_CLASS
%ifdef OS88_REDIR
drv_fscur:  resw 1              ; drv_fs_seg's answer (SPEC.md 62.9.19): the
                                ; mounted file volume's driver segment
%endif
drv_wcnt:   resb 1              ; live driver worker tasks: +1 inside the
                                ; spawn's IF=0 window, -1 inside task_exit's
                                ; (drv_task). drv_unload waits for 0 before
                                ; the image is freed (SPEC.md 51.7)
%ifdef KERN_BIG                 ; kern_small's slot is a refusing stub, so it
                                ; needs none of this state (SPEC.md 62.9.15)
drv_dlg_row: resw 1             ; the row that asked for a file dialog, 0 =
                                ; nobody (SPEC.md 51.11)
hb_dosseg:  resw 1              ; **NOT A DRIVER WORD, AND HERE ON PURPOSE**:
                                ; the DOS handoff's posted segment, 0 =
                                ; nothing posted (kernel/hiber.inc, SPEC.md
                                ; 96.40.8). It names the poster's REGION and
                                ; is held across claims that can compact
                                ; that region away, so mem_rr_tab has to
                                ; patch it - and beside drv_dlg_seg the two
                                ; are ONE row there for nothing, where a
                                ; lone word of its own would be four bytes
                                ; of .text on every kern_big machine
drv_dlg_seg: resw 1             ; ...the image it was in, so a detach between
                                ; the ask and the answer refuses
%if drv_dlg_seg - hb_dosseg != 2
  %error "hb_dosseg and drv_dlg_seg must stay adjacent (mem_rr_tab names them as one row)"
%endif
drv_dlg_cb: resw 1              ; ...and its near completion proc
drv_dlg_mode: resb 1            ; FDLG_OPEN / FDLG_SAVE, banked across the two
                                ; helpers that answer in AL
drv_dlg_name: resb 14           ; the caller's default name, staged out of its
                                ; own segment
%endif
drv_owner:  resw DRVC_MAX       ; per class: the row whose services are
                                ; published, or 0. Class 1 is index 0
drv_svct:   resw DRVC_MAX - 1   ; ...per class FROM CLASS 2: the offset of its
                                ; service table IN ITS OWN SEGMENT, as
                                ; DRVV_ATTACH answered it, 0 = none published
                                ; (drv_cls_svc_x reads it in place - kernel
                                ; size pass 19, histsys-7). Class 1 keeps a
                                ; copy instead, so it has no word here
drv_svco    equ drv_svct - 2    ; ...indexed (class-1)*2, as drv_owner is
drv_svc:    resb DSV_SIZE       ; ...and THE ONE COPY, the SOUND driver's, so
                                ; every `[drv_svc+DSV_*]` in snd.inc is a near
                                ; read - snd_tick's inside IRQ0 among them
drv_svc_end:
%if drv_svct - drv_owner != DRVC_MAX * 2 || drv_svc - drv_svct != DRVC_MAX * 2 - 2
  %error "driver: drv_init zeroes drv_owner..drv_svc_end as one run"
%endif
drv_cfg:    resb CFG_NB         ; the live settings, staged (layout above).
                                ; THE ONE PIECE OF THE SETTINGS THAT IS STILL
                                ; RESIDENT (SPEC.md 51.5.3): osapi_drv_cfg
                                ; hands a driver its blob out of it at any
                                ; moment in the session, so it is live state
                                ; and not the parser's scaffolding. The FILE
                                ; buffer went with the parser into the two
                                ; images - it was 120 bytes doing nothing
                                ; between a boot and a Control Panel click
%if drv_cfg - drv_svc_end != 0
  %error "driver: drv_init zeroes drv_owner..drv_cfg's end as one run"
%endif

section .text

section .cold                   ; ...the far entries themselves live HERE, or
                                ; their `call <body>` would cross too
; -----------------------------------------------------------------------------
; Far entries for the ON-DEMAND MODULES (SPEC.md 2.8)
;
; The Control Panel is a module now, and its Drivers page is most of what
; reaches in here - eleven bodies, twenty-one call sites. Every one of them
; was a near call the day driver.inc went cold and ctrl.inc was still cold
; with it; the module boundary is what made them far again.
;
; A module is `.cold` in every respect but its address: it runs from a heap
; claim with a CS of its own, so a near call from `.modc`/`.modf` into this
; segment is the bug tools/os88ovlchk.py exists to refuse - the same one
; SPEC.md 2.6 refuses between `.text` and `.cold`. These are `dwf_*`'s idiom
; with a module on the other end instead of `.text`, and they are four bytes
; each because the bodies keep the near `ret` they have always had.
; -----------------------------------------------------------------------------
; ...and three the BOOT OVERLAY needs (SPEC.md 2.5.2): xm_boot_x moved into the
; blob (`.boot3` since BOOT3-PLAN wave 4) and reaches the driver layer exactly
; as a module does.
; (drvf_drv_row, drvf_drv_load_at and drvf_drv_unload went in kernel size
; pass 14: their callers are the boot, CTRL.DRV's panel and HIBER.DRV, and each
; reaches the near body through its own image's KGO_PAIR hop - b3_cgo (the
; blob's bvs_cgo until wave 4), cp_cgo, hbg_cgo - at the five bytes the far
; call was)
; (drvf_drv_call went in kernel size pass 15: its callers are the blob,
; CTRL.DRV and HIBER.DRV, each reaching drv_call through its own KGO_PAIR hop
; at the five bytes the far call was - and the hop keeps BP, drv_call's input)
drvf_drv_cls_svc:        call drv_cls_svc_x
                    retf

; ...and the four SPEC.md 51.5.3's parser needs. drvf_drv_cfg_save is gone with
; the body it wrapped: the save half is inside CTRL.DRV now, so cp_flush_x
; reaches it with a near call and these are what IT has to cross for.
drvf_drv_vol_bank:       call drv_vol_bank
                    retf
drvf_drv_vol_back:       call drv_vol_back
                    retf
drvf_drv_mounted:        call drv_mounted
                    retf
%ifdef VID_EXT                  ; ...and fsx_mode's FSXM_VBE8 (SPEC.md 120.16): a
drvf_vx_call:            call drv_call_ent ; `.text` caller with a ROW in BX
                    retf                    ; and no hop image of its own
%endif
; (drvf_drv_release went in kernel size pass 14: every caller is CTRL.DRV's
; panel, through CPXC, or the boot, through b3_cgo - the hops those two
; images already carry - at the five bytes the far call was. drvf_drv_mounted
; stays: the settings core, `.modc`, may not reach the panel's hop)
; (drvf_drv_find and drvf_ss_mins2idle went in kernel size pass 13: their one
; caller each - hb_probe_x (in `.boot3` since BOOT3-PLAN wave 1) and the
; settings reader's unpack (`.boot3` since BOOT3-PLAN wave 2) - is boot-only,
; with nothing in BP, and
; reaches the near body through wm_cbd)

section .modc                   ; CTRL.DRV's image (SPEC.md 2.8)

; --- SYSTEM.CFG's writer, in the panel's own module (SPEC.md 51.5.3) --------
; The Control Panel is the only thing in the tree that writes the settings
; file - cp_flush_x, on the way out of the panel and on the way to a reboot -
; so the writer belongs in the panel's image and not in the kernel. It is
; .modc HERE rather than in ctrl.inc so that it sits beside the macro it
; expands and beside the reader it must agree with; the module is one image
; whichever file emits into it, so cp_flush_x reaches cp_cfg_save near.
;
; It carries its OWN copy of the tables and the file buffer. That is the trade
; the whole of 51.5.3 makes: two copies in two files, both emitted from the one
; macro above, against one copy in a segment every machine pays for.
CFG_DATA   cpc
CFG_MAP    cpc
CFG_SHARED cpc
CFG_SAVE   cpc
CPS cpc_sysname, 'KERNEL.SYS'   ; what makes a disk THE system disk (19.6): the
                                ; settings are written beside it or not at all
CPS cpc_cfgname, 'SYSTEM.CFG'
%ifdef KERN_BIG
cp_vgc_force:                   ; SPEC.md 39.28: THE ONE COPY, in the settings
    VGC_FORCE                   ; core - SC_OP_VGC at boot (drv_boot_x) and
%endif                          ; ctrl.inc's cp_vid_click on the tick
section .modcb                  ; the writer's file buffer is the module's
cpc_buf:    resb CFG_FBUF       ; own BSS (docs/plans/MODULE-SELFCONTAIN-PLAN.md
                                ; 3): cpc_ser fills it whole before a byte of it
                                ; is written. Zeros at the file's end (kernel.asm
                                ; 's MODB_TAIL), so the claim holds it with no
                                ; figure in the kernel. ES = CS reaches it. On
                                ; kern_big too, where a desktop gesture loads
                                ; the settings CORE alone: mod_need claims the
                                ; WHOLE image for MOD_SETS as well, so this tail
                                ; is inside that claim on either load (SPEC.md
                                ; 2.8.7), though that read stops short of it
section .modc
; [CSEG x] carries NO prefix in this block on kern_mega (kern_mega size pass
; 3, -3): its CSDO sites run with DS = the image already, a non-BP operand's
; default, so kernel.asm's `ds:` was a 3Eh byte each. None has a BP base,
; which would fall to SS (tests/unit/t_cswrite.py refuses one). kernel.asm's
; definition comes back at the block's foot
%ifdef KERN_MEGA
 %xdefine DRV_CSEGK CSEG
 %define CSEG
%endif

; =============================================================================
; The Floppy page's Cylinder, at the save (SPEC.md 31.14)
;
; HERE, in the settings CORE (.modc), and not beside the page in .modu: both
; are called from cpc_save, and MOD_SETS loads the core ALONE for a desktop
; gesture's save - so the core may name nothing of the panel's (SPEC.md
; 2.8.7). The page only sets [cp_fdbsd], a RESIDENT byte (ctrl.inc), so a
; save that fails and is retried on a later load still owes what it owed.
; =============================================================================
%macro CPC_SCRATCH 0            ; (a macro, so MOD_CACHE's kernel.asm can put
cp_fdno:   SCR_B                ; it in CTRL.DRV's SCRATCH TAIL, SPEC.md 2.8.3)
                                ; cpc_fdtest turned Cylinder back to Auto:
                                ; cp_flush_x says so after the save
cp_fdn:    SCR_B                ; cpc_fdtest's track count
%endmacro
%ifndef MODC_KEEP               ; ...and here, where they always were, on a
    CPC_SCRATCH                 ; kernel that keeps no dropped image
%endif
TOASTSTR cp_s_fdno, 'No Cylinder Here: Auto' ; ...and what it says. A toast
                                ; copies its line (SPEC.md 59), so it may be
                                ; read out of this image through ES = CS
cp_fdnop:  dw cp_s_fdno         ; ...through this, which cp_flush_x reads cs:

; -----------------------------------------------------------------------------
; cpc_fdtest - can THIS machine read across a head? Asked once, at the save
;              that follows a Cylinder pick (SPEC.md 31.14)
; in:  the BOOT VOLUME mounted and verified as the system disk (cpc_save)
; out: nothing; a machine that cannot has [drv_cfg+CFG_FDR] = 0 (Auto) and
;      [cs:cp_fdno] = 1. All registers preserved
;
; Asked only when the answer is not already known: the Reads row changed this
; session, it says Cylinder, and this boot did NOT cross a head already
; (boot_cylrun 0 - a 286 and up, which the gate kept off the canary, or a
; machine whose canary failed). An XT that passed is never asked again.
;
; The question is the one dsk_xfer would put, put the way it would put it:
; cylinder 1 of the system disk as ONE cylinder run - [dsk_cylrun] raised for
; it and the crossing read below alone - and then each of its two tracks
; track-bounded, compared word for word. Cylinder 1 is KERNEL.SYS on every
; geometry this tree builds (the loader reads the kernel from the start of the
; data area), so the sectors are never blank and a head's worth of them
; cannot match the other head's by accident. [dsk_rah_busy] keeps SPEC.md
; 18.95's cache out of it, or the second read would be served the first one's
; bytes.
;
; The run must not be split at a 64KB DMA page - dsk_runcap would shorten it,
; and a run cut at the head proves nothing - and a module has no door to
; mem_claim_dma. So the claim is FOUR tracks and the cylinder (two) is placed
; by hand: at the base if it fits before the next page, else ON the page, with
; the track buffer whichever side has room. R paragraphs to the page and T a
; track: R >= 2T fits at once; T <= R < 2T leaves a track below; R < T ends
; the cylinder at R + 2T < 3T, with the track after it, inside 4T.
;
; Two ROM classes cannot cross a head, and they fail differently. One LIES -
; the other head's sectors, CF = 0 - and the compare catches it. The other
; ERRORS, and dsk_xfer hides that: three strikes, then single sectors, and
; CF = 0 with the right bytes. So [dsk_ioerr], which only a failed int 13h
; writes, is cleared first and read after, and a non-zero one is a NO. A
; two-sector run across the head goes first, so that controller costs three
; strikes and not three for every sector of head 0 before the answer.
;
; A read that FAILS outright answers nothing and the pick stands - the
; loader's canary still decides at every boot. So does a heap that cannot
; spare 18..36KB.
; -----------------------------------------------------------------------------
%ifdef KERN_MEGA
; cpc_k1dx / cpc_k0di - KSEG's kern_mega body, written once for cpc_fdtest's
; three: AX = a selector over paragraph DX through MEGA_SEL_K1, or over DI
; through K0. Every register but AX kept, FLAGS included (mega_kaimf's own
; contract); a site is `push ax / call / mov sreg, ax / pop ax`, 7 bytes for
; KSEG's 16 (kern_mega size pass 3)
cpc_k1dx:
    push di
    mov ax, dx
    mov di, MEGA_SEL_K1
    jmp short cpc_kgo
cpc_k0di:
    push di
    mov ax, di
    mov di, MEGA_SEL_K0
cpc_kgo:
    call COLD_SEG:mega_kaimf
    pop di
    ret
; CPC_KSEG sreg, k0di|k1dx - KSEG through the two above (KSEG itself off mega)
%macro CPC_KSEG 2
    push ax
    call cpc_ %+ %2
    mov %1, ax
    pop ax
%endmacro
%else
%macro CPC_KSEG 2
  %ifidni %2, k1dx
    mov %1, dx
  %else
    mov %1, di
  %endif
%endmacro
%endif

cpc_fdret:                      ; the five early refusals' `ret`, in short
    ret                         ; reach of them (it was 230 bytes away)
cpc_fdtest:
    cmp byte [cp_fdbsd], 0
    je cpc_fdret
    cmp byte [drv_cfg+CFG_FDR], 2
    jne cpc_fdret
    cmp word [boot_cylrun], 0
    jne cpc_fdret                    ; this boot crossed a head: it can
    test byte [dsk_unit], 0x80
    jnz cpc_fdret                    ; a hard disk: nothing here to ask
    cmp word [disk_heads], 2
    jne cpc_fdret
    call kentm_bp               ; KENT: push ax..bp (the core's own ladder)
    push es
    mov ax, [disk_spt]
    shl ax, 1                   ; 2*spt KB = four tracks
    mov bx, MEM_K_MOD           ; the panel module's, and gone before it is
    call COLD_SEG:mmf_mem_claim_lo ; DX = the claim, CONVENTIONAL (50.6.14)
    jc .out
    mov si, dx                  ; SI = the claim, for the free
%ifdef KERN_MEGA
    mov ax, dx                  ; kern_mega: the page arithmetic below is on
    call COLD_SEG:mega_s2segc ; the claim's real PARAGRAPH (a selector in
    cmp ax, 0xFFFF              ; protected mode), and every segment register
    je .free                    ; is loaded through a scratch selector
    mov dx, ax                  ; (KSEG, KERN-MEGA-MEMORY-PLAN MC7.6)
%endif
    mov bp, [disk_spt]
    mov cl, 5
    shl bp, cl                  ; BP = T, a track in paragraphs
    mov cx, dx
    and ch, 0x0F
    neg cx
    add cx, 0x1000              ; CX = R, paragraphs to the next 64KB page
    mov di, dx                  ; DI = the cylinder's segment
    mov bx, bp
    shl bx, 1                   ; BX = 2T
    cmp cx, bx
    jae .after                  ; it fits before the page
    add di, cx                  ; ...else it starts ON the page
    cmp cx, bp
    jae .read                   ; DX = the claim's base: the track goes there
.after:                         ; (else no track's room below it: one jcc,
                                ; kernel size pass 21, -2)
    mov dx, di
    add dx, bx                  ; the track buffer after the cylinder
.read:
    inc byte [dsk_rah_busy]
    CPC_KSEG es, k0di           ; (kern_mega: the cylinder through K0)
    xor bx, bx
    mov byte [dsk_ioerr], 0     ; written only by a FAILED int 13h, so it is
                                ; how a crossing that ERRORS is seen at all:
                                ; dsk_xfer falls back to single sectors and
                                ; answers CF = 0 with the right bytes
    mov byte [dsk_cylrun], 1    ; ONE cylinder run, the way dsk_xfer would
    mov ax, [disk_spt]
    mov cx, ax
    shl ax, 1
    add ax, cx
    dec ax                      ; AX = head 0's last sector of cylinder 1...
    mov cx, 2                   ; ...and the next: ONE call across the head,
    call COLD_SEG:dskf_disk_read    ; three strikes at most and not three a
    jc .rdone                   ; sector of the whole track
    cmp byte [dsk_ioerr], 0
    jne .rdone
    mov ax, [disk_spt]
    shl ax, 1                   ; AX = cylinder 1's LBA (two heads)...
    mov cx, ax                  ; ...and CX = its sectors
    call COLD_SEG:dskf_disk_read
.rdone:
    mov byte [dsk_cylrun], 0    ; (boot_cylrun is 0, so this IS its value)
    jc .done                    ; no answer: the pick stands
    cmp byte [dsk_ioerr], 0
    jne .no                     ; it answered by falling back: no crossing
    CPC_KSEG es, k1dx           ; ES:0 = the track buffer (kern_mega: K1)
    mov cx, [disk_spt]
    CSDO mov byte [CSEG cp_fdn], 2
.trk:
    call COLD_SEG:dskf_disk_read    ; LBA AX, one track, track-bounded
    jc .done
    push cx
    push si
    push di
    push ds
    CPC_KSEG ds, k0di           ; DS:0 = this track's half of the cylinder run
    xor si, si
    xor di, di
    mov ch, cl
    xor cl, cl                  ; CX = spt*256 words
    cld
    repe cmpsw
    pop ds
    pop di
    pop si
    pop cx
    jne .no
    add ax, cx                  ; the next track's LBA
    add di, bp                  ; ...and the cylinder run's next half
    CSDO dec byte [CSEG cp_fdn]
    jnz .trk
    jmp short .done
.no:
    mov byte [drv_cfg+CFG_FDR], 0   ; Auto - and cpc_fdbs then writes byte 509
    CSDO mov byte [CSEG cp_fdno], 1 ; as 0, which is what Auto means there
.done:
    dec byte [dsk_rah_busy]
%ifdef KERN_MEGA
.free:
%endif
    mov dx, si
    mov bx, MEM_K_MOD
    call COLD_SEG:mmf_mem_free
.out:
    pop es
    jmp kretm_bp

; -----------------------------------------------------------------------------
; cpc_fdbs - the boot sector's Cylinder byte, made to match the setting
; in:  the BOOT VOLUME mounted and verified as the system disk - cpc_save's
;      own state, which is the only place this is called from
; out: CF = 0 written or nothing owed; CF = 1 and AX = FERR_IO
; clobbers: AX
;
; Cylinder is two bytes in two places because two programs read it. SYSTEM.CFG
; is the kernel's - ovl_fdd_apply, for a hard-disk boot - and the boot sector's
; BS_CYLASK is the LOADER's, which has no file system and reads it `ss:` at
; the 286 gate: set, a 286 takes the cylinder bound and the canary decides,
; exactly as on an 8088. Either byte alone is SAFE: SYSTEM.CFG's Cylinder
; without this one leaves a 286's floppy boot at the track bound, because
; b2_cylok says it never looked; this one without SYSTEM.CFG's is a canary
; run on a 286, which is what the canary is for.
;
; Owed only when the Reads row changed this session ([cp_fdbsd]), so a
; save over any other setting pays nothing for it - and written only when the
; byte differs, so a pick changed and changed back pays one read. A hard
; disk's sector 0 is boothd's and its boot never reaches the gate, and a
; sector whose byte is neither 0 nor 1, or that does not end 55AA, is not one
; this tree wrote: both are left alone, and that is not a failure.
; -----------------------------------------------------------------------------
cpc_fdbs:
    cmp byte [cp_fdbsd], 0
    je .ret                     ; nothing owed (CF = 0: equal)
    test byte [dsk_unit], 0x80
    jnz .ret                    ; a hard disk's (CF = 0: test clears it)
    push bx
    push cx
    push es
    push ss
    pop es                      ; ES = LOW_SEG: dsk_secbuf is .lowbss
    mov bx, dsk_secbuf
    mov cx, 1
    xor ax, ax                  ; LBA 0
    call COLD_SEG:dskf_disk_read
    jc .err
    cmp word [es:bx+510], 0xAA55
    jne .done
    cmp byte [es:bx+BS_CYLASK], 1
    ja .done
    xor ax, ax                  ; AL = 1 for Cylinder, 0 for the rest
    cmp byte [drv_cfg+CFG_FDR], 2
    jne .v
    inc ax
.v:
    cmp [es:bx+BS_CYLASK], al
    je .done
    mov [es:bx+BS_CYLASK], al
    xor ax, ax
    call COLD_SEG:dskf_disk_write   ; CX and BX survive: dsk_xfer is KENT
    jc .err
.done:
    and byte [cp_fdbsd], 0      ; cleared, and CF = 0 with it. (`mov` + `clc`
                                ; made the `jc` above `72 08` - which IS
                                ; kern_emu's COLD_SEG, 0872h, three bytes
                                ; after a far call's 9Ah: mod_cfix's scan
                                ; would have re-pointed it, and os88rom's
                                ; proof refused the build, MOVABLE-COLD-PLAN 4)
    jmp short .out
.err:
    mov ax, FERR_IO             ; [cp_wdirty] stays set and so does this, so
    stc                         ; the next close tries both again
.out:
    pop es
    pop cx
    pop bx
.ret:
    ret

; -----------------------------------------------------------------------------
; cp_cfg_save - what cp_flush_x calls (SPEC.md 51.5)
; out: CF = 0 written; CF = 1 and AX = FERR_*
;
; ovl_cfg_load's reason for existing, one image over: a label a macro pastes
; together is one tools/os88ovlchk.py cannot map to a section, and this is the
; only cpc_ label anything outside the expansion names.
; -----------------------------------------------------------------------------
cp_cfg_save:
    jmp cpc_save                ; a tail call INSIDE one image - not the thing
                                ; SPEC.md 2.6's fourth rule refuses, which is a
                                ; `jmp` to a cw_ shim whose retf would then pop
                                ; a near return address
%ifdef KERN_MEGA                ; kernel.asm's [CSEG x] again (the block
 %xdefine CSEG DRV_CSEGK        ; head's override)
%endif

section .text

; -----------------------------------------------------------------------------
; drv_pkg_call_x - a PACKAGE reaching a driver (SPEC.md 20.11)
; in:  BH = the DRVC_* class, BL = a verb the driver defines; AX/CX/DX/SI/DI
;      the driver's to define. ES = the CALLING PACKAGE's segment, put there
;      by the X stub - which is the whole reason this cell is one: a socket
;      verb's buffer is the package's, and the driver has to be able to read it
; out: CF=1 with AX=0 when no driver of that class is published or it
;      published no DSV_PKGCALL; otherwise whatever the driver answers
;
; The kernel's entire knowledge of what is behind this is: none. It looks up
; the class's publication slot, checks the fence, and far-calls the driver's
; own dispatcher exactly as drv_fs_call does - which is what keeps a
; networking ABI, or any other, out of a kernel that would then owe it a
; contract for ever (SPEC.md 20.8 rule 4).
;
; IN .text ON PURPOSE. The class arithmetic is four instructions and the far
; pointer lives in .text data, so `cs:` reaches it - where the cold half of
; this module would need a shim in each direction for ~50 bytes of work.
; -----------------------------------------------------------------------------
; **DI IS THE CALLER'S ON ENTRY TO THE DRIVER, AND THAT COST A RUN.** This
; routine needs a scratch register for the class arithmetic and used DI,
; popping it only after the far call - so a verb was entered with DI holding
; `&drv_fptr` instead of whatever the package put there. SI survived, so a
; verb that SENDS worked perfectly and a verb that RECEIVES wrote its bytes
; into the package's segment at an offset nobody chose: tests/socktest fetched
; all 232 bytes of a page, reported the right count, and showed 30 bytes of
; nothing where the reply's first line should have been.
;
; The fix is the push ORDER plus a per-class call site. BP must still hold the
; near proc at the `call far` (the header's dispatcher is `call bp`/`retf`),
; so the caller's BP cannot come back before it - which means DI must be
; pushed ABOVE BP to be poppable, and the far pointer must be reachable
; without a register. drv_blk_call_x STAGES one instead, and may: its only
; caller is dsk_xfer, which holds [sch_lock] across the transfer. This cell
; holds nothing and is documented worker-safe, so a shared staging word is one
; a second task can rewrite between the store and the call - which is why the
; one site below stages nothing: drv_pkg_disp builds the far frame on the
; caller's own stack from DS, which is per task.
drv_pkg_call_x:
    push ds
    push bp                     ; ...UNDER DI: BP stays the near proc across
    push di                     ; the far call and DI must not
    push ax                     ; the caller's AX, back just before the call
    mov al, bh
    push es                     ; THE CALLER'S ES, which the driver reads its
                                ; buffer through - drv_cls_svc_x answers in it
    call COLD_SEG:drvf_drv_cls_svc  ; ES:DI = the class's table. CF = it
%ifdef KERN_MEGA                ; has none: 0, DRVC_POINT, not published or
    jc .noes                    ; out of range. AX is preserved
%endif
    mov bp, [es:di+DSV_PKGCALL] ; BP = the driver's near proc, read in place
                                ; (kernel size pass 19) - EMS.DRV's too, which
                                ; rode drv_fptr7's offset half until then. On
                                ; a refusal this reads a word a few bytes into
                                ; whatever ES then is, which real mode does
                                ; harmlessly, and `mov` keeps the CF the `jc`
                                ; below reads: no `jc .noes` round it (kernel
                                ; size pass 21, -2). kern_mega keeps it - a
                                ; null selector there would fault on the read
.noes:
    pop es
    jc .none                    ; (pop writes no flag)
    or bp, bp
    jz .none                    ; ...and 0 is THE FENCE: not published, so not
                                ; reachable. (HDD.DRV's reaches three verbs and
                                ; no sector: SPEC.md 52.1.4, 117.4). AL is
                                ; still BH: drv_cls_svc_x keeps AX, and its
                                ; second load went (kernel size pass 21, -2)
    cbw                         ; BH is 1..DRVC_MAX here, so AH = 0
    dec ax
    shl ax, 1
    shl ax, 1
    xchg ax, di                 ; DI = (class-1) * 4: drv_fptr's row...
    mov ax, [cs:di+drv_fptr+2]
    or ax, ax
    jz .none                    ; nothing attached, or attached and not yet
                                ; published (SPEC.md 51.2.1)
    cmp bh, DRVC_EMS            ; WHO IS ASKING (SPEC.md 107.1): EMS keys its
    je  .slot                   ; pages on the caller's INSTANCE, a package's
    cmp bh, DRVC_NET            ; segment being free to move (66), and
    jne .who                    ; ETHER.DRV keys its ring pool's lifetime on
.slot:                          ; it (SPEC.md 72.13.4). BH is the class,
    push dx                     ; which the driver knows already, so it
    call inst_caller            ; carries the slot instead - and both drivers
    mov bh, dh                  ; put the class back before they return, so
    pop dx                      ; the BX a package called with is the BX it
.who:                           ; gets
    mov ds, ax                  ; DS = the driver's segment, so DI can go back
    pop ax                      ; the caller's AX
    pop di                      ; ...and the caller's DI, which a verb taking
                                ; ES:DI is about to write through
                                ;
                                ; THE CALL SITE IS THE CLASS'S OWN PAIR, and
                                ; nothing is staged: this cell takes no lock
                                ; and is legal from a worker (SPEC.md 20.6
                                ; rule 7), so a second task entering it for
                                ; another class would have rewritten one shared
                                ; word between the store and the call - driver
                                ; B's dispatcher entered with driver A's image
                                ; in DS. drv_svc_call and drv_fs_call far-call
                                ; these same pairs from fixed sites for the
                                ; same reason, and through CS because DS has
                                ; just gone (SPEC.md 20.11)
                                ; ...AND THE FIVE SITES ARE ONE, because what
                                ; differed between them was only the SEGMENT
                                ; and DS is already holding it. Every row's
                                ; OFFSET half is PKG_DISP and stays PKG_DISP -
                                ; drv_publish writes [di+2] and drv_release
                                ; writes word [di+2], 0, both the segment half
                                ; and nothing else (see drv_fptr's declaration)
    push es                     ; SPEC.md 66.6.3, AND THE ONE SITE WHERE ES IS
    KES                         ; NOT ALREADY THE KERNEL'S: this cell is an X
                                ; stub, so ES is the CALLING PACKAGE's and the
    call COLD_SEG:wm_nest_pushd_x   ; driver reads its buffer through it - the
    pop es                      ; push is ES-relative, so it is borrowed for
                                ; three instructions and handed straight back.
                                ; .text, so the far entry (SPEC.md 2.6.1)
    call KERNEL_SEG:drv_pkg_disp
    KDS                         ; DS IS THE DRIVER'S at the return and the pop
                                ; below restores the caller's, so borrowing it
    call COLD_SEG:wm_nest_pop_x ; costs nothing; the pair writes no flag, which
                                ; is what keeps the driver's CF the answer
.done:
    pop bp
    pop ds
    ret
.none:
    pop ax
    pop di
    xor ax, ax
    stc
    jmp short .done             ; ...and .done's two pops and `ret`, which
                                ; were written out a second time here (kernel
                                ; size pass 17, -1)

; -----------------------------------------------------------------------------
; drv_pkg_disp - drv_pkg_call_x's far call, synthesised on the CALLER'S STACK
; in:  DS = the driver's segment
; out: whatever the driver's dispatcher answers
;
; The class ladder above it was five `call far [cs:drv_fptrN]` sites, 53 bytes,
; and the header's reason for refusing a staged pointer was right: a shared
; word is one a second task can rewrite between the store and the call. THE
; STACK IS PER TASK, so a frame built here is re-entrant where a word is not.
; DS is the driver's segment by the time the ladder is reached and PKG_DISP is
; every row's offset, so the two halves of the far pointer are in hand without
; naming a class at all.
;
; A TOP-LEVEL LABEL and reached by a real `call KERNEL_SEG:`, not a local one
; inside drv_pkg_call_x. That is not decoration: os88ovlchk classifies a
; routine by the return instructions inside its extent, and a `retf` inside
; drv_pkg_call_x would make that extent {ret, retf} and retire the return-kind
; check on the routine FOR EVER. Split this way each is judged - the caller
; near, this far - and the far call costs nothing over the `jmp short .done`
; the inline form would have needed, because the far call's return address IS
; the next instruction.
;
; Peak stack is 4 bytes deeper than a real `call far` for the length of the
; two pushes.
; -----------------------------------------------------------------------------
drv_pkg_disp:
%ifdef HMA_DRV
    pushf                       ; A SEGMENT IN THE HMA has its dispatcher
    push ax                     ; DRV_HMA_ORG further on (HMA-PLAN 5): two
    mov ax, ds                  ; far jumps, so each is the constructed
    cmp ax, DRV_HMA_SEG         ; `push / push / retf` the stack walker reads
    pop ax                      ; as one. The flags are the caller's either
    jae .hma                    ; way, and a heap driver pays the compare
    popf
    push ds                     ; the TARGET segment: DS is the driver's
    push word [cs:ld_fp]        ; ...and PKG_DISP, which nothing writes -
    retf                        ; drv_fptr's is a driver's now (drv_publish)
.hma:
    popf
    push ds
    push word [cs:drv_hmadisp]
    retf
drv_hmadisp: dw DRV_HMA_ORG + PKG_DISP
%else
    push ds                     ; the TARGET segment: DS is the driver's
 %ifdef KERN_MEGA
    MEGA_CSELTOP                ; ...as its CODE alias (kernel/mega.inc)
 %endif
    push word [cs:drv_fptr]     ; ...and PKG_DISP, which nothing writes
    retf
%endif

%else
; =============================================================================
; ...AND THE `kern_small` ARM: what a machine with no drivers answers
; =============================================================================
; SPEC.md 51.0. Every stub below is the answer the LIVE body already gives on
; a machine where nothing is published - `drv_svc_none`'s `xor ax,ax / stc`,
; an empty class table, a row that owns no segment - so not one caller had to
; change. That is the whole reason this is a stub block and not ~90 gated call
; sites: `drv_fs_call` alone has 25 of them across six files, and a sweep over
; those is exactly the shape that introduces a defect nobody sees (SPEC.md
; 38.0's `fdlg_hasdot`).
;
; They are `.cold` because that is where the bodies they replace were, and
; because a caller's `call` does not care which segment the answer comes from
; when both are near.

section .cold

; --- the dispatchers: GONE from this build (kernel size pass 11) -----------
; drv_svc_none / drv_fs_call / drv_blk_call_x were one `xor ax, ax / stc /
; ret` - "no driver of this class" (SPEC.md 62.9.1) - and every caller of
; them here was a redirected or driver-volume arm, which SPEC.md 62.9.2.3
; gates out of this build: dsk_xfer's .drv, the FAT read bodies' FSV_* arms,
; and FILECP.DRV's five. A reader added on kern_small now fails to ASSEMBLE
; rather than calling a refusal, which is the answer the arm wanted anyway.
; (drv_svc_call_x and kernel.asm's thunk to it are gone from this build:
; their one caller here was snd_release_inst's DSV_RELINST, which is
; OS88_DRIVERS's now - kernel size pass 11. The stub was a `retf` and NOT the
; near tail above, because the thunk far-called it: sharing that tail
; returned to the caller's OFFSET with COLD_SEG still on the stack, which
; tests/fdlgdrop.py, dispclose-small and fdlgchsmall caught in pass 10)

section .text
; ...and OSAPI_DRV_CALL's body is `.text` on the live arm, because kernel.asm
; reaches it NEAR from an API slot (SPEC.md 20.11.2). The stub has to be in
; the same section or tools/os88ovlchk.py reports the slot as a near call
; across a segment boundary - which it caught, on this exact line.
drv_pkg_call_x:
    xor ax, ax
    stc
    ret
section .cold

; (drv_cls_fp / drv_cls_svc have no caller here: their two in disk.inc are
; OS88_DRIVERS's - the fence and dsk_xfer's DVK_DRV arm - kernel size pass 11)

; (...and so are drv_fs_has, drv_owns_seg_x and osapi_vol_fence, one `stc /
; ret` that said "no driver": FILECP.DRV's FSV_ENUM probe, mem_sum_kb's
; driver-buffer test and the volume slots' fence were their last callers, and
; each is gated or stated - kernel size pass 11)

; --- the lifecycle: hooks kmain calls unconditionally -----------------------
; Gating the CALL SITES would put %ifdefs into the boot sequence to say
; nothing; a `retf` says the same thing and keeps kmain readable as the ladder
; it is (SPEC.md 15) - and kmain is the boot OVERLAY, so its call sites cost
; this build no resident byte. The two RESIDENT sites, ui_cmd_reboot's
; drv_shutdown and app_close_win's drv_cp_closed, are gated instead: a far
; call is five bytes of .text each, where the stub is one byte for all of
; them (kernel size pass 11).
; ...and the four the live arm ends in `retf`, because their callers reach
; them with `call COLD_SEG:` from a module or from .text (SPEC.md 2.6.1).
; tools/os88ovlchk.py checks the pairing both ways and named all four.
                                ; (THEIR `retf` is the refusals' below, past
                                ; its `stc`: kernel size pass 20)
section .modu                   ; ...and the stub goes where the body went, or
drv_status_x:                   ; the two builds would put one name in two
drv_errstg:                     ; different segments (the one status a row
    CPSTAGE drv_s_off           ; could ever have, and the one word cp_snd_note
    ret                         ; can have to say) - staged, the image's own
TOASTSTR drv_s_off, 'Not loaded'
section .cold

section .ovl                   ; ...and these two are BOOT-OVERLAY code on the
                                ; live arm (SPEC.md 2.5.2), reached near from
                                ; kmain's own overlay window
drv_init_x:
drv_sniff:
    retf                        ; the boot ladder enters an overlay rung with
                                ; `call far [spl_fp]` (SPEC.md 2.5.3)
section .cold

; --- and the far entries the resident thunks in kernel.asm name -------------
; They are `retf` because that is how the thunk calls them; the API pair
; keeps its slot (SPEC.md 20.4 - a slot's OFFSET is the ABI, so a gated
; feature refuses rather than moving the table under every package that was
; built against it) and CF = 1 is what a package already reads as "this
; kernel cannot".
osapi_drv_cfg_x:
osapi_drv_dlg_x:
osapi_vol_add_x:                ; ...and the three fenced volume slots (SPEC.md
osapi_vol_del_x:                ; 51.8), whose fence refuses every caller here:
osapi_vol_mount_x:              ; CF = 1 is what each answered, AL untouched
osapi_desk_item_x:              ; (kernel size pass 11) - and desk.inc's item
osapi_mem_hma_x:                ; door, whose driver arm is gone with them and
                                ; whose package arm is kern_big's (SPEC.md
                                ; 26.9); and OSAPI_MEM_HMA, which only a LOADED
                                ; driver may ask and kern_small has no HMA to
                                ; answer from (SPEC.md 2.10.8, kernel size
                                ; pass 12) - and the Drivers page's five
                                ; below, one `stc` / `retf` for all of them
                                ; (kernel size pass 20, -3 with the four bare
                                ; `retf`s, which enter past the `stc`)
drvf_drv_cls_svc:
drvf_drv_cp_class:
drvf_drv_cp_call:
drvf_drv_row:
drvf_drv_unload:
    stc
drv_notice_x:
drv_cp_closed_x:
drv_shutdown_x:
drv_task_x:
    retf

; ...and "what is this class holding" (SPEC.md 51.12), which on a machine with
; no driver layer is NOTHING, of no class, for ever. AX is the answer, so the
; refusal states it rather than leaving the caller's register looking like a
; figure - and it is the only one now, the count having gone (51.12.3).
osapi_drv_classk_x:
osapi_drv_use_x:                ; ...and OSAPI_DRV_USE: no driver layer to
                                ; bring anything up in (SPEC.md 117.3)
%ifndef OS88_REDIR
osapi_fs_ent_x:                 ; ...and OSAPI_FS_ENT, legal only inside an
%endif                          ; FSV_LIST that cannot happen here: AX = 0, CF
    xor ax, ax                  ; = 1 is its own refusal (kernel size pass 11)
    stc
    retf

; --- ...and the Control Panel's Drivers page, which is not listed at all ----
; SPEC.md 51.0: the page's row is out of `cp_items`, so nothing can select it
; and none of these is reachable. They are stubbed rather than gated because
; the page lives in CTRL.DRV - an on-demand MODULE on both builds - so gating
; its eleven interleaved regions would move no resident byte and would put a
; %ifdef through the middle of the Sound page, which stays. (The stubs, drvf_*,
; are the refusals' `stc` / `retf` above.)
section .modu                   ; ...and the panel's two names for drv_load and
cdl_load:                       ; drv_tier, which are DRV_ATTACH's in CTRL.DRV
cdl_tier:                       ; itself on kern_big (kernel size pass 13) and
    stc                         ; refuse here as the stubs above do: CF = 1,
    ret                         ; AL untouched
section .cold


B3SECT
; drv_boot loads what SYSTEM.CFG asks for, and kmain_o's ladder calls it with
; B3CALL. There is no SYSTEM.CFG here and nothing to load, so the rung is a
; `retf` rather than a gap in the ladder - kmain_o stays readable as the
; sequence it is (SPEC.md 15). In `.boot3` with kmain_o since BOOT3-PLAN wave
; 4, as kern_big's is since wave 2: one call, one home, on every kernel.
drv_boot_x:
    retf                        ; B3CALL's far entry (SPEC.md 2.9.15)

section .modc                   ; CTRL.DRV's image (SPEC.md 2.8): cp_flush_x
                                ; reaches this NEAR, so the stub has to be in
                                ; the same image and not in .cold
cp_cfg_save:
    ret                         ; SPEC.md 51.5.3's writer, with no file to write

section .text
; --- the DATA other files still name ----------------------------------------
; drv_svc, drv_owner, drv_blkcls and drv_memk WERE here as zeros a reader
; read to learn "no driver": the sound layer's release cell, the Sound page's
; tier answers, dsk_xfer's class store and the Drivers page's heap figure.
; Every one of those readers is OS88_DRIVERS's now and says so in assembly,
; so the zeros went with them (kernel size pass 11).
drv_e1_l:     db 'A:', 0        ; disk.inc's DRVE_DISK error string points at
                                ; this, and that table is not the driver
                                ; layer's (SPEC.md 52.10.3)
fdlg_s_drive: db 'Drive', 0     ; the Standard File dialog's own button
                                ; caption, six bytes of its own on both builds
                                ; now (kern_big's was the tail of a resident
                                ; 'Hard Drive' until kernel size pass 14 took
                                ; the titles out) - see SPEC.md 38.3

section .cold
%endif                          ; OS88_DRIVERS

section .text                   ; ...and the file ends in .text, where it began
                                ; - on BOTH arms, which is what SPEC.md 1's
                                ; section rule needs from a gated file
                                ; (SPEC.md 2.6 rule 1). There is no staged far
                                ; pointer here any more: drv_pkg_call far-calls
                                ; the class's own drv_fptr pair, because a
                                ; staged one is a word two tasks share

; =============================================================================
; DRIVERS, OUT OF THE WAY (SPEC.md 51.11) - the bodies are HIBER.DRV's
; =============================================================================
; OSAPI_DRV_SUSPEND (0x0550) is an unload and a reload, and this tree already
; shipped that pair twice before the slot existed: hbm_detach/hbm_reload around
; a hibernate (SPEC.md 87.4) and ss_reap_x after a screen saver. The slot's
; first body was a THIRD copy of the hibernate's sweep - 217 resident bytes of
; .text with a DRVV_HWINFO ask and a third skip added - so it is the
; hibernate's sweep now, in the hibernate's module, and what stays resident is
; kernel.asm's six-byte thunk and hiber.inc's cold dispatcher. The record it
; fills (DQ_*) and the verb it asks (DRVV_HWINFO) stay here, because they are
; the driver ABI's; the mask of rows it took out is hiber.inc's [hb_susp],
; beside the hibernate's own.
