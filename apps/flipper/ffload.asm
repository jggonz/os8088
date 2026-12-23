; =============================================================================
; os8088 - apps/flipper/ffload.asm - Floppy Flipper's LOAD module (part 4)
;
; Code a launch needs once and play never does: the table file's directory
; walk, the 6845 cards' pre-shifted ball copies and the VGA's upload. Fetched
; at a launch and DROPPED when loading ends (FLIPPER-SPEC 5.1) -
; Bonanza's BZLOAD shape (bzload.asm on the bounce-bonanza branch: 2,605
; segment bytes bought there).
;
; The spine does every read, claim and OSAPI_DECOMP; this module is handed
; segments and works inside them. It calls no kernel slot, keeps no data of
; its own and writes nothing through CS.
;
; PORTED: the upload is apps/1942/video.inc n_loadgfx's way - one sequencer
; write a plane and a stride-4 loop: the file holds each band in PIXEL
; order, which packs a third smaller than four planes (FLIPPER-SPEC 56).
; NEW: the shifted copies (FFLD_SHIFT). Bonanza's frames were locked to the
; ball's x, so it never shifted one.
; =============================================================================

    cpu 8086
    bits 16
    org 0

%include "ffabi.inc"

ffl_hdr:
    db 'FFM', 'L', FF_ABI, FFLD_NVERB
    dw ffl_end
    dw ffl_v_check, ffl_v_find, ffl_v_shift, ffl_v_upload, ffl_v_bsize

; -----------------------------------------------------------------------------
; FFLD_CHECK - ES:SI = the head, CX = the bytes read. CF = 1: not a table
; this build reads (magic, ABI, a directory that runs past the read)
; -----------------------------------------------------------------------------
ffl_v_check:
    FF_VERB_IN
    cmp word [es:si], 'FF'
    jne .bad
    cmp word [es:si + 2], 'T1'
    jne .bad
    cmp byte [es:si + FFT_ABI], FF_ABI
    jne .bad
    mov ax, [es:si + FFT_HEADLEN]
    cmp ax, cx
    ja .bad
    mov dx, [es:si + FFT_NCHUNK]
    cmp dx, 255
    ja .bad
    mov cl, 4
    shl dx, cl
    add dx, FFT_DIR
    cmp dx, ax
    ja .bad
    clc
    jmp short .out
.bad:
    stc
.out:
    FF_VERB_OUT

; -----------------------------------------------------------------------------
; FFLD_FIND - ES:SI = the head (checked), AL = FFC_*, AH = the card, DL =
; which of several. CF = 0: ES:DI = the directory entry. A chunk for every
; card (FFK_ALL) answers any card
; -----------------------------------------------------------------------------
ffl_v_find:
    FF_VERB_IN
    mov cx, [es:si + FFT_NCHUNK]
    lea di, [si + FFT_DIR]
    jcxz .none
.l:
    cmp [es:di + FFD_ID], al
    jne .next
    cmp [es:di + FFD_SEQ], dl
    jne .next
    cmp [es:di + FFD_CARD], ah
    je .got
    cmp byte [es:di + FFD_CARD], FFK_ALL
    je .got
.next:
    add di, FFD_SIZE
    loop .l
.none:
    stc
    jmp short .out
.got:
    clc
.out:
    FF_VERB_OUT

; -----------------------------------------------------------------------------
; FFLD_BSIZE - ES = a raw 6845 ball chunk. -> AX = the roll segment's
; paragraphs, DX = the blur segment's, or 0 when the roll segment holds both
; (FLIPPER-SPEC 6.7): the chunk's head, then 6 bytes a row and 4 shifts: the
; roll masks, the roll frames; a blur frame its mask and then its pixels
; -----------------------------------------------------------------------------
ffl_v_bsize:
    FF_VERB_IN
    call ffl_sizes              ; AX = roll bytes, DX = blur bytes
    mov bx, ax
    add bx, dx
    jc .two
    cmp bx, 0FFE0h
    ja .two
    mov ax, bx
    xor dx, dx
    jmp short .p
.two:
    add dx, 15
    mov cl, 4
    shr dx, cl
.p:
    add ax, 15
    mov cl, 4
    shr ax, cl
    FF_VERB_OUT

; ffl_sizes - ES = the raw chunk. -> AX = FFB_HEAD + (FFB_NROLL + 1) x 24 x
; roll lines, DX = FFB_NBLUR x 48 x blur lines. Clobbers BX, CX
ffl_sizes:
    mov al, [es:FFB_BH]
    xor ah, ah
    mov bx, FFB_NBLUR * 4 * 2 * FFB6_ROWB
    mul bx
    mov cx, ax
    mov al, [es:FFB_RH]
    xor ah, ah
    mov bx, (FFB_NROLL + 1) * 4 * FFB6_ROWB
    mul bx
    add ax, FFB_HEAD            ; (the chunk's head rides in the roll segment)
    mov dx, cx
    ret

; -----------------------------------------------------------------------------
; FFLD_SHIFT - ES = the raw ball chunk, DX = the roll segment, CX = the blur
; segment (0: the blur frames follow the roll frames in DX). Writes every
; frame and mask four times, shifted right 0, 1, 2 and 3 WORLD pixels - two
; bits each on both cards - into rows of 6 bytes. A mask's shifted-in bits
; are SET (keep the table); a frame's are clear.
; -----------------------------------------------------------------------------
ffl_v_shift:
    FF_VERB_IN
    cld
    push es
    pop ds                      ; DS = the raw chunk from here
    push cx                     ; (the blur segment, until the roll is done)
    push dx
    call ffl_sizes              ; AX = the roll segment's bytes
    pop dx
    mov bp, ax                  ; BP = where blur starts if it shares
    mov es, dx
    xor di, di
    xor si, si                  ; the chunk's head first: the hot spots
    mov cx, FFB_HEAD / 2
    rep movsw
    mov bl, [FFB_RW]
    mov dl, 0FFh                ; the roll mask, four ways
    call ffl_four_r
    mov ax, FFB_NROLL
.roll:
    push ax
    xor dl, dl
    call ffl_four_r
    pop ax
    dec ax
    jnz .roll
    pop cx
    jcxz .same
    mov es, cx
    xor bp, bp
.same:
    mov di, bp
    mov bl, [FFB_BW]
    mov ax, FFB_NBLUR
.blur:
    push ax
    xor bh, bh                  ; a blur frame: for each shift, its mask and
.bs:                            ; then its pixels
    push si
    mov dl, 0FFh
    mov cl, [FFB_BH]
    call ffl_rows
    xor dl, dl
    mov cl, [FFB_BH]
    call ffl_rows
    pop ax                      ; (the frame's start, for the next shift)
    inc bh
    cmp bh, 4
    jae .bn
    mov si, ax
    jmp short .bs
.bn:
    pop ax
    dec ax
    jnz .blur
    FF_VERB_OUT

; ffl_four_r - the FFB_RH rows of BL bytes at DS:SI, four times over at the
; four shifts, to ES:DI. DL = 0FFh a mask, 0 a frame. Advances SI past the
; rows and DI past the four copies. Clobbers AX, BH, CL
ffl_four_r:
    xor bh, bh
.s:
    push si
    mov cl, [FFB_RH]
    call ffl_rows
    pop ax
    inc bh
    cmp bh, 4
    jae .r
    mov si, ax
    jmp short .s
.r:
    ret

; ffl_rows - CL rows of BL bytes from DS:SI, each shifted right 2 x BH bits
; into 6 bytes at ES:DI. DL = 0FFh: a mask (its vacated bits set). Advances
; SI and DI. Clobbers AX, CX
ffl_rows:
    push dx
    push bp
    mov ch, cl                  ; CH = the rows
    mov cl, bh
    shl cl, 1                   ; CL = the shift
.row:
    xor ax, ax
    mov [es:di], ax
    mov [es:di + 2], ax
    mov [es:di + 4], ax
    push bx
    xor bh, bh
    mov bp, bx                  ; BP = the bytes
    xor bx, bx
.b:
    mov ah, [si]
    inc si
    xor ah, dl                  ; (a mask goes through inverted, so the bits
    xor al, al                  ; shifted in come out set)
    shr ax, cl
    or [es:di + bx], ah
    or [es:di + bx + 1], al
    inc bx
    cmp bx, bp
    jb .b
    pop bx
    or dl, dl
    jz .next
    not word [es:di]
    not word [es:di + 2]
    not word [es:di + 4]
.next:
    add di, FFB6_ROWB
    dec ch
    jnz .row
    pop bp
    pop dx
    ret

; -----------------------------------------------------------------------------
; FFLD_UPLOAD - ES = a band of VGA art IN PIXEL ORDER from offset 0 (a byte a
; pixel, as the picture has them: FLIPPER-SPEC 6.5), CX = its bytes a plane
; (a quarter of it); AX = the video segment, DI = the band's first address.
; THE PIXELS ARE DEALT TO THE PLANES: one sequencer write a plane, then every
; fourth byte from that plane's first - MOVSB and ADD SI, DX (3), eight to a
; LOOP: 21 clocks a byte and the loop's 17 over eight, where a plane stored
; whole went as REP MOVSW at 8.5. The band packs a third smaller for it
; (FLIPPER-SPEC 56 has both sides measured).
; -----------------------------------------------------------------------------
ffl_v_upload:
    FF_VERB_IN
    cld
    push es
    pop ds                      ; DS = the band
    mov es, ax
    mov bx, cx                  ; BX = bytes a plane
    mov bp, di
    mov ah, 1                   ; AH = the plane's map mask
    xor si, si                  ; SI = the plane's first pixel
.plane:
    push si
    mov dx, 3C4h
    mov al, 2
    out dx, ax
    mov di, bp
    mov dx, 3                   ; (the three pixels that are other planes')
    mov cx, bx
    and cx, 7
    jz .eights
.one:
    movsb
    add si, dx
    loop .one
.eights:
    mov cx, bx
    shr cx, 1
    shr cx, 1
    shr cx, 1
    jz .next
.eight:
%rep 8
    movsb
    add si, dx
%endrep
    loop .eight
.next:
    pop si
    inc si
    shl ah, 1
    cmp ah, 10h
    jb .plane
    mov dx, 3C4h
    mov ax, 0F02h               ; all four planes again
    out dx, ax
    FF_VERB_OUT

ffl_end:
