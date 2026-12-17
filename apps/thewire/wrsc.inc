; =============================================================================
; os8088 - apps/thewire/wrsc.inc
;
; THE SHORTCUT QUESTION (SPEC.md 92.17). An Add to Disk that put a PROGRAM on
; a HARD DISK ends by asking `Do you want a shortcut on your desktop?`, and a
; Yes is OSAPI_DESK_ITEM's link (SPEC.md 26.9.6): the shortcut a drag out of a
; Disk window makes, kept in SYSTEM.CFG across a reboot.
;
; It asks only where the answer can be kept and found again:
;
;   - on a HARD DISK: OSAPI_VOL_KIND's VK_FIXED medium, and not a redirected
;     volume (VT_FILE), which is somebody else's disk over a cable. A floppy
;     never asks: a shortcut to a disk that leaves the drive is one that says
;     `Shortcut not found` the next time it is opened;
;   - an Add, not a Load Program run from RAM ([wr_ramjob] = 0);
;   - a PROGRAM: a plain record always is one, its file being <STEM>.O88
;     whatever the record's kind (92.2) - MIDIRack and WaveRack are kind 4,
;     WK_MEDIA - and an archive only when its last entry IS one (WAH_PROGRAM,
;     92.13), that entry being the shortcut's target. A video is an archive
;     with no program in it (the Videos catalog, 92.16.9), so it never asks;
;   - where a path can be named: OSAPI_FILE_PATH is kern_small's refusal
;     (SPEC.md 19.2.4.3), and that kernel has no shortcuts to give (26.8);
;   - while no question is up: os88ui_ask has ONE alert and the record below is
;     the question's, so a second install while the first still asks keeps the
;     first's record rather than answering it with the second's.
;
; THE QUESTION IS IN THE COLD MODULE. The standard alert (SPEC.md 75.3) and
; the code below it are about a kilobyte, against a 12,288-byte image ceiling
; that had six to spare (92.11, 92.15). So they are assembled into `.modc` at
; WR_OVLORG - an address in our OWN bss, past every other bss byte - and
; tools/os88ovl.py cuts that section off the image into the package's part 0,
; which wr_cfgload reads off THEWIRE.O88 into the bss at the first wake. In
; the BSS and not in a claim because the alert's window calls back through our
; header's dispatcher (SPEC.md 20.1): every handler is a near offset in the
; REGION, so the module has to be in it.
;
; AT THE FIRST WAKE, AND NOT WHEN THE QUESTION IS ASKED, because that is the
; one moment the instance is known to stand in the folder the loader found us
; in - an install has moved it to the program's folder by the time it asks -
; and because WIRE.CFG's walk and parse (the rest of the module) are wanted
; then anyway. Reading it there is what pays for it: those ~250 bytes leave
; the image, and the instance needs no home banked and no walk back to it.
; One OSAPI_FILE_READ_AT a launch, on the disk the loader has just read. A
; module that cannot be read leaves the defaults standing and no install asks.
;
; A PROGRAM ALREADY INSTALLED keeps ONE shortcut. A Yes removes any link to the
; same volume and path first (the package remove names the row by exactly
; those, 26.9.6) and then adds, so installing the same program over itself
; does not leave two icons for one file. A remove that matches nothing is
; refused quietly.
; =============================================================================

; --- the module is the package's one PART (SPEC.md 20.12): lazy, and read by
; the package itself (OP_SELF), so the standard carries no code for it -------
    OS88_PARTS_BEGIN 1
    OS88_PART OP_SEG, OP_LAZY | OP_SELF
    OS88_PARTS_END_TABLE

; =============================================================================
; THE MODULE (.modc, assembled at WR_OVLORG in the bss and cut off the image)
; =============================================================================
section .modc vstart=WR_OVLORG align=1
wr_ovl0:

; -----------------------------------------------------------------------------
; wr_cfgwalk - WIRE.CFG, off SYSTEM/APPDATA on OUR OWN volume (wr_cfgload's
;              walk, jumped to inside its wr_sv once the module is in)
; -----------------------------------------------------------------------------
wr_cfgwalk:
    push ds                             ; (the copy above left ES = DS, but
    pop es                              ; this is the module's entry)
    call OSAPI_FILE_HERE                ; DX = our cwd, BL = our drive, and
    push dx                             ; on the stack across the walk and
    push bx                             ; the parse
    xor dx, dx
    call OSAPI_FILE_GOTO_QM             ; the ROOT of that same volume
    jc .home
    mov si, wr_d_system
    call wr_dive
    jc .home
    mov si, wr_d_appdat
    call wr_dive
    jc .home
    mov si, wr_cfg_name
    mov bx, wr_cfgb
    mov cx, WR_HOSTMAX + WR_PFXMAX
    xor dx, dx
    call OSAPI_FILE_READ                ; DX:AX = the size
    jc .home
    or dx, dx
    jnz .home                           ; longer than the buffer: not ours
    mov cx, ax
    jcxz .home
    call wr_cfgparse
.home:
    pop bx
    pop dx
    call OSAPI_FILE_GOTO_QM
    ret


; --- wr_cfgparse - `host[:port][/prefix/]`, one line -------------------------
; The parse is deliberately forgiving about what follows the line - a CR, an
; LF or the end of the file all end it - and deliberately strict about the
; PREFIX, which is forced to start and end with a slash: a request path is
; composed by concatenation and a prefix without its slashes composes a URL
; that is wrong in a way the server answers 404 to rather than refusing.
; in:  CX = the file's length, at wr_cfgb; clobbers AX..DI - its one caller,
;      wr_cfgload, saves them all through wr_sv
wr_cfgparse:
    mov si, wr_cfgb
    mov di, wr_host                     ; --- the host
    mov bx, WR_HOSTMAX - 1
.h:
    jcxz .hend
    mov al, [si]
    cmp al, ' '
    jbe .hend
    cmp al, ':'
    je .colon
    cmp al, '/'
    je .hend
    or bx, bx
    jz .hskip
    mov [di], al
    inc di
    dec bx
.hskip:
    inc si
    dec cx
    jmp short .h
.colon:
    mov byte [di], 0
    inc si
    dec cx
    xor bx, bx                          ; --- the port, accumulated in BX
.p:
    jcxz .pend
    mov al, [si]
    sub al, '0'                         ; a digit is 0..9 after this, and
    cmp al, 9                           ; anything else is above 9 unsigned
    ja .pend
    cbw
    xchg ax, bx                         ; AX = the port so far, BX = the digit
    mov dx, 10
    mul dx                              ; ...the low word, so a port that laps
    add bx, ax                          ; 16 bits wraps as it always did
    inc si
    dec cx
    jmp short .p
.pend:
    or bx, bx                           ; `host:` with no digits is the
    jnz .port                           ; default port, as no colon is
    mov bl, 80
.port:
    mov [wr_port], bx
    jmp short .path
.hend:
    mov byte [di], 0
.path:
    cmp byte [wr_host], 0
    jne .hok
    mov di, wr_host                     ; an empty host is no configuration at
    push si                             ; all: keep the default
    mov si, wr_def_host
    call wr_sput
    pop si
.hok:
    jcxz .out
    cmp byte [si], '/'
    jne .out                            ; no prefix given: the default stands
    mov di, wr_pfx
    mov bx, WR_PFXMAX - 2
.x:
    jcxz .xend
    mov al, [si]
    cmp al, ' '
    jbe .xend
    or bx, bx
    jz .xend
    mov [di], al
    inc di
    dec bx
    inc si
    dec cx
    jmp short .x
.xend:
    cmp byte [di-1], '/'                ; ...and it ends with a slash, always
    je .term
    mov byte [di], '/'
    inc di
.term:
    mov byte [di], 0
.out:
    ret

wr_cfg_name: db 'WIRE.CFG', 0
wr_d_system: db 'SYSTEM', 0
wr_d_appdat: db 'APPDATA', 0
wr_d_stik:   db 'STIKAPPS', 0

; -----------------------------------------------------------------------------
; wr_stikdir - enter (creating if needed) <chosen-vol>:STIKAPPS (92.17.3)
; in:  the UI task, standing on the volume the Save dialog picked; keeps all
; out: CF = 0 standing in it; CF = 1 back where the dialog stood (a FILE
;      named STIKAPPS, a full root) - the package lands there, as any other
; -----------------------------------------------------------------------------
wr_stikdir:
    call wr_sv                          ; AX..DI and ES, given back by the ret
    call OSAPI_FILE_HERE                ; BL = chosen volume, DX = its folder
    push bx
    push dx                             ; ...banked for a failure
    xor dx, dx
    call OSAPI_FILE_GOTO_QM             ; root of chosen volume
    jc .back
    mov si, wr_d_stik
    call wr_dive
    jnc .in
    mov si, wr_d_stik
    call OSAPI_FILE_MKDIR
    jc .back
    mov si, wr_d_stik
    call wr_dive
    jnc .in
.back:
    pop dx
    pop bx
    call OSAPI_FILE_GOTO_QM             ; where the Save dialog stood
    stc
    ret
.in:
    pop dx                              ; (POPs: CF = 0 from wr_dive stays)
    pop dx
    ret

; --- wr_stikhome - an archive whose `home` is STIKAPPS (DESKCALC.WPK) is
; made at the VOLUME's root, the one \STIKAPPS the Sticky Apps menu reads
; (110.12.2), not under the folder the dialog chose (MEDIA by default, 38.10)
; in:  SI = the terminated home name. CF = 0 standing in \STIKAPPS; CF = 1
;      not that name, or not made - the caller makes `home` as before
wr_stikhome:
    call wr_sv
    mov di, wr_d_stik
    call wr_ieq
    jc .x
    call wr_stikdir
.x:
    ret

; -----------------------------------------------------------------------------
; wr_scask - after a finished Add (wr_chaindone, which jumps here only when the
;            module is in): a hard disk? Then the question
; in:  the UI task, the gfx lock HELD; the instance standing in the folder the
;      program landed in; preserves every register (wr_sv)
; -----------------------------------------------------------------------------
wr_scask:
    call wr_sv                          ; AX..DI and ES, given back by the ret
    call OSAPI_FILE_HERE                ; BL = the drive it landed on
    mov al, bl
    call OSAPI_VOL_KIND
    jc .out
    cmp ax, VK_FIXED | (VT_FILE << 8)
    je .out                             ; a redirected volume
    dec al                              ; VK_FIXED is 1: a floppy is not
    jz wr_scq                           ; ...whose ret is ours
.out:
    ret

; -----------------------------------------------------------------------------
; wr_scq - compose the link and ask (jumped to by wr_scask, inside its wr_sv)
; -----------------------------------------------------------------------------
wr_scq:
    cmp byte [wr_ramjob], 0
    jne .out                            ; run from RAM: nothing on a disk
    cmp byte [wr_isstik], 0
    jne .out                            ; Sticky App: Sticky Apps menu (92.17.3)
    cmp word [os88ui_awin], 0
    jne .out                            ; one question at a time
    call wr_selrec                      ; ES:SI = the record
    mov bx, wr_savename                 ; a plain record: <STEM>.O88 whatever
    test byte [es:si+WC_FLAGS], WF_ARC  ; its kind (92.2)
    jz .prog
    test byte [wr_aflags], WAH_PROGRAM
    jz .out                             ; a tree with no program in it: every
                                        ; video (92.16.9)
    mov bx, wr_fname                    ; ...or its last entry, which is one
.prog:
    push bx
    call OSAPI_FILE_HERE                ; BL = the drive (wr_scask asked it),
    mov al, bl                          ; and BX is the slot's answer, so the
    pop bx                              ; name's pointer is kept across it
    push ds
    pop es
    cld
    mov di, wr_screc + OSAPI_DI_VOL
    stosb                               ; +0 the volume
    mov ax, 0xFF | (1 << 8)
    stosw                               ; +1 the first free cell, +2 a package
    mov cx, OSAPI_DI_CAP - OSAPI_DI_STIK
    call OSAPI_FILE_PATH                ; +3 on: its leading `\` lands on +3,
    jc .out                             ; which the kernel stores as 0 - the
    add di, cx                          ; Sticky Apps' idiom (os88stik.inc).
    cmp cx, 1                           ; DI = its NUL; `\` alone is the root
    je .root
    mov al, '\'
    stosb
    inc cx
.root:
    mov si, bx
.cp:
    lodsb
    stosb
    inc cx
    or al, al
    jnz .cp
    cmp cx, OSAPI_DI_CAP - OSAPI_DI_STIK
    ja .out                             ; deeper than a row keeps: no question
    call wr_selrec                      ; ES:SI = the record again
    push si
    add si, WC_TITLE                    ; THE CAPTION is 26.8.4's: the name
    mov di, wr_screc + OSAPI_DI_CAP     ; when it is 12 characters or fewer,
    mov cx, 13                          ; the cell's width...
    call wr_sputn
    cmp di, wr_screc + OSAPI_DI_CAP + 12
    jbe .cap
    mov di, wr_screc + OSAPI_DI_CAP     ; ...and the file's stem when it is not
    mov si, bx
.stem:
    lodsb
    cmp al, '.'
    je .cap
    mov [di], al
    inc di
    or al, al
    jnz .stem
.cap:
    mov byte [di], 0
    pop si
    add si, WC_ICON                     ; THE PICTURE is the list row's, the
    push ds                             ; catalog's 16x16 body (92.2)
    push es
    pop ds
    pop es
    mov di, wr_screc + OSAPI_DI_BODY
    mov cx, 32
    rep movsw
    push es
    pop ds
    mov ax, KERNEL_SEG                  ; os88ui_ask reads our window's title
    mov es, ax                          ; through ES (SPEC.md 75.3)
    mov al, OS88UI_AYESNO
    mov bx, [wr_win]
    mov si, wr_s_scq
    mov di, wr_scans
    jmp os88ui_ask                      ; ...whose ret is ours
.out:
    ret

; -----------------------------------------------------------------------------
; wr_scans - the alert's completion: AL = 0 Yes, 1 No, OS88UI_ACANCEL
; in:  SI = our window, the gfx lock held, the alert already gone (75.3)
;
; A WINDOW CALLBACK, which is where OSAPI_DESK_ITEM may be called from: the
; add loads CTRL.DRV and writes SYSTEM.CFG (26.9.6). Its refusals - no system
; disk, a full desktop - are CTRL.DRV's own toasts.
; -----------------------------------------------------------------------------
wr_scans:
    or al, al
    jnz .out                            ; No, or dismissed: nothing
    call wr_sv                          ; AX..DI and ES, given back by the ret
    push ds
    pop es
    mov si, wr_screc                    ; AL = 0: the remove first, so a
    call OSAPI_DESK_ITEM                ; program installed again keeps ONE
    mov si, wr_screc                    ; link to its file
    mov al, 1
    call OSAPI_DESK_ITEM                ; ...and the add
.out:
    ret

wr_s_scq:    db 'Do you want a shortcut on your desktop?', 0

section .text
