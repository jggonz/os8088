; =============================================================================
; os8088 - apps/regulus/rrckp.asm - REGULUS RUN, the COCKPIT COMPOSER
;
; The run-entry part (REGULUS-SPEC 13.2.1): the cockpits of all eight
; ships for one layout family as the composer's OPS (tools/rrpanel.py
; --emit: build/rrgen/rrckl.inc for the CGA and mode 0Dh, rrckh.inc for
; Hercules), and the code that draws the picked ship's ops onto the card
; (the RASTER) and reads the card back as VID's art STREAM (the ENCODER),
; into the resident buffer VID expands at every mode set.
;
; NOT A MODULE. The spine reads this part at the door into COMPOSE at
; RR_CK_OFF (COMPOSE's frame is idle until the first frame is drawn), keeps
; a code/data pair over it (OSAPI_SEG SEG_SUBC: rr_ckc, rr_ckd) and
; far-calls CK_ENTRY at a mode set that wants a cockpit VID does not hold,
; after the mode is set and before VID's SETUP draws: so the card is clear,
; and the stream ends up in VID's buffer before VID expands it. Nothing is
; kept: the next frame on a composing machine overwrites it, and the next
; door reads it again only if a cockpit is wanted that VID does not hold.
;
; Assembled twice: -DCK_HERC (Hercules) and without (CGA, mode 0Dh).
;
; CK_ENTRY - far: AL = the ship (rrship's class, 0..7), AH = the format
;   (RRF_1BPP Hercules, RRF_2BPP CGA, RRF_PLANAR16 mode 0Dh), BX = the card's
;   segment (page 0), ES:DI = the buffer, CX = its bytes; DS = this part's
;   data half. Out: CF=0 CX = the stream's bytes; CF=1 none (the format is
;   not this part's, or the stream did not fit). Clobbers AX BX DX SI BP;
;   keeps DS, ES, DI. DX = 0: the card itself (Hercules). The 'L' part
;   (the CGA and mode 0Dh) reads neither BX nor DX: it draws a RAM canvas
;   of 16,000 bytes (mode 0Dh's two planes a pass) past its own bss, in its
;   home (ck_canvas, REGULUS-SPEC 8.2.1) - COMPOSE's frame until then.
;   NOTHING THROUGH CS (REGULUS-SPEC 3 rule 3).
; =============================================================================
    cpu 8086
%include "rrabi.inc"
%ifdef CK_HERC
 CK_LETTER equ 'H'
%else
 CK_LETTER equ 'L'
%endif

    org 0
ck_hdr:
    db 'RR', CK_LETTER, 1                   ; rr_assld's mark
    dw ck_end                               ; RRA_SIZE: the part's bytes
    dw ck_main                              ; CK_ENTRY's offset (RRCK_ENTRY)
ck_pdue:    dw 0, 0                         ; RRCK_POLL: the spine's sound-due
ck_psvc:    dw 0, 0                         ; word (segment 0: none) and RRSV's
                                            ; entry, written before every call
%if (ck_pdue - ck_hdr) != RRCK_POLL
 %error "the poll's words are at RRCK_POLL"
%endif

; per format: dw w, h, stride, banks-1 (mask), db bank shift, x shift, bpp,
; tile bytes, tile row bytes, planes, view x0b, x1b (bytes), dw view y0, y1,
; dw the tiles, the UP masks (rrpanel.py encode's umask: a plane's bands)
CKF_W       equ 0
CKF_H       equ 2
CKF_STR     equ 4
CKF_BMASK   equ 6
CKF_BSH     equ 8
CKF_XSH     equ 9
CKF_BPP     equ 10
CKF_TSZ     equ 11
CKF_TROW    equ 12
CKF_PLANES  equ 13
CKF_VX0     equ 14
CKF_VX1     equ 15
CKF_VY0     equ 16
CKF_VY1     equ 18
CKF_TILES   equ 20
CKF_MASK    equ 22
CKF_SIZE    equ 24
ck_fmts:
%ifdef CK_HERC
    db RRF_1BPP
    dw 720, 348, 90, 3
    db 2, 3, 1, 8, 1, 1, 17, 72
    dw 16, 223, ck_tiles_herc, ck_umask_herc
%else
    db RRF_2BPP
    dw 320, 200, 80, 1
    db 1, 2, 2, 16, 2, 1, 8, 71
    dw 8, 135, ck_tiles_cga, ck_umask_cga
    db RRF_PLANAR16
    dw 320, 200, 40, 0
    db 0, 3, 1, 32, 1, 4, 4, 35
    dw 8, 135, ck_tiles_p16, ck_umask_p16
%endif
    db 0FFh

ck_main:
    cld
    push di                                 ; the bss to zeros: what the slot
    push es                                 ; held before is no state of ours
    push ax
    push cx
    push ds
    pop es
    mov di, ck_end
    mov cx, ck_bssend - ck_end
    xor al, al
    rep stosb
    pop cx
    pop ax
    pop es
    pop di
    mov [ck_fmtsel], ah
    push di
    push es
    mov [ck_oseg], es
    mov [ck_optr], di
    add cx, di
    jc .bad
    mov [ck_oend], cx
%ifdef CK_HERC
    mov [ck_card], bx
    mov [ck_base], dx
%else
    mov [ck_card], ds                       ; THE CANVAS IS OURS (8.2.1): past
    mov word [ck_base], ck_canvas           ; our bss in our own home, which
%endif                                      ; holds a run's RAM: BX, DX unread
    ; (ck_ovf is 0: the bss was cleared above)
    xor bx, bx
    mov bl, al
    cmp bl, CK_NSHIP
    jb .s
    mov bl, 2                               ; (an unknown class: CORSAIR)
.s:
    shl bx, 1
    shl bx, 1
    mov si, [ck_ships + bx]
    mov [ck_sops], si
    mov ax, [ck_ships + bx + 2]
    mov [ck_slots], ax
    mov si, ck_fmts                         ; this part's format row
.f:
    mov al, [si]
    cmp al, 0FFh
    je .bad
    cmp al, [ck_ship_fmt]
    je .g
    add si, CKF_SIZE + 1
    jmp short .f
.g:
    inc si
    push ds
    pop es
    mov di, ck_f
    mov cx, CKF_SIZE
    rep movsb
    mov cl, [ck_f + CKF_XSH]                ; (ck_plot's pixel: the mask of
    mov ax, 1                               ; a byte's pixel bits, and each
    shl ax, cl                              ; pixel's mask, ck_pmt)
    dec ax
    mov [ck_pmsk], ax
    mov al, 80h                             ; ck_pmt: a pixel's mask by its
    mov cl, 1                               ; place in the byte (CH is 0: the
    cmp byte [ck_f + CKF_BPP], 1            ; rep's), 1bpp 80h >> n, 2bpp
    je .pt                                  ; 0C0h >> 2n
    mov al, 0C0h
    inc cx
.pt:
    mov di, ck_pmt
    mov ch, 8
.pm:
    stosb                                   ; (ES = DS)
    shr al, cl
    dec ch
    jnz .pm
    cmp word [ck_base], 0                   ; A CANVAS IN RAM (the 'L' part: the CGA
    je .rt0                                 ; and mode 0Dh draw into our home's
    mov word [ck_f + CKF_BMASK], 0          ; canvas, a plane at a time,
    mov byte [ck_f + CKF_BSH], 0            ; its rows one after another - no
.rt0:                                       ; card's wait states, no plane switch)
    xor ax, ax                              ; the row table: every row's first
    mov di, ck_rowt                         ; byte on the canvas
.rt:
    push ax
    call ck_lineoff
    add ax, [ck_base]
    stosw
    pop ax
    inc ax
    cmp ax, [ck_f + CKF_H]
    jb .rt
    call ck_vmk
    mov ax, [ck_f + CKF_STR]                ; TWO PLANES A PASS on mode 0Dh:
    mul word [ck_f + CKF_H]                 ; the canvas holds 16,000 bytes,
    mov [ck_po], ax                         ; the second plane's rows ck_po on
    mov byte [ck_np], 1                     ; - the raster's setup paid once
    cmp byte [ck_f + CKF_PLANES], 1         ; for both
    je .np
    cmp word [ck_base], 0
    je .bad                                 ; (planar: in RAM only)
    mov byte [ck_np], 2
.np:                                        ; (ck_plane is 0: the bss cleared)
.plane:
    mov word [ck_mlast], 0FFFFh               ; (the plane's tiles: look again)
    cmp word [ck_base], 0
    je .one
    call ck_clear                           ; the RAM canvas black, as a mode
.one:                                       ; set leaves the card
    mov ax, [ck_f + CKF_TILES]
    mov cl, [ck_plane]
    xor ch, ch
    shl cx, 1
    shl cx, 1
    shl cx, 1
    add ax, cx                              ; (mode 0Dh: plane p's 8 rows)
    mov [ck_tbase], ax
    mov si, ck_layout                       ; THE RASTER: the layout's ops,
    call ck_run                             ; then the ship's
    mov si, [ck_sops]
    call ck_run
    call ck_enc                             ; THE ENCODER: the canvas -> the
    inc byte [ck_plane]                     ; stream, each plane of the pass
    cmp byte [ck_np], 1
    je .pn
    mov ax, [ck_po]                         ; (the second plane's rows)
    call ck_rowadd
    call ck_enc
    inc byte [ck_plane]
    mov ax, [ck_po]
    neg ax
    call ck_rowadd
.pn:
    mov al, [ck_plane]
    cmp al, [ck_f + CKF_PLANES]
    jb .plane
%ifdef CK_HERC
.done:                                      ; (the canvas is the home's: no
%endif                                      ; frame of anyone's left to clear)
    pop es
    pop di
    mov cx, [ck_optr]
    sub cx, di
    cmp byte [ck_ovf], 1
    cmc
    retf
.bad:
    pop es
    pop di
    stc
    retf

; =============================================================================
; THE RASTER (tools/rrpanel.py ck_draw is this, op for op)
; =============================================================================
; ck_run - SI -> ops, to END
ck_run:
    mov word [ck_last], 0
.l:
    mov al, [si]
    or al, al
    jz .x
    cmp al, 6                               ; REPEAT: the op before, k more
    jne .nr                                 ; times a step on
    call ck_rep
    jmp short .l
.nr:
    cmp al, 8                               ; MIRROR: the ops from back
    jne .nm                                 ; bytes before, mirrored
    push word [ck_last]
    mov [ck_mend], si                       ; (the MIRROR op: where it ends)
    mov bp, si
    sub bp, [si + 1]                        ; BP -> the first
    add si, 3
    push si
    mov byte [ck_mir], 1
    mov si, bp
    mov word [ck_last], 0
.ml:
    cmp si, [ck_mend]
    jae .m2
    mov al, [si]
    cmp al, 6
    jne .m1
    call ck_rep
    jmp short .ml
.m1:
    mov [ck_last], si
    call ck_one
    jmp short .ml
.m2:
    mov byte [ck_mir], 0
    pop si
    pop word [ck_last]
    jmp short .l
.nm:
    mov [ck_last], si
    call ck_one
    jmp short .l
.x:
    ret

; ck_rep - SI -> a REPEAT: [ck_last] again k times, each (dx, dy) on
ck_rep:
    mov cl, [si + 1]
    xor ch, ch
    mov al, [si + 2]
    cbw
    mov [ck_rdx], ax
    mov al, [si + 3]
    cbw
    mov [ck_rdy], ax
    add si, 4
    push si
    xor ax, ax
    mov [ck_ox], ax
    mov [ck_oy], ax
.l:
    push cx
    mov ax, [ck_rdx]
    add [ck_ox], ax
    mov ax, [ck_rdy]
    add [ck_oy], ax
    mov si, [ck_last]
    call ck_one
    pop cx
    loop .l
    xor ax, ax
    mov [ck_ox], ax
    mov [ck_oy], ax
    pop si
    ret

; ck_one - SI -> one op (RECT, SPANS, RUNS, PATH, RECTS, TRAP), drawn with
; (ck_ox, ck_oy) added -> SI past it. The sound is polled first: no op is
; longer than a few rate periods
ck_one:
    call ck_poll
    lodsb
    cmp al, 1
    je ck_rect
    cmp al, 5
    je ck_rects
    cmp al, 2
    je ck_spans
    cmp al, 3
    je ck_runs
    cmp al, 4
    je ck_path
    jmp ck_trap

ck_rect:                                    ; dw x, y, w, h, db m
    lodsw
    add ax, [ck_ox]
    mov [ck_x0], ax
    lodsw
    add ax, [ck_oy]
    mov [ck_y], ax
    lodsw
    add ax, [ck_x0]
    dec ax
    mov [ck_x1], ax
    lodsw
    xchg ax, cx
    lodsb
    jmp short ck_rows
ck_rects:                                   ; db m, dw x, y, db w-1, h-1
    lodsb
    push ax
    lodsw
    add ax, [ck_ox]
    mov [ck_x0], ax
    lodsw
    add ax, [ck_oy]
    mov [ck_y], ax
    lodsb
    xor ah, ah
    add ax, [ck_x0]
    mov [ck_x1], ax
    lodsb
    xor ah, ah
    inc ax
    xchg ax, cx
    pop ax
ck_rows:                                    ; CX rows of [ck_x0, ck_x1] in AL
    mov [ck_m], al
    push cx
    call ck_spanx                           ; (the ends once, for every row)
    pop cx
    jc .x
    mov ax, [ck_y]                          ; the rows on the screen: from
    or ax, ax                               ; max(y, 0)...
    jns .y0
    add cx, ax
    jle .x
    xor ax, ax
.y0:
    mov dx, [ck_f + CKF_H]                  ; ...to min(y + n, h)
    sub dx, ax
    jle .x
    cmp cx, dx
    jbe .y1
    mov cx, dx
.y1:
    push si
    mov bp, ax                              ; BP = the first row
    push cx
    call ck_mtile                           ; SI -> the material's tile
    call ck_tpair                           ; ck_tp: its rows' byte pairs
    pop cx
    mov si, bp
    shl si, 1
    mov bx, si
    and bx, 14
    add bx, ck_tp                           ; BX -> the first row's pair
    add si, ck_rowt                         ; SI -> its offset
    shl cx, 1
    add cx, si
    mov [ck_re], cx                         ; (past the last row's)
    mov dx, [ck_sm]                         ; DL, DH: the ends' keep masks
    mov es, [ck_card]
    mov bp, [ck_sb]
    cmp word [ck_sn], 0
    jne .w
    cmp byte [ck_np], 1                     ; ONE BYTE A ROW (a line down:
    jne .o2                                 ; most of the rectangles' rows)
.o1:
    mov di, [si]
    inc si
    inc si
    add di, bp
    mov al, [bx]
    mov ah, [es:di]
    xor ah, al
    and ah, dl
    xor ah, al
    mov [es:di], ah
    inc bx
    inc bx
    and bl, 0EFh                            ; (ck_tp: 32-aligned, 8 words)
    cmp si, [ck_re]
    jb .o1
    pop si
    ret
.o2:
    mov di, [si]
    inc si
    inc si
    add di, bp
    mov al, [bx]
    mov ah, [es:di]
    xor ah, al
    and ah, dl
    xor ah, al
    mov [es:di], ah
    add di, [ck_po]                         ; (the pass's second plane)
    mov al, [bx + 16]
    mov ah, [es:di]
    xor ah, al
    and ah, dl
    xor ah, al
    mov [es:di], ah
    inc bx
    inc bx
    and bl, 0EFh
    cmp si, [ck_re]
    jb .o2
    pop si
    ret
.w:
    mov di, [si]                            ; THE RECTANGLE'S ROWS: the row's
    inc si                                  ; offset and its tile pair
    inc si
    add di, bp
    mov ax, [bx]
    call ck_wst
    cmp byte [ck_np], 1
    je .w1
    mov di, [si - 2]
    add di, bp
    add di, [ck_po]
    mov ax, [bx + 16]
    call ck_wst
.w1:
    inc bx
    inc bx
    and bl, 0EFh
    cmp si, [ck_re]
    jb .w
    pop si
.x:
    ret

; ck_wst - a span of more than one byte at ES:DI: AX the tile's pair (the
; first byte's in AL), DL / DH the ends' keep masks, [ck_sn] its bytes - 1
ck_wst:
    mov cl, [es:di]
    xor cl, al
    and cl, dl
    xor cl, al
    mov [es:di], cl
    inc di
    xchg al, ah
    mov cx, [ck_sn]
    dec cx
    shr cx, 1
    rep stosw
    jnc .l
    stosb
    xchg al, ah
.l:
    mov cl, [es:di]
    xor cl, al
    and cl, dh
    xor cl, al
    mov [es:di], cl
    ret

; ck_tpair - SI -> the material's tile: ck_tp its eight rows' byte pairs in
; the order the span's first byte takes them, for each plane of the pass
; (the second's 16 bytes on: mode 0Dh's tile is a plane's 8 rows, then the
; next's)
ck_tpair:
    mov di, ck_tp
    cmp byte [ck_f + CKF_TROW], 1
    jne .w
    mov cl, [ck_np]                         ; (a byte a row: both of the pair,
    shl cl, 1                               ; and no parity)
    shl cl, 1
    shl cl, 1
    xor ch, ch
.b:
    lodsb
    mov ah, al
    mov [di], ax
    inc di
    inc di
    loop .b
    ret
.w:
    mov dl, [ck_np]
.p:
    mov cx, 8
.tp:
    lodsw                                   ; (two bytes a row here: the one-
    test byte [ck_sb], 1                    ; byte tile took the branch above)
    jz .t4
    xchg al, ah
.t4:
    mov [di], ax
    inc di
    inc di
    loop .tp
    dec dl
    jnz .p
    ret

; ck_poll - THE SOUND SERVICE POINT from the composer's loops (REGULUS-SPEC
; 14.2, the spine's RR_SNDPOLL): RRSV_SNDPOLL when the spine's sound-due word
; says a rate period is owed, else two compares; nothing at all with no
; spine (tools/rrckemu.py: the words are 0). Keeps every register, the flags
; lost
ck_poll:
    ; STKBALANCE-OK: RRSV's entry returns with RETF 2, which drops the DS pushed for it (RR_SVC's shape)
    cmp word [ck_pdue + 2], 0
    je .x
    push es
    push bx
    les bx, [ck_pdue]
    cmp word [es:bx], 0
    pop bx
    pop es
    je .x
    push ax
    push word [ck_pdue + 2]                 ; (the spine's DS, for its RETF 2)
    mov ah, RRSV_SNDPOLL
    call far [ck_psvc]
    pop ax
.x:
    ret

; ck_mtile - SI -> [ck_m]'s tile (this plane's), the ship's slots resolved
ck_mtile:
    mov al, [ck_m]
    cmp al, 254
    jb .mm
    sub al, 254
    mov bl, al
    xor bh, bh
    mov al, [ck_slots + bx]
.mm:
    mov cl, [ck_f + CKF_TSZ]
    mul cl
    add ax, [ck_tbase]
    mov si, ax
    mov word [ck_mlast], 0FFFFh               ; (ck_spany looks again)
    ret

ck_spans:                                   ; db m, dw y0, db n, dw x0, x1,
    lodsb                                   ; (n-1) x db dx0, dx1
    mov [ck_m], al
    lodsw
    add ax, [ck_oy]
    mov [ck_y], ax
    lodsb
    xor ah, ah
    xchg ax, cx
    lodsw
    add ax, [ck_ox]
    mov [ck_x0], ax
    lodsw
    add ax, [ck_ox]
    mov [ck_x1], ax
.r:
    push cx
    call ck_span
    pop cx
    dec cx
    jz .x
    inc word [ck_y]
    lodsb
    cbw
    add [ck_x0], ax
    lodsb
    cbw
    add [ck_x1], ax
    jmp short .r
.x:
    ret

ck_runs:                                    ; db m, dw y, db k, k x (dw x0,
    lodsb                                   ; db len-1)
    mov [ck_m], al
    lodsw
    add ax, [ck_oy]
    mov [ck_y], ax
    lodsb
    xor ah, ah
    xchg ax, cx
.r:
    push cx
    lodsw
    add ax, [ck_ox]
    mov [ck_x0], ax
    lodsb
    xor ah, ah
    add ax, [ck_x0]
    mov [ck_x1], ax
    call ck_span
    pop cx
    loop .r
    ret

ck_path:                                    ; db m, dw x, y, db n, nibbles
    lodsb
    mov [ck_m], al
    lodsw
    add ax, [ck_ox]
    mov [ck_x0], ax
    lodsw
    add ax, [ck_oy]
    mov [ck_y], ax
    lodsb
    xor ah, ah
    xchg ax, cx
    push si
    push cx
    call ck_mtile                           ; (the material once a path)
    mov [ck_ptile], si
    pop cx
    pop si
    mov es, [ck_card]
    call ck_plot
    jcxz .x
    xor dx, dx                              ; DL: 0 the high nibble next
.s:
    push cx
    or dl, dl
    jnz .lo
    mov al, [si]
    mov cl, 4
    shr al, cl
    jmp short .v
.lo:
    lodsb
    and al, 0Fh
.v:
    xor dl, 1
    xor ah, ah
    shl ax, 1
    mov bx, ax
    mov al, [ck_pdt + bx]                   ; (v / 3 - 1, v mod 3 - 1)
    cbw
    add [ck_x0], ax
    mov al, [ck_pdt + bx + 1]
    cbw
    add [ck_y], ax
    call ck_plot
    pop cx
    loop .s
    or dl, dl                               ; (an odd count: the last byte's
    jz .x                                   ; low nibble is a pad)
    inc si
.x:
    ret

; ck_plot - THE ONE PIXEL (a path's): (ck_x0, ck_y), mirrored when [ck_mir],
; in [ck_ptile]'s material - one byte read and written, no span's setup.
; ES = the canvas. Keeps CX DX SI
ck_plot:
    mov ax, [ck_x0]
    cmp byte [ck_mir], 0
    je .n
    neg ax
    add ax, [ck_f + CKF_W]
    dec ax
.n:
    cmp ax, [ck_f + CKF_W]
    jae .r                                  ; (unsigned: left of 0 too)
    mov bx, [ck_y]
    cmp bx, [ck_f + CKF_H]
    jae .r
    push cx
    push si
    mov si, bx
    and si, 7                               ; the tile's row
    shl bx, 1
    mov di, [ck_rowt + bx]
    mov bx, ax
    and bx, [ck_pmsk]                       ; the pixel in its byte
    mov cl, [ck_f + CKF_XSH]
    shr ax, cl
    add di, ax                              ; the byte
    cmp byte [ck_f + CKF_TROW], 1
    je .t1
    shl si, 1
    test al, 1
    jz .t1
    inc si
.t1:
    add si, [ck_ptile]
    mov ah, [si]                            ; AH = the tile's byte
    mov al, [ck_pmt + bx]                   ; AL = the pixel's mask
    mov cl, [ck_np]
.pl:
    mov bl, [es:di]
    mov bh, bl
    xor bl, ah
    and bl, al
    xor bl, bh
    mov [es:di], bl
    dec cl
    jz .x
    add di, [ck_po]                         ; (the pass's second plane)
    mov ah, [si + 8]
    jmp short .pl
.x:
    pop si
    pop cx
.r:
    ret

ck_trap:                                    ; db m, dw y0, db n, dd x0, x1,
    lodsb                                   ; dx0, dx1 (16.16)
    mov [ck_m], al
    lodsw
    add ax, [ck_oy]
    mov [ck_y], ax
    lodsb
    xor ah, ah
    xchg ax, cx
    push di
    push bp
    lodsw
    mov [ck_t0], ax                         ; x0's fraction, x0
    lodsw
    add ax, [ck_ox]
    mov [ck_t0 + 2], ax
    lodsw
    mov [ck_t1], ax
    lodsw
    add ax, [ck_ox]
    mov [ck_t1 + 2], ax
    lodsw
    xchg ax, bx                              ; dx0
    lodsw
    xchg ax, dx
    lodsw
    xchg ax, di                              ; dx1
    lodsw
    xchg ax, bp
.r:
    mov ax, [ck_t0 + 2]
    mov [ck_x0], ax
    mov ax, [ck_t1 + 2]
    mov [ck_x1], ax
    push cx
    push bx
    push dx
    call ck_span
    pop dx
    pop bx
    pop cx
    add [ck_t0], bx
    adc [ck_t0 + 2], dx
    add [ck_t1], di
    adc [ck_t1 + 2], bp
    inc word [ck_y]
    loop .r
    pop bp
    pop di
    ret

; ck_span - [ck_x0, ck_x1] on row [ck_y] in material [ck_m]. Keeps SI DI BP
ck_span:
    call ck_spanx
    jc ck_spany.r
    ; (falls into ck_spany)
; ck_spany - the span ck_spanx set, on row [ck_y]: the tile's row under a
; mask at each end, the bytes between whole (a word at a time). Keeps SI DI BP
ck_spany:
    mov bx, [ck_y]
    cmp bx, [ck_f + CKF_H]
    jae .r                                  ; (unsigned: above row 0 too)
    push si
    push di
    mov al, [ck_m]                          ; the material's tile (one MUL a
    xor ah, ah                              ; new material: a word, so slot
    cmp ax, [ck_mlast]                      ; 255 is no "none")
    je .tm
    mov [ck_mlast], ax
    cmp al, 254
    jb .mm
    push bx
    sub al, 254
    mov bl, al
    xor bh, bh
    mov al, [ck_slots + bx]
    pop bx
.mm:
    mov cl, [ck_f + CKF_TSZ]
    mul cl
    add ax, [ck_tbase]
    mov [ck_tptr], ax
.tm:
    mov si, bx
    and si, 7
    cmp byte [ck_f + CKF_TROW], 1
    je .t1
    shl si, 1
.t1:
    add si, [ck_tptr]                       ; SI -> the tile's row
    shl bx, 1
    mov di, [ck_rowt + bx]
    add di, [ck_sb]
    mov dx, [ck_sm]                         ; DL, DH: the ends' keep masks
    mov es, [ck_card]
    mov cl, [ck_np]
.pl:                                        ; each plane of the pass
    push cx
    push di
    mov ax, [si]                            ; AL = an even byte's, AH = odd's
    cmp byte [ck_f + CKF_TROW], 1
    jne .t2
    mov ah, al
.t2:
    test byte [ck_sb], 1
    jz .ev
    xchg al, ah                             ; (an odd first byte)
.ev:
    cmp word [ck_sn], 0
    jne .w
    mov cl, [es:di]                         ; one byte: both ends' mask
    xor cl, al
    and cl, dl
    xor cl, al
    mov [es:di], cl
    jmp short .nx
.w:
    call ck_wst
.nx:
    pop di
    pop cx
    add di, [ck_po]
    add si, 8                               ; (mode 0Dh: the next plane's)
    dec cl
    jnz .pl
    pop di
    pop si
.r:
    ret

; ck_spanx - [ck_x0, ck_x1] mirrored (when [ck_mir]) and clipped to the
; screen -> ck_sb (the first byte), ck_sn (bytes - 1), ck_sm (the ends'
; inverse masks; one byte: both in BL). CF=1 = nothing to draw
ck_spanx:
    mov ax, [ck_x0]
    mov dx, [ck_x1]
    cmp byte [ck_mir], 0
    je .nm
    mov bx, [ck_f + CKF_W]
    dec bx
    mov cx, bx
    sub bx, dx                              ; x0' = w - 1 - x1
    sub cx, ax                              ; x1' = w - 1 - x0
    mov ax, bx
    mov dx, cx
.nm:
    or ax, ax
    jns .c0
    xor ax, ax
.c0:
    or dx, dx
    js .no
    mov cx, [ck_f + CKF_W]
    dec cx
    cmp dx, cx
    jle .c1
    mov dx, cx
.c1:
    cmp ax, dx
    jg .no
    mov cl, [ck_f + CKF_XSH]
    mov ch, 1
    shl ch, cl
    dec ch                                  ; CH = pixels a byte - 1
    mov bl, al
    and bl, ch                              ; x0's pixel in its byte
    mov bh, dl
    and bh, ch
    sub bh, ch
    neg bh                                  ; pixels right of x1's
    cmp byte [ck_f + CKF_BPP], 1
    je .b1
    shl bl, 1
    shl bh, 1
.b1:
    shr ax, cl                              ; x0's byte
    shr dx, cl                              ; x1's byte
    mov cl, bl
    mov bl, 0FFh
    shr bl, cl                              ; BL = the left mask
    mov cl, bh
    mov bh, 0FFh
    shl bh, cl                              ; BH = the right mask
    mov [ck_sb], ax
    sub dx, ax
    mov [ck_sn], dx
    jnz .two
    and bl, bh                              ; one byte: both ends
.two:
    not bx
    mov [ck_sm], bx
    clc
    ret
.no:
    stc
    ret

; ck_rowadd - AX added to every row's offset (ck_rowt)
ck_rowadd:
    mov si, ck_rowt
    mov cx, [ck_f + CKF_H]
.l:
    add [si], ax
    inc si
    inc si
    loop .l
    ret

; ck_clear - the RAM canvas, the pass's planes' rows, to zeros
ck_clear:
    push es
    mov es, [ck_card]
    mov di, [ck_base]
    mov cx, [ck_po]
    cmp byte [ck_np], 1
    je .c
    shl cx, 1
.c:
    shr cx, 1
    xor ax, ax
    rep stosw
    pop es
    ret

; ck_lineoff - AX = a row -> AX = its first byte on the card. Keeps SI DI
ck_lineoff:
    push cx
    push dx
    mov dx, ax
    and dx, [ck_f + CKF_BMASK]              ; the bank...
    mov cl, 13
    shl dx, cl                              ; ...x 2000h
    mov cl, [ck_f + CKF_BSH]
    shr ax, cl
    push dx
    mul word [ck_f + CKF_STR]
    pop dx
    add ax, dx
    pop dx
    pop cx
    ret

; =============================================================================
; THE ENCODER (tools/rrpanel.py encode is this, decision for decision): the
; canvas's rows, this plane's, as LIT FILL SKIP UP ROW ROWS. DS ours, ES the
; canvas throughout, DI the byte being encoded; a row's stream is built in
; ck_obuf (BP its end) and copied out at the row's end (ck_rowout: the
; buffer's bound). A row is HASHED once (ck_hashes), so ROW / ROWS compare
; two words and only an equal pair compares whole rows; UP looks at the
; row's candidates (the RSET rows above, their offsets from this row worked
; out once a row) a word at a time, and a candidate that matches the two
; first bytes is compared on only when it can beat the best so far (its byte
; at x + best first) - so a literal position costs a word compare a
; candidate. The view is zeros on the canvas (culled on the host, the
; canvas cleared), so a SKIP is a run of zeros and the view's band only
; limits UP and FILL at its left edge.
; =============================================================================
%macro CK_EMIT 0                            ; AL to the row's stream
    mov [ds:bp], al
    inc bp
%endmacro

ck_enc:
    mov ax, [ck_f + CKF_H]                  ; this plane's UP masks
    add ax, CK_UBAND - 1
    mov cl, 3
    shr ax, cl
    shl ax, 1
    mul byte [ck_plane]
    add ax, [ck_f + CKF_MASK]
    mov [ck_mptr], ax
    mov es, [ck_card]
    call ck_hashes
    call ck_dtab
    mov word [ck_y], 0
.row:
    call ck_poll                            ; (a row: the sound keeps time)
    mov ax, [ck_y]
    cmp ax, [ck_f + CKF_H]
    jb .r0
    ret
.r0:
    mov bx, ax
    shl bx, 1
    mov [ck_yi], bx                         ; BX = 2y
    mov dx, [ck_rowt + bx]
    mov [ck_rowp], dx                       ; the row's first byte
    mov cx, dx
    add cx, [ck_f + CKF_STR]
    mov [ck_rend], cx                       ; ...its end
    mov [ck_vs], cx                         ; ...and the view's left edge:
    cmp ax, [ck_f + CKF_VY0]                ; the row's end outside the band
    jb .r1
    cmp ax, [ck_f + CKF_VY1]
    ja .r1
    mov cl, [ck_f + CKF_VX0]
    xor ch, ch
    add cx, dx
    mov [ck_vs], cx
.r1:
    mov bp, ck_obuf
    mov si, ax                              ; THE BAND'S MASK: the rows of the
    mov cl, 3                               ; list ROW and UP look at here
    shr si, cl                              ; (rrpanel.py: what any ship's ROW
    shl si, 1                               ; or UP chose), those above the
    add si, [ck_mptr]                       ; row only
    mov cx, [si]
    cmp ax, 32
    jae .vm
    and cx, [ck_vmask + bx]
.vm:
    mov [ck_rmask], cx
    ; ROW / ROWS: the first r of them whose row is this one (the hashes
    ; first, the rows themselves on an equal pair)
    mov si, ck_rset
    mov dx, [ck_hash + bx]
.rw:
    or cx, cx
    jnz .rw1
    jmp .norow
.rw1:
    lodsb
    shr cx, 1
    jnc .rw
    xor ah, ah
    mov [ck_r], ax
    shl ax, 1
    mov di, bx
    sub di, ax                              ; DI = 2(y - r)
    cmp dx, [ck_hash + di]
    jne .rw
    mov ax, [ck_rowt + di]
    mov di, [ck_rowp]
    push cx
    call ck_rcmp
    pop cx
    jne .rw
    mov word [ck_k], 1                      ; how many rows on are each the
.rk:                                        ; row r up
    mov ax, [ck_y]
    add ax, [ck_k]
    cmp ax, [ck_f + CKF_H]
    jae .rkd
    cmp word [ck_k], 255
    jae .rkd
    mov di, ax
    shl di, 1                               ; DI = 2(y + k)
    mov si, di
    sub si, [ck_r]
    sub si, [ck_r]                          ; SI = 2(y + k - r)
    mov ax, [ck_hash + di]
    cmp ax, [ck_hash + si]
    jne .rkd
    mov ax, [ck_rowt + si]
    mov di, [ck_rowt + di]
    call ck_rcmp
    jne .rkd
    inc word [ck_k]
    jmp short .rk
.rkd:
    mov al, 0FFh
    CK_EMIT
    mov al, [ck_r]
    cmp word [ck_k], 2
    jb .r2
    or al, 80h
    CK_EMIT
    mov al, [ck_k]
    CK_EMIT
    mov ax, [ck_k]
    add [ck_y], ax
    call ck_rowout
    jmp .row
.r2:
    CK_EMIT
    inc word [ck_y]
    call ck_rowout
    jmp .row
.norow:
    mov dx, [ck_rmask]                      ; THE ROW'S UP CANDIDATES: the
    mov si, [ck_y]                          ; mask's, each its row's offset
    and si, [ck_f + CKF_BMASK]              ; from this one's (ck_cd) and r
    shl si, 1                               ; (ck_cd + CK_CR), out of this
    mov si, [ck_dtp + si]                   ; bank's table (ck_dtab)
    mov di, ck_cd
    xor cx, cx
.nc:
    or dx, dx
    jz .nd
    shr dx, 1
    jnc .nn
    mov ax, [si]
    mov [di], ax
    mov al, [si + CK_CR]
    mov [di + CK_CR], al
    inc di
    inc di
    inc cx
.nn:
    inc si
    inc si
    jmp short .nc
.nd:
    mov [ck_nc], cx
    mov di, [ck_rowp]                       ; DI -> the row's first byte
    mov [ck_litn], dx                       ; 0 (the loop's end)
.op:
    cmp di, [ck_rend]
    jb .o1
    call ck_flush
    call ck_rowout
    inc word [ck_y]
    jmp .row
.o1:
    mov al, [es:di]
    or al, al
    jnz .nz
    ; SKIP: the zeros from here, 64 at most (the view's bytes are zeros)
    mov cx, [ck_rend]
    sub cx, di
    cmp cx, 64
    jbe .z1
    mov cx, 64
.z1:
    mov dx, cx
    push di
    repe scasb
    je .z2
    inc cx
.z2:
    pop di
    sub dx, cx                              ; DX = z
    cmp dx, 2
    jae .skip
    cmp word [ck_litn], 0
    jne .nz                                 ; (one zero after a literal: a byte)
.skip:
    call ck_flush                           ; (keeps DX)
    add di, dx
    mov al, dl
    dec ax
    or al, 80h
    CK_EMIT
    jmp .op
.nz:
    mov cx, [ck_vs]                         ; the limit: the row's end and
    cmp di, cx                              ; (in the band, left of it) the
    jb .l1                                  ; view
    mov cx, [ck_rend]
.l1:
    sub cx, di
    cmp cx, 3
    jb .lit                                 ; (no UP nor FILL of 3 fits)
    ; FILL: the run of this byte, at most 64 (a byte unlike the next: 1)
    mov [ck_fb], al
    mov dx, 1
    cmp al, [es:di + 1]
    jne .f1
    cmp cx, 64
    jbe .fc
    mov cx, 64
.fc:
    mov dx, cx
    push di
    repe scasb
    je .fe
    inc cx
.fe:
    pop di
    sub dx, cx                              ; DX = f
    mov cx, [ck_vs]
    cmp di, cx
    jb .f2
    mov cx, [ck_rend]
.f2:
    sub cx, di                              ; (the limit again)
.f1:
    mov [ck_f1], dx
    cmp cx, 63
    jbe .l2
    mov cx, 63
.l2:
    mov [ck_cap], cx
    ; UP: of the candidates, the longest match (63 at most), the nearest of
    ; equals - one that does not match the first two bytes is passed over
    ; by one compare, and one that does is compared on only if its byte at
    ; x + best matches too: it must be longer than the best so far, which
    ; starts at 2 (UP wants 3) or f - 1 (UP wants f at least: one shorter
    ; can not be taken, whatever the others are)
    dec dx
    cmp dx, 2
    jae .b0
    mov dx, 2
.b0:
    mov [ck_bu], dx
    cmp dx, cx
    jae .ud                                 ; (no candidate can be longer)
    mov si, ck_cd
    mov cx, [ck_nc]
    jcxz .ud
    mov dx, [es:di]
.ur:
    lodsw
    xchg ax, bx
    cmp dx, [es:bx + di]
    je .um
.un:
    loop .ur
    jmp short .ud
.um:
    push cx
    mov cx, [ck_bu]
    push di
    add di, cx
    mov al, [es:di]
    cmp al, [es:bx + di]
    pop di
    jne .uz
    push si
    push di
    lea si, [bx + di + 2]
    inc di
    inc di
    mov cx, [ck_cap]
    dec cx
    dec cx
    mov ax, cx
    push ds
    push es
    pop ds
    repe cmpsb
    pop ds
    je .ue
    inc cx                                  ; (the mismatch ended it)
.ue:
    sub ax, cx
    inc ax
    inc ax                                  ; AX = k
    pop di
    pop si
    cmp ax, [ck_bu]
    jbe .uz
    mov [ck_bu], ax
    cmp ax, [ck_cap]
    mov al, [si + CK_CR - 2]                ; r: the candidate's
    mov [ck_br], al
    jae .uy                                 ; (none can be longer now)
.uz:
    pop cx
    jmp short .un
.uy:
    pop cx
.ud:
    mov dx, [ck_f1]
    mov ax, [ck_bu]
    cmp ax, 3
    jb .nf
    cmp ax, dx
    jb .nf
    push ax                                 ; UP
    call ck_flush
    pop ax
    add di, ax
    dec ax
    or al, 0C0h
    CK_EMIT
    mov al, [ck_br]
    CK_EMIT
    jmp .op
.nf:
    cmp dx, 3
    jb .lit
    call ck_flush                           ; (keeps DX)
    add di, dx
    mov al, dl
    dec ax
    or al, 40h
    CK_EMIT
    mov al, [ck_fb]
    CK_EMIT
    jmp .op
.lit:
    cmp word [ck_litn], 0
    jne .t2
    mov [ck_litx], di
.t2:
    inc word [ck_litn]
    inc di
    jmp .op

; ck_dtab - for each bank's row (y & CKF_BMASK; one on a RAM canvas) the
; offset of the row r up from it, each r of the list, and r (ck_dt, ck_dtp):
; the same for every row of that bank once the list's rows are all above it,
; and the mask keeps the rest out (ck_vmask)
ck_dtab:
    mov di, ck_dt
    xor dx, dx
.p:
    mov bx, dx
    shl bx, 1
    mov [ck_dtp + bx], di
    add bx, ck_rowt + 64                    ; BX -> row 32 + the bank
    mov si, ck_rset
.i:
    lodsb
    or al, al
    jz .n
    mov [di + CK_CR], al
    xor ah, ah
    shl ax, 1
    push bx
    sub bx, ax
    mov ax, [bx]
    pop bx
    sub ax, [bx]
    mov [di], ax
    inc di
    inc di
    jmp short .i
.n:
    mov bx, dx
    shl bx, 1
    mov di, [ck_dtp + bx]
    add di, 2 * CK_CR
    inc dx
    cmp dx, [ck_f + CKF_BMASK]
    jbe .p
    ret

; ck_vmk - ck_vmask: for each row 0..31 the list's bits whose r it has above
ck_vmk:
    mov di, ck_vmask
    xor dx, dx
.y:
    xor bx, bx
    mov cx, 1
    mov si, ck_rset
.i:
    lodsb
    or al, al
    jz .s
    cmp al, dl
    ja .s
    or bx, cx
    shl cx, 1
    jmp short .i
.s:
    mov [di], bx
    inc di
    inc di
    inc dx
    cmp dx, 32
    jb .y
    ret

; ck_hashes - every row's hash (ck_hash): a word sum with a rotate, five
; words a step (the strides are 80, 40 and 90 bytes)
ck_hashes:
    push ds
    push es
    pop ds
    pop es                                  ; DS = the canvas, ES = ours
    mov cx, [es:ck_f + CKF_H]
    mov ax, [es:ck_f + CKF_STR]
    mov bl, 10
    div bl
    xor ah, ah
    mov bp, ax                              ; BP = steps a row
    mov bx, ck_rowt
    mov di, ck_hash
.r:
    mov si, [es:bx]
    inc bx
    inc bx
    push cx
    mov cx, bp
    xor dx, dx
.w:
%rep 5
    lodsw
    rol dx, 1
    add dx, ax
%endrep
    loop .w
    mov ax, dx
    stosw
    pop cx
    loop .r
    push es
    push ds
    pop es
    pop ds
    ret

; ck_rcmp - AX, DI = two canvas rows: ZF=1 equal. Keeps BX BP
ck_rcmp:
    push si
    mov si, ax
    mov cx, [ck_f + CKF_STR]
    shr cx, 1
    push ds
    push es
    pop ds
    repe cmpsw
    pop ds
    pop si
    ret

; ck_flush - the pending literal bytes into the row's stream, in chunks of
; 64. Keeps DI
ck_flush:
.l:
    mov cx, [ck_litn]
    jcxz .x
    cmp cx, 64
    jbe .c
    mov cx, 64
.c:
    sub [ck_litn], cx
    mov al, cl
    dec ax
    CK_EMIT
    push di
    mov si, [ck_litx]
    add [ck_litx], cx
    mov di, bp
    add bp, cx
    push ds
    push es
    pop ds
    pop es
    rep movsb
    push ds
    push es
    pop ds
    pop es
    pop di
    jmp short .l
.x:
    ret

; ck_rowout - the row's stream (ck_obuf to BP) to the buffer. The buffer
; holds the largest ship's stream (rrvidhud.inc's %error on RP_ABUF); the
; bound is for the canvas not being the art - a Hercules page 0 with bytes
; in the view once wrote past it: what does not fit is dropped, ck_ovf set,
; CF=1 out and no key. Keeps DI
ck_rowout:
    mov cx, bp
    sub cx, ck_obuf
    jcxz .x
    push es
    push di
    les di, [ck_optr]
    mov ax, [ck_oend]
    sub ax, di
    cmp cx, ax
    jbe .o
    mov cx, ax
    mov byte [ck_ovf], 1
.o:
    mov si, ck_obuf
    rep movsb
    mov [ck_optr], di
    pop di
    pop es
.x:
    ret

; the data: tiles, the ship rows, the ops (rrck?.inc)
%ifdef CK_HERC
 %include "rrckh.inc"
%else
 %include "rrckl.inc"
%endif
ck_pdt:                                     ; a PATH's step: dx, dy by v
%assign ck_v 0
%rep 9
    db ck_v / 3 - 1, ck_v % 3 - 1
 %assign ck_v ck_v + 1
%endrep
ck_rset:    db CK_RSET, 0                   ; the rows up UP and ROW look at
                                            ; (rrpanel.py RSET), in order
ck_ship_fmt equ ck_fmtsel
%if CK_UBAND != 8
 %error "ck_enc's band is 8 rows (a shift of 3): rrpanel.py UBAND"
%endif
ck_end:

; --- bss: past the part, still in COMPOSE --------------------------------
absolute ck_end
ck_fmtsel   resb 1                          ; (CK_ENTRY's AH)
ck_plane    resb 1
ck_mir      resb 1
ck_ovf      resb 1
ck_m        resb 1
ck_f        resb CKF_SIZE
ck_optr     resw 1                      ; (dword: the offset, then the
ck_oseg     resw 1                      ; segment - LES)
ck_oend     resw 1
ck_card     resw 1
ck_sops     resw 1
ck_slots    resw 1
ck_tbase    resw 1
ck_last     resw 1
ck_mend     resw 1
ck_rdx      resw 1
ck_rdy      resw 1
ck_ox       resw 1
ck_oy       resw 1
ck_x0       resw 1
ck_x1       resw 1
ck_y        resw 1
ck_a        resw 1
ck_b        resw 1
ck_tb       resw 1
ck_t0       resw 2
ck_t1       resw 2
ck_r        resw 1
ck_k        resw 1
ck_yi       resw 1                      ; 2y: the row's index in the tables
ck_rowp     resw 1                      ; the row's first byte, its end, and
ck_rend     resw 1                      ; the view's left edge on it (the
ck_vs       resw 1                      ; end outside the view's band)
ck_f1       resw 1                      ; (the FILL's run)
ck_cap      resw 1
ck_bu       resw 1
ck_br       resb 1
ck_fb       resb 1
ck_litx     resw 1
ck_litn     resw 1
ck_sb       resw 1
ck_sn       resw 1
ck_sm       resw 1
ck_tptr     resw 1
ck_base     resw 1
            alignb 32
ck_tp       resw 16                     ; (32-aligned: ck_rows wraps a row's
                                        ; pair pointer with AND 0EFh)
ck_re       resw 1
CK_CR       equ 24
ck_cd       resb 2 * CK_CR              ; the row's UP candidates: dw its
                                        ; row's offset from this row, and
                                        ; (CK_CR on) db its r
ck_nc       resw 1
ck_mptr     resw 1                      ; this plane's ROW masks
ck_po       resw 1                      ; a plane's bytes: the pass's second
ck_np       resb 1                      ; plane's offset; the pass's planes
            resb 1
ck_rmask    resw 1                      ; ...this row's
ck_dtp      resw 4                      ; ck_dtab's table, each bank's row
ck_dt       resb 4 * 2 * CK_CR
ck_vmask    resw 32
ck_ptile    resw 1
ck_pmsk     resw 1
ck_pmt      resb 8                      ; ck_plot: a pixel's mask by its place
ck_mlast    resb 1
            resb 1
ck_rowt     resw 348
ck_hash     resw 348                    ; every row's hash (ck_hashes)
ck_obuf     resb 192                    ; a row's stream (2 bytes a byte at
                                        ; most: LIT 1, then a byte UP can't
                                        ; take), copied out at its end
ck_bssend:
%if ck_bssend - ck_end > 2304
 %error "the composer's bss is past tools/rrbudget.py's CK_BSS"
%endif
%ifndef CK_HERC
ck_canvas   equ ck_end + 2304           ; THE RAM CANVAS (the CGA's 80 x 200,
                                        ; mode 0Dh's 2 x 40 x 200: 16,000
                                        ; bytes, rrbudget.CK_CANVAS) past the
                                        ; bss, in the home: COMPOSE's frame
                                        ; until the size pass (8.2.1), which
                                        ; made COMPOSE that much bigger on
                                        ; machines that never draw a frame
%endif
