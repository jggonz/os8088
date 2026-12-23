; =============================================================================
; os8088 - apps/flipper/ffcov.inc - THE COVER (FLIPPER-SPEC 60), the part every
; video module has: the table's cover block unpacked once, and the look that
; answers the usual image. Source shared by %include: ffvga.asm and
; ff6845.inc each carry it (they share no assembled byte, FLIPPER-SPEC 5.9).
;
; A ball ON THE FLOOR (the engine's FFG_FLOOR: the model's level 0, and not
; a long image) is not drawn where the table's cover layer has a bit - the
; ramp's rails, hoops and wires stand above the floor there. The layer is
; art, a bit a pixel of the card's plate (docs/plans/floppy-flipper/sim/
; ffcover.py makes it; tools/fftable.py cover_block packs it), and reaches a
; launch as the tail of a chunk the card reads anyway (ffabi.inc FFCV_*):
;   the NEAR map   a bit an address and 4 lines of the whole table: can a
;                  box that begins here lie on cover? READ WHERE IT IS, in
;                  the chunk's segment: one look an image (FFCOV_NEAR)
;   the FINE map   the cover in the card's own bytes, UNPACKED HERE into the
;                  module's own segment ([ffv_cov]), FFCV_PAD empty bytes
;                  after every line and before the first - a box is
;                  FFCV_BOXW addresses at most, so one that hangs off a side
;                  reads nothing there. In our segment because the ring
;                  cards' blit has no segment register to spare (DS its
;                  frames, ES the box) and a Hercules launch no ninth claim.
; NEW: nothing here has an ancestor (the study, docs/reports/
; FLIPPER-OCCLUSION-2026-12-22.md, has the candidates and why these).
;
; The including file defines FFCOV_ROOM (the fine map's bytes: FFCV_FINE*).
; =============================================================================

; the module's cover state, where it keeps its data
%macro FFCOV_VARS 0
ffv_cvmask: db 0                ; FFG_FLOOR when the table has a cover, else 0
ffv_gfl:    db 0                ; this image's FFG_*, masked by it
ffv_under:  db 0                ; this image's ball is on the floor AND its
                                ; box begins where the near map has a bit
ffv_ounder: db 0                ; ...and the ball on the glass was
ffv_cy0:    dw 0                ; the fine map's first line, and the one past
ffv_cy1:    dw 0                ; its last
ffv_cyn:    dw 0                ; the near map's first line, and the lines it
ffv_cyh:    dw 0                ; has rows for (FFCOV_NEAR)
ffv_cx0:    dw 0                ; its first address, less FFCV_PAD's place:
                                ; [ffv_cov + (line - cy0) x stride + address
                                ; - ffv_cx0] is the map's byte
ffv_cstr:   dw 0                ; its bytes a line
ffv_near:   dw 0                ; the near map, in the block's segment
ffv_cvl:    dw 0
ffv_cskip:  dw 0
%endmacro

; ...and the map itself, the module's last bytes (they are all 0 on the disk)
%macro FFCOV_MAP 0
ffv_cov:    times FFCOV_ROOM db 0
%endmacro

; -----------------------------------------------------------------------------
; ffv_covinit - ES:BX = the cover block (BX = 0: the table has none). The fine
; map unpacked into [ffv_cov]; [ffv_cvmask] says whether there is a cover. A
; block whose map does not fit our room is no cover (tools/fftable.py refuses
; to write one). Clobbers everything but DS. (FFCOV_CODE: where the module
; wants the routine - this file is included before its header.)
; -----------------------------------------------------------------------------
%macro FFCOV_CODE 0
ffv_covinit:
    cld
    mov byte [ffv_cvmask], 0
    mov byte [ffv_ounder], 0
    or bx, bx
    jz .r
    mov ax, [es:bx + FFCV_STRIDE]
    mov [ffv_cstr], ax
    mul word [es:bx + FFCV_LINES]
    or dx, dx
    jnz .r
    cmp ax, FFCOV_ROOM - FFCV_PAD
    ja .r
    mov ax, [es:bx + FFCV_Y0]
    mov [ffv_cy0], ax
    add ax, [es:bx + FFCV_LINES]
    mov [ffv_cy1], ax
    mov ax, [es:bx + FFCV_X0]
    sub ax, FFCV_PAD
    mov [ffv_cx0], ax
    lea ax, [bx + FFCV_NEAR]
    mov [ffv_near], ax
    mov ax, [es:bx + FFCV_NY0]
    mov [ffv_cyn], ax
    mov ax, [es:bx + FFCV_NYH]
    mov [ffv_cyh], ax
    mov dx, [es:bx + FFCV_LINES]
    mov si, [es:bx + FFCV_ROWS]
    add si, bx
    push es                     ; (the map is emptied first: FFV_INIT may be
    push ds                     ; called again)
    pop es
    mov di, ffv_cov
    mov cx, FFCOV_ROOM / 2
    xor ax, ax
    rep stosw
    mov bp, [ffv_cstr]
    mov bx, ffv_cov + FFCV_PAD  ; BX = the line's first address, in ours
    pop ds                      ; DS:SI = the packed lines, ES = ours
.line:
    lodsb                       ; the line's runs
    mov ah, al
    or ah, ah
    jz .next
.run:
    lodsb                       ; its address in the line...
    xor ch, ch
    mov cl, al
    mov di, bx
    add di, cx
    lodsb                       ; ...and its bytes
    mov cl, al
    rep movsb
    dec ah
    jnz .run
.next:
    add bx, bp
    dec dx
    jnz .line
    push es
    pop ds
    mov byte [ffv_cvmask], FFG_FLOOR
.r:
    ret
%endmacro

; -----------------------------------------------------------------------------
; FFCOV_NEAR - THE LOOK: %1 = the box's first address, %2 = its first line
; (words in memory), %3 = where to go when a box that begins there cannot
; lie on cover; falls through when it can. %4 (optional) = an instruction
; that makes ES the block's segment, done only once the line is in the
; map's. Clobbers AX, BX, CX, DI.
; THE LINES FIRST (the optimisation pass, FLIPPER-SPEC 60.6): the near map
; has rows only for the lines a box can reach cover from, and a box that
; begins outside them is out in one compare - the flippers' end of the
; table is below every rail, and it is where the ball spends its time and
; the frames are dearest
; -----------------------------------------------------------------------------
%macro FFCOV_NEAR 3-4
    mov bx, %2
    sub bx, [ffv_cyn]           ; (a line above the map's wraps: one compare)
    cmp bx, [ffv_cyh]
    jae %3
%if %0 = 4
    %4
%endif
    and bl, 0FCh                ; FFCV_NEARB (16) bytes for every 4 lines
    shl bx, 1
    shl bx, 1
    mov cx, %1
    mov di, cx
    shr di, 1
    shr di, 1
    shr di, 1
    add bx, [ffv_near]
    mov al, [es:bx + di]        ; (eight addresses with nothing near: out
    or al, al                   ; before the bit is found)
    jz %3
    and cl, 7
    inc cx
    shr al, cl                  ; CF = the address's bit
    jnc %3
%endmacro
