; =============================================================================
; os8088 - kernel/cpbak.inc - the Control Panel's Backup page (SPEC.md 31.17)
;
; Included by ctrl.inc into CTRL.DRV's `.modu`, the panel's half of the image:
; nothing here is resident and nothing here runs unless a Control Panel is
; open. kern_big only (OS88_DRIVERS): kern_small reads no SYSTEM.CFG (51.5).
;
; TWO BUTTONS AND THE STANDARD FILE DIALOG, AND NO FILE FORMAT OF ITS OWN.
;   Back Up...  the Save form. The file written is what the panel's next close
;               would write to SYSTEM.CFG - cpc_pack, cpc_ser and sc_m_ser, the
;               save's own three steps - so a backup is a SYSTEM.CFG, settings,
;               shortcuts and all, under the name the user chose.
;   Restore...  the Open form. The file is read whole, CHECKED (cp_bk_valid),
;               written over SYSTEM.CFG on the system disk and the machine
;               restarted WITHOUT the panel's flush, which would otherwise
;               write the live settings straight back over it (SPEC.md 20.10).
;
; The live settings are not changed in place. A restart is the one route that
; applies every key - theme, drivers, display, shortcuts - by the code that
; already applies them at boot, and it is the only one that cannot leave half
; a restore running beside half the old settings.
;
; ONE FLOPPY DRIVE: the backup is read from A:, and the system disk then is not
; in A:. The validated file is HELD (cp_bk_seg) and the page says to put the
; system disk back and press Restore again, which writes the held copy without
; a second dialog. Closing the panel drops it (cp_flush_close_x).
;
; The dialog's answer arrives where Browse's does (SPEC.md 136.12.1): at the
; panel's drag edge, routed here by [cp_sel] - the chooser is modal, so the
; page that opened it is still the page showing.
; =============================================================================

%ifdef OS88_DRIVERS

; --- the page, pane-relative (SPEC.md 31.17.1) -------------------------------
CPB_T0Y   equ 22                ; the two lines that say what the page does
CPB_T1Y   equ 34
CPB_BTY   equ 52                ; the two buttons' row
CPB_BTH   equ 18                ; ...the Display page's Set Primary height
CPB_BTW   equ 100               ; 'Restore...' is 10 glyphs, 80px
CPB_B0X   equ CP_PGX            ; Back Up..., under the text's left edge
CPB_B1X   equ CP_PRGT + 1 - CP_PGX - CPB_BTW  ; Restore..., level with the right
CPB_CAPY  equ 80                ; 'Restore restarts os8088'
CPB_NOTEY equ 96                ; the waiting-restore line, or nothing
CPB_CBAK  equ 1                 ; cp_ctl ids: Back Up...
CPB_CRES  equ 2                 ; ...and Restore...
CPB_FMAX  equ 4096              ; nothing ovl_sc_load reads is this big (26.8.6)

%if CPB_B0X + CPB_BTW > CPB_B1X || CPB_B1X + CPB_BTW - 1 > CP_PRGT
  %error "cpbak: the Backup page's two buttons overlap or leave the pane"
%endif
%if CPB_NOTEY + 8 > CP_CH
  %error "cpbak: the Backup page's last line runs off the pane"
%endif

section .modcb
cp_bk_len:  resw 1              ; a CHECKED backup's length in bytes...
cp_bk_seg:  resw 1              ; ...and the claim holding it, waiting for the
                                ; system disk (MEM_K_SC, pinned); 0 = none.
                                ; Zero at every load: the image's bss is the
                                ; tail. IN THIS ORDER: cp_bk_sys loads both
                                ; with one `les`
section .modu

%ifdef CPNOBAK
; -----------------------------------------------------------------------------
; CPNOBAK - THE 360KB SETUP DISK'S CTRL.DRV (SPEC.md 31.17.6). The page's code
; is not there: a page that says so, the five doors ctrl.inc names as stubs,
; and zeros to the page's own length. THE LENGTH IS THE POINT. The resident
; kernel holds CTRL.DRV's image size (MODC_SIZE, the loader's claim) and the
; page count (cp_nst, the clock's driver-page test), so a CTRL.DRV that was
; merely shorter, or a page list one row short, would be refused or misread
; by the shipped kernel. Same length and the same record keep every offset;
; the Makefile passes the full build's length (CPBAK_ULEN, off its map) and
; refuses the cut unless its kernel image is the shipped one byte for byte.
; The zeros sit in the packed half of the file, so they cost the disk almost
; nothing - which is what this build is for.
; -----------------------------------------------------------------------------
cpbak_u0:
cp_bak_paint:
    call cp_blbl
    dw cp_s_bkn0, CP_PMX, CPB_T0Y
    call cp_lbl
    dw cp_s_bkn1, CP_PMX, CPB_T1Y
cp_bak_ctls:                    ; no buttons
cp_bak_click:                   ; nothing to press
cp_bk_drop:                     ; nothing is ever held
    ret
cp_bk_gate:                     ; the wide face's verb: query -> nothing held,
    cmp al, 2                   ; an action -> CF = 1, nothing opened
    mov al, 0
    jae .q
    stc
.q:
    ret
cp_bk_done:                     ; never reached - no dialog is ever opened -
    jmp cp_brw_done             ; but where the full build's Browse lands
CPS cp_s_bkn0,  'Backup is left off the'
CPS cp_s_bkn1,  '360KB Setup disk.'
%ifndef CPBAK_ULEN
 %error "cpbak: CPNOBAK needs CPBAK_ULEN, the full page's length (the Makefile)"
%endif
%if CPBAK_ULEN < $ - cpbak_u0
 %error "cpbak: the CPNOBAK stubs outgrew the page they replace"
%endif
    times CPBAK_ULEN - ($ - cpbak_u0) db 0
cpbak_u1:
%else
cpbak_u0:                       ; (the page's length, for CPNOBAK's padding)

; -----------------------------------------------------------------------------
; cp_bak_paint - the Backup page
; in:  DI = pane left, BP = pane top (pane white, lock held)
; out: nothing (cp_item_click/paint bank the registers)
; -----------------------------------------------------------------------------
cp_bak_paint:
    call cp_blbl
    dw cp_s_bk0, CP_PMX, CPB_T0Y
    call cp_lbl
    dw cp_s_bk1, CP_PMX, CPB_T1Y
    call cp_lbl
    dw cp_s_bkcap, CP_PMX, CPB_CAPY
    call cp_bak_ctls
                                ; ...and falls into the note line
; cp_bak_note - 'Insert system disk, Restore' while a restore waits, else
; nothing: one opaque run and its tail (cp_drv_line), so a change writes each
; pixel once. in: DI/BP = the pane origin. out: AX, DX, SI spent, DI/BP kept
; (cp_drv_line's) - every caller banks: the page procs' cp_item_paint and
; cp_item_click, and cp_bk_done's kentm_bp
cp_bak_note:
    xor si, si
    cmp word [cs:cp_bk_seg], 0
    je .draw
    CPSTAGE cp_s_bkins
.draw:
    lea dx, [bp+CPB_NOTEY]
    mov ax, CP_PMX
    jmp cp_drv_line

; cp_bak_ctls - the two buttons (CP_I_CTLS: a press redraws only its own,
; through cp_dnbtn's [cp_only] filter). Each is a CPBTN (cp_btni: the shared
; button tail, cp_btfill - OS88UI_FILL, the pressed look, kretm_bp)
cp_bak_ctls:
    call cp_bak_b0              ; Back Up..., then FALLS INTO Restore...
cp_bak_b1:
    CPBTN CPB_B1X, CPB_BTY, CPB_B1X + CPB_BTW - 1, CPB_BTY + CPB_BTH - 1, cp_s_bkres, CPB_CRES
cp_bak_b0:
    CPBTN CPB_B0X, CPB_BTY, CPB_B0X + CPB_BTW - 1, CPB_BTY + CPB_BTH - 1, cp_s_bkbak, CPB_CBAK

; -----------------------------------------------------------------------------
; cp_bak_click - a press, a drag or a release on the Backup page (13.8.3)
; in:  DI = pane left, BP = pane top, CX/DX = pane-relative; lock held
; out: nothing (cp_item_click banks the registers)
;
; Both buttons FIRE ON THE RELEASE: opening a dialog, like opening the screen
; saver's window, is not a safe prefix action. Back Up... opens the Save form
; on SETTINGS.CFG; Restore... opens the Open form - or, while a checked backup
; is held for the system disk, writes that instead (cp_bk_sys).
; -----------------------------------------------------------------------------
cp_bak_click:
    sub dx, CPB_BTY             ; each band as one UNSIGNED compare: the
    cmp dx, CPB_BTH             ; signed pair's range exactly, a point left
    jae .out                    ; of or above it wrapping high
    mov al, CPB_CBAK
    sub cx, CPB_B0X
    cmp cx, CPB_BTW
    jb .hit
    inc ax                      ; CPB_CRES
    sub cx, CPB_B1X - CPB_B0X
    cmp cx, CPB_BTW
    jae .out
.hit:
    call cp_ctl
    jc .out                     ; probing: report the id and do nothing
    and al, 1                   ; AL = fdlg's mode: 1 Save for Back Up...,
    call cp_bk_act              ; 0 Open for Restore... (ZF = AL = 0)
    jc .out                     ; a dialog: its answer draws the line
    jmp cp_bak_note             ; ...else the line says whether it waits
.out:
    ret

; -----------------------------------------------------------------------------
; cp_bk_gate - CPG_BAK (SPEC.md 31.17.5): the wide face's Backup page
; in:  AL = 0 Back Up..., 1 Restore..., 2 query
; out: 0 / 1: CF = 1 a dialog opened (or none could), CF = 0 a held backup
;      was written or still waits - the status line is the page's to draw
;      again; 2: AL = 1 a checked backup waits for the system disk, else 0
;      (AH and the flags are nobody's: cpwb_note reads AL alone)
; -----------------------------------------------------------------------------
cp_bk_gate:
    cmp al, 2
    jb .act
    cmp word [cs:cp_bk_seg], 1  ; CF = 1: none held
    sbb al, al                  ; FFh none, 0 held...
    inc ax                      ; ...so AL = 0 none, 1 held
    ret
.act:
    xor al, 1                   ; AL = fdlg's mode: 1 Save, 0 Open
    ; fall into cp_bk_act

; cp_bk_act - a button's release, either face: AL = fdlg's mode, ZF = 1 when
; it is 0 (both ways in make it with the AND or XOR that wrote AL). Restore...
; while a checked backup is held writes it (cp_bk_sys, just below, CF = 0);
; anything else opens the dialog (CF = 1, opened or not: its answer draws
; what changes)
cp_bk_act:
    jnz .dlg
    cmp word [cs:cp_bk_seg], 0
    jne cp_bk_sys               ; the held backup, onto the system disk now
.dlg:
    xor si, si                  ; Open: no default name
    or al, al
    jz .go
    CPSTAGE cp_s_bkname         ; Save: SETTINGS.CFG, seeded by fdlg_open
.go:
    call cp_fdlg                ; modc_e_ondrag's head brings the answer to
    stc                         ; cp_bk_done (one already up: nothing)
    ret

; -----------------------------------------------------------------------------
; cp_bk_sys - the held backup over SYSTEM.CFG on the system disk, and restart
; in:  [cp_bk_seg] / [cp_bk_len] a checked file; lock held
; out: CF = 0 (cp_bk_act's answer); it says what happened. Clobbers AX, BX,
;      CX, DX, SI
;
; The save's own route (cpc_save, SPEC.md 51.5.1): the BOOT volume, mounted
; and known by KERNEL.SYS, and dskw_write_sys - with the user's volume put
; back after it either way (51.5.2). No system disk there - one floppy drive,
; the backup still in it - keeps the file held, and the note line says to put
; the system disk back and press Restore. A write that failed keeps it too:
; a write-protected system disk can be fixed and tried again.
;
; The boot sector's Cylinder byte (cpc_fdbs, SPEC.md 31.14) is not written:
; either of its two copies alone is safe, and the next Floppy page change
; that is saved puts it back in step.
;
; On success the restart is POSTED with AL = 1, NO FLUSH: the panel's close
; would otherwise write the live settings straight back over the restored
; ones (SPEC.md 20.10). The held claim is dropped first; the restart frees
; everything anyway, and this keeps the panel honest if it does not come.
; -----------------------------------------------------------------------------
cp_bk_sys:
    push es
    call cpc_sysv               ; the boot volume, banked, mounted and
    jc .nosys                   ; holding KERNEL.SYS: the disk is ours (51.5.1)
    les cx, [cs:cp_bk_len]      ; ES:0, CX = the held file (the claim word
    xor bx, bx                  ; follows the length: .modcb above)
    xor dx, dx
    CPSTAGE cpc_cfgname         ; (cp_stage keeps ES:BX, CX and DX)
    call COLD_SEG:dwf_dskw_write_sys
    call COLD_SEG:drvf_drv_vol_back ; CF and AX kept
    jc .ferr
    call cp_bk_drop
    mov al, 1                   ; restart, and touch no disk on the way
    KDOOR ui_reboot_post
    mov si, cp_s_bkdone         ; 'Restored: restarting'
    jmp short .say
.nosys:
    call COLD_SEG:drvf_drv_vol_back
    mov si, cp_s_bksys          ; 'Insert the system disk'
.say:
    call sc_m_say
    jmp short .out
.ferr:
    call cp_bk_ferr
.out:
    pop es
    clc                         ; cp_bk_act's answer: no dialog opened
    ret

; -----------------------------------------------------------------------------
; cp_bk_done - the dialog's answer (SPEC.md 38.6), entered by a JUMP from
; modc_e_ondrag's head while [cp_sel] is this page; ends in kretf_bp
; in:  AL = the mode (0 Open, 1 Save), SI = the panel's window, DI = fdlg_name
;      (the chosen name, KERNEL_SEG), DX:CX = its size or 0; lock held, the
;      dialog down, its volume and folder CURRENT (SPEC.md 38.7 step 7)
; -----------------------------------------------------------------------------
cp_bk_done:
    call kentm_bp
    push es
    push si                     ; the window, for the note line at the end
    or al, al
    jz .restore

    ; --- Back Up: what the next close would write, under the chosen name ---
    call cpc_comp               ; ES:BX, CX = the whole file, the shortcuts'
    jc .nomem                   ; trailer with it (SPEC.md 26.8.6)
    mov si, di                  ; the chosen name
    xor dx, dx
    call COLD_SEG:dwf_dskw_write ; an ordinary file: listed, copied, deleted
    call sc_m_serx              ; (CF and AX kept)
    jc .ferr
    mov si, cp_s_bkok           ; 'Settings backed up'
.say:
    call sc_m_say
    jmp .out
.nomem:
    mov si, fm_s_nomem          ; 'Out of memory', the kernel's own words
    call cp_toast
    jmp short .out
.ferr:
    call cp_bk_ferr
    jmp short .out

    ; --- Restore: refuse on the size, then read, check and hold it ---------
.restore:
    mov si, cp_s_bkbad          ; 'Not a settings backup'
    or dx, dx
    jnz .say
    mov bx, cx                  ; BX = the size: a signature, a generation
    lea ax, [bx - (CFG_REC0 + 2)] ; and a terminator, and no bigger than a
    cmp ax, CPB_FMAX - (CFG_REC0 + 2) ; boot reads - one UNSIGNED compare,
    jae .say                    ; a size under the floor wrapping high
    call cp_bk_drop             ; one held at a time: this is the newer pick
    lea ax, [bx+1023]
    mov cl, 10
    shr ax, cl                  ; AX = the KB it needs
    xor cx, cx                  ; PINNED: held across clicks by its segment
    xor dx, dx                  ; a new claim
    call sc_m_mem               ; DX = it
    jc .nomem
    or dx, dx                   ; never a zero claim into ES: on kern_mega 0
    jz .nomem                   ; is the NULL selector (tests/seg0.txt)
    mov es, dx
    mov cx, bx                  ; CX = the capacity, exactly the size
    xor bx, bx
    mov si, di                  ; the chosen name
    push dx
    xor dx, dx
    call COLD_SEG:dwf_dskw_read ; AX = the bytes read
    pop dx
    jc .rfail
    call cp_bk_valid            ; CF = 1: not a SYSTEM.CFG this kernel reads
    jc .rbad
    CSDO_ON                     ; HELD: from here cp_bk_sys owns it
    mov [CSEG cp_bk_seg], dx
    mov [CSEG cp_bk_len], ax
    CSDO_OFF
    call cp_bk_sys              ; restarts, or says what it waits for
    jmp short .out
.rbad:
    mov si, cp_s_bkbad
    call sc_m_say
    jmp short .rfree
.rfail:
    call cp_bk_ferr
.rfree:
    xor ax, ax                  ; the claim back (DX)
    call sc_m_mem
.out:                           ; THE STATUS LINE AGAIN, on whichever face
    pop bx                      ; - a new pick dropped what was held, a
    cmp byte [cs:cp_wide], 0    ; checked one may be held now. BX = the
    je .c                       ; window; kretf_bp puts back all it spends
    mov bp, CWV_BAK             ; the wide page's (cpw_bak_ev)...
    call far [CPWFP]
    jmp short .r
.c:
    call cp_origin              ; ...or the compact one's: DI/BP = the
    add di, CP_RX               ; content origin, then the pane's
    call cp_bak_note
.r:
    pop es
    jmp kretf_bp

; cp_bk_ferr - say FERR_* AX in the file manager's own words ('No disk',
; 'Write protected', 'Disk full', ...): OSAPI_FERR_TEXT's own body through
; the rare door, which hands back KERNEL_SEG:SI - the unsigned bound and
; FERR_IO for an unknown code included. Clobbers SI and ES (every caller's
; next stop puts ES back: cp_bk_done's and cp_bk_sys's `.out`)
cp_bk_ferr:
    KDOOR osapi_ferr_text       ; ES:SI = the text, ES = KERNEL_SEG = DS
    jmp cp_toast

; -----------------------------------------------------------------------------
; cp_bk_valid - is the file at ES:0, AX bytes, a SYSTEM.CFG this kernel reads?
; in:  ES = the claim, AX = its length (CFG_REC0 + 2 .. CPB_FMAX - 1)
; out: CF = 0 yes; CF = 1 no. Clobbers BX, CX, SI, DI (AX and DX kept)
;
; The CONTAINER, as SPEC.md 51.5 and 26.8.6 define it, and nothing a reader
; would skip: the signature; this kernel's generation (another one reads as
; all defaults, so restoring it would restore nothing); every record's header
; and data inside the file and a terminator before its end; and, when bytes
; follow the terminator, the shortcuts' footer - 'SC', SC_VER, at most SC_MAX
; rows - with the rows and the placed cells starting at or after the
; terminator. A key this kernel does not know, or a ver it does not accept,
; is the reader's business (rule 1 and 2): it skips them at the next boot.
; -----------------------------------------------------------------------------
cp_bk_valid:
    push ax
    push dx
    xchg dx, ax                 ; DX = the length, the only bound
    cld
    xor di, di
    mov si, cpc_sig             ; the signature, against the image's copy:
    mov cx, CFG_SIGN
%ifdef KERN_MEGA                ; byte by byte through CS: a CSDO_ON run
.sig:                           ; may hold no string instruction (kernel.asm's
    mov al, [cs:si]             ; rules, tests/cswrite.py), so kern_mega
    scasb                       ; keeps the loop. ES:DI is the claim
    jne .bad
    inc si
    loop .sig
%else                           ; ONE `repe cmpsb` with DS the image's for
    push ds                     ; it (cpc_deser's shape), ES:DI the claim
    PUSH_CSDATA
    pop ds
    repe cmpsb
    pop ds                      ; (no `pop` writes a flag)
    jne .bad
%endif                          ; CX = 0 from here: CH stays 0 below
    cmp word [es:CFG_GEN], CFG_GEN_V
    jne .bad
    mov si, CFG_REC0            ; SI = the next record
.rec:
    lea ax, [si+2]
    cmp ax, dx
    ja .bad                     ; no room for the terminator: torn
    cmp word [es:si+CFR_KEY], 0
    je .end                     ; the terminator. AX = where the settings end
    add ax, CFR_HDR - 2
    cmp ax, dx
    ja .bad                     ; a header past the end
    mov cl, [es:si+CFR_LEN]
    add ax, cx
    cmp ax, dx
    ja .bad                     ; ...or its data
    xchg si, ax
    jmp short .rec
.end:
    cmp ax, dx
    je .out                     ; nothing after it (equal: CF = 0)
    mov di, dx                  ; the footer, read from the END as the
    sub di, 4                   ; boot's reader does (SPEC.md 26.8.6)
    cmp word [es:di], 'SC'
    jne .bad
    xchg bx, ax                 ; BX = where the settings end
    mov ax, [es:di+2]           ; AL = the ver, AH = the rows
    cmp al, SC_VER
    jne .bad
    cmp ah, SC_MAX
    ja .bad
    mov al, SC_REC
    mul ah                      ; AX = the rows' bytes (15 x 128 at most)
    add ax, DESK_SC0            ; ...and the placed cells'
    sub di, ax                  ; DI = where the rows start
    jb .bad
    cmp di, bx                  ; ...which is at or past the terminator (CF
    jnb .out                    ; = 0); the SX block, if any, between
.bad:
    stc
.out:
    pop dx
    pop ax
    ret

; cp_bk_drop - give a held backup's claim back, if there is one. Called from
; cp_flush_close_x, so a panel closed while a restore waits leaks nothing.
; Every register kept.
cp_bk_drop:
    push ax
    push dx
    xor ax, ax                  ; the word read and cleared in one (it is
    CSDO xchg ax, [CSEG cp_bk_seg] ; 0 already when nothing is held)
    xchg dx, ax                 ; DX = the claim, AX = 0: sc_m_mem frees DX
    or dx, dx
    jz .out
    call sc_m_mem
.out:
    pop dx
    pop ax
    ret

CPS cp_s_bk0,    'Copy every setting to a'
CPS cp_s_bk1,    'floppy, or restore them.'
CPS cp_s_bkcap,  'Restoring restarts os8088.'
CPS cp_s_bkins,  'Insert system disk; Restore'
CPS cp_s_bkbak,  'Back Up...'
CPS cp_s_bkres,  'Restore...'
CPS cp_s_bkname, 'SETTINGS.CFG'
TOASTSTR cp_s_bkok,   'Settings backed up'
TOASTSTR cp_s_bkbad,  'Not a settings backup'
TOASTSTR cp_s_bksys,  'Insert the system disk'
TOASTSTR cp_s_bkdone, 'Restored: restarting'

cpbak_u1:
%endif ; CPNOBAK

%endif ; OS88_DRIVERS
