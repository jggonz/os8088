; =============================================================================
; os8088 - apps/os88pinto.inc
;
; op_into - ONE lazy OP_SELF row, read and expanded INTO A SEGMENT THE CALLER
; NAMES. apps/os88pself.inc's op_self makes a claim of its own for every part
; it fetches; a package that was granted all its memory at launch (the parts
; standard's carve, SPEC.md 20.12.3) and loads its lazy parts into fixed
; regions of that grant wants the same read with NO claim at all - so that
; after launch it asks the kernel for no memory, and MEM_OWNER_MAX is not a
; limit on how many parts it has. Regulus Run's module slots are the first
; user (docs/REGULUS-SPEC.md 2; docs/plans/REGULUS-PLAN.md K2).
;
; `%include` it directly, after os88parts.inc. It names nothing but its
; arguments, the OP_R_* constants and two OSAPI cells - no op_* bss word.
;
; in:  DS:SI -> the row (OP_ROW bytes), DS:DI -> the file's NUL-terminated
;      name, AL = the stream's format (the table's OP_T_FMT), ES = the
;      destination segment, DX = its capacity in BYTES. The instance STANDS in
;      the file's folder (SPEC.md 19.2.1). UI task only (a read, SPEC.md 20.6
;      rule 7).
; out: CF=0, CX = the part's `len`, its bytes at ES:0 and the rest of the
;      capacity UNDEFINED (the read's tail is in it).
;      CF=1, AX = OPI_E_*: not had, and ES:0.. is undefined.
; clobbers: AX, BX, CX, DX, SI, DI, BP, flags. DS and ES kept.
;
; THE DESTINATION IS THE READ BUFFER, which is what makes this cost no memory:
; the packed stream is read R = roundup512(len - packed) bytes up the segment
; and expanded DOWN onto offset 0 (a stream ends in a raw tail and needs no
; in-place margin, SPEC.md 20.13.7) - op_self's arithmetic, in the caller's
; segment instead of a claim. So the capacity must cover
;
;         R + roundup512(slack + packed)   <=   len + 1,533
;
; and a caller sizes its region as the part's length plus 1,536.
;
; WHOLE SECTORS, not clusters (SPEC.md 18.4.4.2): kern_big's and kern_mega's
; OSAPI_FILE_READ_AT take a sector-multiple offset and capacity, so the head
; slack is under 512 bytes whatever the volume's cluster size - which is what
; lets a small fixed region be the buffer. kern_small's takes clusters and
; answers FERR_NAME here: this is not for a package that runs there.
;
; A PLAIN (not OP_COMP) row is read at offset 0 and moved down over its slack.
;
; HOSTILE DATA, as op_self treats it: every sum is carry-checked, a compressed
; row that does not get smaller is refused, the read must deliver the slack
; and the whole part, and OSAPI_DECOMP is bounded on both sides.
; =============================================================================
OPI_E_ROW       equ 1           ; the row is not one os88pkg.py writes
OPI_E_FIT       equ 2           ; the read does not fit the capacity
OPI_E_READ      equ 3           ; the file could not be read (or was short)
OPI_E_STREAM    equ 4           ; OSAPI_DECOMP refused the stream

op_into:
    push si                     ; [bp+4] the row
    push di                     ; [bp+2] the name
    push ax                     ; [bp+0] the format
    mov bp, sp
    mov ax, [si+OP_R_OFF]
    mov bx, ax
    mov cl, OP_GSH              ; `off` is in PARAGRAPHS (SPEC.md 20.12.2)
    shl ax, cl
    mov cl, 16 - OP_GSH
    shr bx, cl                  ; BX:AX = the part's byte offset
    mov di, ax
    and di, 511                 ; DI = the head slack...
    sub ax, di                  ; ...and the read starts on its sector
    push bx                     ; [bp-2]
    push ax                     ; [bp-4] the read's offset
    push di                     ; [bp-6] the slack
    xor bx, bx                  ; BX = R: 0 for a plain row
    mov ax, [si+OP_R_LEN]       ; ...which reads `len` bytes
    test byte [si+OP_R_FLAG], OP_COMP
    jz .size
    mov bx, ax
    mov ax, [si+OP_R_ZKB]       ; the PACKED length
    sub bx, ax                  ; len - packed, which os88pkg.py never lets be
    jbe .row                    ; <= 0: a row that says so is not ours
    add bx, 511
    jc .fit
    and bx, 0FE00h              ; BX = R, where the read lands
.size:
    or ax, ax
    jz .row
    add ax, di
    jc .fit
    mov di, ax                  ; DI = what must arrive: slack + the bytes
    add ax, 511
    jc .fit
    and ax, 0FE00h
    mov cx, ax                  ; CX = the read, in whole sectors
    add ax, bx                  ; R + the read: what the segment must hold
    jc .fit
    cmp dx, ax
    jb .fit
    mov si, [bp+2]
    mov ax, [bp-4]
    mov dx, [bp-2]
    call OSAPI_FILE_READ_AT     ; ES:BX, CX -> DX:AX delivered (< 64KB)
    jc .read
    cmp ax, di
    jb .read                    ; short: the file ends before the part does
    mov si, [bp+4]
    test byte [si+OP_R_FLAG], OP_COMP
    jz .plain
    mov cx, [si+OP_R_ZKB]
    mov dx, [si+OP_R_LEN]       ; BX:DX = the exact output, below
    add bx, [bp-6]              ; BX = the stream: R + the slack up the segment
    mov al, [bp+0]
    push ds
    push es
    pop ds
    mov si, bx                  ; DS:SI the stream, ES:0 its output
    xor bx, bx
    xor di, di
    call OSAPI_DECOMP
    pop ds
    jc .stream
    jmp short .had
.plain:
    mov cx, [si+OP_R_LEN]       ; down over the slack: the source is above
    push ds                     ; the destination, so forwards is safe
    push es
    pop ds
    mov si, [bp-6]
    xor di, di
    cld
    rep movsb
    pop ds
.had:
    mov si, [bp+4]
    mov cx, [si+OP_R_LEN]
    add sp, 6
    clc
    jmp short .out
.row:
    mov ax, OPI_E_ROW
    jmp short .no
.fit:
    mov ax, OPI_E_FIT
    jmp short .no
.read:
    mov ax, OPI_E_READ
    jmp short .no
.stream:
    mov ax, OPI_E_STREAM
.no:
    add sp, 6
    add sp, 2                   ; (the format: AX is the answer)
    stc
    jmp short .out2
.out:
    pop ax
.out2:
    pop di
    pop si
    ret
