; =============================================================================
; os8088 - apps/roboches/rcboard.inc
;
; RobotChess chess engine (SPEC.md 142.3): full FIDE legal move generation,
; attack detection, castling, en passant, promotion, check/mate/stalemate/draw
; detection, make/unmake and game undo stack.
;
; Board layout: 64 bytes rc_sq[0..63], sq = row*8 + col.
;   row 0 = Rank 8 (Black home, top of screen)
;   row 7 = Rank 1 (White home, bottom of screen)
;   col 0 = File A .. col 7 = File H
;
; Piece byte encoding:
;   0       = empty
;   bits 0-2 = type: 1=Pawn, 2=Knight, 3=Bishop, 4=Rook, 5=Queen, 6=King
;   bit 3    = side: 0=White (SIDE_WHITE), 8=Black (SIDE_BLACK)
;
; Move record (4 bytes, MV_SZ):
;   +0 MV_FROM   0..63
;   +1 MV_TO     0..63
;   +2 MV_FLAGS  bit0=capture, bit1=en passant, bit2=castle, bit3=double pawn,
;                bits 4-6=promotion piece type (0 or 2..5)
;   +3 MV_ORD    move ordering score (0..255, higher searched first)
; =============================================================================

PC_EMPTY    equ 0
PC_PAWN     equ 1
PC_KNIGHT   equ 2
PC_BISHOP   equ 3
PC_ROOK     equ 4
PC_QUEEN    equ 5
PC_KING     equ 6

SIDE_WHITE  equ 0
SIDE_BLACK  equ 8
SIDE_MASK   equ 8
TYPE_MASK   equ 7

CASTLE_WK   equ 1
CASTLE_WQ   equ 2
CASTLE_BK   equ 4
CASTLE_BQ   equ 8
EP_NONE     equ 0FFh

MV_FROM     equ 0
MV_TO       equ 1
MV_FLAGS    equ 2
MV_ORD      equ 3
MV_SZ       equ 4

MVF_CAP     equ 01h
MVF_EP      equ 02h
MVF_CASTLE  equ 04h
MVF_DBL     equ 08h
MVF_PROMO_M equ 70h
MVF_PROMO_N equ 20h
MVF_PROMO_B equ 30h
MVF_PROMO_R equ 40h
MVF_PROMO_Q equ 50h

UN_FROM     equ 0
UN_TO       equ 1
UN_FLAGS    equ 2
UN_CAP      equ 3
UN_CASTLE   equ 4
UN_EP       equ 5
UN_HALF     equ 6
UN_MOVED    equ 7
UN_SZ       equ 8

ST_PLAY     equ 0
ST_CHECK    equ 1
ST_MATE     equ 2
ST_STALE    equ 3
ST_DRAW50   equ 4
ST_DRAWINS  equ 5

RC_MAX_MOVES equ 128                ; legal moves buffer capacity per ply
RC_MAX_HIST  equ 128                ; undo stack depth (plies)

; -----------------------------------------------------------------------------
; rc_board_init - reset the board to the standard chess starting position
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_board_init:
    push ax
    push cx
    push si
    push di
    ; clear all 64 squares
    mov di, rc_sq
    mov cx, 64
.clr:
    mov byte [di], PC_EMPTY
    inc di
    loop .clr

    ; place back ranks and pawns
    mov si, rc_init_rank
    xor bx, bx
.rk:
    mov al, [si + bx]
    mov [rc_sq + 56 + bx], al       ; Rank 1 (White)
    or al, SIDE_BLACK
    mov [rc_sq + bx], al            ; Rank 8 (Black)
    mov byte [rc_sq + 48 + bx], PC_PAWN
    mov byte [rc_sq + 8 + bx], PC_PAWN | SIDE_BLACK
    inc bx
    cmp bx, 8
    jb .rk

    mov byte [rc_turn], SIDE_WHITE
    mov byte [rc_castle], CASTLE_WK | CASTLE_WQ | CASTLE_BK | CASTLE_BQ
    mov byte [rc_ep], EP_NONE
    mov byte [rc_halfmove], 0
    mov word [rc_fullmove], 1
    mov byte [rc_wking], 60         ; e1
    mov byte [rc_bking], 4          ; e8
    mov byte [rc_status], ST_PLAY
    mov word [rc_hist_n], 0
    mov byte [rc_last_from], 0FFh
    mov byte [rc_last_to], 0FFh
    mov byte [rc_log_n], 0

    ; clear captured counts
    xor bx, bx
.cc:
    mov byte [rc_wcap + bx], 0
    mov byte [rc_bcap + bx], 0
    inc bx
    cmp bx, 8
    jb .cc

    pop di
    pop si
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_sq_attacked - is square AL attacked by side DL (0=White, 8=Black)?
; in:  AL = target square (0..63), DL = attacker side (0 or 8)
; out: CF = 1 if attacked, CF = 0 if safe
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_sq_attacked:
    push ax
    push bx
    push cx
    push dx
    push si
    push di

    ; decompose target square: DH = row (0..7), CL = col (0..7), DL = attacker side
    mov ah, al
    and al, 7
    mov cl, al                      ; CL = col
    mov al, ah
    shr al, 1
    shr al, 1
    shr al, 1
    mov dh, al                      ; DH = row

    ; --- 1. Pawn attacks ---
    ; White pawns sit on row+1 and attack row; Black pawns sit on row-1.
    mov ch, dh
    cmp dl, SIDE_WHITE
    je .wpawn
    dec ch                          ; Black pawn sits above (row - 1)
    jmp short .pawn_chk
.wpawn:
    inc ch                          ; White pawn sits below (row + 1)
.pawn_chk:
    test ch, 0F8h
    jnz .knights
    ; left diagonal (col - 1)
    mov al, cl
    dec al
    test al, 0F8h
    jnz .pawn_r
    call rc_rc_to_bx                ; CH=row, AL=col -> BX=sq
    mov ah, [rc_sq + bx]
    mov al, dl
    or al, PC_PAWN
    cmp ah, al
    je .yes
.pawn_r:
    mov al, cl
    inc al
    test al, 0F8h
    jnz .knights
    call rc_rc_to_bx
    mov ah, [rc_sq + bx]
    mov al, dl
    or al, PC_PAWN
    cmp ah, al
    je .yes

    ; --- 2. Knight attacks ---
.knights:
    mov si, rc_knight_d
    mov di, 8
.kloop:
    mov ch, dh
    add ch, [si]
    mov al, cl
    add al, [si + 1]
    mov ah, ch
    or ah, al
    test ah, 0F8h
    jnz .knext
    call rc_rc_to_bx
    mov ah, [rc_sq + bx]
    mov al, dl
    or al, PC_KNIGHT
    cmp ah, al
    je .yes
.knext:
    add si, 2
    dec di
    jnz .kloop

    ; --- 3. King attacks ---
    mov si, rc_king_d
    mov di, 8
.kgloop:
    mov ch, dh
    add ch, [si]
    mov al, cl
    add al, [si + 1]
    mov ah, ch
    or ah, al
    test ah, 0F8h
    jnz .kgnext
    call rc_rc_to_bx
    mov ah, [rc_sq + bx]
    mov al, dl
    or al, PC_KING
    cmp ah, al
    je .yes
.kgnext:
    add si, 2
    dec di
    jnz .kgloop

    ; --- 4. Orthogonal sliders (Rook / Queen): first 4 entries of rc_king_d ---
    mov si, rc_king_d
    mov di, 4
.oloop:
    mov ch, dh
    mov al, cl
.oray:
    add ch, [si]
    add al, [si + 1]
    mov ah, ch
    or ah, al
    test ah, 0F8h
    jnz .onext
    call rc_rc_to_bx
    mov ah, [rc_sq + bx]
    test ah, ah
    jz .oray
    mov bh, ah
    and bh, SIDE_MASK
    cmp bh, dl
    jne .onext
    and ah, TYPE_MASK
    cmp ah, PC_ROOK
    je .yes
    cmp ah, PC_QUEEN
    je .yes
.onext:
    add si, 2
    dec di
    jnz .oloop

    ; --- 5. Diagonal sliders (Bishop / Queen): next 4 entries of rc_king_d ---
    mov si, rc_king_d + 8
    mov di, 4
.dloop:
    mov ch, dh
    mov al, cl
.dray:
    add ch, [si]
    add al, [si + 1]
    mov ah, ch
    or ah, al
    test ah, 0F8h
    jnz .dnext
    call rc_rc_to_bx
    mov ah, [rc_sq + bx]
    test ah, ah
    jz .dray
    mov bh, ah
    and bh, SIDE_MASK
    cmp bh, dl
    jne .dnext
    and ah, TYPE_MASK
    cmp ah, PC_BISHOP
    je .yes
    cmp ah, PC_QUEEN
    je .yes
.dnext:
    add si, 2
    dec di
    jnz .dloop

    clc
    jmp short .out
.yes:
    stc
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rc_rc_to_bx - helper: CH = row (0..7), AL = col (0..7) -> BX = row*8 + col
; preserves AX, CX, DX, SI, DI
rc_rc_to_bx:
    mov bl, ch
    shl bl, 1
    shl bl, 1
    shl bl, 1
    or bl, al
    xor bh, bh
    ret

; -----------------------------------------------------------------------------
; rc_in_check - is side DL (0=White, 8=Black) currently in check?
; in:  DL = side to test
; out: CF = 1 if in check, CF = 0 if safe
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_in_check:
    push ax
    push dx
    mov al, [rc_wking]
    cmp dl, SIDE_WHITE
    je .gotk
    mov al, [rc_bking]
.gotk:
    xor dl, SIDE_MASK               ; opponent side attacks our king
    call rc_sq_attacked
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_make_move - execute move at DS:SI, recording undo state at DS:DI (UN_SZ)
; in:  SI -> 4-byte move record, DI -> 8-byte undo record
; out: board, turn, castling, ep, king_sq updated
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_make_move:
    push ax
    push bx
    push cx
    push dx

    mov al, [si + MV_FROM]
    mov ah, [si + MV_TO]
    mov cl, [si + MV_FLAGS]
    mov [di + UN_FROM], al
    mov [di + UN_TO], ah
    mov [di + UN_FLAGS], cl

    mov dl, [rc_castle]
    mov [di + UN_CASTLE], dl
    mov dl, [rc_ep]
    mov [di + UN_EP], dl
    mov dl, [rc_halfmove]
    mov [di + UN_HALF], dl

    xor bh, bh
    mov bl, al                      ; BX = from
    mov dl, [rc_sq + bx]            ; DL = moving piece
    mov [di + UN_MOVED], dl
    mov byte [rc_sq + bx], PC_EMPTY

    mov bl, ah                      ; BX = to
    mov dh, [rc_sq + bx]            ; DH = captured piece on 'to' (0 if EP/quiet)

    ; Handle En Passant capture
    test cl, MVF_EP
    jz .no_ep_cap
    ; Captured pawn is on (from_row, to_col) = (from & 0x38) | (to & 7)
    mov bl, al
    and bl, 0F8h
    mov bh, ah
    and bh, 7
    or bl, bh
    xor bh, bh
    mov dh, [rc_sq + bx]
    mov byte [rc_sq + bx], PC_EMPTY
    mov bl, ah                      ; restore BX = to
.no_ep_cap:
    mov [di + UN_CAP], dh

    ; Place moving piece (or promoted piece) on destination square
    mov ch, cl
    and ch, MVF_PROMO_M
    jz .no_promo
    shr ch, 1
    shr ch, 1
    shr ch, 1
    shr ch, 1
    mov dh, dl
    and dh, SIDE_MASK
    or ch, dh
    mov [rc_sq + bx], ch
    jmp short .placed
.no_promo:
    mov [rc_sq + bx], dl
.placed:

    ; Update king square if king moved
    mov ch, dl
    and ch, TYPE_MASK
    cmp ch, PC_KING
    jne .not_king
    test dl, SIDE_MASK
    jnz .bking_mv
    mov [rc_wking], ah
    jmp short .not_king
.bking_mv:
    mov [rc_bking], ah
.not_king:

    ; Handle castling rook movement
    test cl, MVF_CASTLE
    jz .no_castle_rk
    cmp ah, 62                      ; White O-O (g1)
    jne .ck_wq
    mov byte [rc_sq + 63], PC_EMPTY
    mov byte [rc_sq + 61], PC_ROOK | SIDE_WHITE
    jmp short .no_castle_rk
.ck_wq:
    cmp ah, 58                      ; White O-O-O (c1)
    jne .ck_bk
    mov byte [rc_sq + 56], PC_EMPTY
    mov byte [rc_sq + 59], PC_ROOK | SIDE_WHITE
    jmp short .no_castle_rk
.ck_bk:
    cmp ah, 6                       ; Black O-O (g8)
    jne .ck_bq
    mov byte [rc_sq + 7], PC_EMPTY
    mov byte [rc_sq + 5], PC_ROOK | SIDE_BLACK
    jmp short .no_castle_rk
.ck_bq:
    mov byte [rc_sq + 0], PC_EMPTY  ; Black O-O-O (c8)
    mov byte [rc_sq + 3], PC_ROOK | SIDE_BLACK
.no_castle_rk:

    ; Update castling rights whenever from or to touches corner/king squares
    xor bh, bh
    mov bl, al
    mov ch, [rc_castle_mask + bx]
    mov bl, ah
    and ch, [rc_castle_mask + bx]
    and [rc_castle], ch

    ; Update en passant target square
    mov byte [rc_ep], EP_NONE
    test cl, MVF_DBL
    jz .no_dbl
    mov bl, al
    add bl, ah
    shr bl, 1                       ; midpoint square
    mov [rc_ep], bl
.no_dbl:

    ; Update halfmove clock (reset on pawn move or capture)
    inc byte [rc_halfmove]
    mov ch, dl
    and ch, TYPE_MASK
    cmp ch, PC_PAWN
    je .rst_half
    test cl, MVF_CAP
    jz .keep_half
.rst_half:
    mov byte [rc_halfmove], 0
.keep_half:

    ; Flip side to move
    xor byte [rc_turn], SIDE_MASK

    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_unmake_move - restore board state from undo record at DS:DI (UN_SZ)
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_unmake_move:
    push ax
    push bx
    push cx
    push dx

    xor byte [rc_turn], SIDE_MASK

    mov al, [di + UN_CASTLE]
    mov [rc_castle], al
    mov al, [di + UN_EP]
    mov [rc_ep], al
    mov al, [di + UN_HALF]
    mov [rc_halfmove], al

    mov al, [di + UN_FROM]
    mov ah, [di + UN_TO]
    mov cl, [di + UN_FLAGS]
    mov dl, [di + UN_MOVED]
    mov dh, [di + UN_CAP]

    ; Restore moving piece to 'from'
    xor bh, bh
    mov bl, al
    mov [rc_sq + bx], dl

    ; Restore king square if king moved
    mov ch, dl
    and ch, TYPE_MASK
    cmp ch, PC_KING
    jne .not_king
    test dl, SIDE_MASK
    jnz .bk_un
    mov [rc_wking], al
    jmp short .not_king
.bk_un:
    mov [rc_bking], al
.not_king:

    ; Restore destination square (and EP pawn if EP)
    mov bl, ah
    test cl, MVF_EP
    jz .norm_cap
    mov byte [rc_sq + bx], PC_EMPTY
    mov bl, al
    and bl, 0F8h
    mov bh, ah
    and bh, 7
    or bl, bh
    xor bh, bh
    mov [rc_sq + bx], dh
    jmp short .un_castle
.norm_cap:
    mov [rc_sq + bx], dh

.un_castle:
    test cl, MVF_CASTLE
    jz .done
    cmp ah, 62
    jne .uk_wq
    mov byte [rc_sq + 61], PC_EMPTY
    mov byte [rc_sq + 63], PC_ROOK | SIDE_WHITE
    jmp short .done
.uk_wq:
    cmp ah, 58
    jne .uk_bk
    mov byte [rc_sq + 59], PC_EMPTY
    mov byte [rc_sq + 56], PC_ROOK | SIDE_WHITE
    jmp short .done
.uk_bk:
    cmp ah, 6
    jne .uk_bq
    mov byte [rc_sq + 5], PC_EMPTY
    mov byte [rc_sq + 7], PC_ROOK | SIDE_BLACK
    jmp short .done
.uk_bq:
    mov byte [rc_sq + 3], PC_EMPTY
    mov byte [rc_sq + 0], PC_ROOK | SIDE_BLACK
.done:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_gen_legal - generate all legal moves for [rc_turn] into DS:DI
; in:  DI = output buffer (room for RC_MAX_MOVES * MV_SZ bytes)
; out: CX = number of legal moves written
; preserves: BX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_gen_legal:
    push ax
    push bx
    push dx
    push si
    push di
    push bp

    mov [rc_gen_buf], di
    mov word [rc_gen_cnt], 0
    mov dl, [rc_turn]               ; DL = side to move (0 or 8)

    xor bx, bx                      ; BX = square 0..63
.sq_loop:
    mov al, [rc_sq + bx]
    test al, al
    jz .sq_next
    mov ah, al
    and ah, SIDE_MASK
    cmp ah, dl
    jne .sq_next

    mov [rc_gen_from], bl
    mov ah, bl
    and ah, 7
    mov [rc_gen_fc], ah             ; from col
    mov ah, bl
    shr ah, 1
    shr ah, 1
    shr ah, 1
    mov [rc_gen_fr], ah             ; from row

    and al, TYPE_MASK
    cmp al, PC_PAWN
    je .g_pawn
    cmp al, PC_KNIGHT
    je .g_knight
    cmp al, PC_BISHOP
    je .g_bishop
    cmp al, PC_ROOK
    je .g_rook
    cmp al, PC_QUEEN
    je .g_queen
    jmp .g_king

.sq_next:
    inc bx
    cmp bx, 64
    jb .sq_loop

    mov cx, [rc_gen_cnt]
    pop bp
    pop di
    pop si
    pop dx
    pop bx
    pop ax
    ret

; --- Pawn generator ---
.g_pawn:
    push bx
    mov ch, [rc_gen_fr]
    mov cl, [rc_gen_fc]
    ; direction: White = -1 (up), Black = +1 (down)
    mov dh, -1
    mov ah, 6                       ; White start row
    cmp dl, SIDE_WHITE
    je .p_dir_ok
    mov dh, 1
    mov ah, 1                       ; Black start row
.p_dir_ok:
    ; 1-step forward
    mov al, ch
    add al, dh
    test al, 0F8h
    jnz .p_done
    push ax                         ; save next row in AL, start row in AH
    mov ch, al
    mov al, cl
    call rc_rc_to_bx                ; BX = 1-step square
    cmp byte [rc_sq + bx], PC_EMPTY
    jne .p_no_fwd
    mov al, bl
    xor ah, ah                      ; flags = 0
    call rc_try_pawn_add
    ; 2-step forward from start row
    pop ax
    push ax
    cmp [rc_gen_fr], ah
    jne .p_no_fwd
    mov ch, al
    add ch, dh
    mov al, cl
    call rc_rc_to_bx
    cmp byte [rc_sq + bx], PC_EMPTY
    jne .p_no_fwd
    mov al, bl
    mov ah, MVF_DBL
    call rc_try_add
.p_no_fwd:
    pop ax                          ; AL = next row
    ; Diagonal captures (col - 1 and col + 1)
    mov ch, al                      ; CH = next row
    mov al, cl
    dec al
    call .p_cap_diag
    mov al, cl
    inc al
    call .p_cap_diag
.p_done:
    pop bx
    jmp .sq_next

; helper: CH = target row, AL = target col, DL = our side
.p_cap_diag:
    test al, 0F8h
    jnz .pcd_ret
    push ax
    push bx
    call rc_rc_to_bx                ; BX = target square
    mov al, [rc_sq + bx]
    test al, al
    jz .pcd_ep
    and al, SIDE_MASK
    cmp al, dl
    je .pcd_pop
    mov al, bl
    mov ah, MVF_CAP
    call rc_try_pawn_add
    jmp short .pcd_pop
.pcd_ep:
    cmp bl, [rc_ep]
    jne .pcd_pop
    mov al, bl
    mov ah, MVF_CAP | MVF_EP
    call rc_try_add
.pcd_pop:
    pop bx
    pop ax
.pcd_ret:
    ret

; --- Knight generator ---
.g_knight:
    push bx
    mov si, rc_knight_d
    mov cx, 8
    call rc_gen_step
    pop bx
    jmp .sq_next

; --- Bishop generator ---
.g_bishop:
    push bx
    mov si, rc_king_d + 8
    mov cx, 4
    call rc_gen_slide
    pop bx
    jmp .sq_next

; --- Rook generator ---
.g_rook:
    push bx
    mov si, rc_king_d
    mov cx, 4
    call rc_gen_slide
    pop bx
    jmp .sq_next

; --- Queen generator ---
.g_queen:
    push bx
    mov si, rc_king_d
    mov cx, 8
    call rc_gen_slide
    pop bx
    jmp .sq_next

; --- King generator + Castling ---
.g_king:
    push bx
    mov si, rc_king_d
    mov cx, 8
    call rc_gen_step

    ; Castling: only if king is NOT in check
    call rc_in_check
    jc .k_no_castle
    mov dh, dl
    xor dh, SIDE_MASK               ; DH = opponent side for attack tests
    cmp dl, SIDE_WHITE
    jne .k_bcastle

    ; White O-O: f1(61), g1(62) empty, neither attacked
    test byte [rc_castle], CASTLE_WK
    jz .k_wq
    cmp byte [rc_sq + 61], PC_EMPTY
    jne .k_wq
    cmp byte [rc_sq + 62], PC_EMPTY
    jne .k_wq
    push dx
    mov dl, dh
    mov al, 61
    call rc_sq_attacked
    jc .k_wk_no
    mov al, 62
    call rc_sq_attacked
.k_wk_no:
    pop dx
    jc .k_wq
    mov al, 62
    mov ah, MVF_CASTLE
    call rc_try_add
.k_wq:
    ; White O-O-O: d1(59), c1(58), b1(57) empty; d1, c1 not attacked
    test byte [rc_castle], CASTLE_WQ
    jz .k_no_castle
    cmp byte [rc_sq + 59], PC_EMPTY
    jne .k_no_castle
    cmp byte [rc_sq + 58], PC_EMPTY
    jne .k_no_castle
    cmp byte [rc_sq + 57], PC_EMPTY
    jne .k_no_castle
    push dx
    mov dl, dh
    mov al, 59
    call rc_sq_attacked
    jc .k_wq_no
    mov al, 58
    call rc_sq_attacked
.k_wq_no:
    pop dx
    jc .k_no_castle
    mov al, 58
    mov ah, MVF_CASTLE
    call rc_try_add
    jmp short .k_no_castle

.k_bcastle:
    ; Black O-O: f8(5), g8(6) empty; neither attacked
    test byte [rc_castle], CASTLE_BK
    jz .k_bq
    cmp byte [rc_sq + 5], PC_EMPTY
    jne .k_bq
    cmp byte [rc_sq + 6], PC_EMPTY
    jne .k_bq
    push dx
    mov dl, dh
    mov al, 5
    call rc_sq_attacked
    jc .k_bk_no
    mov al, 6
    call rc_sq_attacked
.k_bk_no:
    pop dx
    jc .k_bq
    mov al, 6
    mov ah, MVF_CASTLE
    call rc_try_add
.k_bq:
    ; Black O-O-O: d8(3), c8(2), b8(1) empty; d8, c8 not attacked
    test byte [rc_castle], CASTLE_BQ
    jz .k_no_castle
    cmp byte [rc_sq + 3], PC_EMPTY
    jne .k_no_castle
    cmp byte [rc_sq + 2], PC_EMPTY
    jne .k_no_castle
    cmp byte [rc_sq + 1], PC_EMPTY
    jne .k_no_castle
    push dx
    mov dl, dh
    mov al, 3
    call rc_sq_attacked
    jc .k_bq_no
    mov al, 2
    call rc_sq_attacked
.k_bq_no:
    pop dx
    jc .k_no_castle
    mov al, 2
    mov ah, MVF_CASTLE
    call rc_try_add

.k_no_castle:
    pop bx
    jmp .sq_next

; rc_gen_step - non-sliding piece (Knight/King), SI = delta table, CX = count
rc_gen_step:
    push ax
    push bx
    push cx
    push si
.lp:
    mov ch, [rc_gen_fr]
    add ch, [si]
    mov al, [rc_gen_fc]
    add al, [si + 1]
    mov ah, ch
    or ah, al
    test ah, 0F8h
    jnz .nx
    call rc_rc_to_bx
    mov al, [rc_sq + bx]
    test al, al
    jz .quiet
    and al, SIDE_MASK
    cmp al, dl
    je .nx
    mov al, bl
    mov ah, MVF_CAP
    call rc_try_add
    jmp short .nx
.quiet:
    mov al, bl
    xor ah, ah
    call rc_try_add
.nx:
    add si, 2
    dec cl
    jnz .lp
    pop si
    pop cx
    pop bx
    pop ax
    ret

; rc_gen_slide - sliding piece (Bishop/Rook/Queen), SI = delta table, CX = count
rc_gen_slide:
    push ax
    push bx
    push cx
    push si
.dir:
    mov ch, [rc_gen_fr]
    mov al, [rc_gen_fc]
.ray:
    add ch, [si]
    add al, [si + 1]
    mov ah, ch
    or ah, al
    test ah, 0F8h
    jnz .ndir
    push ax
    call rc_rc_to_bx
    mov al, [rc_sq + bx]
    test al, al
    jz .rq
    and al, SIDE_MASK
    cmp al, dl
    je .rblk
    mov al, bl
    mov ah, MVF_CAP
    call rc_try_add
.rblk:
    pop ax
    jmp short .ndir
.rq:
    mov al, bl
    xor ah, ah
    call rc_try_add
    pop ax
    jmp short .ray
.ndir:
    add si, 2
    dec cl
    jnz .dir
    pop si
    pop cx
    pop bx
    pop ax
    ret

; rc_try_pawn_add - AL = to_sq, AH = base flags; emits 4 promotions on rank 0/7
rc_try_pawn_add:
    push ax
    cmp al, 8
    jb .promo
    cmp al, 56
    jae .promo
    call rc_try_add
    pop ax
    ret
.promo:
    push ax
    or ah, MVF_PROMO_Q
    call rc_try_add
    pop ax
    push ax
    or ah, MVF_PROMO_R
    call rc_try_add
    pop ax
    push ax
    or ah, MVF_PROMO_B
    call rc_try_add
    pop ax
    or ah, MVF_PROMO_N
    call rc_try_add
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_try_add - test legality of candidate move (from=[rc_gen_from], to=AL,
;              flags=AH) and append to [rc_gen_buf] with MVV-LVA order score
; preserves: AX, BX, CX, DX, SI, DI, BP
; -----------------------------------------------------------------------------
rc_try_add:
    push ax
    push bx
    push cx
    push dx
    push si
    push di

    cmp word [rc_gen_cnt], RC_MAX_MOVES
    jae .out

    ; stage candidate in rc_cand
    mov bl, [rc_gen_from]
    mov [rc_cand + MV_FROM], bl
    mov [rc_cand + MV_TO], al
    mov [rc_cand + MV_FLAGS], ah

    ; compute MVV-LVA + promotion move ordering score (0..255)
    xor cl, cl
    test ah, MVF_CAP
    jz .ord_nc
    mov cl, 100
    xor bh, bh
    mov bl, al
    mov bh, [rc_sq + bx]
    and bh, TYPE_MASK
    test ah, MVF_EP
    jz .ord_v
    mov bh, PC_PAWN
.ord_v:
    shl bh, 1
    shl bh, 1
    shl bh, 1                       ; victim * 8 (8..48)
    add cl, bh
    xor bh, bh
    mov bl, [rc_gen_from]
    mov bh, [rc_sq + bx]
    and bh, TYPE_MASK
    sub cl, bh                      ; - attacker (1..6)
.ord_nc:
    test ah, MVF_PROMO_M
    jz .ord_np
    add cl, 80
.ord_np:
    mov [rc_cand + MV_ORD], cl

    ; test legality: make, check if mover's king is in check, unmake
    mov dl, [rc_turn]               ; mover side BEFORE make
    mov si, rc_cand
    mov di, rc_tmp_undo
    call rc_make_move
    call rc_in_check                ; CF = 1 if illegal (mover left in check)
    pushf
    call rc_unmake_move
    popf
    jc .out

    ; commit to [rc_gen_buf]
    mov di, [rc_gen_buf]
    mov ax, [rc_cand]
    mov [di], ax
    mov ax, [rc_cand + 2]
    mov [di + 2], ax
    add word [rc_gen_buf], MV_SZ
    inc word [rc_gen_cnt]

.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_commit_move - apply move at DS:SI to the live game, push onto undo stack,
;                  update captured trophies, move log and game status
; in:  SI -> 4-byte move record
; out: [rc_status] updated; AL = captured piece byte (0 if quiet)
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_commit_move:
    push bx
    push cx
    push dx
    push di

    ; record into game history if room
    mov bx, [rc_hist_n]
    cmp bx, RC_MAX_HIST
    jb .h_ok
    ; shift history down by 1 if full (rare >128 plies)
    push si
    mov si, rc_hist + UN_SZ
    mov di, rc_hist
    mov cx, (RC_MAX_HIST - 1) * UN_SZ
.shf:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .shf
    pop si
    mov bx, RC_MAX_HIST - 1
    mov [rc_hist_n], bx
.h_ok:
    shl bx, 1
    shl bx, 1
    shl bx, 1                       ; * UN_SZ (8)
    lea di, [rc_hist + bx]
    call rc_make_move
    inc word [rc_hist_n]

    ; update last move highlight
    mov al, [si + MV_FROM]
    mov [rc_last_from], al
    mov al, [si + MV_TO]
    mov [rc_last_to], al

    ; increment fullmove counter when Black just moved (now White's turn)
    cmp byte [rc_turn], SIDE_WHITE
    jne .no_fm
    inc word [rc_fullmove]
.no_fm:

    ; update captured piece counts
    mov al, [di + UN_CAP]
    push ax
    test al, al
    jz .no_cap_cnt
    mov bl, al
    and bl, TYPE_MASK
    xor bh, bh
    test al, SIDE_MASK
    jz .b_took_w
    inc byte [rc_wcap + bx]         ; White captured a Black piece
    jmp short .no_cap_cnt
.b_took_w:
    inc byte [rc_bcap + bx]         ; Black captured a White piece
.no_cap_cnt:

    ; append short algebraic move string to rc_log (6 entries of 10 bytes)
    call rc_log_append

    ; refresh game status (check / checkmate / stalemate / draw)
    call rc_update_status

    pop ax                          ; AL = captured piece byte
    pop di
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; rc_undo_ply - undo the last committed game move
; out: CF = 0 undone, CF = 1 nothing to undo
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_undo_ply:
    push ax
    push bx
    push di
    mov bx, [rc_hist_n]
    test bx, bx
    jz .empty
    dec bx
    mov [rc_hist_n], bx
    shl bx, 1
    shl bx, 1
    shl bx, 1
    lea di, [rc_hist + bx]

    ; decrement captured trophy if move was a capture
    mov al, [di + UN_CAP]
    test al, al
    jz .no_cap
    mov bl, al
    and bl, TYPE_MASK
    xor bh, bh
    test al, SIDE_MASK
    jz .un_bw
    cmp byte [rc_wcap + bx], 0
    je .no_cap
    dec byte [rc_wcap + bx]
    jmp short .no_cap
.un_bw:
    cmp byte [rc_bcap + bx], 0
    je .no_cap
    dec byte [rc_bcap + bx]
.no_cap:
    ; adjust fullmove if undoing Black's move (turn is currently White)
    cmp byte [rc_turn], SIDE_WHITE
    jne .no_fm
    cmp word [rc_fullmove], 1
    jbe .no_fm
    dec word [rc_fullmove]
.no_fm:
    call rc_unmake_move

    ; update last-move highlight from previous history entry
    mov bx, [rc_hist_n]
    test bx, bx
    jz .clr_last
    dec bx
    shl bx, 1
    shl bx, 1
    shl bx, 1
    mov al, [rc_hist + bx + UN_FROM]
    mov [rc_last_from], al
    mov al, [rc_hist + bx + UN_TO]
    mov [rc_last_to], al
    jmp short .upd_st
.clr_last:
    mov byte [rc_last_from], 0FFh
    mov byte [rc_last_to], 0FFh
.upd_st:
    cmp byte [rc_log_n], 0
    je .no_log_dec
    dec byte [rc_log_n]
.no_log_dec:
    call rc_update_status
    clc
    jmp short .out
.empty:
    stc
.out:
    pop di
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_update_status - compute ST_PLAY / ST_CHECK / ST_MATE / ST_STALE / DRAW
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rc_update_status:
    push ax
    push bx
    push cx
    push dx
    push di

    mov di, rc_ui_moves
    call rc_gen_legal               ; CX = legal moves for [rc_turn]
    mov [rc_ui_mcnt], cx

    mov dl, [rc_turn]
    call rc_in_check                ; CF = 1 if in check
    jc .in_chk

    test cx, cx
    jnz .chk_draws
    mov byte [rc_status], ST_STALE
    jmp short .out

.in_chk:
    test cx, cx
    jnz .just_chk
    mov byte [rc_status], ST_MATE
    jmp short .out
.just_chk:
    mov byte [rc_status], ST_CHECK
    jmp short .out

.chk_draws:
    cmp byte [rc_halfmove], 100
    jb .chk_insuff
    mov byte [rc_status], ST_DRAW50
    jmp short .out

.chk_insuff:
    ; Insufficient material: only kings, or K+minor vs K
    xor bx, bx
    xor cx, cx                      ; CL = non-king count, CH = heavy/pawn flag
.ins_lp:
    mov al, [rc_sq + bx]
    and al, TYPE_MASK
    jz .ins_nx
    cmp al, PC_KING
    je .ins_nx
    inc cl
    cmp al, PC_PAWN
    je .ins_heavy
    cmp al, PC_ROOK
    je .ins_heavy
    cmp al, PC_QUEEN
    je .ins_heavy
    jmp short .ins_nx
.ins_heavy:
    mov ch, 1
.ins_nx:
    inc bx
    cmp bx, 64
    jb .ins_lp
    test ch, ch
    jnz .play
    cmp cl, 1
    ja .play
    mov byte [rc_status], ST_DRAWINS
    jmp short .out

.play:
    mov byte [rc_status], ST_PLAY
.out:
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_log_append - format the move in DS:DI (undo record) into rc_log[0..5]
; Each entry is 10 bytes, NUL-terminated, e.g. "W:Nf3-e5!" or "B:e7-e5"
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
RC_LOG_MAX  equ 6
RC_LOG_STR  equ 10

rc_log_append:
    push ax
    push bx
    push cx
    push si
    push di

    ; if log full, scroll up by 1 entry
    mov al, [rc_log_n]
    cmp al, RC_LOG_MAX
    jb .slot_ok
    push di
    mov si, rc_log + RC_LOG_STR
    mov di, rc_log
    mov cx, (RC_LOG_MAX - 1) * RC_LOG_STR
.scr:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .scr
    pop di
    mov al, RC_LOG_MAX - 1
    mov [rc_log_n], al
.slot_ok:
    mov bl, al
    inc byte [rc_log_n]
    ; offset = bl * 10
    xor ah, ah
    mov al, bl
    shl ax, 1
    mov bx, ax
    shl ax, 1
    shl ax, 1
    add bx, ax
    lea si, [rc_log + bx]           ; SI = destination string

    ; side prefix 'W' or 'B'
    mov al, [di + UN_MOVED]
    mov byte [si], 'W'
    test al, SIDE_MASK
    jz .side_ok
    mov byte [si], 'B'
.side_ok:
    mov byte [si + 1], ':'
    add si, 2

    ; piece letter (omit for Pawn)
    and al, TYPE_MASK
    cmp al, PC_PAWN
    je .no_plet
    xor bh, bh
    mov bl, al
    mov al, [rc_piece_ch + bx]
    mov [si], al
    inc si
.no_plet:
    ; from square (file + rank)
    mov al, [di + UN_FROM]
    call rc_sq_name
    ; separator ('x' capture, '-' quiet)
    mov byte [si], '-'
    test byte [di + UN_FLAGS], MVF_CAP
    jz .sep_ok
    mov byte [si], 'x'
.sep_ok:
    inc si
    ; to square
    mov al, [di + UN_TO]
    call rc_sq_name
    mov byte [si], 0

    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

; rc_sq_name - write 2 chars (a..h, 1..8) for square AL at DS:SI, advancing SI
rc_sq_name:
    push ax
    mov ah, al
    and al, 7
    add al, 'a'
    mov [si], al
    inc si
    mov al, ah
    shr al, 1
    shr al, 1
    shr al, 1
    mov ah, '8'
    sub ah, al
    mov [si], ah
    inc si
    pop ax
    ret

; --- Read-only tables for rcboard.inc ---
rc_init_rank:
    db PC_ROOK, PC_KNIGHT, PC_BISHOP, PC_QUEEN
    db PC_KING, PC_BISHOP, PC_KNIGHT, PC_ROOK

rc_piece_ch:
    db ' ', 'P', 'N', 'B', 'R', 'Q', 'K', ' '

; (dr, dc) signed byte pairs
rc_knight_d:
    db -2, -1, -2, 1, -1, -2, -1, 2
    db  1, -2,  1, 2,  2, -1,  2, 1

; First 4 = orthogonal (Rook), Next 4 = diagonal (Bishop), All 8 = Queen/King
rc_king_d:
    db -1, 0, 1, 0, 0, -1, 0, 1
    db -1, -1, -1, 1, 1, -1, 1, 1

; Castling mask per square (0..63): ANDed with [rc_castle] on any from/to
rc_castle_mask:
    ; rank 8 (0..7): a8=0 clears BQ, e8=4 clears BK|BQ, h8=7 clears BK
    db 0Fh & ~CASTLE_BQ, 0Fh, 0Fh, 0Fh, 0Fh & ~(CASTLE_BK | CASTLE_BQ), 0Fh, 0Fh, 0Fh & ~CASTLE_BK
    times 48 db 0Fh
    ; rank 1 (56..63): a1=56 clears WQ, e1=60 clears WK|WQ, h1=63 clears WK
    db 0Fh & ~CASTLE_WQ, 0Fh, 0Fh, 0Fh, 0Fh & ~(CASTLE_WK | CASTLE_WQ), 0Fh, 0Fh, 0Fh & ~CASTLE_WK
