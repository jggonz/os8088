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
;   keeps DS, ES, DI. Mode 0Dh: leaves the map mask 0Fh, read map 0.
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
; dw the tiles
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
CKF_SIZE    equ 22
ck_fmts:
%ifdef CK_HERC
    db RRF_1BPP
    dw 720, 348, 90, 3
    db 2, 3, 1, 8, 1, 1, 17, 72
    dw 16, 223, ck_tiles_herc
%else
    db RRF_2BPP
    dw 320, 200, 80, 1
    db 1, 2, 2, 16, 2, 1, 8, 71
    dw 8, 135, ck_tiles_cga
    db RRF_PLANAR16
    dw 320, 200, 40, 0
    db 0, 3, 1, 32, 1, 4, 4, 35
    dw 8, 135, ck_tiles_p16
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
    mov [ck_card], bx
    mov [ck_base], dx
    mov byte [ck_ovf], 0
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
    mov al, 1                               ; a byte's pixel bits, and its
    shl al, cl                              ; first pixel's)
    dec ax
    mov [ck_pmsk], al
    mov byte [ck_ptop], 80h
    cmp byte [ck_f + CKF_BPP], 1
    je .pt
    mov byte [ck_ptop], 0C0h
.pt:
    cmp word [ck_base], 0                   ; A CANVAS IN RAM (DX not 0: the CGA
    je .rt0                                 ; and mode 0Dh draw into COMPOSE's
    mov word [ck_f + CKF_BMASK], 0          ; idle frame, a plane at a time,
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
    mov byte [ck_plane], 0
.plane:
    mov word [ck_mlast], 0FFFFh               ; (the plane's tiles: look again)
    cmp word [ck_base], 0
    je .card
    call ck_clear                           ; the RAM canvas black, as a mode
    jmp short .one                          ; set leaves the card
.card:
    cmp byte [ck_f + CKF_PLANES], 1
    je .one
    mov dx, 3C4h                            ; mode 0Dh: write and read this
    mov al, 2                               ; plane alone (map mask, read
    out dx, al                              ; map select)
    inc dx
    mov cl, [ck_plane]
    mov al, 1
    shl al, cl
    out dx, al
    mov dx, 3CEh
    mov al, 4
    out dx, al
    inc dx
    mov al, [ck_plane]
    out dx, al
.one:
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
    call ck_enc                             ; THE ENCODER: the card -> the
    inc byte [ck_plane]                     ; stream
    mov al, [ck_plane]
    cmp al, [ck_f + CKF_PLANES]
    jb .plane
    cmp word [ck_base], 0
    je .cd
    call ck_clear                           ; (COMPOSE's frame left black)
    jmp short .done
.cd:
    cmp byte [ck_f + CKF_PLANES], 1
    je .done
    mov dx, 3C4h                            ; every plane written again,
    mov ax, 0F02h                           ; plane 0 read
    out dx, ax
    mov dx, 3CEh
    mov ax, 0004h
    out dx, ax
.done:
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
    mov cx, ax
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
    mov cx, ax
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
    mov bp, ax                              ; BP = the row
    push si
    push cx
    call ck_mtile                           ; SI -> the material's tile
    mov di, ck_tp                           ; ck_tp: its eight rows' byte
    mov cx, 8                               ; pairs, in the order the span's
.tp:                                        ; first byte takes them
    mov ax, [si]
    cmp byte [ck_f + CKF_TROW], 1
    jne .t2
    mov ah, al
    inc si
    jmp short .t3
.t2:
    add si, 2
.t3:
    test byte [ck_sb], 1
    jz .t4
    xchg al, ah
.t4:
    mov [di], ax
    add di, 2
    loop .tp
    pop cx
    mov si, bp
    shl si, 1
    add si, ck_rowt                         ; SI -> the first row's offset
    mov dx, [ck_sm]                         ; DL, DH: the ends' inverse masks
    mov es, [ck_card]
.r:                                         ; THE RECTANGLE'S ROWS: no setup
    push cx                                 ; but the row's offset and its
    mov di, [si]                            ; tile pair
    add di, [ck_sb]
    inc si
    inc si
    mov bx, bp
    and bx, 7
    shl bx, 1
    mov ax, [ck_tp + bx]
    inc bp
    mov cx, [ck_sn]
    jcxz .one
    mov bl, [es:di]
    xor bl, al
    and bl, dl
    xor bl, al
    mov [es:di], bl
    inc di
    dec cx
    xchg al, ah
    shr cx, 1
    rep stosw
    jnc .l
    stosb
    xchg al, ah
.l:
    mov bl, [es:di]
    xor bl, al
    and bl, dh
    xor bl, al
    mov [es:di], bl
    pop cx
    loop .r
    pop si
.x:
    ret
.one:
    mov bl, [es:di]
    xor bl, al
    and bl, dl
    xor bl, al
    mov [es:di], bl
    pop cx
    loop .r
    pop si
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
    mov cx, ax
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
    mov cx, ax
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
    mov cx, ax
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
    mov cl, 3
    div cl                                  ; AL = dx + 1, AH = dy + 1
    mov cl, ah
    cbw
    dec ax
    add [ck_x0], ax
    mov al, cl
    cbw
    dec ax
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
    push cx
    push dx
    push si
    mov ax, [ck_x0]
    cmp byte [ck_mir], 0
    je .n
    neg ax
    add ax, [ck_f + CKF_W]
    dec ax
.n:
    cmp ax, [ck_f + CKF_W]
    jae .x                                  ; (unsigned: left of 0 too)
    mov bx, [ck_y]
    cmp bx, [ck_f + CKF_H]
    jae .x
    mov dx, bx
    and dx, 7                               ; the tile's row
    shl bx, 1
    mov di, [ck_rowt + bx]
    mov cl, [ck_f + CKF_XSH]
    mov bx, ax
    shr bx, cl
    add di, bx                              ; the byte
    mov si, [ck_ptile]
    cmp byte [ck_f + CKF_TROW], 1
    je .t1
    shl dx, 1
    test bl, 1
    jz .t1
    inc dx
.t1:
    add si, dx
    mov ah, [si]                            ; AH = the tile's byte
    mov cl, al
    and cl, [ck_pmsk]                       ; the pixel in its byte
    cmp byte [ck_f + CKF_BPP], 1
    je .b
    shl cl, 1
.b:
    mov al, [ck_ptop]
    shr al, cl                              ; AL = its mask
    mov bl, [es:di]
    mov bh, bl
    xor bl, ah
    and bl, al
    xor bl, bh
    mov [es:di], bl
.x:
    pop si
    pop dx
    pop cx
    ret

ck_trap:                                    ; db m, dw y0, db n, dd x0, x1,
    lodsb                                   ; dx0, dx1 (16.16)
    mov [ck_m], al
    lodsw
    add ax, [ck_oy]
    mov [ck_y], ax
    lodsb
    xor ah, ah
    mov cx, ax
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
    mov bx, ax                              ; dx0
    lodsw
    mov dx, ax
    lodsw
    mov di, ax                              ; dx1
    lodsw
    mov bp, ax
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
    add si, [ck_tptr]
    mov ax, [si]                            ; AL = an even byte's, AH = odd's
    cmp byte [ck_f + CKF_TROW], 1
    jne .t2
    mov ah, al
.t2:
    shl bx, 1
    mov di, [ck_rowt + bx]
    add di, [ck_sb]
    test byte [ck_sb], 1
    jz .ev
    xchg al, ah                             ; (an odd first byte)
.ev:
    mov bx, [ck_sm]                         ; BL, BH: the ends' INVERSE masks
    mov cx, [ck_sn]
    mov es, [ck_card]
    jcxz .one
    mov dl, [es:di]                         ; the first byte: AL where the mask
    xor dl, al                              ; is, the card elsewhere
    and dl, bl
    xor dl, al
    mov [es:di], dl
    inc di
    dec cx
    xchg al, ah                             ; AL = the next byte's
    shr cx, 1
    rep stosw
    jnc .l
    stosb
    xchg al, ah
.l:
    mov bl, bh
.one:
    mov dl, [es:di]
    xor dl, al
    and dl, bl
    xor dl, al
    mov [es:di], dl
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

; ck_clear - the RAM canvas, a plane's rows, to zeros
ck_clear:
    push es
    mov es, [ck_card]
    mov di, [ck_base]
    mov ax, [ck_f + CKF_STR]
    mul word [ck_f + CKF_H]
    mov cx, ax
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
; card's rows, this plane's, as LIT FILL SKIP UP ROW ROWS. DS ours, ES the
; card throughout; a compare of two card rows swaps DS for its string op
; =============================================================================
ck_enc:
    mov es, [ck_card]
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
    add bx, ck_rowt
    mov [ck_rp], bx                         ; -> this row's offset
    mov dx, [bx]
    mov [ck_row], dx
    mov byte [ck_rin], 0                    ; the row is in the view's band
    cmp ax, [ck_f + CKF_VY0]
    jb .r1
    cmp ax, [ck_f + CKF_VY1]
    ja .r1
    mov byte [ck_rin], 1
.r1:
    ; ROW / ROWS: the first r of the list (ck_rset) whose row is this one
    mov si, ck_rset
.rw:
    lodsb
    or al, al
    jz .nr0
    xor ah, ah
    mov [ck_r], ax
    cmp ax, [ck_y]
    ja .nr0                                 ; (no row that far up)
    shl ax, 1
    mov bx, [ck_rp]
    sub bx, ax
    push si
    mov si, [bx]
    mov di, dx
    mov cx, [ck_f + CKF_STR]
    push ds
    push es
    pop ds
    repe cmpsb
    pop ds
    pop si
    jne .rw
    jmp short .same
.nr0:
    jmp .norow
.same:
    mov word [ck_k], 1                      ; how many rows on are each the
.rk:                                        ; row r up
    mov ax, [ck_y]
    add ax, [ck_k]
    cmp ax, [ck_f + CKF_H]
    jae .rkd
    cmp word [ck_k], 255
    jae .rkd
    mov bx, [ck_k]
    shl bx, 1
    add bx, [ck_rp]
    mov di, [bx]
    mov ax, [ck_r]
    shl ax, 1
    sub bx, ax
    mov si, [bx]
    mov cx, [ck_f + CKF_STR]
    push ds
    push es
    pop ds
    repe cmpsb
    pop ds
    jne .rkd
    inc word [ck_k]
    jmp short .rk
.rkd:
    mov al, 0FFh
    call ck_emit
    mov al, [ck_r]
    cmp word [ck_k], 2
    jb .r2
    or al, 80h
    call ck_emit
    mov al, [ck_k]
    call ck_emit
    mov ax, [ck_k]
    add [ck_y], ax
    jmp .row
.r2:
    call ck_emit
    inc word [ck_y]
    jmp .row
.norow:
    mov si, ck_rset                         ; THE ROW'S UP CANDIDATES, once a
    mov di, ck_cand                         ; row: each r of the list the row
    xor bx, bx                              ; has above it, its row's offset
.nc:                                        ; (ck_cand) and r (ck_candr)
    lodsb
    or al, al
    jz .nd
    xor ah, ah
    cmp ax, [ck_y]
    ja .nd
    mov [ck_candr + bx], al
    shl ax, 1
    push bx
    mov bx, [ck_rp]
    sub bx, ax
    mov ax, [bx]
    pop bx
    mov [di], ax
    add di, 2
    inc bx
    jmp short .nc
.nd:
    mov [ck_nc], bx
    mov word [ck_x], 0
    mov word [ck_litn], 0
.op:
    mov ax, [ck_x]
    mov cx, [ck_f + CKF_STR]
    sub cx, ax
    ja .o1
    call ck_flush
    inc word [ck_y]
    jmp .row
.o1:
    ; SKIP: zeros at most 64 (the view's bytes are zeros: the void drawn last)
    cmp cx, 64
    jbe .z1
    mov cx, 64
.z1:
    mov di, [ck_row]
    add di, ax
    mov dx, cx
    mov al, 0
    repe scasb
    je .z2
    inc cx
.z2:
    sub dx, cx                              ; DX = z
    mov bx, [ck_x]
    call ck_inview
    jc .skip
    cmp dx, 2
    jae .skip
    cmp dx, 1
    jne .up
    cmp word [ck_litn], 0
    jne .up
.skip:
    push dx
    call ck_flush
    pop dx
    add [ck_x], dx
    mov al, dl
    dec ax
    or al, 80h
    call ck_emit
    jmp .op
.up:
    ; the limit: the row's end and (in the band, left of it) the view
    mov ax, [ck_f + CKF_STR]
    sub ax, [ck_x]
    cmp byte [ck_rin], 0
    je .l1
    mov bl, [ck_f + CKF_VX0]
    xor bh, bh
    cmp [ck_x], bx
    jae .l1
    sub bx, [ck_x]
    cmp ax, bx
    jbe .l1
    mov ax, bx
.l1:
    mov [ck_lim], ax
    ; UP: of the list's rows above, the longest match (63 at most), the
    ; nearest of equals; a row whose first byte differs is passed over by
    ; one compare
    mov word [ck_bu], 0
    mov dx, [ck_row]
    mov di, [ck_x]
    add dx, di                              ; DX -> this byte, DI = x
    mov bx, dx
    mov ah, [es:bx]                         ; AH = it
    mov si, ck_cand                         ; (the row's candidates: .norow)
    mov cx, [ck_nc]
    jcxz .ud
.ur:
    mov bx, [si]                            ; BX = row y - r
    inc si
    inc si
    cmp ah, [es:bx + di]
    je .um
.un:
    loop .ur
    jmp short .ud
.um:
    push si                                 ; the first byte matches: the run
    push di
    push cx
    lea si, [bx + di]
    mov di, dx
    mov cx, [ck_lim]
    cmp cx, 63
    jbe .uc
    mov cx, 63
.uc:
    mov bx, cx
    push ds
    push es
    pop ds
    repe cmpsb
    pop ds
    je .ue
    inc cx                                  ; (the mismatch ended it)
.ue:
    sub bx, cx                              ; BX = k
    pop cx
    pop di
    pop si
    cmp bx, [ck_bu]
    jbe .un
    mov [ck_bu], bx
    mov bx, si                              ; r: the candidate's, by its place
    sub bx, ck_cand + 2
    shr bx, 1
    mov bl, [ck_candr + bx]
    xor bh, bh
    mov [ck_br], bx
    jmp short .un
.ud:
    ; FILL: the run of this byte, at most 64
    mov di, [ck_row]
    add di, [ck_x]
    mov cx, [ck_lim]
    cmp cx, 64
    jbe .fc
    mov cx, 64
.fc:
    mov al, [es:di]
    mov [ck_fb], al
    mov dx, cx
    repe scasb
    je .fe
    inc cx
.fe:
    sub dx, cx                              ; DX = f
    mov ax, [ck_bu]
    cmp ax, 3
    jb .nf
    cmp ax, dx
    jb .nf
    call ck_flush                           ; UP
    mov al, [ck_bu]
    dec ax
    or al, 0C0h
    call ck_emit
    mov al, [ck_br]
    call ck_emit
    mov ax, [ck_bu]
    add [ck_x], ax
    jmp .op
.nf:
    cmp dx, 3
    jb .lit
    push dx
    call ck_flush                           ; FILL
    pop dx
    add [ck_x], dx
    mov al, dl
    dec ax
    or al, 40h
    call ck_emit
    mov al, [ck_fb]
    call ck_emit
    jmp .op
.lit:
    cmp word [ck_litn], 0
    jne .l2
    mov ax, [ck_x]
    mov [ck_litx], ax
.l2:
    inc word [ck_litn]
    inc word [ck_x]
    jmp .op

; ck_inview - BX = a byte x -> CF=1 in the view (this row's band)
ck_inview:
    cmp byte [ck_rin], 0
    je .n
    cmp bl, [ck_f + CKF_VX0]
    jb .n
    cmp bl, [ck_f + CKF_VX1]
    ja .n
    stc
    ret
.n:
    clc
    ret

; ck_flush - the pending literal bytes, in chunks of 64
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
    call ck_emit
    mov si, [ck_row]
    add si, [ck_litx]
    add [ck_litx], cx
.b:
    mov al, [es:si]
    inc si
    call ck_emit
    loop .b
    jmp short .l
.x:
    ret

; ck_emit - AL to the stream. Keeps all
; but flags
ck_emit:                                    ; (the buffer holds the largest
    push di                                 ; ship's stream: rrvidhud.inc's
    push es                                 ; %error on RP_ABUF. The bound is
    les di, [ck_optr]                       ; for the card the encoder reads
    cmp di, [ck_oend]                       ; not being the art - a Hercules
    jae .o                                  ; page 0 with bytes in the view
    stosb                                   ; once wrote past the buffer: the
    mov [ck_optr], di                       ; rest is dropped, ck_ovf set,
.x:                                         ; CF=1 out and no key)
    pop es
    pop di
    ret
.o:
    mov byte [ck_ovf], 1
    jmp short .x

; the data: tiles, the ship rows, the ops (rrck?.inc)
%ifdef CK_HERC
 %include "rrckh.inc"
%else
 %include "rrckl.inc"
%endif
ck_rset:    db CK_RSET, 0                   ; the rows up UP and ROW look at
                                            ; (rrpanel.py RSET), in order
ck_ship_fmt equ ck_fmtsel
ck_end:

; --- bss: past the part, still in COMPOSE --------------------------------
absolute ck_end
ck_fmtsel   resb 1                          ; (CK_ENTRY's AH)
ck_plane    resb 1
ck_mir      resb 1
ck_ovf      resb 1
ck_rin      resb 1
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
ck_row      resw 1
ck_r        resw 1
ck_k        resw 1
ck_x        resw 1
ck_lim      resw 1
ck_bu       resw 1
ck_br       resw 1
ck_fb       resb 1
            resb 1
ck_litx     resw 1
ck_litn     resw 1
ck_rp       resw 1
ck_sb       resw 1
ck_sn       resw 1
ck_sm       resw 1
ck_tptr     resw 1
ck_base     resw 1
ck_tp       resw 8
ck_cand     resw 16                     ; the row's UP candidates' offsets
ck_candr    resb 16                     ; ...their r
ck_nc       resw 1
ck_ptile    resw 1
ck_pmsk     resb 1
ck_ptop     resb 1
ck_mlast    resb 1
            resb 1
ck_rowt     resw 348
ck_bssend:
