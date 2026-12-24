; =============================================================================
; os8088 - apps/flipper/ffescp.inc - ESCAPEMENT's half of the frame: no prop yet;
; the VGA's runs told to go on (FLIPPER-SPEC 111).
; =============================================================================
ffe_props:
    test byte [ffe_k + FFK_FLAGS], FFKF_PAL
    jnz .vga
    xor al, al                  ; a CGA's green, red and yellow, once (a Hercules's
    cmp al, [ffz_look]          ; module does nothing with it)
    je .r
    mov [ffz_look], al
    mov ah, FFV_CSET
    FFE_VCALL FFV_POSE
.r:
    ret
.vga:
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
    ret

ffe_ride:
%ifdef FF_TEST
    mov ax, [ffe_bcy]           ; (the line the camera was given, for its log)
    mov [ffe_bmy], ax
%endif
    ret

; ffz_where - WHERE THE BALL IS TO BE DRAWN, and whether: SI = a pair of dwords,
; [ffe_hide]. It is seen in the shaft, on the rail, thrown over the clock, going back; not
; in the music box, under the machine, or lost
ffz_where:
    mov si, ffs_x
    mov al, [ffs_state]
    cmp al, FFST_FREEZE
    jne .st
    mov al, [ffs_fz_st]
.st:
    mov ah, 1
    cmp al, FFST_BOX
    jne .nbox
    call ffzw_boxat             ; (the view goes to where the song is chosen)
    jmp short .hid
.nbox:
    cmp al, FFST_OVER
    je .hid
    cmp al, FFST_DRAINED
    je .hid
    cmp al, FFST_CARRY
    jne .seen
    cmp word [ffs_path], 0
    jne .hid
.seen:
    xor ah, ah
.hid:
    mov [ffe_hide], ah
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

ffe_held:                       ; -> CL = 1: no ball moves. Keeps AX (the engine has the
    xor cx, cx                  ; clip a step asked for in it), BX, DX
    cmp byte [ffe_attr], 0      ; (attract: a view that pans is as good as one)
    jne .r
    cmp word [ffs_state], FFST_PLAY
    je .r
    cmp word [ffs_state], FFST_RAIL
    je .r
    inc cx
.r:
    ret
