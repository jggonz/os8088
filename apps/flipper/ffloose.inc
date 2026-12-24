; =============================================================================
; os8088 - apps/flipper/ffloose.inc - LOOSE SPRITES (FLIPPER-SPEC 81): a thing
; with holes that may be anywhere, UNDER the ball - 640K's bug, a card, a part
; or a chip in the air, and the captive ball. Included by ffvga.asm and
; ff6845.inc; a table that has none says so (FFBK_LOOSE) and costs a compare.
;
; A SLOT is one such thing, and it is shown by the machinery every sprite is:
; its picture is COMPOSED IN A CELL - the table under it, the thing over that -
; and the cell is then a sprite's one picture, owed to the glass and paid after
; the sync with the rest. So the ball over it, a view that moves and a box half
; out of the view are what they are for a flipper, and nothing is written twice.
; Two sprites a slot: the SECOND is where it is now; the FIRST, when a move is
; too far for one cell to hold both places, puts the plate back where it was.
; THE VGA keeps the plate under a slot's thing (two places in turn: the last one
; may still be owed), for its picture is the glass. THE CGA AND THE HERCULES
; have the picture, and NO LOOSE THING IS EVER IN IT: a cell is made from it, the
; plate goes back from it, and what else is read from it - a row the view gains,
; the ball's box - has the thing laid over from its cell (ffv_lrow, ffv_lover).
; Their first build put the thing into the picture and took it out again: 45k
; clocks an image of the captive ball's flight on a Hercules, where this is 20k.
; Not ported from anywhere; the cell is FLIPPER-SPEC 24's union.
; =============================================================================
%define LB_A 0                  ; a box, as the VGA's B_*: byte across, line,
%define LB_Y 2                  ; bytes, lines
%define LB_W 4
%define LB_H 6
LS_BOX      equ 0               ; a slot's state: where its thing is...
LS_ON       equ 8               ; byte: it is there
LS_SV       equ 9               ; byte: (the VGA) which place keeps the plate
LS_PIC      equ 10              ; words: as it was asked for
LS_X        equ 12
LS_LN       equ 14
LS_CB       equ 16              ; (the small cards) the cell's box...
LS_AT       equ 24              ; ...where in it the thing's own box begins...
LS_OB       equ 26              ; ...and the box the first sprite puts back
%ifdef FFLO_VGA
LS_SIZE     equ LS_CB
%else
LS_SIZE     equ 34
%endif
FFLO_MAXW   equ 4               ; the small cards: words a line of a picture has

; ffv_linit - the chunk's loose sprites, all away. Clobbers AX, BX, CX, DI
%ifmacro FFV_ONCE 0
    FFV_ONCE
%endif
ffv_linit:
    mov word [ffv_lot], 0
    mov word [ffv_lfst], 0FFFFh
    mov byte [ffv_lon], 0
%ifndef FFLO_VGA
    mov word [ffv_ll2], 0FFFFh
%endif
    mov bx, [ffv_fj + FFJ_FLS]
    or bx, bx
    jz .r
    mov bx, [ffv_fj + bx + FFBK_LOOSE]
    or bx, bx
    jz .r
    add bx, ffv_fj
    mov [ffv_lot], bx
    mov ax, [bx + FFLO_FIRST]
    mov [ffv_lfst], ax
    push es
    push ds
    pop es
    mov di, ffv_ls
    mov cx, FFLO_MAX * LS_SIZE / 2
    xor ax, ax
    rep stosw
    pop es
.r:
    ret
%ifmacro FFV_STAY 0
    FFV_STAY
%endif

; -----------------------------------------------------------------------------
; ffv_lask - FFV_LOOSE's arguments (AL, DX, CX, SI: ffabi.inc) kept, and its
; slot found: [ffv_lsp] its first sprite, [ffv_ltb] its places, [ffv_lsl] and SI
; its state. CF = 1: this table has no such slot. Clobbers AX, BX, DX, DI
; -----------------------------------------------------------------------------
ffv_lask:
    mov bx, [ffv_lot]
    or bx, bx
    jz .no
    cmp al, [bx + FFLO_NSLOT]
    jae .no
    mov [ffv_lpic], dx
    mov [ffv_lx], cx
    mov [ffv_lline], si
    xor ah, ah
    mov si, ax
    shl ax, 1
    add ax, [bx + FFLO_FIRST]
    mov [ffv_lsp], ax
    mov ax, si
    mov dl, LS_SIZE
    shl si, 1
    shl si, 1
    shl si, 1
    lea di, [bx + si + FFLO_SLOTS]
    mov [ffv_ltb], di
    mul dl
    add ax, ffv_ls
    mov si, ax
    mov [ffv_lsl], si
    clc
    ret
.no:
    stc
    ret

; ffv_lnew - what was asked for is what is there: the slot's state from
; [ffv_ln] and the arguments. Clobbers AX, SI, DI, ES
ffv_lnew:
    push ds
    pop es
    mov di, [ffv_lsl]
    cmp byte [di + LS_ON], 0
    jne .k
    inc byte [ffv_lon]
.k:
    mov si, ffv_ln
    movsw
    movsw
    movsw
    movsw
    mov byte [di + LS_ON - 8], 1
    mov ax, [ffv_lpic]
    mov [di + LS_PIC - 8], ax
    mov ax, [ffv_lx]
    mov [di + LS_X - 8], ax
    mov ax, [ffv_lline]
    mov [di + LS_LN - 8], ax
    ret

; ffv_lunion - [ffv_lb] = the slot's box and the new one's ([ffv_ln]) in one; CF
; = 1: they do not meet, or the cell does not hold it, and it is the new alone.
; Clobbers everything but DS
ffv_lunion:
    push ds
    pop es
    mov si, ffv_ln
    mov di, ffv_lb
    movsw
    movsw
    movsw
    movsw
    mov si, [ffv_lsl]
    mov di, ffv_lb
    mov bx, [ffv_ltb]
    mov cl, [bx + FFLS_CW]
    call .axis
    jc .ur
    inc si
    inc si
    inc di
    inc di
    mov cl, [bx + FFLS_CH]
    call .axis
    jnc .r
.ur:
    mov si, ffv_ln
    mov di, ffv_lb
    movsw
    movsw
    movsw
    movsw
    stc
.r:
    ret
.axis:                          ; one axis: the box at DI joined to that at SI,
    xor ch, ch                  ; CX = the most
    mov ax, [si]
    mov dx, ax
    add dx, [si + LB_W]
    mov bp, [di]
    add bp, [di + LB_W]         ; BP = the new one's end
    cmp ax, bp
    jae .no
    cmp [di], dx
    jae .no
    cmp ax, [di]
    jbe .a1
    mov ax, [di]
.a1:
    cmp dx, bp
    jae .a2
    mov dx, bp
.a2:
    sub dx, ax
    cmp cx, dx
    jb .no
    mov [di], ax
    mov [di + LB_W], dx
    clc
    ret
.no:
    stc
    ret

; ffv_linter - where the box at SI meets the cell's, [ffv_lb]: AX, DX = its
; first byte and line, BX, BP = bytes and lines. CF = 1: it does not
ffv_linter:
    mov ax, [si + LB_A]
    mov bx, ax
    add bx, [si + LB_W]
    cmp ax, [ffv_lb + LB_A]
    jae .1
    mov ax, [ffv_lb + LB_A]
.1:
    mov dx, [ffv_lb + LB_A]
    add dx, [ffv_lb + LB_W]
    cmp bx, dx
    jbe .2
    mov bx, dx
.2:
    sub bx, ax
    jbe .no
    mov dx, [si + LB_Y]
    mov bp, dx
    add bp, [si + LB_H]
    cmp dx, [ffv_lb + LB_Y]
    jae .3
    mov dx, [ffv_lb + LB_Y]
.3:
    push ax
    mov ax, [ffv_lb + LB_Y]
    add ax, [ffv_lb + LB_H]
    cmp bp, ax
    jbe .4
    mov bp, ax
.4:
    pop ax
    sub bp, dx
    jbe .no
    clc
    ret
.no:
    stc
    ret

; ffv_lgeo - [ffv_ln]: the box of picture [ffv_lpic] at [ffv_lx], [ffv_lline];
; [ffv_lsh] = its shift, [ffv_lrec] = its record. Clobbers AX-DX, SI, ES
ffv_lgeo:
    mov ax, [ffv_lpic]
    cmp ax, FFLX_BALL
    jae .ball
    mov si, ax
    shl si, 1
    add si, ax
    shl si, 1
%if FFLP_SIZE != 6
 %error "ffv_lgeo: a picture's record is six bytes"
%endif
    mov bx, [ffv_lot]
    add si, [bx + FFLO_PICS]
    add si, ffv_fj
    mov [ffv_lrec], si
    mov bl, [si + FFLP_W]
    mov bh, [si + FFLP_H]
    mov al, [si + FFLP_HY]
    cbw
    mov dx, ax
    mov al, [si + FFLP_HX]
    cbw
    jmp short .have
.ball:
%ifdef FFLO_VGA
    mov es, [ffv_bseg]
    mov bx, FFV_RH * 256 + 4
%else
    mov es, [ffv_ball0]
    mov bx, FV_RH * 256 + FV_SPB
%endif
    xor dh, dh
    mov dl, [es:FFB_RHY]
    xor ah, ah
    mov al, [es:FFB_RHX]
.have:                          ; BL, BH its bytes and lines, AX, DX its place in it
    neg dx
    add dx, [ffv_lline]
    mov [ffv_ln + LB_Y], dx
    neg ax
    add ax, [ffv_lx]
    mov cx, ax
    and cl, 3
    mov [ffv_lsh], cl
    shr ax, 1
    shr ax, 1
    mov [ffv_ln + LB_A], ax
%ifdef FFLO_VGA
    or cl, cl
    jz .w0
    inc bl                      ; (a shifted picture spills into one more)
.w0:
%endif
    mov al, bl
    xor ah, ah
    mov [ffv_ln + LB_W], ax
    mov al, bh
    mov [ffv_ln + LB_H], ax
    ret

%ifdef FFLO_VGA
; =============================================================================
; THE VGA: the cells are VRAM beside the compose buffer, 80 addresses to a line,
; and every copy is the latches'
; =============================================================================
; -----------------------------------------------------------------------------
; ffv_loose - FFV_LOOSE. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffv_loose:
    call ffv_lask
    jnc .go
.r0:
    ret
.go:
    cmp word [ffv_lpic], 0FFh
    jne .new
    cmp byte [si + LS_ON], 0
    je .r0
    call ffv_lready             ; (what it still owed is paid)
    call .off                   ; AWAY: the plate back
    mov si, [ffv_lsl]
    mov byte [si + LS_ON], 0
    dec byte [ffv_lon]
    jmp ffv_ldone
.new:
    call ffv_lready
    call ffv_lgeo               ; [ffv_ln] = its box now
    call ffv_lunion
    mov si, [ffv_lsl]
    jc .was                     ; (apart: the new box alone - nothing there yet?)
    cmp byte [si + LS_ON], 0
    jne .cell
    push ds
    pop es
    mov si, ffv_ln
    mov di, ffv_lb
    movsw
    movsw
    movsw
    movsw
    jmp short .cell
.was:                           ; BOTH places in one cell, when they meet...
    cmp byte [si + LS_ON], 0
    je .cell
    call .off                   ; ...or the plate back over the old one
.cell:
    call ffv_lcell              ; the cell: the table, without ball or thing
    mov si, [ffv_lsl]
    xor byte [si + LS_SV], 1
    call ffv_lkeep              ; the plate under it kept
    call ffv_ldraw              ; ...and the thing
    mov si, ffv_lb
    mov di, [ffv_ltb]
    mov ax, [di + FFLS_C]
    mov bx, [ffv_lsp]
    inc bx
    call ffv_lowes
    call ffv_lnew
    jmp ffv_ldone
.off:                           ; the first sprite: the old box, as kept
    mov si, [ffv_lsl]
    call ffv_lsave
    mov bx, [ffv_lsp]
    jmp ffv_lowes

; ffv_lsave - AX = where the slot at [ffv_lsl] keeps the plate now. Clobbers
; DI
ffv_lsave:
    mov di, [ffv_lsl]
    mov al, [di + LS_SV]
    xor ah, ah
    shl ax, 1
    add ax, [ffv_ltb]
    mov di, ax
    mov ax, [di + FFLS_S0]
    ret

; ffv_lat - AX = a place's first address, SI = its box, and DX, CX a line and an
; address on the glass: AX = where that is in it. Clobbers BX, DX
ffv_lat:
    push ax
    mov ax, dx
    sub ax, [si + LB_Y]
    call ffv_mul80
    add ax, cx
    sub ax, [si + LB_A]
    pop dx
    add ax, dx
    ret

; ffv_lready - what the slot's sprites still owe is paid: only one the view does
; not hold can (the rest went after the last sync), so nobody sees it. Leaves
; write mode 1
ffv_lready:
    call ffv_lmode
    mov bx, [ffv_lsp]
    call .p
    mov bx, [ffv_lsp]
    inc bx
.p:
    cmp byte [ffv_po + bx], 0
    je .r
    jmp ffv_pone
.r:
    ret

; ffv_lstale - loose sprite BX's cell is on the glass, and where the thing is not it is
; GROUND THAT WAS KEPT: where that is a display's, the display's rows may have been
; written since, and what they were came back with it (FLIPPER-SPEC 105.8: two dots of
; a bar for as long as the page stood). So those rows are owed again, but for what the
; thing itself lies over: that is asked for when it leaves. A thing by no display is
; four compares. Preserves BX
ffv_lstale:
    push bx
    mov ax, bx
    shl bx, 1
    mov si, [ffv_recp + bx]     ; SI = its record
    mov dx, [si + FFJF_X]       ; the cell, out to whole dots of a display: [ffv_lsr] =
    and dl, ~1                  ; from and past, across and down
    mov [ffv_lsr], dx
    mov dx, [si + FFJF_X]
    add dx, [si + FFJF_W]
    inc dx
    and dl, ~1
    mov [ffv_lsr + 2], dx
    mov dx, [si + FFJF_Y]
    and dl, ~1
    mov [ffv_lsr + 4], dx
    mov dx, [si + FFJF_Y]
    add dx, [si + FFJF_H]
    inc dx
    and dl, ~1
    mov [ffv_lsr + 6], dx
    sub ax, [ffv_lfst]
    shr ax, 1
    mov ah, LS_SIZE
    mul ah
    add ax, ffv_ls
    mov si, ax                  ; SI = the slot
    xor di, di
.d:
    call .disp
    add di, 4
    cmp di, 8
    jb .d
    pop bx
    ret
.disp:                          ; the display at DI of the two: its rows and bytes that
    mov ax, [ffv_dxy + di]      ; the cell has: AX, BX from and past, CX, DX down
    mov bx, ax
    add bx, 32
    mov cx, [ffv_dxy + di + 2]
    mov dx, cx
    add dx, FV_DLINES
    cmp ax, [ffv_lsr]
    jae .x0
    mov ax, [ffv_lsr]
.x0:
    cmp bx, [ffv_lsr + 2]
    jbe .x1
    mov bx, [ffv_lsr + 2]
.x1:
    cmp cx, [ffv_lsr + 4]
    jae .y0
    mov cx, [ffv_lsr + 4]
.y0:
    cmp dx, [ffv_lsr + 6]
    jbe .y1
    mov dx, [ffv_lsr + 6]
.y1:
    cmp ax, bx
    jae .r
    cmp cx, dx
    jae .r
.row:                           ; a dot row at a time (there are few)
    push ax
    push bx
    cmp byte [si + LS_ON], 0
    je .m
    mov bp, [si + LB_Y]         ; is the thing on it?
    cmp cx, bp
    jb .m
    add bp, [si + LB_H]
    cmp cx, bp
    jae .m
    mov bp, [si + LB_A]         ; then as far as it, or from behind it on
    cmp bp, ax
    jbe .right
    and bp, ~1
    cmp bx, bp
    jbe .m
    mov bx, bp
    jmp short .m
.right:
    add bp, [si + LB_W]
    inc bp
    and bp, ~1
    cmp ax, bp
    jae .m
    mov ax, bp
.m:
    cmp ax, bx
    jae .n
    push cx
    push dx
    push di
    sub ax, [ffv_dxy + di]      ; a canvas byte is two addresses, a row two lines
    sub bx, [ffv_dxy + di]
    sub cx, [ffv_dxy + di + 2]
    shr ax, 1
    shr bx, 1
    shr cx, 1
    mov dh, cl
    mov dl, al
    mov cl, bl
    dec cx
    mov ch, 1
    call fd_mark
    pop di
    pop dx
    pop cx
.n:
    pop bx
    pop ax
    inc cx
    inc cx
    cmp cx, dx
    jb .row
.r:
    ret

; ffv_ldone - write mode 0 again, all four planes
ffv_ldone:
    mov dx, 3CEh
    mov ax, 4005h
    out dx, ax
    mov dx, 3C4h
    mov ax, 0F02h
    out dx, ax
    ret

; ffv_lcell - the cell = the glass at [ffv_lb], the ball's own pixels put back
; under it and then the thing's. WHERE THE THING STANDS THE GLASS IS NOT READ,
; when the cell holds the whole of its box: what it keeps goes in, and what is
; beside that box comes off the glass (FLIPPER-SPEC 89)
ffv_lcell:
    mov ax, [ffv_lb + LB_Y]
    call ffv_mul80
    add ax, [ffv_lb + LB_A]
    mov [ffv_lk], ax            ; (the cell's first address on the glass)
    mov si, [ffv_lsl]
    cmp byte [si + LS_ON], 0
    je .whole
    mov cx, [si + LB_A]         ; the thing's box in the cell's: from CX, line
    sub cx, [ffv_lb + LB_A]     ; BX, to DX and AX
    jb .whole
    mov dx, cx
    add dx, [si + LB_W]
    cmp dx, [ffv_lb + LB_W]
    ja .whole
    mov bx, [si + LB_Y]
    sub bx, [ffv_lb + LB_Y]
    jb .whole
    mov ax, bx
    add ax, [si + LB_H]
    cmp ax, [ffv_lb + LB_H]
    jbe .round
.whole:
    mov si, [ffv_lk]
    mov di, [ffv_ltb]
    mov di, [di + FFLS_C]
    mov bx, [ffv_lb + LB_W]
    mov bp, [ffv_lb + LB_H]
    call ffv_lcopy
    call .ball
    mov si, [ffv_lsl]
    cmp byte [si + LS_ON], 0
    je .sr
    call ffv_lsave
    mov si, [ffv_lsl]
    jmp .paste
.sr:
    ret
.round:
    mov [ffv_lin], cx
    mov [ffv_lin + 2], bx
    mov [ffv_lin + 4], dx
    mov [ffv_lin + 6], ax
    mov bp, bx
    or bp, bp                   ; above it, the cell wide
    jz .r1
    xor ax, ax
    mov bx, [ffv_lb + LB_W]
    call .strip
.r1:
    mov bx, [ffv_lin + 6]       ; below it
    mov bp, [ffv_lb + LB_H]
    sub bp, bx
    jz .r2
    shl bx, 1
    mov ax, [ffv_r80 + bx]
    mov bx, [ffv_lb + LB_W]
    call .strip
.r2:
    mov bx, [ffv_lin + 2]       ; its own first line in the cell
    mov bp, [ffv_lin + 6]
    sub bp, bx
    shl bx, 1
    mov ax, [ffv_r80 + bx]
    mov [ffv_lin + 2], ax
    mov bx, [ffv_lin]           ; left of it
    or bx, bx
    jz .r3
    push bp
    call .strip
    pop bp
.r3:
    mov ax, [ffv_lin + 4]       ; right of it
    mov bx, [ffv_lb + LB_W]
    sub bx, ax
    jz .r4
    add ax, [ffv_lin + 2]
    call .strip
.r4:
    call .ball
    call ffv_lsave              ; and what it keeps, whole
    mov si, ax
    mov di, [ffv_ltb]
    mov di, [di + FFLS_C]
    add di, [ffv_lin]
    add di, [ffv_lin + 2]
    mov bx, [ffv_lsl]
    mov bp, [bx + LB_H]
    mov bx, [bx + LB_W]
    jmp ffv_lcopy
.strip:                         ; BX addresses by BP lines from AX in the cell
    mov si, ax
    add si, [ffv_lk]
    mov di, [ffv_ltb]
    mov di, [di + FFLS_C]
    add di, ax
    jmp ffv_lcopy
.ball:
    cmp byte [ffv_old], 0
    je .sr
    mov si, ffv_o
    mov ax, [ffv_sold]
.paste:                         ; the box at SI, kept at AX, over the cell
    mov [ffv_lk], ax
    push si
    call ffv_linter
    pop si
    jc .r
    mov cx, ax
    push bx
    push dx
    mov ax, [ffv_lk]
    call ffv_lat
    pop dx
    push ax
    mov di, [ffv_ltb]
    mov ax, [di + FFLS_C]
    mov si, ffv_lb
    call ffv_lat
    mov di, ax
    pop si
    pop bx
    jmp ffv_lcopy
.r:
    ret

; ffv_lkeep - the cell's part under the thing, kept; [ffv_lk] = where in the
; cell that is
ffv_lkeep:
    mov bx, [ffv_ln + LB_Y]
    sub bx, [ffv_lb + LB_Y]
    shl bx, 1
    mov ax, [ffv_r80 + bx]
    add ax, [ffv_ln + LB_A]
    sub ax, [ffv_lb + LB_A]
    mov di, [ffv_ltb]
    add ax, [di + FFLS_C]
    mov [ffv_lk], ax
    push ax
    call ffv_lsave
    mov di, ax
    pop si
    mov bx, [ffv_ln + LB_W]
    mov bp, [ffv_ln + LB_H]
    jmp ffv_lcopy

; ffv_ldraw - the picture into the cell: THE BALL'S OWN BLIT
ffv_ldraw:
    mov al, [ffv_lsh]
    mov [ffv_nsh], al
    mov es, [ffv_bseg]
    mov ax, [ffv_lpic]
    sub ax, FFLX_BALL
    jb .pic
    mul word [es:FFBV_RLEN]     ; a roll frame: the shared runs, its data
    add ax, [es:FFBV_ROLL]
    mov [ffv_fdat], ax
    mov ax, [es:FFBV_RUNS]
    mov [ffv_frun], ax
    mov ax, [ffv_lk]
    mov [ffv_cpos], ax
    jmp ffv_planes
.pic:
    push word [ffv_bseg]
    mov es, [ffv_dseg]
    mov [ffv_bseg], es
    mov si, [ffv_lrec]
    mov si, [si + FFLP_DATA]
    mov ax, [es:si]
    mov [ffv_frun], ax
    mov ax, [es:si + 2]
    mov [ffv_fdat], ax
    mov ax, [ffv_lk]
    mov [ffv_cpos], ax
    call ffv_planes
    pop word [ffv_bseg]
    ret

; ffv_lowes - sprite BX is the box at SI, its picture at AX: owed to the glass,
; the last of those that are. (An entry of it that is there still, paid, comes
; off the list: the first sprite goes down before the second)
ffv_lowes:
    push ax
    shl bx, 1
    mov di, [ffv_recp + bx]
    shr bx, 1
    mov ax, [si + LB_A]
    mov [di + FFJF_X], ax
    mov ax, [si + LB_Y]
    mov [di + FFJF_Y], ax
    mov ax, [si + LB_W]
    mov [di + FFJF_W], ax
    mov ax, [si + LB_H]
    mov [di + FFJF_H], ax
    mov ah, al
    xor al, al
    mov si, bx
    shl si, 1
    mov [ffv_pp + si], ax       ; (every line of it)
    pop ax
    sub ax, [ffv_fj + FFJ_STORE]
    mov [di + FFJF_AT], ax      ; (below 0: 80 to a line, FLIPPER-SPEC 16.4)
    mov byte [ffv_pose + bx], 0
    mov byte [ffv_po + bx], 1
    mov byte [ffv_anyo], 1
    cmp byte [ffv_oin + bx], 0
    je .add
    xor si, si
.f:
    cmp [ffv_ol + si], bl
    je .off
    inc si
    jmp short .f
.off:
    inc si                      ; (the last of them already: it stays)
    cmp si, [ffv_oln]
    je .there
    dec si
    dec word [ffv_oln]
.o1:
    cmp si, [ffv_oln]
    jae .add
    mov al, [ffv_ol + si + 1]
    mov [ffv_ol + si], al
    inc si
    jmp short .o1
.add:
    mov byte [ffv_oin + bx], 1
    mov si, [ffv_oln]
    mov [ffv_ol + si], bl
    inc word [ffv_oln]
.there:
    ret
%else
; =============================================================================
; THE CGA AND THE HERCULES: the cells are in the pose store's segment, their
; lines as far apart as they are wide; the table is the picture
; =============================================================================
; -----------------------------------------------------------------------------
; ffv_loose - FFV_LOOSE. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffv_loose:
    call ffv_lask
    jnc .go
.r0:
    ret
.go:
    cmp word [ffv_lpic], 0FFh
    jne .new
    cmp byte [si + LS_ON], 0
    je .r0
    mov byte [si + LS_ON], 0    ; AWAY: the plate back
    dec byte [ffv_lon]
    call ffv_llist
    jmp short .off
.new:
    call ffv_lgeo               ; [ffv_ln] = its box now
    call ffv_lunion
    mov si, [ffv_lsl]
    jc .was                     ; (apart: the new box alone - nothing there yet?)
    cmp byte [si + LS_ON], 0
    jne .cell
    push ds                     ; (nothing there yet: the new box alone)
    pop es
    mov si, ffv_ln
    mov di, ffv_lb
    movsw
    movsw
    movsw
    movsw
    jmp short .cell
.was:                           ; BOTH places in one cell, when they meet...
    cmp byte [si + LS_ON], 0
    je .cell
    call .off                   ; ...or the plate back over the old one
.cell:
    call ffv_lcell              ; the cell: the table, without thing or ball
    call ffv_ldraw              ; ...and the thing
    call ffv_lnew
    push ds
    pop es
    mov di, [ffv_lsl]
    mov ax, [ffv_lk]
    mov [di + LS_AT], ax
    add di, LS_CB
    mov si, ffv_lb
    movsw
    movsw
    movsw
    movsw
    call ffv_llist
    mov bx, [ffv_lsp]
    inc bx
    jmp ffv_gowes
.off:                           ; the first sprite: the old box, from the picture
    push ds
    pop es
    mov si, [ffv_lsl]
    lea di, [si + LS_OB]
    movsw
    movsw
    movsw
    movsw
    mov bx, [ffv_lsp]
    jmp ffv_gowes

; ffv_llist - [ffv_ll2]: of each thing that is there its first line, the one past
; its last and its state, ended by a first line of 0FFFFh: what a row and the
; ball's box look at, every one. Clobbers AX, SI, DI
ffv_llist:
    mov si, ffv_ls
    mov di, ffv_ll2
.s:
    cmp byte [si + LS_ON], 0
    je .n
    mov ax, [si + LB_Y]
    mov [di], ax
    add ax, [si + LB_H]
    mov [di + 2], ax
    mov [di + 4], si
    add di, 6
.n:
    add si, LS_SIZE
    cmp si, ffv_ls + FFLO_MAX * LS_SIZE
    jb .s
    mov word [di], 0FFFFh
    ret

; ffv_lrect - BX bytes by BP lines: DS:SI to ES:DI, AX and DX more bytes from a
; line's end to the next's start (from, to). Clobbers CX, SI, DI, BP
ffv_lrect:
.l:
    mov cx, bx
    shr cx, 1
    rep movsw
    jnc .e
    movsb
.e:
    add si, ax
    add di, dx
    dec bp
    jnz .l
    ret

; ffv_lcell - the cell = the picture at [ffv_lb], brought up to date there (the
; bug's box and the middle flipper's meet, though no pixel does); [ffv_lk] = where in the cell
; the thing's own box begins
ffv_lcell:
    cmp byte [ffv_stale], 0
    je .up
    mov byte [ffv_flo], 1
    mov ax, [ffv_lb + LB_A]
    mov [ffv_fx0], ax
    add ax, [ffv_lb + LB_W]
    mov [ffv_fx1], ax
    mov ax, [ffv_lb + LB_Y]
    mov dx, ax
    add dx, [ffv_lb + LB_H]
    call ffv_fresh
    mov byte [ffv_flo], 0
.up:
    mov ax, [ffv_lb + LB_Y]
    call ffv_src                ; ES:SI = the line (a box lies in one claim:
    add si, [ffv_lb + LB_A]     ; tools/ffk640.py keep_whole)
    mov di, [ffv_ltb]
    mov di, [di + FFLS_C]
    mov ax, [ffv_ln + LB_Y]
    sub ax, [ffv_lb + LB_Y]
    mul word [ffv_lb + LB_W]
    add ax, [ffv_ln + LB_A]
    sub ax, [ffv_lb + LB_A]
    add ax, di
    mov [ffv_lk], ax
    mov bx, [ffv_lb + LB_W]
    mov bp, [ffv_lb + LB_H]
    mov ax, FV_IMGB
    sub ax, bx
    xor dx, dx
    push ds
    push es
    mov es, [ffv_pseg]
    pop ds
    call ffv_lrect
    pop ds
    ret

; -----------------------------------------------------------------------------
; ffv_lglass - sprite BX, one of theirs: its box onto the glass, the lines the
; ring holds ([ffv_wlo], [ffv_whi]) - the first of two from the picture, the
; second from its cell. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffv_lglass:
    mov ax, bx
    sub ax, [ffv_lfst]
    shr ax, 1                   ; CF = 1: the second
    pushf
    mov dl, LS_SIZE
    mul dl
    add ax, ffv_ls
    mov si, ax
    popf
    jnc .plate
    mov ax, [si + LS_AT]        ; the cell's own first byte: its box's corner
    mov di, si                  ; from the thing's
    push ax
    mov ax, [di + LB_Y]
    sub ax, [di + LS_CB + LB_Y]
    mul word [di + LS_CB + LB_W]
    add ax, [di + LB_A]
    sub ax, [di + LS_CB + LB_A]
    pop dx
    sub dx, ax
    mov ax, dx
    mov dx, [di + LS_CB + LB_W]
    add di, LS_CB
    ; (falls into ffv_lput)

; ffv_lput - the box at DI from the store's AX, its lines DX apart, to the ring:
; what [ffv_wlo] and [ffv_whi] have of it. Clobbers everything but DS
ffv_lput:
    mov [ffv_lk], ax
    mov [ffv_lsk], dx
    call .clip
    jbe .r
    mov ax, bx
    sub ax, [di + LB_Y]
    push cx
    mul word [ffv_lsk]
    pop cx
    add ax, [ffv_lk]
    mov si, ax
    mov ax, bx
    mov dx, [ffv_lsk]
    sub dx, [di + LB_W]
    mov bx, [ffv_pseg]
    jmp ffv_wlines
.r:
    ret
.clip:                          ; BX = the first line, CX = lines (ZF, CF: none)
    mov bx, [di + LB_Y]
    mov cx, bx
    add cx, [di + LB_H]
    cmp bx, [ffv_wlo]
    jae .c1
    mov bx, [ffv_wlo]
.c1:
    cmp cx, [ffv_whi]
    jbe .c2
    mov cx, [ffv_whi]
.c2:
    mov ax, [di + LB_A]
    mov [ffv_rx], ax
    mov ax, [di + LB_W]
    mov [ffv_rw], ax
    cmp cx, bx
    jbe .c3
    sub cx, bx
    ret
.c3:
    xor cx, cx
    ret
ffv_lglass.plate:
    lea di, [si + LS_OB]
    call ffv_lput.clip
    jbe ffv_lput.r
    push cx
    push bx
    mov ax, bx
    push di
    call ffv_src
    pop di
    add si, [di + LB_A]
    pop ax
    pop cx
    mov dx, FV_IMGB
    sub dx, [di + LB_W]
    mov bx, es
    jmp ffv_wlines

; -----------------------------------------------------------------------------
; ffv_lrow - row AX has been written to the ring from the picture: what is
; loose on it, over it. Preserves every register
; -----------------------------------------------------------------------------
ffv_lrow:
    push ax
    push si
%rep FV_LSH
    shl ax, 1
%endrep
    mov si, ffv_ll2 - 6
.q:
    add si, 6
    cmp ax, [si + 2]            ; (past its last line)
    jae .q1
    add ax, FV_RL
    cmp ax, [si]
    ja .some
    sub ax, FV_RL
.q1:
    cmp word [si], 0FFFFh
    jne .q
    pop si
    pop ax
    ret
.some:
    push bx
    push cx
    push dx
    push di
    push bp
    push es
    push word [ffv_wlo]
    push word [ffv_whi]
    mov [ffv_whi], ax
    sub ax, FV_RL
    mov [ffv_wlo], ax
.s:
    mov ax, [si]
    cmp ax, 0FFFFh
    je .e
    cmp ax, [ffv_whi]
    jae .n
    mov ax, [si + 2]
    cmp ax, [ffv_wlo]
    jbe .n
    push si
    mov si, [si + 4]
    mov di, si
    mov ax, [si + LS_AT]
    mov dx, [si + LS_CB + LB_W]
    call ffv_lput
    pop si
.n:
    add si, 6
    jmp short .s
.e:
    pop word [ffv_whi]
    pop word [ffv_wlo]
    pop es
    pop bp
    pop di
    pop dx
    pop cx
    pop bx
    pop si
    pop ax
    ret

; -----------------------------------------------------------------------------
; ffv_lover - the ball's box at DI has been filled from the picture: what is
; loose in it, over it. Preserves DI; clobbers the rest but DS
; -----------------------------------------------------------------------------
ffv_lover:
    mov si, ffv_ll2             ; (none on its lines, mostly)
    mov ax, [di + BX_Y]
    mov dx, ax
    add dx, [di + BX_H]
.q:
    cmp dx, [si]
    jbe .q1
    cmp ax, [si + 2]
    jb .some
.q1:
    add si, 6
    cmp word [si - 6], 0FFFFh
    jne .q
    ret
.some:
    mov ax, [di + BX_X]
    mov [ffv_lb + LB_A], ax
    mov ax, [di + BX_Y]
    mov [ffv_lb + LB_Y], ax
    mov ax, [di + BX_W]         ; (words)
    shl ax, 1
    mov [ffv_lb + LB_W], ax
    mov ax, [di + BX_H]
    mov [ffv_lb + LB_H], ax
    mov si, ffv_ls
.s:
    cmp byte [si + LS_ON], 0
    je .n
    push di
    push si
    call ffv_linter             ; AX, DX, BX, BP
    jc .m
    mov cx, ax
    push dx
    mov ax, dx                  ; where in the buffer: line x 12 + its byte
    sub ax, [ffv_lb + LB_Y]
%if FV_BW != 12
 %error "ffv_lover: a line of the box's buffer is twelve bytes"
%endif
    shl ax, 1
    shl ax, 1
    mov dx, ax
    shl ax, 1
    add ax, dx
    add ax, cx
    sub ax, [ffv_lb + LB_A]
    add ax, [di + BX_BUF]
    mov di, ax
    pop ax
    sub ax, [si + LB_Y]         ; ...and in the cell
    mul word [si + LS_CB + LB_W]
    add ax, cx
    sub ax, [si + LB_A]
    add ax, [si + LS_AT]
    push ax
    mov ax, [si + LS_CB + LB_W]
    sub ax, bx
    pop si
    mov dx, FV_BW
    sub dx, bx
    push ds
    pop es
    push ds
    mov ds, [ffv_pseg]
    call ffv_lrect
    pop ds
.m:
    pop si
    pop di
.n:
    add si, LS_SIZE
    cmp si, ffv_ls + FFLO_MAX * LS_SIZE
    jb .s
    ret

; -----------------------------------------------------------------------------
; ffv_lmeets - sprite BX has been asked for another pose: A LOOSE THING OVER ITS
; BOX is made again over it, and goes to the glass after it. Clobbers everything
; but DS
; -----------------------------------------------------------------------------
ffv_lmeets:
    call ffv_recsi              ; (a record begins as a box: X, Y, W, H)
    push ds
    pop es
    mov di, ffv_lb
    movsw
    movsw
    movsw
    movsw
    xor ax, ax
    mov si, ffv_ls
.s:
    cmp byte [si + LS_ON], 0
    je .n
    push ax
    push si
    call ffv_linter
    pop si
    pop ax
    jc .n
    push ax
    push si
    mov dx, [si + LS_PIC]       ; (its slot asks for what it shows)
    mov cx, [si + LS_X]
    mov si, [si + LS_LN]
    call ffv_loose
    pop si
    pop ax
    ret                         ; (a box is under one thing at most)
.n:
    add si, LS_SIZE
    inc ax
    cmp ax, FFLO_MAX
    jb .s
.r:
    ret

; ffv_ldraw - the picture into the cell: mask AND, picture OR, by words
ffv_ldraw:
    mov ax, [ffv_lpic]
    sub ax, FFLX_BALL
    jb .pic
    shl ax, 1                   ; a roll frame at this shift, and the shift's
    shl ax, 1                   ; mask (ffv_blit's)
    add al, [ffv_lsh]
    mov bx, FV_RSZ
    mul bx
    add ax, FV_ROLL
    mov dx, ax
    mov al, [ffv_lsh]
    mov ah, FV_RSZ
    mul ah
%if FV_RSZ > 255
 %error "ffv_ldraw: FV_RSZ is a byte here"
%endif
    add ax, FV_MASK
    mov si, ax
    mov bx, dx
    mov ax, [ffv_ball0]
    jmp short .go
.pic:
    mov di, [ffv_lrec]
    mov si, [di + FFLP_DATA]
    mov al, [di + FFLP_W]
    mul byte [di + FFLP_H]
    mov bx, ax
    add bx, si
    mov ax, [ffv_pseg]
.go:                            ; AX:SI = the mask, BX = the picture
    sub bx, si
    dec bx
    dec bx                      ; (the picture's word behind SI)
    mov di, [ffv_lk]
    mov es, [ffv_pseg]
    mov cx, [ffv_ln + LB_W]
    mov dx, [ffv_lb + LB_W]
    sub dx, cx
    shr cx, 1                   ; a line is straight code, entered CX words
    mov bp, cx                  ; from its end (7 bytes a word)
    shl cx, 1
    shl cx, 1
    shl cx, 1
    sub bp, cx
    add bp, ..@ffv_lw1
    mov cx, [ffv_ln + LB_H]
    push ds
    mov ds, ax
.l:
    jmp bp                      ; STKBALANCE-OK: a jump into straight code
..@ffv_lw0:
%rep FFLO_MAXW
    lodsw
    and ax, [es:di]
    or ax, [bx + si]
    stosw
%endrep
..@ffv_lw1:
    add di, dx
    loop .l
    pop ds
    ret
    times (7 * FFLO_MAXW) - (..@ffv_lw1 - ..@ffv_lw0) db 0 ; (a word IS 7 bytes,
    times (..@ffv_lw1 - ..@ffv_lw0) - (7 * FFLO_MAXW) db 0 ; or the build stops)

%endif

%macro FFLO_VARS 0
    align 2, db 0
ffv_lot:    dw 0                ; FFLO_*, here (0: the table has none)
ffv_lfst:   dw 0FFFFh           ; the first sprite of theirs
ffv_lpic:   dw 0                ; what ffv_loose was asked for
ffv_lx:     dw 0
ffv_lline:    dw 0
ffv_lsp:    dw 0
ffv_ltb:    dw 0
ffv_lsl:    dw 0
ffv_lrec:   dw 0
ffv_lk:     dw 0
ffv_ln:     dw 0, 0, 0, 0       ; the thing's box now
ffv_lb:     dw 0, 0, 0, 0       ; the cell's
%ifdef FFLO_VGA
ffv_lin:    dw 0, 0, 0, 0       ; ffv_lcell: the thing's in it, from and past
ffv_lsr:    dw 0, 0, 0, 0       ; ffv_lstale: the cell, from and past, across and down
%endif
ffv_ls:     times FFLO_MAX * LS_SIZE db 0
ffv_lon:    db 0                ; slots with a thing on the table
ffv_lsh:    db 0
%ifndef FFLO_VGA
ffv_lsk:    dw 0
ffv_ll2:    dw 0FFFFh           ; ffv_llist's
            times 3 * FFLO_MAX dw 0
ffv_fx0:    dw 0                ; ffv_fresh: when [ffv_flo], only what is behind
ffv_fx1:    dw 0                ; between these bytes across
ffv_flo:    db 0, 0
%endif
%endmacro
