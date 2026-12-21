; =============================================================================
; os8088 - apps/muswire/mwact.inc - Music Wire's input and actions
;                                   (SPEC.md 147.6, 147.7)
;
; Every handler here is a window callback: the UI task, the gfx lock HELD and
; NO region armed (SPEC.md 11.3) - so every draw starts with mw_arm, which
; also re-measures. Play is the player's (mwplay.inc).
; =============================================================================

; -----------------------------------------------------------------------------
; mw_may - the PREDICATE: may button AL (MWB_*) act now?
; out: CF = 1 no, SI = the toast that says why; every other register kept
; The buttons' grey (mw_dbtns), the menu's (mw_menufix) and the refusal a
; greyed control gives when pressed anyway (SPEC.md 47) all ask here.
; -----------------------------------------------------------------------------
mw_may:
    push ax
    push es
    cmp al, MWB_TPLAY                   ; the round > while a song is held or
    jne .ntp                            ; on its way: pause, resume, stop
    cmp byte [mw_dl], 2
    je .yes
    cmp byte [mw_pst], PS_NONE
    jne .yes
    mov al, MWB_PLAY                    ; ...else it is Play
.ntp:
    cmp al, MWB_FWD
    jbe .move
    cmp al, MWB_PREV
    jae .page
    ; --- Download... and Play
    mov si, mw_r_nosel
    push ax
    mov ax, [mw_sel]
    cmp ax, [mw_n]
    pop ax
    jae .no
    cmp byte [mw_lib], 0
    je .store
    cmp al, MWB_DL                      ; the library's files are here
    je .no                              ; already: nothing to download
    cmp byte [mw_dl], 0                 ; Play reads one: not while a module
    jne .busy                           ; is on its way
    jmp .yes
.store:
    cmp al, MWB_DL
    je .dl
    push si                             ; --- Play: the song the player holds
    push ax                             ; needs nothing; any other the
    mov ax, [mw_sel]                    ; network and the list's own size
    call mw_lrec                        ; (no MWI1: the list has the id)
    call mw_pisit
    pop ax
    pop si
    je .yes
    mov si, mw_s_nonet
    cmp byte [mw_nodrv], 0
    jne .no
    cmp byte [mw_dl], 1                 ; a Download... holds the socket (a
    je .busy                            ; Play's own load is replaced)
    mov si, mw_r_toobig
    push si
    mov ax, [mw_sel]
    call mw_lrec
    cmp word [es:si+MR_KB], MW_MAXKB
    pop si
    ja .no
    jmp short .yes
.dl:
    mov si, mw_s_nonet
    cmp byte [mw_nodrv], 0
    jne .no
    cmp byte [mw_dl], 0
    jne .busy
    mov si, mw_r_wait
    cmp byte [mw_iok], 0
    je .no
    mov si, mw_r_toobig
    mov es, [mw_lseg]
    test byte [es:MW_INFOOFF+MI_FLAGS], MIF_TOOBIG
    jnz .no
    jmp short .yes
.busy:
    mov si, mw_r_busy
    cmp byte [mw_dl], 2
    jne .no
    mov si, mw_r_load
    jmp short .no
.move:
    cmp word [mw_n], 0                  ; --- the two row buttons
    jne .yes
    mov si, mw_r_nosel
    jmp short .no
.page:
    mov si, mw_s_nonet                  ; --- Prev and Next
    cmp byte [mw_nodrv], 0
    jne .no
    cmp byte [mw_dl], 0
    jne .busy
    mov si, mw_r_nopage
    cmp byte [mw_lib], 0
    jne .no
    cmp al, MWB_PREV                    ; (an EMPTY page pages on: N = 0 is not
                                        ; the end of a result, 147.3)
    jne .next
    cmp word [mw_page], 1
    jbe .no
    jmp short .yes
.next:
    mov ax, [mw_page]
    cmp ax, [mw_pages]
    jae .no
.yes:
    clc
    jmp short .out
.no:
    stc
.out:
    pop es
    pop ax
    ret

; --- mw_menufix - the menu's four items, from the same predicate -------------
; MENU_DIS is a prefix byte on the item string (SPEC.md 12.2): the greyed
; spelling is one byte before the live one, so the refusal's CF is the choice
mw_menufix:
    push ax
    push bx
    push si
    mov bx, mw_menufixt
.l:
    mov al, [bx]
    cmp al, 0xFF
    je .out
    call mw_may
    mov ax, [bx+1]
    sbb ax, 0
    mov si, [bx+3]
    mov [si], ax
    add bx, 5
    jmp short .l
.out:
    pop si
    pop bx
    pop ax
    ret
mw_menufixt:
    db MWB_DL
    dw mw_it_dl, mw_i_file
    db MWB_PLAY
    dw mw_it_play, mw_i_file + 2
    db MWB_PREV
    dw mw_it_prev, mw_i_song
    db MWB_NEXT
    dw mw_it_next, mw_i_song + 2
    db 0xFF

; -----------------------------------------------------------------------------
; mw_do - button AL (MWB_*) was pressed, or its key or menu item: act
; -----------------------------------------------------------------------------
mw_do:
    call wr_sv
    call mw_may
    jnc .go
    jmp mw_toast                        ; its ret is ours
.go:
    cmp al, MWB_REW
    je .rew
    cmp al, MWB_FWD
    je .fwd
    cmp al, MWB_DL
    je .dl
    cmp al, MWB_PREV
    je .prev
    cmp al, MWB_NEXT
    je .next
    cmp al, MWB_TPLAY
    je .tplay
    jmp mw_play                         ; Play: the selection, from the top
.tplay:
    jmp mw_ptoggle                      ; > : pause, resume or play (147.11)
.rew:
    mov ax, -1
    jmp short .row
.fwd:
    mov ax, 1
.row:
    mov bx, [mw_sel]                    ; |<< and >>| move the selection a row,
    call mw_selby                       ; and while the player holds a song
    cmp bx, [mw_sel]                    ; the new row plays (147.11)
    je .out
    cmp byte [mw_pst], PS_NONE
    je .out
    mov al, MWB_PLAY
    call mw_may
    jc .out
    jmp mw_play
.dl:
    jmp mw_dlask
.prev:
    mov ax, [mw_page]
    dec ax
    jmp short .page
.next:
    mov ax, [mw_page]
    inc ax
.page:
    call mw_fetch
    jc .out
    call mw_arm
    call mw_dall
.out:
    ret

; =============================================================================
; THE SELECTION
; =============================================================================

; --- mw_selby - move the selection AX rows, scrolling to keep it in view -----
mw_selby:
    call wr_sv
    mov cx, [mw_n]
    jcxz .out
    mov bx, [mw_sel]
    cmp bx, 0xFFFF
    jne .have
    xor bx, bx
    xor ax, ax
.have:
    add ax, bx
    jns .lo
    xor ax, ax
.lo:
    cmp ax, cx
    jb .hi
    mov ax, cx
    dec ax
.hi:
    cmp ax, [mw_sel]
    je .out
    call mw_arm
    mov dx, [mw_top]                    ; --- into view: a scroll redraws
    cmp ax, dx                          ; the whole list, a step two rows
    jb .scroll
    mov bx, ax
    sub bx, dx
    cmp bx, [mw_rows]
    jb mw_selset.in
    mov dx, ax
    sub dx, [mw_rows]
    inc dx
    jmp short .set
.scroll:
    mov dx, ax
.set:
    mov [mw_top], dx
    mov [mw_sel], ax
    call mw_dlist
    jmp mw_selset.after
.out:
    ret

; --- mw_selset - select record AX (in view); repaint the two rows ------------
mw_selset:
    call wr_sv
    cmp ax, [mw_sel]
    je .r
    call mw_arm
.in:
    xchg ax, [mw_sel]                   ; AX = the old one
    mov di, ax
    sub di, [mw_top]
    call mw_drow                        ; (a row out of view draws nothing)
    mov di, [mw_sel]
    sub di, [mw_top]
    call mw_drow
    call mw_dsbar
.after:
    call mw_infowant
    call mw_dstext
    call mw_dsttext
    call mw_dbtns
    cmp byte [mw_hid], 0
    jne .r
    call wr_dstat
.r:
    ret

; --- mw_scroll - the song list's view by AX rows; repaint if it moved -------
mw_scroll:
    call wr_sv
    add ax, [mw_top]
    jns .lo
    xor ax, ax
.lo:
    mov bx, [mw_n]
    sub bx, [mw_rows]
    jns .hi
    xor bx, bx
.hi:
    cmp ax, bx
    jbe .set
    mov ax, bx
.set:
    cmp ax, [mw_top]
    je .out
    mov [mw_top], ax
    call mw_arm
    call mw_dlist
.out:
    ret

; --- mw_sscroll - the source list's view by AX rows --------------------------
mw_sscroll:
    call wr_sv
    add ax, [mw_stop]
    jns .lo
    xor ax, ax
.lo:
    mov bx, MW_NSRC
    sub bx, [mw_srows]
    jns .hi
    xor bx, bx
.hi:
    cmp ax, bx
    jbe .set
    mov ax, bx
.set:
    cmp ax, [mw_stop]
    je .out
    mov [mw_stop], ax
    call mw_arm
    call mw_dsrcall
.out:
    ret

; --- mw_byblock - AX rows on the bar BX's list -------------------------------
mw_byblock:
    cmp bx, mw_ssb
    je mw_sscroll
    jmp mw_scroll

; --- mw_setpos - the dragged pos AX onto the bar BX's list ------------------
mw_setpos:
    cmp bx, mw_ssb
    je .s
    sub ax, [mw_top]
    jmp mw_scroll
.s:
    sub ax, [mw_stop]
    jmp mw_sscroll

; =============================================================================
; THE SOURCES
; =============================================================================

; --- mw_srcpick - source row BX was chosen -----------------------------------
mw_srcpick:
    call wr_sv
    cmp bx, MW_NSRC
    jae .out
    mov si, bx
    shl si, 1
    mov al, [mw_srck + si]
    cmp al, MSK_HEAD
    je .out
    cmp byte [mw_dl], 0                 ; the one socket is a module's
    je .free
    jmp mw_busyt
.free:
    call mw_arm
    mov dl, [mw_src]                    ; DL = the old row
    mov [mw_src], bl
    cmp al, MSK_LIB
    jne .net
    call mw_libscan
    jmp short .drawn
.net:
    cmp bl, MWS_SEARCH
    je .search
    cmp bl, MWS_MSEARCH
    jne .fetch
.search:
    mov byte [mw_focus], 1              ; Search: the field takes the keys,
    call mw_dsearch                     ; and an empty one fetches nothing
    cmp byte [mw_qlen], 0
    jne .fetch
    call mw_halt
    mov word [mw_n], 0
    mov word [mw_sel], 0xFFFF
    mov byte [mw_lib], 0
    mov word [wr_msg], 0
    jmp short .drawn
.fetch:
    mov ax, 1
    call mw_fetch
.drawn:
    call mw_srcrow                      ; the two source rows...
    mov bl, dl
    call mw_srcrow
    call mw_dchooser
    call mw_dall                        ; ...and what follows the state
.out:
    ret

; --- mw_srcrow - repaint source row BL if it is in view ----------------------
mw_srcrow:
    push di
    xor bh, bh
    mov di, bx
    sub di, [mw_stop]
    jb .out
    cmp di, [mw_srows]
    jae .out
    call mw_dsrc
.out:
    pop di
    ret

; --- mw_cycle - the compact face's chooser: the next source row --------------
mw_cycle:
    mov bl, [mw_src]
    xor bh, bh
.n:
    inc bx
    cmp bx, MW_NSRC
    jb .k
    xor bx, bx
.k:
    mov si, bx
    shl si, 1
    cmp byte [mw_srck + si], MSK_HEAD
    je .n
    jmp mw_srcpick

; --- mw_search - Enter in the field: page 1 of the search --------------------
; (from a MIDI row it searches the MIDI library: 147.12)
mw_search:
    mov bl, [mw_src]
    xor bh, bh
    shl bx, 1
    cmp byte [mw_srck + bx], MSK_MIDI
    mov bx, MWS_SEARCH
    jb .go
    mov bx, MWS_MSEARCH
.go:
    cmp byte [mw_qlen], 0
    jne mw_srcpick
    ret

; =============================================================================
; THE MOUSE
; =============================================================================

; -----------------------------------------------------------------------------
; mw_onclick - CX = x, DX = y (absolute), SI = window; lock held. The buttons
; are the gesture library's, which took the press before this runs, and act
; on the RELEASE (mw_onup)
; -----------------------------------------------------------------------------
mw_onclick:
    call wr_sv
    call mw_abdismiss
    jc .out
    call mw_geom
    jc .out
    push cx                             ; the absolute pair, for a bar
    push dx
    sub cx, [mw_ox]
    sub dx, [mw_oy]
    cmp byte [mw_lay], MWL_COMPACT
    je .compact
    cmp dx, MW_BARH                     ; --- the metal bar: the field
    jae .below
    cmp cx, MW_SFX1
    jb .done
    cmp cx, MW_SFX2
    ja .done
    jmp short .field
.below:
    cmp dx, [mw_dy]                     ; (the strip runs the full width)
    jae .done
    cmp cx, MW_SRCW
    jae .list
    cmp byte [mw_sbar], 0               ; --- the source list
    je .srow
    cmp cx, MW_SRCW - MW_SBW
    jb .srow
    mov bx, mw_ssb
    jmp short .bar
.srow:
    mov ax, dx
    sub ax, [mw_hy]
    jb .done
    div byte [mw_rp]
    xor ah, ah
    cmp ax, [mw_srows]
    jae .done
    add ax, [mw_stop]
    mov bx, ax
    call mw_unfocus
    call mw_srcpick
    jmp short .done
.compact:
    cmp dx, MW_CBARH                    ; --- the compact face's band
    jae .list
    cmp cx, MW_CSTX1                    ; (the disks are the library's, and
    jb .done                            ; the LCD is not a control)
    cmp cx, MW_CSTX2
    ja .cfield
    call mw_unfocus
    call mw_cycle
    jmp short .done
.cfield:
    cmp cx, MW_CSFX1
    jb .done
    cmp cx, MW_CSFX2
    ja .done
.field:
    cmp byte [mw_focus], 0
    jne .done
    mov byte [mw_focus], 1
    call mw_arm
    call mw_dsearch
    jmp short .done
.list:
    cmp dx, [mw_ly]                     ; --- the song list
    jb .done
    cmp dx, [mw_dy]
    jae .done
    cmp cx, MW_SBX
    jb .row
    mov bx, mw_lsb
.bar:
    pop dx
    pop cx
    jmp mw_sbclick
.row:
    mov ax, dx
    sub ax, [mw_ly]
    div byte [mw_rp]
    xor ah, ah
    cmp ax, [mw_rows]
    jae .done
    add ax, [mw_top]
    cmp ax, [mw_n]
    jae .done
    call mw_unfocus
    call mw_selset
.done:
    pop dx
    pop cx
.out:
    ret

; --- mw_unfocus - the list takes the keys back from the field ---------------
mw_unfocus:
    cmp byte [mw_focus], 0
    je .r
    mov byte [mw_focus], 0
    call mw_arm
    call mw_dsearch
.r:
    ret

; --- mw_sbclick - CX/DX absolute on the bar BX -------------------------------
mw_sbclick:
    call os88ui_sbhit
    cmp al, OS88UI_SBTHUMB
    je .thumb
    mov cx, ax
    mov ax, -1
    cmp cl, OS88UI_SBUP
    je .by
    mov ax, 1
    cmp cl, OS88UI_SBDOWN
    je .by
    mov ax, [bx+10]                     ; a page: the rows that fit
    cmp cl, OS88UI_SBPGDN
    je .by
    neg ax
    cmp cl, OS88UI_SBPGUP
    jne .r
.by:
    jmp mw_byblock
.thumb:
    mov ax, 2 | (1 << 8)                ; every 2 ticks on an XT, every one
    call os88ui_sbrate                  ; on a 286
    jmp os88ui_sbgrab
.r:
    ret

; --- mw_ondrag / mw_onup / mw_ontimer - the buttons, then the two bars -------
mw_ondrag:
    call wr_sv
    mov bx, mw_btrec
    push si
    call os88ui_btndrag
    pop si
    call mw_geom
    jc .out
    call os88ui_sbdragging
    jc .out
    mov bx, si                          ; the pause timer (13.10.5.4.2)
    mov ax, 6
    call OSAPI_WM_TIMER
    mov bx, mw_lsb
    call .track
    mov bx, mw_ssb
.track:
    call os88ui_sbtrack
    jc .out
    jmp mw_setpos
.out:
    ret

mw_onup:
    call wr_sv
    mov bx, mw_btrec
    push si
    call os88ui_btnup                   ; AX = the button that FIRED
    pop si
    or ax, ax
    jz .nobtn
    dec ax
    jmp mw_do
.nobtn:
    call mw_geom
    jc .out
    call os88ui_sbdragging
    jc .out
    mov bx, si
    xor ax, ax
    call OSAPI_WM_TIMER
    mov bx, mw_lsb
    call .drop
    mov bx, mw_ssb
.drop:
    call os88ui_sbdrop
    jc .out
    jmp mw_setpos
.out:
    ret

mw_ontimer:
    call wr_sv
    call mw_geom
    jc .out
    call os88ui_sbdragging              ; --- a thumb held still
    jc .info
    mov bx, mw_lsb
    call .owed
    mov bx, mw_ssb
.owed:
    call os88ui_sbowed
    jc .out
    jmp mw_setpos
.info:
    cmp byte [mw_infoq], 0              ; --- a selection come to rest
    je .out
    mov byte [mw_infoq], 0
    call mw_infogo
    call mw_arm
    call mw_dstext
    call mw_dbtns
    cmp byte [mw_hid], 0
    jne .out
    call wr_dstat
.out:
    ret

; --- mw_onwheel - AX = signed notches: the song list's view ------------------
mw_onwheel:
    call wr_sv
    call mw_abdismiss
    jc .out
    call mw_geom
    jc .out
    mov dx, WHEEL_STEPS
    imul dx
    jmp mw_scroll
.out:
    ret

; =============================================================================
; THE KEYBOARD - AL = ascii, AH = scan, SI = window; lock held
; =============================================================================
mw_onkey:
    call wr_sv
    call mw_abdismiss
    jc .out
    call mw_geom
    jc .out
    cmp ah, 0x0F                        ; Tab: the field <-> the list
    jne .ntab
    xor byte [mw_focus], 1
    call mw_arm
    jmp mw_dsearch
.ntab:
    cmp ah, KSC_UP
    je .up
    cmp ah, KSC_DOWN
    je .down
    cmp ah, 0x49                        ; PgUp
    je .pgup
    cmp ah, 0x51                        ; PgDn
    je .pgdn
    cmp byte [mw_focus], 0
    jne .field
    cmp ah, KSC_ENTER                   ; --- the list has the keys
    je .play
    cmp ah, 0x47                        ; Home
    je .home
    cmp ah, 0x4F                        ; End
    je .end
    cmp ah, 0x39                        ; Space: the round > (147.11)
    je .tplay
    cmp al, ' '                         ; typing starts a search
    jbe .out
    cmp al, 0x7E
    ja .out
    mov byte [mw_focus], 1
.field:
    cmp ah, KSC_ENTER                   ; --- the field has the keys
    je .search
    cmp ah, KSC_ESC
    je .leave
    cmp ah, 0x0E                        ; Backspace
    je .bs
    cmp al, ' '
    jb .out
    cmp al, 0x7E
    ja .out
    mov bl, [mw_qlen]
    cmp bl, MW_QMAX
    jae .draw
    xor bh, bh
    mov [mw_query + bx], al
    inc byte [mw_qlen]
    jmp short .draw
.bs:
    cmp byte [mw_qlen], 0
    je .out
    dec byte [mw_qlen]
    mov bl, [mw_qlen]                   ; ...and its NUL, which mw_dsearch
    xor bh, bh                          ; draws up to
    mov byte [mw_query + bx], 0
.draw:
    call mw_arm
    jmp mw_dsearch
.leave:
    jmp mw_unfocus
.search:
    jmp mw_search
.play:
    mov al, MWB_PLAY
    jmp mw_do
.tplay:
    mov al, MWB_TPLAY
    jmp mw_do
.up:
    mov ax, -1
    jmp short .sel
.down:
    mov ax, 1
    jmp short .sel
.pgup:
    mov ax, [mw_rows]
    neg ax
    jmp short .sel
.pgdn:
    mov ax, [mw_rows]
    jmp short .sel
.home:
    mov ax, -32000
    jmp short .sel
.end:
    mov ax, 32000
.sel:
    jmp mw_selby
.out:
    ret

; =============================================================================
; THE MENU, THE ABOUT CARD, THE CLOSE
; =============================================================================

; --- mw_oncmd - AL = item, AH = menu (0 File, 1 Song), SI = window ----------
mw_oncmd:
    call wr_sv
    call mw_abdismiss
    call mw_geom
    jc .out
    or ah, ah
    jnz .song
    cmp al, 2                           ; File: Download..., Play, Close
    je .close
    ja .out
    add al, MWB_DL                      ; 0 -> MWB_DL, 1 -> MWB_PLAY
    jmp mw_do
.song:
    cmp al, 1                           ; Song: Previous Page, Next Page
    ja .out
    add al, MWB_PREV
    jmp mw_do
.close:
    mov bx, [wr_win]
    call OSAPI_WM_CLOSE
.out:
    ret

mw_about:
    push bx
    push si
    mov byte [mw_abon], 1
    mov bx, si
    mov si, mw_ablines
    call os88ui_about                   ; arms the clip itself
    pop si
    pop bx
    ret

; --- mw_abdismiss - take the card down. CF = 1 the input was spent on it ----
mw_abdismiss:
    cmp byte [mw_abon], 0
    je .none
    call wr_sv
    mov byte [mw_abon], 0
    call mw_arm
    call mw_drawall
    stc
    ret
.none:
    clc
    ret

; -----------------------------------------------------------------------------
; mw_onclose - the close negotiator (SPEC.md 75.1): the socket goes back, a
; download that did not finish leaves no partial file, and the player gives
; back its stream and its module's claim (147.11). CF = 0 always.
; -----------------------------------------------------------------------------
mw_onclose:
    push ax
    push cx
    push dx
    push si
    push di
    call mw_halt
    call mw_dlend
    mov byte [mw_dl], 0                 ; (a Play's load: the socket is shut)
    call mw_pfree                       ; the stream, the replayer, the module
    pop di
    pop si
    pop dx
    pop cx
    pop ax
    clc
    ret
