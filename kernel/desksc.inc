; =============================================================================
; os8088 - desksc.inc - desktop SHORTCUTS (SPEC.md 26.8)
;
; An entry dragged out of a Disk window onto the desktop becomes a shortcut:
; its picture and a caption on a grid cell, selected by a click, opened by a
; double-click or Enter exactly as the Disk window would open it, moved by a
; drag, removed by Delete, a right-click or Locator's File menu - and kept in
; SYSTEM.CFG, so it is there after a reboot. kern_big only (OS88_SHORTCUTS).
;
; WHERE EACH HALF LIVES (SPEC.md 26.8.7):
;
;   .cold    the record lookup, the open by name, the keys and the
;            right-click's popup - what a click needs AT ONCE. The popup was
;            CTRL.DRV's for a cycle and is not: an XT pays 2-3 s to load an
;            image, which is a menu that does not come up
;   .text    the claim's relocation proc, the strings, the badge
;   .modc    CTRL.DRV: CREATING, MOVING and REMOVING an item, a package's
;            OSAPI_DESK_ITEM link, and the SYSTEM.CFG trailer. Every one of
;            them ends in a SYSTEM.CFG write and the writer is already in that
;            image, so the gesture rides the load the save needed anyway
;   .boot2     the boot reader, which runs once and is gone
;
; THE TABLE IS A HEAP CLAIM, never .bss: one claim for every shortcut, grown
; and shrunk a KB at a time (eight records a KB), freed when the last one goes.
; A machine with no shortcuts pays this file's code and four bytes of .bss.
;
; A shortcut is zone index DESK_SC0 + its row, one more ITEM in desk.inc's
; grid (SPEC.md 26.9): its cell is its byte of [desk_zslot], PLACED, and the
; grid's routines draw, hit, highlight and repaint it with the drives. What is
; here is only what is a shortcut's own: the record, the open by name, and the
; gestures and the SYSTEM.CFG trailer CTRL.DRV carries.
; =============================================================================

%ifdef KERN_MEGA                ; [CSEG x] is bare in this file, as in
 %xdefine DSC_CSEGK CSEG        ; hiber.inc: `ds:` is a non-BP operand's
 %define CSEG
%endif                          ; default already, and no [CSEG x] here has
                                ; a BP base (t_cswrite checks; kern_mega
                                ; size pass 3)
%ifdef OS88_SHORTCUTS

; --- the record (SPEC.md 26.8.1) - the claim's row AND the file's, verbatim --
SC_R_VOL    equ 0               ;  1: the volume index (0 = A:), 0xFF = free row
SC_R_SLOT   equ 1               ;  1: its byte of [desk_zslot], for the FILE
                                ;     only: CTRL.DRV writes it from the table
                                ;     and the boot reader puts it back
SC_R_KIND   equ 2               ;  1: 0 document, 1 package, 2 folder - the
                                ;     SPEC.md 19.1 type word's low byte. 3 is
                                ;     spare
SC_R_STIK   equ 3               ;  1: NOT spare (SPEC.md 26.8.1): `\` on a
                                ;     dragged shortcut (sc_m_new's dsk_path
                                ;     spill, below), 0 on a package's link,
                                ;     SC_STIK on a Sticky App row (SPEC.md 110.2) -
                                ;     an EQUALITY, which neither of the other
                                ;     two values can meet
SC_STIK     equ 'D'             ; the Sticky App mark: a remembered WIDGET, KIND 1,
                                ; never live and never in a cell - relaunched
                                ; at boot by stik_boot
SC_NET      equ 'N'             ; the NETWORK mark (SPEC.md 147.9): a link a
                                ; DRIVER added - Music Wire's - KIND 1, on the
                                ; BOOT volume, live while that driver is and
                                ; never brought back by the boot reader
SC_R_PATH   equ 4               ; 45: the entry's path BELOW THE ROOT,
SC_PATHMAX  equ 45              ;     `APPS\CALC.O88`, NUL - dsk_path's 32-byte
                                ;     folder path less its leading `\`, a `\`
                                ;     and an 8.3 name
SC_R_CAP    equ 49              ; 13: the caption, NUL, decided at the drop
SC_CAPMAX   equ 13
SC_R_HDR    equ 62              ;  2: `db 1, 16`, an icon record's header, so
                                ;     header and body ARE a record and the
                                ;     picture draws straight out of the claim
SC_R_BODY   equ 64              ; 64: the 16x16 picture (SPEC.md 25 body form),
                                ;     as the Disk window had it
SC_REC      equ 128
SC_PERKB    equ 8               ; rows a KB: 8 * 128, exactly. SC_MAX, the
                                ; rows [sc_nrows] never exceeds, is desk.inc's
SC_VER      equ 2               ; the trailer's own version (SPEC.md 26.8.6):
                                ; 2 carries the placed drives' cells. FROZEN
                                ; (26.8.6.1): a v2 kernel reads every file a
                                ; later one writes, so what is new goes in an
                                ; SX record a v2 reader never looks at
SC_V2PIN    equ 0x40            ; a v2 cell byte: this bit over a cell 0..62,
SC_V2MAX    equ 63              ; or 0xFF - what every v2 kernel decodes
SC_SXHDR    equ 4               ; an SX record's header: dw key, db ver, db len
SC_SXTAIL   equ 4               ; ...and the block's tail: dw length, dw 'SX'
SC_DZVER    equ 1               ; 'DZ': every placed cell as a whole byte, the
                                ; DESK_SC0 table zones, then each row's
SC_SXFIX    equ SC_SXHDR + SC_SXTAIL   ; the block's bytes, past its cells
%if SC_PERKB * SC_REC > 1024
  %error "desksc: SC_PERKB records must fit one KB of the claim"
%endif
%if SC_R_BODY - SC_R_HDR != 2 || SC_R_CAP + SC_CAPMAX != SC_R_HDR || SC_R_PATH + SC_PATHMAX != SC_R_CAP || SC_R_BODY + 64 != SC_REC
  %error "desksc: the record's fields must tile it - header against body"
%endif
%if SC_R_KIND != SC_R_SLOT + 1
  %error "desksc: ovl_sc_load reads SC_R_SLOT and SC_R_KIND as one word"
%endif
%if SC_R_STIK != SC_R_KIND + 1 || SC_R_STIK >= SC_R_PATH
  %error "desksc: the Sticky App mark is the one byte between the kind and the path"
%endif

SC_OP_NEW   equ 0               ; CTRL.DRV's door - CPE_SC, the settings
SC_OP_MOVE  equ 1               ; core's one entry (SPEC.md 2.8.7) - takes
SC_OP_DEL   equ 2               ; these in AH (SPEC.md 26.8.7)
SC_OP_ADD   equ 3               ; a package's link, OSAPI_DESK_ITEM (26.9)
SC_OP_PDEL  equ 4               ; ...and its remove, named by the record
SC_OP_VGC   equ 5               ; ...and Force Color at boot (SPEC.md 39.28):
                                ; not a shortcut, but the core is the part of
                                ; CTRL.DRV a boot can afford to read
SC_OP_LNK   equ 6               ; ...and a LINK, an Alt-drop's (SPEC.md 26.10.4)

; --- a LINK file, *.LNK (SPEC.md 26.10.1) - a shortcut's open half on disk ---
LNK_SIG     equ 0               ;  2: 'LK'
LNK_VER     equ 2               ;  1: LNK_V; any other is not followed
LNK_VOL     equ 3               ;  1: the volume index, LNK_SELF = the link's
                                ;     own - and LNK_KIND NEXT, so one word
LNK_KIND    equ 4               ;  1: as SC_R_KIND - 1 package, else not
LNK_PATH    equ 5               ; 45: below the root, NUL - SC_R_PATH's field
LNK_SIZE    equ LNK_PATH + SC_PATHMAX   ; 50 - and a longer file is not a
                                ;     link
LNK_V       equ 1
LNK_SELF    equ 0xFF
LNK_SPMIN   equ 320             ; task 0's stack a link needs left to follow
                                ; it: its record and a package load under it
%if LNK_KIND != LNK_VOL + 1
  %error "desksc: lnk_open reads LNK_VOL and LNK_KIND as one word"
%endif

; =============================================================================
section .cold
; =============================================================================

; -----------------------------------------------------------------------------
; sc_row - a zone's record, and whether it is a shortcut that exists
; in:  AL = a shortcut zone (DESK_SC0..)
; out: CF = 0 it is, ES:BX = its record; CF = 1 no claim, past the claim or a
;      free row
; clobbers: ES, BX, flags
; -----------------------------------------------------------------------------
sc_row:
    push ax
    sub al, DESK_SC0
    cmp al, [sc_nrows]
    cmc                         ; CF = 1 iff past the claim
    jc .out
    mov ah, SC_REC
    mul ah
    mov bx, ax
    mov es, [sc_seg]
    cmp byte [es:bx+SC_R_VOL], 0xFF
    cmc                         ; CF = 1 iff the free mark
.out:
    pop ax
    ret

; -----------------------------------------------------------------------------
; sc_open - open what shortcut AL points at, as its Disk window would
;           (SPEC.md 26.8.5); NO lock held
;
; Banks the user's volume, walks the path from the root one component at a
; time - dskw_stat, then into it with dsk_goto - and does what the entry IS
; NOW: a folder is fm_choose's, a package OSAPI_PKG_START's by-name arm, a
; document that slot's document arm. Anything missing on the way - no disk, a
; component gone, a FILE where a folder was - is ONE toast naming the drive:
; to whoever double-clicked, those are the same thing.
; -----------------------------------------------------------------------------
sc_open:
    call sc_row                 ; ES:BX = the record
    mov ax, [es:bx+SC_R_VOL]    ; AL = the volume...
    mov ah, [es:bx+SC_R_KIND]   ; ...AH = the kind
    lea di, [bx+SC_R_PATH]      ; ...in the claim, which may MOVE

; sc_walk - the open BY PATH that sc_open and a LINK share (SPEC.md 26.8.5,
;           26.10.3)
; in:  AL = the volume, AH = the kind (1 package, else a document or a
;      folder - what the entry IS decides), DI = the path below the root:
;      BELOW SP an offset in the shortcut table's claim, [sc_seg]; ABOVE it,
;      a record on the STACK - a link's (lnk_open)
; out: nothing; clobbers AX..DI, ES, flags
;
; THE OFFSET SAYS WHOSE IT IS, so no caller names a segment. The walk mounts
; and a mount may compact the heap, so the shortcut table - a movable claim -
; is re-read through [sc_seg] at every component; a link's record is on the
; stack, whose segment is SS. A table offset is under SC_MAX * SC_REC, and
; task 0's stack, the one context that walks, is above STK0_BOT, which
; kernel.asm's foot proves the larger. A link's record is ABOVE SP by
; construction: lnk_open called this from beneath it.
sc_walk:
    xchg ax, bp                 ; BP holds both for the walk
    call drv_vol_bank
    xor bx, bx                  ; the volume's ROOT first
    CLU_HI0R bx
.dir:
    mov ax, bp
    call dsk_goto               ; CF = no disk, or no such folder
    jc .nf
    mov es, [sc_seg]            ; re-read: a mount may compact the heap
    cmp di, sp
    jb .tab                     ; ...a table offset, or a link's record:
    push ss                     ; above SP, so on the stack
    pop es
.tab:
    mov si, assoc_doc
    mov cx, SC_CAPMAX
.cc:
    mov al, [es:di]
    inc di
    cmp al, '\'
    je .sep
    mov [si], al
    inc si
    or al, al
    loopnz .cc
    jnz .nf                     ; 13 characters and no end: no 8.3 name, and
    xor di, di                  ; a .LNK's path is hostile. The END: this
    jmp short .stat             ; component is the entry, its NUL stored -
.sep:                           ; and a 12-character one has SI at +13, which
    mov byte [si], 0            ; is assoc_dclus and not assoc_doc
.stat:
    mov si, assoc_doc
    call dskw_stat_x            ; AL = attribute, BX = first cluster
    jc .nf
    test al, 0x10
    jz .file
    or di, di
    jnz .dir                    ; a folder on the way: into it
    call drv_vol_back           ; the ENTRY is a folder: a Disk window there,
    mov ax, bp                  ; fronted, opened, or the frontmost moved at
    mov dx, bx                  ; the cap (SPEC.md 22.1)
    call fm_choose              ; ...whose flags are nobody's: FOUND is CF = 0
    clc                         ; (SPEC.md 26.8.5)
    ret
.file:
    or di, di
    jnz .nf                     ; a FILE where a folder was
    xor dx, dx
    mov es, dx                  ; a PACKAGE: SI = its name, nothing through
    mov ax, bp                  ; ES:DI (SPEC.md 21.5)
    cmp ah, 1
    je .run
    mov ax, [dsk_cwd]           ; a DOCUMENT: the locator is the name, the
    mov [assoc_dclus], ax       ; directory it is in and the volume
%ifdef OS88_FAT32
    mov ax, [dsk_cwd+2]
    mov [assoc_dcluh], ax
%endif
    mov ax, bp
    mov [assoc_ddrv], al
    push ds
    pop es
    mov di, assoc_doc
    mov si, sc_nul              ; ...and NO name: its extension picks the
.run:                           ; program, which is the double-click
    xor cx, cx
    COLDCALL ldf_ld_pkg_start
    jnc .back
    call ld_say_status          ; the Disk window's verdicts (SPEC.md 22.9)
    clc                         ; ...and a REFUSAL is not "not found": the
.back:                          ; target is there (SPEC.md 110.4)
    jmp drv_vol_back            ; FLAGS preserved: CF = 0, found
.nf:
    mov ax, bp                  ; `Shortcut not found (B:)`, the letter
    add al, 'A'                 ; patched in place
    mov [sc_s_nf+20], al
    call drv_vol_back           ; the volume FIRST, then the toast - putting
    push ds                     ; it back touches the floppy
    pop es
    mov si, sc_s_nf
    xor cx, cx
    KDOOR toast_show
    stc                         ; CF = 1: NOT FOUND, which stik_boot reads
    ret                         ; (SPEC.md 26.8.5) and desk_open does not

; -----------------------------------------------------------------------------
; stik_boot - relaunch every Sticky App row SYSTEM.CFG put back (SPEC.md 110.4)
; in:  nothing; kmain's tail through kern_big's drv_notice_x, FIRST: the
;      desktop painted, NO lock held, task 0 about to be ui_task, A: the boot
;      disk - OSAPI_PKG_START's own context
; out: nothing (all registers preserved)
;
; A Sticky App row is a package shortcut carrying SC_STIK at +3 (110.2): KIND and the
; mark are one word compare. Each is opened by sc_open, exactly as a
; double-click would; a target that is NOT FOUND (CF = 1, after its one
; toast) is DOWNGRADED in memory to the shortcut it is - the mark cleared, and
; the reflow gives it the first free cell, pinned - so the user can retry it
; or Delete it, and the next SYSTEM.CFG write keeps it so. A load the loader
; REFUSED keeps its row. desk_reflow is lock-free-safe here: it rewrites
; [desk_zslot] and posts cells, never draws, and kmain's own bvw_rowcalc
; runs it with nothing held. A pending resume or DOS question
; ([ui_rebootq]) stands everything down: that image IS the session.
; -----------------------------------------------------------------------------
stik_boot:
    call kentc_bp               ; the bank FIRST, so both refusals below are
    push es                     ; one exit (kernel size pass 13, -6): a boot
    cmp byte [ui_rebootq], 0    ; pays it once and nothing else does
    jne .x
    mov cl, [sc_nrows]
    xor ch, ch
    jcxz .x                     ; no row, no work and no I/O: what every
    mov al, DESK_SC0            ; machine without a widget pays
.l:
    call sc_row                 ; ES:BX = the row
    jc .n
    cmp word [es:bx+SC_R_KIND], 1 | (SC_STIK << 8)   ; a PACKAGE, marked
    jne .n
    push ax
    push cx
    call sc_open                ; NO lock held - kmain's context
    pop cx
    pop ax                      ; `pop` writes no flag: CF is sc_open's
    jnc .n
    call sc_row                 ; re-read: the load may have moved [sc_seg]
    mov byte [es:bx+SC_R_STIK], 0    ; DOWNGRADED, in memory
    call desk_reflow            ; ...into the first free cell, posted
.n:
    inc ax
    loop .l
.x:
    jmp kretc_es

; -----------------------------------------------------------------------------
; lnk_is - is the document in assoc_doc a LINK? (SPEC.md 26.10)
; out: ZF = 1 its extension is LNK; ZF = 0 not, or no extension at all
; clobbers: SI, DI, flags - all three callers hold nothing in either: the
;      locator is in memory, and each reloads what it needs after
; -----------------------------------------------------------------------------
lnk_is:
    mov si, assoc_doc
    call assoc_ext_of           ; CF = 0: DI -> its three padded bytes
    jc .nz
    cmp word [di], 'LN'
    jne .out
    cmp byte [di+2], 'K'
    ret
.nz:
    or si, si                   ; assoc_doc is not 0: ZF = 0
.out:
    ret

; -----------------------------------------------------------------------------
; lnk_open - follow the LINK named in assoc_doc (SPEC.md 26.10.3)
; in:  assoc_doc / assoc_dclus / assoc_ddrv = the .LNK file's name, folder
;      and volume - the document locator every open already stages; the UI
;      task, NO lock held
; out: CF = 0 it was OURS and is dealt with: what it names is opened as its
;      Disk window would open it, or `Shortcut not found (B:)`, or - a newer
;      version, a volume no row has, a chain too deep - nothing, silently.
;      CF = 1 it is NOT ours: no file this size, or not 'LK' - DOS's
;      shortcuts are .LNK too, in Microsoft's format (SPEC.md 96.21), and the
;      caller carries on to the association that opens those
; clobbers: AX..DI, ES, flags
;
; THE RECORD IS READ ONTO THE STACK and walked from there: 50 bytes for the
; length of one open, where a buffer anywhere else would be resident for
; ever. A link may name a link, and that is a chain the stack pays for, so
; THE DEPTH IS THE GUARD: past LNK_SPMIN of task 0's stack nothing is
; followed, which ends a link that names itself after a level or two
; instead of in a stack overflow.
; -----------------------------------------------------------------------------
lnk_open:
    cmp sp, STK0_BOT + LNK_SPMIN
    jb .done
    call assoc_back             ; stand in the link's own folder
    jc .done
    sub sp, LNK_SIZE
    mov bx, sp
    push ss
    pop es                      ; ES:BX = the record's room
    mov si, assoc_doc
    mov cx, LNK_SIZE
    xor dx, dx
    call dskw_read_x            ; a bigger file is FERR_BIG, before any I/O:
    mov bp, bx                  ; Microsoft's header alone is 76 bytes. A
    jc .notours                 ; SHORTER one is not refused by length - the
                                ; signature has to match, the volume is bounded
                                ; and the path terminated below, so its unread
                                ; tail is stack bytes that can only fail to
                                ; name anything (5 bytes, kept out). SS:BP =
                                ; the record, which needs no segment prefix
    sub cx, ax                  ; CX = 0: the whole record was read (the read
                                ; clobbers AX/DX alone) - and only then is
                                ; there a parameter to arm, below
    cmp word [bp+LNK_SIG], 'LK'
    jne .notours
    cmp byte [bp+LNK_VER], LNK_V
    jne .pop                    ; ours, in a format this kernel does not read
    mov ax, [bp+LNK_VOL]        ; AL = the volume, AH = the kind
    cmp al, LNK_SELF
    jne .abs
    mov al, [assoc_ddrv]        ; THE LINK'S OWN VOLUME, so a link travels
.abs:                           ; with the disk it names
    cmp al, DVOL_MAX
    jae .pop                    ; the file is hostile: no row has that index
    lea di, [bp+LNK_PATH]       ; ABOVE SP: sc_walk reads it through SS
    mov byte [bp+LNK_PATH+SC_PATHMAX-1], 0  ; ...terminated, whatever it said
    cmp ah, 1                   ; A PROGRAM'S LINK MAY CARRY A PARAMETER
    jne .walk                   ; (SPEC.md 26.10.7): the text after the
    push ax                     ; path's NUL, armed for OSAPI_ARG_TEXT. It
    push di                     ; stays where it is - this record outlives
                                ; the launch - and a link to a document
                                ; carries none to whichever program its
                                ; extension names. ES is still SS: the read
                                ; above was handed ES:BX and keeps ES
    or cx, cx                   ; A SHORT FILE carries none: its tail is the
    jnz .noarg                  ; stack's bytes, not the file's
    xor al, al
    mov cx, SC_PATHMAX - 1
    repne scasb                 ; past the path's NUL - or onto the forced
    cmp [es:di], al             ; one, a path of 44 having no room for any
    je .noarg
    mov [lnk_argo], di
.noarg:
    pop di
    pop ax
.walk:
    call sc_walk
    and word [lnk_argo], 0      ; SPENT OR NOT, it dies with the launch (`and`:
                                ; a byte under `mov`, flags dead before the
                                ; `add sp` - kernel size pass 16)
.pop:
    add sp, LNK_SIZE
.done:
    clc
    ret
.notours:
    add sp, LNK_SIZE
    stc
    ret

; -----------------------------------------------------------------------------
; osapi_arg_text - a link's parameter for the program it started (0x04DD,
;                  SPEC.md 26.10.7). the door's RCS kind's far body: DS = KDATA
; in:  nothing
; out: CF=1 none - every launch but a link's; CF=0 with DX:SI -> the NUL text,
;      in the link's record on task 0's stack, alive until the entry returns
; clobbers: DX, SI
;
; READ-AND-CLEAR, OSAPI_ARG_FILE's shape: the first proc to ask spends it
; -----------------------------------------------------------------------------
osapi_arg_text_x:
    xor si, si
    xchg si, [lnk_argo]
    cmp si, 1                   ; CF = 1: it was 0, nothing armed
    mov dx, ss                  ; the stack's segment - a selector on kern_mega
    retf

; -----------------------------------------------------------------------------
; sc_modcall - run one of CTRL.DRV's desktop operations (SPEC.md 26.8.7)
; in:  AH = SC_OP_*; AL, CX, DX = the operation's own arguments; the gfx
;      lock held
; out: AL = the operation's answer; a module that cannot be read says
;      `Needs Sys Disk A:` and leaves AL as it came
; clobbers: whatever the operation clobbers
;
; THE SETTINGS CORE, AND ONLY THE CORE (SPEC.md 2.8.7). Every operation is
; CPE_SC, which lives in CTRL.DRV's first MODS_SIZE bytes, so a desktop gesture
; reads those and not the panel behind them: MOD_SETS is the same file, cut
; short. A panel that is OPEN already holds the whole image, entry and all at
; the same offset, so then the gesture runs in that copy and leaves it loaded
; for the panel; otherwise the core comes in, runs, and goes.
; -----------------------------------------------------------------------------
sc_modcall:
    push bx                     ; mod_live answers a row in BX
    push ax                     ; ...and the operation, banked ONCE for both
    mov al, MOD_CTRL            ; questions (kernel size pass 21, -1: it was
    call mod_live               ; popped and pushed again between them).
    jnc .full                   ; CF = 0: a Control Panel is open
    mov al, MOD_SETS
    call mod_need
    pop ax                      ; (a pop writes no flag: CF is mod_need's)
    jc .no
    call far [SETFP]            ; the core's one slot, CPE_SC
    push ax
    mov al, MOD_SETS
    call mod_drop
    pop ax
    pop bx
    ret
.full:
    pop ax
    call far [CPFP + CPE_SC * 4]
    pop bx
    ret
.no:
    pop bx
    jmp hbf_nodisk              ; the panel's own sentence (SPEC.md 2.8.4)

; -----------------------------------------------------------------------------
; desk_key - Enter and Delete on the desktop's selection (SPEC.md 26.8.5)
; in:  AX = the keystroke (AL = ASCII, AH = scan); no lock held
; out: CF = 1 the desktop took it; CF = 0 it goes where keys always went,
;      EVERY register as it came - AX included, which an earlier version
;      handed on to the front window holding the selection's zone
;
; Only while LOCATOR owns the bar - a click on the bare desktop is what hands
; it the bar (SPEC.md 12) - so a window the user went back to gets its keys.
; Enter opens ANY item, drives included - it is the double-click. Delete is
; Remove, which CTRL.DRV refuses for anything that is not a live shortcut;
; Locator's File > Remove Shortcut arrives here as a Delete (ui_cmd).
; -----------------------------------------------------------------------------
desk_key_x:
    cmp word [menu_win], 0
    jne .no
    xchg ax, bx                 ; BX = the key
    mov al, [desk_sel]
    cmp al, 0xFF
    je .pass
    cmp bl, 13
    je .enter
    cmp al, DESK_SC0            ; Delete has nothing to remove on a drive or
    jb .pass                    ; the service item: no module load to refuse
    cmp bh, 0x53
    jne .pass
    call ct_cw_gfx_lock
    jmp sc_rclick_x.del
.enter:
    call desk_open
    stc
    retf
.pass:
    xchg ax, bx
.no:
    clc
    retf

; -----------------------------------------------------------------------------
; sc_rclick - a right press on the bare desktop (ui_rdown, no lock held)
; in:  CX, DX = the press
; out: CF = 1; clobbers what ui_rdown may (AX..BP, its own header)
;
; On a shortcut: select it and pop its one command (SPEC.md 26.8.5) - which
; IS Locator's File item, kept current by desk_select, so the popup and the
; menu cannot disagree. On a drive that is a MOUNTED IMAGE: its one command,
; Unmount Image (SPEC.md 18.101.5) - the same string and the same verb as the
; Disk window's menu. Any other drive, and the service item, has none.
; -----------------------------------------------------------------------------
sc_rclick_x:
    call desk_hit               ; AL = the zone under it...
    jc .out
%ifdef OS88_IMG
    mov cx, menu_items_file + 2 ; CX = the popup's one item, chosen with the
                                ; zone: desk_select and the lock keep CX
    cmp al, DESK_SVZ            ; a DRIVE's zone is its volume (desk_open),
    jae .notvol                 ; and a mounted image's has one command:
    mov bl, al                  ; Unmount Image (SPEC.md 18.101.5)
    call dsk_vol_row_x          ; CF = 1 a free row - ZF is then set (the
    jc .out                     ; `cmp` with DVK_FREE), so test CF first
    mov cx, sc_umnt
    cmp byte [bx+DV_CLASS], DRVC_IMG
    je .pop
.notvol:
  %if DESK_SVZ > DVOL_MAX
    %error "clo_unmnt takes AL in range on sc_rclick's word: a drive zone is below DESK_SVZ"
  %endif
%endif
    cmp al, DESK_SC0            ; ...and only a SHORTCUT has the command
    jb .out
.pop:
    call desk_select
    call ct_cw_gfx_lock
    push ax
%ifdef OS88_IMG
    mov bx, cx
%else
    mov bx, menu_items_file + 2
%endif
    mov cx, di
    mov dx, si
    mov ax, 1
    KDOOR menu_popup
    pop ax                      ; `pop` writes no flag: the pick's CF stands
    jc .u
%ifdef OS88_IMG
    cmp al, DESK_SVZ
    jae .del
    mov dl, CLV_UNMNT           ; AL = the volume: it says what happened, and
    call fm_imgcall             ; the zone goes with the row (dsk_vol_del's
    jmp short .u                ; desk_reflow)
%endif
.del:
    mov ah, SC_OP_DEL
    call sc_modcall
.u:
    call ct_cw_gfx_unlock
.out:
    stc
    retf

; (vgcf_boot - Force Color at boot - is drv_boot_x's own lines since kernel
; size pass 14, in the blob then and in `.boot3` since BOOT3-PLAN wave 2: it
; was its one caller, driver.inc)

; =============================================================================
section .text
; =============================================================================

; sc_reloc - the compactor moved the table (DX = its new base). In .text,
; called through the kernel's segment (ico_reloc's note). No compare against
; the old base: the table is the one claim this proc is registered on - the
; trailer's claim (sc_m_ser) is made PINNED, with none. ...ON kern_mega:
; everywhere else [sc_seg] is a word of mem_rr_tab's mem_rr_lone row
; (memory.inc, kernel size pass 15) and this name is the walk's shared `ret`.
; Exact, because the word is zeroed with the free (ovl_sc_free, sc_m_kb) and
; nothing between the free and the store can compact.
%ifdef KERN_MEGA
sc_reloc:
    mov [sc_seg], dx
    ret
%else
sc_reloc    equ mem_rr_none
%endif

; --- the File menu's item and the right-click's, ONE string ------------------
; desk_select points item 1 at the MENU_DIS byte or past it, the Close Window
; idiom (menu.inc), so the greyed twin costs one byte and not a second string.
%ifdef OS88_IMG
sc_umnt     dw fm_s_umnt        ; the image zone's one-item popup (sc_rclick)
%endif
sc_s_remx   db MENU_DIS
sc_s_rem    db 'Remove Shortcut'    ; NO NUL OF ITS OWN: it ends on sc_nul's,
sc_nul      db 0                ; ...which is also an EMPTY name, for a
                                ; document's open. Nothing may go between
TOASTSTR sc_s_nf, 'Shortcut not found (?:)'   ; 23: exactly a toast
sc_bdg      db 1, 10            ; the badge: 10x10, one word across - a box
            times 10 dw 0x07FE  ; the mask: the whole box white
            dw 0x07FE, 0x0402, 0x043A, 0x041A, 0x042A   ; the box, and an arrow
            dw 0x05C2, 0x0502, 0x0502, 0x0402, 0x07FE   ; curving up and right
                                ; ...FIVE PIXELS IN from the word's left, so
                                ; it is drawn at the picture column's own x,
                                ; on the byte grid (SPEC.md 26.9.9), and lands
                                ; where the 10x10 box always did: eleven left
                                ; of the link's 16x16 picture

; =============================================================================
section .bss
; =============================================================================
                                ; (sc_seg, the table's claim, is memory.inc's
                                ; mem_rr_lone: kernel size pass 15)
sc_nrows    resb 1              ; rows the claim holds, 0..SC_MAX
lnk_argo    resw 1              ; a link's parameter for OSAPI_ARG_TEXT: an
                                ; offset into its record on task 0's stack,
                                ; 0 = none (SPEC.md 26.10.7)

; =============================================================================
section .modc                   ; CTRL.DRV (SPEC.md 26.8.7): CS = the image,
; =============================================================================
; DS = KERNEL_SEG, out through far entries only - and the image's own data,
; strings and scratch alike, read through `cs:`. Every routine here runs with
; the gfx lock HELD (sc_modcall's contract).

modc_e_sc:                      ; CPE_SC (SPEC.md 2.8.7): AH = the operation
%ifdef MOD_CACHE
    ; THE CORE'S SCRATCH, ZEROED ON EVERY ENTRY (SPEC.md 2.8.3): it lives in
    ; CTRL.DRV's bss tail (cps_scr, kernel.asm), past what a core-only read
    ; brings in, so on MOD_SETS's claim it is whatever the heap left there
    ; until this. A drop zeroes it too, so a kept copy of either row starts
    ; a gesture as a load did; no state in it outlives one operation - the
    ; drop that ends each MOD_SETS call always zeroed it
    push ax
    push cx
    push di
    push es
    PUSH_CSDATA
    pop es
    mov di, cps_scr
    mov cx, cps_scre - cps_scr
    xor al, al
    cld
    rep stosb
    pop es
    pop di
    pop cx
    pop ax
%endif
    push bp                     ; wm_cbd takes its routine in BP
    call .op                    ; ONE return address for every operation,
.out:                           ; which each reaches by a JUMP (driver size
    pop bp                      ; pass 2: a call and a jump an operation, -13)
    retf                        ; AL is the operation's answer (sc_m_add);
                                ; sc_modcall decides whether the image goes
.op:                            ; ...and AH counted down to the operation's
    or ah, ah                   ; ZF exactly as before: every body is entered
    jz sc_m_new                 ; with the registers it always had
    dec ah
    jz sc_m_move
    dec ah
    jz sc_m_del
    dec ah
    jz sc_m_add
    dec ah
    jz sc_m_pdel
    dec ah
    jz cp_vgc_force             ; SC_OP_VGC (SPEC.md 39.28)
    jmp sc_m_lnk                ; SC_OP_LNK (SPEC.md 26.10.4)

; sc_m_cold - call the kernel's cold routine at BP (wm_cbd), near from here:
; one far entry the kernel already has, where a resident stub per routine
; was four bytes each. sc_m_xor and sc_m_cmark are its two routines that
; four sites each named: the drag outline and a cell's mark
sc_m_xor:
    mov bp, fm_dgxor
    jmp short sc_m_cold
sc_m_cmark:
    mov bp, desk_cmark
sc_m_cold:
    call COLD_SEG:wm_cbd
sc_m_ret:                       ; ...and sc_m_new's early refusals' `ret`
    ret

; -----------------------------------------------------------------------------
; sc_m_new - SC_OP_NEW: a Disk window's entry dropped on the bare desktop
; in:  CX, DX = where the button was let go - fm_dgdrop's reading, taken
;      BEFORE this image was loaded: read here, after a floppy load, it was
;      wherever the hand had gone in the meantime, and the shortcut landed
;      there and not under the drop; and the drag's own state: [fm_dgwin]/
;      [fm_dgidx] the entry, [fcp_cb*] its identity (the Cut fm_drag armed,
;      which the caller has disarmed)
; out: nothing; a new shortcut on the nearest free cell and SYSTEM.CFG written,
;      or a toast saying why not
;
; THE RECORD IS FILLED BEFORE ANY I/O. dsk_ico is a shared scratch (disk.inc)
; and the claim may move across a mount, so the body is taken first and every
; access after the first far call re-reads [sc_seg] through sc_m_off.
; -----------------------------------------------------------------------------
sc_m_new:
    cmp dx, MBAR_H              ; not the bar, not the dock, not another
    jb sc_m_ret                     ; display: those are not the desktop, and a
    cmp dx, [vid_dock_y0]       ; drop there does what it always did -
    jae sc_m_ret                    ; nothing
    cmp cx, [vid_band_x0]
    jb sc_m_ret
    cmp cx, [vid_band_xe]
    jae sc_m_ret
    call sc_m_row               ; AL = a free zone - and CX/DX survive it:
    jc sc_m_ret                     ; sc_m_off, sc_m_kb and the toasts all bank
                                    ; them. ...and the user has been told why not
    CSDO mov [CSEG sc_mz], al
    mov bl, 0xFF                ; no row to leave out of the search
    call sc_m_cell              ; [cs:sc_bc] = the nearest free cell
    jc .noroom
    mov bx, [fm_dgwin]          ; the picture, out of the window the drag
    mov bp, fm_vp_set           ; began in - the one fm_drag's index is into
    call sc_m_cold
    mov ax, [fm_dgidx]
    mov bp, fmv_get_icon
    call sc_m_cold              ; dsk_ico = its 64-byte body
    call sc_m_offz
    call sc_m_kind
    mov [es:di+SC_R_KIND], al
    push di
    add di, SC_R_CAP            ; CAPTION, HEADER and BODY are contiguous, so
    cld                         ; the three copies run on
    mov si, fcp_cbname
    mov cx, SC_CAPMAX
    rep movsb                   ; the name, as the caption until 26.8.4 says
    mov ax, 1 | (16 << 8)       ; otherwise...
    stosw                       ; ...the record header...
    mov si, dsk_ico
    mov cx, 32
    rep movsw                   ; ...and the picture
    pop di
    mov al, [fcp_cbdrv]
    mov [es:di+SC_R_VOL], al    ; LIVE from here: nothing can paint it before
                                ; this returns, the lock being ours

    ; --- the path, and a package's own name: standing in the entry's folder -
    call sc_m_go
    jc .bad
    call sc_m_offz              ; (a mount may have moved the claim)
    add di, SC_R_PATH           ; dsk_path's leading `\` lands on the spare
    call sc_m_wpath             ; byte, and the field is the path BELOW THE
    jnc .path                   ; ROOT and the entry's name

    ; The refusals, HERE and not after the caption code: every jump to them is
    ; then short, and the caption falls into .done (kernel size pass 12, -11)
.bad:
                                ; the folder is gone or its path will not fit
    call sc_m_offz
    mov byte [es:di+SC_R_VOL], 0xFF
    call COLD_SEG:drvf_drv_vol_back
    mov si, sc_s_path
    jmp sc_m_say
.noroom:
    mov si, sc_s_room
    jmp sc_m_say

.path:
    call sc_m_offz
    cmp byte [es:di+SC_R_KIND], 1
    jne .capx
    mov si, fcp_cbname          ; a PACKAGE is captioned with its header name
    call COLD_SEG:dwf_dskw_stat ; when that fits the cell (SPEC.md 26.8.4):
    jc .stem                    ; one sector, inside a gesture that is about
    mov ax, bx                  ; to spend several on the write
    mov cx, 32
    mov bp, dsk_peek_x
    call sc_m_cold     ; ES:BX = the header, AX = what arrived
    jc .stem
    cmp ax, 32
    jb .stem
    cmp word [es:bx], 0x384F    ; 'O8': a package, and not a file that is
    jne .stem                   ; merely named like one
    lea si, [bx+16]
    xor cx, cx
.nlen:
    cmp byte [es:si], 0
    je .nend
    inc si
    inc cx
    cmp cx, 16
    jb .nlen
.nend:
    jcxz .stem
    cmp cx, SC_CAPMAX - 1
    ja .stem                    ; longer than the cell: the stem instead
    inc cx                      ; ...with its NUL
    lea si, [bx+16]
    push ds                     ; the kernel's DS, for after
    push es                     ; the header's segment
    call sc_m_offz              ; ES:DI = the record
    pop ds                      ; DS = the header's segment
    add di, SC_R_CAP
    rep movsb
    pop ds
    jmp short .capx
.stem:
                                ; the 8.3 name up to its dot - CALC.O88 is
    call sc_m_offz              ; CALC, which a desktop should say even where
    add di, SC_R_CAP            ; the Disk window's listing would not
.st:
    mov al, [es:di]
    or al, al
    jz .capx
    cmp al, '.'
    je .cut
    inc di
    jmp short .st
.cut:
    mov byte [es:di], 0
.capx:                          ; the caption is measured at paint, as every
.done:                          ; item's is (SPEC.md 26.9)
    call COLD_SEG:drvf_drv_vol_back
    mov bl, [cs:sc_mz]          ; its cell, PLACED, in the one table (SPEC.md
    xor bh, bh                  ; 26.9) - and posted, so ui_task paints it:
    jmp sc_m_move.place         ; shown there and placed there, sc_m_move's
                                ; own tail (kern_mega size pass 3: -15)

; -----------------------------------------------------------------------------
; sc_m_add - SC_OP_ADD: a PACKAGE's link, through OSAPI_DESK_ITEM (SPEC.md 26.9)
; in:  DX:CX = the caller's SC_REC record
; out: AL = its zone, or 0xFF refused (and said, where there is a sentence)
;
; THE RECORD IS HOSTILE: it is the caller's bytes. Both strings are
; terminated whatever it said, the kind is bounded, the picture's header is
; stamped, and a volume no row can have is refused - sc_open would otherwise
; walk a path on a drive that is not there, which says "not found", but the
; file would keep it for ever. +3 is stored as 0 unless the record is a Sticky App
; record, so no package's junk there can become the mark.
;
; A Sticky App RECORD (+3 = SC_STIK, SPEC.md 110.2) is ONE ROW PER WIDGET, by name: a
; marked row whose path ends in the same component is UPDATED in place when
; the volume or path differ - where it was last launched from wins - and is
; the answer with NOTHING WRITTEN when they do not, so a widget may register
; on every launch. It must be a package, it takes no cell ([desk_zslot] 0xFF)
; and a full desktop does not refuse it.
; -----------------------------------------------------------------------------
sc_m_add:
    push ds
    mov ds, dx
    mov bx, cx
    mov ax, [bx+SC_R_KIND]      ; AL = the kind, AH = the mark
    mov bl, [bx+SC_R_VOL]
    pop ds
    cmp ah, SC_NET
    je .net
    cmp ah, SC_STIK
    jne .new                    ; a link, as ever
    cmp al, 1
    jne .no                     ; a Sticky App that is not a package: refused, and
    cmp bl, DVOL_MAX            ; so is a volume nobody has - BEFORE any row
    jae .no                     ; is touched, since the update writes over one
    call sc_m_dfind             ; AL = the widget's row, by its name
    jc .new
    call sc_m_same
    je .ret                     ; the same place: its zone, nothing written
    CSDO mov [CSEG sc_mz], al    ; somewhere new: over that row, in place
    jmp short .copy
.net:                           ; A NETWORK LINK (SPEC.md 147.9) - a DRIVER's,
    CSDO mov byte [CSEG sc_mnet], 1 ; at its DRVV_READY: never saved, so
    cmp al, 1                   ; every attach adds it again. A package only
    jne .no
    call sc_m_dfind             ; ...and one that is already there IS the
    jnc .ret                    ; answer, nothing done (an attach after a
    call sc_m_nhere             ; detach-less reload, a second driver).
    jc .no                      ; Its file not on the BOOT volume - the 360KB
                                ; system disk carries no MUSWIRE.O88 - is no
                                ; icon and no word: nobody asked for it
.new:
    call sc_m_row               ; AL = a free zone, the claim grown if need be
    jc .no                      ; (DX:CX survives it, as sc_m_new says) - and
    CSDO mov [CSEG sc_mz], al    ; the user has been told why not
.copy:
    mov si, cx
    call sc_m_off               ; ES:DI = the row
    push ds
    mov ds, dx
    mov cx, SC_REC / 2
    cld
    rep movsw
    pop ds
    sub di, SC_REC
    mov word [es:di+SC_R_HDR], 1 | (16 << 8)    ; the picture's header is ours
    mov byte [es:di+SC_R_PATH+SC_PATHMAX-1], 0
    mov byte [es:di+SC_R_CAP+SC_CAPMAX-1], 0
    cmp byte [es:di+SC_R_KIND], 2
    ja .bad
    cmp byte [es:di+SC_R_VOL], DVOL_MAX
    jae .bad
    mov al, 0xFF                ; a Sticky App row: no cell, never shown
    mov ah, [es:di+SC_R_STIK]
    cmp ah, SC_STIK
    je .zs
    cmp ah, SC_NET              ; a NETWORK row keeps its mark (the boot
    jne .zmark                  ; reader drops it) and lives on the BOOT
    mov ah, [dsk_bootvol]       ; volume, whatever the record said - the
    mov [es:di+SC_R_VOL], ah    ; driver cannot know which that is
    jmp short .free
.zmark:
    mov byte [es:di+SC_R_STIK], 0    ; ...and nothing else may look like one
.free:
    mov bp, desk_free           ; a full desktop refuses, rather than keep
    call sc_m_cold              ; a link nobody can see
    jc .full
    mov al, [es:di+SC_R_SLOT]   ; THE CELL IT ASKED FOR, as a wish: the
.zs:                            ; reflow in sc_m_save gives it that cell if it
    mov bl, [cs:sc_mz]          ; can and the first free one if not (SPEC.md
    xor bh, bh                  ; 26.9) - DSL_NONE is "any"
    mov [bx+desk_zpin], al
    mov byte [bx+desk_zslot], DSL_NONE  ; ...not shown until it is granted
    push bx
    call sc_m_save              ; (a NETWORK row's only reflows: sc_mnet)
    pop ax                      ; AL = the zone
.ret:
    ret
.full:
    mov si, sc_s_room
    call sc_m_say
.bad:
                                ; the row back, unused
    call sc_m_offz
    mov byte [es:di+SC_R_VOL], 0xFF
.no:
    mov al, 0xFF
    ret

; sc_m_tail - ES:DI = a path (SC_PATHMAX at most) -> DI = its FINAL component,
; the byte after its last `\`, or the path itself when it has none
sc_m_tail:
    push ax
    push cx
    push si
    mov si, di
    mov cx, SC_PATHMAX
.t:
    mov al, [es:di]
    inc di
    or al, al
    jz .e
    cmp al, '\'
    jne .c
    mov si, di                  ; past the separator
.c:
    loop .t
.e:
    mov di, si
    pop si
    pop cx
    pop ax
    ret

; sc_m_nhere - a NETWORK record's file: is it on the BOOT volume? (SPEC.md
; 147.9) in: DX:CX = the record; out: CF = 0 it is, CF = 1 it is not or there
; is no readable boot volume - the user's volume put back either way. Keeps
; CX, DX; clobbers AX, BX, SI, DI, ES. sc_walk's descent, asking dskw_stat
; and opening nothing: the 360KB system disk has no SYSTEM\MUSWIRE.O88, and
; an icon that could only answer "not found" is worse than none
sc_m_nhere:
    push cx
    push dx                     ; the record's segment: dskw_stat spends DX
    call COLD_SEG:drvf_drv_vol_bank
    mov es, dx                  ; ES:DI = the record's path, banked across
    mov di, cx                  ; each far call below
    add di, SC_R_PATH
    xor bx, bx                  ; the volume's ROOT first
    CLU_HI0R bx
.dir:
    mov al, [dsk_bootvol]
    push es
    call COLD_SEG:dskf_dsk_goto ; CF = no disk, or no such folder
    pop es
    jc .out
    mov si, assoc_doc
    mov cx, SC_CAPMAX
.cc:
    mov al, [es:di]
    inc di
    cmp al, '\'
    je .sep
    mov [si], al
    inc si
    or al, al
    loopnz .cc
    jnz .nf                     ; 13 characters and no end: no 8.3 name
    xor di, di                  ; the END: this component is the entry
    jmp short .stat
.sep:
    mov byte [si], 0
.stat:
    mov si, assoc_doc
    push es
    call COLD_SEG:dwf_dskw_stat ; AL = attribute, BX = first cluster
    pop es
    jc .out
    test al, 0x10
    jz .file
    or di, di
    jnz .dir                    ; a folder on the way: into it
.nf:
    stc                         ; the entry is a folder, or a component is
    jmp short .out              ; not there
.file:
    or di, di                   ; a FILE where a folder was is not it either;
    jnz .nf                     ; `or` leaves CF = 0 for the one that is
.out:
    call COLD_SEG:drvf_drv_vol_back ; (keeps CF)
    pop dx
    pop cx
    ret

; sc_m_dfind - the live Sticky App row whose path ENDS like the record's (SPEC.md
; 110.2): in DX:CX = the record; out CF = 0 AL = its zone, CF = 1 none.
; Clobbers AH, BH, SI, DI, BP, ES. A zone does not survive a boot (ovl_sc_load
; compacts the rows), a widget's NAME does
sc_m_dfind:
    mov es, dx
    mov di, cx
    mov bh, [es:di+SC_R_STIK]   ; THE RECORD'S MARK: a Sticky App's row or a
    add di, SC_R_PATH           ; network one (SPEC.md 147.9), never the other
    call sc_m_tail
    mov bp, di                  ; BP = the record's final component
    mov al, DESK_SC0
.s:
    mov ah, al
    sub ah, DESK_SC0
    cmp ah, [sc_nrows]
    jae .none
    call sc_m_off               ; ES:DI = the row, AX kept
    cmp byte [es:di+SC_R_VOL], 0xFF
    je .nx
    cmp [es:di+SC_R_STIK], bh
    jne .nx
    add di, SC_R_PATH
    call sc_m_tail
    mov si, bp
    push ds
    mov ds, dx
    cld
.cmp:
    mov ah, [si]                ; bounded by the ROW's, which the kernel has
    cmpsb                       ; terminated: the record's stops at the first
    jne .ne                     ; byte that differs from it
    or ah, ah
    jnz .cmp                    ; equal through the NUL: ZF = 1, CF = 0
.ne:
    pop ds                      ; `pop` writes no flag
    je .got
.nx:
    inc ax
    jmp short .s
.none:
    stc
.got:
    ret

; sc_m_same - is zone AL's row the record's volume and path? in AL = the
; zone, DX:CX = the record; out ZF = 1 it is. AL, CX, DI kept; clobbers AH,
; SI, ES. The path to its NUL, or the last byte a row keeps
sc_m_same:
    push cx
    push di
    call sc_m_off               ; ES:DI = the row; AL is kept
    push ds
    mov ds, dx
    mov si, cx                  ; DS:SI = the caller's record
    mov ah, [si+SC_R_VOL]
    cmp ah, [es:di+SC_R_VOL]
    jne .ne
    mov cx, SC_PATHMAX - 1      ; the row's own path ends by here
.c:
    mov ah, [si+SC_R_PATH]
    cmp ah, [es:di+SC_R_PATH]
    jne .ne
    inc si
    inc di
    or ah, ah
    loopnz .c                   ; to the NUL, or the last byte a row keeps
    xor cx, cx                  ; ZF = 1: either way, the same path
.ne:
    pop ds                      ; no `pop` writes a flag
    pop di
    pop cx
    ret

; -----------------------------------------------------------------------------
; sc_m_lnk - SC_OP_LNK: a Disk window's entry Alt-dropped on a Disk window
; in:  AL = the destination's volume, DX = its folder's first cluster (the
;      folder under the drop, fm_dgdrop's own reading), and on kern_mega CX
;      its high word (SPEC.md 19.12.3); the drag's [fcp_cb*]
;      = the entry (the Cut fm_drag armed, which the caller has disarmed)
; out: nothing; <STEM>.LNK written there and every Disk window owed the new
;      listing, or the reason it was not, said
;
; THE RECORD IS sc_m_new's, MINUS THE PICTURE: the entry's volume, kind and
; path below the root, composed in cpc_buf - the settings file's buffer, which
; nothing else holds while a gesture runs - and written as one 50-byte file.
; The volume is the ENTRY's, absolute: a link Alt-dropped from B: into A: names
; B:, which is what the hand meant. LNK_SELF is for a link written by a
; program about its own disk (SPEC.md 26.10.6). A link to a link is written as
; one: lnk_open's depth guard is what bounds the chain, not a refusal here.
; -----------------------------------------------------------------------------
sc_m_lnk:
    push ax                     ; the destination, for after the path
    push dx
%ifdef OS88_FAT32
    push cx                     ; ...whole: sc_m_go and the path's walk both
%endif                          ; rewrite [dsk_ch] (SPEC.md 19.12.3)
    call sc_m_go                ; ...standing in the ENTRY's folder
    jc .nopath
    push ds                     ; THE LINK'S NAME, the entry's stem and .LNK,
    pop es                      ; into assoc_doc: a name is read through DS
    mov si, fcp_cbname
    mov di, assoc_doc
    mov cx, 8
.st:
    mov al, [si]
    cmp al, '.'
    je .ext
    or al, al
    je .ext
    stosb
    inc si
    loop .st
.ext:
    mov ax, '.L'
    stosw
    mov ax, 'NK'
    stosw
    xor al, al
    stosb
    PUSH_CSDATA                 ; ...and the RECORD in the image, ES = CS from
    pop es                      ; here to the write (its DATA segment)
    CPOFF cpc_buf + LNK_PATH, di ; the field ZEROED first, AL still 0: the
    mov cx, SC_PATHMAX          ; buffer is the settings file's and never
    rep stosb                   ; cleared, and a byte after the path's NUL is
    sub di, SC_PATHMAX          ; a PARAMETER (SPEC.md 26.10.7), which this
                                ; writes none of
    call sc_m_wpath             ; the path, sc_m_new's: dsk_path's leading
                                ; `\` lands on the kind byte, written after it
    jc .nopath
    CPOFF cpc_buf, di           ; (CPOFF - the pointer is the IMAGE's,
                                ; ES = CS, and os88ovlchk is told so)
    mov ax, 'LK'
    stosw
    mov al, LNK_V
    stosb
    mov al, [fcp_cbdrv]
    stosb                       ; LNK_VOL...
    call sc_m_kind
    stosb                       ; ...and LNK_KIND
%ifdef OS88_FAT32
    pop cx                      ; (its high word)
%endif
    pop bx                      ; the destination's folder...
    pop ax                      ; ...and volume
    cmp al, [fcp_cbdrv]         ; A LINK OVER ITS OWN SOURCE: FOO.LNK dropped
    jne .other                  ; into its own folder would be rewritten as a
    cmp bx, [fcp_cbcwd]         ; link to itself, and what it named is lost
    jne .other
%ifdef OS88_FAT32
    cmp cx, [fcp_cbcwh]
    jne .other
%endif
    mov si, fcp_cbname
    mov di, assoc_doc
.same:
    mov ah, [si]                ; AH: AL is still the volume
    cmp ah, [di]
    jne .other
    inc si
    inc di
    or ah, ah
    jnz .same
    call COLD_SEG:drvf_drv_vol_back
    mov si, sc_s_self
    jmp sc_m_say
.other:
    mov [fcp_ddrv], al          ; fmv_reload_all's question: which volumes
%ifdef OS88_FAT32
    mov [dsk_ch], cx            ; BX:[dsk_ch], the destination whole
%endif
    call COLD_SEG:dskf_dsk_goto ; changed
    jc .err
    CPOFF cpc_buf, bx           ; ES = CS still: dsk_goto writes AX alone
    mov cx, LNK_SIZE
    xor dx, dx
    mov si, assoc_doc
    call COLD_SEG:dwf_dskw_write    ; an existing one of that name is replaced
    jc .err
    xor ax, ax                  ; FCPS_DONE
    jmp short .res
.nopath:
    pop ax
    pop ax
%ifdef OS88_FAT32
    pop ax
%endif
    call COLD_SEG:drvf_drv_vol_back
    mov si, sc_s_path
    jmp sc_m_say
.err:
    mov [fcp_err], ax
    mov al, FCPS_ERR
.res:
    call COLD_SEG:drvf_drv_vol_back
    push ax
    mov bx, [fm_dgwin]          ; the result is said on the window the drag
    mov bp, fm_vp_set           ; began in, as a paste's is
    call sc_m_cold
    pop ax
    mov bp, fm_paste_res        ; ...which re-lists and repaints what changed
    jmp sc_m_cold

; sc_m_kind - AL = the dragged entry's kind, [fcp_cbtype] bounded to 2 (SPEC.md
; 26.8.1): 0 document, 1 package, 2 folder - and the shortcut and the link
; both store it. Clobbers flags
sc_m_kind:
    mov al, [fcp_cbtype]
    cmp al, 2
    jbe .k
    mov al, 2
.k:
    ret

; sc_m_go - bank the volume and stand in the dragged entry's folder ([fcp_cb*]),
; the first half of the path a shortcut and a link both record (SPEC.md 26.8.1,
; 26.10.4). out: CF = 1 its folder is gone - the volume banked either way, so
; the caller puts it back; clobbers AX, BX, flags
sc_m_go:
    call COLD_SEG:drvf_drv_vol_bank
%ifdef OS88_FAT32
    mov ax, [fcp_cbcwh]         ; BX:[dsk_ch] (SPEC.md 19.12.3), the high
    mov [dsk_ch], ax            ; word through AX before AL: dsk_goto reads
%endif                          ; no AH (kern_mega size pass 3)
    mov al, [fcp_cbdrv]
    mov bx, [fcp_cbcwd]
    call COLD_SEG:dskf_dsk_goto
    ret

; sc_m_wpath - ...and the second: ES:DI = the 45-byte path field, standing in
; the entry's folder (sc_m_go) -> the path BELOW THE ROOT and the entry's name,
; `APPS\CALC.O88`, NUL. It starts ONE BEFORE THE FIELD, so dsk_path's leading
; `\` lands on the byte in front, which the caller writes after. The folder's
; REAL path, which a window's FS_PATH is not when it was opened part-way down
; (it records navigation). out: CF = 1 it will not fit; clobbers AX, CX, SI,
; DI, flags
sc_m_wpath:
    dec di
    mov cx, SC_PATHMAX + 1 - SC_CAPMAX
    call COLD_SEG:dsk_path_x
    jc .r
    add di, cx                  ; CX = the path's length, so ES:DI = its NUL -
    cmp cx, 1                   ; and the root answers `\`, which is no folder
    je .nm                      ; at all (CF = 0 out of either compare)
    mov byte [es:di], '\'
    inc di
.nm:
    cld
    mov si, fcp_cbname
    mov cx, SC_CAPMAX
    rep movsb                   ; `APPS\CALC.O88` (SPEC.md 26.8.1)
.r:
    ret

; sc_m_mem - the table's claims, one door: AX = KB (0 = free the claim at DX),
; DX = the claim (0 = a new one), CX = a new claim's relocation proc (0 = pin
; it). CF = 0 and DX = the claim now; CF = 1 refused, the old one as it was.
sc_m_mem:
    push ax
    push bx
    push bp
    mov bx, MEM_K_SC
    or ax, ax
    jz .free
    or dx, dx
    jnz .regrow
    call COLD_SEG:mmf_mem_claim
    jc .out
    jcxz .out                   ; CF is the claim's 0: a pinned claim
    mov ax, cx
    call COLD_SEG:mmf_mem_movable   ; a refusal only PINS it
    clc
    jmp short .out
.regrow:
    mov bp, mem_regrow
    call sc_m_cold
    jmp short .out
.free:
    call COLD_SEG:mmf_mem_free
.out:
    pop bp
    pop bx
    pop ax
    ret

; sc_m_say - toast one of THIS image's strings, at CS:SI - in ctrl.inc now,
; beside cp_toast, its twin for a line in KERNEL_SEG (CTRL.DRV size pass 1)

; sc_m_offz - sc_m_off of the zone in [cs:sc_mz], which is what seven sites
;             loaded into AL first (CTRL.DRV size pass 1); out: AL = it too
; sc_m_off - AL = a zone -> ES:DI = its record. Preserves AX.
sc_m_offz:
    mov al, [cs:sc_mz]
sc_m_off:
    push ax
    sub al, DESK_SC0
    mov ah, SC_REC
    mul ah
    mov di, ax
    mov es, [sc_seg]
    pop ax
    ret

; sc_m_save - SYSTEM.CFG, NOW: a shortcut is meant to survive a power-off, so
; it does not wait for the panel to close. cp_flush_cfg is the panel's own
; spend, the core's half of it - it writes, says so, and keeps [cp_wdirty] on
; a failure so the next close or Restart tries again (SPEC.md 59.6).
sc_m_save:
    mov bp, desk_reflow
    call sc_m_cold ; ...after the flowing items pack round what
    cmp byte [cs:sc_mnet], 0    ; ...and a NETWORK row's add or remove stops
    jne sc_m_ret                ; there (SPEC.md 147.9): SYSTEM.CFG never
                                ; carries one, so nothing is written for it
    mov byte [cp_wdirty], 1     ; changed (SPEC.md 26.9)
    jmp cp_flush_cfg

; -----------------------------------------------------------------------------
; sc_m_kb - the table's claim, to AL KB (0 = none), with its bookkeeping
; out: CF = 0 [sc_seg]/[sc_nrows] describe it and the rows a grow added are
;      marked free; CF = 1 refused, nothing changed
; -----------------------------------------------------------------------------
sc_m_kb:
    call kentm_si               ; AX..SI, DI and ES: kretm_di's frame below
    push di                     ; (-5 with the dead clc, size pass vsp1)
    push es
    xor ah, ah
    mov dx, [sc_seg]
    mov cx, sc_reloc            ; a NEW claim moves with its proc
    call sc_m_mem      
    jc .out
    or ax, ax
    jnz .live
    xor dx, dx                  ; freed
.live:
    mov [sc_seg], dx
    mov cl, 3
    shl ax, cl                  ; the rows it holds...
    cmp ax, SC_MAX
    jbe .cap
    mov al, SC_MAX              ; ...and never more than SC_MAX
.cap:
    mov ch, [sc_nrows]          ; CH = the first row a grow adds
    mov [sc_nrows], al
.mark:
    cmp ch, al
    jae .ok
    push ax
    mov al, ch
    add al, DESK_SC0
    call sc_m_off
    mov byte [es:di+SC_R_VOL], 0xFF
    pop ax
    inc ch
    jmp short .mark
.ok:                            ; (only `jae` comes here: CF = 0 already)
.out:
    pop es
    jmp kretm_di

; -----------------------------------------------------------------------------
; sc_m_row - a free record, growing the claim a KB if every row is taken
; out: CF = 0 and AL = its zone; CF = 1 refused, and said
; -----------------------------------------------------------------------------
sc_m_row:
    mov al, DESK_SC0
.s:
    mov ah, al
    sub ah, DESK_SC0
    cmp ah, [sc_nrows]
    jae .grow
    call sc_m_off
    cmp byte [es:di+SC_R_VOL], 0xFF
    je .got                     ; equal: CF is already 0
    inc ax
    jmp short .s
.grow:
    cmp ah, SC_MAX
    jae .full
    push ax
    mov al, ah
    shr al, 1
    shr al, 1
    shr al, 1
    inc ax                      ; a KB more than the rows in use need
    call sc_m_kb
    pop ax
    jnc .s
    mov si, fm_s_nomem          ; the Disk window's own words
    call cp_toast
    stc
    ret
.full:
    mov si, sc_s_many
    call sc_m_say
    stc
.got:
    ret

; -----------------------------------------------------------------------------
; sc_m_cell - the free cell NEAREST a point (SPEC.md 26.9)
; in:  CX, DX = the point; BL = a zone to treat as absent (its own cell is
;      free to it, which is what a move wants), 0xFF for none
; out: CF = 0 and [cs:sc_bc] = the cell; CF = 1 every cell is taken
; clobbers: AX, BX, CX, DX, flags
;
; Nearest by the cell's CENTRE, in city-block pixels: the user never has to
; aim at an edge, and a drop on a taken cell lands beside it. A cell a FLOWING
; drive is in is taken, like any other: the drive does not get pushed out of
; the way, it packs round whatever lands next to it.
; -----------------------------------------------------------------------------
sc_m_cell:
    CSDO_ON
    mov [CSEG sc_px], cx
    mov [CSEG sc_py], dx
    mov [CSEG sc_ex], bl
    mov word [CSEG sc_best], 0xFFFF
    CSDO_OFF
    xor bx, bx                  ; BL = the cell
.cell:
    cmp bl, [desk_ncell]
    jae .end
    mov al, bl
    mov bp, desk_owner
    call sc_m_cold    ; CF = 1 free, else AH = the zone in it
    jc .free
    cmp ah, [cs:sc_ex]
    jne .next
.free:
    mov al, bl
    mov bp, desk_cell_xy
    call sc_m_cold    ; AX = left, DX = top
    add ax, DESK_CW / 2
    sub ax, [cs:sc_px]
    jns .xa
    neg ax
.xa:
    xchg ax, dx                 ; DX = the x distance, AX = the top
    mov cx, [desk_zh1]
    shr cx, 1
    add ax, cx
    sub ax, [cs:sc_py]
    jns .ya
    neg ax
.ya:
    add ax, dx
    cmp ax, [cs:sc_best]
    jae .next
    CSDO_ON
    mov [CSEG sc_best], ax
    mov [CSEG sc_bc], bl
    CSDO_OFF
.next:
    inc bx
    jmp .cell                   ; (short where it reaches: kern_mega's CSDO
.end:                           ; is longer)
    cmp word [cs:sc_best], 0xFFFF   ; CF = 1: a cell was found...
    cmc                         ; ...so CF = 1 when none was (driver size
    ret                         ; pass 2: -4, the same flags both ways)

; -----------------------------------------------------------------------------
; sc_m_move - SC_OP_MOVE: ANY item dragged past the threshold (SPEC.md 26.9.5)
; in:  AL = its zone; the button still down
;
; fm_drag's tracking loop and its outline (fm_dgxor), the outline erased
; before the lock may drop, and the drop going to the nearest free cell under
; the pointer - its own cell counting as free, so a short drag stays put.
; -----------------------------------------------------------------------------
sc_m_move:
    CSDO mov [CSEG sc_mz], al
    mov bp, fm_dgmove
    call sc_m_cold
    call sc_m_xor    ; the outline is up from here on
.track:
    mov di, ui_ev               ; THE RELEASE IS AN EVENT, and the mouse ISR
    KDOOR evq_mup               ; queued it with the point it happened at -
    jnc .drop                   ; which matters most HERE, because the hand
                                ; drags WHILE this image is read off the
                                ; floppy and has often let go before the
                                ; first pass of this loop (fm_drag's .track
                                ; drains the same way, wake bookkeeping and
                                ; all, SPEC.md 74.1.1)
    test byte [mouse_btn], 1    ; ...and the level, should the event have
    jnz .held                   ; been lost: then the pointer NOW is all
    mov ax, [mouse_x]           ; there is
    mov [ui_ev+EV_A], ax
    mov ax, [mouse_y]
    mov [ui_ev+EV_B], ax
    jmp short .drop
.held:
    call sc_m_xor    ; erase at the old place...
    call KERNEL_SEG:cw_gfx_unlock   ; ...and only then may the lock drop
    call KERNEL_SEG:cw_task_yield
    call KERNEL_SEG:cw_gfx_lock
    mov bp, fm_dgmove
    call sc_m_cold
    call sc_m_xor
    mov ax, [ticks]             ; held with the outline lit (fm_drag's linger)
.l:
    call KERNEL_SEG:cw_task_yield
    cmp ax, [ticks]
    je .l
    jmp short .track
.drop:
    call sc_m_xor
    mov cx, [ui_ev+EV_A]        ; WHERE IT WAS LET GO, not where the pointer
    mov dx, [ui_ev+EV_B]        ; has wandered since (SPEC.md 26.9.5)
    mov bl, [cs:sc_mz]          ; its own cell is free to it
    call sc_m_cell
    jc .ret
    mov bl, [cs:sc_mz]
    xor bh, bh
    mov al, [bx+desk_zslot]
    cmp al, [cs:sc_bc]
    je .ret                     ; it went nowhere: nothing to write
    call sc_m_cmark    ; the old cell, bare desktop or the next
.place:                         ; (sc_m_new's tail too, BX = the zone)
    mov al, [cs:sc_bc]          ; drive to pack into it...
    call sc_m_cmark    ; ...and the new one
    mov [bx+desk_zslot], al     ; PLACED, whatever it is: a drive dragged is
    mov [bx+desk_zpin], al      ; where the user put it (SPEC.md 26.9)
    jmp sc_m_save
.ret:
    ret

; -----------------------------------------------------------------------------
; sc_m_pdel - SC_OP_PDEL: a PACKAGE's OSAPI_DESK_ITEM remove (SPEC.md 26.9.6)
; in:  DX:CX = the caller's SC_REC record - and nothing else: the record IS
;      the name (ABI-BREAK-LIST C10, kernel size pass 19)
; out: AL = 0 removed, 0xFF refused
;
; A ZONE IS NOT AN IDENTITY: the row a user's Delete frees is the next one a
; drag-out gets, and the boot reader compacts them. So the remove names the
; LINK - the first row whose volume and path are the record's. A Sticky App
; record (+3 = SC_STIK) is found by its path's FINAL component among the
; Sticky App rows (SPEC.md 110.2), then held to the same check. It took the
; zone the add answered in AH until pass 19, which named nothing the record
; did not and cost WIN16 a sixteen-zone probe loop to find its own link.
;
; NOT THE SYSTEM DISK IN A: IS A REFUSAL, asked BEFORE anything is removed
; (SPEC.md 110.5). The remove used to be refused there by the core's own
; load - no CTRL.DRV to read - and a Sticky App's close declines once on
; that, so the user can put the disk back. Since SPEC.md 2.8.3 keeps the
; core, the remove would be served from memory, take the row out of the
; table and leave it on the system disk for the save that cannot land: the
; widget closed and came back at the next boot. So the volume is identified
; first, as the writer does it (KERNEL.SYS in the root, cpc_save), and a
; refusal says the writer's own verdict - 'Not Saved: No Sys in A:'.
; -----------------------------------------------------------------------------
sc_m_pdel:
    mov es, dx
    mov di, cx
    cmp byte [es:di+SC_R_STIK], SC_NET
    jne .pd                     ; A NETWORK row's remove (SPEC.md 147.9): by
    CSDO mov byte [CSEG sc_mnet], 1 ; its name, as a Sticky App's, and with
    call sc_m_dfind             ; no system-disk question and no save - the
    jnc sc_m_del                ; row was never written. Its volume is the
    jmp short .no               ; boot volume's, not the record's
.pd:
    push bx
    push cx
    push dx
    call COLD_SEG:drvf_drv_vol_bank   ; the BOOT VOLUME, as cpc_save asks it
    call COLD_SEG:drvf_drv_mounted
    jc .home
    CPSTAGE cpc_sysname
    call COLD_SEG:dwf_dskw_stat ; CF = 1: a disk, but not the system one
.home:
    call COLD_SEG:drvf_drv_vol_back   ; (keeps CF)
    pop dx
    pop cx
    pop bx
    jnc .sys
    call .say
    jmp short .no
.say:                           ; cp_flush_x's own verdict, [cp_dsave] = 1,
    push ax                     ; in its frame: its kretm_cx is our ret
    push bx
    push cx
    mov bl, 1
    jmp cp_flush_x.have
.sys:
    mov es, dx
    mov di, cx
    cmp byte [es:di+SC_R_STIK], SC_STIK
    jne .scan                   ; a Sticky App's remove is BY NAME (110.2):
    call sc_m_dfind             ; its zone is found, then the same check as
    jc .no                      ; any remove
    call sc_m_same
    je sc_m_del
.no:
    mov al, 0xFF
    ret
.scan:
    mov al, DESK_SC0
.z:
    mov ah, al
    sub ah, DESK_SC0
    cmp ah, [sc_nrows]
    jae .no
    call sc_m_same              ; AL kept
    je sc_m_del
    inc ax
    jmp short .z

; -----------------------------------------------------------------------------
; sc_m_del - SC_OP_DEL: Remove Shortcut from any of its three routes, and a
;            package's OSAPI_DESK_ITEM remove (sc_m_pdel's, once it matched)
; in:  AL = its zone
; out: AL = 0 removed, 0xFF there was no link in it (only sc_m_pdel reads it)
;
; The claim gives back a KB once the rows above the highest one in use fill
; it, and goes altogether with the last - so a machine whose user removed
; every shortcut holds nothing for them.
; -----------------------------------------------------------------------------
sc_m_del:
    mov ah, al                  ; THE ROUTES DO NOT CHECK, this does: the
    sub ah, DESK_SC0            ; Delete key and the menu hand over whatever
    cmp ah, [sc_nrows]          ; the desktop's selection is, a drive's zone
    jae .ret                    ; and "none" (0xFF) included
    call sc_m_off
    cmp byte [es:di+SC_R_VOL], 0xFF
    je .ret
    mov byte [es:di+SC_R_VOL], 0xFF
    cmp al, [desk_sel]
    jne .ns
    mov byte [desk_sel], 0xFF
    mov word [menu_items_file+2], sc_s_remx ; ...and Remove Shortcut greys
.ns:
    mov bl, al                  ; its cell goes, and is posted bare (SPEC.md
    xor bh, bh                  ; 26.9)
    mov al, DSL_NONE
    mov [bx+desk_zpin], al
    xchg al, [bx+desk_zslot]
    call sc_m_cmark             ; (desk_cmark passes over DSL_NONE)
.kbz:
    mov cl, [sc_nrows]          ; the highest row still in use decides the KB
.h:
    or cl, cl
    jz .kb
    dec cl
    mov al, cl
    add al, DESK_SC0
    call sc_m_off
    cmp byte [es:di+SC_R_VOL], 0xFF
    je .h
    inc cx                      ; CL = the rows still needed
.kb:
    mov al, cl
    call .kb8
    mov ah, al
    mov al, [sc_nrows]
    call .kb8
    cmp ah, al
    jae .save
    mov al, ah
    call sc_m_kb
.save:
    call sc_m_save
    xor al, al                  ; removed, whatever the write said: the
    ret                         ; desktop has it no more (SPEC.md 59.6)
.ret:
    mov al, 0xFF
    ret
.kb8:                           ; AL rows -> AL KB
    add al, SC_PERKB - 1
    shr al, 1
    shr al, 1
    shr al, 1
    ret

; -----------------------------------------------------------------------------
; sc_m_ser - the shortcut TRAILER, after cpc_ser's terminator (SPEC.md 26.8.6)
; in:  ES:BX = the settings cpc_ser just built (CTRL.DRV's own buffer), CX =
;      their length
; out: CF = 0 and ES:BX, CX = what to WRITE - unchanged when there are no
;      shortcuts and no PLACED drive, else a claim of its own holding the
;      settings, the live rows verbatim and compacted, DESK_SC0 bytes of the
;      placed drives' and service item's cells (SPEC.md 26.9), and a 4-byte
;      footer: 'SC', its version and the count. CF = 1: there was something to
;      keep and no room to compose it
; clobbers: ES, BX, CX (the outputs), flags
;
; The footer is read from the END, so the boot reader needs no walk of the
; records above it. NOTHING PLACED, NO TRAILER: the file is then byte for byte
; what it was before this feature - the "costs nothing in the file when there
; is none" the ask set.
;
; A CLAIM OF ITS OWN, PINNED, for the length of the write: CTRL.DRV's bss is
; the SYSTEM.CFG buffer alone (kernel.asm's MODC_BSS), two KB of rows would be
; two KB more of every CTRL.DRV claim, and a buffer the write is reading must
; not be moved by a compaction the write itself triggers. sc_m_serx gives it
; back.
; -----------------------------------------------------------------------------
sc_m_ser:
    CSDO mov word [CSEG sc_tseg], 0
    push ax
    push dx
    push si
    push di
    push es
    xor dl, dl                  ; DL = the live rows
    mov dh, [sc_nrows]
    mov al, DESK_SC0
    or dh, dh
    jz .none
.c:
    call sc_m_off
    cmp byte [es:di+SC_R_VOL], 0xFF
    je .cn
    push bx                     ; the PLACED cell into the row: the FILE's
    mov bl, al                  ; copy of where it is (SPEC.md 26.9, 26.8.6)
    xor bh, bh
    mov ah, [bx+desk_zpin]
    mov [es:di+SC_R_SLOT], ah
    pop bx
    inc dx
.cn:
    inc ax
    dec dh
    jnz .c
.none:
    pop es
    CSDO mov [CSEG sc_tcnt], dl
    or dl, dl
    jnz .go
    push cx                     ; no shortcut - but a PLACED drive is kept
    mov si, desk_zpin           ; the same way
    mov cx, DESK_SC0
    cld
.anyp:
    mov al, [si]                ; the KERNEL's table, through DS
    inc si
    cmp al, DSL_NONE
    jne .anyy
    loop .anyp
    pop cx
    jmp .plain                  ; nothing placed at all
.anyy:
    pop cx
.go:
    mov al, dl
    mov ah, SC_REC + 1          ; a row, and its 'DZ' cell
    mul ah
    add ax, cx
    add ax, SC_SXFIX + DESK_SC0 + 4 + 1023
    push cx
    mov cl, 10
    shr ax, cl                  ; the KB the whole file needs
    xor cx, cx                  ; PINNED
    xor dx, dx
    call sc_m_mem            ; DX = the claim
    pop cx
    jc .out                     ; CF = 1: the caller refuses the write
    CSDO mov [CSEG sc_tseg], dx
    push ds
    push es
    pop ds                      ; DS = the settings' segment
    mov es, dx
    mov si, bx
    xor di, di
    cld
    rep movsb                   ; the settings...
    pop ds
    mov ax, 'DZ'                ; ...THE SX BLOCK (SPEC.md 26.8.6.1), which a
    stosw                       ; v2 kernel never reads: every placed cell as
    mov al, SC_DZVER            ; a whole byte - the table zones', verbatim...
    stosb
    mov al, [cs:sc_tcnt]
    add al, DESK_SC0
    stosb
    mov si, desk_zpin
    mov cx, DESK_SC0
    rep movsb
    mov bx, di                  ; ...each row's, written below as it goes...
    mov al, [cs:sc_tcnt]
    cbw
    add di, ax
    add ax, SC_SXHDR + DESK_SC0
    stosw                       ; ...and the tail: the records' length, 'SX'
    mov ax, 'SX'
    stosw
    mov ax, [sc_seg]
    mov dh, [sc_nrows]
    or dh, dh
    jz .rows                    ; no claim at all: only placed drives
    push ds
    mov ds, ax                  ; DS = the table: no kernel word below
    xor si, si
.r:
    cmp byte [si+SC_R_VOL], 0xFF
    je .skip
    mov cx, SC_REC
    rep movsb                   ; ...the rows, their cell a v2 byte...
    mov al, [es:di-SC_REC+SC_R_SLOT]
    mov [es:bx], al             ; (the whole byte, into 'DZ')
    inc bx
    call .v2
    mov [es:di-SC_REC+SC_R_SLOT], al
    jmp short .nx
.skip:
    add si, SC_REC
.nx:
    dec dh
    jnz .r
    pop ds
.rows:
    mov si, desk_zpin           ; ...the placed drives' cells as v2 bytes:
    mov cx, DESK_SC0            ; DSL_NONE for any that flows...
.pin:
    mov al, [si]                ; (the KERNEL's table, through DS)
    inc si
    call .v2
    stosb
    loop .pin
    mov ax, 'SC'                ; ...and the footer, version 2 for ever
    stosw
    mov al, SC_VER
    stosb
    mov al, [cs:sc_tcnt]
    stosb
    mov cx, di
    xor bx, bx                  ; ES:BX = the claim, CX = the file
.plain:
    clc
.out:
    pop di
    pop si
    pop dx
    pop ax
    ret

; .v2 - cell AL as a v2 trailer byte: SC_V2PIN over a cell below SC_V2MAX,
; else DSL_NONE - which a v2 kernel flows to its first free cell, the cell
; itself riding in 'DZ' (SPEC.md 26.8.6.1). Clobbers AL.
.v2:
    cmp al, SC_V2MAX
    jae .v2n
    or al, SC_V2PIN
    ret
.v2n:
    mov al, DSL_NONE
    ret

; sc_m_serx - give sc_m_ser's claim back. CF and AX survive: the write's
; answer is in them.
sc_m_serx:
    pushf
    push ax
    push dx
    mov dx, [cs:sc_tseg]
    or dx, dx
    jz .out
    xor ax, ax
    call sc_m_mem      
.out:
    pop dx
    pop ax
    popf
    ret

TOASTSTR sc_s_room, 'No room on the desktop' ; the image's own strings: a toast
TOASTSTR sc_s_many, 'Too many shortcuts'    ; copies, and these cost the
TOASTSTR sc_s_path, 'Path too long'         ; kernel nothing (SPEC.md 2.8)
TOASTSTR sc_s_self, 'Cannot replace itself'

; =============================================================================
B3SECT                          ; the BOOT half (SPEC.md 2.5.1): runs once,
; =============================================================================
; from ovc_load, and costs no resident byte and no disk read - it rides
; `.boot3`, KERNEL.SYS's tail, beside its one caller since BOOT3-PLAN wave 2
; (the fixed blob before that, docs/plans/completed/DESKTOP-SHORTCUTS-PLAN.md
; 3.1). ovc_buf, which the copy below writes through CS, is `.boot3`'s too.

; ovl_sc_load's EXITS, AHEAD OF ITS ENTRY. Behind the body they were ~250
; bytes past its six early refusals, so each assembled as a 5-byte jcc-over-
; jmp-near pair - 18 bytes of a blob that had ONE left on kern_big and was
; over on kern_emu and BOOTMARK=1 (SPEC.md 2.5.3.3). Here every one is short.
ovl_sc_drop:
    call ovl_sc_free
ovl_sc_plain:
    stc
ovl_sc_out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret
ovl_sc_free:
    mov dx, [sc_seg]
    mov bx, MEM_K_SC
    call COLD_SEG:mmf_mem_free
    xor ax, ax
    mov [sc_seg], ax
    mov [sc_nrows], al
    ret

; -----------------------------------------------------------------------------
; ovl_sc_load - SYSTEM.CFG, when it carries shortcuts (SPEC.md 26.8.6)
; in:  the boot volume mounted at its root; ovc_load's read set up in BX, CX,
;      DX, SI and ES - all preserved, so a refusal falls through into it
; out: CF = 0: the file was read whole into the shortcut claim, its settings
;      head staged in ovc_buf and AX = that head's length; the rows, if a
;      valid trailer carried any, at the claim's base. CF = 1: take ovc_load's
;      own read - the file is too small to carry a trailer, or something here
;      was refused
;
; A file no larger than the pre-CI settings head skips the trailer read; a machine
; with no shortcuts boots exactly as it did, plus one dskw_stat answered out
; of the directory the mount already holds. A file bigger than that with no
; valid trailer still has its settings read: the head is staged either way,
; so a future kernel's longer file costs the shortcuts and not the settings.
; -----------------------------------------------------------------------------
ovl_sc_load:
    push bx
    push cx
    push dx
    push si
    push di
    push es                     ; SI = the name, staged by the caller
    call COLD_SEG:dwf_dskw_stat ; DX:CX = its size
    jc ovl_sc_plain
    or dx, dx
    jnz ovl_sc_plain
    cmp cx, CFG_SC_MIN            ; a sparse head may carry an older trailer
    jbe ovl_sc_plain                  ; no room for a trailer: today's read
    cmp ch, 4096 >> 8
    jae ovl_sc_plain                  ; nothing this kernel writes is that big
    mov di, cx                  ; DI = the size
    lea ax, [di+1023]
    mov cl, 10
    shr ax, cl                  ; ...in KB: 3 at the most
    mov bx, MEM_K_SC
    call COLD_SEG:mmf_mem_claim ; DX = the claim, whole-file sized
    jc ovl_sc_plain
    mov ax, sc_reloc            ; ...and MOVABLE: made at boot, it would
    call COLD_SEG:mmf_mem_movable   ; otherwise be a wall low in the arena for
                                ; the whole session (HEAP-UNPIN-PLAN 2.0)
    mov [sc_seg], dx            ; [sc_nrows] stays 0 until the rows are in
    mov es, dx
    xor bx, bx
    mov cx, di
    xor dx, dx                  ; SI is still the name: dskw_stat and the
                                ; heap's entries all keep it
    call COLD_SEG:dwf_dskw_read ; AX = the bytes read
    jc ovl_sc_drop
    mov dx, ax                  ; DX = where the head ends: the whole file...
    xor bx, bx                  ; BL = the rows, BH = 1 once a trailer is seen
    mov di, ax                  ; the footer is the last 4 bytes and the
    sub di, 4 + DESK_SC0        ; placed cells the DESK_SC0 before it
    jb .stage
    cmp word [es:di+DESK_SC0], 'SC'
    jne .stage
    cmp byte [es:di+DESK_SC0+2], SC_VER
    jne .stage
    mov al, [es:di+DESK_SC0+3]
    cmp al, SC_MAX              ; 0..SC_MAX: none is legal, the file may be
    ja .stage                   ; keeping only placed drives
    mov bl, al
    mov ah, SC_REC
    mul ah
    sub di, ax                  ; DI = where the rows start
    jb .stage
    cmp di, CFG_REC0 + 2
    jb .stage
    mov dx, di                  ; ...unless a trailer is there
    mov bh, 1                   ; BH = 1 a trailer, 2 with a 'DZ' record
    call .sx
.stage:
    mov cx, dx                  ; the settings head, into ovc_buf
    cmp cx, CFG_FBUF
    jbe .hc
    mov cx, CFG_FBUF
.hc:
    push cx                     ; ...which is ovc_deser's AX
    push ds
    push es                     ; the claim, back into ES after the copy
    push es
    pop ds                      ; DS = the claim
    push cs
    pop es                      ; ES = this image, `.boot3` (ovc_buf, driver.inc)
    xor si, si
    mov di, ovc_buf
    cld
    rep movsb
    pop es                      ; ES = the claim
    pop ds
    or bh, bh
    jz .none
    mov al, bl                  ; the rows, down to the claim's base...
    mov ah, SC_REC
    mul ah
    mov cx, ax
    push es                     ; the claim, for the sanitise below
    push ds
    push es
    pop ds
    mov si, dx
    xor di, di
    rep movsb                   ; ...which leaves DS:SI on the placed cells
    pop es                      ; ES = the kernel
    push es
    mov di, desk_zpin           ; zones 0..DESK_SC0-1's PLACED cells (SPEC.md
    mov cl, DESK_SC0            ; 26.9.2), as the file has them, and the
    rep movsb                   ; reflow shows one this screen has not got
    pop ds                      ; elsewhere, keeping it (SPEC.md 26.9.3)
    pop es                      ; ES = the claim
    mov [sc_nrows], bl
    mov dl, bh                  ; DL = 2: the cells are .sx's, in [desk_zold]
    mov si, desk_zpin           ; ...decoded from v2 bytes where they are not
    mov cl, DESK_SC0
.dv:
    mov al, [si]
    call .cell
    mov [si], al
    inc si
    loop .dv
    mov cl, bl
    jcxz .none                  ; placed drives and no shortcut: no claim
    xor di, di                  ; every string terminated, whatever the file
    mov si, desk_zpin + DESK_SC0    ; said, and each row's cell into the table
.san:
    mov byte [es:di+SC_R_PATH+SC_PATHMAX-1], 0
    mov byte [es:di+SC_R_CAP+SC_CAPMAX-1], 0
    mov ax, [es:di+SC_R_SLOT]   ; AL = the cell, AH = SC_R_KIND, the next
    call .cell
    cmp ah, 2                   ; byte - and a row sc_m_add would refuse is
    ja .kill                    ; a FREE row: a kind or a volume no open can
    cmp byte [es:di+SC_R_STIK], SC_NET  ; follow (SPEC.md 26.9.6) - and a
    je .kill                    ; NETWORK row, which its driver adds again at
                                ; attach and nothing else may bring back
                                ; (SPEC.md 147.9)
    cmp byte [es:di+SC_R_VOL], DVOL_MAX
    jb .keep
.kill:
    mov al, 0xFF
    mov [es:di+SC_R_VOL], al
.keep:
    mov [si], al
    inc si
    add di, SC_REC
    loop .san
    jmp short .done
.none:
    call ovl_sc_free            ; no trailer after all: give the claim back
.done:
    push es                     ; EVERY PLACED ITEM STARTS SHOWN in its cell,
    push ds                     ; as the old byte's placed-and-not-gone did:
    pop es                      ; the first reflow keeps it there if it is
    mov si, desk_zpin           ; live and lets it go bare if not - and a
    mov di, desk_zslot          ; flowing drive earlier in index order cannot
    mov cx, DESK_NZ             ; take its cell first (SPEC.md 26.9.3)
    rep movsb
    pop es
    pop ax                      ; the head's length
    clc
    jmp ovl_sc_out

; .cell - zone [desk_zpin + SI]'s placed cell: the 'DZ' record's whole byte
; when the file had one (DL = 2, .sx put it at [SI + DESK_NZ], desk_zold),
; else AL, its v2 byte, less the placed and gone bits - DSL_NONE kept
; (SPEC.md 26.8.6.1). Clobbers AL.
.cell:
    cmp dl, 2
    jne .v2
    mov al, [si+DESK_NZ]        ; (desk_zold follows desk_zpin, zone for zone)
    ret
.v2:
    cmp al, DSL_NONE
    je .cv
    and al, SC_V2PIN - 1        ; the six cell bits
.cv:
    ret

; .sx - the SX block before the rows at ES:DI, if the file has one (SPEC.md
; 26.8.6.1): its 'DZ' record, of DESK_SC0 + BL bytes at version SC_DZVER, is
; copied into [desk_zold] and BH set to 2. Every other record is skipped by
; its length, as SPEC.md 51.5 rule 1 skips a settings key. A block that does
; not hold together - a length past its start, a record past its end - is no
; block: the v2 bytes stand. Keeps everything but BH and flags.
.sx:
    push ax
    push cx
    push si
    push di
    cmp word [es:di-2], 'SX'
    jne .sxo
    mov cx, di
    sub cx, SC_SXTAIL           ; CX = where the records end
    mov si, cx
    sub si, [es:di-SC_SXTAIL]   ; SI = where they start
    jb .sxo
    cmp si, CFG_REC0 + 2
    jb .sxo
.sxr:
    lea ax, [si+SC_SXHDR]
    cmp ax, cx
    ja .sxo                     ; no whole header left: done
    add al, [es:si+3]
    adc ah, 0                   ; AX = the next record
    cmp ax, cx
    ja .sxo
    cmp word [es:si], 'DZ'
    jne .sxn
    cmp byte [es:si+2], SC_DZVER
    jne .sxn
    mov ah, bl
    add ah, DESK_SC0
    cmp [es:si+3], ah
    jne .sxn                    ; not one cell a table zone and a row: skip
    mov cl, ah
    xor ch, ch
    add si, SC_SXHDR
    mov di, desk_zold           ; (nothing reads it before the first reflow)
.sxc:
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    loop .sxc
    mov bh, 2
    jmp short .sxo
.sxn:
    xchg si, ax
    jmp short .sxr
.sxo:
    pop di
    pop si
    pop cx
    pop ax
    ret

;
; =============================================================================
; as_boot - AUTOSTART: open every link in the boot volume's \AUTOSTRT
;           (SPEC.md 26.10.5)
;
; In `.boot3` (SPEC.md 2.9.15), so it costs no resident byte: kmain_o calls
; it straight after spl_finish - a launch must not race the loading screen's
; IRQ0 frames, which that has stopped - and `.boot3` lives until kmain's
; mem_unblob_x, after kmain_o returns. It was CTRL.DRV's, behind a test here,
; and an EMPTY folder then cost every boot the settings core's read: 1.2 s on
; the 360KB disk, and every system disk ships the folder empty so that the
; feature can be found. The blob's eleventh sector was the price (SPEC.md
; 26.10.5) until BOOT3-PLAN wave 1 moved the walk out of the blob.
;
; WHAT A MACHINE PAYS:
;   no folder        one name looked up in a root the SYSTEM.CFG read has
;                    just walked - no I/O
;   an empty folder  that, and its first directory sector
;   a link           opened AS A DOUBLE-CLICK WOULD: assoc_run_x with nothing
;                    posted, standing in the folder, so a link of ours is
;                    followed and DOS's (SPEC.md 96.21) goes to the
;                    program that reads it. Anything not *.LNK is not started
;
; EITHER SHIFT, HELD AT THE FIRST LINK, SKIPS THE LOT and says so - read off
; the BIOS's own shift byte at that instruction, after the whole boot, so a
; key held through the loading screen is a key held here; and only at a link,
; so a folder with nothing in it says nothing whatever is held.
;
; ON kern_mega IT RUNS AFTER mega_enter, from `.cold` (KERN-MEGA-MEMORY-PLAN
; MC8, KERN-MEGA-PLAN 14.69). Walked from the blob it ran in REAL mode, so
; every package it started was loaded into conventional memory whatever its
; header said - an autostarted CDRack at 9640h, the same package started by
; hand at 140000h - and one with a worker made mega_tasks_ok refuse protected
; mode for the whole session. kmain calls it last, after the switch (or the
; refusal), so a link opens exactly as a double-click would.
;
; SO THE WALK IS ONE BODY ASSEMBLED TWICE: `as_boot` in `.boot3` for every
; other kernel, `as_bootc` in `.cold` for kern_mega - and it is written in the
; idioms both allow. It holds NO DATA (`.cold` may not, SPEC.md 2.6 rule 1:
; the folder's name and the toast are built by immediate stores) and NO CS
; idiom (`.cold` is code there, rule 2): the find's answer is a frame on the
; STACK, popped as soon as its name is copied out - so it is gone again
; before the open, which is what the 320 bytes of LNK_SPMIN are for.
; =============================================================================
%macro AS_WALK 0
    cmp byte [ui_rebootq], 0    ; A RESUME OR ITS CHECK IS POSTED: that image
    jne .out                    ; IS the session, and a link opened now would
                                ; run in a session about to be overwritten
                                ; and could write the disk under the image
                                ; (SPEC.md 26.10.5, 87.5; stik_boot's test)
    xor bx, bx
    CLU_HI0R bx                 ; (SPEC.md 19.12.3)
    call .go                    ; the boot volume's ROOT
    jc .out
%ifdef KERN_MEGA
    mov word [assoc_doc], 'AU'  ; the folder's name, into the locator (a name
    mov word [assoc_doc+2], 'TO' ; dskw_stat reads goes through DS): stored,
    mov word [assoc_doc+4], 'ST' ; since `.cold` holds no string to copy
    mov word [assoc_doc+6], 'RT'
    mov byte [assoc_doc+8], 0
%else
    push cs
    pop es
    mov si, as_s_dir            ; a name dskw_stat reads goes through DS, so
    mov cx, as_s_dirn           ; `.boot3`'s own is staged
    call .cp
%endif
    mov si, assoc_doc
    call COLD_SEG:dwf_dskw_stat ; AL = its attribute, BX = its first cluster
    jc .out
    test al, 0x10
    jz .out                     ; a FILE called AUTOSTRT starts nothing
    mov dx, bx                  ; DX = the folder, for the whole walk: nothing
                                ; below writes it, and assoc_run_x preserves
    xor cx, cx                  ; every register. The token, 0 to start
                                ; (SPEC.md 19.7.1.1)
.next:
    mov bx, dx                  ; stand there again: the open before this one
    call .go                    ; went wherever its link pointed
    jc .root
%ifdef KERN_MEGA
    sub sp, DSK_FIND_SZ         ; ES:DI = the answer's room: a frame on the
    mov di, sp                  ; stack, popped as soon as the name is out -
    push ss                     ; before anything opens, which is what the
    pop es                      ; 320 bytes of LNK_SPMIN are for
    mov ax, 0x0100              ; no hidden or system entries, by TOKEN
    call COLD_SEG:dsk_find_x    ; CX = the next token; CF = the end
    jc .endf
    mov si, di                  ; its 8.3 name, NUL, into the document locator
    push cx                     ; every open reads (SPEC.md 21.5)
    mov cx, 13
    call .cp
    pop cx
    add sp, DSK_FIND_SZ
    push cx
%else
    push cs                     ; ES:DI = the answer's room, in `.boot3` and
    pop es                      ; not on task 0's stack: a link that names a
    mov di, as_find             ; link is followed only while 320 bytes of it
                                ; are left (LNK_SPMIN)
    mov ax, 0x0100              ; no hidden or system entries, by TOKEN
    call COLD_SEG:dsk_find_x    ; CX = the next token; CF = the end
    jc .root
    push cx
    mov si, di                  ; its 8.3 name, NUL, into the document locator
    mov cx, 13                  ; every open reads (SPEC.md 21.5)
    call .cp
%endif
    mov bp, lnk_is
    call COLD_SEG:wm_cbd        ; ZF = 1: a .LNK - anything else there is
    jne .nl                     ; not started
    mov ah, 2                   ; the ROM's own read of 0040:0017, KB_FLAG
    int 0x16
    test al, 3                  ; ...either Shift
    jnz .skip
    mov byte [assoc_dapp], ASSOC_FIND
    mov word [assoc_pwin], 0
    call COLD_SEG:assoc_run_x
.nl:
    pop cx
    jmp short .next
.skip:
    pop cx
%ifdef KERN_MEGA
    mov ax, 'd'                 ; 'Autostart skipped', NUL: 18 bytes pushed
    push ax                     ; last word first, so they read forwards from
    mov ax, 'pe'                ; SP - COPIED by the toast, so a frame is as
    push ax                     ; good a home as the blob's string was
    mov ax, 'ip'
    push ax
    mov ax, 'sk'
    push ax
    mov ax, 't '
    push ax
    mov ax, 'ar'
    push ax
    mov ax, 'st'
    push ax
    mov ax, 'to'
    push ax
    mov ax, 'Au'
    push ax
    mov si, sp
    push ss
    pop es
    xor cx, cx
    KDOOR toast_show
    add sp, 18
    jmp short .root
.endf:
    add sp, DSK_FIND_SZ         ; (the end of the folder: the frame back)
%else
    push cs
    pop es
    mov si, as_s_skip
    xor cx, cx
    KDOOR toast_show                ; COPIED, so a `.boot3` string outlives it
%endif
.root:
    xor bx, bx                  ; ...and the boot volume's root again, where
    CLU_HI0R bx                 ; (SPEC.md 19.12.3)
    call .go                    ; the boot left it
.out:
    retf
.go:                            ; stand in folder BX of the boot volume
    mov al, [dsk_bootvol]
    call COLD_SEG:dskf_dsk_goto
    ret
.cp:                            ; CX bytes from ES:SI into assoc_doc
    mov di, assoc_doc
.c:
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    loop .c
    ret
%endmacro

%ifndef KERN_MEGA
B3SECT                          ; (`.boot3` since BOOT3-PLAN wave 1)
as_boot:                        ; (B3CALL from kmain_o)
    AS_WALK

as_s_dir:   db 'AUTOSTRT', 0
as_s_dirn   equ $ - as_s_dir
TOASTSTR as_s_skip, 'Autostart skipped'
as_find:    times DSK_FIND_SZ db 0
%else
section .cold
as_bootc:                       ; (call COLD_SEG: from kmain, after mega_enter)
    AS_WALK

; stik_boot runs from kern_mega's kmain_hic AFTER mega_enter (KERN-MEGA-PLAN
; 14.78; it was stik_bootf's far door until kern_mega size pass 1). In
; drv_notice_x it ran in REAL mode, so a widget
; bound DESK.DRV's library by a real PARAGRAPH (os88stikc.inc's stik_load
; writes OSAPI_WM_DESK's DX into every far pointer of its own block) that
; the switch never translates - the first thunk called after it far-jumped
; to a paragraph that is no selector, and the package was closed for a #GP.
; Launched here, it binds in the mode it runs in, as AUTOSTART does (MC8),
; and no widget's worker can make mega_enter decline either.
%endif

; ...and the image's own scratch, IN the image: a module may write its own
; bytes (MODULE-SELFCONTAIN-PLAN), and its bss (`.modcb`) lies past the panel
; half, which a desktop gesture's core-only read stops short of - the claim
; covers it, the read does not zero it. A MACRO, so a kernel that KEEPS a
; dropped image (MOD_CACHE) can put it in the core's SCRATCH TAIL at the end
; of `.modc` (kernel.asm, SPEC.md 2.8.3); elsewhere it is emitted here.
; Defined inside `section .modc` either way: tools/os88ovlchk.py reads the
; section a data line sits in off the text
section .modc
%macro SC_SCRATCH 0
sc_mz       SCR_B
sc_px       SCR_W
sc_py       SCR_W
sc_ex       SCR_B
sc_best     SCR_W               ; sc_m_cell: the point, the zone it leaves
sc_bc       SCR_B               ; out, the nearest distance so far and its
                                ; cell; sc_m_ser's claim and the rows it holds
sc_tseg     SCR_W
sc_tcnt     SCR_B
sc_mnet     SCR_B               ; 1: this gesture is a NETWORK row's (SPEC.md
                                ; 147.9) - placed and posted, never saved
%endmacro
%ifndef MOD_CACHE
    SC_SCRATCH
%endif
section .text

%endif                          ; OS88_SHORTCUTS
%ifdef KERN_MEGA                ; kernel.asm's [CSEG x] again (the head's
 %xdefine CSEG DSC_CSEGK        ; override)
%endif
