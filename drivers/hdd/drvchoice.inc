; Apply explicit setup choices using the installer's reserved copy buffer
; and committed destination (SPEC.md 117.11.3). All offsets are in ES.
; INCLUDED TWICE (hddtool.asm), ipkg.inc's way: with HD_IPKG_TEXT defined it
; emits only the strings and cells, in front of the sector buffers; without,
; the code and the table (size pass vsp1)
%ifdef HD_IPKG_TEXT
%include "install/drvchoice.inc"   ; IN_DRIVER_FILES (include-guarded)
%macro HD_CFG_TABLE 5
hd_icfgtab:
    dw .sound, (1 << 0), .ether, (1 << 4), .ems, (1 << 7), .cd, (1 << 8)
    dw .vesa, (1 << 9)
hd_icfgtabend:
hd_icfgtab.sound: db %1, 0
hd_icfgtab.ether: db %2, 0
hd_icfgtab.ems:   db %3, 0
hd_icfgtab.cd:    db %4, 0
hd_icfgtab.vesa:  db %5, 0
%endmacro
HD_CFG_TABLE IN_DRIVER_FILES
hd_s_icfgbad: db 'Driver choices could not be saved', 0
hd_s_icfgok:  db 'Startup driver choices saved', 0
hd_icfgwant:  dw 0
hd_icfgans:   dw 0
hd_icfgend:   dw 0
hd_icfgres:   db 0
%else
HDC_CAP equ 4096
HDC_ADD equ 12                  ; room for one six-byte DW and one DA record

hd_icfg:
    call os88_ent
    cmp word [hd_icfgans], 0
    je .out
    push es
    call hd_ivol_bankv
    mov al, [hd_idrv]
    cmp al, [hd_isrcdrv]
    je .fail
    call OSAPI_VOL_KIND
    jc .fail
    cmp al, VK_FIXED
    jne .fail
    cmp ah, VT_FILE
    je .fail
    call hd_idst
    jc .fail
    mov es, [hd_ibufseg]
    call hd_icfg_files
    jc .fail
    xor bx, bx
    xor dx, dx
    mov cx, HDC_CAP - HDC_ADD
    mov si, hd_s_cfg
    call OSAPI_FILE_READ
    jnc .patch
    cmp ax, FERR_NOENT
    jne .fail
    mov word [es:0], 'O8'
    mov word [es:2], '8C'
    mov word [es:4], 'FG'
    mov word [es:6], 0
    mov word [es:8], 3
    mov word [es:10], 0
    mov ax, 12
.patch:
    call hd_icfg_patch
    jc .fail
    xor bx, bx
    xor dx, dx
    mov si, hd_s_cfg
    call OSAPI_FILE_WRITE_SYS
    jc .fail
    mov si, hd_s_icfgok
    mov byte [hd_icfgres], 1
    jmp short .report
.fail:
    mov si, hd_s_icfgbad
.report:
    call hd_ivol_back
    call hd_ilog
    pop es
.out:
    jmp os88_r_bp

; A requested On is invalid if its file did not arrive on the destination.
; Leave all choices unapplied on failure. The operator can see the warning
; and complete setup or correct the choice in the installed Drivers page.
hd_icfg_files:
    xor bx, bx
    xor cx, cx
    xor di, di
.row:
    mov si, [hd_icfgtab+di]
    mov ax, [hd_icfgtab+di+2]
    test [hd_icfgwant], ax
    jz .next
    xor dx, dx
    call OSAPI_FILE_READ         ; zero capacity tests size before file data
    jnc .bad                     ; an empty file cannot be a driver
    cmp ax, FERR_BIG
    jne .bad
.next:
    add di, 4
    cmp di, hd_icfgtabend - hd_icfgtab
    jb .row
    clc
    ret
.bad:
    stc
    ret

; AX = length, ES:0 = complete generation-3 SYSTEM.CFG. Mutate only the
; two bitmap records. A missing record is inserted before the terminator
; and all bytes following it (including the desktop shortcut trailer).
; Final valid duplicate records win, matching the kernel's parser.
; CF clear and CX = new length. Never write disk on a parse failure.
hd_icfg_patch:
    cmp ax, 12
    jb .bad
    cmp ax, HDC_CAP - HDC_ADD
    ja .bad
    cmp word [es:0], 'O8'
    jne .bad
    cmp word [es:2], '8C'
    jne .bad
    cmp word [es:4], 'FG'
    jne .bad
    cmp word [es:6], 0
    jne .bad
    cmp word [es:8], 3
    jne .bad
    mov dx, ax
    mov si, 10
    xor bx, bx                  ; last valid DW data offset
    xor di, di                  ; last valid DA data offset
.record:
    mov cx, dx
    sub cx, si
    cmp cx, 2
    jb .bad
    mov ax, [es:si]
    or ax, ax
    jz .term
    cmp cx, 4
    jb .bad
    sub cx, 4
    xor ah, ah
    mov al, [es:si+3]
    cmp ax, cx
    ja .bad
    add si, 4
    cmp word [es:si-2], 0x0201  ; version 1, two bytes
    jne .next
    cmp word [es:si-4], 'DW'
    jne .answered
    mov bx, si
    jmp short .next
.answered:
    cmp word [es:si-4], 'DA'
    jne .next
    mov di, si
.next:
    add si, ax
    jmp short .record
.bad:
    stc
    ret
.term:
    mov [hd_icfgend], si
    xor ax, ax
    or bx, bx
    jz .legacy
    mov ax, [es:bx]
.legacy:
    mov cx, ax                  ; without DA, existing ON bits were answers
    or di, di
    jz .values
    mov cx, [es:di]
.values:
    or cx, [hd_icfgans]
    mov si, [hd_icfgans]
    not si
    and ax, si
    or ax, [hd_icfgwant]
    test byte [hd_icfgans], 1 << 4  ; Ethernet answered: the retired PCI
    jz .keep11                  ; row's bit 11, which the kernel reads as
    and ah, 0xF7                ; Ethernet, must not override it (72.25)
.keep11:
    or bx, bx
    jnz .want
    push cx
    mov cx, 'DW'
    call hd_icfg_insert
    mov bx, si
    pop cx
.want:
    mov [es:bx], ax
    or di, di
    jnz .answer
    mov ax, cx
    mov cx, 'DA'
    call hd_icfg_insert
    mov di, si
    mov cx, ax
.answer:
    mov [es:di], cx
    mov cx, dx
    clc
    ret

; Insert a six-byte record with key CX before the terminator. Return its
; data offset in SI and the new length in DX. Both limbs are within ES.
hd_icfg_insert:
    push ax
    push di
    push ds
    mov si, dx
    dec si
    mov di, si
    add di, 6
    push cx
    mov cx, dx
    sub cx, [hd_icfgend]
    push es
    pop ds
    std
    rep movsb
    cld
    pop cx
    pop ds
    mov si, [hd_icfgend]
    mov [es:si], cx
    mov word [es:si+2], 0x0201
    add si, 4
    add word [hd_icfgend], 6
    add dx, 6
    pop di
    pop ax
    ret

%endif
