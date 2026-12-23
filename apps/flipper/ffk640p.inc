; =============================================================================
; os8088 - apps/flipper/ffk640p.inc - 640K's OWN HALF OF THE FRAME (FLIPPER-SPEC
; 75, 76). Included by ffeng.asm when FF_TABLE is 2, for what is Event Horizon's
; there: the props' walk, where a held ball is and whether it is drawn, the
; sound of its events, and - places kept, nothing in them yet - the displays,
; the music, attract mode and a clip's camera.
; =============================================================================
FFE_DLINEC  equ 3200            ; (ffeng.asm's: PIT counts a line may take...
FFE_ROT4    equ 73              ; ...and the status page's turn)
FFE_ROT6    equ 109
FFK_NCHIP   equ 24
FFK_STAND   equ 2               ; chips the refill stands up an image

; -----------------------------------------------------------------------------
; ffe_props - THE WALK, in every image: today the 24 chips. A chip's pose 0 is
; the plate, with the chip in it, and pose 1 its empty socket. One knocked out
; is told in the image it goes in - the ball is on it, and its box is composed
; with the ball's - and the refill stands two up an image, a wave across the
; board: 24 copies in one image were a frame and a half on the VGA. Two
; compares when nothing changed. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffe_props:
    mov byte [ffe_wcn], 0
    mov byte [ffe_btog], 0
    mov ax, [ffs_drops]
    mov dx, [ffs_drops + 2]
    cmp ax, [ffk_shown]
    jne .walk
    cmp dx, [ffk_shown + 2]
    jne .walk
.q:
    jmp ffe_queue
.walk:
    mov cx, FFK_STAND           ; CL = how many may still stand up
    xor si, si                  ; SI = the chip
.c:
    mov ax, si
    push cx
    call ffk_chipb              ; BX = its byte, AL = its bit
    pop cx
    mov ah, [ffs_drops + bx]
    xor ah, [ffk_shown + bx]
    test ah, al
    jz .n
    test [ffs_drops + bx], al
    mov ah, 1
    jz .set
    dec ah                      ; it stands again
    or cl, cl
    jz .n
    dec cl
.set:
    xor [ffk_shown + bx], al
    mov al, ah
    xor ah, ah
    mov bx, si
    shl bx, 1
    add bx, [ffk_schip]
    push cx
    call ffe_setpose
    pop cx
.n:
    inc si
    cmp si, FFK_NCHIP
    jb .c
    jmp ffe_queue

; ffk_setflip - flipper BX / 2 is to be shown in pose AX. The left, the right and
; the upper one are sprites 0 to 2; the middle one is EVERY sprite from 3 to the
; first chip - one, or on the VGA its slices (FLIPPER-SPEC 76.2). Preserves BX,
; SI
ffk_setflip:
    push bx
.s:
    push ax
    call ffe_setpose
    pop ax
    cmp bl, 2 * 3
    jb .r
    inc bx
    inc bx
    cmp bx, [ffk_schip]
    jb .s
.r:
    pop bx
    ret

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

; ffe_held - NO BALL MOVES: held, but not on the bus. -> CL = 1
ffe_held:
    xor cx, cx
    cmp word [ffs_state], FFST_PLAY
    je .r
    cmp word [ffs_state], FFST_BUS
    je .r
    inc cx
.r:
    ret

; -----------------------------------------------------------------------------
; ffe_sfxev - THE STEP'S EVENTS AS SOUND: each event's effect and priority from
; the table's FFC_SFX, the frame keeping the one of the highest priority (the
; later of two equal). Clobbers AX, BX, DX, SI
; -----------------------------------------------------------------------------
ffe_sfxev:
    xor si, si
.e:
    mov bl, [ffs_ev + si + 1]
    xor bh, bh
    cmp bl, FFEV_LAST
    ja .n
    shl bx, 1
    add bx, [ffe_l + FFL_SFX]
    mov dx, [bx]
    cmp dl, 0FFh
    je .n
    cmp dh, [ffe_sfx + 1]
    jb .n
    mov [ffe_sfx], dx
.n:
    inc si
    inc si
    cmp si, [ffs_nev]
    jb .e
    ret

; --- PLACES KEPT (FLIPPER-SPEC 78 says what each is to hold) ------------------------
ffe_display:                    ; the displays' director: the board is dark
    mov byte [ffe_dpend], 0
ffe_dline1:
ffe_dowe:
ffe_muswant:                    ; the music's fittings
ffa_code:                       ; attract mode: the game opens at the keyboard
ffa_keys:
ffa_input:
    ret
ffa_image:
    clc
    ret
ffe_cliptgt:                    ; a clip's camera: the ordinary one
    stc
    ret
ffa_init:                       ; FFE_INIT's: every chip is on the plate, and
    mov word [ffk_shown], 0FFFFh ; where their sprites begin
    mov word [ffk_shown + 2], FFK_ALLHI
    xor bx, bx
.c:
    cmp byte [ffe_kind + bx], FFJK_DROP
    je .d
    inc bx
    cmp bx, FFJ_MAXSPR - FFK_NCHIP
    jb .c
.d:
    shl bx, 1
    mov [ffk_schip], bx
    ret

ffk_shown:  dw 0FFFFh, FFK_ALLHI ; the chips as the glass has them
ffk_schip:  dw 0                ; 2 x the first chip's sprite
ffa_on:     db 0, 0             ; (attract is never on)
