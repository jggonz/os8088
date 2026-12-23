; =============================================================================
; os8088 - apps/flipper/ffescp.inc - ESCAPEMENT's half of the frame: its props and lamps
; (ffescv.inc), where the ball is drawn and whether, whether it moves.
; =============================================================================
%include "ffescv.inc"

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
    je .hid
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
    ; A BALL THAT IS LOOSE is on the floor, and is drawn under the rail, her head and the
    ; roof of the cuckoo's house (FLIPPER-SPEC 114); one that rides, or is carried, is not
    ; under anything. (Nothing else reads the level: the table has one map, and
    ; ffz_loose, ffp_held put it back before the ball is moved)
    xor ah, ah
    cmp al, FFST_PLAY
    je .lev
    inc ah
.lev:
    mov [ffs_level], ah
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
    mov al, [ffs_state]
    cmp al, FFST_PLAY
    je .r
    cmp al, FFST_RAIL
    je .r
    inc cx
.r:
    ret
