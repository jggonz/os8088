; =============================================================================
; os8088 - drivers/vesa/svgabank.inc
;
; Resident per-chip bank-switching writers, native SVGA mode-set dispatch,
; post-mode register setup and chip names for SPEC.md 120.28 (non-VBE SVGA
; chips) and SPEC.md 120.20 (kern_mega direct bank registers).
;
; Included by drivers/vesa/vesa.asm right after vx_setwin.
; 8086 code throughout. Every bank writer takes DX = 64KB page (or 4F05h
; window on PKG_MEGA VBE), DS = ours, clobbers AX/BX/DX only, and saves &
; restores any VGA index register it touches (safe under mouse ISR).
; =============================================================================

; --- chip family IDs (1..5 keep SPEC.md 120.20 / tests/megabank.py) ----------
VX_CH_CIRRUS    equ 1           ; Cirrus Logic GD54xx (sub = CR27)
VX_CH_TRIDENT   equ 2           ; Trident TVGA / TGUI (sub 0=SR0E, 1=3D8h)
VX_CH_S3        equ 3           ; S3 86C911..Vision968 (sub 0=911/924, 1=801/805/928, 2=Vision864+)
VX_CH_TSENG     equ 4           ; Tseng ET3000/ET4000/W32 (sub 0=ET3000, 1=ET4000AX, 2=W32)
VX_CH_MACH64    equ 5           ; ATI Mach64GX (PKG_MEGA VBE direct bank)
VX_CH_PARADISE  equ 6           ; Paradise / WD90Cxx (sub 0=PVGA1A, 1=C11, 2=C30, 3=C31)
VX_CH_OAK       equ 7           ; Oak OTI (sub 0=037C, 1=067, 2=077)
VX_CH_ATI       equ 8           ; ATI 18800/28800/Mach8/Mach32 (sub 0=18800, 1=28800/Mach8, 2=Mach32)
VX_CH_V7        equ 9           ; Video 7 / Headland HT2xx (sub 0=HT208/209/GC205, 1=HT216)
VX_CH_REALTEK   equ 10          ; Realtek RTG3105/3106 (sub 0=3105, 1=3106)

; --- native VM_MODE high-byte method tags (when [vx_native] != 0) ------------
VX_M_INT10      equ 0x00        ; int 10h AH=00h AL=mode
VX_M_VBE        equ 0x01        ; 01h..03h: int 10h AX=4F02h BX=VM_MODE (S3 VBE 1.0/1.1)
VX_M_TSENG15    equ 0x10        ; int 10h AX=10F0h BL=AL
VX_M_TSENG16    equ 0x11        ; int 10h AX=10F0h BL=AL, then AX=10F2h BL=02h
VX_M_V7         equ 0x20        ; int 10h AX=6F05h BL=AL
VX_M_OAK15      equ 0x30        ; int 10h AH=00h AL=mode, then SC11487 3C6h <- 80h
VX_M_OAK16      equ 0x31        ; int 10h AH=00h AL=mode, then SC11487 3C6h <- C0h
VX_M_WD16       equ 0x40        ; int 10h AH=00h AL=mode, then SC11487 3C6h <- C0h
%if VX_M_TSENG15 >= VX_M_OAK15 || VX_M_TSENG16 >= VX_M_OAK15 || VX_M_V7 >= VX_M_OAK15 || VX_M_OAK16 <= VX_M_OAK15 || VX_M_WD16 <= VX_M_OAK15
  %error "vx_svga_setmode takes the tags from OAK15 up as the SC11487's"
%endif

; =============================================================================
; PER-CHIP BANK WRITERS (both kern_big and kern_mega)
; in:  DX = bank (64KB page when native, or 4F05h window on PKG_MEGA VBE)
; clobbers: AX, BX, DX (CX, SI, DI, BP, ES kept)
; =============================================================================

; 1. Cirrus Logic GD54xx: GR09 (4KB or 16KB units by [vx_bsh])
vx_clw:
    push cx
    mov cl, [vx_bsh]
    or cl, cl
    jns .l
    neg cl
    shr dx, cl
    jmp short .o
.l: shl dx, cl
.o: mov bl, dl
    pop cx
    mov dx, VX_GDC_IX
    in al, dx
    push ax
    mov ah, bl
    mov al, VX_GR_OFS0
    out dx, ax
    pop ax
    out dx, al
    ret

; 2a. Trident TVGA 8900CL/D, TGUI (GR0F bit 2 set): page port 3D8h (or 3B8h)
vx_tvw:
    mov al, dl
    mov dx, [vx_crtp]
    add dx, 4
    out dx, al
    ret

; 2b. Trident TVGA 8900B/C, 9000B (GR0F bit 2 clear): New-Mode SR0E, bit 1 XOR
vx_tsw:
    mov bl, dl
    mov dx, VX_SR_IX
    in al, dx
    push ax
    mov al, VX_SR_VER
    out dx, al
    inc dx
    in al, dx
    dec dx
    mov al, VX_SR_PAGE
    out dx, al
    inc dx
    in al, dx
    and al, 0xF0
    and bl, 0x0F
    or al, bl
    xor al, 2
    out dx, al
    dec dx
    pop ax
    out dx, al
    ret

; 3a. S3 86C801 / 805 / 928: CR35 low nibble + CR51 bits 3..2 (unlocks every time)
; (keeps exact byte sequence tests/megabank.py patches for --red)
vx_s3w:
    mov bx, dx
    mov dx, [vx_crtp]
    in al, dx
    push ax
    mov ax, 0x4838
    out dx, ax
    mov ax, 0xA539
    out dx, ax
    mov al, VX_S3_BANK
    out dx, al
    inc dx
    in al, dx
    and al, 0xF0
    mov ah, bl
    and ah, 0x0F
    or al, ah
    out dx, al
    dec dx
    mov al, VX_S3_BANKH
    out dx, al
    inc dx
    in al, dx
    and al, 0xF3
    mov ah, bl
    shr ah, 1
    shr ah, 1
    and ah, 0x0C
    or al, ah
    out dx, al
    dec dx
    pop ax
    out dx, al
    ret

; 3b. S3 86C911 / 86C924: CR35 bits 3..0 only (CR50+ ignored on 911/924)
vx_s3_911w:
    mov bx, dx
    mov dx, [vx_crtp]
    in al, dx
    push ax
    mov ax, 0x4838
    out dx, ax
    mov al, VX_S3_BANK
    out dx, al
    inc dx
    in al, dx
    and al, 0xF0
    and bl, 0x0F
    or al, bl
    out dx, al
    dec dx
    pop ax
    out dx, al
    ret

; 3c. S3 Vision864 / 964 / 868 / 968 / Trio: CR6A single 8-bit bank write
vx_s3_6aw:
    mov bx, dx
    mov dx, [vx_crtp]
    in al, dx
    push ax
    mov ax, 0x4838
    out dx, ax
    mov ax, 0xA539
    out dx, ax
    mov al, 0x6A
    mov ah, bl
    out dx, ax
    pop ax
    out dx, al
    ret

; 4a. Tseng ET3000: 3CDh = 40h (64KB seg) | (bank<<3) | bank
vx_et3w:
    mov al, dl
    and al, 0x07
    mov ah, al
    shl ah, 1
    shl ah, 1
    shl ah, 1
    or al, ah
    or al, 0x40
    mov dx, 0x03CD
    out dx, al
    ret

; 4b. Tseng ET4000AX (ISA / MCA): 3CDh = (bank<<4) | bank (read & write nibbles)
; (uses shifts instead of `mov ah,11h / mul ah` so megabank.py's w32 patch stays unique)
vx_et4w:
    mov al, dl
    and al, 0x0F
    mov ah, al
    shl al, 1
    shl al, 1
    shl al, 1
    shl al, 1
    or al, ah
    mov dx, 0x03CD
    out dx, al
    ret

; 4c. Tseng ET4000/W32 / W32i / W32p: 3CDh nibbles + 3CBh bits 0 and 4
vx_etw:
    mov bx, dx
    mov al, bl
    and al, 0x0F
    mov ah, 0x11
    mul ah
    mov dx, 0x03CD
    out dx, al
    mov al, bl
    and al, 0x10
    jz .z
    mov al, 0x11
.z: mov ah, al
    mov dl, 0xCB
    in al, dx
    and al, 0xEE
    or al, ah
    out dx, al
    ret

; 6. Paradise / WD90Cxx (PVGA1A, WD90C11, WD90C30, WD90C31):
;    unlock GDC 0Fh = 05h, write GDC 09h (PR0A) and 0Ah (PR0B) = bank << 4 (4KB units)
vx_wdw:
    mov bl, dl
    shl bl, 1
    shl bl, 1
    shl bl, 1
    shl bl, 1
    mov dx, VX_GDC_IX
    in al, dx
    push ax
    mov ax, 0x050F
    out dx, ax
    mov al, 0x09
    mov ah, bl
    out dx, ax
    mov al, 0x0A
    out dx, ax
    pop ax
    out dx, al
    ret

; 7. Oak OTI-067 / OTI-077: port 3DEh index 11h = (bank<<4) | bank
;    (bits 7:4 write bank, bits 3:0 read bank)
vx_oakw:
    mov bl, dl
    and bl, 0x0F
    mov bh, bl
    shl bl, 1
    shl bl, 1
    shl bl, 1
    shl bl, 1
    or bl, bh
    mov dx, 0x03DE
    in al, dx
    push ax
    mov al, 0x11
    mov ah, bl
    out dx, ax
    pop ax
    out dx, al
    ret

; 8. ATI 18800 / 28800 / Mach8 / Mach32: port [vx_atiport] (1CEh)
;    sub 0 (18800): B2h = ((b&7)<<5) | ((b&7)<<1)
;    sub 1 (28800/Mach8): B2h = ((b&0Fh)<<1) | ((b&7)<<5) | ((b&8)>>3)
;    sub 2 (Mach32): same B2h + AEh bits 3:0 = ((b>>4)&3) | (((b>>4)&3)<<2)
vx_atiw:
    mov bx, dx
    mov dx, [vx_atiport]
    in al, dx
    push ax
    mov al, bl
    cmp byte [vx_sub], 0
    jne .a28
    and al, 0x07
    shl al, 1
    mov ah, al
    shl ah, 1
    shl ah, 1
    shl ah, 1
    shl ah, 1
    or ah, al
    jmp short .wb2
.a28:
    and al, 0x0F
    mov ah, al
    shl ah, 1                   ; bits 4:1 = write bank
    mov bl, al
    and bl, 0x07
    shl bl, 1
    shl bl, 1
    shl bl, 1
    shl bl, 1
    shl bl, 1                   ; bits 7:5 = read bank bits 2:0
    or ah, bl
    test al, 0x08
    jz .wb2
    or ah, 0x01                 ; bit 0 = read bank bit 3
.wb2:
    mov al, 0xB2
    out dx, ax
    pop ax
    out dx, al
    ret

; 8b. ATI Mach32 bank writer (handles 6-bit bank in B2h + AEh cleanly)
vx_ati32w:
    mov bx, dx
    mov dx, [vx_atiport]
    in al, dx
    push ax
    mov al, bl
    and al, 0x0F
    mov ah, al
    shl ah, 1
    mov bh, al
    and bh, 0x07
    shl bh, 1
    shl bh, 1
    shl bh, 1
    shl bh, 1
    shl bh, 1
    or ah, bh
    test al, 0x08
    jz .b2
    or ah, 0x01
.b2:
    mov al, 0xB2
    out dx, ax
    mov al, 0xAE
    out dx, al
    inc dx
    in al, dx
    and al, 0xF0
    mov bh, bl
    shr bh, 1
    shr bh, 1
    shr bh, 1
    shr bh, 1
    and bh, 0x03                ; bits 1:0 = write bits 5:4
    or al, bh
    shl bh, 1
    shl bh, 1                   ; bits 3:2 = read bits 5:4
    or al, bh
    out dx, al
    dec dx
    pop ax
    out dx, al
    ret

; 9. Video 7 / Headland HT2xx (GC205, HT208/1024i, HT209/VRAM II/Radius MCA,
;    HT216, HT216-32 VLB) - universal Mode 0 banking (64KB pages 0..15):
;    SR06 = EAh unlock, SR F9h bit 0 = b0, 3C2h bit 5 = b1,
;    SR F6h bits 3:0 = ((b>>2)&3) * 5 (both read & write 256K banks, bits 7:4 kept)
vx_v7w:
    mov bx, dx
    mov dx, VX_SR_IX
    in al, dx
    push ax
    mov ax, 0xEA06              ; unlock extended sequencer
    out dx, ax
    mov al, 0xF9                ; bit 0 = A16 (64KB)
    mov ah, bl
    and ah, 0x01
    out dx, ax
    mov al, 0xF6                ; bits 3:0 = read/write A19:A18 (256KB)
    out dx, al
    inc dx
    in al, dx
    and al, 0xF0                ; preserve bits 7:4 (incl. bit 6 >256K scanout!)
    mov ah, bl
    shr ah, 1
    shr ah, 1
    and ah, 0x03
    or al, ah
    shl ah, 1
    shl ah, 1
    or al, ah
    out dx, al
    dec dx
    pop ax
    out dx, al
    mov dx, 0x03CC              ; Misc Output bit 5 = A17 (128KB)
    in al, dx
    and al, 0xDF
    test bl, 0x02
    jz .m0
    or al, 0x20
.m0:
    mov dl, 0xC2
    out dx, al
    ret

; 10. Realtek RTG3105 / RTG3106: [vx_crtp]+2 (3D6h/3B6h) = read, +3 (3D7h/3B7h) = write
vx_rtw:
    mov al, dl
    and al, 0x0F
    mov dx, [vx_crtp]
    inc dx
    inc dx
    out dx, al
    inc dx
    out dx, al
    ret

; =============================================================================
; NATIVE SVGA MODE SET AND POST-MODE SETUP (SPEC.md 120.28)
; Called by vxp_setmode when [vx_native] != 0.
; =============================================================================

; vx_dac_cmd - write AL to Sierra SC1148x/SC1502x hidden DAC command reg (3C6h)
;              after 4 reads of 3C6h, then reset state via 3C8h read; AL is
;              kept in [vx_dacon] for VX_LEAVE. The sequence under one cli:
;              nothing may read or write a DAC port between the 4 reads and
;              the write.
; clobbers: ax, dx
vx_dac_cmd:
    mov [vx_dacon], al
    pushf
    cli
    mov ah, al
    mov dx, 0x03C8
    in al, dx                   ; reset state to 0
    mov dl, 0xC6
    in al, dx                   ; 1
    in al, dx                   ; 2
    in al, dx                   ; 3
    in al, dx                   ; 4 -> state 4
    mov al, ah
    out dx, al                  ; write command reg (resets state to 0)
    mov dl, 0xC8
    in al, dx                   ; reset SC11487 state to pixel mask
    mov dl, 0xC6
    mov al, 0xFF
    out dx, al                  ; ensure VGA pixel mask is FFh on ALL DACs!
    popf
    ret

; -----------------------------------------------------------------------------
; VX_LEAVE - vid_cga_equip's arm (SPEC.md 120.28.2): the kernel is about to
;            set a BIOS mode, or the image is being detached. A native OTI-077
;            or WD90C30/31 at 15/16bpp left the SC11487 in HiColor (the
;            .m_oak15/.m_oak16/.m_wd16 paths below), which the card's own
;            AH=00h does not undo; put it back to 00h and the pixel mask to
;            FFh. Every other mode was the BIOS's whole (Tseng's 10F0h too:
;            the BIOS that armed its DAC is the one that disarms it), and
;            the test is all it costs. Idempotent. Clobbers AX, DX (vx_prim
;            gives every register back)
; -----------------------------------------------------------------------------
vxp_leave:
    xor ax, ax
    cmp [vx_dacon], al
    je .out
    call vx_dac_cmd             ; AL = 0
.out:
    ret

; vx_svga_setmode - enter the chosen native SVGA mode in [vx_tab+VXS_MODE]
;                   and arm the chip's banking state. The tag is one of
;                   svgaprob.inc's vx_mtag (a VXT entry's) or S3's 01h..03h.
; clobbers: ax, bx, cx, dx, si (vx_prim gives every register back)
vx_svga_setmode:
    mov bx, [vx_tab+VXS_MODE]
    mov ah, bh                  ; AH = method tag, BL = mode number
    cmp ah, 0x04
    jae .m_tag
    or ah, ah
    jz .m_int10
    mov ax, VBE_SET             ; 01h..03h: S3 4F02h mode (0101h..0301h)
    jmp short .m_call
.m_tag:
    cmp ah, VX_M_OAK15          ; 30h and up (OAK15, OAK16, WD16) are AH=00h
    jb .m_lo                    ; and the SC11487 command: OAK15's 80h,
    mov al, 0x80                ; OAK16's and WD16's C0h
    je .m_dac
    mov al, 0xC0
.m_dac:                         ; AH=00h, then the SC11487 into HiColor
    push ax
    mov ah, 0
    mov al, bl
    call vx_int10
    pop ax
    call vx_dac_cmd
    jmp short .post
.m_lo:
    cmp ah, VX_M_V7
    jne .m_ts
    xor bh, bh
    mov ax, 0x6F05
    jmp short .m_call
.m_ts:                          ; TSENG15 and TSENG16: 10F0h, and 16bpp's
    mov ax, 0x10F0              ; 10F2h BL = 02h after it
    call vx_int10
    cmp byte [vx_tab+VXS_MODE+1], VX_M_TSENG16
    jne .post
    mov ax, 0x10F2
    mov bl, 0x02
.m_call:
    call vx_int10
    jmp short .post
.m_int10:
    mov al, bl                  ; (AH = 0)
    call vx_int10
    cmp byte [vx_depth], 8      ; back to 8bpp on an OTI-077 or WD90C30/31:
    jne .post                   ; the SC11487 out of HiColor, which AH=00h
    call vxp_leave              ; leaves armed (vid_cga_equip's VX_LEAVE has
                                ; done it already on the kernel's path). Not
                                ; at 15bpp: a WD90C3x BIOS arms its own 62h/63h
.post:
    ; Refresh CRTC port (3D4h / 3B4h) in case the mode set changed 3C2h.0
    call vx_get_crtp
    mov bl, [vx_chip]           ; (1..10: a native chip)
    mov bh, 0
    shl bx, 1
    call [bx+vx_postjt-2]       ; the chip's own steps after the mode set
.pdone:
    mov word [vx_win], 0xFFFF
    mov byte [vx_cursaved], 0
    xor dx, dx
    jmp vx_setwin               ; arm bank 0 immediately

; each chip's steps after its mode set, through vx_postjt (vx_svga_setmode)
vx_post_cl:
    mov dx, VX_SR_IX
    mov ax, VX_SR_UNLK
    out dx, ax
    mov dx, VX_GDC_IX
    mov al, VX_GR_MODE
    out dx, al
    inc dx
    in al, dx
    and al, 0xFE                ; single 64KB window (clear bit 0)
    cmp word [vx_vmem], 16
    jbe .cl_gr                  ; past 1MB, 16KB units: page 16 in 4KB units
    or al, 0x20                 ; is 256, past GR09's byte (2MB+ is GD5426
.cl_gr:                         ; and later, all with GR0B bit 5)
    out dx, al
    mov ah, 4                   ; 4KB units: bank << 4
    test al, 0x20
    jz .cl_bsh
    mov ah, 2                   ; 16KB units: bank << 2
.cl_bsh:
    mov [vx_bsh], ah
    ret

vx_post_tv:
    mov dx, [vx_crtp]           ; CR1E bit 7: >256KB scanout
    mov al, 0x1E
    out dx, al
    inc dx
    in al, dx
    or al, 0x80
    out dx, al
    cmp byte [vx_sub], 1
    jne vx_post_no
    mov dx, VX_GDC_IX           ; 8900CL/D & TGUI: enable 3D8h, single bank
    mov al, VX_GR_TCTL
    out dx, al
    inc dx
    in al, dx
    and al, 0xFE
    or al, 0x04
    out dx, al
    ret

vx_post_s3:
    mov dx, [vx_crtp]
    mov ax, 0x4838
    out dx, ax
    mov ax, 0xA539
    out dx, ax
    mov al, 0x31                ; CR31 bit 0: enable banking
    out dx, al
    inc dx
    in al, dx
    or al, 0x01
    out dx, al
    ret

vx_post_ts:
    mov dx, 0x03BF              ; Tseng KEY
    mov al, 0x03
    out dx, al
    mov dx, [vx_crtp]
    add dx, 4
    mov al, 0xA0
    out dx, al
    mov dx, 0x03BF              ; and 3BFh back to the kernel's 01h (no
    mov al, 0x01                ; Hercules page 1 at B8000h); 3CDh/3CBh
    out dx, al                  ; bank without the KEY
    ret

vx_post_wd:
    mov dx, VX_GDC_IX
    mov ax, 0x050F              ; PR5 unlock
    out dx, ax
    mov al, 0x0B                ; clear PR1 bit 3 (not dual-32KB)
    out dx, al
    inc dx
    in al, dx
    and al, 0xF7
    out dx, al
    ret

vx_post_oak:
    mov dx, 0x03DE              ; clear OTI 0Eh bit 7 (prevents bank-0 reset
    mov al, 0x0E                ; on svga_recalctimings in 86Box vid_oak_oti.c)
    out dx, al
    inc dx
    in al, dx
    and al, 0x7F
    out dx, al
    ret

vx_post_ati:
    mov dx, [vx_atiport]        ; clear BEh bit 3 (single-bank mode)
    mov al, 0xBE
    out dx, al
    inc dx
    in al, dx
    and al, 0xF7
    out dx, al
    ret

vx_post_v7:
    mov dx, VX_SR_IX
    mov ax, 0xEA06              ; unlock extended sequencer
    out dx, ax
    mov al, 0xF6                ; bit 6 = >256KB display scanout
    out dx, al
    inc dx
    in al, dx
    or al, 0x40
    out dx, al
vx_post_no:
    ret


vx_postjt:  dw vx_post_cl, vx_post_tv, vx_post_s3, vx_post_ts, vx_post_no
            dw vx_post_wd, vx_post_oak, vx_post_ati, vx_post_v7, vx_post_no

; vx_get_crtp - the CRTC's index port from Miscellaneous Output bit 0 into
; [vx_crtp]: 3D4h (colour) or 3B4h. Clobbers AL, DX
vx_get_crtp:
    mov dx, 0x03CC
    in al, dx
    mov word [vx_crtp], 0x03D4
    test al, 1
    jnz .col
    mov byte [vx_crtp], 0xB4
.col:
    ret

; --- NUL-terminated chip names for VXV_INFO (CL=0FFh, AX=0 -> DI=name) ------
vx_nm_cirrus:   db 'Cirrus GD54xx', 0
vx_nm_tvga:     db 'Trident TVGA', 0
vx_nm_tgui:     db 'Trident TGUI', 0
vx_nm_s3:       db 'S3 SVGA', 0
vx_nm_et3:      db 'Tseng ET3000', 0
vx_nm_et4:      db 'Tseng ET4000', 0
vx_nm_w32:      db 'Tseng ET4000/W32', 0
vx_nm_pvga:     db 'Paradise PVGA1A', 0
vx_nm_wd11:     db 'WD90C11', 0
vx_nm_wd30:     db 'WD90C30', 0
vx_nm_wd31:     db 'WD90C31', 0
vx_nm_oti67:    db 'Oak OTI-067', 0
vx_nm_oti77:    db 'Oak OTI-077', 0
vx_nm_ati18:    db 'ATI 18800', 0
vx_nm_ati28:    db 'ATI 28800', 0
vx_nm_ati32:    db 'ATI Mach32', 0
vx_nm_v7:       db 'Video 7', 0
vx_nm_ht216:    db 'Headland HT216', 0
vx_nm_rt05:     db 'Realtek RTG3105', 0
vx_nm_rt06:     db 'Realtek RTG3106', 0
