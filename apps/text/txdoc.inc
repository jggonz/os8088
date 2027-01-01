; =============================================================================
; os8088 - apps/text/txdoc.inc - teXT's document (SPEC.md 153.5)
;
; A GAP BUFFER in one claim: the text is [0, t_gs) and [t_ge, t_cap), and the
; hole between them sits where the last edit was, so a run of typing moves no
; text at all. A line ends in one 13, here and on the clipboard (Note Pad's
; convention); CR LF is the file's.
;
; EVERY change goes through tx_repl, which is what keeps the counts, the undo
; log and the glass's own tables (tx_adjust) in step with the bytes.
; =============================================================================

TX_UKB0   equ 2                     ; the undo log's first claim, KB
TX_UMAX   equ 0xC000                ; ...and how large it grows before it starts
                                    ; forgetting its oldest entries
UR_POS    equ 0                     ; a record: where, how many bytes went, how
UR_DEL    equ 2                     ; many came, the bytes that went, those that
UR_INS    equ 4                     ; came, and its own length again at the end
UR_DATA   equ 6
UR_OVER   equ 8

%macro TXT_BSS 0
    TXV e_pos, 2                    ; the edit in hand
    TXV e_del, 2
    TXV e_ins, 2
    TXV e_so, 2                     ; its bytes: an offset, and the address of
    TXV e_sv, 2                     ; the word holding their segment (claims
    TXV e_nl, 1                     ; move) or 0 for our own
    TXV e_nolog, 1
    TXV e_w, 2
    TXV e_crs, 2
    TXV u_seg, 2
    TXV u_cap, 2
    TXV u_top, 2                    ; the end of the log
    TXV u_pos, 2                    ; where undo stands in it
    TXV u_save, 2                   ; where the file stands; NOROW = nowhere
    TXV u_rec, 2                    ; the record typing may still join...
    TXV u_next, 2                   ; ...and the place it must be at to
    TXV u_kind, 1                   ; 1 = typing, 2 = backspacing, 0 = neither
    TXV u_last, 1
    TXV u_lost, 1                   ; the undo it would have needed was refused
    TXV x_pad, 1
    TXV x_seg, 2                    ; a transient claim: staging
    TXV x_para, 2
%endmacro

; AX = paragraphs granted -> [t_cap] and AX = its bytes
tx_capset:
    cmp ax, TX_MAXPARA
    jbe .a
    mov ax, TX_MAXPARA
.a:
    push cx
    mov cl, 4
    shl ax, cl
    pop cx
    mov [t_cap], ax
    ret

; AL = byte BX of the text. Keeps the rest
tx_getb:
    push es
    push bx
    mov es, [t_seg]
    cmp bx, [t_gs]
    jb .a
    add bx, [t_gl]
.a:
    mov al, [es:bx]
    pop bx
    pop es
    ret

; up to CX bytes from offset SI -> tx_lb; out CX = how many, ES = ours
tx_fetch:
    push ds
    pop es
    mov di, tx_lb
    mov ax, [t_len]
    sub ax, si
    cmp cx, ax
    jbe .n
    mov cx, ax
.n:
    push cx
    mov bx, [t_gs]
    mov dx, [t_gl]
    push ds
    mov ds, [t_seg]
    sub bx, si                      ; BX = bytes before the gap
    jbe .hi
    cmp bx, cx
    jae .lo
    sub cx, bx
    xchg bx, cx
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    mov cx, bx
.hi:
    add si, dx
.lo:
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    pop ds
    pop cx
    ret

; SI = the start of the paragraph that byte SI is in
tx_parast:
    mov es, [t_seg]
    mov al, 13
    mov cx, si
    sub cx, [t_gs]
    jbe .low
    mov di, si
    add di, [t_gl]
    dec di
    std
    repne scasb
    cld
    je .hit
    mov si, [t_gs]
.low:
    mov cx, si
    jcxz .zero
    mov di, si
    dec di
    std
    repne scasb
    cld
    jne .zero
    lea si, [di+2]
    ret
.hit:
    lea si, [di+2]
    sub si, [t_gl]
    ret
.zero:
    xor si, si
    ret

; --- count over [SI, SI+CX) of the text: BP = words that start there, DX =
;     newlines ---------------------------------------------------------------------
tx_count:
    xor bp, bp
    xor dx, dx
    mov ax, [t_len]
    sub ax, si
    cmp cx, ax
    jbe .n
    mov cx, ax
.n:
    mov ah, 32                      ; AH = the character before
    or si, si
    jz .f
    push bx
    lea bx, [si-1]
    call tx_getb
    mov ah, al
    pop bx
.f:
    mov es, [t_seg]
    mov bx, [t_gs]
    sub bx, si
    jbe .hi
    cmp bx, cx
    jae .run
    sub cx, bx
    xchg bx, cx
    call .run
    mov cx, bx
.hi:
    add si, [t_gl]
.run:
    jcxz .r
.l:
    es lodsb
    cmp al, 32
    ja .ink
    cmp al, 13
    jne .s
    inc dx
.s:
    mov ah, al
    loop .l
.r:
    ret
.ink:
    cmp ah, 32
    ja .s
    inc bp
    jmp short .s

; --- put the gap at AX ----------------------------------------------------------
tx_gap:
    push ds
    mov cx, [t_gs]
    mov si, cx
    mov di, [t_ge]
    sub cx, ax
    je .r
    jb .up
    mov [t_gs], ax                  ; down: the text above AX goes to the far
    sub [t_ge], cx                  ; side
    mov ds, [t_seg]
    push ds
    pop es
    dec si
    dec di
    std
    rep movsb
    cld
    jmp short .r
.up:
    neg cx
    mov [t_gs], ax
    add [t_ge], cx
    mov ds, [t_seg]
    push ds
    pop es
    xchg si, di
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
.r:
    pop ds
    ret

; --- make the gap hold AX bytes; CF=1 refused ------------------------------------
tx_room:
    cmp ax, [t_gl]
    jbe .ok
    sub ax, [t_gl]
    add ax, [t_cap]
    jc .no
    add ax, 1024 + 15               ; a kilobyte to type into
    jc .max
    mov cl, 4
    shr ax, cl
    cmp ax, TX_MAXPARA
    jbe .p
.max:
    mov ax, TX_MAXPARA
.p:
    mov dx, [t_seg]
    mov bl, MEMP_REGROW
    call OSAPI_MEM_P
    jc .no
    mov [t_seg], dx
    mov bx, [t_cap]                 ; the text after the gap goes to the new end
    call tx_capset
    mov cx, bx
    sub cx, [t_ge]                  ; CX = its length
    mov si, bx
    dec si
    mov di, ax
    dec di
    sub ax, bx                      ; AX = the growth
    add [t_ge], ax
    add [t_gl], ax
    push ds
    mov ds, [t_seg]
    push ds
    pop es
    std
    rep movsb
    cld
    pop ds
    mov ax, [e_ins]
    cmp [t_gl], ax
    jb .no
.ok:
    clc
    ret
.no:
    stc
    ret

; ES:SI = the edit's own bytes
tx_src:
    mov si, [e_so]
    push bx
    mov bx, [e_sv]
    or bx, bx
    jz .own
    mov es, [bx]
    pop bx
    ret
.own:
    push ds
    pop es
    pop bx
    ret

; -----------------------------------------------------------------------------
; tx_repl - THE edit: at AX, CX bytes go and DX come, from [e_sv]:SI
; out: CF=1 refused (and said so), nothing changed. The caret ends after them
; -----------------------------------------------------------------------------
tx_repl:
    mov [e_pos], ax
    mov [e_del], cx
    mov [e_ins], dx
    mov [e_so], si
    or cx, dx
    jz .nop
    call tx_src                     ; newlines coming
    mov cx, dx
    xor dx, dx
    mov byte [e_nl], 0
    jcxz .c0
.cr:
    es lodsb
    cmp al, 13
    jne .c1
    inc dx
.c1:
    loop .cr
    cmp word [e_ins], 1
    jne .c0
    cmp word [e_del], 0
    jne .c0
    mov [e_nl], dl
.c0:
    mov [e_crs], dx
    mov ax, [t_len]                 ; the ceiling is what a SAVE writes, so a
    sub ax, [e_del]                 ; text that fits here always fits there.
    add ax, [e_ins]                 ; What is going is not counted as gone
    jc .big
    add ax, [t_crs]
    jc .big
    add ax, dx
    jc .big
    cmp ax, TX_MAXTEXT
    jbe .fits
    mov ax, [e_ins]                 ; (a delete is always allowed)
    or ax, ax
    jz .fits
.big:
    mov si, tx_e_big
    jmp short .say
.nop:
    clc
    ret
.nomem:
    mov si, tx_e_nomem
.say:
    call tx_toast
    stc
    ret
.fits:
    mov ax, [e_ins]
    call tx_room
    jc .nomem
    mov si, [e_pos]                 ; the counts, over the bytes that change and
    mov cx, [e_del]                 ; the one after them
    inc cx
    call tx_count
    mov [e_w], bp
    sub [t_crs], dx
    mov ax, [e_pos]
    call tx_gap
    call tx_log                     ; the bytes going are at [t_ge]
    mov ax, [e_del]
    add [t_ge], ax
    sub [t_len], ax
    call tx_src
    mov di, [t_gs]
    mov cx, [e_ins]
    add [t_gs], cx
    add [t_len], cx
    push ds
    mov ax, [t_seg]
    push es
    pop ds
    mov es, ax
    rep movsb
    pop ds
    mov ax, [t_ge]
    sub ax, [t_gs]
    mov [t_gl], ax
    mov si, [e_pos]
    mov cx, [e_ins]
    inc cx
    call tx_count
    add [t_crs], dx
    mov ax, [t_words]
    sub ax, [e_w]
    add ax, bp
    mov [t_words], ax
    mov byte [s_owed], 1
    mov word [p_st], NOROW
    mov ax, [e_pos]
    mov cx, [e_del]
    mov dx, [e_ins]
    push ax
    add ax, dx
    mov [t_cur], ax
    mov [t_anc], ax
    pop ax
    mov byte [t_retop], 0
    call tx_adjust
    cmp byte [t_retop], 0
    je .o
    mov si, [t_top]
    call tx_linest
    mov [t_top], si
.o:
    cmp byte [u_lost], 0
    je .k
    mov byte [u_lost], 0
    mov si, tx_e_undo
    call tx_toast
.k:
    clc
    ret

; =============================================================================
; Undo
; =============================================================================

; write the edit in hand to the log; the bytes that go are at [t_seg]:[t_ge]
tx_log:
    cmp byte [e_nolog], 0
    je .go
    ret
.go:
    mov ax, [u_pos]                 ; does it continue the last one?
    cmp ax, [u_top]
    jne .new
    cmp ax, [u_save]                ; (never across the place the file stands)
    je .new
    mov ax, [e_pos]
    mov bx, [e_ins]
    mov cx, [e_del]
    cmp byte [u_kind], 1
    jb .new
    ja .back
    cmp bx, 1                       ; typing: the next character, and a word and
    jne .new                        ; its spaces are one step
    or cx, cx
    jnz .new
    cmp ax, [u_next]
    jne .new
    call tx_src
    mov al, [es:si]
    cmp al, 13
    je .new
    cmp al, 32
    je .same
    cmp byte [u_last], 32
    je .new
.same:
    mov [u_last], al
    mov bx, [u_top]
    lea cx, [bx+1]
    cmp cx, [u_cap]
    ja .new
    mov es, [u_seg]
    mov dx, [es:bx-2]
    inc dx
    mov [es:bx-2], al
    mov [es:bx-1], dx
    mov bx, [u_rec]
    inc word [es:bx+UR_INS]
    inc word [u_next]
.grown:
    inc word [u_top]
    inc word [u_pos]
    ret
.back:
    or bx, bx                       ; backspacing: the character before
    jnz .new
    cmp cx, 1
    jne .new
    inc ax
    cmp ax, [u_next]
    jne .new
    mov bx, [u_top]
    lea cx, [bx+1]
    cmp cx, [u_cap]
    ja .new
    mov es, [u_seg]
    mov si, [u_rec]
    cmp word [es:si+UR_DEL], 64
    jae .new
    mov cx, bx                      ; the record opens by one at its front
    lea di, [si+UR_DATA]
    sub cx, di
    mov di, bx
    lea si, [bx-1]
    push ds
    push es
    pop ds
    std
    rep movsb
    cld
    pop ds
    mov bx, [t_ge]
    push es
    mov es, [t_seg]
    mov al, [es:bx]
    pop es
    mov si, [u_rec]
    mov [es:si+UR_DATA], al
    inc word [es:si+UR_DEL]
    dec word [es:si+UR_POS]
    mov bx, [u_top]
    inc word [es:bx-1]
    dec word [u_next]
    jmp short .grown

.new:
    mov ax, [u_pos]                 ; what was undone is gone
    mov [u_top], ax
    cmp ax, [u_save]
    jae .sv
    mov word [u_save], NOROW
.sv:
    mov ax, [e_del]
    add ax, [e_ins]
    jc .lose
    add ax, UR_OVER
    jc .lose
    push ax
    call tx_uroom
    pop ax
    jc .lose
    mov bx, [u_top]
    mov [u_rec], bx
    mov es, [u_seg]
    mov cx, [e_pos]
    mov [es:bx+UR_POS], cx
    mov cx, [e_del]
    mov [es:bx+UR_DEL], cx
    mov dx, [e_ins]
    mov [es:bx+UR_INS], dx
    lea di, [bx+UR_DATA]
    add bx, ax
    mov [es:bx-2], ax
    mov [u_top], bx
    mov [u_pos], bx
    push ds
    mov si, [t_ge]
    mov ds, [t_seg]
    rep movsb
    pop ds
    push es
    call tx_src
    mov ax, es
    pop es
    mov cx, dx
    push ds
    mov ds, ax
    rep movsb
    pop ds
    ; what may join it
    mov cx, [e_del]
    mov ax, [e_pos]
    xor bl, bl
    cmp dx, 1
    jne .nt
    cmp byte [es:di-1], 13
    je .kind
    push ax
    mov al, [es:di-1]
    mov [u_last], al
    pop ax
    inc ax
    inc bx
    jmp short .kind
.nt:
    or dx, dx
    jnz .kind
    cmp cx, 1
    jne .kind
    mov bl, 2
.kind:
    mov [u_kind], bl
    mov [u_next], ax
    ret
.lose:
    xor ax, ax                      ; an edit the log cannot hold: everything
    mov [u_top], ax                 ; before it is out of reach too
    mov [u_pos], ax
    mov [u_kind], al
    mov word [u_save], NOROW
    mov byte [u_lost], 1
    ret

; room for AX more bytes of log: grow, or forget the oldest. CF=1 neither
tx_uroom:
    mov cx, ax
.try:
    mov ax, [u_top]
    add ax, cx
    jc .drop
    cmp ax, [u_cap]
    jbe .ok
    cmp ax, TX_UMAX
    ja .drop
    push cx
    add ax, TX_UKB0 * 1024 + 15
    mov cl, 4
    shr ax, cl
    mov bl, MEMP_REGROW
    mov dx, [u_seg]
    or dx, dx
    jnz .mem
    mov bl, MEMP_CLAIM
.mem:
    xor cx, cx
    call OSAPI_MEM_P
    jc .full
    cmp ax, TX_MAXPARA
    jbe .cap
    mov ax, TX_MAXPARA
.cap:
    mov cl, 4
    shl ax, cl
    mov [u_cap], ax
    xchg dx, [u_seg]
    or dx, dx
    jnz .gr
    mov dx, [u_seg]
    mov ax, tx_reloc
    call OSAPI_MEM_MOVABLE
.gr:
    pop cx
    jmp short .try
.ok:
    clc
    ret
.full:
    pop cx
.drop:                              ; the oldest record goes
    cmp word [u_top], 0
    je .no
    mov es, [u_seg]
    mov si, [es:UR_DEL]
    add si, [es:UR_INS]
    add si, UR_OVER
    push cx
    mov cx, [u_top]
    sub cx, si
    mov [u_top], cx
    sub [u_pos], si
    mov ax, [u_save]
    cmp ax, NOROW
    je .ns
    sub ax, si
    jae .ss
    mov ax, NOROW
.ss:
    mov [u_save], ax
.ns:
    xor di, di
    push ds
    push es
    pop ds
    rep movsb
    pop ds
    pop cx
    jmp .try
.no:
    stc
    ret

tx_undo:
    mov bx, [u_pos]
    or bx, bx
    jz .r
    mov es, [u_seg]
    sub bx, [es:bx-2]
    push bx
    mov ax, [es:bx+UR_POS]
    mov cx, [es:bx+UR_INS]
    mov dx, [es:bx+UR_DEL]
    lea si, [bx+UR_DATA]
    call tx_replay
    pop bx
    jc .r
    mov [u_pos], bx
.r:
    ret
tx_redo:
    mov bx, [u_pos]
    cmp bx, [u_top]
    jae tx_undo.r
    mov es, [u_seg]
    mov ax, [es:bx+UR_POS]
    mov cx, [es:bx+UR_DEL]
    mov dx, [es:bx+UR_INS]
    lea si, [bx+UR_DATA]
    add si, cx
    add bx, cx
    add bx, dx
    add bx, UR_OVER
    push bx
    call tx_replay
    pop bx
    jc tx_undo.r
    mov [u_pos], bx
    ret
tx_replay:
    mov word [t_goal], NOROW
    mov word [e_sv], u_seg
    mov byte [u_kind], 0
    mov byte [e_nolog], 1
    call tx_repl
    mov byte [e_nolog], 0
    ret

; =============================================================================
; The clipboard
; =============================================================================
; CF=1 nothing was copied
tx_copy:
    call tx_selspan
    jcxz .no
    push cx
    mov bx, [t_gs]                  ; the gap out of its way
    cmp bx, ax
    jbe .ok
    mov dx, ax
    add dx, cx
    cmp bx, dx
    jae .ok
    push ax
    call tx_gap
    pop ax
.ok:
    mov si, ax
    cmp si, [t_gs]
    jb .lo
    add si, [t_gl]
.lo:
    pop cx
    mov es, [t_seg]
    call OSAPI_CLIP_PUT
    jc .big
    ret
.big:
    mov si, tx_e_clip
    call tx_toast
.no:
    stc
    ret

tx_paste:
    call OSAPI_CLIP_SIZE
    jc .none
    or ax, ax
    jz .none
    push ax
    call tx_stage
    pop cx
    jc .r
    mov es, [x_seg]
    xor di, di
    call OSAPI_CLIP_GET
    jc .drop
    xor si, si
    xor di, di
    call tx_fold
    mov dx, di
    call tx_selspan
    xor si, si
    mov word [e_sv], x_seg
    call tx_repl
    mov word [t_goal], NOROW
.drop:
    jmp tx_unstage
.none:
    mov si, tx_e_empty
    jmp tx_toast
.r:
    ret

; claim AX bytes at [x_seg]; CF=1 refused, and said so
tx_stage:
    add ax, 15
    rcr ax, 1
    mov cl, 3
    shr ax, cl
    mov bl, MEMP_CLAIM
    xor cx, cx
    call OSAPI_MEM_P
    jc .no
    mov [x_seg], dx
    mov [x_para], ax
    ret
.no:
    mov si, tx_e_nomem
    call tx_toast
    stc
    ret
tx_unstage:
    pushf
    mov dx, [x_seg]
    call OSAPI_MEM_FREE
    mov word [x_seg], 0
    popf
    ret

; fold CX bytes at ES:SI down to ES:DI (DI <= SI): any line ending is one 13,
; a tab stays, other controls go. Out DI = the end, DX = the 13s
tx_fold:
    xor ah, ah
    xor dx, dx
    jcxz .r
.l:
    es lodsb
    cmp al, 32
    jb .ctl
    cmp al, 127
    je .n
.k:
    stosb
.n:
    mov ah, al
    loop .l
.r:
    ret
.ctl:
    cmp al, 9
    je .k
    cmp al, 13
    je .nl
    cmp al, 10
    jne .n
    cmp ah, 13
    je .n
    mov al, 13
    inc dx
    stosb
    mov ah, 10
    loop .l
    ret
.nl:
    inc dx
    jmp short .k

; =============================================================================
; Files
; =============================================================================

; ES:SI = a name in the kernel's segment, DX:BL = its folder: this document is
; that file now - until tx_unadopt says the disk disagreed
tx_adopt:
    push es
    push si
    push ds
    pop es
    mov si, t_id
    mov di, t_idold
    mov cx, TX_IDSZ / 2
    rep movsw
    pop si
    pop es
    mov [t_dir], dx
    mov [t_drv], bl
    mov byte [t_dirok], 1
    mov di, t_name
    mov cx, 13
.c:
    es lodsb
    mov [di], al
    or al, al
    jz .r
    inc di
    loop .c
    mov byte [di], 0
.r:
    ret
tx_unadopt:
    push ds
    pop es
    mov si, t_idold
    mov di, t_id
    mov cx, TX_IDSZ / 2
    rep movsw
    ret

; the document this instance was launched to open; read once the window is up
tx_arg:
    push es
    call OSAPI_ARG_FILE
    jc .r
    mov ax, KERNEL_SEG
    mov es, ax
    call tx_adopt
    mov byte [t_argp], 1
.r:
    pop es
    ret

; stand in this document's folder; CF=1, AX = FERR_* could not
tx_goto:
    cmp byte [t_dirok], 0
    je .ok
    call OSAPI_FILE_HERE
    cmp dx, [t_dir]
    jne .mv
    cmp bl, [t_drv]
    je .ok
.mv:
    mov dx, [t_dir]
    mov bl, [t_drv]
    call OSAPI_FILE_GOTO_QM
    ret
.ok:
    clc
    ret

; --- read [t_name]. CF=1 refused: the text, and its name, are as they were ------
; Into a claim of its own, so a read that fails costs nothing
tx_load:
    call tx_goto
    jc .ferr
    xor bx, bx                      ; the size probe (SPEC.md 18.4.1)
    xor cx, cx
    xor dx, dx
    mov si, t_name
    call OSAPI_FILE_READ
    jnc .claim                      ; an empty file: AX = 0
    cmp ax, FERR_BIG
    jne .ferr
    cmp dx, TX_MAXTEXT / 1024 + 1
    ja .big
    mov ax, dx
    mov cl, 6
    shl ax, cl
.claim:
    add ax, 64 + 8                  ; a kilobyte to type into, and the unpacker's
    cmp ax, TX_MAXPARA              ; own few bytes
    jbe .c1
    mov ax, TX_MAXPARA
.c1:
    mov bl, MEMP_CLAIM
    xor cx, cx
    call OSAPI_MEM_P
    jc .nomem
    mov [x_seg], dx
    cmp ax, TX_MAXPARA
    jbe .c2
    mov ax, TX_MAXPARA
.c2:
    mov cl, 4
    shl ax, cl
    mov [x_para], ax                ; (its bytes)
    mov es, dx
    mov cx, ax
    xor dx, dx
    xor bx, bx
    mov si, t_name
    call OSAPI_FILE_READ
    jc .rerr
    mov cx, ax
    xor si, si
    xor di, di
    call tx_fold
    mov ax, di
    add ax, dx
    jc .rbig
    cmp ax, TX_MAXTEXT
    ja .rbig
    mov [t_crs], dx
    mov [t_len], di
    mov [t_gs], di
    mov ax, [x_para]
    mov [t_cap], ax
    mov [t_ge], ax
    sub ax, di
    mov [t_gl], ax
    xor dx, dx
    xchg dx, [x_seg]
    xchg dx, [t_seg]
    call OSAPI_MEM_FREE
    mov dx, [t_seg]
    mov ax, tx_reloc
    call OSAPI_MEM_MOVABLE
    call tx_fresh
    xor si, si
    mov cx, [t_len]
    call tx_count
    mov [t_words], bp
    jmp tx_named
.rbig:
    call tx_unstage
.big:
    mov si, tx_e_big
    jmp short .say
.nomem:
    mov si, tx_e_nomem
.say:
    call tx_toast
    jmp short .bad
.rerr:
    call tx_unstage
.ferr:
    call tx_ferr
.bad:
    call tx_unadopt
    stc
    ret

; this text IS the file [t_name]: the title says so. CF=0
tx_named:
    mov byte [t_named], 1
    mov ax, t_name
; AX = the title
tx_settitle:
    mov [t_title], ax
    mov byte [s_owed], 1
    mov bx, [t_win]
    call OSAPI_WM_TITLE
    clc
    ret

; a new text: no history
tx_fresh:
    xor ax, ax
    mov [u_top], ax
    mov [u_pos], ax
    mov [u_save], ax
    mov [u_kind], al
    ret

tx_new:
    xor ax, ax
    mov [t_len], ax
    mov [t_gs], ax
    mov [t_crs], ax
    mov [t_words], ax
    mov [t_named], al
    mov [t_dirok], al
    mov [t_name], al
    mov ax, [t_cap]
    mov [t_ge], ax
    mov [t_gl], ax
    call tx_fresh
    mov ax, tx_untitled
    jmp tx_settitle

; --- write [t_name]; CF=1 it is not on the disk -----------------------------------
tx_save:
    mov ax, [t_len]
    add ax, [t_crs]                 ; at most TX_MAXTEXT, by tx_repl's rule
    or ax, ax
    jnz .n
    inc ax
.n:
    call tx_stage
    jc .r
    call tx_goto
    jc .err
    mov ax, [t_len]                 ; the text in one piece
    call tx_gap
    mov es, [x_seg]
    mov cx, [t_len]
    xor si, si
    xor di, di
    push ds
    mov ds, [t_seg]
    jcxz .z
.l:
    lodsb
    stosb
    cmp al, 13
    jne .x
    mov al, 10
    stosb
.x:
    loop .l
.z:
    pop ds
    mov cx, di
    xor bx, bx
    xor dx, dx
    mov si, t_name
    call OSAPI_FILE_WRITE
    jc .err
    call tx_unstage
    mov ax, [u_pos]
    mov [u_save], ax
    jmp tx_named
.err:
    call tx_ferr
    call tx_unstage
    stc
.r:
    ret

; AX = FERR_*: say it in the kernel's words
tx_ferr:
    push cx
    push si
    push es
    call OSAPI_FERR_TEXT
    xor cx, cx
    call OSAPI_TOAST
    pop es
    pop si
    pop cx
    ret

; SI = a line of ours, as a toast
tx_toast:
    push cx
    push es
    push ds
    pop es
    xor cx, cx
    call OSAPI_TOAST
    pop es
    pop cx
    ret

; copy the NUL string at SI to DI, leaving DI on the NUL
tx_cpy:
    lodsb
    mov [di], al
    or al, al
    jz .r
    inc di
    jmp short tx_cpy
.r:
    ret
