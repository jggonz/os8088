; =============================================================================
; os8088 - apps/flipper/ffshell.inc - THE SHELL'S HALF IN THE SPINE
;
; The desktop window (FLIPPER-SPEC 57) is drawn by a part, ffshell.asm, that
; is here only while the window is: this is what stays. The window's
; callbacks, as thunks into that part; the block it reads its state from
; ([ff_sh], ffabi.inc FFSB_*); and every FILE and every CLAIM the window
; needs, because the spine makes all of those (FLIPPER-SPEC 5.1) - the tables
; found beside the package, a table's name and picture read off its file, the
; settings in SYSTEM\APPDATA (SPEC.md 19.9, apps/os88data.inc), and the play:
; the shell dropped, the launch, the score brought back, the shell again.
;
; %included by flipper.asm, after its macros. Labels are ff_sh*, ff_cfg*.
; =============================================================================

FF_PSHELL   equ 5               ; the shell's row in the parts table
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
    push ax                     ; what "Reload tables" would want of the memory:
    xor ax, ax                  ; nothing on a fixed disk, or when it has it
    mov bl, [ff_sh + FFSB_CARD]
    cmp bl, FFK_HERC
    ja .need
    xor bh, bh
    cmp [ff_fixed], ah
    jne .need
    cmp [ff_kc], ax
    jne .need
    mov al, [ff_need + bx]
    shl ax, 1
    add ax, FF_KEEPKB
    cmp byte [ff_eng], 0
    jne .need
    add ax, FF_ENGKB
.need:
    mov [ff_sh + FFSB_NEED], ax
    pop ax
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
    jnz .rl
    or byte [ff_cfgdirty], 2    ; FFSA_SAVE
    jmp ff_cfgflush
.rl:
    dec ax
    jnz .r
    call ff_reload              ; FFSA_RELOAD
    jmp ff_shface
.sel:                           ; FFSA_SEL: the new table's picture
    call ff_shpic
    mov bp, 4 * FFSH_NEWPIC
    mov si, [ff_win]
    call ff_shverb
.r:
    ret

; -----------------------------------------------------------------------------
; ff_shplay - PLAY: the settings to where the game reads them, the shell
; given back for the game's length (its claim is one a Hercules launch has
; not got, FLIPPER-SPEC 5.7), the launch, the score, and the window again
; -----------------------------------------------------------------------------
ff_shplay:
    mov byte [ff_sh + FFSB_MSG], 0
    mov al, [ff_sh + FFSB_CFG + FFY_SND]
    mov [fs_mode], al
    mov al, [ff_sh + FFSB_CFG + FFY_MUS]
    xor al, 1
    mov [ff_nomus], al
    mov al, [ff_sh + FFSB_CFG + FFY_SET]
    and al, FFS_RATE2 | FFS_FINE
    mov [ff_set], al
    call ff_shseln              ; the table selected: the one to open on, and
    call ff_shfname             ; the file a launch reads
    call ff_there               ; (its disk is in: asked once a press was made)
    mov byte [ff_err], FFERR_SWAP
    jc .said
    call ff_cfgflush
    mov byte [ff_shon], 0
    mov al, FF_PSHELL
    call ff_drop
    call ff_launch
    call ff_shscore
    call ff_cfgflush
    call ff_shfetch
    jc ff_shface.r              ; (its toast said why: the window stays bare)
    call ff_cfgflush            ; (what the shell's buffer was wanted for)
    call ff_shpic
    call ff_kept
.said:
    mov bl, [ff_err]            ; the launch's answer, as the status line
    mov [ff_sh + FFSB_ERR], bl
    xor bh, bh
    shl bx, 1
    mov ax, [ff_errs + bx]
    mov [ff_sh + FFSB_EMSG], ax
; ff_shface - the face again, whole, its ground first
ff_shface:
    mov bx, [ff_win]
    call OSAPI_WM_CLIP_SET
    jc .r
    mov bp, 4 * FFSH_PAINT
    mov ax, 1                   ; (its ground first: the bar stood there)
    mov si, [ff_win]
    call ff_shverb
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
; left them, the score it ended on, and the table's best if this sitting's
; beat it. The engine's header says where its two words are (FFE_SCOREP)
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
    or byte [ff_cfgdirty], 2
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
; read, the tables found and the selected one's picture read. CF = 1: the
; shell would not come (its toast said why)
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
    call ff_whose               ; (whose disk this is, for later)
    call ff_cfgload
    call ff_shlist
    clc
    ret

; ff_shlist - the tables of the folder we stand in, the one last selected (or the
; first), its picture, and the settings written if a name is new
ff_shlist:
    xor ax, ax
    mov [ff_sh + FFSB_NTAB], ax ; (and FFSB_SEL)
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
    call ff_shpic
    jmp ff_cfgflush             ; (a table's name read for the first time)

; ff_shfetch - the shell's part, here and bound. CF = 1: not (a toast said)
ff_shfetch:
    mov al, FF_PSHELL
    call ff_fetch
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
    call ff_cfgget
    mov [ff_cfgsum], dx
    jc .def
    mov cx, ax
    cmp ax, FFY_SIZE
    je .whole
    cmp ax, FFY_SIZE8           ; (an older one: the rest of ours is empty)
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

; ff_cfgget - the settings' file as it is on the disk, into the shell's buffer (a
; whole sector has room there): ES:BX = it, AX = its bytes, DX = their words added
; (none: CF = 1, DX = 0)
ff_cfgget:
    mov es, [ff_wds]
    mov bx, [ff_wbuf]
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

; ff_cfgflush - the settings written, if they changed - and if the disk that is in
; the drive is the game's (ff_ishome): else they stay as they are, unwritten
ff_cfgflush:
    cmp byte [ff_cfgdirty], 0
    je .r
    cmp byte [ff_sh + FFSB_AWAY], 0
    jne .r
    call ff_ishome
    jc .r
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
    mov dx, ds
    mov bx, ff_sh + FFSB_CFG
    mov cx, FFY_SIZE
    call ff_sum0
    mov [ff_cfgsum], ax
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
    push dx
    call ff_shfname
    call ff_shhead              ; ES:SI = its head
    pop dx
    jc .bad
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
; card FFSB_ART): its file's head read for the directory, then the chunk,
; unpacked to the front of the shell's buffer - read at the buffer's top and
; decoded down, as a launch's chunks are (ff_rdchunk). Two reads. The block
; says how big it is, or that there is none
; -----------------------------------------------------------------------------
ff_shpic:
    mov word [ff_sh + FFSB_PICH], 0
    cmp byte [ff_shon], 0
    je .r0
    mov al, [ff_sh + FFSB_SEL]
    cmp al, [ff_sh + FFSB_NTAB]
    jae .r0
    call ff_shrec
    call ff_shfname
    cmp byte [ff_moved], 0      ; (the disk asked first, once it may have been
    je .stood                   ; changed)
    call ff_stand
    jc .r0
.stood:
    call ff_shhead              ; ES:SI = the head
    jc .r0
    mov ax, [es:si + FFT_NEED]  ; what a launch of it takes
    mov [ff_need], ax
    mov ax, [es:si + FFT_NEED + 2]
    mov [ff_need + 2], ax
    mov cx, [es:si + FFT_NCHUNK]
    cmp cx, (FFSH_HEADB - FFT_DIR) / FFD_SIZE
    jbe .n
    mov cx, (FFSH_HEADB - FFT_DIR) / FFD_SIZE
.n:
    jcxz .r0
    add si, FFT_DIR
    mov al, [ff_sh + FFSB_ART]
.e:
    cmp byte [es:si + FFD_ID], FFC_SHOT
    jne .ne
    cmp [es:si + FFD_CARD], al
    je .got
.ne:
    add si, FFD_SIZE
    loop .e
.r0:
    ret
.got:
    push ds                     ; its entry, kept: the read lands on the head
    push es
    pop ds
    pop es
    mov di, ff_ent
    mov cx, FFD_SIZE / 2
    rep movsw
    push es
    pop ds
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
ff_cfgdirty: db 0               ; the settings changed since they were written: 1 a
                                ; table's name, 2 a score or an option
ff_shon:    db 0                ; the shell's part is here
ff_shega:   db 0                ; a 350-line colour desktop
