; Release application disks (SPEC.md 117.11.5). The fixed strings in a
; validated record can be passed directly to the package's text controls.
LIB_TITLE equ 4
LIB_DIR   equ LIB_TITLE + 32
LIB_FILE  equ LIB_DIR + 32
LIB_SIZE  equ LIB_FILE + 13
LIB_MAX   equ 48
LIB_ROWS  equ 3
LIB_BYTES equ 4 + LIB_MAX * LIB_SIZE

in_library_load:
    push bx
    push es
    push ds
    pop es
    mov si, in_cat_file
    mov bx, in_catalog
    mov cx, LIB_BYTES
    xor dx, dx
    call OSAPI_FILE_READ
    jc .end
    or dx, dx
    jnz .end
    sub ax, 4
    jb .end
    cmp word [in_catalog], 'SL'
    jne .end
    cmp word [in_catalog+2], 'C1'
    jne .end
    mov cx, LIB_SIZE
    div cx
    or dx, dx
    jnz .end
    cmp ax, LIB_MAX
    ja .end
    mov [in_libcount], al
    ; Bound every string, also when the source floppy has been edited.
    mov cx, ax
    mov bx, in_catalog+4
    jcxz .end
.record:
    mov byte [bx+LIB_DIR-1], 0
    mov byte [bx+LIB_FILE-1], 0
    mov byte [bx+LIB_SIZE-1], 0
    add bx, LIB_SIZE
    loop .record
.end:
    pop es
    pop bx
    ret

; AL = absolute row, DI = catalog record. Preserves the window in SI.
in_lib_record:
    mov ah, LIB_SIZE
    mul ah
    mov di, in_catalog+4
    add di, ax
    ret

in_library_page:
    cmp byte [in_libcount], 1
    jbe in_todrive
    mov al, P_LIBRARY
    jmp in_go

in_b_library:
    mov word [in_head], in_lib_title
    mov word [in_lines], in_lib_help
    mov word [in_rady], IND_Y
    push si
    mov cx, in_ib                 ; pack visible labels into the shared item buffer
    xor bx, bx
.row:
    mov al, [in_libbase]
    add al, bl
    cmp al, [in_libcount]
    jae .pager
    call in_lib_record
    lea si, [di+LIB_TITLE]
    mov di, cx
    shl bx, 1
    mov [in_items+bx], di
    shr bx, 1
    call in_cat
    mov word [di], ' ('
    add di, 2
    add si, LIB_FILE - LIB_TITLE
    call in_cat
    mov word [di], ')'            ; closing parenthesis and NUL
    lea cx, [di+2]
    inc bx
    cmp bx, LIB_ROWS
    jb .row
.pager:
    pop si
    mov [in_librows], bl
    cmp byte [in_libcount], LIB_ROWS+1
    jbe .finish
    shl bx, 1
    mov word [in_items+bx], in_lib_more
    shr bx, 1
    inc bx
.finish:
    mov [in_rad+OS88UI_RD_N], bx
    xor ax, ax
    mov al, [in_libfocus]
    mov [in_rad+OS88UI_RD_SEL], ax
    mov word [in_lines+12], in_lib_keys
    jmp in_lib_hint

; Paint a native checkbox per disk and a plain label for the pager.
; The stripe at the left tracks keyboard focus independently of the checks.
in_lib_paint:
    xor si, si
.row:
    call in_lib_mark
    add cx, OS88UI_RDBOX + OS88UI_RDGAP
    add dx, 2
    push si
    shl si, 1
    mov si, [in_items+si]
    mov ax, (CWHITE << 8) | CBLACK
    call in_type_radio
    pop si
    inc si
    cmp si, [in_rad+OS88UI_RD_N]
    jb .row
    ret

; SI = visible row. Also returns the glyph origin for the row label.
in_lib_mark:
    mov bx, in_rad
    mov ax, si
    mul word [bx+OS88UI_RD_PITCH]
    add ax, [bx+2]
    mov di, ax
    call os88ui_radboxy
    mov dx, di
    mov cx, [bx]
    mov ax, si
    cmp al, [in_librows]
    jae .out
    add al, [in_libbase]
    mov di, ax
    mov ax, OS88UI_GCHECK
    cmp byte [in_libchecked+di], 0
    je .draw
    or al, OS88UI_GON
.draw:
    call os88ui_glyph
.out:
    ret

in_lib_hint:
    push si
    mov di, in_lb2
    mov si, in_lib_wrap
    mov al, [in_libfocus]
    cmp al, [in_librows]
    jae .hint
    add al, [in_libbase]
    call in_lib_record
    lea si, [di+LIB_DIR]
    mov di, in_lb2
.hint:
    call in_cat
    call in_pad
    mov word [in_lines+14], in_lb2
    pop si
    ret

in_lib_focus:
    mov [in_libfocus], al
    call in_lib_hint
    jmp in_hint

in_lib_click:
    mov bx, in_rad
    call os88ui_bhit
    jc .out
    mov ax, dx
    sub ax, [bx+2]
    xor dx, dx
    div word [bx+OS88UI_RD_PITCH]
    mov [bx+OS88UI_RD_SEL], ax
    mov [in_libfocus], al
    jmp short in_lib_toggle
.out:
    ret

in_lib_toggle:
    xor bx, bx
    mov bl, [in_libfocus]
    cmp bl, [in_librows]
    je .more
    mov al, bl
    add al, [in_libbase]
    push si
    xor ah, ah
    mov si, ax
    xor byte [in_libchecked+si], 1
    mov si, bx
    call in_lib_mark
    pop si
    call in_option_pick
    mov al, [in_libfocus]
    jmp in_lib_focus
.more:
    mov al, [in_libbase]
    add al, LIB_ROWS
    cmp al, [in_libcount]
    jb .show
    mov al, 1
.show:
    mov [in_libbase], al
    mov byte [in_libfocus], 0
    mov al, P_LIBRARY
    jmp in_go

; Called after the base or companion copy, and after each checked disk.
in_library_next:
    cmp byte [in_netsrc], 0
    jne in_finish
    xor bx, bx
    mov bl, [in_libcurrent]
.scan:
    cmp bl, [in_libcount]
    jae .finished
    cmp byte [in_libchecked+bx], 0
    jne .ask
    inc bx
    jmp short .scan
.ask:
    mov [in_libcurrent], bl
    or bl, bl                   ; the companion already in A or B can go straight on
    jz in_lib_copy
    mov byte [in_libfailed], 0
    mov al, P_LIBDISK
    jmp in_go
.finished:
    call in_quit
    jmp in_finish

in_b_libdisk:
    mov word [in_head], in_lb0
    mov al, [in_libcurrent]
    call in_lib_record
    lea ax, [di+LIB_TITLE]
    mov [in_lines], ax
    lea ax, [di+LIB_DIR]
    mov [in_lines+4], ax
    push si
    lea ax, [di+LIB_FILE]
    mov di, in_lb0
    mov si, in_lib_insert
    call in_cat
    mov si, ax
    call in_cat
    mov byte [di], 0
    pop si
    mov word [in_lines+10], in_lib_drive
    cmp byte [in_libfailed], 0
    je .buttons
    mov word [in_lines+14], in_cap
.buttons:
    mov word [in_blbl+2], in_s_cont
    mov word [in_blbl+4], in_s_skip
    or byte [in_bdis], 1 << IN_BBACK
    ret

in_lib_copy:
    mov byte [in_libfailed], 0
    mov byte [in_inapps], 1
    call in_busy
    mov al, [in_libcurrent]
    call in_lib_record
    mov ax, [di]
    mov [in_cap+HDIL_SERIAL], ax
    mov ax, [di+2]
    mov [in_cap+HDIL_SERIAL+2], ax
    mov dl, [in_dev]
    mov dh, [in_slot]
    mov cl, HDI_LIBRARY
    mov di, in_cap
    mov word [di+HDIB_LOG], in_onlog
    call in_tool
    jnc .result
    push si
    mov si, in_s_notool
    call in_cat
    mov byte [di], 0
    pop si
    xor al, al
.result:
    cmp al, HDG_DONE
    jne .retry
    mov byte [in_wait], 0
    inc byte [in_libcurrent]
    jmp in_library_next
.retry:
    mov byte [in_libfailed], 1
    mov al, P_LIBDISK
    jmp in_go

in_lib_skip:
    inc byte [in_libcurrent]
    inc byte [in_libskips]
    jmp in_library_next

in_cat_file:   db 'SETUP.CAT', 0
in_lib_title:  db 'Choose application disks', 0
in_lib_help:   db 'Check the disks to install after the system.', 0
in_lib_more:   db 'More disks...', 0
in_lib_wrap:   db 'Show the next group of disks.', 0
in_lib_keys:   db 'T or click to select. Enter to continue.', 0
in_lib_insert: db 'Insert ', 0
in_lib_drive:  db 'Insert in A or B, then choose Continue.', 0
in_lib_missed: db 'Some selected disks were skipped.', 0

in_libbase:    db 1
; (in_libcount, in_libfocus, in_librows, in_libcurrent, in_libfailed and
; in_libskips are loader-zeroed bss: install.asm)
