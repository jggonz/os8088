; =============================================================================
; os8088 - apps/roboches/rcrobots.inc
;
; Six distinct articulated vector robot chess pieces and six distinct
; multi-phase BattleChess capture attack choreographies (SPEC.md 142.2).
;
; Local robot coordinate space:
;   lx in [-32 .. +32]  (0 = horizontal center, + = facing direction)
;   ly in [-64 ..   0]  (0 = ground/feet, -64 = top of crown/antenna)
;
; Every robot is drawn with contrasting silhouette fills + wireframe detail so
; both White and Black robots read crisply on light squares, dark hatched
; squares, and in inverted monochrome mode.
; =============================================================================

POSE_IDLE   equ 0
POSE_WALK   equ 1
POSE_ATTACK equ 2
POSE_HIT    equ 3

; Vector blueprint opcodes
VC_END      equ 0
VC_TRAP     equ 1                   ; y1, x1L, x1R, y2, x2L, x2R (filled+outlined)
VC_BOX      equ 2                   ; x1, y1, x2, y2 (filled+outlined)
VC_CIRC     equ 3                   ; cx, cy, r (filled+outlined)
VC_LINE     equ 4                   ; x1, y1, x2, y2 (wireframe detail)
VC_VISOR    equ 5                   ; x1, y1, x2, y2 (visor bar)
VC_ACC      equ 6                   ; x1, y1, x2, y2 (hatched accent panel)
VC_THICK    equ 7                   ; x1, y1, x2, y2 (bold 2px line)

RC_BAT_FRAMES equ 24                ; total frames per capture cinematic

; -----------------------------------------------------------------------------
; rcr_pt - transform local robot signed byte (AL=lx, AH=ly) -> canvas (AX, DX)
; preserves: BX, CX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcr_pt:
    push bx
    push cx
    mov bx, ax

    mov al, bl
    cbw
    cmp word [rcr_dir], 0
    jge .dir_p
    neg ax
.dir_p:
    imul word [rcr_sx]
    mov cl, 6
    sar ax, cl
    add ax, [rcr_cx]
    push ax

    mov al, bh
    cbw
    imul word [rcr_sy]
    mov cl, 6
    sar ax, cl
    add ax, [rcr_by]
    mov dx, ax
    pop ax

    pop cx
    pop bx
    ret

; rcr_x - transform local signed byte AL=lx -> canvas AX
rcr_x:
    push cx
    push dx
    cbw
    cmp word [rcr_dir], 0
    jge .p
    neg ax
.p:
    imul word [rcr_sx]
    mov cl, 6
    sar ax, cl
    add ax, [rcr_cx]
    pop dx
    pop cx
    ret

; rcr_y - transform local signed byte AL=ly -> canvas AX
rcr_y:
    push cx
    push dx
    cbw
    imul word [rcr_sy]
    mov cl, 6
    sar ax, cl
    add ax, [rcr_by]
    pop dx
    pop cx
    ret

; rcr_line_loc - draw line from local (AL=x1, AH=y1) to (BL=x2, BH=y2) in [rcv_ink]
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
rcr_line_loc:
    push ax
    push bx
    push cx
    push dx
    call rcr_pt                     ; AX=px1, DX=py1
    push ax
    push dx
    mov ax, bx
    call rcr_pt                     ; AX=px2, DX=py2
    mov cx, ax
    pop bx                          ; py1
    pop ax                          ; px1
    call rcv_line
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rcr_thick_loc - draw 2px line from local (AL,AH) to (BL,BH) in [rcv_ink]
rcr_thick_loc:
    push ax
    push bx
    push cx
    push dx
    call rcr_pt
    push ax
    push dx
    mov ax, bx
    call rcr_pt
    mov cx, ax
    pop bx
    pop ax
    call rcv_thick_line
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rcr_set_palette - set fill/line/visor/accent inks from [rcr_side] & [rcr_pose]
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcr_set_palette:
    push ax
    mov al, [rcr_side]
    cmp byte [rcr_pose], POSE_HIT
    jne .no_fl
    test byte [rcr_anim], 1
    jz .no_fl
    xor al, SIDE_MASK
.no_fl:
    ; External appendages (crown spikes, wings, coils, legs, weapons) always use
    ; INK_BLACK so they pop against white paper AND glow white in inverted mode!
    mov byte [rcr_ext_ink], INK_BLACK
    test al, SIDE_MASK
    jnz .blk
    mov byte [rcr_fill_ink], INK_WHITE
    mov byte [rcr_line_ink], INK_BLACK
    mov byte [rcr_vis_ink],  INK_BLACK
    mov byte [rcr_acc_ink],  INK_HATCH
    jmp short .out
.blk:
    mov byte [rcr_fill_ink], INK_BLACK
    mov byte [rcr_line_ink], INK_WHITE
    mov byte [rcr_vis_ink],  INK_WHITE
    mov byte [rcr_acc_ink],  INK_DHATCH
.out:
    pop ax
    ret

; -----------------------------------------------------------------------------
; rcr_draw_trap_raw - filled + outlined trapezoid from [rcr_p0..p5]
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcr_draw_trap_raw:
    push ax
    push bx
    push cx
    push dx

    mov al, [rcr_p0]
    call rcr_y
    mov [rcv_ty1], ax
    mov al, [rcr_p3]
    call rcr_y
    mov [rcv_ty2], ax

    mov al, [rcr_p1]
    call rcr_x
    mov bx, ax
    mov al, [rcr_p2]
    call rcr_x
    cmp bx, ax
    jle .t1ok
    xchg bx, ax
.t1ok:
    mov [rcv_tx1l], bx
    mov [rcv_tx1r], ax

    mov al, [rcr_p4]
    call rcr_x
    mov bx, ax
    mov al, [rcr_p5]
    call rcr_x
    cmp bx, ax
    jle .t2ok
    xchg bx, ax
.t2ok:
    mov [rcv_tx2l], bx
    mov [rcv_tx2r], ax

    mov al, [rcr_fill_ink]
    mov [rcv_ink], al
    call rcv_trap

    mov al, [rcr_line_ink]
    mov [rcv_ink], al
    mov ax, [rcv_tx1l]
    mov bx, [rcv_ty1]
    mov cx, [rcv_tx1r]
    mov dx, bx
    call rcv_line
    mov ax, [rcv_tx2l]
    mov bx, [rcv_ty2]
    mov cx, [rcv_tx2r]
    mov dx, bx
    call rcv_line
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

    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rcr_draw_box_raw - filled + outlined box from [rcr_p0..p3] = x1,y1,x2,y2
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcr_draw_box_raw:
    push ax
    push bx
    push cx
    push dx

    mov al, [rcr_p0]
    call rcr_x
    mov bx, ax
    mov al, [rcr_p2]
    call rcr_x
    cmp bx, ax
    jle .xok
    xchg bx, ax
.xok:
    push bx
    push ax

    mov al, [rcr_p1]
    call rcr_y
    mov bx, ax
    mov al, [rcr_p3]
    call rcr_y
    cmp bx, ax
    jle .yok
    xchg bx, ax
.yok:
    mov dx, ax
    pop cx
    pop ax

    push ax
    mov al, [rcr_fill_ink]
    mov [rcv_ink], al
    pop ax
    call rcv_rect_fill

    push ax
    mov al, [rcr_line_ink]
    mov [rcv_ink], al
    pop ax
    call rcv_rect_frame

    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rcr_run_cmd - execute vector robot blueprint bytecode at DS:SI
; preserves: BX, CX, DX, DI, BP, ES
; -----------------------------------------------------------------------------
rcr_run_cmd:
    push ax
    push bx
    push cx
    push dx
    push si
.next:
    mov al, [si]
    inc si
    test al, al
    jz .done

    cmp al, VC_TRAP
    jne .not_trap
    mov al, [si]
    mov [rcr_p0], al
    mov al, [si + 1]
    mov [rcr_p1], al
    mov al, [si + 2]
    mov [rcr_p2], al
    mov al, [si + 3]
    mov [rcr_p3], al
    mov al, [si + 4]
    mov [rcr_p4], al
    mov al, [si + 5]
    mov [rcr_p5], al
    add si, 6
    call rcr_draw_trap_raw
    jmp short .next

.not_trap:
    cmp al, VC_BOX
    jne .not_box
    mov al, [si]
    mov [rcr_p0], al
    mov al, [si + 1]
    mov [rcr_p1], al
    mov al, [si + 2]
    mov [rcr_p2], al
    mov al, [si + 3]
    mov [rcr_p3], al
    add si, 4
    call rcr_draw_box_raw
    jmp short .next

.not_box:
    cmp al, VC_CIRC
    jne .not_circ
    mov al, [si]
    mov ah, [si + 1]
    call rcr_pt
    push ax
    push dx
    mov al, [si + 2]
    xor ah, ah
    mul word [rcr_sx]
    mov cl, 6
    shr ax, cl
    cmp ax, 1
    jae .rxok
    mov ax, 1
.rxok:
    mov cx, ax
    mov al, [si + 2]
    xor ah, ah
    mul word [rcr_sy]
    push cx
    mov cl, 6
    shr ax, cl
    pop cx
    cmp ax, 1
    jae .ryok
    mov ax, 1
.ryok:
    mov dx, ax
    pop bx
    pop ax
    add si, 3
    push ax
    mov al, [rcr_fill_ink]
    mov [rcv_ink], al
    pop ax
    call rcv_disc
    push ax
    mov al, [rcr_line_ink]
    mov [rcv_ink], al
    pop ax
    call rcv_circle
    jmp .next

.not_circ:
    cmp al, VC_LINE
    jne .not_line
    mov al, [rcr_line_ink]
    mov [rcv_ink], al
    call rcr_emit_line
    add si, 4
    jmp .next

.not_line:
    cmp al, VC_VISOR
    jne .not_vis
    mov al, [rcr_vis_ink]
    mov [rcv_ink], al
    call rcr_emit_rect
    add si, 4
    jmp .next

.not_vis:
    cmp al, VC_ACC
    jne .not_acc
    mov al, [rcr_acc_ink]
    mov [rcv_ink], al
    call rcr_emit_rect
    add si, 4
    jmp .next

.not_acc:
    cmp al, VC_THICK
    jne .done
    mov al, [rcr_ext_ink]
    mov [rcv_ink], al
    mov al, [si]
    mov ah, [si + 1]
    call rcr_pt
    push ax
    push dx
    mov al, [si + 2]
    mov ah, [si + 3]
    call rcr_pt
    mov cx, ax
    pop bx
    pop ax
    call rcv_thick_line
    add si, 4
    jmp .next

.done:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

rcr_emit_line:
    push ax
    push bx
    push cx
    push dx
    mov al, [si]
    mov ah, [si + 1]
    call rcr_pt
    push ax
    push dx
    mov al, [si + 2]
    mov ah, [si + 3]
    call rcr_pt
    mov cx, ax
    pop bx
    pop ax
    call rcv_line
    pop dx
    pop cx
    pop bx
    pop ax
    ret

rcr_emit_rect:
    push ax
    push bx
    push cx
    push dx
    mov al, [si]
    call rcr_x
    mov bx, ax
    mov al, [si + 2]
    call rcr_x
    cmp bx, ax
    jle .xok
    xchg bx, ax
.xok:
    push bx
    push ax
    mov al, [si + 1]
    call rcr_y
    mov bx, ax
    mov al, [si + 3]
    call rcr_y
    cmp bx, ax
    jle .yok
    xchg bx, ax
.yok:
    mov dx, ax
    pop cx
    pop ax
    call rcv_rect_fill
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_draw_robot - draw any of the 6 animated vector robots at (rcr_cx, rcr_by)
; in:  AL = piece byte (bits 0..2 = type 1..6, bit 3 = side)
;      [rcr_cx], [rcr_by], [rcr_sx], [rcr_sy], [rcr_dir], [rcr_anim], [rcr_pose]
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_draw_robot:
    push ax
    push bx
    push cx
    push dx
    push si
    push di

    mov ah, al
    and ah, SIDE_MASK
    mov [rcr_side], ah
    and al, TYPE_MASK
    jz .out
    mov [rcr_type], al

    call rcr_set_palette

    push word [rcr_cx]
    push word [rcr_by]

    ; Compute animation wave DL in [-4 .. +4]
    mov bl, [rcr_anim]
    and bl, 7
    xor bh, bh
    mov dl, [rcr_wave8 + bx]
    mov [rcr_sway], dl

    ; Hit recoil jitter
    cmp byte [rcr_pose], POSE_HIT
    jne .no_shake
    mov al, dl
    cbw
    add [rcr_cx], ax
.no_shake:

    ; Bishop continuously hovers; other pieces bob when walking
    cmp byte [rcr_type], PC_BISHOP
    jne .chk_walk
    mov al, dl
    cbw
    sar ax, 1
    add [rcr_by], ax
    jmp short .disp
.chk_walk:
    cmp byte [rcr_pose], POSE_WALK
    jne .disp
    mov al, dl
    cbw
    test ax, ax
    jns .wpos
    neg ax
.wpos:
    sar ax, 1
    sub [rcr_by], ax

.disp:
    ; Draw ground contact shadow/pedestal ring (keeps robot anchored on 3D board)
    mov byte [rcv_ink], INK_BLACK
    cmp byte [rcr_side], SIDE_BLACK
    jne .shd_ok
    mov byte [rcv_ink], INK_WHITE
.shd_ok:
    mov al, -16
    mov ah, 0
    mov bl, 16
    mov bh, 0
    call rcr_line_loc

    mov al, [rcr_type]
    cmp al, PC_PAWN
    je .do_pawn
    cmp al, PC_ROOK
    je .do_rook
    cmp al, PC_KNIGHT
    je .do_knight
    cmp al, PC_BISHOP
    je .do_bishop
    cmp al, PC_QUEEN
    je .do_queen
    jmp .do_king

; --- 1. PAWN: SENTRY BOT ---
.do_pawn:
    ; Articulated biped legs (swing forward/back when walking)
    mov dl, 0
    cmp byte [rcr_pose], POSE_WALK
    jne .pw_leg_ok
    mov dl, [rcr_sway]
.pw_leg_ok:
    ; Left leg box
    mov al, -10
    sub al, dl
    mov [rcr_p0], al
    mov byte [rcr_p1], -16
    add al, 6
    mov [rcr_p2], al
    mov byte [rcr_p3], 0
    call rcr_draw_box_raw
    ; Right leg box
    mov al, 4
    add al, dl
    mov [rcr_p0], al
    mov byte [rcr_p1], -16
    add al, 6
    mov [rcr_p2], al
    mov byte [rcr_p3], 0
    call rcr_draw_box_raw

    mov si, rcr_bp_pawn
    call rcr_run_cmd

    ; Articulated plasma-cutter arm (raises high in POSE_ATTACK)
    mov al, [rcr_ext_ink]
    mov [rcv_ink], al
    mov al, 10
    mov ah, -30
    mov bl, 22
    mov bh, -24
    cmp byte [rcr_pose], POSE_ATTACK
    jne .pw_arm_ok
    mov bl, 28
    mov bh, -40
.pw_arm_ok:
    call rcr_thick_loc
    ; Blinking antenna tip (preserve AX = cx across ink store!)
    test byte [rcr_anim], 2
    jz .body_done
    mov al, 0
    mov ah, -61
    call rcr_pt
    push ax
    mov al, [rcr_ext_ink]
    mov [rcv_ink], al
    pop ax
    mov bx, dx
    mov cx, 2
    mov dx, 2
    call rcv_disc
    jmp .body_done

; --- 2. ROOK: FORTRESS MECH ---
.do_rook:
    mov si, rcr_bp_rook
    call rcr_run_cmd

    ; Animated tread wheel spokes (shift slightly with anim phase)
    mov al, [rcr_line_ink]
    mov [rcv_ink], al
    mov dl, [rcr_anim]
    and dl, 3
    sub dl, 1                       ; -1..+2
    mov al, -15
    add al, dl
    mov ah, -9
    mov bl, al
    mov bh, -3
    call rcr_line_loc
    mov al, 0
    add al, dl
    mov bl, al
    call rcr_line_loc
    mov al, 14
    add al, dl
    mov bl, al
    call rcr_line_loc

    ; Twin shoulder siege cannons (recoil during POSE_ATTACK)
    mov dl, 0
    cmp byte [rcr_pose], POSE_ATTACK
    jne .rk_cn_ok
    test byte [rcr_anim], 1
    jz .rk_cn_ok
    mov dl, -5                      ; recoil kickback
.rk_cn_ok:
    mov al, 14
    add al, dl
    mov [rcr_p0], al
    mov byte [rcr_p1], -39
    add al, 14
    mov [rcr_p2], al
    mov byte [rcr_p3], -34
    call rcr_draw_box_raw
    mov al, 14
    add al, dl
    mov [rcr_p0], al
    mov byte [rcr_p1], -31
    add al, 12
    mov [rcr_p2], al
    mov byte [rcr_p3], -27
    call rcr_draw_box_raw
    jmp .body_done

; --- 3. KNIGHT: STRIDER MECH ---
.do_knight:
    ; Articulated quadruped cyber-steed legs
    mov dl, 0
    cmp byte [rcr_pose], POSE_IDLE
    je .kn_l_ok
    mov dl, [rcr_sway]
    add dl, dl
.kn_l_ok:
    mov al, [rcr_ext_ink]
    mov [rcv_ink], al
    ; Rear leg
    mov al, -14
    mov ah, -16
    mov bl, -18
    sub bl, dl
    mov bh, 0
    call rcr_thick_loc
    ; Mid-rear leg
    mov al, -6
    mov ah, -16
    mov bl, -6
    add bl, dl
    mov bh, 0
    call rcr_thick_loc
    ; Front legs (kick forward in walk/charge)
    mov al, 8
    mov ah, -16
    mov bl, 14
    add bl, dl
    mov bh, -2
    cmp byte [rcr_pose], POSE_ATTACK
    jne .kn_fl
    mov bh, -10
.kn_fl:
    call rcr_thick_loc
    mov al, 12
    mov ah, -16
    mov bl, 6
    sub bl, dl
    mov bh, 0
    call rcr_thick_loc

    mov si, rcr_bp_knight
    call rcr_run_cmd

    ; Forward plasma lance (extends further in POSE_ATTACK)
    mov al, [rcr_ext_ink]
    mov [rcv_ink], al
    mov al, 4
    mov ah, -26
    mov bl, 28
    mov bh, -29
    cmp byte [rcr_pose], POSE_ATTACK
    jne .kn_lnc
    mov bl, 32
    mov bh, -30
.kn_lnc:
    call rcr_thick_loc
    jmp .body_done

; --- 4. BISHOP: ARC PRIEST ---
.do_bishop:
    ; Spinning hover gyro-ring below robe
    mov ax, [rcr_sy]
    mov cl, 4
    shr ax, cl                      ; ry = sy/16 (flat perspective ring)
    cmp ax, 2
    jae .bi_ry
    mov ax, 2
.bi_ry:
    push ax                         ; save ry
    mov al, 0
    mov ah, -4
    call rcr_pt                     ; AX = cx, DX = cy
    mov bx, dx                      ; BX = cy
    mov cx, [rcr_sx]
    shr cx, 1
    shr cx, 1                       ; CX = rx = sx/4
    pop dx                          ; DX = ry
    push ax
    mov al, [rcr_ext_ink]
    mov [rcv_ink], al
    pop ax
    call rcv_circle

    mov si, rcr_bp_bishop
    call rcr_run_cmd

    ; Twin shoulder Tesla coils + crackling arc between them on attack/even anim
    mov al, [rcr_ext_ink]
    mov [rcv_ink], al
    ; Left coil mast + rungs
    mov al, -15
    mov ah, -34
    mov bl, -19
    mov bh, -54
    call rcr_thick_loc
    mov al, -22
    mov ah, -46
    mov bl, -14
    mov bh, -46
    call rcr_line_loc
    mov al, -23
    mov ah, -51
    mov bl, -15
    mov bh, -51
    call rcr_line_loc
    ; Right coil mast + rungs
    mov al, 15
    mov ah, -34
    mov bl, 19
    mov bh, -54
    call rcr_thick_loc
    mov al, 14
    mov ah, -46
    mov bl, 22
    mov bh, -46
    call rcr_line_loc
    mov al, 15
    mov ah, -51
    mov bl, 23
    mov bh, -51
    call rcr_line_loc

    ; Overhead coil arc when attacking
    cmp byte [rcr_pose], POSE_ATTACK
    jne .body_done
    mov al, -19
    mov ah, -55
    mov bl, 0
    mov bh, -63
    call rcr_line_loc
    mov al, 0
    mov ah, -63
    mov bl, 19
    mov bh, -55
    call rcr_line_loc
    jmp .body_done

; --- 5. QUEEN: SOVEREIGN MECH ---
.do_queen:
    ; Dramatic swept Valkyrie wing-fins (flare wider in POSE_ATTACK)
    mov dl, 0
    cmp byte [rcr_pose], POSE_ATTACK
    jne .qn_w_ok
    mov dl, 5
.qn_w_ok:
    mov al, [rcr_ext_ink]
    mov [rcv_ink], al
    ; Left wing
    mov al, -10
    mov ah, -38
    mov bl, -24
    sub bl, dl
    mov bh, -54
    call rcr_thick_loc
    mov al, -24
    sub al, dl
    mov ah, -54
    mov bl, -18
    sub bl, dl
    mov bh, -26
    call rcr_line_loc
    mov al, -18
    sub al, dl
    mov ah, -26
    mov bl, -10
    mov bh, -30
    call rcr_line_loc
    ; Right wing
    mov al, 10
    mov ah, -38
    mov bl, 24
    add bl, dl
    mov bh, -54
    call rcr_thick_loc
    mov al, 24
    add al, dl
    mov ah, -54
    mov bl, 18
    add bl, dl
    mov bh, -26
    call rcr_line_loc
    mov al, 18
    add al, dl
    mov ah, -26
    mov bl, 10
    mov bh, -30
    call rcr_line_loc

    mov si, rcr_bp_queen
    call rcr_run_cmd
    jmp .body_done

; --- 6. KING: OVERLORD MECH ---
.do_king:
    ; Heavy striding greaves
    mov dl, 0
    cmp byte [rcr_pose], POSE_WALK
    jne .kg_l_ok
    mov dl, [rcr_sway]
.kg_l_ok:
    mov al, -14
    sub al, dl
    mov [rcr_p0], al
    mov byte [rcr_p1], -18
    add al, 9
    mov [rcr_p2], al
    mov byte [rcr_p3], 0
    call rcr_draw_box_raw
    mov al, 5
    add al, dl
    mov [rcr_p0], al
    mov byte [rcr_p1], -18
    add al, 9
    mov [rcr_p2], al
    mov byte [rcr_p3], 0
    call rcr_draw_box_raw

    mov si, rcr_bp_king
    call rcr_run_cmd

    ; Giant war-scepter / power hammer (swings overhead & smashes in POSE_ATTACK)
    mov al, [rcr_ext_ink]
    mov [rcv_ink], al
    cmp byte [rcr_pose], POSE_ATTACK
    je .kg_atk_hm
    ; Upright royal scepter at side
    mov al, 22
    mov ah, -4
    mov bl, 22
    mov bh, -54
    call rcr_thick_loc
    mov byte [rcr_p0], 17
    mov byte [rcr_p1], -58
    mov byte [rcr_p2], 27
    mov byte [rcr_p3], -50
    call rcr_draw_box_raw
    jmp short .body_done
.kg_atk_hm:
    ; Raised or smashed hammer depending on anim phase
    cmp byte [rcr_anim], 8
    jb .kg_raise
    ; Smashed forward!
    mov al, 14
    mov ah, -34
    mov bl, 32
    mov bh, -8
    call rcr_thick_loc
    mov byte [rcr_p0], 26
    mov byte [rcr_p1], -14
    mov byte [rcr_p2], 32
    mov byte [rcr_p3], -2
    call rcr_draw_box_raw
    jmp short .body_done
.kg_raise:
    ; Raised high overhead!
    mov al, 12
    mov ah, -38
    mov bl, 2
    mov bh, -64
    call rcr_thick_loc
    mov byte [rcr_p0], -6
    mov byte [rcr_p1], -64
    mov byte [rcr_p2], 10
    mov byte [rcr_p3], -57
    call rcr_draw_box_raw

.body_done:
    pop word [rcr_by]
    pop word [rcr_cx]
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; rc_draw_battle - Zoomed-in Vector Battle Stage for Capture Duels (SPEC 142.2)
;
; Renders the framed battle arena with perspective floor lines, both combatants
; at heroic scale, and the attacker's distinct multi-phase weapon choreography!
;
; Inputs (stored in BSS):
;   [rc_bat_x0], [rc_bat_y0], [rc_bat_w], [rc_bat_h] = stage box in canvas coords
;   [rc_bat_atk] = attacker piece byte (type + side)
;   [rc_bat_def] = defender piece byte (type + side)
;   [rc_bat_frm] = frame counter 0 .. RC_BAT_FRAMES-1
; preserves: BX, CX, DX, SI, DI, BP, ES
; =============================================================================
rc_draw_battle:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp

    ; 1. Clear stage box to crisp white paper + double vector frame
    mov ax, [rc_bat_x0]
    mov bx, [rc_bat_y0]
    mov cx, ax
    add cx, [rc_bat_w]
    dec cx
    mov dx, bx
    add dx, [rc_bat_h]
    dec dx

    ; The stage's background (step 1) is the same every frame: a cached
    ; battle frame finds it in the scene cache already ([rc_stage_ok])
    cmp byte [rc_stage_ok], 0
    jne .bg1
    mov byte [rcv_ink], INK_WHITE
    call rcv_rect_fill
    mov byte [rcv_ink], INK_BLACK
    call rcv_rect_frame
.bg1:
    ; Inner frame border (inset by 2px)
    add ax, 2
    add bx, 2
    sub cx, 2
    sub dx, 2
    cmp byte [rc_stage_ok], 0
    jne .bg2
    call rcv_rect_frame
.bg2:

    ; Top banner bar (solid black strip at top 12px for battle title feel)
    mov [rc_bt_x1], ax
    mov [rc_bt_y1], bx
    mov [rc_bt_x2], cx
    mov [rc_bt_y2], dx

    ; Floor horizon line at 78% of box height
    mov ax, [rc_bat_h]
    mov cx, 78
    mul cx
    mov cx, 100
    div cx
    add ax, [rc_bat_y0]
    mov [rc_bt_fy], ax              ; floor Y

    ; Stage center X
    mov ax, [rc_bat_x0]
    mov bx, [rc_bat_w]
    shr bx, 1
    add ax, bx
    mov [rc_bt_midx], ax
    cmp byte [rc_stage_ok], 0
    je .bg3
    jmp .bg_done
.bg3:

    ; Draw crisp perspective vector arena floor lines below horizon
    mov byte [rcv_ink], INK_BLACK
    mov ax, [rc_bt_x1]
    mov bx, [rc_bt_x2]
    mov dx, [rc_bt_fy]
    call rcv_hline
    ; Second floor line halfway down
    mov ax, [rc_bt_y2]
    sub ax, [rc_bt_fy]
    shr ax, 1
    add ax, [rc_bt_fy]
    mov dx, ax
    mov ax, [rc_bt_x1]
    mov bx, [rc_bt_x2]
    call rcv_hline

    ; Perspective radial floor lines (5 spokes fanning from center horizon)
    mov ax, [rc_bat_x0]
    mov bx, [rc_bat_w]
    shr bx, 1
    add ax, bx                      ; stage center X
    mov [rc_bt_midx], ax

    mov si, -2
.fspoke:
    ; top x = midx + si * (w/8), bot x = midx + si * (w/4)
    mov ax, [rc_bat_w]
    shr ax, 1
    shr ax, 1
    shr ax, 1
    imul si
    add ax, [rc_bt_midx]
    push ax
    mov ax, [rc_bat_w]
    shr ax, 1
    shr ax, 1
    imul si
    add ax, [rc_bt_midx]
    mov cx, ax
    pop ax
    mov bx, [rc_bt_fy]
    mov dx, [rc_bt_y2]
    call rcv_line
    inc si
    cmp si, 2
    jle .fspoke
.bg_done:
    cmp byte [rc_bt_bgonly], 0
    je .fg
    jmp .fx_done                    ; the background alone, to be cached
.fg:

    ; 2. Compute heroic robot scales & fighter coordinates
    ; Heroic height sy ~ 68% of stage height (clamped 36..112), sx aspect-scaled
    mov ax, [rc_bat_h]
    mov cx, 66
    mul cx
    mov cx, 100
    div cx
    cmp ax, 36
    jae .symin
    mov ax, 36
.symin:
    cmp ax, 112
    jbe .symax
    mov ax, 112
.symax:
    mov [rcr_sy], ax
    ; sx = sy * 256 / [rc_aspect_q8] (so robots stay wide & crisp on CGA!)
    mov dx, 256
    mul dx
    div word [rc_aspect_q8]
    ; Clamp sx so two fighters fit comfortably inside [rc_bat_w]
    mov cx, [rc_bat_w]
    shr cx, 1
    shr cx, 1                       ; max sx = stage_w / 4
    cmp ax, cx
    jbe .sxok
    mov ax, cx
.sxok:
    mov [rcr_sx], ax

    ; Attacker base X = x0 + 27% of w, Defender base X = x0 + 73% of w
    mov ax, [rc_bat_w]
    mov cx, 27
    mul cx
    mov cx, 100
    div cx
    add ax, [rc_bat_x0]
    mov [rc_bt_ax], ax

    mov ax, [rc_bat_w]
    mov cx, 73
    mul cx
    mov cx, 100
    div cx
    add ax, [rc_bat_x0]
    mov [rc_bt_dx], ax

    ; Base Y = slightly below floor horizon so robots stand solidly on the floor
    mov ax, [rc_bt_y2]
    sub ax, [rc_bt_fy]
    shr ax, 1
    add ax, [rc_bt_fy]
    mov [rc_bt_by], ax

    ; Advance attacker slightly during windup/lunge (Knight leaps all the way!)
    mov bl, [rc_bat_frm]
    mov al, [rc_bat_atk]
    and al, TYPE_MASK
    cmp al, PC_KNIGHT
    jne .std_adv
    ; Knight leaps across during frames 5..13!
    cmp bl, 5
    jb .no_adv
    cmp bl, 13
    ja .kn_landed
    ; t = frm - 5 (0..8)
    mov al, bl
    sub al, 5
    xor ah, ah
    mov cx, [rc_bt_dx]
    sub cx, [rc_bt_ax]
    shr cx, 1                       ; leap halfway toward defender
    mul cx
    shr ax, 1
    shr ax, 1
    shr ax, 1
    add [rc_bt_ax], ax
    ; parabolic jump arc up!
    mov al, bl
    sub al, 9                       ; -4..+4
    imul al                         ; 0..16
    mov cx, 16
    sub cx, ax                      ; 16 - d^2 (0..16)
    mov ax, [rcr_sy]
    mul cx
    mov cl, 5
    shr ax, cl
    sub [rc_bt_by], ax
    jmp short .no_adv
.kn_landed:
    mov ax, [rc_bt_dx]
    sub ax, [rc_bt_ax]
    shr ax, 1
    add [rc_bt_ax], ax
    jmp short .no_adv

.std_adv:
    ; Other pieces step forward smoothly during frames 0..6
    mov al, bl
    cmp al, 6
    jbe .adv_t
    mov al, 6
.adv_t:
    xor ah, ah
    mov cx, [rc_bat_w]
    mul cx
    mov cx, 60
    div cx
    add [rc_bt_ax], ax
.no_adv:

    ; 3. Draw DEFENDER (still standing in frames 0..16; explodes into shards 17..23!)
    mov al, [rc_bat_frm]
    cmp al, 16
    ja .def_shattered
    mov ax, [rc_bt_dx]
    mov [rcr_cx], ax
    ; Use normal floor base Y for defender (Knight jump modified rc_bt_by)
    mov ax, [rc_bt_y2]
    sub ax, [rc_bt_fy]
    shr ax, 1
    add ax, [rc_bt_fy]
    mov [rcr_by], ax
    mov word [rcr_dir], -1          ; face left toward attacker
    mov al, [rc_bat_frm]
    mov [rcr_anim], al
    mov byte [rcr_pose], POSE_IDLE
    cmp al, 8
    jb .def_pose_ok
    mov byte [rcr_pose], POSE_HIT   ; shake & flash on impact!
.def_pose_ok:
    mov al, [rc_bat_def]
    call rc_draw_robot
    jmp short .draw_atk

.def_shattered:
    ; Exploding vector debris shards expanding from defender!
    mov ax, [rc_bt_y2]
    sub ax, [rc_bt_fy]
    shr ax, 1
    add ax, [rc_bt_fy]
    mov bx, [rcr_sy]
    shr bx, 1
    sub ax, bx                      ; defender torso center Y
    mov bx, ax
    mov ax, [rc_bt_dx]
    mov cl, [rc_bat_frm]
    sub cl, 15                      ; 2..8
    xor ch, ch
    mov si, cx                      ; phase
    push bx
    mov ax, [rcr_sx]
    mul cx
    shr ax, 1
    shr ax, 1
    shr ax, 1
    mov cx, ax                      ; rx
    mov ax, [rcr_sy]
    mul si
    shr ax, 1
    shr ax, 1
    shr ax, 1
    mov dx, ax                      ; ry
    pop bx
    mov ax, [rc_bt_dx]
    mov byte [rcv_ink], INK_BLACK
    call rcv_burst
    shr cx, 1
    shr dx, 1
    call rcv_circle

    ; 4. Draw ATTACKER
.draw_atk:
    mov ax, [rc_bt_ax]
    mov [rcr_cx], ax
    mov ax, [rc_bt_by]
    mov [rcr_by], ax
    mov word [rcr_dir], 1           ; face right toward defender
    mov al, [rc_bat_frm]
    mov [rcr_anim], al
    mov byte [rcr_pose], POSE_WALK
    cmp al, 5
    jb .atk_pose_ok
    mov byte [rcr_pose], POSE_ATTACK
.atk_pose_ok:
    mov al, [rc_bat_atk]
    call rc_draw_robot

    ; 5. Draw DISTINCT SIGNATURE WEAPON ATTACK FX (frames 5..18)!
    mov bl, [rc_bat_frm]
    cmp bl, 5
    jb .fx_done
    cmp bl, 19
    ja .fx_done

    ; Common target center: (rc_bt_dx, def_mid_y)
    mov ax, [rc_bt_y2]
    sub ax, [rc_bt_fy]
    shr ax, 1
    add ax, [rc_bt_fy]
    mov [rc_bt_def_by], ax
    mov dx, [rcr_sy]
    shr dx, 1
    sub ax, dx
    mov [rc_bt_ty], ax              ; target torso Y

    mov byte [rcv_ink], INK_BLACK
    mov al, [rc_bat_atk]
    and al, TYPE_MASK
    cmp al, PC_PAWN
    je .fx_pawn
    cmp al, PC_ROOK
    je .fx_rook
    cmp al, PC_KNIGHT
    je .fx_knight
    cmp al, PC_BISHOP
    je .fx_bishop
    cmp al, PC_QUEEN
    je .fx_queen
    jmp .fx_king

; --- FX 1: PAWN — LASER CUTTER ZAP ---
.fx_pawn:
    mov ax, [rc_bt_ax]
    mov cx, [rcr_sx]
    shr cx, 1
    add ax, cx                      ; cutter emitter X
    mov bx, [rc_bt_ty]
    mov cx, [rc_bt_dx]
    mov dx, [rc_bt_ty]
    mov si, [rc_bat_frm]
    and si, 15
    mov di, 10
    call rcv_bolt
    ; Second slightly offset electric zap arc
    sub bx, 4
    add dx, 5
    add si, 3
    call rcv_bolt
    ; Impact spark starburst on frames 9..17
    cmp byte [rc_bat_frm], 9
    jb .fx_done
    mov ax, [rc_bt_dx]
    mov bx, [rc_bt_ty]
    mov cx, [rcr_sx]
    shr cx, 1
    mov dx, [rcr_sy]
    shr dx, 1
    call rcv_burst
    jmp .fx_done

; --- FX 2: ROOK — SIEGE CANNON SALVO ---
.fx_rook:
    ; Twin rocket shells streaking across on frames 5..11, dual blast on 11..18!
    mov al, [rc_bat_frm]
    cmp al, 11
    ja .fx_rk_blast
    ; Progress t = (frm - 5) / 6
    sub al, 5
    xor ah, ah
    mov cx, [rc_bt_dx]
    sub cx, [rc_bt_ax]
    mul cx
    mov cx, 6
    div cx
    add ax, [rc_bt_ax]
    add ax, 10                      ; shell tip X
    mov cx, ax
    sub ax, 16                      ; shell tail X
    mov bx, [rc_bt_ty]
    sub bx, 6
    mov dx, bx
    call rcv_thick_line
    add bx, 10
    mov dx, bx
    call rcv_thick_line
    ; Muzzle blast ring at rook cannon
    mov ax, [rc_bt_ax]
    mov cx, [rcr_sx]
    shr cx, 1
    add ax, cx
    mov bx, [rc_bt_ty]
    mov cx, 8
    mov dx, 6
    call rcv_circle
    jmp .fx_done
.fx_rk_blast:
    ; Dual concentric cannon explosion on defender!
    mov ax, [rc_bt_dx]
    mov bx, [rc_bt_ty]
    mov cx, [rcr_sx]
    mov dx, [rcr_sy]
    shr dx, 1
    mov si, [rc_bat_frm]
    and si, 7
    call rcv_burst
    shr cx, 1
    call rcv_circle
    jmp .fx_done

; --- FX 3: KNIGHT — ROCKET LANCE CHARGE ---
.fx_knight:
    ; Jet exhaust streaks trailing behind jumping Strider
    mov ax, [rc_bt_ax]
    mov cx, [rcr_sx]
    shr cx, 1
    sub ax, cx
    mov cx, ax
    sub ax, 22
    mov bx, [rc_bt_by]
    mov dx, [rcr_sy]
    shr dx, 1
    shr dx, 1
    sub bx, dx
    mov dx, bx
    add bx, 8
    call rcv_thick_line
    sub bx, 12
    sub dx, 4
    call rcv_line
    ; Extended gleaming plasma lance spear!
    mov ax, [rc_bt_ax]
    mov bx, [rc_bt_by]
    mov dx, [rcr_sy]
    shr dx, 1
    sub bx, dx
    mov cx, [rc_bt_dx]
    add cx, 6
    mov dx, [rc_bt_ty]
    call rcv_thick_line
    cmp byte [rc_bat_frm], 9
    jb .fx_done
    mov ax, [rc_bt_dx]
    mov bx, [rc_bt_ty]
    mov cx, [rcr_sx]
    shr cx, 1
    mov dx, [rcr_sy]
    shr dx, 1
    mov si, [rc_bat_frm]
    and si, 7
    call rcv_burst
    jmp .fx_done

; --- FX 4: BISHOP — TESLA LIGHTNING STRIKE ---
.fx_bishop:
    ; Three forked jagged lightning bolts from Bishop coils & sky -> Defender!
    mov ax, [rc_bt_ax]
    mov bx, [rc_bt_y1]
    add bx, 6
    mov cx, [rc_bt_dx]
    mov dx, [rc_bt_ty]
    mov si, [rc_bat_frm]
    and si, 15
    mov di, 14
    call rcv_bolt
    ; Sky bolt straight down onto defender crown
    mov ax, [rc_bt_dx]
    sub ax, 10
    mov bx, [rc_bt_y1]
    add bx, 3
    mov cx, [rc_bt_dx]
    mov dx, [rc_bt_def_by]
    add si, 5
    mov di, 12
    call rcv_bolt
    ; Third high-voltage arc from Arc Priest shoulder
    mov ax, [rc_bt_ax]
    add ax, 8
    mov bx, [rc_bt_ty]
    sub bx, 8
    mov cx, [rc_bt_dx]
    mov dx, [rc_bt_ty]
    add si, 2
    mov di, 10
    call rcv_bolt
    jmp .fx_done

; --- FX 5: QUEEN — ORBITAL BEAM & BLADE ---
.fx_queen:
    ; Targeting reticle ring locked over defender!
    mov ax, [rc_bt_dx]
    mov bx, [rc_bt_ty]
    mov cx, [rcr_sx]
    shr cx, 1
    mov dx, [rcr_sy]
    shr dx, 1
    call rcv_circle
    ; Reticle crosshairs
    push ax
    sub ax, cx
    push bx
    mov bx, [rc_bt_dx]
    add bx, cx
    mov dx, [rc_bt_ty]
    call rcv_hline
    pop bx
    pop ax
    cmp byte [rc_bat_frm], 8
    jb .fx_done
    ; Blazing thick vertical orbital laser pillar from top of arena!
    mov ax, [rc_bt_dx]
    sub ax, 4
    mov bx, [rc_bt_y1]
    add bx, 2
    mov cx, [rc_bt_dx]
    add cx, 4
    mov dx, [rc_bt_def_by]
    mov byte [rcv_ink], INK_BLACK
    call rcv_rect_fill
    ; Inner white core beam!
    add ax, 3
    sub cx, 3
    mov byte [rcv_ink], INK_WHITE
    call rcv_rect_fill
    ; Twin diagonal energy-blade slashes!
    mov byte [rcv_ink], INK_BLACK
    mov ax, [rc_bt_dx]
    sub ax, 20
    mov bx, [rc_bt_ty]
    sub bx, 14
    mov cx, [rc_bt_dx]
    add cx, 20
    mov dx, [rc_bt_ty]
    add dx, 14
    call rcv_thick_line
    jmp .fx_done

; --- FX 6: KING — SEISMIC HAMMER SMASH ---
.fx_king:
    cmp byte [rc_bat_frm], 8
    jae .fx_kg_smash
    ; Power charge rays around raised hammer
    mov ax, [rc_bt_ax]
    mov bx, [rc_bt_by]
    sub bx, [rcr_sy]
    mov cx, 16
    mov dx, 12
    mov si, [rc_bat_frm]
    and si, 7
    call rcv_burst
    jmp short .fx_done
.fx_kg_smash:
    ; Sweeping hammer impact arc + concentric seismic ground shockwaves!
    mov ax, [rc_bt_ax]
    add ax, 14
    mov bx, [rc_bt_ty]
    sub bx, 16
    mov cx, [rc_bt_dx]
    mov dx, [rc_bt_def_by]
    call rcv_thick_line

    ; Expanding ground shockwave ellipses centered at defender's feet
    mov al, [rc_bat_frm]
    sub al, 7                       ; 1..12
    xor ah, ah
    mov cx, ax
    shl cx, 1
    shl cx, 1
    add cx, 12                      ; expanding rx
    mov dx, cx
    shr dx, 1
    shr dx, 1                       ; flat ground shockwave ry
    cmp dx, 3
    jae .kg_ry
    mov dx, 3
.kg_ry:
    mov ax, [rc_bt_dx]
    mov bx, [rc_bt_def_by]
    call rcv_circle
    ; Second inner shockwave + impact starburst
    shr cx, 1
    shr dx, 1
    call rcv_circle
    mov ax, [rc_bt_dx]
    mov bx, [rc_bt_ty]
    mov cx, [rcr_sx]
    shr cx, 1
    mov dx, [rcr_sy]
    shr dx, 1
    mov si, [rc_bat_frm]
    and si, 7
    call rcv_burst

.fx_done:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; Robot Vector Blueprints (local coords: lx in [-32..+32], ly in [-64..0])
; =============================================================================

; Signed bob/stride wave (-4..+4)
rcr_wave8:
    db 0, 2, 4, 2, 0, -2, -4, -2

; 1. PAWN — SENTRY BOT
rcr_bp_pawn:
    db VC_TRAP, -36, -12, 12, -16, -10, 10      ; armored torso
    db VC_ACC,  -7, -30, 7, -21                 ; chest radiator panel
    db VC_CIRC,  0, -44, 10                     ; domed sensor head
    db VC_VISOR, -7, -46, 7, -42                ; visor bar
    db VC_THICK, 0, -54, 0, -61                 ; whip antenna mast
    db VC_CIRC, -14, -26, 6                     ; left buckler shield
    db VC_LINE, -14, -30, -14, -22              ; shield ridge
    db VC_END

; 2. ROOK — FORTRESS MECH
rcr_bp_rook:
    db VC_BOX,  -22, -12, 22, 0                 ; wide caterpillar tank treads
    db VC_LINE, -22, -6, 22, -6                 ; tread centerline
    db VC_TRAP, -42, -16, 16, -12, -19, 19      ; heavy sloped fortress hull
    db VC_ACC,  -10, -28, 10, -16               ; heavy front armor grill
    db VC_BOX,  -18, -48, 18, -40               ; turret brow
    db VC_VISOR,-12, -46, 12, -42               ; narrow armored visor slit
    db VC_BOX,  -18, -58, -9, -48               ; left castle battlement merlon
    db VC_BOX,   -5, -58,  5, -48               ; center merlon
    db VC_BOX,    9, -58, 18, -48               ; right merlon
    db VC_END

; 3. KNIGHT — STRIDER MECH (Mechanical Cyber-Steed)
rcr_bp_knight:
    db VC_BOX,  -22, -32, -14, -18              ; flank rocket thruster pod
    db VC_TRAP, -32, -16, 14, -15, -18, 16      ; muscular armored equine body
    db VC_ACC,  -10, -27, 6, -19                ; chassis plating
    db VC_TRAP, -47, -10,  8, -30, -14, 12      ; arched mechanical neck
    db VC_TRAP, -58, -6,  14, -44, -8,  22      ; sculpted angular horse head
    db VC_VISOR,  4, -52, 13, -48               ; glowing optical eye visor
    db VC_THICK, -6, -58, -12, -64              ; swept angular cyber-ear
    db VC_LINE,  -10, -48, -16, -52             ; metallic mane fin 1
    db VC_LINE,  -11, -40, -18, -44             ; metallic mane fin 2
    db VC_END

; 4. BISHOP — ARC PRIEST
rcr_bp_bishop:
    db VC_TRAP, -42, -9, 9, -10, -16, 16        ; tall tapered levitating robe
    db VC_LINE,   0, -40, 0, -12                ; center armor seam
    db VC_ACC,   -6, -30, 6, -16                ; chest high-voltage core
    db VC_TRAP, -61, -2, 2, -42, -11, 11        ; iconic pointed mitered helm
    db VC_VISOR, -7, -49, 7, -45                ; visor slit
    db VC_THICK,  2, -57, 9, -49                ; iconic bishop diagonal cleft
    db VC_CIRC,   0, -61, 3                     ; top focus finial
    db VC_END

; 5. QUEEN — SOVEREIGN MECH
rcr_bp_queen:
    db VC_TRAP, -24, -11, 11,  0, -18, 18       ; sweeping armored skirt/greaves
    db VC_TRAP, -43, -14, 14, -24, -8,  8       ; sleek valkyrie torso
    db VC_ACC,   -6, -38,  6, -27               ; royal chest emblem
    db VC_LINE, -16, -20, 16, -20               ; orbital waist ring
    db VC_BOX,   -9, -53,  9, -43               ; crowned command head
    db VC_VISOR, -6, -50,  6, -46               ; radiant visor bar
    ; 5-point starburst royal crown
    db VC_THICK,-10, -53, -15, -62
    db VC_THICK, -5, -53,  -7, -63
    db VC_THICK,  0, -53,   0, -64
    db VC_THICK,  5, -53,   7, -63
    db VC_THICK, 10, -53,  15, -62
    db VC_END

; 6. KING — OVERLORD MECH
rcr_bp_king:
    db VC_TRAP, -44, -19, 19, -16, -13, 13      ; massive sovereign titan torso
    db VC_BOX,  -25, -45, -15, -32              ; giant left shoulder pauldron
    db VC_BOX,   15, -45,  25, -32              ; giant right shoulder pauldron
    db VC_CIRC,   0, -30,  7                    ; chest reactor core
    db VC_VISOR, -4, -32,  4, -28               ; glowing reactor heart
    db VC_BOX,  -11, -53, 11, -43               ; sovereign command helm
    db VC_VISOR, -8, -50,  8, -46               ; heavy command visor
    db VC_BOX,  -13, -57, 13, -53               ; wide royal crown base
    ; Tall iconic cruciform cross-crest
    db VC_BOX,   -2, -64,  2, -57
    db VC_BOX,   -9, -62,  9, -59
    db VC_END

; Attack name banners for the Vector Battle Stage HUD
rc_atk_names:
    dw rc_an_0, rc_an_1, rc_an_2, rc_an_3, rc_an_4, rc_an_5, rc_an_6
rc_an_0: db 'ATTACK!', 0
rc_an_1: db 'SENTRY: LASER CUTTER ZAP!', 0
rc_an_2: db 'STRIDER: ROCKET LANCE CHARGE!', 0
rc_an_3: db 'ARC PRIEST: TESLA LIGHTNING!', 0
rc_an_4: db 'FORTRESS: SIEGE CANNON SALVO!', 0
rc_an_5: db 'SOVEREIGN: ORBITAL BEAM!', 0
rc_an_6: db 'OVERLORD: SEISMIC SMASH!', 0
