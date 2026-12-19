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
; THE QUESTION IS IN THE IMAGE. Until the size pass of 2026-12 it and
; WIRE.CFG's walk were a COLD MODULE - a lazy part of THEWIRE.O88 read into
; the bss at the first wake (92.17.1 tells that history) - which saved no RAM
; (the module stayed in the bss for the window's life) and cost the disk
; ~370 bytes: the part was stored plain, beside the loader that read it.
; In the image the same code is part of the one lzb stream.
;
; A PROGRAM ALREADY INSTALLED keeps ONE shortcut. A Yes removes any link to the
; same volume and path first (the package remove names the row by exactly
; those, 26.9.6) and then adds, so installing the same program over itself
; does not leave two icons for one file. A remove that matches nothing is
; refused quietly.
; =============================================================================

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
; wr_scask - after a finished Add (wr_chaindone's tail): a hard disk? Then
;            the question
; in:  the UI task, the gfx lock HELD; the instance standing in the folder the
;      program landed in. JUMPED TO, inside wr_chaindone's wr_sv, which gives
;      every register back - so it banks none of its own
; -----------------------------------------------------------------------------
wr_scask:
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

