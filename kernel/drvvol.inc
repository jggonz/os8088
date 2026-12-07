; =============================================================================
; os8088 - kernel/drvvol.inc - the volume plumbing (SPEC.md 51.0)
;
; FOUR ROUTINES THAT LIVED IN driver.inc AND ARE NOT DRIVER CODE. They were
; written there because the driver loader was their first caller - it has to
; get to A: to find a `.DRV`, and to put the user's volume back afterwards
; (SPEC.md 51.5.2) - and they stayed there while three other subsystems grew
; callers of their own:
;
;   drv_mounted     make the boot volume current, if it can be
;   drv_vol_bank    ...and bank / restore whatever the user was looking at
;   drv_vol_back
;   drv_find        a file's size, straight out of the directory sectors
;                   rather than out of the mount snapshot (SPEC.md 19.6)
;
; `mod.inc` calls three of them on the path that loads an ON-DEMAND MODULE,
; `instance.inc` and `ui.inc` call the bank pair, and `filecp.inc` and
; `disk.inc` call drv_mounted. So they are what SPEC.md 51.0 could not take
; away: kern_small has no loadable drivers at all and needs these four MORE
; than kern_big does, because the Control Panel, Format, Clone, Cut/Copy/Paste
; and the Standard File dialog are all files on the disk over there.
;
; THE NAMES KEEP THEIR `drv_` PREFIX, against the label-hygiene rule in
; CLAUDE.md, and deliberately: they have ~15 call sites across seven files and
; renaming them would put a diff over all of those to say nothing. The prefix
; is now a historical fact about where they were written rather than a claim
; about what they do, which this banner is here to record.
;
; MOVED, not rewritten: the move changed no line of the four bodies, section
; directives included - which is what let `kernsize` say the split cost
; nothing. kern_big's dskw_czsize, drv_find's helper, is a fifth body here.
; =============================================================================

; -----------------------------------------------------------------------------
; drv_mounted - make the BOOT volume's root current, if it can be
; in:  nothing
; out: CF = 0 mounted; CF = 1 no readable system disk
; clobbers: nothing else (flags)
;
; A QUIET mount (SPEC.md 18.9): every caller reads or writes a file by name,
; so no listing is built, and when SPEC.md 18.9.1's predicate says we already
; stand here on media that cannot have changed there is no mount at all.
; Anything else re-validates the volume as every mount does (SPEC.md 18.3).
; -----------------------------------------------------------------------------
section .cold                   ; ...and back: drv_mounted is CTRL.DRV's too
drv_mounted:
    push ax
    push dx
    mov dl, [dsk_bootvol]       ; the disk we booted from - A: on a floppy
                                ; machine, where this byte is 0 and this is
                                ; the `xor dl, dl` it replaced, and the
                                ; installed PARTITION on a machine that boots
                                ; from its hard disk (SPEC.md 52.10.3)
    xor ax, ax                  ; ...at its root, which is where 19.6 puts
    CLU_HI0R ax
                                ; KERNEL.SYS, SYSTEM.CFG and every *.DRV
    call dsk_chdir_q_x            ; QUIET (SPEC.md 18.9): all three callers here
                                ; read or write a file BY NAME - drv_find is
                                ; dskw_stat and drv_cfg_* are dskw_read /
                                ; dskw_write_sys, none of which look at the
                                ; listing - so the scan, the sort and one
                                ; icon-harvest read per file in A:'s root are
                                ; all bought for nothing. ui_tm_open used to
                                ; be named here as the caller that DOES need
                                ; a listing, because it handed the loader a
                                ; directory index; SPEC.md 21.4 gave it
                                ; ld_run_name and SPEC.md 28.3.1 spent it, so
                                ; that exception is gone and every mount on
                                ; the path to a system file is quiet. It still
                                ; mounts for itself rather than coming through
                                ; here, because it has to reach a SUBDIRECTORY
                                ; (SPEC.md 28.3) and this stops at the root
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; drv_vol_bank / drv_vol_back - put the user's volume back (SPEC.md 51.5.2)
; in (bank):  nothing.  in (back): the banked pair
; out: nothing. BOTH PRESERVE EVERY REGISTER; BACK PRESERVES THE FLAGS TOO,
;      and bank clobbers them - no caller of bank reads a flag after it
;      (kernel size pass 12: every site, HIBER.DRV's hbm_vbn included, writes
;      or calls before it tests anything)
;
; drv_mounted goes to A: because that is where the system files are, and for
; a long time nothing put the volume back - so a user working on B: was
; silently moved to A: by a Control Panel click. Nothing said so: the next
; Standard File dialog simply opened on the wrong disk, and a package
; resolving a file name resolved it there. It is the same shape of bug the
; hard disk's Mount had (SPEC.md 52.6) and the same answer ui_tm_open already
; used for the Task Manager (SPEC.md 28.3) - which is why this is a routine
; and not a third open-coded dance.
;
; FLAGS ARE PRESERVED, and that is the load-bearing part rather than
; politeness: both callers return a result in CF and in AX, the restore runs
; at their common exit, and a remount that failed must not be mistaken for a
; driver that failed to load. A failed restore is therefore SWALLOWED - the
; volume is left at its root with the write gate shut, exactly as after any
; failed mount, which is ui_tm_back's answer too and a survivable place to be.
;
; THE COMPARE IS WHAT MAKES IT FREE. A remount is a floppy's worth of sectors
; (SPEC.md 19.2), so putting back a volume that never moved would put one on
; the boot path: drv_boot calls drv_load once per wanted driver, and each of
; those would have paid a mount to arrive where it already was. Banked equal
; to current means nothing moved and there is nothing to undo.
;
; One static pair, like ui_tm_cwd and for the same reason: this is UI-task
; context and the two brackets never nest - cp_flush_x is the only caller of
; drv_cfg_save, and drv_load reaches no path that writes the settings file.
; In .text with real initialisers, because -f bin zeroes no .bss and A:'s root
; is the right answer before anything has been banked.
;
; **IT READS THE MACHINE'S OWN POSITION AND NOT osapi_file_here'S.** That cell
; answers for the CALLING INSTANCE (SPEC.md 19.2.1) and only falls back to the
; machine when there is no instance stamp - and the stamp is set for the length
; of any dispatched callback, which is where every one of these brackets
; actually runs. So a verb inside a window's own AM_ONCMD banked THAT WINDOW'S
; instance directory, and the restore then MOVED the machine there: SPEC.md
; 22.22's Compress read a file on B: and wrote the result to A:, which is the
; exact bug this routine exists to prevent, arriving through the routine.
;
; What it wants is the two words drv_mounted is about to overwrite, and those
; are [dsk_cwd] and [disk_drive]. It was invisible for as long as both callers
; worked by DRIVE - a format and a driver load do not resolve a name in a
; directory - and the first caller that wrote a file BY NAME after a module
; load found it immediately. Four bytes shorter, and no far call.
;
; **A FAILED MOUNT IS NOT BANKED** (SPEC.md 51.5.2.1). With [dsk_mntok] shut
; there is no validated position to go back to, and going back anyway is a
; mount of whatever is in the drive - an EMPTY A: on a machine booted from C:,
; three int 13h retries before the screen saver's first frame. It also never
; healed: the restore fails the way the first mount did, so the next bracket
; banks the same drive again. So it banks the BOOT volume's root, which is
; where drv_mounted is about to stand, and drv_vol_back's compare then finds
; nothing moved. The compare writes the flags, and bank's contract lets it.
; -----------------------------------------------------------------------------
drv_vol_bank:
    push ax
    xor ax, ax                  ; the boot volume's ROOT, cluster 0
    cmp [dsk_mntok], al
%ifdef OS88_FAT32
    je .hi                      ; (and its high word, 0 - or with the gate
    mov ax, [dsk_cwd+2]         ; open [dsk_cwd]'s, whole: SPEC.md 19.12.3.
.hi:                            ; `mov` writes no flag, so the compare
    mov [drv_vol_cwd+2], ax     ; decides the low word as well: kern_mega
%endif                          ; size pass 3, -1)
    je .cwd                     ; the gate is shut: nothing validated to keep
    mov ax, [dsk_cwd]
.cwd:
    mov [drv_vol_cwd], ax
    mov al, [dsk_bootvol]       ; `mov` writes no flag, so the compare above
    je .drv                     ; still decides this one too
    mov al, [disk_drive]
.drv:
    mov [drv_vol_drv], al
    pop ax
    ret

drv_vol_back:
    pushf
    push ax
    push bx
%ifdef OS88_FAT32
    push word [dsk_ch]
    mov ax, [drv_vol_cwd+2]     ; BX:[dsk_ch], dsk_goto's (19.12.3) - and the
    mov [dsk_ch], ax            ; high word compared FIRST, while it is in a
    cmp ax, [dsk_cwd+2]         ; register (`mov` writes no flag: kern_mega
%endif                          ; size pass 3, -7)
    mov bx, [drv_vol_cwd]       ; dsk_goto's arguments, loaded before the
    mov al, [drv_vol_drv]       ; compare because they ARE the compare
%ifdef OS88_FAT32
    jne .go
%endif
    cmp al, [disk_drive]        ; still where the user left us? then there is
    jne .go                     ; nothing to undo, and the remount is the
    cmp bx, [dsk_cwd]           ; whole cost
    je .out
.go:
    call dsk_goto               ; CF = the move failed; swallowed by the
                                ; popf below, deliberately.
                                ;
                                ; dsk_goto, NOT dsk_chdir_q: a bracket that
                                ; stood in a FOLDER of the volume it came
                                ; back to (the Sticky Apps menu's STIKAPPS\)
                                ; differs from the banked cwd only by the
                                ; cluster, and dsk_chdir_q answers that with a
                                ; whole remount - a boot sector read every
                                ; press, with the motor still spinning from
                                ; the scan (SPEC.md 18.9.1.1). dsk_goto moves
                                ; inside one volume with no I/O when the
                                ; medium cannot have changed, and is
                                ; dsk_chdir_q itself otherwise
                                ;
                                ; QUIET (SPEC.md 18.9), because putting the
                                ; user's VOLUME back is not the same as
                                ; putting a LISTING on screen: every Disk
                                ; window paints from its own view cache
                                ; (22.1), so nothing here is drawn from the
                                ; global snapshot, and whoever reads it next
                                ; pays for the rebuild if it is ever needed
.out:
%ifdef OS88_FAT32
    pop word [dsk_ch]
%endif
    pop bx
    pop ax
    popf
    ret
section .text                   ; DATA, so back to the kernel segment
                                ; (SPEC.md 2.6 rule 1)


drv_vol_cwd: dw 0               ; the directory and drive to go back to
%ifdef OS88_FAT32
             dw 0               ; ...its high word (19.12.3)
%endif
drv_vol_drv: db 0
section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own. DS is still KERNEL_SEG,
                                ; so the DATA stays in .text at every toggle


; -----------------------------------------------------------------------------
; drv_find - a file's byte size, straight out of the directory
; in:  SI -> a NUL display name (upper case, as dsk_synth writes them);
;      the boot volume already current (drv_mounted)
; out: CF = 0 and AX = its size; CF = 1 not found
; clobbers: AX (the output), flags
;
; **dskw_stat, NOT dsk_find_name** (SPEC.md 19.6). The latter walks the mount
; SNAPSHOT, and the snapshot is a display listing: dsk_synth filters the
; hidden and system entries out of it, which is exactly what a .DRV is now.
; Through it every driver on the disk reads as "not on the system disk" -
; and the Control Panel says so on its Drivers page, which is a long way
; from the cause. dskw_stat walks the directory sectors themselves and so
; sees a file whether or not it is meant to be shown.
;
; What stays here is the one thing a DRIVER wants out of the entry: its size,
; which is what lets the claim be made at exactly the right size before a
; byte of the file is read. DX:CX is a 32-bit size and a driver is capped at
; DRV_MAX_KB, so a non-zero high word is simply not one of ours.
;
; **THE SIZE IS WHAT THE FILE BECOMES, NOT WHAT IT OCCUPIES** (SPEC.md
; 20.13.3.1): a compressed .DRV or module is a 'CZ' file, dskw_read_x will
; expand it into the claim, and the claim has to be cut from the size the
; read is going to deliver. That is the directory hint's whole purpose
; (SPEC.md 20.14.1), and dskw_stat_x has just left the raw entry in dskw_raw
; - so the hint costs a compare and two loads, and no I/O. A file with NO
; hint - a driver a host tool copied on - is asked itself (dskw_czknow): one
; sector, the one the read is about to want, out of SPEC.md 18.95's cache.
; -----------------------------------------------------------------------------
%ifdef KERN_BIG
; dskw_czsize - DX:CX = the size the READ will deliver, for dskw_raw's entry
; in:  DX:CX = the size it OCCUPIES (dskw_stat's answer), dskw_raw its entry
; out: DX:CX = the UNPACKED size when it is compressed (SPEC.md 20.14.6:
;      the hint, or the file's own header when the hint is absent), else as
;      it came in
; clobbers: AX, BX and ES when it sniffs (dskw_czknow), flags
;
; drv_find's question and the Standard File dialog's (fdlg_reap's commit,
; SPEC.md 38.6.1) are the same question, and it was asked twice - the
; dialog's copy without the sniff, so a hintless compressed file reported
; the size it OCCUPIES and the read then delivered more. kern_big's alone:
; on kern_small the dialog is FDLG.DRV's image and drv_find keeps it in line.
dskw_czsize:
    push cx
    push dx
    call dskw_czknow            ; BE: compressed, and the hint holds U
    pop dx
    pop cx
    ja .r
%ifdef OS88_FAT32
    push ax                     ; FAT32: the header's U, not @20 (19.12.6)
    call dskw_czlget
    xchg cx, ax
    pop ax
%else
    mov cx, [dskw_raw+DSK_R_CZL]
%endif
    mov dl, [dskw_raw+DSK_R_CZH]
    mov dh, 0
.r: ret
%endif
drv_find:
    push bx
    push cx
    push dx
    push si
    push es                     ; ...which a sniff spends
    call dskw_stat_x              ; AL = attribute, BX = first cluster,
    jc .no                      ; DX:CX = the size it OCCUPIES...
%ifdef KERN_BIG
    call dskw_czsize            ; ...and what it BECOMES (below)
%else                           ; (kern_small: in line - its one other
    push cx                     ; caller is FDLG.DRV's image, which carries
    push dx                     ; its own, so a shared routine would be four
    call dskw_czknow            ; resident bytes for nothing there)
    pop dx                      ; ...and the hint says what it BECOMES - or,
    pop cx                      ; when a host tool's copy left none, the
    ja .plain                   ; file's own header does (SPEC.md 20.14.6)
    mov cx, [dskw_raw+DSK_R_CZL]
    mov dl, [dskw_raw+DSK_R_CZH]
    mov dh, 0
.plain:
%endif
    test dx, dx
    jnz .no
    mov ax, cx                  ; CF = 0 from the `test`, which `mov` keeps -
    CLC_OR_STC .no              ; ...and SKIPF1's own `test` says it again,
                                ; over the refusal's `stc` (kernel size pass
                                ; 17, -1: .no jumped back here)
    jmp dskw_isempty.out        ; the same five pops (size pass 10, -3)
section .text                   ; SPEC.md 1: every file ends where it began
