; Dedicated setup pages. The copy still runs through HDI_GO, and The Wire
; handles the catalog, downloads and destination picker through its own UI.
P_MEDIA equ 10
P_WIRE  equ 11

in_localmedia:
    cmp byte [in_setup], 0
    je in_todrive
    cmp byte [in_setup], 2
    je .show
    ; The source is the floppy we launched from. Ask its size once per visit.
    ; AX sectors/cluster * DX data clusters excludes the FAT and directories.
    mov word [in_pairname], in_pair_unknown
    call OSAPI_VOL_STAT
    jc .show
    mul dx
    mov bx, in_pair144
    cmp ax, 2500
    ja .found
    mov bx, in_pair120
    cmp ax, 1800
    ja .found
    mov bx, in_pair720
    cmp ax, 1000
    ja .found
    mov bx, in_pair360
.found:
    mov [in_pairname], bx
.show:
    mov al, P_MEDIA
    jmp in_go

in_b_media:
    cmp byte [in_setup], 2
    jne .floppy
    mov word [in_head], in_fixed_title
    mov word [in_lines], in_fixed_media
    mov word [in_lines+2], in_fixed_target
    ret
.floppy:
    mov word [in_head], in_media_title
    mov word [in_lines], in_media_prompt
    mov word [in_rady], IN_L0 + 2 * IN_LP
    mov word [in_rad+OS88UI_RD_N], 2
    mov al, [in_onlysys]
    xor ah, ah
    mov [in_rad+OS88UI_RD_SEL], ax
    mov word [in_items], in_media_pair
    mov word [in_items+2], in_media_single
    mov ax, [in_pairname]
    mov [in_lines+10], ax
    mov word [in_lines+12], in_media_folder
    ret

in_probe_card:
    mov byte [in_triednic], 1
    mov ax, (DRVU_UP << 8) | DRVC_NET
    call OSAPI_DRV_USE
    jc .check
    mov byte [in_isanic], 1         ; DRVU_UP attached the first DRVC_NET row (ISA).
.check:
    call in_netck
    mov byte [in_src], 1
    cmp byte [in_net], NET_OLD
    jb .show
    mov byte [in_src], 0
.show:
    mov al, P_WELCOME
    jmp in_go

in_finish:
    mov al, P_DONE
    cmp byte [in_setup], 0
    je in_go
    push si
    call net_find
    pop si
    jc .offline
    jz .offline
    mov al, P_WIRE
    jmp in_go
.offline:
    mov al, P_DONE
    jmp in_go

in_b_wire:
    mov word [in_head], in_wire_title
    mov word [in_lines], in_wire_ready
    mov word [in_lines+2], in_wire_intro
    mov word [in_rady], IN_L0 + 2 * IN_LP
    mov word [in_rad+OS88UI_RD_N], 2
    mov al, [in_wirepick]
    xor ah, ah
    mov [in_rad+OS88UI_RD_SEL], ax
    mov word [in_items], in_wire_skip
    mov word [in_items+2], in_wire_open
    mov word [in_lines+10], in_wire_how
    mov word [in_lines+12], in_wire_return
    cmp byte [in_wirefail], 0
    je .buttons
    mov word [in_lines+14], in_wire_error
.buttons:
    or byte [in_bdis], 1 << IN_BBACK
    ret

in_wire_next:
    cmp byte [in_wirepick], 0
    je .done
    mov byte [in_wirepost], 1
    mov bx, si
    call OSAPI_WM_WAKE              ; PKG_START takes the gfx lock itself.
.done:
    mov al, P_DONE
    jmp in_go

in_wire_wake:
    xor al, al
    xchg al, [in_wirepost]
    or al, al
    jz .out
    push si
    call in_tgtroot
    jc .back
    mov bp, in_wire_system
    call in_dive
    jc .back
    push es
    xor cx, cx
    mov es, cx
    xor dx, dx
    mov si, in_wire_client
    call OSAPI_PKG_START
    pop es
.back:
    pushf
    call in_gohome
    popf
    pop si
    jnc in_close_setup            ; transfer to the catalog, release the fullscreen owner
    mov byte [in_wirefail], 1
    mov byte [in_wirepick], 0
    call OSAPI_GFX_LOCK
    mov al, P_WIRE
    call in_go
    call OSAPI_GFX_UNLOCK
.out:
    ret

in_local_fixed:   db 'Install from this Setup USB or CD', 0
in_fixed_title:   db 'Use the Setup USB or CD', 0
in_fixed_media:   db 'The system and apps are on this medium.', 0
in_fixed_target:  db 'Next, choose a separate hard disk.', 0
in_fixed_confirm: db 'Source: this USB or CD, including apps', 0
in_fixed_restart: db 'Remove the USB or CD, then Restart.', 0
in_setup_source_disk:  db 'Setup media (protected)', 0
in_setup_unknown_disk: db 'BIOS disk identity unknown', 0
in_setup_target_hint:  db 'Choose a different BIOS hard disk.', 0
in_local_label:   db 'Install from this Setup disk', 0
in_probe_help:    db 'Try the ISA Ethernet driver on this PC.', 0
in_welcome_review: db 'You will review changes before writing.', 0
in_media_title:   db 'Choose installation disks', 0
in_media_prompt:  db 'What should Setup copy to the hard disk?', 0
in_media_pair:    db 'Core system and apps (two disks)', 0
in_media_single:  db 'Core system only (one disk)', 0
in_pair_unknown:  db 'Use the APPS disk beside this Setup disk.', 0
in_pair144:       db 'Matching software disk: APPS-144.IMG', 0
in_pair120:       db 'Matching software disk: APPS-120.IMG', 0
in_pair720:       db 'Matching software disk: APPS-720.IMG', 0
in_pair360:       db 'Matching software disk: APPS-360.IMG', 0
%ifdef PKG_MEGA
in_media_folder:  db 'Use the pair from the 286-PLUS folder.', 0
%else
in_media_folder:  db 'Use the pair from the same size folder.', 0
%endif
in_only_confirm:  db 'Source: Setup disk only', 0
in_wire_title:    db 'Add software from The Wire', 0
in_wire_ready:    db 'Your network driver is ready.', 0
in_wire_intro:    db 'The Wire lists optional os8088 packages.', 0
in_wire_skip:     db 'Finish setup', 0
in_wire_open:     db 'Open The Wire', 0
in_wire_how:      db 'Use Add to Disk and pick your hard disk.', 0
in_wire_return:   db 'When done, choose Restart in System.', 0
in_wire_error:    db 'Could not start The Wire. Retry or finish.', 0
in_wire_system:   db 'SYSTEM', 0
in_wire_client:   db 'THEWIRE.O88', 0
in_probe_name:    db 'Look for an Ethernet card', 0
in_probe_miss:    db 'Ethernet driver did not attach.', 0
in_net_absent:    db 'no active network driver', 0
in_setup_help:    db 'Choose core files or optional apps next.', 0
in_onlysys:       db 0
in_triednic:      db 0
in_isanic:        db 0
in_wirepick:      db 0
in_wirepost:      db 0
in_wirefail:      db 0
in_pairname:      dw in_pair_unknown

; Load the setup medium's decorative tile pack once, before the first paint.
; The claim stays pinned while FILE_READ owns the destination. A missing or
; malformed pack leaves the wizard usable with the chip and step labels.
in_art_load:
    push bx
    push es
    call in_gohome
    jc .out
    mov ax, (IN_ART_SIZE + 15) / 16
%ifdef PKG_MEGA
    xor cx, cx
    mov bl, MEMP_CLAIM | MEMP_CONV
%else
    mov bl, MEMP_CLAIM
%endif
    call OSAPI_MEM_P
    jc .out
    mov [in_art_seg], dx
    mov es, dx
    xor bx, bx
    xor dx, dx
    mov cx, IN_ART_SIZE
    mov si, in_art_file
    call OSAPI_FILE_READ
    jc .drop
    or dx, dx
    jnz .drop
    cmp ax, IN_ART_SIZE
    jne .drop
    cmp word [es:0], 'SA'
    jne .drop
    cmp word [es:2], 'R1'
    jne .drop
    mov dx, [in_art_seg]
    mov ax, in_art_reloc
    call OSAPI_MEM_MOVABLE
    jnc .out
.drop:
    call in_art_drop
.out:
    pop es
    pop bx
    ret

in_art_drop:
    push dx
    xor dx, dx
    xchg dx, [in_art_seg]
    or dx, dx
    jz .out
    call OSAPI_MEM_FREE
.out:
    pop dx
    ret

in_art_reloc:
    mov [in_art_seg], dx
    ret

; Use the active display's raster cut. Only the pixel bits come from disk.
; The stride, height and offsets are assembled from the generated layout.
in_art:
    push es
    push bp
    push ds
    pop es
    ; Fullscreen owns the primary display.
    call OSAPI_VIDEO
    mov al, dl
    xor ah, ah
    cmp al, VID_VESA
    jne .known
    cmp word [in_art_h], 176
    jae .known
    mov al, VID_VGA
.known:
    cmp al, VID_VESA
    jbe .index
    mov al, VID_VGA
.index:
    mov di, ax
    shl di, 1
    add di, ax
    shl di, 1
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_GFX_BLIT1_PEN
    mov si, in_chip
    cmp dh, 1
    jne .chip
    mov si, in_chip_mono
.chip:
    mov bp, 2
    mov ax, [in_screenx]
    add ax, 8
    mov bx, [in_screeny]
    add bx, 4
    mov cx, 16
    mov dx, 10
    push di
    call OSAPI_GFX_BLIT1
    pop di
    mov ax, [in_art_seg]
    or ax, ax
    jz .out
    mov es, ax
    mov si, [in_art_modes+di]
    mov ax, [in_art_modes+di+2]
    mov bp, ax
    mov cl, 3
    shl ax, cl
    mov cx, ax                      ; tile width in pixels
    mov dx, [in_art_modes+di+4]      ; tile height in scan lines
    mov ax, [in_railw]
    sub ax, cx
    shr ax, 1
    and ax, -8
    add ax, [in_railx]
    mov bx, [in_art_h]
    sub bx, dx
    shr bx, 1
    add bx, [in_art_y]
    call OSAPI_GFX_BLIT1
.out:
    pop bp
    pop es
    ret

in_art_file: db 'SETUP.ART', 0
in_art_modes:
    dw IN_ART_VGA_OFFSET, IN_ART_VGA_STRIDE, IN_ART_VGA_HEIGHT
    dw IN_ART_HERC_OFFSET, IN_ART_HERC_STRIDE, IN_ART_HERC_HEIGHT
    dw IN_ART_CGA_OFFSET, IN_ART_CGA_STRIDE, IN_ART_CGA_HEIGHT
    dw IN_ART_EGA_OFFSET, IN_ART_EGA_STRIDE, IN_ART_EGA_HEIGHT
    dw IN_ART_VESA_OFFSET, IN_ART_VESA_STRIDE, IN_ART_VESA_HEIGHT
in_chip_mono: db 0xff,0xff, 0xc4,0x7f, 0x00,0x1f, 0xc0,0x7f, 0x00,0x1f
              db 0xc0,0x7f, 0x00,0x1f, 0xc0,0x7f, 0x00,0x1f, 0xc0,0x7f
