; =============================================================================
; etherui.inc - ETHER.DRV's Control Panel page (SPEC.md 31.9, 72.6)
;
; The page exists exactly while this driver is attached, because it exists by
; publishing DSV_CPNAME and detach clears the publication. It is the FIFTH
; driver row, which is why SPEC.md 31.1.1's scrolling list had to land first:
; four rows is what the pane held, and this is the driver that needed the
; fifth.
;
; WHAT IT SAYS IS THE DIAGNOSIS, netui.inc's rule. A card that is present and
; has no address is the common failure and it is a completely different
; problem from a card that is absent - so the page names the base it found and
; the MAC it read out of the PROM before it says a word about addresses, and a
; machine whose DHCP server never answered reads `Addr  none` with a card
; plainly there above it.
;
; NOTHING HERE GREYS. Renew is honest in every state: with an address it
; re-acquires, without one it is the only thing to do, and SPEC.md 47 rule 3's
; "the only honest test is doing the thing" is exactly a DHCP exchange.
; =============================================================================

EU_LX       equ 2               ; the pane's own inset - CP_PMX
EU_HY       equ 4               ; the heading
EU_Y0       equ 20              ; the first value row
EU_ROW      equ 12
EU_VX       equ 56              ; the value column. It is 56 and not 48
                                ; because `Router` is six characters and a
                                ; glyph cell is eight pixels wide, so at 48 the
                                ; label and its value share a column and the
                                ; row reads `Router10.0.2.2`. The widest value
                                ; is a dotted quad, 15 characters = 120px, so
                                ; 56 + 120 = 176 of the pane's 221
EU_BX       equ 2               ; the button
EU_BY       equ 108             ; ...and the button sits BELOW the counters
                                ; row at EU_Y0 + 6*EU_ROW = 92, whose glyphs
                                ; run to 99
EU_BW       equ 68
EU_B2X      equ 76             ; ...and the second button beside it
EU_B3X      equ 150            ; ...and the third, which ends at 217 of the
                               ; pane's 221 - the row is full and a fourth
                               ; would have to go somewhere else
EU_BRENEW   equ 1              ; what the press arms (os88ui_arm's token) -
EU_BSETUP   equ 2              ; and CONSECUTIVE, in eth_r1..eth_r3's order:
EU_BBUF     equ 3              ; eth_bhit counts along them
EU_BH       equ 16

; -----------------------------------------------------------------------------
; DSV_CPPAINT - DI = pane left, DX = pane top
; -----------------------------------------------------------------------------
eth_cp_paint:
    call os88_ent               ; push ax, bx, cx, dx, si, di, bp (os88drv.inc)
    call eu_pane

    mov si, eth_cpname
    mov bx, EU_HY
    call eu_lab

    ; --- the seven row labels, which are seven strings end to end ----------
    mov si, eu_s_card
    mov bx, EU_Y0
    mov cx, EU_NLAB
.lab:
    call eu_lab                 ; (it and FONT_RUN keep SI and CX)
.skip:
    inc si                      ; ...past this one's NUL to the next
    cmp byte [si-1], 0
    jne .skip
    add bx, EU_ROW
    loop .lab

    ; --- the card ------------------------------------------------------------
    mov bx, EU_Y0
    call nic_ui                 ; the backend names its card, and an ISA one
                                ; also its I/O base (nicslot.inc; BX kept)

    ; --- and its address, which is a fact about the hardware -----------------
    ; eth_mac as twelve hex digits in eu_buf - eu_macstr until driver size
    ; pass 1, written at its one call: os88_ent has banked every register
    add bx, EU_ROW
    mov si, eth_mac
    mov di, eu_buf
    mov cx, 6
.mac:
    mov al, [si]
    inc si
    call eu_hexb
    loop .mac
    mov byte [di], 0
    mov si, eu_buf
    call eu_val

    ; --- then the three the network gave us, a row each (eu_ip steps BX) ----
    mov si, eth_ip
    call eu_ip
    mov si, eth_gw
    call eu_ip
    mov si, eth_dns
    call eu_ip
%ifdef ETHDIAG
    cmp byte [eth_del3], 0
    je  .nodiag
    call eu_diag
.nodiag:
%endif

    ; --- how it got there ----------------------------------------------------
    add bx, EU_ROW
    mov si, eu_s_manual
    cmp byte [eth_mode], ECM_MAN    ; **THE MODE, NOT THE STATE.** A manual
    je  .dsay                       ; machine has dhcp_st = DH_BOUND so that
    push bx                         ; NETV_STATE reports a link, and a row
    mov bl, [dhcp_st]               ; reading `Bound` there would be saying a
    xor bh, bh                      ; server answered when none was asked.
    shl bx, 1                       ; Otherwise the STATE names its word,
    mov si, [eu_dhs+bx]             ; one per DH_*
    pop bx
.dsay:
    call eu_val

    ; --- and what has crossed it ---------------------------------------------
    add bx, EU_ROW
    mov ax, [eth_nrx]
    mov cx, EU_VX
    call eu_dec
    mov si, eu_s_tx
    mov cx, EU_VX + 48
    call eu_txt
    mov ax, [eth_ntx]
    mov cx, EU_VX + 80
    call eu_dec

    ; --- the two buttons -----------------------------------------------------
    call eth_draw_btns

    jmp ep_bp

; -----------------------------------------------------------------------------
; DSV_CPCLICK - CX = pane-relative x, BX = pane-relative y, DI/DX = the pane
;
; PANE-RELATIVE, and netui.inc's own bug is the reason that is written twice:
; a hit test against the ABSOLUTE rect the button was drawn from compares
; 0..220 with ~264 and takes the exit every time, on a page that draws
; perfectly.
; -----------------------------------------------------------------------------
eth_cp_click:
    call os88_ent               ; push ax, bx, cx, dx, si, di, bp (os88drv.inc)
    call eu_pane
    cmp byte [eth_up], 0
    je  .out
    call eth_bhit
    jc  .out
    cmp al, EU_BRENEW           ; a greyed control refuses in ONE place, and
    jne .nbuf                   ; that place is the same predicate the greying
    cmp byte [eth_mode], ECM_MAN    ; reads (SPEC.md 47 rule 5). A refused
    je  .out                        ; click says nothing more - rule 6
    jmp short .arm
.nbuf:
    cmp al, EU_BBUF
    jne .arm
    call sk_busy                ; ...and the buffer button's predicate is
    jc  .out                    ; sk_busy, in eth_draw_btns and here alone
.arm:
    xor ah, ah                  ; ...and the press only ARMS and DRAWS: both
                                ; of these want the RELEASE (SPEC.md 13.8.4),
    call os88ui_arm             ; Renew because it is seconds of wire and Set
                                ; Up because it opens a window (AX kept)
    call eth_setdown
.out:
    jmp ep_bp

; -----------------------------------------------------------------------------
; DSV_CPDRAG - the tracking edge (SPEC.md 13.8.1/13.8.4), and DSV_CPUP - the
; release (SPEC.md 13.8.4). Same arguments as DSV_CPCLICK, and ONE BODY: both
; ask whether the pointer is on the control the press armed, and differ only
; in what the answer does - a drag draws it, a release fires it. CF on the way
; in says which; neither the pushes nor eu_pane write a flag.
; -----------------------------------------------------------------------------
eth_cp_drag:
    CLC_OR_STC eth_cp_up
eu_ud:
    call os88_ent               ; push ax, bx, cx, dx, si, di, bp (os88drv.inc)
    call eu_pane                ; ...after which DX is spent, so DL says which
    mov dl, 1
    jc  .fire
    dec dx                      ; DL = 0: a drag
    call os88ui_armed           ; PEEK: the arm is the release's to spend
    jmp short .got
.fire:
    call os88ui_fire            ; what the press armed, and it is CLEARED
.got:
    or  ax, ax
    jz  .out
    mov dh, al                  ; ...against a FRESH hit at this point: equal
                                ; and non-zero is the whole gesture, and
                                ; anything else is a change of mind.
                                ; **DH AND NOT BL**: BX is the page ABI's
                                ; PANE-RELATIVE Y (SPEC.md 31.1) and eth_bhit
                                ; is about to read it, so banking the armed
                                ; control there asks the hit test about a y of
                                ; 2 - which is off both buttons, so every
                                ; release cancelled and `Set Up` opened
                                ; nothing on a page that drew and armed
                                ; perfectly. eth_bhit preserves DX
    call eth_bhit
    jc  .off
    cmp al, dh                  ; on a DIFFERENT button is off this one
    jne .off
    or  dl, dl
    jz  .set                    ; a drag on it: drawn pressed
    cmp byte [eth_up], 0
    je  .off
    mov byte [eth_down], 0      ; NOT eth_setdown: every arm below repaints the
                                ; whole pane with this button upright in it,
                                ; and drawing it upright FIRST is
                                ; PERFORMANCE.md's double-draw with the button
                                ; as the flash
    cmp al, EU_BSETUP
    je  .setup
    cmp al, EU_BBUF
    je  .buf
    call eth_dhcp_wait          ; Renew: and it WAITS, because nothing else
    jmp short .bfheld           ; pumps the ring (SPEC.md 72.2.1) - and then
                                ; the pane, as the buffer button's arm ends
.buf:
    mov al, 1
    xchg al, [eth_busy]         ; the mutex every VERB takes (SPEC.md 72.2.2):
    or al, al                   ; this arm re-sizes the ring claim on the UI
    jnz .bfheld                 ; task while a worker's verb may hold the
                                ; driver - the one mutator that skipped the
                                ; lock every other mutator takes. Held: the
                                ; request is left un-stepped and the next
                                ; click asks again
    call eu_bufnext             ; the new REQUEST, and then the heap's answer
    call sk_reclaim             ; to it - the caption is redrawn from what was
    mov byte [eth_busy], 0      ; ...released BEFORE the pane paints: a paint
    mov byte [ec_dirty], 1      ; is milliseconds a verb should not wait out
.bfheld:
    call eth_cp_pane            ; so an 8K the machine cannot fund reads 4K
    jmp short .out              ; the moment it is asked for (remembered when
                                ; the panel closes, 31.8)
.setup:
    call eth_cp_pane            ; the pane FIRST, so the button it was pressed
    call eth_cfg_open           ; with comes back upright - and the Setup
    jmp short .out              ; window (SPEC.md 72.7) SECOND, because a page
                                ; draws itself unclipped (SPEC.md 31.9) and
                                ; wm_show has already drawn that window whole:
                                ; repainting the pane after it paints straight
                                ; over its corner, which is what the Install
                                ; dialog arrived doing (drivers/hdd/page.inc)
.off:
    xor al, al                  ; off it: drawn up, and a release that slid
.set:                           ; off has thought better of it
    call eth_setdown            ; ...which draws only if that CHANGED
.out:
    jmp ep_bp

; --- eu_pane - bank the pane's corner, DI/DX, for everything below ---------
eu_pane:
    mov [eth_px], di
    mov [eth_py], dx
    ret

; -----------------------------------------------------------------------------
; eth_brects - both button rects, in SCREEN coordinates, from [eth_px]/[eth_py]
; out: nothing; eth_r1 and eth_r2 filled
;
; ONE description of where the buttons are, read by the painter and by the hit
; test alike. netui.inc's own header is the reason it is written that way here
; too: its two descriptions agreed until they did not, and the button then did
; nothing at all on a page that drew perfectly.
; -----------------------------------------------------------------------------
eth_brects:
    push ax
    push bx
    push cx
    push dx
    push si
    mov si, eu_bxs
    mov bx, eth_r1              ; eth_r1, eth_r2, eth_r3: eight bytes apart
    mov dx, [eth_py]
    add dx, EU_BY
    mov cx, 3
.r:
    mov al, [si]
    inc si
    xor ah, ah
    add ax, [eth_px]
    mov [bx], ax
    add ax, EU_BW - 1
    mov [bx+4], ax
    mov [bx+2], dx
    mov ax, dx
    add ax, EU_BH - 1
    mov [bx+6], ax
    add bx, 8
    loop .r
    jmp ep_si

eu_bxs:     db EU_BX, EU_B2X, EU_B3X    ; Renew, Set Up, Buf - pane-relative
%if EU_B3X > 255
  %error "eu_bxs holds the button x offsets as bytes"
%endif

; -----------------------------------------------------------------------------
; eth_bhit - which button is the pane-relative point in?
; in:  CX = pane x, BX = pane y (the page ABI's, SPEC.md 31.1)
; out: CF=0 and AL = EU_B*; CF=1 = neither
; -----------------------------------------------------------------------------
eth_bhit:
    push bx
    push cx
    push dx
    call eth_brects
    mov dx, bx                  ; **LIFTED TO THE SCREEN**, because the page
    add dx, [eth_py]            ; ABI hands a PANE-RELATIVE point and these
    add cx, [eth_px]            ; rects are where the painter drew
    mov bx, eth_r1              ; the three rects in order, and the three
    mov al, EU_BRENEW           ; buttons' numbers with them
.t:
    call os88ui_bhit
    jnc .out
    add bx, 8
    inc al
    cmp al, EU_BBUF
    jbe .t
    stc                         ; (AL is nobody's on a miss)
.out:
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; eth_setdown - AL = the button drawn PRESSED (0 = neither)
;
; Draws only on a CHANGE, so a pointer moving inside the button it pressed
; costs one compare and no pixels - which is what makes an edge arriving per
; mouse packet affordable (SPEC.md 13.8.1).
; -----------------------------------------------------------------------------
eth_setdown:
    push ax
    cmp al, [eth_down]
    je  .out
    mov [eth_down], al
    call eth_draw_btns
.out:
    pop ax
    ret

; -----------------------------------------------------------------------------
; eth_draw_btns - both of them, in whatever state they are in
; in:  the gfx lock is held and [eth_px]/[eth_py] are current
; -----------------------------------------------------------------------------

; --- the one control's staging (SPEC.md 20.5.1.3) --------------------------
; A Control Panel page draws its buttons one at a time, so the record is
; pointed at whichever rect the caller staged. The GESTURE here is the
; panel's own cp_ctl/cp_pgprobe probe (SPEC.md 13.8.4), which is already
; release-fired; what changed is that the DRAW goes through the control.
eu_btlbl: dw 0
eu_btflg: dw 0
eu_btrec: dw 0, eu_btlbl, eu_btflg, 1, 0, 0, 0, 0, 0

eth_draw_btns:
    push ax
    push bx
    push cx
    push si
    push di
    call eth_brects
    mov bx, eth_r1              ; the three rects in order (eth_r1..eth_r3),
    mov si, eu_s_renew          ; and AL their EU_B* numbers alongside
    mov al, EU_BRENEW
    cmp byte [eth_mode], ECM_MAN    ; DISABLED IS A FLAG AND NOT A COLOUR
    call .one                       ; (SPEC.md 47 rule 1): on a manual machine
                                    ; there is no server being asked, which is
                                    ; a FACT rather than a guess - rule 3
    mov si, eu_s_setup
    inc ax                      ; EU_BSETUP - and ZF = 0, so never greyed
    call .one
    call eu_bufcap              ; the caption IS the readout: whatever the
    inc ax                      ; ladder actually got, not what was asked for
    call sk_busy                ; ...and a live socket's data is IN the rings,
    sbb cx, cx                  ; so resizing them is not available while there
    inc cx                      ; is one - a FACT, which is what SPEC.md 47
    call .one                   ; rule 3 lets a control grey itself on. (CF=1
    pop di                      ; is CX = 0 and ZF = 1: greyed)
    pop si
    pop cx
    pop bx
    pop ax
    ret
%if EU_BSETUP != EU_BRENEW + 1 || EU_BBUF != EU_BSETUP + 1
  %error "eth_draw_btns steps AL along the three buttons with `inc`"
%endif

; --- .one - the button at rect BX, label SI, number AL: GREYED if ZF = 1 on
;     the way in (`call` writes no flag), else PRESSED if it is [eth_down].
;     BX steps to the next rect after it; AX, CX, SI and DI are the caller's
.one:
    mov di, OS88UI_FILL         ; **THE FILL IS NOT OPTIONAL HERE.** A button
                                ; that can be drawn PRESSED is a button drawn
                                ; over its own previous picture, and
                                ; os88ui_btn's own note is that a redraw
                                ; without the fill lands the new caption on
                                ; top of the old one (`mov` writes no flag)
    jne .live
    or  di, OS88UI_DIS          ; ...and a greyed control is never also
    jmp short .draw             ; PRESSED
.live:
    cmp al, [eth_down]
    jne .draw
    or  di, OS88UI_DOWN
.draw:
    call eth_btn
    add bx, 8
    ret

; -----------------------------------------------------------------------------
; eth_btn - THE ONE CONTROL (SPEC.md 20.5.1.3), staged: BX = the button's
; rect, SI = its label, DI = its flags. The record takes all three and the
; picture is os88ui_btn's. ONE staging for every button this driver draws -
; the page's three and the Setup window's two - where there were four copies
; of these lines and two records. The record is read-only to os88ui_btn
; (OS88UI_BT_DOWN is the gesture half's, which OS88UI_NOGEST leaves out), so
; one record serves both windows.
; -----------------------------------------------------------------------------
eth_btn:
    push ax
    push bx
    mov [eu_btlbl], si
    mov [eu_btflg], di
    mov [eu_btrec+OS88UI_BT_RECTS], bx
    mov bx, eu_btrec
    mov al, 1
    call os88ui_btn
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; eth_cp_pane - clear the pane and draw it again (hd_page_repaint's shape)
; -----------------------------------------------------------------------------
eth_cp_pane:
    push ax
    push bx
    push cx
    push dx
    push di
    mov al, CWHITE
    call OSAPI_SET_COLOR
    mov ax, [eth_px]
    mov bx, [eth_py]
    mov cx, ax
    add cx, EU_W - 1
    lea dx, [bx+EU_H]
    call OSAPI_GFX_FILL         ; (every register kept: AX and BX are still
    mov di, ax                  ; the pane's corner)
    mov dx, bx
    call eth_cp_paint
    pop di
    jmp ep_dx

EU_W        equ 221             ; the pane, as ctrl.inc lays it out...
EU_H        equ 131             ; ...and its LAST ROW: a short clear leaves a
                                ; stale strip along the bottom

%ifdef ETHDIAG
; -----------------------------------------------------------------------------
; eu_diag - ETHDIAG=1's field readout over the Router and Name rows (BX = the
; Name row, kept): `M.... S.... F....` and `D.... T.. O....`, O the card's
; receive overruns (window 6 +5, read-to-clear, so banked in [eth_dovr]). The window
; switch and the reads are one critical section, and window 1 is put back,
; so a nic_rx on another task never meets window 3 or 4
; -----------------------------------------------------------------------------
eu_diag:
    push bx
    sub bx, EU_ROW
    mov di, eu_buf
    pushf
    cli
    mov al, 4
    call el3_win
    add dx, EL3_W4_MED
    in  ax, dx
    mov cl, 'M'
    call eu_dw
    mov al, 1
    call el3_win
    add dx, EL3_W1_RXST
    in  ax, dx
    mov cl, 'S'
    call eu_dw
    mov al, 3
    call el3_win
    add dx, EL3_W3_RXFREE
    in  ax, dx
    mov cl, 'F'
    call eu_dw
    mov al, 6
    call el3_win
    add dx, 5                   ; RX overruns: frames the full FIFO refused
    in  al, dx
    xor ah, ah
    add [eth_dovr], ax
    mov al, 1
    call el3_win
    popf
    mov byte [di-1], 0
    mov si, eu_buf
    call eu_val
    add bx, EU_ROW
    mov di, eu_buf
    mov ax, [eth_ndrop]
    mov cl, 'D'
    call eu_dw
    mov byte [di], 'T'
    inc di
    mov al, [eth_dtx]
    call eu_hexb
    mov byte [di], ' '
    inc di
    mov ax, [eth_dovr]
    mov cl, 'O'
    call eu_dw
    mov byte [di-1], 0
    mov si, eu_buf
    call eu_val
    pop bx
    ret

; eu_dw - CL then AX as four hex digits then a space, at DI
eu_dw:
    mov [di], cl
    inc di
    xchg al, ah
    call eu_hexb
    xchg al, ah
    call eu_hexb
    mov byte [di], ' '
    inc di
    ret
%endif

; -----------------------------------------------------------------------------
; the little drawing helpers - netui.inc's, one page over
; -----------------------------------------------------------------------------
; eu_card - SI = a card's name: it, and [eth_base] as four hex digits after
; it, on the card's row (BX). A backend's nic_ui ends here (nicslot.inc);
; the PCI one shows its name alone. Spends AX, CX, SI and DI; BX is kept
eu_card:
    call eu_val
    mov ax, [eth_base]
    mov di, eu_buf
    xchg al, ah
    call eu_hexb
    xchg al, ah
    call eu_hexb
    mov byte [di], 0
    mov si, eu_buf
    mov cx, EU_VX + 64
    jmp eu_txt

eu_lab:
    push cx
    mov cx, EU_LX
    jmp short eu_val.txt

eu_val:
    push cx
    mov cx, EU_VX
.txt:
    call eu_txt
    pop cx
    ret

; in: SI = the string, BX = the y offset, CX = the x offset
eu_txt:
    push ax
    push cx
    push dx
    add cx, [eth_px]
    mov dx, [eth_py]
    add dx, bx
    mov ax, (CWHITE << 8) | CBLACK  ; AL = ink, AH = the pane's own ground
    call OSAPI_FONT_RUN
    pop dx
    pop cx
    pop ax
    ret

; --- AX as decimal at column CX, row BX --------------------------------------
eu_dec:
    push ax
    push dx
    push si
    push di
    mov si, eu_buf + 8
    mov byte [si], 0
    mov di, 10                  ; the divisor in DI, so BX and CX - the row
.d:                             ; and the column - are eu_txt's untouched
    xor dx, dx
    div di
    add dl, '0'
    dec si
    mov [si], dl
    or  ax, ax
    jnz .d
    call eu_txt
    pop di
    pop si
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; eu_ip - the four bytes at DS:SI as a dotted quad in the value column, on the
; NEXT row: BX steps by EU_ROW first, and stays stepped (its three calls all
; did that themselves)
;
; An address of 0.0.0.0 is drawn as `none`, because a machine with no address
; showing four zeroes reads like a machine with a very odd one.
; -----------------------------------------------------------------------------
eu_ip:
    add bx, EU_ROW
    push si
    push di
    call ip_zero
    mov di, eu_buf              ; (`mov` leaves ip_zero's ZF alone)
    jnz .have
    mov si, eu_s_none
    jmp short .say
.have:
    call eth_ipstr              ; ...which keeps every register
    mov si, di
.say:
    call eu_val
    pop di
    pop si
    ret

; -----------------------------------------------------------------------------
; eth_ipstr - the four bytes at DS:SI as a NUL-terminated dotted quad at DS:DI
; out: nothing; all registers preserved. The buffer needs 16 bytes.
;
; Shared with the Setup window (ethcfg.inc), which needs the same text in an
; editable field - so the page and the field cannot disagree about what an
; address looks like.
; -----------------------------------------------------------------------------
eth_ipstr:
    push ax
    push cx
    push si
    push di
    mov cx, 4
.part:
    mov byte [eu_st], 0         ; **ONCE A DIGIT HAS BEEN WRITTEN, A ZERO IS A
                                ; DIGIT.** Suppressing on "this one is zero"
                                ; alone turns 10.0.2.105 into 10.0.2.15
    xor ah, ah
    mov al, [si]
    inc si
    push cx
    mov cl, 100
    call eu_digit
    mov cl, 10
    call eu_digit
    pop cx
    add al, '0'
    mov [di], al
    inc di
    mov byte [di], '.'          ; a dot after every part, and the last one's
    inc di                      ; is overwritten by the NUL - the same bytes
    loop .part
    mov byte [di-1], 0
    pop di
    pop si
    pop cx
    pop ax
    ret

; --- one digit of AL in units of CL, suppressed if it and everything before
;     it is zero. DI advances if anything was written.
eu_digit:
    push bx
    xor bh, bh
.l:
    cmp al, cl
    jb  .done
    sub al, cl
    inc bh
    jmp short .l
.done:
    or  bh, bh
    jnz .emit
    cmp byte [eu_st], 0
    je  .skip
.emit:
    mov byte [eu_st], 1
    add bh, '0'
    mov [di], bh
    inc di
.skip:
    pop bx
    ret

; --- eu_hexb - AL as two hex digits at DS:DI, DI advanced ---------------------
eu_hexb:
    push cx
    mov cl, 4
    rol al, cl                  ; the high nibble low...
    call eu_nib
    rol al, cl                  ; ...and back, for the low one below
    pop cx
                                ; ...and fall into eu_nib for it
; --- eu_nib - AL's LOW nibble as a hex digit at DS:DI, DI advanced; AX kept
eu_nib:
    push ax
    and al, 0x0F
    add al, '0'
    cmp al, '9'
    jbe .p
    add al, 7
.p:
    mov [di], al
    inc di
    pop ax
    ret

; --- strings, every one of them inside the pane ------------------------------
eu_s_card:  db 'Card', 0       ; THE SEVEN ROW LABELS, in row order and end to
            db 'Id', 0          ; end: eth_cp_paint walks them as one list
            db 'Addr', 0
eu_s_rtr:   db 'Router', 0     ; (the Setup window's labels for its
eu_s_name:  db 'Name', 0       ; last two fields are these: ethcfg.inc)
            db 'Dhcp', 0
            db 'Rx', 0
EU_NLAB     equ 7
eu_s_tx:    db 'Tx', 0
eu_s_none:  db 'none', 0
eu_dhs:     dw eu_s_idle        ; DH_IDLE      - the Dhcp row's word, by state
            dw eu_s_asking      ; DH_DISCOVER
            dw eu_s_asking      ; DH_REQUEST
            dw eu_s_bound       ; DH_BOUND
            dw eu_s_nosrv       ; DH_FAIL
%if DH_IDLE != 0 || DH_DISCOVER != 1 || DH_REQUEST != 2 || DH_BOUND != 3 || DH_FAIL != 4
  %error "eu_dhs is indexed by DH_*"
%endif
eu_s_idle:  db 'Off', 0
eu_s_asking: db 'Asking', 0
eu_s_bound: db 'Bound', 0
eu_s_nosrv: db 'No server', 0
eu_s_renew: db 'Renew', 0
eu_s_setup: db 'Set Up', 0
eu_s_manual: db 'Manual', 0     ; ...and the Setup window's radio's
eu_s_b1:    db 'Buf 1K', 0    ; the socket rings (SPEC.md 72.13.2): the
eu_s_b4:    db 'Buf 4K', 0    ; LIVE size while the pool is held, so a
eu_s_b8:    db 'Buf 8K', 0    ; machine that could not fund what was asked
eu_s_bnone: db 'Buf --', 0    ; says so - and the REQUEST while it is not
                              ; (72.13.4), '--' being auto

; -----------------------------------------------------------------------------
; eu_bufcap - SI = the caption for the buffer button
; -----------------------------------------------------------------------------
eu_bufcap:
    push ax
    mov ax, [sk_rxcap]
    cmp word [sk_seg], 0
    jne .size                   ; held: what the ladder actually got
    mov si, eu_s_bnone          ; not held (no package is using the network):
    mov ax, [sk_want]           ; what the next claim will ask for, and auto
    or  ax, ax                  ; reads '--' because no rung is decided yet
    jz  .out
.size:
    mov si, eu_s_b1
    cmp ax, SK_RXCAP0
    jbe .out
    mov si, eu_s_b4
    cmp ax, SK_RXMID
    jbe .out
    mov si, eu_s_b8
.out:
    pop ax
    ret

; -----------------------------------------------------------------------------
; eu_bufnext - the next request in the cycle: auto -> 1K -> 4K -> 8K -> auto
;
; It walks from what is CURRENTLY REQUESTED and not from what is held, so the
; cycle is four steps whatever the ladder did - stepping from the live size
; would make `auto` unreachable on any machine where auto lands on a rung.
; -----------------------------------------------------------------------------
eu_bufnext:
    push ax                     ; the first rung ABOVE the request is the
    mov ax, SK_RXCAP0           ; next one: each is loaded, then kept if the
    cmp [sk_want], ax           ; request is below it
    jb  .set
    mov ax, SK_RXMID
    cmp [sk_want], ax
    jb  .set
    mov ax, SK_RXMAX
    cmp [sk_want], ax
    jb  .set
    xor ax, ax                  ; ...and round to AUTO, which is the default a
.set:                           ; fresh machine boots with
    mov [sk_want], ax
    pop ax
    ret

; --- the page's state, ZERO at load: placed after ethstate.inc by
; ethdrv.inc, with the Setup window's (driver size pass 2)
%macro ETHUI_ZSTATE 0
eth_px:     dw 0
eth_py:     dw 0
eth_r1:     dw 0, 0, 0, 0     ; Renew's rect, Set Up's and the buffer's - one
eth_r2:     dw 0, 0, 0, 0     ; description, drawn and clicked from
eth_r3:     dw 0, 0, 0, 0
eth_down:   db 0             ; which one is drawn PRESSED (SPEC.md 13.8.4)
eu_buf:     times 20 db 0
eu_st:      db 0                ; eu_digit: has anything been written yet?
%endmacro
