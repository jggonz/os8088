; =============================================================================
; os8088 - apps/flipper/ffpages.inc - A TABLE'S PAGES, drawn (FLIPPER-SPEC 86).
; For a table whose displays show whole pictures of their own - words, boxes,
; figures, bars - and not the engine's three lines: included by its code, which
; defines FFG_VAL (its proc for a value: AL = the code -> DX:AX, or SI = a word
; that ends in 0 from FFG_WORDS up; it may clobber all but DS, SP), FFG_LONG (the
; first code whose number is short: no comma), FFG_WORDS, and for op 8 FFG_SLOT (BL =
; which -> AL = its level, CF = 1 the lit one).
; tools/ffpages.py has the bytes and is the reference for what they draw. THEY ARE
; BEHIND THE CLIPS, in the clips' segment: the page that is up has its ops here.
;
; THE CANVAS IS HERE, 24 rows of 16 bytes, 2 bits a dot. A new page is drawn into
; it over as many images as it takes while the old one stands, and goes to the
; video module whole (FFV_DTEXT 5); from then on an op that shows a value or
; blinks is drawn again when what it shows changes, and its rows alone go. The
; module marks the dots that differ and pays for them as for its own lines.
; =============================================================================
FFG_LIVE    equ 0               ; [ffg_st]: the page stands (0, and asked as that)
FFG_DRAW    equ 1               ; its ops are being drawn
FFG_SEND    equ 2               ; its rows go, four a time
FFG_NDYN    equ 12              ; ops of a page that may change, at most
FFG_OPS     equ 144             ; bytes of a page's ops, at most (ffpages.py)
FFG_CNEW    equ 1700            ; PIT counts: a page's ops fetched, its canvas dark;
FFG_CSEND   equ 1600            ; four rows sent
FFG_CLOOK   equ 400             ; the look at what stands

; ffg_asked - the end of a table's FFTH_PAGEQ: AL = the page -> AH = 6, CF = 1: the whole
; display is its own. When the last text up was the engine's (a pause, a refusal, the
; letters, the three best: [ffe_dsig]) the module's layer was begun again for it, so the
; canvas that stands goes there once more, whole. Keeps AL
ffg_asked:
    mov ah, 6
    cmp [ffe_dsig + 1], ah
    je .r
    cmp byte [ffg_st], FFG_DRAW ; (one that is being drawn goes when it is done)
    je .r
    mov byte [ffg_st], FFG_SEND
    mov byte [ffg_y], 0
.r:
    stc
    ret

; -----------------------------------------------------------------------------
; ffg_run - an image: AL = the page wanted, [ffe_dleft] what the image has (given up
; as it is spent) -> AL = 0: all of it is as it should be. Clobbers all but DS, SP
; -----------------------------------------------------------------------------
ffg_run:
    cld
    mov byte [ffg_more], 1
    push ax
    call ffe_wnow
    mov [ffg_t0], ax
    pop ax
    cmp al, [ffg_pg]
    je .same
    push ax
    mov bx, FFG_CNEW
    call ffg_time
    pop ax
    jc .r
    call ffg_new
.same:
    cmp byte [ffg_st], FFG_LIVE
    je .live
.l:
    cmp byte [ffg_st], FFG_SEND
    je .send
    call ffg_next               ; -> SI = the op that is next; CF = 1: no more
    jc .drawn
    call ffg_cost
    call ffg_time
    jc .back
    call ffg_sig
    call ffg_keep
    call ffg_draw
    jmp short .l
.back:
    mov [ffg_op], si            ; (this one again)
    jmp short .done
.drawn:
    mov byte [ffg_st], FFG_SEND
    mov byte [ffg_y], 0
.send:
    mov bx, FFG_CSEND
    call ffg_time
    jc .done
    mov dh, [ffg_y]
    mov ch, 4
    call ffg_rows
    add byte [ffg_y], 4
    cmp byte [ffg_y], 24
    jb .send
    mov byte [ffg_st], FFG_LIVE
.done:
    call ffe_wnow
    sub ax, [ffg_t0]
    sub [ffe_dleft], ax
    jae .r
    mov word [ffe_dleft], 0
.r:
    mov al, [ffg_more]
    ret
.live:                          ; THE PAGE STANDS: what has changed of it
    mov bx, FFG_CLOOK
    call ffg_time
    jc .r
    mov word [ffg_op], ffg_ops
    mov word [ffg_k], 0
.c:
    call ffg_next
    jc .lx
    test byte [si + 1], 80h
    jz .c
    call ffg_sig
    mov bx, [ffg_k]
    cmp ax, [ffg_was + bx]
    jne .new
    inc bx
    inc bx
    mov [ffg_k], bx
    jmp short .c
.new:
    push ax
    call ffg_cost
    add bx, 400                 ; (and its rows sent)
    call ffg_time
    pop ax
    jc .done
    mov bx, [ffg_k]
    mov dx, [ffg_was + bx]
    mov [ffg_old], dx           ; (what it showed: a bar moves by the difference)
    call ffg_keep
    push si
    mov byte [ffg_df], 1
    mov word [ffg_rc], 1000h    ; (the whole of its rows, if it says no less)
    call ffg_draw               ; -> CH = its rows, [ffg_rc] the bytes of them
    mov byte [ffg_df], 0
    pop si
    mov dh, [si + 2]
    mov dl, [ffg_rc]
    call ffg_at
    mov si, di
    mov cl, [ffg_rc + 1]
    or cl, cl
    jz .c
    push ds
    pop es
    mov al, 8                   ; that much of the module's, as it is here
    FFE_VCALL FFV_DTEXT
    jmp short .c
.lx:
    mov byte [ffg_more], 0
    jmp .done

; ffg_time - BX = the counts a thing may take: CF = 1, the image has not got them
; (what it had when it came, less what has gone). Clobbers AX, DX
ffg_time:
    call ffe_wnow
    jc .r
    sub ax, [ffg_t0]
    add ax, bx
    cmp [ffe_dleft], ax         ; (CF = 1: less)
.r:
    ret

; ffg_cost - op SI -> BX = the counts it may take (measured, the 95th of a hundred)
ffg_cost:
    mov bl, [si + 1]
    and bx, 15
    cmp bl, 5
    jne .n
    cmp byte [si + 11], 0       ; (a bar in cells, all of them)
    je .n
    cmp byte [ffg_st], FFG_LIVE
    je .n
    mov bx, 4900
    ret
.n:
    cmp byte [si + 1], 1        ; (small letters that do not change: by how many)
    jne .n1
    mov al, [si]
    mov ah, 125
    test byte [si + 3], 3       ; (not on whole bytes: half as much again)
    jz .n0
    mov ah, 185
.n0:
    mul ah
    mov bx, ax
    ret
.n1:
%ifdef FFG_BIGPIC               ; (A TABLE WHOSE PICTURES ARE LARGE, up to 24 rows of 8 bytes:
    cmp bl, 4                   ; 14 counts a byte. The table's 672 are 12 rows of 4)
    jne .n2
    mov al, [si + 4]
    mul byte [si + 5]
    mov bl, 14
    mul bl
    mov bx, ax
    ret
.n2:
    cmp bl, 2                   ; (large letters: 3,924 at worst, on a Hercules)
    jne .n3
    cmp byte [ffg_st], FFG_LIVE
    jne .n4
    test byte [si + 1], 40h     ; (one that blinks is drawn whole there too)
    jz .n3
.n4:
    mov bx, 4200
    ret
.n3:
%endif
    mov bl, [.t - 1 + bx]
    mov cl, 5
    cmp byte [ffg_st], FFG_LIVE ; (a figure on a page that stands: what differs)
    jne .s
%ifndef FFG_BIGPIC
    mov al, [si + 1]            ; (but large letters that blink: all of them)
    and al, 4Fh
    cmp al, 42h
    je .s
%endif
    dec cx
.s:
    shl bx, cl
    ret
.t: db 2600 / 32, 5300 / 32, 640 / 32, 672 / 32, 1200 / 32, 2000 / 32, 672 / 32, 1500 / 32

; ffg_new - AL = a page: its ops here, those that pages share among them, the canvas
; dark, and where the module has the letters
ffg_new:
    mov [ffg_pg], al
    mov byte [ffg_st], FFG_DRAW
    push ds
    pop es
    xor ah, ah
    shl ax, 1
    mov si, [ffe_l + FFL_CLIPO]
    push ds
    mov ds, [ffe_l + FFL_CLIPS]
    add si, [si + 4]            ; (the clips' bytes: ffdmd.py's head)
    mov bp, si
    add si, ax
    mov si, [si]
    add si, bp
    mov di, ffg_ops
    xor dx, dx                  ; DX = where to go on after ops that pages share
    xor ch, ch
.op:
    mov cl, [si]
    jcxz .oe
    cmp byte [si + 1], 9
    je .o9
    rep movsb
    jmp short .op
.o9:
    lea dx, [si + 4]
    mov si, [si + 2]
    add si, bp
    jmp short .op
.oe:
    mov si, dx
    xor dx, dx
    or si, si
    jnz .op
    pop ds
    mov [di], dl
    mov [ffg_pgo], bp
    mov word [ffg_op], ffg_ops
    xor ax, ax
    mov [ffg_k], ax
    mov di, ffg_cv
    mov cx, 24 * 8
    rep stosw
    mov al, 7                   ; (the module's letters: where)
    FFE_VCALL FFV_DTEXT
    mov [ffg_f3], ax
    mov [ffg_f5], dx
    mov [ffg_dbl], cx
    ret

; ffg_next - SI = the op, [ffg_op] behind it; CF = 1: there are no more. Clobbers AX
ffg_next:
    mov si, [ffg_op]
    mov al, [si]
    cbw
    add [ffg_op], ax            ; (CF = 0)
    cmp ax, 1
    ret

; ffg_keep - AX = what op SI shows: kept, when it is one that may change.
; Preserves AX, SI
ffg_keep:
    test byte [si + 1], 80h
    jz .r
    mov bx, [ffg_k]
    mov [ffg_was + bx], ax
    inc bx
    inc bx
    cmp bx, 2 * FFG_NDYN
    jae .r
    mov [ffg_k], bx
.r:
    ret

; ffg_sig - what op SI shows, as a word -> AX (a slot's is drawn from it). Keeps SI
ffg_sig:
    mov al, [si + 1]
    test al, 20h
    jz .nv
    push si
    push ax
    mov al, [si + 7]
    push ax
    call FFG_VAL
    pop bx
    cmp bl, FFG_WORDS
    jb .num
    mov ax, si                  ; (a word: where it is)
    xor dx, dx
.num:
    add ax, dx                  ; (a long one's two halves in one)
    adc ax, dx
    pop bx
    pop si
    and bl, 15
    cmp bl, 5
    je ffg_dots                 ; (a bar: how many of its dots)
    test byte [si + 1], 40h
    jz .r
    cmp byte [ffg_lit], 0
    je .r
    xor ax, 5AA5h
.r:
    ret
.nv:
    and al, 15
    cmp al, 8
    je .slot
    mov al, [ffg_lit]
    xor ah, ah
    ret
.slot:
    mov bl, [si + 3]
    push si
    call FFG_SLOT               ; AL = its level, CF = 1: the lit one
    pop si
    mov ah, 0
    jnc .s1
    mov ah, 2
    sub ah, [ffg_lit]           ; (lit and in the lit half 1, in the dark 2)
.s1:
    shl al, 1
    shl al, 1
    or al, ah
    xor ah, ah
    ret

; ffg_dots - AX = a value: how many dots of bar SI are lit -> AX. Keeps SI
ffg_dots:
    mov cx, [si + 8]            ; CX = the most
    cmp ax, cx
    jbe .m
    mov ax, cx
.m:
    mov bl, [si + 4]
    xor bh, bh
    mul bx
    shl ax, 1
    rcl dx, 1
    add ax, cx
    adc dx, 0
    shl cx, 1
    div cx                      ; w v / most, to the nearest
    mov bl, [si + 11]
    or bl, bl
    jz .r
    add bl, [si + 10]           ; whole cells alone
    mov cl, bl
    shr cl, 1
    add al, cl
    div bl
    mul bl
.r:
    ret

; ffg_rows - rows DH.. (CH of them) of the canvas to the module's text layer
ffg_rows:
    push ds
    pop es
    mov al, dh
    xor ah, ah
    mov cl, 4
    shl ax, cl
    add ax, ffg_cv
    mov si, ax
    mov cl, ch
    xor ch, ch
    mov al, 5
    FFE_VCALL FFV_DTEXT
    ret

; -----------------------------------------------------------------------------
; ffg_draw - op SI into the canvas -> CH = its rows. Clobbers all but DS, SP
; -----------------------------------------------------------------------------
ffg_draw:
    push ds
    pop es
    mov bl, [si + 1]
    and bx, 15
    shl bx, 1
    jmp [.op - 2 + bx]
.op:
    dw .t3, .t5, .box, .pic, .bar, .bank, .ball, .slot
.shade:                         ; AL = shades: AL = the one the blink chooses
    test byte [si + 1], 40h
    jz .on
    cmp byte [ffg_lit], 0
    jne .on
.off:
    and al, 15
    ret
.on:
%rep 4
    shr al, 1
%endrep
    ret
.t5:
.t3:
    call ffg_words              ; [ffg_buf]: its characters, CX how many
    mov al, [si + 1]
    and al, 15
    mov ah, 4
    cmp al, 1
    je .w
    mov ah, 6
.w:
    mov al, cl
    mul ah
    dec ax                      ; AL = the dots they take
    mov dl, [si + 3]
    cmp dl, 80h
    jb .x                       ; DL = where they begin
    mov dl, 63
    ja .right
    inc dx
    sub dl, al
    shr dl, 1
    inc dx                      ; (in the middle, on the even dot of two as near:
    and dl, 0FEh                ; FLIPPER-SPEC 107)
    jmp short .x
.right:
    sub dl, al
.x:
    mov dh, [si + 2]
    mov [ffg_n], cl
    mov ch, 5
    test byte [si + 1], 1
    jnz .h
    mov ch, 7
.h:
    test byte [si + 1], 20h     ; what stood there goes first
    jz .nc
    mov ax, [si + 5]
    mov [ffg_rc], ax
    test byte [si + 1], 1
    jnz .cls
    mov al, [ffg_df]            ; (in the big letters, of the same length at the
                                ; same place: what differs goes over it alone)
    mov ch, dl
    cmp [ffg_lx], cx
    mov [ffg_lx], cx
    mov ch, 7
    jne .cls0
    or al, al
    jnz .nc
.cls0:
    mov byte [ffg_df], 0
.cls:
    push dx
    push cx
    mov dl, [si + 5]
    call ffg_at
    mov al, ch
    mov bl, [si + 6]
    xor bh, bh
    mov dx, 16
    sub dx, bx
    mov ah, 0
    xchg al, ah                 ; AL = 0, AH = the rows
.cl:
    mov cx, bx
    rep stosb
    add di, dx
    dec ah
    jnz .cl
    pop cx
    pop dx
.nc:
    cmp byte [ffg_n], 0         ; (a word that is not said now)
    je .tr
    test byte [si + 1], 40h     ; (the blink is another shade, not another letter:
    jz .nb                      ; every one is drawn)
    mov byte [ffg_df], 0
.nb:
    mov al, [si + 4]
    call .shade
    push cx
    push si
    test byte [si + 1], 1
    mov si, ffg_buf
    jz .big
    call ffg_small
    jmp short .td
.big:
    call ffg_big
.td:
    pop si
    pop cx
.tr:
    ret
.box:
    mov al, [si + 6]
    test byte [si + 1], 20h
    jz .b0
    push ax
    push si
    mov al, [si + 7]
    call FFG_VAL
    pop si
    mov dl, [si + 8]
    xor dh, dh
    cmp ax, dx
    pop ax
    jae .b1
    call .off
    jmp short .b2
.b1:
    call .on
    jmp short .b2
.b0:
    call .shade
.b2:
    mov dx, [si + 2]            ; DL = its row, DH its first dot
    xchg dl, dh
    mov cx, [si + 4]
    call .span
    push cx
    call ffg_box
    pop cx
    ret
.span:                          ; CL dots from dot DL: the bytes, as [ffg_rc]
    push ax
    mov ah, dl
    add ah, cl
    dec ah
    mov al, dl
%rep 2
    shr ah, 1
    shr al, 1
%endrep
    sub ah, al
    inc ah
    mov [ffg_rc], ax
    pop ax
    ret
.pic:
    mov dl, [si + 3]
    mov dh, [si + 2]
    call ffg_at
    mov cx, [si + 4]            ; CL = its rows, CH bytes a row
    mov [ffg_rc], dl
    mov [ffg_rc + 1], ch
    mov bx, [si + 6]
    test byte [si + 1], 40h
    jz .p1
    cmp byte [ffg_lit], 0
    jne .p1
    mov bx, [si + 8]
.p1:
    mov si, bx
    xchg cl, ch
    push cx
    call ffg_copy
    pop cx
    ret
.bar:
    call ffg_sig                ; AX = the dots that are lit
    mov dl, [si + 3]
    mov dh, [si + 2]
    mov cl, [si + 4]
    call .span
    xor cx, cx                  ; from CL to CH of it: all, or since the last
    mov ch, [si + 4]
    cmp byte [ffg_df], 0
    je .bw
    mov cx, [ffg_old]
    mov ch, al
    cmp cl, ch
    jbe .bw
    xchg cl, ch
.bw:
    mov [ffg_bw], cx
    mov ah, al
    mov ch, [si + 5]
    cmp byte [si + 11], 0
    jne .cells
    mov al, [ffg_bw]            ; one bar: what of it is lit, and what is not
    add dl, al
    mov cl, ah
    cmp cl, [ffg_bw + 1]
    jbe .b3
    mov cl, [ffg_bw + 1]
.b3:
    sub cl, al
    jbe .b4
    call .part
.b4:
    mov cl, [ffg_bw + 1]
    mov al, [ffg_bw]
    cmp al, ah
    jae .b5
    mov al, ah
.b5:
    sub cl, al
    jbe .bd
    xor ah, ah
    call .part
    jmp short .bd
.cells:
    xor al, al                  ; AL = a cell's first dot
    mov ch, 1                   ; (its rows are one row, and that one copied)
.cell:
    mov cl, [si + 10]
    cmp al, [ffg_bw + 1]
    jae .down
    push ax
    cmp al, [ffg_bw]
    jb .c2
    cmp al, ah
    mov ah, 1
    jb .c1
    mov ah, 0
.c1:
    call .part
    sub dl, cl
.c2:
    pop ax
    add al, cl
    add al, [si + 11]
    add dl, cl
    add dl, [si + 11]
    jmp short .cell
.down:
    mov dl, [ffg_rc]
    call ffg_at
    mov cx, [si + 4]
    push cx
    push si
    dec ch                      ; (more rows than one)
    mov bl, [ffg_rc + 1]
.dr:
    push cx
    mov si, di
    add di, 16
    push di
    mov cl, bl
    xor ch, ch
    rep movsb
    pop di
    pop cx
    dec ch
    jnz .dr
    pop si
    pop cx
    ret
.bd:
    mov ch, [si + 5]
    ret
.part:                          ; CL dots from DL, lit when AH is not 0; DL behind
    or cl, cl                   ; them
    jz .pr
    push ax
    push cx
    push dx
    mov al, [si + 6]
    or ah, ah
    jz .p0
    call .on
    jmp short .p2
.p0:
    call .off
.p2:
    call ffg_box
    pop dx
    pop cx
    pop ax
    add dl, cl
.pr:
    ret
.bank:
    push si
    mov al, [si + 7]
    call FFG_VAL
    pop si
    push ds
    pop es
    mov dl, [si + 3]
    mov dh, [si + 2]
    call ffg_at                 ; DI = its first byte, AX = the chips lit
    mov cl, [si + 4]
    mov [ffg_rc], dl
    mov [ffg_rc + 1], cl
    xor ch, ch
    mov si, [si + 5]
    mov dl, 5
.k:
    push ax
    push si
    or ax, ax
    jns .k0
    xor ax, ax
.k0:
    cmp ax, 8
    jbe .k1
    mov al, 8
.k1:
    mul cl
    add si, ax
    mov ch, 3
.k2:
    push cx
    push si
    mov ch, 1
    call ffg_copy
    pop si
    pop cx
    dec ch
    jnz .k2
    add di, 16
    pop si
    pop ax
    sub ax, 8
    dec dl
    jnz .k
    mov ch, 19
    ret
.ball:
    push si
    mov al, [si + 7]
    call FFG_VAL
    pop si
    push ds
    pop es
    push ax
    xor dl, dl
    mov dh, [si + 2]
    call ffg_at
    push di
    xor ax, ax                  ; its five rows: dark, but for the rail
    mov cx, 16
    rep stosw
    mov ax, 5555h
    mov cl, 8
    rep stosw
    xor ax, ax
    mov cl, 16
    rep stosw
    pop di
    pop ax
    dec ax
    dec ax                      ; AX = its first dot
    mov bx, ax
    shr ax, 1
    shr ax, 1
    add di, ax
    and bx, 3
    mov ax, bx
    shl bx, 1
    shl bx, 1
    add bx, ax
    shl bx, 1
    add bx, [si + 3]
    mov si, bx
    mov cx, 502h
    call ffg_copy
    mov ch, 5
    ret
.slot:                          ; A CARD SLOT: its picture, the pips' row twice in it
    call ffg_sig
    mov ah, al
    and al, 3
    shr ah, 1
    shr ah, 1
    mov bx, ax                  ; BL = its look, BH its level
    mov dl, [si + 4]
    mov dh, [si + 2]
    call ffg_at
    mov cl, [si + 5]
    mov [ffg_rc], dl
    mov [ffg_rc + 1], cl
    mov dx, [si + 6]            ; DL, DH = the neighbours' dots in its end bytes
    mov si, [si + 8]
    mov al, bl
    shl al, 1
    shl al, 1
    add al, bh
    add al, 30
    mul cl
    push ax                     ; (the pips' row)
    mov al, 10
    mul bl
    mul cl
    mov bx, si
    add si, ax
    mov ch, 8
    call ffg_blend
    pop ax
    push si
    mov si, bx
    add si, ax
    mov ch, 1
    push si
    call ffg_blend
    pop si
    mov ch, 1
    call ffg_blend
    pop si
    mov ch, 2
    call ffg_blend
    mov ch, 12
    ret

; ffg_blend - ffg_copy, but the dots DL of a row's first byte and DH of its last are
; left as they are; SI goes on. Keeps BX, CL, DX
ffg_blend:
    push bp
    add si, [ffg_pgo]
    mov bp, [ffg_pgo]
    push ds
    mov ds, [ffe_l + FFL_CLIPS]
.r:
    push cx
    push di
    lodsb
    mov ah, [es:di]
    and ah, dl
    or al, ah
    stosb
    xor ch, ch
    dec cx
    dec cx
    rep movsb
    lodsb
    mov ah, [es:di]
    and ah, dh
    or al, ah
    stosb
    pop di
    pop cx
    add di, 16
    dec ch
    jnz .r
    pop ds
    sub si, bp
    pop bp
    ret

; ffg_words - text op SI -> [ffg_buf], CX characters. Keeps SI
ffg_words:
    push si
    mov cl, [si]
    xor ch, ch
    sub cl, 5
    test byte [si + 1], 20h
    lea si, [si + 5]
    jz .d
    add si, 3
    sub cl, 3
.d:
    mov di, ffg_buf
.c:
    lodsb
    or al, al
    js .v
    stosb
.n:
    loop .c
    mov cx, di
    sub cx, ffg_buf
    pop si
    ret
.v:
    push cx
    push si
    push di
    push ax
    call FFG_VAL
    pop bx
    cmp bl, FFG_WORDS
    jae .w
    push bx
    call ffe_fmt                ; SI = its figures, CX = how many
    pop bx
    pop di
    push ds
    pop es
.f:
    lodsb
    cmp al, ','
    jne .f1
    cmp bl, FFG_LONG
    jae .f2
.f1:
    stosb
.f2:
    loop .f
    jmp short .vd
.w:
    pop di
    push ds
    pop es
.w1:
    lodsb
    or al, al
    jz .vd
    stosb
    jmp short .w1
.vd:
    pop si
    pop cx
    jmp short .n

; ffg_at - byte DL of row DH -> DI. Keeps the rest
ffg_at:
    push ax
    mov al, dh
    xor ah, ah
%rep 4
    shl ax, 1
%endrep
    add al, dl
    add ax, ffg_cv
    mov di, ax
    pop ax
    ret

; ffg_copy - CH rows of CL bytes at SI of the pages to DI, which goes down with them
ffg_copy:
    add si, [ffg_pgo]
    push ds
    mov ds, [ffe_l + FFL_CLIPS]
.r:
    push cx
    push di
    xor ch, ch
    rep movsb
    pop di
    pop cx
    add di, 16
    dec ch
    jnz .r
    pop ds
    ret

; ffg_shd - AL = a shade: [ffg_lv] = it as two bytes of dots. Clobbers AX, BX
ffg_shd:
    mov bx, ffg_sm
    and al, 3
    xlatb
    mov ah, al
    mov [ffg_lv], ax
    ret

; ffg_box - CL dots of CH rows from dot DL of row DH, shade AL. Clobbers AX, BX,
; CX, DX, DI
ffg_box:
    call ffg_shd
    push dx
    shr dl, 1
    shr dl, 1
    call ffg_at
    pop dx
    xor bh, bh
    mov bl, dl
    and bl, 3
    mov ah, [ffg_lm + bx]       ; AH = the first byte's dots
    add cl, dl
    dec cx                      ; CL = the last dot (there is one: no borrow)
    mov bl, cl
    and bl, 3
    mov al, [ffg_rm + bx]       ; AL = the last byte's
    shr cl, 1
    shr cl, 1
    shr dl, 1
    shr dl, 1
    sub cl, dl                  ; CL = bytes after the first
    jnz .two
    and ah, al
.two:
    mov dl, ah
    mov dh, ah
    not dh                      ; DH, DL = what of the first byte stays, and goes in
    mov bl, al
    mov bh, al
    not bh                      ; BH, BL = of the last
    mov ax, [ffg_lv]
    and dl, al
    and bl, al
.r:
    push di
    mov al, [di]
    and al, dh
    or al, dl
    stosb
    or cl, cl
    jz .n
    push cx
    mov al, ah
    xor ch, ch
    dec cx
    rep stosb
    mov al, [di]
    and al, bh
    or al, bl
    mov [di], al
    pop cx
.n:
    pop di
    add di, 16
    dec ch
    jnz .r
    ret

; ffg_small - [ffg_n] characters at SI in the 3 x 5 letters, from dot DL of row DH,
; shade AL, over what is there. Clobbers all but DS, SP; ES is the module's
ffg_small:
    call ffg_shd
    mov cl, dl
    and cl, 3
    shl cl, 1
    shr dl, 1
    shr dl, 1
    call ffg_at
    mov es, [ffe_l + FFL_VDS]
    mov bp, [ffg_lv]
.c:
    lodsb
    sub al, ' '
    xor ah, ah
    mov bx, ax
    shl bx, 1
    shl bx, 1
    add bx, ax
    add bx, [ffg_f3]
    mov ch, 5
    or cl, cl
    jnz .s
    mov dx, bp                  ; (on a whole byte: a letter is one, its ground too)
%assign FFG_R 0
%rep 5
    mov al, [es:bx + FFG_R]
    and al, dl
    mov [di + 16 * FFG_R], al
 %assign FFG_R FFG_R + 1
%endrep
    inc di
    jmp short .n1
.s:
    mov ah, [es:bx]
    xor al, al
    shr ax, cl
    mov dx, ax
    and ax, bp
    not dx
    xchg dl, dh
    and dx, [di]
    xchg al, ah
    or ax, dx
    mov [di], ax
    inc bx
    add di, 16
    dec ch
    jnz .s
    sub di, 5 * 16 - 1
.n1:
    dec byte [ffg_n]
    jnz .c
    ret

; ffg_big - the same in the 5 x 7, six dots a letter, from an even dot, each over its
; own six; [ffg_df] = 1: those alone that are not what [ffg_lt] has, and [ffg_rc] is
; the bytes of them
ffg_big:
    call ffg_shd
    mov cx, [ffg_dbl]
    mov word [ffg_km], 0F00h
    test dl, 2
    jz .e
    add cx, 64                  ; (the module's second table: two dots on)
    mov word [ffg_km], 00F0h
.e:
    shr dl, 1
    shr dl, 1
    call ffg_at
    cmp byte [ffg_df], 0
    je .e1
    mov word [ffg_rc], 00FFh    ; (the first byte, and for now the last + 1)
.e1:
    mov es, [ffe_l + FFL_VDS]
    mov dx, [ffg_lv]
.c:
    mov al, [si]
    cmp byte [ffg_df], 0
    je .d
    cmp al, [si + ffg_lt - ffg_buf]
    je .skip
    mov ax, di
    sub ax, ffg_cv
    and al, 15
    cmp al, [ffg_rc]
    jae .d0
    mov [ffg_rc], al
.d0:
    inc ax
    inc ax
    mov [ffg_rc + 1], al
    mov al, [si]
.d:
    mov [si + ffg_lt - ffg_buf], al
    push si
    sub al, ' '
    xor ah, ah
    mov bp, ax
    shl ax, 1
    shl ax, 1
    shl ax, 1
    sub ax, bp
    add ax, [ffg_f5]
    mov bp, ax
%assign FFG_R 0
%rep 7
    mov bl, [es:bp + FFG_R]
    xor bh, bh
    add bx, cx
    mov ax, [es:bx]
    and ax, dx
    xchg al, ah
    mov si, [di + 16 * FFG_R]
    and si, [ffg_km]
    or ax, si
    mov [di + 16 * FFG_R], ax
 %assign FFG_R FFG_R + 1
%endrep
    pop si
.skip:
    inc si
    inc di
    xor word [ffg_km], 0FF0h    ; six dots on: a byte and a half
    cmp cx, [ffg_dbl]
    je .h
    sub cx, 64
    inc di
    jmp short .n
.h:
    add cx, 64
.n:
    dec byte [ffg_n]
    jnz .c
    cmp byte [ffg_df], 0
    je .r
    mov al, [ffg_rc]            ; (where it ends -> how many: none, when nothing
    sub [ffg_rc + 1], al        ; differed)
    jnc .r
    mov byte [ffg_rc + 1], 0
.r:
    ret

ffg_sm:     db 0, 55h, 0AAh, 0FFh
ffg_lm:     db 0FFh, 3Fh, 0Fh, 03h
ffg_rm:     db 0C0h, 0F0h, 0FCh, 0FFh
ffg_pg:     db 0FFh             ; the page (0FFh: none yet)
ffg_st:     db 0                ; FFG_LIVE...
ffg_y:      db 0
ffg_more:   db 0
ffg_lit:    db 0                ; the blink's lit half
ffg_n:      db 0
ffg_df:     db 0                ; 1: over what stands, by the difference
            align 2, db 0
ffg_rc:     dw 0                ; what was drawn: its first byte, how many
ffg_old:    dw 0
ffg_bw:     dw 0
ffg_km:     dw 0
ffg_lx:     dw 0
ffg_lv:     dw 0
ffg_t0:     dw 0                ; the clock as this image's part began
ffg_op:     dw 0
ffg_pgo:    dw 0                ; the pages, in the clips' segment
ffg_k:      dw 0
ffg_f3:     dw 0                ; the module's letters (FFV_DTEXT 7)
ffg_f5:     dw 0
ffg_dbl:    dw 0
ffg_was:    times FFG_NDYN dw 0 ; what each op that may change last showed
ffg_buf:    times 20 db 0
ffg_lt:     times 20 db 0       ; what the big letters last said
ffg_ops:    times FFG_OPS db 0  ; the page's ops, those it shares among them
ffg_cv:     times 24 * 16 db 0
