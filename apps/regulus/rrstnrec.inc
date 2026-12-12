; =============================================================================
; os8088 - apps/regulus/rrstnrec.inc - THE STATIONS' RUN RECORDS (REGULUS-SPEC
; 19.18.10, RR_ABI 83): what a run remembers of a station it has dealt with -
; the jump fuel bought there (it sells out) and RRFS_GREET (it has hailed the
; player) - in the RUN block's RRRN_STNS: RRSTR_N records of (db flags |
; node, db poi << 4 | lanes sold), filled from the first. SHARED SOURCE,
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
; up (rrship.stnrec_put). Keeps AX BX DX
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
    pop ax
.x:
    ret
