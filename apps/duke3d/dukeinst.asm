; =============================================================================
; os8088 - apps/duke3d/dukeinst.asm (SPEC.md 144.6)
;
; Four-disk 1.44 MB installer for Duke Nukem 3D (Shareware v1.3D).
; Runs on kern_mega and kern_big (pure 8086, OS88_HIGH, OS88_REGION_MOVABLE).
;
; Installs from A:/B: Disk 1..4 into <HD>:\DUKE3D\:
;   - Disk 1: DUKE3D.O88, COPYING, BUILDLIC.TXT, and DUKE3D.P1
;   - Disks 2..4: DUKE3D.P2..DUKE3D.P4
; Each DKP1 part contains <=16 KB blocks (raw or RFC 1951 raw DEFLATE) with
; per-block Adler-32 checksums reconstructing DUKE32.BIN and DUKE3D.GRP.
; =============================================================================

%include "os88api.inc"

    OS88_HEADER 'Duke3D Setup', di_entry, OS88_F_ICON, OS88_STACK_DEFAULT | OS88_HIGH | OS88_HIGHMEM

    OS88_ICON16
di_icon_data:
%include "dukeicon.inc"
    OS88_ICON16_END

DI_CW       equ 320
DI_FRW      equ 322
DI_FRH      equ 152

DI_BAR_X1   equ 12
DI_BAR_Y1   equ 76
DI_BAR_X2   equ 308
DI_BAR_Y2   equ 92
DI_BAR_W    equ 293                 ; inner bar pixels (DI_BAR_X2-2 - (DI_BAR_X1+2) + 1)

ST_PICK     equ 0                   ; ready to install / choose target HDD
ST_STEP     equ 1                   ; inflating DKP1 blocks in ONWAKE
ST_WAITDISK equ 2                   ; waiting for user to swap to Disk N and click Continue
ST_DONE     equ 3                   ; finished successfully
ST_ERR      equ 4                   ; failed (user can Close)

DI_BLK_N    equ 8                   ; blocks processed per ONWAKE turn (128 KB raw)
DI_WSEQ_SZ  equ 16384               ; copy buffer = di_outbuf: a cluster multiple up to 16 KB
DI_RBUF_SZ  equ 8192                ; sector-aligned read buffer for DKP1 (16 sectors)

ACT_NONE    equ 0
ACT_START   equ 1
ACT_CONT    equ 2
ACT_CANCEL  equ 3

; -----------------------------------------------------------------------------
; Entry point (ES = KERNEL_SEG, lock not held)
; out: CF = 0, BX = window ptr (or CF = 1 to abort)
; -----------------------------------------------------------------------------
di_entry:
    push si
    push dx
    call OSAPI_FILE_HERE            ; DX = launch cluster, BL = launch volume
    mov [di_srcvol], bl
    mov [di_srccl], dx

    call di_scan_vols               ; discover fixed HDD volumes -> di_vols
    cmp byte [di_volcnt], 0
    jne .has_hd
    mov byte [di_state], ST_ERR
    mov si, di_m_nohd
    call di_set_status
    jmp short .mkwin
.has_hd:
    mov byte [di_state], ST_PICK
    mov byte [di_disk], 1
    call di_set_pick_status

.mkwin:
    mov si, di_tpl
    call OSAPI_WM_CREATE            ; BX = win ptr
    jc .fail
    mov [di_win], bx
    OS88_REGION_MOVABLE
    mov ax, [di_win]
    mov bx, di_btrec
    mov dx, di_onclick
    call os88ui_btninit
    mov bx, [di_win]
    clc
    jmp short .out
.fail:
    stc
.out:
    pop dx
    pop si
    ret

; -----------------------------------------------------------------------------
; Window template & class
; -----------------------------------------------------------------------------
di_tpl:
    dw 159, 24, DI_FRW, DI_FRH
    dw di_ttl, di_cls

    OS88_CLASS di_cls, 0, PAINT, di_paint, ONKEY, di_onkey, \
               ONCLICK, os88ui_btnclick, ONWAKE, di_onwake, \
               ONCLOSE, di_onclose, ONMOUSEUP, di_onup, \
               ONDRAG, di_ondrag

di_ttl:         db 'Duke3D Setup', 0
di_head1:       db 'Duke Nukem 3D Installer', 0
di_head2:       db 'Shareware v1.3D (4 disks -> HDD)', 0

di_s_install:   db 'Install', 0
di_s_cont:      db 'Continue', 0
di_s_close:     db 'Close', 0
di_s_cancel:    db 'Cancel', 0
di_s_drive:     db 'Drive', 0
di_s_scq:       db 'Do you want a shortcut on your desktop?', 0
di_s_sccap:     db 'Duke3D', 0
di_s_scpath:    db 'DUKE3D\DUKE3D.O88', 0

di_s_dir:       db 'DUKE3D', 0
di_f_pkg:       db 'DUKE3D.O88', 0
di_f_copy:      db 'COPYING', 0
di_f_lic:       db 'BUILDLIC.TXT', 0
di_f_bin:       db 'DUKE32.BIN', 0
di_f_grp:       db 'DUKE3D.GRP', 0
di_f_part_tpl:  db 'DUKE3D.P1', 0

di_m_nohd:      db 'No hard disk found', 0
di_m_ready:     db 'Ready from X: (4 disks, ~11.1 MB)', 0
di_m_copying:   db 'Copying program files...', 0
di_m_unpack:    db 'Disk X/4: unpacking Duke3D...', 0
di_m_swap:      db 'Insert Disk X of 4 in Y:, Continue', 0
di_m_done:      db 'Installed to X:\DUKE3D', 0
di_m_err:       db 'Install failed - check disk/space', 0
di_m_tgt_none:  db 'Target: (none)', 0
di_m_tgt_fmt:   db 'Target: X:\DUKE3D', 0

TOASTSTR di_t_nospace,   'Need 12 MB free on disk'
TOASTSTR di_t_badpart,   'Bad DUKE3D archive part'
TOASTSTR di_t_wrongdisk, 'Wrong disk inserted'
TOASTSTR di_t_corrupt,   'Corrupt archive block'
TOASTSTR di_t_writeerr,  'Write error on hard disk'
TOASTSTR di_t_bigclus,   'Cluster 32,768 too big'
TOASTSTR di_t_notdir,    'DUKE3D is not a folder'
TOASTSTR di_t_done,      'Duke3D installed'

di_btlbl:   dw di_s_install, di_s_cancel, di_s_drive
di_btflg:   dw OS88UI_FILL, OS88UI_FILL, OS88UI_FILL
    OS88UI_BTNREC di_btrec, di_r1, di_btlbl, di_btflg, 3, di_geom

; =============================================================================
; di_sv / di_rs - preserve AX..DI and ES around handlers (thewire.asm idiom)
; =============================================================================
di_sv:
    ; STKBALANCE-OK: banks seven registers + di_rs under caller return address
    push bx
    mov bx, sp
    xchg ax, [ss:bx+2]
    push cx
    push dx
    push si
    push di
    push es
    mov bx, di_rs
    push bx
    push ax
    mov bx, sp
    mov ax, [ss:bx+16]
    mov bx, [ss:bx+14]
    ret
di_rs:
    ; STKBALANCE-OK: reached by `ret` of a routine that started with `call di_sv`
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; di_scan_vols - find all real fixed disks (VK_FIXED, AH != VT_FILE)
; =============================================================================
di_scan_vols:
    push ax
    push bx
    push si
    xor bx, bx
    mov byte [di_volcnt], 0
    mov byte [di_volsel], 0
.l:
    mov al, bl
    call OSAPI_VOL_KIND
    jc .next
    cmp al, VK_FIXED
    jne .next
    cmp ah, VT_FILE
    je .next
    mov si, di_vols
    mov al, [di_volcnt]
    xor ah, ah
    add si, ax
    mov [si], bl
    inc byte [di_volcnt]
    cmp byte [di_volcnt], 8
    jae .done
.next:
    inc bx
    cmp bl, 8
    jb .l
.done:
    cmp byte [di_volcnt], 0
    je .out
    mov al, [di_vols]
    mov [di_dstvol], al
.out:
    pop si
    pop bx
    pop ax
    ret

; =============================================================================
; di_geom - compute screen rects for all 3 buttons from OSAPI_WM_CONTENT
; =============================================================================
di_geom:
    push ax
    push bx
    push cx
    push dx
    mov bx, [di_win]
    call OSAPI_WM_CONTENT           ; AX = ox, DX = oy
    mov [di_ox], ax
    mov [di_oy], dx

    ; Button 1: (ox+12, oy+104) .. (ox+104, oy+122)
    mov cx, ax
    add cx, 12
    mov [di_r1+0], cx
    mov [di_r1+4], cx
    add word [di_r1+4], 92
    mov cx, dx
    add cx, 104
    mov [di_r1+2], cx
    mov [di_r1+6], cx
    add word [di_r1+6], 18

    ; Button 2: (ox+114, oy+104) .. (ox+204, oy+122)
    mov cx, ax
    add cx, 114
    mov [di_r2+0], cx
    mov [di_r2+4], cx
    add word [di_r2+4], 90
    mov cx, dx
    add cx, 104
    mov [di_r2+2], cx
    mov [di_r2+6], cx
    add word [di_r2+6], 18

    ; Button 3: (ox+214, oy+104) .. (ox+308, oy+122)
    mov cx, ax
    add cx, 214
    mov [di_r3+0], cx
    mov [di_r3+4], cx
    add word [di_r3+4], 94
    mov cx, dx
    add cx, 104
    mov [di_r3+2], cx
    mov [di_r3+6], cx
    add word [di_r3+6], 18

    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; String formatters (opaque 37-char padded rows -> zero transparent text)
; =============================================================================
; di_set_status - SI = NUL string -> padded to 37 spaces at di_sbuf
di_set_status:
    push ax
    push cx
    push si
    push di
    push es
    push ds
    pop es
    mov di, di_sbuf
    mov cx, 37
.cp:
    lodsb
    or al, al
    jz .pad
    stosb
    dec cx
    jnz .cp
    jmp short .nul
.pad:
    mov al, ' '
    rep stosb
.nul:
    mov byte [di], 0
    pop es
    pop di
    pop si
    pop cx
    pop ax
    ret

di_set_pick_status:
    push ax
    push si
    mov si, di_m_ready
    call di_set_status
    mov al, [di_srcvol]
    add al, 'A'
    mov [di_sbuf + 11], al
    pop si
    pop ax
    ret

di_fmt_target:
    push ax
    push cx
    push si
    push di
    push es
    push ds
    pop es
    mov di, di_tbuf
    cmp byte [di_volcnt], 0
    jne .ok
    mov si, di_m_tgt_none
    jmp short .cp
.ok:
    mov si, di_m_tgt_fmt
.cp:
    mov cx, 37
.l:
    lodsb
    or al, al
    jz .pad
    stosb
    dec cx
    jnz .l
    jmp short .nul
.pad:
    mov al, ' '
    rep stosb
.nul:
    mov byte [di], 0
    cmp byte [di_volcnt], 0
    je .out
    mov al, [di_dstvol]
    add al, 'A'
    mov [di_tbuf + 8], al
.out:
    pop es
    pop di
    pop si
    pop cx
    pop ax
    ret

; =============================================================================
; Paint helpers (UI lock held)
; =============================================================================
di_paint:
    call di_sv
    call di_geom
    mov bx, [di_win]
    call OSAPI_WM_OBSCURED
    jc .out

    ; Clear content white once on full paint
    mov al, CWHITE
    call OSAPI_SET_COLOR
    mov ax, [di_ox]
    mov bx, [di_oy]
    mov cx, ax
    add cx, DI_CW - 1
    mov dx, bx
    add dx, DI_FRH - 22
    call OSAPI_GFX_FILL

    ; Static titles
    mov cx, [di_ox]
    add cx, 12
    mov dx, [di_oy]
    add dx, 8
    mov si, di_head1
    mov al, CBLACK
    mov ah, CWHITE
    call OSAPI_FONT_RUN

    mov cx, [di_ox]
    add cx, 12
    mov dx, [di_oy]
    add dx, 22
    mov si, di_head2
    mov al, CBLACK
    mov ah, CWHITE
    call OSAPI_FONT_RUN

    call di_draw_dyn
    call di_dbtns
.out:
    ret

; di_draw_dyn - draw target row, status row, and progress bar (lock held)
di_draw_dyn:
    call di_sv
    call di_fmt_target
    mov cx, [di_ox]
    add cx, 12
    mov dx, [di_oy]
    add dx, 40
    mov si, di_tbuf
    mov al, CBLACK
    mov ah, CWHITE
    call OSAPI_FONT_RUN

    mov cx, [di_ox]
    add cx, 12
    mov dx, [di_oy]
    add dx, 58
    mov si, di_sbuf
    mov al, CBLACK
    mov ah, CWHITE
    call OSAPI_FONT_RUN

    call di_draw_bar
    ret

; di_draw_bar - compute filled width in [0..DI_BAR_W] cleanly without 32-bit div
; Uses repeated 16-bit scaling: done_kb = done_raw >> 10, total_kb = total_raw >> 10
di_draw_bar:
    call di_sv
    mov al, CBLACK
    call OSAPI_SET_COLOR
    mov ax, [di_ox]
    add ax, DI_BAR_X1
    mov bx, [di_oy]
    add bx, DI_BAR_Y1
    mov cx, [di_ox]
    add cx, DI_BAR_X2
    mov dx, [di_oy]
    add dx, DI_BAR_Y2
    call OSAPI_GFX_FRAME

    ; Compute fill = min(DI_BAR_W, (done >> 10) * DI_BAR_W / (total >> 10))
    xor si, si                      ; SI = fill_w (0..DI_BAR_W)
    mov bx, [di_total_raw + 0]
    mov dx, [di_total_raw + 2]
    or bx, dx
    jz .got_w
    ; total_kb in BX = total_raw / 1024 (at most ~11,500)
    mov ax, [di_total_raw + 0]
    mov dx, [di_total_raw + 2]
    call di_shr10                   ; BX = total_kb
    or bx, bx
    jz .got_w

    mov ax, [di_done_raw + 0]
    mov dx, [di_done_raw + 2]
    push bx
    call di_shr10                   ; BX = done_kb
    mov ax, bx
    pop bx                          ; BX = total_kb
    cmp ax, bx
    jb .mul
    mov si, DI_BAR_W
    jmp short .got_w
.mul:
    mov cx, DI_BAR_W
    mul cx                          ; DX:AX = done_kb * 293 (fits 32 bits, ~3.4M)
    div bx                          ; AX = fill_w
    cmp ax, DI_BAR_W
    jbe .okw
    mov ax, DI_BAR_W
.okw:
    mov si, ax
.got_w:
    ; Draw filled left region if SI > 0
    or si, si
    jz .unfilled
    mov al, CBLACK
    call OSAPI_SET_COLOR
    mov ax, [di_ox]
    add ax, DI_BAR_X1 + 2
    mov bx, [di_oy]
    add bx, DI_BAR_Y1 + 2
    mov cx, ax
    add cx, si
    dec cx
    mov dx, [di_oy]
    add dx, DI_BAR_Y2 - 2
    call OSAPI_GFX_FILL

.unfilled:
    cmp si, DI_BAR_W
    jae .done
    mov al, CWHITE
    call OSAPI_SET_COLOR
    mov ax, [di_ox]
    add ax, DI_BAR_X1 + 2
    add ax, si
    mov bx, [di_oy]
    add bx, DI_BAR_Y1 + 2
    mov cx, [di_ox]
    add cx, DI_BAR_X2 - 2
    mov dx, [di_oy]
    add dx, DI_BAR_Y2 - 2
    call OSAPI_GFX_FILL
.done:
    ret

; di_shr10 - in DX:AX = 32-bit unsigned -> out BX = (DX:AX >> 10) clamped to 16 bits
di_shr10:
    push cx
    mov cl, 10
    shr ax, cl
    mov cl, 6
    shl dx, cl
    or ax, dx
    mov bx, ax
    pop cx
    ret

; di_dbtns - update button labels/flags from di_state and paint all 3 buttons
di_dbtns:
    call di_sv
    mov al, [di_state]
    cmp al, ST_PICK
    je .st_pick
    cmp al, ST_STEP
    je .st_step
    cmp al, ST_WAITDISK
    je .st_wait
    ; ST_DONE or ST_ERR
    mov word [di_btlbl + 0], di_s_close
    mov word [di_btflg + 0], OS88UI_FILL
    mov word [di_btflg + 2], OS88UI_FILL | OS88UI_DIS
    mov word [di_btflg + 4], OS88UI_FILL | OS88UI_DIS
    jmp short .draw
.st_pick:
    mov word [di_btlbl + 0], di_s_install
    mov ax, OS88UI_FILL
    cmp byte [di_volcnt], 0
    jne .p1_ok
    or ax, OS88UI_DIS
.p1_ok:
    mov [di_btflg + 0], ax
    mov word [di_btflg + 2], OS88UI_FILL
    mov ax, OS88UI_FILL
    cmp byte [di_volcnt], 1
    ja .d_ok
    or ax, OS88UI_DIS
.d_ok:
    mov [di_btflg + 4], ax
    jmp short .draw
.st_step:
    mov word [di_btlbl + 0], di_s_install
    mov word [di_btflg + 0], OS88UI_FILL | OS88UI_DIS
    mov word [di_btflg + 2], OS88UI_FILL
    mov word [di_btflg + 4], OS88UI_FILL | OS88UI_DIS
    jmp short .draw
.st_wait:
    mov word [di_btlbl + 0], di_s_cont
    mov word [di_btflg + 0], OS88UI_FILL
    mov word [di_btflg + 2], OS88UI_FILL
    mov word [di_btflg + 4], OS88UI_FILL | OS88UI_DIS

.draw:
    mov cx, 1
.l:
    mov bx, di_btrec
    mov al, cl
    call os88ui_btn
    inc cx
    cmp cl, 3
    jbe .l
    ret

; di_repaint_locked - repaint dynamic area + buttons when gfx lock is already held
di_repaint_locked:
    call di_sv
    mov bx, [di_win]
    call OSAPI_WM_OBSCURED
    jc .out
    call di_geom
    call di_draw_dyn
    call di_dbtns
.out:
    ret

; di_redraw - acquire gfx lock and repaint dynamic area + buttons (ONWAKE only)
di_redraw:
    call di_sv
    mov ax, KERNEL_SEG
    mov es, ax
    mov bx, [di_win]
    call OSAPI_WM_OBSCURED
    jc .out
    call OSAPI_GFX_LOCK
    call di_geom
    call di_draw_dyn
    call di_dbtns
    call OSAPI_GFX_UNLOCK
.out:
    ret

; di_redraw_bar - acquire gfx lock and repaint ONLY the progress bar (ST_STEP hot path)
di_redraw_bar:
    call di_sv
    mov ax, KERNEL_SEG
    mov es, ax
    mov bx, [di_win]
    call OSAPI_WM_OBSCURED
    jc .out
    call OSAPI_GFX_LOCK
    call di_geom
    call di_draw_bar
    call OSAPI_GFX_UNLOCK
.out:
    ret

; =============================================================================
; Input & Window events
; =============================================================================
di_onclick:
    ; Called by os88ui_btnclick when press misses buttons: nothing to do
    ret

di_ondrag:
    call di_sv
    mov bx, di_btrec
    push si
    call os88ui_btndrag
    pop si
    ret

di_onup:
    call di_sv
    mov bx, di_btrec
    push si
    call os88ui_btnup               ; AX = 1..3 fired, 0 none
    pop si
    or ax, ax
    jz .out
    cmp ax, 1
    je .act1
    cmp ax, 2
    je .act2
    cmp ax, 3
    je .act3
.out:
    ret
.act1:
    jmp di_do_primary
.act2:
    jmp di_do_cancel
.act3:
    jmp di_do_drive

di_onkey:
    call di_sv
    cmp al, 13                      ; Return
    je .retk
    cmp al, 27                      ; Esc
    je .esck
    ret
.retk:
    test word [di_btflg + 0], OS88UI_DIS
    jnz .out
    jmp di_do_primary
.esck:
    test word [di_btflg + 2], OS88UI_DIS
    jnz .close_if_done
    jmp di_do_cancel
.close_if_done:
    test word [di_btflg + 0], OS88UI_DIS
    jnz .out
    jmp di_do_primary
.out:
    ret

di_onclose:
    cmp byte [di_wrote], 0
    jne .defer
    call di_close_fsop              ; preserves all registers; no disk I/O under lock
    clc                             ; CF = 0 allows close
    ret
.defer:                             ; mid-install: the wake deletes the partial
    push bx                         ; files, then closes (SPEC.md 75.2)
    mov byte [di_pending_act], ACT_CANCEL
    mov bx, [di_win]
    call OSAPI_WM_WAKE
    pop bx
    stc                             ; CF = 1 refuses this close
    ret

; =============================================================================
; Button Actions (UI callbacks, lock held - defer disk I/O to di_onwake)
; =============================================================================
di_do_drive:
    cmp byte [di_state], ST_PICK
    jne .out
    cmp byte [di_volcnt], 1
    jbe .out
    mov al, [di_volsel]
    inc al
    cmp al, [di_volcnt]
    jb .wrap
    xor al, al
.wrap:
    mov [di_volsel], al
    xor ah, ah
    mov si, di_vols
    add si, ax
    mov al, [si]
    mov [di_dstvol], al
    call di_repaint_locked
.out:
    ret

di_do_cancel:
    mov byte [di_pending_act], ACT_CANCEL
    mov bx, [di_win]
    call OSAPI_WM_WAKE
    ret

di_do_primary:
    mov al, [di_state]
    cmp al, ST_PICK
    je .req_start
    cmp al, ST_WAITDISK
    je .req_cont
    cmp al, ST_DONE
    je .close
    cmp al, ST_ERR
    je .close
    ret
.req_start:
    cmp byte [di_volcnt], 0
    je .out
    mov byte [di_pending_act], ACT_START
    mov bx, [di_win]
    call OSAPI_WM_WAKE
    ret
.req_cont:
    mov byte [di_pending_act], ACT_CONT
    mov bx, [di_win]
    call OSAPI_WM_WAKE
.out:
    ret
.close:
    mov bx, [di_win]
    call OSAPI_WM_CLOSE
    ret

; --- ACT_START (run in di_onwake, lock NOT held) -----------------------------
di_act_start:
    ; Check >= 12 MB free on dst_vol (12 MB = 12,582,912 = 192 * 65536 -> DX >= 192)
    mov bl, [di_dstvol]
    xor dx, dx
    call OSAPI_FILE_GOTO_QM
    jc .no_hdd
    call OSAPI_FILE_DFREE           ; DX:AX = free bytes, BX = secs/clus
    jc .no_hdd
    cmp bx, 32                      ; payload appends 16 KB chunks: every chunk
    ja .big_clus                    ; but the last a whole cluster (SPEC.md 18.4.9)
    cmp dx, 192
    jae .space_ok
    mov si, di_t_nospace
    call di_toast
    ret
.no_hdd:
    mov si, di_t_writeerr
    call di_toast
    ret
.big_clus:
    mov si, di_t_bigclus            ; SecPerClus 64 is the only one above 32
    call di_toast
    ret

.space_ok:
    ; Ensure DUKE3D folder exists and record its first cluster in [di_dstcl]
    mov si, di_s_dir
    call OSAPI_FILE_MKDIR
    jnc .find_dir
    cmp ax, FERR_EXIST
    jne .no_hdd
    call di_find_duke3d_dir         ; it exists: as a folder, or as a file
    jnc .dir_ok
    mov si, di_t_notdir
    call di_toast
    ret
.find_dir:
    call di_find_duke3d_dir
    jc .no_hdd
.dir_ok:

    ; Validate DUKE3D.P1 header on src_vol before starting
    mov byte [di_disk], 1
    call di_open_part
    jc .out

    ; Begin one OSAPI_FS_OP wrapping the install (raw + compressed approx read+write)
    mov ax, [di_total_raw + 0]
    mov dx, [di_total_raw + 2]
    add ax, 0xEC80                  ; + 5,500,000 bytes (0x0053EC80)
    adc dx, 0x0053
    mov cx, ax
    call OSAPI_FS_OP
    jc .skip_fsop
    mov byte [di_fsop_open], 1
.skip_fsop:

    ; Update status and copy DUKE3D.O88, COPYING, BUILDLIC.TXT to dst_vol:\DUKE3D
    mov si, di_m_copying
    call di_set_status
    call di_redraw

    mov byte [di_wrote], 1          ; from here a failure deletes what it wrote
    mov si, di_f_pkg
    call di_copy_small_file
    jc .copy_fail
    mov si, di_f_copy
    call di_copy_small_file
    jc .copy_fail
    mov si, di_f_lic
    call di_copy_small_file
    jc .copy_fail

    ; Re-open DUKE3D.P1 buffered stream past its 16-byte header
    mov byte [di_cur_file], 0xFF
    mov word [di_done_raw + 0], 0
    mov word [di_done_raw + 2], 0
    call di_rstream_reset
    mov di, di_inbuf
    mov cx, 16
    call di_read_bytes
    jc .bad_part_start
    mov word [di_blk_idx], 0
    mov byte [di_state], ST_STEP
    call di_set_unpack_status
    call di_redraw
    mov bx, [di_win]
    call OSAPI_WM_WAKE
    ret

.bad_part_start:
    call di_cleanup
    mov si, di_t_badpart
    call di_toast
    ret
.copy_fail:
    jmp di_fail_write
.out:
    ret

; --- ACT_CONT (run in di_onwake, lock NOT held) ------------------------------
di_act_cont:
    call di_open_part               ; validates DKP1 + di_disk and positions past 16B header
    jc .out
    mov word [di_blk_idx], 0
    mov byte [di_state], ST_STEP
    call di_set_unpack_status
    call di_redraw
    mov bx, [di_win]
    call OSAPI_WM_WAKE
.out:
    ret

di_set_unpack_status:
    push ax
    push si
    mov si, di_m_unpack
    call di_set_status
    mov al, [di_disk]
    add al, '0'
    mov [di_sbuf + 5], al
    pop si
    pop ax
    ret

di_set_swap_status:
    push ax
    push si
    mov si, di_m_swap
    call di_set_status
    mov al, [di_disk]
    add al, '0'
    mov [di_sbuf + 12], al
    mov al, [di_srcvol]
    add al, 'A'
    mov [di_sbuf + 22], al
    pop si
    pop ax
    ret

; =============================================================================
; di_onwake - unpack DI_BLK_N blocks per turn (UI task, lock NOT held)
; =============================================================================
di_onwake:
    call di_sv
    mov al, [di_pending_act]
    mov byte [di_pending_act], ACT_NONE
    cmp al, ACT_CANCEL
    je .do_cancel
    cmp al, ACT_START
    je .do_start
    cmp al, ACT_CONT
    je .do_cont
    cmp byte [di_state], ST_STEP
    je .do_step
    ret
.do_cancel:
    call di_cleanup
    mov bx, [di_win]
    call OSAPI_WM_CLOSE
    ret
.do_start:
    jmp di_act_start
.do_cont:
    jmp di_act_cont
.do_step:
    mov byte [di_in_batch], 1
    call OSAPI_BATCH_BEGIN
    mov word [di_step_left], DI_BLK_N

.loop:
    mov ax, [di_blk_idx]
    cmp ax, [di_blk_cnt]
    jae .part_done

    ; Read 10-byte record header via sector-aligned buffered stream
    mov di, di_inbuf
    mov cx, 10
    call di_read_bytes
    jnc .hdr_ok
    jmp .fail_bad
.hdr_ok:

    mov al, [di_inbuf + 0]
    mov [di_rec_fidx], al
    mov al, [di_inbuf + 1]
    mov [di_rec_meth], al
    mov ax, [di_inbuf + 2]
    mov [di_rec_clen], ax
    mov ax, [di_inbuf + 4]
    mov [di_rec_rlen], ax
    mov ax, [di_inbuf + 6]
    mov [di_rec_adler + 0], ax
    mov ax, [di_inbuf + 8]
    mov [di_rec_adler + 2], ax

    ; Bounds check comp_len / raw_len <= 16384
    mov cx, [di_rec_clen]
    cmp cx, 16384
    jbe .clen_ok
    jmp .fail_corrupt
.clen_ok:
    cmp word [di_rec_rlen], 16384
    jbe .rlen_ok
    jmp .fail_corrupt
.rlen_ok:

    ; Read comp_len payload bytes into di_inbuf
    or cx, cx
    jnz .read_pay
    jmp .fail_corrupt
.read_pay:
    mov di, di_inbuf
    call di_read_bytes
    jnc .pay_ok
    jmp .fail_bad
.pay_ok:

    ; Decompress or copy di_inbuf -> di_outbuf
    cmp byte [di_rec_meth], 0
    je .stored
    cmp byte [di_rec_meth], 1
    je .deflated
    jmp .fail_corrupt
.stored:
    mov cx, [di_rec_rlen]
    cmp cx, [di_rec_clen]
    je .copy_raw
    jmp .fail_corrupt
.copy_raw:
    push ds
    pop es
    mov si, di_inbuf
    mov di, di_outbuf
    cld
    rep movsb
    jmp short .check_adler

.deflated:
    push ds
    pop es
    mov si, di_inbuf
    mov di, di_outbuf
    mov cx, [di_rec_rlen]
    mov dx, [di_rec_clen]
    call di_inflate
    jnc .check_adler
    jmp .fail_corrupt

.check_adler:
    mov si, di_outbuf
    mov cx, [di_rec_rlen]
    call di_adler32                 ; DX:AX = Adler-32
    cmp ax, [di_rec_adler + 0]
    je .adl_hi
    jmp .fail_corrupt
.adl_hi:
    cmp dx, [di_rec_adler + 2]
    je .write_out
    jmp .fail_corrupt

.write_out:
    ; Switch to dst_vol:\DUKE3D and append di_outbuf[0..raw_len) via held WSEQ
    mov bl, [di_dstvol]
    mov dx, [di_dstcl]
    call OSAPI_FILE_GOTO_QM
    jnc .got_dst
    jmp .fail_write
.got_dst:
    mov al, [di_rec_fidx]
    cmp al, [di_cur_file]
    je .same_file
    cmp byte [di_cur_file], 0xFF
    je .open_next
    cmp al, [di_cur_file]           ; AL = record's file_idx: going back to an
    jb .fidx_back                   ; earlier file would truncate it
    xor al, al                      ; final commit + close previous output file
    call di_w_flush
    jnc .open_next
    jmp .fail_write
.open_next:
    mov al, [di_rec_fidx]
    cmp al, 1
    jbe .fidx_ok
    jmp .fail_corrupt
.fidx_ok:
    mov [di_cur_file], al
    call di_cur_fname
    push ds
    pop es
    xor cx, cx
    xor dx, dx
    call OSAPI_FILE_WRITE
    jnc .opened_ok
    jmp .fail_write
.opened_ok:
    mov word [di_wtok], 0

.same_file:
    push ds
    pop es
    call di_cur_fname
    mov bx, di_outbuf
    mov cx, [di_rec_rlen]
    mov di, [di_wtok]
    mov al, WSEQF_HELD
    call OSAPI_FILE_WRITE_SEQ
    jnc .wtok_ok
    cmp ax, FERR_NAME
    je .wfallback
    jmp .fail_write
.wfallback:
    mov dx, -1
    call OSAPI_FILE_WRITE_AT
    jnc .wfallback_ok
    jmp .fail_write
.wfallback_ok:
    xor di, di
.wtok_ok:
    mov [di_wtok], di

    ; Advance counters
    mov ax, [di_rec_rlen]
    add word [di_done_raw + 0], ax
    adc word [di_done_raw + 2], 0
    inc word [di_blk_idx]

    dec word [di_step_left]
    jz .turn_end
    jmp .loop

.turn_end:
    mov al, WSEQF_CKPT
    call di_w_flush
    jc .fail_write
    call di_batch_end
    call di_redraw_bar
    mov bx, [di_win]
    call OSAPI_WM_WAKE
    jmp .out

.part_done:
    cmp byte [di_disk], 4
    jae .all_done
    mov al, WSEQF_CKPT
    call di_w_flush
    jc .fail_write
    call di_batch_end
    inc byte [di_disk]
    mov byte [di_state], ST_WAITDISK
    call di_set_swap_status
    call di_redraw
    jmp short .out

.fidx_back:
    jmp .fail_corrupt

.all_done:
    mov ax, [di_done_raw + 0]       ; a short or mixed set passes every block's
    cmp ax, [di_total_raw + 0]      ; Adler-32: the sum is what proves it whole
    jne .fidx_back
    mov ax, [di_done_raw + 2]
    cmp ax, [di_total_raw + 2]
    jne .fidx_back
    ; Close output stream on dst_vol:\DUKE3D and close batch + OSAPI_FS_OP
    xor al, al
    call di_w_flush
    jc .fail_write
    mov byte [di_cur_file], 0xFF
    call di_batch_end
    call di_close_fsop
    mov byte [di_wrote], 0          ; complete: nothing left to take back
    mov byte [di_state], ST_DONE
    mov si, di_m_done
    call di_set_status
    mov al, [di_dstvol]
    add al, 'A'
    mov [di_sbuf + 13], al
    call di_redraw
    mov si, di_t_done
    call di_toast

    ; Prompt for desktop shortcut (SPEC.md 92.17; os88ui_ask requires gfx lock)
    call OSAPI_GFX_LOCK
    mov ax, KERNEL_SEG
    mov es, ax
    mov al, OS88UI_AYESNO
    mov bx, [di_win]
    mov si, di_s_scq
    mov di, di_onask
    call os88ui_ask
    call OSAPI_GFX_UNLOCK
.out:
    ret

.fail_bad:
    call di_cleanup
    mov byte [di_state], ST_ERR
    mov si, di_m_err
    call di_set_status
    call di_redraw
    mov si, di_t_badpart
    call di_toast
    ret

.fail_corrupt:
    call di_cleanup
    mov byte [di_state], ST_ERR
    mov si, di_m_err
    call di_set_status
    call di_redraw
    mov si, di_t_corrupt
    call di_toast
    ret

.fail_write:
    jmp di_fail_write

di_fail_write:
    call di_cleanup
    mov byte [di_state], ST_ERR
    mov si, di_m_err
    call di_set_status
    call di_redraw
    mov si, di_t_writeerr
    call di_toast
    ret

; =============================================================================
; di_onask - desktop shortcut prompt response (AL = 0 Yes)
; =============================================================================
di_onask:
    or al, al
    jnz .out
    call di_sv
    push ds
    pop es
    cld
    mov di, di_screc
    xor ax, ax
    mov cx, OSAPI_DI_SIZE / 2
    rep stosw

    mov al, [di_dstvol]
    mov [di_screc + OSAPI_DI_VOL], al
    mov byte [di_screc + OSAPI_DI_CELL], 0xFF
    mov byte [di_screc + OSAPI_DI_KIND], 1
    mov byte [di_screc + OSAPI_DI_STIK], 0

    mov si, di_s_scpath
    mov di, di_screc + OSAPI_DI_PATH
.cp1:
    lodsb
    stosb
    or al, al
    jnz .cp1

    mov si, di_s_sccap
    mov di, di_screc + OSAPI_DI_CAP
.cp2:
    lodsb
    stosb
    or al, al
    jnz .cp2

    mov si, di_icon_data
    mov di, di_screc + OSAPI_DI_BODY
    mov cx, 32
    rep movsw

    mov si, di_screc
    xor al, al
    call OSAPI_DESK_ITEM            ; remove existing link to same path if any
    mov si, di_screc
    mov al, 1
    call OSAPI_DESK_ITEM            ; add new link
.out:
    ret

; =============================================================================
; Helpers: directory lookup, part validation with media-changed retry, copy, CRC
; =============================================================================
di_cleanup:
    push ax
    push bx
    push dx
    push di
    cmp byte [di_cur_file], 0xFF
    je .no_f
    xor al, al
    call di_w_flush
    mov byte [di_cur_file], 0xFF
.no_f:
    call di_batch_end
    cmp byte [di_wrote], 0
    je .no_del
    mov byte [di_wrote], 0          ; a partial install must not be launchable:
    push si                         ; the launcher, the program and the GRP go
    mov bl, [di_dstvol]
    mov dx, [di_dstcl]
    call OSAPI_FILE_GOTO_QM
    jc .del_done
    mov si, di_f_pkg
    call OSAPI_FILE_DELETE          ; errors ignored: FERR_NOENT if never made
    mov si, di_f_bin
    call OSAPI_FILE_DELETE
    mov si, di_f_grp
    call OSAPI_FILE_DELETE
.del_done:
    pop si
.no_del:
    call di_close_fsop
    pop di
    pop dx
    pop bx
    pop ax
    ret

di_cur_fname:
    mov si, di_f_bin
    cmp byte [di_cur_file], 0
    je .out
    mov si, di_f_grp
.out:
    ret

; di_w_flush - AL = WSEQF_CKPT (checkpoint, keeps token hot) or 0 (final close)
di_w_flush:
    cmp byte [di_cur_file], 0xFF
    je .none
    push ax
    mov bl, [di_dstvol]
    mov dx, [di_dstcl]
    call OSAPI_FILE_GOTO_QM
    pop ax
    jc .err
    push ds
    pop es
    call di_cur_fname
    xor cx, cx
    mov di, [di_wtok]
    call OSAPI_FILE_WRITE_SEQ
    mov [di_wtok], di
    ret
.none:
    clc
.err:
    ret

di_batch_end:
    pushf
    cmp byte [di_in_batch], 0
    je .out
    mov byte [di_in_batch], 0
    call OSAPI_BATCH_END
.out:
    popf
    ret

di_close_fsop:
    cmp byte [di_fsop_open], 0
    je .out
    push cx
    push dx
    xor cx, cx
    xor dx, dx
    call OSAPI_FS_OP
    mov byte [di_fsop_open], 0
    pop dx
    pop cx
.out:
    ret

di_goto_src:
    mov bl, [di_srcvol]
    xor dx, dx
    cmp byte [di_disk], 1
    jne .go
    mov dx, [di_srccl]
.go:
    call OSAPI_FILE_GOTO_QM
    ret

; di_part_name - fills di_part_namebuf with 'DUKE3D.P' + ('0' + di_disk)
; out: SI = di_part_namebuf (preserves AX, BX, CX, DX, DI, DS, ES)
di_part_name:
    push ax
    push cx
    push si
    push di
    push es
    push ds
    pop es
    mov si, di_f_part_tpl
    mov di, di_part_namebuf
    mov cx, 10
    cld
    rep movsb
    mov al, [di_disk]
    add al, '0'
    mov [di_part_namebuf + 8], al
    pop es
    pop di
    pop si
    pop cx
    pop ax
    mov si, di_part_namebuf
    ret

; di_toast - show static toast DS:SI cleanly (ES = DS, CX = 0 per SPEC.md 59)
di_toast:
    push ax
    push cx
    push si
    push es
    push ds
    pop es
    xor cx, cx
    call OSAPI_TOAST
    pop es
    pop si
    pop cx
    pop ax
    ret

; di_rstream_reset - rewind buffered reader + rseq cursor (preserves all regs)
di_rstream_reset:
    push di
    mov word [di_rpos + 0], 0
    mov word [di_rpos + 2], 0
    mov word [di_rhead], 0
    mov word [di_rlen], 0
    mov byte [di_reof], 0
    mov di, di_rcur
    call os88_rseq_new
    pop di
    ret

; di_read_bytes - read exact CX bytes from DUKE3D.P[di_disk] into DS:DI
; Reads in DI_RBUF_SZ (4 KB) sector/cluster-aligned chunks (SPEC.md 18.4.4.2).
; in:  DS:DI = dst, CX = count (> 0)
; out: CF = 0 (DI += count), or CF = 1 (AX = FERR_* or 0 on unexpected EOF)
; preserves: BX, CX, DX, SI, ES
di_read_bytes:
    push bx
    push cx
    push dx
    push si
    push es
.more:
    or cx, cx
    jz .ok
    mov ax, [di_rlen]
    sub ax, [di_rhead]
    jnz .copy
    cmp byte [di_reof], 0
    jne .eof_err
    call di_goto_src
    jc .err
    call di_part_name               ; SI = 'DUKE3D.Pk'
    push di
    push cx
    push ds
    pop es
    mov bx, di_rbuf
    mov cx, DI_RBUF_SZ
    mov ax, [di_rpos + 0]
    mov dx, [di_rpos + 2]
    mov di, di_rcur
    call os88_rseq
    pop cx
    pop di
    jc .err
    or dx, dx
    jnz .full_chk
    or ax, ax
    jnz .got_chunk
.eof_err:
    mov byte [di_reof], 1
    xor ax, ax
    stc
    jmp short .err
.full_chk:
    mov ax, DI_RBUF_SZ
.got_chunk:
    mov [di_rlen], ax
    mov word [di_rhead], 0
    add word [di_rpos + 0], ax
    adc word [di_rpos + 2], 0
    cmp ax, DI_RBUF_SZ
    jae .copy
    mov byte [di_reof], 1
.copy:
    cmp ax, cx
    jbe .take_ok
    mov ax, cx
.take_ok:
    push cx
    push ds
    pop es
    mov si, di_rbuf
    add si, [di_rhead]
    mov cx, ax
    cld
    rep movsb
    add [di_rhead], ax
    pop cx
    sub cx, ax
    jmp .more
.ok:
    clc
.err:
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    ret

; di_open_part - read and validate DKP1 16-byte header for [di_disk]
; Retries once if BIOS 06h media-changed returns FERR_IO on swapped floppy.
; out: CF = 0 (sets di_blk_cnt, total_raw on disk 1, stream at byte 16), CF = 1 + toast
di_open_part:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es

    mov byte [di_retry], 1
.try:
    mov bl, [di_srcvol]
    xor dx, dx
    cmp byte [di_disk], 1
    jne .go_remount
    mov dx, [di_srccl]
.go_remount:
    call OSAPI_FILE_GOTO            ; unconditional remount (flushes dsk_rah + reads BPB/FAT/root)
    jnc .read
    cmp byte [di_retry], 0
    je .wrong                       ; no disk to read: not a bad part
    dec byte [di_retry]
    jmp short .try
.read:
    call di_rstream_reset
    mov di, di_inbuf
    mov cx, 16
    call di_read_bytes
    jnc .got
    cmp ax, FERR_IO
    jne .chk_noent
    cmp byte [di_retry], 0
    je .wrong
    dec byte [di_retry]
    jmp short .try
.chk_noent:
    cmp ax, FERR_NOENT
    je .wrong
    or ax, ax
    jz .bad
    jmp short .wrong
.got:
    cmp word [di_inbuf + 0], 'DK'
    jne .bad
    cmp word [di_inbuf + 2], 'P1'
    jne .bad
    mov al, [di_inbuf + 4]
    cmp al, [di_disk]
    jne .wrong
    cmp byte [di_inbuf + 5], 4
    jne .bad
    mov ax, [di_inbuf + 6]
    mov [di_blk_cnt], ax
    cmp byte [di_disk], 1
    jne .same_set
    mov ax, [di_inbuf + 8]
    mov [di_total_raw + 0], ax
    mov ax, [di_inbuf + 10]
    mov [di_total_raw + 2], ax
    jmp short .ok
.same_set:
    mov ax, [di_inbuf + 8]          ; disks 2..4 must be disk 1's set: another
    cmp ax, [di_total_raw + 0]      ; build's total_raw_bytes differs
    jne .wrong
    mov ax, [di_inbuf + 10]
    cmp ax, [di_total_raw + 2]
    jne .wrong
.ok:
    clc
    jmp short .out
.wrong:
    mov si, di_t_wrongdisk
    call di_toast
    stc
    jmp short .out
.bad:
    mov si, di_t_badpart
    call di_toast
    stc
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; di_find_duke3d_dir - scan current dir (dst_vol root) for 'DUKE3D' folder -> di_dstcl
di_find_duke3d_dir:
    push ax
    push bx
    push cx
    push si
    push di
    push es
    push ds
    pop es
    xor cx, cx
.next:
    xor al, al
    mov di, di_findbuf
    call OSAPI_FILE_FIND_SEQ
    jc .fail
    cmp word [di_findbuf + 14], OSAPI_FT_DIR
    jne .next
    mov si, di_findbuf
    mov di, di_s_dir
    call di_streq
    jc .next
    mov ax, [di_findbuf + 16]
    mov [di_dstcl], ax
    clc
    jmp short .out
.fail:
    stc
.out:
    pop es
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

; di_streq - DS:SI == DS:DI (case-exact NUL strings): CF=0 equal, CF=1 differ
di_streq:
    push ax
    push si
    push di
.l:
    lodsb
    cmp al, [di]
    jne .no
    inc di
    or al, al
    jnz .l
    clc
    jmp short .out
.no:
    stc
.out:
    pop di
    pop si
    pop ax
    ret

; di_copy_small_file - copy file SI from src_vol root -> dst_vol:\DUKE3D
di_copy_small_file:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es

    mov [di_cur_copy_nm], si
    mov word [di_rpos + 0], 0
    mov word [di_rpos + 2], 0
    mov byte [di_copy_opened], 0
    mov di, di_rcur
    call os88_rseq_new

.chunk:
    call di_goto_src
    jc .fail
    mov si, [di_cur_copy_nm]
    mov bx, di_inbuf
    push ds
    pop es
    mov cx, 16384
    mov ax, [di_rpos + 0]
    mov dx, [di_rpos + 2]
    mov di, di_rcur
    call os88_rseq
    jc .fail
    or dx, dx
    jnz .fail
    or ax, ax
    jz .eof
    add word [di_rpos + 0], ax
    adc word [di_rpos + 2], 0
    push ax

    mov bl, [di_dstvol]
    mov dx, [di_dstcl]
    call OSAPI_FILE_GOTO_QM
    jc .fail_pop

    cmp byte [di_copy_opened], 0
    jne .put
    mov si, [di_cur_copy_nm]
    mov di, di_wstm
    mov bx, di_wseqbuf
    mov cx, DI_WSEQ_SZ
    call os88_wseq_open
    jc .fail_pop
    mov byte [di_copy_opened], 1

.put:
    pop cx                          ; chunk size
    push ds
    pop es
    mov si, di_inbuf
    mov di, di_wstm
    call os88_wseq_put
    jc .fail
    cmp cx, 16384                   ; short read already reached EOF (avoid non-sector READ_AT)
    jb .eof
    jmp short .chunk

.eof:
    cmp byte [di_copy_opened], 0
    je .fail                        ; empty file unexpected
    mov bl, [di_dstvol]
    mov dx, [di_dstcl]
    call OSAPI_FILE_GOTO_QM
    jc .fail
    mov di, di_wstm
    call os88_wseq_close
    jc .fail
    clc
    jmp short .out

.fail_pop:
    pop ax
.fail:
    stc
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; di_adler32 - compute exact 32-bit Adler-32 over DS:SI[0..CX) without `div`
; out: DX:AX = (s2 << 16) | s1
; =============================================================================
di_adler32:
    push bx
    push cx
    push si
    push di
    mov bx, 1                       ; BX = s1 = 1
    xor di, di                      ; DI = s2 = 0
    jcxz .done
    cld
    xor ax, ax
.l:
    lodsb
    add bx, ax                      ; s1 += byte
    jnc .s1_ok
    add bx, 15                      ; 65536 mod 65521 == 15
    jnc .s1_ok
    add bx, 15
.s1_ok:
    add di, bx                      ; s2 += s1
    jnc .s2_ok
    add di, 15
    jnc .s2_ok
    add di, 15
.s2_ok:
    loop .l
.done:
    ; Final exact mod 65521 check (at most 1 subtraction needed since s < 65536 + 15)
    cmp bx, 65521
    jb .s1_fin
    sub bx, 65521
.s1_fin:
    cmp bx, 65521
    jb .s1_fin2
    sub bx, 65521
.s1_fin2:
    cmp di, 65521
    jb .s2_fin
    sub di, 65521
.s2_fin:
    cmp di, 65521
    jb .s2_fin2
    sub di, 65521
.s2_fin2:
    mov ax, bx
    mov dx, di
    pop di
    pop si
    pop cx
    pop bx
    ret

; =============================================================================
; Shared includes & BSS layout (all disk buffers 512-byte aligned!)
; =============================================================================
%include "di_inflate.inc"
%include "os88rseq.inc"
%include "os88wseq.inc"
%define OS88UI_ALERT
%define OS88UI_AWIDE 344
%define OS88UI_NOGCHECK
%include "os88ui.inc"

    align 512, db 0

di_inbuf        equ os88_image_end                  ; 16,384 bytes (512-aligned)
di_outbuf       equ di_inbuf + 16384                ; 16,384 bytes (512-aligned)
di_wseqbuf      equ di_outbuf                       ; the small-file copy's (idle then)
di_rbuf         equ di_outbuf + 16384               ;  8,192 bytes (512-aligned)
DI_INF_WS       equ di_rbuf + DI_RBUF_SZ            ;  3,132 bytes

di_win          equ DI_INF_WS + DI_INF_WS_SZ
di_ox           equ di_win + 2
di_oy           equ di_ox + 2
di_dstcl        equ di_oy + 2
di_srccl        equ di_dstcl + 2
di_blk_idx      equ di_srccl + 2
di_blk_cnt      equ di_blk_idx + 2
di_step_left    equ di_blk_cnt + 2
di_wtok         equ di_step_left + 2
di_cur_copy_nm  equ di_wtok + 2
di_total_raw    equ di_cur_copy_nm + 2              ; dword
di_done_raw     equ di_total_raw + 4                ; dword
di_rpos         equ di_done_raw + 4                 ; dword
di_rhead        equ di_rpos + 4
di_rlen         equ di_rhead + 2
di_rec_clen     equ di_rlen + 2
di_rec_rlen     equ di_rec_clen + 2
di_rec_adler    equ di_rec_rlen + 2                 ; dword
di_r1           equ di_rec_adler + 4                ; 8 bytes
di_r2           equ di_r1 + 8                       ; 8 bytes
di_r3           equ di_r2 + 8                       ; 8 bytes
di_rcur         equ di_r3 + 8                       ; FSEQ_SIZE (16)
di_wstm         equ di_rcur + FSEQ_SIZE             ; WSEQ_SIZE (14)
di_findbuf      equ di_wstm + WSEQ_SIZE             ; OSAPI_FIND_SZ (24)
di_screc        equ di_findbuf + OSAPI_FIND_SZ      ; OSAPI_DI_SIZE (128)
di_sbuf         equ di_screc + OSAPI_DI_SIZE        ; 40 bytes
di_tbuf         equ di_sbuf + 40                    ; 40 bytes
di_part_namebuf equ di_tbuf + 40                    ; 12 bytes
di_vols         equ di_part_namebuf + 12            ; 8 bytes
di_volcnt       equ di_vols + 8
di_volsel       equ di_volcnt + 1
di_srcvol       equ di_volsel + 1
di_dstvol       equ di_srcvol + 1
di_state        equ di_dstvol + 1
di_disk         equ di_state + 1
di_cur_file     equ di_disk + 1
di_fsop_open    equ di_cur_file + 1
di_rec_fidx     equ di_fsop_open + 1
di_rec_meth     equ di_rec_fidx + 1
di_copy_opened  equ di_rec_meth + 1
di_retry        equ di_copy_opened + 1
di_reof         equ di_retry + 1
di_in_batch     equ di_reof + 1
di_pending_act  equ di_in_batch + 1
di_wrote        equ di_pending_act + 1

di_bss_total    equ (di_wrote + 1) - os88_image_end

    OS88_BSS di_bss_total
    OS88_IMAGE_END
