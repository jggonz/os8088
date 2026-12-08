; =============================================================================
; os8088 - apps/roboches/rcai.inc
;
; RobotChess AI engine (SPEC.md 142.3): 16-bit integer iterative negamax with
; alpha-beta pruning, MVV-LVA move ordering, piece-square tables, and
; tick-cooperative root slicing so a 4.77 MHz XT stays responsive.
;
; Iterative search keeps worker stack depth flat and recursion-free for
; tools/stkdepth.py / t_stkclass.py (SPEC.md 8.7).
;
; Difficulty levels ([rc_diff]):
;   0 = Scout     (depth 1 + mild tie jitter — instant)
;   1 = Tactician (depth 2 alpha-beta — ~40 ms on 4.77 MHz XT)
;   2 = Overlord  (depth 3 alpha-beta — strong tactical play, root-sliced)
; =============================================================================

AI_INF      equ 20000
AI_MATE     equ 15000
AI_MAX_PLY  equ 4

; Per-ply search frame in BSS (16 bytes each, 4 plies = 64 bytes)
AIF_ALPHA   equ 0                   ; dw alpha
AIF_BETA    equ 2                   ; dw beta
AIF_BEST    equ 4                   ; dw best score so far
AIF_PTR     equ 6                   ; dw current move ptr
AIF_REM     equ 8                   ; dw remaining moves at this ply
AIF_DEPTH   equ 10                  ; db remaining depth
AIF_PAD     equ 11                  ; db unused
AIF_SZ      equ 16

; -----------------------------------------------------------------------------
; rc_ai_start - begin an AI search for the current [rc_turn]
; out: [rc_ai_active] = 1 if searching, 0 if no legal moves
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_ai_start:
    push ax
    push cx
    push di

    mov di, rc_ai_moves             ; ply 0 buffer
    call rc_gen_legal               ; CX = root move count
    mov [rc_ai_rcnt], cx
    test cx, cx
    jz .none

    mov di, rc_ai_moves
    call rc_ai_sort

    mov word [rc_ai_ridx], 0
    mov word [rc_ai_best_sc], -AI_INF
    mov word [rc_ai_alpha], -AI_INF
    mov ax, [rc_ai_moves]
    mov [rc_ai_best], ax
    mov ax, [rc_ai_moves + 2]
    mov [rc_ai_best + 2], ax

    mov al, [rc_diff]
    inc al
    cmp al, 3
    jbe .dok
    mov al, 3
.dok:
    mov [rc_ai_depth], al
    mov byte [rc_ai_active], 1
    jmp short .out
.none:
    mov byte [rc_ai_active], 0
.out:
    pop di
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_ai_step - evaluate a slice of root moves (called from worker tick loop)
; out: CF = 1 when search is FINISHED (best move in rc_ai_best), CF = 0 more
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_ai_step:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp

    cmp byte [rc_ai_active], 0
    je .not_done

    mov cx, 8
    cmp byte [rc_diff], 2
    jb .slice_ok
    mov cx, 1
.slice_ok:
.root_lp:
    mov bx, [rc_ai_ridx]
    cmp bx, [rc_ai_rcnt]
    jae .finished

    mov si, bx
    shl si, 1
    shl si, 1
    add si, rc_ai_moves
    mov di, rc_ai_undo
    call rc_make_move

    ; Evaluate subtree rooted after this root move:
    ; depth_rem = rc_ai_depth - 1, initial alpha = -AI_INF, beta = -rc_ai_alpha
    mov al, [rc_ai_depth]
    dec al
    mov dx, -AI_INF
    mov bp, [rc_ai_alpha]
    neg bp
    call rc_ai_search               ; AX = child score
    neg ax

    call rc_unmake_move

    ; Mild tie-breaker jitter on Scout/Tactician for game variety
    cmp byte [rc_diff], 2
    jae .no_jit
    push ax
    call OSAPI_RAND
    and ax, 3
    mov bx, ax
    pop ax
    add ax, bx
.no_jit:

    cmp ax, [rc_ai_best_sc]
    jle .not_best
    mov [rc_ai_best_sc], ax
    mov [rc_ai_alpha], ax
    mov bx, [si]
    mov [rc_ai_best], bx
    mov bx, [si + 2]
    mov [rc_ai_best + 2], bx
.not_best:
    inc word [rc_ai_ridx]
    dec cx
    jnz .root_lp

    mov bx, [rc_ai_ridx]
    cmp bx, [rc_ai_rcnt]
    jae .finished

.not_done:
    clc
    jmp short .out

.finished:
    mov byte [rc_ai_active], 0
    stc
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
; rc_ai_search - iterative alpha-beta negamax for ply 1..3 (zero recursion)
; in:  AL = remaining depth (0..2), DX = alpha, BP = beta
; out: AX = score from current [rc_turn]'s perspective
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_ai_search:
    test al, al
    jnz .start
    call rc_ai_eval
    ret

.start:
    push bx
    push cx
    push dx
    push si
    push di
    push bp

    ; Initialize ply 1 frame
    mov byte [rc_ai_ply], 1
    mov bx, rc_ai_frm + AIF_SZ      ; frame[1]
    mov [bx + AIF_ALPHA], dx
    mov [bx + AIF_BETA], bp
    mov [bx + AIF_DEPTH], al

.enter_node:
    ; BX = &rc_ai_frm[ply], AL = remaining depth
    cmp byte [bx + AIF_DEPTH], 0
    jne .expand
    call rc_ai_eval                 ; AX = static eval
    jmp .return_up

.expand:
    ; Generate legal moves into ply's buffer: rc_ai_moves + ply * 512
    mov al, [rc_ai_ply]
    xor ah, ah
    shl ax, 1
    xchg al, ah                     ; * 512
    mov di, ax
    add di, rc_ai_moves
    call rc_gen_legal               ; CX = move count
    test cx, cx
    jnz .has_mv

    ; Terminal node: checkmate or stalemate
    mov dl, [rc_turn]
    call rc_in_check
    jc .mated
    xor ax, ax
    jmp short .return_up
.mated:
    mov al, [rc_ai_ply]
    xor ah, ah
    add ax, -AI_MATE
    jmp short .return_up

.has_mv:
    cmp byte [bx + AIF_DEPTH], 2
    jb .no_sort
    call rc_ai_sort
.no_sort:
    mov [bx + AIF_PTR], di
    mov [bx + AIF_REM], cx
    mov word [bx + AIF_BEST], -AI_INF

.next_child:
    cmp word [bx + AIF_REM], 0
    je .node_done

    ; Make current move using ply's undo slot
    mov si, [bx + AIF_PTR]
    mov al, [rc_ai_ply]
    xor ah, ah
    shl ax, 1
    shl ax, 1
    shl ax, 1                       ; * UN_SZ (8)
    mov di, ax
    add di, rc_ai_undo
    call rc_make_move

    ; Prepare child frame at ply+1
    mov dx, [bx + AIF_BETA]
    neg dx                          ; child alpha = -beta
    mov bp, [bx + AIF_ALPHA]
    neg bp                          ; child beta = -alpha
    mov al, [bx + AIF_DEPTH]
    dec al

    inc byte [rc_ai_ply]
    add bx, AIF_SZ
    mov [bx + AIF_ALPHA], dx
    mov [bx + AIF_BETA], bp
    mov [bx + AIF_DEPTH], al
    jmp .enter_node

.node_done:
    mov ax, [bx + AIF_BEST]

.return_up:
    ; AX = score of completed node at [rc_ai_ply]
    cmp byte [rc_ai_ply], 1
    je .all_done

    ; Pop back to parent ply
    dec byte [rc_ai_ply]
    sub bx, AIF_SZ
    neg ax                          ; negamax sign flip

    ; Unmake parent's current move
    push ax
    mov al, [rc_ai_ply]
    xor ah, ah
    shl ax, 1
    shl ax, 1
    shl ax, 1
    mov di, ax
    add di, rc_ai_undo
    call rc_unmake_move
    pop ax

    ; Update parent best and alpha
    cmp ax, [bx + AIF_BEST]
    jle .no_b
    mov [bx + AIF_BEST], ax
.no_b:
    cmp ax, [bx + AIF_ALPHA]
    jle .no_a
    mov [bx + AIF_ALPHA], ax
.no_a:
    ; Beta cutoff?
    mov dx, [bx + AIF_ALPHA]
    cmp dx, [bx + AIF_BETA]
    jge .node_done

    ; Advance parent move pointer
    add word [bx + AIF_PTR], MV_SZ
    dec word [bx + AIF_REM]
    jmp .next_child

.all_done:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; rc_ai_sort - partial selection sort moving high-MV_ORD moves to front
; in:  DI = move list, CX = count (kept)
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_ai_sort:
    cmp cx, 2
    jb .ret
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp

    mov dx, cx
    cmp dx, 12
    jbe .lim_ok
    mov dx, 12
.lim_ok:
    xor bx, bx
.out_lp:
    cmp bx, dx
    jae .done
    mov si, bx
    shl si, 1
    shl si, 1
    add si, di
    mov al, [si + MV_ORD]
    push si
    mov bp, si
    push bx
    inc bx
.in_lp:
    cmp bx, cx
    jae .in_done
    add si, MV_SZ
    cmp [si + MV_ORD], al
    jbe .in_nx
    mov al, [si + MV_ORD]
    mov bp, si
.in_nx:
    inc bx
    jmp short .in_lp
.in_done:
    pop bx
    pop si
    cmp si, bp
    je .no_swp
    mov ax, [si]
    xchg ax, [ds:bp]
    mov [si], ax
    mov ax, [si + 2]
    xchg ax, [ds:bp + 2]
    mov [si + 2], ax
.no_swp:
    inc bx
    jmp short .out_lp
.done:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    ret

; -----------------------------------------------------------------------------
; rc_ai_eval - static evaluation from [rc_turn]'s perspective (centipawns)
; out: AX = signed score
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_ai_eval:
    push bx
    push cx
    push dx
    push si

    xor dx, dx
    xor bx, bx
.lp:
    mov al, [rc_sq + bx]
    test al, al
    jz .nx
    mov ah, al
    and al, TYPE_MASK
    xor ch, ch
    mov cl, al
    shl cx, 1
    mov si, cx
    mov cx, [rc_mat_val + si]

    mov si, bx
    test ah, SIDE_MASK
    jz .pst_ok
    xor si, 56
.pst_ok:
    cmp al, PC_PAWN
    je .pst_pawn
    cmp al, PC_KING
    je .pst_king
    mov al, [rc_pst_mid + si]
    jmp short .pst_add
.pst_pawn:
    mov al, [rc_pst_pawn + si]
    jmp short .pst_add
.pst_king:
    mov al, [rc_pst_king + si]
.pst_add:
    cbw
    add cx, ax

    test ah, SIDE_MASK
    jnz .sub_b
    add dx, cx
    jmp short .nx
.sub_b:
    sub dx, cx
.nx:
    inc bx
    cmp bx, 64
    jb .lp

    mov ax, dx
    cmp byte [rc_turn], SIDE_WHITE
    je .out
    neg ax
.out:
    pop si
    pop dx
    pop cx
    pop bx
    ret

; --- Evaluation tables ---
rc_mat_val:
    dw 0, 100, 320, 330, 500, 900, 0

rc_pst_pawn:
    db  0,  0,  0,  0,  0,  0,  0,  0
    db 45, 45, 45, 50, 50, 45, 45, 45
    db 15, 15, 22, 30, 30, 22, 15, 15
    db  6,  8, 14, 24, 24, 14,  8,  6
    db  2,  4, 10, 22, 22, 10,  4,  2
    db  4, -2, -4,  4,  4, -4, -2,  4
    db  4,  8,  8,-16,-16,  8,  8,  4
    db  0,  0,  0,  0,  0,  0,  0,  0

rc_pst_mid:
    db -14, -8, -4, -2, -2, -4, -8,-14
    db  -8,  2,  6,  8,  8,  6,  2, -8
    db  -4,  6, 14, 18, 18, 14,  6, -4
    db  -2,  8, 18, 24, 24, 18,  8, -2
    db  -2,  8, 18, 24, 24, 18,  8, -2
    db  -4,  6, 14, 18, 18, 14,  6, -4
    db  -8,  2,  6,  8,  8,  6,  2, -8
    db -14, -8, -4, -2, -2, -4, -8,-14

rc_pst_king:
    db -24,-24,-24,-24,-24,-24,-24,-24
    db -24,-24,-24,-24,-24,-24,-24,-24
    db -20,-20,-20,-20,-20,-20,-20,-20
    db -16,-16,-16,-16,-16,-16,-16,-16
    db -12,-12,-12,-12,-12,-12,-12,-12
    db  -6, -6, -8,-10,-10, -8, -6, -6
    db   6,  6,  0, -4, -4,  0,  6,  6
    db  14, 22, 10,  0,  0,  6, 22, 14
