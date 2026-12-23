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
; segments and works inside them. It calls no kernel slot and writes nothing
; through CS.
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
%include "fftab.inc"

ffl_hdr:
    db 'FFM', 'L', FF_ABI, FFLD_NVERB
    dw ffl_end
    dw ffl_v_check, ffl_v_find, ffl_v_shift, ffl_v_upload, ffl_v_bsize
    dw ffl_v_head, ffl_v_link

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
    call ffl_sizes              ; AX = the roll segment's bytes: where blur
    pop dx                      ; starts if it shares
    pop cx
    push ax
    push cx
    mov es, dx
    xor di, di
    xor si, si                  ; the chunk's head first: the hot spots
    mov cx, FFB_HEAD / 2
    rep movsw
    mov al, FFB6_ROWB
    mul byte [FFB_RH]
    mov bp, ax                  ; BP = from a row's copy to its next, less a row
    sub bp, FFB6_ROWB
    mov ax, FFB_NROLL + 1       ; the roll mask, then every roll frame
    mov ch, 0FFh
.roll:
    push ax
    mov cl, [FFB_RH]
    call ffl_four
    pop ax
    xor ch, ch
    dec ax
    jnz .roll
    pop cx
    pop dx
    jcxz .same
    mov es, cx
    xor dx, dx
.same:
    mov di, dx
    mov al, FFB6_ROWB * 2       ; (a blur frame: for each shift its mask and
    mul byte [FFB_BH]           ; then its pixels)
    mov bp, ax
    sub bp, FFB6_ROWB
    mov ax, FFB_NBLUR
.blur:
    push ax
    push di
    mov cx, 0FF00h | FFL_FIVE   ; the four masks...
    or cl, [FFB_BH]
    call ffl_four
    pop di
    push di
    mov ax, bp                  ; ...and the four pictures, each behind its mask
    add ax, FFB6_ROWB
    shr ax, 1
    add di, ax
    mov cl, [FFB_BH]
    or cl, FFL_FIVE
    xor ch, ch
    call ffl_four
    pop di
    mov ax, bp
    add ax, FFB6_ROWB
    shl ax, 1
    shl ax, 1
    add di, ax
    pop ax
    dec ax
    jnz .blur
    FF_VERB_OUT

; ffl_four - CL rows (FFL_FIVE: of five bytes, else of four) from DS:SI, each
; written four times, shifted right 0, 2, 4 and 6 bits, as 6 bytes at ES:DI,
; + BP + 6, + 2 (BP + 6), + 3 (BP + 6); the next row 6 bytes on. CH = 0FFh a
; mask: ones come in from the left and stand behind it; 0 a frame: zeros. The
; row is held in AX BX DX, first byte highest, so a shift is six register
; rotates, where a shifted OR a byte into memory was 1,250 clocks a copy; about
; 200. -> SI past the rows, DI past the last copy of the last row. Clobbers AX
; BX CX DX
FFL_FIVE    equ 80h
%macro FFL_PUT 1                ; AX, BX, DX to ES:DI, bytes in the file's order
    xchg al, ah
    stosw
  %if %1                        ; (kept for the next shift)
    xchg al, ah
  %endif
    xchg ax, bx
    xchg al, ah
    stosw
  %if %1
    xchg al, ah
  %endif
    xchg ax, bx
    xchg ax, dx
    xchg al, ah
    stosw
  %if %1
    xchg al, ah
  %endif
    xchg ax, dx
%endmacro
ffl_four:
.row:
    lodsw
    xchg al, ah
    mov bx, ax
    lodsw
    xchg al, ah
    xchg ax, bx                 ; AX = bytes 0, 1; BX = 2, 3
    mov dl, ch
    mov dh, ch
    test cl, FFL_FIVE
    jz .four
    xchg ax, dx
    mov ah, [si]
    inc si
    xchg ax, dx
.four:
    push di
    FFL_PUT 1
%rep 3
  %rep 2
    rol ch, 1                   ; CF = a mask's one, a frame's zero
    rcr ax, 1
    rcr bx, 1
    rcr dx, 1
  %endrep
    add di, bp
    FFL_PUT 1
%endrep
    mov ax, di
    pop di
    add di, FFB6_ROWB
    dec cl
    test cl, 7Fh
    jz .r
    jmp .row
.r:
    mov di, ax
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

; -----------------------------------------------------------------------------
; FFLD_HEAD - what this card reads of a head to the far end of the table's room
; (FLIPPER-SPEC 85). A head holds the inline chunks of three cards: 20KB of
; which a card reads 13 to 15, and the table's code wants the room. The chunks go
; last one first and from their ends, as each goes up into what may still be
; the one's before it. The directory's own bytes are fenced here
; -----------------------------------------------------------------------------
ffl_v_head:
    FF_VERB_IN
    push bp
    push ds
    push es
    pop ds                      ; DS = ES = the engine's
    mov ah, al                  ; AH = the card
    mov bp, si                  ; BP = the head
    mov cx, [si + FFT_NCHUNK]
    mov dx, cx
%rep 4
    shl dx, 1
%endrep
    add dx, FFT_DIR             ; DX = the header and the directory...
    mov bx, dx                  ; BX = where the last chunk ended
    lea si, [bp + FFT_DIR]
    jcxz .sized
.size:
    test byte [si + FFD_FLAGS], FFDF_INLINE
    jz .sn
    cmp word [si + FFD_OFF + 2], 0
    jne .bad
    mov di, [si + FFD_OFF]
    cmp di, bx                  ; (in order, and inside the head)
    jb .bad
    mov bx, [si + FFD_ULEN]
    add bx, di
    jc .bad
    cmp bx, [ds:bp + FFT_HEADLEN]
    ja .bad
    call .ours
    jne .sn
    add dx, [si + FFD_ULEN]     ; ...and this card's chunks, whole words
    inc dx
    and dl, 0FEh
.sn:
    add si, FFD_SIZE
    loop .size
.sized:
    mov di, bp
    add di, FFE_TABSZ           ; DI = the end of the room
    mov bx, di
    sub bx, dx                  ; BX = the head's place now
    cmp bx, bp
    jb .bad
    push dx
    mov cx, [ds:bp + FFT_NCHUNK]
    std
    jcxz .dir
.mv:                            ; the last chunk first: SI = its entry's end
    sub si, FFD_SIZE
    test byte [si + FFD_FLAGS], FFDF_INLINE
    jz .mn
    call .ours
    jne .mn
    push cx
    push si
    mov cx, [si + FFD_ULEN]
    mov dx, cx
    inc dx
    and dl, 0FEh
    sub di, dx                  ; DI = its place
    mov dx, di
    sub dx, bx
    xchg dx, [si + FFD_OFF]     ; (from the head's start; DX = where it was)
    push di
    mov si, dx
    add si, bp
    add si, cx
    add di, cx
    dec si
    dec di
    rep movsb
    pop di
    pop si
    pop cx
.mn:
    loop .mv
.dir:                           ; SI = the directory: with the header, behind it
    mov cx, di
    sub cx, bx                  ; (their bytes: what is left)
    mov si, bp
    add si, cx
    dec si
    dec di
    rep movsb
    cld
    pop dx
    mov [bx + FFT_HEADLEN], dx
    mov si, bx
    clc
    jmp short .out
.bad:
    cld
    stc
.out:
    pop ds
    pop bp
    FF_VERB_OUT
.ours:                          ; ZF = 1: entry SI is card AH's, or every card's
    cmp [si + FFD_CARD], ah
    je .or
    cmp byte [si + FFD_CARD], FFK_ALL
.or:
    ret

; -----------------------------------------------------------------------------
; FFLD_LINK - a table's code into the engine's segment, behind the engine, and
; every engine's name in it given this engine's address (fftab.inc; the chunk's
; shape is tools/fftlink.py's). All of it is written through the engine's DATA
; selector: on kern_mega its code's cannot be
; -----------------------------------------------------------------------------
ffl_v_link:
    FF_VERB_IN
    push bp
    mov [ffl_hi], al
    cmp word [es:FFTH_IFACE], FF_IFACE
    jne .bad
    cmp word [es:FFTH_NEXP], FFX_COUNT
    ja .bad                     ; (built against a newer engine)
    mov ax, [es:FFTH_LEN]
    mov bx, ax
    add bx, 6
    jc .bad
    cmp bx, cx                  ; (the image, and three counts at least)
    ja .bad
    cmp ax, FFTH_SIZE
    jb .bad
    mov bx, ax
    add bx, [es:FFTH_BSS]
    jc .bad
    add bx, FFX_ffe_tab
    jc .bad
    cmp bx, si                  ; ...under the head
    ja .bad
    cmp word [es:FFTH_FFQ], FFQ_CAP
    ja .bad
    cmp word [es:FFTH_FFO], FFO_CAP
    ja .bad
    push ds
    push es
    pop ds
    mov es, dx
    xor si, si
    mov di, FFX_ffe_tab
    mov cx, ax
    rep movsb                   ; the image
    mov cx, [si]                ; the fixups: how many of each kind
    mov bx, [si + 2]
    mov bp, [si + 4]
    add si, 6
    mov di, FFX_ffe_tab         ; ITS OWN ADDRESSES
    jcxz .own9
.own:
    call .place
    add word [es:di], FFX_ffe_tab
    inc di
    inc di
    loop .own
.own9:
    pop dx                      ; DX = this module's data
    mov cx, bx
    xor bx, bx                  ; AN ENGINE'S
    call .names
    mov cx, bp
    mov bx, FFX_ffe_tab         ; A CALL TO ONE: from there
    call .names
    mov ds, dx
    push es                     ; its head, where the engine reads it
    pop ds
    mov si, FFX_ffe_tab
    mov di, FFX_ffth
    mov cx, FFTH_SIZE / 2
    rep movsw
    mov ax, [FFX_ffe_tab + FFTH_NFL]
    shl ax, 1
    mov [FFX_ffe_nfl2], ax
    mov ds, dx
    cmp byte [ffl_hi], 0
    je .ok
    xor ax, ax                  ; (another table: no best score yet)
    mov [es:FFX_ffe_hi], ax
    mov [es:FFX_ffe_hi + 2], ax
.ok:
    clc
    jmp short .out
.bad:
    stc
.out:
    pop bp
    FF_VERB_OUT
.names:                         ; CX places from the image's start, less BX
    mov di, FFX_ffe_tab
    jcxz .n9
.n:
    call .place
    push bx
    lodsb
    xor bh, bh
    mov bl, al
    test al, 80h
    jz .n1
    and al, 7Fh
    mov bh, al
    lodsb
    mov bl, al
.n1:
    shl bx, 1
    push ds
    mov ds, dx
    mov ax, [ffl_exp + bx]
    pop ds
    pop bx
    sub ax, bx
    add [es:di], ax
    inc di
    inc di
    loop .n
.n9:
    ret
.place:                         ; DI on to the next place
    xor ah, ah
.p:
    lodsb
    add di, ax
    cmp al, 0FFh
    je .p
    ret
ffl_hi:     db 0, 0
%include "ffexpt.inc"           ; ffl_exp: this engine's addresses, by number

ffl_end:
