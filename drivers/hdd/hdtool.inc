; =============================================================================
; os8088 - HDD.DRV / hdtool.inc
;
; The resident half of the two-image split (SPEC.md 52.11): bringing
; HDDTOOL.DRV in when somebody clicks Format or Install, calling into it,
; answering the calls it makes back, and giving its memory up again.
;
; WHY THE TOOL IS NOT A DRIVER. It has the same header, the same org 0, the
; same three-byte dispatcher and the same one-claim load discipline - but it
; is not in drv_tab, the kernel never sees it, and it has no class of its own
; to be published under. It could not have one: publication is per CLASS
; (SPEC.md 51.2.1) and a second DRVC_DISK driver would disconnect this one.
; So HDD.DRV loads it the way the kernel loads a driver, and everything
; between the two images goes through hddabi.inc.
;
; FINDING THE FILE NEEDS NO NEW API, and that is worth stating because it
; looks like it should. HDDTOOL.DRV is on the SYSTEM volume, which is A: on a
; floppy machine and the boot partition on an installed one (SPEC.md 52.10.3),
; and OSAPI_VOL_SYS would name it (SPEC.md 19.8). It does not need to: drv_load
; brackets the whole load in drv_vol_bank .. drv_vol_back and calls
; drv_mounted before it reads, and DRVV_READY is sent from INSIDE that bracket
; (SPEC.md 51.2.2) - so at the top of hd_ready the current volume already IS
; the system volume, and one OSAPI_FILE_HERE banks it for good. Every load
; afterwards is a GOTO there and a GOTO back, which is cfg.inc's and
; inst.inc's own idiom (SPEC.md 51.5.2).
;
; THE COST OF THAT, and it is the one user-visible regression in the split:
; Format now needs the system disk in the drive. Install always did - it
; copies from it - so this is new only for Format, and on a single-floppy
; machine (docs/FIELD-MACHINES.md) the user may well have swapped. The
; failure is clean: the GOTO or the read fails, the page says so, and nothing
; is claimed.
;
; WHEN THE MEMORY GOES BACK (SPEC.md 52.11.7): when the CONTROL PANEL closes,
; and at detach whatever happens. DSV_CPCLOSE is the hook (SPEC.md 31.9.1) and
; hd_tool_reap is what the driver publishes in it.
;
; The panel and not the tool's own window, deliberately. Loading is ~18 sectors
; off the system volume - a second and a bit on the field machine - and a user
; who is partitioning a disk clicks Format, closes it, changes a geometry and
; clicks Format again. Tying the free to the window makes them pay that load
; every time; tying it to the panel makes them pay it once per visit, which is
; the same steady state and a quarter of the waiting.
;
; It cannot be the tool telling us it has finished. That call would be
; answered by freeing the image it has to return into, so the tool is ASKED
; (HDT_BUSY) and never volunteers - and it is asked even here, because the
; panel can be closed with the disk tool still on screen.
;
; This needed the one kernel byte-count the split had otherwise avoided:
; OSAPI_WM_DESTROY, a door cell, 8 bytes of jump table. Closing an unowned
; window is a hide (SPEC.md 38.1), so without a destroy every load leaks a
; window record holding a W_SEG that names a freed claim - and MAX_WIN is 12.
; Holding 11KB was the better of those two, which is why this was a documented
; limit rather than a bug until the slot existed.
; =============================================================================

hd_tfar:     dw PKG_DISP        ; the tool's dispatcher as a far pointer,
hd_tseg:     dw 0               ; ...whose segment IS the tool's: 0 = not
                                ; loaded. Also the arm for hd_svc's ES and for
                                ; hd_tool_call. One word doing both jobs, so
                                ; the pointer can never name another image
hd_tent:     dw 0               ; ...and its entry offset, out of the image's
                                ; own header at +6. The dispatcher is `call bp`,
                                ; so BP is an ADDRESS and never the verb
hd_tvol:     db 0               ; the SYSTEM volume, banked at DRVV_READY
hd_tcwd:     dw 0
hd_tvsav:    db 0               ; ...and the caller's, banked across a load
hd_tcsav:    dw 0
hd_tname:    db 'HDDTOOL.DRV', 0

; -----------------------------------------------------------------------------
; hd_tool_home WAS HERE: banking the system volume is DRVV_READY's first
; act, and hd_ready runs once, in hd_mbr's bytes (SPEC.md 52.13.6). Its
; comment went with it - including SPEC.md 51.2.3's kernel fix.
; -----------------------------------------------------------------------------
; hd_tool_need - the tool, in memory (module internal)
; in:  nothing
; out: CF = 0 and [hd_tseg] names it; CF = 1 = it could not be brought in
; clobbers: flags
;
; BP IS SAVED HERE and that is not housekeeping. This calls four kernel slots
; and then HDT_INIT, and it is called from hd_cp_thunk with the page
; callback's verb still to be dispatched - so a BP that comes back changed
; dispatches the WRONG VERB. It did: the restore used to sit around the HDT_INIT call only,
; so it put back whatever the file read had left rather than what the caller
; had, the tool was re-sent HDT_INIT instead of HDT_FORMAT, and that answers
; CF = 0 having done nothing at all. No window, no error, nothing on screen to
; say which of the six steps had failed.
;
; The loader's order is drv_load's with the instance half removed and the
; volume dance added: bank where the user is, go to the system volume, claim,
; read, validate the image that actually ARRIVED, hand it its init call, come
; back. Anything that fails after the claim frees it, so a refused tool costs
; the time and nothing else.
;
; HDTOOL_PARA is injected by the Makefile from the tool's own built size, the
; way boot.asm is told KERNEL_SECTORS - there is no file-size slot in the API
; and a driver cannot ask. It is a CEILING and not an assertion: a tool bigger
; than the claim is refused by OSAPI_FILE_READ before any data moves
; (FERR_BIG is decided from the directory entry), and a smaller one just
; leaves the tail of the claim unread and zero.
;
; The file on the disk is a 'CZ' container like every other driver's (SPEC.md
; 20.13.3.1) and OSAPI_FILE_READ is the transparent read (20.14.3): what lands
; in the claim is the IMAGE, expanded in place, and DX:AX is its size. That is
; why the claim is cut from hddtool.bin and not from the file, and why
; the header check runs against real bytes rather than a stream - the header
; would cross a stream verbatim and pass every test it makes.
; -----------------------------------------------------------------------------
hd_tool_need:
    cmp word [hd_tseg], 1       ; CF = 0 = it is in already
    jc .load
    ret
.load:
    push ax
    push bx
    push cx
    push dx
    push si
    push di                     ; hd_tool_back's GOTO_Q may spend it (there)
    push bp
    push es

    call OSAPI_FILE_HERE        ; where the USER is, to be put back
    mov [hd_tcsav], dx
    mov [hd_tvsav], bl
    mov dx, [hd_tcwd]
    mov bl, [hd_tvol]
    call OSAPI_FILE_GOTO_Q      ; ...and off to the system volume, QUIETLY
    jc .fail                    ; (SPEC.md 19.2.2): a file read by name, no
                                ; folder shown. CF=1 has moved NOTHING, so the
                                ; read below never runs in the user's folder

    mov ax, HDTOOL_PARA         ; PARAGRAPHS (SPEC.md 50.3.7): the image is
    xor cx, cx                  ; a byte count, 16,153 today, and a KB door
    mov bl, MEMP_CLAIM_HI       ; held 17KB of heap for it while the page was
    call OSAPI_MEM_P            ; open where the granule holds 16. CX = 0,
                                ; no DMA head; the DISK class, because the
                                ; tool's own sector buffers take int 13h
    jc .fail                    ; owner = our segment, so drv_release sweeps
    mov [hd_tseg], dx           ; it even if we never get to free it - and
                                ; FROM THE TOP (SPEC.md 50.3.2.1): [hd_tfar]
                                ; is PKG_DISP:[hd_tseg], so this image's base
                                ; is its CS and it can never move. HDTOOL_PARA
                                ; of pinned claim in the middle of the arena is
                                ; also the largest single thing this driver
                                ; ever puts there - and the figure is DERIVED
                                ; from the tool image by the Makefile, so it is
                                ; not written out here: it said 13 while the
                                ; constant was 14 (SPEC.md 52.10.14)

    mov es, dx
    xor bx, bx
    mov cx, HDTOOL_PARA * 16    ; the read's capacity: the image, to the
                                ; paragraph (64KB would not fit CX - and a
                                ; tool over 64KB is refused below anyway)
    xor dx, dx
    mov si, hd_tname
    call OSAPI_FILE_READ        ; DX:AX = the file's size
    jc .freefail
    or dx, dx
    jnz .freefail               ; a tool over 64KB is not one of ours
    cmp ax, 32
    jb .freefail
    ; --- is what arrived a tool image? --------------------------------------
    ; drv_check's tests, against the bytes that actually came off the disk
    ; rather than against what the directory said. The last one is this
    ; file's own: a tool built against a different hddabi.inc is refused
    ; rather than called, because every verb number in it would mean
    ; something else.
    cmp word [es:0], 0x384F     ; 'O8'
    jne .freefail
    cmp byte [es:2], DRV_VER    ; a driver-shaped image, so the application
    jne .freefail               ; loader refuses it too (SPEC.md 51.1)
    cmp word [es:4], 0          ; link base: org 0, like every package
    jne .freefail
    cmp word [es:PKG_DISP], 0xD5FF  ; the dispatcher we are about to far-call:
    jne .freefail                   ; `call bp`...
    cmp byte [es:PKG_DISP+2], 0xCB  ; ...`retf`
    jne .freefail
    cmp byte [es:10], HD_ABI_VER    ; the header's spare word, which the
    jne .freefail                   ; overlay macro puts the ABI version in

    mov ax, [es:6]              ; the entry the dispatcher will call
    mov [hd_tent], ax

    push cs                     ; HDT_INIT: WHO WE ARE - our own segment, not
    pop dx                      ; [hd_tseg], which is the segment we have just
    mov cx, DRV_ORG + PKG_DISP  ; ...and where OUR dispatcher is in it, which
                                ; is not PKG_DISP when this image runs from
                                ; the HMA: assembled at DRV_ORG = C000h there
                                ; (SPEC.md 2.10.8), so it is C00Ch. A tool
                                ; that assumed 000Ch called into the pool's
                                ; next block down on its first service call -
                                ; the Hard Disk page's freeze on a 286
    mov bx, hd_svc              ; filled and is the tool's. Getting that wrong
    mov al, HDT_INIT            ; is silent: the tool builds a far pointer to
    call hd_tool_call           ; ITSELF, every service call lands on its own
    jc .freefail                ; dispatcher with hd_svc's offset in BP, runs
                                ; whatever is at that offset in ITS image, and
                                ; returns. No fault, no hang - just a device
                                ; table that never syncs and a window that
                                ; never opens

    call hd_tool_back
    clc
    jmp short .out
.freefail:
    mov dx, [hd_tseg]
    call OSAPI_MEM_FREE
    mov word [hd_tseg], 0
.fail:
    call hd_tool_back
    stc
.out:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; hd_tool_back - put the user's volume back (module internal)
; in:  nothing
; out: nothing (BX, DX AND the flags preserved; AX, CX, SI, DI are GOTO_Q's)
;
; The flags, because every caller's answer is in CF and a failed remount must
; not read as a failed load - drv_vol_back's own rule (SPEC.md 51.5.2), and a
; failed restore is swallowed for the same reason it is there.
;
; QUIET, as drv_vol_back's own restore is: putting the user's volume back is
; not showing it (SPEC.md 19.2.2). GOTO_Q answers in AX, and on a REDIRECTED
; volume - the user's may be one - it reaches that driver's FSV_CHDIR, whose
; to spend CX, SI and DI are (os88api.inc, at GOTO_Q). Both callers are
; inside hd_tool_need, which banks all four (DI for exactly this), so they
; are banked once there rather than twice.
; -----------------------------------------------------------------------------
hd_tool_back:
    pushf
    push bx
    push dx
    mov dx, [hd_tcsav]
    mov bl, [hd_tvsav]
    call OSAPI_FILE_GOTO_Q
    pop dx
    pop bx
    popf
    ret

; -----------------------------------------------------------------------------
; hd_tool_call - one far call into the tool
; in:  AL = an HDT_*; other registers per the verb
; out: whatever the verb answers, in CF and AX
; clobbers: per the verb
;
; drv_call's shape (SPEC.md 51.2), and deliberately: BP is the tool's ENTRY
; OFFSET because the dispatcher at PKG_DISP is `call bp / retf` and BP is
; therefore an address, not something handed on to the callee. The verb rides
; AL, exactly as DRVV_* does on the kernel's own call into a driver.
;
; DS becomes the tool's segment so its near code works. ES is left alone: a
; page click arrives with ES = KERNEL_SEG and the tool's callbacks expect it.
; -----------------------------------------------------------------------------
hd_tool_call:
    push ds
    push bp
    mov bp, [hd_tent]
    mov ds, [hd_tseg]
    call far [cs:hd_tfar]
    pop bp
    pop ds
    ret

; =============================================================================
; The Control Panel page, which is in the OTHER image (SPEC.md 52.13)
; =============================================================================

; -----------------------------------------------------------------------------
; hd_cp_thunk - one page callback, forwarded (module internal)
; in:  AL = an HDT_*, and DI/DX/CX/BX exactly as the kernel passed them
; out: whatever the page answered
; clobbers: it is a callback's callback
;
; THE LOAD IS THE ONLY NEW FAILURE and the arguments are the only new problem.
; hd_tool_need reads a file and claims memory, so it spends every register the
; page was handed - and gives every one of them back: its whole load runs
; between one set of pushes and the pops at .out, its only way out. So the
; arguments survive the load by ITS contract ("clobbers: flags"); this thunk
; banked five of them across it as well, until driver size pass 1.
;
; Nothing here is a repaint trigger: a page that is already up stays up, and
; hd_tool_need returns at its first compare once the image is in.
; -----------------------------------------------------------------------------
hd_cp_thunk:
    call hd_tool_need           ; EVERY register kept, the verb in AL among
    jc .nofile                  ; them: its load banks AX..BP and ES and
    jmp short hd_tool_call      ; gives them back on every path, so the five
                                ; this thunk used to bank around it were the
                                ; second copy (driver size pass 1)
.nofile:
    mov byte [hd_msgc], HDM_NOSYS
    stc
    ret

; -----------------------------------------------------------------------------
; hd_cp_paint - DSV_CPPAINT, and the ONE that must draw when the load fails
; in:  DI = pane left, DX = pane top; the pane is white-filled, gfx lock HELD
; out: nothing
;
; The other three may simply do nothing when the image will not come in - a
; click that lands on nothing is a click that lands on nothing. A PAINT may
; not: the kernel has just white-filled the pane and will not come back, so a
; page that draws nothing is a blank rectangle with no explanation in it,
; which is SPEC.md 47 rule 5's failure exactly. So the resident keeps ONE
; string and one line of text - the only part of the page that did not move.
; -----------------------------------------------------------------------------
hd_cp_paint:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov al, HDT_PAINT
    call hd_cp_thunk
    jnc .out
    mov si, hd_s_nosys          ; the refusal, lettered where the page would
    mov cx, di                  ; have put its caption
    add cx, HDP_LX
    add dx, HDP_CAPY
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

hd_cp_click:
    push ax
    mov al, HDT_CLICK
    jmp short hd_cp_fwd

hd_cp_up:
    push ax
    mov al, HDT_UP
    jmp short hd_cp_fwd

hd_cp_drag:
    push ax
    mov al, HDT_DRAG
hd_cp_fwd:                      ; the three above, which forward and nothing
    call hd_cp_thunk            ; else
    pop ax
    ret

; -----------------------------------------------------------------------------
; hd_cp_key - DSV_CPKEY (SPEC.md 31.9.2)
; in:  BL = ASCII, BH = the scan code; the gfx lock is HELD
; out: CF = 0 the page took it; CF = 1 it did not, and the panel drops it
;
; It does NOT load the image, rd_page_key's reasoning: a key reaches this page
; only after it has been painted, and a paint is what brought the image in -
; so an image that is not here is a page showing the one-line apology, which
; has nothing to move a selection in.
; -----------------------------------------------------------------------------
hd_cp_key:
    cmp word [hd_tseg], 0
    je .no
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov al, HDT_KEY
    call hd_tool_call
    jmp hd_tool_need.out        ; `pop` leaves the page's CF alone
.no:
    stc
    ret

hd_s_nosys:  db 'Need the system disk', 0   ; THE ONE STRING THE RESIDENT
                                ; KEEPS, and hd_cp_paint above is why: a
                                ; refused paint has to say so in the pane the
                                ; kernel just cleared
HDP_LX       equ 2              ; ...and the two coordinates that refusal
HDP_CAPY     equ 120            ; needs, which are cppage.inc's own

; -----------------------------------------------------------------------------
; hd_tool_reap - give the tool's memory back (DSV_CPCLOSE, SPEC.md 31.9.1)
; in:  nothing; the gfx lock is HELD, which is that cell's contract
; out: nothing (all registers preserved)
; clobbers: flags
;
; The Control Panel has closed, so everything the PAGE was using can go. Not a
; detach: we are still loaded, our volumes are still mounted, and the panel may
; be back in a second.
;
; HDT_BUSY is still asked, because the panel can be closed while the disk tool
; is still on screen - and a tool window whose image had been freed under it is
; a paint into whatever claims that memory next. Left loaded in that case, it
; goes at the next panel close or at detach.
;
; It must never run from inside the tool, and cannot: the caller is the kernel.
; -----------------------------------------------------------------------------
hd_tool_reap:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    cmp word [hd_tseg], 0
    je .out
    mov al, HDT_BUSY
    call hd_tool_call
    jc .out                     ; a window of its is still on screen
    call hd_tool_drop
.out:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; hd_tool_drop - shut the tool down and free it (module internal)
; in:  nothing
; out: nothing
; clobbers: flags
;
; HDT_SHUT FIRST AND THE FREE SECOND, always. The tool's windows carry a
; W_SEG naming this claim, so one left on screen is a paint into whatever
; takes the memory next - the same obligation the kernel puts on a driver's
; own detach, one image further down.
; -----------------------------------------------------------------------------
hd_tool_drop:
    push ax
    push dx
    push bp
    cmp word [hd_tseg], 0
    je .out
    mov al, HDT_SHUT            ; AL, like every other verb: hd_tool_call owns
    call hd_tool_call           ; BP, which is the tool's ENTRY OFFSET
    mov dx, [hd_tseg]
    call OSAPI_MEM_FREE
    mov word [hd_tseg], 0
.out:
    pop bp
    pop dx
    pop ax
    ret

; =============================================================================
; hd_svc - the tool calling US (SPEC.md 52.11)
;
; in:  AL = an HSV_*, SI = a request block in the TOOL's segment, DS = ours
;      (the tool set it before the far call, so this is ordinary near code)
; out: CF, and AL where the verb says so
; clobbers: AX and the flags; everything else is preserved, because the tool
;      calls this from the middle of its own routines
;
; ES = the tool's segment for the whole of it, which is where SI points. A
; verb that wants to hand something BACK writes it into the same block.
; =============================================================================
hd_svc:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov es, [hd_tseg]
    cmp al, HSV_LAST
    ja hd_svc_unk
    mov bl, al                  ; A TABLE, where twelve compares were - nine
    mov bh, 0                   ; of whose `je`s had been relaxed into 5-byte
    shl bx, 1                   ; pairs (kernel size pass 11). No verb takes
    jmp [hd_svc_tab + bx]       ; BX: the request block is ES:SI, AH HSV_MSG's
hd_svc_unk:
    stc                         ; a verb we do not know: refuse rather than
    jmp hd_svc_out              ; fall into one we do

hd_svc_tab:
    dw hd_svc_raw, hd_svc_sync, hd_svc_mount, hd_svc_unmount  ; 0..3
    dw hd_svc_cfgmark, hd_svc_msg                             ; 4, 5
    dw hd_svc_unk               ; 6 HSV_PAGE: allocated, unimplemented
%ifdef INSTBENCH
    dw hd_svc_ctrs              ; 7 HSV_CTRS
%else
    dw hd_svc_unk               ; 7 HSV_CTRS: INSTBENCH=1's alone
%endif
    dw hd_svc_sel, hd_svc_geom, hd_svc_mountdev, hd_svc_unmountdev ; 8..11
    dw hd_svc_state, hd_svc_volof, hd_svc_detect              ; 12..14
HSV_LAST     equ 14
%if HSV_RAW != 0 || HSV_SYNC != 1 || HSV_MOUNT != 2 || HSV_UNMOUNT != 3 || HSV_CFGMARK != 4 || HSV_MSG != 5 || HSV_PAGE != 6 || HSV_CTRS != 7 || HSV_SEL != 8 || HSV_GEOM != 9 || HSV_MOUNTDEV != 10 || HSV_UNMOUNTDEV != 11 || HSV_STATE != 12 || HSV_VOLOF != 13 || HSV_DETECT != HSV_LAST
    %error "hd_svc_tab is indexed by the HSV_* numbers"
%endif

; --- HSV_RAW: a transfer to a DEVICE, outside any volume ---------------------
; The device comes as an INDEX and is resolved against OUR table, which is
; what stops the tool naming a row that is not there.
hd_svc_raw:
    mov al, [es:si+HRQ_DEV]
    call hd_dev_row_ck          ; DI = the row, CF = 1 = no such device
    jc .out                     ; (the jump below: hd_svc_out is out of reach)
    mov al, [es:si+HRQ_OP]
    mov [hd_rawop], al
    mov ax, [es:si+HRQ_LBA]
    mov dx, [es:si+HRQ_LBA+2]
    mov cx, [es:si+HRQ_CNT]
    mov bx, [es:si+HRQ_OFS]
    push es
    mov es, [es:si+HRQ_SEG]     ; the buffer is in the TOOL's image
    call hd_raw
    pop es
.out:
    jmp hd_svc_out

; --- HSV_SYNC: our device table into the tool's copy of it -------------------
; Not a snapshot the tool keeps for ever: it asks again whenever it is about
; to act, because the Control Panel stays clickable underneath its window and
; the user can retype a geometry there.
hd_svc_sync:
    mov di, si                  ; the tool hands us the destination
    mov si, hd_devs
    mov cx, HD_MAXDEV * HDD_SIZE
    cld
    rep movsb                   ; DS:SI = ours -> ES:DI = the tool's - and
                                ; hd_svc_out puts back all three
    mov al, [hd_ndev]           ; ...and the two counts in AX, not after the
    mov ah, [hd_sel]            ; copy: see HSV_SYNC in hddabi.inc
    jmp hd_svc_ok

; --- HSV_STATE: the three bytes the PAGE reads and this image owns ----------
; A VERB OF ITS OWN and not two more registers out of HSV_SYNC, because
; hd_svc pushes BX..ES on entry and hd_svc_out pops them: AX is the only
; register that can carry an answer, and HSV_SYNC already spends both halves
; of it. Writing them past the device table instead is what HSV_SYNC's own
; comment refuses - it would make hdcom.inc's declaration order an unwritten
; part of the ABI.
hd_svc_state:
    mov al, [hd_msgc]
    mov [es:si+HRQ_RES], al     ; the caption the resident last set: a mount,
                                ; a config load, or a tool that would not open
    xor ah, ah                  ; ...and which devices have a volume up, as a
    mov cx, HD_MAXVOL           ; MASK. The page asked hd_vols exactly one
    mov di, hd_vols             ; question and a byte answers it, so the table
.mnt:                           ; stays wholly on this side (SPEC.md 52.13)
    cmp byte [di+HDV_USED], 0
    je .mnext
    push cx
    mov cl, [di+HDV_DEV]
    mov al, 1
    shl al, cl                  ; HD_MAXDEV is 4, so a byte holds them all
    or ah, al
    pop cx
.mnext:
    add di, HDV_SIZE
    loop .mnt
    mov [es:si+HRQ_VOL], ah
    jmp hd_svc_ok

; --- HSV_MOUNT / HSV_UNMOUNT -------------------------------------------------
; The volume table is OURS and stays ours: the tool names a partition and we
; do the whole job, which is why hd_vols crosses nothing.
hd_svc_mount:
    mov al, [es:si+HRQ_DEV]
    call hd_dev_row_ck          ; DI = the row, CF = 1 = no such device -
    jc .out                     ; a REAL check now, not the fiction the old
                                ; comment described
    mov ah, [hd_sel]            ; the panel's highlight is the USER's; it is
    push ax                     ; borrowed below as hd_mount_one's routing
    mov [hd_sel], al            ; register and put BACK whatever happens -
                                ; hd_cfg_automount's own save/restore shape.
                                ; Left moved, the next Format or Install
                                ; click bound to a device the user never
                                ; picked
    call hd_part_load           ; OUR copy of the table, as the format left it
    mov al, [es:si+HRQ_SLOT]
    mov [hd_pslot], al
    push es                     ; THE REQUEST BLOCK, banked BEFORE hd_part_ent
    push si                     ; takes SI - which is the whole of SPEC.md
    call hd_part_ent            ; 52.11.5. It used to be banked AFTER, so what
    call hd_mount_one           ; came back was the ENTRY pointer and the
    pop si                      ; answer below was read from, and written to,
    pop es                      ; the tool's image at a garbage offset
                                ; (`pop` leaves CF alone)
    pop ax
    mov [hd_sel], ah            ; (mov leaves CF: hd_mount_one's verdict)
    jc .out
    mov ax, [es:si+HRQ_DEV]     ; AL = HRQ_DEV, AH = HRQ_SLOT: which kernel
    call hd_vol_of              ; volume did it become? The row hd_mount_one
                                ; filled says, and finding it here is what
                                ; spares the tool a sight of hd_vols
    mov [es:si+HRQ_RES], al
.out:                           ; (each refusal above lands here with its CF:
    jmp hd_svc_out              ; hd_svc_out is a 5-byte jcc away)

hd_svc_unmount:
    mov ax, [es:si+HRQ_DEV]     ; AL = HRQ_DEV, AH = HRQ_SLOT
    call hd_unmount_part
    mov [es:si+HRQ_RES], al     ; did anything go...
    mov [es:si+HRQ_VOL], ah     ; ...and WHICH volume, for SPEC.md 52.10.8
    jmp short hd_svc_ok

; --- HSV_VOLOF: which volume is on one partition, and nothing else ----------
hd_svc_volof:
    mov ax, [es:si+HRQ_DEV]     ; AL = HRQ_DEV, AH = HRQ_SLOT
    call hd_vol_of
    mov [es:si+HRQ_RES], al
    jmp short hd_svc_ok

hd_svc_cfgmark:
    call hd_cfg_mark
    jmp short hd_svc_ok


hd_svc_msg:
    cmp ah, HDM_N               ; ANY code now, and RANGE-CHECKED: it arrives
    jb .ok                      ; from the other image, so it is input
    mov ah, HDM_PICK
.ok:
    mov [hd_msgc], ah
    jmp short hd_svc_ok

; --- HSV_PAGE / HSV_SEL / HSV_GEOM / HSV_MOUNTDEV / HSV_UNMOUNTDEV ----------
; The page's own writes, every one of them a thing this image owns: the
; highlight hd_mount reads, the device table the transport addresses, and the
; volume table the kernel registered against.
; (HSV_PAGE is still allocated and still unimplemented: hd_page_repaint clears
; the pane and redraws it through OSAPI itself, so there is nothing to ask.)
hd_svc_sel:
    mov al, [es:si+HRQ_DEV]
    call hd_dev_row_ck          ; RANGE-CHECKED: the index crosses an image
    jc hd_svc_out               ; boundary
    mov [hd_sel], al
    jmp short hd_svc_ok

hd_svc_geom:
    mov al, [es:si+HRQ_DEV]
    call hd_dev_row_ck          ; DI = the row, CF = 1 = no such device
    jc hd_svc_out
    mov ax, [es:si+HRQ_CYL]
    mov [di+HDD_CYL], ax
    mov ax, [es:si+HRQ_HEADS]
    mov [di+HDD_HEADS], ax
    mov ax, [es:si+HRQ_SPT]
    mov [di+HDD_SPT], ax
    mov al, [es:si+HRQ_FLAGS]
    mov [di+HDD_FLAGS], al
    call hd_geom_push           ; ...and the DRIVE is told, or it keeps
    jmp short hd_svc_ok         ; translating with what the probe left

hd_svc_mountdev:
    mov al, [es:si+HRQ_DEV]
    call hd_dev_row_ck
    jc hd_svc_out
    mov [hd_sel], al            ; hd_mount reads the highlight, and the page
    call hd_mount               ; has just told us what it is
    jmp short hd_svc_ok

hd_svc_unmountdev:
    mov al, [es:si+HRQ_DEV]
    call hd_dev_row_ck
    jc hd_svc_out
    mov [hd_sel], al
    call hd_unmount
hd_svc_ok:
    clc
hd_svc_out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; --- HSV_DETECT: what the probe said, for the page's Detect button ----------
; hd_pgeom is hd_twins' snapshot, taken before hd_cfg_apply put a saved
; geometry over it, so it is the one answer about the drive that no typing
; and no SYSTEM.CFG has touched (SPEC.md 52.13.5.2). The PAGE writes it back
; with HSV_GEOM, exactly as it writes a typed one.
hd_svc_detect:
    mov al, [es:si+HRQ_DEV]
    call hd_dev_row_ck          ; RANGE-CHECKED: the index crosses an image
    jnc .row                    ; boundary
    jmp hd_svc_out
.row:
    mov bl, al
    xor bh, bh
    shl bx, 1
    shl bx, 1                   ; four bytes a device
    mov ax, [hd_pgeom+bx]
    mov [es:si+HRQ_CYL], ax
    mov ax, [hd_pgeom+bx+2]     ; AL = heads, AH = sectors
    mov [es:si+HRQ_HEADS], al
    mov [es:si+HRQ_SPT], ah
    xor al, al
    mov [es:si+HRQ_HEADS+1], al
    mov [es:si+HRQ_SPT+1], al
    jmp hd_svc_ok               ; (it sits PAST hd_svc_out: before it, the
                                ; verbs' short jumps there fall out of reach)

%ifdef INSTBENCH
; --- HSV_CTRS: the DEVICE counters (SPEC.md 52.10.9) -------------------------
; They are incremented HERE, in the transport, and read by the installer,
; which is in the other image - so they cross the seam like everything else
; does. Free-running: the caller banks and subtracts.
hd_svc_ctrs:
    mov ax, [hd_bn_cal]
    mov [es:si+HRQ_C0], ax
    mov ax, [hd_bn_sec]
    mov [es:si+HRQ_C1], ax
    mov ax, [hd_bn_rst]
    mov [es:si+HRQ_C2], ax
    clc
    jmp hd_svc_out
%endif
