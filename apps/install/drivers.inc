; Dedicated setup's driver choices (SPEC.md 117.11.3).
%include "install/drvchoice.inc"

IND_COUNT equ 5
IND_CELLS equ 36
IND_NAME_CELLS equ 16
IND_STATUS_CELLS equ 11
IND_Y     equ IN_L0 + IN_LP + 2

; Run only when entering the page. Read the source metadata and the live
; driver state without attaching drivers or changing the running settings.
in_driver_scan:
    push si
    mov byte [in_drvavail], 0
    mov byte [in_drvfound], 0
    mov bl, [in_home+2]
    cmp byte [in_setup], 2
    jne .network
    call OSAPI_VOL_SYS
.network:
    cmp byte [in_netsrc], 0
    je .root
    mov bl, [in_nvol]
.root:
    xor dx, dx
    call OSAPI_FILE_GOTO_QM
    jc .home
    push es
    push ds
    pop es
    xor bx, bx
    xor cx, cx
    xor di, di
.file:
    mov si, [in_drvnames+di]
    ; A zero-capacity read recognizes nonempty hidden driver files by name.
    ; FERR_BIG is reported before loading any data, on FAT and HTTPFS.
    xor dx, dx
    call OSAPI_FILE_READ
    jnc .next
    cmp ax, FERR_BIG
    jne .next
    mov ax, 1
    mov cx, di
    shr cx, 1
    shl ax, cl
    or [in_drvavail], al
    xor cx, cx
.next:
    add di, 2
    cmp di, 2 * IND_COUNT
    jb .file
    pop es
.home:
    call in_gohome
    cmp byte [in_isanic], 0
    je .sound
    or byte [in_drvfound], 2
.sound:
    call OSAPI_SND_CAPS
    test ax, SND_CAP_FM | SND_CAP_PCM_BG
    jz .ems
    or byte [in_drvfound], 1
.ems:
    mov al, DRVC_EMS
    call OSAPI_DRV_CLASSK
    jc .cd
    or byte [in_drvfound], 4
.cd:
    mov al, DRVC_CD
    call OSAPI_DRV_CLASSK
    jc .vbe
    or byte [in_drvfound], 8
.vbe:
    ; VESA: a card that answers int 10h AX=4F00h with 'VESA' and VBE >= 1.2
    ; (SPEC.md 117.11.3). Never under kern_mega: a real-mode BIOS call's
    ; buffer must be a segment, and there every one is a selector.
    call OSAPI_CPU_INFO
    test ah, CPU_F_PM
    jnz .video
    push bp
    push es
    push ds
    pop es
    mov di, in_tbuf             ; 512 of the heading band's scratch: no
                                ; paint holds it (in_log is 378 bytes)
    mov ax, 4F00h
    int 10h
    pop es
    pop bp
    cmp ax, 004Fh
    jne .video
    mov si, in_tbuf             ; (SI is this proc's: popped at .out)
    lodsw
    cmp ax, 'VE'
    jne .video
    lodsw
    cmp ax, 'SA'
    jne .video
    lodsw                       ; VbeVersion
    cmp ax, 0102h
    jb .video
    or byte [in_drvfound], 16
.video:
    call OSAPI_VIDEO
    xor dh, dh
    mov [in_drvvideo], dx
    ; Keep the focus when returning, unless that row is now unavailable.
    mov cl, [in_drvfocus]
    mov al, 1
    shl al, cl
    test [in_drvavail], al
    jnz .out
    mov al, [in_drvavail]
    xor cx, cx
.first:
    shr al, 1
    jc .focus
    inc cx
    cmp cl, IND_COUNT
    jb .first
    xor cx, cx
.focus:
    mov [in_drvfocus], cl
.out:
    pop si
    ret

in_b_drivers:
    mov word [in_head], in_s_drivers
    mov bx, [in_drvvideo]
    shl bx, 1
    mov ax, [in_drvvids+bx]
    mov [in_lines], ax
    mov word [in_rady], IND_Y
    mov word [in_rad+OS88UI_RD_N], IND_COUNT
    mov word [in_rad+OS88UI_RD_SEL], 0
    mov al, [in_drvfocus]
    mov [in_rad+OS88UI_RD_SEL], al
    mov al, [in_drvavail]
    xor al, (1 << IND_COUNT) - 1
    mov [in_rad+OS88UI_RD_DIS], al
    xor bx, bx
.row:
    call in_driver_label
    inc bx
    cmp bx, IND_COUNT
    jb .row
    jmp in_driver_hint

; BX = row. Fixed-width text erases the old choice in a single font run.
in_driver_label:
    mov ax, IND_CELLS + 1
    mul bl
    mov di, in_drvlab
    add di, ax
    shl bx, 1
    mov [in_items+bx], di
    push di
    mov si, [in_drvlabels+bx]
    call in_cat
    shr bx, 1
    mov cl, bl
    mov al, 1
    shl al, cl
    mov si, in_s_drvmiss
    test [in_drvavail], al
    jz .status
    mov si, in_s_drvavail
    test [in_drvfound], al
    jz .status
    mov si, in_s_drvfound
.status:
    call in_cat
    xor ax, ax
    mov al, [in_drvchoice+bx]
    shl ax, 1
    mov si, ax
    mov si, [in_drvstates+si]
    call in_cat
    pop ax
    add ax, IND_CELLS
.pad:
    cmp di, ax
    jae .term
    mov byte [di], ' '
    inc di
    jmp short .pad
.term:
    mov byte [di], 0
    ret

in_driver_hint:
    xor bx, bx
    mov bl, [in_drvfocus]
    shl bx, 1
    mov ax, [in_drvhints+bx]
    mov [in_lines+14], ax
    ret

in_driver_focus:
    mov [in_drvfocus], al
    call in_driver_hint
    jmp in_hint

in_driver_click:
    mov bx, in_rad
    call os88ui_radhit
    jc .out
    mov ax, dx
    sub ax, [in_rad+OS88UI_RD_RECT+2]
    xor dx, dx
    div word [in_rad+OS88UI_RD_PITCH]
    cmp ax, IND_COUNT
    jae .out
    mov [in_drvfocus], al
    jmp in_driver_toggle
.out:
    ret

in_driver_toggle:
    xor bx, bx
    mov bl, [in_drvfocus]
    mov cl, bl
    mov al, 1
    shl al, cl
    test [in_drvavail], al
    jz .out
    inc byte [in_drvchoice+bx]
    cmp byte [in_drvchoice+bx], 3
    jb .draw
    mov byte [in_drvchoice+bx], 0
.draw:
    push si
    call in_driver_label
    mov si, bx
    mov bx, in_rad
    call os88ui_rad1
    pop si
    call in_option_pick
    call in_driver_hint
    jmp in_hint
.out:
    mov al, [in_rad+OS88UI_RD_SEL]
    mov [in_drvfocus], al
    ret

; Pass the explicit answers only. Keep CH/DX, the engine's source and target.
in_driver_args:
    push si
    push dx
    xor bx, bx
    xor ax, ax
    xor dx, dx
    mov di, 1
.row:
    mov si, bx
    shr si, 1
    push ax
    mov ax, di
    test [in_drvavail], al
    pop ax
    jz .next
    cmp byte [in_drvchoice+si], 0
    je .next
    or dx, [in_drvbits+bx]
    cmp byte [in_drvchoice+si], 1
    jne .next
    or ax, [in_drvbits+bx]
.next:
    shl di, 1
    add bx, 2
    cmp bx, IND_COUNT * 2
    jb .row
    mov [in_cap+HDIC_WANT], ax
    mov [in_cap+HDIC_ANS], dx
    or dx, dx
    jz .out
    mov cl, HDI_GO_CFG
.out:
    pop dx
    pop si
    ret

in_s_drvnotsaved: db 'Set unsaved driver choices in Drivers.', 0
in_s_drivers:  db 'Drivers: click or press T', 0
in_s_drvfound: db 'Detected   ', 0
in_s_drvavail: db 'Available  ', 0
in_s_drvmiss:  db 'Missing    ', 0
in_drvstates:  dw .keep, .on, .off
.keep: db 'Keep', 0
.on:   db 'On', 0
.off:  db 'Off', 0

in_drvlabels: dw .sound, .ether, .ems, .cd, .vesa
.sound: db 'Sound           ', 0
.ether: db 'Ethernet        ', 0
.ems:   db 'Expanded memory ', 0
.cd:    db 'ATAPI CD-ROM    ', 0
.vesa:  db 'VESA display    ', 0

in_drvhints: dw .sound, .ether, .ems, .cd, .vesa
.sound: db 'Sound Blaster, AdLib or compatible.      ', 0
.ether: db 'NE1000/2000, 3Com or PCI RTL8139 card.    ', 0
.ems:   db 'For LIM expanded-memory boards.          ', 0
.cd:    db 'For an IDE/ATAPI CD-ROM drive.            ', 0
.vesa:  db 'VBE or SVGA card: 800x600 and 1024x768.   ', 0

in_drvvids: dw .vga, .herc, .cga, .ega, .vesa, .mcga   ; by OSAPI_VIDEO's kind
.vga:  db 'Display detected: VGA', 0
.herc: db 'Display detected: Hercules', 0
.cga:  db 'Display detected: CGA', 0
.ega:  db 'Display detected: EGA', 0
.vesa: db 'Display detected: VESA', 0
.mcga: db 'Display detected: MCGA', 0

%macro IN_DRIVER_NAMES 5
in_drvnames: dw .sound, .ether, .ems, .cd, .vesa
.sound: db %1, 0
.ether: db %2, 0
.ems:   db %3, 0
.cd:    db %4, 0
.vesa:  db %5, 0
%endmacro
IN_DRIVER_NAMES IN_DRIVER_FILES
in_drvbits: dw IN_DRIVER_BITS

; Private wizard state lives in the writable package image.
; (in_drvavail..in_drvlab are loader-zeroed bss: install.asm)
