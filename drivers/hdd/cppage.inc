; =============================================================================
; os8088 - HDDTOOL.DRV / cppage.inc
;
; THE CONTROL PANEL'S `Drives` PAGE, and it is in the TOOL's image rather than
; the driver's (SPEC.md 52.13). What the resident keeps is the NAME - cp_list
; letters it and the kernel stages it at attach - five thunks, and the ability
; to bring this image in.
;
; **THE TRIGGER IS A PAINT, NOT A CLICK**, which is rdpage.inc's difference
; from hdtool.inc stated the other way round: the hard disk used to keep its
; page resident and load a second image when the user pressed Format, so the
; load happened on a button. The page IS that second image now, so the load
; happens at DSV_CPPAINT, the first time the page is selected - and the two
; windows that used to be the only reason to load are already here when it is.
;
; It cost the resident 2,893 bytes: 1,910 of page and the whole of os88ui.inc,
; which this image was already carrying for the tool windows. The page is
; therefore the cheapest thing in the driver to move and was the largest thing
; left in it.
;
; WHAT CROSSES, and each of them because it must:
;   - the device table, [hd_ndev] and [hd_sel] come over on hd_sync, which the
;     tool has always done before it ACTS - the panel stays clickable under a
;     tool window and a geometry can be retyped between one open and the next;
;   - the caption is an HDM_* CODE and never a pointer (hddabi.inc), because
;     font_str reads through DS;
;   - a selection, a typed geometry, a mount and an unmount go BACK as verbs,
;     because hd_vols and the real device table are the resident's and stay
;     the resident's.
; =============================================================================

;
; **EVERY STRING HERE FITS ITS BOX, and that is a rule and not a habit.** The
; caption column is 27 characters (221px of pane, text at x=2) and a row is
; 26; font_str clips to the SCREEN and not to the pane (SPEC.md 5), so a
; longer one does not stop at the edge - it paints over the panel's border and
; out the other side. Two captions did.
;
; GREYING FOLLOWS SPEC.md 47: one predicate per control, shared by the
; greying, the click refusal and the explanation; a fact and never a guess;
; and the whole control, not just its caption. The pen comes from
; OSAPI_GFX_PEN (slot 0x014E), so a disabled button carries [gfx_dis] as well
; as CDGRAY and its LABEL dithers on the two 1bpp adapters instead of coming
; out solid black next to a dotted frame.
; =============================================================================

HDP_HY       equ 4              ; the heading's text row
HDP_R0Y      equ 17             ; the first device row
HDP_ROWH     equ 11
HDP_LX       equ 2
HDP_EY       equ 63             ; the C/H/S editor's row
HDP_FH       equ 11
HDP_F0X      equ 12             ; the three field boxes, each its own width:
HDP_F0W      equ 46             ; FIVE digits of cylinder, because a drive
HDP_F1X      equ 72             ; with HDF_XCYL takes the task file's sixteen
HDP_F1W      equ 30             ; bits (SPEC.md 52.1.5, 52.13.5.2); three of
HDP_F2X      equ 116            ; heads and two of sectors
HDP_F2W      equ 30
HDP_MX       equ 166            ; '-' and '+', their right edge on Mount's
HDP_PX       equ 194            ; and Detect's, 218
HDP_BTW      equ 24
HDP_DY       equ 78             ; the GEOMETRY's own row (SPEC.md 52.13.5.2):
HDP_DX       equ 146            ; where it came from, lettered at the left,
HDP_DW       equ 72             ; and Detect under Mount's column
HDP_BY       equ 98             ; the button row
HDP_BH       equ 16
; The button row reads Format, Install, Mount, evenly spaced (SPEC.md 52.4):
; 64 + 8 + 64 + 8 + 72 from x=2 ends at 218, inside the 221px pane, with the
; two that open a WINDOW together and the one that acts on the spot at the end.
; The INDICES did not move with the positions - 0 Format, 1 Mount, 2 Install
; is still what hd_btn_ok is asked and what hd_page_button draws - so B1 is to
; the right of B2 and the hit test walks the row 0, 2, 1.
HDP_B0X      equ 2              ; 'Format'
HDP_B1X      equ 146            ; 'Mount' / 'Unmount' - LAST on the row
HDP_B2X      equ 74             ; 'Install' (SPEC.md 52.10.4) - in the middle
HDP_BW0      equ 64
HDP_BW1      equ 72

; --- control ids (SPEC.md 13.8.4) -------------------------------------------
; 1-based so 0 can mean "nothing is down", and per PAGE, exactly as ctrl.inc's
; are: changing the page needs a click in the item list and the button is
; already down, so the selection cannot move between the press and the release.
HDP_CFORMAT  equ 1
HDP_CMOUNT   equ 2
HDP_CINSTALL equ 3
HDP_CMINUS   equ 4
HDP_CPLUS    equ 5
HDP_CDETECT  equ 6              ; LAST, so hd_page_paint's loop reaches it

HDP_BW2      equ 64             ; Install's; the row's right edge is Mount's,
                                ; 146 + 72 = 218, inside the 221px pane - the
                                ; same arithmetic the caption column obeys
HDP_CAPY     equ 119

; -----------------------------------------------------------------------------
; hd_page_paint - DSV_CPPAINT
; in:  DI = pane left, DX = pane top; the pane is white-filled and the gfx
;      lock is HELD (SPEC.md 31.9)
; out: nothing
; clobbers: whatever it likes - it is a callback
; -----------------------------------------------------------------------------
hd_page_enter:                  ; the KERNEL's paint (HDT_PAINT): the page may
    mov byte [hd_ftyped], 0     ; be coming back from another one, so a number
hd_page_paint:                  ; starts afresh. Our own repaints come here
    call os88_ent
    call hd_sync                ; **THE FIRST THING, AND IT IS NOT A NICETY.**
                                ; hd_devs, [hd_ndev], [hd_sel], [hd_msgc] and
                                ; [hd_mntmask] are all THIS image's copies and
                                ; are zero until the resident fills them - so
                                ; a page that painted before syncing drew
                                ; `No hard disk found` on a machine with one,
                                ; with every button greyed by hd_btn_ok's
                                ; first compare. It is also the RIGHT place
                                ; rather than a load-time fill: the panel is
                                ; repainted after every click, and the tool
                                ; windows can change the table under it
                                ; (SPEC.md 52.13)
    mov bp, dx                  ; BP = pane top for the rest of the routine
    mov [hd_ppx], di            ; ...banked for hd_page_key, whose verb
    mov [hd_ppy], dx            ; carries no pane origin (hddabi.inc)

    mov si, hd_s_page               ; NO PEN: font_run takes the pair in AX and
    mov cx, HDP_LX                  ; never reads [gfx_color] (SPEC.md 52.12)
    mov dx, HDP_HY
    call hd_wrun

    ; --- one row per probed device -------------------------------------------
    mov si, hd_line
    xor bx, bx                  ; BL = the row
.row:
    cmp bl, [hd_ndev]
    jae .rows_done
    mov al, bl
    call hd_dev_line            ; hd_line = 'IDE0  980x 10x 17   81M'
    mov al, HDP_ROWH
    mul bl
    add ax, HDP_R0Y
    xchg ax, dx                 ; DX = the row's text y
    mov cx, HDP_LX
    push bx
    cmp bl, [hd_sel]            ; ZF = the highlighted one: white on its bar
    mov bx, HDP_LX - 1
    mov ax, 214
    call hd_selrow
    pop bx
    inc bx
    jmp short .row
.rows_done:
    cmp byte [hd_ndev], 0
    jne .geom
    mov si, hd_s_nodev
    mov cx, HDP_LX
    mov dx, HDP_R0Y
    call hd_wrun

    ; --- the C/H/S editor ----------------------------------------------------
.geom:
    mov dx, HDP_EY + 2
    mov si, hd_s_c
    mov cx, HDP_LX
    call hd_wrun
    mov si, hd_s_h
    mov cx, HDP_F1X - 10
    call hd_wrun
    mov si, hd_s_s
    mov cx, HDP_F2X - 10
    call hd_wrun

    xor bx, bx                  ; BL = the field
.field:
    mov al, bl
    call hd_page_fieldx         ; AX = the box's pane-relative x, DX its width
    push dx                     ; the width and the x, for the value and the
    push ax                     ; ring
    push bx
    mov cx, ax
    add cx, dx
    dec cx
    mov bx, HDP_EY
    mov dx, HDP_EY + HDP_FH - 1
    call hd_frame
    pop bx
    mov al, bl
    call hd_page_fieldv         ; AX = the value
    push di
    mov di, hd_line
    call hd_utoa
    mov byte [di], 0
    pop di
    mov si, hd_line
    call OSAPI_FONT_WIDTH       ; right-aligned in the box, so a 3-digit and
    pop cx                      ; a 4-digit value read as the same field
    pop dx
    push dx
    push cx
    add cx, dx
    sub cx, 4
    sub cx, ax
    mov dx, HDP_EY + 2
    call hd_wrun
    pop ax                      ; AX = the box's x
    pop dx                      ; DX = its width

    ; --- the SELECTED field's inner frame, ON TOP OF the value -------------
    ; It used to be drawn before it, and with a transparent value that was
    ; invisible: the two overlap on exactly one row. The box is HDP_FH = 11
    ; rows at HDP_EY, the inner frame HDP_EY+1 .. HDP_EY+8, and the value's
    ; eight cell rows are HDP_EY+2 .. HDP_EY+9 - so the frame's BOTTOM edge
    ; and the value's LAST row are the same row. A transparent glyph left it
    ; alone; an opaque run paints it, and the selected field lost the bottom
    ; of its ring. Chrome wins, so it is drawn last (SPEC.md 52.12)
    cmp bl, [hd_field]
    jne .fnext
    inc ax                      ; a second frame just inside the first, which
    mov cx, ax                  ; is how the Date/Time page says "this one"
    add cx, dx
    sub cx, 3
    push bx
    mov bx, HDP_EY + 1
    mov dx, HDP_EY + HDP_FH - 2
    call hd_frame
    pop bx
.fnext:
    inc bx
    cmp bl, 3
    jb .field

    ; --- where the geometry came from (SPEC.md 52.13.5.2) -------------------
    ; The fact Detect's greying stands on, lettered beside it (SPEC.md 47 rule
    ; 5: a greyed control explains itself). Padded to one width, so the three
    ; replace one another in one opaque run and nothing is drawn twice
    cmp byte [hd_ndev], 0
    je .nosrc
    call hd_geom_src            ; SI = the line
    mov cx, HDP_LX
    mov dx, HDP_DY + 4
    call hd_wrun
.nosrc:

    ; --- the +/- pair, the three buttons and Detect: hd_ctlpaint's, by id ---
    mov al, HDP_CFORMAT
.ctl:
    call hd_ctlpaint
    inc ax
    cmp al, HDP_CDETECT
    jbe .ctl

    ; --- and the caption, which is where the truth goes ----------------------
    call hd_msg_str             ; SI = the string for [hd_msgc], resolved
    mov cx, HDP_LX              ; against THIS image's own (hddabi.inc)
    mov dx, HDP_CAPY
    call hd_wrun

    jmp os88_r_bp



; --- SPEC.md 13.8.4: this page acts on the RELEASE ---------------------------
; THE LADDER IS THE HIT TEST, which is ctrl.inc's own answer (SPEC.md 13.8.3)
; and for its reason: splitting hd_page_click into a hit test and an action
; would be a SECOND description of five controls' geometry that then has to
; agree with two painters. So the ladder is RUN to identify, and [hd_pgpr]
; (hd_pgpr - `hd_probe' is the HARDWARE probe) says which of three a pass is:
;
;   0  act - the release, once it knows the pointer is still on the control
;   1  identify only - the drag, and the release's own hit test
;   2  the PRESS: a row or a field still SELECTS (a safe prefix action keeps
;      the press, SPEC.md 13.6) while a button only reports its id
;
; That third mode is the whole reason hd_ctl takes an id of 0: it is what a
; site that is not an armable control passes, and it is the only thing that
; can tell the two species apart in one ladder.
hd_pgpr:    db 0
hd_ctlid:   db 0                ; ...and what the pass resolved to
hd_down:    db 0                ; which control is DRAWN pressed, 0 = none
            dw hd_ctlpaint      ; ...and what draws one (hd_xsd)

; -----------------------------------------------------------------------------
; hd_ctl - a ladder site reports itself
; in:  AL = this site's id, or 0 for a site that is not an armable control
; out: CF = 1: return without acting. CF = 0: act. Every register preserved.
; -----------------------------------------------------------------------------
hd_ctl:
    cmp byte [hd_pgpr], 0
    je .act
    or al, al
    jz .row
    mov [hd_ctlid], al
    stc
    ret
.row:
    cmp byte [hd_pgpr], 2      ; the press: rows and fields still select
    je .act
    stc
    ret
.act:
    clc
    ret

; -----------------------------------------------------------------------------
; hd_page_probe - run the ladder to IDENTIFY
; in:  DI = pane left, DX = pane top, CX/BX = pane-relative point, AL = the
;      mode wanted (1 = identify only, 2 = the press)
; out: AL = the control the point landed on, 0 = none
; -----------------------------------------------------------------------------
hd_page_probe:
    mov [hd_pgpr], al
    mov byte [hd_ctlid], 0
    call hd_page_ladder
    mov byte [hd_pgpr], 0      ; cleared on EVERY path out, not by the three
    mov al, [hd_ctlid]          ; callers: a page left probing would take no
    ret                         ; clicks at all for the rest of the session

; -----------------------------------------------------------------------------
; hd_page_click - DSV_CPCLICK: the PRESS
; in:  DI = pane left, DX = pane top, CX/BX = pane-relative point
; out: nothing
;
; A row or a field still SELECTS here - a safe prefix action keeps the press
; (SPEC.md 13.6) - and a BUTTON only arms and draws itself down. That split is
; what mode 2 is for, and it is the whole difference between this page and a
; window: a window can afford two ladders, a page ABI hands over one entry.
; -----------------------------------------------------------------------------
hd_page_click:
    push ax
    push bp
    mov al, 2
    call hd_page_probe
    or al, al
    jz .out
    mov bp, dx                  ; the painters take the pane top in BP
    xor ah, ah
    call os88ui_arm
    call hd_setdown             ; ...and the pressed look
.out:
    pop bp
    pop ax
    ret

; -----------------------------------------------------------------------------
; hd_ctlpaint - redraw ONE control, in whatever state [hd_down] says
; in:  AL = a control id, DI = pane left, BP = pane top; the lock is held
; out: nothing (all registers preserved)
;
; NOT hd_page_repaint: that erases the whole pane, so driving the pressed look
; through it would white 221x131 and letter it again on every press and every
; slide across a control - PERFORMANCE.md's double-draw flash, introduced by
; the feature whose whole argument is that it does not flash.
; -----------------------------------------------------------------------------
hd_ctlpaint:
    call os88_ent
    xor cx, cx                  ; PRESSED if it is the one being held - the
    cmp al, [hd_down]           ; flag word the shared control takes, which
    jne .up                     ; DIS is added to below for the three framed
    mov cl, OS88UI_DOWN         ; buttons and never for the pair
.up:
    cmp al, HDP_CDETECT
    je .det
    cmp al, HDP_CMINUS
    jb .btn
    mov si, hd_s_minus          ; the +/- pair, always live. `mov` keeps the
    mov ax, HDP_MX              ; compare's flags for the je
    je .pm
    mov si, hd_s_plus
    mov ax, HDP_PX
.pm:
    ; The Control Panel's Date/Time page has the same pair and draws it with
    ; the same shared control (SPEC.md 31.2), which is the whole reason this
    ; one is converted as well: two +/- pairs one page apart in the same
    ; window should not be two different controls. ONE PIXEL: the glyph's y
    ; was the literal +3 in a 13-row box and the shared control centres at
    ; (13-8)/2 = 2, so it sits one row higher.
    add ax, di                  ; the rect, in screen coordinates
    mov bx, HDP_BTW
    lea dx, [bp+HDP_EY-1]
    mov di, HDP_FH + 1          ; 13 rows, the editor's field and its frame
    call hd_btn_draw            ; tool.inc's, at 13 rows
    jmp short .out
.btn:
    mov si, hd_s_format         ; the three framed buttons, drawn by INDEX
    mov dx, HDP_B0X             ; and placed by their own x
    mov bx, HDP_BW0
    cmp al, HDP_CMOUNT
    jb .draw
    ja .inst
    mov si, hd_s_mount          ; Mount says Unmount when this device already
    call hd_mounted             ; has a volume (the paint's own branch)
    jc .m
    mov si, hd_s_unmount
.m:
    mov dx, HDP_B1X
    mov bx, HDP_BW1
    jmp short .draw
.inst:
    mov si, hd_s_install
    mov dx, HDP_B2X
    mov bx, HDP_BW2
.draw:
    ; ONE PREDICATE, shared with the click and the caption (SPEC.md 47): the
    ; pen comes from hd_btn_ok and so does the refusal, so a greyed button can
    ; never be one that would have worked.
    call hd_btn_ok              ; CF = 1 = this control is disabled, which is
    adc cl, 0                   ; the shape the shared control's flag takes:
                                ; OS88UI_DIS is bit 0
    xchg ax, dx
    add ax, di
    lea dx, [bp+HDP_BY]
    call hd_btn_draw16          ; tool.inc: one tail for the image's four
.out:
    jmp os88_r_bp
.det:
    call hd_det_ok              ; ONE PREDICATE again: greyed, refused and
    adc cl, 0                   ; explained by the same test (SPEC.md 47)
    mov si, hd_s_detect
    lea ax, [di+HDP_DX]
    mov bx, HDP_DW
    lea dx, [bp+HDP_DY]
    call hd_btn_draw16
    jmp short .out

; -----------------------------------------------------------------------------
; hd_setdown - AL becomes the control drawn pressed (0 = none), and it DRAWS
; in:  AL = an id or 0; DI = pane left, BP = pane top; the lock is held
; out: nothing (all registers preserved)
;
; Draws only what CHANGED - the control being let go and the one being taken -
; so a pointer moving inside the control it pressed costs one compare and no
; pixels (SPEC.md 13.8.1).
; -----------------------------------------------------------------------------
hd_setdown:
    push bx
    mov bx, hd_down
    jmp hd_sdtail

; -----------------------------------------------------------------------------
; hd_page_up - DSV_CPUP (SPEC.md 13.8.4). Same arguments as DSV_CPCLICK.
; -----------------------------------------------------------------------------
hd_page_up:
    call os88_ent
    call os88ui_fire            ; AX = what the press armed, and it is CLEARED
    or ax, ax
    jz .out
    mov si, ax                  ; SI = the armed control. NOT BX and NOT the
                                ; stack: BX is the ladder's own pane-relative
                                ; Y, so banking the id there hands the second
                                ; probe below a click at y = 2
    mov bp, dx                  ; BP = pane top, the painters' convention
    mov al, 1                   ; identify only
    call hd_page_probe
    xor ah, ah
    cmp ax, si
    je .fire
    xor al, al                  ; a different control, or none: CANCELLED
    call hd_setdown
    jmp short .out
.fire:
    mov byte [hd_down], 0       ; NOT hd_setdown: every path below repaints the
                                ; pane, which draws this control upright with
                                ; it - and drawing it upright here first is
                                ; PERFORMANCE.md's double-draw
    xor al, al                  ; ...and now for real
    call hd_page_probe
.out:
    jmp os88_r_bp

; -----------------------------------------------------------------------------
; hd_page_drag - DSV_CPDRAG (SPEC.md 13.8.1/13.8.4)
; -----------------------------------------------------------------------------
hd_page_drag:
    call os88_ent
    call os88ui_armed           ; PEEK: the arm is the release's to spend
    or ax, ax
    jz .out
    mov si, ax                  ; SI, for hd_page_up's reason: BX is the
    mov bp, dx                  ; ladder's pane-relative y
    mov al, 1
    call hd_page_probe          ; AL = what the pointer is over now
    xor ah, ah
    cmp ax, si
    je .set
    xor al, al                  ; off it: nothing is down
.set:
    call hd_setdown             ; ...which draws only if that CHANGED
.out:
    jmp os88_r_bp


; -----------------------------------------------------------------------------
; hd_page_key - HDT_KEY, the panel's W_ONKEY one image further out (31.9.2)
; in:  BL = ASCII, BH = the scan code; the gfx lock is HELD
; out: CF = 0 we took it; CF = 1 we did not, and the panel drops it
;
; Up and Down move the drive highlight, Left and Right the C/H/S field - the
; two selections a click on this page makes. DIGITS TYPE INTO THE SELECTED
; FIELD (SPEC.md 52.13.5.1): the first after any other key or a click replaces
; the value and the rest append, Backspace drops the last digit, and - and +
; step it as the two buttons do. A digit that would pass the field's ceiling
; is refused and the value stays. Every other key is not ours.
;
; The pane origin is the one hd_page_paint banked, which is sound for
; rp_key's reason: a key can only arrive at a page that has been painted, and
; the panel does not move its pane under one.
; -----------------------------------------------------------------------------
HDP_K_UP     equ 0x48
HDP_K_LEFT   equ 0x4B
HDP_K_RIGHT  equ 0x4D
HDP_K_DOWN   equ 0x50

hd_page_key:
    call os88_ent
    call hd_sync                ; the resident's [hd_ndev] and [hd_sel], for
                                ; hd_page_paint's reason
    mov al, 1                   ; AL = the step, for - and +
    cmp bl, '+'
    je .step
    cmp bl, '='                 ; + without the shift
    je .step
    mov al, -1
    cmp bl, '-'
    je .step
    mov al, bl
    sub al, '0'
    cmp al, 9
    jbe .digit
    cmp bl, 8
    je .bksp
    mov byte [hd_ftyped], 0     ; any other key: the next digit starts afresh
    cmp bh, HDP_K_UP
    je .up
    cmp bh, HDP_K_DOWN
    je .down
    cmp bh, HDP_K_LEFT
    je .left
    cmp bh, HDP_K_RIGHT
    je .right
    stc
    jmp os88_r_bp
.up:
    mov al, [hd_sel]
    or al, al
    jz .took                    ; at the top already: taken, and nothing moves
    dec al
    jmp short .sel
.down:
    mov al, [hd_sel]
    inc al
    cmp al, [hd_ndev]
    jae .took
.sel:
    call hd_sel_set             ; both sides, .devrow's reason
    mov al, HDM_PICK
    call hd_say
    jmp short .repaint
.left:
    mov al, [hd_field]
    or al, al
    jz .took
    dec byte [hd_field]
    jmp short .repaint
.right:
    cmp byte [hd_field], 2
    jae .took
    inc byte [hd_field]
.repaint:
    mov di, [hd_ppx]
    mov bp, [hd_ppy]
    call hd_page_repaint        ; what a click on a row or a field draws
.took:
    clc
    jmp os88_r_bp
.step:
    mov byte [hd_ftyped], 0
    call hd_page_adjust         ; the buttons' own path
    jmp short .repaint
.digit:
    cbw
    xchg ax, cx                 ; CX = the digit
    call hd_page_cur            ; AX = the value, DI = the row, BL = field
    jc .took
    cmp byte [hd_ftyped], 0
    jne .append
    xor ax, ax                  ; the first digit REPLACES
.append:
    mov si, 10
    mul si
    jc .took                    ; past sixteen bits: refused
    add ax, cx
    jc .took
    call hd_page_ceil           ; DX = the field's ceiling
    cmp ax, dx
    ja .took                    ; ...and so is past it: the value stays
.typed:
    mov byte [hd_ftyped], 1
    call hd_page_store
    jmp short .repaint
.bksp:
    call hd_page_cur
    jc .took
    xor dx, dx
    mov cx, 10
    div cx
    jmp short .typed

; -----------------------------------------------------------------------------
; hd_btn_ok - may this button be clicked? (module internal)
; in:  nothing - the three buttons share one test
; out: CF = 0 yes, CF = 1 = disabled
; clobbers: flags
;
; A FACT and never a guess (SPEC.md 47 rule 4): every test here is something
; already known - is there a device, is its geometry usable, is it already
; mounted - and none of them is "try it and see".
; -----------------------------------------------------------------------------
hd_btn_ok:
    push di
    cmp byte [hd_ndev], 0
    stc
    je .out                     ; no device: nothing to act on
    push ax
    mov al, [hd_sel]
    call hd_dev_row
    call hd_geom_ok             ; no usable geometry: nothing may be written.
    pop ax                      ; That is the whole test for all three: Mount
.out:                           ; is live either way - it becomes Unmount when
    pop di                      ; this device already has a volume, and that
    ret                         ; is a different ACTION and not a disabled one

; -----------------------------------------------------------------------------
; hd_mounted - does the selected device already have a mounted volume?
; in:  [hd_sel], [hd_mntmask]
; out: CF = 1 no, CF = 0 yes
; clobbers: flags
;
; IT WALKED hd_vols AND IT CANNOT: that table is the resident's, the kernel
; registered those volume indices out of it, and this image never sees it
; (SPEC.md 52.13). HSV_STATE answers the one question the page ever asked it
; as a bit per device, so the walk happens where the table is. It also stops
; ANSWERING a row - all three callers only ever read CF, which is why a mask
; is enough rather than a compromise.
; -----------------------------------------------------------------------------
hd_mounted:
    push ax
    push cx
    mov cl, [hd_sel]
    mov al, 1
    shl al, cl
    test al, [hd_mntmask]       ; CF = 0, and ZF = 1 = no volume up
    jnz .out
    stc
.out:
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; hd_page_fieldx / hd_page_fieldv - the C/H/S editor's three fields
; in:  AL = field (0 = cylinders, 1 = heads, 2 = sectors)
; out: hd_page_fieldx: AX = the box's pane-relative x, DX = its width
;      hd_page_fieldv: AX = the selected device's value for it
; clobbers: AX (and hd_page_fieldx's DX: the outputs), flags
; -----------------------------------------------------------------------------
hd_page_fieldx:
    cmp al, 1
    je .f1
    ja .f2
    mov ax, HDP_F0X
    mov dx, HDP_F0W
    ret
.f1:
    mov ax, HDP_F1X
    mov dx, HDP_F1W
    ret
.f2:
    mov ax, HDP_F2X
    mov dx, HDP_F2W
    ret

hd_page_fieldv:
    push bx
    push di
    mov bl, al
    mov al, [hd_sel]
    call hd_dev_row
    xor ax, ax
    cmp byte [hd_ndev], 0
    je .out
    xor bh, bh                  ; HDD_CYL, HDD_HEADS and HDD_SPT are three
    shl bx, 1                   ; consecutive words, in field order
    mov ax, [di+bx+HDD_CYL]
.out:
    pop di
    pop bx
    ret

; -----------------------------------------------------------------------------
; hd_page_adjust - move the selected field by AL (+1 / -1)
; in:  AL = the step, signed
; out: nothing
; clobbers: flags
;
; The bounds are hd_page_ceil's, and the floor is 1. A value outside them is
; not a geometry, so the field simply stops.
; -----------------------------------------------------------------------------
hd_page_adjust:
    call os88_ent
    mov cl, al                  ; CL = the step
    call hd_page_cur            ; AX = the value now, DI the row, BL the field
    jc .out
    call hd_page_ceil           ; DX = its ceiling
    cmp cl, 1
    jne .down
    cmp ax, dx
    jae .out
    inc ax
    jmp short .store
.down:
    cmp ax, 2
    jb .out
    dec ax
.store:
    call hd_page_store
.out:
    jmp os88_r_bp

; -----------------------------------------------------------------------------
; hd_page_cur - the selected device's row and the selected field's value
; in:  [hd_sel], [hd_field]
; out: CF = 0: DI = the row, BL = the field, AX = its value; CF = 1 no device
; clobbers: AX, BX, DI (the outputs), flags
; -----------------------------------------------------------------------------
hd_page_cur:
    cmp byte [hd_ndev], 1
    jc .out                     ; no device: nothing to edit
    mov al, [hd_sel]
    call hd_dev_row
    mov bl, [hd_field]
    mov al, bl
    call hd_page_fieldv
    clc
.out:
    ret

; -----------------------------------------------------------------------------
; hd_page_ceil - the most the selected field may hold
; in:  DI = the row, BL = the field
; out: DX = the ceiling
; clobbers: DX (the output), flags
;
; CHS addressing's own bounds: 1,024 cylinders, 255 heads, 63 sectors - but
; 16 heads on an IDE row, the task file having four bits of head, and the
; task file's whole sixteen bits of cylinder on a row with HDF_XCYL (SPEC.md
; 52.1.5), which is a drive no BIOS row can be. The field STOPS at the
; ceiling rather than accepting a number hd_geom_ok would then refuse.
; -----------------------------------------------------------------------------
hd_page_ceil:
    mov dx, 1024
    cmp bl, 1
    jb .cyl
    mov dx, 255
    je .heads
    mov dx, 63
    ret
.heads:
    cmp byte [di+HDD_KIND], HDK_IDE
    jne .out
    mov dx, 16
.out:
    ret
.cyl:
    test byte [di+HDD_FLAGS], HDF_XCYL
    jz .out
    mov dx, 0xFFFF
    ret

; -----------------------------------------------------------------------------
; hd_page_store - write a field's new value: the row, the drive, the settings
; in:  DI = the row, BL = the field, AX = the value
; out: nothing
; clobbers: AX, BX, flags
;
; A value of 0 is stored too - it is where Backspace or a first 0 leaves a
; field mid-typing - and is simply not a usable geometry until the next digit.
; -----------------------------------------------------------------------------
hd_page_store:
    xor bh, bh                  ; hd_page_fieldv's three consecutive words
    shl bx, 1
    mov [di+bx+HDD_CYL], ax

    and byte [di+HDD_FLAGS], 0xFE   ; typed in by hand is still KNOWN, as
    or byte [di+HDD_FLAGS], 2       ; long as it is usable - which is the
    call hd_geom_ok                 ; whole point of the editor. Bit 1 says
    pushf                           ; the USER set it, which is what makes it
    jc .push                        ; worth a record in the blob (SPEC.md 52.6)
    or byte [di+HDD_FLAGS], 1
.push:
    call hd_geom_push               ; USABLE OR NOT: the repaint's hd_sync
    popf                            ; reads the resident's row back, so a
    jc .mark                        ; value held only here is undone. The
    mov al, HDM_TYPED               ; DRIVE is told only of a usable one.
    call hd_say                     ; Both sides, for .devrow's reason
.mark:
    jmp hd_cfg_mark                 ; staged on every edit and written on
                                    ; none: the panel's teardown spends it

; -----------------------------------------------------------------------------
; hd_det_ok - may Detect be clicked? (module internal)
; in:  [hd_sel]
; out: CF = 0 yes, CF = 1 = disabled
; clobbers: flags
;
; A FACT, SPEC.md 47 rule 4: the selected device's geometry was set by hand
; (HDD_FLAGS bit 1 - typed on this page, or restored from SYSTEM.CFG's TYPED
; record). Anything else is already the probe's answer, and Detect would put
; back what is there.
; -----------------------------------------------------------------------------
hd_det_ok:
    push ax
    push bx
    push di
    call hd_page_cur            ; DI = the row; CF = 1 no device
    jc .out
    test byte [di+HDD_FLAGS], 2
    jnz .out                    ; (test clears CF)
    stc
.out:
    pop di
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; hd_geom_src - the line that says where the geometry came from
; in:  [hd_sel] (a device exists)
; out: SI = a string, every one HDP_DX - HDP_LX px or less
; clobbers: SI (the output), flags
; -----------------------------------------------------------------------------
hd_geom_src:
    push ax
    push bx
    push di
    call hd_page_cur
    mov si, hd_s_srchand
    test byte [di+HDD_FLAGS], 2
    jnz .out
    mov si, hd_s_srcprobe
    test byte [di+HDD_FLAGS], 1
    jnz .out
    mov si, hd_s_srcnone
.out:
    pop di
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; hd_page_detect - the Detect button: the probe's geometry back, the hand-set
; one forgotten (SPEC.md 52.13.5.2)
; in:  [hd_sel], and hd_det_ok said yes
; out: nothing
; clobbers: AX, BX, flags - NOT DI, which is the ladder's pane left: its
;      repaint draws from it (a first cut clobbered it, and the page was
;      repainted at the device row's offset)
;
; The resident banked what the probe said before SYSTEM.CFG's record or any
; typing replaced it (hd_pgeom), and HSV_DETECT hands it over. From there it
; is the editor's own path: the row, hd_geom_push to the resident and the
; drive, the caption, and the staged settings - with bit 1 CLEARED, so
; hd_cfg_mark writes no geometry for this drive and the next boot uses the
; probe's. A probe that could not say gives zeroes, which is "Not detected"
; on the page and an unusable geometry, exactly what a boot would have left.
; -----------------------------------------------------------------------------
hd_page_detect:
    push di
    call hd_page_cur            ; DI = the row
    jc .out
    call hd_dev_ix
    mov [hd_req+HRQ_DEV], al
    mov al, HSV_DETECT
    call hd_svc_req
    jc .out                     ; a resident that does not know the verb
    mov ax, [hd_req+HRQ_CYL]    ; (HD_ABI_VER refuses that pair at load)
    mov [di+HDD_CYL], ax
    mov ax, [hd_req+HRQ_HEADS]
    mov [di+HDD_HEADS], ax
    mov ax, [hd_req+HRQ_SPT]
    mov [di+HDD_SPT], ax
    and byte [di+HDD_FLAGS], 0xFC   ; not typed, and usable only if it is
    call hd_geom_ok
    jc .push
    or byte [di+HDD_FLAGS], 1
.push:
    call hd_geom_push           ; stored and told to the drive, as the
    mov al, HDM_DETECTED        ; editor's are
    call hd_say
    call hd_cfg_mark
.out:
    pop di
    ret

; -----------------------------------------------------------------------------
; hd_dev_line - one device row's line, into hd_line (module internal)
; in:  AL = the device index
; out: hd_line holds a NUL string
; clobbers: flags
; -----------------------------------------------------------------------------
hd_dev_line:
    call os88_ent
    call hd_dev_row
    mov bx, di                  ; BX = the device row for the whole routine;
    mov di, hd_line             ; DI is the string cursor
    mov si, hd_s_bios
    cmp byte [bx+HDD_KIND], HDK_IDE
    jne .kind
    mov si, hd_s_ide
.kind:
    call hd_scat
    mov al, [bx+HDD_UNIT]       ; the DRIVE, not the row: an int 13h unit is
    and al, 0x7F                ; 80h/81h and an IDE one is 0/1, and neither
    xor ah, ah                  ; is the order we happened to probe them in
    call hd_utoa
    mov si, hd_s_two
    call hd_scat
    push di                     ; hd_geom_ok wants the row in DI
    mov di, bx
    call hd_geom_ok
    pop di
    jc .unknown
    mov ax, [bx+HDD_CYL]
    call hd_utoa4
    mov si, hd_s_x
    call hd_scat
    mov ax, [bx+HDD_HEADS]
    call hd_utoa3
    mov si, hd_s_x
    call hd_scat
    mov ax, [bx+HDD_SPT]
    call hd_utoa3
    mov si, hd_s_two
    call hd_scat
    push di
    mov di, bx
    call hd_dev_mb              ; AX = megabytes
    pop di
    call hd_utoa4
    mov si, hd_s_mb
    call hd_scat
    jmp short .done
.unknown:
    mov si, hd_s_unk
    call hd_scat
.done:
    mov byte [di], 0
    jmp os88_r_bp

; -----------------------------------------------------------------------------
; hd_page_ladder - the page's one coordinate ladder (module internal)
; in:  DI = pane left, DX = pane top, CX = pane-relative x, BX = relative y
;      (the gfx lock is HELD); [hd_pgpr] says whether this pass ACTS
; out: nothing
;
; THE LADDER IS THE HIT TEST (SPEC.md 13.8.4), so the press, the drag and the
; release all run this one description rather than three that have to agree.
; -----------------------------------------------------------------------------
hd_page_ladder:
    call os88_ent
    mov byte [hd_ftyped], 0     ; a click ends a typed number
    mov bp, dx
    mov dx, bx                  ; DX = the relative y, for the tests below;
                                ; CX stays the relative x down every rung

    cmp dx, HDP_R0Y - 2
    jl .done0
    cmp dx, HDP_EY - 2
    jl .devrow
    cmp dx, HDP_DY - 2
    jl .editor
    cmp dx, HDP_BY - 2
    jl .detect
    cmp dx, HDP_BY + HDP_BH
    jl .buttons
.done0:                         ; .done's own jump, here as well: every early
    jmp os88_r_bp                 ; refusal above and below then reaches it short

.devrow:
    xor al, al                  ; NOT an armable control: a row SELECTS, which
    call hd_ctl                 ; is a safe prefix action and keeps the press
    jc .done0                    ; (SPEC.md 13.6) - but it must not happen a
                                ; second time on the release's own hit test
    mov ax, dx
    sub ax, HDP_R0Y - 2
    mov bl, HDP_ROWH
    div bl
    cmp al, [hd_ndev]
    jae .done0
    call hd_sel_set             ; BOTH SIDES, and the resident's is the one that
    mov al, HDM_PICK            ; counts: the repaint below starts with hd_sync,
    call hd_say                 ; which copies the RESIDENT's [hd_sel] and
                                ; [hd_msgc] over ours - so a selection stored
                                ; only here was undone by the paint it asked
                                ; for, and the click flashed the page and
                                ; highlighted the row it started on
    jmp .repaint

.editor:
    cmp cx, HDP_MX
    jl .pickfield
    cmp cx, HDP_MX + HDP_BTW
    jl .minus
    cmp cx, HDP_PX
    jl .done0
    cmp cx, HDP_PX + HDP_BTW
    jge .done0
    mov ax, (1 << 8) | HDP_CPLUS    ; AH = the direction hd_page_adjust takes
    jmp short .adjust
.minus:
    mov ax, (0 << 8) | HDP_CMINUS
.adjust:
    call hd_ctl                 ; (AL alone: AH survives it)
    jc .done0
    mov al, ah
    call hd_page_adjust
    jmp .repaint
.pickfield:
    xor al, al                  ; a field SELECTS too - .devrow's reasoning
    call hd_ctl
    jc .done0
    xor bl, bl
.fscan:
    mov al, bl
    call hd_page_fieldx         ; (DX, the y, is spent: the band is known)
    cmp cx, ax
    jl .fnext
    add ax, dx
    cmp cx, ax
    jge .fnext
    mov [hd_field], bl
    jmp .repaint
.fnext:
    inc bl
    cmp bl, 3
    jb .fscan
    jmp .done

.detect:
    cmp cx, HDP_DX              ; the row's one control; the line beside it is
    jl .done                    ; lettering
    cmp cx, HDP_DX + HDP_DW
    jge .done
    mov al, HDP_CDETECT
    call hd_ctl
    jc .done
    call hd_det_ok              ; greyed: the line beside it already says why
    jc .done                    ; (SPEC.md 47 rule 5), so nothing to add
    call hd_page_detect
    jmp .repaint

.buttons:
    ; LEFT TO RIGHT, which is 0, 2, 1: the row reads Format, Install, Mount and
    ; the indices did not move with it (SPEC.md 52.4). The ladder walks the
    ; row in x order because each rung's `jl .done` means "in the gap before
    ; this button", and a rung out of order turns a gap into another button's
    ; interior - the click would land on whichever index was tested first.
    xor bl, bl                  ; BL = which button
    cmp cx, HDP_B0X
    jl .done
    cmp cx, HDP_B0X + HDP_BW0
    jl .hit
    mov bl, 2
    cmp cx, HDP_B2X
    jl .done
    cmp cx, HDP_B2X + HDP_BW2
    jl .hit
    mov bl, 1
    cmp cx, HDP_B1X
    jl .done
    cmp cx, HDP_B1X + HDP_BW1
    jge .done
.hit:
    mov al, bl                  ; ids are 1-based (0 means "nothing is down"),
    inc al                      ; and BL is the 0-based index hd_btn_ok wants
    call hd_ctl
    jc .done
    mov al, bl
    call hd_btn_ok
    jc .refused
    mov al, HDT_FORMAT          ; (HDT_FORMAT/HDT_INSTALL are hd_tool_open's
    or bl, bl                   ; own two words now, not verbs that cross)
    je .open
    mov al, HDT_INSTALL
    cmp bl, 2
    je .open
    call hd_mounted
    jc .domount
    call hd_unmount
    jmp short .saved            ; the SET of mounted drives is what the next
.domount:                       ; boot reads - STAGED, like every other
    call hd_mount               ; setting in the machine, and on the disk when
.saved:                         ; the panel closes (SPEC.md 31.8/52.6)
    call hd_cfg_mark
    jmp .repaint
                                ; Opening the tool stages nothing: the geometry
                                ; is all it reads, and the editor staged that on
                                ; the click that changed it. A Delete INSIDE it
                                ; can unmount, and stages there (SPEC.md 52.2.4)
                                ; Both tools repaint the PANE FIRST and open the
                                ; window SECOND. A Control Panel page draws
                                ; itself unclipped (SPEC.md 31.9) and the kernel
                                ; does not repaint after a click returns, so a
                                ; pane repaint AFTER wm_show paints straight
                                ; over the window it has just put up - which is
                                ; what the old Install dialog arrived doing.
                                ; (Install puts up no window of this image's
                                ; any more: it posts the wizard's launch.)
                                ; ...and a REFUSED open is the exception to
                                ; that ordering, because there is no window to
                                ; paint over: the caption it just set would
                                ; otherwise sit undrawn until something else
                                ; repainted the page (hdtool.inc)
.open:                          ; Install stages nothing either, for the tool's
    call hd_page_repaint        ; reason: what it changes is a DISK, and about
    call hd_tool_open           ; the machine's settings nothing at all
    jc .repaint
    jmp short .done
.refused:
    ; A greyed control explains itself (SPEC.md 47 rule 5), so the refusal
    ; says nothing new - it just makes sure the reason is on screen.
    mov al, HDM_NOGEOM          ; both sides, for .devrow's reason
    cmp byte [hd_ndev], 0
    jne .say
    mov al, HDM_NODEV
.say:
    call hd_say
.repaint:
    call hd_page_repaint
.done:
    jmp os88_r_bp

; -----------------------------------------------------------------------------
; hd_page_repaint - erase the pane and draw it again (module internal)
; in:  DI = pane left, BP = pane top; the lock is held
; out: nothing (all registers preserved)
;
; The pane and nothing else: a page draws itself and the kernel does not
; repaint after a click returns (SPEC.md 31.9).
; -----------------------------------------------------------------------------
hd_page_repaint:
    call os88_ent
    mov al, CWHITE
    call OSAPI_SET_COLOR
    mov ax, di
    mov bx, bp
    mov cx, di
    add cx, 221                 ; the pane: 221 x 132, and it GREW when a third
    mov dx, bp                  ; driver published a page (ctrl.inc's CP_CH).
    add dx, 131                 ; A short clear here leaves a stale strip at the
    call OSAPI_GFX_FILL         ; bottom of a click-repaint, and nothing says so
    mov dx, bp
    call hd_page_paint
    jmp os88_r_bp

; -----------------------------------------------------------------------------
; hd_msg_str - [hd_msgc] as a string in THIS image (module internal)
; in:  [hd_msgc], and [hd_nmnt] for the one that is built
; out: SI -> a NUL string in the rendering image's own segment
; clobbers: SI (the output), flags
;
; HDM_MOUNTED is composed rather than looked up, which is why the table has a
; 0 in that slot and not a pointer: a caption carrying a NUMBER cannot be a
; constant, and building it HERE is what lets the resident forget it entirely
; (hddabi.inc). Its buffer is its own and not hd_line, which every device row
; rewrites on the way past - a caption outlives the paint that put it up.
;
; An out-of-range code answers HDM_PICK rather than reading past the table:
; the byte crosses an image boundary, so it is INPUT and is treated as such.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; hd_tool_open - open one of the two windows (module internal)
; in:  AL = HDT_FORMAT or HDT_INSTALL
; out: CF = 0 a window is up, or the wizard's launch is posted; CF = 1 nothing opened and [hd_msgc] says why
; clobbers: flags
;
; THE RESIDENT'S NAME AND THE RESIDENT'S CONTRACT, so hd_page_click's two call
; sites did not move - and over here it is not a load at all. The resident's
; version brought this image in and called a verb; the page is IN this image,
; so the windows are a near call away and the only thing that can fail is the
; window itself. That is the whole of what moving the page bought the two
; buttons: the file is already here by the time either can be pressed.
; -----------------------------------------------------------------------------
hd_tool_open:
    push ax
    call hd_sync
    cmp al, HDT_FORMAT          ; hddtool.asm's own verbs did this first too
    jne .inst
    call hd_tw_open
    mov ax, [hd_twin]
    jmp short .chk
.inst:
    call hd_inst_post           ; INSTALL.O88, the wizard (SPEC.md 52.10.4)
.chk:
    or ax, ax                   ; CF = 0, and ZF = 1 = no window went up
    jnz .out
    mov al, HDM_NOTOOL
    call hd_say
    stc
.out:
    pop ax
    ret

; -----------------------------------------------------------------------------
; hd_inst_post - the Install button: START INSTALL.O88 (SPEC.md 52.10.4)
; in:  the gfx lock is HELD (a Control Panel click)
; out: AX = the launch window, 0 = none could be made (all else preserved)
;
; THERE IS ONE INSTALLER AND IT IS THE WIZARD. This image used to carry an
; Install window of its own beside the engine, and the wizard drives the same
; engine through HDT_PKG (ipkg.inc) - two faces on one stage machine, 1.4KB of
; this file for the second.
;
; POSTED, NOT CALLED: OSAPI_PKG_START wants the UI task with the gfx lock FREE
; and a Control Panel click holds it. A wake is the one deferral a driver can
; reach, and a wake needs a WINDOW, so this makes one that is never shown and
; lives exactly until its own wake: hd_lwake destroys it before it launches.
; While it exists hd_tbusy answers busy, so the Control Panel cannot free this
; image between the post and the wake. A second click before the wake reuses
; it (one queued wake per window, os88api.inc at OSAPI_WM_WAKE).
; -----------------------------------------------------------------------------
hd_inst_post:
    push bx
    push si
    mov bx, [hd_lwin]
    or bx, bx
    jnz .wake
    mov si, hd_ltpl
    call OSAPI_WM_CREATE        ; CF = 1: the window table is full
    jc .out
    mov [hd_lwin], bx
.wake:
    call OSAPI_WM_WAKE          ; CF = 1, the event ring full, is left: the
.out:                           ; window stays and the next click kicks it
    mov ax, [hd_lwin]
    pop si
    pop bx
    ret

; -----------------------------------------------------------------------------
; hd_lwake - the launch window's W_ONWAKE: the UI task, the gfx lock FREE
;
; THE BOOT VOLUME'S ROOT, because that is where INSTALL.O88 ships (SPEC.md
; 117.6) - on the floppy a machine booted from and, after an install, on C:.
; GOTO_QM and not GOTO_Q, so the name resolves there; the instance's own folder
; is put back the same way after.
; -----------------------------------------------------------------------------
hd_lwake:
    push es
    call OSAPI_GFX_LOCK
    call hd_lkill
    call OSAPI_GFX_UNLOCK
    call OSAPI_FILE_HERE        ; BL/DX = where this caller stands
    push bx
    push dx
    call OSAPI_VOL_SYS          ; BL = the volume the machine booted from
    xor dx, dx
    call OSAPI_FILE_GOTO_QM
    jc .fail
    xor cx, cx                  ; not holding an image...
    mov dx, cx
    mov es, cx                  ; ...and no document
    mov si, hd_s_inspkg
    call OSAPI_PKG_START
    jnc .back
.fail:
    push ds
    pop es
    mov si, hd_s_insfail
    xor cx, cx
    call OSAPI_TOAST
.back:
    pop dx
    pop bx
    call OSAPI_FILE_GOTO_QM
    pop es
    ret

; hd_lkill - destroy the launch window if there is one. The gfx lock is HELD
; (OSAPI_WM_DESTROY's contract); preserves every register
hd_lkill:
    push bx
    xor bx, bx
    xchg bx, [hd_lwin]
    or bx, bx
    jz .out
    call OSAPI_WM_DESTROY
.out:
    pop bx
hd_lkret:                       ; ...a `ret`, which is the paint the launch
    ret                         ; window is never asked for

hd_lwin:     dw 0               ; the launch window, 0 = no launch pending
hd_ltpl:     dw 0, 0, 8, 8, hd_s_inspkg, hd_lcls
; its CLASS (SPEC.md 11.104): every handler, and the flags it is born with
    OS88_CLASS hd_lcls, 0, PAINT, hd_lkret, ONWAKE, hd_lwake
TOASTRUN hd_s_insfail
              db 'Cannot start '   ; THREE STRINGS IN ONE RUN: the toast,
hd_s_inspkg: db 'INSTALL'           ; the name it starts, and inst.inc's
hd_s_o88:    db '.O88', 0           ; package suffix - so nothing goes between
TOASTEND

hd_s_page:   db 'Hard Drive', 0 ; THE PAGE'S HEADING, and the resident keeps
                                ; its own copy for DSV_CPNAME - cp_list
                                ; letters that one through the kernel's own
                                ; staging (SPEC.md 31.9), so the two are the
                                ; same eleven bytes in two images on purpose

; --- the page's OWN state, which came over with it (SPEC.md 52.13) ---------
; Every one of these was in the resident's bss and had exactly one reader:
; this file. hd_ndev and hd_sel are NOT here - they are
; hdcom.inc's and so exist in both images already, which is what makes
; hd_sync a copy rather than an ABI.
hd_field:    db 0               ; the C/H/S field the page has selected
hd_ftyped:   db 0               ; 1 = a digit was typed into it since the
                                ; last other key or click: the next appends
hd_ppx:      dw 0               ; the pane origin the last paint drew at, which
hd_ppy:      dw 0               ; is all a KEY has to draw with (hd_page_key)

hd_msg_str:
    push ax
    push bx
    push di
    mov al, [hd_msgc]
    cmp al, HDM_N
    jb .known
    xor al, al                  ; HDM_PICK: a code we do not have a string for
.known:
    cmp al, HDM_MOUNTED
    je .built
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov si, [hd_msg_tab+bx]
    jmp short .out
.built:
    mov di, hd_cap
    mov si, hd_s_mounted
    call hd_scat
    mov al, [hd_nmnt]
    xor ah, ah
    call hd_utoa
    mov si, hd_s_vol1           ; ' volume'...
    call hd_scat
    cmp byte [hd_nmnt], 1
    je .one
    mov byte [di], 's'          ; ...and 's' unless there is exactly one
    inc di
.one:
    mov byte [di], 0
    mov si, hd_cap
.out:
    pop di
    pop bx
    pop ax
    ret

hd_msg_tab:
    dw hd_s_pick                ; HDM_PICK
    dw hd_s_nosys               ; HDM_NOSYS
    dw hd_s_notool              ; HDM_NOTOOL
    dw hd_s_typed               ; HDM_TYPED
    dw hd_s_nogeom              ; HDM_NOGEOM
    dw hd_s_nodev               ; HDM_NODEV
    dw hd_s_mnotab              ; HDM_MNOTAB
    dw hd_s_mnofat              ; HDM_MNOFAT
    dw hd_s_mhave               ; HDM_MHAVE
    dw hd_s_mbig                ; HDM_MBIG
    dw hd_s_mfull               ; HDM_MFULL
    dw hd_s_unmounted           ; HDM_UNMOUNTED
    dw 0                        ; HDM_MOUNTED is BUILT, never looked up
    dw hd_s_detected            ; HDM_DETECTED
%if ($ - hd_msg_tab) / 2 != HDM_N
  %error "hd_msg_tab has drifted from hddabi.inc's HDM_* - one word per code, in order"
%endif

hd_cap:      times 32 db 0      ; ...and HDM_MOUNTED's buffer, which belongs
                                ; with the strings it is composed from

hd_s_install  equ hd_s_ititle   ; inst.inc's 'Install': one copy in the image
hd_s_bios:    db 'BIO'           ; ...and hd_s_s is its tail (vsp1)
hd_s_s:       db 'S', 0
hd_s_ide:     db 'IDE', 0
hd_s_x:       db 'x', 0
hd_s_unk:     db ' geometry unknown', 0
hd_s_c:       db 'C', 0
hd_s_h:       db 'H', 0
hd_s_minus:   db '-', 0
hd_s_plus:    db '+', 0
hd_s_format   equ hd_s_ttitle   ; tool.inc's 'Format': one copy in the image
hd_s_mount:   db 'Mount', 0
hd_s_unmount: db 'Unmount', 0
hd_s_pick:    db 'Pick a drive, then a button', 0
hd_s_nodev:   db 'No hard disk found', 0
hd_s_nogeom:  db 'Geometry unknown: type it', 0
hd_s_typed:   db 'Geometry set by hand', 0
hd_s_detected: db 'Geometry as detected', 0
hd_s_detect:  db 'Detect', 0
hd_s_srchand: db 'Set by hand ', 0   ; ONE WIDTH, so each paints over the
hd_s_srcprobe: db 'As detected ', 0  ; last in one opaque run (SPEC.md
hd_s_srcnone: db 'Not detected', 0   ; 6.6: nothing drawn twice)
hd_s_mounted: db 'Mounted ', 0
hd_s_mnofat:  db 'No FAT partition on it', 0
hd_s_mhave:   db 'Already mounted', 0
hd_s_unmounted: db 'Unmounted', 0
hd_s_mnotab:  db 'No partition table yet', 0
hd_s_mfull:   db 'No free'           ; ...and hd_s_vol1 is its tail: ONE run,
hd_s_vol1:    db ' volume', 0        ; so nothing may be inserted between
hd_s_mbig:    db 'Partition is over 2GB', 0
hd_s_nosys:   db 'Need the system disk', 0
hd_s_notool:  db 'Tool would not open', 0

