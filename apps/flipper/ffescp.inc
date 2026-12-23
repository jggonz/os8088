; =============================================================================
; os8088 - apps/flipper/ffescp.inc - ESCAPEMENT's half of the frame: no prop yet;
; the VGA's runs told to go on (FLIPPER-SPEC 111).
; =============================================================================
ffe_props:
    test byte [ffe_k + FFK_FLAGS], FFKF_PAL
    jz .r                       ; (a CGA, a Hercules: no palette)
    xor al, al
    cmp byte [ffe_long], 0      ; (a long image steps no run)
    je .b
    mov al, FFPL_BUSY
.b:
    mov [ffz_pl + FFPL_NEW], al
    push ds
    pop es
    mov si, ffz_pl
    mov ax, FFVP_LOOK
    FFE_VCALL FFV_PAL
.r:
    ret

ffe_ride:
%ifdef FF_TEST
    mov ax, [ffe_bcy]           ; (the line the camera was given, for its log)
    mov [ffe_bmy], ax
%endif
    ret

ffz_where:                      ; -> SI = the ball's place, [ffe_hide]
    mov byte [ffe_hide], 0
    mov si, ffs_x
    test byte [ffe_k + FFK_FLAGS], FFKF_PAL
    jnz .r
    ; THE RING CARDS draw no ball further right than x = 307 (a stored row is six
    ; bytes, whole in the line: ff6845.inc), and the shaft bends out to 308
    mov ax, [ffs_x + 1]
    cmp ax, 308
    jb .r
    push ds
    pop es
    mov di, ffz_dr
    mov cx, 4
    rep movsw
    mov si, ffz_dr
    mov word [si + 1], 307
.r:
    ret

ffe_held:                       ; -> CL = 1: no ball moves
    xor cx, cx
    ret
