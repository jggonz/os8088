; =============================================================================
; os8088 - apps/flipper/ffk640p.inc - 640K's OWN HALF OF THE FRAME (FLIPPER-SPEC
; 75, 76): the props' walk, where a held ball is and whether it is drawn, and
; what its events light. Its words are ffk640w.inc's, its attract ffk640t.inc's.
; =============================================================================
%include "ffk640v.inc"
%include "ffk640c.inc"

; ffe_ride - (Event Horizon's: the ball on a drawn plunger)
ffe_ride:
%ifdef FF_TEST
    mov ax, [ffe_bcy]           ; (the line the camera was given, for its log)
    mov [ffe_bmy], ax
%endif
    ret

; -----------------------------------------------------------------------------
; ffk_where - WHERE THE BALL IS TO BE DRAWN, and whether: SI = a pair of dwords,
; [ffe_hide]. A loose ball, one on the bus and one a hold has stopped are
; drawn; at the keyboard, along a path (it is a signal in the copper), in the
; drive and lost it is not. The camera goes by the same place: a signal's own,
; so the view climbs with it, and for a lost ball the keyboard's
; -----------------------------------------------------------------------------
ffk_where:
    mov si, ffs_x
    mov ax, [ffs_state]
    mov byte [ffe_hide], 0
    cmp al, FFST_PLAY
    je .r
    cmp al, FFST_BUS
    je .r
    cmp al, FFST_FREEZE
    je .r
    mov byte [ffe_hide], 1
    cmp al, FFST_DRAINED
    jne .r
    mov si, ffo + FFO_WAIT
.r:
    ret

; ffe_held - NO BALL MOVES: held, but not on the bus. -> CL = 1; 2 on the bus while it
; keeps the ball for a VIDEO card's clip
ffe_held:
    xor cx, cx
    cmp byte [ffe_attr], 0      ; (attract: a view that pans is as good as one)
    jne .r
    cmp word [ffs_state], FFST_PLAY
    je .r
    cmp word [ffs_state], FFST_BUS
    je .bus
    inc cx
.r:
    ret
.bus:
    cmp word [ffs_bus_lock], cx
    je .r
    mov cl, 2
    ret

