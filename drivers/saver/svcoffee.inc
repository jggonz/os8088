; =============================================================================
; svcoffee.inc - MODE 5: flying coffee machines (SPEC.md 79.5.12)
;
; After Dark's Flying Toasters, brewed for os8088: four winged drip coffee
; machines flapping diagonally from top-right to bottom-left alongside two
; gliding steaming coffee mugs.
;
; Two visual paths sharing the same flight physics and column-major bitplane
; shifter (`sv_cf_col`):
;   * 16-colour planar VGA/EGA (when OSAPI_GFX_BLITP probe succeeds and
;     SYSTEM\COFFEE.VGA loads into a 5 KB heap claim [sv_cf_vseg] at session
;     start): shaded 44x32 chrome coffee makers with feathered angel wings and
;     glowing red LEDs, plus two 20x20 retro diner mugs (red and cobalt/gold),
;     composed into a 4-plane union band inside [sv_cf_vseg] and put down in
;     ONE `OSAPI_GFX_BLITP` (`rep movsb` per plane per row).
;   * 1bpp CGA/Hercules (or fallback when COFFEE.VGA is absent / non-planar):
;     32x20 machines and 16x16 mugs put down in ONE `OSAPI_GFX_BLIT1` via
;     shared `sv_bnd_put` (honouring Hercules' right strip, §79.5.10).
; =============================================================================

SV_NCOF     equ 6               ; 4 winged coffee machines + 2 steaming mugs
SV_NMACH    equ 4               ; slots 0..3 machines, 4..5 mugs
SV_CVX      equ 2               ; pixels left per frame
SV_CBOB     equ 2               ; wing-beat bob amplitude on machines

; --- 1bpp built-in sprite geometry -------------------------------------------
SV_CMW      equ 32              ; winged coffee machine: 32 x 20 (4 cols)
SV_CMH      equ 20
SV_CMFR     equ 80              ; 4 * 20 bytes per machine frame
SV_CGW      equ 16              ; steaming coffee mug: 16 x 16 (2 cols)
SV_CGH      equ 16
SV_CGFR     equ 32              ; 2 * 16 bytes per mug frame

SV_CBNDH    equ SV_CMH + 4      ; 24 rows max 1bpp union height (20 + max dy 3)
SV_CBNST    equ 8               ; bytes per band row (64 px; shared 1bpp & 4bpp)
SV_CBNSZ    equ SV_CBNST * SV_CBNDH         ; 192 bytes

; --- 4-plane VGA sprite sheet geometry (SYSTEM\COFFEE.VGA, CFP v1) -----------
SV_CV_PARA  equ 320             ; 5 KB claim (3280B art + 80B CZ slack + 4 planes)
SV_CV_MAX   equ 5120            ; capacity passed to OSAPI_FILE_READ
SV_CV_MW    equ 44              ; 4bpp winged coffee machine: 44 x 32 (6 cols)
SV_CV_MH    equ 32
SV_CV_MCOL  equ 6
SV_CV_MFR   equ 768             ; 6 * 32 * 4 planes
SV_CV_GW    equ 20              ; 4bpp steaming diner mug: 20 x 20 (3 cols)
SV_CV_GH    equ 20
SV_CV_GCOL  equ 3
SV_CV_GFR   equ 240             ; 3 * 20 * 4 planes
SV_CV_HDR   equ 16              ; CFP v1 header bytes
SV_CV_GOFF  equ SV_CV_HDR + 3 * SV_CV_MFR   ; 2320: offset of mug frame 0
SV_CV_RAWSZ equ SV_CV_GOFF + 4 * SV_CV_GFR  ; 3280: exact unpacked size
SV_CV_BNDO  equ 3584            ; 0E00h: 4-plane union scratch inside [sv_cf_vseg]
SV_VP_H     equ 36              ; rows (32 + max dy 3)
SV_VP_PSZ   equ SV_CBNST * SV_VP_H          ; 288 bytes per plane
SV_VP_ALL   equ SV_VP_PSZ * 4               ; 1152 bytes all 4 planes

; Per-flyer 8-byte record in sv_cf_tab (indexed directly through SI)
CF_X        equ 0               ; dw: current x
CF_Y        equ 2               ; dw: current y
CF_OY       equ 4               ; dw: last drawn y
CF_PH       equ 6               ; db: animation / bob phase
CF_FL       equ 7               ; db: bit 7 = on glass, bits 3..0 = 1bpp ink
CF_SZ       equ 8
SV_CF_PHB   equ 24              ; the phase steps are bits 3..4 of the slot's
                                ; place: 15, 9, 11, 13, 15, 9 for slots 0..5.
                                ; They were read off its ADDRESS, so every byte
                                ; of code above the mode union changed the
                                ; flight (#487's put the table at 2758h, which
                                ; is 24 mod 32); the offset is the same steps
                                ; at any address (driver size pass 3)

%if (7 + SV_CV_MW + SV_CVX + 7) / 8 > SV_CBNST
 %error "svcoffee.inc: SV_CBNST too narrow for 4-plane union band"
%endif
%if SV_CV_BNDO + SV_VP_ALL > SV_CV_MAX
 %error "svcoffee.inc: 4-plane scratch band overflows 5 KB claim"
%endif

; -----------------------------------------------------------------------------
; sv_cf_vload - load optional SYSTEM\COFFEE.VGA into a 5 KB claim (SPEC 79.5.12)
; in:  gfx lock HELD, ES = KERNEL_SEG, [sv_cf_vseg] == 0
; out: [sv_cf_vseg] = claim segment on success, else 0; ES preserved
; -----------------------------------------------------------------------------
sv_cf_vload:
    push es
    call OSAPI_FILE_HERE        ; DX = caller cwd, BL = caller vol
    push dx
    push bx
    call OSAPI_VOL_SYS          ; BL = boot/system volume
    push bx
    xor dx, dx                  ; root directory
    call OSAPI_FILE_GOTO_Q
    jc .fail_pop
    push ds
    pop es                      ; ES:DI = find buffer (reuses dead sv_union)
    xor cx, cx
.find:
    mov di, sv_union
    xor al, al
    call OSAPI_FILE_FIND_SEQ
    jc .fail_pop
    cmp word [sv_union + 14], OSAPI_FT_DIR
    jne .find
    push cx
    mov di, sv_union
    mov si, sv_cf_sdir
    mov cx, 7                   ; 'SYSTEM', 0
    cld
    repe cmpsb
    pop cx
    jne .find
    mov dx, [sv_union + 16]     ; SYSTEM's first cluster
    pop bx                      ; BL = sysvol
    call OSAPI_FILE_GOTO_Q
    jc .restore
    mov ax, SV_CV_PARA          ; 5 KB claim
    xor cx, cx
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    jc .restore
    push dx                     ; save claim seg
    mov es, dx
    xor bx, bx
    mov cx, SV_CV_MAX
    xor dx, dx
    mov si, sv_cf_sfname        ; 'COFFEE.VGA', 0
    call OSAPI_FILE_READ        ; transparent CZ expand into ES:0
    pop bx                      ; BX = claim seg (pops keep CF)
    jc .freefail
    or dx, dx
    jnz .freefail
    cmp ax, SV_CV_RAWSZ
    jne .freefail
    cmp word [es:0], 0x4643     ; 'CF'
    jne .freefail
    cmp word [es:2], 0x0150     ; 'P', 1
    jne .freefail
    mov [sv_cf_vseg], bx
    mov dx, bx                  ; ...AND IT MAY MOVE from here (SPEC.md 66.2):
    mov ax, sv_cf_reloc         ; filled, so no read is walking it, and held
    call OSAPI_MEM_MOVABLE      ; for the whole session. A refusal only pins it
    jmp short .restore
.freefail:
    mov dx, bx
    call OSAPI_MEM_FREE
    jmp short .restore
.fail_pop:
    pop bx                      ; discard sysvol
.restore:
    pop bx                      ; caller vol
    pop dx                      ; caller cwd
    call OSAPI_FILE_GOTO_Q
    pop es
    ret

; -----------------------------------------------------------------------------
; sv_cf_reloc - the art moved (SPEC.md 66.2). BX = where it was, DX = where it
; is; every register preserved. [sv_cf_vseg] is the one word naming it: each
; frame (sv_coffee_step) re-reads it into ES/DS and claims nothing while it holds
; it, and the compactor runs only on the UI task inside a claim (66.3.1)
; -----------------------------------------------------------------------------
sv_cf_reloc:
    cmp bx, [sv_cf_vseg]
    jne .out
    mov [sv_cf_vseg], dx
.out:
    ret

; -----------------------------------------------------------------------------
; sv_cf_vfree - release SYSTEM\COFFEE.VGA claim if held
; -----------------------------------------------------------------------------
sv_cf_vfree:
    xor dx, dx
    xchg dx, [sv_cf_vseg]
    or dx, dx
    jz .r
    call OSAPI_MEM_FREE
.r:
    ret

; -----------------------------------------------------------------------------
; sv_cf_col - shift one column-major bitplane (DS:SI) into ES:BX (stride 8)
; in:  DS:SI = src plane (DH cols, DL rows), ES:BX = dst top-left, CL = shift
; out: SI advanced past plane; preserves BX, DX, CL, DS, ES
; -----------------------------------------------------------------------------
sv_cf_col:
    push bx
    push dx
.c:
    mov di, bx
    mov ch, dl
.r:
    lodsb
    or al, al                   ; skip empty bytes (~60% of VGA plane bytes!)
    jz .sk
    mov ah, al
    xor al, al
    shr ax, cl
    or [es:di], ah
    mov [es:di + 1], al
.sk:
    add di, SV_CBNST
    dec ch
    jnz .r
    inc bx
    dec dh
    jnz .c
    pop dx
    pop bx
    ret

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
    sub cx, SV_CV_MH            ; 32 fits both 1bpp (20) and 4bpp (32)
    call sv_rndn
    mov [si + CF_Y], ax
    call OSAPI_RAND
    mov [si + CF_PH], ah
    mov al, [di + sv_cf_inkt]
    call sv_ink                 ; resolved 1bpp colour (0..15), bit 7 = 0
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
    lea ax, [si - sv_cf_tab + SV_CF_PHB] ; distinct odd phase steps (all
    mov cl, 2                   ; coprime with 256), off the slot's OFFSET
    shr ax, cl
    and al, 6
    add al, 9
    add [si + CF_PH], al

.where:
    ; Pick geometry entry (0=1bpp mach, 2=1bpp mug, 4=4bpp mach, 6=4bpp mug)
    xor di, di
    cmp word [sv_cf_vseg], 0
    je .g0
    add di, 4
.g0:
    xor ax, ax                  ; bob = 0 for mugs
    cmp si, sv_cf_tab + SV_NMACH * CF_SZ
    jb .mach
    inc di
    inc di
    jmp short .dim
.mach:
    mov al, [si + CF_PH]
    mov ah, SV_CBOB
    call sv_rsin                ; clobbers AX, BL
    cbw
.dim:
    mov cl, [di + sv_cf_dim]    ; sw
    xor ch, ch
    mov dl, [di + sv_cf_dim + 1]; sh
    xor dh, dh
    add ax, [si + CF_Y]
    xchg ax, bx                 ; BX = drawn y
    mov ax, [si + CF_X]         ; AX = drawn x
    mov bp, ax
    add bp, cx
    jle .respawn                ; right edge <= 0
    cmp bx, [sv_h]
    jl .draw                    ; top edge < sv_h
.respawn:
    push cx                     ; save sw, sh
    push dx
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
    mov ax, [sv_rw]             ; respawn proportionally along top or right edge
    mov bx, ax                  ; BX = effective right edge (rw)
    mov cx, ax
    add cx, [sv_h]
    sub cx, SV_CV_MH
    call sv_rndn
    pop dx                      ; DX = sh
    pop cx                      ; CX = sw
    cmp ax, bx
    jae .right
    add ax, cx                  ; top edge: x in [sw .. rw + sw - 1]
    mov bx, 2
    sub bx, dx                  ; y = -(sh - 2)
    jmp short .set
.right:
    sub ax, bx                  ; right edge: x = rw, y in [0 .. sv_h - 33]
    xchg ax, bx
.set:
    mov [si + CF_X], ax
    mov [si + CF_Y], bx
    call OSAPI_RAND
    mov [si + CF_PH], ah
    jmp .where

.draw:
    push bx                     ; saved new_y for CF_OY update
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
    and ax, 0FFF8h              ; AX = bnx0 (multiple of 8)
    add bp, cx
    add bp, 7
    and bp, 0FFF8h              ; BP = bnw (multiple of 8)

    push si                     ; bank flyer ptr (ES is the step's to spend:
                                ; sv_do_frame)
    push ax                     ; bnx0
    push bx                     ; by0
    push bp                     ; bnw
    push dx                     ; bh
    push cx                     ; bit shift (0..7)

    mov bp, di                  ; BP = boy * 8
    mov cl, 3
    shl bp, cl

    mov bl, [si + CF_PH]        ; shared animation frame (0, 1, 2, 1)
    mov cl, 5
    shr bl, cl
    xor bh, bh
    mov al, [bx + sv_fseq]

    ; Unified band clear + plane shift setup (1bpp: 1 plane, 4bpp: 4 planes)
    mov dx, [sv_cf_vseg]
    or dx, dx
    jz .set1
    mov es, dx
    mov di, SV_CV_BNDO
    mov cx, SV_VP_ALL / 2
    jmp short .clr
.set1:
    push ds
    pop es
    mov di, sv_cf_bnd
    mov cx, SV_CBNSZ / 2
.clr:
    push ax                     ; save frame idx
    push di                     ; save band base
    xor ax, ax
    cld
    rep stosw
    pop bx                      ; BX = band base
    add bx, bp                  ; BX = dest top-left (base + boy * 8)
    pop ax                      ; AL = frame idx

    or dx, dx
    jz .art1
    ; 4bpp VGA source offset + (cols, rows)
    cmp si, sv_cf_tab + SV_NMACH * CF_SZ
    jae .vmug
    mov cx, SV_CV_MFR
    mul cx
    add ax, SV_CV_HDR
    mov dx, (SV_CV_MCOL << 8) | SV_CV_MH
    jmp short .shift4
.vmug:
    and al, 1
    cmp si, sv_cf_tab + SV_NMACH * CF_SZ
    je .vm0
    add al, 2                   ; slot 5 uses cobalt/gold diner mug
.vm0:
    mov ah, SV_CV_GFR
    mul ah
    add ax, SV_CV_GOFF
    mov dx, (SV_CV_GCOL << 8) | SV_CV_GH
.shift4:
    mov si, ax
    pop cx                      ; CL = bit shift
    push ds
    push es
    pop ds                      ; DS = ES = [sv_cf_vseg]
    mov al, 4
.vp:
    push ax
    call sv_cf_col
    pop ax
    add bx, SV_VP_PSZ
    dec al
    jnz .vp
    pop ds                      ; restore DS = SAVER.DRV
    jmp short .emit

.art1:
    mov dl, [si + CF_FL]
    and dl, 0Fh
    mov [sv_bink], dl
    mov ah, SV_CMFR
    mov bp, sv_cf_m0
    mov dx, ((SV_CMW / 8) << 8) | SV_CMH
    cmp si, sv_cf_tab + SV_NMACH * CF_SZ
    jb .am1
    and al, 1
    mov ah, SV_CGFR
    mov bp, sv_cf_g0
    mov dx, ((SV_CGW / 8) << 8) | SV_CGH
.am1:
    mul ah
    add ax, bp
    mov si, ax
    pop cx                      ; CL = bit shift
    call sv_cf_col

.emit:
    pop dx                      ; bh
    pop cx                      ; bnw
    pop bx                      ; by0
    pop ax                      ; bnx0
    cmp word [sv_cf_vseg], 0
    je .emit1
    mov si, SV_CV_BNDO
    ; Clip byte-aligned rect to [0, sv_w) x [0, sv_h) for OSAPI_GFX_BLITP
    or ax, ax
    jns .cl_r
    add cx, ax
    jle .done_fl
    neg ax
    push cx
    mov cl, 3
    shr ax, cl
    pop cx
    add si, ax
    xor ax, ax
.cl_r:
    mov bp, [sv_w]
    sub bp, ax
    jle .done_fl
    cmp cx, bp
    jbe .cl_t
    mov cx, bp
.cl_t:
    or bx, bx
    jns .cl_b
    add dx, bx
    jle .done_fl
    neg bx
    push cx
    mov cl, 3
    shl bx, cl
    pop cx
    add si, bx
    xor bx, bx
.cl_b:
    mov bp, [sv_h]
    sub bp, bx
    jle .done_fl
    cmp dx, bp
    jbe .vgo
    mov dx, bp
.vgo:
    mov bp, SV_CBNST
    mov di, SV_VP_PSZ
    call OSAPI_GFX_BLITP
    jmp short .done_fl

.emit1:
    mov si, sv_cf_bnd
    mov bp, SV_CBNST
    call sv_bnd_put

.done_fl:
    pop si                      ; flyer ptr
    pop ax                      ; saved new_y
    mov [si + CF_OY], ax
    or byte [si + CF_FL], 80h
    add si, CF_SZ
    cmp si, sv_cf_tab + SV_NCOF * CF_SZ
    jb .jfl
    ret
.jfl:
    jmp .fl

; =============================================================================
; Tables & 1bpp sprite art, COLUMN-MAJOR (col 0..n-1, sh bytes each)
; =============================================================================
sv_cf_sdir:  db 'SYSTEM', 0
sv_cf_sfname: db 'COFFEE.VGA', 0
sv_cf_dim:   db SV_CMW, SV_CMH, SV_CGW, SV_CGH
             db SV_CV_MW, SV_CV_MH, SV_CV_GW, SV_CV_GH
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
