; =============================================================================
; os8088 - icons.inc (SPEC.md 25)
;
; 1-bit icons with a mask, classic Mac style, drawn exactly like the mouse
; cursor (mouse.inc cur_draw/cur_pass): a white underlay pass using the mask
; rows as Bit Mask bits with Set/Reset = white, then a black pass from the
; data rows - generalized from the cursor's fixed 1-word x 16-row cell to
; wwords words per row and height rows.
;
; In-memory record:
;   db wwords        ; row width in words (1 = 16px, 2 = 32px)
;   db height        ; rows
;   ; height x wwords mask words, then height x wwords data words
;   (the API's door also takes `db 0, height` + data words alone - the mask
;   implied all ones, which icon_draw_x fills in as it stages, SPEC.md 25.6.2)
;   ; bit 15 = leftmost pixel of the word's 16px span; words left -> right
;
; Each 16-bit source word lands at bit offset (x & 7) inside a 24-bit window
; spanning three VRAM bytes (same shifted-window trick as font.inc, widened
; by one byte): B0:B1 = row >> CL, B2 = low bits << (8-CL). Adjacent words
; of one row overlap on the shared middle byte with disjoint masks, so two
; masked writes compose correctly. A read of each target byte loads the
; latches before the masked write, so unmasked pixels survive.
;
; Clipping: rows are clipped to the screen (0 .. [vid_ch]-1) - icons drawn
; inside windows can hang off the bottom edge; byte columns past the right
; screen edge ([vid_stride] on the 1bpp pass, ROW_BYTES on the planar one)
; are skipped defensively. Leaves the GC in the default
; state (SPEC 1 rule 7). Caller holds the gfx lock.
; =============================================================================

; -----------------------------------------------------------------------------
; icon_draw_x - the API's entry: the record is the CALLER'S (SPEC.md 25.6.1)
; in:       CX = x, DX = y, ES:SI -> record; caller holds the gfx lock
; out:      CF = 0 drawn, CF = 1 refused (a record this cannot stage)
; clobbers: nothing else
;
; ico_pass reads the rows through DS and every ico_* variable through DS too,
; so DS cannot be moved to the caller's segment the way gfx_blit1_x moves it
; to the caller's band (SPEC.md 5.4.2) - the pass would then read its own
; geometry out of the package. The record is STAGED instead: it is 66 bytes at
; the outside, one `rep movsw` with the two segments swapped for it, and
; nothing measurable beside two passes over twelve rows. The SOLID kind
; (`db 0, rows`, SPEC.md 25.6.2) has no mask rows to copy: a `rep stosw` of
; 0xFFFF writes them, so the stage the passes read is the plain record's.
;
; The bound is what the stage holds and it is a REFUSAL rather than a
; truncation: one word a row, sixteen rows - a 16x16 icon, and every control
; os88ui.inc draws. A wider record is a caller error, not a shape to clip.
; -----------------------------------------------------------------------------
ICO_STAGE_H equ 16              ; rows the stage holds, at one word a row
ICO_STAGE_WW equ 1              ; ...and words ACROSS. It is the `1` in
                                ; icon_draw_x's width refusal, named so the
                                ; stage's size and the test that keeps records
                                ; inside it cannot part
ICO_STAGE_SZ equ 2 + ICO_STAGE_H * (ICO_STAGE_WW * 4)

; ...and the INDEXED kind's decode buffer (SPEC.md 25.7), which is the same
; storage under a second name (25.7.2). It is the taller of the two, so it
; sizes the cell and ICO_STAGE_SZ is asserted against it below.
ICO_IBUF_H  equ 32              ; the tallest indexed record
ICO_IBUF_WW equ 2               ; ...and this kind is 32 px wide and only that
ICO_IBUF_SZ equ 2 * ICO_IBUF_H * (ICO_IBUF_WW * 2)  ; mask table + data table
; ...and the ceiling on the SHARED control glyph, asserted here because this is
; the first point both constants exist: kernel.asm includes fdlg.inc (and with
; it apps/os88ui.inc, which sets OS88UI_GW) one line above icons.inc.
;
; os88ui_glyph used to hand icon_draw_x the constant record `db 1, OS88UI_GW`;
; it draws with fills now (SPEC.md 13.15.1) and reaches no icon routine, so the
; guard below holds only for a glyph moved back onto the sprite pass. It had
; NO fallback - the branch that used to stand in for one could not draw a
; glyph, so it went rather than being kept (SPEC.md 25.6.1). Of the three
; shapes icon_draw_x refuses - a kind above ICO_STAGE_WW (ICON_SOLID = 0 and
; the plain 1 are the two it takes, SPEC.md 25.6.2), rows = 0, rows >
; ICO_STAGE_H - the first is pinned by ICO_STAGE_WW and the glyph's own
; `db 1`; this is the last, and a glyph grown past the
; stage would otherwise turn every control in every package into nothing at
; all, silently.
; No %ifdef around it: `equ` defines an ASSEMBLER symbol and %ifdef tests the
; PREPROCESSOR's, so `%ifdef OS88UI_GW` is false however defined it is - which
; is a guard that never fires. This file is the kernel's alone, so the symbol
; is always there and the %if can stand bare.
%if OS88UI_GW > ICO_STAGE_H
  %error "OS88UI_GW is taller than the icon stage: icon_draw_x refuses the control-glyph record and os88ui_glyph has no fallback (SPEC.md 25.6.1)"
%endif
%if ICO_STAGE_WW != 1
  %error "icon_draw_x takes exactly two kinds in ONE compare (`cmp al, ICO_STAGE_WW / ja .refuse`): ICON_SOLID = 0 and the plain ICO_STAGE_WW = 1 (SPEC.md 25.6.2). A wider stage needs a kind byte that is not the width, the solid fill sized by it and the resb below re-sized"
%endif
icon_draw_x:
    call kent_di                ; icon_draw below takes kent_bp anyway (pass 16)
    mov ax, [es:si]             ; the header: the KIND (AL), then rows (AH)
    cmp al, ICO_STAGE_WW        ; ONE compare, the kind's whole refusal: 1 is
%ifdef KERN_SMALL               ; the plain record...
    jne .refuse                 ; ...and the only one kern_small takes: the
                                ; SOLID kind is refused there (SPEC.md
                                ; 25.6.2.1), every package that writes one
                                ; being off the small floppies
%else
    ja .refuse                  ; ...and ICON_SOLID (0) the one with an
                                ; implied full mask (SPEC.md 25.6.2); `ja`
                                ; refuses every other byte
%endif
    or ah, ah
    jz .refuse
    cmp ah, ICO_STAGE_H
    ja .refuse
    push cx                     ; CX IS THE X, and the copy below wants it for
                                ; the count - so it is banked a second time
                                ; rather than spent. Without this the record
                                ; staged perfectly and drew at a byte count
%ifdef KERN_SMALL
    mov al, 0x80                ; CX = 2 + h * 4: the header, h mask words
    mov cl, 6                   ; and h data words - AX = h * 256 + 128 (AH =
    shr ax, cl                  ; h, the kind byte replaced), and that over 64
    xchg ax, cx                 ; is exactly 4h + 2 (kernel size pass 20, -3:
                                ; it was `mov cl, ah / xor ch, ch`, two shifts
                                ; and two `inc`s; ~30 clocks dearer once a
                                ; record, never per row). AX is dead below
    mov di, ico_stage
    push di                     ; ...and the stage base comes back off the
                                ; stack below rather than out of an immediate
.cp:
    es lodsb                    ; DF = 0 is the system contract (SPEC.md 1
                                ; rule 3, 20.2) and this path already rests
                                ; on it:
                                ; ico_pass/ico_pass_bb reach `lodsw` from the
                                ; same call, and api_x does not `cld` either -
                                ; so the dependency is pre-existing, not new
    mov [di], al                ; DS is KERNEL_SEG here - the X stub's doing
    inc di
    loop .cp
    pop si                      ; the stage base (each arm pops its own, so
%else                           ; each is balanced on its own - stkbalance
                                ; walks the two as one straight line)
    push ds                     ; DS = the CALLER'S, ES = KERNEL_SEG for the
    push es                     ; copy, so the string ops do it: DS is
    pop ds                      ; KERNEL_SEG on entry (the X stub's doing) and
    pop es                      ; ES the caller's (SPEC.md 25.6.1)
    lodsw                       ; AX = the header again, SI -> the body
    mov cl, ah                  ; CX = rows
    xor ch, ch
    cmp al, 1                   ; CF = 1: the solid kind - read BEFORE the
    mov al, ICO_STAGE_WW        ; header is normalised to the plain kind's,
    mov di, ico_stage           ; which is what the passes read (no `mov`
    push di                     ; and no `stosw` writes a flag)
    stosw
    sbb ax, ax                  ; AX = 0xFFFF solid, 0 plain
    push cx
    and cx, ax                  ; CX = rows for the solid kind, 0 for the
    rep stosw                   ; plain - the implied mask; ZF = 1 plain
    pop cx                      ; (neither a `rep stosw` nor a pop writes a
    jnz .mv                     ; flag)...
    shl cx, 1                   ; ...which copies its mask AND its data rows,
.mv:                            ; where the solid kind copies the data alone.
    rep movsw                   ; DF = 0 is the system contract (SPEC.md 1
                                ; rule 3, 20.2); ico_pass's `lodsw` and api_x
                                ; rest on it already
    push ds                     ; ...and the two segments back
    push es
    pop ds
    pop es
    pop si                      ; the stage base
%endif
    pop cx                      ; ...and x back
    call icon_draw
    clc
.out:
    jmp kret_di                 ; a pop writes no flags, so CF survives it
.refuse:
    stc                         ; SPEC.md 25.6: the pen is ONE-SHOT, and a
    push bp                     ; refusal spends it too. Without that the pair
    push es                     ; a refused draw was set for is still armed for
    jmp short ico_draw_common.pen ; whatever the caller draws next - which on
                                ; the failing path is the one time nobody is
                                ; looking. So it leaves through icon_draw's
                                ; own reset: kent_di's six words and these two
                                ; are exactly kent_bp's and ES, which is the
                                ; frame .pen's kret_es pops, and its `mov` and
                                ; the ladder write no flag, so CF = 1 crosses
                                ; them (kernel size pass 21: -4 against its
                                ; own copy of the reset)

; -----------------------------------------------------------------------------
; icon_draw - draw a full icon record (header + mask + data)
;
; in:       CX = x, DX = y (top-left, screen px), SI -> record;
;           caller holds the gfx lock
; out:      nothing (all registers preserved)
; -----------------------------------------------------------------------------
icon_draw:
    GFXAUDIT_HOOK
    call kent_bp                ; = push ax/bx/cx/dx/si/di/bp
    push es
    lodsw                       ; header: AL = wwords, AH = height, and SI ->
.hdr:                           ; body (mask rows first). icon_draw16 joins
    mov bl, ah                  ; HERE with its fixed header in AX
%ifdef KERN_BIG
    cbw                         ; AH = 0: the width is 1 or 2 words in every
                                ; record that reaches here - icon_draw_x
                                ; normalises a package's to 1, and the rest
                                ; are the kernel's own - so AL < 80h, and this
                                ; is `xor ah, ah` in a byte less. kern_big's
                                ; alone (kernel size pass 21): its .text total
                                ; is even with it, and kern_small's without
%else
    xor ah, ah
%endif
    mov [ico_ww], ax
    mov bh, ah
    mov [ico_h], bx

; ico_draw_common - the tail both wrappers share, written once. Everything
; from here down was byte-identical in icon_draw16; the only difference
; between the two entries is how [ico_ww] and [ico_h] get set, and where SI
; is pointing when they are.
ico_draw_common:
%ifdef OS88_SHORTCUTS
    cmp byte [ico_bnd], 0       ; a desktop cell is COMPOSING (SPEC.md 26.9.9):
    je .scr                     ; the picture goes into its band and not onto
    call COLD_SEG:ico_band_x    ; the glass, whichever entry it came in by -
    jmp short .pen              ; a volume's indexed record, a shortcut's,
.scr:                           ; its badge or the Wire's driver through
%endif                          ; OSAPI_ICON_DRAW
    GFXDENTERCD                 ; whole-shape, like a glyph (SPEC.md 39.14.2)
    call ico_core
    GFXDLEAVE
.pen:
    mov word [ico_c1], (CBLACK << 8) | CWHITE   ; SPEC.md 25.6: ONE-SHOT, on
    jmp kret_es                 ; both paths (gfx_dleave never reads the pen)

; -----------------------------------------------------------------------------
; icon_draw16 - draw a header-less 16x16 icon body (16 mask words + 16 data
;               words) - the harvested-icon / embedded-icon layout
;               (SPEC 19 / 20.2).
;
; in:       CX = x, DX = y, SI -> body; caller holds the gfx lock
; out:      nothing (all registers preserved)
; -----------------------------------------------------------------------------
icon_draw16:
    GFXAUDIT_HOOK               ; ...and it is the SAME primitive as far as the
                                ; audit is concerned. Missing here for as long
                                ; as it existed, which under -DGFXAUDIT meant
                                ; every 16x16 icon in the system - the Disk
                                ; window's rows, the dock's tiles, every
                                ; harvested and composed body - was drawn with
                                ; nothing counting it, while icon_draw's
                                ; header-carrying records were. The macro is
                                ; empty in every shipped build, so this costs
                                ; the machine nothing
    call kent_bp                ; = push ax/bx/cx/dx/si/di/bp
    push es
    mov ax, (16 << 8) | 1       ; the header a 16x16 body does not carry -
    jmp short icon_draw.hdr     ; SI already points at the body - stored by
                                ; icon_draw's own four lines rather than two
                                ; immediate word stores (kernel size pass 10: 9)

; -----------------------------------------------------------------------------
; icon_draw_ix - draw an INDEXED record: runs over the shared row pool
;                (SPEC.md 25.7). The desktop's six volume icons and nothing
;                else - 744 bytes of hand-authored rows for four of them
;                became 135, and all six are 217 now (SPEC.md 25.7.3).
;
; in:       CX = x, DX = y, SI -> an indexed record; caller holds the gfx lock
; out:      nothing (all registers preserved)
;
; KERNEL-INTERNAL, and that is a contract rather than a convention: icon_draw
; and icon_draw_x take the PLAIN kind and their refusals do not change
; (SPEC.md 25.7.1). desk.inc names this one through cw_icon_draw_ix and
; nothing else does; no package can name it at all, there being no slot that
; takes the kind.
;
; The runs are expanded into a plain BODY and the draw is icon_draw's own from
; ico_draw_common down - so the clip, the pen, the GC setup, ico_core,
; ico_pass and ico_pass_bb are untouched by the whole of this.
; -----------------------------------------------------------------------------
icon_draw_ix:
    GFXAUDIT_HOOK               ; the same primitive as far as the audit is
                                ; concerned; empty in every shipped build
    call kent_bp                ; = push ax/bx/cx/dx/si/di/bp
    push es
    mov word [ico_ww], ICO_IBUF_WW  ; this kind is 32 px wide and only that,
                                ; so the record does not say so (SPEC.md
                                ; 25.7.3) - a plain record's first byte is
                                ; its width, an indexed one's is its height
    lodsb                       ; AL = the height, SI -> the run bytes. DF = 0
    cbw                         ; is the system contract (SPEC.md 1 rule 3).
                                ; At most ICO_IBUF_H = 32, so `cbw` zeroes AH
    mov [ico_h], ax             ; and this file already rests on it three
                                ; times - icon_draw_x's `es lodsb` and both
                                ; passes' `lodsw`

    ; --- expand: `2 * h` rows, mask table then data table ------------------
    mov bp, ax
    shl bp, 1                   ; BP = rows still to produce
    push ds
    pop es                      ; ...and ES, for `stosw`. Nothing below
                                ; ico_draw_common requires a particular ES and
                                ; there is a PROOF rather than a survey of it:
                                ; icon_draw_x enters icon_draw with ES = the
                                ; CALLER'S PACKAGE SEGMENT, which is every
                                ; control glyph in every package's dialogs, so
                                ; a body that needed one would already be
                                ; broken there. Each pass sets its own
                                ; (VGA_SEG / [vid_rseg]).
    mov di, ico_ibuf
    xor bx, bx                  ; BH stays 0 for the whole walk: nothing below
                                ; writes it and the mask keeps BL under 0x80
%ifdef OS88_SHORTCUTS
    cmp byte [ico_bnd], 0
    jne .band                   ; a desktop cell composing (SPEC.md 26.9.9)
%endif
    push cx                     ; CX is the x and DX the y, and ico_draw_common
    push dx                     ; wants both - so they are BANKED rather than
                                ; worked around, which leaves the walk below
                                ; every register but SI and DI to spend. The
                                ; band (.band) wants neither, so it is past
                                ; them and has nothing to pop (kernel size
                                ; pass 21, -2)
.run:
    mov bl, [si]                ; run byte: pool row << 3 | repeat count - 1
    inc si
    mov cl, bl
    shr bl, 1                   ; BL = the pool row's BYTE offset: `(b >> 1) &
    and bl, 0x7C                ; 0x7C` is `(b >> 3) * 4` in one shift and a
                                ; mask, and the mask is what drops the count
                                ; bits on the way past
    mov ax, [bx+ico_pool]       ; the row, once, however many times it repeats
    mov dx, [bx+ico_pool+2]
    and cx, 0x07                ; CX = the repeat count, 1..8: the word `and`
    inc cx                      ; clears CH as it masks (the sign-extended
                                ; imm8 is as short as the byte form), where it
                                ; was `and cl / inc cl / mov ch, 0` - kernel
                                ; size pass 21, -3 and faster a run
    sub bp, cx                  ; ...off the budget BEFORE `loop` spends it
.rep:
    stosw                       ; the row's two words, `count` times over. The
    xchg ax, dx                 ; xchg pair is 2 bytes and puts them back, so
    stosw                       ; the row is fetched ONCE however long the run
    xchg ax, dx
    loop .rep
    jnz .run                    ; ...ON `sub bp, cx`'s OWN ZF, from before the
                                ; loop. Every instruction between the two is
                                ; flag-free on the 8086 - `stosw` and `xchg`
                                ; write none and neither does `loop`, which
                                ; decrements CX and tests it without touching
                                ; the flags - so the `or bp,bp` that used to
                                ; re-ask costs two bytes and answers the same.
                                ; ANYTHING ADDED TO `.rep` THAT WRITES FLAGS
                                ; BREAKS THIS, silently and only for a record
                                ; of more than one run. BP lands on exactly 0
                                ; rather than stepping past it because IHALF
                                ; counted both halves at assembly time
    pop dx
    pop cx

    mov si, ico_ibuf            ; ...and from here down it IS a plain body
    jmp ico_draw_common
%ifdef OS88_SHORTCUTS
; ...and IN A CELL'S BAND the runs go straight into it, a row at a time, so
; this record never decodes into ico_ibuf - which the band shares (below). A
; volume's picture is the column's own and sits at the band's origin: its h
; mask rows are ORed onto the band's rows 0.., then its h data rows AND-NOTed
; over the same rows, which is ico_band_x's rule. BP counts the rows still to
; come, so it is above h exactly while the mask table is.
.band:
    xor cx, cx                  ; (CH stays 0: `loop` leaves CX at 0)
    mov di, ico_band
.brun:
    mov bl, [si]
    inc si
    mov cl, bl
    shr bl, 1
    and bl, 0x7C
    and cl, 0x07
    inc cx                      ; CX = 1..8
.brow:
    mov ax, [bx+ico_pool]
    call .bop
    mov ax, [bx+ico_pool+2]
    call .bop
    dec bp
    cmp bp, [ico_h]
    jne .bnx
    mov di, ico_band            ; the mask table is in: the data over it
.bnx:
    loop .brow
    or bp, bp
    jnz .brun
    jmp kret_es
.bop:
    xchg al, ah                 ; the band's bytes run left to right
    cmp bp, [ico_h]
    ja .bor
    not ax
    and [di], ax
    db 0xA9                     ; test ax, imm16 over the or: CF = 0 as the `and` left it, the incs write the rest (pass 15)
.bor:
    or [di], ax
.bo:
    inc di
    inc di
    ret
%endif

; -----------------------------------------------------------------------------
; ico_core - shared body: clip, set up the GC, run the white (mask) pass and
;            the black (data) pass, restore GC defaults.
;
; in:       CX = x, DX = y, SI -> body, [ico_ww]/[ico_h] set
; clobbers: everything but DS (wrappers restore); caller holds the gfx lock
; -----------------------------------------------------------------------------
ico_core:
    call fnt_unlazy             ; whole-shape clipped like a glyph (7.1.4)
    mov [ico_x], cx
    mov [ico_y], dx
    mov ax, [ico_ww]            ; source/VRAM stride bookkeeping, FIRST now:
    shl ax, 1                   ; the clip test below wants 16 * wwords, which
    mov [ico_rb], ax            ; is this times 8 (kernel size pass 10: 7)
                                ; bytes per icon row (= 2 * wwords)

    CLIPQ                        ; against an armed clip region (SPEC.md 11.3):
    je .noclip                  ; whole-icon, the font_char rule (11.3.5) -
                                ; and CLIPQ preserves every register, AX too
    mov bx, dx
    xchg ax, cx                 ; AX = x, CX = 2 * wwords...
    shl cx, 1                   ; ...x 8 = the body's pixel width (a "word" of
    shl cx, 1                   ; an icon row is 16 pixels, not 8)
    shl cx, 1
    add cx, ax
    dec cx
    add dx, [ico_h]             ; DX is STILL y - nothing between the bank at
    dec dx                      ; `mov bx,dx` and here writes it - so y2 is
                                ; one add rather than a load and an add
    call wm_clip_test           ; (CX and DX are NOT put back: nothing from
    jnc .noclip                 ; .noclip on reads either before writing it -
                                ; the walk re-reads [ico_x]/[ico_y], and the
                                ; packed driver's VX_ICON reads the cells, not
                                ; registers. Kernel size pass 20, -8)
.ret:                           ; a `ret` within short reach of the three
    ret                         ; refusals above .rows_ok, where `.none` at the
.noclip:                        ; foot was a relaxed five-byte jcc away

    mov ax, [ico_rb]            ; (the clip test spent AX)
%ifdef GFX_VGA
    mov bx, [vid_stride]
    sub bx, ax
    mov [ico_rowadv], bx        ; DI advance after a row's words (the planar
%endif                          ; pass only - the banked one goes through
                                ; gfx_nextrow instead, and it is the only
                                ; pass a kernel with no VGA has)

    mov [ico_maskp], si         ; mask rows first, data rows after
    mul word [ico_h]            ; AX = 2 * wwords still, so this is the
                                ; table's BYTES straight off (DX clobbered)
    add ax, si
    mov [ico_datap], ax

    ; --- vertical clip to 0..[vid_chm1] (y is signed here) --------------------
    mov bx, [ico_h]             ; BX = rows to draw
    mov ax, [ico_y]
    or  ax, ax
    jns .top_ok
    neg ax                      ; AX = rows clipped off the top
    cmp ax, bx
    jae .ret                    ; fully above the screen
    sub bx, ax
    mul word [ico_rb]           ; AX = bytes to skip in both tables
    add [ico_maskp], ax
    add [ico_datap], ax
    xor ax, ax                  ; AX is dead after the two adds, and zeroing a
    mov [ico_y], ax             ; register to store it is a byte shorter than
                                ; the immediate form
.top_ok:                        ; AX = [ico_y] on BOTH ways in - the load above
                                ; and the zero just stored - so it is not read
                                ; again (kernel size pass 20, -3)
    mov dx, [vid_ch]            ; ...held across the bottom clip rather than
    cmp ax, dx                  ; read three times. DX has been scratch since
    jae .ret                    ; the `mul` above. Fully below the screen
                                ; (.ret, in reach, where it was the foot's
                                ; .none - which kern_small no longer has)
    add ax, bx
    cmp ax, dx
    jbe .rows_ok
    sub ax, dx                  ; hang off the bottom edge: draw what fits,
    sub bx, ax                  ; h - (y + h - ch) = ch - y (kernel size pass
                                ; 20: two registers where a move and a memory
                                ; subtract were, -2)
.rows_ok:
    mov [ico_rows], bx

    ; --- horizontal setup: byte column, shift pair, VRAM offset --------------
    ; A base column >= the row stride (x past the right edge, or negative x
    ; seen as huge unsigned) makes ico_pass skip every byte write.
    mov ax, [ico_x]
    mov cl, 3
    shr ax, cl
    mov [ico_col0], ax          ; base byte column (x / 8)
    mov di, ax
    mov ax, [ico_y]             ; AX = the row's base offset (DX clobbered;
    call gfx_rowbase            ; CX is loaded below)
    add di, ax                  ; DI = rowbase(y) + x/8
    mov cl, [ico_x]             ; a second read of x is a byte cheaper than
    and cl, 7                   ; carrying it in BX: CL = shift (x & 7)
    mov ch, 8
    sub ch, cl                  ; CH = 8 - shift

%ifndef GFX_VGA
                                ; no VGA: the 1bpp twin is the only pass there
                                ; is, it returns straight to the wrapper - and
                                ; it is the next byte, so this FALLS into it
                                ; (it was `jmp ico_core_bb` over the `ret`
                                ; below, which this build no longer carries:
                                ; kernel size pass 21, -3)
%else
    VIDEXTM VX_ICON, ico_core_bb, pad ; 1bpp? (SPEC.md 39.5) - the software
                                ; twin returns straight to the wrapper
                                ; ...and a packed display's is the driver's
                                ; (SPEC.md 120.3): the ico_* cells are set,
                                ; the clip is done, and it returns to the
                                ; wrapper exactly as the twin does
%ifdef COLD_SLIDE
    jmp ico_core_v              ; THE PLANAR ARM IS THE VGA RUNG'S (MOVABLE-
section .vga                    ; COLD-PLAN 2): VIDEXTM above is its door
ico_core_v:
%endif

    VSEG ax, VGA_SEG
    mov es, ax

    mov dx, 0x3CE               ; GC1: enable Set/Reset on all planes
    mov ax, 0x0F01
    out dx, ax
    mov ah, [ico_c1]            ; GC0: Set/Reset color = the underlay
    mov si, [ico_maskp]         ; (SPEC.md 25.6; CWHITE unless icon_pen said
    call ico_vpass              ; otherwise): white underlay from the mask
                                ; rows - ico_pass banks DI itself, on every
                                ; path including the fully-clipped early-out
    dec dx                      ; 0x3CF -> 0x3CE. ico_pass's DOCUMENTED output
                                ; (see its header): the port is loaded above
                                ; its own early-out precisely so this is true
                                ; whether or not it drew anything
    mov ah, [ico_c2]            ; GC0: Set/Reset color = the picture's
    mov si, [ico_datap]
    call ico_vpass              ; black pixels on top

    jmp vga_gc_reset            ; back to SPEC.md 1 rule 7's resting state,
                                ; and its `ret` is this routine's (a tail
                                ; jump, kernel size pass 21). The five
                                ; instructions it replaced wrote
                                ; GC1 and GC8 and left GC3 alone; the helper
                                ; is a SUPERSET - it writes GC3 = replace too
                                ; - so it can only move the card closer to the
                                ; documented rest. It costs ~160-200 clocks
                                ; (a near call/ret, two push/pop pairs and one
                                ; more word `out`), ~35 us against a VGA icon
                                ; of milliseconds; nine other sites in
                                ; vga12.inc already call it, and this was the
                                ; last hand-rolled copy.
%ifdef COLD_SLIDE
section .text
%endif
%endif
%ifdef GFX_VGA
ico_core.none:                  ; (spelled out: ico_core_v above is the last
    ret                         ; non-local label in the text, and a bare
                                ; `.none` would be its)
%endif

; (ico_core_bb sits HERE, straight after ico_core, so ico_core's `jne` to it
; is a short jump rather than a relaxed five-byte one.)
; -----------------------------------------------------------------------------
; ico_core_bb - the software renderer's icon body (SPEC.md 32/39.5): the white underlay
;               ORs the shifted mask-row bits into the one 1bpp plane, the
;               black pass AND-NOTs the data-row bits out of it - color
;               15 under the mask, 0 under the data, like the VRAM passes.
; in:       DI = row offset, CL/CH = shift pair, ico_* vars set by ico_core
; out:      returns to icon_draw/icon_draw16's epilogue (ico_core contract)
; clobbers: everything but DS (the wrappers restore)
; -----------------------------------------------------------------------------
ico_core_bb:
    mov ax, [ico_col0]
    cmp ax, [vid_stride]        ; x < 0 (huge unsigned) or entirely off the
%ifdef GFX_VGA                  ; right edge: the passes would skip every
    jae ico_core.none
%else
    jae ico_core.ret            ; (ico_core's own, in reach with no VGA pass
%endif                          ; between)
                                ; byte - so skip them. It is also what proves
                                ; ico_pass_bb's byte column cannot wrap: col0
                                ; is below the stride, the stride is 90 at
                                ; most, and the walk adds 2*ww <= 4 to it.
    mov al, [ico_c1]            ; SPEC.md 25.6: WHITE ors the rows in and
    mov si, [ico_maskp]         ; anything else ands them out - which is the
    call ico_bbpass             ; hardcoded pair's own behaviour, and gives a
    mov al, [ico_c2]            ; pressed control its black underlay and a
    mov si, [ico_datap]         ; disabled one its stipple for free (the
                                ; CALLER dithers the data rows; a 1bpp op has
                                ; nowhere to put a grey) - and the second pass
ico_cbb_end:                    ; is ico_bbpass's own, FALLEN INTO: the VGA
                                ; pass that sat between them is below
                                ; ico_bbop_byte now (it is the rung's on
                                ; kern_big, so only kern_mega's .text saw it).
                                ; It was `jmp short ico_bbpass`, a jump of 0
                                ; bytes on kern_big and kern_small (kernel
                                ; size pass 21: -2 on every kernel)


; ico_bbpass - AL = a colour, SI -> word rows: [ico_bbop] = 0 (or) for white,
; 0FFh (and-not) otherwise, and FALL INTO ico_pass_bb with it. The 1bpp
; reduction is gfx_ink's (SPEC.md 39.4): only pure white lights a pixel, and
; the dither class is a black stipple, so it ands out like black. It was
; ico_bbop_of, a value both passes stored and then called the pass with -
; one entry for the three is 15 bytes (kernel size pass 10). gfx_ink keeps SI.
ico_bbpass:
%if ico_bbpass - ico_cbb_end != 0
  %error "ico_core_bb falls into ico_bbpass, and something now sits between them"
%endif
    call gfx_ink
    cmp al, 0xFF                ; CF = 1 for anything but white...
    sbb al, al                  ; ...so 0FFh is and-not and 0 is or
    mov [ico_bbop], al
.fall:

; -----------------------------------------------------------------------------
; ico_pass_bb - one masked pass over the renderer's single plane: the same
;               3-byte shifted window and edge clipping as ico_pass, with
;               [ico_bbop] picking OR (0) or AND-NOT (non-zero) per byte.
; in:       SI -> word rows, DI = row offset, CL = shift, CH = 8-shift,
;           [ico_bbop] = 0 / non-zero, ico_* vars set
; out:      none; preserves CX, DI; clobbers ax, bx, dx, si, bp, es
;           (DH is the row stride and DL the running byte column, for the
;            whole pass - gfx_nextrow and ico_bbop_byte both leave DX alone)
; -----------------------------------------------------------------------------
ico_pass_bb:
%if ico_pass_bb - ico_bbpass.fall != 0
  %error "ico_bbpass falls into ico_pass_bb: nothing may sit between them"
%endif
    push di
    mov bp, [ico_rows]
    or bp, bp
    jz .done                    ; degenerate record / fully clipped
    mov es, [vid_rseg]          ; ONE PLANE, SO NO LOOP (SPEC.md 39.26): this
                                ; body is only ever entered with [vid_mono]
                                ; set, and vid_depth_set writes mono and
                                ; planes TOGETHER - so [vid_planes] is 1 here
                                ; and the walk never restarted. The two
                                ; restart-point cells existed only to restart
                                ; it, and go with it.
    mov dh, [vid_stride]        ; DH = the right-edge limit, for the whole
                                ; pass. A BYTE READ OF A WORD: [vid_stride] is
                                ; 80, 80 or 90 on the three adapters, so the
                                ; high byte is zero on all of them and no %if
                                ; can check a runtime value. A stride over 255
                                ; needs this pair widened, not just this read.
%ifdef KHP_ICONWORD
    ; --- THE ALIGNED FAST PATH (kernel hot-paths pass 1) ---------------------
    ; At shift 0 a row word IS its two framebuffer bytes and the third is
    ; always zero, so when every byte of every row is inside the stride
    ; (col0 + 2*ww <= stride) there is nothing to test per byte: one word
    ; or / and-not a word, the op chosen once a pass. Measured on MartyPC's
    ; 5150/CGA, 33 of a session's 34 icon draws are at shift 0 (the Disk
    ; window's rows and grid, the dock); the walk below stays for the rest
    ; and for an icon touching the right edge. The result is the same bytes
    ; - the walk skips a zero byte, and or-ing or and-not-ing zero writes
    ; back what was there
    or cl, cl
    jnz .row                    ; shifted: the byte walk
    mov al, [ico_col0]          ; col0 < stride <= 90 and 2*ww is small, so
    add al, [ico_rb]            ; the byte sum cannot carry
    cmp al, dh
    ja .row                     ; the last byte would be past the edge
    cmp byte [ico_bbop], 0
    jne .fand
.for:
    mov dx, [ico_ww]            ; words in this row (DH is not needed here)
.forw:
    lodsw                       ; AX = row word, MSB = leftmost pixel...
    xchg al, ah                 ; ...in framebuffer byte order
    or [es:di], ax
    inc di
    inc di
    dec dx
    jnz .forw
    call .fnext
    jnz .for
    jmp short .done
.fand:
    mov dx, [ico_ww]
.fandw:
    lodsw
    xchg al, ah
    not ax
    and [es:di], ax
    inc di
    inc di
    dec dx
    jnz .fandw
    call .fnext
    jnz .fand
    jmp short .done
.fnext:                         ; back to the row's first byte, down one scan
    sub di, [ico_rb]            ; line the adapter's way, and ZF = the rows
    call gfx_nextrow            ; are done (`ret` keeps it)
    dec bp
    ret
%endif
.row:
    mov dl, [ico_col0]          ; DL = running byte column, INCREMENTED past
                                ; each byte instead of three limits being
                                ; compared against a fixed column. Same
                                ; inequality: `bcol + k >= stride` is
                                ; `bcol >= stride - k`.
    mov ax, [ico_ww]
    mov [ico_wleft], ax
.word:
    lodsw                       ; AX = row word, MSB = leftmost pixel
    mov bx, ax
    shr bx, cl                  ; BH:BL = B0:B1
    xchg cl, ch
    shl ax, cl                  ; AL = B2 (low bits spilling into byte 3)
    xchg cl, ch
    mov ah, al                  ; stash B2

    mov al, bh                  ; --- byte 0, column DL ---
    or  al, al
    jz .b1
    cmp dl, dh
    jae .b1
    call ico_bbop_byte
.b1:
    inc di                      ; --- byte 1, column +1 ---
    inc dl                      ; A SKIPPED BYTE STILL ADVANCES, which is why
                                ; the step is here and not below the tests:
                                ; every refusal above lands on the NEXT byte's
                                ; label and .wnext moves neither DI nor DL any
                                ; more. Routing one straight to .wnext puts
                                ; the row-end `sub di,[ico_rb]` on the wrong
                                ; byte.
    mov al, bl
    or  al, al
    jz .b2
    cmp dl, dh
    jae .b2
    call ico_bbop_byte
.b2:
    inc di                      ; --- byte 2, column +2 ---
    inc dl
    mov al, ah
    or  al, al
    jz .wnext
    cmp dl, dh
    jae .wnext
    call ico_bbop_byte
.wnext:                         ; NOTHING TO DO. The three-byte windows overlap
                                ; by one - words step by two - so this word's
                                ; byte 2 IS the next word's byte 0, and .b2's
                                ; step already put DI and DL on it. The old
                                ; `add di,2` was here because .b1 and .b2 each
                                ; undid their own `inc di` before falling
                                ; through; nothing undoes anything now.
    dec word [ico_wleft]
    jnz .word
    sub di, [ico_rb]            ; back to the row's first byte, then down one
    call gfx_nextrow            ; scan line the adapter's way (SPEC.md 39.3)
    dec bp
    jnz .row
.done:
    pop di
    ret

; -----------------------------------------------------------------------------
; ico_bbop_byte - internal: apply [ico_bbop] to [es:di] with mask AL
;                 (0 = or in, 1 = and-not out); AH and all else preserved
; -----------------------------------------------------------------------------
ico_bbop_byte:
    cmp byte [ico_bbop], 0
    jne .clr
    or [es:di], al
    ret
.clr:
    not al
    and [es:di], al
    ret

%ifdef GFX_VGA
%ifdef COLD_SLIDE                ; (the VGA rung's, ico_core_v's alone - and
                                ; HERE, below the 1bpp passes, so that
                                ; ico_core_bb falls into ico_bbpass on a
                                ; kernel whose VGA pass is .text's)
section .vga
%endif
; -----------------------------------------------------------------------------
; ico_pass - one masked pass over [ico_rows] rows of [ico_ww] words each.
;            Each word lands at bit offset CL in a 3-byte window at DI+2w;
;            zero mask bytes and byte columns past the row end are skipped.
;
; in:       SI -> word rows, DI = VRAM offset of the row's first byte,
;           CL = shift, CH = 8-shift, ES = VGA_SEG,
;           GC: Set/Reset enabled + color set, index register = 8
; outs:     DX = 0x3CF, the GC DATA port - a documented OUTPUT, not a
;           leftover. ico_core's second pen reaches 0x3CE with `dec dx` on the
;           strength of it, which is why the load is ABOVE the early-out
;           below: a fully-clipped icon has to leave the same DX as one that
;           drew.
;           preserves CX, DI; clobbers ax, bx, dx, si, bp
; -----------------------------------------------------------------------------
ico_vpass:                      ; ...ico_core_v's two pens, written once
    mov al, 0                   ; (kernel size pass 21, -7 with the tail jump
    out dx, ax                  ; there): GC0 = AH, the pass's colour, and the
    mov al, 8                   ; index left at GC8 (Bit Mask). DX = 0x3CE in;
    out dx, al                  ; it falls into the pass, whose outs are these
ico_pass:
    push di
    mov dx, 0x3CF               ; GC data port; index already 8 (Bit Mask)
    mov bp, [ico_rows]
    or  bp, bp
    jz .done                    ; degenerate record / fully clipped
.row:
    mov ax, [ico_col0]
    mov [ico_col], ax           ; running byte column (right-edge clip)
    mov ax, [ico_ww]
    mov [ico_wleft], ax
.word:
    lodsw                       ; AX = row word, MSB = leftmost pixel
    mov bx, ax
    shr bx, cl                  ; BH:BL = B0:B1
    xchg cl, ch
    shl ax, cl                  ; AL = B2 (low bits spilling into byte 3)
    xchg cl, ch
    mov ah, al                  ; stash B2

    mov al, bh                  ; --- byte 0, column [ico_col] ---
    or  al, al
    jz .b1
    cmp word [ico_col], ROW_BYTES
    jae .b1
    out dx, al
    xchg [es:di], al            ; load latches and write back in ONE: xchg
                                ; reads then writes, and every plane takes
                                ; Set/Reset (GC1 = 0Fh) so the byte written
                                ; is don't-care - font_char's latch idiom
.b1:
    mov al, bl                  ; --- byte 1, column +1 ---
    or  al, al
    jz .b2
    cmp word [ico_col], ROW_BYTES-1
    jae .b2
    out dx, al
    xchg [es:di+1], al
.b2:
    mov al, ah                  ; --- byte 2, column +2 ---
    or  al, al
    jz .wnext
    cmp word [ico_col], ROW_BYTES-2
    jae .wnext
    out dx, al
    xchg [es:di+2], al
.wnext:
    inc di                      ; next word of this row
    inc di
    add word [ico_col], 2
    dec word [ico_wleft]
    jnz .word
    add di, [ico_rowadv]        ; next scanline (80 - 2*wwords)
    dec bp
    jnz .row
.done:
    pop di
    ret
section .text
%endif                          ; ...end of the VGA icon pass

; =============================================================================
; THE INDEXED RECORD (SPEC.md 25.7) - the desktop's six volume icons
;
; ico_disk32, ico_disk14, ico_hdd14 and ico_hdd32 held 744 bytes of `dw` rows
; between them, and SPEC.md 26.4.1's 5.25" pair are two more pictures of the
; same kind: a diskette or a hard disk, at 32 rows and at 14 (SPEC.md 26.4).
; Enumerated, the six hold TWENTY-FIVE DISTINCT ROWS - and a diskette's mask
; is one row repeated.
;
; So they are runs over ONE shared pool: one byte a run, `pool row << 3 |
; count - 1`, the first `height` rows the runs produce being the mask table
; and the next `height` the data table - which is a plain record's own order,
; so what icon_draw_ix hands ico_draw_common IS a plain body. SPEC.md 25.7.3
; is why the split is 5 + 3 and not 4 + 4: sixteen rows stopped being enough
; at the fifth picture, and a second pool cost more than the longer runs do.
;
; A record is its HEIGHT and then its runs. The width byte every plain record
; carries is not stored: this kind is 32 px wide and only that, so the decoder
; writes the constant. 217 bytes for the six, pool included.
;
; A RUN DOES NOT CROSS THE MASK/DATA BOUNDARY. That costs a byte or two over
; letting it, and buys a source that reads as "these are the mask rows, these
; are the data rows" plus an assembly-time count of EACH HALF - a miscount
; inside one table that the other's compensates for is otherwise invisible
; until somebody looks at the icon. IHALF is that count; nothing below emits a
; byte the assembler has not counted, because a run stream is unreadable data
; and a wrong one draws a scrambled picture rather than failing to build. And
; a record must CLOSE both tables - IREC and IEND check the one before - since
; a record whose runs went missing entirely passes every per-table count there
; is and assembles to its height byte alone. That happened, once, while this
; block was being regenerated, and nothing failed until the listing was read.
;
; The runs were GENERATED from one list of rows and six pictures and checked
; against the pictures they replaced - which is why every run carries its row
; as a comment: the comment is the picture, the byte is the index.
; =============================================================================
%assign ICO_IXHALVES 2          ; "the previous record closed both tables" -
                                ; true before the first one
%macro IREC 1                   ; height: opens a record
  %if ICO_IXHALVES != 2
    %error "the record before this one did not close BOTH of its tables with IHALF - a record with no runs assembles to its height byte alone and draws whatever follows it"
  %endif
  %assign ICO_IXHALVES 0
  %if (%1) > ICO_IBUF_H
    %error "an indexed record taller than ico_ibuf holds: grow ICO_IBUF_H, which is the .bss cell as well as this test"
  %endif
    db %1
  %assign ICO_IXH   (%1)
  %assign ICO_IXROW 0
%endmacro

%macro IRUN 2                   ; pool row, repeat count
  %if (%1) > 31
    %error "a pool row index is 0..31 - it is the run byte's HIGH five bits"
  %endif
  %if (%1) >= ICO_POOL_N
    %error "this pool row index is past the end of ico_pool"
  %endif
  %if (%2) < 1 || (%2) > 8
    %error "a run is 1..8 rows - it is the run byte's LOW three bits, plus one"
  %endif
    db ((%1) << 3) | ((%2) - 1)
  %assign ICO_IXROW ICO_IXROW + (%2)
%endmacro

%macro IHALF 0                  ; ...and closes one table of exactly `height`
  %if ICO_IXROW != ICO_IXH
    %error "this table's runs do not add up to the record's height"
  %endif
  %assign ICO_IXROW 0
  %assign ICO_IXHALVES ICO_IXHALVES + 1
%endmacro

%macro IEND 0                   ; ...and after the LAST record, the same check
  %if ICO_IXHALVES != 2         ; IREC makes of the one before it
    %error "the last indexed record did not close BOTH of its tables with IHALF"
  %endif
%endmacro

; -----------------------------------------------------------------------------
; ico_pool - the twenty-five rows the six records are made of, four bytes
;            each. Indexed 0..31 by a run byte's high five bits; nothing past
;            ICO_POOL_N is defined, and IRUN refuses an index there, because
;            the bytes beyond are the first record read as art.
; -----------------------------------------------------------------------------
ico_pool:
    dw 0x3FFF, 0xFFFC           ;  0 IR_SOLID  ..############################..
    dw 0x2000, 0x0004           ;  1 IR_HOLLOW ..#..........................#..
    dw 0x2040, 0x0204           ;  2 IR_DSIDE  ..#......#............#......#..
    dw 0x2040, 0xF204           ;  3 IR_DSHUT  ..#......#......####..#......#..
    dw 0x207F, 0xFE04           ;  4 IR_DSBOT  ..#......##############......#..
    dw 0x27FF, 0xFFE4           ;  5 IR_DLTOP  ..#..######################..#..
    dw 0x2400, 0x0024           ;  6 IR_DLSIDE ..#..#....................#..#..
    dw 0x0000, 0x0000           ;  7 IR_BLANK  ................................
    dw 0x0C00, 0x0030           ;  8 IR_FEET   ....##....................##....
    dw 0x23FF, 0xFFC4           ;  9 IR_PLAT   ..#...####################...#..
    dw 0x241F, 0xF824           ; 10 IR_HHUB   ..#..#.....##########.....#..#..
    dw 0x27E7, 0xE7E4           ; 11 IR_BAYS   ..#..######..######..######..#..
    dw 0x247F, 0xFE24           ; 12 IR_RING   ..#..#...##############...#..#..
    dw 0x2480, 0x0124           ; 13 IR_FACE   ..#..#..#..............#..#..#..
    dw 0x2487, 0x8124           ; 14 IR_HUB    ..#..#..#....####......#..#..#..
    dw 0x2424, 0x2424           ; 15 IR_BAYSID ..#..#....#..#....#..#....#..#..
    dw 0x2000, 0x001C           ; 16 IR_NOTCHE ..#........................###..
    dw 0x2000, 0x0010           ; 17 IR_NOTCHS ..#........................#....
    dw 0x3FFF, 0xFFF0           ; 18 IR_NOTCHM ..##########################....
    dw 0x2007, 0xE004           ; 19 IR_HUBA   ..#..........######..........#..
    dw 0x200F, 0xF004           ; 20 IR_HUBB   ..#.........########.........#..
    dw 0x201C, 0x3804           ; 21 IR_HUBC   ..#........###....###........#..
    dw 0x2018, 0x18C4           ; 22 IR_HUBD   ..#........##......##...##...#..
    dw 0x2001, 0x8004           ; 23 IR_SLOTE  ..#............##............#..
    dw 0x2003, 0xC004           ; 24 IR_SLOTM  ..#...........####...........#..
ICO_POOL_N  equ ($ - ico_pool) / 4

IR_SOLID    equ  0
IR_HOLLOW   equ  1
IR_DSIDE    equ  2
IR_DSHUT    equ  3
IR_DSBOT    equ  4
IR_DLTOP    equ  5
IR_DLSIDE   equ  6
IR_BLANK    equ  7
IR_FEET     equ  8
IR_PLAT     equ  9
IR_HHUB     equ 10
IR_BAYS     equ 11
IR_RING     equ 12
IR_FACE     equ 13
IR_HUB      equ 14
IR_BAYSID   equ 15
IR_NOTCHE   equ 16
IR_NOTCHS   equ 17
IR_NOTCHM   equ 18
IR_HUBA     equ 19
IR_HUBB     equ 20
IR_HUBC     equ 21
IR_HUBD     equ 22
IR_SLOTE    equ 23
IR_SLOTM    equ 24
%if ICO_POOL_N > 32
  %error "ico_pool is indexed by five bits - thirty-two rows at most"
%endif

; -----------------------------------------------------------------------------
; ico_disk32 - 32x32 Mac-style 3.5" floppy, drawn with its LABEL at the top
;              and its SHUTTER on the bottom edge - the edge that goes into
;              the drive - which is the way ico_f525_32 stands too, so the two
;              diskettes on one desktop are the same object turned the same
;              way (SPEC.md 26.4.1). It is the old picture turned 180 degrees:
;              rows reversed and each one mirrored, which moves nothing but
;              the shutter's window. Mask = the solid silhouette, so the
;              desktop dither never bleeds through.
; -----------------------------------------------------------------------------
ico_disk32:
    IREC 32                    ; height

    ; --- mask: 32 rows, the white underlay 
    IRUN IR_SOLID,  8     ;  0.. 7  ..############################..
    IRUN IR_SOLID,  8     ;  8..15  ..############################..
    IRUN IR_SOLID,  8     ; 16..23  ..############################..
    IRUN IR_SOLID,  8     ; 24..31  ..############################..
    IHALF

    ; --- data: 32 rows, the picture 
    IRUN IR_SOLID,  1     ;  0      ..############################..
    IRUN IR_DLSIDE, 8     ;  1.. 8  ..#..#....................#..#..
    IRUN IR_DLSIDE, 7     ;  9..15  ..#..#....................#..#..
    IRUN IR_DLTOP,  1     ; 16      ..#..######################..#..
    IRUN IR_HOLLOW, 4     ; 17..20  ..#..........................#..
    IRUN IR_DSBOT,  1     ; 21      ..#......##############......#..
    IRUN IR_DSIDE,  1     ; 22      ..#......#............#......#..
    IRUN IR_DSHUT,  7     ; 23..29  ..#......#......####..#......#..
    IRUN IR_DSIDE,  1     ; 30      ..#......#............#......#..
    IRUN IR_SOLID,  1     ; 31      ..############################..
    IHALF

; -----------------------------------------------------------------------------
; ico_disk14 - the same diskette, 32 wide by 14 ROWS (SPEC.md 26.4)
;
; The CGA's pixels are 2.4:1 TALL - 640x200 on a 4:3 tube - so ico_disk32
; above renders 32 wide by about 77 high there: a stretched column, not a
; diskette. 14 rows is 33.6 real units against 32, which is square to within
; 5% and is also what a 3.5" diskette actually is (90 x 94mm).
;
; It is drawn and not squashed. Halving ico_disk32 by OR-ing row pairs was
; the cheap option and it thickens every 1px feature into 2 - the shutter
; window, the label box and the two vertical rules are all single lines, so
; what comes out is a blob with the diskette's outline. Selecting alternate
; rows loses them instead. The shutter keeps 3 rows of window and the label
; box 5 of interior, which is the proportion the 32-row icon has - and it is
; turned 180 degrees with it.
; -----------------------------------------------------------------------------
ico_disk14:
    IREC 14                    ; height

    ; --- mask: 14 rows, the white underlay 
    IRUN IR_SOLID,  8     ;  0.. 7  ..############################..
    IRUN IR_SOLID,  6     ;  8..13  ..############################..
    IHALF

    ; --- data: 14 rows, the picture 
    IRUN IR_SOLID,  1     ;  0      ..############################..
    IRUN IR_DLSIDE, 5     ;  1.. 5  ..#..#....................#..#..
    IRUN IR_DLTOP,  1     ;  6      ..#..######################..#..
    IRUN IR_HOLLOW, 1     ;  7      ..#..........................#..
    IRUN IR_DSBOT,  1     ;  8      ..#......##############......#..
    IRUN IR_DSHUT,  3     ;  9..11  ..#......#......####..#......#..
    IRUN IR_DSIDE,  1     ; 12      ..#......#............#......#..
    IRUN IR_SOLID,  1     ; 13      ..############################..
    IHALF

; -----------------------------------------------------------------------------
; ico_f525_32 - a 5.25" diskette, for a drive that takes one (SPEC.md 26.4.1).
;               What tells it from the 3.5" one at a glance is its features
;               rather than its outline: the label is a closed box, the hub
;               ring sits in the middle with the index hole beside it, the head
;               slot below that, and the write-protect notch is cut out of the
;               right-hand edge - so the mask is notched too, or the notch
;               would be a white block.
; -----------------------------------------------------------------------------
ico_f525_32:
    IREC 32                    ; height

    ; --- mask: 32 rows, the white underlay 
    IRUN IR_SOLID,  8     ;  0.. 7  ..############################..
    IRUN IR_SOLID,  1     ;  8      ..############################..
    IRUN IR_NOTCHM, 2     ;  9..10  ..##########################....
    IRUN IR_SOLID,  8     ; 11..18  ..############################..
    IRUN IR_SOLID,  8     ; 19..26  ..############################..
    IRUN IR_SOLID,  5     ; 27..31  ..############################..
    IHALF

    ; --- data: 32 rows, the picture 
    IRUN IR_SOLID,  1     ;  0      ..############################..
    IRUN IR_HOLLOW, 1     ;  1      ..#..........................#..
    IRUN IR_DLTOP,  1     ;  2      ..#..######################..#..
    IRUN IR_DLSIDE, 3     ;  3.. 5  ..#..#....................#..#..
    IRUN IR_DLTOP,  1     ;  6      ..#..######################..#..
    IRUN IR_HOLLOW, 1     ;  7      ..#..........................#..
    IRUN IR_NOTCHE, 1     ;  8      ..#........................###..
    IRUN IR_NOTCHS, 2     ;  9..10  ..#........................#....
    IRUN IR_NOTCHE, 1     ; 11      ..#........................###..
    IRUN IR_HOLLOW, 1     ; 12      ..#..........................#..
    IRUN IR_HUBA,   1     ; 13      ..#..........######..........#..
    IRUN IR_HUBB,   1     ; 14      ..#.........########.........#..
    IRUN IR_HUBC,   1     ; 15      ..#........###....###........#..
    IRUN IR_HUBD,   2     ; 16..17  ..#........##......##...##...#..
    IRUN IR_HUBC,   1     ; 18      ..#........###....###........#..
    IRUN IR_HUBB,   1     ; 19      ..#.........########.........#..
    IRUN IR_HUBA,   1     ; 20      ..#..........######..........#..
    IRUN IR_HOLLOW, 1     ; 21      ..#..........................#..
    IRUN IR_SLOTE,  1     ; 22      ..#............##............#..
    IRUN IR_SLOTM,  6     ; 23..28  ..#...........####...........#..
    IRUN IR_SLOTE,  1     ; 29      ..#............##............#..
    IRUN IR_HOLLOW, 1     ; 30      ..#..........................#..
    IRUN IR_SOLID,  1     ; 31      ..############################..
    IHALF

; -----------------------------------------------------------------------------
; ico_f525_14 - the 5.25" diskette at 32 x 14, for the CGA (SPEC.md 26.4)
;
; Drawn, for ico_disk14's reason. Fourteen rows cannot hold a boxed label
; AND a hub ring AND a slot, so the label is a solid bar - 2 rows, which is
; nearly five units tall on a 2.4:1 pixel - the notch is one row, the ring is
; 10 wide by 4 rows, round on that aspect, and the slot is 4 by 2, clear of
; the bottom edge or the two read as a T.
; -----------------------------------------------------------------------------
ico_f525_14:
    IREC 14                    ; height

    ; --- mask: 14 rows, the white underlay 
    IRUN IR_SOLID,  4     ;  0.. 3  ..############################..
    IRUN IR_NOTCHM, 1     ;  4      ..##########################....
    IRUN IR_SOLID,  8     ;  5..12  ..############################..
    IRUN IR_SOLID,  1     ; 13      ..############################..
    IHALF

    ; --- data: 14 rows, the picture 
    IRUN IR_SOLID,  1     ;  0      ..############################..
    IRUN IR_HOLLOW, 1     ;  1      ..#..........................#..
    IRUN IR_DLTOP,  2     ;  2.. 3  ..#..######################..#..
    IRUN IR_NOTCHS, 1     ;  4      ..#........................#....
    IRUN IR_HUBB,   1     ;  5      ..#.........########.........#..
    IRUN IR_HUBD,   2     ;  6.. 7  ..#........##......##...##...#..
    IRUN IR_HUBB,   1     ;  8      ..#.........########.........#..
    IRUN IR_HOLLOW, 1     ;  9      ..#..........................#..
    IRUN IR_SLOTM,  2     ; 10..11  ..#...........####...........#..
    IRUN IR_HOLLOW, 1     ; 12      ..#..........................#..
    IRUN IR_SOLID,  1     ; 13      ..############################..
    IHALF

; -----------------------------------------------------------------------------
; ico_hdd14 - the hard disk at the same 32 x 14 (SPEC.md 26.4)
;
; ico_hdd32's three stacked sections - platter, bays, feet - in the rows
; there are for them: one platter with its hub, one row of three bays, and
; the two feet that make it sit on a desk rather than float.
; -----------------------------------------------------------------------------
ico_hdd14:
    IREC 14                    ; height

    ; --- mask: 14 rows, the white underlay 
    IRUN IR_BLANK,  1     ;  0      ................................
    IRUN IR_SOLID,  8     ;  1.. 8  ..############################..
    IRUN IR_SOLID,  4     ;  9..12  ..############################..
    IRUN IR_FEET,   1     ; 13      ....##....................##....
    IHALF

    ; --- data: 14 rows, the picture 
    IRUN IR_BLANK,  1     ;  0      ................................
    IRUN IR_SOLID,  1     ;  1      ..############################..
    IRUN IR_HOLLOW, 1     ;  2      ..#..........................#..
    IRUN IR_PLAT,   1     ;  3      ..#...####################...#..
    IRUN IR_DLSIDE, 1     ;  4      ..#..#....................#..#..
    IRUN IR_HHUB,   1     ;  5      ..#..#.....##########.....#..#..
    IRUN IR_DLSIDE, 1     ;  6      ..#..#....................#..#..
    IRUN IR_PLAT,   1     ;  7      ..#...####################...#..
    IRUN IR_SOLID,  1     ;  8      ..############################..
    IRUN IR_HOLLOW, 1     ;  9      ..#..........................#..
    IRUN IR_BAYS,   2     ; 10..11  ..#..######..######..######..#..
    IRUN IR_SOLID,  1     ; 12      ..############################..
    IRUN IR_FEET,   1     ; 13      ....##....................##....
    IHALF

; -----------------------------------------------------------------------------
; ico_hdd32 - 32 wide by 26 ROWS: the drive body, a platter face and two feet.
;             What a driver-backed volume gets on the desktop (SPEC.md 26), so
;             a hard disk never reads as a floppy that will not eject.
;
; It was 32 rows, and the last six were BLANK in both tables - no white, no
; black, so the desktop showed through and the draw wrote nothing there. A
; record that stops at row 25 draws exactly the same pixels in fewer rows and
; two fewer runs; the zone's height is desk_zh1's, not the record's, so
; nothing that lays the desktop out moves. Row 0 stays blank: it is the
; icon's top margin, and cutting it would move the picture up.
; -----------------------------------------------------------------------------
ico_hdd32:
    IREC 26                    ; height

    ; --- mask: 26 rows, the white underlay 
    IRUN IR_BLANK,  1     ;  0      ................................
    IRUN IR_SOLID,  8     ;  1.. 8  ..############################..
    IRUN IR_SOLID,  8     ;  9..16  ..############################..
    IRUN IR_SOLID,  7     ; 17..23  ..############################..
    IRUN IR_FEET,   2     ; 24..25  ....##....................##....
    IHALF

    ; --- data: 26 rows, the picture 
    IRUN IR_BLANK,  1     ;  0      ................................
    IRUN IR_SOLID,  1     ;  1      ..############################..
    IRUN IR_HOLLOW, 1     ;  2      ..#..........................#..
    IRUN IR_PLAT,   1     ;  3      ..#...####################...#..
    IRUN IR_DLSIDE, 1     ;  4      ..#..#....................#..#..
    IRUN IR_RING,   1     ;  5      ..#..#...##############...#..#..
    IRUN IR_FACE,   2     ;  6.. 7  ..#..#..#..............#..#..#..
    IRUN IR_HUB,    2     ;  8.. 9  ..#..#..#....####......#..#..#..
    IRUN IR_FACE,   2     ; 10..11  ..#..#..#..............#..#..#..
    IRUN IR_RING,   1     ; 12      ..#..#...##############...#..#..
    IRUN IR_DLSIDE, 1     ; 13      ..#..#....................#..#..
    IRUN IR_PLAT,   1     ; 14      ..#...####################...#..
    IRUN IR_HOLLOW, 1     ; 15      ..#..........................#..
    IRUN IR_SOLID,  1     ; 16      ..############################..
    IRUN IR_HOLLOW, 1     ; 17      ..#..........................#..
    IRUN IR_BAYS,   1     ; 18      ..#..######..######..######..#..
    IRUN IR_BAYSID, 2     ; 19..20  ..#..#....#..#....#..#....#..#..
    IRUN IR_BAYS,   1     ; 21      ..#..######..######..######..#..
    IRUN IR_HOLLOW, 1     ; 22      ..#..........................#..
    IRUN IR_SOLID,  1     ; 23      ..############################..
    IRUN IR_FEET,   2     ; 24..25  ....##....................##....
    IHALF
    IEND

; -----------------------------------------------------------------------------
; ico_app16 - 16x16 generic application: a diamond outline with a filled
;             square at the center; mask = the solid diamond silhouette.
;
; data (black pixels):                mask (white underlay):
;   .......##.......                    .......##.......
;   ......#..#......                    ......####......
;   .....#....#.....                    .....######.....
;   ....#......#....                    ....########....
;   ...#........#...                    ...##########...
;   ..#..........#..                    ..############..
;   .#....####....#.                    .##############.
;   #.....####.....#                    ################
;   #.....####.....#                    ################
;   .#....####....#.                    .##############.
;   ..#..........#..                    ..############..
;   ...#........#...                    ...##########...
;   ....#......#....                    ....########....
;   .....#....#.....                    .....######.....
;   ......#..#......                    ......####......
;   .......##.......                    .......##.......
; -----------------------------------------------------------------------------
ico_app16:
    db 1, 16                    ; wwords, height

    ; --- mask: solid diamond --------------------------------------------------
    dw 0x0180                   ;  0  .......##.......
    dw 0x03C0                   ;  1  ......####......
    dw 0x07E0                   ;  2  .....######.....
    dw 0x0FF0                   ;  3  ....########....
    dw 0x1FF8                   ;  4  ...##########...
    dw 0x3FFC                   ;  5  ..############..
    dw 0x7FFE                   ;  6  .##############.
    dw 0xFFFF                   ;  7  ################
    dw 0xFFFF                   ;  8  ################
    dw 0x7FFE                   ;  9  .##############.
    dw 0x3FFC                   ; 10  ..############..
    dw 0x1FF8                   ; 11  ...##########...
    dw 0x0FF0                   ; 12  ....########....
    dw 0x07E0                   ; 13  .....######.....
    dw 0x03C0                   ; 14  ......####......
    dw 0x0180                   ; 15  .......##.......

    ; --- data: diamond outline + center square --------------------------------
    dw 0x0180                   ;  0  .......##.......
    dw 0x0240                   ;  1  ......#..#......
    dw 0x0420                   ;  2  .....#....#.....
    dw 0x0810                   ;  3  ....#......#....
    dw 0x1008                   ;  4  ...#........#...
    dw 0x2004                   ;  5  ..#..........#..
    dw 0x43C2                   ;  6  .#....####....#.
    dw 0x83C1                   ;  7  #.....####.....#
    dw 0x83C1                   ;  8  #.....####.....#
    dw 0x43C2                   ;  9  .#....####....#.
    dw 0x2004                   ; 10  ..#..........#..
    dw 0x1008                   ; 11  ...#........#...
    dw 0x0810                   ; 12  ....#......#....
    dw 0x0420                   ; 13  .....#....#.....
    dw 0x0240                   ; 14  ......#..#......
    dw 0x0180                   ; 15  .......##.......



; --- SPEC.md 25.6: the two colours a record is drawn in ----------------------
; The mask pass lays [ico_c1] and the data pass draws [ico_c2] over it. They
; were CWHITE and CBLACK, written into GC0 as immediates, which is every icon
; in the system and is not every 1bpp SHAPE the pass can draw: a pressed
; control is the same shape with the two exchanged, and a disabled one wants
; the overlay in CDGRAY (SPEC.md 47).
;
; ONE-SHOT, like gfx_blit1_pen (SPEC.md 5.4.2.2): icon_pen sets the pair and
; ico_core puts it back on the way out, so a caller that does not set it gets
; the icon pair and no icon site had to change.
ico_c1:     db CWHITE           ; the mask pass's colour: the underlay
ico_c2:     db CBLACK           ; ...and the data pass's: the picture
%if ico_c2 - ico_c1 != 1
  %error "ico_c1/ico_c2 must stay adjacent: icon_pen sets both in one word store"
%endif

; OSAPI_ICON_PEN - set the pair the NEXT icon_draw uses (SPEC.md 25.6)
; in AL = the mask pass's colour, AH = the data pass's; nothing else touched,
; flags included. AN INLINE CELL (SPEC.md 20.3): `mov [cs:ico_c1], ax / retf`
; is the whole routine, so there is no body here.


section .bss
%if FONT7_STRIDE*11 > ICO_IBUF_SZ
  %error "seven-row run and packed fallback exceed shared icon scratch"
%endif
%if FONT_RN_MAX*2 + 16 > ICO_IBUF_SZ
  %error "font_run_x's glyph table and edge bytes are a union with ico_ibuf (font.inc) and no longer fit it"
%endif
%if ICO_STAGE_SZ > ICO_IBUF_SZ
  %error "ico_ibuf is the taller of the pair and sizes the cell (SPEC.md 25.7.2) - ICO_STAGE_SZ has outgrown it"
%endif
ico_ibuf:                       ; ONE BUFFER, TWO NAMES (SPEC.md 25.7.2): the
ico_stage:                      ; indexed kind's decode target and the X slot's
                                ; record stage. SPEC.md 25.6.1's argument for
                                ; there being ONE stage is the whole of the
                                ; argument for their sharing - every caller is
                                ; under the gfx lock and nothing in a drawing
                                ; path re-enters, so a second stager cannot
                                ; start between the first's copy and its
                                ; passes. Neither ISR that draws touches an
                                ; icon: the mouse's draws the pointer.
                                ; tests/icoclip.py reports the SPAN of .bss a
                                ; draw moves, from here across 512 bytes,
                                ; because a decoder that mis-sizes its buffer
                                ; writes into the cells below and the pixels
                                ; can be perfect while it does
    resb ICO_IBUF_SZ
ico_ww      resw 1              ; current record: words per row
ico_h       resw 1              ; current record: total rows
ico_rows    resw 1              ; rows after vertical clip
ico_rb      resw 1              ; bytes per icon row (2 * wwords)
%ifdef GFX_VGA
ico_rowadv  resw 1              ; DI advance after a row (80 - 2*wwords)
%endif
ico_maskp   resw 1              ; -> first (unclipped) mask row
ico_datap   resw 1              ; -> first (unclipped) data row
ico_col0    resw 1              ; base byte column (x / 8)
%ifdef GFX_VGA                  ; (ico_pass is the VGA pass's alone)
ico_col     resw 1              ; running byte column inside ico_pass.
%endif                          ; ico_pass_bb's is DL and its limit DH, so it
                                ; has no cell here at all
ico_wleft   resw 1              ; words left in the current row
ico_x       resw 1              ; requested x
ico_y       resw 1              ; requested y, clamped to 0 after top clip
ico_bbop    resb 1              ; bb pass: 0 = or (white), 0FFh = and-not (black)
%ifdef OS88_SHORTCUTS
; --- a desktop cell's COMPOSE band (SPEC.md 26.9.9) ---------------------------
; desk_col lays the ground into ico_band, sets [ico_bnd], draws its picture -
; every icon entry lands in ico_band_x instead of on the glass - and puts the
; band down with ONE gfx_blit1, so no pixel of the picture column is written
; twice. 1 = white, 0 = black, bit 7 leftmost, ICO_BSTR bytes a row.
ICO_BSTR    equ 4               ; 32 px: the picture column, on the byte grid
ICO_BROWS   equ 34              ; the picture box and the gap under it: 32 +
                                ; DESK_ZGAP, asserted in desk.inc where that
                                ; is defined (a resb wants it on pass one)
ico_bnd     resb 1              ; 1 = icon draws go to the band
ico_bx0     resw 1              ; the band's screen x (a multiple of 8)...
ico_by0     resw 1              ; ...and y
ico_bh      resw 1              ; its rows, <= ICO_BROWS
; THE BAND IS THE TOP OF ico_ibuf: nothing else needs that buffer while a cell
; composes. The indexed kind writes straight into the band there (icon_draw_ix
; .band), icon_draw_x's stage is the buffer's first ICO_STAGE_SZ bytes, and
; desk_cap's caption reuses the whole buffer only once the column is on the
; glass
ico_band    equ ico_ibuf + ICO_IBUF_SZ - ICO_BSTR * ICO_BROWS
%if ICO_IBUF_SZ - ICO_BSTR * ICO_BROWS < ICO_STAGE_SZ
  %error "ico_band shares ico_ibuf with icon_draw_x's stage and must clear it"
%endif
%endif
section .text
