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

; a zone as the module keeps it (ffabi.inc FFCZ_*, and where its lines are)
%define Z_Y0 0
%define Z_Y1 2                  ; (the line past its last)
%define Z_STRIDE 4
%define Z_XL 6
%define Z_MID 8
%define Z_SPLIT 10
%define Z_XR 12
%define Z_BASE 14               ; its first line's first place, in [ffv_cov]
%define Z_SIZE 16
Z_NONE      equ 7FFFh           ; both lines of the record behind the last zone's

; the module's cover state, where it keeps its data
%macro FFCOV_VARS 0
ffv_cvmask: db 0                ; FFG_FLOOR when the table has a cover, else 0
ffv_gfl:    db 0                ; this image's FFG_*, masked by it
ffv_under:  db 0                ; this image's ball is on the floor AND its
                                ; box begins where the near map has a bit
ffv_ounder: db 0                ; ...and the ball on the glass was
ffv_cyn:    dw 0                ; the near map's first line, and the lines it
ffv_cyh:    dw 0                ; has rows for (FFCOV_NEAR)
ffv_near:   dw 0                ; the near map, in the block's segment
ffv_cvb:    dw 0                ; ...and the block there (ffhelp.inc makes the map again)
ffv_cze:    dw ffv_cz           ; the zones' end
ffv_cz:     times (FFCV_ZONES + 1) * Z_SIZE db 0 ; (and one below every line, that ends a
                                ; walk: Z_NONE)
ffv_cvl:    dw 0
ffv_cvn:    dw 0
ffv_czp:    dw 0
ffv_cskip:  dw 0
%endmacro

; ...and the map itself, the module's last bytes (they are all 0 on the disk)
%macro FFCOV_MAP 0
ffv_cov:    times FFCOV_ROOM db 0
%endmacro

; -----------------------------------------------------------------------------
; ffv_covinit - ES:BX = the cover block (BX = 0: the table has none). The fine
; map's zones unpacked into [ffv_cov]; [ffv_cvmask] says whether there is a
; cover. A block whose map does not fit our room is no cover (tools/
; fftable.py refuses to write one). Clobbers everything but DS. (FFCOV_CODE:
; where the module wants the routine - this file is included before its
; header.)
; -----------------------------------------------------------------------------
%macro FFCOV_CODE 0
ffv_covinit:
    cld
    mov byte [ffv_cvmask], 0
    mov byte [ffv_ounder], 0
    mov [ffv_cvb], bx
    or bx, bx
    jnz .some
.r0:
    ret
.some:
    mov cx, [es:bx + FFCV_NZONE]
    jcxz .r0
    cmp cx, FFCV_ZONES
    ja .r0
    mov al, cl                  ; (the near map is behind the zones' records, or the
    cmp al, FFCV_MAXZ           ; room for two)
    jae .nz
    mov al, FFCV_MAXZ
.nz:
    mov ah, FFCZ_SIZE
    mul ah
    add ax, FFCV_ZONE
    add ax, bx
    mov [ffv_near], ax
    mov ax, [es:bx + FFCV_NY0]
    mov [ffv_cyn], ax
    mov ax, [es:bx + FFCV_NYH]
    mov [ffv_cyh], ax
    mov si, [es:bx + FFCV_ROWS]
    add si, bx
    mov [ffv_czp], si           ; (the packed lines)
    lea si, [bx + FFCV_ZONE]    ; the zones' records, and where each one's
    mov di, ffv_cz              ; lines will be
    mov bp, ffv_cov + FFCV_PAD
.zr:
    mov ax, [es:si + FFCZ_Y0]
    mov [di + Z_Y0], ax
    add ax, [es:si + FFCZ_LINES]
    mov [di + Z_Y1], ax
    mov ax, [es:si + FFCZ_XL]
    mov [di + Z_XL], ax
    mov ax, [es:si + FFCZ_MID]
    mov [di + Z_MID], ax
    mov ax, [es:si + FFCZ_SPLIT]
    mov [di + Z_SPLIT], ax
    mov ax, [es:si + FFCZ_XR]
    mov [di + Z_XR], ax
    mov [di + Z_BASE], bp
    mov ax, [es:si + FFCZ_STRIDE]
    mov [di + Z_STRIDE], ax
    mul word [es:si + FFCZ_LINES]
    or dx, dx
    jnz .r0
    add bp, ax
    jc .r0
    cmp bp, ffv_cov + FFCOV_ROOM
    ja .r0
    add si, FFCZ_SIZE
    add di, Z_SIZE
    loop .zr
    mov [ffv_cze], di
    mov ax, Z_NONE
    mov [di + Z_Y0], ax
    mov [di + Z_Y1], ax
    push es                     ; (the map is emptied first: FFV_INIT may be
    push ds                     ; called again)
    pop es
    mov di, ffv_cov
    mov cx, FFCOV_ROOM / 2
    xor ax, ax
    rep stosw
    pop es                      ; ES = the block's again
    mov si, [ffv_czp]
    mov bp, ffv_cz
.zone:
    mov bx, [ds:bp + Z_BASE]    ; BX = the line's first place, in ours
    mov dx, [ds:bp + Z_Y1]
    sub dx, [ds:bp + Z_Y0]      ; DX = the zone's lines
.line:
    mov al, [es:si]             ; the line's runs
    inc si
    mov ah, al
    or ah, ah
    jz .next
    cmp al, FFCV_AGAIN          ; (or: the line above, again)
    je .again
.run:
    mov cx, [es:si]             ; CL = its place in the line, CH = its bytes
    add si, 2
    mov al, ch
    xor ch, ch
    mov di, bx
    add di, cx
    mov cl, al
    push es                     ; DS:SI = the block's, ES:DI = ours
    push ds
    pop es
    pop ds
    rep movsb
    push es                     ; ...and back
    push ds
    pop es
    pop ds
    dec ah
    jnz .run
    jmp short .next
.again:
    push es
    push si
    push ds
    pop es
    mov di, bx
    mov cx, [ds:bp + Z_STRIDE]
    mov si, bx
    sub si, cx
    rep movsb
    pop si
    pop es
.next:
    add bx, [ds:bp + Z_STRIDE]
    dec dx
    jnz .line
    add bp, Z_SIZE
    cmp bp, [ffv_cze]
    jb .zone
    mov byte [ffv_cvmask], FFG_FLOOR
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
