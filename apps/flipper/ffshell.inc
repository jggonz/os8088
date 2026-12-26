; =============================================================================
; os8088 - apps/flipper/ffshell.inc - THE SHELL'S HALF IN THE SPINE
;
; The desktop window (FLIPPER-SPEC 57) is drawn by a part, ffshell.asm, that
; is here only while the window is: this is what stays. The window's
; callbacks, as thunks into that part; the block it reads its state from
; ([ff_sh], ffabi.inc FFSB_*); and every FILE and every CLAIM the window
; needs, because the spine makes all of those (FLIPPER-SPEC 5.1) - the tables
; found beside the package, a table's name and picture read off its file, the
; settings in SYSTEM\APPDATA (SPEC.md 19.9, apps/os88data.inc), what a launch
; wants made ready while the window stands (ff_ontimer), and the play: the
; launch, the score brought back, the window as it was.
;
; %included by flipper.asm, after its macros. Labels are ff_sh*, ff_cfg*.
; =============================================================================

FF_PSHELL   equ 4               ; the shell's row in the parts table
FF_SHMODES  equ (1 << FSXM_MODEX) | (1 << FSXM_CGA320) | (1 << FSXM_HERC)

; --- the window's callbacks: a thunk each. BP = the verb's vector; AX, CX, DX
; and SI are the callback's own and go to the verb as they came ---------------
ff_paint:
    cmp byte [ff_shon], 0
    je ff_shbare
    push bp
    mov bp, 4 * FFSH_PAINT
    xor ax, ax
    jmp short ff_shgo
ff_onkey:
    cmp byte [ff_shon], 0
    je ff_shwake
    push bp
    mov bp, 4 * FFSH_KEY
    jmp short ff_shgo
ff_onclick:
    cmp byte [ff_shon], 0
    je ff_shwake
    push bp
    mov bp, 4 * FFSH_CLICK
    jmp short ff_shgo
ff_ondrag:
    push bp
    mov bp, 4 * FFSH_DRAG
    jmp short ff_shgo
ff_onup:
    push bp
    mov bp, 4 * FFSH_UP
    jmp short ff_shgo
ff_about:
    push bp
    mov bp, 4 * FFSH_ABOUT
ff_shgo:
    mov byte [ff_tin], 1        ; (ff_ontimer: not now)
    push es
    push si
    call ff_shverb              ; AX = what the shell asks for (FFSA_*)
    call ff_shact
    pop si
    pop es
    pop bp
    ret

; ff_shbare - W_PAINT with the shell away: a game has just ended, the kernel
; has put the desktop back, and the shell's part is being read again (a read
; or three: about a second on a floppy). One line on the status line says so;
; the face follows it (ff_shplay)
ff_shbare:
    push si
    mov al, CWHITE              ; (the window is WF_OWNBG: its ground is ours)
    call OSAPI_SET_COLOR
    mov bx, si
    call OSAPI_WM_GEOM          ; CX, DX = the content's size
    mov di, dx
    call OSAPI_WM_CONTENT       ; AX, DX = its corner
    push ax
    push dx
    mov bx, dx
    add dx, di
    dec dx
    add cx, ax
    dec cx
    call OSAPI_GFX_FILL
    pop dx
    pop cx
    add cx, [ff_sh + FFSB_STX]
    add dx, [ff_sh + FFSB_STY]
    mov si, [ff_baremsg]
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    pop si
    ret

; ff_shverb - BP = a verb's vector, SI = the window, AX CX DX its arguments
; -> AX = FFSA_* (nothing, when the shell is not here: a launch is on)
ff_shverb:
    cmp byte [ff_shon], 0
    je .none
    push ds
    pop es
    mov di, ff_sh
    mov bx, [ff_wds]
    call far [ds:bp + ff_wv]    ; (BP's own segment is the stack's)
    ret
.none:
    xor ax, ax
    ret

; ff_shact - AX = the shell's answer, acted on. The shell's frame is gone
; from the stack by now, so the part may be dropped here
ff_shact:
    dec ax
    jnz .a1
    jmp ff_shplay
.a1:
    dec ax
    jz .sel
    dec ax
    jnz .rl
    or byte [ff_cfgdirty], 2    ; FFSA_SAVE
    jmp ff_cfgflush
.rl:
    dec ax
    jnz .r
    call ff_reload              ; FFSA_RELOAD
    call ff_shface
    cmp byte [ff_pre], FFPR_PIC ; (tables were listed: if it is the game's disk that
    jne .r                      ; is back, what waited for it is written, the face up)
    call ff_cfgflush
    mov al, FFPR_PIC
    jmp ff_shsoon
.r:
    ret
.sel:                           ; FFSA_SEL: the new table's picture
    mov al, FFPR_READY
    call ff_shsoon
ff_shnewp:
    call ff_shpic
    mov bp, 4 * FFSH_NEWPIC
    mov si, [ff_win]
    call ff_shverb
    mov al, 1                   ; it stands still from here
    jmp short ff_shsave

; -----------------------------------------------------------------------------
; WHAT IS DONE WHILE THE PLAYER LOOKS AT THE WINDOW (FLIPPER-SPEC 93.4). The
; window comes up with its picture still to be read, and Enter used to begin
; with seven seconds of the package's own parts. WC_ONTIMER takes one step a
; time ([ff_pre]): the picture; the three things of a launch that are no table's
; memory but the engine's - ff_engine, ff_video, ff_table; and last the settings,
; where a table's name is new (a write is a second and a half). A step is a second
; or two of the disk with the graphics lock held (the kernel's pointer goes on and
; its bar says what the disk is doing), so one begins only when the pointer has
; stood and no key or button has been touched since the last look and the window
; is in front, and none where the launch would be refused for memory. A press
; meanwhile waits for the step and no longer: ff_launch finds done what is done.
;
; WHOSE DISK (85.5): nobody pressed for these reads, and a hand may be at the drive.
; Each asks first - the game's disk for the package's parts, the table's for its
; code - of the disk itself (ff_afresh), and what comes is added up before it is used
; (ff_bg), so a disk changed under one leaves nothing ready and says nothing. After
; a press the parts are kept and only the table's are read; and none is until a
; press has listed a disk's tables, for the first says to change it
; -----------------------------------------------------------------------------
FFPR_PIC    equ 0
FFPR_READY  equ 1               ; ...the engine, + 1 the video module, + 2 the table
FFPR_CFG    equ 4
FFPR_DONE   equ 5
FFPR_LOOK   equ 7               ; ticks between two looks

; ff_shsave - AL = 0: the window may change while it is covered, so the kernel must not
; put its pixels back when it is raised (SPEC.md 11.96.1, 11.96.18: a picture that comes
; with the window wholly covered is not drawn, and the cache would stand). AL = any: it
; will not. Keeps everything but AH, BX
ff_shsave:
    mov ah, WFB_SAVEU
    mov bx, [ff_win]
    call OSAPI_WM_FLAG
    ret

; ff_shsoon - AL = the step to go on from. Keeps everything but AX, BX
ff_shsoon:
    mov [ff_pre], al
    mov byte [ff_tin], 1
    call ff_shsave              ; (FFPR_PIC is 0: a picture to come)
ff_sharm:
    mov ax, FFPR_LOOK
    mov bx, [ff_win]
    call OSAPI_WM_TIMER
    ret

ff_ontimer:
    push es
    push bp
    push si
    cmp byte [ff_shon], 0       ; (a launch is on: ff_shplay asks again)
    je .r
    mov al, [ff_pre]
    cmp al, FFPR_PIC
    je .now
    cmp al, FFPR_DONE
    jae .r
    call OSAPI_MOUSE            ; CX, DX = the pointer, AL = its buttons
    mov bl, [ff_tin]
    mov byte [ff_tin], 0
    or bl, al
    cmp cx, [ff_tmx]
    je .x
    mov bl, 1
.x:
    cmp dx, [ff_tmy]
    je .y
    mov bl, 1
.y:
    mov [ff_tmx], cx
    mov [ff_tmy], dx
    or bl, bl
    jnz .again
    call OSAPI_WM_TOP           ; (another program's window in front: its keys
    cmp bx, [ff_win]            ; are not made to wait for ours)
    jne .again
.now:
    mov al, [ff_pre]
    inc byte [ff_pre]
    mov ah, [ff_err]            ; (the last launch's answer is not ours to change)
    push ax
    mov byte [ff_bg], 1
    call ff_step
    mov byte [ff_bg], 0
    pop ax
    mov [ff_err], ah
.again:
    call ff_sharm
.r:
    pop si
    pop bp
    pop es
    ret

; ff_step - AL = the step. One that cannot be done leaves the launch what is left of
; them and goes on to the settings
ff_step:
    cmp al, FFPR_PIC
    jne .s1
    jmp ff_shnewp
.s1:
    cmp al, FFPR_CFG
    jne .s2
    jmp ff_cfgflush
.s2:
    push ax
    call ff_shselrec
    pop ax
    jc .stop
    cmp al, FFPR_READY
    jne .s3
    call ff_pick                ; which card; and whether it has the memory (the
    jc .stop                    ; launch will say so, with the figures)
    call ff_shtid
    cmp al, [ff_needt]
    jne .stop
    call ff_memory
    jb .stop
    cmp byte [ff_eng], 0
    jne .r
    call ff_home
    jc .lost
    call ff_engine
    jc .lost
    ret
.s3:
    cmp al, FFPR_READY + 1
    jne .s4
    cmp word [ff_kc], 0         ; (it is kept)
    jne .r
    mov al, [ff_card]
    cmp byte [ff_fetched], 0
    je .v
    cmp al, [ff_vcard]
    je .r
.v:
    call ff_home
    jc .lost
    call ff_video
    jc .lost
    ret
.s4:
    call ff_shtid
    cmp al, [ff_tabin]
    je .r
    call ff_engine              ; (here by now, or this is a machine with no room)
    jc .stop
    call ff_shselrec
    call ff_there1
    jc .lost
    call ff_table
    jc .lost
    call ff_shselrec            ; IS IT OURS? A disk changed as it was read may have
    push es                     ; another table where ours lay, whole and with its
    mov es, [ff_eds]            ; sums right: its name says
    mov di, [ff_ehead]
    add di, FFT_NAME
    lea si, [bx + FFYT_NAME]
    mov cx, 7
    cld
    repe cmpsw
    pop es
    je .r
    mov byte [ff_tabin], 0
    jmp short .lost
.r:
    ret
.lost:
    mov byte [ff_doubt], 1      ; (ff_still)
.stop:
    mov byte [ff_pre], FFPR_CFG
    ret

; ff_shselrec - the selected table: BX = its record, [ff_fname] its file. CF = 1: no
; table. Clobbers AX, CX, SI, DI
ff_shselrec:
    mov al, [ff_sh + FFSB_SEL]
    cmp al, [ff_sh + FFSB_NTAB]
    cmc
    jc .r
    call ff_shrec
    push es
    push ds
    pop es
    call ff_shfname
    pop es
    clc
.r:
    ret

; ff_shtid - AL = the selected table's record, its number + 1: what is ready, and whose
; best score the engine has, is known by it. Clobbers AH
ff_shtid:
    push si
    mov al, [ff_sh + FFSB_SEL]
    xor ah, ah
    mov si, ax
    mov al, [ff_sh + FFSB_TIDX + si]
    inc ax
    pop si
    ret

; ff_shneed - what a launch of the selected table takes ([ff_need]) and where its picture
; is ([FFY_PICE]): in hand, or as the settings kept them, or off its file's head. CF = 1:
; it would not be read. Clobbers all but BP
ff_shneed:
    call ff_shtid
    cmp al, [ff_needt]
    je .ok
    cmp al, [ff_sh + FFSB_CFG + FFY_PICR]
    jne .head
    mov [ff_needt], al
    mov ax, [ff_sh + FFSB_CFG + FFY_PICN]
    mov [ff_need], ax
    mov ax, [ff_sh + FFSB_CFG + FFY_PICN + 2]
    mov [ff_need + 2], ax
.ok:
    clc
    ret
.head:
    mov byte [ff_ptry], 1
    call ff_shhead              ; ES:SI = the head
    jc .r
    call ff_shtid
    call ff_shkeep
    clc
.r:
    ret

; ff_shkeep - ES:SI = a table's head, AL = its record's number + 1: what a launch of it
; takes and its picture's directory entry for this desktop (FFC_SHOT, the card
; FFSB_ART), into [ff_need] and the settings. Keeps BX, DX, SI, ES
ff_shkeep:
    push si
    push di
    mov [ff_needt], al
    xor ah, ah
    mov [ff_sh + FFSB_CFG + FFY_PICR], ax
    mov ax, [es:si + FFT_NEED]
    mov [ff_need], ax
    mov [ff_sh + FFSB_CFG + FFY_PICN], ax
    mov ax, [es:si + FFT_NEED + 2]
    mov [ff_need + 2], ax
    mov [ff_sh + FFSB_CFG + FFY_PICN + 2], ax
    mov byte [ff_sh + FFSB_CFG + FFY_PICE + FFD_ID], 0
    cmp byte [ff_sh + FFSB_AWAY], 0
    jne .aw
    or byte [ff_cfgdirty], 1
.aw:
    mov cx, [es:si + FFT_NCHUNK]
    cmp cx, (FFSH_HEADB - FFT_DIR) / FFD_SIZE
    jbe .n
    mov cx, (FFSH_HEADB - FFT_DIR) / FFD_SIZE
.n:
    jcxz .r
    add si, FFT_DIR
    mov al, FFC_SHOT
    mov ah, [ff_sh + FFSB_ART]
.e:
    cmp [es:si + FFD_ID], ax    ; (the id, and the card behind it)
    je .got
    add si, FFD_SIZE
    loop .e
    jmp short .r
.got:
    mov di, ff_sh + FFSB_CFG + FFY_PICE
    mov cx, FFD_SIZE / 2
.w:
    mov ax, [es:si]
    mov [di], ax
    inc si
    inc si
    inc di
    inc di
    loop .w
.r:
    pop di
    pop si
    ret

; -----------------------------------------------------------------------------
; ff_shplay - PLAY: the settings to where the game reads them, the launch, and
; the window again. The shell's part stays where a claim and the memory allow
; it (ff_claimp takes it for a launch that needs either: a Hercules's does);
; then ff_shback, in the bracket's last moments, has the face ready for the
; kernel's own repaint and there is nothing to read
; -----------------------------------------------------------------------------
ff_shplay:
    mov byte [ff_sh + FFSB_MSG], 0
    mov al, [ff_sh + FFSB_CFG + FFY_SND]
    mov [fs_mode], al
    mov al, [ff_sh + FFSB_CFG + FFY_MUS]
    xor al, 1
    mov [ff_nomus], al
    mov al, [ff_sh + FFSB_CFG + FFY_SET]
    mov ah, al                  ; (the high byte: the options, FFYO_*)
    and ax, (0F0h << 8) | FFS_FINE
    or ax, [ff_sh + FFSB_RATE]  ; (the ball's rate: the shell knows this machine)
    mov [ff_set], ax
    call ff_shselrec            ; the table selected: the file a launch reads
    jc .r
    call ff_shseln              ; (the one to open on: written after the game - a
                                ; write is a second and a half, and Enter wants the table)
    call ff_there               ; its disk is in: asked once a press was made
    mov byte [ff_err], FFERR_SWAP
    jc .away
    call ff_shneed              ; (known by now, but to an Enter before the picture)
    cmp byte [ff_moved], 0      ; A PART OF THE GAME THAT IS NOT HERE, and a disk without
    je .have                    ; it: that is said, and nothing begun
    mov al, [ff_fetched]
    or al, [ff_krow + FFKR_ROW]
    jz .part
    cmp byte [ff_eng], 0
    jne .have
.part:
    call ff_stand
    call ff_pkg
    mov al, FFSM_GAME
    jc .lack
.have:
    xor al, al                  ; (the score is another by the time it is seen again)
    call ff_shsave
    mov byte [ff_shon], 0       ; (its callbacks are nothing while a launch is on)
    mov byte [ff_shsaid], 0
    inc byte [ff_lnch]
    call ff_launch
    mov byte [ff_lnch], 0
    cmp byte [ff_shon], 0
    je .bare
    jmp short .back             ; (painted, with the desktop)
.bare:
    call ff_shback              ; the shell went, or no bracket ran
    cmp byte [ff_shon], 0
    jne .paint
    call ff_shagain
    jc .r                       ; (the window says what it waits for)
    mov word [ff_sh + FFSB_PICH], 0 ; (its picture went with it: ff_ontimer)
.paint:
    call ff_shface
.back:
    call ff_cfgflush            ; (a best score: written with the face up)
    mov al, FFPR_READY          ; what the next launch wants, by and by
    cmp word [ff_sh + FFSB_PICH], 0
    jne .soon
    mov al, FFPR_PIC            ; (Enter came before the picture)
.soon:
    jmp ff_shsoon
.lack:
    mov [ff_sh + FFSB_MSG], al
    mov byte [ff_err], FFERR_NONE
.away:
    call ff_shsays
; ff_shface - the face again, whole (the bar stood there, or another disk's tables)
ff_shface:
    mov bx, [ff_win]
    call OSAPI_WM_CLIP_SET
    jc .r
    mov bp, 4 * FFSH_PAINT
    mov si, [ff_win]
    call ff_shverb
.r:
    ret
ff_shplay.r equ ff_shface.r

; ff_shagain - the shell's part again: from what is kept, or off the disk in the drive, if
; that has a FLIPPER.O88 of the game's size where the game was or in its root (a launch
; short of memory gives up what is kept: ff_kshed). CF = 1: it would not come, and the
; window, bare, says what it waits for: a key or a press is ff_shwake
ff_shagain:
    cmp byte [ff_moved], 0
    je .get
    cmp byte [ff_krow + 8 + FFKR_ROW], 0
    jne .get
    mov word [op_clb], 0
    call ff_afresh
    mov dx, [ff_hdir]
.dir:
    push dx
    call ff_stand0
    jc .no
    call ff_pkg
.no:
    pop dx
    jnc .get
    or dx, dx
    mov dx, 0
    jnz .dir
    stc
    jmp short .got
.get:
    call ff_shfetch
.got:
    mov ax, ff_backmsg
    jnc .say
    mov ax, ff_askmsg
.say:
    mov [ff_baremsg], ax
    pushf
    cmp byte [ff_moved], 0
    je .stood
    call ff_stand               ; (back in the tables' folder)
.stood:
    popf
    jnc .r
    mov bx, [ff_win]
    call OSAPI_WM_CLIP_SET
    jc .r
    mov si, [ff_win]
    call ff_shbare
    stc
.r:
    ret

; ff_shwake - a key or a press on the bare window: it is tried again
ff_shwake:
    cmp byte [ff_lnch], 0
    jne .r
    push es
    push si
    push bp
    call ff_shplay.bare
    pop bp
    pop si
    pop es
.r:
    ret

; ff_shback - the launch is over, whatever its answer ([ff_err]): the score, the
; answer for the status line, and the shell's callbacks again if its part is
; still here. Once a launch
ff_shback:
    cmp byte [ff_shon], 0
    jne .r
    cmp byte [ff_shsaid], 0
    jne .on
    inc byte [ff_shsaid]
    call ff_shscore
    call ff_shsays
    call ff_kept
.on:
    mov al, [ff_shin]
    mov [ff_shon], al
.r:
    ret

; ff_shsays - [ff_err] as the status line has it
ff_shsays:
    mov bl, [ff_err]
    mov [ff_sh + FFSB_ERR], bl
    xor bh, bh
    shl bx, 1
    mov ax, [ff_errs + bx]
    mov [ff_sh + FFSB_EMSG], ax
    ret

; ff_shseln - the selected table's name into the settings, if it is not the
; one there. -> BX = its record. Clobbers AX, CX, SI, DI, ES
ff_shseln:
    mov al, [ff_sh + FFSB_SEL]
    call ff_shrec
    mov si, ff_sh + FFSB_CFG + FFY_SELN
    call ff_sheq8
    je .r
    cmp byte [ff_sh + FFSB_AWAY], 0 ; (another disk's: not remembered)
    jne .r
    mov di, si
    mov si, bx
    push ds
    pop es
    mov cx, 4
    rep movsw
    or byte [ff_cfgdirty], 1
.r:
    ret

; ff_shscore - a game is over: the device and the music as its N and U keys
; left them, the score it ended on, and the table's three best. The engine's
; header says where they are (FFE_SCOREP, FFE_HSP)
ff_shscore:
    mov al, [fs_mode]
    cmp al, [ff_sh + FFSB_CFG + FFY_SND]
    je .m
    mov [ff_sh + FFSB_CFG + FFY_SND], al
    or byte [ff_cfgdirty], 2
.m:
    mov al, [ff_nomus]
    xor al, 1
    cmp al, [ff_sh + FFSB_CFG + FFY_MUS]
    je .s
    mov [ff_sh + FFSB_CFG + FFY_MUS], al
    or byte [ff_cfgdirty], 2
.s:
    cmp byte [ff_err], FFERR_NONE ; (no bracket ran: no game)
    jne .r
    push es
    mov es, [ff_eds]
    push si
    mov si, [es:FFE_SCOREP]
    mov ax, [es:si]
    mov dx, [es:si + 2]
    pop si
    pop es
    mov [ff_sh + FFSB_LAST], ax
    mov [ff_sh + FFSB_LAST + 2], dx
    or byte [ff_sh + FFSB_FLAGS], FFSBF_PLAYED
    mov ah, 2
    jmp short ff_shthree        ; (and the three best, as the engine has them now)
.r:
    ret

; ff_shthree - the selected table's THREE BEST SCORES (FLIPPER-SPEC 95.3): AH = 0, its
; record's to the engine, before FFE_INIT; 2, the engine's to its record, and the
; settings are owed a write when one is another. Clobbers all but DS, ES
ff_shthree:
    push es
    push ax
    mov al, [ff_sh + FFSB_SEL]
    call ff_shrec
    add bx, FFYT_BEST           ; BX = the first four of the bytes; the rest are elsewhere
    call ff_shtid
    dec ax
    call ff_shhi
    mov dx, di
    mov es, [ff_eds]
    mov di, [es:FFE_HSP]
    pop ax
    or ah, ah
    jz .go
    mov si, di                  ; A GAME LEFT IN THE MIDDLE OF A NAME (Esc) may have the
    mov cx, 3                   ; ring's '<' where the letter would be: a space
.name:
    add si, 4
.let:
    cmp byte [es:si], '<'
    jne .l1
    mov byte [es:si], ' '
.l1:
    inc si
    inc ch
    cmp ch, 3
    jb .let
    mov ch, 0
    loop .name
.go:
    mov cx, FFE_HSLEN
.b:
    mov al, [bx]
    or ah, ah
    jnz .in
    mov [es:di], al
    jmp short .n
.in:
    cmp al, [es:di]
    je .n
    mov al, [es:di]
    mov [bx], al
    or [ff_cfgdirty], ah
.n:
    inc di
    inc bx
    cmp cl, FFE_HSLEN - 3
    jne .same
    mov bx, dx
.same:
    loop .b
    pop es
    ret
%if FFE_HSLEN != 4 + FFYH_SIZE || FFE_HSLEN != 3 * 7
 %error "the three best are a record's best and its 17 bytes"
%endif

; ff_shdline - inside the bracket, the first picture shown: the display's
; lines as the options have them (0: as the table has them for this card,
; which is how the module began). The module has one way in, the L key's
; (FFV_DCLIP 0FEh: the next way), so that is called as many times as it takes
ff_shdline:
    mov al, [ff_sh + FFSB_CFG + FFY_DLINE]
    dec al
    js .r                       ; the table's own
    cmp al, [ff_sh + FFSB_DMODES]
    jae .r                      ; (a setting made on another card)
    push es
    mov es, [ff_eds]
    mov si, [ff_link + FFL_DESC]
    sub al, [es:si + FFP_DMODE]
    pop es
    jae .n
    add al, [ff_sh + FFSB_DMODES]
.n:
    mov cl, al
    xor ch, ch
    jcxz .r
.l:
    push cx
    mov al, 0FEh
    FF_VCALL FFV_DCLIP
    pop cx
    loop .l
.r:
    ret

; -----------------------------------------------------------------------------
; ff_shopen - at the entry, before the window: the shell fetched, the screen
; measured for the window's size and for which picture it shows, the settings
; read, the tables found. CF = 1: the shell would not come (its toast said why)
; -----------------------------------------------------------------------------
ff_shopen:
    push ds
    pop es
    mov di, ff_sh
    mov cx, FFSB_SIZE
    xor al, al
    rep stosb
    call ff_shfetch
    jnc .here
    ret
.here:
    call OSAPI_VIDEO            ; AX = width, BX = lines, CX = the dock's
    mov si, FFSH_HT             ; first line, DH = bits a pixel
    mov dl, FFK_VGA
    cmp bx, 400
    jae .size
    mov byte [ff_shega], 1      ; (a 350-line colour desktop thins the picture)
    mov si, FFSH_HM
    cmp bx, 300
    jae .size
    mov si, FFSH_HS
.size:
    cmp dh, 4
    jae .art
    mov dl, FFK_HERC            ; one bit a pixel: by its lines
    cmp bx, 300
    jae .art
    mov dl, FFK_CGA
.art:
    mov [ff_sh + FFSB_ART], dl
    add si, TITLE_H + 2         ; the frame: centred, under the menu bar
    mov [ff_tpl + 6], si
    sub ax, FFSH_CW + 2
    jae .x
    xor ax, ax
.x:
    shr ax, 1
    mov [ff_tpl], ax
    sub cx, MBAR_H
    sub cx, si
    jae .y
    xor cx, cx
.y:
    shr cx, 1
    add cx, MBAR_H
    mov [ff_tpl + 2], cx
    xor bx, bx                  ; the card the game would run on here
    mov dx, FF_SHMODES
    call fsxw_pick
    mov bx, 02FFh               ; (none: Play is greyed, and says why)
    jc .card
    cmp dl, VID_MCGA
    je .card
    cmp dl, VID_EGA
    jne .nega
    or byte [ff_sh + FFSB_FLAGS], FFSBF_NOFINE
.nega:
    mov bl, FFK_VGA
    test ax, 1 << FSXM_MODEX
    jnz .card
    mov bl, FFK_CGA
    test ax, 1 << FSXM_CGA320
    jnz .card
    mov bx, 0300h | FFK_HERC    ; (three ways of writing the display's lines)
.card:
    mov [ff_sh + FFSB_CARD], bl
    mov [ff_sh + FFSB_DMODES], bh
    call ff_whose               ; (whose disk this is, for later)
    call ff_cfgload
    call ff_shlist
    clc
    ret

; ff_shlist - the tables of the folder we stand in, and the one last selected (or the
; first). Its picture, and a new name's write, are ff_ontimer's, with the window up
ff_shlist:
    xor ax, ax
    mov [ff_sh + FFSB_NTAB], ax ; (and FFSB_SEL)
    mov [ff_sh + FFSB_PICH], ax
    and byte [ff_sh + FFSB_FLAGS], ~FFSBF_PLAYED ; (the last score may be another disk's table's)
    mov [ff_needt], al
    call ff_shscan
    xor dl, dl                  ; the table last selected, if it is here
.sel:
    cmp dl, [ff_sh + FFSB_NTAB]
    jae .pic
    mov al, dl
    call ff_shrec
    mov si, ff_sh + FFSB_CFG + FFY_SELN
    call ff_sheq8
    je .is
    inc dl
    jmp short .sel
.is:
    mov [ff_sh + FFSB_SEL], dl
.pic:
    cmp byte [ff_sh + FFSB_NTAB], 0
    je .np
    call ff_shseln              ; (with the names' write, where there is one:
.np:                            ; ff_ontimer writes them at once)
    ret

; ff_shfetch - the shell's part, here and bound. CF = 1: not (a toast said)
ff_shfetch:
    mov al, FF_PSHELL
    call ff_fetch
    jc .r
    mov al, FF_PSHELL
    call ff_psum                ; (off whatever disk it came, once one was changed)
    jc .abi
    mov ax, FF_PSHELL | ('S' << 8)
    mov cl, FFSH_NVERB
    mov di, ff_wv
    call ff_bind
    jc .abi
    mov [ff_wds], bx
    push es
    mov es, bx
    mov ax, [es:FFSH_BUFP]
    mov [ff_wbuf], ax
    pop es
    mov byte [ff_shin], 1
    mov byte [ff_shon], 1
    clc
.r:
    ret
.abi:
    mov al, FF_PSHELL
    call ff_drop
    push es
    push ds
    pop es
    mov si, ff_t_abi
    xor cx, cx
    call OSAPI_TOAST
    pop es
    stc
    ret

; -----------------------------------------------------------------------------
; THE SETTINGS: SYSTEM\APPDATA\FLIPPER.CFG on the package's own volume. No
; folder, or a disk that will not be written: they stay in memory and nothing
; is said (SPEC.md 19.9)
; -----------------------------------------------------------------------------
ff_cfgload:
    push es
    call ff_cfglook
    cmp byte [ff_cfgwhy], FFCF_UNREAD
    jne .look
    call ff_cfglook             ; (once more: the scores are in it)
.look:
    mov [ff_cfgsum], dx
    cmp byte [ff_cfgwhy], 0
    jne .def
    mov cx, ax
    cmp ax, FFY_SIZE
    je .whole
    cmp ax, FFY_SIZE680         ; (older ones, with one score a table, of twenty tables
    je .whole                   ; and of eight: the rest of ours is empty)
    cmp ax, FFY_SIZE20
    je .whole
    cmp ax, FFY_SIZE8
    jne .def
.whole:
    cmp word [es:bx + FFY_MAGIC], 'FF'
    jne .def
    cmp word [es:bx + FFY_MAGIC + 2], 'Y' | (FFY_VER << 8)
    jne .def
    push ds
    mov si, bx
    mov di, ff_sh + FFSB_CFG
    shr cx, 1
    push es
    push ds
    pop es
    pop ds
    rep movsw
    pop ds
    pop es
    ret
.def:                           ; none, or not this version's: the defaults
    pop es
    push es
    push ds
    pop es
    mov di, ff_sh + FFSB_CFG
    mov cx, FFY_SIZE / 2
    xor ax, ax
    rep stosw
    mov word [ff_sh + FFSB_CFG + FFY_MAGIC], 'FF'
    mov word [ff_sh + FFSB_CFG + FFY_MAGIC + 2], 'Y' | (FFY_VER << 8)
    mov byte [ff_sh + FFSB_CFG + FFY_MUS], 1
    ; THE FINE SCROLL IS ON until the options say otherwise (the owner,
    ; 2026-12-23; FLIPPER-SPEC 65). The VGA has none: its box is greyed and
    ; its module does not read the bit
    mov byte [ff_sh + FFSB_CFG + FFY_SET], FFS_FINE
    pop es
    ret

; ff_cfgget - the settings' file as it is on the disk, into the end of the shell's
; buffer (a whole sector has room there, behind the biggest picture, which stays):
; ES:BX = it, AX = its bytes, DX = their words added (none: CF = 1, DX = 0)
ff_cfgget:
    mov es, [ff_wds]
    mov bx, [ff_wbuf]
    add bx, FFSH_BUFSZ - FFSH_HEADB
    mov si, ff_cfgname
    xor dx, dx
    mov cx, FFSH_HEADB
    call od_read                ; CF = 0: DX:AX = its bytes
    mov dx, 0
    jc .r
    push ax
    mov cx, ax
    mov dx, es
    call ff_sum0
    mov dx, ax
    pop ax
    clc
.r:
    ret

; ff_cfglook - ff_cfgget, and [ff_cfgwhy] = what came of it. A FILE THAT IS THERE AND WOULD
; NOT BE READ IS NEVER WRITTEN OVER (FLIPPER-SPEC 57.4): what is in memory is not what it has
ff_cfglook:
    call ff_cfgget
    mov byte [ff_cfgwhy], 0
    jnc .r
    inc byte [ff_cfgwhy]        ; FFCF_NONE
    cmp ax, FERR_NOENT
    je .r
    cmp ax, FERR_BIG            ; (more than the buffer: not ours)
    je .r
    inc byte [ff_cfgwhy]        ; FFCF_UNREAD
.r:
    ret
FFCF_NONE   equ 1               ; ...no such file
FFCF_UNREAD equ 2               ; ...one, and it cannot be read

; ff_cfgflush - the settings written, if they changed - and if the disk that is in
; the drive is the game's, asked of the disk itself (ff_home: a game or a step of
; ff_ontimer's may have left the motor on, and then the kernel answers for a disk
; that is gone): else they stay as they are, unwritten. A SCORE OR AN OPTION THE DISK WILL
; NOT TAKE (write protected, full, a CD) is said and stays owed; the rest is let go of
ff_cfgflush:
    cmp byte [ff_cfgdirty], 0
    je .r
    cmp byte [ff_sh + FFSB_AWAY], 0
    jne .r
    cmp byte [ff_cfgwhy], FFCF_UNREAD
    je .no
    call ff_home
    jc .r
    push es
    cmp byte [ff_cfgwhy], FFCF_NONE ; BEFORE THE FIRST WRITE where none was found it is
    jne .write                  ; looked for again: a folder that would not be read says
    cmp byte [ff_shin], 0       ; the same as one that has none (the buffer is the
    je .wait                    ; shell's: not without it)
    call ff_cfglook
    cmp byte [ff_cfgwhy], FFCF_NONE
    mov byte [ff_cfgwhy], 0
    je .write
    mov byte [ff_cfgwhy], FFCF_UNREAD
.wait:
    pop es
    cmp byte [ff_cfgwhy], FFCF_UNREAD
    je .no
    ret
.write:
    push ds
    pop es
    mov si, ff_cfgname
    mov bx, ff_sh + FFSB_CFG
    mov cx, FFY_SIZE
    mov di, ff_cfgst
    call od_write
    pop es
    mov ah, 0
    jnc .landed
.no:
    and byte [ff_cfgdirty], 2
    jz .r
    mov ah, FFSM_NOWR
    jmp short .say
.landed:
    mov byte [ff_cfgdirty], ah
    push ax
    mov dx, ds
    mov bx, ff_sh + FFSB_CFG
    mov cx, FFY_SIZE
    call ff_sum0
    mov [ff_cfgsum], ax
    pop ax
    cmp byte [ff_sh + FFSB_MSG], FFSM_NOWR
    jne .r                      ; (what it said is true no more)
.say:                           ; AH = the sentence
    cmp ah, [ff_sh + FFSB_MSG]
    je .r
    mov [ff_sh + FFSB_MSG], ah
    push es
    call ff_shface
    pop es
.r:
    ret

; -----------------------------------------------------------------------------
; THE TABLES: every *.FFT in the package's folder, by the kernel's own
; listing (OSAPI_FILE_FIND_SEQ: the directory is the one the launch has just
; read). A table whose name the settings already hold - the same file, the
; same size - costs no read; one seen for the first time has its head read
; for its name
; -----------------------------------------------------------------------------
ff_shscan:
    xor cx, cx
.next:
    push ds
    pop es
    mov di, ff_fnd
    xor al, al
    call OSAPI_FILE_FIND_SEQ    ; CX = where the next one is
    jc .done
    push cx
    cmp word [ff_fnd + 14], OSAPI_FT_DIR
    jae .skip
    call ff_shstem
    jc .skip
    call ff_shadd
.skip:
    pop cx
    cmp byte [ff_sh + FFSB_NTAB], FFSB_MAXTAB
    jb .next
.done:
    ret

; ff_shstem - the name found: [ff_stem] = its eight characters, space padded.
; CF = 1: it is not a .FFT
ff_shstem:
    mov si, ff_fnd
    mov di, ff_stem
    mov cx, 8
.c:
    lodsb
    cmp al, '.'
    je .dot
    or al, al
    jz .no
    jcxz .no
    mov [di], al
    inc di
    dec cx
    jmp short .c
.dot:
    jcxz .ext
.p:
    mov byte [di], ' '
    inc di
    loop .p
.ext:
    cmp word [si], 'FF'
    jne .no
    cmp word [si + 2], 'T'
    jne .no
    clc
    ret
.no:
    stc
    ret

; ff_shadd - the table [ff_stem], of the size found: its record in the
; settings (kept, taken free, or taken from a table that is not on this
; disk), its name, and its place in the list
ff_shadd:
    mov si, ff_stem
    mov bx, ff_sh + FFSB_CFG + FFY_TAB
    xor dl, dl
.f:
    call ff_sheq8
    je .have
    add bx, FFYT_SIZE
    inc dl
    cmp dl, FFY_NTAB
    jb .f
    xor dh, dh
.e0:
    mov bx, ff_sh + FFSB_CFG + FFY_TAB
    xor dl, dl
.e:
    cmp byte [bx], 0
    je .new
    call ff_shlisted
    jc .en
    or dh, dh                   ; (one with a score only when no other will do)
    jnz .new
    mov ax, [bx + FFYT_BEST]
    or ax, [bx + FFYT_BEST + 2]
    jz .new
.en:
    add bx, FFYT_SIZE
    inc dl
    cmp dl, FFY_NTAB
    jb .e
    inc dh
    cmp dh, 2
    jb .e0
    ret
.new:
    push ds
    pop es
    mov di, bx
    mov cx, FFYT_SIZE / 2
    xor ax, ax
    rep stosw
    mov al, dl
    call ff_shhi                ; (and its other scores)
    mov cx, FFYH_SIZE
    xor ax, ax
    rep stosb
    mov di, bx
    mov cx, 4
    rep movsw                   ; (SI = the stem)
    jmp short .name
.have:
    push bx
    add bx, FFYT_FSIZE
    call ff_szeq
    pop bx
    je .list
.name:
    mov ax, [ff_fnd + 18]
    mov [bx + FFYT_FSIZE], ax
    mov ax, [ff_fnd + 20]
    mov [bx + FFYT_FSIZE + 2], ax
    or byte [ff_cfgdirty], 1
    mov al, dl
    inc ax
    cmp al, [ff_sh + FFSB_CFG + FFY_PICR]
    jne .np
    mov byte [ff_sh + FFSB_CFG + FFY_PICR], 0
.np:
    push dx
    call ff_shfname
    call ff_shhead              ; ES:SI = its head
    pop dx
    jc .bad
    cmp byte [ff_sh + FFSB_NTAB], 0 ; (the first listed, which the window will show
    jne .nk                     ; as a rule: its head is not read twice)
    mov al, dl
    inc ax
    call ff_shkeep
.nk:
    push ds
    push es
    pop ds
    pop es
    lea di, [bx + FFYT_NAME]
    add si, FFT_NAME
    mov cx, 15
    rep movsb
    xor al, al
    stosb
    push es
    pop ds
.list:
    mov al, [ff_sh + FFSB_NTAB]
    xor ah, ah
    mov si, ax
    mov [ff_sh + FFSB_TIDX + si], dl
    inc byte [ff_sh + FFSB_NTAB]
    ret
.bad:                           ; not a table this build reads: free again,
    mov byte [ff_sh + FFSB_MSG], FFSM_BAD ; unless the one it is named after has a
    mov ax, [bx + FFYT_BEST]    ; score
    or ax, [bx + FFYT_BEST + 2]
    jnz .bk
    mov [bx], al
.bk:
    mov word [bx + FFYT_FSIZE + 2], 0FFFFh ; (never taken for it by its size)
    ret

; ff_sheq8 - ZF = 1: the eight bytes at BX are those at SI. Keeps everything
ff_sheq8:
    push si
    push di
    push cx
    push es
    push ds
    pop es
    mov di, bx
    mov cx, 4
    repe cmpsw
    pop es
    pop cx
    pop di
    pop si
    ret

; ff_shlisted - CF = 1: record DL is a table already in the list. Keeps all
ff_shlisted:
    push si
    push cx
    mov cl, [ff_sh + FFSB_NTAB]
    xor ch, ch
    mov si, ff_sh + FFSB_TIDX
    jcxz .no
.l:
    cmp [si], dl
    je .yes
    inc si
    loop .l
.no:
    clc
    jmp short .r
.yes:
    stc
.r:
    pop cx
    pop si
    ret

; ff_shrec - AL = a listed table -> BX = its record. Clobbers AX, SI
ff_shrec:
    xor ah, ah
    mov si, ax
    mov al, [ff_sh + FFSB_TIDX + si]
    mov ah, FFYT_SIZE
    mul ah
    add ax, ff_sh + FFSB_CFG + FFY_TAB
    mov bx, ax
    ret

; ff_shhi - AL = a record's number: DI = the rest of its three best (FFY_HI). Clobbers AX
ff_shhi:
    mov ah, FFYH_SIZE
    mul ah
    add ax, ff_sh + FFSB_CFG + FFY_HI
    mov di, ax
    ret

; ff_shfname - BX = a record: [ff_fname] = its file's name, the one a launch
; reads. Keeps BX
ff_shfname:
    mov si, bx
    mov di, ff_fname
    mov cx, 8
.c:
    lodsb
    cmp al, ' '
    je .e
    mov [di], al
    inc di
    loop .c
.e:
    mov word [di], '.F'
    mov word [di + 2], 'FT'
    mov byte [di + 4], 0
    ret

; ff_shread - DX:AX = where in [ff_fname]'s file, CX = bytes (whole
; clusters), BX = where in the shell's buffer. The launch's own cursor,
; pointed afresh: a launch points it again at its first read (ff_load)
; -> CF = 0, AX = the bytes delivered. Clobbers BX, CX, DX, SI, DI
ff_shread:
    mov si, ff_fname
    mov di, [ff_wds]
; ff_rdat - the same of file SI, to DI:BX (whole sectors). Keeps SI
ff_rdat:
    push es
    push bx
    push cx
    push di
    push ax
    push ds
    pop es
    mov di, ff_cur
    mov cx, FSEQ_SIZE / 2
    xor ax, ax
    rep stosw
    pop word [ff_cur + FSEQ_OFF]
    mov [ff_cur + FSEQ_OFF + 2], dx
    pop dx
    pop cx
    pop bx
    push si
    mov di, ff_cur
    call OSAPI_FILE_READ_SEQ
    pop si
    pop es
    ret

; ff_shhead - [ff_fname]'s first FFSH_HEADB bytes, into the shell's buffer:
; its header and its directory. CF = 1: not a table this build reads; else
; ES:SI = them. Keeps BX
ff_shhead:
    push bx
    xor ax, ax
    xor dx, dx
    mov cx, FFSH_HEADB
    mov bx, [ff_wbuf]
    call ff_shread
    pop bx
    jc .r
    cmp ax, FFT_DIR
    jb .r
    mov es, [ff_wds]
    mov si, [ff_wbuf]
    cmp word [es:si], 'FF'
    jne .bad
    cmp word [es:si + 2], 'T1'
    jne .bad
    cmp byte [es:si + FFT_ABI], FF_ABI
    jne .bad
    clc
    ret
.bad:
    stc
.r:
    ret

; -----------------------------------------------------------------------------
; ff_shpic - the selected table's picture for this desktop (FFC_SHOT, the
; card FFSB_ART): its chunk, unpacked to the front of the shell's buffer - read
; at the buffer's top and decoded down, as a launch's chunks are. One read; or
; its file's head first, where ff_shneed has not its entry, or has one that is
; another desktop's, or whose bytes are not what is there. The block says how big it
; is, or that there is none
; -----------------------------------------------------------------------------
ff_shpic:
    mov word [ff_sh + FFSB_PICH], 0
    cmp byte [ff_shon], 0
    je .r0
    call ff_shselrec
    jc .r0
    cmp byte [ff_moved], 0      ; (the disk asked first, once it may have been
    je .stood                   ; changed)
    call ff_stand
    jc .r0
.stood:
    mov byte [ff_ptry], 0
.look:
    call ff_shneed
    jc .r0
    mov al, FFC_SHOT
    mov ah, [ff_sh + FFSB_ART]
    cmp [ff_sh + FFSB_CFG + FFY_PICE + FFD_ID], ax
    je .got
.afresh:
    cmp byte [ff_ptry], 0       ; (the head was read: this is all there is)
    jne .r0
    xor ax, ax
    mov [ff_needt], al
    mov [ff_sh + FFSB_CFG + FFY_PICR], ax
    jmp short .look
.r0:
    ret
.got:
    push es
    push ds
    pop es
    mov si, ff_sh + FFSB_CFG + FFY_PICE
    mov di, ff_ent
    mov cx, FFD_SIZE / 2
    rep movsw
    pop es
    mov ax, [ff_ent + FFD_ULEN]
    cmp ax, FFSH_BUFSZ - FFSH_HEADB
    ja .r0
    mov cx, [ff_ent + FFD_PLEN]
    cmp cx, FFSH_BUFSZ - FFSH_HEADB
    ja .r0
    mov ax, [ff_ent + FFD_OFF]
    mov si, ax                  ; (it may begin inside a cluster: what lies before
    and si, 1023                ; it is read and stepped over)
    sub ax, si
    add cx, si
    add cx, 1023
    and cx, 0FC00h
    mov bx, [ff_wbuf]
    add bx, FFSH_BUFSZ
    sub bx, cx
    push si
    push bx
    mov dx, [ff_ent + FFD_OFF + 2]
    call ff_shread
    pop si
    pop bx
    jc .r0
    add si, bx                  ; SI = where the stored bytes are
    sub ax, bx
    jb .afresh
    cmp ax, [ff_ent + FFD_PLEN]
    jb .afresh
    mov bx, si                  ; (added up, pressed or not: the entry may be of the
    mov dx, [ff_wds]            ; settings', and the disk another)
    mov cx, [ff_ent + FFD_PLEN]
    call ff_sum0
    cmp ax, [ff_ent + FFD_SUM]
    jne .afresh
    mov cx, [ff_ent + FFD_PLEN]
    mov dx, [ff_ent + FFD_ULEN]
    mov di, [ff_wbuf]
    mov es, [ff_wds]
    test byte [ff_ent + FFD_FLAGS], FFDF_PACKED
    jz .raw
    mov bp, [ff_wds]
    call ff_unz
    jc .r0
    jmp short .ok
.raw:
    push ds
    mov ds, [ff_wds]
    cld
    rep movsb
    pop ds
.ok:
    mov ax, [ff_ent + FFD_A]    ; the size it says: believed only if the
    mov cx, [ff_ent + FFD_B]    ; bytes are that many (SPEC.md 19: a file's
    test al, 7                  ; bytes are hostile)
    jnz .r
    or ch, ch
    jnz .r
    push ax
    shr ax, 1
    shr ax, 1
    shr ax, 1
    mul cx
    cmp byte [ff_sh + FFSB_ART], FFK_VGA
    jne .one
    shl ax, 1
    shl ax, 1
.one:
    cmp ax, [ff_ent + FFD_ULEN]
    pop ax
    jne .r
    mov [ff_sh + FFSB_PICW], ax
    mov [ff_sh + FFSB_PICH], cx
    and byte [ff_sh + FFSB_FLAGS], ~FFSBF_EGA
    cmp byte [ff_sh + FFSB_ART], FFK_VGA
    jne .r
    cmp byte [ff_shega], 0
    je .r
    or byte [ff_sh + FFSB_FLAGS], FFSBF_EGA
.r:
    ret

; ff_shload - a launch begins: "Loading the table..." on the status line and
; the bar's ground beside it (ff_prog grows it). The shell is not here to
; draw: these two calls are the spine's own
ff_shload:
    mov ax, [ff_sh + FFSB_STX]  ; where the bar is, for ff_prog
    add ax, FFSH_BARX
    mov [ff_barx], ax
    neg ax
    add ax, FFSH_BARR
    mov [ff_barw], ax
    mov ax, [ff_sh + FFSB_STY]
    inc ax
    mov [ff_bary], ax
    mov si, ff_ldmsg
    mov cx, [ff_wx]
    add cx, [ff_sh + FFSB_STX]
    mov dx, [ff_wy]
    add dx, [ff_sh + FFSB_STY]
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    mov al, CWHITE
    call OSAPI_SET_COLOR
    mov ax, [ff_wx]
    mov cx, ax
    add ax, [ff_barx]
    sub ax, 8
    add cx, FFSH_BARR + 7       ; (its card's edge is the next pixel)
    mov bx, dx
    add dx, 7
    call OSAPI_GFX_FILL
    ret

ff_backmsg: db 'Back from the table...', 0
ff_askmsg:  db "Put the game's own disk in, and press a key", 0
ff_baremsg: dw ff_backmsg
ff_cfgname: db 'FLIPPER.CFG', 0
ff_cfgst:   db 0                ; apps/os88data.inc's byte for that file
ff_cfgdirty: db 0               ; the settings changed since they were written: 1 a
                                ; table's name, 2 a score or an option
ff_cfgwhy:  db 0                ; what the settings' file was, looked for: 0 read, FFCF_*
ff_shon:    db 0                ; the shell's callbacks are to be made...
ff_shin:    db 0                ; ...its part is here (through a game, where it can be)
ff_shsaid:  db 0                ; this launch's score and answer are taken (ff_shback)
ff_pre:     db FFPR_PIC         ; what ff_ontimer does next
ff_tin:     db 0                ; a key or a button since it last looked
ff_tmx:     dw 0                ; ...and where the pointer was
ff_tmy:     dw 0
ff_needt:   db 0                ; whose [ff_need] is: its record's number + 1
ff_ptry:    db 0                ; the picture's entry is off the head this time
ff_shega:   db 0                ; a 350-line colour desktop
