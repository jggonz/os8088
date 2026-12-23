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
    push bp
    mov bp, 4 * FFSH_KEY
    jmp short ff_shgo
ff_onclick:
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
    mov bx, si
    call OSAPI_WM_CONTENT
    mov cx, ax
    add cx, [ff_sh + FFSB_STX]
    add dx, [ff_sh + FFSB_STY]
    mov si, ff_backmsg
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
    jz ff_shplay
    dec ax
    jz .sel
    dec ax
    jz .save
    ret
.save:
    jmp ff_cfgsave              ; FFSA_SAVE
.sel:                           ; FFSA_SEL: the new table's picture
    mov al, FFPR_READY
    call ff_shsoon
ff_shnewp:
    call ff_shpic
    mov bp, 4 * FFSH_NEWPIC
    mov si, [ff_win]
    jmp ff_shverb

; -----------------------------------------------------------------------------
; WHAT IS DONE WHILE THE PLAYER LOOKS AT THE WINDOW (FLIPPER-SPEC 93.4). The
; window comes up with its picture still to be read, and Enter used to begin
; with seven seconds of the package's own parts. WC_ONTIMER takes one step a
; time ([ff_pre]): the picture; the three things of a launch that are no table's
; memory but the engine's - ff_engine, ff_video, ff_table; and last the settings,
; where a table's name is new (a write is a second and a half). A step is a second or two of the disk with the
; graphics lock held (the kernel's pointer goes on and its bar says what the
; disk is doing), so one begins only when the pointer has stood and no key or
; button has been touched since the last look and the window is in front, and
; none where the launch would be refused for memory. A press meanwhile waits for the step and no longer:
; ff_launch finds done what is done
; -----------------------------------------------------------------------------
FFPR_PIC    equ 0
FFPR_READY  equ 1               ; ...the engine, + 1 the video module, + 2 the table
FFPR_CFG    equ 4
FFPR_DONE   equ 5
FFPR_LOOK   equ 7               ; ticks between two looks

; ff_shsoon - AL = the step to go on from. Keeps everything but AX, BX
ff_shsoon:
    mov [ff_pre], al
    mov byte [ff_tin], 1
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
    je .pic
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
    mov al, [ff_pre]
    inc byte [ff_pre]
    cmp al, FFPR_CFG
    je .cfg
    cmp al, FFPR_READY
    jne .on
    call ff_pick                ; (which card, and whether it has the memory:
    jc .stop                    ; the launch will say so)
    call ff_memory
    jb .stop
    mov al, FFPR_READY
.on:
    mov bx, ff_engine
    cmp al, FFPR_READY
    je .do
    mov bx, ff_video
    cmp al, FFPR_READY + 1
    je .do
    mov bx, ff_table
.do:
    push bx
    call ff_shselrec
    pop bx
    jc .stop
    call bx
    jnc .again
.stop:                          ; (no launch to make ready for: on to the settings)
    mov byte [ff_pre], FFPR_CFG
    jmp short .again
.cfg:
    call ff_cfgflush
    jmp short .again
.pic:
    inc byte [ff_pre]
    call ff_shnewp
.again:
    call ff_sharm
.r:
    pop si
    pop bp
    pop es
    ret

; ff_shselrec - the selected table: [ff_fname] and what a launch of it takes
; ([ff_need]) as its record has them. -> BX = the record. CF = 1: no table
ff_shselrec:
    mov al, [ff_sh + FFSB_SEL]
    cmp al, [ff_sh + FFSB_NTAB]
    cmc
    jc .r
    call ff_shrec
    call ff_shfname
    mov ax, [bx + FFYT_NEED]
    mov [ff_need], ax
    mov ax, [bx + FFYT_NEED + 2]
    mov [ff_need + 2], ax
    clc
.r:
    ret

; -----------------------------------------------------------------------------
; ff_shplay - PLAY: the settings to where the game reads them, the launch, and
; the window again. The shell's part stays where a claim and the memory allow
; it (ff_claimp takes it for a launch that needs either: a Hercules's does);
; then ff_shback, in the bracket's last moments, has the face ready for the
; kernel's own repaint and there is nothing to read
; -----------------------------------------------------------------------------
ff_shplay:
    mov al, [ff_sh + FFSB_CFG + FFY_SND]
    mov [fs_mode], al
    mov al, [ff_sh + FFSB_CFG + FFY_MUS]
    xor al, 1
    mov [ff_nomus], al
    mov al, [ff_sh + FFSB_CFG + FFY_SET]
    and al, FFS_RATE2 | FFS_FINE
    mov [ff_set], al
    call ff_shselrec            ; the table selected: the file a launch reads,
    jc .r                       ; and what it takes; and the one to open on
    call ff_shseln              ; (a new name is written after the game: a write is
    mov byte [ff_shon], 0       ; a second and a half, and Enter wants the table)
    ; (its callbacks are nothing while a launch is on)
    mov byte [ff_shsaid], 0
    call ff_launch
    cmp byte [ff_shon], 0
    jne .back                   ; (painted, with the desktop)
    call ff_shback              ; the shell went, or no bracket ran
    cmp byte [ff_shon], 0
    jne .paint
    call ff_shfetch
    jc .r                       ; (its toast said why: the window stays bare)
    mov word [ff_sh + FFSB_PICH], 0 ; (its picture went with it: ff_ontimer)
.paint:
    mov bx, [ff_win]
    call OSAPI_WM_CLIP_SET
    jc .back
    mov bp, 4 * FFSH_PAINT
    mov ax, 1                   ; (its ground first: the bar stood there)
    mov si, [ff_win]
    call ff_shverb
.back:
    call ff_cfgflush            ; (a best score: written with the face up)
    mov al, FFPR_READY          ; what the next launch wants, by and by
    cmp word [ff_sh + FFSB_PICH], 0
    jne .soon
    mov al, FFPR_PIC            ; (Enter came before the picture)
.soon:
    jmp ff_shsoon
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
    mov bl, [ff_err]
    mov [ff_sh + FFSB_ERR], bl
    xor bh, bh
    shl bx, 1
    mov ax, [ff_errs + bx]
    mov [ff_sh + FFSB_EMSG], ax
.on:
    mov al, [ff_shin]
    mov [ff_shon], al
.r:
    ret

; ff_shseln - the selected table's name into the settings, if it is not the
; one there. -> BX = its record. Clobbers AX, CX, SI, DI, ES
ff_shseln:
    mov al, [ff_sh + FFSB_SEL]
    call ff_shrec
    mov si, ff_sh + FFSB_CFG + FFY_SELN
    call ff_sheq8
    je .r
    mov di, si
    mov si, bx
    push ds
    pop es
    mov cx, 4
    rep movsw
    mov byte [ff_cfgdirty], 1
.r:
    ret

; ff_shscore - a game is over: the device and the music as its N and U keys
; left them, the score it ended on, and the table's best if this sitting's
; beat it. The engine's header says where its two words are (FFE_SCOREP)
ff_shscore:
    mov al, [fs_mode]
    cmp al, [ff_sh + FFSB_CFG + FFY_SND]
    je .m
    mov [ff_sh + FFSB_CFG + FFY_SND], al
    mov byte [ff_cfgdirty], 1
.m:
    mov al, [ff_nomus]
    xor al, 1
    cmp al, [ff_sh + FFSB_CFG + FFY_MUS]
    je .s
    mov [ff_sh + FFSB_CFG + FFY_MUS], al
    mov byte [ff_cfgdirty], 1
.s:
    cmp byte [ff_err], FFERR_NONE ; (no bracket ran: no game)
    jne .r
    push es
    mov es, [ff_eds]
    push si
    mov si, [es:FFE_SCOREP]
    mov di, [es:FFE_SCOREP + 2]
    mov ax, [es:si]
    mov dx, [es:si + 2]
    mov cx, [es:di]
    mov di, [es:di + 2]
    pop si
    pop es
    mov [ff_sh + FFSB_LAST], ax
    mov [ff_sh + FFSB_LAST + 2], dx
    or byte [ff_sh + FFSB_FLAGS], FFSBF_PLAYED
    mov al, [ff_sh + FFSB_SEL]
    call ff_shrec               ; BX = the table's record
    cmp di, [bx + FFYT_BEST + 2]
    jb .r
    ja .best
    cmp cx, [bx + FFYT_BEST]
    jbe .r
.best:
    mov [bx + FFYT_BEST], cx
    mov [bx + FFYT_BEST + 2], di
    mov byte [ff_cfgdirty], 1
.r:
    ret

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
    call ff_cfgload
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
.np:                            ; the first Play then writes nothing)
    clc                         ; (the picture, and a new name's write: ff_ontimer,
    ret                         ; with the window up)

; ff_shfetch - the shell's part, here and bound. CF = 1: not (a toast said)
ff_shfetch:
    mov al, FF_PSHELL
    call op_fetch
    jc .r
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
    call op_drop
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
    mov es, [ff_wds]            ; (read where a whole sector has room: the
    mov bx, [ff_wbuf]           ; shell's buffer - then the image, copied)
    mov si, ff_cfgname
    xor dx, dx
    mov cx, FFSH_HEADB
    call od_read                ; CF = 0: DX:AX = its bytes
    jc .def
    cmp ax, FFY_SIZE
    jne .def
    cmp word [es:bx + FFY_MAGIC], 'FF'
    jne .def
    cmp word [es:bx + FFY_MAGIC + 2], 'Y' | (FFY_VER << 8)
    jne .def
    push ds
    mov si, bx
    mov di, ff_sh + FFSB_CFG
    mov cx, FFY_SIZE / 2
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

ff_cfgflush:
    cmp byte [ff_cfgdirty], 0
    je ff_cfgsave.r
ff_cfgsave:
    push es
    push ds
    pop es
    mov si, ff_cfgname
    mov bx, ff_sh + FFSB_CFG
    mov cx, FFY_SIZE
    mov di, ff_cfgst
    call od_write
    pop es
    mov byte [ff_cfgdirty], 0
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
    mov bx, ff_sh + FFSB_CFG + FFY_TAB
    xor dl, dl
.e:
    cmp byte [bx], 0
    je .new
    call ff_shlisted
    jnc .new
    add bx, FFYT_SIZE
    inc dl
    cmp dl, FFY_NTAB
    jb .e
    ret
.new:
    push ds
    pop es
    mov di, bx
    mov cx, FFYT_SIZE / 2
    xor ax, ax
    rep stosw
    mov di, bx
    mov cx, 4
    rep movsw                   ; (SI = the stem)
    jmp short .name
.have:
    mov ax, [ff_fnd + 18]
    cmp ax, [bx + FFYT_FSIZE]
    jne .name
    mov ax, [ff_fnd + 20]
    cmp ax, [bx + FFYT_FSIZE + 2]
    je .list
.name:
    mov ax, [ff_fnd + 18]
    mov [bx + FFYT_FSIZE], ax
    mov ax, [ff_fnd + 20]
    mov [bx + FFYT_FSIZE + 2], ax
    mov byte [ff_cfgdirty], 1
    push dx
    call ff_shfname
    call ff_shhead              ; ES:SI = its head
    pop dx
    jc .bad
    call ff_shkeep              ; what a launch takes, where the picture is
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
.bad:
    mov byte [bx], 0            ; not a table this build reads: free again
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
    push es
    push bx
    push cx
    push ax
    push ds
    pop es
    mov di, ff_cur
    mov cx, FSEQ_SIZE / 2
    xor ax, ax
    rep stosw
    pop word [ff_cur + FSEQ_OFF]
    mov [ff_cur + FSEQ_OFF + 2], dx
    pop cx
    pop bx
    mov dx, [ff_wds]
    mov si, ff_fname
    mov di, ff_cur
    call OSAPI_FILE_READ_SEQ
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

; ff_shkeep - ES:SI = a table's head, BX = its record: FFT_NEED and the directory
; entry of its picture for this desktop (FFC_SHOT, the card FFSB_ART), kept in
; the record. Keeps BX, SI, ES
ff_shkeep:
    push si
    mov ax, [es:si + FFT_NEED]
    mov [bx + FFYT_NEED], ax
    mov ax, [es:si + FFT_NEED + 2]
    mov [bx + FFYT_NEED + 2], ax
    mov byte [bx + FFYT_PIC + FFD_ID], 0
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
    lea di, [bx + FFYT_PIC]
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
    pop si
    ret

; -----------------------------------------------------------------------------
; ff_shpic - the selected table's picture for this desktop (FFC_SHOT, the
; card FFSB_ART): its chunk, unpacked to the front of the shell's buffer - read
; at the buffer's top and decoded down, as a launch's chunks are. One read; or
; its file's head first, where the record has no picture of this desktop's. The
; block says how big it is, or that there is none
; -----------------------------------------------------------------------------
ff_shpic:
    mov word [ff_sh + FFSB_PICH], 0
    cmp byte [ff_shon], 0
    je .r0
    call ff_shselrec            ; BX = its record
    jc .r0
    mov ah, [ff_sh + FFSB_ART]
    mov al, FFC_SHOT
    cmp [bx + FFYT_PIC + FFD_ID], ax
    je .got
    call ff_shhead              ; ES:SI = the head
    jc .r0
    call ff_shkeep
    mov byte [ff_cfgdirty], 1
    cmp byte [bx + FFYT_PIC + FFD_ID], 0
    jne .got
.r0:
    ret
.got:
    lea si, [bx + FFYT_PIC]     ; (the entry in hand)
    push es
    push ds
    pop es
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
    add cx, 1023
    and cx, 0FC00h
    mov bx, [ff_wbuf]
    add bx, FFSH_BUFSZ
    sub bx, cx
    push bx
    mov ax, [ff_ent + FFD_OFF]
    mov dx, [ff_ent + FFD_OFF + 2]
    call ff_shread
    pop si                      ; SI = where the stored bytes are
    jc .r0
    cmp ax, [ff_ent + FFD_PLEN]
    jb .r0
    mov cx, [ff_ent + FFD_PLEN]
    mov dx, [ff_ent + FFD_ULEN]
    mov di, [ff_wbuf]
    test byte [ff_ent + FFD_FLAGS], FFDF_LZ4
    push ds
    mov ax, [ff_wds]
    mov es, ax
    mov ds, ax
    jz .raw
    xor bx, bx
    mov al, OSAPI_LZ_LZ4
    call OSAPI_DECOMP
    pop ds
    jc .r0
    jmp short .ok
.raw:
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
    add cx, FFSH_CW - 1
    mov bx, dx
    add dx, 7
    call OSAPI_GFX_FILL
    ret

ff_backmsg: db 'Back from the table...', 0
ff_cfgname: db 'FLIPPER.CFG', 0
ff_cfgst:   db 0                ; apps/os88data.inc's byte for that file
ff_cfgdirty: db 0               ; the settings changed since they were written
ff_shon:    db 0                ; the shell's callbacks are to be made...
ff_shin:    db 0                ; ...its part is here (through a game, where it can be)
ff_shsaid:  db 0                ; this launch's score and answer are taken (ff_shback)
ff_pre:     db FFPR_PIC         ; what ff_ontimer does next
ff_tin:     db 0                ; a key or a button since it last looked
ff_tmx:     dw 0                ; ...and where the pointer was
ff_tmy:     dw 0
ff_shega:   db 0                ; a 350-line colour desktop
