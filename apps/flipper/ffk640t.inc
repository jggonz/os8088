; =============================================================================
; os8088 - apps/flipper/ffk640t.inc - 640K'S ATTRACT (FLIPPER-SPEC 64.7; the rule is
; k640/ATTRACT.md): a PC left alone. The pan, the lamps' beat, the pages' turns and how
; a game is asked for are the engine's (ffattr.inc); here is what the show is made of.
;
; IT IS THE MODEL'S OWN STATE that is dressed up - reset, at the keyboard, with the
; cards of the leg - so the look, the runs awake, the slots' light, the bar that blinks,
; the H and the A that go down by themselves are what a game has them do, and need
; nothing here. Its clock is run by hand (no step is). The lamps alone are told:
; [ffk_lit] is the show's, and the chips'. IT IS RESET AGAIN AS THE VIEW LEAVES for a
; game, not when it arrives: a look is some seven images, twelve for the chips, and a
; game's first image is to have none of it (FFKA_WAIT; the engine waits it out).
; =============================================================================
FFKA_CHIP   equ 64              ; a lamp's number from here: a chip
FFKA_LEGS   equ 5               ; MONO, CGA, EGA, VGA, SCREEN SAVER
FFKA_WAIT   equ 16              ; images from the key to the game, at least

; ffka_begin - FFTH_ABEGIN: MONO
ffka_begin:
    FSW_BEGIN ffka_new, ffka_on, ffka_end
; ffka_look - leg AL: the state it is. ES = DS after. Clobbers AX, BX, CX, DI
ffka_look:
    mov [ffka_leg], al
    mov word [ffs_state], FFST_WAIT
    xor ah, ah
    xor bx, bx
    cmp al, FFKA_LEGS - 1
    jb .c
    dec ax
    mov bl, FFKP_SAVER
.c:
    mov [ffs_mode], bx
    mov [ffs_gate], ax          ; (the first DISK card opens the drive's door)
    mov di, ffs_cards
    mov cx, 5
    push ds
    pop es
    rep stosw
    ret

; ffka_new - all as a new game has it, and the song that plays goes on. ES = DS after
ffka_new:
    call ffp_reset
    call ffkw_new
    mov byte [ffkw_song], FFKM_ATTRACT
    mov byte [ffe_pdirty], 1
    ret

; ffka_target - FFTH_ATARGET: a game was asked for. AX = the line it begins at.
; Keeps BX, SI
ffka_target:
    FSW_TARGET ffka_new, ffka_on, FFKA_WAIT

; ffka_lamp - FFTH_ALAMP: lamp BX (FFKL_*; from FFKA_CHIP a chip) lit or dark, AL
ffka_lamp:
    cmp byte [ffka_on], 0
    je .r
    cmp bl, FFKL_FAN
    jae .chip
    mov [ffk_lit + bx], al
.r:
    ret
.chip:
    sub bl, FFKA_CHIP
    cmp bl, FFK_NCHIP
    jae .r
    push ax
    mov ax, bx
    call ffk_chipb
    pop cx
    or cl, cl
    jz .out
    or [ffs_drops + bx], al
    ret
.out:
    not al
    and [ffs_drops + bx], al
    ret

; ffka_image - ffe_props's, in attract: the clock, and the next leg's look when the view
; has come to an end. Clobbers all but DS; ES = DS
ffka_image:
    FSW_CLOCK ffka_at, .r
    cmp byte [ffka_on], 0
    je .r
    FSW_LEG ffka_end, ffka_leg, FFKA_LEGS, ffka_look, .r
.r:
    ret

ffka_pages: db FFWP_ATITLE, FFWP_ATKEY, FFWP_HIGH, FFWP_ATPLAY, FFWP_ATHELP
ffka_on:    db 0                ; the show is up (and not on its way out)
ffka_leg:   db 0
ffka_end:   db 0                ; the view stands at an end
    align 2, db 0
ffka_at:    dw 0                ; attract's clock as it was last seen
