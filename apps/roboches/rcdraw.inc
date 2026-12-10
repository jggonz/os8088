; =============================================================================
; os8088 - apps/roboches/rcdraw.inc
;
; 3D perspective chessboard layout, hit-testing, band-based vector rendering,
; walking/battle animation presentation, and opaque HUD panel (SPEC.md 142.1).
; =============================================================================

RC_HUD_W    equ 128                 ; right-hand control panel width (px)

; Game animation / interaction modes ([rc_mode])
MODE_IDLE   equ 0                   ; waiting for player / AI input
MODE_WALK   equ 1                   ; robot walking/leaping across board
MODE_BATTLE equ 2                   ; zoomed Vector Battle Stage capture duel
MODE_PROMO  equ 3                   ; waiting for human promotion choice (Q/R/B/N)

RC_WALK_FRAMES equ 8                ; frames per board walk animation
RC_FAST_WALK equ 1                  ; [rc_fast]: a walk frame over the cache
RC_FAST_BAT  equ 2                  ; [rc_fast]: a battle frame over the cache
RC_FAST_RECT equ 3                  ; [rc_fast]: compose a rect into the cache only
RC_FAST_COPY equ 4                  ; [rc_fast]: show the cache, copy and commit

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
    call rc_hud_layout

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

    call rc_cache_size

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
    cmp word [rc_cseg], 0           ; every row is in the cache now
    je .nc
    mov byte [rc_cok], 1
.nc:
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

    ; 0. An animation frame over a cached scene (rc_fast): the band is the
    ;    cache's rows, and only the walker or the Battle Stage is drawn
    cmp byte [rc_fast], 0
    je .compose
    mov ax, [rc_bx0]
    mov bx, [rc_cy0]
    add bx, si
    mov cx, [rc_bw]
    call rcv_begin_nc               ; no clear: every committed byte is copied
    mov ax, [rc_dcb0]
    mov [rcv_cb0], ax
    mov ax, [rc_dcbn]
    mov [rcv_cbn], ax
    mov al, [rc_fast]
    cmp al, RC_FAST_RECT
    jne .fast_show
    call rc_layer_get               ; the bare board, then the scene's own
    jmp .scene                      ; layers over it, as composing does
.fast_show:
    cmp al, RC_FAST_BAT
    je .fast_bat
    call rc_cache_get
    cmp al, RC_FAST_WALK
    jne .commit                     ; RC_FAST_COPY: the cache as it is
    call rc_draw_walker
    mov ax, [rc_dx0]
    mov bx, [rc_dy0]
    mov cx, [rc_dx1]
    mov dx, [rc_dy1]
    call rc_draw_front
    jmp .commit
.fast_bat:
    ; The stage's background is kept on the first cached frame of a battle
    ; (rc_stage_put); every later one copies it back and draws the fighters
    cmp byte [rc_stage_ok], 0
    jne .fb_fg
    call rc_cache_get
    mov byte [rc_bt_bgonly], 1
    call rc_draw_battle
    mov byte [rc_bt_bgonly], 0
    call rc_stage_put
    mov byte [rc_stage_ok], 1
    call rc_draw_battle
    mov byte [rc_stage_ok], 0       ; the frame's other bands keep theirs
    jmp .commit
.fb_fg:
    mov ax, [rc_dcb0]               ; columns wider than the stage's come
    cmp ax, [rc_scb0]               ; from the scene
    jne .fb_sc
    mov ax, [rc_dcbn]
    cmp ax, [rc_scbn]
    je .fb_st
.fb_sc:
    call rc_cache_get
.fb_st:
    call rc_stage_get
    call rc_draw_battle
    jmp .commit

.compose:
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

    call rc_layer_put               ; the bare board, for rect composes

    ; 5. Draw square highlights (last move, selection, legal targets, kbd cursor)
.scene:
    call rc_draw_highlights
    cmp byte [rc_fast], RC_FAST_RECT
    jne .all_pieces
    ; A rect compose (SPEC.md 142.1.2): every robot whose box meets the rect,
    ; back to front, into the cache; a later RC_FAST_COPY/WALK/BAT shows it
    mov ax, [rc_dx0]
    mov bx, [rc_dy0]
    mov cx, [rc_dx1]
    mov dx, [rc_dy1]
    xor si, si
    call rc_draw_boxed
    call rc_cache_put
    jmp .out
.all_pieces:

    ; 6. Draw all pieces back-to-front (row 0 .. row 7) for true 3D occlusion!
    ;    A walking robot is left out here: this is the scene the cache keeps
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
    call rc_draw_sq_piece
    inc cx
    cmp cx, 8
    jb .pc_lp
    inc bx
    cmp bx, 8
    jb .pr_lp

    ; 6b. Keep the scene (SPEC.md 142.1.2), then the walker over it and every
    ;     robot standing in front of it over that: the painter's order, since
    ;     every ink is absolute and drawing a robot twice changes nothing
    call rc_cache_put
    mov byte [rc_stage_ok], 0       ; the board is back under the stage
    cmp byte [rc_mode], MODE_WALK
    jne .no_walk
    call rc_draw_walker
    call rc_walker_bbox
    call rc_draw_front
.no_walk:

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
.commit:
    call rcv_commit
.out:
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

;-----------------------------------------------------------------------------
; rc_draw_sq_piece - the robot standing on square SI (0..63), if any, as the
; board shows it: idle pose, facing by side, the selected one livelier. The
; walking robot's own square is empty while it walks.
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_draw_sq_piece:
    push ax
    push dx
    mov al, [rc_sq + si]
    test al, al
    jz .out
    ; If walking, hide the piece at its source square (drawn interpolated)
    cmp byte [rc_mode], MODE_WALK
    jne .not_wk_skip
    cmp si, [rc_wk_from_w]
    je .out
.not_wk_skip:
    ; Compute standing point & scale
    push ax
    mov ax, si
    call rc_sq_center               ; AX = cx, DX = by, rcr_sx/rcr_sy set
    mov [rcr_cx], ax
    mov [rcr_by], dx
    pop ax

    ; Band reject by the robot's whole box (rc_robot_box: by - sy*72/64 - 4
    ; .. by + 6) - a crown or a foot past a band's edge is drawn in both
    ; bands, so where the bands fall never changes a robot
    mov dx, [rcr_by]
    add dx, 6
    cmp dx, [rcv_y0]
    jl .out
    push ax
    push cx
    mov ax, [rcr_sy]
    mov cx, 72
    mul cx
    mov cl, 6
    shr ax, cl
    add ax, 4
    mov dx, [rcr_by]
    sub dx, ax
    pop cx
    pop ax
    cmp dx, [rcv_y1]
    jg .out

    ; White faces right (+1), Black faces left (-1) on the board
    mov word [rcr_dir], 1
    test al, SIDE_MASK
    jz .dir_ok
    mov word [rcr_dir], -1
.dir_ok:
    mov byte [rcr_pose], POSE_IDLE
    ; Only the selected robot idles (livelier); every other one is drawn
    ; the same each time, so a rect compose never tears one at its edge
    xor dl, dl
    cmp si, [rc_sel_sq_w]
    jne .anim_ok
    mov dl, [rc_idle_ph]
    shl dl, 1
.anim_ok:
    mov [rcr_anim], dl
    call rc_draw_robot
.out:
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_draw_front - redraw, over the walker, every robot in a row in front of
; it whose box meets canvas rect AX=x0, BX=y0, CX=x1, DX=y1 (rc_robot_box)
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_draw_front:
    push si
    push ax
    mov al, [rc_wk_row]
    inc al
    mov ah, 8
    mul ah
    mov si, ax                      ; first square of the next row
    pop ax
    call rc_draw_boxed
    pop si
    ret

; rc_draw_boxed - every robot from square SI on (back to front) whose box
; meets canvas rect AX=x0, BX=y0, CX=x1, DX=y1. Preserves every register.
rc_draw_boxed:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov [rc_fr_x0], ax
    mov [rc_fr_y0], bx
    mov [rc_fr_x1], cx
    mov [rc_fr_y1], dx
.lp:
    cmp si, 64
    jae .out
    cmp byte [rc_sq + si], 0
    je .nx
    mov ax, si
    call rc_sq_center               ; AX = cx, DX = by, rcr_sx/rcr_sy
    call rc_robot_box               ; AX..CX x, BX..DX y
    cmp ax, [rc_fr_x1]
    jg .nx
    cmp cx, [rc_fr_x0]
    jl .nx
    cmp bx, [rc_fr_y1]
    jg .nx
    cmp dx, [rc_fr_y0]
    jl .nx
    call rc_draw_sq_piece
.nx:
    inc si
    jmp short .lp
.out:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_robot_box - a canvas box no robot drawing escapes: robot at (AX=cx, DX=by)
; scaled [rcr_sx], [rcr_sy]. Blueprints stay inside lx -44..44 and ly -72..6
; with the walk's bob, the bishop's hover and 2 px lines.
; out: AX = x0, CX = x1, BX = y0, DX = y1. Preserves SI, DI, BP, ES.
; -----------------------------------------------------------------------------
rc_robot_box:
    push si
    push di
    mov si, ax                      ; cx
    mov di, dx                      ; by
    mov ax, [rcr_sx]
    mov cx, 44
    mul cx
    mov cl, 6
    shr ax, cl
    add ax, 3                       ; half width
    mov cx, si
    add cx, ax                      ; x1
    sub si, ax                      ; x0
    mov ax, [rcr_sy]
    mov bx, 72
    mul bx
    mov bx, cx                      ; keep x1
    mov cl, 6
    shr ax, cl
    add ax, 4
    mov cx, bx                      ; x1
    mov bx, di
    sub bx, ax                      ; y0
    lea dx, [di + 6]                ; y1
    mov ax, si                      ; x0
    pop di
    pop si
    ret

; rc_walker_bbox - rc_robot_box for the walker where it stands now
rc_walker_bbox:
    push si
    mov si, [rcr_sx]
    push si
    mov si, [rcr_sy]
    push si
    mov ax, [rc_wk_sx]
    mov [rcr_sx], ax
    mov ax, [rc_wk_sy]
    mov [rcr_sy], ax
    mov ax, [rc_wk_x]
    mov dx, [rc_wk_y]
    call rc_robot_box
    pop si
    mov [rcr_sy], si
    pop si
    mov [rcr_sx], si
    pop si
    ret

; -----------------------------------------------------------------------------
; rc_cache_put - keep this band's composed scene in the cache (SPEC.md 142.1.2),
;                columns [rcv_cb0], [rcv_cbn] (the whole width when composing)
; rc_cache_get - put the cache's rows back into the band, columns [rcv_cb0],
;                [rcv_cbn] only (the bytes an animation frame commits)
; preserves: every register
; -----------------------------------------------------------------------------
rc_cache_put:
    cmp word [rc_cseg], 0
    je rc_xfer_ret
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov es, [rc_cseg]
.go:
    call rc_cache_row               ; DI = the band's first row, AX = stride
    mov si, rc_band
    mov bx, [rcv_cbn]
    add si, [rcv_cb0]
    add di, [rcv_cb0]
    jmp short rc_put_core

; rc_layer_put / rc_layer_get - the same over the bare-board layer: paper,
; plinth, squares, grid and border, which only a new layout changes
rc_layer_put:
    cmp word [rc_cseg], 0
    je rc_xfer_ret
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov ax, [rc_lpara]
    call rc_cache_sub
    mov es, ax
    jmp short rc_cache_put.go

; rc_stage_put / rc_stage_get - the Battle Stage's own byte columns
; ([rc_scb0], [rc_scbn] wide) of a band inside its rows, to and from the
; stage buffer: its background kept apart, so the scene cache under the
; stage survives the battle
rc_stage_put:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov ax, [rc_spara]
    call rc_cache_sub
    mov es, ax
    call rc_stage_row               ; DI = row offset, AX = stride
    mov si, rc_band
    add si, [rc_scb0]
    mov bx, ax
    ; fall through
; rc_put_core - [rcv_h] rows of BX bytes from band SI to ES:DI, stride AX;
; pops what its callers pushed
rc_put_core:
    mov dx, [rcv_h]
    sub ax, bx                      ; to the next row's columns
    cld
.lp:
    mov cx, bx
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    sub si, bx
    add si, RCV_STRIDE
    add di, ax
    dec dx
    jnz .lp
rc_xfer_pop:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
rc_xfer_ret:
    ret

rc_cache_get:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov bp, [rc_cseg]
.go:
    call rc_cache_row               ; DI = the band's first row, AX = stride
    mov si, di
    mov di, rc_band
    mov bx, [rcv_cbn]
    add si, [rcv_cb0]
    add di, [rcv_cb0]
    jmp short rc_get_core

rc_layer_get:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov ax, [rc_lpara]
    call rc_cache_sub
    xchg bp, ax
    jmp short rc_cache_get.go

rc_stage_get:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov ax, [rc_spara]
    call rc_cache_sub
    xchg bp, ax
    call rc_stage_row
    mov si, di
    mov di, rc_band
    add di, [rc_scb0]
    mov bx, ax
    ; fall through
; rc_get_core - [rcv_h] rows of BX bytes from BP:SI, stride AX, into band DI
rc_get_core:
    mov dx, [rcv_h]
    sub ax, bx
    push ds
    pop es                          ; ES = ours (the band)
    push ds
    mov ds, bp                      ; DS = the buffer: nothing below names ours
    cld
.lp:
    mov cx, bx
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    add si, ax
    sub di, bx
    add di, RCV_STRIDE
    dec dx
    jnz .lp
    pop ds
    jmp short rc_xfer_pop

; rc_cache_sub - AX = paragraphs into the cache -> AX = a segment based there:
; OSAPI_SEG's SEG_SUB, never `[rc_cseg] + paragraphs`. On kern_mega the claim
; is a SELECTOR and that sum is no selector at all - the #GP RobotChess took
; on every 386+ (SPEC.md 50.6.11, 142.1.2); a real-mode kernel answers the
; sum. Asked per transfer, as [rc_cseg] is read per transfer: the same window
; asked again is the same selector, and every one goes with the claim, which
; rc_cache_size gives back at each new layout. Clobbers BX, CX, DX and ES -
; every caller has saved them and sets them again. A refusal (kern_mega's LDT
; full) answers the claim's own base: the wrong rows, never a fault
rc_cache_sub:
    mov dx, [rc_cseg]
    mov bl, SEG_SUB
    xor cx, cx                      ; to the claim's end
    call OSAPI_SEG                  ; DX = the part's segment
    xchg ax, dx
    ret

; rc_cache_row - DI = cache offset of canvas row [rcv_y0], AX = [rc_cstr]
; (clobbers DX)
rc_cache_row:
    mov ax, [rcv_y0]
    mul word [rc_cstr]
    mov di, ax
    mov ax, [rc_cstr]
    ret

; rc_stage_row - DI = stage-buffer offset of canvas row [rcv_y0], AX =
; [rc_scbn] (clobbers DX)
rc_stage_row:
    mov ax, [rcv_y0]
    sub ax, [rc_bat_y0]
    mul word [rc_scbn]
    mov di, ax
    mov ax, [rc_scbn]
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
; THE CONTROL PANEL (right-hand HUD, SPEC.md 142.1.1)
;
; A black-and-white "hardware" panel in the HUD column: a raised turn plate,
; a framed portrait window holding a big vector robot (the side to move's
; Overlord, or the attacker during a capture), two LCD readouts (AI level and
; move number), a sunken move log and six raised push buttons (UNDO NEW ANIM /
; FULL INV SND) - a toggle that is ON is drawn pressed in, black.
;
; Every frame, shadow, fill and the portrait go into the 1bpp band buffer
; (rcvec.inc) and are committed one OSAPI_GFX_BLIT1 per band, inverted with
; the board when [rc_invert] is set; text follows with opaque OSAPI_FONT_RUN.
; Positions are canvas offsets from (rc_hud_x, rc_cy0), set by rc_hud_layout.
; -----------------------------------------------------------------------------

HB_X0       equ 4                   ; left edge of every box face
HB_X1       equ 120                 ; right edge of every box face
HB_TURN_Y   equ 4                   ; turn plate top
HB_TURN_H   equ 16                  ; turn plate height
HB_TOP      equ 26                  ; first free row below the turn plate
HB_BTN_W    equ 37                  ; push button face width
HB_BTN_H    equ 15                  ; push button face height
HB_BTN_DX   equ 40                  ; column pitch
HB_BTN_DY   equ 20                  ; row pitch
HB_INFO_H   equ 14                  ; LCD readout height
HB_LOG_PREF equ 75                  ; move log's preferred height
HB_POR_MIN  equ 36                  ; smallest portrait worth drawing
HB_POR_MAX  equ 96                  ; largest portrait

; -----------------------------------------------------------------------------
; rc_hud_layout - place the panel's parts for the content height [rc_ch]
; preserves: all
; -----------------------------------------------------------------------------
rc_hud_layout:
    push ax
    push bx
    push dx

    ; Buttons: two rows at the bottom. Windowed keeps 16 rows clear for the
    ; grow box; full screen has none.
    mov ax, [rc_ch]
    sub ax, 52
    cmp byte [rc_fs], 0
    je .bt
    add ax, 12
.bt:
    mov [rc_h_btn_y], ax
    mov word [rc_h_por_y], HB_TOP
    sub ax, 5
    mov bx, ax                      ; BX = bottom of the free region

    ; Portrait gets what the info row and a comfortable log leave
    mov ax, bx
    sub ax, HB_TOP + 20 + HB_LOG_PREF + 4
    cmp ax, HB_POR_MIN
    jge .p_ok
    xor ax, ax
    jmp short .p_set
.p_ok:
    cmp ax, HB_POR_MAX
    jle .p_set
    mov ax, HB_POR_MAX
.p_set:
    mov [rc_h_por_h], ax
    mov dx, HB_TOP
    test ax, ax
    jz .no_por
    add dx, ax
    add dx, 6
.no_por:
    mov [rc_h_info_y], dx
    add dx, 20
    mov [rc_h_log_y], dx
    mov ax, bx
    sub ax, dx
    cmp ax, 16
    jge .l_set
    xor ax, ax
.l_set:
    mov [rc_h_log_h], ax

    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; Box primitives into the band (canvas coords AX=x0, BX=y0, CX=x1, DX=y1)
; -----------------------------------------------------------------------------

; rc_hb_raised - 2px drop shadow, face in [rc_hbf_ink] ink, 1px black frame
rc_hb_raised:
    push ax
    push bx
    push cx
    push dx
    add ax, 2
    add bx, 2
    add cx, 2
    add dx, 2
    mov byte [rcv_ink], INK_BLACK
    call rcv_rect_fill
    pop dx
    pop cx
    pop bx
    pop ax
    ; fall through
; rc_hb_face - face fill in [rc_hbf_ink] + black frame; a black face gets a
;              white inner rule so it reads as a lit LCD, not a hole
rc_hb_face:
    push ax
    push bx
    push cx
    push dx
    mov al, [rc_hbf_ink]
    mov [rcv_ink], al
    pop dx
    pop cx
    pop bx
    pop ax
    call rcv_rect_fill
    mov byte [rcv_ink], INK_BLACK
    call rcv_rect_frame
    cmp byte [rc_hbf_ink], INK_BLACK
    jne .out
    push ax
    push bx
    push cx
    push dx
    inc ax
    inc bx
    dec cx
    dec dx
    mov byte [rcv_ink], INK_WHITE
    call rcv_rect_frame
    pop dx
    pop cx
    pop bx
    pop ax
.out:
    ret

; -----------------------------------------------------------------------------
; rc_hud_shapes - everything but text, into the active band
; -----------------------------------------------------------------------------
rc_hud_shapes:
    push ax
    push bx
    push cx
    push dx
    push si

    ; Double rule down the panel's left edge
    mov byte [rcv_ink], INK_BLACK
    xor ax, ax
    xor bx, bx
    mov cx, 1
    mov dx, [rc_ch]
    dec dx
    call rcv_rect_fill
    mov ax, 3
    mov cx, ax
    call rcv_line

    ; Turn plate: White's face is white, Black's is black
    mov byte [rc_hbf_ink], INK_WHITE
    cmp byte [rc_turn], SIDE_WHITE
    je .tp
    mov byte [rc_hbf_ink], INK_BLACK
.tp:
    mov ax, HB_X0
    mov bx, HB_TURN_Y
    mov cx, HB_X1
    mov dx, HB_TURN_Y + HB_TURN_H - 1
    call rc_hb_raised

    ; Portrait window
    cmp word [rc_h_por_h], 0
    je .no_por
    call rc_hud_portrait
.no_por:

    ; LCD readouts
    mov byte [rc_hbf_ink], INK_BLACK
    mov ax, HB_X0
    mov bx, [rc_h_info_y]
    mov cx, 58
    mov dx, bx
    add dx, HB_INFO_H - 1
    call rc_hb_face
    mov ax, 64
    mov cx, HB_X1
    call rc_hb_face

    ; Sunken move log: white face, frame, inner shadow top and left
    mov dx, [rc_h_log_h]
    test dx, dx
    jz .no_log
    mov byte [rc_hbf_ink], INK_WHITE
    mov ax, HB_X0
    mov bx, [rc_h_log_y]
    mov cx, HB_X1 + 2
    add dx, bx
    dec dx
    call rc_hb_face
    mov byte [rcv_ink], INK_BLACK
    mov ax, HB_X0 + 1
    mov dx, bx
    inc dx
    mov bx, HB_X1 + 1
    call rcv_hline                  ; inner shadow, top
    mov ax, HB_X0 + 1
    mov bx, dx
    mov cx, ax
    mov dx, [rc_h_log_y]
    add dx, [rc_h_log_h]
    sub dx, 2
    call rcv_line                   ; inner shadow, left
    ; rule under the header
    mov ax, HB_X0 + 2
    mov bx, HB_X1
    mov dx, [rc_h_log_y]
    add dx, 13
    call rcv_hline
    ; rule above the captured counts when they fit
    cmp word [rc_h_log_h], HB_LOG_PREF - 4
    jl .no_log
    mov dx, [rc_h_log_y]
    add dx, [rc_h_log_h]
    sub dx, 23
    call rcv_hline
.no_log:

    ; Push buttons
    xor si, si
.btn_lp:
    call rc_btn_rect                ; AX,BX,CX,DX = face of button SI
    call rc_btn_on
    jc .b_on
    mov byte [rc_hbf_ink], INK_WHITE
    call rc_hb_raised
    jmp short .b_nx
.b_on:
    add ax, 2                       ; pressed: sunk into its shadow
    add bx, 2
    add cx, 2
    add dx, 2
    mov byte [rc_hbf_ink], INK_BLACK
    call rc_hb_face
.b_nx:
    inc si
    cmp si, 6
    jb .btn_lp

    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rc_hud_portrait - framed window: dithered sky, floor in perspective, robot
rc_hud_portrait:
    push ax
    push bx
    push cx
    push dx
    push si

    mov byte [rc_hbf_ink], INK_WHITE
    mov ax, HB_X0
    mov bx, [rc_h_por_y]
    mov cx, HB_X1
    mov dx, bx
    add dx, [rc_h_por_h]
    dec dx
    call rc_hb_raised
    ; second (inner) frame line: a thick bezel
    inc ax
    inc bx
    dec cx
    dec dx
    mov byte [rcv_ink], INK_BLACK
    call rcv_rect_frame

    ; Horizon at two thirds; sky above it is the 50% dither
    mov si, [rc_h_por_h]
    shl si, 1
    mov ax, si
    mov si, 3
    push dx
    xor dx, dx
    div si
    pop dx
    add ax, [rc_h_por_y]
    mov [rc_h_horiz], ax
    push dx
    mov dx, ax
    dec dx
    mov ax, HB_X0 + 2
    mov bx, [rc_h_por_y]
    add bx, 2
    mov cx, HB_X1 - 2
    mov byte [rcv_ink], INK_HATCH
    call rcv_rect_fill
    pop dx
    ; horizon line
    mov byte [rcv_ink], INK_BLACK
    mov ax, HB_X0 + 2
    mov bx, HB_X1 - 2
    push dx
    mov dx, [rc_h_horiz]
    call rcv_hline
    pop dx
    ; floor: five lines fanning from the vanishing point to the bottom
    mov si, -2
.fl_lp:
    mov ax, si
    mov cx, 28
    imul cx
    add ax, 62
    mov cx, ax
    mov ax, 62
    mov bx, [rc_h_horiz]
    mov dx, [rc_h_por_y]
    add dx, [rc_h_por_h]
    sub dx, 3
    call rcv_line
    inc si
    cmp si, 3
    jl .fl_lp

    ; The robot: feet on the floor, as tall as the window allows
    mov ax, [rc_h_por_h]            ; two thirds of the window
    shl ax, 1
    mov cl, 3
    div cl
    xor ah, ah
    cmp ax, 64
    jbe .sy_ok
    mov ax, 64
.sy_ok:
    mov [rcr_sy], ax
    mov dx, 256
    mul dx
    div word [rc_aspect_q8]
    cmp ax, 100
    jbe .sx_ok
    mov ax, 100
.sx_ok:
    mov [rcr_sx], ax
    mov word [rcr_cx], 62
    mov ax, [rc_h_por_y]
    add ax, [rc_h_por_h]
    sub ax, 7
    mov [rcr_by], ax
    mov word [rcr_dir], 1
    mov al, [rc_idle_ph]
    mov [rcr_anim], al
    mov byte [rcr_pose], POSE_IDLE
    call rc_hud_robot               ; AL = piece shown
    cmp byte [rc_mode], MODE_BATTLE
    jne .draw
    mov byte [rcr_pose], POSE_ATTACK
.draw:
    call rc_draw_robot

    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rc_hud_robot - AL = the piece the portrait shows
rc_hud_robot:
    cmp byte [rc_mode], MODE_BATTLE
    jne .king
    mov al, [rc_bat_atk]
    ret
.king:
    mov al, [rc_turn]
    cmp byte [rc_status], ST_MATE
    jne .k
    xor al, SIDE_MASK               ; the winner salutes
.k:
    or al, PC_KING
    ret

; rc_btn_rect - face of button SI (0..5) -> AX=x0, BX=y0, CX=x1, DX=y1
rc_btn_rect:
    push si
    mov ax, si
    xor bx, bx
    cmp ax, 3
    jb .r0
    sub ax, 3
    mov bx, HB_BTN_DY
.r0:
    add bx, [rc_h_btn_y]
    mov dx, HB_BTN_DX
    mul dx
    add ax, HB_X0
    mov cx, ax
    add cx, HB_BTN_W - 1
    mov dx, bx
    add dx, HB_BTN_H - 1
    pop si
    ret

; rc_btn_on - CF = 1 if toggle button SI is on (drawn pressed)
rc_btn_on:
    push bx
    mov bx, si
    shl bx, 1
    mov bx, [rc_btn_flag + bx]
    test bx, bx
    jz .off
    cmp byte [bx], 0
    je .off
    pop bx
    stc
    ret
.off:
    pop bx
    clc
    ret

; rc_hit_button - screen (CX, DX) -> CF = 0 and AL = button 0..5, else CF = 1
rc_hit_button:
    push bx
    push cx
    push dx
    push si
    mov ax, cx
    sub ax, [rc_hud_x]
    js .miss
    sub dx, [rc_cy0]
    js .miss
    mov cx, ax                      ; CX = canvas x, DX = canvas y
    xor si, si
.lp:
    push cx
    push dx
    mov [rc_hb_px], cx
    mov [rc_hb_py], dx
    call rc_btn_rect
    add cx, 2                       ; the shadow is part of the button
    add dx, 2
    cmp [rc_hb_px], ax
    jl .no
    cmp [rc_hb_px], cx
    jg .no
    cmp [rc_hb_py], bx
    jl .no
    cmp [rc_hb_py], dx
    jg .no
    pop dx
    pop cx
    mov ax, si
    clc
    jmp short .out
.no:
    pop dx
    pop cx
    inc si
    cmp si, 6
    jb .lp
.miss:
    stc
.out:
    pop si
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; rc_draw_hud - the whole panel: bands, then text; also the board's two text
;               overlays (battle title, promotion box)
; in:  gfx lock held, clip armed, ES = KERNEL_SEG
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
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

    ; Panel shapes, one band at a time
    xor si, si
.band:
    cmp si, [rc_ch]
    jae .text
    mov dx, [rc_ch]
    sub dx, si
    cmp dx, RCV_BAND_H
    jbe .bh
    mov dx, RCV_BAND_H
.bh:
    mov word [rcv_paper], 0FFFFh
    mov ax, [rc_hud_x]
    mov bx, [rc_cy0]
    add bx, si
    mov cx, [rc_hud_w]
    call rcv_begin
    call rc_hud_shapes
    call rcv_commit
    add si, dx
    jmp short .band

.text:
    ; Turn plate text, in the plate's own polarity
    call rc_turn_str                ; SI = string
    mov bx, HB_X0
    mov cx, HB_X1 - HB_X0 + 1
    mov dx, HB_TURN_Y + 4
    mov al, [rc_hud_ink]
    mov ah, [rc_hud_pap]
    cmp byte [rc_turn], SIDE_WHITE
    je .tt
    xchg al, ah
.tt:
    call rc_hud_ctext

    ; LCD readouts: AI level (or mode) and move number
    mov si, rc_s_m2p
    cmp byte [rc_players], 1
    je .lv
    mov si, rc_s_mdemo
    cmp byte [rc_players], 2
    je .lv
    mov bl, [rc_diff]
    xor bh, bh
    shl bx, 1
    mov si, [rc_s_diffs + bx]
.lv:
    mov bx, HB_X0
    mov cx, 58 - HB_X0 + 1
    mov dx, [rc_h_info_y]
    add dx, 3
    mov al, [rc_hud_pap]
    mov ah, [rc_hud_ink]
    call rc_hud_ctext
    call rc_fmt_moveno              ; SI = "MV nn"
    mov bx, 64
    mov cx, HB_X1 - 64 + 1
    call rc_hud_ctext

    ; Move log
    cmp word [rc_h_log_h], 0
    je .buttons
    call rc_draw_log

.buttons:
    xor di, di
.bl_lp:
    mov si, di
    call rc_btn_rect                ; AX = x0, BX = y0
    mov cx, ax
    mov al, [rc_hud_ink]
    mov ah, [rc_hud_pap]
    call rc_btn_on
    jnc .bl_dr
    xchg al, ah                     ; pressed: white on black, sunk 2px
    add cx, 2
    add bx, 2
.bl_dr:
    mov dx, bx
    add dx, 4
    mov bx, di
    shl bx, 1
    mov si, [rc_btn_lbl + bx]
    mov bx, cx
    mov cx, HB_BTN_W
    call rc_hud_ctext
    inc di
    cmp di, 6
    jb .bl_lp

    ; If battle stage is active, also draw the full attack title inside the stage banner!
    cmp byte [rc_mode], MODE_BATTLE
    jne .no_bt_cap
    call rc_draw_stage_title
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

; rc_draw_stage_title - the attack's name in the Battle Stage banner
rc_draw_stage_title:
    push ax
    push bx
    push cx
    push dx
    push si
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
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rc_turn_str - SI = the turn plate's text
rc_turn_str:
    push ax
    push bx
    cmp byte [rc_mode], MODE_BATTLE
    jne .not_bat
    mov bl, [rc_bat_atk]
    and bl, TYPE_MASK
    xor bh, bh
    shl bx, 1
    mov si, [rc_atk_short + bx]
    jmp short .out
.not_bat:
    mov si, rc_s_promo1
    cmp byte [rc_mode], MODE_PROMO
    je .out
    mov si, rc_s_wturn
    cmp byte [rc_turn], SIDE_WHITE
    je .t_chk
    mov si, rc_s_bturn
.t_chk:
    cmp byte [rc_ai_active], 0
    je .t_st
    mov si, rc_s_think
    jmp short .out
.t_st:
    mov al, [rc_status]
    cmp al, ST_CHECK
    jne .t_m
    mov si, rc_s_check
    jmp short .out
.t_m:
    cmp al, ST_MATE
    jne .t_s
    mov si, rc_s_wmate
    cmp byte [rc_turn], SIDE_BLACK
    je .out
    mov si, rc_s_bmate
    jmp short .out
.t_s:
    cmp al, ST_STALE
    jne .t_d
    mov si, rc_s_stale
    jmp short .out
.t_d:
    cmp al, ST_DRAW50
    jb .out
    mov si, rc_s_draw
.out:
    pop bx
    pop ax
    ret

; rc_hud_ctext - centre NUL string SI in canvas box x BX, width CX, at canvas
;                row DX; AL = ink, AH = paper
rc_hud_ctext:
    push ax
    push bx
    push cx
    push dx
    push ax
    call OSAPI_FONT_WIDTH           ; AX = pixel width
    sub cx, ax
    sar cx, 1
    jns .ok
    xor cx, cx
.ok:
    add cx, bx
    add cx, [rc_hud_x]
    add dx, [rc_cy0]
    pop ax
    call OSAPI_FONT_RUN
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rc_hud_text - NUL string SI at canvas (CX, DX) in ink on paper
rc_hud_text:
    push cx
    push dx
    add cx, [rc_hud_x]
    add dx, [rc_cy0]
    call rc_hud_line
    pop dx
    pop cx
    ret

; rc_fmt_moveno - SI = "MV n" for the current full move (1..999)
rc_fmt_moveno:
    push ax
    push bx
    push dx
    push di
    mov di, rc_cap_buf + 7          ; digits written backwards from here
    mov byte [di], 0
    mov ax, [rc_fullmove]
    cmp ax, 999
    jbe .n
    mov ax, 999
.n:
    mov bx, 10
.dv:
    xor dx, dx
    div bx
    add dl, '0'
    dec di
    mov [di], dl
    test ax, ax
    jnz .dv
    dec di
    mov byte [di], ' '
    dec di
    mov byte [di], 'V'
    dec di
    mov byte [di], 'M'
    mov si, di
    pop di
    pop dx
    pop bx
    pop ax
    ret

; rc_draw_log - header, the last moves as White | Black pairs, captures
rc_draw_log:
    push ax
    push bx
    push cx
    push dx
    push si
    push di

    ; Header: MOVES, or what the user can press right now
    mov si, rc_s_loghdr
    cmp byte [rc_mode], MODE_BATTLE
    jne .h1
    mov si, rc_s_skip
.h1:
    cmp byte [rc_mode], MODE_PROMO
    jne .h2
    mov si, rc_s_promo2
.h2:
    mov bx, HB_X0 + 2
    mov cx, HB_X1 - HB_X0 - 1
    mov dx, [rc_h_log_y]
    add dx, 3
    mov al, [rc_hud_ink]
    mov ah, [rc_hud_pap]
    call rc_hud_ctext

    ; Pair the log into rows: rc_lr[r*2] = White's entry, [r*2+1] = Black's
    xor bx, bx                      ; BX = entry index
    xor di, di                      ; DI = row * 4
.pr_lp:
    mov al, [rc_log_n]
    xor ah, ah
    cmp bx, ax
    jae .paired
    mov word [rc_lr + di], 0
    mov word [rc_lr + di + 2], 0
    call rc_log_ptr                 ; SI = entry BX
    cmp byte [si], 'B'
    je .black
    lea ax, [si + 2]
    mov [rc_lr + di], ax
    inc bx
    mov al, [rc_log_n]
    xor ah, ah
    cmp bx, ax
    jae .row_done
    call rc_log_ptr
    cmp byte [si], 'B'
    jne .row_done
.black:
    lea ax, [si + 2]
    mov [rc_lr + di + 2], ax
    inc bx
.row_done:
    add di, 4
    jmp short .pr_lp
.paired:
    ; DI = rows * 4. Rows that fit: (log_h - 17 - captures) / 9
    mov ax, [rc_h_log_h]
    sub ax, 17
    cmp word [rc_h_log_h], HB_LOG_PREF - 4
    jl .nocap
    sub ax, 22
.nocap:
    test ax, ax
    jg .rows
    xor ax, ax
.rows:
    mov cl, 9
    div cl
    xor ah, ah                      ; AX = rows that fit
    shl ax, 1
    shl ax, 1
    xor bx, bx                      ; BX = first row * 4
    cmp di, ax
    jbe .first
    mov bx, di
    sub bx, ax
.first:
    mov dx, [rc_h_log_y]
    add dx, 16
.row_lp:
    cmp bx, di
    jae .caps
    mov si, [rc_lr + bx]
    test si, si
    jz .r_b
    mov cx, HB_X0 + 5
    call rc_hud_text
.r_b:
    mov si, [rc_lr + bx + 2]
    test si, si
    jz .r_nx
    mov cx, 64
    call rc_hud_text
.r_nx:
    add dx, 9
    add bx, 4
    jmp short .row_lp

.caps:
    cmp word [rc_h_log_h], HB_LOG_PREF - 4
    jl .out
    mov dx, [rc_h_log_y]
    add dx, [rc_h_log_h]
    sub dx, 20
    mov cx, HB_X0 + 5
    call rc_fmt_caps_w
    call rc_hud_text
    add dx, 9
    call rc_fmt_caps_b
    call rc_hud_text
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rc_log_ptr - SI = log entry BX
rc_log_ptr:
    push ax
    mov ax, bx
    shl ax, 1
    mov si, ax
    shl ax, 1
    shl ax, 1
    add si, ax
    add si, rc_log
    pop ax
    ret

; rc_hud_now - repaint just the panel from a callback (gfx lock held)
rc_hud_now:
    push bx
    mov bx, [rc_win]
    call OSAPI_WM_CLIP_SET
    jc .out
    call rc_draw_hud
    cmp byte [rc_fs], 0
    jne .clr
    call OSAPI_WM_GROW
.clr:
    call OSAPI_WM_CLIP_CLEAR
.out:
    pop bx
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
rc_s_wturn:  db 'WHITE TO MOVE', 0
rc_s_bturn:  db 'BLACK TO MOVE', 0
rc_s_think:  db 'AI THINKING..', 0
rc_s_check:  db '!! CHECK !!', 0
rc_s_wmate:  db 'WHITE WINS!', 0
rc_s_bmate:  db 'BLACK WINS!', 0
rc_s_stale:  db 'STALEMATE!', 0
rc_s_draw:   db 'DRAW GAME', 0

rc_s_diffs:  dw rc_s_d0, rc_s_d1, rc_s_d2
rc_s_d0:     db 'SCOUT', 0
rc_s_d1:     db 'TACTIC', 0
rc_s_d2:     db 'OVERLD', 0
rc_s_m2p:    db '2 PLYR', 0
rc_s_mdemo:  db 'DEMO', 0

rc_s_skip:   db 'SPACE: SKIP', 0
rc_s_promo1: db 'PROMOTE PAWN!', 0
rc_s_promo2: db 'PRESS Q R B N', 0
rc_s_pbox1:  db 'PROMOTE ROBOT PAWN', 0
rc_s_pbox2:  db '[Q]ueen [R]k [B] [N]', 0
rc_s_loghdr: db 'MOVES', 0

; Push buttons: labels, and the byte each toggle reflects (0 = momentary)
rc_btn_lbl:  dw rc_bl_0, rc_bl_1, rc_bl_2, rc_bl_3, rc_bl_4, rc_bl_5
rc_btn_flag: dw 0, 0, rc_cinematics, rc_fs, rc_invert, rc_sound
rc_bl_0:     db 'UNDO', 0
rc_bl_1:     db 'NEW', 0
rc_bl_2:     db 'ANIM', 0
rc_bl_3:     db 'FULL', 0
rc_bl_4:     db 'INV', 0
rc_bl_5:     db 'SND', 0

rc_atk_short:
    dw rc_as_0, rc_as_1, rc_as_2, rc_as_3, rc_as_4, rc_as_5, rc_as_6
rc_as_0:     db 'COMBAT!', 0
rc_as_1:     db 'LASER CUTTER!', 0
rc_as_2:     db 'LANCE CHARGE!', 0
rc_as_3:     db 'TESLA STRIKE!', 0
rc_as_4:     db 'SIEGE CANNON!', 0
rc_as_5:     db 'ORBITAL BEAM!', 0
rc_as_6:     db 'SEISMIC SMASH!', 0
