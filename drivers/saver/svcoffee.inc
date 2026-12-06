; =============================================================================
; svcoffee.inc - MODE 5: flying coffee machines (SPEC.md 79.5.12)
;
; After Dark's Flying Toasters, brewed for os8088: four winged drip coffee
; machines (32x20, three sculpted feathered wing-flap frames) flapping
; diagonally from top-right to bottom-left alongside two gliding steaming
; coffee mugs (16x16, animated rising steam).
;
; Same flicker-free 1bpp union-band architecture as svfish.inc (SPEC.md 79.5.8):
; each flyer composes the union of its old box and its new box into a
; byte-aligned 1bpp band in RAM and puts it down in ONE `OSAPI_GFX_BLIT1` call
; via shared `sv_bnd_put` (which also honours Hercules' right strip, §79.5.10).
; Because every flyer always moves down-left (dx = -2, dy in 0..3), the union
; block's x origin is always the new x (sprite offset 0, +2 px trail on the
; right) and its y origin is always the old y (sprite offset dy = new_y-old_y).
;
; Bitmaps are stored COLUMN-MAJOR (col 0..n-1, sh bytes each): the common body
; columns repeat verbatim across all frames for LZ4, and the left-to-right
; column walk writes `(or [di], ah / mov [di+1], al)` with no carry register.
; =============================================================================

SV_NCOF     equ 6               ; 4 winged coffee machines + 2 steaming mugs
SV_NMACH    equ 4               ; slots 0..3 machines, 4..5 mugs
SV_CVX      equ 2               ; pixels left per frame
SV_CBOB     equ 2               ; wing-beat bob amplitude on machines

SV_CMW      equ 32              ; winged coffee machine: 32 x 20 (4 cols)
SV_CMH      equ 20
SV_CMFR     equ 80              ; 4 * 20 bytes per machine frame
SV_CGW      equ 16              ; steaming coffee mug: 16 x 16 (2 cols)
SV_CGH      equ 16
SV_CGFR     equ 32              ; 2 * 16 bytes per mug frame

SV_CBNDH    equ SV_CMH + 4      ; 24 rows max union height (20 + max dy 3)
SV_CBNST    equ 8               ; bytes per band row (64 px; 7+34+7 = 48 <= 64)
SV_CBNSZ    equ SV_CBNST * SV_CBNDH         ; 192 bytes

; Per-flyer 8-byte record in sv_cf_tab (indexed directly through SI)
CF_X        equ 0               ; dw: current x
CF_Y        equ 2               ; dw: current y
CF_OY       equ 4               ; dw: last drawn y
CF_PH       equ 6               ; db: animation / bob phase
CF_FL       equ 7               ; db: bit 7 = on glass, bits 3..0 = colour ink
CF_SZ       equ 8

%if (7 + SV_CMW + SV_CVX + 7) / 8 > SV_CBNST
 %error "svcoffee.inc: SV_CBNST too narrow for union band"
%endif

; -----------------------------------------------------------------------------
; sv_coffee_init - populate the sky (gfx lock HELD, ES = KERNEL_SEG)
; -----------------------------------------------------------------------------
sv_coffee_init:
    mov si, sv_cf_tab
    xor bx, bx                  ; BX = staggered x (0, 96, 192, 288, 384, 480)
    xor di, di                  ; DI = slot index 0..5
.slot:
    mov [si + CF_X], bx
    mov cx, [sv_h]
    sub cx, SV_CMH
    call sv_rndn
    mov [si + CF_Y], ax
    call OSAPI_RAND
    mov [si + CF_PH], ah
    mov al, [di + sv_cf_inkt]
    call sv_ink                 ; resolved colour (0..15), bit 7 = 0 (not on)
    mov [si + CF_FL], al
    add bx, 96
    add si, CF_SZ
    inc di
    cmp di, SV_NCOF
    jb .slot
    ret

; -----------------------------------------------------------------------------
; sv_coffee_step - advance and draw one frame (gfx lock HELD, ES = KERNEL_SEG)
; -----------------------------------------------------------------------------
sv_coffee_step:
    mov si, sv_cf_tab
.fl:
    sub word [si + CF_X], SV_CVX
    inc word [si + CF_Y]        ; vy: 1 on CGA (200 rows), 2 on Herc/VGA/VESA
    cmp word [sv_h], 300
    jb .y1
    inc word [si + CF_Y]
.y1:
    mov ax, si                  ; distinct odd phase steps (all coprime with 256)
    mov cl, 2
    shr ax, cl
    and al, 6
    add al, 9
    add [si + CF_PH], al

.where:
    xor ax, ax                  ; bob = 0 for mugs
    mov cx, SV_CGW
    mov dx, SV_CGH
    cmp si, sv_cf_tab + SV_NMACH * CF_SZ
    jae .chk
    mov al, [si + CF_PH]
    mov ah, SV_CBOB
    call sv_rsin                ; clobbers AX, BL
    cbw
    mov cx, SV_CMW
    mov dx, SV_CMH
.chk:
    add ax, [si + CF_Y]
    xchg ax, bx                 ; BX = drawn y
    mov ax, [si + CF_X]         ; AX = drawn x
    mov bp, ax
    add bp, cx
    jle .respawn                ; right edge <= 0
    cmp bx, [sv_h]
    jl .draw                    ; top edge < sv_h
.respawn:
    test byte [si + CF_FL], 80h ; erase old box before respawning
    jz .nb
    xor ax, ax                  ; SV_GROUND = 0
    call sv_pen
    mov ax, [si + CF_X]
    inc ax
    inc ax
    mov bx, [si + CF_OY]
    add cx, ax
    dec cx
    add dx, bx
    dec dx
    call OSAPI_GFX_FILL
    and byte [si + CF_FL], 7Fh
.nb:
    mov ax, [sv_hlim]           ; respawn proportionally along top or right edge
    or ax, ax
    jnz .hw
    mov ax, [sv_w]
.hw:
    mov bx, ax                  ; BX = effective right edge (rw)
    mov cx, ax
    add cx, [sv_h]
    sub cx, SV_CMH
    call sv_rndn
    cmp ax, bx
    jae .right
    add ax, SV_CMW              ; top edge: x in [32 .. rw + 31], y = -18
    mov bx, -(SV_CMH - 2)
    jmp short .set
.right:
    sub ax, bx                  ; right edge: x = rw, y in [0 .. sv_h - 21]
    xchg ax, bx
.set:
    mov [si + CF_X], ax
    mov [si + CF_Y], bx
    call OSAPI_RAND
    mov [si + CF_PH], ah
    jmp .where

.draw:
    ; --- Compose 1bpp union band and emit ONE OSAPI_GFX_BLIT1 ---------------
    push bx                     ; saved dy for CF_OY update
    mov bp, cx                  ; BP = union bw
    xor di, di                  ; DI = boy (0 on fresh draw)
    test byte [si + CF_FL], 80h
    jz .alone
    add bp, SV_CVX
    mov di, [si + CF_OY]
    xchg bx, di                 ; BX = by0 = old_y, DI = new_y
    sub di, bx                  ; DI = boy = new_y - old_y (0..3)
.alone:
    add dx, di                  ; DX = bh = sh + boy
    mov cx, ax
    and cx, 7                   ; CX = bit shift (0..7)
    and ax, 0FFF8h              ; AX = bnx0
    add bp, cx
    add bp, 7
    and bp, 0FFF8h              ; BP = bnw

    push es
    push ds
    pop es
    push si                     ; bank flyer ptr
    push ax                     ; bnx0
    push bx                     ; by0
    push bp                     ; bnw
    push dx                     ; bh
    push cx                     ; bit shift (0..7)

    mov bp, di                  ; BP = dest top-left (sv_cf_bnd + boy*8)
    mov cl, 3
    shl bp, cl
    add bp, sv_cf_bnd
    mov di, sv_cf_bnd
    mov cx, SV_CBNSZ / 2
    xor ax, ax
    cld
    rep stosw

    ; Stage ink and pick bitmap pointer (column-major) + DH = cols, DL = rows
    mov al, [si + CF_FL]
    and al, 0Fh
    mov [sv_bink], al
    mov bl, [si + CF_PH]
    mov cl, 5
    shr bl, cl
    xor bh, bh
    mov al, [bx + sv_fseq]
    mov ah, SV_CMFR
    mov bx, sv_cf_m0
    mov dx, ((SV_CMW / 8) << 8) | SV_CMH
    cmp si, sv_cf_tab + SV_NMACH * CF_SZ
    jb .artm
    and al, 1                   ; mug alternates 2 steam frames (0, 1, 0, 1)
    mov ah, SV_CGFR
    mov bx, sv_cf_g0
    mov dx, ((SV_CGW / 8) << 8) | SV_CGH
.artm:
    mul ah
    add ax, bx
    xchg ax, si                 ; SI = src bitmap
    mov bx, bp                  ; BX = dest col cursor
    pop cx                      ; CL = bit shift (0..7)
.col:
    mov di, bx
    mov ch, dl
.row:
    lodsb
    mov ah, al
    xor al, al
    shr ax, cl
    or [di], ah
    mov [di + 1], al
    add di, SV_CBNST
    dec ch
    jnz .row
    inc bx
    dec dh
    jnz .col

    pop dx                      ; bh
    pop cx                      ; bnw
    pop bx                      ; by0
    pop ax                      ; bnx0
    mov si, sv_cf_bnd
    mov bp, SV_CBNST
    call sv_bnd_put             ; SPEC.md 79.5.6.1: gfx_blit1 cannot refuse on kern_big
    pop si                      ; flyer ptr
    pop es
    pop ax                      ; saved dy

    mov [si + CF_OY], ax
    or byte [si + CF_FL], 80h
    add si, CF_SZ
    cmp si, sv_cf_tab + SV_NCOF * CF_SZ
    jb .fl
    ret

; =============================================================================
; 1bpp sprite art, COLUMN-MAJOR (col 0..n-1, sh bytes each)
; =============================================================================
sv_cf_inkt:  db SV_MAIN, SV_DIM, SV_MAIN, SV_DIM, SV_HOT, SV_HOT

; --- Winged Coffee Machine: 3 wing-flap frames (UP, MID, DOWN), 32 x 20 -----
sv_cf_m0:
    db 000h, 060h, 0F0h, 074h, 03Ah, 01Eh, 000h, 000h, 000h, 000h, 001h, 002h, 002h, 002h, 003h, 001h, 000h, 000h, 001h, 000h
    db 000h, 000h, 000h, 000h, 07Fh, 0FFh, 0C0h, 0FFh, 07Fh, 0EBh, 021h, 050h, 040h, 05Eh, 05Eh, 0D2h, 0DEh, 0FFh, 0FFh, 0FFh
    db 000h, 000h, 000h, 000h, 0FCh, 0FCh, 00Dh, 0FDh, 09Dh, 09Fh, 0DFh, 0DEh, 0DCh, 0D9h, 0DAh, 0D9h, 0DFh, 0DFh, 0FFh, 0FFh
    db 006h, 00Eh, 01Eh, 036h, 06Ch, 0DAh, 0B6h, 0B4h, 06Ch, 068h, 060h, 0C0h, 080h, 080h, 080h, 080h, 080h, 080h, 080h, 000h
sv_cf_m1:
    db 000h, 000h, 000h, 000h, 000h, 03Eh, 0FEh, 0EEh, 066h, 000h, 001h, 002h, 002h, 002h, 003h, 001h, 000h, 000h, 001h, 000h
    db 000h, 000h, 000h, 000h, 07Fh, 0FFh, 0C0h, 0FFh, 07Fh, 0EBh, 021h, 050h, 040h, 05Eh, 05Eh, 0D2h, 0DEh, 0FFh, 0FFh, 0FFh
    db 000h, 000h, 000h, 000h, 0FCh, 0FCh, 00Dh, 0FDh, 09Dh, 09Fh, 0DFh, 0DEh, 0DCh, 0D9h, 0DAh, 0D9h, 0DFh, 0DFh, 0FFh, 0FFh
    db 000h, 000h, 000h, 000h, 000h, 03Eh, 0FEh, 0FEh, 0E0h, 0BEh, 07Ch, 078h, 0E0h, 080h, 080h, 080h, 080h, 080h, 080h, 000h
sv_cf_m2:
    db 000h, 000h, 000h, 000h, 000h, 000h, 01Eh, 07Eh, 0EEh, 0CCh, 001h, 002h, 002h, 002h, 003h, 001h, 000h, 000h, 001h, 000h
    db 000h, 000h, 000h, 000h, 07Fh, 0FFh, 0C0h, 0FFh, 07Fh, 0EBh, 021h, 050h, 040h, 05Eh, 05Eh, 0D2h, 0DEh, 0FFh, 0FFh, 0FFh
    db 000h, 000h, 000h, 000h, 0FCh, 0FCh, 00Dh, 0FDh, 09Dh, 09Fh, 0DFh, 0DEh, 0DCh, 0D9h, 0DAh, 0D9h, 0DFh, 0DFh, 0FFh, 0FFh
    db 000h, 000h, 000h, 000h, 000h, 000h, 000h, 000h, 000h, 080h, 0E0h, 0F0h, 078h, 03Ch, 09Ch, 09Eh, 06Eh, 06Eh, 0A6h, 006h

; --- Steaming Coffee Mug: 2 alternating steam frames, 16 x 16 ---------------
sv_cf_g0:
    db 00Ch, 018h, 00Dh, 006h, 00Ch, 03Fh, 060h, 0DFh, 0C0h, 0FFh, 0D0h, 0D0h, 0D0h, 0C0h, 060h, 03Fh
    db 000h, 0C0h, 080h, 0C0h, 060h, 0E0h, 030h, 0D8h, 01Eh, 0F3h, 033h, 033h, 037h, 03Eh, 030h, 0E0h
sv_cf_g1:
    db 018h, 00Dh, 006h, 00Ch, 018h, 03Fh, 060h, 0DFh, 0C0h, 0FFh, 0D0h, 0D0h, 0D0h, 0C0h, 060h, 03Fh
    db 0C0h, 080h, 0C0h, 060h, 0C0h, 0E0h, 030h, 0D8h, 01Eh, 0F3h, 033h, 033h, 037h, 03Eh, 030h, 0E0h

; --- mode state (emitted into saver.asm's mode union) ------------------------
%macro SV_COFFEE_STATE 0
sv_cf_tab:  resb SV_NCOF * CF_SZ
sv_cf_bnd:  resb SV_CBNSZ
%endmacro
