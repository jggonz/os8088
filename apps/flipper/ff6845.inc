; =============================================================================
; os8088 - apps/flipper/ff6845.inc - the CGA's and the Hercules's video
; module, as SOURCE. ffcga.asm and ffherc.asm each set the card's numbers and
; include this; they share no assembled byte (FLIPPER-SPEC 5.9).
;
; The table is a flat bitmap in RAM (the spine's claims: one for the CGA,
; two for the Hercules, so no line is found by adding to a segment) and the
; screen is a RING of 8,192 bytes a bank scrolled by the 6845's start
; address (FLIPPER-SPEC 7): world row R lives at (row bytes x R) mod 8192 in
; every bank whatever the scroll. The module calls no kernel slot, reads and
; writes nothing through CS and adds to no segment.
;
; PORTED, not written (docs/plans/completed/FLOPPY-FLIPPER-REUSE.md sections 3 and 4;
; Bonanza is on the bounce-bonanza branch, apps/bonanza/bzvideo.inc):
;   the ring, the order   its section 148.2: entering rows into the slack
;                 FIRST, then the wait, then the start address, then boxes.
;   ffv_wrow      bz_row (:481), by way of tests/ffprobe/ffp2.asm f2_wrow:
;                 a MOVSW run a bank, SPLIT IN TWO where the row crosses the
;                 ring's end. bz_row measured 6.9k clk a CGA row pair and
;                 11.2k a Hercules row; the probe, from a flat image, 4.2k
;                 and 8.3k - and 27k for the crossing row, which it wrote a
;                 byte at a time. CHANGED from bz_row: no block map, so a
;                 line is one REP MOVSW and not a word column at a time.
;   ffv_start     bz_flip (:329): R12 then R13; skipped for a still view.
;   beyond the slack   the probe's f2_show: rows the slack has no room for
;                 go in after the sync begins, over rows the finished frame
;                 no longer needs (docs/reports/
;                 FLIPPER-PROBE-CGA-SLACK-2026-12-22.md).
;   the fine scroll    the probe's R5 (probe P2).
;   ffv_fill      bz_boxc (:855): the box refilled in RAM from the picture,
;                 no MUL in a line. CHANGED: the source is a flat image, so
;                 a line is one REP MOVSW; bz_boxc's column-major chain
;                 existed to read a block map once a block.
;   ffv_blit      bz_blit's whole-sprite path (:1142, about 3.5k a frame):
;                 mask AND, frame OR, frames pre-ANDed, the frame's word
;                 reached as [BX + SI] behind the mask's. CHANGED: a row is
;                 three words (a frame is stored at each of its four shifts,
;                 FLIPPER-SPEC 6.7), where Bonanza's was two and a byte.
;   ffv_boxw      bz_boxw (:3349, 4,147 clk CGA, 3,842 Hercules): one
;                 unrolled block a width, entered through a table, a card
;                 row a turn, the ring's end tested once a card row.
;                 CHANGED: a box is whole card rows here (its lines are
;                 rounded out to rows when it is made), so there is no entry
;                 part-way into a row and no tail of odd lines.
;   ffv_wrun      bz_wseg (:3597): a run split where it crosses the ring's
;                 end - in bytes, because a Hercules row starts on an odd
;                 address (5 blank bytes).
;   interrupts    off only from the rise through a box near the view's top
;                 (the engine, on FFR_ROW0).
; NEW: clipping the ball to the rows in the ring, and a box made of the
; union of the old and new sprite when they are near and of two boxes when
; they are not (the ball moves up to 20 pixels an image here; Bonanza's 2).
;
; The including file defines: FV_KIND, FV_RB (ring bytes a row), FV_LEFT
; (blank bytes before the picture), FV_RL and FV_LSH (lines a row), FV_ROWS
; (rows shown) and FV_R7 (the sync's row that centres them),
; FV_CRTC, FV_R5 (R5 as the mode leaves it),
; FV_SLACK (rows the slack takes), FV_RH and FV_BH (a roll and a blur
; frame's lines), FV_TOPG, FV_VRPORT, FV_VRBITS, FV_REFP.
; =============================================================================

%include "ffcov.inc"            ; the cover (FLIPPER-SPEC 60)
%if FV_KIND = FFK_CGA
FFCOV_ROOM  equ FFCV_FINEC
%else
FFCOV_ROOM  equ FFCV_FINEH
%endif
FFCOV_HROOM equ FFCOV_ROOM      ; (all of it is help's)
FV_RING     equ 2000h           ; a bank of the ring
FV_IMGB     equ 80              ; picture bytes a line, either card
FV_BW       equ 12              ; a box buffer's bytes a line: 6 words
FV_BL       equ 24 * FV_RL      ; ...and its lines: 24 card rows
FV_SPB      equ 6               ; a stored sprite row's bytes (FFB6_ROWB)
FV_RSZ      equ FV_RH * FV_SPB  ; a roll frame at one shift
FV_BSZ      equ FV_BH * FV_SPB  ; a blur frame's mask, or its pixels
FV_HLEAD    equ 2304            ; counts ahead of the beam a box must start (it
                                ; is written top down, about as fast)
FV_HSLK     equ (FV_RING / FV_RB - FV_ROWS) * FV_RL ; lines the ring has over
FV_CAP      equ FV_RING / FV_RB ; the rows the ring has room for, each whole
FV_AHD      equ (FV_CAP - FV_ROWS) / 2 ; rows kept ready on a standing view's sides
FV_XBAND    equ 8               ; lines a band of a flipper's box
FV_XPOOL    equ 1600            ; ...and the bytes all their spans have
FV_XCOST    equ 3000            ; PIT counts one is given
FV_FWALK    equ 45              ; ...and an entry of ffv_fresh's list
FV_MASK     equ FFB_HEAD        ; the roll segment: the four roll masks...
FV_ROLL     equ FV_MASK + 4 * FV_RSZ ; ...then the frames, four shifts each
FV_BLURO    equ FV_ROLL + FFB_NROLL * 4 * FV_RSZ ; blur, when it shares

; --- the header and the card block ----------------------------------------------
ffv_hdr:
    FFV_HEADER                  ; (ffabi.inc: the verbs, help's room)
    dw FV_KIND
    dw FV_VRPORT
    dw FV_VRBITS
    dw FV_REFP
    dw 0                        ; no palette steps; interrupts as they are
    dw 1                        ; the bit is the sync itself
    dw FV_B0                    ; scan lines from the sync's start to the
                                ; view's first (the 6845's R4, R7 and R9)
    dw (FV_REFP * 16 + FV_SCAN / 2) / FV_SCAN ; a scan line, 1/16 PIT counts
    dw FV_HMAX

; a box: its first byte in a line (even), its first line (a row's first),
; its words a line, its lines (whole rows), its buffer
%define BX_X 0
%define BX_Y 2
%define BX_W 4
%define BX_H 6
%define BX_BUF 8
%define BX_SIZE 10
; a sprite's footprint: byte, rows-rounded first and last line, clipped
%define SP_B 0
%define SP_Y0 2
%define SP_Y1 4
%define SP_SIZE 6

; -----------------------------------------------------------------------------
; FFV_INIT - ES:DI = the link block: the segments, and the card's registers
; -----------------------------------------------------------------------------
ffv_v_init:
    FF_VERB_IN
    cld
%if FV_KIND = FFK_CGA
    mov al, [es:di + FFL_EGA]
    mov [ffv_ega], al
%endif
    mov bx, [es:di + FFL_DESC]  ; the table's cover (FLIPPER-SPEC 60): its
    push es                     ; block rides the picture's first band,
    mov es, [es:di + FFL_EDS]   ; FFP_COV says where
    mov ax, [es:bx + FFP_TLINES] ; (and its height: FLIPPER-SPEC 110)
    mov [ffv_tln], ax
    mov cl, FV_LSH
    shr ax, cl
    mov [ffv_trw], ax
    mov bx, [es:bx + FFP_COV]
    pop es
    mov [ffv_cvl], bx
    mov ax, [es:di + FFL_VSEG]
    mov [ffv_vseg], ax
    mov ax, [es:di + FFL_IMG0]
    mov [ffv_img0], ax
    mov ax, [es:di + FFL_IMG1]
    mov [ffv_img1], ax
    mov ax, [es:di + FFL_SPLIT]
    mov [ffv_split], ax
    mov ax, [es:di + FFL_POSE]  ; the pose store (FLIPPER-SPEC 31)
    mov [ffv_pseg], ax
    mov ax, [es:di + FFL_MAP1]  ; (where a flipper's poses may be: below)
    mov [ffv_fseg], ax
    mov ax, [es:di + FFL_BALL0]
    mov [ffv_ball0], ax
    mov word [ffv_bluro], FV_BLURO
    mov dx, [es:di + FFL_BALL1]
    mov [ffv_ball1], dx
    cmp ax, dx
    je .one
    mov word [ffv_bluro], 0
.one:
    push ax
    call ffv_dinit              ; the display (FLIPPER-SPEC 15)
    pop ax
    push ax                     ; this card's FFC_FLIP, copied here
    push ds
    mov si, [es:di + FFL_FLIP]
    mov ds, [es:di + FFL_EDS]
    pop es
    mov di, ffv_fj
    mov cx, [FFM_SIZE]          ; (to the engine's end at most: ffvga.asm)
    sub cx, si
    cmp cx, FV_FJSZ
    jbe .fj
    mov cx, FV_FJSZ
.fj:
    shr cx, 1
    rep movsw
    push es
    pop ds
    pop ax
    cmp word [ffv_fj + FFJ_NPOSE], FV_MAXPOSE
    ja .bad
    push ax
    mov ax, [ffv_pseg]          ; AX = where the flippers' poses are: the store,
                                ; or behind the regions (FLIPPER-SPEC 81)
    mov word [ffv_nfl], FFJ_NFLIP ; (the sprites the plate has not got: this
    mov bx, [ffv_fj + FFJ_FLS]  ; table's flippers, FLIPPER-SPEC 80)
    or bx, bx
    jz .fls
    mov cx, [ffv_fj + bx + FFBK_SEG]
    jcxz .fl0
    mov ax, [ffv_fseg]
    dec cx                      ; (CX = props that are there with them)
.fl0:
    mov bx, [ffv_fj + bx + FFBK_N]
    mov [ffv_nfl], bx
    add cx, bx
    jmp short .fls1
.fls:
    mov cx, FFJ_NFLIP
.fls1:
    mov [ffv_fseg], ax
    mov ax, FFJF_SIZE
    mul cl
    add ax, ffv_fj + FFJ_FLIP
    mov [ffv_flend], ax
    call ffv_linit
    pop ax
    mov cx, [ffv_fj + FFJ_NSPR]
    cmp cx, FFJ_MAXSPR2
    ja .bad
    mov [ffv_nspr], cx
    push ax
    call ffv_tabs
    pop ax
    mov es, ax                  ; the frames must be the shape this module
    cmp byte [es:FFB_RH], FV_RH ; was built for
    jne .bad
    cmp byte [es:FFB_BH], FV_BH
    jne .bad
%if FV_KIND = FFK_CGA
    mov dx, 3D8h                ; mode 5's bit: cyan, red and white
    mov al, 2Eh                 ; (Bonanza's bz_cmode with bit 2)
    out dx, al
    inc dx
    mov al, 30h                 ; ...bright
    out dx, al
%endif
    mov byte [ffv_r5now], 0FFh
%if FV_KIND = FFK_CGA
    cmp byte [ffv_ega], 0
    je .m6845
    ; ON AN EGA (FLIPPER-SPEC 97.6) R5, R6 and R7 are other registers, so none of
    ; them is written: R5 is said to be as it should. Its own say the same: the
    ; display's end after the view's rows, the sync's start and end five lines up,
    ; which is where FV_B0 has them
    mov byte [ffv_r5now], FV_R5
    mov dx, FV_CRTC
    mov ax, (FV_ROWS * FV_RL - 1) * 256 + 12h
    out dx, ax
    mov ax, 0DC10h
    out dx, ax
    mov ax, 2F11h
    out dx, ax
    mov ah, 10h
    call ffv_epal
    jmp short .crt
.m6845:
%endif
    mov dx, FV_CRTC             ; FV_ROWS rows shown, the sync moved up to
    mov ax, FV_ROWS * 256 + 6   ; centre them (bz_vinit's two writes). Fewer
    out dx, ax                  ; rows than the mode's is what gives the ring
    mov ax, FV_R7 * 256 + 7     ; its slack (FLIPPER-SPEC 7, 49)
    out dx, ax
.crt:
    mov byte [ffv_old], 0
    mov word [ffv_nbox], 0
    mov word [ffv_pendn], 0
    push ds                     ; every sprite at rest, in the picture (the
    pop es                      ; plate itself has no flipper: FLIPPER-SPEC
    mov di, ffv_pose            ; 13): pose 0 is asked for, and the picture
    mov cx, 4 * FFJ_MAXSPR2      ; brought to it whole. The glass is
    xor al, al                  ; FFV_SHOW's to write, so it too holds pose 0
    rep stosb                   ; and nothing is owed
    xor ax, ax
    mov [ffv_pp + FV_DOWE], ax  ; (ffv_pose, ffv_poset, ffv_gp, ffv_gowe)
    mov [ffv_pp + FV_DOWE + 2], ax
    mov [ffv_nowed], al
    mov [ffv_gln], ax
    mov word [ffv_sle], ffv_sl
    xor bx, bx
.fl:
    mov byte [ffv_pose + bx], 0FFh ; (the flippers: the plate has none. A
    call ffv_stales             ; prop's pose 0 IS the plate - tools/fftable.py
    inc bx                      ; refuses one that is not)
    cmp bx, [ffv_nfl]
    jb .fl
    xor ax, ax
    mov dx, 0FFFFh              ; (every line)
    call ffv_fresh
    push ds
    pop es
    mov di, ffv_ol
    mov cx, FV_OLN * FV_OLSZ / 2
    mov ax, 0FFFFh
    rep stosw
    xor al, al                  ; the roll frames' outline, at its four shifts;
.ol:                            ; the blur frames' when there is time (ffv_xfill)
    push ax
    call ffv_olmake
    pop ax
    inc ax
    cmp al, 4
    jb .ol
    mov [ffv_xm], al
    mov es, [ffv_img0]
    mov bx, [ffv_cvl]
    call ffv_covinit
    clc
    jmp short .out
.bad:
    stc
.out:
    FF_VERB_OUT

; -----------------------------------------------------------------------------
; FFV_SHOW - AX = the top line: every row of the view written, then the
; start address
; -----------------------------------------------------------------------------
ffv_v_show:
    FF_VERB_IN
    cld
    mov [ffv_line], ax
    mov cl, FV_LSH
    shr ax, cl
    mov [ffv_top], ax
    mov [ffv_new], ax
    mov [ffv_vlo], ax           ; (nothing in the ring is anything's yet)
    mov [ffv_vhi], ax
    call ffv_nlines
    mov word [ffv_step], 1
%if FV_LEFT
    call ffv_sides
    mov ax, [ffv_top]
%endif
    mov cx, FV_ROWS
    call ffv_wrows
    mov byte [ffv_hset], 0      ; (no half-view, and no second box: 67)
    mov word [ffv_nbox2], 0
    mov ax, [ffv_top]
    call ffv_start
    call ffv_fine
    FF_VERB_OUT

; -----------------------------------------------------------------------------
; FFV_ROWS - AX = the next image's top line, CX = the settings. The rows the
; view gains THAT THE RING HAS NOT GOT (FLIPPER-SPEC 90: [ffv_vlo], [ffv_vhi],
; the rows it holds as the picture has them, the view and those beside it): as
; many as go into the slack now, nearest the view first; any more are left for
; after the sync ([ffv_pendr], [ffv_pendn])
; -----------------------------------------------------------------------------
ffv_v_rows:
    FF_VERB_IN
    cld
..@ffv_t_rows0:
    mov [ffv_set], cl
    mov [ffv_line], ax
    mov cl, FV_LSH
    shr ax, cl
    mov [ffv_new], ax
    mov word [ffv_pendn], 0
    cmp ax, [ffv_top]
    je .r
    call ffv_nlines
    call ffv_leave              ; (what is owed to rows the view leaves)
    mov ax, [ffv_new]
    mov cx, [ffv_vlo]
    sub cx, ax
    ja .up
    add ax, FV_ROWS
    mov cx, ax
    mov ax, [ffv_vhi]
    sub cx, ax                  ; down: from the last row held on
    jbe .r
    mov word [ffv_step], 1
    mov dx, [ffv_top]
    add dx, FV_ROWS + FV_SLACK
    sub dx, ax                  ; DX = those the slack takes
    jmp short .go
.up:                            ; up: from the first row held, upward
    mov ax, [ffv_vlo]
    mov dx, ax
    sub dx, [ffv_top]
    add dx, FV_SLACK
    dec ax
    mov word [ffv_step], -1
.go:
    call ffv_frows              ; (the picture up to date, in those rows)
    or dx, dx
    jg .g1
    xor dx, dx
.g1:
    cmp dx, cx
    jbe .g2
    mov dx, cx
.g2:
    sub cx, dx
    mov [ffv_pendn], cx
    mov cx, dx
    jcxz .pend
    call ffv_wrows
.pend:
    mov [ffv_pendr], ax
.r:
..@ffv_t_rows1:
    FF_VERB_OUT

; ffv_frows - THE PICTURE UP TO DATE in CX rows from AX, [ffv_step]'s way: a
; sprite's pose may have gone to the glass alone. Keeps AX, CX, DX
ffv_frows:
    cmp byte [ffv_stale], 0
    je .r
    push ax
    push cx
    push dx
    mov dx, ax
    inc dx
    cmp word [ffv_step], 0
    jl .up
    add dx, cx                  ; [AX, AX + CX)
    dec dx
    jmp short .l
.up:
    sub ax, cx                  ; [AX - CX + 1, AX + 1)
    inc ax
.l:
%rep FV_LSH
    shl ax, 1
    shl dx, 1
%endrep
    call ffv_fresh
    pop dx
    pop cx
    pop ax
.r:
    ret

; -----------------------------------------------------------------------------
; THE ROWS THE RING HOLDS (FLIPPER-SPEC 90). [ffv_vlo] to [ffv_vhi], at most
; FV_CAP of them, are the picture's rows with every sprite as it was asked for
; - whatever the view: rows it has left, and rows written ahead of it. What
; changes a line outside the view says so (ffv_vtrim), and the range is cut
; back to the view's side of it: those rows are written again before they show.
; ffv_vtrim - lines [AX, DX) of the table are not what the ring has. Those in
; the view are owed to the glass and stay. Clobbers AX, DX
; -----------------------------------------------------------------------------
ffv_vtrim:
    cmp ax, [ffv_nl0]           ; (all of them in the view: the usual ones)
    jb .go
    cmp dx, [ffv_nl1]
    jbe .in
.go:
    add dx, FV_RL - 1
%rep FV_LSH
    shr ax, 1
    shr dx, 1
%endrep
    push bx
    mov bx, [ffv_new]
    cmp ax, bx
    jae .dn
    cmp dx, bx                  ; above the view
    jbe .a
    mov dx, bx
.a:
    cmp [ffv_vlo], dx
    jae .r
    mov [ffv_vlo], dx
.r:
    pop bx
.in:
    ret
.dn:
    add bx, FV_ROWS
    cmp dx, bx
    jbe .r
    cmp ax, bx                  ; below it
    jae .b
    mov ax, bx
.b:
    cmp [ffv_vhi], ax
    jbe .r
    mov [ffv_vhi], ax
    pop bx
    ret

; ffv_nlines - [ffv_nl0], [ffv_nl1]: [ffv_new]'s view, in lines. Clobbers BX
ffv_nlines:
    mov bx, [ffv_new]
%rep FV_LSH
    shl bx, 1
%endrep
    mov [ffv_nl0], bx
    add bx, FV_ROWS * FV_RL
    mov [ffv_nl1], bx
    ret

; ffv_sbox - sprite BX: AX, DX = its box's first line and the one past its last
; (a loose thing's: where it is put back, or its cell). Clobbers SI
ffv_sbox:
    cmp bx, [ffv_lfst]
    jae .loose
.rec:
    mov si, bx
    shl si, 1
    mov ax, [si + ffv_sy0]
    mov dx, [si + ffv_sy1]
    ret
.loose:
    mov ax, bx
    sub ax, [ffv_lfst]
    cmp ax, 2 * FFLO_MAX
    jae .rec
    shr ax, 1
    mov si, ffv_ls + LS_OB
    jnc .l1
    mov si, ffv_ls + LS_CB
.l1:
    mov dl, LS_SIZE
    mul dl
    add si, ax
    mov ax, [si + FFJF_Y]       ; (its boxes begin as a record does)
    mov dx, ax
    add dx, [si + FFJF_H]
    ret

; ffv_leave - the view is about to be [ffv_new]'s: a sprite owed to the glass is
; paid in that view alone, so its lines in rows the view leaves are not held. Nor are
; a display's that a page kept back still owes (115.6, 105.7). Clobbers AX, BX, DX,
; SI, DI
ffv_leave:
    call ffv_dtrim
    xor di, di
.s:
    cmp di, [ffv_gln]
    jae .r
    mov bl, [ffv_gl + di]
    xor bh, bh
    inc di
    cmp byte [ffv_gowe + bx], 0
    je .s
    call ffv_sbox
    call ffv_vtrim
    jmp short .s
.r:
    ret

; -----------------------------------------------------------------------------
; ffv_ahead - ROWS AHEAD (FLIPPER-SPEC 90), in the time a frame has left before
; its sync: AX = that, PIT counts. One thing a call: rows beside the view on the
; side it is going - on both, when it stands - as far as the ring has room
; beside what is shown and what is about to be; or, first, a sprite the picture
; is behind for in them; or, when there is no row to write, any such sprite. CF
; = 1: nothing done (there is nothing, or not the time); last of all the
; flippers' spans (ffv_xfill). Clobbers all but DS
; -----------------------------------------------------------------------------
ffv_ahead:
    mov [ffv_fbud], ax
    cmp word [ffv_pendn], 0
    jne .no
    mov bx, [ffv_top]           ; BX = the first row that is on the glass or
    mov si, bx                  ; will be; SI = the one past the last
    mov ax, [ffv_new]
    call .span
    mov ax, [ffv_crow]
    call .span
    add si, FV_ROWS
    mov ax, [ffv_new]
    cmp ax, [ffv_top]
    ja .down
    jb .up
    mov dx, ax                  ; it stands: the side with fewer rows first
    sub ax, [ffv_vlo]
    neg dx
    add dx, [ffv_vhi]
    sub dx, FV_ROWS
    cmp ax, dx
    ja .sd
    cmp ax, FV_AHD
    jae .spr
    call .rup
    jnc .wr
.down:
    call .rdn
    jnc .wr
    jmp short .spr
.sd:
    cmp dx, FV_AHD
    jae .spr
    call .rdn
    jnc .wr
.up:
    call .rup
    jnc .wr
.spr:                           ; no row: the picture brought up to date
    cmp byte [ffv_stale], 0
    je .span1
    xor ax, ax
    mov dx, 0FFFFh
    mov byte [ffv_fmiss], 0
    call ffv_fresh
    cmp byte [ffv_fmiss], 0
    je .yes
    jmp short .no
.span1:                         ; ...or a flipper's spans worked out
    cmp word [ffv_fbud], FV_XCOST
    jb .no
    call ffv_xfill
    jnc .yes
.no:
    mov word [ffv_fbud], 0FFFFh
    stc
    ret
.wr:                            ; AX = the first row, CX = how many there may be
    cmp cx, FV_AHN
    jbe .w0
    mov cx, FV_AHN
.w0:
    cmp byte [ffv_stale], 0
    je .w1
    mov byte [ffv_fmiss], 0
    call ffv_frows
    cmp byte [ffv_fmiss], 0
    jne .no                     ; (one of theirs has not the time)
.w1:
    mov bx, FV_ROWC
    cmp byte [ffv_lon], 0       ; (a loose thing may lie on them)
    je .w2
    add bx, FV_ROWL
.w2:
    push ax
    mov ax, [ffv_fbud]
    xor dx, dx
    div bx
    cmp cx, ax
    jbe .w3
    mov cx, ax
.w3:
    pop ax
    jcxz .no
    call ffv_wrows
.yes:
    mov word [ffv_fbud], 0FFFFh
    clc
    ret
.span:                          ; AX a row more to keep: BX, SI
    cmp ax, bx
    jae .p1
    mov bx, ax
.p1:
    cmp ax, si
    jbe .p2
    mov si, ax
.p2:
    ret
.rdn:                           ; the rows below: AX, CX. CF = 1: none
    mov ax, [ffv_vhi]
    lea cx, [bx + FV_CAP]
    cmp cx, [ffv_trw]
    jbe .d1
    mov cx, [ffv_trw]
.d1:
    sub cx, ax
    jbe .none
    mov word [ffv_step], 1
    clc
    ret
.rup:                           ; ...above
    mov ax, [ffv_vlo]
    mov cx, ax
    add cx, FV_CAP
    sub cx, si
    jbe .none
    cmp cx, ax
    jbe .p3
    mov cx, ax
.p3:
    jcxz .none
    dec ax
    mov word [ffv_step], -1
    clc
    ret
.none:
    stc
    ret

; -----------------------------------------------------------------------------
; FFV_FLIP - right after the sync's rise: the start address and R5, which
; the 6845 takes at the frame's end, so they land together; then the rows the
; slack had no room for. They go BEFORE the box - they are written from the
; picture, and the ball's lines in them would be lost the other way round -
; unless the box is at the view's top and must lead the beam (FFR_ROW0):
; then the rows are the view's bottom ones, clear of it, and follow it
; -----------------------------------------------------------------------------
ffv_v_flip:
    FF_VERB_IN
    cld
    mov ax, [ffv_new]           ; (what the ring is reckoned from, whatever
    mov [ffv_top], ax           ; this refresh shows)
    mov bx, [ffv_line]
    cmp byte [ffv_hset], 0      ; THE HALF-VIEW (FLIPPER-SPEC 67): its line
    je .whole                   ; now, FFV_ROWS's by FFV_HALF a refresh on
    mov byte [ffv_hset], 0
    mov bx, [ffv_hline]
.whole:
    call ffv_at
%if FV_KIND = FFK_CGA
    cmp byte [ffv_moodq], 0     ; (the mood, owed: one write, in the sync)
    je .nomood
    mov al, 30h                 ; bright - or, Lights Out, not
    cmp byte [ffv_moodq], 1
    je .mw
    mov al, 20h
.mw:
    mov dx, 3D9h
    out dx, al
    mov byte [ffv_moodq], 0
    cmp byte [ffv_ega], 0       ; (an EGA has no such port: its palette)
    je .nomood
    mov ah, al
    and ah, 10h
    call ffv_epal
.nomood:
    mov ax, [ffv_cset]          ; (another look: its two registers together)
    or ax, ax
    jz .nocs
    mov word [ffv_cset], 0
    mov dx, 3D8h
    out dx, ax                  ; (AL there, AH to 3D9h)
.nocs:
%endif
    cmp word [ffv_pendn], 0
    je .r
    cmp word [ffv_step], 0
    jl .now
    cmp byte [ffv_r0], 0        ; bottom rows wait only for a box at the
    jne .r                      ; view's top, which they cannot lie under
.now:
    call ffv_pend
.r:
    FF_VERB_OUT

; ffv_pend - the rows left for after the sync. Clobbers everything but DS
ffv_pend:
..@ffv_t_pend0:
    xor cx, cx
    xchg cx, [ffv_pendn]
    jcxz .x
    mov ax, [ffv_pendr]
    call ffv_wrows
.x:
..@ffv_t_pend1:
    ret

; ffv_at - the CRTC to the view from line BX: the start address, when the row
; is not the one it holds, and R5. Clobbers AX, BX, CX, DX
ffv_at:
    mov ax, bx
    mov cl, FV_LSH
    shr ax, cl
    push bx
    cmp ax, [ffv_crow]
    je .still                   ; (a still row: the CRTC holds it)
    call ffv_start
.still:
    pop bx
    jmp ffv_fine.at

; -----------------------------------------------------------------------------
; FFV_HALF - THE SCROLL IN HALF-STEPS (FLIPPER-SPEC 67). CX = 0: AX = the line
; the next FFV_FLIP shows the view from; 1: the CRTC to the whole step's, for
; the next refresh (the engine has judged that the half-view's frame has
; begun); 2: the second box to the glass, AX = the count now: not (CF = 1)
; before the beam is past its last line in the half-view, nor when it is
; about to reach its first in the next refresh - then not until it has passed
; again; 3 (after a halved image): when the rows of the view from line AX may
; be written; 4: ffv_ahead, AX = the counts there are.
; Counts are from the present's rise: the beam is on line L of the view
; (FV_B0 + L) lines after it, up to a row later with the fine scroll
; -----------------------------------------------------------------------------
ffv_v_half:
    FF_VERB_IN
    cld
    jcxz .set
    dec cx
    jnz .n1
..@ffv_t_hview:
    mov bx, [ffv_line]
    call ffv_at
    FF_VERB_OUT
.set:
    mov [ffv_hline], ax
    mov byte [ffv_hset], 1
    FF_VERB_OUT
.n1:
    dec cx
    jnz .n2
    cmp ax, [ffv_bo]
    jb .no
    cmp ax, [ffv_bc]
    jbe .now
    sub ax, FV_REFP
    jc .no
    cmp ax, [ffv_bo]
    jb .no
.now:
..@ffv_t_hbox0:
    xor cx, cx
    xchg cx, [ffv_nbox2]
    mov di, ffv_bx2
    call ffv_boxes.of
..@ffv_t_hbox1:
    clc
    FF_VERB_OUT
.no:
    stc
    FF_VERB_OUT
.n2:
    dec cx
    jz .n3
    call ffv_ahead
    FF_VERB_OUT
.n3:
    ; the rows the view gains fall in the ring FV_HSLK lines past the view
    ; it leaves, and the half-view shows as many of the far end's as its
    ; half-step was. Those the ring has already (90) are not written
    mov cl, FV_LSH
    mov si, ax
    shr si, cl                  ; SI = the row it will be told
    sub ax, [ffv_line]
    mov di, [ffv_top]           ; DI = the rows held on that side already
    jns .dn
    cmp si, [ffv_vlo]
    jae .none
    neg ax
    sub di, [ffv_vlo]
    mov cx, FV_ROWS * FV_RL     ; (up: the half-view's last lines)
    jmp short .d0
.dn:
    add si, FV_ROWS
    cmp si, [ffv_vhi]
    jbe .none
    neg di
    add di, [ffv_vhi]
    sub di, FV_ROWS
    xor cx, cx                  ; (down: its first, as many as the half-step)
.d0:
    mov dx, [ffv_line]
    sub dx, [ffv_hline]
    jns .d1
    neg dx
.d1:                            ; DX = the last half-step
    or cx, cx
    jnz .d3
    mov cx, dx
.d3:
    cmp ax, FV_SLACK * FV_RL
    jbe .d2
    mov ax, FV_SLACK * FV_RL
.d2:
    add ax, dx
    cmp ax, FV_HSLK
    jbe .none
    mov ax, FV_HSLK             ; (the rows nearest the view go first, and
    sub ax, dx                  ; those still to be written that the ring has
%rep FV_LSH
    shr ax, 1                   ; room for are not among the ones that show:
%endrep
    sub ax, di                  ; their time is the beam's too)
    jns .d4
    xor ax, ax
.d4:
    mov bx, FV_ROWMIN
    mul bx
    xchg ax, cx
    add ax, FV_RL + 1
    call ffv_beam
    sub ax, cx
    ja .r3
.none:
    xor ax, ax
.r3:
    FF_VERB_OUT

; ffv_hwin - WHEN THE SECOND BOX MAY GO DOWN: [ffv_bo], [ffv_bc]. Clobbers
; AX, BX, CX, DX
ffv_hwin:
    mov ax, [ffv_bx2 + BX_Y]    ; its lines: AX the first, CX past the last (of
    mov cx, ax                  ; two, either may be the upper: FLIPPER-SPEC
    add cx, [ffv_bx2 + BX_H]    ; 105.4)
    cmp word [ffv_nbox2], 2
    jb .o1
    mov bx, [ffv_bx2 + BX_SIZE + BX_Y]
    cmp ax, bx
    jbe .o0
    mov ax, bx
.o0:
    add bx, [ffv_bx2 + BX_SIZE + BX_H]
    cmp cx, bx
    jae .o1
    mov cx, bx
.o1:                            ; it must be started before the beam is on its
    sub ax, [ffv_line]          ; first line in the next refresh, the whole
    call ffv_beam               ; step's...
    add ax, FV_REFP - FV_HLEAD
    mov [ffv_bc], ax
    mov ax, cx                  ; ...and not before it is past the last in this
    sub ax, [ffv_hline]         ; one, the half-view
    cmp ax, FV_ROWS * FV_RL
    jle .o2
    mov ax, FV_ROWS * FV_RL
.o2:
    add ax, FV_RL + 2
    call ffv_beam
    mov [ffv_bo], ax
    ret

; ffv_beam - AX = a line of the view (from FV_B0 above it on) -> the count the
; beam is there at. Clobbers BX, DX
ffv_beam:
    add ax, FV_B0
    jns .b1
    xor ax, ax
.b1:
    mov bx, (FV_REFP * 16 + FV_SCAN / 2) / FV_SCAN
    mul bx                      ; (1/16 counts)
%rep 4
    shr dx, 1
    rcr ax, 1
%endrep
    ret

; ffv_fine - R5, the vertical total adjust: with the fine scroll the picture
; is drawn lower by the lines of this row not yet scrolled (the probe's
; f2_show). Written only when it changes. Clobbers AX, BX, CX, DX
ffv_fine:
    mov bx, [ffv_line]
.at:                            ; (BX = the line)
    mov ah, FV_R5
    test byte [ffv_set], FFS_FINE
    jz .r5
    mov cx, FV_RL - 1
    and bx, cx
    sub cx, bx
    add ah, cl
%if FV_KIND = FFK_HERC
    dec ah                      ; (the Hercules: R5 1..4 about its 2)
%endif
.r5:
    cmp ah, [ffv_r5now]
    je .r
    mov [ffv_r5now], ah
    mov dx, FV_CRTC
    mov al, 5
    out dx, ax
.r:
    ret

; ffv_start - AX = the top row: the start address, (row words x row) mod
; 4096, to R12 (high) and R13 (low). Clobbers AX, BX, CX, DX
ffv_start:
    mov [ffv_crow], ax
    mov bx, FV_RB / 2
    mul bx
    and ax, 0FFFh
    mov cx, ax
    mov dx, FV_CRTC
    mov al, 0Ch
    mov ah, ch
    out dx, ax
    mov al, 0Dh
    mov ah, cl
    out dx, ax
    ret

; FFV_PAL - no palette here (the card block says so; never called)
ffv_v_pal:
    retf

%if FV_KIND = FFK_CGA
; ffv_epal - an EGA's four colours: black, cyan, RED (its mode has magenta) and
; white, AH = 10h bright or 0. The mode set on leaving puts its own back.
; Clobbers AX, DX
ffv_epal:
    mov dx, 3DAh                ; (the next write to 3C0h is an index)
    in al, dx
    mov dx, 3C0h
%assign FV_I 1
%rep 3
    mov al, FV_I
    out dx, al
    mov al, 3 * (FV_I == 1) + 4 * (FV_I == 2) + 7 * (FV_I == 3)
    or al, ah
    out dx, al
 %assign FV_I FV_I + 1
%endrep
    mov al, 20h                 ; the picture on again
    out dx, al
    ret
%endif

; FFV_DONE - the start address and R5 home
ffv_v_done:
    FF_VERB_IN
%if FV_KIND = FFK_CGA
    cmp byte [ffv_ega], 0       ; (an EGA's next mode writes every register)
    jne .ega
    mov dx, FV_CRTC             ; (the mode's own 100 rows and its sync's row:
    mov ax, 100 * 256 + 6       ; the three CGA modes share their timings, and
    out dx, ax                  ; whoever sets the next one may not write them)
    mov ax, 112 * 256 + 7
    out dx, ax
.ega:
%endif
    xor ax, ax
    call ffv_start
    mov byte [ffv_set], 0
    call ffv_fine
    FF_VERB_OUT

; -----------------------------------------------------------------------------
; ffv_src - AX = a card line of the table. -> ES = the claim that holds it,
; SI = its offset there (80 bytes a line), DX = the lines from it to that
; claim's end. Clobbers AX
; -----------------------------------------------------------------------------
ffv_src:
    mov es, [ffv_img0]
    mov dx, [ffv_split]
    cmp ax, dx
    jb .lo
    sub ax, dx                  ; (the second claim: the Hercules's lower half)
    mov es, [ffv_img1]
    mov dx, [ffv_tln]
    sub dx, [ffv_split]
.lo:
    sub dx, ax
    mov si, ax                  ; x 80, by shifts
    shl ax, 1
    shl ax, 1
    add si, ax
%rep 4
    shl si, 1
%endrep
%if FV_IMGB != 80
 %error "ffv_src: a line of the picture is 80 bytes"
%endif
    ret

; -----------------------------------------------------------------------------
; ffv_wrows - CX world rows (at least 1) from row AX, [ffv_step]'s way, into the
; ring: each row's FV_RL lines to the banks at (row bytes x row) mod 8192, from
; the picture (a row never straddles the two claims). A row that crosses the
; ring's end is two runs a line. The rows held (FLIPPER-SPEC 90) are moved. ->
; AX = the next row that way. Clobbers everything but DS
; THE SIDES OF A HERCULES ROW ARE BLANK ALREADY but for a word a side: what lies
; where row R goes is row R - 91 or R + 91, two bytes along (91 rows are 8,190
; bytes), so its blanks cover all but the two bytes next to the picture on one
; side or the other. FFV_SHOW makes that so (ffv_sides)
; -----------------------------------------------------------------------------
ffv_wrows:
    mov [ffv_wr], ax
    mov [ffv_wn], cx
    push ax
    push cx
.seg:
%if FV_KIND = FFK_HERC
    mov dx, [ffv_split]         ; the rows of this claim, that way
%rep FV_LSH
    shr dx, 1
%endrep
    cmp word [ffv_step], 0
    jl .su
    sub dx, ax
    jbe .sn                     ; (past the split: the rest)
    jmp short .sm
.su:
    neg dx
    add dx, ax
    js .sn                      ; (before it: the rest)
    inc dx
.sm:
    cmp cx, dx
    jbe .sn
    mov cx, dx
.sn:
%endif
    sub [ffv_wn], cx
    mov bp, cx                  ; BP = rows of this run
    push cx
    push ax
    mov cl, FV_LSH
    shl ax, cl
    call ffv_src                ; ES:SI = the first line, in its claim
    pop ax
    mov bx, FV_RB
    mul bx                      ; (row bytes x row, mod 64K: the ring divides it)
    and ax, FV_RING - 1
    mov bx, ax                  ; BX = the row's place in a bank
    mov dx, FV_RB               ; DX = from a row's place to the next's
    cmp word [ffv_step], 0
    jg .d
    neg dx
.d:
    push ds
    push es
    mov es, [ffv_vseg]
    pop ds                      ; DS = the picture from here
    xor ax, ax
.row:
    cmp bx, FV_RING - FV_RB
    ja .wrap
    mov di, bx
%assign fv_i FV_RL
%rep FV_RL
 %if FV_LEFT
  %if fv_i = FV_RL
    add di, FV_LEFT - 2
  %endif
    stosw
 %endif
    mov cx, FV_IMGB / 2
    rep movsw
 %if FV_LEFT
    stosw
 %endif
 %assign fv_i fv_i - 1
 %if fv_i
  %if FV_LEFT
    add di, FV_RING - FV_IMGB - 4
  %else
    add di, FV_RING - FV_IMGB
  %endif
 %endif
%endrep
.next:
    add bx, dx
    and bx, FV_RING - 1
    or dx, dx
    jns .n1
    sub si, 2 * FV_RL * FV_IMGB
.n1:
    dec bp
    jnz .row
    pop ds
    pop cx                      ; the rows of the run
    mov ax, [ffv_wr]
    cmp word [ffv_step], 0
    jg .a
    neg cx
.a:
    add ax, cx
    mov [ffv_wr], ax
    mov cx, [ffv_wn]
    jcxz .held
    jmp .seg
.held:
    pop cx                      ; what the ring holds now: those, and what they
    pop bx                      ; did not go over
    cmp word [ffv_step], 0
    jl .hu
    add [ffv_vhi], cx
    mov dx, [ffv_vhi]
    sub dx, FV_CAP
    jle .h1
    cmp [ffv_vlo], dx
    jae .h1
    mov [ffv_vlo], dx
    jmp short .h1
.hu:
    sub [ffv_vlo], cx
    mov dx, [ffv_vlo]
    add dx, FV_CAP
    cmp [ffv_vhi], dx
    jbe .h1
    mov [ffv_vhi], dx
.h1:
    cmp byte [ffv_lon], 0       ; (a loose thing is not in the picture)
    je .r
    xchg ax, bx
.lo:
    call ffv_lrow
    add ax, [ffv_step]
    loop .lo
.r:
    ret
.wrap:                          ; it crosses the ring's end: each of its
    push bp                     ; pieces is split there (BP = the bank)
    push dx
    xor bp, bp
.wl:
    mov dx, bx                  ; DX = where in the ring the next piece goes
%if FV_LEFT
    mov cx, FV_LEFT
    call ffv_zrun
%endif
    mov cx, FV_IMGB
    call ffv_wrun
%if FV_LEFT
    mov cx, FV_RB - FV_IMGB - FV_LEFT
    call ffv_zrun
%endif
    add bp, FV_RING
    cmp bp, FV_RL * FV_RING
    jb .wl
    pop dx
    pop bp
    xor ax, ax
    jmp .next

%if FV_LEFT
; ffv_sides - the blank bytes either side of every row the ring has room for,
; from [ffv_top]'s on: a row's last and the next one's first are one run.
; Clobbers everything but DS
ffv_sides:
    mov es, [ffv_vseg]
    mov ax, [ffv_top]
    mov bx, FV_RB
    mul bx
    mov dx, ax
    sub dx, FV_RB - FV_IMGB - FV_LEFT
    mov bx, FV_CAP + 1
.s:
    xor bp, bp
.b:
    push dx
    mov cx, FV_RB - FV_IMGB
    call ffv_zrun
    pop dx
    add bp, FV_RING
    cmp bp, FV_RL * FV_RING
    jb .b
    add dx, FV_RB
    dec bx
    jnz .s
    ret
%endif

; ffv_wrun - CX bytes (at least 1) from DS:SI to the ring's bank BP (ES) at
; offset DX, split where they cross its end (bz_wseg). Advances SI and DX
; (mod the ring). Clobbers AX, CX, DI
ffv_wrun:
    and dx, FV_RING - 1
    mov di, dx
    add di, bp
    mov ax, FV_RING
    sub ax, dx                  ; the bytes before the ring's end
    add dx, cx                  ; (where the piece after this one goes)
    cmp ax, cx
    jae .tail
    sub cx, ax
    xchg ax, cx                 ; CX = before the end, AX = after it
    rep movsb
    mov cx, ax
    mov di, bp                  ; ...and on from the bank's start
.tail:
    shr cx, 1
    rep movsw
    jnc .e
    movsb
.e:
    ret

%if FV_LEFT
; ffv_zrun - CX blank bytes to the ring, as ffv_wrun. Clobbers AX, CX, DI
ffv_zrun:
    and dx, FV_RING - 1
    mov di, dx
    add di, bp
    mov ax, FV_RING
    sub ax, dx
    add dx, cx
    cmp ax, cx
    jae .tail
    sub cx, ax
    xchg ax, cx
    push ax
    xor al, al
    rep stosb
    pop cx
    mov di, bp
.tail:
    xor al, al
    rep stosb
    ret
%endif

; =============================================================================
; THE FLIPPERS (FLIPPER-SPEC 13). A pose is the plate with the flipper in it,
; over the flipper's box; the poses are in the picture's last claim, after the
; picture. A change of pose goes INTO THE PICTURE at once - what the view
; gains and what the ball's box is refilled from is the picture, so both show
; the flipper as it is - and is OWED to the glass, where FFV_BALLW pays it
; after the sync, before the ball's boxes. Only the lines either pose's
; flipper is on are moved: the rest of the box is plate in both.
; =============================================================================
FV_MAXPOSE  equ 8
FV_FJSZ     equ FFJ_BYTES

; FFV_POSE - AX = a flipper, DX = its pose
; A sprite has THREE poses here: the one ASKED for ([ffv_poset]), the one the
; GLASS shows ([ffv_gp]) and the one the PICTURE holds ([ffv_pose]). A change
; goes to the glass straight from the store - after the sync (FFV_POSE: owed,
; ffv_posew) or now (FFV_COMMIT: the wheel's) - and THE PICTURE IS LEFT
; BEHIND ([ffv_stale]) until something reads those lines of it: the ball's
; box (FFV_BALLC) or rows the view gains (FFV_ROWS), which call ffv_fresh
; first. A sprite that flaps with the ball elsewhere and the view still costs
; one copy a change, not two (E3: 8.2k of 17k on the CGA, 12.9k of 26k on the
; Hercules, were the picture's).
ffv_v_peek:                     ; (the picture is in RAM: nothing to watch)
    FF_VERB_IN
    FF_VERB_OUT

ffv_v_pose:
    FF_VERB_IN
    or ah, ah
    jnz .loose
    mov bx, ax
    cmp dl, [ffv_poset + bx]
    je .out
    mov [ffv_poset + bx], dl
%if FV_KIND = FFK_CGA
    ; THE MOOD (FLIPPER-SPEC 32) is the one sprite that is no box (FFJF_W =
    ; 0): on this card the colour select's intensity bit, written at the next
    ; sync (FFV_FLIP) so the glass changes whole
    push dx
    mov ax, FFJF_SIZE
    mul bl
    mov si, ax
    pop dx
    cmp word [ffv_fj + FFJ_FLIP + si + FFJF_W], 0
    jne .box
    inc dl
    mov [ffv_moodq], dl
    jmp short .out
.box:
%endif
    call ffv_gowes              ; owed to the glass: FFV_BALLW, after the sync
    call ffv_stales             ; ...and the picture is behind
    cmp byte [ffv_lon], 0       ; (a loose thing may stand on it)
    je .out
    cld
    call ffv_lmeets
.out:
    FF_VERB_OUT
.loose:
    cld
    cmp ah, FFV_CSET
    je .cset
    call ffv_loose              ; (FFV_LOOSE: ffloose.inc)
    FF_VERB_OUT
.cset:                          ; THE LOOK'S TWO REGISTERS (FLIPPER-SPEC 82), at
%if FV_KIND = FFK_CGA           ; the next sync (FFV_FLIP)
    mov [ffv_look], al
    call ffv_setof
    mov [ffv_cset], ax
%endif
    FF_VERB_OUT

; ffv_gowes - sprite BX is owed to the glass; ffv_stales - the picture is
; behind for it. THE OWED AND THE STALE ARE LISTS ([ffv_gl], [ffv_sl]): with
; sixty sprites, most of them lamps out of the view, a walk of them all in
; every FFV_ROWS, FFV_BALLC and FFV_BALLW was 6k clocks an image. Preserve
; everything but SI
; THE OWED ARE IN THE BEAM'S ORDER, by their boxes' first lines, among those not
; yet paid (FLIPPER-SPEC 90.6): a prop at the view's top behind two flippers was
; written after the beam, its old pose a refresh more. Loose things ([ffv_sy0]
; 0FFFFh: ffv_tabs) are last and as they were told: a thing's old place is put
; back before its new one is written, and both go over a prop that changed
ffv_gowes:
    mov byte [ffv_nowed], 1
    push ax                     ; (rows of it that are held beside the view are
    push dx                     ; not what they should be any more)
    call ffv_sbox
    call ffv_vtrim
    pop dx
    pop ax
    cmp byte [ffv_gowe + bx], 0
    jne .r
    mov byte [ffv_gowe + bx], 1
    cmp byte [ffv_gin + bx], 0
    jne .r
    mov byte [ffv_gin + bx], 1
    push ax
    push cx
    push di
    mov di, bx
    shl di, 1
    mov ax, [di + ffv_sy0]
    mov si, [ffv_gln]
.i:
    cmp si, [ffv_fi]
    jbe .put
    mov cl, [ffv_gl + si - 1]
    xor ch, ch
    mov di, cx
    shl di, 1
    cmp [di + ffv_sy0], ax
    jbe .put
    mov [ffv_gl + si], cl
    dec si
    jmp short .i
.put:
    mov [ffv_gl + si], bl
    inc word [ffv_gln]
    pop di
    pop cx
    pop ax
.r:
    ret
ffv_stales:
    mov byte [ffv_stale], 1
    cmp byte [ffv_sin + bx], 0
    jne .r
    mov byte [ffv_sin + bx], 1
    mov si, [ffv_sle]
    mov [si], bl
    inc word [ffv_sle]
.r:
    ret

; FFV_COMMIT - AX = a sprite, DX = its pose: on the glass NOW (the wheel's
; commit: the engine has judged the beam and the deadline). The lines the
; ring holds are the view shown and the one the next image shows
ffv_v_commit:
    FF_VERB_IN
    cld
..@ffv_t_commit0:
    mov bx, ax
    mov [ffv_poset + bx], dl
    mov byte [ffv_gowe + bx], 0
    call ffv_stales
    mov ax, [ffv_new]           ; the ring holds the view about to be shown
    mov cl, FV_LSH
    shl ax, cl
    mov dx, ax
    add dx, FV_ROWS * FV_RL
    mov [ffv_wlo], ax
    mov [ffv_whi], dx
    call ffv_glass
    call ffv_sbox               ; (its lines beside the view: not held)
    call ffv_vtrim
    mov cx, [ffv_pendn]         ; rows of it are still to be written from the
    jcxz .np                    ; picture, after the sync: the picture too, now
    mov ax, [ffv_pendr]
    call ffv_frows
.np:
..@ffv_t_commit1:
    FF_VERB_OUT

; FFV_WCAL - AX = a card line (in the view shown), CX = lines, BX = a byte,
; DX = bytes: that rectangle of the picture onto the ring, where it already
; is - the commit's own loop (ffv_wlines), for the engine's calibration to time
ffv_v_wcal:
    FF_VERB_IN
    cld
    mov word [ffv_rx], 0
    mov [ffv_rw], dx
    push ax                     ; what a commit does before and after its lines
    push cx                     ; (FLIPPER-SPEC 90.6), for a prop and to no end
    mov dx, ax
    add dx, cx
    call ffv_vtrim
    mov bx, [ffv_nfl]
    call ffv_sbox
    mov byte [ffv_stale], 1
    call ffv_recsi
    mov cx, 0100h
    call ffv_rowsu
    mov ax, 1
    mov dx, ax
    call ffv_storep
    pop cx
    pop ax
    push ax
    push cx
    call ffv_src                ; ES:SI = the line, in its claim
    add si, [ffv_rx]
    pop cx
    pop ax
    mov dx, FV_IMGB             ; (the picture's lines are 80 apart)
    sub dx, [ffv_rw]
    mov bx, es
    call ffv_wlines
    FF_VERB_OUT

; -----------------------------------------------------------------------------
; ffv_rowsu - sprite BX, record SI: the lines of its box to move for a change
; from pose CL (0FFh: unknown, the whole box) to pose CH. -> AL = the first,
; AH = the one past the last. Clobbers CX, DI
; -----------------------------------------------------------------------------
ffv_rowsu:
    xor ax, ax
    mov ah, [si + FFJF_H]
    cmp cl, 0FFh
    je .r
    push bx
    mov bx, [si + FFJF_ROWS]
    add bx, ffv_fj
    mov al, ch
    xor ch, ch
    shl cx, 1
    mov di, cx
    mov cx, [bx + di]           ; the old pose's own
    xor ah, ah
    shl ax, 1
    mov di, ax
    mov ax, [bx + di]           ; the new one's
    pop bx
    cmp cl, al
    jae .r1
    mov al, cl
.r1:
    cmp ch, ah
    jbe .r
    mov ah, ch
.r:
    ret

; ffv_recsi - SI = sprite BX's record. Clobbers nothing else
ffv_recsi:
    mov si, bx
    shl si, 1
    mov si, [si + ffv_srec]
    ret

; ffv_tabs - a sprite's record, its box's first line and the one past its last,
; and whether its box meets another's, by its number (a multiply and three
; reads each time they were asked for); no spans yet (ffv_xfill). CX = the
; sprites. Clobbers AX, BX, CX, DX, SI, DI, ES
ffv_tabs:
    mov si, ffv_fj + FFJ_FLIP
    mov di, [ffv_fj + FFJ_DRV]
    add di, ffv_fj
    xor bx, bx
.s:
    mov [bx + ffv_srec], si
    mov ax, [si + FFJF_Y]
    mov [bx + ffv_sy0], ax
    add ax, [si + FFJF_H]
    mov [bx + ffv_sy1], ax
    shr bx, 1
    mov al, [di + FFJD_MEETS]
    mov [bx + ffv_smt], al
    inc bx
    shl bx, 1
    add si, FFJF_SIZE
    add di, FFJD_SIZE
    loop .s
    push ds
    pop es
    mov di, [ffv_lfst]          ; (the loose things': last of the owed)
    cmp di, 0FFFFh
    je .nl
    shl di, 1
    add di, ffv_sy0
    mov cx, 2 * FFLO_MAX
    mov ax, 0FFFFh
    rep stosw
.nl:
    mov di, ffv_xt
    mov cx, FV_XPOOL / 2
    mov ax, 0FFFFh
    rep stosw
    inc ax
    mov di, ffv_xb              ; the flippers' spans shared out
    mov cx, FFJ_MAXFL
    rep stosw
    mov [ffv_xf], al
    mov [ffv_xk], al
    mov word [ffv_xp], 0100h    ; (the pair 0, 1)
    xor bx, bx
    mov dx, ffv_xt
.x:
    cmp bx, [ffv_nfl]
    jae .xd
    call ffv_recsi
    mov ax, [si + FFJF_H]
    add ax, FV_XBAND - 1
    mov cl, 3
    shr ax, cl
%if FV_XBAND != 8
 %error "ffv_tabs: a band's lines are a shift by 3"
%endif
    mov [bx + ffv_xn], al
    mov ah, [ffv_fj + FFJ_NPOSE] ; its pairs, n (n - 1) / 2, of so many bands
    mov cl, ah
    dec cl
    push ax
    mov al, ah
    mul cl
    mov cx, ax                  ; (two bytes a band)
    pop ax
    xor ah, ah
    push dx
    mul cx
    pop dx
    add ax, dx
    cmp ax, ffv_xt + FV_XPOOL   ; (no room: its lines, whole)
    ja .xd
    mov si, bx
    shl si, 1
    mov [si + ffv_xb], dx
    mov dx, ax
    inc bx
    jmp short .x
.xd:
    ret

; ffv_storep - record SI, pose AL, box line DL: AX = that line of the pose in
; the store (STORE + AT + (pose x H + line) x W), [ffv_sseg] = its segment.
; Clobbers DX
ffv_storep:
    push dx
    mov dx, [ffv_pseg]
    cmp si, [ffv_flend]
    jae .s
    mov dx, [ffv_fseg]
.s:
    mov [ffv_sseg], dx
    pop dx
    mul byte [si + FFJF_H]
    xor dh, dh
    add ax, dx
    mul word [si + FFJF_W]
    add ax, [si + FFJF_AT]
    add ax, [ffv_fj + FFJ_STORE]
    ret

; -----------------------------------------------------------------------------
; ffv_glass - sprite BX: the pose asked for onto the GLASS, straight from the
; store: the lines either pose's prop is on, where the ring holds them
; ([ffv_wlo], [ffv_whi]). [ffv_gp] = it. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffv_glass:
    mov cl, [ffv_gp + bx]
    mov ch, [ffv_poset + bx]
    cmp cl, ch
    jne .go
    ret
.go:
    mov [ffv_gp + bx], ch
    mov [ffv_gi], bx
    call ffv_recsi
    mov ax, [si + FFJF_Y]       ; NONE OF IT IN THE RING'S LINES: out, before its
    cmp ax, [ffv_whi]           ; bands are gone through one by one - two flippers
    jae .r                      ; out of the view held the ball's box, or a sprite
    add ax, [si + FFJF_H]       ; at the view's top, back until the beam was past
    cmp ax, [ffv_wlo]
    jbe .r
    cmp bx, [ffv_nfl]
    jae .whole
    mov byte [ffv_bdst], 0
    call ffv_bands
    jnc .r
.whole:
    push cx
    call ffv_rowsu              ; AL, AH = the box's lines to move
    pop cx
    xor bx, bx
    mov bl, al
    mov dx, [si + FFJF_Y]
    add bx, dx                  ; BX = the first line...
    mov al, ah
    xor ah, ah
    add dx, ax                  ; ...DX = the one past the last: held to what
    cmp bx, [ffv_wlo]           ; the ring has
    jae .c1
    mov bx, [ffv_wlo]
.c1:
    cmp dx, [ffv_whi]
    jbe .c2
    mov dx, [ffv_whi]
.c2:
    sub dx, bx
    jbe .r
    mov ax, [si + FFJF_X]
    mov [ffv_rx], ax
    mov ax, [si + FFJF_W]
    mov [ffv_rw], ax
    push dx                     ; (lines)
    push bx                     ; (first line)
    mov al, ch                  ; the pose's line in the store
    mov dx, bx
    sub dx, [si + FFJF_Y]
    call ffv_storep
    mov si, ax
    pop ax
    pop cx
    xor dx, dx                  ; (the store's lines are W apart)
    mov bx, [ffv_sseg]
    call ffv_wlines
.r:
    mov bx, [ffv_gi]
    cmp byte [ffv_smt + bx], 0  ; (its box meets no other's)
    jne .meets
    ret
.meets:
    xor al, al
    ; (falls into ffv_remark)

; -----------------------------------------------------------------------------
; ffv_remark - sprite BX has been written (AL = 0: to the glass; 1: into the
; picture): THE SPRITES WHOSE BOXES MEET ITS OWN (FFJ_PAIR) may have lost
; pixels to it. One that is not in pose 0 is owed again when it comes AFTER
; this one (the higher sprite is on top: a lit lamp over a flipper), or when
; this one is in pose 0 - the plate, which is under everything. A sprite
; before this one is owed again too, on the end of the caller's list. No
; chain of these comes round: one runs up the sprites' numbers.
; Clobbers AX, CX, DX, SI, DI
; -----------------------------------------------------------------------------
ffv_remark:
    mov dl, al
    mov si, [ffv_fj + FFJ_PAIR]
    add si, ffv_fj
    lodsb
    mov cl, al
    xor ch, ch
    jcxz .r
.p:
    lodsw
    cmp al, bl
    je .o
    xchg al, ah
    cmp al, bl
    jne .n
.o:
    mov al, ah
    xor ah, ah
    mov di, ax                  ; DI = the other
    cmp byte [ffv_poset + di], 0
    je .n
    cmp di, bx
    ja .mark
    cmp byte [ffv_poset + bx], 0
    jne .n
.mark:
    push si
    xchg bx, di
    or dl, dl
    jnz .pic
    mov byte [ffv_gp + bx], 0FFh
    call ffv_gowes
    jmp short .m1
.pic:
    mov byte [ffv_pose + bx], 0FFh
    call ffv_stales
.m1:
    xchg bx, di
    pop si
.n:
    loop .p
.r:
    ret

; -----------------------------------------------------------------------------
; ffv_wlines - THE COMMIT'S LOOP: CX lines from card line AX, [ffv_rw] bytes
; at byte [ffv_rx], from BX:SI (DX more bytes from a line's end to the next's
; start) into the ring: a line's bank is its line in the row, its place the
; row's. A line that crosses the ring's end goes by ffv_wrun.
; Ancestor: bzwheel.inc bz_wprect (a pose's rectangle column-major into
; Bonanza's ring, 8.9k clocks a 3 x 3 rotor on the CGA) and this file's own
; ffv_wrow. CHANGED: line-major - the source is a pose sheet's lines or the
; picture's, not block numbers, and a pose's lines need not be whole rows.
; Measured: FLIPPER-SPEC 19, 90: a whole row's lines are straight code, a copy
; for an even width and one for an odd. Clobbers everything but DS
; -----------------------------------------------------------------------------
%macro FV_WROWS 1               ; %1 = 1: a byte over the words
%%row:
    cmp al, FV_RL
    jb %%tail
    cmp di, bp
    ja %%cross
 %rep FV_RL
    mov cx, dx
    rep movsw
  %if %1
    movsb
  %endif
    add si, bx
    add di, bp
 %endrep
    add di, (FV_RB - FV_RL * FV_RING) & 0FFFFh ; the next row, bank 0
%%next:
    and di, FV_RING - 1
    sub al, FV_RL
    jnz %%row
    jmp ffv_wlines.done
%%cross:                        ; (a row whose bytes cross the ring's end)
    xor ah, ah
    mov cx, FV_RL
    call ffv_wpart
    add di, FV_RB
    jmp short %%next
%%tail:
    or al, al
    jz %%x
    xor ah, ah
    mov cl, al
    xor ch, ch
    call ffv_wpart
%%x:
 %if %1 = 0
    jmp ffv_wlines.done
 %endif
%endmacro
ffv_wlines:
    push ds
    mov di, ax                  ; DI = the line in its row
    and di, FV_RL - 1
%rep FV_LSH
    shr ax, 1
%endrep
    push dx
    mov dx, FV_RB
    mul dx                      ; (row bytes x row, mod 64K: the ring divides it)
    pop dx
    add ax, [ffv_rx]
    add ax, FV_LEFT
    and ax, FV_RING - 1         ; AX = the row's place in a bank
    mov bp, [ffv_rw]
    mov es, [ffv_vseg]
    mov ds, bx                  ; DS = the source from here
    mov bx, dx                  ; BX = from a line's end to the next's start
    mov dx, bp
    neg bp
    add bp, FV_RING             ; BP = from a line's end to the next bank's, and
    or di, di                   ; the last place a whole line starts at
    jz .r0
    xchg ax, di                 ; the lines before the first whole row
    mov ah, al
    mov al, cl
    mov cx, FV_RL
    sub cl, ah
    cmp cl, al
    jbe .h1
    mov cl, al
.h1:
    sub al, cl
    call ffv_wpart
    add di, FV_RB
    and di, FV_RING - 1
    jmp short .r1
.r0:
    mov di, ax
    mov al, cl
.r1:                            ; AL = lines left
    shr dx, 1                   ; DX = words a line
    jc .odd
    FV_WROWS 0
.odd:
    FV_WROWS 1
.done:
    pop ds
    ret

; ffv_wpart - CX lines from line AH of the row at place DI, from DS:SI: straight,
; or by ffv_wrun where the row crosses the ring's end. BX and BP are ffv_wlines'. Moves
; SI; clobbers AH, CX
ffv_wpart:
    push ax
    push dx
    push bp
    push di
    cmp di, bp
    ja .cross
    xor al, al
%rep 5
    shl ah, 1
%endrep
    add di, ax                  ; (its line's bank)
    mov ax, FV_RING             ; AX = words a line, CF = 1: a byte more
    sub ax, bp
    mov dx, cx
    shr ax, 1
    jc .o
.e:
    mov cx, ax
    rep movsw
    add si, bx
    add di, bp
    dec dx
    jnz .e
    jmp short .x
.o:
    mov cx, ax
    rep movsw
    movsb
    add si, bx
    add di, bp
    dec dx
    jnz .o
    jmp short .x
.cross:
    mov dx, di
    mov di, FV_RING
    sub di, bp                  ; DI = bytes a line
    xor al, al
%rep 5
    shl ah, 1
%endrep
    mov bp, ax                  ; BP = the line's bank
    mov ax, di
.l:
    push cx
    push ax
    push dx
    mov cx, ax
    call ffv_wrun
    pop dx
    pop ax
    pop cx
    add si, bx
    add bp, FV_RING
    loop .l
.x:
    pop di
    pop bp
    pop dx
    pop ax
    ret

; =============================================================================
; A FLIPPER'S CHANGE OF POSE BY SPANS (FLIPPER-SPEC 90). A lower flipper is a
; slanted bar in a box twice its size: of the lines either pose is on, half the
; bytes are the same in both. For each pair of its poses and each FV_XBAND lines
; of its box, the first byte that differs and the one past the last - worked out
; here, from the poses, in the time frames have over (ffv_xfill): a second or
; two of play, and until a pair is there its lines go whole
; =============================================================================
; ffv_xent - flipper BX, poses CL and CH: DI = its pair's bands, DL = how many.
; CF = 1: it has none. Clobbers AX, DH
ffv_xent:
    mov di, bx
    shl di, 1
    mov di, [di + ffv_xb]
    or di, di
    jz .no
    mov ax, cx
    cmp ah, al
    ja .o
    xchg ah, al
.o:                             ; (AL the lesser: b (b - 1) / 2 + a)
    mov dl, al
    mov al, ah
    dec al
    mul ah
    shr ax, 1
    add al, dl
    mov dl, [bx + ffv_xn]
    mul dl
    shl ax, 1
    add di, ax
    clc
    ret
.no:
    stc
    ret

; ffv_bands - flipper BX, record SI, from pose CL to pose CH: the bytes that
; differ, to the ring's lines ([ffv_wlo], [ffv_whi]), or with [ffv_bdst] into the
; picture. CF = 1: nothing done (no spans for that pair, or pose CL is not known);
; BX, CX and SI kept then
ffv_bands:
    cmp cl, 0FFh
    je .no
    call ffv_xent
    jc .no
    push bx
    mov bl, dl
    xor bh, bh
    shl bx, 1
    cmp byte [di + bx - 2], 0FFh ; (the last band is worked out last)
    pop bx
    jne .go
.no:
    stc
    ret
.go:
    push di
    push cx
    call ffv_rowsu              ; AL, AH = the box's lines either pose is on
    pop cx
    mov dx, [si + FFJF_Y]
    mov [ffv_by], dx
    mov di, ax
    mov al, ah
    xor ah, ah
    add ax, dx
    xchg ax, di                 ; DI = the line past them, AX = the first
    xor ah, ah
    add ax, dx
    cmp byte [ffv_bdst], 0
    jne .lim
    cmp ax, [ffv_wlo]           ; ...that the ring holds
    jae .l1
    mov ax, [ffv_wlo]
.l1:
    cmp di, [ffv_whi]
    jbe .lim
    mov di, [ffv_whi]
.lim:
    mov [ffv_bl], ax
    mov [ffv_bz], di
    cmp ax, di
    jb .some
    pop di
    clc
    ret
.some:
    sub ax, dx
    and ax, ~(FV_XBAND - 1)     ; from the first band that has one of them
    mov dx, ax
    push ax
    mov al, ch
    call ffv_storep             ; (AX = that band's first line in the store)
    pop dx
    pop di
    push ax
    mov ax, [si + FFJF_X]
    mov [ffv_bx], ax
    mov ax, [si + FFJF_W]
    mov [ffv_bw], ax
%rep 3
    shl ax, 1
%endrep
    mov [ffv_bw8], ax
    mov ax, dx                  ; (two bytes a band)
    shr ax, 1
    shr ax, 1
    add di, ax
    mov ax, [ffv_by]
    add ax, dx
    cmp byte [ffv_bdst], 0
    je .b0
    push ax
    mov ax, [ffv_by]
    call ffv_src                ; (a box lies in one claim)
    pop ax
    add si, [ffv_bx]
    mov [ffv_bp], si
    mov [ffv_bps], es
.b0:
    pop si                      ; SI = the band's first line in the store, AX =
                                ; on the table; DI = its span
.b:
    mov bx, [di]                ; BL = the first byte, BH = the one past the last
    inc di
    inc di
    or bh, bh
    jz .skip
    push di
    push si
    push ax
    mov dx, ax                  ; the band's lines: AX, DX
    add dx, FV_XBAND
    cmp dx, [ffv_bz]
    jbe .z
    mov dx, [ffv_bz]
.z:
    mov cl, bh
    sub cl, bl
    xor ch, ch
    xor bh, bh
    add si, bx
    mov [ffv_rw], cx
    mov cx, [ffv_bl]            ; (the first band's lines above them)
    sub cx, ax
    jbe .c2
    add ax, cx
    push ax
    push dx
    mov ax, [ffv_bw]
    mul cx
    add si, ax
    pop dx
    pop ax
.c2:
    sub dx, ax                  ; DX = lines
    cmp byte [ffv_bdst], 0
    jne .pic
    add bx, [ffv_bx]
    mov [ffv_rx], bx
    mov cx, dx
    mov dx, [ffv_bw]
    sub dx, [ffv_rw]
    mov bx, [ffv_sseg]
    call ffv_wlines
.n:
    pop ax
    pop si
    pop di
.skip:
    add si, [ffv_bw8]
    add ax, FV_XBAND
    cmp ax, [ffv_bz]
    jb .b
    clc
    ret
.pic:
    mov cx, [ffv_rw]            ; CX = bytes
    sub ax, [ffv_by]            ; ...from the box's first line, x 80
    mov di, ax
    shl ax, 1
    shl ax, 1
    add di, ax
%rep 4
    shl di, 1
%endrep
    add di, [ffv_bp]
    add di, bx
    mov bx, [ffv_bw]
    sub bx, cx
    mov bp, FV_IMGB
    sub bp, cx
    mov ax, cx
    mov es, [ffv_bps]
    push ds
    mov ds, [ffv_sseg]
    shr ax, 1
    jc .po
.pe:
    mov cx, ax
    rep movsw
    add si, bx
    add di, bp
    dec dx
    jnz .pe
    pop ds
    jmp short .n
.po:
    mov cx, ax
    rep movsw
    movsb
    add si, bx
    add di, bp
    dec dx
    jnz .po
    pop ds
    jmp short .n

; ffv_xfill - one band more of the spans; when they are all there, one more of
; the blur frames' outlines (ffv_blit). CF = 1: all is there. Clobbers everything
; but DS
ffv_xfill:
    mov bl, [ffv_xf]
    xor bh, bh
    cmp bx, [ffv_nfl]
    jae .out
    mov cx, [ffv_xp]
    call ffv_xent
    jnc .in
    mov byte [ffv_xf], FFJ_MAXFL ; (the pool ended: so do the rest)
.out:
    mov al, [ffv_xm]
    cmp al, FV_OLN
    jae .no
    inc byte [ffv_xm]
    call ffv_olmake
    clc
    ret
.in:
    call ffv_recsi
    mov al, [ffv_xk]
    xor ah, ah
    shl ax, 1
    add di, ax
    push di                     ; where it goes
    shl ax, 1
    shl ax, 1
    mov dl, al                  ; DL = the band's first line
    mov bp, [si + FFJF_H]
    sub bp, ax
    cmp bp, FV_XBAND
    jbe .l
    mov bp, FV_XBAND
.l:                             ; BP = its lines
    mov al, cl
    push dx
    call ffv_storep
    pop dx
    push ax
    mov al, ch
    call ffv_storep
    pop di
    mov bx, [si + FFJF_W]
    mov si, ax
    push ds
    mov ax, [ffv_sseg]
    mov ds, ax
    mov es, ax
    mov dx, 00FFh               ; DL = the least first byte, DH = the greatest last
.f:
    mov cx, bx
    repe cmpsb
    je .n
    mov al, bl
    sub al, cl
    dec al
    cmp al, dl
    jae .f1
    mov dl, al
.f1:
    add si, cx                  ; the line's end, and back from it
    add di, cx
    push si
    push di
    dec si
    dec di
    mov cx, bx
    std
    repe cmpsb
    cld
    inc cx
    cmp cl, dh
    jbe .f2
    mov dh, cl
.f2:
    pop di
    pop si
.n:
    dec bp
    jnz .f
    pop ds
    pop di
    or dh, dh                   ; (nothing differs: 0, 0)
    jnz .s
    xor dl, dl
.s:
    mov [di], dx
    mov bl, [ffv_xf]            ; the next band, pair, flipper
    xor bh, bh
    inc byte [ffv_xk]
    mov al, [ffv_xk]
    cmp al, [bx + ffv_xn]
    jb .ok
    mov byte [ffv_xk], 0
    mov ax, [ffv_xp]
    inc al
    cmp al, ah
    jb .p
    xor al, al
    inc ah
    cmp ah, [ffv_fj + FFJ_NPOSE]
    jb .p
    mov ah, 1
    inc byte [ffv_xf]
.p:
    mov [ffv_xp], ax
.ok:
    clc
    ret
.no:
    stc
    ret

%include "ffloose.inc"

; -----------------------------------------------------------------------------
; ffv_fresh - THE PICTURE BROUGHT UP TO DATE: every sprite whose pose in the
; picture is not the one asked for and whose box has lines in [AX, DX): its
; lines, store to picture. [ffv_stale] is what is left. Clobbers everything
; but DS
; -----------------------------------------------------------------------------
ffv_fresh:
    mov si, ffv_sl              ; SI = the entry read, DI = the one written
    mov di, si                  ; (those kept)
    mov [ffv_fa], ax
    mov [ffv_fb], dx
    cmp word [ffv_fbud], 0FFFFh ; (ffv_ahead: the walk is its time too)
    je .w
    mov cx, [ffv_sle]
    sub cx, si
    mov ax, FV_FWALK
    push dx
    mul cx
    pop dx
    sub [ffv_fbud], ax
    ja .w
    mov word [ffv_fbud], 0
    mov byte [ffv_fmiss], 1
    ret
.w:
    mov bp, [ffv_fa]
.f:
    cmp si, [ffv_sle]
    jae .end
    lodsb
    xor ah, ah
    mov bx, ax
    shl bx, 1
    cmp [bx + ffv_sy0], dx
    jae .keep
    cmp [bx + ffv_sy1], bp
    ja .in
.keep:                          ; (still behind: its lines were not asked for)
    mov [di], al
    inc di
    jmp short .f
.end:
    mov [ffv_sle], di
    cmp di, ffv_sl
    mov byte [ffv_stale], 0
    je .r
    inc byte [ffv_stale]
.r:
    ret
.drop:
    mov byte [ffv_sin + bx], 0
    jmp short .f
.in:
    shr bx, 1
    mov ch, [ffv_poset + bx]
    mov cl, [ffv_pose + bx]
    cmp cl, ch
    je .drop
    push si
    call ffv_recsi
    cmp word [si + FFJF_W], 0
    jne .in1
    pop si
    jmp short .drop
.in1:
    cmp byte [ffv_flo], 0       ; (for a loose thing's cell: only what meets it,
    je .now                     ; its box across too - the lamps beside it on
    mov ax, [si + FFJF_X]       ; its lines were 17k clocks of a cell's 38k)
    cmp ax, [ffv_fx1]
    jae .keep1
    add ax, [si + FFJF_W]
    cmp ax, [ffv_fx0]
    ja .now
.keep1:
    pop si
    mov al, bl
    jmp short .keep
.now:
    cmp word [ffv_fbud], 0FFFFh ; (ffv_ahead: with the time it has, and no more
    je .now1                    ; - its box's bytes at 4 counts, a line's own at
    mov ax, [si + FFJF_W]       ; 16 and what it meets are over what it takes)
    add ax, 4
    mul word [si + FFJF_H]
    shl ax, 1
    shl ax, 1
    add ax, 800
    cmp [ffv_fbud], ax
    jae .now2
    ; NOT THE TIME: the walk ends here, and this one goes behind the others. To
    ; price each of those too was 10k to 14k clocks past the sync in attract, whose
    ; lamps change by the dozen out of the view (FLIPPER-SPEC 90.7)
    mov byte [ffv_fmiss], 1
    pop si
    push ds
    pop es
    mov cx, [ffv_sle]
    sub cx, si
    rep movsb
    mov al, bl
    stosb
    jmp .end
.now2:
    sub [ffv_fbud], ax
.now1:
    mov byte [ffv_sin + bx], 0  ; (off the list: what it meets may put it back)
    push di
    push bx
..@ffv_t_pose0:
    mov [ffv_pose + bx], ch
    cmp bx, [ffv_nfl]
    jae .lines
    mov byte [ffv_bdst], 1
    call ffv_bands
    jnc .done
.lines:
    push cx
    call ffv_rowsu              ; AL, AH = the box's lines to move
    pop cx
    mov [ffv_pr], ax
    mov dl, al
    mov al, ch
    call ffv_storep
    mov [ffv_ps], ax
    mov ax, [si + FFJF_Y]
    xor ch, ch
    mov cl, [ffv_pr]
    add ax, cx                  ; AX = the first line
    mov cl, [ffv_pr + 1]
    sub cl, [ffv_pr]            ; CX = lines
    mov dx, [si + FFJF_W]
    mov di, [si + FFJF_X]
    push dx
    push di
    call ffv_src                ; ES:SI = the first line in its claim (a box
    pop di                      ; lies in one claim: tools/fftable.py)
    pop dx
    add di, si                  ; ES:DI = the box's bytes of it
    mov si, [ffv_ps]
    mov bx, FV_IMGB
    sub bx, dx                  ; BX = from a line's end to the next's start
    push ds
    mov ds, [ffv_sseg]          ; DS:SI = the store
    mov ax, cx
.l:
    mov cx, dx
    shr cx, 1
    rep movsw
    jnc .l1
    movsb
.l1:
    add di, bx
    dec ax
    jnz .l
    pop ds
.done:
..@ffv_t_pose1:
    pop bx
    cmp byte [ffv_smt + bx], 0
    je .m
    mov al, 1                   ; (what its box meets: ffv_remark)
    call ffv_remark
.m:
    pop di
    pop si
    mov dx, [ffv_fb]
    mov bp, [ffv_fa]
    jmp .f

; -----------------------------------------------------------------------------
; ffv_posew - what the flippers are owed on the glass: for each, its lines
; that the view holds ([ffv_vt], [ffv_vb]: FFV_BALLC's), from the picture
; into the ring. A line that crosses the ring's end goes by ffv_wrun.
; Ancestor: ffv_wrow's lines, for a part of their bytes. Clobbers everything
; but DS
; ALL OF IT TOP DOWN, as the beam goes (FLIPPER-SPEC 105.6): the sprites are a list in
; that order; the display's rows go before the first that begins below them, and the
; ball's boxes as soon as all that is left begins below those (ffv_clear). The display
; was last, and the ball behind everything when any of it began above
; -----------------------------------------------------------------------------
ffv_posew:
    mov ax, [ffv_vt]            ; (the ring holds the view FFV_BALLC was told)
    mov [ffv_wlo], ax
    mov ax, [ffv_vb]
    mov [ffv_whi], ax
    mov word [ffv_fi], 0
    mov word [ffv_dhad], 0      ; (and [ffv_bask])
    call .next
.f:
    mov bx, [ffv_fi]            ; (what a write meets may be put on the end)
    cmp bx, [ffv_gln]
    jae .fe
    mov bl, [ffv_gl + bx]
    xor bh, bh
    mov si, bx
    shl si, 1
    mov ax, [si + ffv_sy0]      ; (a loose thing's is 0FFFFh)
    cmp [ffv_nxt], ax           ; THE DISPLAY'S PLACE OR THE BALL'S is above this one:
    jb .due                     ; one look a sprite, which are lamps by the dozen
    inc word [ffv_fi]
    mov byte [ffv_gin + bx], 0
    cmp byte [ffv_gowe + bx], 0
    je .f
    mov byte [ffv_gowe + bx], 0
    cmp bx, [ffv_lfst]          ; (a loose thing's: ffloose.inc)
    jae .loose
.fbox:
    call ffv_glass              ; a sprite: store to glass
    jmp short .f
.loose:
    mov ax, bx
    sub ax, [ffv_lfst]
    cmp ax, 2 * FFLO_MAX
    jae .fbox
    call ffv_lglass
    jmp short .f
.due:                           ; AX = the sprite's first line
    cmp byte [ffv_dhad], 0
    jne .ask
    cmp word [ffv_pp + FV_DOWE + 2], 0
    je .ask
    cmp ax, [ffv_pp + FV_DOWE]
    jb .ask
    call .disp
    jmp short .due2
.ask:
    mov di, [ffv_fi]
    call .ball                  ; (a loose thing may yet be in its way: asked for again
    inc byte [ffv_bask]         ; where they begin, and no more)
.due2:
    call .next
    jmp .f
.next:                          ; [ffv_nxt] = the line before the first of the two that
    mov ax, 0FFFFh              ; are still to come. Clobbers AX, DX
    cmp word [ffv_nbox], 0
    je .nb
    cmp byte [ffv_bask], 1
    ja .nb
    mov ax, 0FFFEh
    je .nb
    mov ax, [ffv_bx0 + BX_Y]    ; (the lower of the boxes' ends)
    add ax, [ffv_bx0 + BX_H]
    cmp word [ffv_nbox], 2
    jb .n1
    mov dx, [ffv_bx1 + BX_Y]
    add dx, [ffv_bx1 + BX_H]
    cmp ax, dx
    jae .n1
    mov ax, dx
.n1:
    dec ax
.nb:
    cmp byte [ffv_dhad], 0
    jne .nd
    cmp word [ffv_pp + FV_DOWE + 2], 0
    je .nd
    mov dx, [ffv_pp + FV_DOWE]
    dec dx
    cmp dx, ax
    jae .nd
    mov ax, dx
.nd:
    mov [ffv_nxt], ax
    ret
.fe:
    mov di, [ffv_gln]
    call .ball
    mov word [ffv_gln], 0
    mov word [ffv_fi], 0
    mov byte [ffv_nowed], 0
    call .disp
    ret
.ball:                          ; what is left, from place DI of the list: all of it
    cmp word [ffv_nbox], 0      ; below the ball? Then the ball
    je .br
    call ffv_clear.s
    jc .br
    jmp ffv_boxes
.br:
    ret
.disp:                          ; the display's rows, once: picture to glass
    mov dx, [ffv_pp + FV_DOWE + 2]
    or dx, dx
    jz .done
    cmp byte [ffv_dhad], 0
    jne .done
    inc byte [ffv_dhad]
    ; A PAGE THAT CHANGES OVER is made in the picture first, over as many images as it
    ; takes, and put on the glass at one go when no row of it waits (FLIPPER-SPEC 115.6):
    ; not where the view moves, a clip plays, or it has had FV_DHOLD images
    cmp byte [ffv_dhold], 0
    je .pay
    mov ax, [ffv_vt]
    cmp ax, [ffv_dhv]
    jne .now
    cmp byte [fd_play], 0
    jne .now
    mov al, [ffv_dmore]
    or al, [fd_nd]
    jz .now
    dec byte [ffv_dhold]
    jnz .done
.now:
    mov byte [ffv_dhold], 0
.pay:
    mov word [ffv_pp + FV_DOWE + 2], 0
    mov ax, [ffv_pp + FV_DOWE]
    call ffv_dpay
.done:
    ret

; ffv_dpay - the display's card rows from line AX to line DX that have a span
; ([ffv_dsp]: ffv_drowv's), as far as the view holds them, picture to ring: rows
; of one span together. Clobbers everything but DS
ffv_dpay:
    mov [ffv_dpz], dx
.r:                             ; AX = a row's first line
    mov bx, ax
    sub bx, [ffv_dbase]
%if FV_LSH = 2
    shr bx, 1                   ; (two bytes a row)
%endif
    mov dx, 00FFh
    xchg dx, [bx + ffv_dsp]     ; DL = its first byte, DH = the one past
    mov cx, ax                  ; CX = the line past the run
.m:
    add cx, FV_RL
    add bx, 2
    cmp cx, [ffv_dpz]
    jae .e
    cmp [bx + ffv_dsp], dx
    jne .e
    mov word [bx + ffv_dsp], 00FFh
    jmp short .m
.e:
    push cx
    or dh, dh
    jz .n
    cmp ax, [ffv_vt]
    jae .c1
    mov ax, [ffv_vt]
.c1:
    cmp cx, [ffv_vb]
    jbe .c2
    mov cx, [ffv_vb]
.c2:
    sub cx, ax
    jbe .n                      ; (none of it is in the view)
    mov bl, dl
    xor bh, bh
    sub dh, dl
    mov dl, dh
    xor dh, dh
    mov [ffv_rw], dx
    add bx, [ffv_drec + FFJF_X]
    mov [ffv_rx], bx
    push ax
    push cx
    call ffv_src                ; ES:SI = the first line
    add si, [ffv_rx]
    pop cx
    pop ax
    mov dx, FV_IMGB
    sub dx, [ffv_rw]
    mov bx, es
    call ffv_wlines
.n:
    pop ax
    cmp ax, [ffv_dpz]
    jb .r
    ret

; =============================================================================
; THE DISPLAY (FLIPPER-SPEC 15): apps/flipper/ffdmd.inc, included here with
; this card's writer. It writes INTO THE PICTURE - so a row the view gains
; and the ball's box are both made from the display as it is - and each row
; it writes is owed to the glass as the flippers' lines are, where FFV_BALLW
; pays it after the sync and before the ball's boxes; a ball lying still over
; a row that changed is composed again (FFV_BALLC's idle test). Two glass
; displays show the one canvas; the one the view shows is the one written.
; =============================================================================
%define FD_WHOLE2               ; (the other display a line at a time too: 105.5)
%if FV_KIND = FFK_CGA
 %define FD_CGA
 %define FV_DMODE fd_cga_mode
FV_DLINES   equ 48              ; a display's lines on this card
FV_DROWL    equ 2               ; ...and a dot row's
FV_DMODES   equ 2
%else
 %define FD_HERC
 %define FV_DMODE fd_herc_mode
FV_DLINES   equ 72
FV_DROWL    equ 3
FV_DMODES   equ 3
%endif
FV_DVIEW    equ FV_ROWS * FV_RL ; the view's lines
FV_DSPN     equ FV_DLINES / FV_RL + 2 ; the card rows it may lie in
FV_DPITCH   equ FV_DROWL * FV_IMGB      ; from a dot row to the next
FV_DLPITCH  equ FV_IMGB         ; ...and from a line to the next
%if FV_KIND = FFK_CGA
FV_DNEAR    equ 48              ; lines: two images of the camera's top speed
%else
FV_DNEAR    equ 64
%endif
%macro FV_DHOOK 0               ; (a row goes through ffv_drowv)
    mov word [fd_wvec], ffv_drowv
%endmacro
FV_DHOLD    equ 8
%macro FV_DBEGIN 1              ; all of the display shown is about to change; %1 = 1: its
    push ax                     ; rows are still to come (FFV_DTEXT 5)
    mov ax, [ffv_vt]
    mov [ffv_dhv], ax
    mov byte [ffv_dhold], FV_DHOLD
    mov byte [ffv_dmore], %1
    pop ax
%endmacro
%macro FV_DPAGE 0               ; FFV_DTEXT's rows: DH the first, CX how many, AL = 5 a
    cmp al, 5                   ; page's own. Clobbers AL
    jne %%n
    or dh, dh
    jnz %%m
    FV_DBEGIN 1
%%m:
    mov al, dh
    add al, cl
    cmp al, FD_ROWS
    jb %%n
    mov byte [ffv_dmore], 0
    cmp word [ffv_pp + FV_DOWE + 2], 0
    je %%n
    mov byte [ffv_nowed], 1     ; (the last of them may have changed nothing)
%%n:
%endmacro
%macro FV_DVIS 0                ; the display shown, as a box to write and
    push ax                     ; its first line (ffv_drowv, FFV_BALLW)
    mov ax, [ffv_dxy + bx]
    mov [ffv_drec + FFJF_X], ax
    mov ax, [ffv_dxy + bx + 2]
    mov [ffv_dfirst], ax
    and ax, ~(FV_RL - 1)
    mov [ffv_dbase], ax
    call ffv_dforget            ; (what a page kept back owes is the other's, and that is
    pop ax                      ; out of the view: its rows are not held either)
%endmacro
%include "ffvdisp.inc"

; ffv_dforget - no row of a display is owed to the glass. Keeps all but AX
ffv_dforget:
    push di
    push cx
    push es
    push ds
    pop es
    xor ax, ax
    mov [ffv_dhold], al
    mov [ffv_pp + FV_DOWE + 2], ax
    mov di, ffv_dsp
    mov cx, FV_DSPN
    mov ax, 00FFh
    cld
    rep stosw
    pop es
    pop cx
    pop di
    ret

; ffv_daddr - BX = 4 x a display: AX = the offset and DX = the segment of
; its first byte IN THE PICTURE (a display lies in one claim:
; tools/fftable.py). BX is kept
ffv_daddr:
    push es
    push si
    push bx
    mov ax, [ffv_dxy + bx + 2]
    call ffv_src                ; ES:SI = its first line (clobbers AX, BX, DX)
    pop bx
    mov ax, si
    add ax, [ffv_dxy + bx]
    mov dx, es
    pop si
    pop es
    ret

; ffv_drowv - fd_write's row (its header has the registers): the card's own
; writer, into the picture; then that dot row's lines, as whole card rows,
; owed to the glass. Keeps BX, CX, DX
ffv_drowv:
    push ax                     ; (its span: a canvas byte is two of the card's)
    call [fd_rowv]
    mov ax, bx                  ; (BX = the dot row x 2)
%if FV_DROWL = 3
    shr ax, 1
    add ax, bx                  ; x 3
%endif
    add ax, [ffv_dfirst]
    mov si, ax
    add si, FV_DROWL + FV_RL - 1
    and si, ~(FV_RL - 1)        ; SI = the line past them, a row's first
    and ax, ~(FV_RL - 1)
    mov byte [ffv_nowed], 1
    pop bp                      ; the span, in each card row it is in
    push bx
    push cx
    push dx
    mov dx, bp
    shl dl, 1                   ; DL = the first byte, DH = the one past
    shl dh, 1
    add dh, dl
    mov bx, ax
    sub bx, [ffv_dbase]
    mov cx, si
    sub cx, ax                  ; (CX = lines, whole rows)
%if FV_LSH = 2
    shr bx, 1
%endif
.sp:
    cmp dl, [bx + ffv_dsp]
    jae .sp1
    mov [bx + ffv_dsp], dl
.sp1:
    cmp dh, [bx + ffv_dsp + 1]
    jbe .sp2
    mov [bx + ffv_dsp + 1], dh
.sp2:
    add bx, 2
    sub cx, FV_RL
    ja .sp
    pop dx
    pop cx
    pop bx
    cmp word [ffv_pp + FV_DOWE + 2], 0
    je .set
    cmp ax, [ffv_pp + FV_DOWE]
    jae .a
    mov [ffv_pp + FV_DOWE], ax
.a:
    cmp si, [ffv_pp + FV_DOWE + 2]
    jbe .r
    mov [ffv_pp + FV_DOWE + 2], si
.r:
    ret
.set:
    mov [ffv_pp + FV_DOWE], ax
    mov [ffv_pp + FV_DOWE + 2], si
    ret

; ffv_dtrim - after fd_write: its rows beside the view are not held (once for all
; of them: a call a row was 4k clocks of a new page). Clobbers AX, DX
ffv_dtrim:
    mov dx, [ffv_pp + FV_DOWE + 2]
    or dx, dx
    jz .r
    mov ax, [ffv_pp + FV_DOWE]
    call ffv_vtrim
.r:
    ret

%ifdef FD_HERC
; ffv_dbud - AX = a budget in the engine's units, 512 clocks each here: in what a unit
; costs, 292 (FLIPPER-SPEC 87.1: a row 126 a unit into the picture, and its card rows
; to the glass about as much again), while a dot row is not every one of its lines.
; Clobbers BX
ffv_dbud:
    cmp byte [ffv_dmode], FDM_ALL
    je .r
    mov bx, ax
    shr bx, 1
    add ax, bx
    shr bx, 1
    add ax, bx
.r:
    ret
%endif

; FFV_DSHOW - AX = the budget, ffdmd's units: a clip's next frame when it is
; due, then dirty rows. After FFV_ROWS (the view it is told - [ffv_new] - is
; the one the display is chosen by)
ffv_v_dshow:
    FF_VERB_IN
    cld
..@ffv_t_disp0:
    push ax
    push cx
    mov ax, [ffv_new]
    mov cl, FV_LSH
    shl ax, cl
    mov di, ax                  ; DI = the view's first line (ffv_dpick's)
    pop cx
    pop ax
    mov byte [ffv_dlv], 0       ; (a new image: FFV_DLATE's one go at the
    call ffv_dfront             ; display shown; a clip's frame)
    jne .out
%ifdef FD_HERC
    call ffv_dbud
%endif
    call fd_write
    call ffv_dtrim
.out:
    mov al, [fd_play]           ; (the clip's state, and the rows still
    mov ah, [fd_nd]             ; waiting on both displays: the engine's
%ifdef FD_HERC
    cmp ah, 1                   ; (images running that the display shown has owed
    sbb bl, bl                  ; some: FFV_DLATE's, in a chase)
    not bl
    and [ffv_dold], bl
    cmp byte [ffv_dold], FV_DCAGE
    jae .aged
    inc byte [ffv_dold]
.aged:
%endif
    add ah, [fd_nd2]            ; director's)
..@ffv_t_disp1:
    FF_VERB_OUT

; FFV_DLATE - THE DISPLAYS IN THE TIME THE FRAME HAS LEFT (FLIPPER-SPEC 55):
; AX = the budget, DX = 1 when a ball's box is by a display in this image
; (the engine's ffe_dbox), CX = the lines the view moves in it. The display
; shown first, into the picture and owed to the glass as ever - in the
; image's first call alone, and not when DX says so: the ball's box was made
; from the picture before this. Then the other display, into the picture
; alone. -> AL bit 0: rows of the display shown
; were written - they are owed to the glass, and FFV_BALLW pays them (and
; bit 2 with it); bit 1: rows were written; AH = the rows that still wait,
; both displays
ffv_v_dlate:
    FF_VERB_IN
    cld
%ifdef FD_HERC
    call ffv_dbud
%endif
..@ffv_t_dlate0:
    cmp byte [ffv_dcur], 0FFh
    je .no
    cmp byte [ffv_dlv], 0       ; ONE CALL AN IMAGE writes the display shown:
    jne .no                     ; what it writes is owed to the glass, and
    mov byte [ffv_dlv], 1       ; paid after the sync, in the next frame's time
    cmp cx, 2 * FV_RL           ; - where a view that moves two rows or more has
%ifndef FD_HERC                 ; its own rows to write. (The Hercules's images
    jae .no                     ; have the time since 90, and its price of a line has
%else                           ; the glass's part in it, ffv_dbud: ONE LINE then, or
    mov cx, 0FFFFh              ; the score. Two were 30k to 75k clocks of glass in the
    jb .cap                     ; next image, and that one was late: 105.5. So it
    xor cx, cx                  ; goes when rows have waited FV_DCAGE images, with
    cmp byte [ffv_dold], FV_DCAGE ; FV_DCRES to spare)
    jb .cap
    mov cx, ax
    sub cx, FV_DCRES
    jae .cap0
    xor cx, cx
.cap0:
    cmp cx, FV_DCHASE
    jbe .cap
    mov cx, FV_DCHASE
.cap:
    mov [ffv_dcap], cx
%endif
    or dx, dx
    jnz .no
    stc
    jmp short .go
.no:
    clc
.go:
    call ffv_dlate
    push ax
    call ffv_dtrim
    pop ax
    test al, 2                  ; (the OTHER display's rows: not held)
    jz .held
    push ax
    mov bl, [ffv_dcur]
    xor bl, 1
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov ax, [ffv_dxy + bx + 2]
    mov dx, ax
    add dx, FV_DLINES
    call ffv_vtrim
    pop ax
.held:
..@ffv_t_dlate1:
    FF_VERB_OUT

FV_DCHASE   equ 7 * (FD_ROWB + FD_ROWC) ; (the score's seven rows, whole)
FV_DCRES    equ 40              ; (ffv_dbud's units, 292 clocks)
FV_DCAGE    equ 9               ; images, a third of a second (the first has 1)

; ffv_dblank - both displays black IN THE PICTURE (a way of writing lines
; leaves the lines it does not write as they are), and the one in view owed
; whole to the glass. Clobbers everything but DS
ffv_dblank:
    mov ax, [ffv_new]           ; (nothing beside the view is held)
    mov [ffv_vlo], ax
    add ax, FV_ROWS
    mov [ffv_vhi], ax
    xor bx, bx
.b:
    push bx
    mov ax, [ffv_dxy + bx + 2]
    mov di, [ffv_dxy + bx]
    call ffv_src                ; ES:SI = its first line (clobbers AX, BX)
    add di, si
    mov dx, FV_IMGB - 32
    call ffv_dzero
    pop bx
    add bx, 4
    cmp bx, 8
    jb .b
    cmp byte [ffv_dcur], 0FFh
    je .r
    mov ax, [ffv_dfirst]
    mov dx, ax
    add dx, FV_DLINES + FV_RL - 1
    and dx, ~(FV_RL - 1)
    and ax, ~(FV_RL - 1)
    mov [ffv_pp + FV_DOWE], ax
    mov [ffv_pp + FV_DOWE + 2], dx
    mov byte [ffv_nowed], 1
    push ds
    pop es
    mov di, ffv_dsp             ; (every row, its whole width)
    mov cx, FV_DSPN
    mov ax, 2000h
    rep stosw
.r:
    ret

; =============================================================================
; THE BALL (FLIPPER-SPEC 6.7, 7)
; =============================================================================
; -----------------------------------------------------------------------------
; FFV_BALLC - AX = the centre's x, DX = its line, CX = the frame, SI = FFG_*.
; The image's box or boxes composed in RAM: refilled from the picture, the
; ball laid in. Lines are rounded out to card rows and clipped to the rows
; the ring will hold when the box is written. -> AL = FFR_*
; -----------------------------------------------------------------------------
ffv_v_ballc:
    FF_VERB_IN
    cld
..@ffv_t_comp0:
    push ds
    pop es
    test si, FFG_BOX2           ; the second box (FLIPPER-SPEC 67): the first
    jz .set0                    ; keeps its own, and its count is put by
    mov di, [ffv_nbox]
    mov [ffv_nboxa], di
    mov byte [ffv_b2], 1
    mov word [ffv_bs0], ffv_bx2
    mov word [ffv_bs1], ffv_bx2 + BX_SIZE
    mov word [ffv_bp0], ffv_buf2
    mov word [ffv_bp1], ffv_buf3
.set0:
    mov word [ffv_nbox], 0
    mov byte [ffv_nv], 0
    mov [ffv_ax], ax
    mov [ffv_dy], dx
    mov [ffv_nfr], cx
    mov ax, si                  ; (FFG_FLOOR is nothing to a table with no
    and al, [ffv_cvmask]        ; cover)
    mov [ffv_gfl], al
    mov byte [ffv_under], 0
    mov ax, [ffv_top]           ; the view the box will be written in
    test si, FFG_NEWVIEW
    jz .view
    mov ax, [ffv_new]
.view:
    mov cl, FV_LSH
    test si, FFG_HALF
    jz .view1
    mov ax, [ffv_hline]
    shr ax, cl
.view1:
    shl ax, cl
    mov [ffv_vt], ax
    add ax, FV_ROWS * FV_RL
    mov [ffv_vb], ax
    test si, FFG_HIDE
    jz .geo
    jmp .placed
.geo:
    mov es, [ffv_ball0]
    mov cx, [ffv_nfr]
    cmp cx, FFB_BLUR0
    jae .blur
    mov bl, [es:FFB_RHX]
    mov bh, [es:FFB_RHY]
    mov word [ffv_sh], FV_RH
    jmp short .hot
.blur:
    mov ax, cx
    sub ax, FFB_BLUR0
    mov bl, 3
    div bl                      ; AL = the direction
    xor ah, ah
    mov bx, ax
    shl bx, 1
    mov bx, [es:FFB_BHOT + bx]
    mov word [ffv_sh], FV_BH
.hot:
    mov ax, [ffv_ax]            ; the sprite's left pixel: its byte and shift
    xor ch, ch
    mov cl, bl
    sub ax, cx
    jns .x1
    jmp .placed                 ; (off the table: no ball)
.x1:
    mov cx, ax
    and cl, 3
    mov [ffv_nsh], cl
    shr ax, 1
    shr ax, 1
    cmp ax, FV_IMGB - FV_SPB
    jbe .x2
    jmp .placed
.x2:
    mov [ffv_n + SP_B], ax
    mov ax, [ffv_dy]
    mov cl, bh
    xor ch, ch
    sub ax, cx
    jns .y1
    jmp .placed
.y1:
    mov [ffv_sy], ax            ; the sprite's own first line
    mov dx, ax
    add dx, [ffv_sh]
    cmp dx, [ffv_tln]
    jbe .y2
    jmp .placed
.y2:
    and ax, ~(FV_RL - 1)        ; rounded out to rows, clipped to the view
    add dx, FV_RL - 1
    and dx, ~(FV_RL - 1)
    cmp ax, [ffv_vt]
    jae .c1
    mov ax, [ffv_vt]
.c1:
    cmp dx, [ffv_vb]
    jbe .c2
    mov dx, [ffv_vb]
.c2:
    cmp ax, dx
    jae .placed                 ; (none of it is in the view)
    mov [ffv_n + SP_Y0], ax
    mov [ffv_n + SP_Y1], dx
    mov byte [ffv_nv], 1
    ; THE COVER'S LOOK (FLIPPER-SPEC 60): a ball on the floor whose frame
    ; begins where the near map has a bit is laid in UNDER what stands above
    ; the floor (ffv_blit's covered rows). The usual image ends here
..@ffv_t_near0:
    test byte [ffv_gfl], FFG_FLOOR
    jz .nearx
    FFCOV_NEAR [ffv_n + SP_B], [ffv_sy], .nearx, {mov es, [ffv_img0]}
    inc byte [ffv_under]
.nearx:
..@ffv_t_near1:
.placed:
    cmp byte [ffv_old], 0       ; the old footprint, clipped to this view too:
    je .oc                      ; a row that left the ring is not restored
    mov ax, [ffv_o + SP_Y0]
    mov dx, [ffv_o + SP_Y1]
    cmp ax, [ffv_vt]
    jb .ob
    cmp dx, [ffv_vb]
    jbe .o3
.ob:                            ; (its rows are not the picture's: not held)
    push ax
    push dx
    call ffv_vtrim
    pop dx
    pop ax
    cmp ax, [ffv_vt]
    jae .o1
    mov ax, [ffv_vt]
.o1:
    cmp dx, [ffv_vb]
    jbe .o2
    mov dx, [ffv_vb]
.o2:
    cmp ax, dx
    jb .o3
    mov byte [ffv_old], 0
    jmp short .oc
.o3:
    mov [ffv_o + SP_Y0], ax
    mov [ffv_o + SP_Y1], dx
.oc:
    mov al, [ffv_nv]            ; THE IDLE TEST (bz_mkboxes): out at the
    cmp al, [ffv_old]           ; first difference
    jne .work
    or al, al
    jnz .i1
    jmp .idle
.i1:
    mov si, ffv_n
    mov di, ffv_o
    push ds
    pop es
    mov cx, SP_SIZE / 2
    repe cmpsw
    jne .work
    mov ax, [ffv_nfr]
    cmp ax, [ffv_ofr]
    jne .work
    mov ax, [ffv_sy]
    cmp ax, [ffv_osy]
    jne .work
    mov al, [ffv_nsh]
    cmp al, [ffv_osh]
    jne .work
    mov al, [ffv_under]         ; (a ball that stands, under a rail in one
    cmp al, [ffv_ounder]        ; image and over it in the next: a long image
    jne .work                   ; withholds the cover)
    jmp .idle
.work:
    cmp byte [ffv_stale], 0     ; (the picture behind for a sprite: brought up
    je .wf                      ; to date where the ball's boxes read it)
    mov ax, 0FFFFh
    xor dx, dx
    cmp byte [ffv_nv], 0
    je .wo
    mov ax, [ffv_n + SP_Y0]
    mov dx, [ffv_n + SP_Y1]
.wo:
    cmp byte [ffv_old], 0
    je .wr
    cmp ax, [ffv_o + SP_Y0]
    jbe .w0
    mov ax, [ffv_o + SP_Y0]
.w0:
    cmp dx, [ffv_o + SP_Y1]
    jae .wr
    mov dx, [ffv_o + SP_Y1]
.wr:
    and ax, ~(FV_RL - 1)        ; (a box is whole rows)
    add dx, 2 * FV_RL - 1
    and dx, ~(FV_RL - 1)
    call ffv_fresh
.wf:
    cmp byte [ffv_nv], 0
    jne .w1
    mov si, ffv_o               ; only the old: its rows from the picture
    mov di, [ffv_bs0]
    mov bx, [ffv_bp0]
    call ffv_mkbox
    call ffv_fill
    mov word [ffv_nbox], 1
    jmp .made
.w1:
    cmp byte [ffv_old], 0
    jne .w2
.alone:
    mov si, ffv_n               ; only the new
    mov di, [ffv_bs0]
    mov bx, [ffv_bp0]
    call ffv_mkbox
    call ffv_fill
    call ffv_blit
    mov word [ffv_nbox], 1
    jmp .made
.w2:
    ; --- both: one box if they MEET and their union fits a buffer. Two that
    ; do not meet are less to fill and to write than the box round both - a
    ; fast ball's union is several times its two boxes - and apart no byte
    ; of the glass is written twice (FLIPPER-SPEC 24)
    mov ax, [ffv_o + SP_Y0]
    cmp ax, [ffv_n + SP_Y1]
    jae .two0
    mov ax, [ffv_n + SP_Y0]
    cmp ax, [ffv_o + SP_Y1]
    jae .two0
    mov ax, [ffv_o + SP_B]
    mov bx, [ffv_n + SP_B]
    cmp ax, bx
    jbe .u1
    xchg ax, bx
.u1:                            ; AX = the lesser byte, BX = the greater
    mov cx, ax                  ; (side by side, as whole words: apart)
    add cx, FV_SPB + 1
    and cx, ~1
    mov dx, bx
    and dx, ~1
    cmp dx, cx
    jb .u0
.two0:
    jmp .two
.u0:
    mov [ffv_u + SP_B], ax
    and ax, ~1
    add bx, FV_SPB + 1
    and bx, ~1
    sub bx, ax
    cmp bx, FV_BW
    ja .meet
    mov ax, [ffv_o + SP_Y0]
    mov bx, [ffv_n + SP_Y0]
    cmp ax, bx
    jbe .u2
    mov ax, bx
.u2:
    mov [ffv_u + SP_Y0], ax
    mov cx, [ffv_o + SP_Y1]
    mov bx, [ffv_n + SP_Y1]
    cmp cx, bx
    jae .u3
    mov cx, bx
.u3:
    mov [ffv_u + SP_Y1], cx
    sub cx, ax
    cmp cx, FV_BL
    ja .meet
    mov ax, [ffv_o + SP_B]      ; the union's last byte, for its width
    cmp ax, [ffv_n + SP_B]
    jae .u4
    mov ax, [ffv_n + SP_B]
.u4:
    mov si, ffv_u
    mov di, [ffv_bs0]
    mov bx, [ffv_bp0]
    call ffv_mkbox2
    call ffv_fill
    call ffv_blit
    mov word [ffv_nbox], 1
    jmp short .made
.two:                           ; far apart: two boxes, the upper one first
    mov ax, [ffv_n + SP_Y0]
    cmp ax, [ffv_o + SP_Y0]
    jb .nfirst
.meet:                          ; (THEY MEET, and the box round both is no buffer's:
    mov si, ffv_o               ; the old one first, whichever is the upper. After the
                                ; new it put the table over what of the ball they
                                ; share: FLIPPER-SPEC 105.4)
    mov di, [ffv_bs0]
    mov bx, [ffv_bp0]
    call ffv_mkbox
    call ffv_fill
    mov si, ffv_n
    mov di, [ffv_bs1]
    mov bx, [ffv_bp1]
    call ffv_mkbox
    call ffv_fill
    call ffv_blit
    jmp short .t2
.nfirst:
    mov si, ffv_n
    mov di, [ffv_bs0]
    mov bx, [ffv_bp0]
    call ffv_mkbox
    call ffv_fill
    call ffv_blit
    mov si, ffv_o
    mov di, [ffv_bs1]
    mov bx, [ffv_bp1]
    call ffv_mkbox
    call ffv_fill
.t2:
    mov word [ffv_nbox], 2
.made:
    push ds                     ; what was drawn is the next image's old
    pop es
    mov al, [ffv_nv]
    mov [ffv_old], al
    mov si, ffv_n
    mov di, ffv_o
    mov cx, SP_SIZE / 2
    rep movsw
    mov ax, [ffv_nfr]
    mov [ffv_ofr], ax
    mov ax, [ffv_sy]
    mov [ffv_osy], ax
    mov al, [ffv_nsh]
    mov [ffv_osh], al
    mov al, [ffv_under]
    mov [ffv_ounder], al
    xor al, al                  ; near the view's top: this box goes first,
    mov bx, [ffv_bx0 + BX_Y]    ; interrupts off
    cmp word [ffv_nbox], 2      ; (the second may be the upper)
    jne .up1
    cmp bx, [ffv_bx1 + BX_Y]
    jbe .up1
    mov bx, [ffv_bx1 + BX_Y]
.up1:
    sub bx, [ffv_vt]
    cmp bx, FV_TOPG
    jae .out
    mov al, FFR_ROW0
    jmp short .out
.idle:
    mov al, FFR_NONE
    cmp byte [ffv_nowed], 0     ; a sprite's or a display row's lines owed to
    je .out                     ; the glass are something to write - and a
                                ; ball that has not moved is composed again
    xor al, al
    cmp byte [ffv_nv], 0
    je .out
    jmp .work
.out:
    cmp byte [ffv_b2], 0
    jne .out2
    mov [ffv_r0], al
    and byte [ffv_r0], FFR_ROW0
    jmp short .out3
.out2:
    mov di, [ffv_nboxa]         ; (the first box is FFV_BALLW's again)
    xchg di, [ffv_nbox]
    mov [ffv_nbox2], di
    mov byte [ffv_b2], 0
    mov word [ffv_bs0], ffv_bx0
    mov word [ffv_bs1], ffv_bx1
    mov word [ffv_bp0], ffv_buf0
    mov word [ffv_bp1], ffv_buf1
    call ffv_hwin
.out3:
..@ffv_t_comp1:
    FF_VERB_OUT

; ffv_mkbox - the footprint at SI as the box at DI, its buffer BX: bytes
; rounded out to words. ffv_mkbox2: the same for a union, AX = its last
; sprite's byte. Clobbers AX, CX
ffv_mkbox:
    mov ax, [si + SP_B]
ffv_mkbox2:
    add ax, FV_SPB + 1
    and ax, ~1
    mov cx, [si + SP_B]
    and cx, ~1
    mov [di + BX_X], cx
    sub ax, cx
    shr ax, 1
    mov [di + BX_W], ax
    mov ax, [si + SP_Y0]
    mov [di + BX_Y], ax
    mov cx, [si + SP_Y1]
    sub cx, ax
    mov [di + BX_H], cx
    mov [di + BX_BUF], bx
    ret

; -----------------------------------------------------------------------------
; ffv_fill - the box at DI refilled from the picture into its buffer: a REP
; MOVSW a line (bz_boxc's fill, from a flat image). A box may run from one
; claim into the other, so it is filled a claim's part at a time. Preserves
; DI. Clobbers AX, BX, CX, DX, SI, BP, ES
; -----------------------------------------------------------------------------
ffv_fill:
    push di
    mov [ffv_fbx], di
    mov ax, [di + BX_Y]
    mov [ffv_fy], ax
    mov ax, [di + BX_H]
    mov [ffv_fh], ax
    mov ax, [di + BX_BUF]
    mov [ffv_fd], ax
.part:
    mov ax, [ffv_fy]
    call ffv_src                ; ES:SI = the line, DX = lines in this claim
    mov cx, [ffv_fh]
    cmp dx, cx
    jbe .n
    mov dx, cx
.n:
    sub [ffv_fh], dx
    add [ffv_fy], dx
    mov bx, [ffv_fbx]
    add si, [bx + BX_X]
    mov di, [ffv_fd]
    mov bx, [bx + BX_W]         ; BX = the words a line
    mov ax, bx
    shl ax, 1
    mov bp, FV_IMGB
    sub bp, ax                  ; BP = the picture's step after a line
    neg ax
    add ax, FV_BW               ; AX = the buffer's
    shl bx, 1
    mov bx, [ffv_flltab + bx - 4] ; BX = a card row's lines, for this width
%rep FV_LSH
    shr dx, 1                   ; DX = card rows (a claim ends with one)
%endrep
    push ds
    push es                     ; DS = the picture, ES = ours (the buffer)
    push ds
    pop es
    pop ds
    jmp bx                      ; STKBALANCE-OK: into this routine's own block
.filled:
    pop ds
    mov [ffv_fd], di
    cmp word [ffv_fh], 0
    jne .part
    pop di
    cmp byte [ffv_lon], 0       ; (a loose thing is not in the picture)
    je .r
    call ffv_lover
.r:
    ret
%macro FV_FLL 1                 ; %1 = the box's words a line
ffv_fll %+ %1:
 %rep FV_RL
  %rep %1
    movsw
  %endrep
    add si, bp
    add di, ax
 %endrep
    dec dx
    jnz ffv_fll %+ %1
    jmp ffv_fill.filled
%endmacro
    FV_FLL 2
    FV_FLL 3
    FV_FLL 4
    FV_FLL 5
    FV_FLL 6

; -----------------------------------------------------------------------------
; ffv_blit - the new sprite into the box at DI's buffer (bz_blit's whole
; path): for each of its rows in the box, three words of mask AND and frame
; OR. The frame's word is [BX + SI] behind the mask's. Preserves DI.
; Clobbers AX, BX, CX, DX, SI, BP, ES
; NEW, THE COVER (FLIPPER-SPEC 60): when the look said the ball may lie on
; cover ([ffv_under]), its rows inside the fine map's lines are laid with the
; cover's word ORed into the mask - the table is kept there - and taken out
; of the frame; rows above and below the map are the plain ones. The box was
; refilled from the picture, which has the props' poses: what stands above
; the ball is the plate as it is now. The map is in our segment, as the box
; is (ES), because DS is the frames'
; -----------------------------------------------------------------------------
%macro FV_PLAINROWS 0           ; CX rows, mask AND and frame OR
%%row:
%rep 3
    lodsw                       ; the mask (a set bit keeps the table)...
    and ax, [es:di]
    or ax, [bx + si]            ; ...and the frame, pre-ANDed
    stosw
%endrep
    add di, FV_BW - FV_SPB
    loop %%row
%endmacro
ffv_blit:
    push di
    push ds
    mov bp, di
    ; the rows of the sprite that lie in the box
    mov ax, [ffv_sy]
    mov dx, ax
    add dx, [ffv_sh]            ; AX..DX = the sprite's own lines
    xor cx, cx                  ; CX = rows of it skipped at the top
    mov bx, [ds:bp + BX_Y]
    cmp ax, bx
    jae .t
    mov cx, bx
    sub cx, ax
    mov ax, bx
.t:
    add bx, [ds:bp + BX_H]
    cmp dx, bx
    jbe .b
    mov dx, bx
.b:
    sub dx, ax                  ; DX = the rows to lay
    ja .some
    jmp .none
.some:
    mov [ffv_cvl], ax           ; (the first line laid: the cover's rows)
    sub ax, [ds:bp + BX_Y]      ; where in the buffer: line x 12 + its byte
    mov bx, ax
    shl ax, 1
    add ax, bx
    shl ax, 1
    shl ax, 1
    add ax, [ffv_n + SP_B]
    sub ax, [ds:bp + BX_X]
    add ax, [ds:bp + BX_BUF]
    mov di, ax
    mov ax, cx                  ; the skipped rows, in bytes: x 6
    shl ax, 1
    add ax, cx
    shl ax, 1
    mov bp, ax
    ; the mask's and the frame's first rows
    mov ax, [ffv_nfr]
    cmp ax, FFB_BLUR0
    jae .blur
    shl ax, 1
    shl ax, 1
    add al, [ffv_nsh]
    mov bx, FV_RSZ
    push dx
    mul bx
    pop dx
    add ax, FV_ROLL             ; AX = the frame at this shift
    mov si, ax
    mov al, [ffv_nsh]
    xor ah, ah
    mov bx, FV_RSZ
    push dx
    mul bx
    pop dx
    add ax, FV_MASK             ; AX = the mask at this shift
    mov bx, [ffv_ball0]
    jmp short .go
.blur:
    sub ax, FFB_BLUR0
    shl ax, 1
    shl ax, 1
    add al, [ffv_nsh]
    mov bx, 2 * FV_BSZ
    push dx
    mul bx
    pop dx
    add ax, [ffv_bluro]         ; AX = the mask; its pixels follow it
    mov si, ax
    add si, FV_BSZ
    mov bx, [ffv_ball1]
.go:
    add ax, bp                  ; (rows skipped at the top)
    add si, bp
    sub si, ax
    xchg ax, si                 ; SI = the mask, AX = frame - mask
    dec ax
    dec ax                      ; (the frame's word behind SI)
    mov cx, dx
    push ds
    pop es                      ; ES = the buffer's
    mov ds, bx                  ; DS = the frames from here
    mov bx, ax
..@ffv_t_blit0:
    cmp byte [es:ffv_under], 0
    jne .cov
    cmp cx, [es:ffv_sh]         ; all the frame's rows: BY ITS OUTLINE
    jne .plain0                 ; (FLIPPER-SPEC 90) - runs of rows of one shape,
    mov ax, [es:ffv_nfr]        ; a word the ball covers moved, one it has
    sub ax, FFB_BLUR0           ; nothing in passed over
    jae .ol
    mov ax, -1                  ; (the roll frames have one outline)
.ol:
    inc ax
    shl ax, 1
    shl ax, 1
    add al, [es:ffv_nsh]
    mov ah, FV_OLSZ
    mul ah
    add ax, ffv_ol
    mov bp, ax
    cmp byte [es:bp], 0FFh      ; (not worked out yet: ffv_xfill)
    je .plain0
    xor ch, ch
.run:
    mov ax, [es:bp]             ; AL = its code, AH = rows
    inc bp
    inc bp
    mov cl, ah
    jcxz .run1
    xor ah, ah
    shl ax, 1
    add ax, ffv_ol0
    jmp ax                      ; STKBALANCE-OK: into this routine's own runs
.run1:
    jmp .none
.plain0:
    jmp .plain
.cov:
    ; A ZONE AT A TIME (FLIPPER-SPEC 60.7), top one first: the rows above it
    ; plain, its rows covered - or plain, where the ball is in the middle
    ; the zone keeps nothing of. [ffv_cvl] = the next row's line, [ffv_cvn]
    ; = rows still to lay
    mov [es:ffv_cvn], cx
    mov bp, ffv_cz - Z_SIZE     ; (the first that ends below the row: there is always
    mov ax, [es:ffv_cvl]        ; one, if only Z_NONE, above which all is plain)
.zs:
    add bp, byte Z_SIZE
    cmp ax, [es:bp + Z_Y1]
    jae .zs
    mov [es:ffv_czp], bp
.zone:                          ; BP = the zone, CX = [ffv_cvn]
    mov ax, [es:bp + Z_Y0]
    sub ax, [es:ffv_cvl]        ; rows above the zone
    jle .zin
    cmp ax, cx
    jb .zb
    mov ax, cx
.zb:
    sub [es:ffv_cvn], ax
    add [es:ffv_cvl], ax
    mov cx, ax
    FV_PLAINROWS
    mov cx, [es:ffv_cvn]
    or cx, cx
    jnz .zin
    jmp .none
.zin:
    mov ax, [es:bp + Z_Y1]
    sub ax, [es:ffv_cvl]        ; the zone's lines from the next row
    jle .znext
    cmp ax, cx
    jb .zc
    mov ax, cx
.zc:
    mov dx, ax                  ; DX = rows to lay in this zone
    sub [es:ffv_cvn], ax
    mov ax, [es:ffv_n + SP_B]   ; where the ball's first byte is in a line
    cmp ax, [es:bp + Z_MID]
    jb .zl
    cmp ax, [es:bp + Z_SPLIT]
    jb .zplain
    sub ax, [es:bp + Z_XR]
    jmp short .zo
.zl:
    sub ax, [es:bp + Z_XL]
.zo:
    mov cx, ax                  ; (a box beside all that the zone holds: another
    add cx, byte FFCV_PAD       ; zone's lines are what it has of cover)
    cmp cx, [es:bp + Z_STRIDE]
    jae .zplain
    push ax
    push dx
    mov ax, [es:ffv_cvl]
    sub ax, [es:bp + Z_Y0]
    jz .ztop                    ; (come in from the zone above)
    mul word [es:bp + Z_STRIDE]
.ztop:
    pop dx
    pop cx
    add ax, cx
    add ax, [es:bp + Z_BASE]
    add [es:ffv_cvl], dx
    mov cx, [es:bp + Z_STRIDE]
    mov [es:ffv_cskip], cx
    mov bp, ax                  ; ES:BP = the cover under the row's 6 bytes
    mov cx, dx
..@ffv_t_cov2:
.crow:
%assign fv_i 0
%rep 3
    lodsw                       ; the mask...
    mov dx, [es:bp + fv_i]      ; ...with the cover: the table is kept there
    or ax, dx
    and ax, [es:di]
    not dx
    and dx, [bx + si]           ; the frame, less what is covered
    or ax, dx
    stosw
%assign fv_i fv_i + 2
%endrep
    add di, FV_BW - FV_SPB
    add bp, [es:ffv_cskip]
    loop .crow
    jmp short .znext
.zplain:
    add [es:ffv_cvl], dx
    mov cx, dx
    FV_PLAINROWS
.znext:
    mov cx, [es:ffv_cvn]        ; (no row left: done)
    jcxz .none
    mov bp, [es:ffv_czp]
    add bp, byte Z_SIZE
    mov [es:ffv_czp], bp
    jmp .zone
.plain:
    FV_PLAINROWS
.none:
..@ffv_t_blit1:
    pop ds
    pop di
    ret

; the shapes a frame's rows have, a word each: m the mask and the frame, o
; the ball alone, k the table alone
%macro FV_OL 3
    align 2, db 90h
ffv_ol_%1%2%3:
%%row:
 FV_OLW %1
 FV_OLW %2
 FV_OLW %3
 %if fv_k
    add si, 2 * fv_k
 %endif
    add di, FV_BW - FV_SPB + 2 * fv_k
 %assign fv_k 0
    loop %%row
    jmp ffv_blit.run
%endmacro
%assign fv_k 0
%macro FV_OLW 1
 %ifidn %1, k
  %assign fv_k fv_k + 1
 %else
  %if fv_k
    add si, 2 * fv_k
    add di, 2 * fv_k
   %assign fv_k 0
  %endif
  %ifidn %1, o
    mov ax, [bx + si + 2]       ; (BX is for a SI that LODSW has moved on)
    stosw
    inc si
    inc si
  %else
    lodsw
    and ax, [es:di]
    or ax, [bx + si]
    stosw
  %endif
 %endif
%endmacro
    align 2, db 90h
ffv_ol0:
    FV_OL m, o, m
    FV_OL m, m, k
    FV_OL o, o, k
    FV_OL m, o, k
    FV_OL k, m, k
    FV_OL k, k, k
    FV_OL k, m, m
    FV_OL k, o, m
    FV_OL o, m, k
    FV_OL m, k, k
    FV_OL o, o, m
    FV_OL k, o, k
    FV_OL o, m, m
    FV_OL m, m, m
%if $ - ffv_ol0 > 510
 %error "ffv_blit: a row's code is a byte, half its place"
%endif

; ffv_olmake - outline AL's runs into [ffv_ol]: 0 to 3 the roll frames' at each
; shift, then each blur frame's four. Two bytes a run, where the code is and how
; many rows, ended by none. Clobbers everything but DS
FV_OLSZ     equ 34              ; sixteen runs and the end
FV_OLN      equ 4 + 4 * FFB_NBLUR
ffv_olmake:
    push ds
    pop es
    xor ah, ah
    mov bx, ax
    mov cl, FV_OLSZ
    mul cl
    mov di, ax
    add di, ffv_ol              ; ES:DI = the runs
    mov dl, FV_RH               ; DL = the rows, BP = the mask's segment
    mov bp, [ffv_ball0]
    sub bx, 4
    jae .blur
    add bx, 4
    mov ax, FV_RSZ
    mul bl
    add ax, FV_MASK
    jmp short .m
.blur:
    mov bp, [ffv_ball1]
    push dx
    mov ax, 2 * FV_BSZ
    mul bx
    pop dx
    add ax, [ffv_bluro]
    mov dl, FV_BH
.m:
    mov si, ax
    mov dh, 0FFh                ; DH = the last row's code (none)
.r:
    push ds
    mov ds, bp
    xor bx, bx                  ; BX = the row's three words: 0 m, 1 o, 2 k
    shl bl, 1
    shl bl, 1
    lodsw
    or ax, ax
    jz .o0
    inc ax
    jnz .n0
    inc bx
.o0:
    inc bx
.n0:
    shl bl, 1
    shl bl, 1
    lodsw
    or ax, ax
    jz .o1
    inc ax
    jnz .n1
    inc bx
.o1:
    inc bx
.n1:
    shl bl, 1
    shl bl, 1
    lodsw
    or ax, ax
    jz .o2
    inc ax
    jnz .n2
    inc bx
.o2:
    inc bx
.n2:
    pop ds
    mov al, [bx + ffv_olk]
    cmp al, dh
    je .more
    mov dh, al
    mov ah, 1
    stosw
    jmp short .rn
.more:
    inc byte [di - 1]
.rn:
    dec dl
    jnz .r
    xor ax, ax
    stosw
    ret

    FFCOV_CODE

; -----------------------------------------------------------------------------
; FFV_BALLW - the boxes, upper one first, each written ONCE; then the rows
; left for after the sync that FFV_FLIP did not write
; -----------------------------------------------------------------------------
ffv_v_ballw:
    FF_VERB_IN
    cld
..@ffv_t_boxw0:
    cmp byte [ffv_nowed], 0     ; what is owed, top down, the ball in its place
    je .box                     ; (FLIPPER-SPEC 52, 105.6: three flippers' lines are
..@ffv_t_posew0:                ; 26k to 48k clocks, and a ball behind them was
    call ffv_posew              ; written after the beam had passed it)
..@ffv_t_posew1:
.box:
    call ffv_boxes
..@ffv_t_boxw1:
    call ffv_pend
    FF_VERB_OUT

; ffv_boxes - the ball's boxes to the ring, once. Clobbers everything but DS
ffv_boxes:
    xor cx, cx
    xchg cx, [ffv_nbox]
    mov di, ffv_bx0
.of:                            ; (CX of them, from DI)
    jcxz .x
.w:
    push cx
    push di
    call ffv_boxw
    pop di
    pop cx
    add di, BX_SIZE
    loop .w
.x:
    ret

; ffv_clear.s - CF = 0 when everything still owed to the glass - a sprite's box, from
; place DI of the list on, the display's rows - BEGINS BELOW the ball's boxes (there is
; one): none of it has a line in them (its box holds their new lines under it, so those
; go first), and the beam reaches the ball before any of it. By lines alone. Clobbers
; AX, BX, CX, DX, SI, DI
ffv_clear:
.s:
    cmp di, [ffv_gln]
    jae .disp
    mov bl, [ffv_gl + di]
    xor bh, bh
    inc di
    cmp byte [ffv_gowe + bx], 0
    je .s
    call ffv_recsi
    mov ax, [si + FFJF_Y]
    call .box
    jc .meets
    jmp short .s
.disp:
    cmp byte [ffv_dhad], 0      ; (a page that is kept back is not to come)
    jne .none
    cmp word [ffv_pp + FV_DOWE + 2], 0
    je .none
    mov ax, [ffv_pp + FV_DOWE]
    call .box
    jc .meets
.none:
    clc
    ret
.meets:
    stc
    ret
.box:                           ; first line AX (the view's first, if it is
    cmp ax, [ffv_vt]            ; above that) against each box's end: CF = 1
    jae .b0                     ; when it is not below them all
    mov ax, [ffv_vt]
.b0:
    mov si, ffv_bx0
    mov cx, [ffv_nbox]
.b:
    mov bx, [si + BX_Y]
    add bx, [si + BX_H]
    cmp ax, bx
    jb .meets
    add si, BX_SIZE
    loop .b
    clc
    ret

; -----------------------------------------------------------------------------
; ffv_boxw - the box at DI from its buffer into the ring (bz_boxw): a card
; row a turn through an unrolled block for its width, FV_RL lines of MOVSW;
; a row that crosses the ring's end goes by ffv_wrun. Clobbers everything
; but DS
; -----------------------------------------------------------------------------
%macro FV_BLOCK 1               ; %1 = the box's words a line
ffv_blk %+ %1:
 %assign %%n FV_RL
 %rep FV_RL
  %rep %1
    movsw
  %endrep
  %if FV_BW - 2 * %1
    add si, FV_BW - 2 * %1
  %endif
  %assign %%n %%n - 1
  %if %%n
    add di, bp                  ; the same bytes of the next bank
  %endif
 %endrep
    jmp ffv_boxw.next
%endmacro
ffv_boxw:
    push ds
    mov bx, [di + BX_W]
    mov cx, [di + BX_H]
%rep FV_LSH
    shr cx, 1                   ; CX = the card rows
%endrep
    jcxz .out
    mov ax, [di + BX_Y]
%rep FV_LSH
    shr ax, 1
%endrep
    push bx
    mov bx, FV_RB
    mul bx                      ; (row bytes x row, mod 64K: the ring divides it)
    pop bx
    add ax, [di + BX_X]
    add ax, FV_LEFT
    and ax, FV_RING - 1
    mov si, [di + BX_BUF]
    mov di, ax                  ; DI = the first row's place in bank 0
    mov es, [ffv_vseg]
    shl bx, 1
    mov dx, [ffv_blktab + bx - 4] ; DX = the block for this width
    mov bp, FV_RING
    sub bp, bx                  ; BP = a bank's step, and the last place a
.row:                           ; whole line starts at
    cmp di, bp
    ja .cross
    jmp dx                      ; STKBALANCE-OK: into this routine's own block
.next:
    sub di, (FV_RL - 1) * FV_RING - FV_RB ; the next row, bank 0
    sub di, bx
    dec cx
    jz .out
    and di, FV_RING - 1
    jmp short .row
.cross:                         ; this row crosses the ring's end
    push cx
    push dx
    push bp
    mov dx, di
    xor bp, bp
    mov ah, FV_RL
.cl:
    push dx
    mov cx, bx
    push ax
    call ffv_wrun
    pop ax
    pop dx
    add si, FV_BW
    sub si, bx
    add bp, FV_RING
    dec ah
    jnz .cl
    mov di, dx
    add di, FV_RB
    pop bp
    pop dx
    pop cx
    dec cx
    jz .out
    and di, FV_RING - 1
    jmp short .row
.out:
    pop ds
    ret
    FV_BLOCK 2
    FV_BLOCK 3
    FV_BLOCK 4
    FV_BLOCK 5
    FV_BLOCK 6

%include "ffhelp.inc"           ; THE HELP PAGES (FLIPPER-SPEC 66)

; --- data -----------------------------------------------------------------------
    align 2, db 0
ffv_flltab: dw ffv_fll2, ffv_fll3, ffv_fll4, ffv_fll5, ffv_fll6 ; ffv_fill's lines
ffv_blktab: dw ffv_blk2, ffv_blk3, ffv_blk4, ffv_blk5, ffv_blk6
; a row's code by its three words, two bits each: m 0, o 1, k 2 (one that is not
; here is laid as mmm)
%macro FV_OLK 1-*
 %rep %0
    db (%1 - ffv_ol0) / 2
  %rotate 1
 %endrep
%endmacro
ffv_olk:
    FV_OLK ffv_ol_mmm, ffv_ol_mmm, ffv_ol_mmk, ffv_ol_mmm, ffv_ol_mom, ffv_ol_mmm, ffv_ol_mok, ffv_ol_mmm
    FV_OLK ffv_ol_mmm, ffv_ol_mmm, ffv_ol_mkk, ffv_ol_mmm, ffv_ol_mmm, ffv_ol_mmm, ffv_ol_mmm, ffv_ol_mmm
    FV_OLK ffv_ol_omm, ffv_ol_omm, ffv_ol_omk, ffv_ol_mmm, ffv_ol_oom, ffv_ol_oom, ffv_ol_ook, ffv_ol_mmm
    FV_OLK ffv_ol_mmm, ffv_ol_mmm, ffv_ol_mmm, ffv_ol_mmm, ffv_ol_mmm, ffv_ol_mmm, ffv_ol_mmm, ffv_ol_mmm
    FV_OLK ffv_ol_kmm, ffv_ol_kmm, ffv_ol_kmk, ffv_ol_mmm, ffv_ol_kom, ffv_ol_kom, ffv_ol_kok, ffv_ol_mmm
    FV_OLK ffv_ol_mmm, ffv_ol_mmm, ffv_ol_kkk, ffv_ol_mmm
    align 2, db 0
; what the host reads back (tests/flipper/ffe1.py)
ffv_line:   dw 0                ; the top line asked for
ffv_top:    dw 0                ; the row the ring is reckoned from: the view's
ffv_new:    dw 0                ; ...and the next image's
ffv_nrow:   dw 0
ffv_vseg:   dw 0
ffv_img0:   dw 0
ffv_img1:   dw 0
ffv_nfl:    dw 0                ; the sprites the plate does not have
ffv_fseg:   dw 0                ; the flippers' poses' segment, and the past of
ffv_flend:  dw 0                ; their records; ffv_storep's answer's segment
ffv_sseg:   dw 0
    FFLO_VARS
ffv_pseg:   dw 0                ; the pose store's segment (FFL_POSE)
ffv_moodq:  db 0, 0             ; the CGA's mood owed to the sync: its pose + 1
ffv_look:   db 0                ; ...of the look last told
ffv_cset:   dw 0                ; the CGA's 3D8h and 3D9h owed to the sync (0: not)
ffv_split:  dw 0
ffv_tln:    dw 0                ; the table's lines on this card, and its rows
ffv_trw:    dw 0
ffv_ball0:  dw 0
ffv_ball1:  dw 0
ffv_bluro:  dw 0
ffv_vlo:    dw 0                ; THE ROWS THE RING HOLDS: the first, and the one
ffv_vhi:    dw 0                ; past the last (FLIPPER-SPEC 90)
ffv_nl0:    dw 0                ; [ffv_new]'s view: its first line, the one past
ffv_nl1:    dw 0                ; its last
ffv_wr:     dw 0                ; ffv_wrows: the next row, and those left
ffv_wn:     dw 0
ffv_fbud:   dw 0FFFFh           ; ffv_fresh: the counts it may take (0FFFFh: any)
ffv_fmiss:  db 0, 0             ; ...and a sprite was left for want of them
ffv_step:   dw 0                ; +1 entering at the foot, -1 at the top
ffv_pendr:  dw 0                ; rows left for after the sync: the first...
ffv_pendn:  dw 0                ; ...and how many
ffv_hline:  dw 0                ; the half-view's line (FLIPPER-SPEC 67)
ffv_hset:   db 0                ; ...the next FFV_FLIP shows it
ffv_bo:     dw 0                ; the second box: not before this count, nor...
ffv_bc:     dw 0                ; ...after this
ffv_b2:     db 0                ; the second box is being composed
ffv_crow:   dw 0FFFFh           ; the row the CRTC was last told
FV_DOWE     equ 0
ffv_pp:     dw 0, 0             ; the display's lines owed to the glass: the
                                ; first, the one past the last (0: none)
ffv_gi:     dw 0
ffv_fi:     dw 0
ffv_bdst:   db 0                ; ffv_bands: 1, into the picture
            db 0
ffv_bx:     dw 0                ; ...the box's first byte, its bytes a line, a
ffv_bw:     dw 0                ; band's
ffv_bw8:    dw 0
ffv_by:     dw 0                ; ...the box's first line, the end of what is written
ffv_bz:     dw 0
ffv_bl:     dw 0                ; ...and the first line to write
ffv_bp:     dw 0                ; ...and in the picture
ffv_bps:    dw 0
ffv_xb:     times FFJ_MAXFL dw 0 ; a flipper's spans (0: none)...
ffv_xn:     times FFJ_MAXFL db 0 ; ...and its bands
ffv_xf:     db 0                ; ffv_xfill: the flipper, the band...
ffv_xk:     db 0
ffv_xp:     dw 0100h            ; ...and the pair of poses, the lesser low
ffv_xm:     db 0, 0             ; ...then the outline
ffv_dbase:  dw 0                ; the pointed display's first card row's line
ffv_dpz:    dw 0
ffv_dsp:    times FV_DSPN dw 00FFh ; the bytes of each of its card rows that are owed
ffv_srec:   times FFJ_MAXSPR2 dw 0 ; by a sprite's number: its record, its box's
ffv_sy0:    times FFJ_MAXSPR2 dw 0 ; first line, the one past its last...
ffv_sy1:    times FFJ_MAXSPR2 dw 0
ffv_smt:    times FFJ_MAXSPR2 db 0 ; ...and whether it meets another's
    align 2, db 0
ffv_gln:    dw 0                ; the sprites owed to the glass: how many...
ffv_sle:    dw ffv_sl           ; ...and the end of those the picture is behind for
ffv_gl:     times 2 * FFJ_MAXSPR2 db 0
ffv_sl:     times 2 * FFJ_MAXSPR2 db 0
ffv_gin:    times FFJ_MAXSPR2 db 0 ; (a sprite is on the list)
ffv_sin:    times FFJ_MAXSPR2 db 0
ffv_wlo:    dw 0                ; the lines the ring holds, for ffv_glass
ffv_whi:    dw 0
ffv_fa:     dw 0
ffv_fb:     dw 0
ffv_drec:   dw 0, 0, 32, 0, 0, 0 ; the display as a box to write (FFJF_X, _W)
ffv_dfirst:     dw 0                ; the pointed display's first line
ffv_dlv:    db 0, 0             ; FFV_DLATE has had its go at the display shown
    FV_DDATA
ffv_pi:     dw 0
ffv_pr:     dw 0                ; the box's lines to move: first, past
ffv_ps:     dw 0
ffv_rx:     dw 0
ffv_rw:     dw 0
ffv_rn:     dw 0
ffv_fj:     times FV_FJSZ db 0  ; this card's FFC_FLIP
ffv_pose:   times FFJ_MAXSPR2 db 0FFh ; the pose the PICTURE holds of each sprite
ffv_poset:  times FFJ_MAXSPR2 db 0 ; ...the one asked for...
ffv_gp:     times FFJ_MAXSPR2 db 0 ; ...the one the glass shows...
ffv_gowe:   times FFJ_MAXSPR2 db 0 ; ...and whether the glass is owed it
ffv_nspr:   dw 0                ; sprites this card has
ffv_stale:  db 0                ; the picture is behind for some sprite
ffv_dhold:  db 0                ; images a page that changes over may still be kept off it
ffv_dold:   db 0                ; images that rows of the display shown have waited
ffv_dhad:   db 0                ; the display's rows have had their turn after this sync,
ffv_bask:   db 0                ; ...and how often the ball has been asked for
ffv_dmore:  db 0                ; ...rows of it are still to come from the engine
    align 2, db 0
ffv_nxt:    dw 0                ; the line of what is owed that the next of those is due at
ffv_dhv:    dw 0                ; ...the view's first line when it began
ffv_nowed:  db 0                ; lines are owed to the glass
    align 2, db 0
ffv_bx0:    times BX_SIZE db 0
ffv_bx1:    times BX_SIZE db 0
ffv_nbox:   dw 0
ffv_bx2:    times 2 * BX_SIZE db 0 ; the second pair (FFG_BOX2), and its count
ffv_nbox2:  dw 0
ffv_nboxa:  dw 0                ; (the first's, while the second is composed)
ffv_bs0:    dw ffv_bx0          ; the boxes and buffers FFV_BALLC composes into
ffv_bs1:    dw ffv_bx1
ffv_bp0:    dw ffv_buf0
ffv_bp1:    dw ffv_buf1
ffv_n:      times SP_SIZE db 0
ffv_o:      times SP_SIZE db 0
ffv_u:      times SP_SIZE db 0
ffv_vt:     dw 0                ; the view the box is clipped to: its lines
ffv_vb:     dw 0
ffv_ax:     dw 0
ffv_dy:     dw 0
ffv_sy:     dw 0                ; the sprite's own first line, and its lines
ffv_sh:     dw 0
ffv_osy:    dw 0
ffv_nfr:    dw 0
ffv_ofr:    dw 0
ffv_fbx:    dw 0                ; ffv_fill's box, line, lines left, place
ffv_fy:     dw 0
ffv_fh:     dw 0
ffv_fd:     dw 0
ffv_set:    db 0
ffv_r5now:  db 0FFh
ffv_ega:    db 0                ; (the CGA's module on an EGA)
ffv_old:    db 0
ffv_r0:     db 0
ffv_nv:     db 0
ffv_nsh:    db 0
ffv_osh:    db 0
    align 2, db 0
    FFCOV_VARS
ffv_buf0:   times FV_BW * FV_BL db 0
ffv_buf1:   times FV_BW * FV_BL db 0
ffv_buf2:   times FV_BW * FV_BL db 0
ffv_buf3:   times FV_BW * FV_BL db 0
    align 16, db 0              ; (a segment is laid over it: ffhelp.inc)
ffv_xt:     times FV_XPOOL db 0 ; the flippers' spans
ffv_ol:     times FV_OLN * FV_OLSZ db 0 ; the frames' outlines
    align 16, db 0
    FFCOV_MAP                   ; (last: the cover's fine map, 0 on the disk)
ffv_end:
