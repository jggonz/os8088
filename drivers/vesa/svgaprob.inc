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
; vx_ident - identify SVGA chip across all 9 families (+ Mach64GX on PKG_MEGA)
;            non-destructively in real mode, restoring every touched register.
; out: [vx_chip] = VX_CH_* (0 = unknown/plain VGA), [vx_sub] = sub-chip ID,
;      [vx_crtp] = 3D4h/3B4h, [vx_atiport] = ATI ext port (when ATI).
; clobbers: ax, bx, cx, dx, si, di, bp (preserves ES = DS)
; -----------------------------------------------------------------------------
vx_ident:
    call vx_get_crtp
    xor bp, bp                  ; BP = sub << 8 | chip, the answer so far:
                                ; [vx_chip] and [vx_sub] get it as one word
                                ; on the way out (they are adjacent)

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
    mov bh, bl                  ; sub = CR27 & FCh
    mov bl, VX_CH_CIRRUS
    mov bp, bx
.not_cl:
    mov dx, VX_SR_IX + 1
    mov al, cl
    out dx, al
    dec dx
    mov al, ch
    out dx, al
    or bp, bp
    jnz .ati_x                  ; (-> .done_j, in two short hops)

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
    ; Validate chip revision char at C000:0043: '1'/'2' 18800 (sub 0),
    ; '4'/'5' 28800 / Mach8 (1), 'a'/'b' Mach32 (2) - each pair a window
    ; of two, tested modulo 256
    mov al, [es:0x0043]
    mov bh, 0
    sub al, '1'
    cmp al, 2
    jb .ati_ok
    inc bh
    sub al, '4' - '1'
    cmp al, 2
    jb .ati_ok
    inc bh
    sub al, 'a' - '4'
    cmp al, 2
    jae .not_ati
.ati_ok:
    mov ax, [es:0x0010]         ; extended register port (validate; Olivetti
    cmp ax, 0x01EC              ; MCA has "DE"): 1CEh, 1ECh or 2ECh, else
    je .ati_p                   ; 1CEh
    cmp ax, 0x02EC
    je .ati_p
    mov ax, 0x01CE
.ati_p:
    mov [vx_atiport], ax
    mov bl, VX_CH_ATI
    mov bp, bx
.not_ati:
    pop es
    or bp, bp
.ati_x:
    jnz .done_j

    ; --- 3. Video 7 / Headland HT2xx (INT 10h AX=6F00h -> BX='V7' + SR06=EA) -
    mov ax, 0x6F00
    xor bx, bx
    call vx_int10
    cmp bx, 0x5637              ; 'V7'
    jne .try_s3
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
    mov bp, VX_CH_V7            ; GC205 / HT208 (1024i): up to 640x480x8
    cmp bx, 0x7152
    jb .v7_rst
    mov bp, 0x100 | VX_CH_V7    ; HT209 / VRAM II / Radius MCA: up to 1024x768x8
    cmp bh, 0x77
    jb .v7_rst
    mov bp, 0x200 | VX_CH_V7    ; HT216 / HT216-32: up to 1024x768x8
.v7_rst:
    dec dx                      ; 3C4h (both ways here are at 3C5h)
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
    or bp, bp
    jz .try_s3
.done_j:
    mov [vx_chip], bp           ; [vx_chip] and [vx_sub]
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
    xchg ax, di                 ; DI = CR2D (in its low byte)
    dec dx
    ; Lock test: CR35 bits 3..0 take writes with CR38 = 48h and not with 00h
    ; (a VGA whose CRTC aliases 38h/30h/35h onto its own takes them both)
    call .s3_t35
    jne .s3_nolk
    mov ax, 0x0038
    out dx, ax
    call .s3_t35
    jne .s3_lkok
.s3_nolk:
    xor bl, bl                  ; no S3 lock: CR30 names no S3
.s3_lkok:
    ; Restore CR39, CR38, CR index
    mov al, 0x39
    mov ah, bh
    out dx, ax
    mov al, 0x38
    mov ah, cl
    out dx, ax
    mov al, ch
    out dx, al
    xchg ax, di                 ; AL = CR2D, BL = CR30
    ; Classify S3 CR30
    mov bp, VX_CH_S3            ; sub 0: 86C911 / 86C924
    cmp bl, 0x81
    je .done_j
    cmp bl, 0x82
    je .done_j
    mov bp, 0x100 | VX_CH_S3    ; sub 1: 86C928 / 801 / 805 / 928PCI
    cmp bl, 0x90
    jb .not_s3
    cmp bl, 0xB0
    jbe .done_j
    mov bp, 0x200 | VX_CH_S3    ; sub 2: Vision864 (C0/C1), 964 (D0),
    cmp bl, 0xC0                ; 868/968/Trio (E1 with CR2D = 88h or 89h)
    je .done_j
    cmp bl, 0xC1
    je .done_j
    cmp bl, 0xD0
    je .done_j
    cmp bl, 0xE1
    jne .not_s3
    and al, 0xFE                ; CR2D 88h or 89h
    cmp al, 0x88
    je .done_j
.not_s3:
    xor bp, bp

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
    call .wd_id                 ; Paradise/WD: which one (BP)
.wd_rst:
    mov dx, VX_GDC_IX
    mov al, 0x0F
    mov ah, cl
    out dx, ax
    mov al, ch
    out dx, al
    or bp, bp
    jnz .oak_x                  ; (-> .ret_ok, in two short hops)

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
    mov al, bl
    mov cl, 5
    shr al, cl                  ; top 3 bits: 7 (echo)=037C, 2/4=067, 5=077
    mov bp, VX_CH_OAK           ; sub 0: OTI-037C
    cmp al, 2
    je .oak67
    cmp al, 4
    je .oak67
    cmp al, 5
    jne .oak_rst
    mov bp, 0x200 | VX_CH_OAK   ; OTI-077
    jmp short .oak_rst
.oak67:
    mov bp, 0x100 | VX_CH_OAK   ; OTI-067
.oak_rst:
    mov dx, 0x03DE
    mov al, ch
    out dx, al
    or bp, bp
.oak_x:
    jnz .ret_ok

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
    mov bp, VX_CH_TRIDENT       ; < 33h: SR0E banking (8900B/C, 9000B)
    cmp bl, 0x33
    jb .ret_ok
    mov bp, 0x100 | VX_CH_TRIDENT ; >= 33h: 3D8h port (8900CL/D, TGUI)
.ret_ok:
    mov [vx_chip], bp           ; [vx_chip] and [vx_sub]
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
    inc dx                      ; 3D6h (read bank)
    inc dx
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
    mov bp, VX_CH_REALTEK       ; sub 0: RTG3105
    cmp bl, 0x80
    jne .ret_ok
    mov bp, 0x100 | VX_CH_REALTEK ; RTG3106
    jmp short .ret_ok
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
    mov al, 0x11
    out dx, al
    in al, dx
    and al, 0x11
    xor al, 0x11
    mov bh, al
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
    mov bp, 0x200 | VX_CH_TSENG ; ET4000/W32 / i / p
    jmp short .ts_lock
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
    mov bp, 0x100 | VX_CH_TSENG ; ET4000AX (ISA / MCA)
    or bh, bh
    jz .ts_lock
    ; Verify ET3000 via Attr 16h R/W so stray 3CDh cannot false-positive
    pushf
    cli                         ; one flip-flop: no ISR between index and data
    call .ts_at16
    inc dx
    in al, dx
    mov cl, al                  ; saved Attr 16h
    call .ts_at16
    mov al, 0x10
    out dx, al
    call .ts_at16
    inc dx
    in al, dx
    and al, 0x10
    mov bh, al                  ; must be 10h
    call .ts_at16
    mov al, cl
    out dx, al                  ; restore Attr 16h
    popf
    mov bp, VX_CH_TSENG         ; ET3000 (sub 0)
    cmp bh, 0x10
    je .ts_lock
    xor bp, bp                  ; not ET3000
.ts_lock:
    mov dx, 0x03BF              ; 3BFh as the kernel keeps it: 01h, the
    mov al, 0x01                ; Hercules' page 1 off B8000h (vidsel.inc)
    out dx, al
%ifdef PKG_MEGA
    jmp short .out
.not_ts:
    ; --- 10. ATI Mach64GX (VBE direct bank on kern_mega, SPEC.md 120.20) -----
    mov dx, 0x6EEC
    in al, dx
    cmp al, 0xD7
    jne .out
    mov bp, VX_CH_MACH64
%else
.not_ts:
%endif
.out:
    mov [vx_chip], bp           ; [vx_chip] and [vx_sub]
    ret

.wd_id:                         ; Matched Paradise/WD! Distinguish PVGA1A vs
                                ; WD90C11 / 30 / 31 via CR31..37 (BP)
    mov bp, VX_CH_PARADISE      ; sub 0: PVGA1A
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
    mov ax, 0x100 | VX_CH_PARADISE
    cmp bx, '11'                ; sub 1: WD90C11
    je .wd_sub
    inc ah
    cmp bx, '30'                ; sub 2: WD90C30 (little-endian: BL='3')
    je .wd_sub
    inc ah
    cmp bx, '31'                ; sub 3: WD90C31
    jne .wd_cpop
.wd_sub:
    mov bp, ax
.wd_cpop:
    dec dx                      ; (the CRTC index port: every way here is at
    pop ax                      ; its data port) - saved CR29
    mov ah, al
    mov al, 0x29
    out dx, ax
    pop ax                      ; saved CRTC index
    out dx, al
    ret

.ts_at16:                       ; the Attr flip-flop reset (3DAh/3BAh read),
    mov dx, [vx_crtp]           ; then 3C0h = 36h: index 16h, display on.
    add dx, 6                   ; Out: DX = 3C0h
    in al, dx
    mov dx, 0x03C0
    mov al, 0x36
    out dx, al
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
    cmp bh, 1                   ; CF = 1: the mask read back 0, a plain DAC
    ret                         ; (CF = 0: untouched -> HiColor RAMDAC!)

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
    mov si, vx_rgb16            ; the three fields' sizes and positions
    cmp cl, 15
    ja .rgb
    mov si, vx_rgb15
    je .rgb
    mov si, vx_rgb8             ; (none)
.rgb:
    movsw
    movsw
    movsw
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
    jz .done                    ; (vx_ident names 1..10 or nothing)
%ifdef PKG_MEGA
    cmp al, VX_CH_MACH64        ; (the Mach64 is the arm's, and VBE's)
    je .done
%endif
    mov word [vx_vver], 0       ; AX=0 in VXV_INFO(0FFh) -> native SVGA
    mov byte [vx_native], 1
    cbw                         ; (AL is 1..10)
    xchg ax, bx                 ; BX = the chip
    mov al, [bx+vx_varix-1]     ; its first vx_vartab row, and the row of
    cmp bl, VX_CH_CIRRUS        ; its sub (Cirrus has one, its sub being
    je .var                     ; CR27)
    add al, [vx_sub]
.var:
    cbw
    xchg ax, si
    mov al, [si+vx_varnm]       ; the chip name, an offset from the first
    mov ah, 0
    add ax, vx_nm_cirrus
    mov [vx_chipname], ax
    shl si, 1
    mov ax, [si+vx_varbk]       ; ...and the bank writer
    mov [vx_bkw], ax
    shl bx, 1
    jmp [vx_svga_jt+bx-2]
.done:
    ret

; vx_vxl - [vx_vmem] = the byte at BX + AL (AL a register field). Clobbers AX
vx_vxl:
    xlat
    mov ah, 0
    mov [vx_vmem], ax
    ret

; --- 1. Cirrus GD54xx (GD5402 VBE 1.1 or non-VBE GD542x) --------------------
vx_sa_cirrus:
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
    mov bx, 64                  ; 98h: 4MB
    cmp al, 0x98
    je .cl_mset
    mov bl, 4                   ; 80h, 88h, 90h: 256KB
    test al, 0x80
    jnz .cl_mset
    mov cl, 3                   ; 00h, 08h, 10h, 18h: 256KB << bits 4..3 -
    shr al, cl                  ; 256KB, 512KB, 1MB, 2MB
    mov cl, al
    shl bx, cl
.cl_mset:
    mov [vx_vmem], bx
    mov si, vxt_cl8
    call vx_addtab
    cmp byte [vx_sub], 0x8C     ; GD5420 and older: no 15/16bpp
    jb .cl_end
    jmp vx_addtab               ; (SI = vxt_cl16, the run after)
.cl_end:
    ret

; --- 2. Trident TVGA / TGUI (non-VBE ROMs: tvga8900b, nec_sv9000, etc.) ------
vx_sa_trident:
    mov dx, [vx_crtp]
    mov al, 0x1F
    out dx, al
    inc dx
    in al, dx
    and al, 0x07
    mov bx, vx_tv_vram
    call vx_vxl
    mov si, vxt_tv8
    call vx_addtab
    cmp byte [vx_sub], 0        ; 8900B/9000B: stop at 800x600x8 (62h needs strap)
    je .tv_end
    call vx_addtab              ; vxt_tv1k
    call vx_dac_probe           ; (keeps SI)
    jc .tv_end
    jmp vx_addtab               ; vxt_tv16
.tv_end:
    ret

; --- 3. S3 86C911..Vision968 (VBE 1.0/1.1 mode list, direct CR35/51/6A bank) -
vx_sa_s3:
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
    in al, dx                   ; CR36
    mov cl, 5
    shr al, cl                  ; (CR36 >> 5) & 7
    mov bx, vx_s3_vram
    cmp byte [vx_sub], 0
    jne .s3_hi
    and al, 1                   ; 911/924: bit 5 = 0 -> 1MB, 1 -> 512KB
    mov bx, vx_vr_c + 1
.s3_hi:
    call vx_vxl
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
    add si, 3
    jmp short .s3_mt
.s3_mhit:
    mov bl, [si+2]              ; BX = X, DX = Y, CL = bpp (AX kept)
    call vx_gdec.geo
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
    mov word [vx_vmem], 8       ; 512KB
    mov si, vxt_et3
    jmp vx_addtab
.ts4:
    ; Read CR37 (and CR32 on W32) for VRAM
    mov dx, [vx_crtp]
    mov al, 0x37
    out dx, al
    inc dx
    in al, dx
    mov bl, al                  ; BL = CR37
    cmp byte [vx_sub], 2
    jne .ts4_axm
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
    mov al, bl                  ; CR37: bit 3 clear 256KB, else bits 1:0 -
    and al, 3                   ; 0/1 256KB, 2 512KB, 3 1MB
    test bl, 0x08
    jnz .ts4_ax
    mov al, 0
.ts4_ax:
    mov bx, vx_vr_b
    call vx_vxl
    jmp short .ts4_go
.ts4_vset:
    mov [vx_vmem], ax
.ts4_go:
    ; 8bpp modes: 2Fh (640x400), 2Eh (640x480), 30h (800x600), 38h (1024x768)
    mov si, vxt_et4
    call vx_addtab
    ; Query Tseng HiColor DAC BIOS extension (AX=10F1h -> AX=0010h, BL!=0)
    mov ax, 0x10F1
    call .ts4_q
    jne .ts4_end
    or bl, bl
    jz .ts4_end
    call vx_addtab              ; vxt_et4h: 15bpp modes via AX=10F0h
    ; Check 16bpp support via AX=10F2h BL=00h -> AX=0010h
    mov ax, 0x10F2
    call .ts4_q
    je vx_addtab_j              ; vxt_et4h16
.ts4_end:
    ret
.ts4_q:                         ; the BIOS's answer to AX, BX = 0: ZF = 1 for
    xor bx, bx                  ; 0010h (SI kept across the BIOS)
    push si
    call vx_int10
    pop si
    cmp ax, 0x0010
    ret

; --- 6. Paradise / WD90Cxx (PVGA1A, WD90C11, WD90C30, WD90C31) ---------------
vx_sa_paradise:
    ; VRAM from GDC[0Bh] bits 7:6 (PR5 unlocked)
    mov dx, VX_GDC_IX
    mov ax, 0x050F
    out dx, ax
    mov al, 0x0B
    out dx, al
    inc dx
    in al, dx
    mov cl, 6                   ; bits 7:6: 00h/40h 256KB, 80h 512KB, C0h 1MB
    shr al, cl
    mov bx, vx_vr_b
    call vx_vxl
    mov si, vxt_wd4
    call vx_addtab
    cmp byte [vx_sub], 0        ; PVGA1A ROM stops at 640x480x8
    je .wd_end
    call vx_addtab              ; vxt_wd8: 800x600x8 (WD90C11+)
    cmp byte [vx_sub], 2        ; WD90C11 stops at 800x600x8
    jb .wd_end
    call vx_addtab              ; vxt_wd1k: 1024x768x8 (WD90C30/31, 1MB)
    ; HiColor on WD90C30 / WD90C31 (SC11487 -> 15 & 16bpp; SpeedStar 24X -> 15bpp)
    call vx_dac_probe
    jc .wd_end
    call vx_addtab              ; vxt_wd15
    ; Offer 16bpp via SC11487 3C6h=C0h (standard WD90C30/31 ROM; skip SpeedStar)
    push es
    mov ax, 0xC000
    mov es, ax
    cmp word [es:0x0078], 'Sp'  ; rough check; SpeedStar has Diamond string
    pop es
    jne vx_addtab_j             ; vxt_wd16
.wd_end:
    ret
vx_addtab_j:                    ; (a short jump's reach of vx_addtab, for the
    jmp vx_addtab               ; builders above and the Oak's)

; --- 7. Oak OTI-067 / OTI-077 (OTI-037C has no 8bpp SVGA modes -> refused) ---
vx_sa_oak:
    cmp byte [vx_sub], 0        ; OTI-037C: 256KB, 4bpp only -> refuse
    je .oak_end
    mov dx, 0x03DE
    mov al, 0x0D
    out dx, al
    inc dx
    in al, dx
    mov cl, 6                   ; OTI-077: bits 7:6, 00h 256KB, 80h 512KB,
    shr al, cl                  ; 40h or C0h 1MB
    mov bx, vx_vr_a
    cmp byte [vx_sub], 2
    je .oak77
    shr al, 1                   ; OTI-067: bit 7 = 512KB
    mov bx, vx_vr_b + 1
.oak77:
    call vx_vxl
    mov si, vxt_oak8
    call vx_addtab
    cmp byte [vx_sub], 2        ; OTI-077 adds 1024x768x8 and SC11487 HiColor
    jne .oak_end
    call vx_addtab              ; vxt_oak1k
    call vx_dac_probe
    jnc vx_addtab_j             ; vxt_oak16
.oak_end:
    ret

; --- 8. ATI 18800 / VGA Edge / 28800 / Mach8 / Mach32 (ISA, VLB, MCA) --------
vx_sa_ati:
    mov al, [vx_sub]
    cmp al, 0
    je .ati18
    cmp al, 2
    je .ati32
    ; 28800 / Mach8: VRAM from [vx_atiport]:B0h bits 4:3
    mov dx, [vx_atiport]
    mov al, 0xB0
    out dx, al
    inc dx
    in al, dx
    mov cl, 3                   ; bits 4:3: 00 256KB, 10 512KB, 08 1MB, 18
    shr al, cl                  ; 256KB
    and al, 3
    mov bx, vx_vr_c
    call vx_vxl
    jmp short .ati_go
.ati18:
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
.ati_go:
    mov word [vx_addfn], .ati_add ; every mode through the BIOS's query
    mov si, vxt_ati8
    call vx_addtab
    cmp byte [vx_sub], 0        ; 18800 stops at 800x600x8
    je .ati_end
    call vx_addtab              ; vxt_ati1k: 28800/Mach32, 1MB+
    ; HiColor 15bpp on 28800 Wonder XL / XL Plus (SC1148x DAC)
    cmp byte [vx_sub], 1
    jne .ati_end
    call vx_dac_probe
    jnc vx_addtab               ; vxt_ati15
.ati_end:
    ret
; Query ATI BIOS mode support (INT 10h AH=12h AL=mode BX=5506h BP=FFFFh):
; returns BP != FFFFh when the mode is allowed by BIOS, VRAM and EEPROM.
.ati_add:                       ; (BP is nobody's here: vx_ident spent it)
    push ax
    push bx
    push cx
    push dx
    push es
    mov ah, 0x12
    mov bx, 0x5506
    mov bp, 0xFFFF
    mov [vx_rbp], bp            ; (no hop, no copy: refused)
    call vx_int10               ; on our own stack; it keeps BP, so the
    mov si, [vx_rbp]            ; BIOS's answer is the copy its hop took
    pop es
    pop dx
    pop cx
    pop bx
    pop ax
    inc si                      ; FFFFh: refused
    jz .ati_skip
    jmp vx_addmode
.ati_skip:
    ret

; --- 9. Video 7 / Headland HT2xx (ISA, VLB, MCA) -----------------------------
vx_sa_v7:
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
    mov si, vxt_v74
    call vx_addtab
    cmp byte [vx_sub], 0        ; GC205 / HT208 (1024i) stops at 640x480x8
    je .v7_end
    call vx_addtab              ; vxt_v78: HT209/VRAM II, HT216
    ; 640x480x15 on SC1148x cards (Radius MCA, HT216 ISA)
    call vx_dac_probe
    jnc vx_addtab               ; vxt_v715
.v7_end:
    ret

; -----------------------------------------------------------------------------
; vx_addtab - (here, among the builders, so that their tail jumps to it are
;             short: the ones further off go through vx_addtab_j) - offer a run of native modes from a table of VXT entries: the
;             mode number (never 0), then the method tag's index (VX_MT) << 4
;             | resolution << 2 | depth index; a 0 byte ends the run. Each
;             goes to [vx_addfn] (vx_addmode, or the ATI's BIOS query in front
;             of it) with AX = VM_MODE, BX = X, DX = Y, CL = bpp: the
;             registers a hand-written `mov ax / mov bx / mov dx / mov cl /
;             call vx_addmode` passed, so the BIOS calls that follow a run
;             see the last entry's BX, DX and CL, and CH is never touched.
; in:  SI = the run. out: BX, DX, CL = the last entry's; SI = the run after
;      (a family's runs follow each other)
; clobbers: ax, bx, cl, dx, si, di
; -----------------------------------------------------------------------------
vx_addtab:
.l: lodsw                       ; AL = the mode, AH = its VXT byte
    push si
    mov bl, ah
    and bl, 0x7F
    call vx_gdec
    call word [vx_addfn]
    pop si
    test byte [si-1], 0x80      ; the run's last?
    jz .l
    ret

; vx_gdec - AL = a mode number, BL = its VXT byte -> AX = VM_MODE (the tag in
;           AH); vx_gdec.geo - BL = the low nibble alone -> BX = X, DX = Y,
;           CL = bpp (8, 15 or 16). Keep CH (and AX: .geo); clobber SI
vx_gdec:
    mov bh, 0
    mov si, bx
    mov cl, 4
    shr bl, cl
    mov ah, [bx+vx_mtag]
    mov bx, si
.geo:
    and bx, 0x0F
    mov si, bx
    and bl, 3
    mov cl, [bx+vx_bppt]
    mov bx, si
    shr bl, 1
    and bl, 6
    mov dx, [bx+vx_ry]
    mov bx, [bx+vx_rx]
    ret

; --- 10. Realtek RTG3105 / RTG3106 (ISA) -------------------------------------
vx_sa_realtek:
    mov dx, [vx_crtp]
    mov al, 0x1E
    out dx, al
    inc dx
    in al, dx
    and al, 0x03                ; 0=256K, 1=512K, 2=1M (3: 2MB, 4 << 3)
    mov bx, vx_vr_b + 1
    call vx_vxl
    mov si, vxt_rt8
    call vx_addtab
    cmp byte [vx_sub], 1        ; RTG3106 adds 1024x768x8
    je vx_addtab                ; vxt_rt1k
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

; --- the native mode runs vx_addtab offers, in each family's order (VXT:
; the VM_MODE word, then bpp << 3 | resolution << 1; a 0 word ends a run, and
; a family's runs follow each other, so SI walks from one into the next) ----
vx_rx:      dw 640, 640, 800, 1024
vx_ry:      dw 400, 480, 600, 768
vx_bppt:    db 8, 15, 16
vx_mtag:    db VX_M_INT10, VX_M_TSENG15, VX_M_TSENG16, VX_M_V7, VX_M_OAK15
            db VX_M_OAK16, VX_M_WD16
; VXG X, Y, bpp - the geometry nibble: resolution << 2 | depth index
%macro VXG 3
  %if %1 == 640 && %2 == 400
    %assign %%r 0
  %elif %1 == 640 && %2 == 480
    %assign %%r 1
  %elif %1 == 800 && %2 == 600
    %assign %%r 2
  %elif %1 == 1024 && %2 == 768
    %assign %%r 3
  %else
    %error "VXG: no such resolution"
  %endif
  %if %3 == 8
    %assign %%d 0
  %elif %3 == 15
    %assign %%d 1
  %elif %3 == 16
    %assign %%d 2
  %else
    %error "VXG: no such depth"
  %endif
  %assign VXG_N (%%r << 2) | %%d
%endmacro
; VXT mode, X, Y, bpp - one vx_addtab entry (mode: VM_MODE, its tag one of
; vx_mtag's)
%macro VXT 4
  VXG %2, %3, %4
  %assign %%t (%1) >> 8
  %if %%t == VX_M_INT10
    %assign %%i 0
  %elif %%t == VX_M_TSENG15
    %assign %%i 1
  %elif %%t == VX_M_TSENG16
    %assign %%i 2
  %elif %%t == VX_M_V7
    %assign %%i 3
  %elif %%t == VX_M_OAK15
    %assign %%i 4
  %elif %%t == VX_M_OAK16
    %assign %%i 5
  %elif %%t == VX_M_WD16
    %assign %%i 6
  %else
    %error "VXT: no such method tag"
  %endif
  %if ((%1) & 0xFF) == 0
    %error "VXT: mode 0 ends a run"
  %endif
    db (%1) & 0xFF, (%%i << 4) | VXG_N | VXT_LAST
%endmacro
VXT_LAST    equ 0
; VXTE - the same, for a run's last entry (bit 7 ends the run)
%macro VXTE 4
  %assign VXT_LAST 0x80
  VXT %1, %2, %3, %4
  %assign VXT_LAST 0
%endmacro
vx_addfn:   dw vx_addmode       ; vx_addtab's per-mode call (ATI's sets it)

vxt_cl8:    VXT 0x005F,  640, 480, 8
            VXT 0x005C,  800, 600, 8
            VXTE 0x0060, 1024, 768, 8    ; 1MB: never a 512KB GD5402
vxt_cl16:   VXT 0x0066,  640, 480, 15
            VXT 0x0064,  640, 480, 16
            VXT 0x0067,  800, 600, 15
            VXT 0x0065,  800, 600, 16
            VXTE 0x0074, 1024, 768, 16   ; 2MB+
vxt_tv8:    VXT 0x005C,  640, 400, 8
            VXT 0x005D,  640, 480, 8
            VXTE 0x005E,  800, 600, 8
vxt_tv1k:   VXTE 0x0062, 1024, 768, 8    ; 8900CL/D, TGUI, 1MB+
vxt_tv16:   VXT 0x0074,  640, 480, 15
            VXT 0x0075,  640, 480, 16
            VXT 0x0076,  800, 600, 15
            VXT 0x0077,  800, 600, 16
            VXT 0x0078, 1024, 768, 15   ; 2MB+
            VXTE 0x0079, 1024, 768, 16   ; 2MB+
vxt_et3:    VXT 0x002E,  640, 480, 8    ; ET3000AX: 512KB
            VXTE 0x0030,  800, 600, 8
vxt_et4:    VXT 0x002F,  640, 400, 8
            VXT 0x002E,  640, 480, 8
            VXT 0x0030,  800, 600, 8
            VXTE 0x0038, 1024, 768, 8
vxt_et4h:   VXT (VX_M_TSENG15 << 8) | 0x2F,  640, 400, 15
            VXT (VX_M_TSENG15 << 8) | 0x2E,  640, 480, 15
            VXT (VX_M_TSENG15 << 8) | 0x30,  800, 600, 15
            VXTE (VX_M_TSENG15 << 8) | 0x38, 1024, 768, 15
vxt_et4h16: VXT (VX_M_TSENG16 << 8) | 0x2F,  640, 400, 16
            VXT (VX_M_TSENG16 << 8) | 0x2E,  640, 480, 16
            VXT (VX_M_TSENG16 << 8) | 0x30,  800, 600, 16
            VXTE (VX_M_TSENG16 << 8) | 0x38, 1024, 768, 16
vxt_wd4:    VXT 0x005E,  640, 400, 8
            VXTE 0x005F,  640, 480, 8
vxt_wd8:    VXTE 0x005C,  800, 600, 8    ; WD90C11+
vxt_wd1k:   VXTE 0x0060, 1024, 768, 8    ; WD90C30/31, 1MB
vxt_wd15:   VXT 0x0062,  640, 480, 15
            VXTE 0x0063,  800, 600, 15
vxt_wd16:   VXT (VX_M_WD16 << 8) | 0x62, 640, 480, 16
            VXTE (VX_M_WD16 << 8) | 0x63, 800, 600, 16
vxt_oak8:   VXT 0x0053,  640, 480, 8    ; 512KB+
            VXTE 0x0054,  800, 600, 8    ; 512KB+
vxt_oak1k:  VXTE 0x0059, 1024, 768, 8    ; 1MB
vxt_oak16:  VXT (VX_M_OAK15 << 8) | 0x5B, 640, 400, 15
            VXT (VX_M_OAK16 << 8) | 0x5B, 640, 400, 16
            VXT (VX_M_OAK15 << 8) | 0x5C, 640, 480, 15  ; 1MB
            VXTE (VX_M_OAK16 << 8) | 0x5C, 640, 480, 16  ; 1MB
vxt_ati8:   VXT 0x0061,  640, 400, 8    ; 256KB+
            VXT 0x0062,  640, 480, 8    ; 512KB+
            VXTE 0x0063,  800, 600, 8    ; 512KB+
vxt_ati1k:  VXTE 0x0064, 1024, 768, 8
vxt_ati15:  VXT 0x0072,  640, 480, 15
            VXTE 0x0073,  800, 600, 15
vxt_v74:    VXT (VX_M_V7 << 8) | 0x66,  640, 400, 8
            VXTE (VX_M_V7 << 8) | 0x67,  640, 480, 8
vxt_v78:    VXT (VX_M_V7 << 8) | 0x69,  800, 600, 8
            VXTE (VX_M_V7 << 8) | 0x6A, 1024, 768, 8     ; 1MB+
vxt_v715:   VXTE (VX_M_V7 << 8) | 0x70,  640, 480, 15
vxt_rt8:    VXT 0x0025,  640, 400, 8
            VXT 0x0026,  640, 480, 8
            VXTE 0x0027,  800, 600, 8
vxt_rt1k:   VXTE 0x0028, 1024, 768, 8    ; 1MB

vx_rgb15:   db 5, 10, 5, 5, 5, 0    ; RGB 5:5:5 -> (5,10), (5,5), (5,0)
vx_rgb16:   db 5, 11, 6, 5, 5, 0    ; RGB 5:6:5 -> (5,11), (6,5), (5,0)
vx_rgb8:    db 0, 0, 0, 0, 0, 0
; VRAM in 64KB units by a register field (vx_vxl): vx_vr_c and vx_vr_b share
; a byte, and each family names the run it reads
vx_vr_a:    db 4, 16, 8, 16         ; OTI-077, bits 7:6
vx_vr_c:    db 4, 16, 8             ; ATI 28800 B0h bits 4:3; +1: S3 911/924 bit 5
vx_vr_b:    db 4, 4, 8, 16, 32      ; WD GDC 0Bh bits 7:6; +1: OTI-067 bit 7,
                                    ; and Realtek CR1E bits 1:0
vx_tv_vram: db 4, 8, 12, 16, 16, 16, 16, 32
vx_s3_vram: db 64, 64, 64, 128, 32, 32, 16, 8
; each family's bank writer and chip name, by sub (vx_svga_attach): vx_varix
; is the family's first row, by chip id - 1; vx_varbk the writer, vx_varnm the
; name as an offset from vx_nm_cirrus (svgabank.inc's names span < 256 bytes).
; Rows: Cirrus (one, whatever CR27 says); Trident 8900B/C/9000B, 8900CL/D and
; TGUI; S3 911/924, 801/805/928, Vision864+; Tseng ET3000, ET4000AX, W32;
; Paradise PVGA1A, WD90C11, C30, C31; Oak OTI-037C (refused: no writer), 067,
; 077; ATI 18800, 28800/Mach8, Mach32; Video 7 GC205/HT208, HT209, HT216;
; Realtek RTG3105, 3106
vx_varix:   db 0, 1, 3, 6, 0, 9, 13, 16, 19, 22
vx_varbk:   dw vx_clw, vx_tsw, vx_tvw, vx_s3_911w, vx_s3w, vx_s3_6aw, vx_et3w, vx_et4w
            dw vx_etw, vx_wdw, vx_wdw, vx_wdw, vx_wdw, 0, vx_oakw, vx_oakw
            dw vx_atiw, vx_atiw, vx_ati32w, vx_v7w, vx_v7w, vx_v7w, vx_rtw, vx_rtw
vx_varnm:   db vx_nm_cirrus-vx_nm_cirrus, vx_nm_tvga-vx_nm_cirrus, vx_nm_tgui-vx_nm_cirrus, vx_nm_s3-vx_nm_cirrus
            db vx_nm_s3-vx_nm_cirrus, vx_nm_s3-vx_nm_cirrus, vx_nm_et3-vx_nm_cirrus, vx_nm_et4-vx_nm_cirrus
            db vx_nm_w32-vx_nm_cirrus, vx_nm_pvga-vx_nm_cirrus, vx_nm_wd11-vx_nm_cirrus, vx_nm_wd30-vx_nm_cirrus
            db vx_nm_wd31-vx_nm_cirrus, 0, vx_nm_oti67-vx_nm_cirrus, vx_nm_oti77-vx_nm_cirrus
            db vx_nm_ati18-vx_nm_cirrus, vx_nm_ati28-vx_nm_cirrus, vx_nm_ati32-vx_nm_cirrus, vx_nm_v7-vx_nm_cirrus
            db vx_nm_v7-vx_nm_cirrus, vx_nm_ht216-vx_nm_cirrus, vx_nm_rt05-vx_nm_cirrus, vx_nm_rt06-vx_nm_cirrus
%if vx_nm_rt06 - vx_nm_cirrus > 255
  %error "vx_varnm's offsets are bytes"
%endif

; S3 VBE 1.0/1.1 mode map: dw mode, db VXG's nibble (a 0 word terminates)
%macro VXS 4
  VXG %2, %3, %4
    dw %1
    db VXG_N
%endmacro
vx_s3_mtab:
    VXS 0x0100,  640, 400, 8
    VXS 0x0101,  640, 480, 8
    VXS 0x0103,  800, 600, 8
    VXS 0x0105, 1024, 768, 8
    VXS 0x0205, 1024, 768, 8    ; Orchid Fahrenheit 1280 / 86C911
    VXS 0x0110,  640, 480, 15
    VXS 0x0301,  640, 480, 15   ; Orchid 86C911 15bpp
    VXS 0x0111,  640, 480, 16
    VXS 0x0113,  800, 600, 15
    VXS 0x0114,  800, 600, 16
    VXS 0x0116, 1024, 768, 15
    VXS 0x0117, 1024, 768, 16
    dw 0
