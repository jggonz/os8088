; =============================================================================
; os8088 - HDDTOOL.DRV / ipkg.inc
;
; HDT_PKG: the installer, for a PACKAGE (SPEC.md 117.4). INSTALL.O88's wizard
; reaches this through HDD.DRV's door (HDV_TOOL), which forwards it here as
; one verb with CL = an HDI_* and ES = the package's segment - by way of
; OSAPI_DRV_USE's DRVU_CALL, so the instance stamp is the machine's and every
; name the engine writes resolves where the engine stood (SPEC.md 51.2.3).
;
; **NOTHING HERE INSTALLS ANYTHING.** Every verb sets the engine's state -
; [hd_idev], [hd_isel], [hd_iwipe], [hd_iw_st] - and calls inst.inc's
; routines: hd_iw_scan for what the slots are, hd_iact_ok for whether one may
; be taken, hd_inst_step for the install. These verbs are the engine's ONLY
; caller: the Install window that was its other face is gone, and the Control
; Panel's Install button starts the wizard instead (SPEC.md 52.10.4).
;
; A run that has reached the apps-disk prompt (HII_SYSDONE) holds ASSOC.DAT's
; writer (SPEC.md 54.7.6.4), so hd_tbusy answers busy for it - a Control
; Panel close cannot free this image under a run that is half done.
;
; Every verb: in DS = ours, ES = the package's; out CF = 0 and AL = the
; answer; every other register preserved.
; =============================================================================

; **INCLUDED TWICE** (hddtool.asm): with HD_IPKG_TEXT defined it emits the
; log's strings and nothing else, IN FRONT of the sector buffers, where they
; fill the pad hdsec.inc's `align 512` would otherwise spend on zeros; without
; it, everything else, past the buffers. Which strings go in front is a
; PACKING question (hddtool.asm's tuning note says how to re-tune it) - every
; string is DS-relative and means the same bytes wherever it sits.
%ifdef HD_IPKG_TEXT
hd_s_lkb:    db ' KB', 0
hd_s_lbuf:   db 'Copy buffer'    ; ...and hd_s_icolon is its tail (vsp1)
hd_s_icolon: db ': ', 0
hd_s_lsrc:   db 'System disk: drive ', 0
hd_s_lkeep:  db 'Keeping the files on ', 0
hd_s_lfmt:   db 'Formatting the partition', 0
hd_s_lmnt:   db 'Mounted as ', 0
hd_s_lvbr:   db 'Writing the boot sector', 0
hd_s_lboot:  db 'The disk starts os8088 now', 0
hd_s_lafnd:  db 'Apps disk: drive ', 0
hd_s_laask:  db 'No apps disk in a drive', 0
hd_s_lasc:   db 'Writing '          ; ...and hd_s_assoc is its tail: ONE run,
hd_s_assoc:  db 'ASSOC.DAT', 0      ; so nothing may be inserted between
hd_s_lkept:  db 'kept', 0
hd_s_lleft:  db 'left alone', 0
hd_s_lsum0:  db 'Copied ', 0
hd_s_lsum1:  db ' files'         ; ...and hd_s_icomma is its tail (vsp1)
hd_s_icomma: db ', ', 0
; ...and the code half's own strings and its one byte, in front too: the
; buffers' pad had grown to 456 under them (size pass vsp1, hddtool.asm)
hd_s_lmbr:   db 'Writing the partition table', 0
hd_setup_bios: db 0
hd_s_setup_target: db 'Choose a disk separate from Setup', 0
hd_s_wrong_disk: db 'Disk missing or wrong release image.', 0
hd_s_pvnone: db 'Nothing to continue', 0   ; HDI_APPS with no run waiting
%else
%include "install/drvchoice.inc"
%if HDG_FAIL != HII_IDLE || HDG_APPS != HII_SYSDONE || HDG_DONE != HII_DONE
  %error "HDG_* (apps/os88api.inc) is HII_*'s numbering, and has drifted"
%endif
%if HDS_OK != HIS_OK || HDS_SMALL != HIS_SMALL || HDS_ALIEN != HIS_ALIEN || HDS_NONE != HIS_NONE || HDS_LIVE != HIS_LIVE
  %error "HDS_* (apps/os88api.inc) is HIS_*'s numbering, and has drifted"
%endif

; -----------------------------------------------------------------------------
; hd_pkgv - HDT_PKG's dispatcher
; -----------------------------------------------------------------------------
hd_pkgv:
    cld                         ; the copies below are lodsb/stosb
    cmp cl, HDI_SETUP_DEVS
    je hd_pv_devs
    cmp cl, HDI_SETUP_GO
    je hd_pv_go
    cmp cl, HDI_DEVS            ; THE VERB IS IN CL: the package reaches us
    je hd_pv_devs               ; through OSAPI_DRV_USE's DRVU_CALL, whose AH
    cmp cl, HDI_SLOTS           ; is the cell's own (SPEC.md 117.3)
    je hd_pv_slots
    cmp cl, HDI_GO
    je hd_pv_go
    cmp cl, HDI_GO_CFG
    je hd_pv_go
    cmp cl, HDI_LIBRARY
    je hd_pv_apps
    cmp cl, HDI_APPS
    je hd_pv_apps
    cmp cl, HDI_QUIT
    je hd_pv_quit
    stc                         ; a verb from a newer package than this tool
    ret


; -----------------------------------------------------------------------------
; hd_pv_devs - HDI_DEVS: ES:DI = 4 HDIV_* records. out AL = how many
; -----------------------------------------------------------------------------
hd_pv_devs:
    push bx
    push dx
    push si
    push di
    call hd_sync                ; the resident's table, as the page sees it
    mov byte [hd_setup_bios], 0
    cmp cl, HDI_SETUP_DEVS
    jne .scan
    call hd_setup_boot
.scan:
    xor bx, bx                  ; BL = the device
.dev:
    cmp bl, [hd_ndev]
    jae .done
    mov al, bl
    push di
    call hd_dev_row             ; DI = the row ...
    mov si, di                  ; ... into SI, so DI stays the caller's
    call hd_geom_ok             ; CF = 0 usable - the page's own predicate
    pop di
    cmc
    sbb al, al
    neg al                      ; 1 = usable
    cmp byte [hd_setup_bios], 0
    je .status
    mov ah, al
    call hd_setup_policy
    or al, al
    jnz .status
    mov al, ah
.status:
    mov [es:di+HDIV_GEOM], al
    mov al, [si+HDD_KIND]
    mov [es:di+HDIV_KIND], al
    mov al, [si+HDD_UNIT]       ; the int 13h drive, or the IDE unit...
    mov [es:di+HDIV_UNIT], al
    mov al, [si+HDD_BIOS]       ; ...and the int 13h drive of every row the
    mov [es:di+HDIV_BIOS], al   ; ROM reads, an IDE row the BIOS also knows
                                ; included (52.1.1), else 0
    mov ax, [si+HDD_HEADS]
    mul word [si+HDD_SPT]       ; <= 255 x 63: AX alone
    mul word [si+HDD_CYL]       ; DX:AX = the drive
    mov [es:di+HDIV_SECS], ax
    mov [es:di+HDIV_SECS+2], dx
    add di, HDIV_SIZE
    inc bx
    jmp short .dev
.done:
    mov al, bl
    pop di
    pop si
    pop dx
    pop bx
    clc
    ret

; Find the BIOS drive containing the adopted boot volume. A drive number
; alone is insufficient on an emulated CD or on a USB-HDD boot (117.11.4).
; hd_kvol queries the kernel by BIOS drive and partition base. Keep every
; register and return the BIOS drive in hd_setup_bios, or FFh if unresolved.
hd_setup_boot:
    call os88_ent
    mov byte [hd_setup_bios], 0xFF
    call OSAPI_VOL_SYS
    cmp bl, 2
    jb .out
    mov bh, bl                  ; the boot volume
    xor bl, bl                  ; device index
.device:
    cmp bl, [hd_ndev]
    jae .out
    mov al, bl
    call hd_dev_row
    cmp byte [di+HDD_BIOS], 0x80
    jb .next
    call hd_part_load
    jc .next
    xor cl, cl
.slot:
    mov al, cl
    call hd_part_ent
    call hd_part_used
    jc .slotnext
    mov al, bl
    call hd_kvol
    jc .slotnext
    cmp al, bh
    je .found
.slotnext:
    inc cl
    cmp cl, 4
    jb .slot
.next:
    inc bl
    jmp short .device
.found:
    mov al, [di+HDD_BIOS]
    mov [hd_setup_bios], al
.out:
    jmp os88_r_bp

; SI is the proposed device row. AL is zero if distinct from Setup,
; HDIV_SOURCE for that disk, or HDIV_UNSAFE for an unresolved identity.
hd_setup_policy:
    mov al, HDIV_UNSAFE
    cmp byte [hd_setup_bios], 0xFF
    je .out
    cmp byte [si+HDD_BIOS], 0x80
    jb .out
    mov al, [si+HDD_BIOS]
    cmp al, [hd_setup_bios]
    mov al, HDIV_SOURCE
    je .out
    xor al, al
.out:
    ret


; -----------------------------------------------------------------------------
; hd_pv_slots - HDI_SLOTS: DL = a device; ES:DI = 4 HDIS_* records.
; out AL = the slot the engine would pick, 0FFh none would do,
;      0FEh no such device / no geometry
; -----------------------------------------------------------------------------
hd_pv_slots:
    push bx
    push cx
    push si
    push di
    call hd_pv_dev              ; CF = 1 = AL = 0FEh
    jc .out
    mov [hd_idev], dl           ; ...bound for hd_iw_scan
    mov byte [hd_isel], 0
    call hd_iw_scan
    xor cx, cx                  ; CL = the slot
.slot:
    mov bx, cx
    mov al, [bx+hd_istate]
    mov [es:di+HDIS_STATE], al
    mov al, [bx+hd_ivol]
    mov [es:di+HDIS_VOL], al
    mov al, [bx+hd_ilet]
    mov [es:di+HDIS_LET], al
    mov al, [bx+hd_itype]
    mov [es:di+HDIS_TYPE], al
    shl bx, 1
    shl bx, 1
    mov ax, [bx+hd_isecs]
    mov [es:di+HDIS_SECS], ax
    mov ax, [bx+hd_isecs+2]
    mov [es:di+HDIS_SECS+2], ax
    mov [hd_irow], cl
    call hd_iw_rowtext          ; the slot's row, into hd_line...
    push cx
    push di
    mov si, hd_line
    add di, HDIS_TEXT
    mov cx, HDIS_TEXTSZ - 1
    call hd_pcopy
    pop di
    pop cx
    add di, HDIS_SIZE
    inc cx
    cmp cl, 4
    jb .slot
    mov bl, [hd_isel]           ; the scan's own pick: the first usable slot
    xor bh, bh
    mov al, bl
    cmp byte [bx+hd_istate], HIS_OK
    je .out
    mov al, 0xFF
.out:
    pop di
    pop si
    pop cx
    pop bx
    clc
    ret

; hd_pv_dev - is DL a device with a usable geometry? CF = 1 and AL = 0FEh if
; not. Brings the device table up to date first (hd_sync's reason: the page
; underneath can retype a geometry between two of our calls)
hd_pv_dev:
    push di
    call hd_sync
    mov al, 0xFE
    cmp dl, [hd_ndev]
    cmc
    jc .out                     ; past the table
    mov al, dl
    call hd_dev_row
    call hd_geom_ok
    mov al, 0xFE
.out:
    pop di
    ret

; -----------------------------------------------------------------------------
; hd_pv_go - HDI_GO: DL = device, DH = slot, CH = bit 0 erase / keep, bits
;            7..1 = the SOURCE volume + 1 or 0 for the engine's own choice;
;            ES:DI = an HDIB_* block: the caption out, the log proc in
; out AL = an HDG_* - the stage hd_inst_step left - and the caption at ES:DI
; -----------------------------------------------------------------------------
hd_pv_go:
    push bx                     ; hd_pv_stage's frame: the engine runs below
    push cx                     ; and promises no register back, and these
    push dx                     ; verbs keep every one but AX (117.4)
    push si
    push di
    push bp
    push es
    call hd_il_arm              ; the log, if the caller asked for one
    xor ax, ax                  ; ...and its totals are this run's
    mov [hd_ilfiles], ax
    mov [hd_ilkb], ax
    mov [hd_icfgans], ax
    mov byte [hd_icfgres], 0
    cmp cl, HDI_GO_CFG
    je .choices
    cmp cl, HDI_SETUP_GO
    jne .source
.choices:
    mov ax, [es:di+HDIC_ANS]
    and ax, IN_DRIVER_MASK
    mov [hd_icfgans], ax
    and ax, [es:di+HDIC_WANT]
    mov [hd_icfgwant], ax
    mov byte [es:di+HDIC_RESULT], 0
    or word [hd_icfgans], 0
    jz .source
    mov byte [hd_icfgres], 2     ; unapplied until the system copy succeeds
.source:
    mov cl, ch                  ; CL = the erase choice
    and cl, 1
    shr ch, 1                   ; ...CH = the source + 1: NAMED, so the
    dec ch                      ; engine neither guesses it nor looks for an
    mov [hd_isrcx], ch          ; apps disk (SPEC.md 117.10.5); 0FFh = as ever
    mov word [hd_imsg], hd_s_ibad
    cmp dh, 4
    jae hd_pv_apps.fail         ; (HDI_APPS's refusal is this one too)
    call hd_pv_dev
    jc hd_pv_apps.fail
    mov bp, sp
    cmp byte [bp+10], HDI_SETUP_GO
    jne .target
    call hd_setup_boot
    mov al, dl
    call hd_dev_row
    mov si, di
    call hd_setup_policy
    or al, al
    jz .target
    mov word [hd_imsg], hd_s_setup_target
    jmp hd_pv_apps.fail
.target:
    call hd_ia_rel              ; an earlier run abandoned at its apps prompt
    mov [hd_idev], dl           ; the device, and the slot
    mov [hd_isel], dh           ; the CALLER's: a fresh table, as 52.10.4.3
    call hd_iw_scan             ; requires - and the scan may move the pick,
    mov [hd_isel], dh           ; so it is put back after it
    mov bl, dh
    xor bh, bh
    cmp byte [bx+hd_ivol], 0
    jne .wipe
    mov cl, 1                   ; nothing to keep: the Erase box is SET AND
.wipe:                          ; GREYED there (52.10.15), so erase it is
    mov [hd_iwipe], cl
    call hd_iact_ok             ; may that slot be taken, as asked
    jc hd_pv_apps.fail
    mov byte [hd_iautod], 0xFF  ; a fresh run asks the machine again
    mov byte [hd_iw_st], HII_ARMED  ; the wizard's Confirm page WAS the confirm
    jmp hd_pv_apps.step   ; ...and the run is HDI_APPS's from here on

; -----------------------------------------------------------------------------
; hd_pv_apps - HDI_APPS: the apps phase of the run HDI_GO left waiting.
;              ES:DI = an HDIB_* block. out as HDI_GO
; -----------------------------------------------------------------------------
hd_pv_apps:
    push bx                     ; hd_pv_stage's frame: the engine runs below
    push cx                     ; and promises no register back, and these
    push dx                     ; verbs keep every one but AX (117.4)
    push si
    push di
    push bp
    push es
    call hd_il_arm
    cmp cl, HDI_LIBRARY
    je hd_pv_library
    mov word [hd_imsg], hd_s_pvnone
    cmp byte [hd_iw_st], HII_SYSDONE
    jne .fail                   ; nothing waiting: the tool was reloaded
.step:                          ; (HDI_GO's too, armed)
    call hd_inst_step
    jmp short hd_pv_stage
.fail:
    mov byte [hd_iw_st], HII_IDLE
                                ; ...and on into hd_pv_stage

; hd_pv_stage - the two install verbs' common tail: AL = the stage the engine
; is in, [hd_imsg] to ES:DI. Pops what both verbs pushed.
hd_pv_stage:
    mov al, [hd_iw_st]
    mov si, [hd_imsg]
.out:                           ; (this was hd_pv_out, reached only from here:
                                ; a local now, so the stack walker follows the
                                ; fall-through rather than starting it at 0)
    mov bp, sp                  ; THE CALLER'S ES:DI, off the verb's frame:
    mov es, [bp]                ; the engine reads files and claims buffers
    mov di, [bp+4]              ; and promises neither register back
    cmp byte [bp+10], HDI_GO_CFG      ; caller's original CL
    je .result
    cmp byte [bp+10], HDI_SETUP_GO
    jne .caption
.result:
    mov bl, [hd_icfgres]
    mov [es:di+HDIC_RESULT], bl
.caption:
    push ax
    mov cx, HDI_CAPSZ - 1
    call hd_pcopy
    mov word [hd_ilogp], 0      ; no log outlives its verb (SPEC.md 117.4.1)
    pop ax
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    clc
    ret

; hd_pcopy - DS:SI to ES:DI, at most CX bytes and then a NUL: the three
; copies into the CALLER's block (a slot's text, the caption, a log line),
; which were one loop written out three times. DF = 0 (hd_pkgv's cld).
; Clobbers AL, CX, SI, DI (DI left on the NUL), flags
hd_pcopy:
    lodsb
    or al, al
    jz .end
    stosb
    loop hd_pcopy
.end:
    mov byte [es:di], 0
    ret

; -----------------------------------------------------------------------------
; hd_pv_quit - HDI_QUIT: abandon OUR run at its apps prompt. The system part
; has committed and stays (SPEC.md 52.10.10). out AL = 0
; -----------------------------------------------------------------------------
hd_pv_quit:
    cmp byte [hd_iw_st], HII_SYSDONE
    jne .out
    call hd_ia_rel
    mov byte [hd_iw_st], HII_IDLE
.out:
    xor al, al
    clc
    ret

; Only the committed target can receive an extra disk. In particular, a
; freshly loaded tool has no target. Never fall back to the apps probe.
hd_pv_library:
    mov si, hd_s_pvnone
    cmp byte [hd_iw_st], HII_SYSDONE
    je .target
    cmp byte [hd_iw_st], HII_DONE
    jne .fail
.target:
    mov ax, dx
    call hd_vol_ask
    cmp al, 2
    jb .fail
    cmp al, [hd_idrv]
    jne .fail
    mov si, hd_s_inomem
    mov ax, 32                  ; one BIOS sector, also below 1 MB on mega
    mov cx, ax
    mov bl, MEMP_CONV
    call OSAPI_MEM_P
    jc .fail
    mov si, [es:di+HDIL_SERIAL]
    mov di, [es:di+HDIL_SERIAL+2]
    push es
    mov es, dx
    xor dx, dx                  ; A first, then a real B if present
    call hd_library_match
    jnc .checked
    call hd_ifdd2
    jc .checked
    mov dl, 1
    call hd_library_match
.checked:
    mov bx, es
    pop es
    pushf
    xchg dx, bx
    call OSAPI_MEM_FREE
    mov dx, bx
    popf
    mov si, hd_s_wrong_disk
    jc .fail
    ; The operator can swap faster than the motor timeout. Refresh the
    ; filesystem snapshot before the apps phase opens its transfer batch.
    push dx
    call hd_ivol_bankv
    mov bl, dl
    xor dx, dx
    call OSAPI_FILE_GOTO
    call hd_ivol_back
    pop dx
    jc .fail
    mov [hd_iautod], dl         ; use exactly the floppy whose sector matched
    call hd_ia_acq
    mov byte [hd_iw_st], HII_SYSDONE
    call hd_inst_step           ; apps only, including batch, log and flush
    cmp byte [hd_iw_st], HII_DONE
    je hd_pv_stage
    mov byte [hd_iw_st], HII_DONE ; base still committed; permit a retry
    mov si, [hd_imsg]
.fail:
    xor ax, ax
    jmp hd_pv_stage.out

; DL is a BIOS diskette (0/1). Check the actual sector on every Continue,
; including after a quick swap while DOS-style change detection is cold.
hd_library_match:
    xor bx, bx
    mov cx, 1                   ; cylinder 0, head 0, sector 1
    mov ax, 0x0201
    int 0x13
    jnc .read
    mov ax, 0x0201              ; some BIOSes report disk changed once
    int 0x13
    jc .out
.read:
    cmp byte [es:38], 0x29
    jne .wrong
    cmp si, [es:39]
    jne .wrong
    cmp di, [es:41]
    je .out                     ; equal also clears carry
.wrong:
    stc
.out:
    ret


; =============================================================================
; THE LOG (SPEC.md 117.4.1): one line a step, handed to the PACKAGE that asked
; for it, from inside the verb - the copy freezes the interface, so a line
; drawn after the answer would be a line drawn after everything.
;
; Every entry keeps every register, and every entry is one compare and a
; branch when nobody asked (hd_pv_stage disarms it at the end of each verb).
; =============================================================================
hd_ilogp:    dw 0               ; the package's log proc, 0 = none
hd_ilogf:    dw PKG_DISP, 0     ; ...reached at its dispatcher (SPEC.md 20.2)
hd_ilogb:    dw 0               ; ...and its HDIB_* block's offset
hd_ilfiles:  dw 0               ; this run's totals, for the last line
hd_ilkb:     dw 0
hd_lline:    times HDI_LINESZ db 0
HIL_COL      equ 2 * 3 + 13      ; three levels in: a deeper name pushes it
%if HIL_COL + 10 > HDI_LINESZ - 1
  %error "the log's size column does not fit its line"
%endif

; hd_il_arm - the caller's ES:DI is an HDIB_* block: take its proc
hd_il_arm:
    push ax
    mov ax, [es:di+HDIB_LOG]
    mov [hd_ilogp], ax
    mov [hd_ilogf+2], es
    mov [hd_ilogb], di
    pop ax
    ret

; hd_il_open - CF = 1 = nobody asked; else DI = the line, empty
hd_il_open:
    cmp word [hd_ilogp], 1
    jc .out
    mov di, hd_lline
.out:
    ret

; hd_il_ind - two spaces a level of the walk at DI. Clobbers CX - and NOT AX,
; which is hd_ilog_f's KB
hd_il_ind:
    mov cl, [hd_ilvl]
    xor ch, ch
    shl cx, 1
    jcxz .out
.sp:
    mov byte [di], ' '
    inc di
    loop .sp
.out:
    ret

; hd_ilog - SI = the line
hd_ilog:
    call os88_ent
    call hd_il_open
    jc hd_il_out
    call hd_scat
    jmp short hd_il_send

; hd_ilog_d - SI = the words, AL = a volume: 'words X:'
hd_ilog_d:
    call os88_ent
    call hd_il_open
    jc hd_il_out
    call hd_scat
    add al, 'A'
    mov ah, ':'
    mov [di], ax
    inc di
    inc di
    jmp short hd_il_send

; hd_ilog_kb - SI = the words, AX = KB: 'words 64 KB'
hd_ilog_kb:
    call os88_ent
    call hd_il_open
    jc hd_il_out
    call hd_scat
    call hd_utoa
    mov si, hd_s_lkb
    call hd_scat
    jmp short hd_il_send

; hd_ilog_dir - SI = a folder's name, at the walk's level: 'NAME\'
hd_ilog_dir:
    call os88_ent
    call hd_il_open
    jc hd_il_out
    call hd_il_ind
    call hd_scat
    mov byte [di], '\'
    inc di
    jmp short hd_il_send

; hd_ilog_f - SI = a file's name, at the walk's level, and in the column BX's
; words - or, BX = 0, AX as KB
hd_ilog_f:
    call os88_ent
.body:                          ; (hd_ilog_file joins here, with its frame)
    call hd_il_open
    jc hd_il_out
    call hd_il_ind
    call hd_scat
    mov dx, hd_lline + HIL_COL  ; ONE column, whatever the level
.pad:
    cmp di, dx
    jae .col
    mov byte [di], ' '
    inc di
    jmp short .pad
.col:
    mov si, bx
    or bx, bx
    jnz .words
    call hd_utoa4
    mov si, hd_s_lkb
.words:
    call hd_scat
    ; ...and on into hd_il_send

; hd_il_send - DI = the line's end: end it, put it in the caller's block, and
; call the caller's proc there with the package callback's registers
hd_il_send:
    mov byte [di], 0
    push ds
    push es
    mov es, [hd_ilogf+2]
    mov di, [hd_ilogb]
    add di, HDIB_LINE
    push di
    mov si, hd_lline
    mov cx, HDI_LINESZ - 1
    call hd_pcopy
    pop si                      ; SI = the line, in the CALLER's segment
    mov bp, [hd_ilogp]
    push word [hd_ilogf+2]
    mov ax, KERNEL_SEG
    mov es, ax
    pop ds                      ; DS = the caller's, ES = the kernel's
    call far [cs:hd_ilogf]
    pop es
    pop ds
hd_il_out:
    jmp os88_r_bp

; hd_ilog_file - hd_icopy_one's file, about to be copied: its line, and the
; totals. [hd_iname] and [hd_isize] are hd_istat's, and the size is the one
; the copy MOVES - packed, for a compressed file (SPEC.md 117.4.1)
hd_ilog_file:
    cmp word [hd_ilogp], 0
    je .out
    call os88_ent               ; hd_ilog_f's own frame, which its body below
    mov ax, [hd_isize]          ; KB, rounded up: a 32-bit shift
    mov dx, [hd_isize+2]
    add ax, 1023
    adc dx, 0
    mov cx, 10
.kb:
    shr dx, 1
    rcr ax, 1
    loop .kb
    inc word [hd_ilfiles]
    add [hd_ilkb], ax
    mov si, hd_iname
    xor bx, bx
    jmp hd_ilog_f.body          ; ...gives back by hd_il_send's ladder
.out:
    ret

; hd_ilog_sum - the last line of a run: 'Copied 40 files, 512 KB'
hd_ilog_sum:
    call os88_ent
    call hd_il_open
    jc hd_il_out
    mov si, hd_s_lsum0
    call hd_scat
    mov ax, [hd_ilfiles]
    call hd_utoa
    mov si, hd_s_lsum1
    call hd_scat
    mov ax, [hd_ilkb]
    call hd_utoa
    mov si, hd_s_lkb
    call hd_scat
    jmp hd_il_send


%endif
