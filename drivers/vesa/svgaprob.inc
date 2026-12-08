; =============================================================================
; os8088 - drivers/vesa/svgaprob.inc
;
; Attach-only SVGA chip identification, VRAM & RAMDAC probing, and native
; mode-table builder (SPEC.md 120.28).
;
; INCLUDED LAST, inside vx_once (drivers/vesa/vesa.asm): runs once at
; DRVV_ATTACH in real mode. What of it lies under VX_STK is zeroed by vx_attok
; to become the driver's int 10h stack, and the rest is past DRV_H_KEEP (SPEC.md
; 51.1.3). Nothing here runs once attached!
; =============================================================================

; -----------------------------------------------------------------------------
; vx_get_crtp - detect colour (3D4h) vs mono (3B4h) CRTC port into [vx_crtp]
; clobbers: ax, dx
; -----------------------------------------------------------------------------
vx_get_crtp:
    mov dx, 0x03CC
    in al, dx
    mov word [vx_crtp], 0x03D4
    test al, 1
    jnz .col
    mov byte [vx_crtp], 0xB4
.col:
    ret

; -----------------------------------------------------------------------------
; vx_ident - identify SVGA chip across all 9 families (+ Mach64GX on PKG_MEGA)
;            non-destructively in real mode, restoring every touched register.
; out: [vx_chip] = VX_CH_* (0 = unknown/plain VGA), [vx_sub] = sub-chip ID,
;      [vx_crtp] = 3D4h/3B4h, [vx_atiport] = ATI ext port (when ATI).
; clobbers: ax, bx, cx, dx, si, di (preserves ES = DS)
; -----------------------------------------------------------------------------
vx_ident:
    call vx_get_crtp
    mov byte [vx_chip], 0
    mov byte [vx_sub], 0

    ; --- 1. Cirrus Logic GD54xx (SR06=12h unlock, CR27 in 88h..BCh) ---------
    mov dx, VX_SR_IX
    in al, dx
    mov ch, al                  ; CH = saved SR index
    mov al, 6
    out dx, al
    inc dx
    in al, dx
    mov cl, al                  ; CL = saved SR6
    mov al, 0x12
    out dx, al
    in al, dx
    cmp al, 0x12
    jne .not_cl
    mov dx, [vx_crtp]
    in al, dx
    mov bh, al                  ; BH = saved CRTC index
    mov al, VX_CRT_ID
    out dx, al
    inc dx
    in al, dx
    mov bl, al                  ; BL = CR27 chip ID
    dec dx
    mov al, bh
    out dx, al
    and bl, 0xFC                ; bits 1..0 are the revision
    cmp bl, 0x88
    jb .not_cl
    cmp bl, 0xBC
    ja .not_cl
    mov byte [vx_chip], VX_CH_CIRRUS
    mov [vx_sub], bl
.not_cl:
    mov dx, VX_SR_IX + 1
    mov al, cl
    out dx, al
    dec dx
    mov al, ch
    out dx, al
    cmp byte [vx_chip], 0
    jne .done_j

    ; --- 2. ATI 18800 / 28800 / Mach8 / Mach32 (ROM signature "761295520") ---
    push es
    mov ax, 0xC000
    mov es, ax
    mov di, 0x0031
    call .chk_ati_sig
    je .is_ati
    mov di, 0x0035              ; Mach32 MCA shifted header (86Box Olivetti ROM)
    call .chk_ati_sig
    jne .not_ati
.is_ati:
    ; Exclude Mach64GX (belongs to VX_CH_MACH64 on PKG_MEGA VBE)
    mov dx, 0x6EEC
    in al, dx
    cmp al, 0xD7
    je .not_ati
    ; Validate chip revision char at C000:0043
    mov al, [es:0x0043]
    xor bl, bl                  ; sub 0 = 18800
    cmp al, '1'
    je .ati_ok
    cmp al, '2'
    je .ati_ok
    inc bl                      ; sub 1 = 28800 / Mach8
    cmp al, '4'
    je .ati_ok
    cmp al, '5'
    je .ati_ok
    inc bl                      ; sub 2 = Mach32
    cmp al, 'a'
    je .ati_ok
    cmp al, 'b'
    je .ati_ok
    jmp short .not_ati
.ati_ok:
    mov ax, [es:0x0010]         ; extended register port (validate; Olivetti MCA has "DE")
    cmp ax, 0x01CE
    je .ati_p
    cmp ax, 0x01EC
    je .ati_p
    cmp ax, 0x02EC
    je .ati_p
    mov ax, 0x01CE
.ati_p:
    mov [vx_atiport], ax
    mov byte [vx_chip], VX_CH_ATI
    mov [vx_sub], bl
.not_ati:
    pop es
    cmp byte [vx_chip], 0
    jne .done_j

    ; --- 3. Video 7 / Headland HT2xx (INT 10h AX=6F00h -> BX='V7' + SR06=EA) -
    mov ax, 0x6F00
    xor bx, bx
    call vx_int10
    cmp bx, 0x5637              ; 'V7'
    jne .not_v7
    mov dx, VX_SR_IX
    in al, dx
    mov ch, al
    mov al, 6
    out dx, al
    inc dx
    in al, dx
    mov cl, al                  ; saved SR06 (0=locked, 1=unlocked)
    mov al, 0xEA
    out dx, al
    in al, dx
    cmp al, 0x01
    jne .v7_rst
    dec dx
    mov al, 0x8F                ; chip ID high byte (70/71=V7/HT208/209, 77/78=HT216)
    out dx, al
    inc dx
    in al, dx
    mov bh, al
    dec dx
    mov al, 0x8E                ; chip ID low byte (40=1024i, 52=VRAM II/Radius)
    out dx, al
    inc dx
    in al, dx
    mov bl, al
    mov byte [vx_chip], VX_CH_V7
    mov byte [vx_sub], 0        ; GC205 / HT208 (1024i): up to 640x480x8
    cmp bx, 0x7152
    jb .v7_rst
    mov byte [vx_sub], 1        ; HT209 / VRAM II / Radius MCA: up to 1024x768x8
    cmp bh, 0x77
    jb .v7_rst
    mov byte [vx_sub], 2        ; HT216 / HT216-32: up to 1024x768x8
.v7_rst:
    mov dx, VX_SR_IX
    mov al, 6
    out dx, al
    inc dx
    mov al, 0xAE                ; re-lock if it was locked
    or cl, cl
    jz .v7_lk
    mov al, 0xEA
.v7_lk:
    out dx, al
    dec dx
    mov al, ch
    out dx, al
    cmp byte [vx_chip], 0
    jne .done_j
.not_v7:
    jmp short .try_s3

.done_j:
    ret

.chk_ati_sig:                   ; ES:DI vs "761295520" (9 bytes); ZF=1 match
    mov si, vx_ati_sig
    mov cx, 9
    cld
    repe cmpsb
    ret

.s3_t35:                        ; DX = CRTC index port. ZF=1: CR35's bits 3..0
    mov al, 0x35                ; took Fh and then 0; CR35 put back as found.
    out dx, al                  ; Clobbers AX, SI
    inc dx
    in al, dx
    mov ah, al                  ; AH = CR35 as found
    or al, 0x0F
    out dx, al
    in al, dx
    mov si, ax                  ; SI = as found : after Fh
    mov al, ah
    and al, 0xF0
    out dx, al
    in al, dx                   ; after 0
    xor ax, si                  ; AL = the bits that followed both writes
    xchg ax, si
    mov al, ah
    out dx, al                  ; CR35 as found
    dec dx
    mov ax, si
    and al, 0x0F
    cmp al, 0x0F
    ret

    ; --- 4. S3 86C911..Vision968 (CR38=48h, CR39=A5h, CR30 chip ID) ----------
.try_s3:
    mov dx, [vx_crtp]
    in al, dx
    mov ch, al                  ; saved CRTC index
    mov al, 0x38
    out dx, al
    inc dx
    in al, dx
    mov cl, al                  ; saved CR38
    dec dx
    mov al, 0x39
    out dx, al
    inc dx
    in al, dx
    mov bh, al                  ; saved CR39
    dec dx
    mov ax, 0x4838
    out dx, ax
    mov ax, 0xA539
    out dx, ax
    mov al, 0x30
    out dx, al
    inc dx
    in al, dx
    mov bl, al                  ; BL = CR30 chip ID
    ; Also read CR2D (extended ID hi) for E1h disambiguation
    dec dx
    mov al, 0x2D
    out dx, al
    inc dx
    in al, dx
    mov ah, al                  ; AH = CR2D
    dec dx
    ; Lock test: CR35 bits 3..0 take writes with CR38 = 48h and not with 00h
    ; (a VGA whose CRTC aliases 38h/30h/35h onto its own takes them both)
    push ax
    call .s3_t35
    jne .s3_nolk
    mov ax, 0x0038
    out dx, ax
    call .s3_t35
    jne .s3_lkok
.s3_nolk:
    xor bl, bl                  ; no S3 lock: CR30 names no S3
.s3_lkok:
    pop ax
    ; Restore CR39, CR38, CR index
    push ax
    mov al, 0x39
    mov ah, bh
    out dx, ax
    mov al, 0x38
    mov ah, cl
    out dx, ax
    mov al, ch
    out dx, al
    pop ax                      ; AH = CR2D, BL = CR30
    ; Classify S3 CR30
    cmp bl, 0x81                ; 86C911
    je .s3_911
    cmp bl, 0x82                ; 86C924
    je .s3_911
    cmp bl, 0x90
    jb .not_s3
    cmp bl, 0xB0                ; 86C928 / 801 / 805 / 928PCI
    jbe .s3_928
    cmp bl, 0xC0                ; Vision864 (C0/C1)
    je .s3_vis
    cmp bl, 0xC1
    je .s3_vis
    cmp bl, 0xD0                ; Vision964
    je .s3_vis
    cmp bl, 0xE1                ; Vision868/968/Trio
    jne .not_s3
    cmp ah, 0x88                ; verify CR2D == 88h (or 89h Trio64V2)
    je .s3_vis
    cmp ah, 0x89
    jne .not_s3
.s3_vis:
    mov byte [vx_sub], 2
    jmp short .s3_hit
.s3_928:
    mov byte [vx_sub], 1
    jmp short .s3_hit
.s3_911:
    mov byte [vx_sub], 0
.s3_hit:
    mov byte [vx_chip], VX_CH_S3
    ret
.not_s3:

    ; --- 5. Paradise / WD90Cxx (GDC 0Fh=05h unlock, GDC 09h R/W, CR31..37) ---
    mov dx, VX_GDC_IX
    in al, dx
    mov ch, al                  ; saved GDC index
    mov al, 0x0F
    out dx, al
    inc dx
    in al, dx
    mov cl, al                  ; saved PR5
    mov al, 0x05                ; unlock PR0..PR4
    out dx, al
    in al, dx
    and al, 0x17
    cmp al, 0x05
    jne .wd_rst
    mov al, 0x10                ; lock readback -> PR0A must read FFh
    out dx, al
    dec dx
    mov al, 0x09
    out dx, al
    inc dx
    in al, dx
    cmp al, 0xFF
    jne .wd_rst
    dec dx
    mov ax, 0x050F              ; unlock again
    out dx, ax
    mov al, 0x09
    out dx, al
    inc dx
    in al, dx
    mov bl, al                  ; saved PR0A
    mov al, 0x55
    out dx, al
    in al, dx
    xor al, 0x55
    mov bh, al
    mov al, 0xAA
    out dx, al
    in al, dx
    xor al, 0xAA
    or bh, al
    mov al, bl
    out dx, al                  ; restore PR0A
    or bh, bh
    jnz .wd_rst
    ; Matched Paradise/WD! Distinguish PVGA1A vs WD90C11 / 30 / 31 via CR31..37
    mov byte [vx_chip], VX_CH_PARADISE
    mov byte [vx_sub], 0        ; default PVGA1A
    mov dx, [vx_crtp]
    in al, dx
    push ax                     ; save CRTC index
    mov al, 0x29
    out dx, al
    inc dx
    in al, dx
    push ax                     ; save CR29
    mov al, 0x85                ; unlock PR10..PR17
    out dx, al
    dec dx
    mov al, 0x31
    out dx, al
    inc dx
    in al, dx
    cmp al, 'W'
    jne .wd_cpop
    dec dx
    mov al, 0x32
    out dx, al
    inc dx
    in al, dx
    cmp al, 'D'
    jne .wd_cpop
    dec dx
    mov al, 0x36
    out dx, al
    inc dx
    in al, dx
    mov bl, al
    dec dx
    mov al, 0x37
    out dx, al
    inc dx
    in al, dx
    mov bh, al                  ; BL:BH = '11', '30', or '31'
    cmp bx, '11'
    jne .wd_c30
    mov byte [vx_sub], 1
    jmp short .wd_cpop
.wd_c30:
    cmp bx, '30'                ; little-endian: BL='3', BH='0'
    jne .wd_c31
    mov byte [vx_sub], 2
    jmp short .wd_cpop
.wd_c31:
    cmp bx, '31'                ; little-endian: BL='3', BH='1'
    jne .wd_cpop
    mov byte [vx_sub], 3
.wd_cpop:
    mov dx, [vx_crtp]
    pop ax                      ; saved CR29
    mov ah, al
    mov al, 0x29
    out dx, ax
    pop ax                      ; saved CRTC index
    out dx, al
.wd_rst:
    mov dx, VX_GDC_IX
    mov al, 0x0F
    mov ah, cl
    out dx, ax
    mov al, ch
    out dx, al
    cmp byte [vx_chip], 0
    jne .ret_ok

    ; --- 6. Oak OTI-037C / 067 / 077 (port 3DEh index+ID, 3DEh:11h R/W) ------
    mov dx, 0x03DE
    in al, dx
    mov ch, al                  ; saved 3DEh index
    mov al, 0xED                ; E0h | 0Dh
    out dx, al
    in al, dx
    mov bl, al
    and al, 0x1F
    cmp al, 0x0D
    jne .oak_rst
    mov al, 0x11
    out dx, al
    inc dx
    in al, dx
    mov cl, al                  ; saved OTI[11h]
    mov al, 0x55
    out dx, al
    in al, dx
    xor al, 0x55
    mov bh, al
    mov al, 0xAA
    out dx, al
    in al, dx
    xor al, 0xAA
    or bh, al
    mov al, cl
    out dx, al                  ; restore OTI[11h]
    or bh, bh
    jnz .oak_rst
    mov byte [vx_chip], VX_CH_OAK
    mov al, bl
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1                   ; top 3 bits: 7 (echo)=037C, 2/4=067, 5=077
    mov byte [vx_sub], 0
    cmp al, 2
    je .oak67
    cmp al, 4
    je .oak67
    cmp al, 5
    jne .oak_rst
    mov byte [vx_sub], 2        ; OTI-077
    jmp short .oak_rst
.oak67:
    mov byte [vx_sub], 1        ; OTI-067
.oak_rst:
    mov dx, 0x03DE
    mov al, ch
    out dx, al
    cmp byte [vx_chip], 0
    jne .ret_ok

    ; --- 7. Trident TVGA / TGUI (SR0B chip ID + SR0E bit-1 inversion) --------
    mov dx, VX_SR_IX
    in al, dx
    mov ah, al                  ; AH = saved SR index
    mov al, VX_SR_VER
    out dx, al
    inc dx
    in al, dx                   ; AL = SR0B as found (SR03 where 3 bits decode)
    push ax                     ; (the scan below spends CX)
    xor al, al
    out dx, al                  ; write -> old mode
    in al, dx                   ; read -> new mode + chip ID
    mov bl, al
    mov di, vx_tvids
    mov cx, vx_tvids_n
    cld
    repne scasb
    jne .tv_rst
    dec dx
    mov al, VX_SR_PAGE
    out dx, al
    inc dx
    in al, dx
    mov cl, al                  ; saved SR0E (already XORed)
    xor al, al
    out dx, al                  ; write 0 -> should read back bit 1 set!
    in al, dx
    mov bh, al
    mov al, cl
    xor al, 2                   ; restore original SR0E value
    out dx, al
    test bh, 2
    jz .tv_rst
    pop ax                      ; a Trident (left in new mode): the index
    dec dx
    mov al, ah
    out dx, al
    mov byte [vx_chip], VX_CH_TRIDENT
    mov byte [vx_sub], 0        ; < 33h: SR0E banking (8900B/C, 9000B)
    cmp bl, 0x33
    jb .ret_ok
    mov byte [vx_sub], 1        ; >= 33h: 3D8h port (8900CL/D, TGUI)
.ret_ok:
    ret
.tv_rst:                        ; not a Trident: SR0B, then the index, as found
    pop bx                      ; BL = SR0B, BH = the index
    dec dx
    mov ah, bl
    mov al, VX_SR_VER
    out dx, ax
    mov al, bh
    out dx, al

    ; --- 8. Realtek RTG3105 / RTG3106 (CR1A=40h/80h, GR0C.2, 3D6h/3D7h R/W) --
    mov dx, [vx_crtp]
    in al, dx
    mov ch, al
    mov al, 0x1A
    out dx, al
    inc dx
    in al, dx
    mov bl, al                  ; CR1A: 40h = 3105, 80h = 3106
    dec dx
    mov al, ch
    out dx, al
    cmp bl, 0x40
    je .rt_chk
    cmp bl, 0x80
    jne .not_rt
.rt_chk:
    mov dx, VX_GDC_IX
    in al, dx
    mov ch, al
    mov al, 0x0C
    out dx, al
    inc dx
    in al, dx
    mov cl, al
    dec dx
    mov al, ch
    out dx, al
    test cl, 0x04               ; GR0C bit 2 always set on RTG310x
    jz .not_rt
    mov dx, [vx_crtp]
    add dx, 2                   ; 3D6h (read bank)
    in al, dx
    mov cl, al
    inc dx                      ; 3D7h (write bank)
    in al, dx
    mov ch, al
    mov al, 0x05
    out dx, al
    in al, dx
    xor al, 0x05
    mov bh, al
    mov al, 0x0A
    out dx, al
    in al, dx
    xor al, 0x0A
    or bh, al
    mov al, ch
    out dx, al                  ; restore 3D7h
    dec dx
    mov al, cl
    out dx, al                  ; restore 3D6h
    or bh, bh
    jnz .not_rt
    mov byte [vx_chip], VX_CH_REALTEK
    mov byte [vx_sub], 0
    cmp bl, 0x80
    jne .ret_ok
    mov byte [vx_sub], 1        ; RTG3106
    ret
.not_rt:

    ; --- 9. Tseng ET3000 / ET4000AX / ET4000W32 (3CDh R/W, then KEY) --------
    mov dx, 0x03CD              ; no KEY for 3CDh: nothing reaches 3BFh or
    in al, dx                   ; 3D8h until it has answered like a Tseng's
    mov bl, al                  ; saved 3CDh
    mov al, 0x55
    out dx, al
    in al, dx
    xor al, 0x55
    mov bh, al
    mov al, 0xAA
    out dx, al
    in al, dx
    xor al, 0xAA
    or bh, al
    mov al, bl
    out dx, al                  ; restore 3CDh
    or bh, bh
    jnz .not_ts
    mov dx, 0x03BF              ; KEY for 3CBh, CR33 and Attr 16h; 3BFh goes
    mov al, 0x03                ; back to 01h on every exit (.ts_lock)
    out dx, al
    mov dx, [vx_crtp]
    add dx, 4                   ; 3D8h/3B8h
    mov al, 0xA0
    out dx, al
    ; Confirmed Tseng! Distinguish W32 vs ET4000AX vs ET3000:
    ; Check W32: 3CBh bits 0,4 R/W AND 217Ah=ECh -> 217Bh != FFh
    mov dx, 0x03CB
    in al, dx
    mov bl, al                  ; saved 3CBh
    xor bh, bh
    mov al, 0x11
    out dx, al
    in al, dx
    and al, 0x11
    xor al, 0x11
    or bh, al
    xor al, al
    out dx, al
    in al, dx
    and al, 0x11
    or bh, al
    mov al, bl
    out dx, al                  ; restore 3CBh
    or bh, bh
    jnz .ts_not_w32
    mov dx, 0x217A
    in al, dx
    mov cl, al
    mov al, 0xEC
    out dx, al
    inc dx
    in al, dx
    mov bl, al
    dec dx
    mov al, cl
    out dx, al
    cmp bl, 0xFF
    je .ts_not_w32
    mov byte [vx_chip], VX_CH_TSENG
    mov byte [vx_sub], 2        ; ET4000/W32 / i / p
    jmp .ts_lock
.ts_not_w32:
    ; Check ET4000AX vs ET3000: CR33 low nibble R/W on ET4000AX, FFh on ET3000
    mov dx, [vx_crtp]
    in al, dx
    mov ch, al                  ; saved CRTC index
    mov al, 0x33
    out dx, al
    inc dx
    in al, dx
    mov cl, al                  ; saved CR33
    mov al, 0x05
    out dx, al
    in al, dx
    and al, 0x0F
    xor al, 0x05
    mov bh, al
    mov al, 0x0A
    out dx, al
    in al, dx
    and al, 0x0F
    xor al, 0x0A
    or bh, al
    mov al, cl
    out dx, al                  ; restore CR33
    dec dx
    mov al, ch
    out dx, al
    mov byte [vx_chip], VX_CH_TSENG
    or bh, bh
    jnz .ts_et3
    mov byte [vx_sub], 1        ; ET4000AX (ISA / MCA)
    jmp short .ts_lock
.ts_et3:
    ; Verify ET3000 via Attr 16h R/W so stray 3CDh cannot false-positive
    pushf
    cli                         ; one flip-flop: no ISR between index and data
    mov dx, [vx_crtp]
    add dx, 6                   ; 3DAh/3BAh resets Attr flip-flop
    in al, dx
    mov dx, 0x03C0
    mov al, 0x36                ; 16h | 20h (keep display enabled)
    out dx, al
    inc dx
    in al, dx
    mov cl, al                  ; saved Attr 16h
    mov dx, [vx_crtp]
    add dx, 6
    in al, dx
    mov dx, 0x03C0
    mov al, 0x36
    out dx, al
    mov al, 0x10
    out dx, al
    mov dx, [vx_crtp]
    add dx, 6
    in al, dx
    mov dx, 0x03C0
    mov al, 0x36
    out dx, al
    inc dx
    in al, dx
    and al, 0x10
    mov bh, al                  ; must be 10h
    mov dx, [vx_crtp]
    add dx, 6
    in al, dx
    mov dx, 0x03C0
    mov al, 0x36
    out dx, al
    mov al, cl
    out dx, al                  ; restore Attr 16h
    popf
    cmp bh, 0x10
    je .ts_et3_ok
    mov byte [vx_chip], 0       ; not ET3000
    jmp short .ts_lock
.ts_et3_ok:
    mov byte [vx_sub], 0        ; ET3000
.ts_lock:
    mov dx, 0x03BF              ; 3BFh as the kernel keeps it: 01h, the
    mov al, 0x01                ; Hercules' page 1 off B8000h (vidsel.inc)
    out dx, al
    ret
.not_ts:

%ifdef PKG_MEGA
    ; --- 10. ATI Mach64GX (VBE direct bank on kern_mega, SPEC.md 120.20) -----
    mov dx, 0x6EEC
    in al, dx
    cmp al, 0xD7
    jne .none
    mov byte [vx_chip], VX_CH_MACH64
%endif
.none:
    ret

vx_ati_sig: db '761295520'
vx_tvids:   db 0x03, 0x04, 0x23, 0x33, 0x93, 0xD3, 0xE3
vx_tvids_n  equ $ - vx_tvids

; -----------------------------------------------------------------------------
; vx_dac_probe - probe for a Sierra SC1148x / SC1502x HiColor RAMDAC on 3C6h
; out: CF = 0 HiColor RAMDAC present, CF = 1 plain 6-bit VGA DAC
; clobbers: ax, bx, dx
; -----------------------------------------------------------------------------
vx_dac_probe:
    pushf
    cli                         ; the 4-read count: no ISR inside it
    mov dx, 0x03C8
    in al, dx                   ; reset hidden-reg state to 0
    mov dl, 0xC6
    in al, dx                   ; save PEL mask
    mov bl, al
    or bl, bl
    jnz .mask_ok
    mov al, 0xFF
    out dx, al
.mask_ok:
    mov dl, 0xC8
    in al, dx                   ; state = 0
    mov dl, 0xC6
    in al, dx                   ; 1
    in al, dx                   ; 2
    in al, dx                   ; 3
    in al, dx                   ; 4 -> state 4
    xor al, al
    out dx, al                  ; writes cmd reg (HiColor) OR PEL mask (plain VGA)
    mov dl, 0xC8
    in al, dx                   ; state = 0
    mov dl, 0xC6
    in al, dx                   ; read PEL mask back
    mov bh, al
    mov al, bl
    out dx, al                  ; restore original PEL mask
    popf
    or bh, bh
    jz .plain
    clc                         ; PEL mask untouched -> HiColor RAMDAC!
    ret
.plain:
    stc
    ret

; -----------------------------------------------------------------------------
; vx_addmode - append one native SVGA mode to vx_modes[] if it fits in [vx_vmem]
; in:  AX = VM_MODE (method << 8 | mode), BX = X, DX = Y, CL = bpp (8, 15, 16)
; clobbers: ax, cx, dx, si, di (BX preserved)
; -----------------------------------------------------------------------------
vx_addmode:
    ; bytes per scan line = X * (bpp == 8 ? 1 : 2)
    mov si, bx
    cmp cl, 8
    je vx_addpitch
    add si, si
; vx_addpitch - vx_addmode with the pitch given: SI = bytes per scan line
vx_addpitch:
    cmp byte [vx_nmodes], VX_NMODES
    jae .skip
    push ax
    push bx
    push dx
    push cx
    mov ax, si                  ; SI = BPSL
    mul dx                      ; DX:AX = total framebuffer bytes
    add ax, 0xFFFF
    adc dx, 0                   ; DX = 64KB blocks needed
    cmp dx, [vx_vmem]
    ja .no_fit
    ; Append 16-byte VM_* record
    mov al, VM_SIZE
    mul byte [vx_nmodes]
    add ax, vx_modes
    xchg ax, di                 ; DI = record
    pop cx                      ; CL = bpp
    pop dx                      ; DX = Y
    pop bx                      ; BX = X
    pop ax                      ; AX = VM_MODE
    cld
    stosw                       ; VM_MODE
    mov ax, si
    stosw                       ; VM_BPSL
    mov ax, bx
    stosw                       ; VM_X
    mov ax, dx
    stosw                       ; VM_Y
    mov al, cl
    xor ah, ah                  ; VM_WSH = 0 (64KB bank units)
    stosw                       ; VM_BPP, VM_WSH
    cmp cl, 15
    je .m15
    cmp cl, 16
    je .m16
    xor ax, ax
    stosw
    stosw
    stosw
    jmp short .inc
.m15:                           ; RGB 5:5:5 -> (5,10), (5,5), (5,0)
    mov ax, (10 << 8) | 5
    stosw
    mov ax, (5 << 8) | 5
    stosw
    mov ax, (0 << 8) | 5
    stosw
    jmp short .inc
.m16:                           ; RGB 5:6:5 -> (5,11), (6,5), (5,0)
    mov ax, (11 << 8) | 5
    stosw
    mov ax, (5 << 8) | 6
    stosw
    mov ax, (0 << 8) | 5
    stosw
.inc:
    inc byte [vx_nmodes]
    ret
.no_fit:
    pop cx
    pop dx
    pop bx
    pop ax
.skip:
    ret

; -----------------------------------------------------------------------------
; vx_svga_attach - fallback when VBE 1.2+ is absent or offered 0 modes
;                  (SPEC.md 120.28). Identifies chip, VRAM, RAMDAC and fills
;                  vx_modes[], [vx_bkw], [vx_chipname], [vx_vmem], [vx_native].
; out: [vx_nmodes] > 0 on success (caller jumps to vx_attok), 0 on refusal
; -----------------------------------------------------------------------------
vx_svga_attach:
    mov byte [vx_nmodes], 0
    mov ax, 0x1A00              ; a VGA first (BL or BH = 07h/08h): the probes
    call vx_int10               ; write 3C4h..3DEh, 3BFh and 3D8h, which on an
    cmp al, 0x1A                ; MCGA, CGA, EGA or Hercules are other things
    jne .done
    sub bl, 7
    sub bh, 7
    cmp bl, 2
    jb .vga
    cmp bh, 2
    jae .done
.vga:
    call vx_ident
    mov al, [vx_chip]
    or al, al
    jz .done
    cmp al, VX_CH_REALTEK
    ja .done
    cmp al, VX_CH_MACH64
    je .done
    mov word [vx_vver], 0       ; AX=0 in VXV_INFO(0FFh) -> native SVGA
    mov byte [vx_native], 1
    xor ah, ah
    mov bx, ax
    shl bx, 1
    jmp [vx_svga_jt+bx-2]
.done:
    ret

; --- 1. Cirrus GD54xx (GD5402 VBE 1.1 or non-VBE GD542x) --------------------
vx_sa_cirrus:
    mov word [vx_bkw], vx_clw
    mov word [vx_chipname], vx_nm_cirrus
    ; [vx_sub] = CR27 & FCh: 88h GD5420 (86Box's GD5401/5402/5420 read 88h,
    ; 89h, 8Ah), 8Ch GD5422 .. BCh GD5480. A 256KB GD5401 fits no mode below
    ; VRAM from SR0F & 98h (requires SR06=12h)
    mov dx, VX_SR_IX
    mov ax, VX_SR_UNLK
    out dx, ax
    mov al, 0x0F
    out dx, al
    inc dx
    in al, dx
    and al, 0x98
    mov bx, 4                   ; 256KB
    cmp al, 0x08
    jne .cl_m1
    mov bx, 8                   ; 512KB
.cl_m1:
    cmp al, 0x10
    jne .cl_m2
    mov bx, 16                  ; 1MB
.cl_m2:
    cmp al, 0x18
    jne .cl_m4
    mov bx, 32                  ; 2MB
.cl_m4:
    cmp al, 0x98
    jne .cl_mset
    mov bx, 64                  ; 4MB
.cl_mset:
    mov [vx_vmem], bx
    mov ax, 0x005F              ; 640x480x8
    mov bx, 640
    mov dx, 480
    mov cl, 8
    call vx_addmode
    mov ax, 0x005C              ; 800x600x8
    mov bx, 800
    mov dx, 600
    mov cl, 8
    call vx_addmode
    mov ax, 0x0060              ; 1024x768x8 (1MB: never a 512KB GD5402)
    mov bx, 1024
    mov dx, 768
    mov cl, 8
    call vx_addmode
    cmp byte [vx_sub], 0x8C     ; GD5420 and older: no 15/16bpp
    jb .cl_end
    mov ax, 0x0066              ; 640x480x15
    mov bx, 640
    mov dx, 480
    mov cl, 15
    call vx_addmode
    mov ax, 0x0064              ; 640x480x16
    mov cl, 16
    call vx_addmode
    mov ax, 0x0067              ; 800x600x15
    mov bx, 800
    mov dx, 600
    mov cl, 15
    call vx_addmode
    mov ax, 0x0065              ; 800x600x16
    mov cl, 16
    call vx_addmode
    mov ax, 0x0074              ; 1024x768x16 (2MB+)
    mov bx, 1024
    mov dx, 768
    mov cl, 16
    jmp vx_addmode
.cl_end:
    ret

; --- 2. Trident TVGA / TGUI (non-VBE ROMs: tvga8900b, nec_sv9000, etc.) ------
vx_sa_trident:
    mov word [vx_bkw], vx_tsw
    mov word [vx_chipname], vx_nm_tvga
    cmp byte [vx_sub], 0
    je .tv_mem
    mov word [vx_bkw], vx_tvw
    mov word [vx_chipname], vx_nm_tgui
.tv_mem:
    mov dx, [vx_crtp]
    mov al, 0x1F
    out dx, al
    inc dx
    in al, dx
    and al, 0x07
    mov bx, vx_tv_vram
    xlat
    xor ah, ah
    mov [vx_vmem], ax
    mov ax, 0x005C              ; 640x400x8
    mov bx, 640
    mov dx, 400
    mov cl, 8
    call vx_addmode
    mov ax, 0x005D              ; 640x480x8
    mov dx, 480
    call vx_addmode
    mov ax, 0x005E              ; 800x600x8
    mov bx, 800
    mov dx, 600
    call vx_addmode
    cmp byte [vx_sub], 0        ; 8900B/9000B: stop at 800x600x8 (62h needs strap)
    je .tv_end
    mov ax, 0x0062              ; 1024x768x8 (8900CL/D, TGUI, 1MB+)
    mov bx, 1024
    mov dx, 768
    call vx_addmode
    call vx_dac_probe
    jc .tv_end
    mov ax, 0x0074              ; 640x480x15
    mov bx, 640
    mov dx, 480
    mov cl, 15
    call vx_addmode
    mov ax, 0x0075              ; 640x480x16
    mov cl, 16
    call vx_addmode
    mov ax, 0x0076              ; 800x600x15
    mov bx, 800
    mov dx, 600
    mov cl, 15
    call vx_addmode
    mov ax, 0x0077              ; 800x600x16
    mov cl, 16
    call vx_addmode
    mov ax, 0x0078              ; 1024x768x15 (2MB+)
    mov bx, 1024
    mov dx, 768
    mov cl, 15
    call vx_addmode
    mov ax, 0x0079              ; 1024x768x16 (2MB+)
    mov cl, 16
    call vx_addmode
.tv_end:
    ret

; --- 3. S3 86C911..Vision968 (VBE 1.0/1.1 mode list, direct CR35/51/6A bank) -
vx_sa_s3:
    mov word [vx_chipname], vx_nm_s3
    mov word [vx_bkw], vx_s3_911w
    mov dx, [vx_crtp]
    in al, dx
    push ax                     ; the CRTC index, CR38 and CR39 as found, for
    mov al, 0x38                ; .s3_end (.p_s3 unlocks again per mode set)
    out dx, al
    inc dx
    in al, dx
    mov ah, al
    mov al, 0x38
    push ax
    dec dx
    mov al, 0x39
    out dx, al
    inc dx
    in al, dx
    mov ah, al
    mov al, 0x39
    push ax
    dec dx
    mov ax, 0x4838
    out dx, ax
    mov ax, 0xA539
    out dx, ax
    mov al, 0x36
    out dx, al
    inc dx
    in al, dx
    mov bl, al                  ; CR36
    cmp byte [vx_sub], 0
    jne .s3_hi
    mov ax, 16                  ; 911/924: bit 5 = 0 -> 1MB, 1 -> 512KB
    test bl, 0x20
    jz .s3_vset
    mov ax, 8
    jmp short .s3_vset
.s3_hi:
    mov word [vx_bkw], vx_s3w
    cmp byte [vx_sub], 2
    jne .s3_hm
    mov word [vx_bkw], vx_s3_6aw
.s3_hm:
    mov al, bl
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1                   ; (CR36 >> 5) & 7
    mov bx, vx_s3_vram
    xlat
    xor ah, ah
.s3_vset:
    mov [vx_vmem], ax
    cmp byte [vx_vbe10], 0      ; walk VBE 1.0/1.1 mode list copied into vx_list
    je .s3_end
    mov si, vx_list
.s3_loop:
    lodsw
    cmp ax, 0xFFFF
    je .s3_end
    mov cx, ax
    push si
    push cx
    mov ax, VBE_MINFO
    mov di, vx_minfo
    call vx_int10
    pop cx
    cmp ax, VBE_OK
    jne .s3_next
    test byte [vx_minfo+MI_ATTR], 0x01  ; supported?
    jz .s3_next
    ; Match standard & Orchid S3 mode numbers in vx_s3_mtab
    mov si, vx_s3_mtab
.s3_mt:
    mov ax, [si]
    or ax, ax
    jz .s3_next
    cmp ax, cx
    je .s3_mhit
    add si, 7
    jmp short .s3_mt
.s3_mhit:
    mov bx, [si+2]              ; X
    mov dx, [si+4]              ; Y
    mov cl, [si+6]              ; bpp
    mov di, [vx_minfo+MI_BPSL]  ; the BIOS's pitch (VBE 1.0 has it, at 10h),
    cmp di, VX_BPSLMAX          ; with vx_offer's two checks
    ja .s3_next
    mov si, bx
    cmp cl, 8
    je .s3_row
    add si, si                  ; SI = the bytes a row needs
.s3_row:
    cmp di, si
    jb .s3_next
    mov si, di
    call vx_addpitch
.s3_next:
    pop si
    jmp short .s3_loop
.s3_end:
    mov dx, [vx_crtp]           ; CR39, CR38 and the index as found
    pop ax
    out dx, ax
    pop ax
    out dx, ax
    pop ax
    out dx, al
    ret

; --- 4. Tseng ET3000 / ET4000AX (ISA & MCA) / ET4000W32i VLB (no VBE) --------
vx_sa_tseng:
    cmp byte [vx_sub], 0
    jne .ts4
    ; ET3000AX: 512KB, modes 2Eh (640x480x8) and 30h (800x600x8)
    mov word [vx_bkw], vx_et3w
    mov word [vx_chipname], vx_nm_et3
    mov word [vx_vmem], 8       ; 512KB
    mov ax, 0x002E
    mov bx, 640
    mov dx, 480
    mov cl, 8
    call vx_addmode
    mov ax, 0x0030
    mov bx, 800
    mov dx, 600
    jmp vx_addmode
.ts4:
    mov word [vx_bkw], vx_et4w
    mov word [vx_chipname], vx_nm_et4
    ; Read CR37 (and CR32 on W32) for VRAM
    mov dx, [vx_crtp]
    mov al, 0x37
    out dx, al
    inc dx
    in al, dx
    mov bl, al                  ; BL = CR37
    cmp byte [vx_sub], 2
    jne .ts4_axm
    mov word [vx_bkw], vx_etw
    mov word [vx_chipname], vx_nm_w32
    dec dx
    mov al, 0x32
    out dx, al
    inc dx
    in al, dx
    mov bh, al                  ; BH = CR32
    mov cl, 4
    test bl, 0x08
    jz .tsw_n
    mov cl, 2
.tsw_n:
    test bl, 0x01
    jz .tsw_i
    inc cl
.tsw_i:
    cmp cl, 5
    je .tsw_sh
    test bh, 0x80
    jz .tsw_sh
    inc cl
.tsw_sh:
    mov ax, 2
    shl ax, cl                  ; 64KB units
    jmp short .ts4_vset
.ts4_axm:
    mov ax, 4                   ; 256KB
    test bl, 0x08
    jz .ts4_vset
    and bl, 0x03
    cmp bl, 2
    jb .ts4_vset
    mov ax, 8                   ; 512KB
    je .ts4_vset
    mov ax, 16                  ; 1MB
.ts4_vset:
    mov [vx_vmem], ax
    ; 8bpp modes: 2Fh (640x400), 2Eh (640x480), 30h (800x600), 38h (1024x768)
    mov ax, 0x002F
    mov bx, 640
    mov dx, 400
    mov cl, 8
    call vx_addmode
    mov ax, 0x002E
    mov dx, 480
    call vx_addmode
    mov ax, 0x0030
    mov bx, 800
    mov dx, 600
    call vx_addmode
    mov ax, 0x0038
    mov bx, 1024
    mov dx, 768
    call vx_addmode
    ; Query Tseng HiColor DAC BIOS extension (AX=10F1h -> AX=0010h, BL!=0)
    mov ax, 0x10F1
    xor bx, bx
    call vx_int10
    cmp ax, 0x0010
    jne .ts4_end
    or bl, bl
    jz .ts4_end
    ; 15bpp modes via AX=10F0h
    mov ax, (VX_M_TSENG15 << 8) | 0x2F
    mov bx, 640
    mov dx, 400
    mov cl, 15
    call vx_addmode
    mov ax, (VX_M_TSENG15 << 8) | 0x2E
    mov dx, 480
    call vx_addmode
    mov ax, (VX_M_TSENG15 << 8) | 0x30
    mov bx, 800
    mov dx, 600
    call vx_addmode
    mov ax, (VX_M_TSENG15 << 8) | 0x38
    mov bx, 1024
    mov dx, 768
    call vx_addmode
    ; Check 16bpp support via AX=10F2h BL=00h -> AX=0010h
    mov ax, 0x10F2
    xor bx, bx
    call vx_int10
    cmp ax, 0x0010
    jne .ts4_end
    mov ax, (VX_M_TSENG16 << 8) | 0x2F
    mov bx, 640
    mov dx, 400
    mov cl, 16
    call vx_addmode
    mov ax, (VX_M_TSENG16 << 8) | 0x2E
    mov dx, 480
    call vx_addmode
    mov ax, (VX_M_TSENG16 << 8) | 0x30
    mov bx, 800
    mov dx, 600
    call vx_addmode
    mov ax, (VX_M_TSENG16 << 8) | 0x38
    mov bx, 1024
    mov dx, 768
    call vx_addmode
.ts4_end:
    ret

; --- 6. Paradise / WD90Cxx (PVGA1A, WD90C11, WD90C30, WD90C31) ---------------
vx_sa_paradise:
    mov word [vx_bkw], vx_wdw
    mov al, [vx_sub]
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov ax, [vx_wd_names+bx]
    mov [vx_chipname], ax
    ; VRAM from GDC[0Bh] bits 7:6 (PR5 unlocked)
    mov dx, VX_GDC_IX
    mov ax, 0x050F
    out dx, ax
    mov al, 0x0B
    out dx, al
    inc dx
    in al, dx
    and al, 0xC0
    mov bx, 4                   ; 256KB
    cmp al, 0x80
    jb .wd_vset
    mov bx, 8                   ; 512KB
    je .wd_vset
    mov bx, 16                  ; 1MB
.wd_vset:
    mov [vx_vmem], bx
    mov ax, 0x005E              ; 640x400x8
    mov bx, 640
    mov dx, 400
    mov cl, 8
    call vx_addmode
    mov ax, 0x005F              ; 640x480x8
    mov dx, 480
    call vx_addmode
    cmp byte [vx_sub], 0        ; PVGA1A ROM stops at 640x480x8
    je .wd_end
    mov ax, 0x005C              ; 800x600x8 (WD90C11+)
    mov bx, 800
    mov dx, 600
    call vx_addmode
    cmp byte [vx_sub], 2        ; WD90C11 stops at 800x600x8
    jb .wd_end
    mov ax, 0x0060              ; 1024x768x8 (WD90C30/31, 1MB)
    mov bx, 1024
    mov dx, 768
    call vx_addmode
    ; HiColor on WD90C30 / WD90C31 (SC11487 -> 15 & 16bpp; SpeedStar 24X -> 15bpp)
    call vx_dac_probe
    jc .wd_end
    mov ax, 0x0062              ; 640x480x15
    mov bx, 640
    mov dx, 480
    mov cl, 15
    call vx_addmode
    mov ax, 0x0063              ; 800x600x15
    mov bx, 800
    mov dx, 600
    call vx_addmode
    ; Offer 16bpp via SC11487 3C6h=C0h (standard WD90C30/31 ROM; skip SpeedStar)
    push es
    mov ax, 0xC000
    mov es, ax
    cmp word [es:0x0078], 'Sp'  ; rough check; SpeedStar has Diamond string
    pop es
    je .wd_end
    mov ax, (VX_M_WD16 << 8) | 0x62 ; 640x480x16
    mov bx, 640
    mov dx, 480
    mov cl, 16
    call vx_addmode
    mov ax, (VX_M_WD16 << 8) | 0x63 ; 800x600x16
    mov bx, 800
    mov dx, 600
    call vx_addmode
.wd_end:
    ret

; --- 7. Oak OTI-067 / OTI-077 (OTI-037C has no 8bpp SVGA modes -> refused) ---
vx_sa_oak:
    cmp byte [vx_sub], 0        ; OTI-037C: 256KB, 4bpp only -> refuse
    je .oak_end
    mov word [vx_bkw], vx_oakw
    mov word [vx_chipname], vx_nm_oti67
    mov dx, 0x03DE
    mov al, 0x0D
    out dx, al
    inc dx
    in al, dx
    mov bl, al
    cmp byte [vx_sub], 2
    je .oak77
    ; OTI-067: bit 7 = 512KB
    mov ax, 4
    test bl, 0x80
    jz .oak_vset
    mov ax, 8
    jmp short .oak_vset
.oak77:
    mov word [vx_chipname], vx_nm_oti77
    and bl, 0xC0
    mov ax, 4                   ; 00 = 256KB
    jz .oak_vset
    mov ax, 8                   ; 80 = 512KB
    cmp bl, 0x80
    je .oak_vset
    mov ax, 16                  ; 40 or C0 = 1MB
.oak_vset:
    mov [vx_vmem], ax
    mov ax, 0x0053              ; 640x480x8 (512KB+)
    mov bx, 640
    mov dx, 480
    mov cl, 8
    call vx_addmode
    mov ax, 0x0054              ; 800x600x8 (512KB+)
    mov bx, 800
    mov dx, 600
    call vx_addmode
    cmp byte [vx_sub], 2        ; OTI-077 adds 1024x768x8 and SC11487 HiColor
    jne .oak_end
    mov ax, 0x0059              ; 1024x768x8 (1MB)
    mov bx, 1024
    mov dx, 768
    call vx_addmode
    call vx_dac_probe
    jc .oak_end
    mov ax, (VX_M_OAK15 << 8) | 0x5B ; 640x400x15
    mov bx, 640
    mov dx, 400
    mov cl, 15
    call vx_addmode
    mov ax, (VX_M_OAK16 << 8) | 0x5B ; 640x400x16
    mov cl, 16
    call vx_addmode
    mov ax, (VX_M_OAK15 << 8) | 0x5C ; 640x480x15 (1MB)
    mov dx, 480
    mov cl, 15
    call vx_addmode
    mov ax, (VX_M_OAK16 << 8) | 0x5C ; 640x480x16 (1MB)
    mov cl, 16
    call vx_addmode
.oak_end:
    ret

; --- 8. ATI 18800 / VGA Edge / 28800 / Mach8 / Mach32 (ISA, VLB, MCA) --------
vx_sa_ati:
    mov word [vx_bkw], vx_atiw
    mov al, [vx_sub]
    cmp al, 0
    je .ati18
    cmp al, 2
    je .ati32
    ; 28800 / Mach8: VRAM from [vx_atiport]:B0h bits 4:3
    mov word [vx_chipname], vx_nm_ati28
    mov dx, [vx_atiport]
    mov al, 0xB0
    out dx, al
    inc dx
    in al, dx
    and al, 0x18
    mov bx, 4                   ; 00 = 256KB
    cmp al, 0x10
    jne .a28_1m
    mov bx, 8                   ; 10 = 512KB
.a28_1m:
    cmp al, 0x08
    jne .ati_vset
    mov bx, 16                  ; 08 = 1MB
    jmp short .ati_vset
.ati18:
    mov word [vx_chipname], vx_nm_ati18
    ; 18800: BBh bit 5 = 512KB (fallback check: VGA Edge 16 & Wonder V3)
    mov dx, [vx_atiport]
    mov al, 0xBB
    out dx, al
    inc dx
    in al, dx
    mov bx, 4                   ; 256KB
    test al, 0x20
    jz .ati_vset
    mov bx, 8                   ; 512KB
    jmp short .ati_vset
.ati32:
    mov word [vx_bkw], vx_ati32w
    mov word [vx_chipname], vx_nm_ati32
    mov dx, 0x36EE              ; MISC_OPTIONS bits 3:2
    in al, dx
    shr al, 1
    shr al, 1
    and al, 0x03
    mov cl, al
    mov bx, 8                   ; 0=512K, 1=1M, 2=2M, 3=4M
    shl bx, cl
.ati_vset:
    mov [vx_vmem], bx
    mov ax, 0x0061              ; 640x400x8 (256KB+)
    mov bx, 640
    mov dx, 400
    mov cl, 8
    call .ati_add
    mov ax, 0x0062              ; 640x480x8 (512KB+)
    mov dx, 480
    call .ati_add
    mov ax, 0x0063              ; 800x600x8 (512KB+)
    mov bx, 800
    mov dx, 600
    call .ati_add
    cmp byte [vx_sub], 0        ; 18800 stops at 800x600x8
    je .ati_end
    mov ax, 0x0064              ; 1024x768x8 (28800/Mach32, 1MB+)
    mov bx, 1024
    mov dx, 768
    call .ati_add
    ; HiColor 15bpp on 28800 Wonder XL / XL Plus (SC1148x DAC)
    cmp byte [vx_sub], 1
    jne .ati_end
    call vx_dac_probe
    jc .ati_end
    mov ax, 0x0072              ; 640x480x15
    mov bx, 640
    mov dx, 480
    mov cl, 15
    call .ati_add
    mov ax, 0x0073              ; 800x600x15
    mov bx, 800
    mov dx, 600
    call .ati_add
.ati_end:
    ret
; Query ATI BIOS mode support (INT 10h AH=12h AL=mode BX=5506h BP=FFFFh):
; returns BP != FFFFh when the mode is allowed by BIOS, VRAM and EEPROM.
.ati_add:
    push ax
    push bx
    push cx
    push dx
    push es
    push bp
    mov ah, 0x12
    mov bx, 0x5506
    mov bp, 0xFFFF
    mov [vx_rbp], bp            ; (no hop, no copy: refused)
    call vx_int10               ; on our own stack; it keeps BP, so the
    mov si, [vx_rbp]            ; BIOS's answer is the copy its hop took
    pop bp
    pop es
    pop dx
    pop cx
    pop bx
    pop ax
    cmp si, 0xFFFF
    je .ati_skip
    jmp vx_addmode
.ati_skip:
    ret

; --- 9. Video 7 / Headland HT2xx (ISA, VLB, MCA) -----------------------------
vx_sa_v7:
    mov word [vx_bkw], vx_v7w
    mov word [vx_chipname], vx_nm_v7
    cmp byte [vx_sub], 2
    jb .v7_mem
    mov word [vx_chipname], vx_nm_ht216
.v7_mem:
    mov ax, 0x6F07              ; BIOS VRAM query: AH bits 6:0 = 256KB blocks
    xor bx, bx
    call vx_int10
    and ah, 0x7F
    jnz .v7_m
    mov ah, 2                   ; fallback 512KB (2 x 256KB)
.v7_m:
    mov al, ah
    xor ah, ah
    shl ax, 1                   ; convert 256KB units -> 64KB units (* 4)
    shl ax, 1
    mov [vx_vmem], ax
    mov ax, (VX_M_V7 << 8) | 0x66 ; 640x400x8
    mov bx, 640
    mov dx, 400
    mov cl, 8
    call vx_addmode
    mov ax, (VX_M_V7 << 8) | 0x67 ; 640x480x8
    mov dx, 480
    call vx_addmode
    cmp byte [vx_sub], 0        ; GC205 / HT208 (1024i) stops at 640x480x8
    je .v7_end
    mov ax, (VX_M_V7 << 8) | 0x69 ; 800x600x8 (HT209/VRAM II, HT216)
    mov bx, 800
    mov dx, 600
    call vx_addmode
    mov ax, (VX_M_V7 << 8) | 0x6A ; 1024x768x8 (1MB+)
    mov bx, 1024
    mov dx, 768
    call vx_addmode
    ; 640x480x15 on SC1148x cards (Radius MCA, HT216 ISA)
    call vx_dac_probe
    jc .v7_end
    mov ax, (VX_M_V7 << 8) | 0x70 ; 640x480x15
    mov bx, 640
    mov dx, 480
    mov cl, 15
    call vx_addmode
.v7_end:
    ret

; --- 10. Realtek RTG3105 / RTG3106 (ISA) -------------------------------------
vx_sa_realtek:
    mov word [vx_bkw], vx_rtw
    mov word [vx_chipname], vx_nm_rt05
    cmp byte [vx_sub], 0
    je .rt_mem
    mov word [vx_chipname], vx_nm_rt06
.rt_mem:
    mov dx, [vx_crtp]
    mov al, 0x1E
    out dx, al
    inc dx
    in al, dx
    and al, 0x03
    mov cl, al
    mov ax, 4                   ; 0=256K, 1=512K, 2=1M
    shl ax, cl
    mov [vx_vmem], ax
    mov ax, 0x0025              ; 640x400x8
    mov bx, 640
    mov dx, 400
    mov cl, 8
    call vx_addmode
    mov ax, 0x0026              ; 640x480x8
    mov dx, 480
    call vx_addmode
    mov ax, 0x0027              ; 800x600x8
    mov bx, 800
    mov dx, 600
    call vx_addmode
    cmp byte [vx_sub], 1        ; RTG3106 adds 1024x768x8
    jne .rt_end
    mov ax, 0x0028              ; 1024x768x8 (1MB)
    mov bx, 1024
    mov dx, 768
    call vx_addmode
.rt_end:
    ret

; --- Attach-only dispatch & lookup tables (reclaimed after attach) -----------
vx_svga_jt:
    dw vx_sa_cirrus             ; 1 = Cirrus GD54xx
    dw vx_sa_trident            ; 2 = Trident TVGA/TGUI
    dw vx_sa_s3                 ; 3 = S3 86C911..Vision968
    dw vx_sa_tseng              ; 4 = Tseng ET3000/4000/W32
    dw vx_svga_attach.done      ; 5 = ATI Mach64 (VBE only)
    dw vx_sa_paradise           ; 6 = Paradise / WD90Cxx
    dw vx_sa_oak                ; 7 = Oak OTI-067 / OTI-077
    dw vx_sa_ati                ; 8 = ATI 18800/28800/Mach8/Mach32
    dw vx_sa_v7                 ; 9 = Video 7 / Headland HT2xx
    dw vx_sa_realtek            ; 10 = Realtek RTG3105/3106

vx_tv_vram: db 4, 8, 12, 16, 16, 16, 16, 32
vx_s3_vram: db 64, 64, 64, 128, 32, 32, 16, 8
vx_wd_names: dw vx_nm_pvga, vx_nm_wd11, vx_nm_wd30, vx_nm_wd31

; S3 VBE 1.0/1.1 mode map: dw mode, dw X, dw Y, db bpp (0 terminates)
vx_s3_mtab:
    dw 0x0100,  640, 400
    db 8
    dw 0x0101,  640, 480
    db 8
    dw 0x0103,  800, 600
    db 8
    dw 0x0105, 1024, 768
    db 8
    dw 0x0205, 1024, 768        ; Orchid Fahrenheit 1280 / 86C911
    db 8
    dw 0x0110,  640, 480
    db 15
    dw 0x0301,  640, 480        ; Orchid 86C911 15bpp
    db 15
    dw 0x0111,  640, 480
    db 16
    dw 0x0113,  800, 600
    db 15
    dw 0x0114,  800, 600
    db 16
    dw 0x0116, 1024, 768
    db 15
    dw 0x0117, 1024, 768
    db 16
    dw 0
