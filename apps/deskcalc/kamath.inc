; =============================================================================
; os8088 - apps/deskcalc/kamath.inc
;
; Desk Calculator arithmetic engine, running paper tape and clipboard
; (SPEC.md 110.16.3).
;
; TWO MODES ON ONE 8-BYTE VALUE:
;   DEC mode  sign-magnitude floating decimal (SPEC.md 65.2):
;               +0  dd  magnitude (0 .. 999,999,999)
;               +4  db  dp (decimal places, 0 .. 8)
;               +5  db  sign (0 positive, 1 negative)
;               +6  dw  0
;             Intermediates use 64-bit unsigned quads (ka_q, ka_q2, ka_q3)
;             with half-up rounding, so 1/3 = 0.33333333 and 0.1 + 0.2 = 0.3.
;   HEX mode  32-bit unsigned integer:
;               +0  dd  value (0 .. 0xFFFFFFFF)
;               +4  db  0
;               +5  db  0
;             Supports +, -, *, / (unsigned 32-bit), AND, OR, XOR, NOT,
;             SHL (<< 1), SHR (>> 1).
;
; LIVE CONVERSION (ka_setmode):
;   DEC -> HEX  truncates to integer part; negative values become 32-bit
;               two's complement.
;   HEX -> DEC  unsigned <= 999,999,999 -> positive decimal; two's complement
;               negative >= -999,999,999 -> negative decimal; otherwise Err.
;
; RUNNING PAPER TAPE:
;   8-entry ring (KA_TAPE_N), newest at index 0. Each entry holds up to 21
;   printable chars + NUL, the 8-byte result value and the mode byte (0 = DEC,
;   1 = HEX), so clicking any visible tape row recalls its result.
; =============================================================================

KV_M        equ 0               ; dd: magnitude (DEC) or 32-bit unsigned (HEX)
KV_D        equ 4               ; db: decimal places 0..8 (DEC), 0 (HEX)
KV_SGN      equ 5               ; db: 0 positive, 1 negative (DEC), 0 (HEX)

KA_MAXM     equ 999999999       ; 0x3B9AC9FF
KA_MAXD     equ 8
KA_ENTMAX   equ 99999999        ; largest magnitude that can accept another digit

; --- Key / action codes ------------------------------------------------------
; 0..15 are digits 0..9, A..F BY VALUE.
KK_DOT      equ 16
KK_ADD      equ 17              ; 17..23 are binary operators (stored in ka_op)
KK_SUB      equ 18
KK_MUL      equ 19
KK_DIV      equ 20
KK_AND      equ 21
KK_OR       equ 22
KK_XOR      equ 23
KK_EQ       equ 24
KK_CLR      equ 25              ; All Clear (C)
KK_CE       equ 26              ; Clear Entry
KK_BS       equ 27              ; Backspace
KK_NEG      equ 28              ; +/- (DEC)
KK_PCT      equ 29              ; % (DEC)
KK_NOT      equ 30              ; ~ bitwise NOT (HEX)
KK_SHL      equ 31              ; << 1 (HEX)
KK_SHR      equ 32              ; >> 1 (HEX)

; --- Tape entry layout (32 bytes each) ---------------------------------------
KT_TXT      equ 0               ; 22: NUL-terminated text (up to 21 chars)
KT_VAL      equ 22              ; 8:  KV result
KT_HEX      equ 30              ; 1:  0 = DEC, 1 = HEX

; =============================================================================
; ka_reset - All Clear: zero entry, accumulator, pending op, error
; =============================================================================
ka_reset:
    push ax
    push cx
    push di
    push es
    push ds
    pop es
    xor ax, ax
    mov di, ka_cur
    mov cx, (KV_SZ * 3) / 2     ; ka_cur, ka_acc, ka_rep
    cld
    rep stosw
    mov byte [ka_op], 0
    mov byte [ka_rop], 0
    mov byte [ka_ent], 0
    mov byte [ka_opnd], 0
    mov byte [ka_dot], 0
    mov byte [ka_err], 0
    mov byte [ka_hdig], 0
    pop es
    pop di
    pop cx
    pop ax
    ret

; ka_is_hex - ZF = 0 if HEX mode, ZF = 1 if DEC mode
ka_is_hex:
    test byte [KAP + KAP_FLAGS], KAF_HEX
    ret

; ka_vzero - zero KV at DS:DI. Preserves all
ka_vzero:
    mov word [di+KV_M], 0
    mov word [di+KV_M+2], 0
    mov word [di+KV_D], 0
    ret

; ka_vcopy - copy KV DS:SI -> DS:DI. Preserves all
ka_vcopy:
    push ax
    mov ax, [si+0]
    mov [di+0], ax
    mov ax, [si+2]
    mov [di+2], ax
    mov ax, [si+4]
    mov [di+4], ax
    mov ax, [si+6]
    mov [di+6], ax
    pop ax
    ret

; ka_viszero - CF = 1 if KV at DS:SI has magnitude 0
ka_viszero:
    push ax
    mov ax, [si+KV_M]
    or ax, [si+KV_M+2]
    pop ax
    stc
    jz .z
    clc
.z:
    ret

; =============================================================================
; ka_setmode - switch between DEC (AL=0) and HEX (AL=1), converting ka_cur
; =============================================================================
ka_setmode:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov bl, [KAP + KAP_FLAGS]
    and bl, KAF_HEX
    or al, al
    jz .want_dec
    test bl, KAF_HEX
    jnz .done                   ; already HEX
    or byte [KAP + KAP_FLAGS], KAF_HEX
    cmp byte [ka_err], 0
    jne .clr_err
    mov si, ka_cur
    call ka_vnorm
    mov ax, [ka_cur+KV_M]
    mov dx, [ka_cur+KV_M+2]
    mov cl, [ka_cur+KV_D]
    xor ch, ch
    jcxz .d2h_sgn
.d2h_div:
    call ka_u32div10            ; DX:AX /= 10 (remainder in BX)
    loop .d2h_div
.d2h_sgn:
    cmp byte [ka_cur+KV_SGN], 0
    je .d2h_st
    not ax
    not dx
    add ax, 1
    adc dx, 0
.d2h_st:
    mov [ka_cur+KV_M], ax
    mov [ka_cur+KV_M+2], dx
    mov word [ka_cur+KV_D], 0
    jmp short .clr_op
.want_dec:
    test bl, KAF_HEX
    jz .done                    ; already DEC
    and byte [KAP + KAP_FLAGS], ~KAF_HEX
    cmp byte [ka_err], 0
    jne .clr_err
    mov ax, [ka_cur+KV_M]
    mov dx, [ka_cur+KV_M+2]
    xor bl, bl
    cmp dx, (KA_MAXM >> 16)
    jb .h2d_ok
    ja .h2d_neg
    cmp ax, (KA_MAXM & 0xFFFF)
    jbe .h2d_ok
.h2d_neg:
    test dx, 0x8000
    jz .h2d_err
    not ax
    not dx
    add ax, 1
    adc dx, 0
    mov bl, 1
    cmp dx, (KA_MAXM >> 16)
    jb .h2d_ok
    ja .h2d_err
    cmp ax, (KA_MAXM & 0xFFFF)
    ja .h2d_err
.h2d_ok:
    mov [ka_cur+KV_M], ax
    mov [ka_cur+KV_M+2], dx
    mov byte [ka_cur+KV_D], 0
    mov [ka_cur+KV_SGN], bl
    jmp short .clr_op
.h2d_err:
    mov byte [ka_err], 1
    jmp short .clr_op
.clr_err:
    mov byte [ka_err], 0
    mov di, ka_cur
    call ka_vzero
.clr_op:
    mov byte [ka_op], 0
    mov byte [ka_rop], 0
    mov byte [ka_ent], 0
    mov byte [ka_opnd], 0
    mov byte [ka_dot], 0
    mov byte [ka_hdig], 0
.done:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; ka_act - process calculator key/action AL (KK_* or 0..15)
; out: AH bit 0 = LCD changed, bit 1 = tape changed
; =============================================================================
ka_act:
    push bx
    push cx
    push dx
    push si
    push di
    mov byte [ka_dirty], 0
    cmp al, KK_CLR
    jne .not_clr
    call ka_reset
    mov byte [ka_dirty], 1
    jmp .out
.not_clr:
    cmp al, KK_CE
    jne .not_ce
    mov di, ka_cur
    call ka_vzero
    mov byte [ka_ent], 0
    mov byte [ka_opnd], 0
    mov byte [ka_dot], 0
    mov byte [ka_hdig], 0
    mov byte [ka_err], 0
    mov byte [ka_dirty], 1
    jmp .out
.not_ce:
    ; On error, only digits or '.' (DEC) clear it
    cmp byte [ka_err], 0
    je .noerr
    cmp al, 15
    jbe .err_dig
    cmp al, KK_DOT
    je .err_dot
    jmp .out
.err_dig:
    call ka_is_hex
    jnz .err_clear
    cmp al, 9
    ja .out
.err_clear:
    call ka_reset
    jmp short .noerr
.err_dot:
    call ka_is_hex
    jnz .out
    call ka_reset
.noerr:
    cmp al, 15
    ja .not_dig
    call ka_is_hex
    jnz .hex_dig
    cmp al, 9
    ja .out
    call ka_dig_dec
    jmp .out
.hex_dig:
    call ka_dig_hex
    jmp .out
.not_dig:
    cmp al, KK_DOT
    jne .not_dot
    call ka_is_hex
    jnz .out
    call ka_do_dot
    jmp .out
.not_dot:
    cmp al, KK_BS
    jne .not_bs
    call ka_do_bs
    jmp .out
.not_bs:
    cmp al, KK_NEG
    jne .not_neg
    call ka_is_hex
    jnz .out
    mov si, ka_cur
    call ka_viszero
    jc .out
    xor byte [ka_cur+KV_SGN], 1
    mov byte [ka_dirty], 1
    jmp .out
.not_neg:
    cmp al, KK_PCT
    jne .not_pct
    call ka_is_hex
    jnz .out
    call ka_do_pct
    jmp .out
.not_pct:
    cmp al, KK_NOT
    jne .not_bnot
    call ka_is_hex
    jz .out
    call ka_do_not
    jmp .out
.not_bnot:
    cmp al, KK_SHL
    jne .not_shl
    call ka_is_hex
    jz .out
    xor bl, bl
    call ka_do_shift
    jmp .out
.not_shl:
    cmp al, KK_SHR
    jne .not_shr
    call ka_is_hex
    jz .out
    mov bl, 1
    call ka_do_shift
    jmp .out
.not_shr:
    cmp al, KK_EQ
    jne .not_eq
    call ka_do_eq
    jmp .out
.not_eq:
    cmp al, KK_ADD
    jb .out
    cmp al, KK_XOR
    ja .out
    cmp al, KK_AND
    jb .binop
    call ka_is_hex
    jz .out
.binop:
    call ka_do_binop
.out:
    mov ah, [ka_dirty]
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; --- ka_dig_dec - append decimal digit AL (0..9) -----------------------------
ka_dig_dec:
    mov bl, al                  ; BL = digit 0..9
    cmp byte [ka_ent], 0
    jne .cont
    mov di, ka_cur
    call ka_vzero
    mov byte [ka_dot], 0
    mov byte [ka_ent], 1
.cont:
    mov ax, [ka_cur+KV_M]
    mov dx, [ka_cur+KV_M+2]
    cmp dx, (KA_ENTMAX >> 16)
    ja .full
    jb .ok
    cmp ax, (KA_ENTMAX & 0xFFFF)
    ja .full
.ok:
    cmp byte [ka_dot], 0
    je .nodot
    cmp byte [ka_cur+KV_D], KA_MAXD
    jae .full
    inc byte [ka_cur+KV_D]
.nodot:
    ; DX:AX = DX:AX * 10 + BL
    call ka_u32mul10
    xor bh, bh
    add ax, bx
    adc dx, 0
    mov [ka_cur+KV_M], ax
    mov [ka_cur+KV_M+2], dx
    mov byte [ka_dirty], 1
.full:
    ret

; --- ka_dig_hex - append hex digit AL (0..15) --------------------------------
ka_dig_hex:
    push cx
    mov bl, al
    cmp byte [ka_ent], 0
    jne .cont
    mov di, ka_cur
    call ka_vzero
    mov byte [ka_hdig], 0
    mov byte [ka_ent], 1
.cont:
    ; Reject if already 8 non-zero hex digits (top nibble non-zero)
    test byte [ka_cur+KV_M+3], 0xF0
    jnz .full
    mov ax, [ka_cur+KV_M]
    mov dx, [ka_cur+KV_M+2]
    mov cx, 4
.sh:
    shl ax, 1
    rcl dx, 1
    loop .sh
    or al, bl
    mov [ka_cur+KV_M], ax
    mov [ka_cur+KV_M+2], dx
    cmp byte [ka_hdig], 8
    jae .mark
    inc byte [ka_hdig]
.mark:
    mov byte [ka_dirty], 1
.full:
    pop cx
    ret

; --- ka_do_dot - decimal point in DEC mode -----------------------------------
ka_do_dot:
    cmp byte [ka_ent], 0
    jne .have
    mov di, ka_cur
    call ka_vzero
    mov byte [ka_ent], 1
.have:
    cmp byte [ka_dot], 0
    jne .x
    mov byte [ka_dot], 1
    mov byte [ka_dirty], 1
.x:
    ret

; --- ka_do_bs - backspace one digit ------------------------------------------
ka_do_bs:
    cmp byte [ka_ent], 0
    je .x                       ; backspace edits active entry only
    call ka_is_hex
    jnz .hex
    cmp byte [ka_dot], 0
    je .div
    cmp byte [ka_cur+KV_D], 0
    jne .decd
    mov byte [ka_dot], 0        ; remove trailing '.' with 0 fractional digits
    mov byte [ka_dirty], 1
    ret
.decd:
    dec byte [ka_cur+KV_D]
.div:
    mov ax, [ka_cur+KV_M]
    mov dx, [ka_cur+KV_M+2]
    call ka_u32div10
    mov [ka_cur+KV_M], ax
    mov [ka_cur+KV_M+2], dx
    or ax, dx
    jnz .dmark
    mov byte [ka_cur+KV_SGN], 0
.dmark:
    mov byte [ka_dirty], 1
    ret
.hex:
    mov ax, [ka_cur+KV_M]
    mov dx, [ka_cur+KV_M+2]
    mov cx, 4
.hsh:
    shr dx, 1
    rcr ax, 1
    loop .hsh
    mov [ka_cur+KV_M], ax
    mov [ka_cur+KV_M+2], dx
    cmp byte [ka_hdig], 0
    je .hmark
    dec byte [ka_hdig]
.hmark:
    mov byte [ka_dirty], 1
.x:
    ret

; --- ka_do_pct - percent (DEC): with +/- uses acc * cur / 100; else cur / 100 -
ka_do_pct:
    mov si, ka_cur
    mov di, ka_tmp
    call ka_vcopy
    mov al, [ka_op]
    cmp al, KK_ADD
    je .of_acc
    cmp al, KK_SUB
    je .of_acc
    ; standalone or * or /: divide cur by 100
    mov di, ka_tmp2
    mov word [di+KV_M], 100
    mov word [di+KV_M+2], 0
    mov word [di+KV_D], 0
    mov si, ka_cur
    mov bx, ka_tmp2
    mov di, ka_cur
    call ka_dec_div
    jc .err
    mov byte [ka_ent], 0
    mov byte [ka_opnd], 1       ; ...but it IS an operand (ka_do_binop)
    mov byte [ka_dot], 0
    mov byte [ka_dirty], 1
    ret
.of_acc:
    ; cur = acc * cur / 100: two more decimal places on the one product
    mov si, ka_acc
    mov bx, ka_cur
    mov di, ka_cur
    mov ch, 2
    call ka_dec_mulx
    jc .err
    mov byte [ka_ent], 0
    mov byte [ka_opnd], 1       ; ...but it IS an operand (ka_do_binop)
    mov byte [ka_dot], 0
    mov byte [ka_dirty], 1
    ret
.err:
    mov byte [ka_err], 1
    mov byte [ka_dirty], 1
    ret

; --- ka_do_not - unary 32-bit bitwise NOT in HEX mode ------------------------
ka_do_not:
    mov si, ka_cur
    mov di, ka_tmp
    call ka_vcopy               ; save old operand for tape
    not word [ka_cur+KV_M]
    not word [ka_cur+KV_M+2]
    mov byte [ka_ent], 0
    mov byte [ka_opnd], 1       ; ...but it IS an operand (ka_do_binop)
    mov al, KK_NOT
    call ka_tape_unary
    or byte [ka_dirty], 3
    ret

; --- ka_do_shift - unary 32-bit shift (BL=0 SHL 1, BL=1 SHR 1) in HEX mode ---
ka_do_shift:
    mov si, ka_cur
    mov di, ka_tmp
    call ka_vcopy
    or bl, bl
    jnz .shr
    shl word [ka_cur+KV_M], 1
    rcl word [ka_cur+KV_M+2], 1
    mov al, KK_SHL
    jmp short .done
.shr:
    shr word [ka_cur+KV_M+2], 1
    rcr word [ka_cur+KV_M], 1
    mov al, KK_SHR
.done:
    mov byte [ka_ent], 0
    mov byte [ka_opnd], 1       ; ...but it IS an operand (ka_do_binop)
    call ka_tape_unary
    or byte [ka_dirty], 3
    ret

; --- ka_do_binop - binary operator AL (KK_ADD..KK_XOR) -----------------------
ka_do_binop:
    mov bl, al                  ; BL = new op
    cmp byte [ka_op], 0
    je .start
    mov al, [ka_ent]
    or al, [ka_opnd]            ; ...nor took one from %, NOT, a shift or the tape
    jz .replace                 ; user changed mind on op before typing 2nd num
    ; Evaluate pending op first
    push bx
    call ka_eval_pending
    pop bx
    cmp byte [ka_err], 0
    jne .x
.start:
    mov si, ka_cur
    call ka_is_hex
    jnz .cp
    call ka_vnorm
.cp:
    mov di, ka_acc
    call ka_vcopy
.replace:
    mov [ka_op], bl
    mov byte [ka_ent], 0
    mov byte [ka_opnd], 0
    mov byte [ka_dot], 0
    mov byte [ka_hdig], 0
    or byte [ka_dirty], 1
.x:
    ret

; --- ka_do_eq - evaluate pending op or repeat last op ------------------------
ka_do_eq:
    cmp byte [ka_op], 0
    je .repeat
    ; Save repeat operand & op
    mov si, ka_cur
    mov di, ka_rep
    call ka_vcopy
    mov al, [ka_op]
    mov [ka_rop], al
    call ka_eval_pending
    mov byte [ka_op], 0
    mov byte [ka_ent], 0
    mov byte [ka_opnd], 0
    mov byte [ka_dot], 0
    mov byte [ka_hdig], 0
    ret
.repeat:
    cmp byte [ka_rop], 0
    je .x
    mov si, ka_cur
    mov di, ka_acc
    call ka_vcopy
    mov si, ka_rep
    mov di, ka_cur
    call ka_vcopy
    mov al, [ka_rop]
    mov [ka_op], al
    call ka_eval_pending
    mov byte [ka_op], 0
    mov byte [ka_ent], 0
    mov byte [ka_opnd], 0
    mov byte [ka_dot], 0
    mov byte [ka_hdig], 0
.x:
    ret

; --- ka_eval_pending - evaluate ka_acc [ka_op] ka_cur -> ka_cur + tape -------
ka_eval_pending:
    ; Save ka_acc (ka_t1) and ka_cur (ka_t2) for the tape line
    mov si, ka_acc
    mov di, ka_t1
    call ka_vcopy
    mov si, ka_cur
    mov di, ka_t2
    call ka_vcopy
    mov al, [ka_op]
    mov [ka_top], al

    call ka_is_hex
    jnz .hex
    ; --- DEC arithmetic ---
    mov si, ka_acc
    mov bx, ka_cur
    mov di, ka_tmp
    cmp al, KK_ADD
    je .d_add
    cmp al, KK_SUB
    je .d_sub
    cmp al, KK_MUL
    je .d_mul
    cmp al, KK_DIV
    je .d_div
    ret
.d_add:
    xor dl, dl
    call ka_dec_addsub
    jmp short .d_chk
.d_sub:
    mov dl, 1
    call ka_dec_addsub
    jmp short .d_chk
.d_mul:
    call ka_dec_mul
    jmp short .d_chk
.d_div:
    call ka_dec_div
.d_chk:
    jc .err
    mov si, ka_tmp
    mov di, ka_cur
    call ka_vcopy
    jmp short .tape

.hex:
    ; --- HEX 32-bit unsigned arithmetic & bitwise ---
    mov ax, [ka_acc+KV_M]
    mov dx, [ka_acc+KV_M+2]
    mov bx, [ka_cur+KV_M]
    mov cx, [ka_cur+KV_M+2]
    cmp byte [ka_op], KK_ADD
    je .h_add
    cmp byte [ka_op], KK_SUB
    je .h_sub
    cmp byte [ka_op], KK_MUL
    je .h_mul
    cmp byte [ka_op], KK_DIV
    je .h_div
    cmp byte [ka_op], KK_AND
    je .h_and
    cmp byte [ka_op], KK_OR
    je .h_or
    cmp byte [ka_op], KK_XOR
    je .h_xor
    ret
.h_add:
    add ax, bx
    adc dx, cx
    jmp short .h_st
.h_sub:
    sub ax, bx
    sbb dx, cx
    jmp short .h_st
.h_and:
    and ax, bx
    and dx, cx
    jmp short .h_st
.h_or:
    or ax, bx
    or dx, cx
    jmp short .h_st
.h_xor:
    xor ax, bx
    xor dx, cx
    jmp short .h_st
.h_mul:
    call ka_u32mul32            ; DX:AX = low 32 bits of (DX:AX) * (CX:BX)
    jmp short .h_st
.h_div:
    mov si, bx
    or si, cx
    jz .err                     ; divide by zero
    call ka_u32div32            ; DX:AX = (DX:AX) / (CX:BX)
.h_st:
    mov [ka_cur+KV_M], ax
    mov [ka_cur+KV_M+2], dx
    mov word [ka_cur+KV_D], 0
.tape:
    call ka_tape_bin
    or byte [ka_dirty], 3
    ret
.err:
    mov byte [ka_err], 1
    or byte [ka_dirty], 1
    ret

; =============================================================================
; 32-bit and 64-bit unsigned primitives
; =============================================================================

; ka_u32mul10 - DX:AX *= 10. Keeps BX, CX, SI, DI
ka_u32mul10:
    push bx
    push cx
    shl ax, 1
    rcl dx, 1                   ; *2
    mov bx, ax
    mov cx, dx
    shl ax, 1
    rcl dx, 1                   ; *4
    shl ax, 1
    rcl dx, 1                   ; *8
    add ax, bx
    adc dx, cx                  ; *10
    pop cx
    pop bx
    ret

; ka_u32div10 - DX:AX /= 10, remainder in BX. Keeps CX, SI, DI
ka_u32div10:
    push cx
    mov bx, ax                  ; save low
    mov ax, dx
    xor dx, dx
    mov cx, 10
    div cx                      ; AX = hi_q, DX = hi_r
    push ax
    mov ax, bx
    div cx                      ; AX = lo_q, DX = rem
    mov bx, dx
    pop dx                      ; DX:AX = quotient
    pop cx
    ret

; ka_u32mul32 - (DX:AX) * (CX:BX) -> low 32 bits in DX:AX
ka_u32mul32:
    push si
    push di
    mov si, ax                  ; a_lo
    mov di, dx                  ; a_hi
    mul bx                      ; DX:AX = a_lo * b_lo
    push ax
    push dx
    mov ax, si
    mul cx                      ; AX = low(a_lo * b_hi)
    pop dx
    add dx, ax
    mov si, dx                  ; SI = high word so far (MUL writes DX)
    mov ax, di
    mul bx                      ; AX = low(a_hi * b_lo)
    add si, ax
    mov dx, si
    pop ax
    pop di
    pop si
    ret

; ka_u32div32 - (DX:AX) / (CX:BX) -> quotient in DX:AX (unsigned 32-bit)
; Uses ka_q (dividend/quotient) and ka_q2 (remainder)
ka_u32div32:
    push bx
    push cx
    push si
    push di
    mov [ka_q], ax
    mov [ka_q+2], dx
    mov [ka_q3], bx             ; divisor
    mov [ka_q3+2], cx
    xor ax, ax
    mov [ka_q2], ax             ; rem = 0
    mov [ka_q2+2], ax
    mov cx, 32
.lp:
    shl word [ka_q], 1
    rcl word [ka_q+2], 1
    rcl word [ka_q2], 1
    rcl word [ka_q2+2], 1
    mov ax, [ka_q2]
    mov dx, [ka_q2+2]
    sub ax, [ka_q3]
    sbb dx, [ka_q3+2]
    jc .no
    mov [ka_q2], ax
    mov [ka_q2+2], dx
    or byte [ka_q], 1
.no:
    loop .lp
    mov ax, [ka_q]
    mov dx, [ka_q+2]
    pop di
    pop si
    pop cx
    pop bx
    ret

; --- 64-bit unsigned helpers (4 words little-endian at DS:DI) ----------------
ka_qzero:
    mov word [di+0], 0
    mov word [di+2], 0
    mov word [di+4], 0
    mov word [di+6], 0
    ret

; ka_qmul10 - q[DI] *= 10 (64-bit)
ka_qmul10:
    push ax
    push bx
    push cx
    push dx
    ; q * 2 -> save, then * 4 more, then add
    shl word [di+0], 1
    rcl word [di+2], 1
    rcl word [di+4], 1
    rcl word [di+6], 1
    mov ax, [di+0]
    mov bx, [di+2]
    mov cx, [di+4]
    mov dx, [di+6]
    shl word [di+0], 1
    rcl word [di+2], 1
    rcl word [di+4], 1
    rcl word [di+6], 1
    shl word [di+0], 1
    rcl word [di+2], 1
    rcl word [di+4], 1
    rcl word [di+6], 1
    add [di+0], ax
    adc [di+2], bx
    adc [di+4], cx
    adc [di+6], dx
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; ka_qdiv10 - q[DI] /= 10, remainder in DX
ka_qdiv10:
    push ax
    push cx
    mov cx, 10
    xor dx, dx
    mov ax, [di+6]
    div cx
    mov [di+6], ax
    mov ax, [di+4]
    div cx
    mov [di+4], ax
    mov ax, [di+2]
    div cx
    mov [di+2], ax
    mov ax, [di+0]
    div cx
    mov [di+0], ax
    pop cx
    pop ax
    ret

; ka_qadd1 - q[DI] += 1
ka_qadd1:
    add word [di+0], 1
    adc word [di+2], 0
    adc word [di+4], 0
    adc word [di+6], 0
    ret

; ka_qfits - CF = 0 if q[DI] <= KA_MAXM, CF = 1 if > KA_MAXM
ka_qfits:
    mov ax, [di+4]
    or ax, [di+6]
    jnz .big
    cmp word [di+2], (KA_MAXM >> 16)
    ja .big
    jb .ok
    cmp word [di+0], (KA_MAXM & 0xFFFF)
    ja .big
.ok:
    clc
    ret
.big:
    stc
    ret

; ka_qpack - pack 64-bit unsigned q[ka_q] with decimal places CL and sign BL
; into KV at DS:DI, dropping digits while > KA_MAXM or CL > KA_MAXD and
; rounding half-up ONCE, on the last digit dropped (never ...49 -> ...5 -> up).
; out: CF = 1 on overflow
ka_qpack:
    push bx
    mov bh, 0                   ; nothing dropped yet
    call ka_qpackr
    pop bx
    ret

; ka_qpackr - ka_qpack with BH = the digit to round on if none is dropped
; (ka_dec_div: 5 when its remainder is at least half the divisor, else 0)
ka_qpackr:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov si, di                  ; SI = destination KV
    mov di, ka_q
.shrink:
    cmp cl, KA_MAXD
    ja .round
    call ka_qfits
    jnc .fit
.round:
    or cl, cl
    jz .ovf                     ; integer part > 999,999,999 -> overflow
    call ka_qdiv10              ; DX = remainder 0..9
    dec cl
    mov bh, dl                  ; the last digit dropped decides the rounding
    jmp short .shrink
.fit:
    cmp bh, 5
    jb .store
    mov bh, 0
    call ka_qadd1
    call ka_qfits
    jc .round                   ; 999,999,999.5 carried to 10^9: drop its 0
.store:
    mov ax, [di+0]
    mov [si+KV_M], ax
    mov ax, [di+2]
    mov [si+KV_M+2], ax
    mov [si+KV_D], cl
    mov [si+KV_SGN], bl
    call ka_vnorm               ; SI = KV
    clc
    jmp short .x
.ovf:
    stc
.x:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; ka_vnorm - strip trailing fractional zeros from DEC KV at DS:SI; fix -0 -> +0
ka_vnorm:
    push ax
    push bx
    push dx
    mov ax, [si+KV_M]
    mov dx, [si+KV_M+2]
    or ax, dx
    jnz .nz
    mov word [si+KV_D], 0       ; dp=0, sgn=0
    jmp short .x
.nz:
    mov ax, [si+KV_M]           ; the OR left AX = lo | hi (2.50000000)
.lp:
    cmp byte [si+KV_D], 0
    je .x
    push ax
    push dx
    call ka_u32div10            ; BX = rem
    or bx, bx
    jnz .stop
    add sp, 4                   ; drop saved copy
    mov [si+KV_M], ax
    mov [si+KV_M+2], dx
    dec byte [si+KV_D]
    jmp short .lp
.stop:
    pop dx
    pop ax
.x:
    pop dx
    pop bx
    pop ax
    ret

; =============================================================================
; DEC arithmetic: addsub, mul, div (SPEC.md 65.2)
; in: SI = a, BX = b, DI = dst; (addsub: DL = 0 add, 1 sub)
; out: CF = 1 overflow / div0
; =============================================================================
ka_dec_addsub:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov [ka_dst], di
    ; Load a into ka_q, b into ka_q2
    mov di, ka_q
    call ka_qzero
    mov ax, [si+KV_M]
    mov [di], ax
    mov ax, [si+KV_M+2]
    mov [di+2], ax
    mov di, ka_q2
    call ka_qzero
    mov ax, [bx+KV_M]
    mov [di], ax
    mov ax, [bx+KV_M+2]
    mov [di+2], ax
    ; Effective sign of b: b.sgn XOR DL
    mov al, [si+KV_SGN]
    mov [ka_sa], al
    mov al, [bx+KV_SGN]
    xor al, dl
    mov [ka_sb], al
    ; Align decimal places to max(a.dp, b.dp)
    mov cl, [si+KV_D]
    mov ch, [bx+KV_D]
    cmp cl, ch
    je .aligned
    ja .scale_b
    ; scale a up by (ch - cl)
    mov al, ch
    sub al, cl
    mov cl, ch
    push cx
    mov cl, al
    xor ch, ch
    mov di, ka_q
.sa_lp:
    call ka_qmul10
    loop .sa_lp
    pop cx
    jmp short .aligned
.scale_b:
    mov al, cl
    sub al, ch
    push cx
    mov cl, al
    xor ch, ch
    mov di, ka_q2
.sb_lp:
    call ka_qmul10
    loop .sb_lp
    pop cx
.aligned:
    ; CL = common dp
    mov al, [ka_sa]
    cmp al, [ka_sb]
    jne .diff_sgn
    ; Same sign: ka_q += ka_q2, sign = ka_sa
    mov ax, [ka_q2+0]
    add [ka_q+0], ax
    mov ax, [ka_q2+2]
    adc [ka_q+2], ax
    mov ax, [ka_q2+4]
    adc [ka_q+4], ax
    mov ax, [ka_q2+6]
    adc [ka_q+6], ax
    mov bl, [ka_sa]
    jmp short .pack
.diff_sgn:
    ; Compare ka_q vs ka_q2 (64-bit)
    mov si, 6
.cmp_lp:
    mov ax, [ka_q+si]
    cmp ax, [ka_q2+si]
    ja .a_ge_b
    jb .b_gt_a
    sub si, 2
    jns .cmp_lp
.a_ge_b:
    mov ax, [ka_q2+0]
    sub [ka_q+0], ax
    mov ax, [ka_q2+2]
    sbb [ka_q+2], ax
    mov ax, [ka_q2+4]
    sbb [ka_q+4], ax
    mov ax, [ka_q2+6]
    sbb [ka_q+6], ax
    mov bl, [ka_sa]
    jmp short .pack
.b_gt_a:
    mov ax, [ka_q2+0]
    sub ax, [ka_q+0]
    mov [ka_q+0], ax
    mov ax, [ka_q2+2]
    sbb ax, [ka_q+2]
    mov [ka_q+2], ax
    mov ax, [ka_q2+4]
    sbb ax, [ka_q+4]
    mov [ka_q+4], ax
    mov ax, [ka_q2+6]
    sbb ax, [ka_q+6]
    mov [ka_q+6], ax
    mov bl, [ka_sb]
.pack:
    mov di, [ka_dst]
    call ka_qpack
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; ka_dec_mul - SI * BX -> DI (64-bit unsigned product)
ka_dec_mul:
    push cx
    mov ch, 0
    call ka_dec_mulx
    pop cx
    ret

; ka_dec_mulx - ka_dec_mul with CH more decimal places (ka_do_pct: 2, so
; a * b / 100 is one product and one rounding, never a 9-digit a * b first)
ka_dec_mulx:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov [ka_dst], di
    mov cl, [si+KV_D]
    add cl, [bx+KV_D]           ; total dp (0..16)
    add cl, ch                  ; ...+ CH (0..18)
    mov dl, [si+KV_SGN]
    xor dl, [bx+KV_SGN]
    mov [ka_sa], dl
    ; Full 32x32 -> 64-bit unsigned product into ka_q
    mov di, ka_q
    call ka_qzero
    ; a_lo * b_lo -> q[0..2]
    mov ax, [si+KV_M]
    mul word [bx+KV_M]
    mov [ka_q+0], ax
    mov [ka_q+2], dx
    ; a_lo * b_hi -> q[2..4]
    mov ax, [si+KV_M]
    mul word [bx+KV_M+2]
    add [ka_q+2], ax
    adc [ka_q+4], dx
    adc word [ka_q+6], 0
    ; a_hi * b_lo -> q[2..4]
    mov ax, [si+KV_M+2]
    mul word [bx+KV_M]
    add [ka_q+2], ax
    adc [ka_q+4], dx
    adc word [ka_q+6], 0
    ; a_hi * b_hi -> q[4..6]
    mov ax, [si+KV_M+2]
    mul word [bx+KV_M+2]
    add [ka_q+4], ax
    adc [ka_q+6], dx
    mov bl, [ka_sa]
    mov di, [ka_dst]
    call ka_qpack
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; ka_dec_div - SI / BX -> DI
; Scale numerator up by 10^(9 + b.dp - a.dp) clamped so quotient gets >= 9 sig
; digits, divide 64-bit by 32-bit, then pack/round via ka_qpack.
ka_dec_div:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov [ka_dst], di
    ; Check b == 0
    mov ax, [bx+KV_M]
    or ax, [bx+KV_M+2]
    jz .ovf
    ; Check a == 0
    mov ax, [si+KV_M]
    or ax, [si+KV_M+2]
    jnz .nz
    call ka_vzero
    clc
    jmp .x
.nz:
    mov dl, [si+KV_SGN]
    xor dl, [bx+KV_SGN]
    mov [ka_sa], dl
    ; Save divisor in ka_q3 (32-bit)
    mov ax, [bx+KV_M]
    mov [ka_q3+0], ax
    mov ax, [bx+KV_M+2]
    mov [ka_q3+2], ax
    ; Load numerator into ka_q (64-bit)
    mov di, ka_q
    call ka_qzero
    mov ax, [si+KV_M]
    mov [ka_q+0], ax
    mov ax, [si+KV_M+2]
    mov [ka_q+2], ax
    ; Multiply ka_q by 10 as many times as fits in 63 bits (<= 9 extra digits),
    ; tracking net decimal places = a.dp + extra - b.dp.
    ; First ensure extra >= b.dp so net dp >= 0; aim for net dp >= 9!
    mov al, [si+KV_D]
    sub al, [bx+KV_D]           ; signed net dp so far (-8..+8)
    cbw
    mov cx, ax                  ; CX = signed net dp
    ; Scale ka_q up while top word < 0x0CCC (so *10 cannot overflow 64 bits)
    ; and CX < 10 (enough precision for 9 digits + rounding digit)
.scale:
    cmp cx, 10
    jge .div64
    cmp word [ka_q+6], 0x0CCC
    jae .div64
    mov di, ka_q
    call ka_qmul10
    inc cx
    jmp short .scale
.div64:
    ; If net dp < 0 (e.g. huge numerator / tiny decimal), still divide first,
    ; then multiply quotient by 10^(-CX) after!
    push cx
    ; 64-bit ka_q / 32-bit ka_q3 -> quotient in ka_q, remainder in ka_q2 (32-bit)
    mov di, ka_q2
    call ka_qzero
    mov cx, 64
.dlp:
    shl word [ka_q+0], 1
    rcl word [ka_q+2], 1
    rcl word [ka_q+4], 1
    rcl word [ka_q+6], 1
    rcl word [ka_q2+0], 1
    rcl word [ka_q2+2], 1
    rcl word [ka_q2+4], 1       ; carry bit if rem reached 33 bits
    ; Compare rem (ka_q2[0..4]) >= divisor (ka_q3[0..2])
    cmp word [ka_q2+4], 0
    jne .sub_d
    mov ax, [ka_q2+0]
    mov dx, [ka_q2+2]
    sub ax, [ka_q3+0]
    sbb dx, [ka_q3+2]
    jc .dno
    mov [ka_q2+0], ax
    mov [ka_q2+2], dx
    or byte [ka_q+0], 1
    jmp short .dno
.sub_d:
    mov ax, [ka_q2+0]
    sub ax, [ka_q3+0]
    mov [ka_q2+0], ax
    mov ax, [ka_q2+2]
    sbb ax, [ka_q3+2]
    mov [ka_q2+2], ax
    sbb word [ka_q2+4], 0
    or byte [ka_q+0], 1
.dno:
    loop .dlp
    ; Half-up using remainder: if rem * 2 >= divisor, BH = 5 for ka_qpackr,
    ; which rounds on it only if it drops no digit of q (else on that digit)
    mov bh, 0
    shl word [ka_q2+0], 1
    rcl word [ka_q2+2], 1
    rcl word [ka_q2+4], 1
    cmp word [ka_q2+4], 0
    jne .rnd1
    mov ax, [ka_q2+2]
    cmp ax, [ka_q3+2]
    jb .nornd
    ja .rnd1
    mov ax, [ka_q2+0]
    cmp ax, [ka_q3+0]
    jb .nornd
.rnd1:
    mov bh, 5
.nornd:
    pop cx                      ; signed net dp
    cmp cx, 0
    jge .pack
    cmp bh, 5                   ; net dp < 0: round q now, before scaling it
    jb .fixneg
    mov bh, 0
    mov di, ka_q
    call ka_qadd1
    ; If net dp < 0, multiply quotient by 10 until dp == 0 (checking overflow)
.fixneg:
    cmp cx, 0
    jge .pack
    mov di, ka_q
    call ka_qfits
    jc .ovf
    call ka_qmul10
    inc cx
    jmp short .fixneg
.pack:
    mov bl, [ka_sa]
    mov di, [ka_dst]
    call ka_qpackr              ; BH = 5 if the remainder rounds up
    jmp short .x
.ovf:
    stc
.x:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; Formatting: value -> ASCII string, LCD 7-segment digit buffer, context line
; =============================================================================

; ka_fmt_val - format KV at DS:SI into DS:DI (NUL-terminated).
; in: AL = 0 DEC, 1 HEX; AH = 1 show trailing '.' if [ka_dot] and dp==0 (entry)
; out: DI -> NUL terminator; keeps AX, BX, CX, DX, SI
ka_fmt_val:
    push ax
    push bx
    push cx
    push dx
    push si
    or al, al
    jnz .hex
    ; --- Format DEC ---
    cmp byte [si+KV_SGN], 0
    je .d_pos
    mov byte [di], '-'
    inc di
.d_pos:
    ; Extract decimal digits into ka_frev (reversed)
    push ax
    mov ax, [si+KV_M]
    mov dx, [si+KV_M+2]
    mov cl, [si+KV_D]           ; required dp
    xor ch, ch                  ; digit count
    push di
    mov di, ka_frev
.d_lp:
    call ka_u32div10            ; BX = rem 0..9
    add bl, '0'
    mov [di], bl
    inc di
    inc ch
    mov bx, ax
    or bx, dx
    jnz .d_lp
    ; Pad with leading zeros if digit count <= dp (so 0.05 has '0', '0', '5')
.d_pad:
    cmp ch, cl
    ja .d_emit
    mov byte [di], '0'
    inc di
    inc ch
    jmp short .d_pad
.d_emit:
    ; ka_frev[0..ch-1] holds digits LSB first; emit MSB first, inserting '.'
    ; before the last CL digits.
    mov si, di                  ; past last digit
    pop di                      ; output pointer
    pop ax                      ; AH = trailing dot flag
.d_out:
    dec si
    cmp ch, cl
    jne .d_ch
    or cl, cl
    jz .d_ch
    mov byte [di], '.'
    inc di
.d_ch:
    mov bl, [si]
    mov [di], bl
    inc di
    dec ch
    jnz .d_out
    or cl, cl
    jnz .d_nul
    or ah, ah
    jz .d_nul
    cmp byte [ka_dot], 0
    je .d_nul
    mov byte [di], '.'
    inc di
.d_nul:
    mov byte [di], 0
    jmp short .done

.hex:
    ; --- Format HEX (uppercase, no leading zeros except "0") ---
    mov ax, [si+KV_M]
    mov dx, [si+KV_M+2]
    xor cx, cx
    push di
    mov di, ka_frev
.h_lp:
    mov bl, al
    and bl, 0x0F
    cmp bl, 10
    jb .h_d
    add bl, 'A' - 10
    jmp short .h_st
.h_d:
    add bl, '0'
.h_st:
    mov [di], bl
    inc di
    inc cx
    ; shift DX:AX right 4
    push cx
    mov cx, 4
.h_sh:
    shr dx, 1
    rcr ax, 1
    loop .h_sh
    pop cx
    mov bx, ax
    or bx, dx
    jnz .h_lp
    mov si, di
    pop di
.h_out:
    dec si
    mov bl, [si]
    mov [di], bl
    inc di
    loop .h_out
    mov byte [di], 0
.done:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; ka_op_str - AL = KK_ADD..KK_XOR -> SI = short NUL op string (1-3 chars)
ka_op_str:
    push bx
    mov bl, al
    sub bl, KK_ADD
    xor bh, bh
    shl bx, 1
    mov si, [ka_op_tab + bx]
    pop bx
    ret
ka_op_tab:  dw ka_os_add, ka_os_sub, ka_os_mul, ka_os_div
            dw ka_os_and, ka_os_or, ka_os_xor
ka_os_add:  db '+', 0
ka_os_sub:  db '-', 0
ka_os_mul:  db '_', 0           ; multiply glyph in 5x7 caps
ka_os_div:  db ']', 0           ; divide glyph in 5x7 caps
ka_os_and:  db '&', 0
ka_os_or:   db '|', 0
ka_os_xor:  db '^', 0

; ka_scopy - append NUL string DS:SI to DS:DI (leaves DI at NUL). Keeps AX,BX,CX
ka_scopy:
    push ax
.lp:
    lodsb
    mov [di], al
    or al, al
    jz .x
    inc di
    jmp short .lp
.x:
    pop ax
    ret

; ka_fmt_lcd - build the 10-slot 7-segment array [ka_dgts] (0..18) + decimal
; point slot [ka_dpt] (0..9, or 0FFh = none), and the status context [ka_ctx].
ka_fmt_lcd:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    ; Fill 10 slots with blank
    mov di, ka_dgts
    mov cx, 10
    mov al, KCART_D_BLANK
.clr:
    mov [di], al
    inc di
    loop .clr
    mov byte [ka_dpt], 0xFF

    cmp byte [ka_err], 0
    je .noerr
    mov byte [ka_dgts+7], 14    ; 'E'
    mov byte [ka_dgts+8], KCART_D_R
    mov byte [ka_dgts+9], KCART_D_R
    jmp short .ctx
.noerr:
    mov si, ka_cur
    mov di, ka_fstr
    mov al, 0
    call ka_is_hex
    jz .f_go
    mov al, 1
.f_go:
    mov ah, [ka_ent]            ; show trailing '.' while typing
    call ka_fmt_val             ; ka_fstr = NUL string, DI = end
    ; Walk backwards from DI-1 into ka_dgts[9..0]
    mov bx, 9
.walk:
    cmp di, ka_fstr
    jbe .ctx
    dec di
    mov al, [di]
    cmp al, '.'
    jne .notdot
    mov [ka_dpt], bl            ; decimal dot appears right after slot BL
    jmp short .walk
.notdot:
    call ka_ch2seg              ; AL -> 0..18
    mov [ka_dgts + bx], al
    or bx, bx
    jz .ctx
    dec bx
    jmp short .walk

.ctx:
    ; Build status context string in ka_ctx (pending op: "<acc> <op>")
    mov di, ka_ctx
    mov byte [di], 0
    mov al, [ka_op]
    or al, al
    jz .done
    mov si, ka_acc
    xor al, al
    call ka_is_hex
    jz .c_f
    mov al, 1
.c_f:
    xor ah, ah
    call ka_fmt_val
    mov byte [di], ' '
    inc di
    mov al, [ka_op]
    call ka_op_str
    call ka_scopy
.done:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; ka_ch2seg - ASCII AL -> 7-seg index (0..18)
ka_ch2seg:
    cmp al, '0'
    jb .sym
    cmp al, '9'
    ja .let
    sub al, '0'
    ret
.let:
    cmp al, 'A'
    jb .blank
    cmp al, 'F'
    ja .blank
    sub al, 'A' - 10
    ret
.sym:
    cmp al, '-'
    jne .blank
    mov al, KCART_D_MINUS
    ret
.blank:
    mov al, KCART_D_BLANK
    ret

; =============================================================================
; Running Paper Tape (KA_TAPE_N = 8 entries, newest at slot 0)
; =============================================================================
ka_tape_clear:
    mov byte [ka_tn], 0
    ret

; ka_tape_shift - make room at slot 0 (shifts 0..N-2 -> 1..N-1)
ka_tape_shift:
    push ax
    push cx
    push si
    push di
    push es
    push ds
    pop es
    mov si, ka_tape + (KA_TAPE_N - 2) * KT_SZ + KT_SZ - 2
    mov di, ka_tape + (KA_TAPE_N - 1) * KT_SZ + KT_SZ - 2
    mov cx, ((KA_TAPE_N - 1) * KT_SZ) / 2
    std
    rep movsw
    cld
    cmp byte [ka_tn], KA_TAPE_N
    jae .x
    inc byte [ka_tn]
.x:
    pop es
    pop di
    pop si
    pop cx
    pop ax
    ret

; ka_tape_store - copy formatted ka_tbuf (clamped to 21 chars, keeping RIGHT
; end if longer so "= <result>" stays visible) + ka_cur into tape slot 0.
ka_tape_store:
    push ax
    push cx
    push si
    push di
    call ka_tape_shift
    ; Measure length of ka_tbuf
    mov si, ka_tbuf
    xor cx, cx
.len:
    cmp byte [si], 0
    je .got
    inc si
    inc cx
    jmp short .len
.got:
    mov si, ka_tbuf
    cmp cx, 21
    jbe .cp
    sub cx, 21
    add si, cx                  ; keep the rightmost 21 chars
    mov cx, 21
.cp:
    mov di, ka_tape + KT_TXT
.clp:
    jcxz .nul
    lodsb
    mov [di], al
    inc di
    loop .clp
.nul:
    mov byte [di], 0
    mov si, ka_cur
    mov di, ka_tape + KT_VAL
    call ka_vcopy
    xor al, al
    call ka_is_hex
    jz .m
    mov al, 1
.m:
    mov [ka_tape + KT_HEX], al
    pop di
    pop si
    pop cx
    pop ax
    ret

; ka_tape_bin - format "<a> <op> <b>=<res>" from ka_t1, ka_top, ka_t2, ka_cur
ka_tape_bin:
    push ax
    push si
    push di
    xor al, al
    call ka_is_hex
    jz .f
    mov al, 1
.f:
    xor ah, ah
    mov di, ka_tbuf
    mov si, ka_t1
    call ka_fmt_val
    mov byte [di], ' '
    inc di
    push ax
    mov al, [ka_top]
    call ka_op_str
    call ka_scopy
    pop ax
    mov byte [di], ' '
    inc di
    mov si, ka_t2
    call ka_fmt_val
    mov byte [di], '='
    inc di
    mov si, ka_cur
    call ka_fmt_val
    call ka_tape_store
    pop di
    pop si
    pop ax
    ret

; ka_tape_unary - AL = KK_NOT / KK_SHL / KK_SHR; ka_tmp = old, ka_cur = new
ka_tape_unary:
    push ax
    push si
    push di
    mov di, ka_tbuf
    cmp al, KK_NOT
    jne .sh
    mov byte [di], '~'
    inc di
    mov si, ka_tmp
    mov ax, 1                   ; HEX
    call ka_fmt_val
    jmp short .eq
.sh:
    push ax
    mov si, ka_tmp
    mov ax, 1
    call ka_fmt_val
    pop ax
    mov si, ka_s_shl
    cmp al, KK_SHL
    je .put
    mov si, ka_s_shr
.put:
    call ka_scopy
.eq:
    mov byte [di], '='
    inc di
    mov si, ka_cur
    mov ax, 1
    call ka_fmt_val
    call ka_tape_store
    pop di
    pop si
    pop ax
    ret
ka_s_shl:   db '<<1', 0
ka_s_shr:   db '>>1', 0

; ka_tape_recall - AL = entry index (0 = newest .. [ka_tn]-1)
; Loads its value into ka_cur (switching mode if needed)
ka_tape_recall:
    push ax
    push bx
    push cx
    push si
    push di
    cmp al, [ka_tn]
    jae .x
    cmp byte [ka_err], 0        ; Err: start over first, as a typed digit
    je .rok                     ; does (ka_reset keeps AX)
    call ka_reset
.rok:
    xor ah, ah
    mov cl, 5                   ; * 32 (KT_SZ)
    shl ax, cl
    mov si, ax
    add si, ka_tape
    mov bl, [KAP + KAP_FLAGS]
    and bl, KAF_HEX             ; BL = current mode (0 or 1)
    push si
    add si, KT_VAL
    mov di, ka_cur
    call ka_vcopy
    pop si
    mov byte [ka_err], 0
    mov byte [ka_ent], 0
    mov byte [ka_opnd], 1       ; ...but it IS an operand (ka_do_binop)
    mov byte [ka_dot], 0
    mov byte [ka_hdig], 0
    mov al, [si + KT_HEX]
    cmp al, bl
    je .x
    xor byte [KAP + KAP_FLAGS], KAF_HEX
    mov al, bl
    call ka_setmode
.x:
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; Clipboard: OSAPI_CLIP_PUT / OSAPI_CLIP_GET (SPEC.md 55, 110.16.3)
; =============================================================================

; ka_copy - copy current value to system clipboard, toast result
ka_copy:
    push ax
    push cx
    push si
    push di
    push es
    cmp byte [ka_err], 0
    jne .x
    mov si, ka_cur
    mov di, ka_cbuf
    xor al, al
    call ka_is_hex
    jz .f
    mov al, 1
.f:
    xor ah, ah
    call ka_fmt_val             ; DI -> NUL
    mov cx, di
    sub cx, ka_cbuf
    push ds
    pop es
    mov si, ka_cbuf
    call OSAPI_CLIP_PUT
    mov si, ka_s_copied
    jnc .say
    mov si, ka_s_nocopy
.say:
    xor cx, cx
    call OSAPI_TOAST
.x:
    pop es
    pop di
    pop si
    pop cx
    pop ax
    ret

; ka_paste - read system clipboard and feed into current entry
; out: CF = 1 if changed (caller redraws LCD)
ka_paste:
    push ax
    push bx
    push cx
    push si
    push di
    push es
    push ds
    pop es
    mov di, ka_cbuf
    mov cx, 31
    call OSAPI_CLIP_GET
    jc .no0
    or cx, cx
    jnz .got
.no0:
    jmp .no
.got:
    cmp ax, cx                  ; AX = the clipboard's whole length: more
    jbe .fits                   ; than 31 bytes is no number this LCD holds,
    jmp .perr                   ; and its first 31 would be a different one
.fits:
    mov bx, cx
    mov byte [ka_cbuf + bx], 0
    mov si, ka_cbuf
    ; Skip leading whitespace
.ws:
    or cx, cx
    jz .no0
    mov al, [si]
    cmp al, ' '
    je .wskip
    cmp al, 9
    je .wskip
    jmp short .parse
.wskip:
    inc si
    dec cx
    jmp short .ws
.parse:
    call ka_is_hex
    jnz .phex
    ; --- Parse DEC: optional leading '-', digits, ',', '.' ---
    xor bl, bl                  ; BL = negative flag
    cmp byte [si], '-'
    jne .dpos
    mov bl, 1
    inc si
    dec cx
    jnz .dstart
    jmp .no
.dpos:
    cmp byte [si], '+'
    jne .dstart
    inc si
    dec cx
    jnz .dstart
    jmp .no
.dstart:
    ; Verify at least one digit or '.' before clobbering ka_cur
    mov al, [si]
    cmp al, '.'
    je .dgo
    cmp al, '0'
    jb .no
    cmp al, '9'
    ja .no
.dgo:
    cmp byte [ka_err], 0        ; Err: start over, as a typed digit does,
    je .dgo1                    ; not on the failed sum's pending operator
    call ka_reset
.dgo1:
    mov byte [ka_ent], 0
    mov byte [ka_dot], 0
    push bx                     ; save neg flag
.dlp:
    jcxz .ddone
    lodsb
    dec cx
    cmp al, ','
    je .dlp                     ; ignore thousands separator
    cmp al, '.'
    jne .ddig
    cmp byte [ka_dot], 0        ; a second '.' (192.168.1.1) is no number
    jne .dperr
    call ka_do_dot
    jmp short .dlp
.ddig:
    cmp al, '0'
    jb .ddone
    cmp al, '9'
    ja .ddone
    sub al, '0'
    cmp byte [ka_ent], 0        ; an integer digit ka_dig_dec would DROP
    je .dapp                    ; (1,000,000,000 is not 100,000,000) is Err;
    cmp byte [ka_dot], 0        ; past the '.' the 9th place on is dropped
    jne .dapp                   ; as typing drops it
    cmp word [ka_cur+KV_M+2], (KA_ENTMAX >> 16)
    ja .dperr
    jb .dapp
    cmp word [ka_cur+KV_M], (KA_ENTMAX & 0xFFFF)
    ja .dperr
.dapp:
    call ka_dig_dec
    jmp short .dlp
.dperr:
    pop bx
    jmp .perr
.ddone:
    pop bx
    or bl, bl
    jz .ok
    mov si, ka_cur
    call ka_viszero
    jc .ok
    mov byte [ka_cur+KV_SGN], 1
    jmp short .ok

.phex:
    ; --- Parse HEX: optional '0x'/'0X'/'$', then 0-9 A-F a-f ---
    cmp byte [si], '$'
    jne .p0x
    inc si
    dec cx
    jz .no
    jmp short .hchk
.p0x:
    cmp cx, 2
    jb .hchk
    cmp byte [si], '0'
    jne .hchk
    mov al, [si+1]
    or al, 0x20
    cmp al, 'x'
    jne .hchk
    add si, 2
    sub cx, 2
    jz .no
.hchk:
    mov al, [si]
    call ka_asc2hex
    jc .no
    cmp byte [ka_err], 0        ; Err: start over (as .dgo)
    je .hgo
    call ka_reset
.hgo:
    mov byte [ka_ent], 0
    mov byte [ka_hdig], 0
.hlp:
    jcxz .ok
    lodsb
    dec cx
    call ka_asc2hex
    jc .ok
    cmp byte [ka_ent], 0        ; a 9th digit ka_dig_hex would drop is Err
    je .happ
    test byte [ka_cur+KV_M+3], 0xF0
    jnz .perr
.happ:
    call ka_dig_hex
    jmp short .hlp
.perr:
    mov byte [ka_err], 1        ; the clipboard is not a number this LCD
    mov byte [ka_ent], 0        ; can hold: say so rather than load another
    mov byte [ka_dirty], 1
.ok:
    stc
    jmp short .x
.no:
    clc
.x:
    pop es
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

; ka_asc2hex - AL -> 0..15 (CF=0), or CF=1 if not a hex digit
ka_asc2hex:
    cmp al, '0'
    jb .bad
    cmp al, '9'
    jbe .num
    or al, 0x20
    cmp al, 'a'
    jb .bad
    cmp al, 'f'
    ja .bad
    sub al, 'a' - 10
    clc
    ret
.num:
    sub al, '0'
    clc
    ret
.bad:
    stc
    ret
