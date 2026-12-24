; =============================================================================
; os8088 - apps/flipper/ffdmd.inc - Floppy Flipper's LED DISPLAY, as SOURCE
; (docs/plans/completed/FLOPPY-FLIPPER-PLAN.md section 11; probe P6,
; docs/reports/FLIPPER-PROBE-P6-2026-12-22.md). tools/ffdmd.py is its host
; half and the authority on the clip blob's layout; tests/ffprobe/ffp3.asm
; is a caller to copy from.
;
; 64 x 24 dots, 2 bits a dot (0 off, 1 dim, 2 mid, 3 bright), in ONE canvas
; of 384 bytes - 16 a row, a byte's leftmost dot in its top two bits. One
; clip stream serves every card. There are two such canvases: the TEXT layer
; the canvas calls draw on, and the CLIP layer a clip decodes into; the one
; shown is [fd_src]. A change marks its row dirty and widens the row's SPAN
; (its first and last changed canvas byte); fd_write expands dirty spans
; into the card's own bytes, through tables, as far as the caller's budget
; goes, and carries the rest to the next frame.
;
; THE MODULE CALLS NO KERNEL SLOT, writes nothing through CS (its jump
; tables are READ through CS, which kern_mega allows), runs no made code and
; adds to no segment. It assumes DS = the segment it is assembled in, and
; DF clear is its own business (it sets it).
;
; THE INCLUDING FILE
;   %define fd_bss <address>    FD_BSS (2,271) bytes of its own storage, any
;                               value: fd_init sets what matters
;   %define FD_VGA / FD_CGA / FD_HERC   the cards' writers it wants
;   [%define FD_NOLISTS]        without the Video Player's lists (510 bytes;
;                               the blob packed `--codec raw`)
;   [%define FD_TWO]            TWO GLASS DISPLAYS of the one canvas, each
;                               with its own dirty rows (FLIPPER-SPEC 55):
;                               the one above is the display SHOWN; the
;                               OTHER always holds the text layer, has its
;                               rows marked by every text call, is pointed at
;                               by fd_point2 and written by fd_write2 - a row
;                               at a time, by the card's own writer, for the
;                               time a frame has to spare. fd_swap changes
;                               which is which when the view changes display
;   [%define FD_TABS <address>] 1,024 bytes on a 256 line for the two tables,
;                               which are then no part of FD_BSS (nor the 255
;                               that finding such a line takes)
;   [%define FD_STEPPED]        THE INCLUDER HAS THE CLIPS' CLOCK: it calls
;                               fd_next itself, never past a clip's last frame
;                               ([fd_left]), and draws by fd_textd, fd_smalld
;                               and fd_bar. Left out: fd_tick and its clock,
;                               FDP_*, fd_clear, fd_text, fd_setrow, fd_xline,
;                               [fd_wn], [fd_mode]
;   %include "flipper/ffdmd.inc"     BEFORE its first use: fd_tcv and the
;                               other storage names are macros
; once:              call fd_init
;                    mov al, FDM_ALL / FDM_ALT / FDM_ONE
;                    call fd_vga_mode / fd_cga_mode / fd_herc_mode
;                    [fd_gfps] = the game's frames a second (35, 30, 25)
;                    [fd_blob] = offset, segment of the clip blob
; whenever the display's place on the destination moves:
;                    AX = offset, DX = segment of its first byte,
;                    BX = bytes from a dot row to the next,
;                    CX = bytes from a line of a dot row to the line under it
;                    call fd_point
; each displayed game frame:
;                    call fd_tick        ; a clip's next frame, when due:
;                                        ; AL = frames decoded, ZF when none
;                    mov ax, <budget>    ; FD_ALL: everything; 0: nothing
;                    call fd_write       ; dirty spans, top down, to budget
; and when it likes: fd_clear, fd_text, fd_textd, fd_bigc and fd_smalld (a
;                    line in the middle), fd_bar, fd_setrow (the
;                    text layer); fd_start, fd_stop (a clip); fd_repaint
;                    (the display has scrolled into view: every row dirty).
;
; WHAT A CARD'S BYTES ARE (a canvas byte is four dots and always TWO
; destination bytes a line; a display's x is a multiple of 8 pixels):
;   VGA   unchained 256 colours: a dot is two pixels, so two PLANES of one
;         address. A span is written twice, under map masks 03h and 0Ch;
;         shades are DAC entries 80, 85, 90 and 95. FDM_ALL then copies the
;         line to the one under it through the latches (write mode 1).
;         FDM_ALT writes the first line of each two and never the second.
;         fd_point: VRAM, BX 160, CX 80.
;   CGA   320x200x4: a dot is two pixels, a nibble. Dim is ONE red pixel of
;         the two, on alternate sides on the dot's two lines; mid is red,
;         bright white (set 1 with bit 2: cyan, red, white). FDM_ALT writes
;         the first line only. Into the RAM image BX 160, CX 80; straight
;         onto a plain interleaved screen BX 80, CX 2000h (the display's
;         first line an even one).
;   Hercules  a world pixel is two, so a dot is a nibble too, and a dot row
;         is THREE lines (72 in all; the art's 48 world lines are 74.9).
;         Brightness is dot SIZE: bright fills the nibble, mid is its middle
;         two pixels, dim the middle two on ONE line. FDM_ALL writes three
;         lines, FDM_ALT the first two, FDM_ONE the first alone (dim there
;         is one pixel). Into a RAM image BX 240, CX 80.
; A line a mode never writes is never touched: the table's art holds it
; black, and a caller changing mode clears it.
;
; THE ROW VECTOR. fd_write hands each row it takes to [fd_wvec], which a
; mode sets to the card's row writer ([fd_rowv] keeps a copy). A caller that
; has more to do with a row puts its OWN routine there, calls [fd_rowv] from
; it and then does its part: on the 6845 cards the engine copies the span
; from the RAM image into the ring, or - writing straight into the ring -
; splits a span that crosses the ring's end into two calls; on any card it
; learns here that a row under the ball's box was written. fd_write's
; header has the registers. fd_xline writes ONE line of a span at an address
; of the caller's, for the Hercules ring (a dot row's three lines are in
; three banks) and for the dots under the ball's box.
;
; MEASURED (P6; MartyPC, 4.77 MHz clocks; the VGA's are FLOORS - no ISA wait
; states are charged there). fd_write is about a + b a row + c a canvas byte:
;                              a      b      c    the whole display
;   CGA, onto the screen, ALL  1.4k   720    170     84k
;   CGA, onto the screen, ALT  1.3k   570     86     48k
;   Hercules, into RAM, ALL    1.4k   880    218    110k  (the displays were
;   Hercules, into RAM, ALT    1.3k   730    145     78k   timed through a
;   Hercules, into RAM, ONE    1.3k   560     73     46k   vector of the
;   VGA, ALL                   1.4k  1110    181     97k   probe's own: 160
;   VGA, ALT                   1.4k   935    146     80k   a row more)
; A clip frame's decode is about 1.9k + 370 a row + 17 a span byte RAW and
; 2.3k + 250 a row + 0.93 x the Video Player's own figures LISTED: 7.9k
; mean, 17k worst over P6's ten clips. A game frame with nothing due is 450
; (fd_tick 210, an empty fd_write 240). A pair of characters is 2.5k to
; draw; fd_clear and two lines of ten are 32k.
;
; PORTED, not written (docs/plans/completed/FLOPPY-FLIPPER-REUSE.md section 8):
;   fd_nmap   apps/video/vdec.inc vd_nmap (SPEC.md 98.1.3.2.4), the Video
;             Player's decoder, at its MINIMAL size: the list map, the six
;             poke lists and SLICE and RUN, each with its skip segments and
;             its absolute ones, AH = 0 held, the map in DX and then on the
;             stack. Its measured figures (VIDEO-PLAN 2.2, CGA 5150,
;             clocks): P1 49.6, P2 65.2, P3 89.1, P4 104.8, P6 146.1, a
;             16-byte slice 372, a 16-byte run 309, a skip segment's set-up
;             about 215, a frame's ten heads 1,214. HELD: P6 fitted this
;             port's lists at 0.93 of those figures (it writes RAM, they
;             wrote CGA memory). CHANGED, each on a measurement or because
;             the canvas is 384 bytes: no SLICEL or RUNL (the encoder cuts a
;             change at 248), no in-place-XMS yield (VD_YCK), no C160
;             doubling, no parity pads - and a round of ONE (FD_U) where
;             vd_native's is eight: a segment here holds a few entries, so
;             the Duff entry it saves a `loop` on costs as much as it saves.
;             P6 measured rounds of 1, 4 and 8 at 7,936, 7,994 and 7,956
;             clocks a frame and 510, 1,022 and 1,416 bytes.
;   changed cells only   WireBall's wv_hud (apps/wireball/wbvideo.inc:624):
;             fd_textd compares before it draws; fd_write counts the dirty
;             rows and stops at the last.
;   the latch copy   apps/1942/video.inc n_restore (:643): 4105h, map mask
;             0Fh, REP MOVSB, 4005h.
; NEW, with no ancestor in the tree: the table expander (fd_x16), the row
; and span book-keeping, the player's clock, the budget and the RAW record.
; =============================================================================

%ifndef FD_U
%define FD_U 1                  ; a poke list's round: 1, 2, 4 or 8 (P6: 510,
%endif                          ; -, 1,022 and 1,416 bytes, and the same clocks)

FD_ROWS     equ 24
FD_ROWB     equ 16              ; canvas bytes a row
FD_CANVAS   equ FD_ROWS * FD_ROWB
FD_ROWC     equ 8               ; fd_write's budget: what a row costs, in bytes
FD_ALL      equ FD_CANVAS + FD_ROWS * FD_ROWC   ; ...and the whole display

FDM_ALL     equ 0               ; every line of a dot row
FDM_ALT     equ 1               ; "every other line": the second left dark
FDM_ONE     equ 2               ; Hercules: one line in three

FDP_HOLD    equ 1               ; fd_start: the last frame stays when it ends
FDP_LOOP    equ 2               ; ...or it starts again

FDF_RAW     equ 1               ; a frame record's flags

; --- the storage the includer gives ----------------------------------------------
%define fd_tcv   (fd_bss)               ; 384: the text layer
%define fd_ccv   (fd_bss + 384)         ; 384: the clip layer
%define fd_span  (fd_bss + 768)         ; 24 x (first, last): 16, FFh is clean
%define fd_rdst  (fd_bss + 816)         ; 24 words: each row on the destination
%define fd_dbl   (fd_bss + 864)         ; 32 words: a glyph row, widened
%define fd_dbl4  (fd_bss + 928)         ; ...and 4 bits along
%ifdef FD_TABS
%define fd_tabs  (FD_TABS - 255)        ; (the includer's 1,024, on a 256 line)
FD_BSS1     equ 992
%else
%define fd_tabs  (fd_bss + 992)         ; two tables of 512, on a 256 line
FD_BSS1     equ 992 + 1024 + 255
%endif
%ifdef FD_TWO
%define fd_span2 (fd_bss + FD_BSS1)             ; the other display's spans...
%define fd_rdst2 (fd_span2 + 48)                ; ...and its rows' addresses
FD_BSS      equ FD_BSS1 + 96
%else
FD_BSS      equ FD_BSS1
%endif

; --- what the caller sets ----------------------------------------------------------
fd_blob:    dw 0, 0             ; the clip blob: offset, segment
fd_gfps:    db 30               ; the game's frames a second
            db 0
fd_wvec:    dw fd_ret           ; what fd_write calls a row (the card's row
                                ; writer, [fd_rowv], unless the caller wraps it)
; --- what the caller may read ------------------------------------------------------
fd_play:    db 0                ; 0 no clip, 1 playing, 2 held on its last frame
fd_nd:      db 0                ; dirty rows
%ifndef FD_STEPPED
fd_mode:    db 0                ; FDM_*
%endif
%ifndef FD_STEPPED
fd_wn:      dw 0                ; rows the last fd_write wrote
%endif
fd_rowv:    dw fd_ret           ; the card's row writer, as the mode set it
fd_dst:     dw 0, 0             ; the display's first byte (fd_point)
fd_ls:      dw 80               ; from a line of a dot row to its next
fd_src:     dw 0                ; the layer shown: fd_tcv or fd_ccv
; --- its own -----------------------------------------------------------------------
fd_ptr:     dw 0                ; the next frame record...
fd_pseg:    dw 0                ; ...and the blob's segment again (LDS)
fd_c0:      dw 0                ; the clip's first record
fd_cn:      dw 0                ; its frames
fd_left:    dw 0                ; frames not yet shown
fd_tmask:   dw 0                ; a shade, as a mask
%ifndef FD_STEPPED
fd_cfps:    db 0                ; the clip's frames a second
fd_acc:     db 0                ; the clock: game frames x clip rate, mod
fd_pflags:  db 0                ; FDP_*
%endif
fd_cur:     db 0                ; the row fd_write starts at
fd_nd0:     db 0                ; dirty rows as its call began
fd_skip:    db 0                ; the first group a call left waiting (FD_GROUPS)
%ifdef FD_WHOLE2
fd_min:     dw 0                ; the least a waiting group of the display shown takes,
fd_min2:    dw 0                ; ...of the other's, and how many rows waited
fd_nm2:     db 0                ; when that was looked at
fd_nm:      db 0
%endif
fd_starve:  db 0                ; calls in a row that wrote nothing (FD_GROUPS)
fd_nof:     db 0                ; the caller's: 1 - this call may not run over
                                ; its budget, so no group that has waited is
                                ; forced in it, and it is not counted hungry
fd_nl:      db 1                ; lines a dot row is written on
fd_pg:      db 0, 0, 0          ; each line's table: its page
fd_cnt:     db 0
fd_tlo:     db 0
fd_thi:     db 0
fd_bl:      dw 0                ; the budget the last fd_write left
%ifdef FD_TWO
fd_seg2:    dw 0                ; the other display: its segment (fd_point2)...
fd_nd2:     db 0                ; ...its dirty rows...
fd_cur2:    db 0                ; ...and the row fd_write2 starts at
%endif
fd_bfrom:   db 0xFF             ; fd_bigc: where its pairs lie
fd_half:    db 0                ; fd_smalld: the line stands half a cell on
            db ' '              ; (the character before the first)
fd_line:    times FD_ROWB db 0  ; a line of characters in its place
fd_smask:   db 0x00, 0x55, 0xAA, 0xFF
fd_lm:      db 0xFF, 0x3F, 0x0F, 0x03   ; a bar's first byte, by x and 3
fd_rm:      db 0xC0, 0xF0, 0xFC, 0xFF   ; ...and its last
            align 2, db 0

; =============================================================================
; fd_init - both layers black, nothing dirty, no clip, the text layer shown.
; Clobbers AX, BX, CX, DX, DI
; =============================================================================
%ifmacro FFV_ONCE 0
    FFV_ONCE
%endif
fd_init:
    push es
    push ds
    pop es
    cld
    mov di, fd_tcv
    mov cx, FD_CANVAS           ; both layers
    xor ax, ax
    rep stosw
    mov ax, 0xFF10              ; (DI = fd_span) every row clean
    mov cx, FD_ROWS
    rep stosw
    mov word [fd_src], fd_tcv
    mov [fd_nd], cl
    mov [fd_cur], cl
    mov [fd_play], cl
    mov di, fd_dbl              ; a glyph row's five bits (x 2, as fd_font
    xor bx, bx                  ; holds them) -> ten, at the word's top
.g:
    mov dl, bl
    shl dl, 1
    shl dl, 1                   ; (BL is the row x 2: bit 5 to bit 7)
    xor ax, ax
    mov cx, 5
.b:
    shl ax, 1
    shl ax, 1
    shl dl, 1
    jnc .z
    or al, 3
.z:
    loop .b
    mov cl, 6
    shl ax, cl
    mov [bx + di], ax
    mov cl, 4
    shr ax, cl
    mov [bx + di + 64], ax
    inc bx
    inc bx
    cmp bl, 64
    jb .g
    pop es
%ifdef FD_TWO
    jmp fd_repaint2             ; (the other display holds nothing of ours yet)
%endif
%ifmacro FFV_STAY 0
    FFV_STAY
%endif
fd_ret:
    ret

; -----------------------------------------------------------------------------
; fd_point - where the display is written: AX = the offset and DX = the
; segment of its first byte, BX = bytes from a dot row to the next, CX = from
; a line of a dot row to the line under it. Call it whenever that moves (the
; rows' addresses are worked out here, once, and not a row a frame).
; Clobbers AX, CX
; -----------------------------------------------------------------------------
fd_point:
    mov [fd_dst], ax
    mov [fd_dst + 2], dx
    mov [fd_ls], cx
    push di
    mov di, fd_rdst
    mov cx, FD_ROWS
.l:
    mov [di], ax
    add ax, bx
    inc di
    inc di
    loop .l
    pop di
    ret

%ifdef FD_TWO
; fd_point2 - the same for THE OTHER display: AX = the offset and DX = the
; segment of its first byte, BX = bytes from a dot row to the next (a line of
; a dot row to the line under it is [fd_ls], as the display shown has it).
; Clobbers AX, CX
fd_point2:
    mov [fd_seg2], dx
    push di
    mov di, fd_rdst2
    mov cx, FD_ROWS
.l:
    mov [di], ax
    add ax, bx
    inc di
    inc di
    loop .l
    pop di
    ret
%endif

; -----------------------------------------------------------------------------
; fd_mark - rows DH.. (CH of them), canvas bytes DL..CL, are dirty - unless a
; clip is showing, when the text layer is not. With FD_TWO the other display
; holds the text layer always, so its rows are marked whatever is showing.
; Clobbers CH (AX and DI too with FD_TWO: every caller ends on it)
; -----------------------------------------------------------------------------
fd_mark:
    push bx
%ifdef FD_TWO
    push cx
    mov bx, fd_span2
    mov di, fd_nd2
    call .tab
    pop cx
%endif
    cmp word [fd_src], fd_tcv
    jne .r
%ifdef FD_TWO
    mov bx, fd_span
    mov di, fd_nd
    call .tab
.r:
    pop bx
    ret
.tab:                           ; the table at BX, its count of dirty rows [DI]
    mov al, dh
    xor ah, ah
    shl ax, 1
    add bx, ax
.l:
    cmp byte [bx + 1], 0xFF
    jne .was
    mov [bx], dl                ; a clean row: the span as it comes
    mov [bx + 1], cl
    inc byte [di]
    jmp short .b
.was:
    cmp dl, [bx]
    jae .a
    mov [bx], dl
.a:
    cmp cl, [bx + 1]
    jle .b                      ; (signed: clean is -1)
    mov [bx + 1], cl
.b:
    inc bx
    inc bx
    dec ch
    jnz .l
    ret
%else
    mov bl, dh
    xor bh, bh
    shl bx, 1
    add bx, fd_span
.l:
    cmp byte [bx + 1], 0xFF
    jne .was
    mov [bx], dl                ; a clean row: the span as it comes
    mov [bx + 1], cl
    inc byte [fd_nd]
    jmp short .b
.was:
    cmp dl, [bx]
    jae .a
    mov [bx], dl
.a:
    cmp cl, [bx + 1]
    jle .b                      ; (signed: clean is -1)
    mov [bx + 1], cl
.b:
    inc bx
    inc bx
    dec ch
    jnz .l
.r:
    pop bx
    ret
%endif

%ifdef FD_TWO
; -----------------------------------------------------------------------------
; fd_repaint2 - every row of THE OTHER display dirty, whole: it holds
; nothing of the text layer that can be relied on (the launch; a way of
; writing lines changed; it showed a clip and is no longer the one shown).
; Clobbers AX, CX, DI
; -----------------------------------------------------------------------------
fd_repaint2:
    push es
    push ds
    pop es
    cld
    mov di, fd_span2
    mov ax, 0x0F00              ; bytes 0..15
    mov cx, FD_ROWS
    rep stosw
    pop es
    mov byte [fd_nd2], FD_ROWS
    mov [fd_cur2], cl
    ret

; -----------------------------------------------------------------------------
; fd_swap - THE VIEW HAS CHANGED DISPLAY: the display shown and the other
; change places - their dirty rows with them, so the one the view comes to is
; written only where it is behind, and it is behind nowhere when fd_write2
; has had its time. The caller then points at both again (fd_point,
; fd_point2). WHILE A CLIP SHOWS the one that comes into view holds the text
; and wants the clip, and the one that leaves holds the clip and wants the
; text: every row of both. Clobbers AX, CX, SI, DI
; -----------------------------------------------------------------------------
fd_swap:
    cmp word [fd_src], fd_tcv
    je .x
    call fd_repaint
    jmp fd_repaint2
.x:
    mov si, fd_span
    mov di, fd_span2
    mov cx, FD_ROWS
.l:
    mov ax, [si]
    xchg ax, [di]
    mov [si], ax
    inc si
    inc si
    inc di
    inc di
    loop .l
    mov al, [fd_nd]
    xchg al, [fd_nd2]
    mov [fd_nd], al
    mov [fd_cur], cl            ; (both begin at the top again)
    mov [fd_cur2], cl
    mov [fd_starve], cl
%ifdef FD_WHOLE2
    mov [fd_min], cx            ; (what waits is not what it was: looked at anew)
    mov [fd_min2], cx
%endif
    ret
%endif

; -----------------------------------------------------------------------------
; fd_repaint - every row dirty, whole: the display has scrolled into view,
; or what is shown has changed layer. fd_write then spreads it by its budget.
; Clobbers AX, CX, DI
; -----------------------------------------------------------------------------
fd_repaint:
    push es
    push ds
    pop es
    cld
    mov di, fd_span
    mov ax, 0x0F00              ; bytes 0..15
    mov cx, FD_ROWS
    rep stosw
    pop es
    mov byte [fd_nd], FD_ROWS
    mov [fd_cur], cl
    ret

%ifndef FD_STEPPED
; -----------------------------------------------------------------------------
; fd_clear - the text layer black. Clobbers AX, CX, DX, DI
; -----------------------------------------------------------------------------
fd_clear:
    push es
    push ds
    pop es
    cld
    mov di, fd_tcv
    mov cx, FD_CANVAS / 2
    xor ax, ax
    rep stosw
    pop es
    cmp word [fd_src], fd_tcv
    je fd_repaint
    ret

; -----------------------------------------------------------------------------
; fd_setrow - AL = a dot row, SI = its 16 canvas bytes. Clobbers AX, CX, DX,
; SI, DI
; -----------------------------------------------------------------------------
fd_setrow:
    push es
    push ds
    pop es
    cld
    mov dh, al
    xor ah, ah
    mov cl, 4
    shl ax, cl
    add ax, fd_tcv
    mov di, ax
    mov cx, FD_ROWB / 2
    rep movsw
    pop es
    xor dl, dl
    mov cx, 1 * 256 + 15
    jmp fd_mark
%endif

; -----------------------------------------------------------------------------
; fd_bar - a bar of one shade on the text layer: DL = its first dot (0..63),
; DH = its top row, CL = its dots across (1..), CH = its rows (1..),
; AL = the shade (0 erases). Clobbers AX, BX, CX, DX, DI
; -----------------------------------------------------------------------------
fd_bar:
    push es
    push ds
    pop es
    cld
    mov bl, al
    and bx, 3
    mov al, [bx + fd_smask]
    mov [fd_tmask], al
    mov bl, dl
    and bx, 3
    mov ah, [bx + fd_lm]        ; AH = the first byte's dots
    add cl, dl
    dec cl                      ; CL = the last dot
    mov bl, cl
    and bx, 3
    mov al, [bx + fd_rm]        ; AL = the last byte's
    shr dl, 1
    shr dl, 1                   ; DL = the first canvas byte
    shr cl, 1
    shr cl, 1                   ; CL = the last
    push cx
    push dx
    mov bl, dh
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add bl, dl
    add bx, fd_tcv              ; BX = the bar's first byte
    sub cl, dl                  ; CL = bytes after the first
    mov dh, [fd_tmask]
    jnz .row
    and ah, al                  ; one byte holds it all
.row:
    mov di, bx
    mov dl, ah
    call .put
    or cl, cl
    jz .next
    push cx
    xor ch, ch
    dec cx
    mov dl, al
    mov al, dh
    rep stosb                   ; the bytes between
    mov al, dl
    pop cx
    call .put
.next:
    add bx, FD_ROWB
    dec ch
    jnz .row
    pop dx
    pop cx
    pop es
    jmp fd_mark
.put:                           ; the shade into [DI] under DL
    push ax
    mov al, dl
    not al
    and al, [di]
    and dl, dh
    or al, dl
    stosb
    pop ax
    ret

; -----------------------------------------------------------------------------
; fd_text - SI = text, 0 ends it (' '..'Z'; lower case is folded), DL = the
; canvas byte it starts at (0..13: the dot column is 4 x DL), DH = its top
; row (0..17), AL = its shade (1..3). Characters are 5 x 7 on a pitch of 6
; and drawn in PAIRS - twelve dots, three canvas bytes exactly, stored whole
; with their ground, so nothing is read back and nothing is written twice.
; Ten characters fill a line (dots 0..59 at DL = 0); an odd one out is drawn
; with a space. Clobbers AX, BX, CX, DX, SI, DI
; fd_textd - the same, and DI = the caller's copy of what this text last
; was (as long as the text, rounded up to pairs): only a pair that differs
; is drawn, and the copy is brought up to date. A score's digits.
; -----------------------------------------------------------------------------
%ifndef FD_STEPPED
fd_text:
    xor di, di
%endif
fd_textd:
    push es
    push bp
    push ds
    pop es
    cld
    mov bl, al
    and bx, 3
    mov al, [bx + fd_smask]
    mov ah, al
    mov [fd_tmask], ax
    mov byte [fd_tlo], 0xFF
.pair:
    cmp dl, FD_ROWB - 3
    ja .end
    lodsb
    or al, al
    jz .end
    mov ah, [si]
    or ah, ah
    jnz .two
    mov ah, ' '
    dec si                      ; (the 0 again, next time round)
.two:
    inc si
%ifndef FD_STEPPED
    or di, di
    jz .draw
%endif
    cmp ax, [di]
    lea di, [di + 2]
    je .next
    mov [di - 2], ax
.draw:
    cmp dl, [fd_tlo]
    jae .ext
    mov [fd_tlo], dl
.ext:
    mov [fd_thi], dl
    push si
    push di
    push dx
    call fd_pair
    pop dx
    pop di
    pop si
.next:
    add dl, 3
    jmp short .pair
.end:
    pop bp
    pop es
    mov dl, [fd_tlo]
    cmp dl, 0xFF
    je .r                       ; nothing was drawn
    mov cl, [fd_thi]
    add cl, 2
    mov ch, 7
    jmp fd_mark
.r:
    ret

; fd_pair - AL, AH = two characters, to canvas byte DL of row DH on the text
; layer; ES = DS. About 180 clocks a row of the pair
fd_pair:
    push ax
    call fd_glyph
    mov si, bx                  ; SI = the first's rows
    pop ax
    mov al, ah
    call fd_glyph
    sub bx, si
    mov bp, bx                  ; [DS:BP + SI] = the second's
    mov al, dh
    xor ah, ah
    mov cl, 4
    shl ax, cl
    or al, dl
    add ax, fd_tcv
    mov di, ax
    mov cx, [fd_tmask]
    mov byte [fd_cnt], 7
    xor bh, bh
.row:
    mov bl, [si]
    mov ax, [bx + fd_dbl]       ; AH = byte 0, AL = byte 1's top nibble
    mov bl, [ds:bp + si]
    mov dx, [bx + fd_dbl4]      ; DH = byte 1's low nibble, DL = byte 2
    or al, dh
    and ax, cx
    and dl, cl
    xchg al, ah
    stosw
    mov al, dl
    stosb
    add di, FD_ROWB - 3
    inc si
    dec byte [fd_cnt]
    jnz .row
    ret

; fd_glyph - AL = a character -> BX = its seven rows
fd_glyph:
    cmp al, 'a'
    jb .u
    sub al, 32
.u:
    sub al, 32
    cmp al, FD_NGLYPH
    jb .ok
    xor al, al
.ok:
    xor ah, ah
    mov bx, ax
    shl bx, 1
    shl bx, 1
    shl bx, 1
    sub bx, ax
    add bx, fd_font
    ret

; -----------------------------------------------------------------------------
; A LINE IN THE MIDDLE, BY ITS DOTS (FLIPPER-SPEC 107). fd_bigc and fd_smalld are given
; a line's characters wherever they stand among blanks: the blanks round them are taken
; off and what is left stands as many dots from one side as from the other, or one less
; on the left (a line of the big letters: one more). A blank that is to keep its place
; at an end is '_', which has no dots. n big letters are 6n - 1 dots, n small 4n - 1.
; What the line last was is the caller's; a small one says too how that lay.
; -----------------------------------------------------------------------------
; fd_trim - SI = CX characters -> SI = the first that is no blank, CX = how many from
; there to the last (0: none). ES = DS. Clobbers AL
fd_trim:
    push di
    mov di, si
    add si, cx
    mov al, ' '
    repe scasb
    je .none
    dec di
    xchg si, di                 ; SI = the first, DI = past the end
    dec di
    inc cx                      ; (back to the first, which stops it)
    std
    repe scasb
    cld
    lea cx, [di + 2]
    sub cx, si
.none:                          ; (CX = 0)
    pop di
    ret

; fd_place - SI = CX characters, BX = the first cell they take: into fd_line, blanks
; round them. ES = DS. Clobbers AX, CX, SI, DI
fd_place:
    push cx
    mov di, fd_line
    mov ax, '  '
    mov cx, FD_ROWB / 2
    rep stosw
    pop cx
    lea di, [bx + fd_line]
    rep movsb
    ret

; fd_bigc - A LINE OF THE BIG FONT, ten characters at most: SI = FD_ROWB of them, DH =
; its top row, AL = its shade, DI = what it last was (10 bytes, as fd_textd has it).
; Pairs of letters begin on a canvas byte, so there are two places for them: from byte 0
; an odd number of letters comes to the middle, from byte 2 an even one, by whole
; letters both. (Ten, from byte 1, are a dot and a half off: a score over 9,999,999.)
; From one place to the other all of them are drawn. ES = DS. Clobbers AX, BX,
; CX, DX, SI, DI
fd_bigc:
    push ax
    mov cx, FD_ROWB
    call fd_trim
    xor dl, dl                  ; CX = how many: DL = the byte their pairs begin at
    test cl, 1
    jnz .r
    mov dl, 2
    cmp cl, 10
    jne .r
    dec dx
.r:
    mov al, dl
    xchg al, [fd_bfrom]
    cmp al, dl
    je .same
    push cx
    push di                     ; every pair is drawn, over what stood there...
    cmp al, 1
    je .dark
    or dl, dl
    jz .all
    cmp word [di], '  '
    je .all
.dark:                          ; (...but of nine letters and more an end would stand)
    push dx
    push si
    push di
    xor dl, dl
    mov cx, 7 * 256 + 64
    xor al, al
    call fd_bar
    pop di
    pop si
    pop dx
.all:
    mov ax, 0xFFFF
    mov cx, 5
    rep stosw
    pop di
    pop cx
    or dl, dl                   ; (...and from byte 2 to byte 0 the first lies clear of it)
    jnz .same
    mov word [di], '  '
.same:
    mov bl, 11                  ; the cells before it: (10 - n) / 2, or of an even
    cmp dl, 2                   ; number (8 - n) / 2
    jne .w
    mov bl, 9
.w:
    sub bl, cl
    shr bl, 1
    xor bh, bh
    push di
    call fd_place
    pop di
    mov byte [fd_line + 10], 0
    mov si, fd_line
    pop ax
    jmp fd_textd

; -----------------------------------------------------------------------------
; fd_smalld - A LINE OF THE SMALL FONT (3 x 5 on a pitch of 4: sixteen
; characters fill the display's 64 dots; FLIPPER-SPEC 29), in the middle. SI = its
; FD_ROWB characters (' '..'Z'), DH = its top row (0..19), AL = its shade (1..3),
; DI = the caller's copy of what the line last was (16 bytes, by cells): from the
; first character that differs to the last is drawn, and the copy is brought up to
; date. A character is ONE canvas byte a row, stored whole with its ground: nothing
; is read back and nothing is written twice (fd_pair's rule, without the
; pairing a 6-dot pitch needs). Ancestor: fd_textd above (WireBall's wv_hud
; rule: compare before drawing).
; AN ODD NUMBER OF THEM STANDS HALF A CELL ON: a byte is then the end of one
; character and the beginning of the next, stored whole all the same. A line that
; goes from even to odd or back has every cell it lay in drawn. ES = DS. Clobbers
; AX, BX, CX, DX, SI, DI
; -----------------------------------------------------------------------------
%macro FD_GL3 0                 ; AL = a character -> BX = its five rows. Clobbers AX
    sub al, ' '
    cmp al, FD_NGLYPH
    jb %%ok
    xor al, al
%%ok:
    xor ah, ah
    mov bx, ax
    shl bx, 1
    shl bx, 1
    add bx, ax
    add bx, fd_font3
%endmacro
fd_smalld:
    push bp
    push ax
    cld
    mov bp, di                  ; BP = the copy
    mov cx, FD_ROWB
    call fd_trim
    mov dl, cl                  ; DL = how many
    push si
    mov si, bp
    mov cx, FD_ROWB
    call fd_trim                ; ...and how the last lay
    mov al, cl
    xor al, dl
    test al, 1
    jz .as                      ; (even and even, or odd and odd)
    inc cx                      ; (an odd number lies in one cell more)
    and cl, 0xFE
    mov di, si
    mov al, 0xFF
    rep stosb
.as:
    pop si
    mov cl, dl
    xor ch, ch
    mov bx, FD_ROWB
    sub bx, cx
    shr bx, 1                   ; BX = the cells before it; CF = 1: half a one more
    sbb al, al
    mov [fd_half], al
    call fd_place
    mov si, fd_line             ; from the first cell that differs...
    mov di, bp
    mov cx, FD_ROWB
    repe cmpsb
    je .none
    lea bx, [si - fd_line - 1]  ; BX = that
    mov si, fd_line + FD_ROWB - 1
    lea di, [bp + FD_ROWB - 1]
    mov cx, FD_ROWB
    std
    repe cmpsb                  ; ...to the last: CX
    cld
    mov si, fd_line
    mov di, bp
%rep FD_ROWB / 2
    movsw
%endrep
    cmp byte [fd_half], 0
    je .last
    cmp cl, FD_ROWB - 1         ; (half a cell on, the next byte has some of it)
    je .last
    inc cx
.last:
    mov [fd_tlo], bl
    mov [fd_thi], cl
    mov dl, cl
    sub dl, bl
    inc dx                      ; DL = the bytes across to draw
    mov al, dh
    xor ah, ah
    mov cl, 4
    shl ax, cl
    add ax, bx
    add ax, fd_tcv
    mov di, ax                  ; DI = the first of them, SI = its character
    lea si, [bx + fd_line]
    pop ax
    mov bl, al
    and bx, 3
    mov ch, [bx + fd_smask]     ; CH = the shade, as a mask
    cmp byte [fd_half], 0
    jne .half
.c:
    lodsb
    FD_GL3
%assign fd_i 0
%rep 5
    mov al, [bx + fd_i]
    and al, ch
    mov [di + FD_ROWB * fd_i], al
 %assign fd_i fd_i + 1
%endrep
    inc di
    dec dl
    jnz .c
    jmp short .mark
.half:
    mov al, [si - 1]
    FD_GL3
.h:
    mov bp, bx                  ; the last dot of the one before, the first two of
    lodsb                       ; this one
    FD_GL3
%assign fd_i 0
%rep 5
    mov ah, [ds:bp + fd_i]
    mov al, [bx + fd_i]
    shl ax, cl
    and ah, ch
    mov [di + FD_ROWB * fd_i], ah
 %assign fd_i fd_i + 1
%endrep
    inc di
    dec dl
    jnz .h
.mark:
    pop bp
    mov dl, [fd_tlo]
    mov cl, [fd_thi]
    mov ch, 5
    jmp fd_mark
.none:                          ; nothing to draw
    pop ax
    pop bp
    ret

; =============================================================================
; THE PLAYER
; =============================================================================
; fd_start - AL = a clip's id, AH = FDP_* (0: when it ends, the text layer is
; shown again). The clip layer is cleared and shown; the first frame comes
; at the next fd_tick. CF = 1: no blob there, no such clip, or an empty one.
; Clobbers AX, BX, CX, DI
; -----------------------------------------------------------------------------
fd_start:
    push es
    les bx, [fd_blob]
    cmp word [es:bx], 'FD'
    jne .bad
    cmp al, [es:bx + 3]
    jae .bad
%ifndef FD_STEPPED
    mov [fd_pflags], ah
%endif
    xor ah, ah
    mov cl, 3
    shl ax, cl
    add bx, ax                  ; (the directory is 6 on)
    mov ax, [es:bx + 8]
    or ax, ax
    jz .bad
    mov [fd_cn], ax
    mov ax, [es:bx + 6]
    add ax, [fd_blob]
    mov [fd_c0], ax
%ifndef FD_STEPPED
    mov al, [es:bx + 10]
    mov [fd_cfps], al
%endif
    mov [fd_pseg], es
    pop es
    call fd_rewind
    mov word [fd_src], fd_ccv
    mov byte [fd_play], 1
    clc
    ret
.bad:
    pop es
    stc
    ret

; fd_rewind - the clip's first frame next, onto a black clip layer; every
; row dirty. Clobbers AX, CX, DI
fd_rewind:
    mov ax, [fd_c0]
    mov [fd_ptr], ax
    mov ax, [fd_cn]
    mov [fd_left], ax
%ifndef FD_STEPPED
    mov al, [fd_gfps]           ; due at the next tick
    sub al, [fd_cfps]
    jnc .a
    xor al, al
.a:
    mov [fd_acc], al
%endif
    push es
    push ds
    pop es
    cld
    mov di, fd_ccv
    mov cx, FD_CANVAS / 2
    xor ax, ax
    rep stosw
    pop es
    jmp fd_repaint

; -----------------------------------------------------------------------------
; fd_stop - no clip: the text layer is shown again, every row dirty.
; Clobbers AX, CX, DI
; -----------------------------------------------------------------------------
fd_stop:
    mov byte [fd_play], 0
    cmp word [fd_src], fd_tcv
    je fd_ret
    mov word [fd_src], fd_tcv
    jmp fd_repaint

%ifndef FD_STEPPED
; -----------------------------------------------------------------------------
; fd_tick - once a displayed game frame. The clip advances at ITS rate from
; the game's: [fd_acc] gains the clip's frames a second each call and gives
; up the game's each time a frame is due - whole numbers, so a clip never
; drifts (12 on 35 holds a frame 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 2 ...).
; out: AL = frames decoded (0 on most calls), ZF set when none.
; Clobbers AX, BX, CX, DX, SI, DI
; -----------------------------------------------------------------------------
fd_tick:
    xor ax, ax
    cmp byte [fd_play], 1
    jne .r
    mov ah, [fd_acc]
    add ah, [fd_cfps]
.w:
    cmp ah, [fd_gfps]
    jb .st
    sub ah, [fd_gfps]
    push ax
    call fd_next
    pop ax
    inc al
    cmp byte [fd_play], 1
    je .w
.st:
    mov [fd_acc], ah
.r:
    or al, al
    ret
%endif

; fd_next - the clip's next frame, or its end
fd_next:
%ifndef FD_STEPPED
    cmp word [fd_left], 0
    jne .go
    test byte [fd_pflags], FDP_LOOP
    jz .end
    call fd_rewind
    jmp short .go
.end:
    test byte [fd_pflags], FDP_HOLD
    jz fd_stop
    mov byte [fd_play], 2
    ret
.go:
%endif
    dec word [fd_left]          ; (and on into the frame)

; -----------------------------------------------------------------------------
; fd_dframe - the frame record at [fd_ptr], into the clip layer: each row it
; names marked and its span widened, a RAW record's bytes copied as its rows
; are walked, a listed one's handed to fd_nmap. tools/ffdmd.py's
; decode_frame() is the reference. Clobbers AX, BX, CX, DX, SI, DI
; -----------------------------------------------------------------------------
fd_dframe:
    push es
    push bp
    push ds
    push ds
    pop es                      ; ES = ours: the layer, the spans
    cld
    lds si, [fd_ptr]            ; DS:SI = the record, in the blob
    lodsw
    mov dx, ax                  ; DL = rows 0-7, DH = rows 8-15
    lodsw
    mov cx, ax                  ; CL = rows 16-23, CH = its flags
    mov bx, fd_span
    mov di, fd_ccv
    mov al, dl
    call .byte
    mov al, dh
    call .byte
    mov al, cl
    call .byte
    test ch, FDF_RAW
    jnz .done
%ifndef FD_NOLISTS
    or dl, dh
    or dl, cl
    jz .done                    ; no row: no lists
    mov bp, fd_ccv
    call fd_nmap
%endif
.done:
    mov ax, si
    pop ds
    mov [fd_ptr], ax
    pop bp
    pop es
    ret
.byte:                          ; AL = eight rows; BX their spans, DI the first
    or al, al
    jnz .some
    add bx, 16
    add di, 8 * FD_ROWB
    ret
.some:
    mov ah, 1                   ; (a 1 above the eight: BP = 1 is the end)
    mov bp, ax
.bit:
    shr bp, 1
    jnc .nx
    lodsb                       ; the row's span: first << 4 | last
    mov ah, al
    and ah, 0x0F
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    cmp byte [es:bx + 1], 0xFF
    jne .was
    mov [es:bx], ax             ; a clean row: the span as it comes
    inc byte [es:fd_nd]
    jmp short .b
.was:
    cmp al, [es:bx]
    jae .a
    mov [es:bx], al
.a:
    cmp ah, [es:bx + 1]
    jle .b
    mov [es:bx + 1], ah
.b:
    test ch, FDF_RAW
    jz .nx
    push cx
    push di
    sub ah, al
    inc ah
    mov cl, ah
    xor ch, ch
    xor ah, ah
    add di, ax
    rep movsb                   ; the span as it is to be
    pop di
    pop cx
.nx:
    inc bx
    inc bx
    add di, FD_ROWB
    cmp bp, 1
    jne .bit
    ret

; =============================================================================
; fd_nmap - THE VIDEO PLAYER'S DECODER, minimal (the header says what was
; kept and what was not; apps/video/vdec.inc is the original).
; in:       DS:SI = a list map (bit k: list k is there) and those lists,
;           ES = the canvas's segment, BP = added to every segment address
; out:      SI past the last list
; clobbers: AX, BX, CX, DX, DI, flags. DS, ES and BP are preserved.
; FD_NOLISTS leaves it out (1,022 bytes): the blob must then be packed
; `--codec raw`, which P6 measured at 4% more decode clocks.
; =============================================================================
%ifndef FD_NOLISTS
%macro FD_ST1 0
    movsb
%endmacro
%macro FD_ST2 0
    movsw
%endmacro
%macro FD_ST3 0
    movsw
    movsb
%endmacro
%macro FD_ST4 0
    movsw
    movsw
%endmacro
%macro FD_ST5 0
    movsw
    movsw
    movsb
%endmacro
%macro FD_ST6 0
    movsw
    movsw
    movsw
%endmacro

; FD_SHRU - CX / FD_U
%macro FD_SHRU 0
%assign fd_k FD_U
%rep 4
%if fd_k > 1
    shr cx, 1
%assign fd_k fd_k / 2
%endif
%endrep
%endmacro

; FD_COUNT tab - a segment's count in AL (AH = 0, CX = 0) into rounds in CX,
; and into the round by the count mod FD_U (vd_native's Duff entry)
%macro FD_COUNT 1
%if FD_U > 1
    mov bx, ax
    add al, FD_U - 1
%endif
    xchg ax, cx                 ; (AX = CX's 0)
    FD_SHRU
%endmacro
%macro FD_ENTER 1
%if FD_U > 1
    and bx, FD_U - 1
    shl bx, 1
    jmp [cs:bx + %1]
%endif
%endmacro

; FD_NPOKE name, store, next - VD_NPOKE with VD_GATE: the list's bit of the
; map, then its skip segments and its absolute ones
%macro FD_NPOKE 3
%1:
    shr dx, 1                   ; (the map: no poke list touches DX)
    jc .seg
.done:
    jmp %3
.seg:
    lodsb
    or al, al
    jz .done
    js .abs
    FD_COUNT .tab
    lodsw
    add ax, bp
    xchg ax, di
    xor ax, ax
    FD_ENTER .tab
%assign fd_i FD_U
%rep FD_U
.r %+ fd_i:
    lodsb
    add di, ax                  ; the skip (AH = 0)
    %2
%assign fd_i fd_i - 1
%endrep
    loop .r %+ FD_U
    jmp .seg
.abs:
    and al, 0x7F                ; (80h: a count of 0 is no segment)
    jz .seg
    FD_COUNT .atab
    FD_ENTER .atab
%assign fd_i FD_U
%rep FD_U
.a %+ fd_i:
    lodsw
    add ax, bp
    xchg ax, di
    %2
%assign fd_i fd_i - 1
%endrep
    loop .a %+ FD_U
    xor ax, ax                  ; the invariant, back
    jmp .seg
%if FD_U > 1
.tab:
    dw .r %+ FD_U
%assign fd_i 1
%rep FD_U - 1
    dw .r %+ fd_i
%assign fd_i fd_i + 1
%endrep
.atab:
    dw .a %+ FD_U
%assign fd_i 1
%rep FD_U - 1
    dw .a %+ fd_i
%assign fd_i fd_i + 1
%endrep
%endif
%endmacro

; a SLICE: skip, len8, the bytes
%macro FD_SLICE 0
    lodsb
    add di, ax
    lodsb
    mov cx, ax
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
%endmacro

; a RUN: skip, then len8 and the value in ONE word
%macro FD_RUN 0
    lodsb
    add di, ax
    lodsw                       ; AL = the length, AH = the value
    mov cl, al                  ; (CH = 0: the last rep left CX = 0)
    mov al, ah
    shr cx, 1
    rep stosw
    adc cx, cx
    rep stosb
    xor ah, ah
%endmacro

; FD_NSPAN name, entry, next - VD_NSPAN: four spans a round, the rounds in DX
; (a span's rep needs CX), so the map is on the stack from the first of them
%macro FD_NSPAN 3
.seg:
    lodsb
    or al, al
    jz %3
    mov bx, ax
    add al, 3
    xchg ax, dx
    shr dx, 1
    shr dx, 1
    lodsw
    add ax, bp
    xchg ax, di
    xor ax, ax
    and bx, 3
    shl bx, 1
    jmp [cs:bx + .tab]
.r4:
    %2
.r3:
    %2
.r2:
    %2
.r1:
    %2
    dec dx
    jnz .r4
    jmp .seg
.tab:
    dw .r4, .r1, .r2, .r3
%endmacro

fd_nmap:
    cld
    lodsw
    xchg ax, dx                 ; DX = the map
    xor ax, ax
    xor cx, cx                  ; (the run list sets only CL)
    FD_NPOKE fd_n_p1, FD_ST1, fd_n_p2
    FD_NPOKE fd_n_p2, FD_ST2, fd_n_p3
    FD_NPOKE fd_n_p3, FD_ST3, fd_n_p4
    FD_NPOKE fd_n_p4, FD_ST4, fd_n_p5
    FD_NPOKE fd_n_p5, FD_ST5, fd_n_p6
    FD_NPOKE fd_n_p6, FD_ST6, fd_n_slice
fd_n_slice:
    shr dx, 1
    push dx                     ; (flags kept: the jnc tests the shr)
    jnc fd_n_run
    FD_NSPAN fd_n_slice, FD_SLICE, fd_n_run
fd_n_run:
    pop dx
    shr dx, 1
    push dx
    jnc fd_n_end
    FD_NSPAN fd_n_run, FD_RUN, fd_n_end
fd_n_end:
    pop dx                      ; STKBALANCE-OK: the list map, pushed by
    ret                         ; fd_n_slice's gate (vdec.inc's VD_MRET)
%endif

; =============================================================================
; fd_write - THE BUDGETED WRITER. AX = the budget this frame, in canvas
; bytes, a row costing FD_ROWC (8) more than its bytes - which is what a
; row costs beside a byte on every card (P6) - so 24 is one whole row and
; 576 the display, and a frame's clocks are near enough a card's figure a
; unit whatever the rows' widths. Dirty rows go top down from
; where the last call stopped (so a display that is always behind is still
; written evenly), each as its span, never split; the first goes whatever
; it costs - unless AX is 0, which writes nothing (a frame that has just
; decoded). A row that does not fit stays dirty for the next call. Each row
; taken is handed to [fd_wvec] there and then:
;     AL = the span's first canvas byte, AH = its bytes (1..16),
;     BX = the dot row x 2, SI = the row in the layer shown,
;     DI = the row on the destination ([fd_rdst + BX]), ES = its segment;
;     it keeps BX, CX and DX, and may use AX, SI, DI and BP.
; That is the card's row writer - or the caller's own routine, which calls
; [fd_rowv] and then does what it must with the row just written (the 6845
; cards' engine: copy the span from the RAM image to the ring).
; out: AX = [fd_wn] = rows written, ZF set when none.
; Clobbers AX, BX, CX, DX, SI, DI
; =============================================================================
; FD_WROWS - THE WRITER, A ROW AT A TIME (fd_write's header): the spans' table,
; the rows' addresses, the count of dirty rows, the row to start at, the
; destination's segment, the layer shown and the row vector
%macro FD_WROWS 7
    mov dx, ax                  ; DX = the budget left
    mov [fd_bl], ax
    xor ax, ax
    or dx, dx
    jz .none                    ; (a budget of nothing: nothing)
    mov al, [%3]
    mov [fd_nd0], al
    or al, al
    jz .none
    push bp
    push es
    mov es, [%5]
    mov bl, [%4]
    xor bh, bh
    shl bx, 1                   ; BX = the row x 2
    mov cx, 2 * FD_ROWS         ; ...and where this stretch ends
.row:
    mov ax, [bx + %1]      ; AL = first, AH = last (FFh: clean)
    or ah, ah
    js .nx
    sub ah, al
    inc ah                      ; AH = its bytes
    sub dx, FD_ROWC             ; what the row costs: itself...
    jc .over
    sub dl, ah                  ; ...and its bytes
    sbb dh, 0
    jnc .take
.over:
    push ax
    mov al, [%3]
    cmp al, [fd_nd0]
    pop ax
    jne .stop                   ; over, and something has gone
    xor dx, dx
.take:
    mov word [bx + %1], 0xFF10
    mov si, bx
    shl si, 1
    shl si, 1
    shl si, 1
    add si, %6
    mov di, [bx + %2]
    call [%7]
    dec byte [%3]
    jz .all
.nx:
    inc bx
    inc bx
    cmp bx, cx
    jb .row
    cmp cx, 2 * FD_ROWS
    jne .stop                   ; (the second stretch: BX is where we began)
    xor bx, bx                  ; round to the top, as far as the start
    mov cl, [%4]
    xor ch, ch
    shl cx, 1
    jnz .row
    jmp short .stop
.all:
    xor bx, bx
.stop:
    shr bx, 1
    mov [%4], bl                ; the row to start at next time
    mov [fd_bl], dx
    pop es
    pop bp
    mov al, [fd_nd0]
    sub al, [%3]
    xor ah, ah
.none:
%ifndef FD_STEPPED
    mov [fd_wn], ax
%endif
    or ax, ax
    ret
%endmacro

%ifndef FD_GROUPS
fd_write:
    FD_WROWS fd_span, fd_rdst, fd_nd, fd_cur, fd_dst + 2, [fd_src], fd_wvec

%else
; fd_write WITH GROUPS (the includer defines FD_GROUPS and two tables of
; FD_ROWS bytes: fd_gs, each row's group's FIRST row, and fd_ge, the row past
; its group's last). A GROUP'S DIRTY ROWS GO TOGETHER OR NOT AT ALL: a line
; of words is five dot rows and the score seven, and written a row or two a
; frame - which is all a frame of play gives - a line stood half the old
; words and half the new, a dot row from each, for as long as the frames
; that followed gave nothing: a ball held on a raised flipper strikes every
; step, and the owner's screenshot had BALL 1 LOCK 0 X1 in the top two rows
; of THE HOLE IS OPEN (FLIPPER-SPEC 48). So a group is taken only when what
; is left of the budget covers it - the first of a call too: a row could go
; whatever it cost, a whole line cannot (30k clocks) - and one that does not
; fit waits, whole: the groups after it are still tried (a line's five rows
; fit where the score's seven do not), and the next call begins at the first
; that waited. A WAIT IS BOUNDED: after half a second of calls that had some
; budget and wrote nothing ([fd_starve] against [fd_gfps] / 2), the first
; group that waits goes whatever it costs - one frame may run over, where a
; ball rolling along a wall gave every frame a row's worth and the words
; would never have changed. A frame with no budget at all (a strike; a ball
; held up on a flipper) is not a call and forces nothing.
; Registers and results as above
fd_write:
    mov dx, ax                  ; DX = the budget left
    mov [fd_bl], ax
    xor ax, ax
    or dx, dx
    jz .none
    mov al, [fd_nd]
    mov [fd_nd0], al
    or al, al
    jz .none
    push bp
    push es
    mov es, [fd_dst + 2]
    mov bl, [fd_cur]
    xor bh, bh
    mov bl, [bx + fd_gs]        ; (a group is begun at its first row)
    mov [fd_cur], bl
    mov byte [fd_skip], 0xFF    ; (no group has waited yet)
%ifdef FD_WHOLE2
    mov word [fd_min], 0xFFFF   ; (the least a group that waits would take)
%endif
    shl bx, 1                   ; BX = the row x 2
    mov cx, 2 * FD_ROWS         ; ...and where this stretch ends
.row:
    mov ax, [bx + fd_span]      ; AL = first, AH = last (FFh: clean)
    or ah, ah
    js .nx
    push bx                     ; what the group's dirty rows cost, from this
    mov si, bx                  ; one to its end
    shr si, 1
    mov al, [si + fd_ge]
    xor ah, ah
    shl ax, 1
    mov si, ax                  ; SI = the row past the group, x 2
    xor bp, bp
.gc:
    mov ax, [bx + fd_span]
    or ah, ah
    js .gn
    sub ah, al
    mov al, ah
    xor ah, ah
    add ax, FD_ROWC + 1
    add bp, ax
.gn:
    inc bx
    inc bx
    cmp bx, si
    jb .gc
    pop bx
    cmp dx, bp
    jae .fits
    cmp byte [fd_nof], 0        ; (a call that may not run over forces nothing)
    jne .wait
    mov al, [fd_gfps]           ; it does not fit. Waited half a second, and
    shr al, 1                   ; nothing written yet in this call? Then it
    cmp [fd_starve], al         ; goes all the same
    jb .wait
    mov al, [fd_nd]
    cmp al, [fd_nd0]
    jne .wait
    mov bp, dx
    mov byte [fd_starve], 0     ; (its turn is had)
    jmp short .fits
.wait:
%ifdef FD_WHOLE2
    cmp bp, [fd_min]
    jae .wm
    mov [fd_min], bp
.wm:
%endif
    cmp byte [fd_skip], 0xFF    ; it waits, whole
    jne .sk
    mov ax, bx
    shr ax, 1
    mov [fd_skip], al
.sk:
    mov bx, si
    jmp short .nx2
.fits:
    sub dx, bp
.gw:
    mov ax, [bx + fd_span]
    or ah, ah
    js .gwn
    sub ah, al
    inc ah                      ; AH = its bytes
    mov word [bx + fd_span], 0xFF10
    push si
    mov si, bx
    shl si, 1
    shl si, 1
    shl si, 1
    add si, [fd_src]
    mov di, [bx + fd_rdst]
    call [fd_wvec]
    pop si
    dec byte [fd_nd]
.gwn:
    inc bx
    inc bx
    cmp bx, si
    jb .gw
    cmp byte [fd_nd], 0
    je .all
    jmp short .nx2
.nx:
    inc bx
    inc bx
.nx2:
    cmp bx, cx
    jb .row
    cmp cx, 2 * FD_ROWS
    jne .stop                   ; (the second stretch: BX is where we began)
    xor bx, bx                  ; round to the top, as far as the start
    mov cl, [fd_cur]
    xor ch, ch
    shl cx, 1
    jnz .row
    jmp short .stop
.all:
    xor bx, bx
.stop:
    shr bx, 1
    cmp byte [fd_skip], 0xFF
    je .cur
    mov bl, [fd_skip]
.cur:
    mov [fd_cur], bl            ; the row to start at next time
    mov [fd_bl], dx             ; (...and what is left, for fd_write2)
    pop es
    pop bp
%ifdef FD_WHOLE2
    mov al, [fd_nd]
    mov [fd_nm], al
%endif
    mov al, [fd_nd0]
    sub al, [fd_nd]
    mov ah, 0                   ; (MOV: the flags are the SUB's. An XOR made
    jz .hungry                  ; every call a hungry one: FLIPPER-SPEC 51)
    cmp byte [fd_skip], 0xFF    ; (rows went, and a group waits still: hungry
    jne .hungry                 ; too, or small rows that change in every image
    mov byte [fd_starve], 0     ; keep a line from ever having its turn: 87.1)
    jmp short .none
.hungry:
    cmp byte [fd_nof], 0        ; (...and such a call is not a hungry one: the
    jne .none                   ; frame's own call counts those)
    cmp byte [fd_starve], 0xFF
    je .none
    inc byte [fd_starve]
.none:
%ifndef FD_STEPPED
    mov [fd_wn], ax
%endif
    or ax, ax
    ret
%endif

%ifdef FD_TWO
; -----------------------------------------------------------------------------
; fd_write2 - THE OTHER DISPLAY'S WRITER: AX = the budget (fd_write's units;
; FD_ALL: all of it, whatever it costs). Its dirty rows of the TEXT layer, a
; row at a time - nobody sees it, so no line of words need go whole - by the
; card's own row writer ([fd_rowv]: nothing of it is owed to any glass), at
; its own addresses (fd_point2). out: AX = rows written, ZF set when none.
; Clobbers AX, BX, CX, DX, SI, DI
; -----------------------------------------------------------------------------
fd_write2:
%ifndef FD_WHOLE2
    FD_WROWS fd_span2, fd_rdst2, fd_nd2, fd_cur2, fd_seg2, fd_tcv, fd_rowv
%else
; BUT A LINE THAT IS BEGUN IS FINISHED (the includer defines FD_WHOLE2; FLIPPER-SPEC
; 105.5): the view may come to this display before the next call that has time, and a
; line half made would come into it. So a group of rows (fd_ge) is begun only when the
; budget covers what of it is dirty; one that does not fit is left for a later call and
; the next is tried
    mov dx, ax                  ; DX = the budget left
    mov [fd_bl], ax
    mov al, [fd_nd2]
    or al, al
    jz .none
    cmp dx, [fd_min2]           ; NOTHING FITS, as the last look had it and no row has
    jae .look                   ; come since (a look is 5k clocks)
    cmp al, [fd_nm2]
    jne .look
    xor al, al
    ret
.look:
    mov [fd_nd0], al
    mov word [fd_min2], 0xFFFF
    push bp
    push es
    mov es, [fd_seg2]
    xor bx, bx                  ; BX = the row x 2
.row:
    xor bp, bp                  ; BP = what the group's dirty rows cost, from this
    mov si, bx                  ; one to its end
    shr si, 1
    mov al, [si + fd_ge]
    xor ah, ah
    shl ax, 1
    mov si, ax                  ; SI = the row past the group, x 2
    push bx
.gc:
    mov ax, [bx + fd_span2]     ; AL = first, AH = last (FFh: clean)
    or ah, ah
    js .gn
    sub ah, al
    mov al, ah
    xor ah, ah
    add ax, FD_ROWC + 1
    add bp, ax
.gn:
    inc bx
    inc bx
    cmp bx, si
    jb .gc
    pop bx
    or bp, bp
    jz .skip
    cmp dx, bp
    jae .fits
    cmp bp, [fd_min2]           ; (the least that waits)
    jae .skip
    mov [fd_min2], bp
    jmp short .skip
.fits:
    sub dx, bp
.gw:
    mov ax, [bx + fd_span2]
    or ah, ah
    js .gwn
    sub ah, al
    inc ah                      ; AH = its bytes
    mov word [bx + fd_span2], 0xFF10
    push si
    mov si, bx
    shl si, 1
    shl si, 1
    shl si, 1
    add si, fd_tcv
    mov di, [bx + fd_rdst2]
    call [fd_rowv]
    pop si
    dec byte [fd_nd2]
.gwn:
    inc bx
    inc bx
    cmp bx, si
    jb .gw
.skip:
    mov bx, si
    cmp bx, 2 * FD_ROWS
    jb .row
    mov [fd_bl], dx
    pop es
    pop bp
    mov al, [fd_nd2]
    mov [fd_nm2], al
    sub al, [fd_nd0]
    neg al
    xor ah, ah
.none:
    or al, al                   ; (rows written)
    ret
%endif
%endif

; FD_SPAN - a row writer's head, from fd_write's registers: BP = the
; expander's entry for AH bytes, SI = the span in the layer, DI = its first
; line on the destination. Uses BX (the writer has saved it)
%macro FD_SPAN 0
    mov bl, ah
    xor bh, bh
    shl bx, 1
    mov bp, [bx + fd_xent]
    xor ah, ah
    add si, ax
    shl ax, 1                   ; two destination bytes a canvas byte
    add di, ax
%endmacro

; -----------------------------------------------------------------------------
; fd_x16 - THE EXPANDER: canvas bytes at DS:SI through the table whose page
; is BH (its low bytes there, its high bytes 256 on) into words at ES:DI.
; Entered at fd_x<n> for n bytes, through fd_xent. A unit is 10 bytes of
; code: a canvas byte read, two table bytes read, a word written - 73 clocks
; into RAM and 85 into CGA memory, measured (P6).
; Clobbers AX, BL, SI, DI
; -----------------------------------------------------------------------------
fd_x16:
%assign fd_i 16
%rep 16
fd_x %+ fd_i:
    lodsb
    mov bl, al
    mov al, [bx]
    mov ah, [bx + 256]
    stosw
%assign fd_i fd_i - 1
%endrep
fd_x0:
    ret
fd_xent:
%assign fd_i 0
%rep 17
    dw fd_x %+ fd_i
%assign fd_i fd_i + 1
%endrep

; -----------------------------------------------------------------------------
; fd_mktab - a table of 512 at ES:DI (ES = DS; DI on a 256 line) from the
; nine bytes at SI: a rotation, then what a dot's level is as a HIGH nibble
; (x 4) and as a low one (x 4). A canvas byte v, rotated left by the first,
; is dots a b c d: its low byte is high[a] | low[b], its high byte
; high[c] | low[d]. Clobbers AX, BX, CX, DX
; -----------------------------------------------------------------------------
fd_mktab:
    xor dx, dx
.v:
    mov al, dl
    mov cl, [si]
    rol al, cl
    mov ah, al
    call .two
    mov bx, dx
    mov [bx + di + 256], ch
    mov al, ah
    mov cl, 4
    shr al, cl
    call .two
    mov bx, dx
    mov [bx + di], ch
    inc dl
    jnz .v
    ret
.two:                           ; AL's low four bits -> CH
    mov bl, al
    and bx, 3
    mov ch, [bx + si + 5]
    mov bl, al
    shr bl, 1
    shr bl, 1
    and bx, 3
    or ch, [bx + si + 1]
    ret

; fd_setmode - AL = FDM_*, SI = a card's modes (FDS_SIZE each): its tables
; built, its lines and its writer set. About 0.2M clocks a table.
; Clobbers AX, BX, CX, DX, SI, DI
FDS_NL      equ 0               ; byte: lines written a dot row
FDS_PG      equ 1               ; 3 bytes: each line's table, 0 or 1
FDS_T0      equ 4               ; word: the first table's nine bytes
FDS_T1      equ 6               ; word: the second's, or 0
FDS_W       equ 8               ; word: the row writer
FDS_SIZE    equ 10
fd_setmode:
%ifndef FD_STEPPED
    mov [fd_mode], al
%endif
    mov ah, FDS_SIZE
    mul ah
    add si, ax
    mov ax, [si + FDS_W]
    mov [fd_rowv], ax
    mov [fd_wvec], ax
    mov al, [si + FDS_NL]
    mov [fd_nl], al
    mov ax, fd_tabs + 255
    mov dh, ah                  ; DH = the first table's page
    mov bx, 2
.pg:
    mov al, [bx + si + FDS_PG]
    shl al, 1
    add al, dh
    mov [bx + fd_pg], al
    dec bx
    jns .pg
    push es
    push ds
    pop es
    xor dl, dl
    mov di, dx
    push si
    mov si, [si + FDS_T0]
    push di
    call fd_mktab
    pop di
    pop si
    mov si, [si + FDS_T1]
    or si, si
    jz .one
    add di, 512
    call fd_mktab
.one:
    pop es
    ret

%ifndef FD_STEPPED
; -----------------------------------------------------------------------------
; fd_xline - ONE line of a span, for a caller that places lines itself (the
; Hercules ring, whose three lines a dot row are in three banks; the ball's
; box, which wants the dots under it): AL = the span's first canvas byte,
; AH = its bytes, SI = the row in the layer, ES:DI = that line's first byte
; for canvas byte 0, CL = which of the dot row's lines (0 .. [fd_nl] - 1).
; Clobbers AX, SI, DI, BP
; -----------------------------------------------------------------------------
fd_xline:
    push bx
    FD_SPAN
    mov bl, cl
    xor bh, bh
    mov bh, [bx + fd_pg]
    call bp
    pop bx
    ret
%endif

; =============================================================================
; THE 6845 CARDS' ROW WRITERS: a span on one, two or three lines [fd_ls]
; apart, a line through its own table, at ES:DI - the RAM image, or a plain
; screen. fd_write's contract: BX, CX and DX kept
; =============================================================================
%macro FD_RLN 1
fd_r_ln %+ %1:
    push bx
    FD_SPAN
%assign fd_i 0
%rep %1
    mov bh, [fd_pg + fd_i]
%if fd_i < %1 - 1
    push si
    push di
    call bp
    pop di
    pop si
    add di, [fd_ls]
%else
    call bp
%endif
%assign fd_i fd_i + 1
%endrep
    pop bx
    ret
%endmacro

%ifdef FD_CGA
%define FD_LN
%endif
%ifdef FD_HERC
%define FD_LN
%endif
%ifdef FD_LN
    FD_RLN 1
    FD_RLN 2
%endif

%ifdef FD_CGA
; fd_cga_mode - AL = FDM_ALL or FDM_ALT
fd_cga_mode:
    mov si, fd_s_cga
    jmp fd_setmode
fd_s_cga:
    db 2, 0, 1, 0
    dw fd_d_cga0, fd_d_cga1, fd_r_ln2
    db 1, 0, 0, 0
    dw fd_d_cga0, 0, fd_r_ln1
; a dot's two pixels, by level: black, red and black, red, white - and on
; the dot's second line the dim one's red pixel is the other
fd_d_cga0:  db 0, 0x00, 0x80, 0xA0, 0xF0, 0x0, 0x8, 0xA, 0xF
fd_d_cga1:  db 0, 0x00, 0x20, 0xA0, 0xF0, 0x0, 0x2, 0xA, 0xF
%endif

%ifdef FD_HERC
    FD_RLN 3
; fd_herc_mode - AL = FDM_ALL, FDM_ALT or FDM_ONE
fd_herc_mode:
    mov si, fd_s_herc
    jmp fd_setmode
fd_s_herc:
    db 3, 0, 1, 0               ; no dim, dim, no dim
    dw fd_d_ha, fd_d_hb, fd_r_ln3
    db 2, 1, 0, 0               ; dim, then no dim; the third line dark
    dw fd_d_ha, fd_d_hb, fd_r_ln2
    db 1, 0, 0, 0               ; one line: brightness is width alone
    dw fd_d_hw, 0, fd_r_ln1
; a dot's four pixels, by level
fd_d_ha:    db 0, 0x00, 0x00, 0x60, 0xF0, 0x0, 0x0, 0x6, 0xF
fd_d_hb:    db 0, 0x00, 0x60, 0x60, 0xF0, 0x0, 0x6, 0x6, 0xF
fd_d_hw:    db 0, 0x00, 0x40, 0x60, 0xF0, 0x0, 0x4, 0x6, 0xF
%endif

; =============================================================================
; THE VGA'S ROW WRITER. Unchained, an address is four pixels - two dots -
; and a dot is two PLANES, so a span is expanded twice: under map mask 03h
; (the first and third dot of each canvas byte) and under 0Ch (the second
; and fourth). FDM_ALL then copies it to the line under it with the latches
; (n_restore's way: 4105h, map mask 0Fh, REP MOVSB, 4005h), which costs a
; quarter of expanding it again. Leaves the map mask 0Fh and write mode 0.
; fd_write's registers are kept
; =============================================================================
%ifdef FD_VGA
fd_r_vga:
    push cx
    push dx
    push bx
    mov cl, ah                  ; CL = the span's bytes
    FD_SPAN
    mov dx, 0x3C4
    mov ax, 0x0302
    out dx, ax
    mov bh, [fd_pg]
    push si
    push di
    call bp
    pop di
    pop si
    push di
    mov ax, 0x0C02
    out dx, ax
    mov bh, [fd_pg + 1]
    call bp
    mov ax, 0x0F02
    out dx, ax
    pop si                      ; SI = the span's line, as written
    cmp byte [fd_nl], 2
    jb .r
    mov dl, 0xCE
    mov ax, 0x4105
    out dx, ax
    mov di, si
    add di, [fd_ls]
    xor ch, ch
    shl cx, 1
    push ds
    push es
    pop ds
    rep movsb
    pop ds
    mov ax, 0x4005
    out dx, ax
.r:
    pop bx
    pop dx
    pop cx
    ret

; fd_vga_mode - AL = FDM_ALL or FDM_ALT
fd_vga_mode:
    mov si, fd_s_vga
    jmp fd_setmode
fd_s_vga:
    db 2, 0, 1, 0               ; (two "lines": the second is the latch copy)
    dw fd_d_vga0, fd_d_vga1, fd_r_vga
    db 1, 0, 1, 0
    dw fd_d_vga0, fd_d_vga1, fd_r_vga
; DAC entries 80, 85, 90, 95: 5xh, the level x 5 in the low nibble. Planes
; 0 and 1 take the first and third dot (the byte rotated so that they fall
; where the low nibbles are read), planes 2 and 3 the second and fourth
fd_d_vga0:  db 6, 0x50, 0x50, 0x50, 0x50, 0x0, 0x5, 0xA, 0xF
fd_d_vga1:  db 0, 0x50, 0x50, 0x50, 0x50, 0x0, 0x5, 0xA, 0xF
%endif

; -----------------------------------------------------------------------------
; fd_font - 5 x 7, ' ' to 'Z': seven rows a character, a row's five bits
; TWICE over (the offset of its word in fd_dbl). tools/ffdmd.py holds the
; drawing (`ffdmd.py font` prints this)
; -----------------------------------------------------------------------------
FD_NGLYPH   equ 59
fd_font:
    db  0,  0,  0,  0,  0,  0,  0 ; space
    db  8,  8,  8,  8,  8,  0,  8 ; !
    db 20, 20, 20,  0,  0,  0,  0 ; "
    db 20, 20, 62, 20, 62, 20, 20 ; #
    db  8, 30, 40, 28, 10, 60,  8 ; $
    db 48, 50,  4,  8, 16, 38,  6 ; %
    db 24, 36, 40, 16, 42, 36, 26 ; &
    db 24,  8, 16,  0,  0,  0,  0 ; '
    db  4,  8, 16, 16, 16,  8,  4 ; (
    db 16,  8,  4,  4,  4,  8, 16 ; )
    db  0,  8, 42, 28, 42,  8,  0 ; *
    db  0,  8,  8, 62,  8,  8,  0 ; +
    db  0,  0,  0,  0, 24,  8, 16 ; ,
    db  0,  0,  0, 62,  0,  0,  0 ; -
    db  0,  0,  0,  0,  0, 24, 24 ; .
    db  0,  2,  4,  8, 16, 32,  0 ; /
    db 28, 34, 38, 42, 50, 34, 28 ; 0
    db  8, 24,  8,  8,  8,  8, 28 ; 1
    db 28, 34,  2,  4,  8, 16, 62 ; 2
    db 62,  4,  8,  4,  2, 34, 28 ; 3
    db  4, 12, 20, 36, 62,  4,  4 ; 4
    db 62, 32, 60,  2,  2, 34, 28 ; 5
    db 12, 16, 32, 60, 34, 34, 28 ; 6
    db 62,  2,  4,  8, 16, 16, 16 ; 7
    db 28, 34, 34, 28, 34, 34, 28 ; 8
    db 28, 34, 34, 30,  2,  4, 24 ; 9
    db  0, 24, 24,  0, 24, 24,  0 ; :
    db  0, 24, 24,  0, 24,  8, 16 ; ;
    db  4,  8, 16, 32, 16,  8,  4 ; <
    db  0,  0, 62,  0, 62,  0,  0 ; =
    db 16,  8,  4,  2,  4,  8, 16 ; >
    db 28, 34,  2,  4,  8,  0,  8 ; ?
    db 28, 34,  2, 26, 42, 42, 28 ; @
    db 28, 34, 34, 34, 62, 34, 34 ; A
    db 60, 34, 34, 60, 34, 34, 60 ; B
    db 28, 34, 32, 32, 32, 34, 28 ; C
    db 56, 36, 34, 34, 34, 36, 56 ; D
    db 62, 32, 32, 60, 32, 32, 62 ; E
    db 62, 32, 32, 60, 32, 32, 32 ; F
    db 28, 34, 32, 46, 34, 34, 30 ; G
    db 34, 34, 34, 62, 34, 34, 34 ; H
    db 28,  8,  8,  8,  8,  8, 28 ; I
    db 14,  4,  4,  4,  4, 36, 24 ; J
    db 34, 36, 40, 48, 40, 36, 34 ; K
    db 32, 32, 32, 32, 32, 32, 62 ; L
    db 34, 54, 42, 42, 34, 34, 34 ; M
    db 34, 34, 50, 42, 38, 34, 34 ; N
    db 28, 34, 34, 34, 34, 34, 28 ; O
    db 60, 34, 34, 60, 32, 32, 32 ; P
    db 28, 34, 34, 34, 42, 36, 26 ; Q
    db 60, 34, 34, 60, 40, 36, 34 ; R
    db 30, 32, 32, 28,  2,  2, 60 ; S
    db 62,  8,  8,  8,  8,  8,  8 ; T
    db 34, 34, 34, 34, 34, 34, 28 ; U
    db 34, 34, 34, 34, 34, 20,  8 ; V
    db 34, 34, 34, 42, 42, 42, 20 ; W
    db 34, 34, 20,  8, 20, 34, 34 ; X
    db 34, 34, 34, 20,  8,  8,  8 ; Y
    db 62,  2,  4,  8, 16, 32, 62 ; Z
; -----------------------------------------------------------------------------
; fd_font3 - 3 x 5 on a pitch of 4, ' ' to 'Z': five rows a character, each
; the canvas byte it is stored as (three dots of two set bits, and a dot of
; space). tools/ffdmd.py holds the drawing (`ffdmd.py font3` prints this, and
; its --selfcheck holds this table to it and to the table's own font)
; -----------------------------------------------------------------------------
fd_font3:
    db 0x00, 0x00, 0x00, 0x00, 0x00 ; space
    db 0x30, 0x30, 0x30, 0x00, 0x30 ; !
    db 0xCC, 0xCC, 0x00, 0x00, 0x00 ; "
    db 0x00, 0x00, 0x00, 0x00, 0x00 ; #
    db 0x00, 0x00, 0x00, 0x00, 0x00 ; $
    db 0x00, 0x00, 0x00, 0x00, 0x00 ; %
    db 0x00, 0x00, 0x00, 0x00, 0x00 ; &
    db 0x30, 0x30, 0x00, 0x00, 0x00 ; '
    db 0x0C, 0x30, 0x30, 0x30, 0x0C ; (
    db 0xC0, 0x30, 0x30, 0x30, 0xC0 ; )
    db 0x00, 0xCC, 0x30, 0xCC, 0x00 ; *
    db 0x00, 0x30, 0xFC, 0x30, 0x00 ; +
    db 0x00, 0x00, 0x00, 0x30, 0xC0 ; ,
    db 0x00, 0x00, 0xFC, 0x00, 0x00 ; -
    db 0x00, 0x00, 0x00, 0x00, 0x30 ; .
    db 0x0C, 0x0C, 0x30, 0xC0, 0xC0 ; /
    db 0x30, 0xCC, 0xCC, 0xCC, 0x30 ; 0
    db 0x30, 0xF0, 0x30, 0x30, 0xFC ; 1
    db 0xF0, 0x0C, 0x30, 0xC0, 0xFC ; 2
    db 0xF0, 0x0C, 0x30, 0x0C, 0xF0 ; 3
    db 0xCC, 0xCC, 0xFC, 0x0C, 0x0C ; 4
    db 0xFC, 0xC0, 0xF0, 0x0C, 0xF0 ; 5
    db 0x3C, 0xC0, 0xF0, 0xCC, 0x30 ; 6
    db 0xFC, 0x0C, 0x30, 0x30, 0x30 ; 7
    db 0x30, 0xCC, 0x30, 0xCC, 0x30 ; 8
    db 0x30, 0xCC, 0x3C, 0x0C, 0xF0 ; 9
    db 0x00, 0x30, 0x00, 0x30, 0x00 ; :
    db 0x00, 0x00, 0x00, 0x00, 0x00 ; ;
    db 0x0C, 0x30, 0xC0, 0x30, 0x0C ; <
    db 0x00, 0xFC, 0x00, 0xFC, 0x00 ; =
    db 0xC0, 0x30, 0x0C, 0x30, 0xC0 ; >
    db 0xF0, 0x0C, 0x30, 0x00, 0x30 ; ?
    db 0x00, 0x00, 0x00, 0x00, 0x00 ; @
    db 0x30, 0xCC, 0xFC, 0xCC, 0xCC ; A
    db 0xF0, 0xCC, 0xF0, 0xCC, 0xF0 ; B
    db 0x3C, 0xC0, 0xC0, 0xC0, 0x3C ; C
    db 0xF0, 0xCC, 0xCC, 0xCC, 0xF0 ; D
    db 0xFC, 0xC0, 0xF0, 0xC0, 0xFC ; E
    db 0xFC, 0xC0, 0xF0, 0xC0, 0xC0 ; F
    db 0x3C, 0xC0, 0xCC, 0xCC, 0x3C ; G
    db 0xCC, 0xCC, 0xFC, 0xCC, 0xCC ; H
    db 0xFC, 0x30, 0x30, 0x30, 0xFC ; I
    db 0x0C, 0x0C, 0x0C, 0xCC, 0x30 ; J
    db 0xCC, 0xCC, 0xF0, 0xCC, 0xCC ; K
    db 0xC0, 0xC0, 0xC0, 0xC0, 0xFC ; L
    db 0xCC, 0xFC, 0xFC, 0xCC, 0xCC ; M
    db 0xF0, 0xCC, 0xCC, 0xCC, 0xCC ; N
    db 0xFC, 0xCC, 0xCC, 0xCC, 0xFC ; O
    db 0xF0, 0xCC, 0xF0, 0xC0, 0xC0 ; P
    db 0x30, 0xCC, 0xCC, 0xF0, 0x3C ; Q
    db 0xF0, 0xCC, 0xF0, 0xCC, 0xCC ; R
    db 0x3C, 0xC0, 0x30, 0x0C, 0xF0 ; S
    db 0xFC, 0x30, 0x30, 0x30, 0x30 ; T
    db 0xCC, 0xCC, 0xCC, 0xCC, 0xFC ; U
    db 0xCC, 0xCC, 0xCC, 0xCC, 0x30 ; V
    db 0xCC, 0xCC, 0xFC, 0xFC, 0xCC ; W
    db 0xCC, 0xCC, 0x30, 0xCC, 0xCC ; X
    db 0xCC, 0xCC, 0x30, 0x30, 0x30 ; Y
    db 0xFC, 0x0C, 0x30, 0xC0, 0xFC ; Z

fd_end:
