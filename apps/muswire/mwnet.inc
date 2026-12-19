; =============================================================================
; os8088 - apps/muswire/mwnet.inc - Music Wire's half of The Wire's client,
;                                   the wake handler and the file work
;                                   (SPEC.md 147.1, 147.7)
;
; apps/thewire/wrhttp.inc is included UNCHANGED (147.1) and reads a fixed set
; of names; muswire.asm and this file supply them all:
;   - the WK_*/WS_*/WW_* numbers and the buffers (muswire.asm, The Wire's
;     values and its bss order);
;   - wr_sv, wr_sput, wr_snum (muswire.asm), wr_geom (= mw_geom), wr_dstat
;     (= the LCD, mwdraw.inc);
;   - wr_afeed, wr_selrec and wr_stemcopy, here.
;
; WHAT A TRANSFER IS FOR is [mw_req]: a list and a song are both the client's
; WK_CAT - one claim, a body no longer than it - into the list claim at 0 and
; at MW_INFOOFF; a module is WK_ARC, whose bytes go one at a time to
; wr_afeed below.
; =============================================================================

; -----------------------------------------------------------------------------
; wr_afeed - ONE BYTE OF A MODULE (the WORKER, inside wr_take)
; in:  AL = the byte, ES = [wr_dseg] = the piece claim; [wr_got] = the bytes
;      before this one
; out: every register kept (wr_take's CX/SI are its cursor)
;
; The piece is MW_GBUF bytes. When it fills the worker PAUSES (WS_PAUSE,
; WW_PIECE) and the UI task writes it out, empties it and resumes - wrarc.inc's
; pause, with a piece of one file where The Wire has an entry. NOT ON THE LAST
; BYTE: that pause would leave the worker to RECV from a peer that has closed,
; which the client reads as a lost connection. The completion writes the
; last piece instead.
;
; AND NEVER PAST WHAT IT SAID: wr_take's archive arm does not bound the body
; by Content-Length (wrarc.inc's unpacker does that itself), so this does -
; a server that sends more than it promised fails the transfer before the
; extra byte is stored anywhere.
; -----------------------------------------------------------------------------
wr_afeed:
    push bx
    push dx
    mov bx, [wr_got+2]                  ; --- past the promised length?
    cmp bx, [wr_clen+2]
    jb .room
    ja .over
    mov bx, [wr_got]
    cmp bx, [wr_clen]
    jae .over
.room:
    mov bx, [mw_gfill]
    cmp bx, MW_GBUF
    jae .over                           ; (unreachable: the pause below)
    mov [es:bx], al
    inc bx
    mov [mw_gfill], bx
    cmp bx, MW_GBUF
    jb .out
    mov bx, [wr_got]                    ; --- full: the last byte of all?
    mov dx, [wr_got+2]
    add bx, 1
    adc dx, 0
    cmp dx, [wr_clen+2]
    jb .pause
    ja .out
    cmp bx, [wr_clen]
    jae .out                            ; yes: the completion writes it
.pause:
    mov byte [wr_apw], WW_PIECE
    mov byte [wr_state], WS_PAUSE
    jmp short .out
.over:
    mov word [wr_msg], wr_s_lost
    mov byte [wr_state], WS_FAIL
.out:
    pop dx
    pop bx
    ret

; --- wr_selrec - ES:SI = the dword WK_ARC's Content-Length must equal --------
; (wr_hdrdone's archive check, the WORKER). The MWI1's size is NOT the length:
; it is the archive page's rounded figure until the proxy has the module
; (147.4), and the live proxy's is a nearest-rounding that can fall a few
; bytes SHORT of the body. So /get's own Content-Length is the length, and
; what is checked is the proxy's ceiling: up to MW_MAXGET SI names wr_clen
; itself, which equals itself; past it SI names mw_maxget, which it does not,
; and the transfer fails before a byte is stored. wr_afeed stops at
; Content-Length; a module longer than the disk-space check's estimate fails
; in os88wseq's write, which deletes the partial file (mw_dlend). Nothing is
; written here: the UI task reads [mw_gsize] while this runs.
wr_selrec:
    push ax
    push ds
    pop es
    mov si, wr_clen
    mov ax, [wr_clen+2]
    cmp ax, MW_MAXGET >> 16
    jb .out
    ja .over
    cmp word [wr_clen], MW_MAXGET & 0xFFFF
    jbe .out
.over:
    mov si, mw_maxget
.out:
    pop ax
    ret
mw_maxget:  dd MW_MAXGET

wr_stemcopy equ mw_ret                  ; WK_PIC and WK_XCAT's: never asked for

; =============================================================================
; STARTING A TRANSFER - the UI task; no drawing here (the caller redraws)
; =============================================================================

; --- mw_halt - whatever is in flight stops, and the socket goes back ---------
mw_halt:
    inc byte [wr_gen]
    mov byte [wr_state], WS_IDLE
    jmp wr_hclose

; --- mw_fetch - the list of source [mw_src], page AX -------------------------
; out: CF = 1 nothing started (no network, a download running, no claim)
mw_fetch:
    call wr_sv
    cmp byte [mw_nodrv], 0
    jne .no
    cmp byte [mw_dl], 0
    jne .busy
    cmp word [mw_lseg], 0
    je .no
    mov bx, ax                          ; BX = the page
    mov al, [mw_src]
    mov [mw_srcf], al
    xor ah, ah
    mov di, wr_f_cat                    ; 'list?src=<S>&p=<P>[&q=<Q>]'
    mov si, mw_q_list
    call wr_sput
    mov si, ax
    shl si, 1
    mov al, [mw_srck + si]              ; the row's kind...
    mov cl, [mw_srck + si + 1]          ; ...and its argument
    cmp al, MSK_SRC
    je .src
    mov si, mw_q_genre
    call wr_sput
    jmp short .page
.src:
    xor ch, ch
    mov si, cx
    shl si, 1
    mov si, [mw_srcq + si]
    call wr_sput
.page:
    mov si, mw_q_page
    call wr_sput
    mov ax, bx
    call wr_snum
    mov si, [mw_src]
    and si, 0xFF
    shl si, 1
    cmp byte [mw_srck + si], MSK_GENRE
    je .genre
    cmp si, 2 * MWS_SEARCH
    jne .done
    mov si, mw_q_q                      ; --- &q=, the user's text encoded
    call wr_sput
    call mw_qenc
    jmp short .done
.genre:
    mov si, mw_q_q
    call wr_sput
    mov al, cl
    xor ah, ah
    call wr_snum
.done:
    mov byte [di], 0
    mov word [mw_n], 0                  ; THE OLD LIST GOES NOW: the claim is
    mov word [mw_sel], 0xFFFF           ; about to be overwritten under it
    mov word [mw_top], 0
    mov byte [mw_lib], 0
    mov byte [mw_iok], 0
    mov word [mw_page], bx
    mov word [mw_total], 0
    mov word [mw_pages], 0              ; 0 = no list understood (yet): Next
    mov byte [mw_req], MQ_LIST          ; grey, Prev still back to page - 1
    mov ax, [mw_lseg]
    xor bx, bx
    mov cx, MW_LISTMAX
    mov dx, WK_CAT
    call wr_start
    clc
    ret
.busy:
    mov si, mw_r_busy
    call mw_toast
.no:
    stc
    ret

; --- mw_qenc - [mw_query] encoded onto DS:DI (SPEC.md 147.2) ----------------
mw_qenc:
    push ax
    push cx
    push si
    mov si, mw_query
    xor cx, cx
    mov cl, [mw_qlen]
    jcxz .out
.c:
    lodsb
    cmp al, ' '
    jne .ns
    mov al, '+'
    jmp short .put
.ns:
    cmp al, '-'
    je .put
    cmp al, '_'
    je .put
    cmp al, '.'
    je .put
    cmp al, '0'
    jb .pct
    cmp al, '9'
    jbe .put
    cmp al, 'A'
    jb .pct
    cmp al, 'Z'
    jbe .put
    cmp al, 'a'
    jb .pct
    cmp al, 'z'
    jbe .put
.pct:
    mov byte [di], '%'
    inc di
    push ax
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    call .hex
    pop ax
    and al, 0x0F
    call .hex
    jmp short .next
.put:
    mov [di], al
    inc di
.next:
    loop .c
.out:
    pop si
    pop cx
    pop ax
    ret
.hex:
    add al, '0'
    cmp al, '9'
    jbe .h
    add al, 'A' - '0' - 10
.h:
    mov [di], al
    inc di
    ret

; --- mw_infogo - the selected record's MWI1 ----------------------------------
mw_infogo:
    call wr_sv
    cmp byte [mw_nodrv], 0
    jne .out
    cmp byte [mw_dl], 0                 ; the one socket is the download's
    jne .out
    cmp byte [mw_lib], 0
    jne .out
    mov ax, [mw_sel]
    cmp ax, [mw_n]
    jae .out
    call mw_lrec                        ; ES:SI = the record
    mov ax, [es:si+MR_ID]
    mov dx, [es:si+MR_ID+2]
    mov [mw_infoid], ax
    mov [mw_infoid+2], dx
    mov di, wr_f_cat
    mov si, mw_q_info
    call wr_sput
    call mw_dnum
    mov byte [di], 0
    mov byte [mw_iok], 0
    mov byte [mw_req], MQ_INFO
    mov ax, [mw_lseg]
    mov bx, MW_INFOOFF
    mov cx, MW_INFOSZ
    mov dx, WK_CAT
    call wr_start
.out:
    ret

; --- mw_infowant - a selection moved: ask for its MWI1 once it rests ---------
mw_infowant:
    push ax
    push bx
    mov byte [mw_iok], 0
    cmp byte [mw_lib], 0
    jne .out
    mov byte [mw_infoq], 1
    mov bx, [wr_win]
    mov ax, MW_INFOT
    call OSAPI_WM_TIMER
.out:
    pop bx
    pop ax
    ret

; =============================================================================
; THE WAKE (OSAPI_WM_ONWAKE) - the UI task, the gfx lock NOT held
; =============================================================================
mw_onwake:
    call wr_sv
    cmp byte [mw_launchq], 0            ; --- a Play queued from a click: the
    je .nolaunch                        ; launch takes the lock itself
    mov byte [mw_launchq], 0
    call mw_launch
.nolaunch:
    cmp byte [mw_ready], 0
    jne .wake
    mov byte [mw_ready], 1              ; --- the first kick
    call mw_cfgload
    call mw_netck
    mov ax, MW_LCLAIM
    call mw_claim
    jc .first
    mov [mw_lseg], dx
    mov ax, mw_reloc                    ; ...and it may move (SPEC.md 66)
    call OSAPI_MEM_MOVABLE
    mov ax, 1
    call mw_fetch
.first:
    jmp .redraw
.wake:
    mov al, [wr_wake]
    or al, al
    jz .out
    mov [mw_wake0], al                  ; BANK IT, then CLEAR, then act: acting
    mov byte [wr_wake], WW_NONE         ; starts the next transfer (92.5)
    mov ah, [mw_req]
    cmp ah, MQ_GET
    je .get
    cmp al, WW_DONE
    jne .failed
    cmp ah, MQ_LIST
    je .list
    cmp ah, MQ_INFO
    jne .out
    call mw_infock                      ; --- a song
    jmp short .redraw
.list:
    call mw_listck                      ; --- a list: its first song selected
    jc .redraw                          ; and asked about
    cmp word [mw_n], 0
    je .redraw
    mov word [mw_sel], 0
    call mw_infogo
    jmp short .redraw
.failed:
    cmp ah, MQ_LIST                     ; a list that did not come is no list;
    jne .redraw                         ; a song's leaves the list as it was
    mov word [mw_n], 0                  ; ([wr_msg] says why, on the LCD)
    jmp short .redraw
.get:
    cmp al, WW_PIECE
    jne .gend
    call mw_dlpiece                     ; --- one piece: written, then resumed
    jnc .out
    jmp short .redraw
.gend:
    cmp al, WW_DONE
    jne .gfail
    call mw_dldone
    jmp short .redraw
.gfail:
    cmp word [wr_msg], wr_nmsg          ; /get's 415 is the module, not the
    jne .gf                             ; network (147.2): said plainly
    cmp word [wr_code], 415
    jne .gf
    mov word [wr_msg], mw_r_not4
.gf:
    call mw_dlfail
.redraw:
    call OSAPI_GFX_LOCK
    call mw_arm
    call mw_dall
    call OSAPI_GFX_UNLOCK
    cmp byte [mw_launchq], 0            ; a download Play waited for
    je .out
    mov byte [mw_launchq], 0
    call mw_launch
.out:
    ret

; --- mw_listck - the MWL1 that just landed: CF = 1 refused -------------------
mw_listck:
    mov word [mw_n], 0
    mov es, [mw_lseg]
    cmp word [es:0], 'MW'
    jne .bad
    cmp word [es:2], 'L1'
    jne .bad
    cmp byte [es:4], 1
    jne .bad
    mov al, [es:ML_N]
    cmp al, MW_MAXREC
    ja .bad
    xor ah, ah
    mov cx, ax
    mov dx, 64
    mul dx
    add ax, 16
    cmp ax, [wr_catlen]                 ; EXACTLY 16 + 64N (147.3)
    jne .bad
    mov ax, [es:ML_PAGES]
    or ax, ax
    jz .bad
    mov [mw_pages], ax
    mov ax, [es:ML_PAGE]
    or ax, ax
    jz .bad
    mov [mw_page], ax
    mov ax, [es:ML_TOTAL]
    mov [mw_total], ax
    mov [mw_n], cx
    clc
    ret
.bad:
    mov word [mw_pages], 0              ; no list: Next has nowhere to go
    mov word [wr_msg], mw_r_badlist
    stc
    ret

; --- mw_infock - the MWI1 that just landed is this selection's? --------------
mw_infock:
    mov byte [mw_iok], 0
    cmp word [wr_catlen], MW_INFOSZ
    jne .bad
    mov es, [mw_lseg]
    cmp word [es:MW_INFOOFF], 'MW'
    jne .bad
    cmp word [es:MW_INFOOFF+2], 'I1'
    jne .bad
    mov ax, [es:MW_INFOOFF+MI_ID]
    cmp ax, [mw_infoid]
    jne .bad
    mov ax, [es:MW_INFOOFF+MI_ID+2]
    cmp ax, [mw_infoid+2]
    jne .bad
    mov byte [mw_iok], 1
    ret
.bad:
    mov word [wr_msg], mw_r_badinfo
    ret

; --- mw_dall - everything that follows the state (a lock hold, armed) --------
mw_dall:
    call mw_dchooser
    call mw_dlist
    call mw_dstext
    call mw_dsttext
    call mw_dbtns
    cmp byte [mw_hid], 0
    jne .r
    call wr_dstat
.r:
    ret

; =============================================================================
; DOWNLOAD... (SPEC.md 147.7)
; =============================================================================

; --- mw_dlprep - the selected song's MWI1 banked for a transfer ------------
; out: CF = 0 and [mw_gsize] [mw_dlid] [mw_dlname] [mw_dltitle] are this
;      song's; CF = 1 and SI = the toast (too big, or no size). Both
;      Download... and Play from memory start here: the selection may move
;      while the chooser is up or the song is on its way, so nothing after
;      reads the list again.
mw_dlprep:
    push ax
    push cx
    push dx
    push di
    push es
    mov si, mw_r_toobig
    mov es, [mw_lseg]
    mov di, MW_INFOOFF
    test byte [es:di+MI_FLAGS], MIF_TOOBIG
    jnz .no
    mov ax, [es:di+MI_SIZE]
    mov dx, [es:di+MI_SIZE+2]
    mov cx, ax
    or cx, dx
    jz .no
    cmp dx, MW_MAXGET >> 16
    ja .no
    jb .ok
    or ax, ax
    jnz .no
.ok:
    mov [mw_gsize], ax                  ; BANKED NOW
    mov [mw_gsize+2], dx
    mov ax, [es:di+MI_ID]
    mov [mw_dlid], ax
    mov ax, [es:di+MI_ID+2]
    mov [mw_dlid+2], ax
    push di                             ; the default name, upper case, 8.3:
    mov ax, [mw_sel]                    ; THE LIST'S, which the proxy made
    call mw_lrec                        ; unique within it (147.3) - the MWI1's
    add si, MR_FILE                     ; may be the bare one
    mov di, mw_dlname
    mov cx, 12
    call mw_fput
    mov byte [di], 0
    pop si
    mov di, mw_dlname
.up:
    mov al, [di]
    or al, al
    jz .uped
    call mw_upper
    mov [di], al
    inc di
    jmp short .up
.uped:
    add si, MI_TITLE
    mov di, mw_dltitle
    mov cx, 31
    call mw_fput
    mov byte [di], 0
    clc
    jmp short .out
.no:
    stc
.out:
    pop es
    pop di
    pop dx
    pop cx
    pop ax
    ret

; --- mw_dlask - Download... pressed: the Save chooser, on the list's name ----
; Lock held. It saves and does not play (147.7).
mw_dlask:
    call wr_sv
    call mw_dlprep
    jc .say
    call mw_tolib                       ; the chooser opens where the
                                        ; library is (CF: where it stands)
    mov al, FDLG_SAVE
    mov bx, [wr_win]
    mov di, mw_saved
    mov si, mw_dlname
    call OSAPI_FILE_DLG                 ; it does NOT block (SPEC.md 38.6)
    jnc .out
    mov si, mw_r_dlg
.say:
    call mw_toast
.out:
    ret

; -----------------------------------------------------------------------------
; mw_saved - the Save chooser's completion (SPEC.md 38.6)
; in:  AL = the mode, SI = our window, ES:DI = the chosen name (KERNEL seg,
;      valid for this call only); the UI task, the gfx lock HELD, and the
;      instance now stands in the folder chosen
; -----------------------------------------------------------------------------
mw_saved:
    call wr_sv
    mov si, di                          ; the name, through ES, FIRST
    mov di, mw_dlname
    mov cx, 12
.c:
    es lodsb
    call mw_upper
    mov [di], al
    or al, al
    jz .named
    inc di
    loop .c
    mov byte [di], 0
.named:
    push ds
    pop es
    cmp byte [mw_dl], 0                 ; (the chooser is one at a time, but a
    jne .out                            ; download began some other way)
    call OSAPI_FILE_DFREE               ; DX:AX free, BX spc (written)
    jc .wfail
    cmp dx, [mw_gsize+2]
    ja .room
    jb .noroom
    cmp ax, [mw_gsize]
    jb .noroom
.room:
    mov byte [mw_have], 0               ; the last one may be overwritten
    call mw_dlgo                        ; CF = 1: it said why itself
    jmp short .redraw
.wfail:
    call mw_wrotemsg
    jmp short .redraw
.noroom:
    mov si, mw_r_space
    call mw_toast
.redraw:
    call mw_arm
    call mw_dall
.out:
    ret

; -----------------------------------------------------------------------------
; mw_dlgo - the transfer: [mw_dlid] into [mw_dlname] in the folder the
; instance stands in, under one OSAPI_FS_OP bar (SPEC.md 12.8.10), written by
; the UI task a piece at a time (147.7). Download... aims it at the folder
; the Save chooser left us in; Play from memory at the store's root (147.11).
; out: CF = 0 started; CF = 1 nothing started, the piece given back, and the
;      reason already toasted or on the LCD. Lock held; no drawing here.
; -----------------------------------------------------------------------------
mw_dlgo:
    call wr_sv
    mov ax, MW_GBUF
    call mw_claim
    jc .nomem
    mov [mw_gseg], dx
    mov si, mw_dlname
    mov di, mw_ws
    mov bx, mw_wbuf
    mov cx, MW_WBUF
    call os88_wseq_open                 ; the file, created empty, HERE
    jc .openfail
    mov dx, [mw_gseg]                   ; the piece may move between pieces
    mov ax, mw_reloc
    call OSAPI_MEM_MOVABLE
    mov dx, [mw_gsize+2]                ; ONE bar over the whole transfer
    mov cx, [mw_gsize]                  ; (SPEC.md 12.8.10)
    call OSAPI_FS_OP
    mov byte [mw_fsop], 1
    jnc .bar
    mov byte [mw_fsop], 0               ; refused: the download goes on
.bar:
    call OSAPI_FILE_HERE                ; DX = the folder, BL = the volume
    mov [mw_dldir], dx
    mov [mw_dlvol], bl
    mov di, wr_fname                    ; get?id=<N>
    mov ax, [mw_dlid]
    mov dx, [mw_dlid+2]
    call mw_dnum
    mov byte [di], 0
    mov word [mw_gfill], 0
    mov byte [mw_dl], 1
    mov byte [mw_req], MQ_GET
    mov ax, [mw_gseg]
    xor bx, bx
    mov cx, MW_GBUF
    mov dx, WK_ARC
    call wr_start
    mov word [mw_pbw], 0xFFFF           ; the LCD's bar from empty
    clc
    ret
.openfail:
    mov dx, [mw_gseg]
    call OSAPI_MEM_FREE
    mov word [mw_gseg], 0
    call mw_wrotemsg
    stc
    ret
.nomem:
    mov si, mw_r_mem
    call mw_toast
    stc
    ret

; --- mw_wrotemsg - 'Could not write NAME' as the LCD's message ---------------
mw_wrotemsg:
    push bx
    push si
    mov si, mw_r_wrote
    mov bx, mw_dlname
    call mw_namemsg
    pop si
    pop bx
    ret

; --- mw_wput - the piece's [mw_gfill] bytes to the stream; CF = 1 failed -----
; The claim is PINNED across the call: os88_wseq_put holds ES:SI over it
; across WRITE_SEQ, whose sector cache claims (SPEC.md 66.5.7.1)
mw_wput:
    push ax
    push cx
    push dx
    push si
    push di
    push es
    mov dx, [mw_gseg]
    xor ax, ax
    call OSAPI_MEM_MOVABLE              ; pinned
    mov es, [mw_gseg]
    xor si, si
    mov cx, [mw_gfill]
    mov di, mw_ws
    call os88_wseq_put
    pushf
    mov dx, [mw_gseg]
    mov ax, mw_reloc
    call OSAPI_MEM_MOVABLE              ; movable again
    popf
    mov word [mw_gfill], 0
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop ax
    ret

; --- mw_dlpiece - WW_PIECE: write it, resume the worker. CF = 1 it failed ---
mw_dlpiece:
    call mw_wput
    jc .bad
    mov byte [wr_state], WS_BODY        ; **AND ONLY NOW MAY THE WORKER RUN**
    clc
    ret
.bad:
    call mw_halt
    call mw_wrotemsg
    call mw_dlend
    stc
    ret

; --- mw_dldone - WW_DONE: the last piece, the close, the outcome -------------
mw_dldone:
    call mw_wput
    jc .bad
    mov di, mw_ws
    call os88_wseq_close
    jc .bad2
    mov byte [mw_dl], 0
    call mw_dlfree
    mov si, mw_dlid                     ; the song now on a disk or the store
    cmp byte [mw_mem], 0
    jne .mem
    mov di, mw_dkid                     ; --- DOWNLOAD...: the disk's song,
    call mw_bank                        ; banked apart from the store's
    mov byte [mw_have], 1
    mov ax, [mw_dldir]                  ; THE LIBRARY is where it went
    mov [mw_libdir], ax
    mov al, [mw_dlvol]
    mov [mw_libvol], al
    mov byte [mw_libok], 1
    mov si, mw_s_saved                  ; 'Saved NAME' - and nothing plays
    mov bx, mw_dlname
    jmp short mw_namemsg
.mem:
    mov byte [mw_mem], 0                ; --- PLAY FROM MEMORY (147.11 step 5)
    mov di, mw_mid
    call mw_bank
    mov al, [mw_dlvol]
    mov [mw_mvol], al
    call mw_home
    jmp mw_mlaunch
.bad:
    mov di, mw_ws
.bad2:
    call mw_wrotemsg
    jmp short mw_dlend

; --- mw_bank - the dword id at SI and [mw_dlname] after it, to DI ----------
; (mw_dkid/mw_dkname and mw_mid/mw_mname are each an id and its name)
mw_bank:
    push cx
    push es
    push ds
    pop es
    movsw
    movsw
    mov si, mw_dlname
    mov cx, 7
    rep movsw
    pop es
    pop cx
    ret

; --- mw_namemsg - '<SI><BX>' as the LCD's message: a head and a file name --
mw_namemsg:
    push si
    push di
    mov di, mw_omsg
    call wr_sput
    mov si, bx
    call wr_sput
    mov word [wr_msg], mw_omsg
    pop di
    pop si
    ret

; --- mw_dlfail - WW_FAIL: the client's message stands ------------------------
mw_dlfail:
    ; falls into mw_dlend

; --- mw_dlend - a transfer that did not finish: no partial file left - and a
; Play from memory's store given back when it is ours and now empty --------
mw_dlend:
    cmp byte [mw_dl], 0
    je .r
    mov byte [mw_dl], 0
    mov di, mw_ws
    call os88_wseq_close                ; (its answer does not matter now)
    mov si, mw_dlname
    call OSAPI_FILE_DELETE
    call mw_dlfree
    cmp byte [mw_mem], 0
    je .r
    mov byte [mw_mem], 0
    call mw_home
    jmp mw_mgive
.r:
    ret

; --- mw_dlfree - the bar closed and the piece given back ---------------------
mw_dlfree:
    cmp byte [mw_fsop], 0
    je .nobar
    mov byte [mw_fsop], 0
    xor cx, cx
    xor dx, dx
    call OSAPI_FS_OP
.nobar:
    mov dx, [mw_gseg]
    or dx, dx
    jz .r
    mov word [mw_gseg], 0
    call OSAPI_MEM_FREE
.r:
    ret

; =============================================================================
; PLAY (SPEC.md 147.7, 21.5.3)
; =============================================================================

; --- mw_docset - the document: SI = its NUL name, AX = folder, BL = volume ---
mw_docset:
    push cx
    push si
    push di
    mov [mw_doc + 13], ax               ; FIRST: the copy below runs in AL
    mov di, mw_doc                      ; (a twelve-byte name left its last
    mov cx, 12                          ; letter in the folder's low byte)
.c:
    mov al, [si]
    mov [di], al
    or al, al
    jz .z
    inc si
    inc di
    loop .c
    mov byte [di], 0
.z:
    pop di
    pop si
    mov [mw_doc + 15], bl
    pop cx
    ret

; --- mw_launch - OSAPI_PKG_START's document arm: THE UI TASK, NO LOCK --------
; The empty name lets the extension pick the program: .MOD is Tracker's
; (kernel/assoc.inc). CF = 1 is "nothing here opens it".
mw_launch:
    call wr_sv
    push ds
    pop es
    mov di, mw_doc
    mov si, mw_empty
    xor cx, cx
    xor dx, dx
    call OSAPI_PKG_START
    jnc .out
    mov si, mw_r_noplay
    call mw_toast
.out:
    ret

;  --- mw_golaunch - SI = the NUL name, AX = folder, BL = volume: Tracker on
; it at the next wake. PKG_START may not hold the lock, and a click does.
mw_golaunch:
    call mw_docset
    mov byte [mw_launchq], 1
    push bx
    mov bx, [wr_win]
    call OSAPI_WM_WAKE
    pop bx
    ret

; --- mw_play - Play: the library's file, the downloaded one, the store's, or
; fetch it into the store first (SPEC.md 147.7, 147.11). Lock held (a click,
; a key, a menu pick), and mw_do has asked the predicate already.
mw_play:
    call wr_sv
    mov ax, [mw_sel]
    cmp ax, [mw_n]
    jae .nosel
    call mw_lrec                        ; ES:SI = the record
    cmp byte [mw_lib], 0
    je .store
    add si, MR_FILE                     ; --- the LIBRARY: the file is here
    mov di, mw_line                     ; (the name out of the claim first)
    mov cx, 12
    call mw_fput
    mov byte [di], 0
    mov si, mw_line
    jmp short .lib
.store:
    call mw_ondisk                      ; --- the one Download... saved?
    jne .mem
    mov si, mw_dkname
.lib:
    mov ax, [mw_libdir]
    mov bl, [mw_libvol]
    jmp mw_golaunch
.mem:
    call mw_instore                     ; --- already in the store: no fetch
    jc .fetch
    jmp mw_mlaunch
.fetch:
    jmp mw_memplay                      ; --- into memory, then Tracker
.nosel:
    mov si, mw_r_nosel
    jmp mw_toast

; --- mw_isid - ZF = 1: the record at ES:SI is the song whose id is at DS:DI -
mw_isid:
    push ax
    mov ax, [es:si+MR_ID]
    cmp ax, [di]
    jne .r
    mov ax, [es:si+MR_ID+2]
    cmp ax, [di+2]
.r:
    pop ax
    ret

; --- mw_ondisk - ZF = 1: the record at ES:SI is the one Download... saved ---
mw_ondisk:
    cmp byte [mw_have], 1
    jne .r
    push di
    mov di, mw_dkid
    call mw_isid
    pop di
.r:
    ret

; --- mw_known - ZF = 1: the record at ES:SI is on a disk or in the store, by
; what Music Wire banked and nothing it must ask a driver - the PREDICATE's
; test, which every paint runs (mw_instore asks at the click)
mw_known:
    call mw_ondisk
    je .r
    cmp byte [mw_mvol], 0xFF
    jne .m
    or sp, sp                           ; ZF = 0: nothing in the store
    ret
.m:
    push di
    mov di, mw_mid
    call mw_isid
    pop di
.r:
    ret

; --- mw_instore - CF = 0: the record at ES:SI is the store's song, and the
; store it was put on is still mounted there. Every register kept
mw_instore:
    push ax
    push di
    cmp byte [mw_mvol], 0xFF
    je .no
    mov di, mw_mid
    call mw_isid
    jne .no
    call mw_rdvol                       ; AL = the mounted store's volume
    jc .out
    cmp al, [mw_mvol]
    je .out                             ; (CF = 0)
.no:
    stc
.out:
    pop di
    pop ax
    ret

; --- mw_mlaunch - Tracker on the store's song (147.11 step 5) ---------------
mw_mlaunch:
    mov si, mw_s_playing                ; 'Opening NAME'
    mov bx, mw_mname
    call mw_namemsg
    mov si, bx
    xor ax, ax                          ; the store's ROOT
    mov bl, [mw_mvol]
    jmp mw_golaunch

; =============================================================================
; PLAY FROM MEMORY - a RAM disk Music Wire looks after (SPEC.md 147.11)
;
; Tracker opens a document by volume, folder and name and reads it into its
; own claim (SPEC.md 21.5.3, 45.3), so a song played without a download goes
; to the one volume that is memory, RAMDISK.DRV's store. EVERY CALL HERE IS
; THE UI TASK'S: RDPV_STATE asks OSAPI_MEM_AVAIL, RDPV_MOUNTC and
; RDPV_UNMOUNT register and drop a volume, OSAPI_DRV_USE loads a driver, and
; the file cells are file cells (SPEC.md 20.6 rule 7). The worker reaches
; none of them: it fills pieces, exactly as for a Download....
;
; RDPV_IDENT FIRST, ALWAYS: RD_CLASS is a publication slot, not a driver
; (drivers/ramdisk/rdpkg.inc) - The Wire's wr_ramck, whose sequence this is.
; =============================================================================

; -----------------------------------------------------------------------------
; mw_memplay - Play of a song that is on no disk. Lock held.
; -----------------------------------------------------------------------------
mw_memplay:
    call wr_sv
    call mw_dlprep                      ; the song banked (or too big to get)
    jc .toast
    call mw_rdid                        ; --- 1. THE DRIVER
    jnc .drv
    mov ax, (DRVU_UP << 8) | DRVC_FILE2 ; not up: the Drivers page's tick as a
    call OSAPI_DRV_USE                  ; door (SPEC.md 117.3) - the RAM disk
    call mw_rdid                        ; is that class's first row (51.3),
    jnc .drv                            ; and IDENT is what says it came
.nodrv:
    mov si, mw_r_nord
    mov di, mw_m_nord
    jmp .say
.drv:
    call mw_mdel                        ; --- 2. THE LAST ONE GOES (Tracker
                                        ; holds its own copy by now)
    mov ax, [mw_gsize]                  ; --- 3. ROOM: need = size / 1K + 1,
    mov dx, [mw_gsize+2]                ; which covers the MWI1's size and the
    mov cl, 10                          ; few bytes a body may run past it
    shr ax, cl                          ; (147.4). <= 1,025: MW_MAXGET
    mov cl, 6
    shl dx, cl
    or ax, dx
    inc ax
    mov [mw_need], ax
.state:
    mov bx, (RD_CLASS << 8) | RDPV_STATE
    call OSAPI_DRV_CALL                 ; AL vol, AH loc, CX free KB, DX the
    jc .nodrv                           ; largest, SI free rows. CF: an OLD
    cmp al, 0xFF                        ; driver, whose RDPV_MAX is 1
    je .none
    or si, si                           ; --- A STORE IS MOUNTED: a free row
    jz .full                            ; and the room...
    cmp cx, [mw_need]
    jae .have
    cmp byte [mw_mown], 0               ; ...or, when it is the store WE
    je .full                            ; mounted and is empty now, it goes
    call mw_unmount                     ; and a bigger one is mounted
    jnc .state
.full:
    mov si, mw_r_rdfull
    mov di, mw_m_full
    jmp short .give
.none:
    mov cx, [mw_need]                   ; --- NONE: mount `need`, rounded
    add cx, RD_STEPKB - 1
    and cl, ~(RD_STEPKB - 1) & 0xFF
    cmp dx, cx
    jb .big
    cmp ah, RDL_CONV                    ; conventional: the song is in memory
    jne .mount                          ; TWICE - the store and Tracker's
    mov bx, [mw_need]                   ; claim - and Tracker must fit beside
    shl bx, 1                           ; it: DX >= 2 x need + MW_TRKKB
    add bx, MW_TRKKB
    cmp dx, bx
    jb .big
.mount:
    mov bx, (RD_CLASS << 8) | RDPV_MOUNTC   ; AS THE MACHINE (DRVU_CALL), so
    mov ah, DRVU_CALL                   ; an XMS block is the kernel's and not
    call OSAPI_DRV_USE                  ; ours (SPEC.md 62.9.16). AL = volume
    jc .big
    mov byte [mw_mown], 1
.have:
    push ax                             ; --- 4. THE FETCH: Download's
    call OSAPI_FILE_HERE                ; transfer, into the store's root - and
    mov [mw_hdir], dx                   ; where we stood banked, to come home
    mov [mw_hvol], bl                   ; to when it lands or fails
    pop bx                              ; BL = the store's volume
    xor dx, dx
    call OSAPI_FILE_GOTO_QM
    jc .nogo
    mov byte [mw_mem], 1
    call mw_dlgo                        ; it said why itself if it refused
    jnc .redraw
    mov byte [mw_mem], 0
    jmp short .home
.nogo:
    call mw_wrotemsg
.home:
    call mw_home
    jmp short .give2
.big:
    mov si, mw_r_rdbig
    mov di, mw_m_big
.give:
    call mw_toast
    mov [wr_msg], di
.give2:
    call mw_mgive                       ; nothing left behind: a store we
    jmp short .redraw                   ; mounted and emptied goes back
.say:
    mov [wr_msg], di
.toast:
    call mw_toast
.redraw:
    call mw_arm
    jmp mw_dall

; --- mw_rdid - CF = 0: a RAM disk answers RDPV_IDENT. Every register kept --
mw_rdid:
    push ax
    push bx
    mov bx, (RD_CLASS << 8) | RDPV_IDENT
    call OSAPI_DRV_CALL
    jc .no
    cmp ax, RD_SIG
    je .out                             ; (CF = 0)
.no:
    stc
.out:
    pop bx
    pop ax
    ret

; --- mw_rdvol - CF = 0 and AL = the mounted store's volume; CF = 1 no RAM
; disk or no store. AH spent; every other register kept. UI task only
mw_rdvol:
    push bx
    push cx
    push dx
    push si
    call mw_rdid
    jc .out
    mov bx, (RD_CLASS << 8) | RDPV_STATE
    call OSAPI_DRV_CALL
    jc .out
    cmp al, 0xFF                        ; CF = 1 below 0xFF...
    cmc                                 ; ...so CF = 1 only for "none"
.out:
    pop si
    pop dx
    pop cx
    pop bx
    ret

; --- mw_unmount - RDPV_UNMOUNT as the machine; CF = 0 it is gone -----------
; A store that holds anyone's file refuses (RDERR_HELD) and stays; a driver
; from before the verb answers CF = 1 AX = 0, and it stays too (62.9.16)
mw_unmount:
    push ax
    push bx
    mov bx, (RD_CLASS << 8) | RDPV_UNMOUNT
    mov ah, DRVU_CALL
    call OSAPI_DRV_USE
    jc .r
    mov byte [mw_mown], 0
.r:
    pop bx
    pop ax
    ret

; --- mw_home - back to the folder a Play from memory left ------------------
mw_home:
    push bx
    push dx
    mov dx, [mw_hdir]
    mov bl, [mw_hvol]
    call OSAPI_FILE_GOTO_QM
    pop dx
    pop bx
    ret

; --- mw_mdel - our song off the store, if it is still on the store it was
; put on: a volume index can be reused, and a file of that name on another
; volume is not ours to delete. [mw_mvol] = 0xFF after, whatever happened
mw_mdel:
    call wr_sv
    mov al, 0xFF
    xchg al, [mw_mvol]
    cmp al, 0xFF
    je .r
    mov ch, al                          ; CH = the volume it went to
    call mw_rdvol                       ; AL = the store's now
    jc .r
    cmp al, ch
    jne .r
    mov cl, al
    call OSAPI_FILE_HERE
    push dx
    push bx
    mov bl, cl
    xor dx, dx
    call OSAPI_FILE_GOTO_QM
    jc .back
    mov si, mw_mname
    call OSAPI_FILE_DELETE
.back:
    pop bx
    pop dx
    call OSAPI_FILE_GOTO_QM
.r:
    ret

; --- mw_mgive - the memory back: our song off the store, and the store
; unmounted when we mounted it and it is empty now (147.11, the close) ------
mw_mgive:
    call mw_mdel
    cmp byte [mw_mown], 0
    je .r
    call mw_rdid
    jnc mw_unmount
    mov byte [mw_mown], 0               ; no driver: no store either
.r:
    ret

; =============================================================================
; LIBRARY > Downloaded - the .MOD files where the last download went, or
; MEDIA/ on this volume before there has been one
; =============================================================================
mw_libscan:
    call wr_sv
    cmp word [mw_lseg], 0
    je .out
    cmp byte [mw_dl], 0                 ; the claim is the download's list too
    jne .busy
    call mw_halt                        ; a list or a song in flight is moot
    mov word [mw_n], 0
    mov word [mw_sel], 0xFFFF
    mov word [mw_top], 0
    mov byte [mw_lib], 1
    mov byte [mw_iok], 0
    mov word [mw_page], 1
    mov word [mw_pages], 1
    mov word [mw_total], 0
    mov word [wr_msg], 0
    mov byte [mw_req], MQ_NONE
    call OSAPI_FILE_HERE                ; where we stand, put back after
    push dx
    push bx
    call mw_tolib
    jc .home
.scan:
    xor cx, cx                          ; FIND_SEQ's token
.l:
    cmp word [mw_n], MW_MAXREC
    jae .home
    push ds
    pop es
    mov di, mw_fbuf
    xor al, al
    call OSAPI_FILE_FIND_SEQ
    jc .home
    cmp word [mw_fbuf+14], OSAPI_FT_DIR
    jae .l
    mov si, mw_fbuf                     ; '.MOD' at the end of the name?
.e:
    lodsb
    or al, al
    jz .l
    cmp al, '.'
    jne .e
    push cx
    mov di, mw_x_mod
    mov cx, 3
.x:
    lodsb
    call mw_upper
    cmp al, [di]
    jne .notmod
    inc di
    loop .x
    cmp byte [si], 0
.notmod:
    pop cx
    jne .l
    mov ax, [mw_n]                      ; --- a record of it
    call mw_lrec                        ; ES:SI = the record
    mov di, si
    push cx
    mov cx, 32
    xor ax, ax
    rep stosw                           ; 64 bytes of zero
    pop cx
    mov di, si
    push si
    mov si, mw_fbuf
.nm:
    lodsb
    mov [es:di+MR_TITLE], al
    mov [es:di+MR_FILE], al
    inc di
    or al, al
    jnz .nm
    pop si
    mov byte [es:si+MR_RATE], 0xFF
    push cx
    mov ax, [mw_fbuf+18]                ; the size, in KB rounded up
    mov dx, [mw_fbuf+20]
    add ax, 1023
    adc dx, 0
    mov cl, 10
.ks:
    shr dx, 1
    rcr ax, 1
    dec cl
    jnz .ks
    pop cx
    or dx, dx
    jnz .kbig
    cmp ax, 9999
    jbe .kb
.kbig:
    mov ax, 9999                        ; (what the column can show)
.kb:
    mov [es:si+MR_KB], ax
    inc word [mw_n]
    jmp .l
.home:
    pop bx
    pop dx
    call OSAPI_FILE_GOTO_QM
    cmp word [mw_n], 0
    je .out
    mov word [mw_sel], 0
.out:
    ret
.busy:
    mov si, mw_r_busy
    jmp mw_toast

; --- mw_tolib - into the library's folder: the one the last download went
; to, or before any, MEDIA/ at this volume's root - which it then IS, so the
; first Save chooser and the first listing agree (147.7). CF = 1 = none -----
mw_tolib:
    call wr_sv
    cmp byte [mw_libok], 0
    jne .there
    call OSAPI_FILE_HERE                ; BL = this volume
    xor dx, dx
    call OSAPI_FILE_GOTO_QM             ; its root
    jc .out
    mov si, mw_d_media
    call mw_dive
    jc .out
    call OSAPI_FILE_HERE
    mov [mw_libdir], dx
    mov [mw_libvol], bl
    mov byte [mw_libok], 1
    jmp short .out
.there:
    mov dx, [mw_libdir]
    mov bl, [mw_libvol]
    call OSAPI_FILE_GOTO_QM
.out:
    ret

; --- mw_dive - into the folder named at DS:SI. CF = 1 = no such folder -------
mw_dive:
    call wr_sv
    mov [mw_dvname], si                 ; banked, not on the stack: a
    xor cx, cx                          ; redirected volume's driver owns
.l:                                     ; CX, SI and DI across a file cell
    push ds                             ; (SPEC.md 62.9)
    pop es
    mov di, mw_fbuf
    xor al, al
    call OSAPI_FILE_FIND_SEQ
    jc .no
    cmp word [mw_fbuf+14], OSAPI_FT_DIR
    jne .l
    mov si, [mw_dvname]
    mov di, mw_fbuf
.cmp:
    mov al, [di]
    call mw_upper
    mov ah, al
    mov al, [si]
    call mw_upper
    cmp al, ah
    jne .l
    inc si
    inc di
    or al, al
    jnz .cmp
    call OSAPI_FILE_HERE                ; BL = the drive
    mov dx, [mw_fbuf+16]
    call OSAPI_FILE_GOTO_QM             ; CF = its answer, which is ours
.no:
    ret

; =============================================================================
; WIRE.CFG (SPEC.md 19.9, 92.4) - `host[:port]`; whatever follows (The
; Wire's own prefix) is not Music Wire's: its prefix is always /music/v1/
; =============================================================================
mw_cfgload:
    call wr_sv
    push ds
    pop es
    mov si, mw_def_host                 ; the defaults FIRST
    mov di, wr_host
    call wr_sput
    mov word [wr_port], 80
    call OSAPI_FILE_HERE                ; DX = our folder, BL = our drive
    push dx
    push bx
    xor dx, dx
    call OSAPI_FILE_GOTO_QM             ; the ROOT of that volume
    jc .home
    mov si, mw_d_system
    call mw_dive
    jc .home
    mov si, mw_d_appdat
    call mw_dive
    jc .home
    push ds
    pop es
    mov si, mw_cfg_name
    mov bx, mw_cfgb
    mov cx, MW_CFGMAX
    xor dx, dx
    call OSAPI_FILE_READ                ; DX:AX = the size
    jc .home
    or dx, dx
    jnz .home
    cmp ax, MW_CFGMAX
    ja .home
    mov cx, ax
    jcxz .home
    call mw_cfgparse
.home:
    pop bx
    pop dx
    call OSAPI_FILE_GOTO_QM
    ret

; --- mw_cfgparse - the host and the port out of CX bytes at mw_cfgb ---------
mw_cfgparse:
    mov si, mw_cfgb
    mov di, mw_line                     ; the host, staged: an empty one keeps
    mov bx, WR_HOSTMAX - 1              ; the default
.h:
    jcxz .hend
    mov al, [si]
    cmp al, ' '
    jbe .hend
    cmp al, ':'
    je .colon
    cmp al, '/'
    je .hend
    cmp al, 0x7E
    ja .hend
    or bx, bx
    jz .hskip
    mov [di], al
    inc di
    dec bx
.hskip:
    inc si
    dec cx
    jmp short .h
.colon:
    inc si
    dec cx
    xor bx, bx                          ; the port, in BX
.p:
    jcxz .pend
    mov al, [si]
    sub al, '0'
    cmp al, 9
    ja .pend
    cbw
    xchg ax, bx
    mov dx, 10
    mul dx
    add bx, ax
    inc si
    dec cx
    jmp short .p
.pend:
    or bx, bx
    jz .hend
    mov [wr_port], bx
.hend:
    mov byte [di], 0
    cmp di, mw_line
    je .r
    mov si, mw_line
    mov di, wr_host
    call wr_sput
.r:
    ret

; --- mw_netck - is there a socket driver with a link? (SPEC.md 147.8) -------
mw_netck:
    push ax
    mov byte [mw_nodrv], 1
    call net_find
    jc .out
    jz .out
    mov byte [mw_nodrv], 0
.out:
    pop ax
    ret

; --- mw_toast - the static line at SI, a toast (SPEC.md 59.10) ---------------
mw_toast:
    push cx
    push es
    push ds
    pop es
    xor cx, cx
    call OSAPI_TOAST
    pop es
    pop cx
    ret
