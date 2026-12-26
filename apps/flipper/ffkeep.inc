; =============================================================================
; os8088 - apps/flipper/ffkeep.inc - "RELOAD TABLES": A DISK OF TABLES IN THE GAME'S
; PLACE (FLIPPER-SPEC 85.5). The two parts that come and go with a game, the video module
; and the window's own, kept packed in one claim; whose disk is in the drive; and the button.
;
; %included by flipper.asm. Labels are ff_k*, and what the spine and ffshell.inc call.
; =============================================================================

FF_KEEPKB   equ 28              ; the claim while it is read; then what it needs
FFKR_ROW    equ 0               ; a kept row: which (0: none),
FFKR_OFF    equ 2               ; where its stream is in the kept bytes,
FFKR_LEN    equ 4               ; the stream's bytes,
FFKR_SEG    equ 6               ; and, while it is unpacked, where
%if FF_PSHELL != FF_PVIDEO + 3
 %error "ff_krec: the video modules are the rows before the shell"
%endif

; ff_krec - AL = a part's row: BX = its record (the video modules share one). Keeps AX
ff_krec:
    mov bx, ff_krow
    cmp al, FF_PSHELL
    jb .r
    mov bx, ff_krow + 8
.r:
    ret

; ff_pseg - op_seg, of a kept part too
ff_pseg:
    call ff_krec
    cmp al, FF_PENG             ; (the engine's row is before them, and is not kept)
    je .op
    cmp word [bx + FFKR_SEG], 0
    jne .k
.op:
    jmp op_seg
.k:
    mov ax, [bx + FFKR_SEG]
    ret

; -----------------------------------------------------------------------------
; ff_fetch - op_fetch: part AL here. A kept one is unpacked from what is kept: into a
; claim of its own, but the video module into the kept claim itself, grown, with the
; kept bytes moved up behind it. CF = 1: not. Clobbers all but DS
; -----------------------------------------------------------------------------
ff_fetch:
    call ff_krec
    cmp word [ff_kc], 0
    je .op
    cmp al, [bx + FFKR_ROW]
    je .kept
.op:
    jmp op_fetch
.kept:
    call ff_parts
    cmp bx, ff_krow
    je .video
    push bx
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    pop bx
    jc .r
    jmp short .out
.video:
    push ax
    xor ax, ax                  ; (it stays where it is till the game is over)
    call ff_kmov
    pop ax
    push ax
    add ax, [ff_kpar]
    push bx
    mov bl, MEMP_REGROW
    call OSAPI_MEM_P
    pop bx
    pop ax
    jnc .grown
    call ff_kfree               ; (declared again: it moves with the heap)
    stc
.r:
    ret
.grown:
    mov [ff_kc], dx
    push dx
    push bx
    xor cx, cx                  ; (to its end)
    mov bl, SEG_SUB
    call OSAPI_SEG              ; DX = a segment over the claim's new end
    pop bx
    pop ax
    jc .r
    mov [ff_kcs], dx
    call ff_kcopy               ; (AX to DX: apart, a module being the bigger)
    mov dx, ax
.out:
    mov [bx + FFKR_SEG], dx     ; DX = its place
    mov es, dx
    mov dx, [si + OP_R_LEN]
    mov cx, [bx + FFKR_LEN]
    mov si, [bx + FFKR_OFF]
    xor di, di
    push bp
    mov bp, [ff_kcs]
    call ff_unz
    pop bp
    ret

; ff_kshed - WHAT IS KEPT IS THE LAUNCH'S TO TAKE BACK, as the window's part is: a claim
; was refused, the module stands unpacked at the kept claim's front (or in one of its
; own), and the streams behind it are given up, the module's first, for it is the bigger
; and the window comes back without it, then the window's. What is given up is read again
; off the game's disk when it is wanted. CF = 1: there was nothing left. Keeps AX
ff_kshed:
    cmp word [ff_kc], 1
    jb .r
    push ax
    cmp word [ff_krow + FFKR_SEG], 0
    je .all
    xor ax, ax
    cmp [ff_krow + FFKR_ROW], ax
    je .shell
    mov [ff_krow + FFKR_ROW], ax
    mov ax, [ff_krow + 8 + FFKR_OFF]
    add ax, [ff_krow + 8 + FFKR_LEN]
    add ax, 15
    mov cl, 4
    shr ax, cl
    jmp short .cut
.shell:
    cmp [ff_krow + 8 + FFKR_ROW], ax
    stc
    je .out
    mov [ff_krow + 8 + FFKR_ROW], ax
.cut:                           ; AX = the kept paragraphs left
    mov [ff_kpar], ax
    push ax
    mov al, [ff_vcard]
    add al, FF_PVIDEO
    call ff_parts
    pop dx
    add ax, dx
    mov dx, [ff_kc]
    mov bl, MEMP_REGROW
    call OSAPI_MEM_P            ; (a shrink: where it is)
    clc
.out:
    pop ax
.r:
    ret
.all:
    call ff_kfreed
    clc
    jmp short .out
; ff_kfreed - the kept claim given back, and nothing kept
ff_kfreed:
    xor dx, dx
    mov [ff_krow + FFKR_ROW], dx
    mov [ff_krow + 8 + FFKR_ROW], dx
    mov [ff_kpar], dx
    xchg dx, [ff_kc]
ff_kgone:
    call OSAPI_MEM_FREE
    ret

; ff_parts - AL = a part: AX = its paragraphs, unpacked, SI = its row. Clobbers CL
ff_parts:
    call op_row
    mov ax, [si + OP_R_LEN]
    add ax, 15
    mov cl, 4
    shr ax, cl
    ret

; ff_kcopy - the kept bytes from segment AX to DX, 0 up. Keeps AX, BX, DX, SI
ff_kcopy:
    push si
    push ds
    mov cx, [ff_kpar]
    shl cx, 1
    shl cx, 1
    shl cx, 1
    mov es, dx
    mov ds, ax
    xor si, si
    xor di, di
    cld
    rep movsw
    pop ds
    pop si
    ret

; -----------------------------------------------------------------------------
; ff_drop - op_drop: part AL gone, if it is here. The video module's room goes back and
; the kept bytes come down to the claim's start
; -----------------------------------------------------------------------------
ff_drop:
    call ff_krec
    xor dx, dx
    xchg dx, [bx + FFKR_SEG]
    or dx, dx
    jnz .kept
    jmp op_drop
.kept:
    cmp bx, ff_krow
    jne ff_kgone
.video:
    cmp word [ff_kpar], 0       ; (nothing kept behind it any more: ff_kshed)
    je ff_kfreed
    mov ax, [ff_kcs]
    call ff_kcopy               ; (DX = the claim)
    mov dx, ax
    mov bl, SEG_FREE
    call OSAPI_SEG
    mov dx, [ff_kc]
    mov [ff_kcs], dx
    mov ax, [ff_kpar]
    mov bl, MEMP_REGROW
    call OSAPI_MEM_P            ; (a shrink: where it is)
ff_kfree:
    mov ax, ff_kmv
; ff_kmov - AX = the kept claim's relocation proc, 0 to pin it. Clobbers DX
ff_kmov:
    mov dx, [ff_kc]
    call OSAPI_MEM_MOVABLE
    ret
; ff_kmv - the heap moved a claim from BX to DX (SPEC.md 66)
ff_kmv:
    cmp [ff_kc], bx
    jne .r
    mov [ff_kc], dx
    mov [ff_kcs], dx
.r:
    ret

; ff_kin - rows AL to AH of the package's file, as they lie there, into the claim at
; [ff_kpos]. CF = 1: they would not come
ff_kin:
    push ax
    call op_row
    mov bp, [si + OP_R_OFF]     ; (in paragraphs)
    and bp, ~31                 ; BP = the sector the first begins in
.row:
    call op_row                 ; each one's record: where it will be, its length
    call ff_krec                ; (the row's own word is that while it is not here,
    mov [bx + FFKR_ROW], al     ; its shadow while it is)
    mov dx, [si + OP_R_ZKB]
    test byte [si + OP_R_FLAG], OP_FETCHED
    jz .z
    mov di, ax
    and di, 0FFh
    shl di, 1
    mov dx, [op_zshadow + di]
.z:
    mov [bx + FFKR_LEN], dx
    mov di, [si + OP_R_OFF]
    sub di, bp
    mov cl, 4
    shl di, cl                  ; DI = its place in the read
    add dx, di                  ; DX = the read's bytes, to its end
    add di, [ff_kpos]
    mov [bx + FFKR_OFF], di
    cmp al, ah
    je .rd
    inc ax
    jmp short .row
.rd:
    pop ax
    mov cx, dx
    add cx, 511
    and cx, 0FE00h
    mov bx, [ff_kpos]
    mov ax, cx
    add ax, bx
    cmp ax, FF_KEEPKB * 1024
    ja .no
    mov [ff_kpos], ax
    push dx
    mov ax, bp
    mov dx, bp
    mov cl, 4
    shl ax, cl
    mov cl, 12
    shr dx, cl
    mov cx, [ff_kpos]
    sub cx, bx
    mov si, op_name
    mov di, [ff_kc]
    call ff_rdat
    pop dx
    jc .r
    cmp ax, dx
    jae .r                      ; (CF = 0)
.no:
    stc
.r:
    ret

; ff_keep - the engine here, and the two parts kept, off the disk we stand on. A video
; module that was made ready goes: it comes from here in a quarter of a second, and
; stands in the kept claim, which may not move while it does. CF = 1: not, and nothing
; is kept
ff_keep:
    call ff_engine
    jc .r
    call ff_dropvid
    cmp word [ff_kc], 0         ; (the window's alone may be kept: ff_kshed)
    je .new
    call ff_kfreed
.new:
    mov ax, FF_KEEPKB * 64
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    jc .r
    mov [ff_kc], dx
    mov [ff_kcs], dx
    xor ax, ax
    mov [ff_kpos], ax
    mov ax, FF_PSHELL | (FF_PSHELL << 8) ; (the window's first: the module's behind it is
    call ff_kin                 ; what a launch may cut off - ff_kshed)
    jc .bad
    mov al, [ff_sh + FFSB_CARD]
    cmp al, FFK_HERC
    ja .bad
    add al, FF_PVIDEO
    mov ah, al
    call ff_kin
    jc .bad
    mov ax, [ff_kpos]
    mov cl, 4
    shr ax, cl
    mov [ff_kpar], ax
    mov dx, [ff_kc]
    mov bl, MEMP_REGROW
    call OSAPI_MEM_P
    call ff_kfree
    mov al, [ff_sh + FFSB_CARD] ; unpacked once and added up now, while a disk can still
    add al, FF_PVIDEO           ; be asked for: it may be another build's, of one size
    call ff_kchk
    jc .bad
    mov al, FF_PSHELL
    call ff_kchk
    jc .bad
.r:
    ret
.bad:
    call ff_kfreed
    stc
    ret

; ff_kchk - AL = a kept part: CF = 1, it does not unpack to what the build added up
ff_kchk:
    call ff_krec                ; (the window's part that is running may be a kept one
    push bx                     ; too: this is another)
    push word [bx + FFKR_SEG]
    mov word [bx + FFKR_SEG], 0
    push ax
    call ff_fetch
    pop ax
    jnc .sum
    call ff_krec                ; it does not unpack: the claim made for it goes back
    cmp word [bx + FFKR_SEG], 0 ; (0: there was none, and ff_drop would take the part
    je .no                      ; that is running)
    call ff_drop
.no:
    stc
    jmp short .out
.sum:
    push ax
    call ff_psum
    pop ax
    pushf
    call ff_drop
    popf
.out:
    pop ax
    pop bx
    mov [bx + FFKR_SEG], ax
    ret

; -----------------------------------------------------------------------------
; ff_sum - CX bytes at DX:BX: CF = 1, their words do not add up to AX. Asked once a
; press was made, and of what ff_ontimer reads, alone (FLIPPER-SPEC 85.5, 93.4).
; Clobbers AX, CX
; ff_sum1 - the same, asked always: a table's head and its code
; ff_sum0 - the sum itself: AX. Keeps the rest
; ff_psum - AL = a part's row, just fetched and unpacked: the same of it, against
; what the build added up (ff_psums). Clobbers AX, BX, CX, DX, SI
; -----------------------------------------------------------------------------
ff_psum:
    push ax
    call ff_pseg
    mov dx, ax
    pop ax
    call op_row
    mov cx, [si + OP_R_LEN]
    xor ah, ah
    mov bx, ax
    shl bx, 1
    mov ax, [ff_psums + bx]
    xor bx, bx
ff_sum:
    push ax
    mov al, [ff_moved]
    or al, [ff_bg]              ; (CF = 0)
    pop ax
    jz ff_sum1.r
ff_sum1:
    push ax
    call ff_sum0
    mov cx, ax
    pop ax
    cmp ax, cx
    je .r
    stc
.r:
    ret
ff_sum0:
    push cx
    push dx
    push si
    push ds
    mov si, bx
    mov ds, dx
    xor dx, dx
    test cl, 1                  ; (an odd one by itself: what lies behind it is
    jz .even                    ; nobody's)
    add si, cx
    mov dl, [si - 1]
    mov si, bx
.even:
    cld
    shr cx, 1
    shr cx, 1
    jnc .two
    lodsw
    add dx, ax
.two:
    jcxz .done
.l:
    lodsw
    add dx, ax
    lodsw
    add dx, ax
    loop .l
.done:
    mov ax, dx
    pop ds
    pop si
    pop dx
    pop cx
    ret

; =============================================================================
; WHOSE DISK
; =============================================================================
; ff_afresh - what the kernel keeps of the disk's sectors, gone: some may be another
; disk's, read while it was in and never mounted, and with the first one back it would
; answer with them (it knows a disk by its boot sector). Clobbers AX
ff_afresh:
    mov al, 0
    call OSAPI_DSK_CACHE
    mov al, DSK_RAH_AUTO
    call OSAPI_DSK_CACHE
    ret

; ff_stand - in the listed tables' folder, the volume asked whether it is still the one
; it was. CF = 1: there is none
ff_stand:
    mov dx, [ff_tdir]
ff_stand0:
    mov bl, [ff_hdrv]
    call OSAPI_FILE_GOTO_QM
    ret

; ff_dfind - the file named SI in the folder we stand in: [ff_fnd] = its entry. CF = 1:
; none. Keeps SI
ff_dfind:
    xor cx, cx
.next:
    push ds
    pop es
    mov di, ff_fnd
    xor al, al
    call OSAPI_FILE_FIND_SEQ
    jc .r
    xor bx, bx
.c:
    mov al, [si + bx]
    cmp al, [ff_fnd + bx]
    jne .next
    inc bx
    or al, al
    jnz .c
.r:
    ret

; ff_szeq - ZF = 1: the file found has the size at BX. Clobbers AX
ff_szeq:
    mov ax, [ff_fnd + 18]
    cmp ax, [bx]
    jne .r
    mov ax, [ff_fnd + 20]
    cmp ax, [bx + 2]
.r:
    ret

; ff_whose - at the entry: the folder and the drive, whether its disk can be changed,
; and the package's own file
ff_whose:
    call OSAPI_FILE_HERE
    mov [ff_hdir], dx
    mov [ff_tdir], dx
    mov [ff_hdrv], bl
    mov al, bl
    call OSAPI_VOL_KIND
    mov [ff_fixed], al          ; (VK_FIXED 1, VK_REMOVABLE 0)
    mov si, op_name
    call ff_dfind
    jc .r
    push ds
    pop es
    mov si, ff_fnd + 16
    mov di, ff_oclu             ; (and ff_osize behind it)
    movsw
    movsw
    movsw
.r:
    ret
%if VK_FIXED != 1 || VK_REMOVABLE != 0
 %error "ff_fixed is OSAPI_VOL_KIND's answer"
%endif

; ff_ishome - CF = 0: the disk in the drive is the game's, and we stand in its folder
ff_ishome:
    push es
    mov dx, [ff_hdir]
    call ff_stand0
    jc .r
    cmp word [ff_oclu], 0       ; (it had no file of its own there: not known, as
    je .r                       ; it always was)
    mov si, op_name
    call ff_dfind
    jc .r
    mov ax, [ff_fnd + 16]
    cmp ax, [ff_oclu]
    jne .no
    mov bx, ff_osize
    call ff_szeq
    jne .no
    cmp byte [ff_moved], 0      ; once a press was made, by its settings too: a
    je .r                       ; copy of the game's disk has its own
    cmp byte [ff_shon], 0       ; (no buffer to read them into: not now)
    je .no
    cmp byte [ff_cfgwhy], FFCF_UNREAD ; (never read: there is no sum to hold it to, and
    jae .r                      ; nothing is written to it)
    call ff_cfgget
    jnc .sum
    cmp ax, FERR_NOENT          ; (one that will not be read is not known for ours)
    jne .no
.sum:
    cmp dx, [ff_cfgsum]
    je .r                       ; (CF = 0)
.no:
    stc
.r:
    pop es
    ret

; ff_there - BX = the table's record, [ff_fname] its file: CF = 1, its disk is not in
; the drive. Asked only once a press was made, and then of the disk itself, not of what
; the kernel keeps of it. ff_there1 asks so whatever was pressed
ff_there:
    cmp byte [ff_moved], 0
    je ff_there1.r
ff_there1:
    call ff_afresh              ; (AX)
    push bx
    call ff_stand
    pop bp
    jc .r
    mov si, ff_fname
    call ff_dfind
    jc .r
    lea bx, [bp + FFYT_FSIZE]
    call ff_szeq
    je .r
    stc
.r:
    ret

; ff_still - before a launch uses a table that was made ready: is that table in the drive
; yet? The hand that changes a disk need not press, and one changed while the motor
; still turned the kernel does not notice: so its file is asked for of the disk itself,
; and its head's sum (which has the directory's in it, and they every chunk's) is that
; of the one in hand - two disks may each have a 640K.FFT of one size. If not, what is
; ready is forgotten and the launch reads what is in the drive, as it would have. A step
; that met the wrong disk (ff_doubt) left the kernel standing on it: then the drive is
; asked though nothing is ready
ff_still:
    cmp byte [ff_fixed], 0
    jne .r
    mov al, [ff_tabin]
    or al, [ff_doubt]
    jz .r
    mov byte [ff_doubt], 0
    call ff_shselrec
    jc .f
    cmp byte [ff_moved], 0      ; (after a press ff_there has asked, this moment)
    jne .head
    call ff_there1
    jc .f
.head:
    cmp byte [ff_tabin], 0
    je .r
    cmp byte [ff_shin], 0       ; (read where the settings are: ff_cfgget)
    je .f
    xor ax, ax
    xor dx, dx
    mov cx, 1024
    mov si, ff_fname
    mov di, [ff_wds]
    mov bx, [ff_wbuf]
    add bx, FFSH_BUFSZ - FFSH_HEADB
    push bx
    push di
    call ff_rdat
    pop es
    pop bx
    jc .f
    cmp ax, 1024
    jb .f
    mov ax, [es:bx + FFT_SUM]
    mov es, [ff_eds]
    mov si, [ff_ehead]
    cmp ax, [es:si + FFT_SUM]
    je .r
.f:
    mov byte [ff_tabin], 0
.r:
    ret

; ff_home - CF = 0: the disk in the drive is the game's, asked of the disk itself
ff_home:
    call ff_afresh
    jmp ff_ishome

; ff_kept - what the window says of scores that wait for the game's disk
ff_kept:
    mov al, [ff_sh + FFSB_AWAY]
    shl al, 1
    and al, [ff_cfgdirty]
    jz .r
    mov al, [ff_err]
    or al, [ff_sh + FFSB_MSG]
    jnz .r
    mov byte [ff_sh + FFSB_MSG], FFSM_KEPT
.r:
    ret

; -----------------------------------------------------------------------------
; ff_reload - the button
; -----------------------------------------------------------------------------
ff_reload:
    mov byte [ff_err], FFERR_NONE
    mov byte [ff_sh + FFSB_ERR], FFERR_NONE
    mov byte [ff_sh + FFSB_MSG], 0
    mov byte [ff_asked], 0
    mov byte [ff_tabin], 0      ; (whatever stood ready was of the disk before,
    mov byte [ff_pre], FFPR_DONE ; and nothing is read till a disk's tables are listed)
    call ff_afresh
    xor dx, dx                  ; THE VOLUME AFRESH: whatever is in the drive now
    mov bl, [ff_hdrv]
    call OSAPI_FILE_GOTO
    jc .none
    call ff_ishome
    sbb al, al                  ; AL = 0 the game's, 0FFh another
    cmp byte [ff_fixed], 0
    jne .list
    mov byte [ff_moved], 1
    cmp byte [ff_krow + FFKR_ROW], 0
    jne .list
    ; NOT KEPT YET (or given up to a launch): the parts are read off the game's own disk, or
    ; off any with the same FLIPPER.O88 in its root. A DISK'S TABLES ARE LISTED ALL THE SAME
    ; where they cannot be: no such file on it, or no memory for a launch now. What a
    ; launch then lacks, Play says (ff_shplay)
    mov word [op_clb], 0        ; (another disk's clusters may be another size)
    push ax
    call ff_pick
    jc .cannot
    call ff_shtid               ; (what the listed table takes, where that is known: its
    cmp al, [ff_needt]          ; disk may have gone)
    jne .fits
    call ff_memory
    jb .cannot
.fits:
    pop ax
    or al, al
    jnz .other
    push ax
    cmp byte [ff_sh + FFSB_AWAY], 0 ; (another disk's is listed: it is not on this one)
    jne .own
    call ff_shselrec
    jc .own
    call ff_there1              ; (a disk may look like the game's by that file, and the
    jnc .own                    ; table that is listed not be on it)
    pop ax
.other:                         ; the disk was changed BEFORE the press: that is the
    xor dx, dx                  ; second press too
    call ff_stand0
    jc .none
    call ff_pkg
    jc .away
    call ff_keep
.away:
    mov byte [ff_err], FFERR_NONE ; (ff_engine's)
    mov al, 0FFh
    jmp short .list
.own:
    pop ax
    call ff_keep
    mov ah, FFSM_PART
    jc .say
    call ff_cfghome             ; (it may be back from another's tables, with a score)
    mov ah, FFSM_CHANGE
.say:
    mov [ff_sh + FFSB_MSG], ah
    ret
.none:
    mov word [ff_sh + FFSB_NTAB], 0
    mov word [ff_sh + FFSB_PICH], 0
    mov byte [ff_sh + FFSB_AWAY], 1
    mov ah, FFSM_NODISK
    jmp short .say
.cannot:
    mov byte [ff_err], FFERR_NONE
    pop ax
.list:                          ; ...AND EVERY OTHER: its tables
    neg al
    mov [ff_sh + FFSB_AWAY], al
    mov dx, [ff_hdir]
    jz .at
    xor dx, dx
.at:
    mov [ff_tdir], dx
    call ff_stand
    mov word [ff_sh + FFSB_CFG + FFY_PICR], 0 ; (a table's picture is looked for afresh)
    call ff_shlist
    mov byte [ff_pre], FFPR_PIC
    jmp ff_kept

; ff_cfghome - what waits to be written, if the game's disk is in, whosever tables are
; listed
ff_cfghome:
    mov al, [ff_sh + FFSB_AWAY]
    push ax
    mov byte [ff_sh + FFSB_AWAY], 0
    call ff_cfgflush
    pop ax
    mov [ff_sh + FFSB_AWAY], al
    ret

; ff_pkg - in the folder we stand in: CF = 0, a FLIPPER.O88 of the game's size
ff_pkg:
    mov si, op_name
    call ff_dfind
    jc .r
    mov bx, ff_osize
    call ff_szeq
    je .r
    stc
.r:
    ret

; ff_onclose - WC_ONCLOSE: scores that have nowhere to go hold the window once. Not the
; ones the window has said this disk will not take
ff_onclose:
    test byte [ff_sh + FFSB_FLAGS], FFSBF_SET
    jz .set                     ; (closed from the options, one changed: it is owed)
    and byte [ff_sh + FFSB_FLAGS], ~FFSBF_SET
    or byte [ff_cfgdirty], 2
.set:
    test byte [ff_cfgdirty], 2
    jz .ok
    push es
    push si
    mov al, [ff_sh + FFSB_MSG]
    push ax
    mov byte [ff_sh + FFSB_MSG], FFSM_CLOSE
    mov byte [ff_sh + FFSB_PAGE], 0 ; (the page that has the sentence)
    call ff_cfghome             ; (their disk may be back)
    pop ax
    cmp byte [ff_cfgdirty], 0
    je .go
    cmp byte [ff_sh + FFSB_MSG], FFSM_NOWR
    jne .ask
    cmp al, FFSM_NOWR
    je .go
.ask:
    xor byte [ff_asked], 1
    jz .go
    call ff_shface
    pop si
    pop es
    stc
    ret
.go:
    pop si
    pop es
.ok:
    clc
    ret
