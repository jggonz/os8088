; =============================================================================
; os8088 - cpw_bak.inc
;
; The wide Backup page (SPEC.md 31.17.5), assembled into CPWIDE.DRV after the
; Theme page (cpwide.inc %includes it), whose press, drag and release procs
; (cpt_press, cpt_drag, cpt_up) carry this page's two buttons too. Prefix
; `cpwb_`. ES = the image's data view, DS = KERNEL_SEG, the gfx lock held,
; every coordinate CONTENT-relative (the kit's contract, SPEC.md 135.5).
;
; WHAT IS DRAWN. Three group boxes down the page area, each as wide as it is:
; Back Up (what a backup holds and where to keep it, the button), Restore
; (what restoring does, the one-drive steps, the button and a status line)
; and Moving to a new release (the three steps the page exists for). The
; words are cpk_text's, set to the width the window has - a 760-wide window
; sets them in fewer lines than a 616-wide one - and the buttons sit under
; them, so their rects are laid at the paint into the page block, where a
; press finds them: a press follows a paint, and the page block is this
; page's while it shows (SPEC.md 135.5.1).
;
; WHAT IS NOT HERE. Every action is CTRL.DRV's, through CPG_BAK: the buttons
; open the Standard File dialog there, the answer is checked and written
; there (cpbak.inc), and CTRL.DRV asks for the status line again (CWV_BAK)
; when an answer changes whether a restore waits for the system disk.
; =============================================================================

%ifdef OS88_DRIVERS
section .modv

CPWB_TX     equ (CPT_L + 4 + 7) & 0FFF8h ; the words' left: the group title's
                                ; own x (cpk_group's), on a byte (font_run's
                                ; single store, SPEC.md 6.1.1)
CPWB_GAP    equ 12              ; above the first group, and between two
CPWB_BW     equ 104             ; a button: 'Restore...' is 80px of label
CPWB_BH     equ 18              ; ...the Theme page's height
CPWB_NOTE   equ 12              ; the status line's rows under Restore...:
                                ; 4 of air and its 8

; --- the page block (CPW_W_PAGE, 80 bytes); CPT_PX/PY are cpt_press's ---------
CPWB_B0     equ CPW_W_PAGE + 24 ; 4 dw: Back Up...'s rect, laid at the paint
CPWB_B1     equ CPW_W_PAGE + 32 ; 4 dw: Restore...'s
CPWB_NY     equ CPW_W_PAGE + 40 ; dw  the status line's top
CPWB_NW     equ CPW_W_PAGE + 42 ; dw  the words' width, in characters
%if CPWB_NW + 2 > CPW_W_PAGE + CPW_W_PAGEN || CPWB_B0 < CPT_PY + 2
  %error "cpw_bak: the Backup page's bytes leave the page block or meet cpt_press's"
%endif
%if CPWB_B1 != CPWB_B0 + 8
  %error "cpw_bak: cpwb_btn finds button AL's rect at CPWB_B0 + 8 * AL"
%endif

; -----------------------------------------------------------------------------
; cpw_bak_paint - the whole page (cpw_page's, while [cp_sel] is CP_IBAK)
; -----------------------------------------------------------------------------
cpw_bak_paint:
    call cpd_ground             ; the ground, the page area to the status rule
    mov byte [es:CPW_W_GND], 1  ; ...white and fresh: no padding to pay
    call cpt_r9                 ; CX = the groups' right edge; the words stop
    mov ax, cx                  ; 8px inside it
    sub ax, CPWB_TX + 7
    mov cl, 3
    shr ax, cl
    mov [es:CPWB_NW], ax
    mov bx, CPW_BY + CPWB_GAP
    mov si, cpwb_s_g0           ; Back Up
    mov di, CPWB_B0
    xor bp, bp
    call cpwb_group
    mov di, CPWB_B1             ; Restore, and room for its status line
    mov bp, CPWB_NOTE
    call cpwb_group
    add dx, 4
    mov [es:CPWB_NY], dx
    xor di, di                  ; Moving to a new release: words alone
    xor bp, bp
    call cpwb_group
    mov byte [es:CPW_W_GND], 0
    ; fall into cpwb_note

; -----------------------------------------------------------------------------
; cpwb_note - the Restore group's status line: what a restore does, or - while
; CTRL.DRV holds a checked backup for the system disk (CPG_BAK AL = 2) - the
; one thing left to do, white on a blue bar. One padded run and the four
; spans round it either way (CPW_W_GND is 0), so a new line replaces the old
; in one pass. AX BX CX DX SI DI BP spent
; -----------------------------------------------------------------------------
cpwb_note:
    mov ax, CPG_BAK << 8 | 2
    call cpw_gate               ; AL = 1: a backup waits for the system disk
    mov si, cpwb_s_cap
    mov bx, (CWHITE << 8) | CBLACK
    dec al
    jnz .d
    mov si, cpwb_s_wait
    mov bx, (CBLUE << 8) | CWHITE
.d:
    push bx
    mov [gfx_color], bh         ; --- the band round the run, in its paper:
    mov bp, [es:CPWB_NY]        ; 2 rows above and below, 4 columns either
    mov cx, [es:CPWB_NW]        ; side - four fills that meet neither the run
    shl cx, 1                   ; nor each other, so the waiting line is a
    shl cx, 1                   ; 12-row bar and the caption, white, takes
    shl cx, 1                   ; it away in the same pass
    add cx, CPWB_TX + 3         ; CX = the band's right
    mov ax, CPWB_TX - 4         ; AX = its left
    lea bx, [bp - 2]
    lea dx, [bp - 1]
    call cpw_fill               ; above
    lea bx, [bp + 8]
    lea dx, [bp + 9]
    call cpw_fill               ; below
    mov bx, bp
    lea dx, [bp + 7]
    push cx
    mov cx, CPWB_TX - 1
    call cpw_fill               ; left
    pop cx
    mov ax, cx
    sub ax, 3
    call cpw_fill               ; right
    pop ax                      ; AX = paper and ink
    mov dx, bp
    mov cx, CPWB_TX
    mov di, [es:CPWB_NW]
    xor bl, bl
    jmp cpk_text

; -----------------------------------------------------------------------------
; cpwb_group - one group box: its title, its words (paragraphs 4px apart),
;              its button under them, and BP rows more inside the frame
; in:  BX = its top; SI = its record: the title, the paragraphs and an empty
;      one, end to end, then - when DI names a rect in the page block, 0
;      none - the button's label; BP = the rows to leave under the button
; out: DX = the row under the button (or the words); BX = the next group's
;      top; SI = past the record. AX CX DI spent, BP kept
; -----------------------------------------------------------------------------
cpwb_group:
    push bx                     ; the top and the title, for the frame
    push si
.t:
    cs lodsb                    ; past the title
    or al, al
    jnz .t
    lea dx, [bx + CPK_BANDH + 8]
.p:
    cmp byte [cs:si], 0
    je .pe
    push di
    mov cx, CPWB_TX
    mov di, [es:CPWB_NW]
    mov ax, (CWHITE << 8) | CBLACK
    xor bl, bl
    call cpk_text               ; DX = under the paragraph
    pop di
.s:
    cs lodsb                    ; SI past it
    or al, al
    jnz .s
    add dx, 4
    jmp short .p
.pe:
    inc si                      ; past the empty one
    or di, di
    jz .f
    mov ax, CPWB_TX - 4         ; --- the button, its rect into the block
    mov bx, dx
    add dx, CPWB_BH - 1
    mov cx, ax
    add cx, CPWB_BW - 1
    mov [es:di], ax
    mov [es:di + 2], bx
    mov [es:di + 4], cx
    mov [es:di + 6], dx
    xor di, di                  ; (SI = its label)
    call cpk_button
.sk:
    cs lodsb                    ; past the label
    or al, al
    jnz .sk
    inc dx                      ; DX = the row under it
.f:
    pop ax                      ; AX = the title...
    pop bx                      ; ...BX = the top
    push si
    push dx
    xchg ax, si
    add dx, bp                  ; the frame: BP rows more, and 7 of air
    add dx, 7
    mov ax, CPT_L
    call cpt_r9
    call cpk_group
    mov bx, dx
    add bx, CPWB_GAP + 1
    pop dx
    pop si
    ret

; -----------------------------------------------------------------------------
; The two buttons, through the Theme page's procs (cpw_thm.inc): cpt_press
; asks cpwb_geo (nothing: the rects are the paint's) and cpwb_btn for each
; -----------------------------------------------------------------------------
; cpwb_btn - button AL (0 Back Up..., 1 Restore...): AX/BX/CX/DX its rect, SI
; its label, DI = 0 its look
cpwb_btn:
    cbw
    mov si, ax
    mov cl, 3
    shl si, cl
    mov ax, [es:CPWB_B0 + si]
    mov bx, [es:CPWB_B0 + si + 2]
    mov cx, [es:CPWB_B0 + si + 4]
    mov dx, [es:CPWB_B0 + si + 6]
    or si, si
    mov si, cpwb_s_bak
    jz .l
    mov si, cpwb_s_res
.l:
    xor di, di
cpwb_geo:
    ret

; cpw_bak_click - a press at AX/BX (content): a button armed, or nothing
cpw_bak_click:
    mov si, cpwb_geo
    mov bp, cpwb_btn
    jmp cpt_press

; cpw_bak_up / cpw_bak_drag - the release and the drag of an armed button:
; AX = its id, CX/DX the SCREEN point (the release) or the content one (the
; drag, cpw_edge's). The release over it is CTRL.DRV's action (CPG_BAK AL =
; 0 / 1); when that opened no dialog - a Restore... that wrote the held
; backup, or found the system disk still missing - the status line is drawn
; again to say so
cpw_bak_up:
    sub cx, [es:CPW_W_OX]
    sub dx, [es:CPW_W_OY]
    mov di, cpwb_edge.bup
    jmp short cpwb_edge
cpw_bak_drag:
    mov di, cpt_drag
cpwb_edge:
    sub ax, CPW_ID0 + 1
    cmp ax, 1
    ja .r
    mov si, cpwb_geo
    mov bp, cpwb_btn
    jmp di
.bup:
    call cpt_up                 ; drawn up again; CF = 1 slid off it
    jc .r
    mov ah, CPG_BAK             ; AL = 0 Back Up..., 1 Restore...
    call cpw_gate               ; CF = 1: a dialog opened over the page,
    jnc cpwb_note               ; which nothing may draw under now
.r:
    ret

; cpw_bak_ev - CWV_BAK: an answer changed whether a restore waits - the
; status line again, when this page is the one showing and the face fits
cpw_bak_ev:
    cmp byte [cp_sel], CP_IBAK
    jne cpwb_edge.r
    call cpw_org
    call cpw_big
    jb cpwb_edge.r
    jmp cpwb_note

; --- the words: each paragraph is set by cpk_text to the window's width, two
; lines at most at 616 wide (57 characters), so the three groups fit above the
; status line there with room to spare; the status line's two are one line
; at that width, and pad to it, so either replaces the other ----------------
cpwb_s_g0:
    db 'Back Up', 0
    db "Saves every setting in this panel and the desktop's "
    db 'shortcuts to one file, unsaved changes included.', 0
    db 'Keep it on a floppy of its own, not on the system disk.', 0
    db 0
cpwb_s_bak:
    db 'Back Up...', 0
cpwb_s_g1:
    db 'Restore', 0
    db 'Checks a backup, writes it to the system disk and restarts '
    db 'os8088 with it. Anything else changes nothing.', 0
    db 'One drive? Pick the file on the backup floppy, then put the '
    db 'system disk back and click Restore... again.', 0
    db 0
cpwb_s_res:
    db 'Restore...', 0
cpwb_s_g2:
    db 'Moving to a new release', 0
    db '1. On the old system disk: Back Up...', 0
    db '2. Start the machine from the new system disk.', 0
    db '3. Open this page there and click Restore...', 0
    db 'Restore on the same kind of system disk it came from.', 0
    db 0
cpwb_s_cap:
    db 'Restoring restarts os8088; unsaved changes are not kept.', 0
cpwb_s_wait:
    db 'Waiting: put the system disk in, then click Restore...', 0
cpwb_s_wait.end:
%if cpwb_s_wait - cpwb_s_cap > 58 || cpwb_s_wait.end - cpwb_s_wait > 58
  %error "cpw_bak: a status line must be one line at 616 wide (57 characters)"
%endif

%endif ; OS88_DRIVERS
section .text
