; =============================================================================
; os8088 - apps/regulus/rr3dp.inc - REGULUS RUN, R3D's paths onto a PAGE
;
; Two builds draw a page rather than COMPOSE (R3_PG): R3DP, the planar one
; below, and R3DH (R3_HC), the 1bpp one onto the hidden HERCULES page
; (docs/REGULUS-SPEC.md 8.4), which runs COMPOSE's cores, spans and walks with
; the card's row step and needs from this file only what every page needs -
; the clear, the history by page and the frame's start and end - and the
; card's row arithmetic (r3_hgeom). Everything else here is planar's.
;
; %included by rr3d.asm. VP's mode 0Dh (docs/REGULUS-SPEC.md 8.3): R3D draws
; the frame STRAIGHT INTO THE HIDDEN VRAM PAGE - COMPOSE's RRD_HSEG - in
; sixteen colours, and keeps no list: VP flips to the page instead of copying
; anything. tools/rrrender.py is still the specification: the view of the
; page drawn is byte for byte rrrender's Frame.planes().
;
; THE GRAPHICS CONTROLLER (3CEh). A colour is set/reset (index 0) with every
; plane enabled (index 1 = 0Fh), so one byte written covers eight pixels in
; all four planes: a span's middle is REP STOSB. Its end bytes are masked:
;   VGA  write mode 3 (index 5 = 3), bit mask FFh: the byte WRITTEN is the
;        mask, after a read that loads the latches - no port write a row
;   EGA  write mode 0 and the bit mask register (index 8): three port writes
;        a row, and DX is the edges' fractions, so it is saved round them
; RRGF_VGA picks; the EGA path runs on a VGA too. The erase runs in write
; mode 0 with set/reset 0, so COMPOSE's erase code (zeros) blacks a page.
; Between verbs the controller is at REST (REGULUS-SPEC 8.3): write mode 0,
; set/reset off, bit mask FFh - r3_pend puts it back.
;
; HISTORY BY PAGE. A page shows the frame before last, so the frame drawn
; into it erases what IT held: r3_prv, the dust (r3_dkp) and the lines'
; pieces (r3_lpp, r3_lnp) of two frames ago. The other page's set is parked
; in r3_k*, and r3_hswap trades the two when the hidden page is not the one
; the live set belongs to (r3_hown). Three dust and piece buffers: this
; frame's, and one each page holds.
; =============================================================================

%if R3_P16
GC_PORT     equ 3CEh

; r3_pgeom - r3_setgeom's: the card's cores, patchers and line walks (a
; VGA's or an EGA's)
r3_pgeom:
    push ds
    pop es
    mov si, r3_cvte                 ; an EGA's mode 0Dh...
    mov ax, r3_lwalke
    cmp byte [r3_vga], 0
    je .t
    mov si, r3_cvtv                 ; ...a VGA's
    mov ax, r3_lwalkv
.t:
    mov di, r3_cvtt                 ; (the cores and the patchers lie together)
    mov cx, 6
    rep movsw
    mov [..@r3_cp8 - 2], ax
    mov ax, [r3_w]                  ; the planar cores' view width and stride
    mov [r3p_vclip.w - 2], ax
    mov [r3p_eclip.w - 2], ax
    mov al, [r3_stride]
    mov [r3p_vclip.sb + 2], al
    mov [r3p_vfree.sb + 2], al
    mov [r3p_eclip.sb + 2], al
    mov [r3p_efree.sb + 2], al
    mov cx, [r3_w]                  ; THE MASKS TURNED ROUND: the planar
    add cx, 2 * R3_XM               ; cores write the bits a span TAKES
    mov si, -2 * R3_XM              ; (r3_lm by x0, r3_rt's high byte by x1,
.m:                                 ; the margins too, 11.3.3.2)
    not byte [r3_lm + si]
    not byte [r3_rt + 1 + si]
    inc si
    inc si
    loop .m
    not byte [r3_rt + 1 + si]       ; (r3_rt is one entry longer)
    ret

; r3_gcrest - the graphics controller at rest. Clobbers AX, DX.
r3_gcrest:
    mov dx, GC_PORT
    mov ax, 0005h                   ; write mode 0, read mode 0
    out dx, ax
    mov ax, 0F07h                   ; every plane cared about (r3_dplotp's 0)
    out dx, ax
    mov ax, 0001h                   ; set/reset off
    out dx, ax
    mov ax, 0FF08h                  ; every bit
    out dx, ax
    ret

; r3_gcerase - write mode 0, set/reset 0 on every plane: whatever is written
; is black. Clobbers AX, DX.
r3_gcerase:
    mov dx, GC_PORT
    mov ax, 0005h
    out dx, ax
    mov ax, 0000h
    out dx, ax
    mov ax, 0F01h
    out dx, ax
    mov ax, 0FF08h
    out dx, ax
    ret

%endif

; r3_pclear - r3_setgeom's last step on a page: both pages' views black, no
; history on either (the mode set cleared the card - the BIOS's, not a
; contract: SPEC.md 53.10; a Hercules' page 1 not at all - and the shell may
; have drawn round the view). One page (RRG_VSEG1 0): that one
r3_pclear:
%if R3_P16
    call r3_gcerase
%endif
    mov bx, [G(RRG_VSEG)]
    call .pg
    mov bx, [G(RRG_VSEG1)]          ; (a segment, never VSEG + a step)
    or bx, bx
    jz .one
    call .pg
.one:
%if R3_P16
    call r3_gcrest
%endif
    xor ax, ax                      ; the parked set: nothing, and its buffers
    mov [r3_hown], ax
    mov di, r3_kprv
    push ds
    pop es
    mov cx, R3_HSZ / 2
    rep stosw
    mov [r3_kndp], al
    mov [r3_kpnln], al
    mov word [r3_kdkp], r3_dkC
    mov word [r3_klpp], r3_lpC
    mov word [r3_klnp], r3_lnC
    ret
.pg:
    mov es, bx
    mov si, r3_rowtab
    mov bp, [r3_h]
    mov dx, [r3_w]
    mov cl, 4
    shr dx, cl                      ; words a row
    xor ax, ax
.r:
    mov di, [si]
    inc si
    inc si
    mov cx, dx
    rep stosw
    dec bp
    jnz .r
    ret

; r3_pbeg - a planar frame's start (before the erase): [r3_dseg] = the hidden
; page, its own history live, the controller set for the erase
r3_pbeg:
    mov es, [r3_dseg]
    mov ax, [es:RRD_HSEG]
    mov [r3_dseg], ax
    cmp ax, [r3_hown]
    je .h
    mov [r3_hown], ax
    call r3_hswap
.h:
%if R3_P16
    mov word [r3_pink], 0FFFFh      ; set/reset is nobody's colour yet
    mov word [r3_pink + 2], 0FFFFh
    jmp r3_gcerase
%else
    ret
%endif

; r3_hswap - the live history and the parked one trade places
r3_hswap:
    mov si, r3_prv
    mov di, r3_kprv
    mov cx, R3_NSLOT * 2            ; (R3_HSZ / 2 while interlace-aware)
..@r3_ilp_h    equ $ - 2
.b:
    mov ax, [si]
    xchg ax, [di]
    mov [si], ax
    inc si
    inc si
    inc di
    inc di
    loop .b
    mov al, [r3_ndp]
    xchg al, [r3_kndp]
    mov [r3_ndp], al
    mov al, [r3_pnln]
    xchg al, [r3_kpnln]
    mov [r3_pnln], al
    mov ax, [r3_dkp]
    xchg ax, [r3_kdkp]
    mov [r3_dkp], ax
    mov ax, [r3_lpp]
    xchg ax, [r3_klpp]
    mov [r3_lpp], ax
    mov ax, [r3_lnp]
    xchg ax, [r3_klnp]
    mov [r3_lnp], ax
    ret

; r3_pend - r3_dirty's, planar: no list. The controller at rest, the page
; marked drawn for VP's present, and this frame's history becomes the page's
; (r3_dswap: the buffers trade as COMPOSE's do)
r3_pend:
%if R3_P16
    call r3_gcrest
%endif
    mov es, [rr_ctx + RRC_COMPOSE]
    mov byte [es:RRD_DREW], 1
    jmp r3_dswap

%if R3_HC
; -----------------------------------------------------------------------------
; THE HERCULES CARD (R3DH, REGULUS-SPEC 8.4). A screen row Y is at (Y & 3) x
; 2000h + (Y >> 2) x 90 of its page, so the step a row down is a BANK, 2000h,
; but from bank 3, where it is 2000h - 8000h + 90 (R3HSTEP): on the page, at
; 0..7FFFh of ITS OWN segment (page 1 is a segment of its own, RRG_VSEG1, so
; both pages have the same offsets), adding the bank to a bank-3 row is the
; one way to reach 8000h, and the SIGN says so - `add` then `jns`, a wrap of
; R3_HWRAP (8000h - 90) on one row in four. The view's VY is 0 mod 4
; (r3_hgeom refuses another), so a view row's bank is its own y & 3 and the
; raster cores' even phase never wraps. A TESTED line walk may run off the
; screen, where the sign means nothing, so it steps by the new row's bank out
; of a table (R3YT): modular arithmetic, true for any row.
; -----------------------------------------------------------------------------
R3_HBANK    equ 2000h
R3_HWRAP    equ 8000h - 90

; r3_hgeom - r3_setgeom's on the card: the geometry the arithmetic assumes
; (four banks of 2000h, 90 bytes a bank row, VY = 0 mod 4), each view row's
; offset, the row step a bank. CF=1 = not this card. Clobbers AX, CX, DX, DI
r3_hgeom:
    cmp byte [G(RRG_BANKS)], 4
    jne .no
    cmp word [G(RRG_SSTRIDE)], 90
    jne .no
    test byte [G(RRG_VY)], 3
    jnz .no
    mov word [r3_stride], R3_HBANK
    mov word [r3_fst], R3_HBANK
    mov di, r3_rowtab
    xor cx, cx
.r:
    mov ax, cx
    call r3_hrow
    mov [di], ax
    inc di
    inc di
    inc cx
    cmp cx, [r3_h]
    jbe .r
    clc
    ret
.no:
    stc
    ret

; r3_hrow - AX = a view row, ANY (off the view too: a line's walk starts
; where its end is) -> AX = the card offset of its byte 0 (VXB). Clobbers DX
r3_hrow:
    add ax, [G(RRG_VY)]             ; (r3_hvy while a SUB-WINDOW is set, 17.9)
..@r3_hry:
    push cx
    mov cx, ax
    sar ax, 1
    sar ax, 1
    mov dx, 90
    imul dx                         ; (Y >> 2) x 90, modulo 64K
    and cx, 3
    ror cx, 1                       ; (Y & 3) << 13
    ror cx, 1
    ror cx, 1
    add ax, cx
    add ax, [G(RRG_VXB)]            ; (r3_hvxb likewise)
..@r3_hrx:
    pop cx
    ret

; r3_hlset - r3_line's .gen: the walk's row steps on the card, by [r3_lsy]
; (r3_lst is the bank already: r3_stride). Keeps every register
r3_hlset:
    cmp word [r3_lsy], 0
    jl .up
    mov word [r3_lstt], r3_hstdn
    mov word [r3_lfix], R3_HWRAP
    ret
.up:
    mov word [r3_lstt], r3_hstup
    mov word [r3_lfix], -R3_HWRAP
    ret
; a tested walk's step INTO a row of bank b (R3YT): down from b - 1, up from
; b + 1 - each a bank, but into bank 0 from 3 above and into 3 from 0 below
r3_hstdn:   dw 90 - 6000h, R3_HBANK, R3_HBANK, R3_HBANK
r3_hstup:   dw -R3_HBANK, -R3_HBANK, -R3_HBANK, 6000h - 90
%endif

%if R3_P16
; r3_dplotp - this frame's dust on the page: each record's pixel (the bits
; not kept) in its colour. ES = the page; the erase left write mode 0. On a
; VGA this is where write mode 3 begins: the raster and the lines follow.
r3_dplotp:
    mov dx, GC_PORT
    cmp byte [r3_vga], 0
    je .e0
    mov ax, 0B05h                   ; VGA: write mode 3 and read mode 1, from
    out dx, ax                      ; here to r3_pend...
    mov ax, 0007h                   ; ...no plane cared about: a read is FFh,
    out dx, ax                      ; so AND [page], mask writes the mask
.e0:
    mov cl, [r3_ndc]
    or cl, cl
    jz r3_dplotp0.x
    mov si, [r3_dkc]
r3_dplotp0:                         ; (r3_fddraw's entry: CL records at SI, DX
    mov ch, 0FFh                    ; the port) CH = set/reset's colour (none yet)
    cmp byte [r3_vga], 0
    je .e
.v:
    mov bx, [si]                    ; BX = the byte
    mov ax, [si + 2]                ; AL = the bits kept, AH = the colour
    add si, R3_DKSZ
    cmp ah, ch
    je .v1
    mov ch, ah
    push ax
    xor al, al
    out dx, ax                      ; set/reset = the colour
    pop ax
.v1:
    not al
    and [es:bx], al                 ; (the latches, and the mask written)
    dec cl
    jnz .v
.x:
    ret
.e:                                 ; EGA: the bit mask a pixel
    mov bx, [si]
    mov ax, [si + 2]
    add si, R3_DKSZ
    cmp ah, ch
    je .e1
    mov ch, ah
    push ax
    xor al, al
    out dx, ax
    pop ax
.e1:
    not al
    mov ah, al
    mov al, 8
    out dx, ax
    or [es:bx], al                  ; (the latches; the data is set/reset's)
    dec cl
    jnz .e
    mov ax, 0FF08h
    out dx, ax
    ret

; r3p_patch - a face's ink: SI = the ink x 4 (the planar format's r3_inks is
; 0: an ink is one byte, rr_ink_p16, not four). Set/reset takes its colour,
; and both cores' r3_pink with it: the colour is the controller's, not a
; core's code.
r3p_patch:
    shr si, 1
    shr si, 1
    mov ax, si                      ; (r3_pink holds the INK, as r3_drawobj
    mov [r3_pink], al               ; compares it)
    mov [r3_pink + 2], al
    mov ah, [rr_ink_p16 + si]
    xor al, al
    mov dx, GC_PORT
    out dx, ax
    ret

; -----------------------------------------------------------------------------
; THE PLANAR ROW. R3PBODY %1: DI = the first byte's offset on the page, AH =
; the bits of it the span TAKES, CL = bytes after the first, CH = the last
; byte's bits taken (r3_pgeom turns r3_lm's and r3_rt's masks round on a
; page: planar's are the bits drawn, not the bits kept), set/reset = the
; colour. %1 = 1 a VGA, 0 an EGA. Ends at %%done; clobbers AX, CX, DI (and
; DX's value is kept).
;   VGA  write mode 3 and READ MODE 1 with no plane cared about (r3_dplotp):
;        a read is FFh and loads the latches, so `AND [ES:DI], mask` is the
;        latch load and the write of the mask in one instruction, the mask
;        kept
;   EGA  write mode 0, set/reset on every plane: the data written is not
;        used, so `OR [ES:DI], AL` is the latch load and the write
; -----------------------------------------------------------------------------
%macro R3PBODY 1
    dec cl
    js %%one
 %if %1
    and [es:di], ah                 ; the first byte (the mask: the bits taken)
    inc di
    mov ah, ch
    xor ch, ch                      ; CX = the middle's bytes
    mov al, 0FFh
    rep stosb                       ; the middle: 8 pixels a byte
    and [es:di], ah
    jmp short %%done
%%one:
    and ah, ch                      ; one byte: what both ends take
    and [es:di], ah
 %else
    push dx
    mov dx, GC_PORT
    mov al, 8
    out dx, ax                      ; the bit mask: the first byte's
    or [es:di], al
    mov ah, ch
    xor ch, ch                      ; CX = the middle's bytes
    inc cx
    push di
    add di, cx
    out dx, ax                      ; ...the last byte's (AL still 8)
    or [es:di], al
    pop di
    inc di
    dec cx
    jz %%nm
    mov ax, 0FF08h                  ; ...and every bit, the middle
    out dx, ax
    rep stosb
%%nm:
    pop dx
    jmp short %%done
%%one:
    push dx
    mov dx, GC_PORT
    and ah, ch
    mov al, 8
    out dx, ax
    or [es:di], al
    pop dx
 %endif
%%done:
%endmacro

; THE PLANAR CORES: r3_poly's contract (rr3d.asm, THE RASTER CORES) with one
; row - a colour has no row pattern - entered at the core for an even row and
; at .p1 for an odd one. .pj is the row's jump back, after the end test: so
; every row passes it, and r3_lace aims it at .k instead while an INTERLACED
; backdrop is drawn (11.3.1): the row after a drawn one is stepped past, and
; an odd row's entry starts there. %1 = the core, %2 = 1: it clamps x, %3 =
; 1 a VGA, 0 an EGA.
;   THE STEP is immediates (.s): both edges' slopes, patched by r3_lnext
;   and r3_rnext (R3PSLOPE, 11.3.3.2), the whole pixels a byte (their CBW)
;   A VGA's free core keeps AL = FFh from its entry to its end (nothing in its
;   row writes AL): the middle's REP STOSB needs no load
%macro R3PCORE 3
 %if %2                             ; (before the entry: in reach of a short
%%fl:                               ; jump from the row)
    xor ax, ax
    jmp short %%al
%%fr:
    mov cx, [r3_w]
    jmp short %%ar
 %endif
 %if %3
%%one:
    and ah, ch                      ; one byte: what both ends take
    jmp short %%last
 %endif
%1:
 %if %3 && !%2
    mov al, 0FFh                    ; (the middle's byte, the whole segment)
 %endif
.p:
 %if %2
    mov ax, si
    mov cx, bp
    or ax, ax
    js %%fl
%%al:
    cmp cx, strict word 0           ; W
.w:
    jg %%fr
%%ar:
    cmp ax, cx
    jge .s
    shl cx, 1
    mov di, cx
    mov cx, [r3_rt + di]            ; CL = last byte, CH = its bits taken
    shl ax, 1
    xchg ax, di
 %else
    cmp si, bp                      ; (no clamp: the edges index the tables)
    jge .s
    mov di, bp
    shl di, 1
    mov cx, [r3_rt + di]            ; CL = last byte, CH = its bits taken
    mov di, si
    shl di, 1
 %endif
    mov ah, [r3_lm + di]            ; AH = the first byte's bits taken
    mov di, [r3_lb + di]            ; DI = the first byte
    sub cx, di                      ; CL = bytes after the first
    add di, bx
 %if %3
    dec cl
    js %%one
    and [es:di], ah                 ; the first byte (R3PBODY's VGA way)
    inc di
    mov ah, ch
    xor ch, ch
  %if %2
    mov al, 0FFh
  %endif
    rep stosb
%%last:
    and [es:di], ah
 %else
    R3PBODY 0
 %endif
.s:
    add dh, strict byte 0           ; the left edge's slope, PATCHED (r3_lnext,
.lf:                                ; R3PSLOPE: 11.3.3.2) - its whole pixels a
    adc si, strict byte 0           ; byte, r3_lnext's CBW
.li:
    add dl, strict byte 0           ; ...and the right's (r3_rnext)
.rf:
    adc bp, strict byte 0
.ri:
.sb:
    add bx, byte 0                  ; STRIDE (the card's)
    cmp bx, strict word 0           ; the segment's end, PATCHED (r3p_seg: an
.be:                                ; immediate, not a word of memory a row)
 %if %3
.pj:
    jne .p                          ; PATCHED (r3_lace): its displacement to .k
 %else                              ; while an interlaced backdrop is drawn
    je .e                           ; (the EGA's row is too long for a short)
.pj:
    jmp strict near .p              ; PATCHED likewise: its operand
 %endif
.e:
    jmp r3p_segend
.k:                                 ; INTERLACED (11.3.1): the row after a
    add dh, [r3_le + E_DF]          ; drawn one, stepped past and not drawn -
    adc si, [r3_le + E_DI]          ; and where a segment that starts on an
    add dl, [r3_re + E_DF]          ; odd row enters (r3_cvtt, r3_lace)
    adc bp, [r3_re + E_DI]
 %if %3 && !%2
    mov al, 0FFh                    ; (the free core's middle byte)
 %endif
    add bx, [r3_stride]
    cmp bx, [.be - 2]               ; (the row's own immediate, read)
    je .e
    jmp .p
 %if %3 && (.k - (.pj + 2)) > 127
  %error "R3PCORE: .k is out of the row's short jump"
 %endif
%endmacro

    R3PCORE r3p_vclip, 1, 1
    R3PCORE r3p_vfree, 0, 1
    R3PCORE r3p_eclip, 1, 0
    R3PCORE r3p_efree, 0, 0
%if r3p_vclip.li - r3p_vclip.lf != 3 || r3p_vclip.rf - r3p_vclip.lf != 6 || r3p_vclip.ri - r3p_vclip.lf != 9 || r3p_vfree.ri - r3p_vfree.lf != 9 || r3p_eclip.ri - r3p_eclip.lf != 9 || r3p_efree.li - r3p_efree.lf != 3 || r3p_efree.ri - r3p_efree.lf != 9
 %error "r3_skdraw: a planar core's four slope bytes are 3 apart"
%endif
R3P_BEO     equ (r3p_vclip.be - 2) - (r3p_vclip.lf - 1) ; (r3_pcore: the end's
%if (r3p_vfree.be - r3p_vfree.lf) != (r3p_vclip.be - r3p_vclip.lf) || (r3p_eclip.be - r3p_eclip.lf) != (r3p_vclip.be - r3p_vclip.lf) || (r3p_efree.be - r3p_efree.lf) != (r3p_vclip.be - r3p_vclip.lf)
 %error "r3_pcore: a planar core's end is the same distance from its slope bytes in all four"
%endif                              ; immediate from the slope bytes)

; r3_tdisc - a KEPT disc put down, THE PLANAR BUILD'S (R3DP): SI -> its table
; (dw the first row less cyp, dw the rows, then a row's x1 and x0 less cxp,
; words), BX -> the geometry (cxp, cyp), AL = the ink. The colour is the
; card's set/reset (r3p_patch); a row is the clamping core's - each span
; clamped to the view, the masks out of r3_lm and r3_rt, R3PBODY - with
; nothing to step: the table has the next row's. The rows above the view
; are skipped in the table, those below it not run. INTERLACED (the cores'
; odd-row entry is their skip, r3_lace): the even rows alone, as the cores
; draw them.
%macro R3PTAB 1                     ; %1 = 1 a VGA's row, 0 an EGA's. In: CX =
    mov [%%is - 2], dx              ; the rows to draw, DX = a drawn row's step
    mov ax, di                      ; on the page, DI = a skipped row's table
    mov [%%ik - 1], al              ; bytes: the row's IMMEDIATES, patched a
    mov ax, [r3_w]                  ; disc (they were three words of memory a
    mov [%%iw - 2], ax              ; row, and the count a fourth: 85 cycles
    mov dx, cx                      ; a row); DX = the rows (R3PBODY keeps it)
%%row:
    lodsb                           ; x1, then x0: less cxp, signed bytes
    cbw
    add ax, bp
    mov cx, ax
    lodsb
    cbw
    add ax, bp
    jns %%a
    xor ax, ax
%%a:
    cmp cx, strict word 0           ; the view's w
%%iw:
    jle %%b
    mov cx, [r3_w]
%%b:
    cmp ax, cx
    jge %%s
    shl cx, 1
    mov di, cx
    mov cx, [r3_rt + di]            ; CL = last byte, CH = its bits taken
    shl ax, 1
    xchg ax, di
    mov ah, [r3_lm + di]            ; AH = the first byte's bits taken
    mov di, [r3_lb + di]            ; DI = the first byte
    sub cx, di                      ; CL = bytes after the first
    add di, bx
    R3PBODY %1
%%s:
    add bx, strict word 0           ; the next row drawn: its offset, its
%%is:
    add si, strict byte 0           ; table entry
%%ik:
    dec dx
    jnz %%row
    ret
%endmacro
r3_tdisc:
    cmp al, [r3_pink]               ; set/reset already this ink? (r3_pink is
    je .ik                          ; both cores': r3p_patch)
    push si
    push bx
    xor ah, ah
    mov si, ax
    shl si, 1
    shl si, 1
    call r3p_patch
    pop bx
    pop si
.ik:
    mov es, [r3_dseg]
    mov bp, [bx]                    ; BP = cxp
    lodsw
    add ax, [bx + 2]                ; AX = the first row
    mov cx, ax
    add cx, [si]                    ; CX = the row after the last
    inc si
    inc si
    cmp cx, [r3_h]
    jle .b
    mov cx, [r3_h]
.b:
    or ax, ax
    jns .v
    neg ax                          ; the rows above the view: 2 bytes each
    shl ax, 1
    add si, ax
    xor ax, ax
.v:
    mov dx, [r3_stride]
    xor di, di                      ; DI = a skipped row's table bytes
    mov bx, [r3_cvtt]
    cmp bx, [r3_cvtt + 2]
    je .nl
    shl dx, 1                       ; INTERLACED: every second row, from an
    mov di, 2                       ; even one
    test al, 1
    jz .nl
    inc ax
    add si, 2
.nl:
    sub cx, ax
    jle .x
    or di, di
    jz .rn
    inc cx
    shr cx, 1
.rn:
    mov bx, ax
    shl bx, 1
    mov bx, [r3_rowtab + bx]        ; BX = the first row's offset
    cmp byte [r3_vga], 0
    je .e
    R3PTAB 1
.e:
    R3PTAB 0
.x:
    ret


; r3_lace - BX = 2: INTERLACE ON - the card's two cores' row-end jumps (.pj)
; aimed at their .k, and an odd row's entry (r3_cvtt) there too; BX = 4: OFF,
; the jumps back at their row and the entries at the cores, as they are in
; every frame with no interlaced backdrop: a row then pays nothing for the
; option (REGULUS-SPEC 5.4). r3_lctab: a core's patched word, its two values,
; its two odd-row entries. Clobbers AX, SI, DI
r3_lace:
    mov si, r3_lctab
    cmp byte [r3_vga], 0
    jne .v
    add si, 2 * R3_LCSZ             ; (an EGA's cores)
.v:
    mov di, [si]                    ; the clamping core...
    mov ax, [si + bx]
    mov [di], ax
    mov ax, [si + bx + 4]
    mov [r3_cvtt + 2], ax
    mov di, [si + R3_LCSZ]          ; ...and the free one
    mov ax, [si + bx + R3_LCSZ]
    mov [di], ax
    mov ax, [si + bx + R3_LCSZ + 4]
    mov [r3_cvtt + 6], ax
    ret
R3_LCSZ     equ 10
%macro R3PLACE 2                    ; %2 = 1: a VGA's (a short jump's byte and
 %if %2                             ; the opcode after it)
            dw %1.pj + 1, 0E900h | (%1.k - (%1.pj + 2)), 0E900h | ((%1.p - (%1.pj + 2)) & 0FFh)
 %else
            dw %1.pj + 1, %1.k - (%1.pj + 3), %1.p - (%1.pj + 3)
 %endif
            dw %1.k, %1
%endmacro
r3_lctab:
    R3PLACE r3p_vclip, 1
    R3PLACE r3p_vfree, 1
    R3PLACE r3p_eclip, 0
    R3PLACE r3p_efree, 0

; r3_spanpl - r3_span's contract on the page: DX = the row, [AX, CX) the
; pixels, SI -> the colour (a line's row, r3_lpat), clamped to the view.
; Clobbers AX, BX, CX, DX, SI, DI.
r3_spanpl:
    cmp dx, [r3_h]
    jae .x
    or ax, ax
    jge .1
    xor ax, ax
.1:
    cmp cx, [r3_w]
    jle .2
    mov cx, [r3_w]
.2:
    cmp ax, cx
    jge .x
    mov bl, [si]                    ; BL = the colour
    shl dx, 1
    mov si, dx
    mov dx, [r3_rowtab + si]
    shl cx, 1
    mov si, cx
    mov cx, [r3_rt + si]            ; CL = last byte, CH = its bits kept
    shl ax, 1
    mov si, ax
    mov ah, [r3_lm + si]            ; AH = the first byte's bits kept
    mov di, [r3_lb + si]
    sub cx, di
    add di, dx
    mov dx, GC_PORT
    push ax
    mov ah, bl
    xor al, al
    out dx, ax                      ; set/reset = the colour
    pop ax
    cmp byte [r3_vga], 0
    je .e
    R3PBODY 1
.x:
    ret
.e:
    R3PBODY 0
    ret

; r3_linep - r3_line on the page: set/reset takes the line's colour; a
; column is the bit mask (EGA) or the mask byte (VGA) down the rows; a row is
; r3_spanpl and the rest the planar walks, both reached through r3_line (its
; call sites patched). Then the bit mask is every bit again.
r3_linep:
    push ax
    push dx
    mov ah, [r3_lsol]
    xor al, al
    mov dx, GC_PORT
    out dx, ax
    pop dx
    pop ax
    cmp ax, cx
    jne .r
    cmp bx, dx
    jne .v
.r:
    call r3_line
    cmp byte [r3_vga], 0
    jne .x
    mov dx, GC_PORT
    mov ax, 0FF08h
    out dx, ax
.x:
    ret
.v:                                 ; a column: r3_line's own rules
    call r3_lbhv
    cmp ax, [r3_w]
    jae .x
    cmp bx, dx
    jle .v1
    xchg bx, dx
.v1:
    or bx, bx
    jge .v2
    xor bx, bx
.v2:
    mov cx, [r3_h]
    dec cx
    cmp dx, cx
    jle .v3
    mov dx, cx
.v3:
    sub dx, bx
    jl .x
    inc dx
    mov si, ax
    shl si, 1
    mov ah, [r3_pix + si]           ; AH = the pixel
    shl bx, 1
    mov di, [r3_rowtab + bx]
    add di, [r3_lb + si]
    mov cx, dx
    mov bx, [r3_stride]
    cmp byte [r3_vga], 0
    je .ve
.vl:
    and [es:di], ah                 ; (read mode 1: the latches, the mask)
    add di, bx
    loop .vl
    ret
.ve:
    mov dx, GC_PORT
    mov al, 8
    out dx, ax
.vel:
    or [es:di], al
    add di, bx
    loop .vel
    mov ax, 0FF08h
    out dx, ax
    ret

; the planar walks: 1 bit a pixel, the plot a VGA's or an EGA's; r3_line's
; .gen reaches them through the table r3_pgeom puts in its MOV (2bpp never)
    R3WALKX r3_lv0, 1, 1, 1
    R3WALKX r3_lv1, 1, -1, 1
    R3WALKY r3_lv2, 1, 1, 1
    R3WALKY r3_lv3, 1, -1, 1
    R3WALKX r3_le0, 1, 1, 2
    R3WALKX r3_le1, 1, -1, 2
    R3WALKY r3_le2, 1, 1, 2
    R3WALKY r3_le3, 1, -1, 2
    R3UX r3_luv0, 1, 1, 1, r3_lv0   ; (in the view: a VGA's, no test; an
    R3UX r3_luv1, -1, 1, 1, r3_lv1  ; EGA's port writes take its own walks)
    R3UY r3_luv2, 1, 1, 1
    R3UY r3_luv3, -1, 1, 1
r3_lwalkv:  dw r3_lv0, r3_lv1, r3_lv2, r3_lv3, r3_luv0, r3_luv1, r3_luv2, r3_luv3
r3_lwalke:  dw r3_le0, r3_le1, r3_le2, r3_le3, r3_le0, r3_le1, r3_le2, r3_le3
%endif                              ; (R3_P16: the planar path)
