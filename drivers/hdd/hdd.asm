; =============================================================================
; os8088 - HDD.DRV
;
; The loadable hard-disk driver (SPEC.md 51.8/52): MFM through an XT
; controller card's own ROM, and CHS-only IDE: the transport, the volume
; table and mounting, because the kernel's half of this is four API slots and
; a volume table, and nothing above them belongs in a kernel that boots
; machines with no hard disk at all. Everything the user can see - the Control
; Panel's Hard Drive page with its Mount button, the disk tool that partitions
; and formats, the installer - is HDDTOOL.DRV's, read off the system volume on
; demand (SPEC.md 52.11, 52.13).
;
; WHAT THE KERNEL KEEPS AND WHY. A volume is a small index with
; VOLUME-RELATIVE LBAs (SPEC.md 18.7), so the FAT layer, the directory
; walker and the write path are the floppy's, unchanged. They were 16 bits,
; which capped a partition at 31.99MB; since SPEC.md 18.7.5 DSV_BLK takes a
; 32-bit one in DI:SI and the cap is FAT16's own (HP_MAXHI:HP_MAXLO,
; 2,047.9MB). This driver holds the 32-bit partition base and adds
; it, which is the whole of what "partitions" means to os8088.
;
; THE TRANSPORT LADDER (SPEC.md 52.1), in probe order:
;
;   int 13h, drive 80h/81h   AH=08h answers and LBA 0 reads. This is the ST-11M
;                            and every other XT/AT card with a ROM, and IDE on
;                            any machine whose BIOS knows the drive. It is
;                            FIRST on purpose: the machine whose BIOS already
;                            knows a drive is the machine whose partition
;                            table, geometry and drive-parameter block were
;                            all written to agree with that BIOS.
;   IDE task file 1F0h/170h  for a drive the BIOS does not know. 16-BIT BUS
;                            ONLY - an 8088's `in ax, dx` is two byte reads at
;                            the same address and the drive's high byte is
;                            gone, which is what XT-IDE adapters latch - so
;                            this rung is gated on OSAPI_CPU_INFO >= CPU_286.
;                            An 8088 with a hard disk has a controller with a
;                            ROM in it, and rung 0 is that ROM.
;
; GEOMETRY the driver could not determine is the USER's to type in: the page
; carries an editable C/H/S triple and recomputes the size from it live. That
; is not an exotic path - it is a 286 with an early IDE drive and a CMOS type
; table that predates it.
;
; Prefix hd_. Sub-modules: hddabi.inc (the contract with HDDTOOL.DRV),
; hdcom.inc (code both images assemble), cfg.inc (the settings blob),
; hdtool.inc (loading and calling the tool), mount.inc (the volume table),
; hdxms.inc (the read into XMS) and hdsec.inc (the buffers); fmt.inc and
; tool.inc are HDDTOOL.DRV's. All near procs with near rets, like any package
; (SPEC.md 51.1).
; =============================================================================

%define OS88_DRV_HIGHOK          ; kern_mega may run this image above 1MB
                                ; (KERN-MEGA-PLAN item 82): hd_raw bounces
                                ; its own buffer, and every other transfer's
                                ; buffer is the kernel's or a caller's
%include "os88drv.inc"

    OS88_DRIVER 'Hard Drive', DRVC_DISK, hd_entry, hd_svc_end - hd_services
hd_s_page    equ $$ + 16        ; DSV_CPNAME's 'Hard Drive' IS the header's
                                ; name field (+16), NUL-padded to +31 and so
                                ; terminated by +26 - the page title and the
                                ; driver's name are one string, and the kernel
                                ; reads that field nowhere (driver.inc has no
                                ; DRV_H_ name offset) and writes only +4. The
                                ; second copy was 11 bytes (driver size pass 1)






; --- IDE task file offsets from HDD_BASE ------------------------------------
IDE_DATA     equ 0
IDE_ERR      equ 1
IDE_SCNT     equ 2
IDE_SNUM     equ 3
IDE_CYLL     equ 4
IDE_CYLH     equ 5
IDE_DRVH     equ 6
IDE_STAT     equ 7              ; read: status; write: command
IDE_ST_BSY   equ 0x80
IDE_ST_DRDY  equ 0x40
IDE_ST_DRQ   equ 0x08
IDE_ST_DWF   equ 0x20             ; drive write fault: only a write can set it
IDE_ST_ERR   equ 0x01
IDE_C_READ   equ 0x20
IDE_C_WRITE  equ 0x30
IDE_C_IDENT  equ 0xEC
IDE_C_INITP  equ 0x91

%include "hddabi.inc"
%include "hdcom.inc"
%if DRVV_ATTACH != 0 || DRVV_DETACH != 1
  %error "hd_entry tells ATTACH from DETACH with one compare"
%endif
%include "cfg.inc"
%include "hdtool.inc"
%include "mount.inc"

; =============================================================================
; The entry proc: attach, detach, and the service table they publish
; =============================================================================

; -----------------------------------------------------------------------------
; hd_entry - attach / ready / detach (SPEC.md 51.2)
; in:  AL = DRVV_*; DS = CS = ours, ES = KERNEL_SEG
; out: attach: CF = 0 and SI = the service table, or CF = 1 = no hardware
;      ready, detach: nothing
;
; ATTACH AND READY ARE IN hd_mbr's BYTES (SPEC.md 52.13.6): each is sent once,
; to an image read off the disk a moment before, and both have finished
; before anything reads a partition table into those bytes. This dispatch and
; the refusal stay out here, because DRVV_DETACH comes at any time.
; -----------------------------------------------------------------------------
hd_entry:
    cmp al, DRVV_DETACH
    je hd_detach
    jb .attach                  ; DRVV_ATTACH, the one verb below DETACH
    cmp al, DRVV_READY          ; DRVV_TIER means nothing here: this driver
    jne .refuse                 ; has one tier and its refusal changes
    jmp hd_ready                ; nothing, which is the contract (51.2)
.attach:
    jmp hd_attach
.refuse:
    mov al, DRVE_HW             ; the reason, explicitly: attach's refusal may
    stc                         ; carry a DRVE_* now (SPEC.md 51.2), and this
    ret                         ; path is reached with AL = the verb

; -----------------------------------------------------------------------------
; hd_detach - give everything back (SPEC.md 51.2). Cannot fail.
; in:  nothing
; out: nothing
;
; Volumes first, then the tool's windows - and the windows LAST because a
; destroy repaints, and a repaint of the desktop walks the volume table. The
; kernel frees this image the moment we return.
; -----------------------------------------------------------------------------
hd_detach:
    push bx
    push cx
    call hd_cfg_mark            ; a geometry typed and not yet acted on is
                                ; still worth keeping (SPEC.md 52.6). Staging
                                ; is all there is, and it is what this path
                                ; wanted anyway: the fence is still open (the
                                ; kernel releases the class AFTER this returns)
                                ; and the panel that unticked us is about to
                                ; close and write the file
    mov cx, HD_MAXVOL
    mov bx, hd_vols
.vol:
    call hd_unmount_row         ; a no-op on a row that is not live
    add bx, HDV_SIZE
    loop .vol
    call hd_tool_drop           ; HDT_SHUT and then the free, in that order. A
                                ; window of the TOOL's left on screen is a
                                ; paint through freed memory twice over - the
                                ; kernel releases this image the moment we
                                ; return, and we release the tool's before that
    pop cx
    pop bx
    ret

                                ; hd_geom_ok and hd_dev_mb MOVED to
                                ; hdcom.inc - both are pure functions
                                ; of a device row and the PAGE needs
                                ; them, so they belong in the file
                                ; both images compile (SPEC.md 52.11)

; =============================================================================
; The block transport (SPEC.md 51.8) - what the kernel calls for every sector
; =============================================================================

; -----------------------------------------------------------------------------
; hd_blk - DSV_BLK
; in:  AL = 0 read / 1 write, AH = our volume handle, DI:SI = the
;      VOLUME-RELATIVE LBA (DI the high word, SPEC.md 18.7.5), CX = sectors,
;      DX:BX = the buffer
; out: CF = 0 done; CF = 1 and AL = an int 13h status byte
; clobbers: AX (the output), flags
;
; The whole of what "partitions" means to os8088 is the addition below: the
; kernel hands a volume-relative LBA and this adds the partition's 32-bit
; base. The LBA was 16 bits until SPEC.md 18.7.5, and a kernel that predates
; it leaves DI = the low word - which this must never meet, the two shipping
; together. Everything above it - the FAT, the directory, the write path -
; is the floppy's code, unchanged.
;
; CX, SI and ES are never written here and hd_xfer keeps everything but AX,
; so only the four this routine spends are saved.
; -----------------------------------------------------------------------------
hd_blk:
    cmp al, 2                   ; SPEC.md 51.8: sub-function 2 is GEOM, which
    je hd_geom                  ; wants none of the transfer frame below
    push bx
    push dx
    push di
    push bp
    mov bp, di                  ; the LBA's high word (SPEC.md 18.7.5), before
                                ; DI becomes the volume row below
    mov [hd_bseg], dx
    mov [hd_bofs], bx
    mov [hd_bcnt], cx
    mov [hd_bop], al

    mov al, ah                  ; AH = our handle = the hd_vols row index
    call hd_vol_row             ; BX = the volume row
    jc .bad
    mov di, bx

    mov ax, si                  ; the transfer's END, volume-relative, against
    mov dx, bp                  ; the partition's length: past 32MB the kernel
    add ax, cx                  ; was told 'unknown' and its rule 13 bounds
    adc dx, 0                   ; nothing, so a BPB that overstates its size
    jc .bad                     ; would reach the NEXT partition - this is the
    cmp dx, [di+HDV_LEN+2]      ; one party that knows where it ends
    ja .bad                     ; (SPEC.md 18.7.5)
    jb .inlen
    cmp ax, [di+HDV_LEN]
    ja .bad
.inlen:
    mov ax, si                  ; the 32-bit LBA: base + volume-relative, whose
    mov dx, bp                  ; HIGH word the kernel hands in DI (SPEC.md
    add ax, [di+HDV_BASE]       ; 18.7.5) - banked in BP at the top
    adc dx, [di+HDV_BASE+2]
    mov [hd_lba], ax
    mov [hd_lba+2], dx

    mov al, [di+HDV_DEV]
    call hd_dev_row             ; DI = the device row
    call hd_xfer                ; CF, and AL = 0 or the status
    jmp short .out
.bad:
    mov al, 0x04                ; "sector not found": the honest answer for a
    stc                         ; handle that names no volume, and for a
.out:                           ; sector past the partition's end
    pop bp
    pop di
    pop dx
    pop bx
    ret

%ifdef INSTBENCH
; -----------------------------------------------------------------------------
; hd_bn_hit - one command about to be issued, carrying [hd_run] sectors
; preserves every register and the flags
;
; Called from BOTH rungs, immediately before the command goes out, so it
; counts what the DRIVE was actually asked to do rather than what the kernel
; asked the driver for - which are different numbers by construction: rung 0
; splits at the track and the DMA page, rung 1 at ATA-1's 255 (SPEC.md 52.1).
; -----------------------------------------------------------------------------
hd_bn_hit:
    pushf
    push ax
    inc word [hd_bn_cal]
    mov ax, [hd_run]
    add [hd_bn_sec], ax
    pop ax
    popf
    ret
%endif

; -----------------------------------------------------------------------------
; hd_geom - DSV_GEOM (SPEC.md 51.8, 87.5)
; in:  AH = our volume handle
; out: CF = 0 and DL = the int 13h drive, CX:BX = the partition's first LBA,
;      SI = sectors per track, DI = heads; CF = 1 no such volume, or a device
;      on rung 1 (the task file), which the ROM cannot read for the caller,
;      or a volume that runs past cylinder 1,023, which int 13h's ten bits
;      cannot name (SPEC.md 52.1.7)
; clobbers: the outputs, flags
; -----------------------------------------------------------------------------
hd_geom:
    push ax
    mov al, ah
    call hd_vol_row             ; BX = the volume row
    jc .no
    mov si, bx
    mov al, [si+HDV_DEV]
    call hd_dev_row             ; DI = its device
    mov dl, [di+HDD_BIOS]       ; the int 13h drive: a BIOS row's, or an IDE
    cmp dl, 1                   ; row's the ROM ALSO reads - rung 1 took it
    jc .no                      ; from the BIOS (52.1.1), and the ROM is the
                                ; caller's reader. None: CF = 1 off 0 - 1
    push dx                     ; DL, and DH is not ours to change
    mov ax, [di+HDD_HEADS]      ; 1,024 cylinders of this row, in sectors:
    mul word [di+HDD_SPT]       ; the stubs that read by this answer have
    mov bx, 1024                ; ten bits of cylinder and no check, so the
    mul bx                      ; WHOLE volume must end under it
    sub ax, [si+HDV_BASE]
    sbb dx, [si+HDV_BASE+2]
    jc .far
    sub ax, [si+HDV_LEN]
    sbb dx, [si+HDV_LEN+2]      ; CF = 1: it runs past
.far:
    pop dx
    jc .no
    mov bx, [si+HDV_BASE]
    mov cx, [si+HDV_BASE+2]
    mov si, [di+HDD_SPT]
    mov di, [di+HDD_HEADS]      ; (no `mov` writes a flag: CF = 0 stands)
.no:
    pop ax
    ret

; -----------------------------------------------------------------------------
; hd_vol_row - a volume handle's row
; in:  AL = handle (0..HD_MAXVOL-1)
; out: CF = 0 and BX = the row (live); CF = 1 otherwise
; clobbers: BX (the output), flags
; -----------------------------------------------------------------------------
hd_vol_row:
    push ax
    cmp al, HD_MAXVOL
    jae .bad
    mov ah, HDV_SIZE
    mul ah
    add ax, hd_vols
    mov bx, ax
    cmp byte [bx+HDV_USED], 0
    je .bad
    pop ax
    clc
    ret
.bad:
    xor bx, bx
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; hd_xfer_rst - rung 0's retry: an int 13h failed, so reset the controller and
;               spend an attempt (hd_xfer's and hd_xfer_ext's, one copy)
; in:  AH = the failed call's status, BP = attempts left, DI = the device row
; out: ZF = 1 when that was the last attempt; AX kept
; clobbers: DL, flags
; -----------------------------------------------------------------------------
hd_xfer_rst:
    push ax                     ; AH = the status, across the reset
    mov ah, 0x00
    mov dl, [di+HDD_BIOS]
%ifdef INSTBENCH
    inc word [hd_bn_rst]
%endif
    int 0x13
    pop ax
    dec bp
    ret

; -----------------------------------------------------------------------------
; hd_xfer - one transfer to a DEVICE, on whichever rung it is reached by
; in:  DI = the device row, [hd_lba], [hd_bcnt], [hd_bseg]:[hd_bofs], [hd_bop]
; out: CF = 0 and AL = 0 done; CF = 1 and AL = an int 13h status byte
; clobbers: AX (the output), flags
;
; hd_blk and hd_raw both come through here, and the two rungs share this
; frame and its one epilogue - which is also what makes them agree about BP:
; it is NOT in the clobber list, and a caller holding a pointer in BP across a
; mount must get it back rather than a device row.
;
; RUNG 0, int 13h. A track boundary never matters and a transfer that starts
; 512-aligned can never straddle a 64KB DMA page (hd_bios_run is the cap);
; three attempts with an AH=00h reset between them.
; -----------------------------------------------------------------------------
hd_xfer:
    push bx
    push cx
    push dx
    push si
    push bp
    push es
    push di
    mov si, [hd_bcnt]
    cmp byte [di+HDD_KIND], HDK_IDE
    je hd_xfer_ide
.run:
    or si, si
    jz hd_xfer_ok
    call hd_chs
    jc hd_xfer_ext              ; past cylinder 1,023: the packet calls'
    call hd_bios_run            ; AX = sectors this one int 13h may carry
    jc hd_xfer_fail9            ; ...or none of them can: an unaligned buffer
    mov [hd_run], ax            ; whose next sector would straddle a DMA page,
                                ; or one above 1MB - 09h, the ROM's own word
                                ; for it, and what kern_mega bounces on
                                ; (BLKCAP_SEL, SPEC.md 51.8.1): it is asked
                                ; before the first int 13h, so nothing moved
    mov bp, 3
.attempt:
    mov es, [hd_bseg]           ; reloaded per attempt: the buffer walks a
    mov bx, [hd_bofs]           ; segment RUN, and a retry must re-aim
    mov ah, 0x02
    cmp byte [hd_bop], 0
    je .go
    mov ah, 0x03
.go:
    mov al, [hd_run]
    call hd_chs_regs
%ifdef INSTBENCH
    call hd_bn_hit              ; SPEC.md 52.10.9: the DEVICE side of an
%endif                          ; install, which nothing else counts
    int 0x13
    jnc .next
    call hd_xfer_rst            ; reset the controller and try again
    jnz .attempt
    mov al, ah
    jmp short hd_xfer_fail
.next:                          ; ...and hd_xfer_ext's, whose run ends here too
    mov cx, [hd_run]            ; hd_buf_step is per sector, and the LBA it
.step:                          ; walks is what hd_chs reads next time round
    call hd_buf_step
    dec si
    loop .step
    jmp short .run

hd_xfer_ok:
    xor al, al                  ; and CF = 0
    jmp short hd_xfer_out
hd_xfer_fail9:
    mov al, 0x09                ; "DMA boundary": no int 13h reaches the buffer
    jmp short hd_xfer_fail
hd_xfer_fail4:
    mov al, 0x04                ; "sector not found": a CHS the geometry cannot
hd_xfer_fail:                   ; name, or a buffer no transfer can reach
    stc
hd_xfer_out:
    pop di
    pop es
    pop bp
    pop si
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; hd_xfer_ext - rung 0's run for a sector CHS cannot name: AH=42h/43h with a
;               disk address packet (SPEC.md 52.1.6), reached by hd_xfer's
;               jump and leaving by its labels
;
; Only on a row whose ROM said it has them (HDF_EBIOS, asked at attach and
; never under kern_mega, whose reflection carries ES:BX and not DS:SI). THE
; PACKET IS ON THE STACK, so the ROM reads it through DS = SS: our own segment
; is the HMA's on a kern_big that put us there, and the stack is conventional
; memory on every kernel that asks. The run is bounded the way a CHS one is -
; a track's worth and the DMA page, hd_bios_run's - because a ROM that moves
; sectors by DMA still has the 8237's page; a track's worth is 63 sectors at
; most, which is a fine run for a disk past 8GB.
; -----------------------------------------------------------------------------
hd_xfer_ext:
    test byte [di+HDD_FLAGS], HDF_EBIOS
    jz hd_xfer_fail4
    call OSAPI_CPU_INFO         ; NEVER IN PROTECTED MODE (SPEC.md 52.1.6),
    test ah, CPU_F_PM           ; and it is asked HERE: a boot driver attaches
    jnz hd_xfer_fail4           ; before mega_enter, so attach cannot know
    xor ax, ax                  ; a whole track's worth for hd_bios_run: the
    mov [hd_head], ax           ; packet has no track, only the page
    inc ax
    mov [hd_sec], ax
    call hd_bios_run
    jc hd_xfer_fail9
    mov [hd_run], ax
    mov bp, 3
.attempt:
    push si
    xor ax, ax
    push ax                     ; +12 the LBA's top 32 bits: none
    push ax
    push word [hd_lba+2]        ; +8  the LBA
    push word [hd_lba]
    push word [hd_bseg]         ; +4  the buffer, segment:offset
    push word [hd_bofs]
    push word [hd_run]          ; +2  sectors
    mov al, 0x10
    push ax                     ; +0  the packet's size, 16
    mov si, sp
    mov ax, 0x4200              ; AL = 0: no verify, which 43h reads too
    add ah, [hd_bop]            ; 42h read, 43h write: hd_bop is 0 or 1
    mov dl, [di+HDD_BIOS]
%ifdef INSTBENCH
    call hd_bn_hit
%endif
    push ds
    push ss
    pop ds                      ; DS:SI = the packet
    int 0x13
    pop ds
    sbb cx, cx                  ; CX = -1 on the int 13h's CF, banked before
    add sp, 16                  ; the ADD that takes the packet off moves it
    pop si
    jcxz hd_xfer.next           ; the run is done: hd_xfer's own walk of it
    call hd_xfer_rst            ; reset and try again, CHS's own retry
    jnz .attempt
    mov al, ah
    jmp short hd_xfer_fail


; -----------------------------------------------------------------------------
; hd_xfer_ide - rung 1's half of hd_xfer, reached by its jump and leaving by
;               its epilogue
;
; ONE COMMAND PER RUN, and one DRQ handshake per sector inside it. ATA-1's
; sector-count register is what makes that legal: the drive walks
; sector/head/cylinder itself, so a run may cross tracks and cylinders freely
; and the only cap is the register's 255 (0 would mean 256, which nothing
; here asks for).
;
; It used to be one command per sector, on the reasoning that dsk_xfer looped
; int 13h anyway so a run bought nothing. That stopped being true when a
; driver-backed volume started handing the whole count to DSV_BLK in one call
; (SPEC.md 18.7): a command is a task-file write, a BSY poll and a DRQ poll,
; and paying that per 512 bytes is most of what a copy costs on a real drive.
; Measured on the reference copy (docs/plans/completed/HDD-PLAN.md part 13): 1,918 commands
; became 141.
;
; No DMA page bound here, unlike the BIOS rung: PIO moves every byte through
; the CPU, and hd_buf_step carries the offset into the segment.
;
; A READ is `rep insw`, its two opcode bytes emitted by hand because this
; tree is cpu 8086 and the instruction is a 186's - legal here because the
; rung is reached on CPU_286 and up only (SPEC.md 52.1.2: the day came when
; rung 1 started carrying a 384 KB/s video stream, and the loop's CPU was
; the stream's disk). A WRITE is still `out dx, ax` a word: `rep outsw`
; wants DS:SI, and SI is the sector count.
; -----------------------------------------------------------------------------
hd_xfer_ide:
    mov bp, di                  ; BP = the device row: DI is the PIO loop's
    mov bx, [di+HDD_BASE]
.run:
    or si, si
    jz hd_xfer_ok
    mov di, bp                  ; DI = the row again, for hd_chs
    call hd_chs                 ; the CHS of the run's FIRST sector
    jc .lba                     ; past the drive's own geometry
    mov ch, [hd_head]
    cmp ch, 15                  ; the task file has FOUR bits of head, and
    jbe .sel                    ; hd_chs is shared with the BIOS rung, which
                                ; legitimately carries 255 of them in DH. An
                                ; IDE geometry that cannot be expressed is a
                                ; refusal here, not a silent truncation into
                                ; the drive-select bit (SPEC.md 52.1)
.lba:                           ; LBA MODE, for a sector CHS cannot name and
    test byte [di+HDD_FLAGS], HDF_LBA   ; only on a drive that said it takes
    jnz .lbaok                  ; it (SPEC.md 52.1.5): to a drive that does
.refuse:                        ; not, bit 6 is a different address. (Here
    jmp hd_xfer_fail4           ; and not at .fail: both jumps stay short)
.lbaok:
    mov ch, [hd_lba+3]
    cmp ch, 0x0F                ; 28 bits: the top four in the head nibble
    ja .refuse
    or ch, 0x40                 ; ...and bit 6, which says LBA
    mov al, [hd_lba]            ; bits 0..7 where the sector goes, 8..23
    mov [hd_sec], al            ; where the cylinder does: the registers
    mov ax, [hd_lba+1]          ; below are written the same either way
    mov [hd_cyl], ax
.sel:
    mov cl, [di+HDD_UNIT]
    call hd_ide_select
    jc .fail
    mov ax, si                  ; the whole remainder in one command, up to
    test ah, ah                 ; what the count register holds: 256 and up
    jz .n                       ; has a high byte, and only then is it cut
    mov ax, 255
.n:
    mov [hd_run], ax
    lea dx, [bx+IDE_SCNT]
    out dx, al                  ; AL = the run: 1..255
    inc dx                      ; IDE_SNUM
    mov al, [hd_sec]
    out dx, al
    inc dx                      ; IDE_CYLL
    mov al, [hd_cyl]
    out dx, al
    inc dx                      ; IDE_CYLH
    mov al, [hd_cyl+1]
    out dx, al
    lea dx, [bx+IDE_STAT]
    mov al, IDE_C_READ
    cmp byte [hd_bop], 0
    je .cmd
    mov al, IDE_C_WRITE
.cmd:
    out dx, al
%ifdef INSTBENCH
    call hd_bn_hit              ; a command, not a sector: this rung hands the
%endif                          ; whole run to the drive (SPEC.md 52.10.9)
.sector:                        ; one DRQ handshake per sector, inside the
    call hd_ide_drq             ; one command above
    jc .fail
    mov dx, bx                  ; IDE_DATA
    mov cx, 256
    mov es, [hd_bseg]
    mov di, [hd_bofs]
    cld
    cmp byte [hd_bop], 0
    jne .write
.read:
    cmp byte [hd_xa_on], 0      ; ARMED (52.1.4): this sector straight to
    je .rins                    ; XMS, if it is the armed buffer's
    call hd_xa_read
    jnc .advance
.rins:                          ; REP INSW, the 286's own (52.1.2): this
    db 0xF3, 0x6D               ; rung runs on CPU_286 and up ALONE, so its
    jmp short .advance          ; two opcode bytes are always legal here.
                                ; ~4 clocks a word against `in ax, dx` /
                                ; `stosw` / `loop`'s ~16 - at a 384 KB/s
                                ; stream, ~15% of a 16 MHz 286 the decode
                                ; gets back. Interruptible, as every REP
                                ; string op is: the drive holds DRQ, the
                                ; speaker's IRQ0 is taken between words
.write:
    mov ax, [es:di]
    out dx, ax
    inc di
    inc di
    loop .write
.advance:
    call hd_buf_step
    dec si
    dec word [hd_run]
    jnz .sector
                                ; The command is finished. hd_ide_drq tests ERR
                                ; at the TOP of each sector, which catches a
                                ; READ (a failed read never asserts DRQ) and
                                ; catches NOTHING on a WRITE: the last sector's
                                ; data is already shifted out and its completion
                                ; status has never been looked at. A write is
                                ; a whole run - a data run or a FAT range, one
                                ; command - so without this a fault on its last
                                ; sector is reported to the kernel as
                                ; success - and the commit order in SPEC.md
                                ; 18.4.1 is only safe while a failed data write
                                ; comes back as a failure.
    call hd_ide_wait
    jc .fail
    test al, IDE_ST_ERR | IDE_ST_DWF
    jz .run
    mov al, 0x0A                ; "bad sector detected" - the drive said so,
    jmp hd_xfer_fail            ; rather than our own generic 04h
.fail:
    jmp hd_xfer_fail4

; -----------------------------------------------------------------------------
; hd_bios_run - how many sectors one int 13h may carry from here (internal)
; in:  DI = the device row, SI = sectors still wanted, [hd_sec], [hd_bseg],
;      [hd_bofs]
; out: CF = 0 and AX = 1..127; CF = 1 = this buffer cannot be transferred at all
; clobbers: AX (the output), flags
;
; Rung 0 batches too, but it has two bounds the task file does not, and both
; are the BIOS's rather than the drive's:
;
;   - a CHS int 13h MUST NOT CROSS A TRACK. The drive would walk into the
;     next head itself; the BIOS call does not, and the classic answer is
;     status 04h or a silent short read. So the run stops at spt.
;   - the 8237 never carries into the page port, so a DMA transfer must end
;     inside the 64KB page it starts in - dskw_runmax's rule, applied here
;     because the kernel bounds only the runs IT issues and this rung splits
;     them again.
;
; One sector always fits both PROVIDED the buffer is 512-aligned, which is what
; guard 6 is for and what the `align 512` on hd_mbr/hd_sec0 buys. hd_raw stores
; ES:BX verbatim and hd_buf_step carries only at 16-bit overflow, so nothing
; here folds an offset into its segment the way dskw_norm does - the caller's
; alignment IS the guarantee. An unaligned buffer can leave zero sectors before
; the page boundary, and that is a refusal (CF=1), not a forced run of one.
;
; THE ANSWER IS THE LAST COMPARE, `cmp ax, 1`, which borrows for zero and for
; nothing else. It used to be a `clc` on the success path, and that `clc` was
; NOT OPTIONAL: its absence once made every transfer on this rung fail, because
; `cmp ax, 127` borrows for every run below 127 and neither `mov` nor `pop`
; touches the flags (SPEC.md 52.10.7.1). A flag left over from an earlier
; compare is not an answer - which is why the one that answers comes last.
; -----------------------------------------------------------------------------
hd_bios_run:
    push cx
    push dx
%ifndef NO_HDCYL
%ifdef HD_CYLPROBE
    test byte [di+HDD_FLAGS], HDF_CYLOK ; HDCYLPROBE=1: only when hd_cylprobe
    jz .trk                     ; saw the ROM carry one call across a head
%endif
    test byte [di+HDD_FLAGS], 2 ; ...never on a geometry that is not the
    jnz .trk                    ; ROM's (typed, or a saved record): the ROM
                                ; walks heads in ITS geometry, so a run counted
                                ; in ours reads the wrong sectors with CF = 0.
                                ; The track was self-consistent and stays
    cmp byte [hd_bop], 0        ; A READ runs to the CYLINDER's end (SPEC.md
    jne .trk                    ; 18.91.5) - (heads - head) x spt, less the
    mov ax, [di+HDD_HEADS]      ; sectors behind [hd_sec], which is 1-based.
    sub ax, [hd_head]           ; DX is pushed. Writes keep the track
    mul word [di+HDD_SPT]
    sub ax, [hd_sec]
    inc ax
    jmp short .cyl
.trk:
%endif
    mov ax, [di+HDD_SPT]        ; sectors left in this track, [hd_sec] being
    sub ax, [hd_sec]            ; 1-based
    inc ax
%ifndef NO_HDCYL
.cyl:
%endif
    cmp ax, si
    jbe .page
    mov ax, si
.page:
    push ax
    push bx
    mov dx, [hd_bseg]
    mov bl, SEG_LIN             ; the buffer's LINEAR base: DX x 16 on every
    call OSAPI_SEG              ; real-mode kernel, a selector's base on
    pop bx                      ; kern_mega (KERN-MEGA-MEMORY-PLAN MC7)
    cmp dx, 0x000F              ; A BUFFER IN THE HMA IS NO int 13h TARGET
    jae .hma                    ; (SPEC.md 2.10.8): a diskette or XT-class
                                ; ROM keeps four page bits and its DMA lands
                                ; under 1MB. hd_raw bounces our own
    add ax, [hd_bofs]
    neg ax
    xchg ax, dx                 ; DX = the offset within the 64KB DMA page
    pop ax                      ; (neither moves a flag)
    jz .cap                     ; a zero offset means the whole page: no cap
    mov cl, 9
    shr dx, cl                  ; ...as sectors
    cmp ax, dx
    jbe .cap
    mov ax, dx
.cap:
    cmp ax, 127
    jbe .done
    mov ax, 127
    jmp short .done
.hma:
    pop ax
.none:
    xor ax, ax                  ; ...a bound of zero: refused, below
.done:
    cmp ax, 1                   ; CF = 1 for a bound of ZERO, which cannot
    pop dx                      ; happen for a 512-aligned buffer - every int
    pop cx                      ; 13h target in this driver is one - and CAN
    ret                         ; for one that is not, where forcing a run of
                                ; 1 would issue exactly the straddling transfer
                                ; the cap exists to prevent

; -----------------------------------------------------------------------------
; hd_chs_regs - [hd_cyl]/[hd_head]/[hd_sec] into int 13h's register shape
; in:  DI = the device row; AH/AL already hold the function and count
; out: CX, DH, DL loaded
; clobbers: CX, DX, flags
;
; CH = cylinder bits 0..7, CL bits 6..7 = cylinder bits 8..9, CL bits 0..5 =
; the 1-based sector. hd_chs has refused any cylinder past 1,023, so the
; high byte is 0..3 and two ROTATES put it in bits 6..7 with zeros below -
; where six shifts and a mask used to, an 8086 having no shift by an
; immediate count.
; -----------------------------------------------------------------------------
hd_chs_regs:
    mov cx, [hd_cyl]
    xchg cl, ch                 ; CH = cylinder low 8, CL = bits 8..9
    ror cl, 1
    ror cl, 1                   ; ...into bits 6..7
    or cl, [hd_sec]
    mov dh, [hd_head]
    mov dl, [di+HDD_BIOS]       ; (a BIOS row's drive: hd_twins may have the
    ret                         ; IDE unit it is paired with in HDD_UNIT)

; -----------------------------------------------------------------------------
; hd_buf_step - advance the buffer and the LBA by one sector (internal)
; in:  [hd_bofs]/[hd_bseg]/[hd_lba]
; out: nothing (all registers preserved)
;
; The offset carries into the SEGMENT rather than wrapping, which is the same
; arithmetic dskw_norm does inside the kernel (SPEC.md 18.4.1): 512 bytes is
; 32 paragraphs, so a wrapped offset means a whole 64KB has been crossed.
; -----------------------------------------------------------------------------
hd_buf_step:
    add word [hd_bofs], 512
    jnc .noseg
    add word [hd_bseg], 0x1000
.noseg:
    add word [hd_lba], 1
    adc word [hd_lba+2], 0
    ret

; =============================================================================
; The IDE task file (SPEC.md 52.1) - CHS only, polled PIO, no interrupt
; =============================================================================

; -----------------------------------------------------------------------------
; hd_ide_wait - poll for BSY clear, bounded (module internal)
; in:  BX = the base port
; out: CF = 0 and AL = the status; CF = 1 = it never came ready
; clobbers: AX (the output), flags
;
; BOUNDED, always. The one way to hang a machine here is to wait forever for
; a bit that never changes on a machine where every read is 0FFh - the exact
; bug Linux shipped until v5.11 - so this counts out instead, and a floating
; bus is answered AT ONCE: 0FFh is never a drive's status (ERR with BSY), so
; it comes back CF=0 with AL=0FFh for hd_at_ident to refuse, and the long
; bound below never holds up a probe of a channel with nothing on it.
;
; THE BOUND IS SECONDS, NOT A FIFTH OF ONE (SPEC.md 52.1.3): HD_WAITN x 65,536
; status reads. An ISA status read is ~1 us on any CPU - the bus sets it, not
; the clock - so a count is a time on every machine this rung runs on: ~8-12 s.
; A drive spinning up from standby may take seconds (ATA allows 30) and the
; old 65,536 reads, ~0.2 s, failed its first read where the BIOS waited.
; -----------------------------------------------------------------------------
HD_WAITN    equ 128
hd_ide_wait:
    push cx
    push dx
    lea dx, [bx+IDE_STAT]
    xor cx, cx
    mov ah, HD_WAITN            ; AH is this routine's to clobber (AX's output
.poll:                          ; is AL)
    in al, dx
    cmp al, 0xFF                ; a floating bus: nobody there, say so now
    je .ready                   ; (CF = 0 off the equal compare)
    test al, IDE_ST_BSY
    jz .ready                   ; (CF = 0: `test` clears it)
    loop .poll
    dec ah
    jnz .poll
.fail:                          ; ONE TAIL FOR BOTH POLLS: every way in arrives
    cmc                         ; with CF = 0 off a `test` or a compare that
.ready:                         ; did not borrow - so a failure is `cmc`, and
    pop dx                      ; the way out of a ready poll is two pops and
    pop cx                      ; a `ret`, one instruction shorter than the
    ret                         ; `clc` it had

; -----------------------------------------------------------------------------
; hd_ide_drq - wait for BSY clear AND DRQ set (module internal)
; in:  BX = the base port
; out: CF = 0 ready for a sector's worth of data; CF = 1 = timeout or error
; clobbers: AX, flags
; hd_ide_wait's bound, HD_WAITN x 65,536 reads (SPEC.md 52.1.3): the first
; sector of a command is a seek and a turn, and of a spun-down drive a spin-up
; -----------------------------------------------------------------------------
hd_ide_drq:
    push cx
    push dx
    lea dx, [bx+IDE_STAT]
    xor cx, cx
    mov ah, HD_WAITN
.poll:
    in al, dx
    test al, IDE_ST_BSY
    jnz .again
    test al, IDE_ST_ERR
    jnz hd_ide_wait.fail        ; (CF = 0 off the `test`: the tail's `cmc`)
    test al, IDE_ST_DRQ
    jnz hd_ide_wait.ready       ; ...and CF = 0 off this one
.again:
    loop .poll
    dec ah
    jnz .poll                   ; CF = 0 still: `loop` and `dec` leave it
    jmp short hd_ide_wait.fail

; -----------------------------------------------------------------------------
; hd_ide_select - point the task file at one drive (module internal)
; in:  BX = base, CL = drive 0/1, CH = head (0..15)
; out: CF = 0 selected and ready
; clobbers: AX, flags
; -----------------------------------------------------------------------------
hd_ide_select:
    push dx
    lea dx, [bx+IDE_DRVH]
    mov al, 0xA0                ; the two bits ATA-1 pins high...
    test cl, 1
    jz .d0
    mov al, 0xB0                ; ...and the drive in bit 4
.d0:
    mov ah, ch
    and ah, 0x4F                ; ...and the head in bits 0..3, or LBA mode's
    or al, ah                   ; bit 6 and its top four bits (SPEC.md 52.1.5).
    out dx, al                  ; MASKED: head 16 would set bit 4 and address
                                ; the OTHER drive on the channel. hd_chs and
                                ; hd_xfer_ide refuse such a head before we get
                                ; here - this is the last line, not the only one
    pop dx
    jmp short hd_ide_wait

; -----------------------------------------------------------------------------
; hd_ide_setparams - INITIALIZE DEVICE PARAMETERS (module internal)
; in:  DI = the device row
; out: nothing
; clobbers: AX, flags
;
; NOT OPTIONAL. The geometry a drive is addressed with has to be the geometry
; it was told about, or every read lands somewhere else.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; hd_geom_push - re-teach an IDE drive a geometry that changed after the probe
; in:  DI = the device row
; clobbers: flags
;
; INITIALIZE DEVICE PARAMETERS is issued once, from hd_at_channel, with the
; geometry IDENTIFY reported. Anything that overwrites HDD_HEADS/HDD_SPT
; afterwards - the Control Panel's fields, or a geometry restored out of
; SYSTEM.CFG before the first paint - leaves the drive translating with one
; geometry while hd_chs translates with another, and every later transfer then
; addresses a physical sector nobody asked for. So a write of the geometry is
; a write to the DRIVE too, and a drive that refuses the parameters loses its
; usable bit rather than being addressed with a translation it rejected.
;
; A cylinder-only edit is harmless - 91h carries heads-1 and SPT and nothing
; else - but re-issuing on one costs a command and keeps the rule simple.
; -----------------------------------------------------------------------------
hd_geom_push:
    cmp byte [di+HDD_KIND], HDK_IDE
    jne .out                    ; the BIOS rung translates for us
    test byte [di+HDD_FLAGS], 1
    jz .out                     ; the geometry was refused already
    push ax
    call hd_ide_setparams
    jc .bad
    test al, IDE_ST_ERR
    jnz .bad
    pop ax
.out:
    ret
.bad:
    and byte [di+HDD_FLAGS], 0xFE   ; unusable: better no disk than the wrong
    pop ax                          ; sectors on a real one
    ret

hd_ide_setparams:
    push bx
    push cx
    push dx
    mov bx, [di+HDD_BASE]
    mov cl, [di+HDD_UNIT]
    mov ch, [di+HDD_HEADS]
    dec ch                      ; the head field is a MAXIMUM
    and ch, 0x0F
    call hd_ide_select
    jc .out
    lea dx, [bx+IDE_SCNT]
    mov al, [di+HDD_SPT]
    out dx, al
    lea dx, [bx+IDE_STAT]
    mov al, IDE_C_INITP
    out dx, al
    call hd_ide_wait
.out:
    pop dx
    pop cx
    pop bx
    ret


; =============================================================================
; Data. A driver has no bss - its zeroed data ships inside the image
; (SPEC.md 51.1), which is what lets the kernel make exactly one claim, at
; the size the directory entry already reported, before a byte is read.
; =============================================================================
                                ; hd_field, hd_rowdev, hd_fldi, hd_fldx,
                                ; hd_clx and hd_cly all MOVED to cppage.inc
                                ; with the page that is the only thing that
                                ; ever reads them (SPEC.md 52.13)

hd_vols:     times HD_MAXVOL * HDV_SIZE db 0

hd_pgeom:    times HD_MAXDEV * 4 db 0   ; what the PROBE said, per device:
                                ; dw cylinders, db heads, db sectors - all 0
                                ; when it could not say. hd_twins' snapshot,
                                ; HSV_DETECT's answer (SPEC.md 52.13.5.2)

hd_bseg:     dw 0               ; ...and its buffer, count and direction
hd_bofs:     dw 0
hd_bcnt:     dw 0
hd_bop       equ hd_rawop       ; the direction: hdcom.inc's own byte, which
                                ; hd_raw's callers set and hd_blk sets for
                                ; itself - so hd_raw has nothing to copy
hd_run:      dw 0               ; sectors in the transfer being issued

%ifdef INSTBENCH
; SPEC.md 52.10.9 - the DEVICE side of a transfer, which nothing else counts.
; The kernel's own instrument (SPEC.md 18.94) stops at dsk_xfer's run loop and
; a DVK_DRV volume leaves before it, so on an install to a hard disk every
; kernel counter reports the FLOPPY. These are free-running and the installer
; banks and subtracts them per phase, the way tests/sysbench does.
hd_bn_sec:   dw 0               ; sectors the drive was asked to move
hd_bn_cal:   dw 0               ; ...in how many commands
hd_bn_rst:   dw 0               ; ...and controller resets, which are retries
%endif

                                ; hd_idbuf is in hd_mbr's 512 bytes, with the
                                ; probe that fills it (SPEC.md 52.13.6)

hd_xslot:    db 0               ; the extended partition's primary slot, 0FFh
                                ; = none (SPEC.md 52.4.1). Its base, length
                                ; and the record being read are the walk's
                                ; own, on the stack (hd_mount_chain)
hd_wantmnt:  db 0               ; bit n = mount device n at DRVV_READY: it
                                ; was mounted last session, or the probe
                                ; just found it (SPEC.md 52.6.1)
hd_cfgbuf    equ hd_mbr         ; the blob, staged for OSAPI_DRV_CFG: its
                                ; first HDC_FBUF bytes, which are hd_attach's
                                ; by the time DRVV_READY reads the blob in
                                ; there and partition boot code - which the
                                ; resident never reads - ever after. Its
                                ; lifetime is one hd_cfg_mark or one
                                ; hd_ready, and no partition table is read
                                ; during either (SPEC.md 52.13.6)
                                ; hd_cap MOVED to cppage.inc, beside the strings
                                ; it is composed from: a built caption belongs
                                ; to the image that letters it, exactly as a
                                ; constant one does (hddabi.inc's HDM_*)

; =============================================================================
; The service table (SPEC.md 51.2). OUT HERE, in the padding before hd_mbr's
; window, and NOT with the attach-only code it was beside until kernel size
; pass 19: the kernel READS IT IN PLACE now, for as long as we are published
; (histsys-7, drivers/os88drv.inc's DSV_FLOOR), where it used to copy it once
; - and hd_mbr's 512 bytes become the partition table at the first
; hd_part_load, which would have handed it a sector of somebody's MBR.
; =============================================================================
hd_services:
    dw BLKCAP_SEL               ; DSV_CAPS    - DSV_BLK takes a selector as it
                                ; is (SPEC.md 51.8.1): rung 1 is `rep insw`
                                ; through ES, and rung 0 answers 09h for a
                                ; buffer its ROM cannot reach (hd_bios_run)
    dw 0                        ; DSV_FM
    dw 0                        ; DSV_STREAM
    dw 0                        ; DSV_TICK
    dw 0                        ; DSV_RELINST
    dw 0                        ; DSV_NAME
    dw 0                        ; DSV_TONE
    dw 0                        ; DSV_TIERS
    dw hd_blk                   ; DSV_BLK
    dw hd_s_page                ; DSV_CPNAME  - and so the page exists. The
                                ; STRING stays resident: the panel reads it
                                ; out of our segment whenever it lists pages
    dw hd_cp_paint              ; DSV_CPPAINT - a THUNK now (SPEC.md 52.13):
    dw hd_cp_click              ; DSV_CPCLICK   the page is in HDDTOOL.DRV
    dw hd_tool_reap             ; DSV_CPCLOSE - the panel has gone, so the disk
                                ; tool's 11KB goes with it (SPEC.md 52.11.7)
    dw 0                        ; DSV_FS      - a file redirector's, not ours
    dw hd_cp_key                ; DSV_CPKEY   - the arrows move the drive
                                ; highlight and the C/H/S field; the geometry
                                ; itself is still set with - and + (52.4)
    dw hd_cp_up                 ; DSV_CPUP    - the page acts on the RELEASE
    dw hd_cp_drag               ; DSV_CPDRAG  - ...and follows the pointer
                                ;               between the edges (13.8.4)
    dw hd_pkg                   ; DSV_PKGCALL - THE DOOR, and it reaches three
                                ; verbs, none naming a sector: HDV_ARM and
                                ; HDV_DISARM (52.1.4) and HDV_TOOL (117.4),
                                ; whose HDI_GO can erase a partition through
                                ; the install engine. No package reaches
                                ; DSV_BLK through it
hd_svc_end:                     ; ...AND STOPS HERE, its length in the header
                                ; (OS88_DRIVER's fourth argument, +15), which
                                ; OS88_DRV_END holds to DSV_FLOOR


; =============================================================================
; hd_at_dup and hd_twins are ATTACH-ONLY too (the last
; READY-only), and they are out here for one reason: the run below that IS
; hd_mbr is longer than 512 bytes without them, and its excess would sit past
; the window as image anyway - while out here they fill padding the window's
; `align 512` would otherwise spend on zeros. The rule for the run below still
; binds them: nothing but hd_attach's and hd_ready's own trees calls them.
; Which routines sit here is a packing question and nothing else - the image
; is 4,096 bytes whenever the resident above stays under 3,584 and the run
; under 512, and the assertion at hd_mbr_end says when it stops being.
; =============================================================================

; -----------------------------------------------------------------------------
; hd_at_dup - is the drive IDENTIFY just answered for one rung 0 already has?
; in:  hd_idbuf holds IDENTIFY's answer; the rung 0 rows are in hd_devs
; out: CF = 0 yes - the BIOS reported it and this unit gets no row of its own,
;      and that BIOS row is now SPENT: ZF = 1 and DI = the row to pair it
;      with, or ZF = 0 and no pairing (AMBIGUOUS, or more heads than a task
;      file has); CF = 1 no, and AL = how many BIOS rows no unit has spent
;      have its sectors per track (0 = HDF_XCYL, SPEC.md 52.1.5)
; clobbers: AX, CX, DX, DI, flags (BX, the base port, is kept)
;
; The key is the GEOMETRY, because it is the only thing the two rungs both
; answer for: a BIOS row's unit is 80h/81h and an IDE row's is 0/1 on a base
; port the BIOS never mentions, so SPEC.md 52.6's kind+unit+base cannot pair
; them. Heads and sectors/track must be EQUAL - int 13h reports the drive's own
; pair for a drive it is not translating, and a drive it IS translating has a
; geometry that is not this one's at all - while the cylinder count only has to
; be no LARGER, because reserving the last cylinder or two for diagnostics is
; what a BIOS drive-type table does and SeaBIOS does it too (a 65-cylinder
; drive is 64 cylinders through AH=08h).
;
; **Each BIOS row is spent once**, in [hd_dupd]: two identical drives with only
; the first in the BIOS is the case a plain scan gets wrong, and it gets it
; wrong in the direction that LOSES a disk. What no key can tell apart is an
; MFM drive and an unknown IDE drive of exactly the same geometry - the second
; is then skipped rather than listed.
;
; Without any of this the machine whose BIOS knows its disk gets TWO rows for
; it, and SPEC.md 52.6.1's automount then mounts every partition on it twice -
; once through each transport, as C: and again as D:, on a desktop with two
; icons per volume and two FAT caches over the same sectors.
;
; **A PAIRING IS TAKEN ONLY WHEN IT IS THE ONLY ONE** (SPEC.md 52.1.1): the
; key is not identity, and hd_twins' proof is LBA 0, which two drives
; partitioned alike share byte for byte. So a unit that more than one BIOS
; row matches - spent or not - pairs with none, and every OTHER matching row
; is unpaired on the way past, which also undoes an earlier unit's pairing
; when a second unit turns out to match the same row. Both units then stay
; on rung 0, as before rung 1 could take a drive: a crossed pair would hand
; the kernel's C: to the other physical disk.
; -----------------------------------------------------------------------------
hd_at_dup:
    push si
    xor si, si                  ; SI = the first unspent match, 0 = none
    xor cx, cx                  ; CH = how many OTHER rows match, CL = how
                                ; many UNSPENT rows share its sectors/track
    mov dx, 0x0100              ; DL = the row index, DH = its bit in [hd_dupd]
.scan:
    cmp dl, [hd_ndev]
    jae .end
    mov al, dl
    call hd_dev_row
    cmp byte [di+HDD_KIND], HDK_BIOS
    jne .next
    mov ax, [hd_idbuf + 6*2]    ; word 6: sectors per track - FIRST, because
    cmp ax, [di+HDD_SPT]        ; it is the past-1,024 question's key as well
    jne .next                   ; (SPEC.md 52.1.5): a BIOS that TRANSLATES a
    test [hd_dupd], dh          ; big drive keeps its sectors per track, so
    jnz .spent                  ; an unspent row that has this drive's could
    inc cx                      ; be this drive, translated. CL counts them
.spent:                         ; for hd_at_channel's HDF_XCYL
    mov ax, [hd_idbuf + 3*2]    ; word 3: heads
    cmp ax, [di+HDD_HEADS]
    jne .next
    mov ax, [hd_idbuf + 1*2]    ; word 1: cylinders - the BIOS may report
    cmp [di+HDD_CYL], ax        ; fewer, never more
    ja .next
    test [hd_dupd], dh          ; already paired with an earlier IDE unit?
    jnz .other
    or si, si
    jnz .other
    mov si, di
    or [hd_dupd], dh            ; spent
    push bx                     ; AX = IDENTIFY's cylinders still: banked
    mov bl, dl                  ; per ROW for hd_twins, which runs long
    xor bh, bh                  ; after hd_idbuf has moved on (SPEC.md
    shl bx, 1                   ; 52.1.7)
    mov [hd_idcyl+bx], ax
    pop bx
    jmp short .next
.other:
    inc ch                      ; a second candidate: unpaired, whoever had it
    mov al, [di+HDD_BIOS]
    mov [di+HDD_UNIT], al
    mov word [di+HDD_BASE], 0
.next:
    inc dx
    shl dh, 1
    jmp short .scan
.end:
    mov al, cl                  ; AL = CL, for a drive that gets a row
    mov di, si
    cmp si, 1                   ; CF = 1: no row matched
    jc .out
    cmp word [di+HDD_HEADS], 16 ; a task file has four bits of head: CF = 0,
    ja .out                     ; ZF = 0
    or ch, ch                   ; CF = 0, and ZF = 1 only when it is the one
.out:
    pop si
    ret

; -----------------------------------------------------------------------------
; hd_twins - rung 1 TAKES a drive the BIOS also knows, once it is proved the
;            same disk (SPEC.md 52.1.1). ATTACH-ONLY: hd_ready's, once
; in:  BIOS rows that hd_at_channel paired: HDD_UNIT = the IDE unit and
;      HDD_BASE its port (HDD_BIOS keeps the int 13h drive throughout)
; out: each such row an IDE row (HDD_BIOS = its int 13h drive), or a BIOS row
;      again - HDD_UNIT the drive, HDD_BASE 0
; clobbers: AX, BX, CX, DX, SI, DI, ES, flags - hd_ready saved them
;
; WHY: an AT BIOS moves an IDE sector by PIO with interrupts OFF, so every
; read it makes loses whatever IRQ0 was due inside it - the PC speaker's
; clock is one a sample (SPEC.md 98.3.15), and a Video Player stream read
; that way plays SLOW, tick for tick on its own clock. Rung 1's loop runs
; with interrupts ON. Measured off the owner's 286 and 86Box's: PCWolf
; (394 KB/s, 8 kHz on the speaker) played 15.1 s in ~17.5 through int 13h
; and in 15.1, its sound clean, with the BIOS told there was no disk.
;
; PROVED, because geometry is not identity: hd_at_dup's own comment names
; an MFM drive the BIOS knows beside an IDE drive it does not, of the same
; heads and sectors. So LBA 0 is read through BOTH rungs, and the row is
; taken only when both reads succeed, the BIOS's carries the 55AA signature
; (two blank disks would otherwise agree) and the two are the same 512
; bytes. Anything else leaves the BIOS row exactly as it was. Rung 0 reads
; the drive out of HDD_BIOS, so the BIOS read needs no field put back first,
; and the IDE read finds its unit and port already where rung 1 reads them.
; -----------------------------------------------------------------------------
hd_twins:
    xor ax, ax
.row:
    cmp al, [hd_ndev]
    jae .out
    push ax
    call hd_dev_row             ; DI = the row
    cmp byte [di+HDD_KIND], HDK_BIOS
    jne .next
    cmp word [di+HDD_BASE], 0
    je .next                    ; not paired: nothing to prove
    mov al, 64                  ; 1 KB, in paragraphs (AH is the row
                                ; index's, 0)
    mov cx, 1                   ; the one-sector count both reads below take
                                ; (not a head - OSAPI_MEM_P reads none
                                ; without MEMP_CONV - and none is needed:
                                ; each read is one 512-aligned sector, which
                                ; no page boundary can split)
    xor bx, bx                  ; BL = MEMP_CLAIM, and BX = 0 is the first
    call OSAPI_MEM_P            ; read's offset: OSAPI_MEM_P keeps BX
    jc .back                    ; DX = 1 KB, int 13h's to fill
    mov es, dx                  ; LBA 0 through the BIOS, into 0
    xor ax, ax
    cwd
    mov [hd_rawop], al
    call hd_raw
    jc .free
    cmp word [es:510], 0xAA55
    jne .free
    mov byte [di+HDD_KIND], HDK_IDE
    call hd_ide_setparams       ; the geometry the BIOS reported, which is
    xor ax, ax                  ; the drive's own (hd_at_dup's key)
    mov bh, 2                   ; ...and through the task file, into 512
    call hd_raw
    jc .fail
    push ds
    push di
    push es
    pop ds
    xor si, si
    mov di, bx
    mov cx, 256
    cld
    repe cmpsw
    pop di
    pop ds
    jne .fail
    pop ax                      ; THE SAME DISK: rung 1 keeps it - and with
    push ax                     ; the DRIVE's cylinder count where int 13h's
    xchg ax, bx                 ; ten bits could not say it (SPEC.md
    shl bx, 1                   ; 52.1.7): AH=08h reports 3,148 cylinders
    mov ax, [hd_idcyl+bx]       ; as 75, and the row would be 36MB of a
    cmp ax, 1024                ; 1.6GB disk. Below 1,024 the BIOS's count
    jbe .free                   ; stands - its reserved cylinder is its own
    mov [di+HDD_CYL], ax
    or byte [di+HDD_FLAGS], HDF_XCYL    ; paired and proved: no other BIOS
    jmp short .free             ; row can be this disk translated (52.1.5)
.fail:
    mov byte [di+HDD_KIND], HDK_BIOS
.free:
    mov dx, es
    call OSAPI_MEM_FREE
.back:
    cmp byte [di+HDD_KIND], HDK_BIOS
    jne .next
    mov al, [di+HDD_BIOS]       ; the BIOS row it was, whole again
    mov [di+HDD_UNIT], al
    mov word [di+HDD_BASE], 0   ; (a BIOS row names no port)
.next:
    pop ax
    inc ax
    jmp .row
.out:
    ; --- THE PROBE'S ANSWER, banked (SPEC.md 52.13.5.2) ----------------------
    ; Here because this is the last word the probe has - a taken twin's
    ; cylinders included (52.1.7) - and hd_ready calls hd_cfg_apply next,
    ; which puts a saved or typed geometry over it. A row the probe could
    ; not describe (bit 0 clear) banks zeroes: "not detected" is an answer
    xor ax, ax
.snap:
    cmp al, [hd_ndev]
    jae .done
    call hd_dev_row             ; DI = the row
    mov bl, al
    xor bh, bh
    shl bx, 1
    shl bx, 1
    xor cx, cx
    xor dx, dx
    test byte [di+HDD_FLAGS], 1
    jz .unk
    mov cx, [di+HDD_CYL]
    mov dl, [di+HDD_HEADS]
    mov dh, [di+HDD_SPT]
.unk:
    mov [hd_pgeom+bx], cx
    mov [hd_pgeom+bx+2], dx
    inc ax
    jmp short .snap
.done:
    ret

; -----------------------------------------------------------------------------
; hd_at_ident - IDENTIFY DEVICE: the three words the probe reads, into hd_idbuf
; in:  BX = base, CL = drive 0/1
; out: CF = 0 and hd_idbuf holds words 0..6 and 49; CF = 1 = no such drive
; clobbers: AX, CX, DX, DI, ES, flags
;
; A drive that predates ATA-1 answers ABRT here, and that is not a failure -
; it is exactly the machine the page's manual geometry exists for. It is
; refused as a DEVICE, though: without IDENTIFY there is nothing to tell us a
; drive is even present, and inventing one would put a row on the page for a
; controller that is not there.
;
; ALL 256 WORDS ARE STILL READ - the drive holds DRQ until the sector is
; drained - and the 248 nobody looks at are read into AX and dropped, which
; is what lets hd_idbuf be 16 bytes. ATTACH-ONLY, and out in the padding
; before hd_mbr with hd_at_dup for the reason given there: the run that IS
; hd_mbr is 512 bytes and no longer.
; -----------------------------------------------------------------------------
hd_at_ident:
    mov ch, 0
    call hd_ide_select
    jc .no
    cmp al, 0xFF                ; a floating bus reads as all ones
    je .no
    test al, IDE_ST_DRDY
    jz .no
    lea dx, [bx+IDE_STAT]
    mov al, IDE_C_IDENT
    out dx, al
    call hd_ide_drq
    jc .no
    mov dx, bx                  ; IDE_DATA
    push ds
    pop es
    mov di, hd_idbuf
    mov cx, 7
    cld
    db 0xF3, 0x6D               ; REP INSW: 16-bit, and the reason this rung
                                ; is gated on a 16-bit bus (SPEC.md 52.1) -
                                ; so on a 286 and up, and a 186's string op
                                ; is legal here as in hd_xfer_ide (52.1.2)
    mov cl, 49 - 7              ; on to word 49, the capabilities (CH = 0
.skip:                          ; after the REP, and after a LOOP below)...
    in ax, dx
    loop .skip
    in ax, dx
    stosw                       ; ...at hd_idbuf+14, DI following the insw:
    mov cl, 256 - 50            ; bit 9 is LBA (SPEC.md 52.1.5)
.drain:
    in ax, dx
    loop .drain
    clc
    ret
.no:
    stc
    ret

%include "hdxms.inc"            ; the read straight into XMS (52.1.4): in
                                ; what was hd_mbr's alignment pad
%include "hdsec.inc"

; =============================================================================
; ATTACH-ONLY CODE, LAID IN hd_mbr's 512 BYTES (SPEC.md 52.13.6)
;
; Everything from here to hd_mbr_end runs ONCE, at DRVV_ATTACH, and the first
; hd_part_load blanks it into a partition table. That is safe for one reason,
; and it is the kernel's rather than ours: drv_load_row refuses a row whose
; DRVR_SEG is already set (`.already`), so an attach is only ever sent to an
; image dskw_read_x has just read off the disk - unticking the driver is an
; unload, the next tick reads a fresh image, and a hibernate round trip is
; hbm_detach/hbm_reload, a fresh image again. Nothing below may be CALLED
; from anywhere but hd_attach's own tree, and nothing above may name a label
; down here but hd_entry's one jump; the routines carry `hd_at_` in their
; names for that reason.
;
; It is the same 512 bytes hd_idbuf used to be (52.13.3), one step further:
; that union shared IDENTIFY's buffer with the partition table, and this
; shares the CODE that fills IDENTIFY's buffer - which is why hd_idbuf is
; fourteen bytes now, the three words the probe reads, and not 512.
; =============================================================================

; -----------------------------------------------------------------------------
; hd_attach - DRVV_ATTACH: find every hard disk this machine will let us reach
; in:  AL = DRVV_ATTACH; DS = CS = ours, ES = KERNEL_SEG
; out: CF = 0 and SI = the service table; CF = 1 and AL = DRVE_HW = no hard
;      disk at all
; clobbers: SI, AL (the outputs), flags
;
; Rung 0 first, for every drive the BIOS admits to. Rung 1 then adds any IDE
; device the task file answers for and the BIOS did NOT already report - so a
; machine whose BIOS knows its disk gets one row for it, not two (SPEC.md
; 52.1).
;
; NOTHING IS ZEROED FIRST. hd_state_init used to clear hd_devs, hd_vols and
; the counts for "a re-attach" - and there is no such thing: the image this
; runs in was read off the disk a moment ago (see above), so every one of
; them is the zero the source declares.
;
; ATTACH IS ALL-OR-NOTHING and this one has an easy time of it: the probe
; writes no port that is not a read-back of a drive's own task file, claims
; no memory, and hooks no interrupt.
; -----------------------------------------------------------------------------
hd_attach:
    push ax
    push bx
    push cx
    push dx
    push di
    push es

    ; --- rung 0: what the BIOS says -----------------------------------------
    ; int 13h AH=08h on 80h and 81h. DL comes back as the NUMBER of fixed
    ; disks the BIOS knows, which is the honest bound - and a card whose ROM
    ; hooked int 13h is exactly as authoritative here as an AT BIOS. An AT
    ; BIOS answers AH=08h for a drive it does not have with CF CLEAR and the
    ; geometry of CMOS drive type 1 - 305 x 4 x 17, a phantom 10MB `BIOS1`
    ; under the real disk; MR BIOS on a one-drive 286 does exactly that. So
    ; 81h is asked only when 80h answered and counted two; a BIOS that does
    ; not answer for 80h has no fixed disk to number from, and rung 1 finds
    ; an IDE one.
    mov dl, 0x80
    call hd_at_bios
    cmp byte [hd_pcnt], 2
    jb .ide
    mov dl, 0x81
    call hd_at_bios

    ; --- rung 1: the IDE task file ------------------------------------------
    ; 16-bit bus only, and that is not caution: `in ax, dx` on an 8-bit bus is
    ; two byte reads at the same port and the drive's high byte is lost. An
    ; 8088 with a hard disk has a controller with a ROM, and that is rung 0.
.ide:
    call OSAPI_CPU_INFO         ; AL = CPU_*
    cmp al, CPU_286
    jb .done
    mov bx, 0x1F0
    call hd_at_channel
    mov bx, 0x170
    call hd_at_channel
.done:
    pop es
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    mov si, hd_services
    cmp byte [hd_ndev], 1       ; CF = 1 = nothing answered
    jnc .out
    mov al, DRVE_HW             ; the reason, explicitly (SPEC.md 51.2)
.out:
    ret

; -----------------------------------------------------------------------------
; hd_at_bios - one rung 0 drive: int 13h AH=08h, decoded, and its row
; in:  DL = 80h or 81h
; out: a row appended to hd_devs if the BIOS knows the drive; [hd_pcnt] = the
;      BIOS's fixed-disk COUNT whenever it answered at all
; clobbers: AX, BX, CX, DX, DI, ES, flags - hd_attach saved them
;
; The returned values are MAXIMA and zero-based for the head count, which is
; the classic off-by-one in this call. A geometry with no sectors is a BIOS
; saying no in a way that does not set CF - some XT ROMs do exactly that for
; the second drive - and so is DH = 0FFh, whose count of 256 the row cannot
; carry. CH = cyl low, CL bits 6-7 = cyl high, CL bits 0-5 = sectors.
; -----------------------------------------------------------------------------
hd_at_bios:
    push dx
    mov ah, 0x08
    int 0x13
    pop bx                      ; BL = the drive
    jc .out
    mov [hd_pcnt], dl           ; the count hd_attach bounds 81h by
    mov al, cl
    and al, 0x3F                ; AL = sectors/track
    jz .out
    inc dh                      ; DH = heads; 0FFh + 1 = 256 is caught HERE
    jz .out
    rol cl, 1                   ; CL bits 6..7 -> bits 0..1
    rol cl, 1
    and cl, 3
    xchg cl, ch                 ; CX = the cylinder MAX...
    inc cx                      ; ...and the count is one more
    mov dl, dh
    xor dh, dh                  ; DX = heads
    xor ah, ah                  ; AX = sectors/track
    call hd_at_new              ; DI = a fresh row
    jc .out
    mov byte [di+HDD_KIND], HDK_BIOS
    mov [di+HDD_UNIT], bl
    mov [di+HDD_BIOS], bl       ; ...which is what rung 0 transfers ask by
    call hd_at_geom             ; (in the run with us since kernel size pass 19)
    mov ah, 0x41                ; THE PACKET CALLS (SPEC.md 52.1.6): what the
                                ; ROM has, on every kernel - hd_xfer_ext is
                                ; what refuses them in protected mode
    mov dl, bl                  ; (the drive, still)
    mov bx, 0x55AA
    int 0x13
    jc .out                     ; an XT ROM's 'bad command'
    cmp bx, 0xAA55
    jne .out
    test cl, 1                  ; bit 0: the 42h/43h packet calls
    jz .out
    or byte [di+HDD_FLAGS], HDF_EBIOS
.out:
    ret

; -----------------------------------------------------------------------------
; hd_at_channel - probe both drives on one IDE channel
; in:  BX = the task file's base port
; out: rows appended to hd_devs
; clobbers: AX, CX, DX, DI, ES, flags - hd_attach saved them
;
; A drive rung 0 already reported gets NO row here - that is what SPEC.md 52.1
; means by "for a drive the BIOS does not know", and hd_at_dup is the test.
; -----------------------------------------------------------------------------
hd_at_channel:
    xor cx, cx                  ; CL = drive 0 / 1
.drive:
    push cx
    call hd_at_ident            ; CF = 0 and hd_idbuf holds IDENTIFY's answer
    jc .next
    call hd_at_dup              ; the BIOS's own row for this drive is the one
    jc .new                     ; to keep (SPEC.md 52.1) - but TAKEN by this
    jnz .next                   ; rung if it is the same disk, which
    pop cx                      ; hd_twins proves at DRVV_READY (52.1.1): the
    push cx                     ; unit and the port go in the BIOS row now
    mov [di+HDD_UNIT], cl       ; (hd_at_dup's ZF). Rung 0 asks HDD_BIOS for
    mov [di+HDD_BASE], bx       ; the drive, so HDD_UNIT is free to carry the
                                ; IDE unit until then
    jmp short .lba              ; ...and the drive's LBA answer with them
.new:
    call hd_at_new
    jc .full
    pop cx
    push cx
    mov byte [di+HDD_KIND], HDK_IDE
    mov [di+HDD_UNIT], cl
    mov [di+HDD_BASE], bx
    or al, al                   ; PAST 1,024 CYLINDERS only when no BIOS row
    jnz .xcyl                   ; the pairing left unspent has this drive's
    or byte [di+HDD_FLAGS], HDF_XCYL    ; sectors per track (hd_at_dup's AL,
.xcyl:                          ; SPEC.md 52.1.5) - hd_at_geom reads it
    mov cx, [hd_idbuf + 1*2]    ; word 1: cylinders
    mov dx, [hd_idbuf + 3*2]    ; word 3: heads
    mov ax, [hd_idbuf + 6*2]    ; word 6: sectors per track
    call hd_at_geom
    call hd_ide_setparams       ; tell the drive the geometry we will use -
                                ; without it every read lands somewhere else
.lba:
    test byte [hd_idbuf + 7*2 + 1], 0x02  ; word 49, kept at word 7:
    jz .next                    ; bit 9: LBA addressing (SPEC.md 52.1.5)
    or byte [di+HDD_FLAGS], HDF_LBA
.next:
    pop cx
    inc cx
    cmp cl, 2
    jb .drive
    ret
.full:
    pop cx
    ret

; -----------------------------------------------------------------------------
; hd_ready - DRVV_READY: the kernel can take our calls now (SPEC.md
;            51.2.2/52.6/52.6.1)
; in:  nothing
; out: hd_cfg_automount's answer: CF = 0 something mounted; CF = 1 and AL =
;      DRVE_NOVOL nothing did (SPEC.md 51.3.2); every other register kept
;
; The earliest point at which OSAPI_VOL_* will answer us: their fence is the
; publication slot and attach runs before it is armed. So this - and not
; attach - is where the settings are read and where the drives are mounted:
; every one the probe found, plus every one the settings said was mounted
; last session (SPEC.md 52.6.1).
;
; IT IS IN hd_mbr's BYTES, LIKE ATTACH, AND IT LEAVES BY A JUMP. Everything
; up to the jump runs before anything reads a partition table; the mount
; that does is hd_cfg_automount's, which is out in the resident and RETURNS
; TO THE KERNEL, because the first hd_part_load it makes blanks the bytes
; this routine is made of. A `call` there would return into a partition
; table.
;
; Three things, in this order:
;
;   1. THE SYSTEM VOLUME, BANKED ONCE (SPEC.md 52.11). drv_load brackets the
;      whole load in drv_vol_bank .. drv_vol_back and sends DRVV_READY from
;      inside that bracket (SPEC.md 51.2.2), so here and only here the
;      current volume IS the one HDD.DRV was read from - which is where
;      HDDTOOL.DRV is too, on a floppy machine and an installed one alike.
;      **AND THAT SENTENCE NEEDED A KERNEL FIX TO BE TRUE** (SPEC.md 51.2.3):
;      OSAPI_FILE_HERE answers for the CALLING INSTANCE (SPEC.md 19.2.1), a
;      driver is not one, and ticking our row on the Drivers page is a
;      CONTROL PANEL click - so this banked wherever the PANEL had been
;      launched, and Format and Install went to B: for the tool with it
;      sitting in A:. drv_call clears the stamp now, so this reads the
;      machine, which is what it always meant to read.
;
;   2. THE SETTINGS BLOB (SPEC.md 52.6): geometry the user typed, and what
;      was mounted. A blob nobody has written reads back as zeroes and a zero
;      version is not HDC_VER, so a machine that has never saved gets the
;      defaults - the probe's own answers and nothing mounted - and never an
;      error. Each record is matched to a device by WHAT IT IS - kind, unit
;      and base port - never by where it sat in the table last time.
;
;   3. WHAT IS THERE (SPEC.md 52.6.1): every probed device with a usable
;      geometry is added to [hd_wantmnt] - ADDED, never replacing, so the
;      automount can only ever attempt MORE than the settings asked for.
;      hd_geom_ok is the page's own predicate (SPEC.md 47), so what is
;      attempted here is exactly what the page would have let the user click.
;
; [hd_wantmnt] starts at the zero the image declares: this runs once, on an
; image read a moment ago.
; -----------------------------------------------------------------------------
hd_ready:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es

    call hd_twins               ; BEFORE the settings: a record names a
                                ; device by what it IS (52.1.1)
    call OSAPI_FILE_HERE        ; DX = the directory, BL = its drive
    mov [hd_tcwd], dx
    mov [hd_tvol], bl

    push ds
    pop es
    mov si, hd_cfgbuf
    mov cx, HDC_FBUF
    xor al, al                  ; get
    call OSAPI_DRV_CFG
    jc .found                   ; not published: impossible here, but the
                                ; answer is the defaults either way
    cmp cx, HDC_ENT0
    jb .found
    cmp byte [hd_cfgbuf], HDC_VER
    jne .found                  ; another version's shape: the defaults, and
                                ; the next save rewrites it in this one
    mov cl, [hd_cfgbuf+HDC_COUNT]
    xor ch, ch
    jcxz .found
    cmp cl, HD_MAXDEV
    ja .found
    mov si, hd_cfgbuf + HDC_ENT0
.rec:
    push cx
    mov bx, 0x0100              ; BL = the device index, BH = its bit
.scan:
    cmp bl, [hd_ndev]
    jae .nextrec
    mov al, bl
    call hd_dev_row
    mov ax, [si+HDC_E_KIND]     ; AL = kind, AH = unit - matched by WHAT IT
    cmp ax, [di+HDD_KIND]       ; IS, never by where it sat in the table last
    jne .next                   ; time (cfg.inc's header)
    mov al, [si+HDC_E_BASE]     ; the stored port, back up four bits
    xor ah, ah
    mov cl, 4
    shl ax, cl
    cmp ax, [di+HDD_BASE]
    jne .next
    ; --- the geometry, and ONLY when the probe could not answer -------------
    ; This used to restore it unconditionally, reasoning that "a saved record
    ; only exists when the user typed it in or mounted with it, and either way
    ; it is the one that worked". That is true on ONE machine and false the
    ; moment the file travels - and a BIOS drive's match key is
    ; kind=BIOS/unit=80h/base=0, which is the SAME KEY ON EVERY MACHINE THERE
    ; IS. So the geometry typed on one box was restored, silently and with
    ; full confidence, onto a different box's drive, and every LBA then
    ; resolved to a different physical sector (docs/FIELD-NOTES.md 33). The
    ; probe's answer is a fact about the drive in front of us and the saved
    ; one is a fact about wherever this file was written, so the probe wins
    ; whenever it has one. The MOUNT bit below is untouched: which drives to
    ; mount is a preference and travels fine; a geometry is not and does not.
    ;
    ; UNLESS THE RECORD SAYS THE USER TYPED IT. The +/- editor is live on
    ; every drive, probed or not, so "the probe answered" is not the same fact
    ; as "nobody typed one". HDC_F_TYPED is the fact itself, recorded by
    ; hd_cfg_mark off HDD_FLAGS bit 1. The field record that travelled between
    ; the 5150s carried flags=01 - mounted, not typed - so it still loses to
    ; the probe and docs/FIELD-NOTES.md 33 stays fixed.
    test byte [si+HDC_E_FLAGS], HDC_F_TYPED
    jnz .geom                   ; the user's own answer wins...
    test byte [di+HDD_FLAGS], 1 ; ...and where there is none, the probe's does
    jnz .nogeom
.geom:
    mov ax, [si+HDC_E_CYL]
    mov [di+HDD_CYL], ax
    mov al, [si+HDC_E_HEADS]
    xor ah, ah
    mov [di+HDD_HEADS], ax
    mov al, [si+HDC_E_SPT]
    mov [di+HDD_SPT], ax
    and byte [di+HDD_FLAGS], 0xFC
    call hd_geom_ok
    jc .nogeom
    or byte [di+HDD_FLAGS], 3   ; bit 0 usable, AND BIT 1 - "not the BIOS's",
                                ; which the save needs: it drops any record
                                ; that is "probed and not mounted", so a
                                ; restored geometry on an unmounted drive
                                ; would otherwise erase itself at the next
                                ; write
    call hd_geom_push           ; the drive has to be told too: this runs before
                                ; the first paint, so a restored geometry that
                                ; only we know about would automount and then
                                ; read the wrong sectors with no user present
.nogeom:
    test byte [si+HDC_E_FLAGS], HDC_F_MOUNT
    jz .nextrec
    or [hd_wantmnt], bh
    jmp short .nextrec
.next:
    inc bx
    shl bh, 1
    jmp short .scan
.nextrec:
    pop cx
    add si, HDC_ESZ
    loop .rec

.found:                         ; 3: what is THERE
    mov bx, 0x0100              ; BL = the device index, BH = its bit
.dev:
    cmp bl, [hd_ndev]
    jae .go
    mov al, bl
    call hd_dev_row             ; DI = the row, which is hd_geom_ok's argument
    call hd_geom_ok
    jc .skip
    or [hd_wantmnt], bh
.skip:
    inc bx
    shl bh, 1
    jmp short .dev
.go:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    jmp hd_cfg_automount        ; NOT a call: see above

; hd_at_new and hd_at_geom are IN THE RUN since kernel size pass 19: the
; service table left it (the kernel reads that in place now, so it lives out in
; the resident), and the resident it joined was then 34 bytes past 3,584 - the
; 4KB image's line. These two are attach-only and 38 bytes, so they swap places
; with it.
; -----------------------------------------------------------------------------
; hd_at_new - the next free device row
; in:  nothing
; out: CF = 0 and DI = the row; CF = 1 = the table is full
; clobbers: DI (the output), flags
; -----------------------------------------------------------------------------
hd_at_new:
    push ax
    mov al, [hd_ndev]
    cmp al, HD_MAXDEV
    cmc                         ; CF = 1 = full
    jc .out
    call hd_dev_row
    inc byte [hd_ndev]
    clc
.out:
    pop ax
    ret

; -----------------------------------------------------------------------------
; hd_at_geom - put a probed geometry in a fresh row
; in:  DI = the row, CX = cylinders, DX = heads, AX = sectors/track
; out: nothing; HDD_FLAGS bit 0 set when all three are usable
; clobbers: flags
;
; A geometry is KNOWN only when every field is inside what CHS addressing can
; carry - 1..1024 cylinders, 1..255 heads, 1..63 sectors. Anything else is
; the user's to type in, which is an ordinary state and not a failure. The
; row is fresh off hd_at_new, so its flags are already zero.
; -----------------------------------------------------------------------------
hd_at_geom:
    mov [di+HDD_CYL], cx
    mov [di+HDD_HEADS], dx
    mov [di+HDD_SPT], ax
    call hd_geom_ok
    jc .out
    or byte [di+HDD_FLAGS], 1
.out:
    ret

hd_pcnt:     db 0               ; how many fixed disks the BIOS said it has
hd_dupd:     db 0               ; bit n = rung 0's row n is the same drive as
                                ; an IDE unit rung 1 has already seen, so it
                                ; can pair with no other (hd_at_dup)
hd_idbuf:    times 8 dw 0       ; IDENTIFY's words 0..6, then 49 (hd_at_ident)
hd_idcyl:    times HD_MAXDEV dw 0   ; IDENTIFY's cylinders for each BIOS
                                ; row hd_at_dup paired, for hd_twins
hd_mbr_end:
%if hd_attach != hd_mbr || hd_ready - hd_mbr < HDC_FBUF
  %error "hd_cfgbuf is hd_mbr's first bytes: only hd_attach may be under them"
%endif
%if hd_mbr_end - hd_mbr < 512
    times 512 - (hd_mbr_end - hd_mbr) db 0  ; the rest of the partition table
%endif

; **NO os88ui.inc.** It was here for the PAGE and the page is in HDDTOOL.DRV
; now (SPEC.md 52.13), which was already carrying its own copy for the two
; tool windows - so those bytes are DELETED rather than moved, and they are
; the largest single item this driver gave back. Nothing else in the resident
; draws a control: what is left of its drawing is one line of refusal text in
; hd_cp_paint, lettered with OSAPI_FONT_RUN.

    OS88_DRV_END
