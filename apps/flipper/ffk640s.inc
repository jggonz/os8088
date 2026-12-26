; =============================================================================
; os8088 - apps/flipper/ffk640s.inc - WHAT 640K SOUNDS LIKE (FLIPPER-SPEC 88): which
; effect an event has, the noises no event makes, the song that is wanted and the
; fitting it plays in. The music and the map are k640/music's; this is
; k640/page/kpage.js's event() and step(), the page the owner has heard. The songs
; that EVENTS ask for once are the file's (FFC_MUSIC); what plays between is here.
; =============================================================================

; ffk_sfx - FFTH_SFX: event AH, argument AL; DX = its effect and priority. A family's
; (sfx.map's NAME+, NAME+7) is the argument's. Clobbers BX
ffk_sfx:
    test dh, 0C0h
    jz .one
    mov bl, al
    test dh, 40h
    jz .all
    and bl, 7
.all:
    add dl, bl
    and dh, 3Fh
    cmp ah, FFEV_PC             ; (the top of the captive ball's climb is one of a
    jne .r                      ; higher priority than the four below it)
    cmp al, 4
    jb .r
    inc dh
.r:
    ret
.one:
    cmp ah, FFEV_PART           ; A PART comes with what earned it: its own is heard
    je .part                    ; when that is over
    cmp ah, FFEV_LAUNCH         ; the first launch of a game: the POST's beep
    jne .r
    cmp word [ffs_clip], FFKC_POST
    jne .r
    mov bx, [ffe_l + FFL_SFX]
    mov dx, [bx + 2 * (FFEV_LAST + 1 + FFKE_POST)]
    ret
.part:
    mov [ffe_fxl], dl
    mov dl, 0FFh
    ret

; ffk_sound - FFTH_MUSWANT, once a frame: the song, the fitting, and the noises that no
; event makes. Clobbers all but DS
ffk_sound:
    ; A MESSAGE'S TIME RUNS IN EVERY IMAGE, looked at or not (FLIPPER-SPEC 105.1)
    cmp byte [ffkw_m + FFKW_PAGE], 0FFh
    je .s0
    mov ax, [ffs_t]
    cmp ax, [ffkw_t]            ; (the displays' part had time for its look)
    je .s0
    call ffkw_pageq
.s0:
    mov al, [ffkw_song]
    cmp al, [ffe_mwl]
    je .s1
    mov [ffe_mwl], al
    mov [ffe_mus + 1], al
.s1:
    mov al, [ffs_cards + 2 * FFKD_SOUND] ; (the tune is dressed by the SOUND card)
    mov [ffe_fit], al
    mov ah, [ffs_x + 1]         ; THE BUS: a tick for each eighth of it
    sub ah, 8
    and ah, 0E0h
    mov al, [ffs_state]
    xchg ah, [ffkw_oct]
    cmp ah, [ffkw_oct]
    je .s2
    cmp al, FFST_BUS
    jne .s2
    mov bx, 2 * FFKE_BUSSTEP
    call ffe_ownfx
.s2:
    mov al, [ffs_bug_i]         ; THE BUG moved, where it can be seen
    cmp al, [ffkw_bugi]
    je .s3
    mov [ffkw_bugi], al
    cmp word [ffs_bug_on], 0
    je .s3
    cmp word [ffs_state], FFST_PLAY
    jne .s3
    call ffk_bugpl              ; SI = its line
    sub si, [ffe_cam]
    jb .s3
    mov bx, [ffe_l + FFL_DESC]
    cmp si, [bx + FFP_VIEW]
    jae .s3
    mov bx, 2 * FFKE_BUGSTEP
    call ffe_ownfx
.s3:
    cmp byte [ffe_clip], FFKC_DISK - 1 ; THE DRIVE, on its clip's frames
    mov ax, 0
    jne .s4
    mov ax, [ffe_clipk]
    dec ax                      ; (it counts them from 1)
.s4:
    cmp al, [ffkw_clipk]
    je .s5
    mov [ffkw_clipk], al
    mov bx, 2 * FFKE_DISKSPIN
    cmp al, 5
    je .fx
    cmp al, 15
    ja .s5
    mov cl, al
    mov ax, 1010101110000000b   ; frames 7, 8, 9, 11, 13 and 15: the head steps
    shr ax, cl
    test al, 1
    jz .s5
    mov bx, 2 * FFKE_HEADSTEP
.fx:
    call ffe_ownfx
.s5:
    mov ax, [ffkw_bonn]         ; THE BONUS counts: a tick every eight, and the last
    mov cx, [ffkw_bonw]
    mov [ffkw_bonw], ax
    cmp ax, cx
    jbe .r
    cmp ax, [ffkw_lastkb]
    je .b
    xor cx, ax
    test cx, 0FFF8h
    jz .r
.b:
    mov bx, 2 * FFKE_BONUS
    jmp ffe_ownfx
.r:
    ret
