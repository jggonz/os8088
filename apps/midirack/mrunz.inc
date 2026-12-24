; =============================================================================
; os8088 - apps/midirack/mrunz.inc
;
; The packed tables' expansion (SPEC.md 105.6.1): MIDIRack's first call at
; entry, Music Wire's at each MIDI load (SPEC.md 147.12). Adds the FM columns to
; what is there, so mrt_fmbank must be ZERO. MRT_ZTAIL follows it.
; =============================================================================

; mrt_unz - mrt_tl, mrt_amp, mrt_fn, mrt_fq and mrt_pow into their bss out of
;           mrt_z, then the FM bank and kit out of mrt_zc's columns (SPEC.md
;           105.6.1). mrt_z: per table a first value and step, then a two-bit code an
;           entry whose value less the bias is the step's change. The step is
;           a BYTE added with a carry into the value's high byte - exact for a
;           word table (steps 0..118) and for a byte table's low byte, whose
;           high is spilled onto the next entry and the next table's first.
;           tools/os88midi.py's unz() is this loop, and refuses a stream it
;           does not read back.
mrt_unz:
    push bp
    cld
    mov si, mrt_z
.tab:
    lodsw
    xchg ax, di                     ; DI = the table (0 ends the list)
    or di, di
    jz .done
    lodsw
    xchg ax, cx                     ; CX = its entries, a multiple of 4
    lodsw
    xchg ax, bx                     ; BX = the first
    lodsw
    xchg ax, dx                     ; DL = the first step, DH = the bias
    lodsb
    cbw
    xchg ax, bp                     ; BP = 1 or 2, the entry's bytes
.el:
    mov [di], bx
    add di, bp
    test cl, 3
    jnz .have
    lodsb                           ; four codes a byte, the low pair first
    mov ah, al
.have:
    mov al, ah
    and al, 3
    shr ah, 1
    shr ah, 1
    sub al, dh
    add dl, al                      ; the step moves
    add bl, dl                      ; ...and the value by it
    adc bh, 0
    loop .el
    jmp short .tab
.done:                              ; SI = mrt_zc, which MRT_ZTAIL puts right
.col:                               ; after the stream's end: the FM bank's
    lodsw                           ; columns, each byte the bss's own plus
    xchg ax, di                     ; the one BX before it (BX = 0: itself,
    or di, di                       ; still zero)
    jz .ret
    lodsw
    xchg ax, cx                     ; CL = the count, CH = the stride
    lodsb
    cbw
    xchg ax, bx
    mov al, ch
    cbw
    xchg ax, dx
    xor ch, ch
.b:
    lodsb
    add al, [di+bx]
    mov [di], al
    add di, dx
    loop .b
    jmp short .col
.ret:
    pop bp
    ret
