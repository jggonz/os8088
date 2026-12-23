; =============================================================================
; os8088 - apps/flipper/ffband.inc - A FLIPPER KEPT IN BANDS (FLIPPER-SPEC 80)
;
; One clean copy of the flipper's box - the plate with no flipper - and, for a
; pose, only its own bytes, in at most FFBD_MAX bands of rows, each as narrow as
; its rows' own columns (docs/plans/floppy-flipper/k640/KPROPS.md). Included by
; ffvga.asm; a table that has none says so (FFJ_FLS) and costs a compare.
;
; A CHANGE OF POSE WRITES NO BYTE TWICE: where the old pose was and the new one
; is not, the clean copy; elsewhere the new pose's bands. From one pose to
; another tools/ffk640.py has LISTED the rectangles that differ, each from one
; of the two (ffv_bpair); when the glass holds no one pose, ffv_bands works them
; out from the whole box. (Worked out every time, a change was 14k clocks more:
; 10 late frames of 768 for 3.)
; THE CGA AND THE HERCULES KEEP WHOLE BOXES: they are in RAM there, which has the
; room, and a rectangle into their ring costs more than the bytes it saves.
; Uses the includer's ffv_fj (the card's FFC_FLIP). Clobbers everything but DS
; =============================================================================
; ffv_binit - the sprites the plate has not got [ffv_nfl], those of them kept in
; bands [ffv_nbd]. CF = 1: more than this module can. Clobbers AX, BX
ffv_binit:
    mov word [ffv_nfl], FFJ_NFLIP
    mov word [ffv_nbd], 0
    mov bx, [ffv_fj + FFJ_FLS]
    or bx, bx
    jz .r
    mov ax, [ffv_fj + bx + FFBK_N]
    mov [ffv_nfl], ax
    mov bx, [ffv_fj + bx + FFBK_PAIR]
    or bx, bx
    jz .m
    mov [ffv_bcp], bx
    mov [ffv_nbd], ax
.m:
    cmp ax, FFJ_MAXFL + 1
    cmc
.r:
    ret

; -----------------------------------------------------------------------------
; ffv_bchg - sprite BX, record SI, from pose CL to CH (not the same), store to
; glass: by the list when CL is a pose. Write mode 1
; -----------------------------------------------------------------------------
ffv_bchg:
    cmp cl, 0FFh
    jne .pair
    jmp ffv_bands
.pair:
    mov ax, bx                  ; ((the sprite x poses) + from) x poses + to
    mov bl, [ffv_fj + FFJ_NPOSE]
    mul bl
    add al, cl
    mul bl
    add al, ch
    adc ah, 0
    shl ax, 1
    mov si, [ffv_bcp]
    mov bx, si
    add bx, ax
    mov es, [ffv_dseg]
    add si, [es:bx]
    mov cl, [es:si]
    inc si
    xor ch, ch
.c:
    push cx
    push si
    mov es, [ffv_dseg]
    mov di, [es:si + FFBC_DST]
    mov ax, [es:si + FFBC_W]
    mov bl, al
    xor bh, bh
    mov al, ah
    xor ah, ah
    mov bp, ax
    mov al, [es:si + FFBC_ST]
    mov si, [es:si + FFBC_SRC]
    add si, [ffv_fj + FFJ_STORE]
    call ffv_pcopy
    pop si
    pop cx
    add si, FFBC_SIZE
    loop .c
    ret

; ffv_bent - pose AL of the flipper at SI -> BX = its bands (FFBD_*).
; Clobbers AX
ffv_bent:
    mov ah, FFBD_SIZE
    mul ah
    add ax, [si + FFJF_ROWS]
    add ax, [ffv_fj + FFJ_NPOSE] ; (after the poses' own lines, a pair each)
    add ax, [ffv_fj + FFJ_NPOSE]
    add ax, ffv_fj
    mov bx, ax
    ret

; ffv_bat - what of box line AL is the flipper's in bands BX (0: every byte of
; the box): CL, CH = its first byte and the one past the last (CL = CH: none),
; AH = the line this stops being so at. SI = the record. Clobbers DX, DI
ffv_bat:
    or bx, bx
    jnz .b
    xor cl, cl
    mov ch, [si + FFJF_W]
    mov ah, [si + FFJF_H]
    ret
.b:
    mov dl, [bx + FFBD_N]
    lea di, [bx + FFBD_B]
.n:
    mov ah, [di + FFBB_Y]
    cmp al, ah
    jb .none                    ; (above this one, and past the one before)
    add ah, [di + FFBB_H]
    cmp al, ah
    jb .in
    add di, FFBB_SIZE
    dec dl
    jnz .n
    mov ah, [si + FFJF_H]
.none:
    xor cx, cx
    ret
.in:
    mov cl, [di + FFBB_X]
    mov ch, cl
    add ch, [di + FFBB_W]
    ret

; -----------------------------------------------------------------------------
; ffv_bands - the flipper at SI, from pose CL (0FFh: the glass or the picture
; holds no one pose of it) to pose CH: the rectangles, lines [ffv_blo] to under
; [ffv_bhi] of its box, each by [ffv_bput]:
;   [ffv_bx], [ffv_by]   its first byte and line IN THE BOX
;   [ffv_bw], [ffv_bh]   its bytes and lines
;   [ffv_bs], [ffv_bst]  where it is in the store, and the store's bytes a line
; -----------------------------------------------------------------------------
ffv_bands:
    mov [ffv_bsi], si
    push cx
    mov al, ch
    call ffv_bent
    mov [ffv_bnew], bx
    pop cx
    xor bx, bx
    cmp cl, 0FFh
    je .old
    mov al, cl
    call ffv_bent
.old:
    mov [ffv_bold], bx
    mov al, [ffv_blo]
.r:                             ; AL = the line
    cmp al, [ffv_bhi]
    jae .new
    mov si, [ffv_bsi]
    mov bx, [ffv_bold]
    call ffv_bat
    cmp cl, ch
    jne .was
    mov al, ah
    jmp short .r
.was:
    push cx                     ; the old pose's bytes there...
    push ax
    mov bx, [ffv_bnew]
    call ffv_bat
    mov dl, ah
    pop ax
    cmp dl, ah
    jbe .e1
    mov dl, ah
.e1:
    cmp dl, [ffv_bhi]
    jbe .e2
    mov dl, [ffv_bhi]
.e2:                            ; DL = the line both stop being so at
    mov [ffv_by], al
    mov ah, dl
    sub ah, al
    mov [ffv_bh], ah
    mov [ffv_bnx], dl
    mov ax, cx                  ; AL, AH = the new pose's
    pop cx                      ; CL, CH = the old one's
    cmp al, ah
    je .all
    cmp cl, al                  ; left of the new pose
    jae .right
    push ax
    push cx
    cmp ch, al
    jbe .l1
    mov ch, al
.l1:
    call .clean
    pop cx
    pop ax
.right:
    cmp ch, ah                  ; right of it
    jbe .nx
    cmp cl, ah
    jae .all
    mov cl, ah
.all:
    call .clean
.nx:
    mov al, [ffv_bnx]
    jmp short .r
.new:                           ; THE NEW POSE'S OWN BYTES
    mov bx, [ffv_bnew]
    mov cl, [bx + FFBD_N]
    lea di, [bx + FFBD_B]
.b:
    push cx
    push di
    mov al, [di + FFBB_Y]
    mov ah, al
    add ah, [di + FFBB_H]
    xor dl, dl                  ; DL = lines of the band above the first asked
    cmp al, [ffv_blo]
    jae .b1
    mov dl, [ffv_blo]
    sub dl, al
    add al, dl
.b1:
    cmp ah, [ffv_bhi]
    jbe .b2
    mov ah, [ffv_bhi]
.b2:
    sub ah, al
    jbe .bn                     ; (jbe: none of it, or it is wholly outside)
    cmp al, [ffv_bhi]
    jae .bn
    mov [ffv_by], al
    mov [ffv_bh], ah
    mov al, [di + FFBB_X]
    mov [ffv_bx], al
    mov al, [di + FFBB_W]
    mov [ffv_bw], al
    mov [ffv_bst], al
    mul dl
    add ax, [di + FFBB_AT]
    add ax, [ffv_fj + FFJ_STORE]
    mov [ffv_bs], ax
    call [ffv_bput]
.bn:
    pop di
    pop cx
    add di, FFBB_SIZE
    dec cl
    jnz .b
    ret
.clean:                         ; bytes CL to under CH of the clean copy
    mov si, [ffv_bsi]
    mov [ffv_bx], cl
    sub ch, cl
    mov [ffv_bw], ch
    mov al, [si + FFJF_W]
    mov [ffv_bst], al
    mul byte [ffv_by]
    xor ch, ch
    add ax, cx
    add ax, [si + FFJF_AT]
    add ax, [ffv_fj + FFJ_STORE]
    mov [ffv_bs], ax
    jmp [ffv_bput]

%macro FFBAND_VARS 0
    align 2, db 0
ffv_bput:   dw 0                ; the card's: a rectangle, store to where it goes
ffv_bsi:    dw 0
ffv_bold:   dw 0
ffv_bnew:   dw 0
ffv_bs:     dw 0
ffv_bst:    dw 0                ; (bytes, but kept as words: the high one is 0)
ffv_bx:     dw 0
ffv_by:     dw 0
ffv_bw:     dw 0
ffv_bh:     dw 0
ffv_blo:    db 0
ffv_bhi:    db 0
ffv_bnx:    db 0, 0
ffv_nfl:    dw FFJ_NFLIP        ; the sprites the plate does not have...
ffv_nbd:    dw 0                ; ...and those of them kept in bands
ffv_bcp:    dw 0                ; the changes, in the ball's chunk
%endmacro
