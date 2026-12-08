; =============================================================================
; os8088 - apps/roboches/rcdraw.inc
;
; 3D perspective chessboard layout, hit-testing, band-based vector rendering,
; walking/battle animation presentation, and opaque HUD panel (SPEC.md 142.1).
; =============================================================================

RC_HUD_W    equ 128                 ; right-hand HUD panel width (px)

; Game animation / interaction modes ([rc_mode])
MODE_IDLE   equ 0                   ; waiting for player / AI input
MODE_WALK   equ 1                   ; robot walking/leaping across board
MODE_BATTLE equ 2                   ; zoomed Vector Battle Stage capture duel
MODE_PROMO  equ 3                   ; waiting for human promotion choice (Q/R/B/N)

RC_WALK_FRAMES equ 8                ; frames per board walk animation

; -----------------------------------------------------------------------------
; rc_layout - derive board canvas, 3D perspective grid, battle stage & HUD
;             coordinates from the live window geometry & display pixel aspect
; in:  BX = window ptr, ES = KERNEL_SEG
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_layout:
    push ax
    push bx
    push cx
    push dx
    push si
    push di

    ; Query live display type, depth & aspect ratio (SPEC.md 39.16.4)
    mov bx, [rc_win]
    call OSAPI_WM_DISPLAY           ; AX=dw, BX=dh, DL=vid_kind, DH=bpp
    mov [rc_vid_kind], dl
    mov [rc_vid_bpp], dh
    call gfxe_aspect                ; AX = rows/col in Q8 (256=VGA, ~107=CGA)
    cmp ax, 64
    jae .asp_ok
    mov ax, 64
.asp_ok:
    mov [rc_aspect_q8], ax

    ; Query window content origin & size
    mov bx, [rc_win]
    call OSAPI_WM_CONTENT           ; AX = content left, DX = content top
    mov [rc_cx0], ax
    mov [rc_cy0], dx
    call OSAPI_WM_GEOM              ; CX = content width, DX = content height
    mov [rc_cw], cx
    mov [rc_ch], dx

    ; Align board canvas X0 up to an 8-pixel boundary (required by BLIT1)
    mov ax, [rc_cx0]
    add ax, 7
    and ax, 0FFF8h
    mov [rc_bx0], ax

    ; Compute board width = ((rc_cx0 + rc_cw - RC_HUD_W) - rc_bx0) & ~7
    mov ax, [rc_cx0]
    add ax, [rc_cw]
    sub ax, RC_HUD_W
    sub ax, [rc_bx0]
    and ax, 0FFF8h
    cmp ax, 160
    jae .bw_min
    mov ax, 160
.bw_min:
    cmp ax, RCV_MAX_W
    jbe .bw_max
    mov ax, RCV_MAX_W
.bw_max:
    mov [rc_bw], ax

    mov ax, [rc_ch]
    mov [rc_bh], ax

    ; HUD panel starts right after board canvas
    mov ax, [rc_bx0]
    add ax, [rc_bw]
    mov [rc_hud_x], ax
    mov ax, [rc_cx0]
    add ax, [rc_cw]
    sub ax, [rc_hud_x]
    mov [rc_hud_w], ax

    ; --- 3D perspective chessboard trapezoid inside [0..rc_bw-1] x [0..rc_bh-1] ---
    ; Top Y = 18% of bh (headroom for Rank 8 tall robots)
    mov ax, [rc_bh]
    mov cx, 18
    mul cx
    mov cx, 100
    div cx
    mov [rc_top_y], ax

    ; Bottom Y = 92% of bh (leaving 8% for 3D board plinth slab)
    mov ax, [rc_bh]
    mov cx, 92
    mul cx
    mov cx, 100
    div cx
    mov [rc_bot_y], ax

    ; Plinth thickness = 5% of bh (min 4px)
    mov ax, [rc_bh]
    mov cx, 20
    xor dx, dx
    div cx
    cmp ax, 4
    jae .pl_ok
    mov ax, 4
.pl_ok:
    mov [rc_plinth], ax

    ; Center X = rc_bw / 2
    mov ax, [rc_bw]
    shr ax, 1
    mov [rc_mid_x], ax

    ; Bottom half-width = 45% of rc_bw; Top half-width = 31% of rc_bw
    mov ax, [rc_bw]
    mov cx, 45
    mul cx
    mov cx, 100
    div cx
    mov [rc_bot_hw], ax

    mov ax, [rc_bw]
    mov cx, 31
    mul cx
    mov cx, 100
    div cx
    mov [rc_top_hw], ax

    ; Precompute 9 rank Y lines (rc_ry[0..8]) and half-widths (rc_rhw[0..8])
    mov cx, [rc_bot_y]
    sub cx, [rc_top_y]              ; total board height
    mov dx, [rc_bot_hw]
    sub dx, [rc_top_hw]             ; half-width growth
    xor bx, bx                      ; r = 0..8
.rk_lp:
    mov al, [rc_persp_t + bx]
    xor ah, ah
    push dx
    push ax
    mul cx                          ; t * board_h
    mov al, ah
    mov ah, dl                      ; / 256
    add ax, [rc_top_y]
    mov si, bx
    shl si, 1
    mov [rc_ry + si], ax

    pop ax                          ; t
    pop dx                          ; hw_delta
    push dx
    mul dx                          ; t * hw_delta
    mov al, ah
    mov ah, dl                      ; / 256
    add ax, [rc_top_hw]
    mov [rc_rhw + si], ax
    pop dx

    inc bx
    cmp bx, 9
    jb .rk_lp

    ; --- Zoomed Vector Battle Stage box (centered over board) ---
    ; Width = 78% of rc_bw (min 152, max 360), Height = 74% of rc_bh (min 112, max 240)
    mov ax, [rc_bw]
    mov cx, 78
    mul cx
    mov cx, 100
    div cx
    cmp ax, 152
    jae .bsw_min
    mov ax, 152
.bsw_min:
    cmp ax, 360
    jbe .bsw_max
    mov ax, 360
.bsw_max:
    mov [rc_bat_w], ax

    mov ax, [rc_bh]
    mov cx, 74
    mul cx
    mov cx, 100
    div cx
    cmp ax, 112
    jae .bsh_min
    mov ax, 112
.bsh_min:
    cmp ax, 240
    jbe .bsh_max
    mov ax, 240
.bsh_max:
    mov [rc_bat_h], ax

    mov ax, [rc_bw]
    sub ax, [rc_bat_w]
    shr ax, 1
    mov [rc_bat_x0], ax
    mov ax, [rc_bh]
    sub ax, [rc_bat_h]
    shr ax, 1
    mov [rc_bat_y0], ax

    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_sq_x - compute canvas X of grid intersection (rank SI=0..8, col CX=0..8)
; out: AX = canvas X
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_sq_x:
    push bx
    push dx
    mov bx, si
    shl bx, 1
    mov ax, [rc_rhw + bx]           ; half-width at rank SI
    push ax                         ; save hw (mul clobbers DX!)
    mul cx                          ; hw * col
    shr ax, 1
    shr ax, 1                       ; (2 * hw * col) / 8 = (hw * col) / 4
    add ax, [rc_mid_x]
    pop dx                          ; restore hw
    sub ax, dx
    pop dx
    pop bx
    ret

; -----------------------------------------------------------------------------
; rc_sq_center - compute robot standing point (AX=cx, DX=by) and scales
;                ([rcr_sx], [rcr_sy]) for board square AL (0..63)
; preserves: BX, CX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_sq_center:
    push bx
    push cx
    push si

    mov bl, al
    and bl, 7                       ; col 0..7
    mov bh, al
    shr bh, 1
    shr bh, 1
    shr bh, 1                       ; row 0..7

    xor ch, ch
    mov cl, bh
    mov si, cx
    shl si, 1                       ; row * 2
    ; by = (ry[r] + 3 * ry[r+1]) / 4
    mov ax, [rc_ry + si + 2]
    mov dx, ax
    add ax, ax
    add ax, dx
    add ax, [rc_ry + si]
    shr ax, 1
    shr ax, 1
    push ax                         ; save by

    ; Interpolate half-width at 75% down the row
    mov ax, [rc_rhw + si + 2]
    mov dx, ax
    add ax, ax
    add ax, dx
    add ax, [rc_rhw + si]
    shr ax, 1
    shr ax, 1                       ; AX = hw at by
    push ax                         ; save hw (mul clobbers DX!)
    ; cx = mid_x - hw + (hw * (2*col + 1)) / 8
    mov cl, bl
    xor ch, ch
    add cx, cx
    inc cx
    mul cx
    shr ax, 1
    shr ax, 1
    shr ax, 1
    add ax, [rc_mid_x]
    pop dx                          ; restore hw
    sub ax, dx
    push ax                         ; save cx

    ; Scale sy = rank_h * 17 / 8 (robots stand taller than one rank, BattleChess 3D!)
    mov ax, [rc_ry + si + 2]
    sub ax, [rc_ry + si]            ; row height
    mov cx, 19
    mul cx
    shr ax, 1
    shr ax, 1
    shr ax, 1                       ; * 19/8 (~2.37x row height)
    cmp ax, 18
    jae .symin
    mov ax, 18
.symin:
    cmp ax, 64
    jbe .symax
    mov ax, 64
.symax:
    mov [rcr_sy], ax

    ; Aspect-adjusted sx = sy * 256 / rc_aspect_q8, clamped to 88% of square width
    mov dx, 256
    mul dx
    div word [rc_aspect_q8]
    ; Square width at this rank = hw / 4
    mov cx, [rc_rhw + si]
    shr cx, 1
    shr cx, 1                       ; square width (px)
    mov dx, cx
    shl cx, 1                       ; max sx = 2 * square_width * 0.65 ~ square_width * 1.15
    sub cx, dx
    add cx, 4
    cmp ax, cx
    jbe .sxok
    mov ax, cx
.sxok:
    cmp ax, 14
    jae .sxmin
    mov ax, 14
.sxmin:
    mov [rcr_sx], ax

    pop ax                          ; cx
    pop dx                          ; by
    pop si
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; rc_hit_square - map screen click (AX=mx, DX=my) to chess square AL (0..63)
; out: CF = 0 and AL = square 0..63, or CF = 1 if outside board
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_hit_square:
    push bx
    push cx
    push dx
    push si

    sub ax, [rc_bx0]                ; canvas X
    sub dx, [rc_cy0]                ; canvas Y
    jl .miss
    cmp ax, 0
    jl .miss
    cmp ax, [rc_bw]
    jge .miss

    ; Allow clicking slightly above top rank onto rank-8 piece heads
    mov si, [rc_top_y]
    sub si, 14
    cmp dx, si
    jl .miss
    cmp dx, [rc_bot_y]
    jge .miss

    ; Find row 0..7 where rc_ry[r] <= dy < rc_ry[r+1]
    xor bx, bx
    cmp dx, [rc_ry]
    jl .got_row                     ; above rank 8 -> row 0
.rlp:
    mov si, bx
    shl si, 1
    cmp dx, [rc_ry + si + 2]
    jl .got_row
    inc bx
    cmp bx, 8
    jb .rlp
    jmp short .miss

.got_row:
    ; Interpolate half-width at row midpoint
    mov si, bx
    shl si, 1
    mov cx, [rc_rhw + si]
    add cx, [rc_rhw + si + 2]
    shr cx, 1                       ; CX = row hw
    mov si, [rc_mid_x]
    sub si, cx                      ; SI = left edge
    sub ax, si                      ; AX = dx from left edge
    jl .miss
    shl cx, 1                       ; CX = full row width (2 * hw)
    cmp ax, cx
    jge .miss

    ; col = (ax * 8) / cx
    shl ax, 1
    shl ax, 1
    shl ax, 1
    xor dx, dx
    div cx
    cmp ax, 7
    jbe .cok
    mov ax, 7
.cok:
    ; sq = row * 8 + col
    shl bl, 1
    shl bl, 1
    shl bl, 1
    or al, bl
    clc
    jmp short .out

.miss:
    stc
.out:
    pop si
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; rc_render_board_all - render the entire board canvas in 64-row bands
; in:  gfx lock held, clip armed, ES = KERNEL_SEG
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_render_board_all:
    push ax
    push bx
    push cx
    push dx
    push si

    xor si, si                      ; canvas_y0 = 0
.band_lp:
    cmp si, [rc_bh]
    jae .done
    mov dx, [rc_bh]
    sub dx, si
    cmp dx, RCV_BAND_H
    jbe .h_ok
    mov dx, RCV_BAND_H
.h_ok:
    call rc_render_band             ; SI = canvas_y0, DX = band_h
    add si, dx
    jmp short .band_lp

.done:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_render_board_range - render only bands overlapping canvas Y in [AX..DX]
; in:  AX = min_y, DX = max_y, gfx lock held, clip armed
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_render_board_range:
    push ax
    push bx
    push cx
    push dx
    push si

    test ax, ax
    jns .y0ok
    xor ax, ax
.y0ok:
    cmp dx, [rc_bh]
    jl .y1ok
    mov dx, [rc_bh]
    dec dx
.y1ok:
    cmp ax, dx
    jg .done
    mov si, ax                      ; current band y0
    mov cx, dx                      ; target max_y
.lp:
    mov dx, cx
    sub dx, si
    inc dx
    cmp dx, RCV_BAND_H
    jbe .h_ok
    mov dx, RCV_BAND_H
.h_ok:
    ; Clamp so si + dx <= rc_bh
    mov bx, si
    add bx, dx
    cmp bx, [rc_bh]
    jbe .bh_ok
    mov dx, [rc_bh]
    sub dx, si
.bh_ok:
    test dx, dx
    jle .done
    call rc_render_band
    add si, dx
    cmp si, cx
    jle .lp
.done:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_render_band - compose and commit one horizontal band (SI=canvas_y0, DX=h)
; in:  SI = canvas_y0, DX = height (<= 64), gfx lock held, clip armed
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_render_band:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp

    ; 1. Clear band to white paper
    mov word [rcv_paper], 0FFFFh
    mov ax, [rc_bx0]
    mov bx, [rc_cy0]
    add bx, si
    mov cx, [rc_bw]
    call rcv_begin

    ; 2. Draw 3D board plinth base under Rank 1
    mov ax, [rc_bot_y]
    mov [rcv_ty1], ax
    add ax, [rc_plinth]
    mov [rcv_ty2], ax
    mov ax, [rc_mid_x]
    sub ax, [rc_bot_hw]
    mov [rcv_tx1l], ax
    add ax, 3
    mov [rcv_tx2l], ax
    mov ax, [rc_mid_x]
    add ax, [rc_bot_hw]
    mov [rcv_tx1r], ax
    sub ax, 3
    mov [rcv_tx2r], ax
    mov byte [rcv_ink], INK_DHATCH
    call rcv_trap
    mov byte [rcv_ink], INK_BLACK
    ; Bottom & side plinth edges
    mov ax, [rcv_tx2l]
    mov bx, [rcv_tx2r]
    mov dx, [rcv_ty2]
    call rcv_hline
    mov ax, [rcv_tx1l]
    mov bx, [rcv_ty1]
    mov cx, [rcv_tx2l]
    mov dx, [rcv_ty2]
    call rcv_line
    mov ax, [rcv_tx1r]
    mov bx, [rcv_ty1]
    mov cx, [rcv_tx2r]
    mov dx, [rcv_ty2]
    call rcv_line

    ; 3. Draw 64 perspective squares (only dark squares need filling — paper is white!)
    xor bx, bx                      ; row r = 0..7
.sq_r:
    mov si, bx
    shl si, 1
    mov ax, [rc_ry + si]
    mov dx, [rc_ry + si + 2]
    ; Skip entire row if outside this band!
    cmp dx, [rcv_y0]
    jl .sq_r_nx
    cmp ax, [rcv_y1]
    jg .sq_r_nx

    mov [rcv_ty1], ax
    mov [rcv_ty2], dx

    xor cx, cx                      ; col c = 0..7
.sq_c:
    ; Dark square when (r + c) is odd
    mov ax, bx
    add ax, cx
    test al, 1
    jz .sq_c_nx

    mov si, bx
    call rc_sq_x
    mov [rcv_tx1l], ax
    inc cx
    call rc_sq_x
    mov [rcv_tx1r], ax
    inc si
    call rc_sq_x
    mov [rcv_tx2r], ax
    dec cx
    call rc_sq_x
    mov [rcv_tx2l], ax

    mov byte [rcv_ink], INK_HATCH
    call rcv_trap

.sq_c_nx:
    inc cx
    cmp cx, 8
    jb .sq_c
.sq_r_nx:
    inc bx
    cmp bx, 8
    jb .sq_r

    ; 4. Draw crisp perspective board grid lines
    mov byte [rcv_ink], INK_BLACK
    ; 9 horizontal rank lines
    xor bx, bx
.gl_h:
    mov si, bx
    shl si, 1
    mov dx, [rc_ry + si]
    mov ax, [rc_mid_x]
    sub ax, [rc_rhw + si]
    mov cx, [rc_mid_x]
    add cx, [rc_rhw + si]
    push bx
    mov bx, cx
    call rcv_hline
    pop bx
    inc bx
    cmp bx, 9
    jb .gl_h

    ; 9 perspective file lines (top rank 0 -> bottom rank 8)
    xor cx, cx
.gl_v:
    xor si, si
    call rc_sq_x
    push ax                         ; top x
    mov si, 8
    call rc_sq_x
    push cx
    mov cx, ax                      ; bot x
    pop di                          ; save col in DI
    pop ax                          ; top x
    mov bx, [rc_top_y]
    mov dx, [rc_bot_y]
    call rcv_line
    mov cx, di
    inc cx
    cmp cx, 9
    jb .gl_v

    ; Double bold outer board border
    mov ax, [rc_mid_x]
    sub ax, [rc_top_hw]
    dec ax
    mov bx, [rc_top_y]
    mov cx, [rc_mid_x]
    sub cx, [rc_bot_hw]
    dec cx
    mov dx, [rc_bot_y]
    call rcv_line
    mov ax, [rc_mid_x]
    add ax, [rc_top_hw]
    inc ax
    mov cx, [rc_mid_x]
    add cx, [rc_bot_hw]
    inc cx
    call rcv_line

    ; 5. Draw square highlights (last move, selection, legal targets, kbd cursor)
    call rc_draw_highlights

    ; 6. Draw all pieces back-to-front (row 0 .. row 7) for true 3D occlusion!
    xor bx, bx                      ; row 0..7
.pr_lp:
    xor cx, cx                      ; col 0..7
.pc_lp:
    ; sq = row * 8 + col
    mov ax, bx
    shl ax, 1
    shl ax, 1
    shl ax, 1
    or ax, cx
    mov si, ax                      ; SI = sq
    mov al, [rc_sq + si]
    test al, al
    jz .pc_nx

    ; If walking, hide the piece at its source square (drawn interpolated below!)
    cmp byte [rc_mode], MODE_WALK
    jne .not_wk_skip
    cmp si, [rc_wk_from_w]
    je .pc_nx
.not_wk_skip:
    ; Compute standing point & scale
    push ax
    mov ax, si
    call rc_sq_center               ; AX = cx, DX = by, rcr_sx/rcr_sy set
    mov [rcr_cx], ax
    mov [rcr_by], dx
    pop ax

    ; Quick Y band reject for this robot: covers [by - rcr_sy - 4 .. by + 2]
    mov dx, [rcr_by]
    add dx, 2
    cmp dx, [rcv_y0]
    jl .pc_nx
    mov dx, [rcr_by]
    sub dx, [rcr_sy]
    sub dx, 4
    cmp dx, [rcv_y1]
    jg .pc_nx

    ; White faces right (+1), Black faces left (-1) on the board
    mov word [rcr_dir], 1
    test al, SIDE_MASK
    jz .dir_ok
    mov word [rcr_dir], -1
.dir_ok:
    mov byte [rcr_pose], POSE_IDLE
    mov dl, [rc_idle_ph]
    ; Selected piece animates livelier!
    cmp si, [rc_sel_sq_w]
    jne .anim_ok
    shl dl, 1
.anim_ok:
    mov [rcr_anim], dl
    call rc_draw_robot

.pc_nx:
    inc cx
    cmp cx, 8
    jb .pc_lp

    ; If a robot is walking and its current Y belongs to this row depth, draw it!
    cmp byte [rc_mode], MODE_WALK
    jne .pr_nx
    cmp bl, [rc_wk_row]
    jne .pr_nx
    call rc_draw_walker

.pr_nx:
    inc bx
    cmp bx, 8
    jb .pr_lp

    ; 7. Zoomed Vector Battle Stage overlay (during capture duels!)
    cmp byte [rc_mode], MODE_BATTLE
    jne .no_bat
    call rc_draw_battle
.no_bat:

    ; 8. Pawn Promotion inline picker overlay
    cmp byte [rc_mode], MODE_PROMO
    jne .no_promo
    call rc_draw_promo_box
.no_promo:

    ; 9. Commit band (wordwise invert if [rc_invert]!=0, then single BLIT1!)
    call rcv_commit

    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_draw_walker - render the currently moving robot at its interpolated pos
; -----------------------------------------------------------------------------
rc_draw_walker:
    push ax
    push dx
    mov ax, [rc_wk_x]
    mov [rcr_cx], ax
    mov ax, [rc_wk_y]
    mov [rcr_by], ax
    mov ax, [rc_wk_sx]
    mov [rcr_sx], ax
    mov ax, [rc_wk_sy]
    mov [rcr_sy], ax
    mov ax, [rc_wk_dir]
    mov [rcr_dir], ax
    mov al, [rc_wk_frm]
    mov [rcr_anim], al
    mov byte [rcr_pose], POSE_WALK
    mov al, [rc_wk_pc]
    call rc_draw_robot
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_draw_highlights - selection frame, legal target reticles, cursor & last mv
; -----------------------------------------------------------------------------
rc_draw_highlights:
    push ax
    push bx
    push cx
    push dx
    push si

    ; Last move subtle marker
    mov al, [rc_last_from]
    cmp al, 64
    jae .no_lf
    mov bl, 0                       ; style 0 = corner ticks
    call rc_mark_sq
.no_lf:
    mov al, [rc_last_to]
    cmp al, 64
    jae .no_lt
    mov bl, 0
    call rc_mark_sq
.no_lt:

    ; Selected square: bold double vector frame
    mov al, [rc_sel_sq]
    cmp al, 64
    jae .no_sel
    mov bl, 1                       ; style 1 = selected frame
    call rc_mark_sq

    ; Legal target squares for the selected piece!
    mov cx, [rc_ui_mcnt]
    test cx, cx
    jz .no_sel
    mov si, rc_ui_moves
.tg_lp:
    mov al, [si + MV_FROM]
    cmp al, [rc_sel_sq]
    jne .tg_nx
    mov al, [si + MV_TO]
    mov bl, 2                       ; style 2 = quiet target diamond
    test byte [si + MV_FLAGS], MVF_CAP
    jz .tg_mk
    mov bl, 3                       ; style 3 = capture target crosshair!
.tg_mk:
    call rc_mark_sq
.tg_nx:
    add si, MV_SZ
    loop .tg_lp
.no_sel:

    ; Keyboard cursor (shown when keyboard cursor is active)
    cmp byte [rc_cur_on], 0
    je .done
    mov al, [rc_cur_sq]
    cmp al, 64
    jae .done
    mov bl, 1
    call rc_mark_sq

.done:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_mark_sq - draw a vector marker inside square AL (0..63)
; in:  AL = sq, BL = style (0=last-move, 1=selected/cursor, 2=quiet, 3=capture)
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_mark_sq:
    push ax
    push bx
    push cx
    push dx
    push si
    push di

    call rc_sq_center               ; AX = cx, DX = by (75% down)
    ; Move center slightly up to tile center (~55% down)
    sub dx, 3
    mov si, ax                      ; SI = center X
    mov di, dx                      ; DI = center Y

    ; Band reject
    mov ax, di
    add ax, 14
    cmp ax, [rcv_y0]
    jl .out
    mov ax, di
    sub ax, 14
    cmp ax, [rcv_y1]
    jg .out

    mov byte [rcv_ink], INK_BLACK

    cmp bl, 0
    jne .not_last
    ; Small crisp corner dot/tick
    mov ax, si
    sub ax, 4
    mov bx, si
    add bx, 4
    mov dx, di
    call rcv_hline
    jmp .out

.not_last:
    cmp bl, 1
    jne .not_sel
    ; Bold white-bordered black double selection rectangle
    mov ax, si
    sub ax, 12
    mov bx, di
    sub bx, 6
    mov cx, si
    add cx, 12
    mov dx, di
    add dx, 6
    call rcv_rect_frame
    inc ax
    inc bx
    dec cx
    dec dx
    mov byte [rcv_ink], INK_WHITE
    call rcv_rect_frame
    inc ax
    inc bx
    dec cx
    dec dx
    mov byte [rcv_ink], INK_BLACK
    call rcv_rect_frame
    jmp short .out

.not_sel:
    cmp bl, 2
    jne .is_cap
    ; Quiet legal target: crisp filled white diamond with black outline
    mov ax, si
    mov bx, di
    mov cx, 6
    mov dx, 4
    mov byte [rcv_ink], INK_WHITE
    call rcv_disc
    mov byte [rcv_ink], INK_BLACK
    call rcv_circle
    jmp short .out

.is_cap:
    ; Capture legal target: dramatic vector target crosshair!
    mov ax, si
    mov bx, di
    mov cx, 10
    mov dx, 6
    call rcv_circle
    mov ax, si
    sub ax, 13
    mov bx, si
    add bx, 13
    mov dx, di
    call rcv_hline
    mov ax, si
    mov bx, di
    sub bx, 8
    mov cx, si
    mov dx, di
    add dx, 8
    call rcv_line

.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_draw_promo_box - inline vector frame for Pawn Promotion (Q/R/B/N)
; -----------------------------------------------------------------------------
rc_draw_promo_box:
    push ax
    push bx
    push cx
    push dx
    mov ax, [rc_mid_x]
    sub ax, 76
    mov cx, [rc_mid_x]
    add cx, 76
    mov bx, [rc_bh]
    shr bx, 1
    sub bx, 20
    mov dx, bx
    add dx, 40
    mov byte [rcv_ink], INK_WHITE
    call rcv_rect_fill
    mov byte [rcv_ink], INK_BLACK
    call rcv_rect_frame
    add ax, 2
    add bx, 2
    sub cx, 2
    sub dx, 2
    call rcv_rect_frame
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_draw_hud - draw the right-hand HUD panel & any left alignment margin
;               using opaque OSAPI_FONT_RUN (zero transparent text!)
; in:  gfx lock held, clip armed, ES = KERNEL_SEG
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_draw_hud:
    push ax
    push bx
    push cx
    push dx
    push si
    push di

    ; Choose HUD ink/paper matching [rc_invert] polarity
    mov al, CBLACK
    mov ah, CWHITE
    cmp byte [rc_invert], 0
    je .pol_ok
    xchg al, ah
.pol_ok:
    mov [rc_hud_ink], al
    mov [rc_hud_pap], ah

    ; Fill 0..7px left alignment strip if rc_bx0 > rc_cx0
    mov ax, [rc_bx0]
    cmp ax, [rc_cx0]
    jbe .no_lpad
    mov al, [rc_hud_pap]
    call OSAPI_SET_COLOR
    mov ax, [rc_cx0]
    mov bx, [rc_cy0]
    mov cx, [rc_bx0]
    dec cx
    mov dx, [rc_cy0]
    add dx, [rc_ch]
    dec dx
    call OSAPI_GFX_FILL
.no_lpad:

    ; Fill HUD panel background once
    mov al, [rc_hud_pap]
    call OSAPI_SET_COLOR
    mov ax, [rc_hud_x]
    mov bx, [rc_cy0]
    mov cx, [rc_cx0]
    add cx, [rc_cw]
    dec cx
    mov dx, [rc_cy0]
    add dx, [rc_ch]
    dec dx
    call OSAPI_GFX_FILL

    ; Vertical separator rule on left edge of HUD
    mov al, [rc_hud_ink]
    call OSAPI_SET_COLOR
    mov ax, [rc_hud_x]
    mov bx, [rc_cy0]
    mov dx, [rc_cy0]
    add dx, [rc_ch]
    dec dx
    call OSAPI_GFX_VLINE

    ; Title banner (inverted strip at top of HUD)
    mov ax, [rc_hud_x]
    inc ax
    mov bx, [rc_cy0]
    mov cx, [rc_cx0]
    add cx, [rc_cw]
    dec cx
    mov dx, bx
    add dx, 13
    call OSAPI_GFX_FILL

    mov cx, [rc_hud_x]
    add cx, 6
    mov dx, [rc_cy0]
    add dx, 3
    mov si, rc_s_banner
    mov al, [rc_hud_pap]
    mov ah, [rc_hud_ink]
    call OSAPI_FONT_RUN

    ; Start text rows below banner
    mov dx, [rc_cy0]
    add dx, 18
    mov cx, [rc_hud_x]
    add cx, 6

    ; Row 1: Turn or Game Result
    mov si, rc_s_wturn
    cmp byte [rc_turn], SIDE_WHITE
    je .t_chk
    mov si, rc_s_bturn
.t_chk:
    cmp byte [rc_ai_active], 0
    je .t_st
    mov si, rc_s_think
    jmp short .t_draw
.t_st:
    mov al, [rc_status]
    cmp al, ST_CHECK
    jne .t_m
    mov si, rc_s_check
    jmp short .t_draw
.t_m:
    cmp al, ST_MATE
    jne .t_s
    mov si, rc_s_wmate
    cmp byte [rc_turn], SIDE_BLACK
    je .t_draw
    mov si, rc_s_bmate
    jmp short .t_draw
.t_s:
    cmp al, ST_STALE
    jne .t_d
    mov si, rc_s_stale
    jmp short .t_draw
.t_d:
    cmp al, ST_DRAW50
    jb .t_draw
    mov si, rc_s_draw
.t_draw:
    call rc_hud_line
    add dx, 11

    ; Row 2: Mode / Difficulty
    mov si, rc_s_m2p
    cmp byte [rc_players], 1
    je .m_draw
    mov si, rc_s_mdemo
    cmp byte [rc_players], 2
    je .m_draw
    mov bl, [rc_diff]
    xor bh, bh
    shl bx, 1
    mov si, [rc_s_diffs + bx]
.m_draw:
    call rc_hud_line
    add dx, 11

    ; Row 3: Display & Invert indicator
    mov si, rc_s_pol_n
    cmp byte [rc_invert], 0
    je .p_draw
    mov si, rc_s_pol_i
.p_draw:
    call rc_hud_line
    add dx, 13

    ; Row 4: Battle / Promo prompt OR Captured material counts
    cmp byte [rc_mode], MODE_BATTLE
    jne .not_btxt
    mov bl, [rc_bat_atk]
    and bl, TYPE_MASK
    xor bh, bh
    shl bx, 1
    mov si, [rc_atk_short + bx]
    call rc_hud_line
    add dx, 10
    mov si, rc_s_skip
    call rc_hud_line
    add dx, 12
    jmp short .cap_rows
.not_btxt:
    cmp byte [rc_mode], MODE_PROMO
    jne .cap_rows
    mov si, rc_s_promo1
    call rc_hud_line
    add dx, 10
    mov si, rc_s_promo2
    call rc_hud_line
    add dx, 12

.cap_rows:
    ; Captured pieces summary (fits even on 160px CGA!)
    mov si, rc_s_cap_w
    call rc_fmt_caps_w
    call rc_hud_line
    add dx, 10
    mov si, rc_s_cap_b
    call rc_fmt_caps_b
    call rc_hud_line
    add dx, 13

    ; Move Log (draw as many entries as fit above the bottom key legend)
    mov bx, [rc_cy0]
    add bx, [rc_ch]
    sub bx, 34                      ; bottom reserve for key legend
    cmp dx, bx
    jge .keys
    mov si, rc_s_loghdr
    call rc_hud_line
    add dx, 10

    xor di, di                      ; log index 0..rc_log_n-1
.log_lp:
    mov al, [rc_log_n]
    xor ah, ah
    cmp di, ax
    jae .keys
    cmp dx, bx
    jge .keys
    mov ax, di
    shl ax, 1
    mov si, ax
    shl ax, 1
    shl ax, 1
    add si, ax
    add si, rc_log
    call rc_hud_line
    add dx, 10
    inc di
    jmp short .log_lp

.keys:
    ; Bottom hotkey legend
    mov dx, [rc_cy0]
    add dx, [rc_ch]
    sub dx, 22
    mov si, rc_s_key1
    call rc_hud_line
    add dx, 10
    mov si, rc_s_key2
    call rc_hud_line

    ; If battle stage is active, also draw the full attack title inside the stage banner!
    cmp byte [rc_mode], MODE_BATTLE
    jne .no_bt_cap
    mov bl, [rc_bat_atk]
    and bl, TYPE_MASK
    xor bh, bh
    shl bx, 1
    mov si, [rc_atk_names + bx]
    mov cx, [rc_bx0]
    add cx, [rc_bat_x0]
    add cx, 6
    mov dx, [rc_cy0]
    add dx, [rc_bat_y0]
    add dx, 5
    mov al, [rc_hud_pap]
    mov ah, [rc_hud_ink]
    call OSAPI_FONT_RUN
.no_bt_cap:

    ; If promotion picker is active, draw text inside the promotion box
    cmp byte [rc_mode], MODE_PROMO
    jne .done
    mov cx, [rc_bx0]
    add cx, [rc_mid_x]
    sub cx, 66
    mov dx, [rc_cy0]
    mov ax, [rc_bh]
    shr ax, 1
    add dx, ax
    sub dx, 12
    mov si, rc_s_pbox1
    call rc_hud_line
    add dx, 12
    mov si, rc_s_pbox2
    call rc_hud_line

.done:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rc_hud_line - draw NUL string at DS:SI at (CX, DX) in [rc_hud_ink]/[rc_hud_pap]
rc_hud_line:
    push ax
    mov al, [rc_hud_ink]
    mov ah, [rc_hud_pap]
    call OSAPI_FONT_RUN
    pop ax
    ret

; Format captured counts into rc_cap_buf ("W: Q1 R0 B1 N1")
rc_fmt_caps_w:
    mov si, rc_wcap
    mov al, 'W'
    jmp short rc_fmt_caps
rc_fmt_caps_b:
    mov si, rc_bcap
    mov al, 'B'
rc_fmt_caps:
    push ax
    push bx
    push di
    mov di, rc_cap_buf
    mov [di], al
    mov byte [di + 1], ':'
    mov byte [di + 2], ' '
    add di, 3
    ; Count total material captured (compact single line: "Q# R# B# N# P#")
    mov byte [di], 'Q'
    mov al, [si + PC_QUEEN]
    add al, '0'
    mov [di + 1], al
    mov byte [di + 2], 'R'
    mov al, [si + PC_ROOK]
    add al, '0'
    mov [di + 3], al
    mov byte [di + 4], 'B'
    mov al, [si + PC_BISHOP]
    add al, '0'
    mov [di + 5], al
    mov byte [di + 6], 'N'
    mov al, [si + PC_KNIGHT]
    add al, '0'
    mov [di + 7], al
    mov byte [di + 8], 'P'
    mov al, [si + PC_PAWN]
    add al, '0'
    mov [di + 9], al
    mov byte [di + 10], 0
    mov si, rc_cap_buf
    pop di
    pop bx
    pop ax
    ret

; --- Perspective rank interpolation table (0..256, 9 entries) ---
rc_persp_t:
    db 0, 24, 51, 80, 112, 146, 182, 219, 255

; --- HUD strings ---
rc_s_banner: db ' ROBOTCHESS  ', 0
rc_s_wturn:  db 'WHITE TO MOVE ', 0
rc_s_bturn:  db 'BLACK TO MOVE ', 0
rc_s_think:  db 'AI THINKING.. ', 0
rc_s_check:  db '!!  CHECK  !! ', 0
rc_s_wmate:  db 'WHITE WINS!   ', 0
rc_s_bmate:  db 'BLACK WINS!   ', 0
rc_s_stale:  db 'STALEMATE!    ', 0
rc_s_draw:   db 'DRAW GAME     ', 0

rc_s_diffs:  dw rc_s_d0, rc_s_d1, rc_s_d2
rc_s_d0:     db 'AI: SCOUT     ', 0
rc_s_d1:     db 'AI: TACTICIAN ', 0
rc_s_d2:     db 'AI: OVERLORD  ', 0
rc_s_m2p:    db 'MODE: 2 PLAYER', 0
rc_s_mdemo:  db 'MODE: DEMO AI ', 0

rc_s_pol_n:  db 'CLR: NORMAL   ', 0
rc_s_pol_i:  db 'CLR: INVERTED ', 0

rc_s_skip:   db '[SPACE] SKIP  ', 0
rc_s_promo1: db 'PROMOTE PAWN! ', 0
rc_s_promo2: db 'PRESS Q R B N ', 0
rc_s_pbox1:  db 'PROMOTE ROBOT PAWN', 0
rc_s_pbox2:  db '[Q]ueen [R]k [B] [N]', 0
rc_s_loghdr: db '-- MOVE LOG --', 0
rc_s_key1:   db 'F:FULL  I:INV ', 0
rc_s_key2:   db 'U:UNDO  N:NEW ', 0
rc_s_cap_w:  db 0
rc_s_cap_b:  db 0

rc_atk_short:
    dw rc_as_0, rc_as_1, rc_as_2, rc_as_3, rc_as_4, rc_as_5, rc_as_6
rc_as_0:     db 'COMBAT!       ', 0
rc_as_1:     db 'LASER CUTTER! ', 0
rc_as_2:     db 'LANCE CHARGE! ', 0
rc_as_3:     db 'TESLA STRIKE! ', 0
rc_as_4:     db 'SIEGE CANNON! ', 0
rc_as_5:     db 'ORBITAL BEAM! ', 0
rc_as_6:     db 'SEISMIC SMASH!', 0
