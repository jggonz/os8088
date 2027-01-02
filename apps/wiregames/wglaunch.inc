; =============================================================================
; os8088 - apps/wiregames/wglaunch.inc
;
; STARTING A GAME (SPEC.md 155.7): finding it, the start file, the starter.
;
; EVERY ENTRY: DS = ES = this package, DF = 0. It may change every register
; but BP and the segments. All but wl_locate and its completion run from the
; core's wake handler: the UI task, the gfx lock NOT held, the file cells and
; OSAPI_PKG_START legal. Each leaves the instance standing where it stood.
;
; cf_buf, WIREGAME.CFG's, is the scratch here: nothing in it outlives a wake.
; od_home and od_homedrv are os88data.inc's bank of where we stood. Its walker
; (od_dive) goes to the volume in od_homedrv, so wl_seek puts each volume it
; tries there, and wl_find puts our own back.
; =============================================================================

; --- the bss, zero at load --------------------------------------------------------
    ; read and written by wgcfg.inc, frozen: where each game is, by id - 1
    WGV wl_vol, WG_GAMES        ; its volume + 1, 0 = not known
    WGV wl_dir, WG_GAMES * WL_DIRN      ; its folder, a NUL text with no
                                ; backslash at either end ("" the root)
    ; this file's own:
    WGV wl_msg, 48              ; Locate...'s note, kept by pointer
    WGV wl_g, 1                 ; the game at hand, its id - 1
    WGV wl_err, 1               ; why it was not found, WLE_*
    WGV wl_state, 1             ; od_write's, for the start file
    WGV wl_hvol, 1              ; the chooser may have moved us: where we stood,
    WGV wl_hdir, 2              ; its volume + 1 (0 = it has not) and folder

WL_REC      equ cf_buf          ; a link (26.10.1), on a sector's boundary
WL_STEM     equ cf_buf + 128    ; the package's name without its .O88
WL_PATH     equ cf_buf + 256    ; the lobby's folder, \DIR\DIR
WL_PATHN    equ 100
WL_RPATH    equ 5               ; the path's place in a link, and its length:
WL_ROOM     equ 23              ; 44 characters, less a NUL and a ticket
WL_RSIZE    equ 50
WL_VOLS     equ 8               ; the kernel's DVOL_MAX
LD_EABORT   equ 4               ; kernel/loader.inc's: the entry proc declined
%if WL_RPATH + WL_ROOM + 1 + WG_TICKETN + 1 != WL_RSIZE || WL_ROOM + 1 != WL_DIRN
  %error "a ticket and the longest path fill a link exactly"
%endif

; the packages, by game id - 1: their 8.3 names, which no datagram ever gives
wl_files:
    db 'WIREBALL.O88', 0
    db 'WIREFLET.O88', 0
    db 'WIRERENA.O88', 0
    db 'BYTEOPLY.O88', 0
    db 'DOMINO.O88', 0, 0, 0
%if $ - wl_files != WG_GAMES * 13
  %error "wl_files: thirteen bytes a game"
%endif

; the folders tried on each volume, in 155.7's order
wl_places:  dw WL_PATH + 1, ui_s_blank, wl_s_games, WL_STEM
wl_s_games: db 'GAMES', 0

; -----------------------------------------------------------------------------
; THE STARTER (155.7): a package of our own, started from memory. Its entry
; proc asks for the link to be opened as a document, which POSTS it (21.5.4),
; and refuses, so nothing of it stays. It is COPIED and runs at 0 of a segment
; of its own: every address in it is counted from wl_start.
; -----------------------------------------------------------------------------
wl_start:
    db 'O', '8', PKG_FMT, 0
    dw 0, wl_sentry - wl_start, WL_STARTN, 0
    db 0xFF, 0xD5, 0xCB, 0      ; OS88_HEADER's dispatcher
    db 'WIREGAME', 0, 0, 0, 0, 0, 0, 0, 0
wl_link:    db 'WIREGAME.LNK', 0        ; OSAPI_ARG_FILE's locator: its name,
wl_lclus:   dw 0                        ; its folder
wl_lvol:    db 0xFF                     ; and its volume. FFh: not written
%if wl_link - wl_start != 32 || $ - wl_link != 16
  %error "the starter's header is 32 bytes and a locator 16"
%endif
wl_sentry:
    push si
    push di
    push es
    push ds
    pop es
    mov di, wl_link - wl_start
    mov si, wl_snone - wl_start   ; "": its extension names the program
    xor cx, cx
    xor dx, dx
    call OSAPI_PKG_START
    pop es
    pop di
    pop si
    stc
    ret
wl_snone:   db 0
WL_STARTN   equ $ - wl_start

; wl_at - DI = game [wl_g]'s folder, BX = [wl_g]. Changes AX
wl_at:
    mov bl, [wl_g]
    xor bh, bh
    mov al, WL_DIRN
    mul bl
    add ax, wl_dir
    mov di, ax
    ret

; wl_name - SI = game [wl_g]'s file. Changes AX
wl_name:
    mov al, 13
    mul byte [wl_g]
    add ax, wl_files
    mov si, ax
    ret

; wl_gohome - back where we stood before the chooser: it moves its caller, and
; a Cancel tells nobody. cf_save calls it too, or the settings would go to the
; volume last looked at. Changes AX, BX, DX
wl_gohome:
    mov bl, [wl_hvol]
    dec bl
    js .out
    mov dx, [wl_hdir]
    call od_qm
    jc .out                     ; (no disk there now: the next call tries)
    mov byte [wl_hvol], 0
.out:
    ret

; wl_find - find game AL (remembered place first, then 155.7's) and try the
; start file with no parameter. Called once, as its player creates or joins
; out: CF=0 found and the file can be written. CF=1 AL = WLE_*: WLE_NOFILE is
;      found all the same, and only Ready and Start are greyed by it
; A place found goes into wl_vol and wl_dir, and [wg_cfgowed] = 1 saves it
wl_find:
    dec ax
    mov [wl_g], al
    call wl_gohome
    mov di, WL_PATH
    mov word [di], 0
    mov cx, WL_PATHN
    call OSAPI_FILE_PATH        ; (refused, it writes nothing: the root again)
    call wl_name
    mov di, WL_STEM
.stem:
    lodsb
    stosb
    cmp al, '.'
    jne .stem
    mov byte [di-1], 0
    call OSAPI_FILE_HERE
    mov [od_home], dx
    push bx
    mov byte [wl_err], WLE_NOGAME
    call wl_seek
    pop bx
    mov [od_homedrv], bl
    call od_back                ; (keeps CF)
    mov al, [wl_err]
    jc wl_ret
    call wl_write               ; the link wl_take composed
    mov al, WLE_NOFILE
wl_ret:
    ret

; wl_seek - game [wl_g] wherever it is. CF=0 wl_take has it. We stand anywhere
wl_seek:
    call wl_at
    mov si, di
    mov al, [wl_vol+bx]
    dec al
    js .scan
    mov [od_homedrv], al
    call wl_try
    jnc wl_ret
.scan:
    mov cx, VK_FIXED << 8       ; CH the kind, fixed and then removable; CL
.vol:                           ; the volume
    push cx
    mov al, cl
    call OSAPI_VOL_KIND
    pop cx
    jc .next
    cmp al, ch
    jne .next
    mov [od_homedrv], cl
    push cx
    mov bl, cl
    xor dx, dx
    call od_qm                  ; a drive with no disk in it is asked ONCE:
    jc .empty                   ; each time is seconds
    mov bx, wl_places
.place:
    push bx
    mov si, [bx]
    call wl_try
    pop bx
    jnc .got
    inc bx
    inc bx
    cmp bx, wl_places + 8
    jb .place
.empty:
    pop cx
.next:
    inc cx
    cmp cl, WL_VOLS
    jb .vol
    mov cl, 0
    dec ch
    jns .vol
    stc
    ret
.got:
    pop cx
    mov byte [wg_cfgowed], 1
    ret
%if VK_FIXED != 1 || VK_REMOVABLE != 0
  %error "wl_seek counts the kinds down"
%endif

; wl_try - is game [wl_g] in folder SI of volume [od_homedrv]? CF=0 yes, taken
wl_try:
    push si
    mov bl, [od_homedrv]
    xor dx, dx
    call od_qm
    jc .no
.part:                          ; a component at a time, its end made a NUL
    cmp byte [si], 0            ; while od_dive reads it
    je .here
    mov di, si
.end:
    inc di
    mov al, [di]
    or al, al
    jz .dive
    cmp al, '\'
    jne .end
.dive:
    push ax
    mov byte [di], 0
    call od_dive                ; (keeps SI, DI)
    pop ax
    mov [di], al
    jc .no
    mov si, di
    or al, al
    jz .here
    inc si
    jmp short .part
.here:
    call wl_name
    mov bx, WL_REC
    xor cx, cx                  ; a read with no room: FERR_BIG is a file that
    xor dx, dx                  ; is there, and not a byte of it was read
    call OSAPI_FILE_READ
    cmp ax, FERR_BIG
    jne .no
    pop si
    call wl_take
    jnc .out
    mov byte [wl_err], WLE_LONG
.out:
    ret
.no:
    pop si
    stc
    ret

; wl_take - game [wl_g] is in folder SI of volume [od_homedrv]: kept, and its
; link composed. CF=1 its path leaves no room for a ticket, and nothing is kept
wl_take:
    push si
    call wl_rec
    pop si
    jc .out
    call wl_at
    mov al, [od_homedrv]
    inc ax
    mov [wl_vol+bx], al
    mov cx, WL_DIRN             ; (and what lies past its NUL)
    rep movsb
    clc
.out:
    ret

; wl_rec - WL_REC = a link to game [wl_g] in folder SI of volume [od_homedrv],
; with no parameter. DI = where one goes. CF=1 there is no room for a ticket
wl_rec:
    mov di, WL_REC
    push di
    mov cx, WL_RSIZE / 2
    xor ax, ax
    rep stosw
    pop di
    mov ax, 'LK'
    stosw
    mov al, 1                   ; the version
    mov ah, [od_homedrv]
    stosw
    mov al, 1                   ; a program
    stosb
    call cf_put
    cmp di, WL_REC + WL_RPATH
    je .file
    mov al, '\'
    stosb
.file:
    call wl_name
    call cf_put
    inc di
    mov ax, WL_REC + WL_RPATH + WL_ROOM + 1
    cmp ax, di                  ; CF=1: past it
    ret

; wl_write - WL_REC written as the start file, and the starter told where.
; CF=1 it cannot be, or the starter could not name its folder
wl_write:
    mov si, wl_link
    mov bx, WL_REC
    mov cx, WL_RSIZE
    mov di, wl_state
    call od_write
    mov dx, [od_clus]
    mov bl, [od_drv]
    jnc .at
    cmp ax, FERR_NOENT          ; no SYSTEM\APPDATA: beside the lobby
    jne .bad
    mov bx, WL_REC
    xor dx, dx
    call OSAPI_FILE_WRITE
    jc .out
    call OSAPI_FILE_HERE
.at:
    mov [wl_lclus], dx
    mov [wl_lvol], bl
    cmp dx, 0xFFFF              ; (a FAT32 folder past a word: the document
    cmc                         ; arm would refuse it, and the starter cannot
.out:                           ; say so)
    ret
.bad:
    stc
    ret

; wl_arm - write the start file with a ticket. AL = the game, SI = the ticket,
; 20 characters and a NUL. out: AL = 0, else the reason a GOT carries
; (wl_find has found the game, or nobody is in a room for it)
wl_arm:
    push si
    dec ax
    mov [wl_g], al
    call wl_at
    mov al, [wl_vol+bx]
    dec ax
    mov [od_homedrv], al
    mov si, di
    call wl_rec
    pop si
    call cf_put
    call wl_write
    mov al, R_NOFILE
    jc .out
    mov al, 0
.out:
    ret

; wl_go - open the start file by the starter. The port is already let go.
; out: CF=0 the starter ran (which is all anybody can know, 155.7). CF=1 SI =
; a NUL line to say: at most 92 characters, with a space by the 47th
wl_go:
    mov di, wl_start
    mov cx, WL_STARTN
    xor dx, dx
    mov si, .self
    push es                     ; (the door answers with the KERNEL's ES, and
    call OSAPI_PKG_START        ; the caller draws next: 155.7)
    pop es
    cmp al, LD_EABORT           ; (it refuses always: CF=1 and this)
    je .out
    mov si, .why
    stc
.out:
    ret
.self:  db 'WIREGAME.O88', 0
.why:   db 'The game could not be started.', 0

; wl_clean - the start file deleted, if this session wrote one. Called at Back
; to the Room and when the window closes (the LOCK IS HELD then)
wl_clean:
    cmp byte [wl_lvol], 0xFF
    je .out
    call OSAPI_FILE_HERE
    mov [od_home], dx
    mov [od_homedrv], bl
    mov dx, [wl_lclus]
    mov bl, [wl_lvol]
    call od_qm
    jc .back
    mov si, wl_link
    call OSAPI_FILE_DELETE
    mov byte [wl_lvol], 0xFF
.back:
    jmp od_back
.out:
    ret

; wl_locate - Locate...: the chooser, for game AL. Called from a button's
; release with the gfx LOCK HELD (OSAPI_FILE_DLG's context). Its completion is
; a callback of the kernel's: it loads ES from DS itself and gives it back. It
; stores the place and calls wg_located with AL = the game, or, when what was
; chosen is not that game or is too deep, says so
wl_locate:
    dec ax
    mov [wl_g], al
    cmp byte [wl_hvol], 0       ; (a second one, the first cancelled: where we
    jne .ask                    ; stood before THAT is home)
    call OSAPI_FILE_HERE
    mov [wl_hdir], dx
    inc bx
    mov [wl_hvol], bl
.ask:
    mov al, FDLG_OPEN
    mov bx, [wg_win]
    xor si, si
    mov di, .chosen
    call OSAPI_FILE_DLG
    ret
.chosen:                        ; DI = the name, in the kernel's segment. We
    push es                     ; stand in its folder
    mov ax, KERNEL_SEG
    mov es, ax
    cld
    call wl_name
.same:
    lodsb
    scasb
    jne .other
    or al, al
    jnz .same
    push ds
    pop es
    call OSAPI_FILE_HERE
    push bx
    mov di, WL_PATH
    mov cx, WL_PATHN
    call OSAPI_FILE_PATH
    pop bx
    jc .long
    mov [od_homedrv], bl
    mov si, WL_PATH + 1
    call wl_take
    jc .long
    mov al, [wl_g]
    inc ax
    call wg_located
    jmp short .home
.long:
    mov bl, [wl_g]
    xor bh, bh
    mov byte [wg_gst+bx], WLE_LONG + 1
    or byte [wg_dirty], WGD_ALL
    lea ax, [bx+1]
    call ui_gamewhy
    jmp short .say
.other:
    push ds
    pop es
    mov di, wl_msg              ; `That is not WireFleet.`
    push di
    mov si, .not
    call cf_put
    mov al, [wl_g]
    inc ax
    call ui_gamename
    call cf_put
    mov ax, '.'
    stosw
    pop si
.say:
    call wg_note
    call wg_draw
.home:
    call wl_gohome
    pop es
    ret
.not:   db 'That is not ', 0
