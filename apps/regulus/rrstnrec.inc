; =============================================================================
; os8088 - apps/regulus/rrstnrec.inc - THE STATIONS' RUN RECORDS (REGULUS-SPEC
; 19.18.10, RR_ABI 83): what a run remembers of a station it has dealt with -
; the jump fuel bought there (it sells out) and RRFS_GREET (it has hailed the
; player) - in the RUN block's RRRN_STNS: RRSTR_N records of (db flags |
; node, db poi << 4 | lanes sold), filled from the first - and (RR_ABI 180,
; 24.9.1) each record's BOARD'S TAKEN ROWS, a nibble in RRRN_BMASK (record
; k: byte k >> 1, the low nibble k even), which moves with it. SHARED SOURCE,
; %included by each module that reads or writes a record (never a call
; between modules). It EQUALS tools/rrship.py's stnrec_get / stnrec_put.
; ES = STATE throughout; DS is not touched. Only in a run (RRSNF_RUN).
; =============================================================================

; sr_find - AL = a node (0..31), AH = a station's POI: CF=0 ES:DI -> its
; record; CF=1 none, ES:DI -> the first free record, or past the last (the
; table full). Keeps AX BX CX DX SI
sr_find:
    push cx
    push dx
    mov dl, ah
    mov cl, 4
    shl dl, cl
    mov dh, al
    or dh, RRFS_LIVE
    mov di, RRST_RUN + RRRN_STNS
    mov cx, RRSTR_N
.l:
    test byte [es:di], RRFS_LIVE
    jz .no
    mov ch, [es:di]
    and ch, RRFS_LIVE | RRFS_NODE
    cmp ch, dh
    jne .n
    mov ch, [es:di + 1]
    and ch, 0F0h
    cmp ch, dl
    je .y
.n:
    xor ch, ch
    inc di
    inc di
    loop .l
.no:
    stc
    jmp short .x
.y:
    clc
.x:
    pop dx
    pop cx
    ret

; sr_make - AL = a node, AH = a POI: ES:DI -> its record, made if it had
; none (RRFS_LIVE, nothing sold) - the table full, the OLDEST record with
; NOTHING SOLD dropped (REGULUS-SPEC 27.5: a station that sold jump fuel
; keeps its count while it can), else the oldest, the rest after it moved
; up (rrship.stnrec_put) - its taken-rows nibble dropped with it, the
; nibbles after it moved down one (24.9.1); a record made, its nibble 0.
; Keeps AX BX DX
sr_make:
    call sr_find
    jnc .x
    cmp di, RRST_RUN + RRRN_STNS + 2 * RRSTR_N
    jb .e
    push si
    push ds
    push es
    pop ds
    mov si, RRST_RUN + RRRN_STNS
    mov cx, RRSTR_N
.f:
    test byte [si + 1], 0Fh
    jz .d
    inc si
    inc si
    loop .f
    mov si, RRST_RUN + RRRN_STNS
.d:
    push bx                     ; (24.9.1) THE TAKEN ROWS: nibble d dropped,
    push dx                     ; the rest moved down one - byte i =
    push ax                     ; (word i >> 4), d odd: byte d >> 1's low
    lea bx, [si - (RRST_RUN + RRRN_STNS)]   ; nibble kept (the nibble past
    mov dl, 0                   ; the last, a field's, lands in the new
    shr bx, 1                   ; record's, cleared at .e)
    shr bx, 1
    jnc .m0
    mov dl, 0Fh
.m0:
    mov cl, 4
.m1:
    mov ax, [bx + RRST_RUN + RRRN_BMASK]
    mov ch, al
    shr ax, cl
    xor ch, al
    and ch, dl
    xor al, ch
    mov [bx + RRST_RUN + RRRN_BMASK], al
    mov dl, 0
    inc bx
    cmp bx, RRSTR_N / 2
    jb .m1
    pop ax
    pop dx
    pop bx
    mov di, si
    inc si
    inc si
    mov cx, RRST_RUN + RRRN_STNS + 2 * RRSTR_N
    sub cx, si
    cld
    rep movsb
    pop ds
    pop si
.e:
    push ax
    or al, RRFS_LIVE
    mov [es:di], al
    mov al, ah
    mov cl, 4
    shl al, cl
    mov [es:di + 1], al
    push di                     ; (24.9.1) its taken rows none
    sub di, RRST_RUN + RRRN_STNS
    mov al, 0F0h
    test di, 2
    jz .lo
    mov al, 0Fh
.lo:
    shr di, 1
    shr di, 1
    and [es:di + RRST_RUN + RRRN_BMASK], al
    pop di
    pop ax
.x:
    ret
