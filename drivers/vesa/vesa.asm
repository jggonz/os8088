; =============================================================================
; os8088 - VESA.DRV
;
; The packed-pixel display's renderer (SPEC.md 120): a VBE card's 800x600 or
; 1024x768 at 8 or 16 bits a pixel, drawn into the card's 64KB window A at
; A000 and banked through VBE function 4F05h. The kernel's planar drawing
; bodies each far-call this image through one compare (kernel/vidext.inc's
; VIDEXT), so everything that knows what a VBE is lives here and the XT this
; project is calibrated against never reads a sector of it.
;
; **IT IS AN OVERLAY WITH A drv_tab ROW, VMMOUSE.DRV's shape (SPEC.md 9.11.1)**:
; no class, because the kernel is its only caller and holds the far pointer;
; a row, because whether the desktop goes onto the VBE is the user's decision
; and the Drivers-page tick is both the request and the record of it.
;
; --- WHAT IT HOOKS: NOTHING -------------------------------------------------
; No vector, no IRQ, no port it keeps. Attach PROBES and CHOOSES and sets no
; mode (that is vid_switch's, SPEC.md 120.4); detach disarms the kernel's far
; pointer and the VID_A_VESA bit through the block it was handed, and nothing
; else, so a refusal has nothing to undo.
;
; --- 8086 CODE THROUGHOUT -----------------------------------------------------
; A 286 with a VBE 1.2 card qualifies. The 32-bit byte offset of a pixel is
; one `mul` (DX:AX), the window number is DX shifted by the granularity, and a
; row never straddles more than one window edge (SPEC.md 120.8). No 386
; instruction, no unreal mode, no linear framebuffer.
;
; --- THE DESKTOP STAYS 16 COLOURS (SPEC.md 120.1) -------------------------------
; Every colour that reaches this image is a 4-bit index. At 8bpp the pixel
; byte IS the index and the DAC's first sixteen entries are the VGA's own
; colours (vx_dac16); at 16bpp the index goes through vx_pal16, an RGB word a
; colour, and a read-back goes through the same table the other way.
;
; --- REGISTER DISCIPLINE ---------------------------------------------------------
; vx_prim saves every register and restores every register; a body that owes
; an OUTPUT (gfx_save's DI, gfx_restore's SI) writes it into the frame. DS = CS
; for every body, ES = whatever the caller passed until a body points it at
; the window, SS = the caller's. CF out of a body is CF out of the primitive.
; =============================================================================

%define OS88_DRV_HIGHOK          ; kern_mega may run this image above 1MB once
                                ; the boot's real-mode attach is done (SPEC.md
                                ; 120.17): after it, 4F02h and 4F05h take no
                                ; buffer, DS is CS's pair twin, and no word of
                                ; it names its own segment
%include "os88drv.inc"
%include "vxabi.inc"

    OS88_OVERLAY 'VESA Display', VX_ABI_VER, vx_entry

; --- the VBE (VESA BIOS Extensions 1.2+) ----------------------------------------
VBE_INFO    equ 0x4F00          ; AX: controller information, ES:DI = 512
VBE_MINFO   equ 0x4F01          ; AX: mode information, CX = mode, ES:DI = 256
VBE_SET     equ 0x4F02          ; AX: set mode, BX = mode
VBE_WIN     equ 0x4F05          ; AX: window control, BH = 0 set, BL = window
VBE_OK      equ 0x004F          ; the AX every one of them answers with

; the controller information block
VI_SIG      equ 0               ; 'VESA'
VI_VER      equ 4               ; dw: 0102h and up is what this image takes
VI_MEM      equ 18              ; dw: total memory, 64KB units
VI_MODES    equ 14              ; dd: far pointer to the mode list (0FFFFh ends)

; the mode information block
MI_ATTR     equ 0               ; dw: bit 0 supported, 3 colour, 4 graphics
MI_WINA     equ 2               ; db: window A: bit 0 exists, 1 readable, 2 writable
MI_WINB     equ 3               ; db: window B, the same bits (a split pair, 120.11.1)
MI_GRAN     equ 4               ; dw: window granularity, KB
MI_WSIZE    equ 6               ; dw: window size, KB
MI_SEGA     equ 8               ; dw: window A's segment
MI_SEGB     equ 10              ; dw: window B's
MI_BPSL     equ 16              ; dw: bytes per scan line
MI_XRES     equ 18              ; dw
MI_YRES     equ 20              ; dw
MI_BPP      equ 25              ; db: bits per pixel
MI_MODEL    equ 27              ; db: 4 packed pixel, 6 direct colour
MI_RSIZE    equ 31              ; db: red mask size, then position; green, blue
MI_RPOS     equ 32
MI_GSIZE    equ 33
MI_GPOS     equ 34
MI_BSIZE    equ 35
MI_BPOS     equ 36

; --- the mode table (SPEC.md 120.2.2): one 16-byte record an offered mode -------
; IN THE MODE INFORMATION BLOCK'S OWN ORDER where it has one (driver size
; pass 1): BytesPerScanLine, X and Y are three words there and here, and the
; three fields' size-then-position six bytes, so vx_offer copies two runs
; with `movsw` where it moved a field at a time, and vx_mkpal reads a
; field's size and position as one word
VM_MODE     equ 0               ; dw: the VBE mode number
VM_BPSL     equ 2               ; dw: bytes per scan line   } MI_BPSL's
VM_X        equ 4               ; dw                        } three words,
VM_Y        equ 6               ; dw                        } in order
VM_BPP      equ 8               ; db: 8 or 16 (15 is stored as 15, drawn as 16)
VM_WSH      equ 9               ; db: window shift: a 64KB page number << this
                                ;     is the window number 4F05h wants
VM_RSIZE    equ 10              ; db: the red field's size and position...
VM_RPOS     equ 11              ;     } MI_RSIZE's six bytes, in order
VM_GSIZE    equ 12              ; ...green...
VM_GPOS     equ 13
VM_BSIZE    equ 14              ; ...and blue, for the 16bpp packing
VM_BPOS     equ 15
VM_SIZE     equ 16
%if VM_X - VM_BPSL != MI_XRES - MI_BPSL || VM_Y - VM_BPSL != MI_YRES - MI_BPSL
  %error "vx_offer copies MI_BPSL's three words as one run"
%endif
%if VM_BPOS - VM_RSIZE != MI_BPOS - MI_RSIZE || VM_RPOS != VM_RSIZE + 1
  %error "vx_offer copies MI_RSIZE's six bytes as one run, vx_mkpal reads size and position as a word"
%endif
VX_NMODES   equ 16              ; the most this image offers
VX_LISTMAX  equ 64              ; the most mode numbers it walks

VX_XMAX     equ VXG_WMAX        ; the geometry it accepts (SPEC.md 120.2.2):
VX_YMAX     equ VXG_HMAX        ; the widest is vxabi.inc's, because the
                                ; kernel sizes for it (the menu bar's cells,
                                ; the desktop grid's DESK_CMAX)
VX_XMIN     equ 640
VX_YMIN     equ 400
VX_BPSLMAX  equ 4096

VX_WSEG     equ 0xA000          ; window A, and the only segment it will take
VX_KCODE    equ 0x0060          ; the kernel's code segment - KERNEL_SEG, and on
                                ; kern_mega the same value as a CODE selector -
                                ; where the detach points the hook (vx_null)
VX_DISPI_IX equ 0x01CE          ; the Bochs/QEMU VBE's index port...
VX_DISPI_ID equ 0               ; ...its ID register (B0C0h-B0CFh)...
VX_DISPI_BANK equ 5             ; ...and its bank, in 64KB units
; the Cirrus GD542x/543x's (SPEC.md 120.20): the graphics controller's offset
; register, its granularity register, and the ID probe's registers
VX_GDC_IX   equ 0x03CE          ; graphics controller index (data at +1)
VX_GR_OFS0  equ 0x09            ; offset 0: the window, in 4KB or 16KB units
VX_GR_MODE  equ 0x0B            ; bit 5: 16KB units, bit 0: dual-page
VX_SR_IX    equ 0x03C4
VX_SR_UNLK  equ 0x1206          ; SR6 = 12h: the extension registers
VX_CRT_ID   equ 0x27            ; CRTC 27h: the chip ID (bits 7..2)
; Trident TVGA/TGUI and S3 (SPEC.md 120.20): the sequencer's version/mode
; register and page register, the graphics controller's control register,
; and the S3's bank registers behind the CRTC 38h/39h unlock
VX_SR_VER   equ 0x0B            ; a read: the chip's ID, and the new definitions
VX_SR_PAGE  equ 0x0E            ; new mode: the write page, bit 1 inverted
VX_GR_TCTL  equ 0x0F            ; bit 0: separate read page, bit 2: ports 3D8h/9h
VX_S3_BANK  equ 0x35            ; CRTC 35h bits 3..0, and 51h bits 3..2: bits 5..4
VX_S3_BANKH equ 0x51

CUR_GW      equ 8               ; the arrow's cell (kernel/mouse.inc's)
CUR_GH      equ 12
CUR_TABSZ   equ 12

; VXOURS sreg, reg - load a segment register with OUR data segment: the
;   selector vx_prim banked, on kern_mega's arm; CS itself, through the
;   scratch register, on the shipped image, which runs in real mode only (size
;   pass vsp1: a byte shorter than the load and no slower on any CPU)
%macro VXOURS 2
%ifdef PKG_MEGA
    mov %1, [cs:vx_dsel]
%else
    mov %2, cs
    mov %1, %2
%endif
%endmacro

; =============================================================================
; vx_entry - the dispatcher's landing site
; in:  AL = a DRVV_* or VXV_*; DS = CS = ours, ES = KERNEL_SEG
; out: per the verb
; =============================================================================
vx_entry:
    cmp al, DRVV_DETACH
    je vx_detach
    cmp al, VXV_INIT
    je vx_init
    cmp al, VXV_PICK
    je vx_pick
    cmp al, VXV_NEXT
    je vx_next_x
%ifdef PKG_MEGA
    cmp al, VXV_PM              ; (kern_mega's arm alone: the shipped image
    je vx_pm                    ; refuses the verb, and a kern_mega beside it
%endif                          ; keeps the VGA - SPEC.md 20.18, size pass vsp1)
    cmp al, VXV_INFO
    je vx_info
    cmp al, VXV_DAC16
    je vx_dac16v
    cmp al, VXV_FSX
    je vx_fsx
    cmp ax, (VX_ABI_VER << 8) | DRVV_ATTACH
    jne .no                     ; ATTACH from a kernel of this vintage (AH),
    cmp byte [vx_nmodes], 0     ; ONCE PER IMAGE: a successful attach leaves
    jne .no                     ; a mode in the table and its own code zeroed
    jmp vx_attach               ; (vx_once), and a refused one is freed
.no:
    stc                         ; everything else - a newer kernel's verb, or
    ret                         ; an ATTACH from another vintage - refused

; -----------------------------------------------------------------------------
; vx_detach - DRVV_DETACH: disarm the kernel's pointer and the availability bit.
;             Cannot fail (SPEC.md 51.2). The caller has already put the
;             desktop back on the VGA (SPEC.md 120.4); if it has not (the
;             shutdown's drv_shutdown_x), the hook reaches the kernel's
;             vx_null, which draws nothing, rather than a freed image.
; -----------------------------------------------------------------------------
vx_detach:
    cmp word [vx_kseg], 0
    je .out                     ; never initialised: nothing was armed
    push es
    push bx
    push ax
    mov es, [vx_kseg]
    mov bx, [vx_p_ep]
    mov ax, [vx_p_null]         ; the far pointer, to the kernel's vx_null:
    mov [es:bx], ax             ; a hook that fires after this draws nothing
    mov word [es:bx+2], VX_KCODE ; and goes back the way this image would have
    mov bx, [vx_p_avail]
    and byte [es:bx], ~(VXA_BIT | VXA_VBE8) ; (and FSXM_VBE8's, 120.16)
    pop ax
    pop bx
    pop es
.out:
    clc
    ret

; -----------------------------------------------------------------------------
; vx_attok - vx_attach's tail once a mode is offered, RESIDENT: it zeroes the
; region attach ran from (vx_once) and lays the int 10h stack over it
; -----------------------------------------------------------------------------
vx_attok:
    mov word [vx_stktop], vx_stkend ; the probe's code and its VBE buffer are
    mov di, vx_once             ; dead now: every later BIOS call (4F02h,
    mov cx, VX_STK / 2          ; 4F05h) runs on them instead of on the
    xor ax, ax                  ; scroll's bounce, zeroed so a watermark can
    cld                         ; be read off them (tests/megavesa.py). ES is
    rep stosw                   ; still ours: it has been since the top
    call vx_select              ; [vx_cur] = the record
    call vx_publish             ; ...and vx_tab, the geometry, the palette
    mov si, vx_tab
    pop bx
    pop es
    clc
    ret

; -----------------------------------------------------------------------------
; vx_select - the record for the class in [vx_want], else Auto's
; out: [vx_cur] = the record
; clobbers: ax, bx, cx, dx, si, di
; -----------------------------------------------------------------------------
vx_select:
    mov cl, [vx_want]
    call vx_find                ; SI = the record for the class, CF = 1 none
    jc vx_choose
    mov [vx_cur], si
    ret

; vx_decode - CL = a class byte -> DL = X/8, DH = Y/8, CL = bpp (8 or 16);
;             CF = 1 for Auto (0), with the three 0
; clobbers: ax, bx, flags
vx_decode:
    test cl, VXC_SET
    jz .auto
    mov bx, vxc_x8tab
    mov al, cl
    and al, VXC_XMASK
    xlat
    mov dl, al
    mov al, cl
    and al, VXC_YMASK
    shr al, 1
    shr al, 1
    add al, vxc_y8tab - vxc_x8tab
    xlat
    mov dh, al
    and cl, VXC_D16             ; 0 or 16...
    shr cl, 1
    add cl, 8                   ; ...8 or 16, and CF = 0
    ret
.auto:
    xor dx, dx
    xor cl, cl
    stc
    ret

; vx_encode - SI = a record -> CL = its class byte; CF = 1 for a geometry the
;             byte cannot name (not offered: vx_offer refuses it first)
; clobbers: ax, bx, flags
vx_encode:
    mov bx, vxc_x8tab
    mov ax, [si+VM_X]
    call .idx
    jc .no
    mov cl, al
    mov bx, vxc_y8tab
    mov ax, [si+VM_Y]
    call .idx
    jc .no
    shl al, 1
    shl al, 1
    or al, VXC_SET
    or cl, al
    cmp byte [si+VM_BPP], 8
    je .no                      ; CF = 0 off the equal compare...
    or cl, VXC_D16              ; ...and off the `or`
.no:
    ret
.idx:                           ; AX = X or Y against the four X/8 or Y/8 at
    shr ax, 1                   ; BX -> AL = its index, CF = 1 none. X/8 and
    shr ax, 1                   ; Y/8 are under 256 (X <= 1024, Y <= 768),
    shr ax, 1                   ; so AH is 0 here and counts the index
.i:
    cmp al, [bx]
    je .hit                     ; (CF = 0 off the equal compare)
    inc bx
    inc ah
    cmp ah, 4
    jb .i
    stc
    ret
.hit:
    mov al, ah
    ret

    VXC_TABLES                  ; vxc_x8tab / vxc_y8tab, vxabi.inc's
%if vxc_y8tab - vxc_x8tab != 4
  %error "vx_decode reads the Y table as four bytes past the X table's start"
%endif

; vx_find - the offered record whose class byte is CL: out SI, or CF = 1
;           (Auto included: it names no record). A 15bpp record answers for
;           the 16 bit - which vx_encode's D16 already says, so a record
;           matches when its encoding is CL's set bits (bits 5 and 6 are no
;           field and vx_decode never read them). A record the byte cannot
;           name matches no class. WHEN TWO MATCH - a card offering 15 and 16
;           bits at one geometry, as QEMU's does - THE DEEPER ANSWERS, ties to
;           the first (SPEC.md 120.2.3, 135.9.1): the first answered before,
;           so no class reached the 16bpp record and VXV_NEXT walked the
;           pair as each other's successor for ever
; clobbers: ax, bx, cx, dx, si, di, flags
vx_find:
    test cl, VXC_SET
    jz .none
    mov dl, cl
    and dl, VXC_SET | VXC_D16 | VXC_YMASK | VXC_XMASK
    xor dh, dh                  ; DH = the deepest match's bpp (0 = none)
    push bp
    xor bp, bp                  ; BP = that record
    mov si, vx_modes
    mov di, [vx_nmodes_w]       ; (the count as a word: the byte and a 0)
.n:
    or di, di
    jz .end
    call vx_encode              ; CL = the record's class
    jc .next
    cmp cl, dl
    jne .next
    cmp [si+VM_BPP], dh
    jbe .next                   ; not deeper than the one held
    mov dh, [si+VM_BPP]
    mov bp, si
.next:
    add si, VM_SIZE
    dec di
    jmp short .n
.end:
    mov si, bp
    pop bp
    cmp si, 1                   ; CF = 1 exactly when none matched (SI = 0)
    ret
.none:
    stc
    ret

; vx_publish - [vx_cur] into vx_tab and the geometry this image draws by
; clobbers: ax, bx, cx, dx, si, di
vx_publish:
    mov si, [vx_cur]
    cld
    lodsw                       ; VM_MODE
    mov [vx_tab+VXS_MODE], ax
    lodsw                       ; VM_BPSL
    mov [vx_bpsl], ax
    lodsw                       ; VM_X (vx_x IS vx_tab's VXS_X: the answer
    mov [vx_x], ax              ; and the geometry this image draws by are one
    lodsw                       ; word, as VXS_Y is vx_y and VXS_BPP vx_bpp -
    mov [vx_y], ax              ; size pass vsp1)
    lodsw                       ; VM_BPP, VM_WSH: the mode's own depth (8,
    mov [vx_depth], ax          ; 15 or 16) and the window shift, one word
    cmp al, 8
    je .d8
    mov al, 16                  ; ...and what the kernel is told: 15 draws as 16
.d8:
    mov [vx_bpp], al
    jmp vx_mkpal                ; the 16-entry RGB table for a direct mode

; -----------------------------------------------------------------------------
; vx_choose - Auto: the record with the largest X*Y, and at that size the
;             deepest; ties keep the earlier record (SPEC.md 120.2.3)
; out: [vx_cur] = the record
; clobbers: ax, bx, cx, dx, si, di
; -----------------------------------------------------------------------------
vx_choose:
    mov si, vx_modes
    mov di, si                  ; DI = the pick so far
    mov cx, [vx_nmodes_w]
.n:
    push cx
    mov ax, [di+VM_X]
    mul word [di+VM_Y]
    xchg ax, bx
    mov cx, dx                  ; CX:BX = the pick's area, <= 1024 x 768
    mov ax, [si+VM_X]
    mul word [si+VM_Y]          ; DX:AX = SI's
    cmp dx, cx
    jb .keep
    ja .take
    cmp ax, bx
    jb .keep
    ja .take
    mov al, [si+VM_BPP]         ; the same size: the deeper one
    cmp al, [di+VM_BPP]
    jbe .keep
.take:
    mov di, si
.keep:
    pop cx
    add si, VM_SIZE
    loop .n
    mov [vx_cur], di
    ret
; vx_mkpal - the 16-entry RGB word table for a direct-colour mode, from the
;            DAC table and the mode's field layout. At 8bpp nothing to do.
; clobbers: ax, bx, cx, dx, si, di
; -----------------------------------------------------------------------------
vx_mkpal:
    cmp byte [vx_depth], 8
    je .out
    mov si, vx_dac16            ; 16 x (r, g, b), 6-bit
    mov di, vx_pal16
    cld
.e:
    xor dx, dx                  ; DX = the word being built
    mov bx, [vx_cur]
    add bx, VM_RSIZE            ; the record's (size, position) words
    call .field                 ; red
    call .field                 ; green
    call .field                 ; blue
    mov [di], dx
    inc di
    inc di
    cmp di, vx_pal16 + 32
    jb .e
.out:
    ret
; .field - [SI] = a 6-bit gun, [BX] = the field's size then its position:
;          OR the gun's top `size` bits into DX at bit `position`; SI and
;          BX step on to the next gun and field
.field:
    lodsb
    cbw                         ; (a 6-bit gun: AH = 0)
    mov cx, [bx]                ; CL = the size, CH = the position
    inc bx
    inc bx
    sub cl, 6                   ; a 5- or 6-bit field keeps the gun's top
    jnc .pos                    ; bits; a wider one (none offered) takes it
    neg cl                      ; whole
    shr ax, cl
.pos:
    mov cl, ch
    shl ax, cl
    or dx, ax
    ret

; -----------------------------------------------------------------------------
; vx_init - VXV_INIT: DX:SI = the kernel's block, which lives in its `.boot3`
;           (DX = B3_SEG; the boot blob until BOOT3-PLAN wave 4), ES =
;           KERNEL_SEG. Bank the kernel's segment and every pointer - the
;           block is gone once the boot ends - and fill vid_tab row
;           VID_VESA.
; out: CF = 0; CF = 1 = a block of another vintage, nothing banked
; -----------------------------------------------------------------------------
vx_init:
    push es
    push ds
    pop es                      ; ES = ours: the bank
    push ds
    mov ds, dx                  ; DS:SI = the block, in the kernel's `.boot3`
    cld
    lodsw                       ; VXB_VER, and SI on to the pointers
    cmp ax, VX_ABI_VER
    jne .bad
    mov di, vx_p_tabrow         ; the pointer words, in VXB_* order from +2
    mov cx, (VXB_SIZE - 2) / 2
    rep movsw
    pop ds
    pop es
    mov [vx_kseg], es
    call vx_geom                ; ([vx_win] is no window and [vx_cursaved]
    clc                         ; 0 already: the image's own, which nothing
    ret                         ; before the first body writes)
.bad:
    pop ds
    pop es
.stc:                           ; (vx_pick's refusal too)
    stc
    ret

; -----------------------------------------------------------------------------
; vx_pm - VXV_PM (KERN-MEGA-PLAN 14.115, SPEC.md 120.3.4): kern_mega's switch
;         into protected mode. DX = 0 is the boot's QUESTION, asked in real
;         mode right after INIT: CF = 0 says this image draws in protected
;         mode (an image that predates the verb refuses it, and the kernel
;         keeps the VGA). DX != 0 ARMS it, at mega_enter: DX = a data
;         selector over window A, ES = the kernel's data selector, DS = ours
;         as a selector. A Bochs/QEMU VBE (its 'dispi' ID register answers
;         B0C0h-B0CFh) has its bank register written directly from then on,
;         in the window units 4F05h takes; every other card's window goes through
;         4F05h, reflected - a CPU reset each on a 286
; out: CF = 0
; kern_mega's arm ALONE (size pass vsp1, SPEC.md 20.18): the shipped image
; never ships on a kern_mega disk, refuses the verb, and so draws nothing in
; protected mode - which is what a kern_mega beside it already does with an
; image that predates the verb. With it go the selector twin in vx_prim, the
; dispi port in vx_setwin, vx_int10's protected-mode test and vx_dsel
; -----------------------------------------------------------------------------
%ifdef PKG_MEGA
vx_pm:
    or dx, dx
    jz .ok                      ; the question: yes
    mov [vx_kseg], es           ; the kernel, as its data selector...
    mov [vx_wsel], dx           ; ...window A as one, and the bank: the
    push ax                     ; dispi register takes 4F05h's DX as it is,
                                ; in the granularity the BIOS reported (Bochs
                                ; 2.7's is 32KB, vx_wsh 1)
    push dx
    mov dx, VX_DISPI_IX
    mov ax, VX_DISPI_ID
    out dx, ax
    inc dx
    in ax, dx
    and al, 0xF0
    cmp ax, 0xB0C0              ; B0C0h..B0CFh: a dispi interface
    jne .nod
    mov byte [vx_dispi], 1
.nod:
    pop dx
    pop ax
    cmp byte [vx_moded], 0      ; the direct register is proved IN A VBE MODE
    je .ok                      ; of ours (120.20): at the arming of a boot
    call vx_bkchk               ; one is up (vxp_setmode ran in real mode), at
                                ; a RUN-TIME attach the display is still VGA
.ok:                            ; 12h and no check may touch the chip
    clc
    ret
%endif

; vx_geom - vid_tab row VID_VESA (SPEC.md 39.2's nine words) and the kernel's
;           vx_bpp, from the chosen record (after INIT banked the kernel)
; clobbers: ax, bx, cx, si, di, es, flags (DF clear)
vx_geom:
    mov es, [vx_kseg]
    mov di, [vx_p_tabrow]
    cld
    mov ax, [vx_wsel]           ; seg: A000h, or kern_mega's selector over
    stosw                       ; it once VXV_PM has run
    mov ax, [vx_bpsl]
    stosw                       ; stride
    xor ax, ax
    stosw                       ; bmask
    stosw                       ; bshift
    mov ax, [vx_bpsl]
    stosw                       ; rowadd
    xor ax, ax
    stosw                       ; wrapbit
    stosw                       ; wrapfix
    mov ax, [vx_x]
    stosw                       ; cw
    mov ax, [vx_y]
    stosw                       ; ch
    mov di, [vx_p_ep]
    mov al, [vx_bpp]
    xor ah, ah
    mov [es:di+4], ax           ; ...and the kernel's vx_bpp, after vx_ep
    mov si, [vx_cur]
    call vx_encode              ; ...and vx_class, the LIVE record's class
    mov [es:di+6], cl           ; byte, for the Display page's greying
    ret

; -----------------------------------------------------------------------------
; vx_pick - VXV_PICK: DL/DH/CL = a class; choose again and re-publish the
;           geometry. After INIT only. Never refuses (120.2.3): a class the
;           card lacks is Auto
; -----------------------------------------------------------------------------
vx_pick:
    cmp word [vx_kseg], 0
    je vx_init.stc
    push ax                     ; the caller is CTRL.DRV's page handler, whose
    push bx                     ; DI and BP are the pane it goes on to paint
    push cx                     ; (SPEC.md 1's register discipline: nothing
    push dx                     ; but the documented outputs - here none)
    push si
    push di
    mov [vx_want], cl
    call vx_select
    call vx_publish
    call vx_geom
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret

; -----------------------------------------------------------------------------
; vx_next - VXV_NEXT: CL = a class; out CL/CH/DL/DH = the next offered class
;           in the table's order, its depth and its X/8, Y/8 - Auto (0) ->
;           the first record, the last -> Auto. CF = 1 when the class given
;           matched no record (the first is answered then, as for Auto).
;           AX, BX, SI and DI are KEPT: the walk spends SI and DI on the
;           table, and the caller's DI is the pane it paints the answer on
;           (the second cycle of a row drew its label off the pane)
; -----------------------------------------------------------------------------
vx_next_x:
    push ax
    push bx
    push si
    push di
    call vx_next
    pop di                      ; (pop writes no flags: CF is the answer's)
    pop si
    pop bx
    pop ax
    ret
vx_next:
    cmp byte [vx_nmodes], 0
    je .none
    or cl, cl
    jz .first                   ; Auto: the walk starts before the first
    call vx_find                ; SI = the record the class names...
    jnc .walk                   ; ...and the walk goes on from it
    call .first                 ; not offered: the first, and say so
    stc
    ret
.first:
    mov si, vx_modes - VM_SIZE
.walk:
    add si, VM_SIZE             ; the one after it...
    mov al, VM_SIZE
    mul byte [vx_nmodes]
    add ax, vx_modes            ; AX = the table's end
    cmp si, ax
    jae .none                   ; ...or Auto after the last
    push si                     ; ...SKIPPING A SHADOWED TWIN (SPEC.md
    call vx_encode              ; 120.6): a record whose class vx_find
    call vx_find                ; answers with ANOTHER record - a 15bpp mode
    pop ax                      ; beside its 16bpp twin, the deeper one
    xchg ax, si                 ; naming the class - is not a step of the
    cmp ax, si                  ; walk. Stepping onto it named the class
    jne .walk                   ; again, vx_find went back to the twin, and
                                ; the cycle looped between two classes for
                                ; ever on a card that lists the deep one
                                ; first (86Box's GD5428: 111h, 114h, 110h,
                                ; 113h - qa-ext D4)
    call .class
    clc
    ret
.none:
    xor dx, dx
    xor cx, cx                  ; (CF = 0)
    ret
; .class - SI = a record -> CL = its class byte, DL/DH = X/8, Y/8, CH = bpp
.class:
    call vx_encode              ; CL (CF = 1 cannot happen: vx_offer refused it)
    push cx
    call vx_decode              ; DL/DH = X/8, Y/8, CL = bpp
    mov ch, cl
    pop ax
    mov cl, al                  ; CL = the class byte, CH = the depth
    ret

; -----------------------------------------------------------------------------
; vx_info - VXV_INFO (SPEC.md 120.10): the card, or one offered record, in
;           registers (the caller's BX is the driver row and ES is the
;           kernel's, so there is no buffer to hand over). SI and DI are
;           outputs; BX is kept
; -----------------------------------------------------------------------------
vx_info:
    cmp cl, 0xFF
    je .card
    cmp cl, [vx_nmodes]
    jae .no                     ; (CF = 1)
    mov al, VM_SIZE
    mul cl
    add ax, vx_modes
    xchg ax, si                 ; SI = record i
    mov ax, [si+VM_BPSL]
    mul word [si+VM_Y]          ; DX:AX = bytes, under 4096 x 768
    add ax, 1023
    adc dx, 0
    mov cx, 1024
    div cx                      ; AX = KB, rounded up
    push ax
    call vx_encode              ; CL = the class byte
    mov ch, [si+VM_BPP]
    mov ax, [si+VM_X]
    mov dx, [si+VM_Y]
    mov di, [si+VM_MODE]
    pop si
    db 0xA8                     ; test al, imm8 - the stc below: CF = 0...
.no:
    stc                         ; ...and a jump here is CF = 1
    ret
.card:
    push bx
    push word [vx_cur]
    call vx_choose              ; [vx_cur] = Auto's pick...
    pop ax
    xchg ax, [vx_cur]           ; ...the running record put back, AX = the pick
    sub ax, vx_modes
    mov cl, 4
    shr ax, cl
    xchg ax, si                 ; SI = the recommended index
    mov ax, [vx_cur]
    sub ax, vx_modes
    shr ax, cl
    mov ch, al                  ; CH = the running index
    mov cl, [vx_nmodes]
    mov ax, [vx_vver]
    mov dx, [vx_vmem]
    pop bx
    clc
    ret

; -----------------------------------------------------------------------------
; vx_fsx - VXV_FSX (SPEC.md 120.16): the first 640x480x8 record, for a
;          fullscreen bracket's FSXM_VBE8. CL = 0 ASKS; CL = 1 SETS the mode
;          (4F02h, banked, the BIOS clears the screen) and writes its ROW -
;          FSI bytes 0..13 (fsx.inc's fsx_mtab layout, which it asserts):
;          window A (A000h or kern_mega's selector), 640, 480,
;          BytesPerScanLine, VXR_FSXF, 8, the 64KB pages the
;          surface spans, one display page, the 4F05h step of one 64KB page
; in:  CL; for the SET, DX:DI = the caller's FSI block (drv_call hands the
;      image ES = KERNEL_SEG, so the block's segment comes in DX)
; out: CF = 0: the ASK has a record (AH clobbered); the SET wrote the
;      row, DI past it (AX, DX, SI clobbered). CF = 1: no such record, or
;      4F02h failed (the mode untouched, nothing written). BX, CX, ES and BP
;      kept. The set runs through vx_int10: this image's stack. (The ASK's
;      AX/DX/SI/CL answers and the kernel's fsx_vbe that kept them went in
;      size pass vsp1 round 2: the row was the kernel's, and its fixup)
; -----------------------------------------------------------------------------
vx_fsx:
    push bx
    push cx                     ; (CH is fsx_mode's id across the call)
    push es
    mov ah, cl                  ; AH = the argument (CL)
    mov ch, [vx_nmodes]         ; (0 = the image never initialised: no record)
    mov si, vx_modes
.w:
    or ch, ch
    jz .no
    cmp word [si+VM_X], 640
    jne .n
    cmp word [si+VM_Y], 480
    jne .n
    cmp byte [si+VM_BPP], 8
    je .f
.n:
    add si, VM_SIZE
    dec ch
    jmp short .w
.f:
    dec ah                      ; only CL = 1 says "set"
    jnz .yes
    push dx                     ; the block's segment...
    push si
    push di
    mov bx, [si+VM_MODE]
    mov ax, VBE_SET
    call vx_int10
    pop di
    pop si
    pop es                      ; ...in ES for the row
    cmp ax, VBE_OK
    jne .no
    mov word [vx_win], 0xFFFF   ; (the window the BIOS left is not ours)
    mov byte [vx_cursaved], 0
    mov ax, [vx_wsel]           ; FSI_SEG: A000h, or the selector over it
    stosw                       ; kern_mega handed VXV_PM (mega_vfixall's,
    mov ax, 640                 ; the one its other rows carry)
    stosw                       ; FSI_W
    mov ax, 480
    stosw                       ; FSI_H
    xchg ax, bx                 ; (BX = 480 for the page count)
    mov ax, [si+VM_BPSL]
    stosw                       ; FSI_STRIDE
    mul bx
    add ax, 0xFFFF              ; DX = pages: the high word, plus one if the
    adc dx, 0                   ; low word is not zero
    mov ax, (8 << 8) | VXR_FSXF
    stosw                       ; FSI_FLAGS, FSI_BPP
    xchg ax, dx
    mov ah, 1
    stosw                       ; FSI_BANKS (the pages), FSI_PAGES (one)
    mov cl, [si+VM_WSH]
    mov ax, 1
    shl ax, cl
    stosw                       ; FSI_BSTEP
.yes:
    db 0xA8                     ; test al, imm8 - the stc below: CF = 0...
.no:
    stc                         ; ...and a jump here is CF = 1
    pop es                      ; (pops write no flag)
    pop cx
    pop bx
    ret

; =============================================================================
; THE PRIMITIVE ENTRY (SPEC.md 120.3.1)
;
; Far-called by the kernel's hook itself, `call far [vx_ep]` with the selector
; byte after it, so the FAR RETURN IS THE SELECTOR'S ADDRESS. Every register is
; saved into a frame BP addresses (SS), the selector is read through the
; return, DS becomes ours, and the body runs with the caller's registers
; intact. Before the body runs, the return is pointed where the kernel goes
; on: past the byte for a VX_CONT selector, and to VXB_KRET's kernel `ret`
; otherwise - which pops the hooked body's own return, so a VIDEXT body
; returns to its caller. Nothing after the body touches a flag but the pops,
; so its CF is the answer. On the way out every register comes back from the
; frame, so a body may clobber anything and a body that owes an output writes
; the frame.
;
;   [bp+0]  caller's BP     [bp-2]  DS   [bp-4]  ES   [bp-6]  AX   [bp-8]  BX
;   [bp+2]  ret off = the   [bp-10] CX   [bp-12] DX   [bp-14] SI   [bp-16] DI
;           selector's
;   [bp+4]  ret seg
; =============================================================================
F_DS    equ -2
F_ES    equ -4
F_AX    equ -6
F_BX    equ -8
F_CX    equ -10
F_DX    equ -12
F_SI    equ -14
F_DI    equ -16
%ifdef PKG_MEGA
VX_JTN      equ VX_BK           ; kern_mega keeps vid_bk's arm in line and
%else                           ; never sends VX_BK (vxabi.inc), so its
VX_JTN      equ VX_NSEL         ; image's table stops before that row
%endif

vx_prim:
    push bp
    mov bp, sp
    push ds
    push es
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    lds bx, [bp+2]              ; DS:BX = the selector: the far return
    mov al, [bx]
    mov bx, cs                  ; DS = ours from here: CS in real mode (an
%ifdef PKG_MEGA
    test bl, 4                  ; image's base is 512-aligned, so bit 2 of
    jz .rm                      ; its segment is clear), and on kern_mega in
    add bx, 8                   ; protected mode CS's DATA twin, the LDT entry
.rm:                            ; after the code alias (KERN-MEGA-PLAN 14.115)
%endif
    mov ds, bx
%ifdef PKG_MEGA
    mov [vx_dsel], ds           ; ...banked for a body whose DS is elsewhere
%endif
    inc word [bp+2]             ; a VX_CONT hook goes on past the byte...
    test al, VX_CONT
    jnz .on
    mov bx, [vx_p_kret]         ; ...any other to the kernel's `ret`, which
    mov [bp+2], bx              ; pops the hooked body's own return
.on:
    and al, VX_SELM
    cmp al, VX_JTN
    jae .refuse
    cbw                         ; (VX_SELM: AH = 0)
    add ax, ax
    xchg ax, bx
    mov bx, [vx_jt+bx]
    mov [vx_tgt], bx
    mov ax, [bp+F_AX]           ; the two registers the read spent, back
    mov bx, [bp+F_BX]
    call [vx_tgt]               ; the body: CF is its answer
    jmp short .out
.refuse:
    stc
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    pop es
    pop ds
    pop bp
    retf

vx_jt:
    dw vxp_fill                 ; VX_FILL
    dw vxp_gray                 ; VX_GRAY
    dw vxp_pat                  ; VX_PAT
    dw vxp_save                 ; VX_SAVE
    dw vxp_restore              ; VX_RESTORE
    dw vxp_fontchar             ; VX_FONTCHAR
    dw vxp_icon                 ; VX_ICON
    dw vxp_curput               ; VX_CURPUT
    dw vxp_curget               ; VX_CURGET
    dw vxp_curmove              ; VX_CURMOVE
    dw vxp_setmode              ; VX_SETMODE
    dw vxp_blit4                ; VX_BLIT4
    dw vxp_blit1                ; VX_BLIT1
    dw vxp_scroll               ; VX_SCROLL
    dw vxp_spans                ; VX_SPANS
    dw vxp_fontrun              ; VX_FONTRUN
    dw vxp_blitd                ; VX_BLITD
    dw vxp_blitp                ; VX_BLITP
%ifndef PKG_MEGA
    dw vxp_bk                   ; VX_BK: kern_big's and kern_emu's alone
%endif
%if ($ - vx_jt) / 2 != VX_JTN
  %error "vx_jt has drifted from vxabi.inc's selectors"
%endif

; -----------------------------------------------------------------------------
; VX_BK - vid_bk's packed-display arm (SPEC.md 120.12.4): SR01's SCREEN OFF,
;         bit 5, which gates the video signal in every mode a VGA-class card
;         has - Color Plane Enable reaches the 4bpp path alone, and a 15/16bpp
;         pixel bypasses the AC entirely. AL = 0 dark, nonzero lit; the other
;         bits kept. The kernel pushed the flags and cleared IF before the
;         hook, so index and data go out under one cli, as ext_seqblank's (the
;         arrow's planar paths write 3C4h too); vx_prim gives every register
;         back. Kernel-resident until size pass vsp1 round 3
; -----------------------------------------------------------------------------
%ifndef PKG_MEGA
vxp_bk:
    cmp al, 1
    sbb ah, ah
    and ah, 0x20                ; AH = 20h dark / 0 lit
    mov dx, 0x3C4
    mov al, 1
    out dx, al
    inc dx
    in al, dx
    and al, 0xDF
    or al, ah
    out dx, al
    ret
%endif

; =============================================================================
; THE WINDOW (SPEC.md 120.8)
; =============================================================================

; -----------------------------------------------------------------------------
; vx_setwin - make window DX current (a 64KB page number << [vx_wsh])
; in:  DX = the window number
; clobbers: flags only
; -----------------------------------------------------------------------------
vx_setwin:
    cmp dx, [cs:vx_win]         ; CS: the read loops run with DS on the window
    je .out
    push ax
    push bx
    push dx
    push ds
    VXOURS ds, ax               ; (DS may be VRAM: CS is read-only on kern_mega)
    mov [vx_win], dx
%ifdef PKG_MEGA
    cmp byte [vx_dispi], 0
    jne .port
%endif
    mov ax, VBE_WIN
    xor bx, bx                  ; BH = 0 set, BL = 0 window A
    call vx_int10
    cmp byte [vx_split], 0
    je .done
    mov ax, VBE_WIN             ; the split pair: window B (the read one) to
    mov bx, 1                   ; the same page - one aperture, two banks
    mov dx, [vx_win]            ; (the BIOS may have spent DX)
    call vx_int10
.done:
    pop ds
    pop dx
    pop bx
    pop ax
.out:
    ret
%ifdef PKG_MEGA
.port:                          ; kern_mega on a dispi VBE (vx_pm): the bank
    cmp byte [vx_dispi], 1
    jne .gdc
    mov bx, dx                  ; register itself, no reflection
    mov dx, VX_DISPI_IX
    mov ax, VX_DISPI_BANK
    out dx, ax
    inc dx
    mov ax, bx
    out dx, ax
    jmp short .done
.gdc:                           ; a chip whose register vx_bkchk proved
    call word [vx_bkw]          ; (120.20): its writer; clobbers AX, BX, DX
    jmp short .done
%endif

%ifdef PKG_MEGA

; -----------------------------------------------------------------------------
; The per-chip window writers and readers (SPEC.md 120.20), reached through
; [vx_bkw] and [vx_bkr] once vx_bkchk has proved them. Writer: in DX = the
; window (4F05h's units); clobbers AX, BX, DX; every index register put back.
; Reader: out AX = the register(s) as they stand; clobbers BX, DX.
; -----------------------------------------------------------------------------
vx_clw:                         ; Cirrus: graphics controller register 09h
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
    in al, dx                   ; the index the interrupted code had set
    push ax
    mov ah, bl
    mov al, VX_GR_OFS0
    out dx, ax                  ; index, then data
    pop ax
    out dx, al                  ; ...and its index back
    ret
vx_clr:
    mov dx, VX_GDC_IX
    in al, dx
    push ax
    mov al, VX_GR_OFS0
    out dx, al
    inc dx
    in al, dx
    mov bl, al
    dec dx
    pop ax
    out dx, al
    mov al, bl
    xor ah, ah
    ret

vx_tvw:                         ; Trident, GR0F bit 2 set: the page port, 3D8h
    mov al, dl                  ; (3B8h on a monochrome-addressed card), raw
    mov dx, [vx_crtp]
    add dx, 4
    out dx, al
    ret
vx_tvr:
    mov dx, [vx_crtp]
    add dx, 4
    in al, dx
    xor ah, ah
    ret

vx_tsw:                         ; Trident, bit 2 clear: SR0Eh in the new mode,
    mov bl, dl                  ; its low nibble the page with bit 1 inverted
    mov dx, VX_SR_IX
    in al, dx
    push ax
    mov al, VX_SR_VER
    out dx, al
    inc dx
    in al, dx                   ; a read of 0Bh selects the new definitions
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
vx_tsr:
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
    mov bl, al
    dec dx
    pop ax
    out dx, al
    mov al, bl
    xor ah, ah
    ret

vx_s3w:                         ; S3: CRTC 35h's low nibble and CRTC 51h's bits
    mov bx, dx                  ; 3..2 (the window's bits 5..4), each read,
    mov dx, [vx_crtp]           ; masked and written so the rest stays. The
    in al, dx                   ; unlock goes first every time: the BIOS's own
    push ax                     ; 4F05h locks the registers again behind it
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
vx_s3r:
    mov dx, [vx_crtp]
    in al, dx
    push ax
    mov al, VX_S3_BANK
    out dx, al
    inc dx
    in al, dx
    and al, 0x0F
    mov bl, al
    dec dx
    mov al, VX_S3_BANKH
    out dx, al
    inc dx
    in al, dx
    and al, 0x0C
    mov bh, al
    dec dx
    pop ax
    out dx, al
    mov ax, bx                  ; BL (CRTC 35h) in AL, BH (51h) in AH
    ret

vx_etw:                         ; Tseng ET4000/W32: 3CDh = the write bank in its
    mov bx, dx                  ; low nibble and the read bank in its high one
    mov al, bl                  ; (the split pair: BOTH, equal), 3CBh bits 0 and
    and al, 0x0F                ; 4 the same two banks' bit 4 - read-modify-write
    mov ah, 0x11                ; so the register's other bits stay
    mul ah                      ; AL = the nibble in both halves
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
vx_etr:                         ; AL = 3CDh, AH = 3CBh's bits 0 and 4
    mov dx, 0x03CB
    in al, dx
    and al, 0x11
    mov ah, al
    mov dl, 0xCD
    in al, dx
    ret

vx_m64w:                        ; Mach64: MEM_VGA_WP_SEL and MEM_VGA_RP_SEL, two
    mov ax, dx                  ; 32KB halves each (I/O 56ECh/56EEh, 5AECh/
    add ax, ax                  ; 5AEEh): a 64KB window W is the pages 2W, 2W+1
    mov bl, al                  ; for the write halves and again for the read
    mov dx, 0x56EC              ; ones - the split pair set together
    out dx, al
    mov dl, 0xEE
    inc al
    out dx, al
    mov al, bl
    mov dx, 0x5AEC
    out dx, al
    mov dl, 0xEE
    inc al
    out dx, al
    ret
vx_m64r:                        ; AL = WP0 + 3*WP1, AH = RP0 + 3*RP1 (a weighted
    mov dx, 0x56EC              ; sum: a swap of the halves, a stale half, any
    call .pair                  ; one byte wrong shows)
    mov bl, al
    mov dx, 0x5AEC
    call .pair
    mov ah, al
    mov al, bl
    ret
.pair:                          ; DX = xxECh -> AL = [xxECh] + 3*[xxEEh]
    in al, dx
    mov ah, al
    mov dl, 0xEE
    in al, dx
    add ah, al
    add al, al
    add al, ah
    ret
vx_w64p:                        ; ET4000/W32 and Mach64 count in 64KB windows:
    mov al, [vx_wsh]            ; a smaller granularity is refused (the BIOS's
    cmp al, 1                   ; 4F05h keeps it)
    cmc
    ret

; -----------------------------------------------------------------------------
; The per-chip preparation, in protected mode, after the mode is set: CF = 1
; refuses the chip (it keeps 4F05h for the life of the mode). May clobber AX..DX.
; -----------------------------------------------------------------------------
vx_clp:                         ; Cirrus: unlock, then GR0B for the unit
    mov dx, VX_SR_IX
    mov ax, VX_SR_UNLK
    out dx, ax
    mov dx, VX_GDC_IX
    mov al, VX_GR_MODE
    out dx, al
    inc dx
    in al, dx                   ; GR0B
    mov ah, 4                   ; the shift for 4KB units: 6 - wsh - 2
    test al, 0x20
    jz .u
    sub ah, 2                   ; ...16KB units: two fewer
.u: sub ah, [vx_wsh]
    mov [vx_bsh], ah
    shr al, 1                   ; bit 0: dual-page, GR0A takes the other half
    ret                         ; (CF = that bit)
vx_tvp:                         ; Trident: GR0F says which register is the page -
    mov dx, 1                   ; once the BIOS has banked (its 4F05h turns
    call vx_bkbios              ; the page port on, if it uses it)
    mov dx, VX_GDC_IX
    mov al, VX_GR_TCTL
    out dx, al
    inc dx
    in al, dx
    shr al, 1
    jc .no                      ; bit 0, separate read page: not proven
    shr al, 1
    shr al, 1
    jc .ok                      ; bit 2: the page port, the table's default
    mov word [vx_bkw], vx_tsw
    mov word [vx_bkr], vx_tsr
.ok:
    clc
    ret
.no:
    stc
    ret
vx_s3p:                         ; S3: nothing to prepare (vx_s3w unlocks)
    clc
    ret

vx_chtab:                       ; by [vx_chip] - 1: prepare, write, read
    dw vx_clp, vx_clw, vx_clr
    dw vx_tvp, vx_tvw, vx_tvr
    dw vx_s3p, vx_s3w, vx_s3r
    dw vx_w64p, vx_etw, vx_etr
    dw vx_w64p, vx_m64w, vx_m64r

; -----------------------------------------------------------------------------
; vx_bkchk - in protected mode on an identified chip: prepare it, then PROVE
;            that writing its register yourself leaves what the BIOS's 4F05h
;            leaves, for two windows (3 pages up, and the last 64KB of the
;            card). The BIOS sets window 0, the driver writes W, the BIOS sets
;            W: the reads must be equal and must differ from window 0's.
;            Equal: vx_dispi = 2 (the direct register). Anything else: the
;            BIOS's 4F05h, as it was
; in:  DS = ours. Preserves every register; leaves [vx_win] cleared and the
;      chip's extension registers unlocked
; -----------------------------------------------------------------------------
vx_bkchk:
    cmp byte [vx_chip], 0
    je .ret
    cmp byte [vx_dispi], 1
    je .ret                     ; a dispi VBE (Bochs/QEMU) is banked already
    cmp word [vx_wsel], VX_WSEG
    je .ret                     ; real mode: 4F05h, always (120.8)
    push ax
    push bx
    push cx
    push dx
    push si
    mov byte [vx_dispi], 0      ; the BIOS's, while it is being asked
    mov dx, VX_SR_IX
    in al, dx
    push ax                     ; the three indexes, put back at the end
    mov dx, VX_GDC_IX
    in al, dx
    push ax
    mov dx, 0x03CC
    in al, dx                   ; Miscellaneous Output: bit 0 = colour ports
    mov word [vx_crtp], 0x03D4
    test al, 1
    jnz .col
    mov byte [vx_crtp], 0xB4
.col:
    mov dx, [vx_crtp]
    in al, dx
    push ax
    mov al, [vx_chip]           ; SI -> the chip's row (6 bytes)
    mov ah, 6
    mul ah
    xchg ax, si
    add si, vx_chtab - 6
    mov ax, [si+2]
    mov [vx_bkw], ax
    mov ax, [si+4]
    mov [vx_bkr], ax
    call word [si]
    jc .no
    mov cl, [vx_wsh]
    mov dx, 3
    shl dx, cl                  ; window 3 pages up, in 4F05h's units
    call vx_bkone
    jc .no
    mov ax, [vx_y]              ; the last window the SCREEN reaches (a window
    mul word [vx_bpsl]          ; past the mode's own memory is not one the BIOS
    mov ax, dx                  ; is bound to express: a Cirrus's 4KB unit
    mov bx, [vx_vmem]           ; overflows GR09's byte beyond 1MB), and no
    dec bx                      ; further than the card
    cmp ax, bx
    jbe .lw
    mov ax, bx
.lw:
    cmp ax, 4
    jb .done                    ; (a screen of 256KB: the one window is the proof)
    mov dx, ax
    mov cl, [vx_wsh]
    shl dx, cl
    push ax
    call vx_bkone
    pop ax
    jc .no
.hb:                            ; ...and the highest of them ALONE: a bit that
    mov dx, ax                  ; lands in the wrong place when all are set
    dec dx                      ; lands in the right one anyway
    and dx, ax
    jz .hbd
    mov ax, dx
    jmp short .hb
.hbd:
    mov dx, ax
    mov cl, [vx_wsh]
    shl dx, cl
    call vx_bkone
    jc .no
.done:
    mov byte [vx_dispi], 2
.no:
    mov word [vx_win], 0xFFFF   ; the BIOS's window is not the driver's
    mov dx, [vx_crtp]
    pop ax
    out dx, al
    mov dx, VX_GDC_IX
    pop ax
    out dx, al
    mov dx, VX_SR_IX
    pop ax
    out dx, al
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    ret

; vx_bkone - one proof: DX = the window W. CF = 1: the register is not the BIOS's.
;   R0: the BIOS at window 0; R2: the driver's write of W; R3: the BIOS back at
;   window 0 (it must undo the driver's write: the register is the BIOS's own);
;   R1: the BIOS at W. R3 = R0, R1 = R2 and R1 != R0
vx_bkone:
    mov [vx_bkt], dx
    xor dx, dx
    call vx_bkbios
    call word [vx_bkr]
    push ax                     ; R0
    mov dx, [vx_bkt]
    call word [vx_bkw]
    call word [vx_bkr]
    push ax                     ; R2
    xor dx, dx
    call vx_bkbios
    call word [vx_bkr]          ; R3
    pop bx
    pop dx
    cmp ax, dx
    jne .bad
    push dx
    push bx
    mov dx, [vx_bkt]
    call vx_bkbios
    call word [vx_bkr]          ; R1
    pop bx
    pop dx
    cmp ax, bx
    jne .bad
    cmp ax, dx
    je .bad                     ; (a write that changed nothing proves nothing)
    clc
    ret
.bad:
    stc
    ret
vx_bkbios:                      ; the BIOS sets window DX (reflected, once - or
    push dx                     ; twice on a split pair, A then B)
    xor bx, bx
    mov ax, VBE_WIN
    call vx_int10
    cmp byte [vx_split], 0
    je .bk1
    pop dx                      ; (the BIOS may have spent DX)
    push dx
    mov ax, VBE_WIN
    mov bx, 1
    call vx_int10
.bk1:
    pop dx
    ret

%endif

; -----------------------------------------------------------------------------
; vx_int10 - int 10h, ON THIS IMAGE'S OWN STACK (KERN-MEGA-PLAN 14.115)
; in/out: int 10h's; DS = ours (every caller has it: attach, vx_setwin,
;         VX_SETMODE). Clobbers what int 10h does and nothing more
;
; A VBE BIOS IS A DEEP CALL. Bochs's vgabios - compiled C - took 4F01h ~650
; bytes below the kernel's frame at boot, and task 0's stack is 512 bytes
; with mem_tab's tail and the menu bar's cells under it in `.lowbss`: the
; probe overwrote the last five heap records, the next compaction called a
; "relocation proc" at a segment that was a pushed register, and kern_mega's
; boot ran zeros to EIP 10000h - a #GP the ROM's int 0Dh answered as IRQ5,
; forever (17GB of log in a minute). The kernel was never the one to fix:
; QEMU's SeaVGABIOS hops to a stack of its own for exactly this reason, and
; nothing promises a real card does. So this image hops: SS:SP onto the top
; of a buffer of its own - the scroll's 2KB bounce while attach probes (it is
; unused until a mode is set), and the 768 bytes of the probe's two buffers
; after it (dead from then on) - and back. The kernel already treats a
; foreign SS as a ROM's (sch_switch does not switch, the mouse and chain ISRs
; load their own SS). NOT NESTED: an ISR's hook that lands here while a call
; is out on this stack goes through on the stack it has. NOT IN PROTECTED
; MODE: kern_mega reflects int 10h onto the reflection's own stack, and a
; dispi card is never asked at all (vx_setwin)
; -----------------------------------------------------------------------------
vx_int10:
    push bp                     ; BP KEPT ON EVERY PATH (SPEC.md 120.3.4):
                                ; Bochs's vgabios hands it back changed from
                                ; 4F05h (916Dh, measured), and every body
                                ; reads its frame through BP - the hop below
                                ; kept it only on .direct, so on Bochs each
                                ; row that opened with a bank switch read its
                                ; SOURCE through [bp+F_ES] = A000h (fix-mega
                                ; F2: 800x600x16, a wallpaper row black)
    cmp byte [cs:vx_onstk], 0
    jne .direct                 ; a hook inside a hop: the stack it has
%ifdef PKG_MEGA
    cmp word [cs:vx_wsel], VX_WSEG
    jne .direct                 ; kern_mega, protected: reflected
%endif
    pushf
    pop word [vx_ofl]           ; the caller's IF, for the call and after it
    cli
    mov [vx_oss], ss
    mov [vx_osp], sp
    inc byte [vx_onstk]
    push ds
    pop ss                      ; (`pop ss` holds off an interrupt one
    mov sp, [vx_stktop]         ; instruction, and IF is clear anyway)
    push word [vx_ofl]
    popf
    int 0x10                    ; (a BIOS keeps DS)
    cli
    mov ss, [vx_oss]
    mov sp, [vx_osp]
    dec byte [vx_onstk]
    push word [vx_ofl]
    popf
    pop bp
    ret
.direct:
    int 0x10
    pop bp
    ret

; vx_nextwin - the window after the current one (a run crossed its edge)
vx_nextwin:
    push dx
    push cx
    mov dx, 1
    mov cl, [cs:vx_wsh]
    shl dx, cl                  ; one 64KB page's worth of windows
    add dx, [cs:vx_win]
    call vx_setwin
    pop cx
    pop dx
    ret

; -----------------------------------------------------------------------------
; vx_addr - the window and the in-window offset of pixel (AX, BX)
; in:  AX = x, BX = y (both on the display)
; out: DI = the offset, ES = the window's segment, the window set
; clobbers: ax, dx, flags
; -----------------------------------------------------------------------------
vx_addr:
    push cx
    push bx
    cmp byte [cs:vx_bpp], 8
    je .b8
    add ax, ax                  ; two bytes a pixel
.b8:
    xchg ax, bx                 ; AX = y, BX = x in bytes
    mul word [cs:vx_bpsl]       ; DX:AX = y * stride
    add ax, bx
    adc dx, 0                   ; DX = the 64KB page
    mov cl, [cs:vx_wsh]
    shl dx, cl
    mov di, ax
    call vx_setwin
    mov es, [cs:vx_wsel]        ; window A: A000h, or kern_mega's selector
    pop bx
    pop cx
    ret

; VXW - after one stosb/stosw: DI wrapped to 0 means the next byte is in the
;       next window (the row is at most 4096 bytes, so at most one wrap a row)
%macro VXW 0
    or di, di
    jnz %%ok
    call vx_nextwin
%%ok:
%endmacro

; ...and the same for a READ cursor in SI (DS = the window there)
%macro VXWS 0
    or si, si
    jnz %%ok
    call vx_nextwin
%%ok:
%endmacro

; -----------------------------------------------------------------------------
; vx_rowfill - CX pixels of colour AL from ES:DI, with the window edge handled
; in:  ES:DI set by vx_addr, CX = pixels (> 0), AL = the colour index
; clobbers: ax, cx, di, flags
; -----------------------------------------------------------------------------
vx_rowfill:
    push bx
    cmp byte [cs:vx_bpp], 8
    jne .w16
    mov bx, di                  ; bytes: does DI + CX carry?
    add bx, cx
    jnc .one8
    ; straddle: BX = bytes past the edge, CX - BX = bytes before it. AL is
    ; the colour throughout: `rep stosb` and vx_nextwin keep it
    push bx
    sub cx, bx
    rep stosb
    call vx_nextwin
    xor di, di
    pop cx
.one8:
    rep stosb
    pop bx
    ret
.w16:
    xor ah, ah
    mov bx, ax
    add bx, bx
    mov ax, [cs:vx_pal16+bx]    ; AX = the RGB word
    mov bx, cx                  ; DI + 2*CX, as 2*CX first: CX is at most
    add bx, bx                  ; 1,024 pixels, so only the add of DI can
    add bx, di                  ; carry. (DI + CX first lost the carry of a
    jnc .one16                  ; run more than half past the edge, which
    push bx                     ; then wrapped onto the window's own first
    shr bx, 1                   ; bytes - until driver size pass 1)
    sub cx, bx                  ; words past the edge, and before it
    rep stosw
    call vx_nextwin
    xor di, di
    pop cx
    shr cx, 1
.one16:
    rep stosw
    pop bx
    ret

; -----------------------------------------------------------------------------
; vx_rowcopy - CX BYTES from DS:SI to ES:DI, with the window edge handled:
;              one `rep movsb` to the edge, the next window, the rest. The
;              per-byte `VXW` test it replaces halved the depth blit and the
;              restore against the fill on a 486 (SPEC.md 120.8: 246 us a
;              1,248-byte row against the fill's 117)
; in:  ES:DI set by vx_addr, DS:SI the source, CX = bytes (> 0)
; clobbers: cx, si, di, flags
; -----------------------------------------------------------------------------
vx_rowcopy:
    push bx
    mov bx, di
    add bx, cx
    jnc .one                    ; DI + CX does not carry: one run
    push bx                     ; BX = bytes past the edge
    sub cx, bx
    call .run
    call vx_nextwin
    xor di, di
    pop cx
.one:
    call .run
    pop bx
    ret
.run:                           ; CX bytes: words, then the odd byte (a 486
    shr cx, 1                   ; moves a word a cycle under `rep movsw` and a
    rep movsw                   ; byte a cycle under `rep movsb`)
    adc cx, cx
    rep movsb
    ret

; -----------------------------------------------------------------------------
; vx_rowread - vx_rowcopy for a READ: CX BYTES from DS:SI, the window, to
;              ES:DI, with the window edge the SOURCE's (driver size pass 1:
;              the save and the scroll's read half moved a byte or word and
;              tested the edge after each, which crossed it at the same byte -
;              the same bytes, the same window switches, an edge ending the
;              row included). NOT the arrow's: its save-under and restore
;              keep their byte loops, which reach vx_nextwin six bytes
;              shallower on the mouse ISR's private stack (SPEC.md 120.3.3)
; in:  DS:SI set off vx_addr, ES:DI the destination, CX = bytes (> 0)
; clobbers: cx, si, di, flags
; -----------------------------------------------------------------------------
vx_rowread:
    push bx
    mov bx, si
    add bx, cx
    jnc .one                    ; SI + CX does not carry: one run
    push bx                     ; BX = bytes past the edge
    sub cx, bx
    call vx_rowcopy.run
    call vx_nextwin             ; (DS is the window: it reads through CS)
    xor si, si
    pop cx
.one:
    call vx_rowcopy.run
    pop bx
    ret

; -----------------------------------------------------------------------------
; vx_px - put colour AL at ES:DI, advancing DI (and the window) one pixel
; in:  AL = the colour index; ES:DI the pixel
; clobbers: flags (AX kept)
; -----------------------------------------------------------------------------
vx_px:
    cmp byte [cs:vx_bpp], 8
    jne .w16
    stosb
    VXW
    ret
.w16:
    push ax
    push bx
    xor ah, ah
    mov bx, ax
    add bx, bx
    mov ax, [cs:vx_pal16+bx]
    stosw
    VXW
    pop bx
    pop ax
    ret

; vx_skip - step DI past one pixel without writing it
vx_skip:
    inc di
    cmp byte [cs:vx_bpp], 8
    je .k
    inc di
.k:
    VXW
    ret

; -----------------------------------------------------------------------------
; vx_clip - clip the rect AX/BX/CX/DX (x1,y1,x2,y2 inclusive, signed) to the
;           display
; out: CF = 1 nothing left; else CF = 0, AX/BX = the clipped x1/y1, and
;      DX = [vx_rows] = its rows, CX = [vx_w] = its pixels a row - the six
;      instructions each of its four callers ran after it, run here once
; -----------------------------------------------------------------------------
vx_clip:
    or ax, ax
    jns .x1
    xor ax, ax
.x1:
    or bx, bx
    jns .y1
    xor bx, bx
.y1:
    cmp cx, [vx_x]
    jl .x2
    mov cx, [vx_x]
    dec cx
.x2:
    cmp dx, [vx_y]
    jl .y2
    mov dx, [vx_y]
    dec dx
.y2:
    cmp ax, cx
    jg .none
    cmp bx, dx
    jg .none
    sub dx, bx
    inc dx
    mov [vx_rows], dx           ; DX = rows
    sub cx, ax                  ; (CF = 0: 0 <= x1 <= x2, so no borrow)
    inc cx
    mov [vx_w], cx              ; CX = pixels a row
    ret
.none:
    stc
    ret

; =============================================================================
; THE BODIES
; =============================================================================

; -----------------------------------------------------------------------------
; VX_FILL - vga_solid_rect: AX/BX/CX/DX the rect, [gfx_color] the ink,
;           [vga_xorm] 0 = replace, else XOR the index with it
; -----------------------------------------------------------------------------
vxp_fill:
    call vx_clip
    jc .out
    push ax
    push ds
    mov ds, [vx_kseg]
    mov si, [cs:vx_p_color]
    mov al, [si]                ; the ink
    mov si, [cs:vx_p_xorm]
    mov ah, [si]                ; the XOR mask
    pop ds
    and al, 15
    mov [vx_ink], ax
    pop ax
.row:
    push ax                     ; (vx_addr keeps BX and CX)
    call vx_addr                ; ES:DI = (x1, y)
    pop ax
    mov cx, [vx_w]
    cmp byte [vx_ink+1], 0
    jne .xor
    push ax
    mov al, [vx_ink]
    call vx_rowfill
    pop ax
    jmp short .next
.xor:
    cmp byte [vx_bpp], 8
    jne .xor16
.xpx8:
    mov dl, [es:di]
    xor dl, [vx_ink+1]
    mov [es:di], dl
    inc di
    VXW
    loop .xpx8
    jmp short .next
.xor16:                         ; a word's index is found in the table, XORed
    mov dx, [es:di]             ; and looked up again (SPEC.md 120.1)
    push dx
    call vx_rgb2ix              ; DL = the index of the word in DX
    pop si                      ; SI = the word
    jc .unk
    xor dl, [vx_ink+1]
    push ax
    mov al, dl
    call vx_px
    pop ax
    loop .xor16
    jmp short .next
.unk:                           ; NOT one of the sixteen (a wallpaper's own
    not si                      ; colour, SPEC.md 120.25): its complement, so
    mov dx, si                  ; that XOR twice is the word again - unless
    call vx_rgb2ix              ; that is one of the sixteen (the pixel would
    jnc .ks                     ; come back as an index): then it is left alone
    mov [es:di], si
.ks:
    inc di
    inc di
    VXW
    loop .xor16
.next:
    inc bx
    dec word [vx_rows]
    jnz .row
.out:
    clc
    ret

; vx_rgb2ix - DX = an RGB word -> DL = the desktop index that packs to it
;             (CF = 1 and 0 when none does)
vx_rgb2ix:
    push bx
    push cx
    mov bx, vx_pal16
    mov cx, 16
.n:
    cmp dx, [bx]
    je .hit
    inc bx
    inc bx
    loop .n
    xor dl, dl
    stc                         ; CF = 1: none does (and DL = 0)
    jmp short .o
.hit:
    mov dl, 16
    sub dl, cl                  ; (CF = 0)
.o:
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; VX_GRAY - gfx_fill_gray_raw: (x+y) even = white, odd = black (SPEC.md 5)
; -----------------------------------------------------------------------------
vxp_gray:
    call vx_clip                ; [vx_rows], [vx_w]
    jc .out
.row:
    push ax                     ; (vx_addr keeps BX and CX)
    call vx_addr
    pop ax
    push ax                     ; x, for the next row
    add al, bl                  ; bit 0 = the first pixel's parity:
    and al, 1                   ; even -> 15, odd -> 0
    dec ax
    and al, 15
    mov cx, [vx_w]
.px:
    call vx_px                  ; (AX kept)
    xor al, 15                  ; the parity flips a pixel (size pass vsp1:
    loop .px                    ; the colour was decided again each pixel)
    pop ax
    inc bx
    dec word [vx_rows]
    jnz .row
.out:
    clc
    ret

; -----------------------------------------------------------------------------
; VX_PAT - gfx_fill_pat_raw: the eight bytes at the kernel's [gfx_pat]; row y
;          takes byte (y & 7), bit 7 is x = 0 mod 8, a set bit is WHITE
; -----------------------------------------------------------------------------
vxp_pat:
    call vx_clip                ; [vx_rows], [vx_w] - BEFORE the copy spends
    jc .out                     ; CX: a width cut from its leftover 0 was -103
    push ds                     ; pixels, which the row loop drew as 65,433
    push es                     ; across the desktop
    push ds
    pop es                      ; ES = ours, the copy's destination
    mov si, [vx_p_pat]
    mov ds, [vx_kseg]
    mov si, [si]                ; SI = the kernel's eight bytes
    mov di, vx_patbuf
    mov cx, 4
    cld
    rep movsw                   ; copied, so the row loop reads them through CS
    pop es
    pop ds
.row:
    push ax                     ; (vx_addr keeps BX and CX)
    call vx_addr
    pop ax
    mov si, bx
    and si, 7
    mov dh, [vx_patbuf+si]      ; this row's byte...
    mov cx, ax
    and cl, 7
    rol dh, cl                  ; ...turned so bit 7 is the first pixel's
    mov cx, [vx_w]
.px:
    push ax
    mov al, 15
    rol dh, 1                   ; CF = this pixel's bit; eight on, the byte is
    jc .white                   ; where it started (size pass vsp1: a shift
    xor al, al                  ; built the bit's mask a pixel)
.white:
    call vx_px
    pop ax
    loop .px
    inc bx
    dec word [vx_rows]
    jnz .row
.out:
    clc
    ret

; -----------------------------------------------------------------------------
; VX_SAVE - vga_save_vram: AX/BX/CX/DX the rect, ES:DI the buffer; DI advanced
;           past the data (SPEC.md 5.3). x1 is rounded down and x2 up to the
;           byte column, as the kernel's is, and the buffer is sized by the
;           kernel at (span bytes) x rows x [vga_pn]: full depth when vga_pn is
;           the bpp - one byte or word a pixel, row-major - and ONE BIT a pixel
;           when vga_pn is 1 (SPEC.md 11.96.17's one-plane window: only colours
;           0 and 15, so a bit says which)
; -----------------------------------------------------------------------------
vxp_save:
    call vx_sr_setup            ; clips, aligns, [vx_rows], [vx_w] (pixels),
    jc .out                     ; [vx_one] = the one-plane arm; AX/BX = x1/y1
    mov si, [bp+F_DI]           ; the buffer cursor (ES = the caller's)
    mov [vx_buf], si
.row:
    push ax                     ; (vx_addr keeps BX, and the row's loops
    push es                     ; do not touch it)
    call vx_addr                ; ES:DI = the row's first pixel in VRAM
    mov si, di
    mov ax, es
    pop es                      ; ES:DI = the buffer again
    mov di, [vx_buf]
    push ds
    mov ds, ax                  ; DS:SI = VRAM
    mov cx, [cs:vx_w]
    cmp byte [cs:vx_one], 0
    jne .one
    cmp byte [cs:vx_bpp], 8
    je .cb
    add cx, cx                  ; bytes a row
.cb:
    call vx_rowread             ; one rep to the edge, the next window, the rest
    jmp short .rdone
.one:                           ; 8 pixels -> 1 byte, bit 7 the leftmost
    mov dl, 0
    mov dh, 8
.op:
    shl dl, 1
    cmp byte [cs:vx_bpp], 8
    jne .o16
    lodsb
    VXWS
    or al, al
    jz .oz
    or dl, 1
    jmp short .oz
.o16:
    lodsw
    VXWS
    or ax, ax
    jz .oz
    or dl, 1
.oz:
    dec dh
    jnz .onext
    mov al, dl
    stosb
    mov dh, 8
    mov dl, 0
.onext:
    loop .op
.rdone:
    pop ds
    mov [vx_buf], di
    pop ax
    inc bx
    dec word [vx_rows]
    jnz .row
    mov ax, [vx_buf]
    mov [bp+F_DI], ax           ; the output: DI past the data
.out:
    clc
    ret

; -----------------------------------------------------------------------------
; VX_RESTORE - vga_restore_vram: the rect, ES:SI the buffer; SI advanced.
;              Honours the SUB-RECT restore (SPEC.md 5.8): the kernel's
;              [gfx_sub_st]/[gfx_sub_rs] are in bytes of its 1bpp-per-plane
;              layout, so they scale by the bytes a saved byte column takes
;              here - [vx_bpp] at full depth, 1 on the one-plane arm.
;              ...and DISARMS it, as the planar body's exit (gfx_sub_off)
;              does and this hook replaces: a sub-rect is ONE restore. Read
;              and zeroed BEFORE the clip, so an empty rect disarms too. Left
;              armed, the next WHOLE restore - a menu's save-under - was put
;              back from a stale offset and row step: noise (SPEC.md 5.8)
; -----------------------------------------------------------------------------
vxp_restore:
    push bx                     ; (BX is y1 into vx_sr_setup)
    push ds
    mov ds, [vx_kseg]
    mov bx, [cs:vx_p_sub]
    xor si, si
    mov [bx+4], si              ; gfx_sub_ps (the planar plane skip: unused
    xchg si, [bx]               ; here), gfx_sub_st...
    xor di, di
    xchg di, [bx+2]             ; ...and gfx_sub_rs, each taken and zeroed
    pop ds
    pop bx
    push si                     ; vx_sr_setup spends SI
    push di
    call vx_sr_setup
    pop dx                      ; DX = rs, CX = st (pops keep CF)
    pop cx
    jc .out
    mov si, [bp+F_SI]
    ; --- the sub-rect offsets, scaled ----------------------------------------------
    mov ax, dx
    mul word [vx_sc1]           ; AX = rs * scale ([vx_sc1] is vx_sr_setup's)
    mov [vx_rs], ax
    mov ax, cx
    mul word [vx_sc1]
    add si, ax                  ; SI += st * scale
    mov [vx_buf], si
    mov ax, [vx_x1]             ; x1 again: the arithmetic above spent AX
.row:
    push ax                     ; (vx_addr, vx_rowcopy and vx_px keep BX)
    call vx_addr                ; ES:DI = VRAM
    push ds
    mov ds, [bp+F_ES]           ; DS:SI = the buffer
    mov si, [cs:vx_buf]
    mov cx, [cs:vx_w]
    cmp byte [cs:vx_one], 0
    jne .one
    cmp byte [cs:vx_bpp], 8
    je .cb
    add cx, cx                  ; bytes a row
.cb:
    call vx_rowcopy             ; one rep to the edge, the next window, the rest
    jmp short .rdone
.one:
    mov dh, 0                   ; bits left in DL
.op:
    or dh, dh
    jnz .bit
    lodsb
    mov dl, al
    mov dh, 8
.bit:
    shl dl, 1
    mov al, 0
    jnc .put
    mov al, 15
.put:
    call vx_px
    dec dh
    loop .op
.rdone:
    add si, [cs:vx_rs]
    pop ds
    mov [vx_buf], si
    pop ax
    inc bx
    dec word [vx_rows]
    jnz .row
    mov ax, [vx_buf]
    mov [bp+F_SI], ax
.out:
    clc
    ret

; -----------------------------------------------------------------------------
; vx_sr_setup - the save/restore geometry: clip, round x1 down and x2 up to
;               the byte column, and read the one-plane arm
; in:  AX/BX/CX/DX the rect
; out: CF = 1 empty; else AX/BX = x1/y1, [vx_w] pixels a row (a multiple of
;      8), [vx_rows], [vx_one] = 1 when [vga_pn] is 1, [vx_sc1] = the scale
; -----------------------------------------------------------------------------
vx_sr_setup:
    and al, 0xF8
    or cl, 7
    call vx_clip                ; [vx_rows], [vx_w]
    jc .out
    mov [vx_x1], ax
    push ds
    mov ds, [vx_kseg]
    mov si, [cs:vx_p_pn]
    mov cl, [si]                ; vga_pn: the planes a save walks
    pop ds
    xor ax, ax
    cmp cl, 1
    jne .full
    inc ax                      ; the one-plane arm: [vx_one] = 1, scale 1
    mov [vx_one], al
    jmp short .sc
.full:
    mov [vx_one], al            ; full depth: [vx_one] = 0, scale the bpp
    mov al, [vx_bpp]
.sc:
    mov [vx_sc1], ax
    mov ax, [vx_x1]             ; the clipped x1, on the grid (a clip to 0 is)
    clc
.out:
    ret

; -----------------------------------------------------------------------------
; VX_FONTCHAR - font_char's planar arm: CX = x, DX = y + r0, SI = the glyph's
;               row r0 in the kernel's [font_seg], [wm_clip_r0] = (r0, rows),
;               [wm_clip_cm] the column mask, [gfx_color] the ink. The kernel
;               has clipped: x <= cw-8 and the rows fit (SPEC.md 6)
; -----------------------------------------------------------------------------
vxp_fontchar:
    push ds
    mov ds, [vx_kseg]
    mov bx, [cs:vx_p_clipr0]
    mov ax, [bx]                ; AL = r0, AH = rows
    mov bx, [cs:vx_p_clipcm]
    mov bl, [bx]                ; BL = the column mask
    mov di, [cs:vx_p_color]
    mov bh, [di]                ; BH = the ink
    mov di, [cs:vx_p_font]
    mov di, [di]                ; DI = font_seg
    pop ds
    mov [vx_ink], bx            ; mask, ink
    mov [vx_fseg], di
    mov [vx_rows], ax           ; (AL = r0 unused, AH = rows)
    or ah, ah
    jz .out
    mov [vx_glyph], si
    mov ax, cx
    mov bx, dx
.row:
    push ax                     ; x, for the next row (vx_addr keeps BX, CX)
    call vx_addr
    push ds
    mov ds, [vx_fseg]
    mov si, [cs:vx_glyph]
    mov dl, [si]
    pop ds
    inc word [vx_glyph]
    and dl, [vx_ink]            ; the column mask
    mov cx, 8
.px:
    shl dl, 1
    jnc .skip
    mov al, [vx_ink+1]          ; (AL is free: the row's x is on the stack)
    call vx_px
    jmp short .n
.skip:
    call vx_skip
.n:
    loop .px
    pop ax
    inc bx
    dec byte [vx_rows+1]
    jnz .row
.out:
    clc
    ret

; -----------------------------------------------------------------------------
; VX_ICON - ico_core's planar arm: [ico_rows] rows of [ico_ww] words at
;           ([ico_x], [ico_y]); the mask rows at [ico_maskp] in colour
;           [ico_c1], then the data rows at [ico_datap] in [ico_c2]; a word's
;           MSB is its leftmost pixel; x may be negative and may run off the
;           right edge (SPEC.md 25). y is already clipped by the kernel
; -----------------------------------------------------------------------------
vxp_icon:
    push ds                     ; the kernel's cells copied with `movsw` into
    pop es                      ; vx_iww..vx_ip2 in their order (ES = ours,
    mov di, vx_iww              ; DS the kernel's, the pointers through CS;
    mov ds, [vx_kseg]           ; DF is clear on every body's entry)
    mov si, [cs:vx_p_icog]
    movsw                       ; ico_ww
    lodsw
    movsw                       ; ico_rows (past the word between)
    mov si, [cs:vx_p_icoxy]
    movsw                       ; ico_x
    movsw                       ; ico_y
    mov si, [cs:vx_p_icop]
    movsw                       ; ico_maskp
    movsw                       ; ico_datap
    mov si, [cs:vx_p_icoc]
    lodsw                       ; c1, c2
    push es
    pop ds                      ; DS = ours again
    mov [vx_ink], ax
    cmp word [vx_irows], 0
    je .out
    mov al, [vx_ink]
    mov si, [vx_ip]
    call .pass                  ; the underlay
    mov al, [vx_ink+1]
    mov si, [vx_ip2]
    call .pass                  ; the picture
.out:
    clc
    ret
; .pass - AL = the colour, SI = the rows (kernel offset)
.pass:
    mov [vx_pcol], al
    mov [vx_glyph], si
    mov cx, [vx_irows]
    mov bx, [vx_iy]
.row:
    push cx
    mov ax, [vx_ix]             ; AX = x of this word's first pixel
    mov cx, [vx_iww]
.word:
    push cx
    push ds
    mov ds, [vx_kseg]
    mov si, [cs:vx_glyph]
    mov dx, [si]                ; the row word, MSB leftmost
    pop ds
    add word [vx_glyph], 2
    mov cx, 16
.px:
    shl dx, 1
    jnc .next
    or ax, ax                   ; on the display?
    js .next
    cmp ax, [vx_x]
    jae .next
    push ax                     ; (vx_addr and vx_px keep BX)
    push dx
    call vx_addr
    pop dx
    mov al, [vx_pcol]
    call vx_px
    pop ax
.next:
    inc ax
    loop .px
    pop cx
    loop .word
    inc bx
    pop cx
    loop .row
    ret

; -----------------------------------------------------------------------------
; THE ARROW (SPEC.md 120.3.3): the driver's whole cycle
;
; The cell is CUR_GW x CUR_GH at (cur_drawn - hot spot), clamped to the origin
; and cut at the right and bottom edges; what was under it is banked in
; vx_cursave at the display's depth and put back by VX_CURGET. The two mask
; tables are the kernel's, read through cur_tabp: a black-table bit is black,
; a white-table bit not black is white, anything else is left alone.
; -----------------------------------------------------------------------------
vxp_curput:
    call vx_curcell             ; [vx_cx], [vx_cy], [vx_cw], [vx_ch]
    jc .out
    call vx_cursave
    call vx_curdraw
.out:
    clc
    ret

vxp_curget:
    cmp byte [vx_cursaved], 0
    je .out
    call vx_currest
.out:
    clc
    ret

vxp_curmove:                    ; AX/BX = the new position
    push ax
    push bx
    call vxp_curget
    pop bx
    pop ax
    push ds
    mov ds, [vx_kseg]
    mov si, [cs:vx_p_curpos]
    mov [si], ax                ; cur_drawn_x
    mov [si+2], bx              ; cur_drawn_y
    pop ds
    jmp vxp_curput

; vx_curcell - the cell's geometry from the kernel's cur_drawn and hot spot
; out: CF = 1 wholly off the display; else [vx_cx]/[vx_cy]/[vx_cw]/[vx_ch]
vx_curcell:
    push ds
    mov ds, [vx_kseg]
    mov si, [cs:vx_p_curpos]
    mov ax, [si]
    mov bx, [si+2]
    mov si, [cs:vx_p_curhot]
    sub ax, [si]
    sub bx, [si+2]
    mov si, [cs:vx_p_org]       ; cur_drawn is VIRTUAL: the packed display is
    sub ax, [si]                ; display 1 of a Hercules primary at (720,
    sub bx, [si+2]              ; MBAR_H) or (0, 348) - SPEC.md 120.22 - and
                                ; (0, 0) everywhere else. The ISR made this
                                ; display current, so [vid_ox] is its origin
                                ; (the kernel's cur_geom subtracts the same)
    mov si, [cs:vx_p_curtab]
    mov si, [si]                ; -> the white table (the black one 12 past)
    pop ds
    mov [vx_ctab], si
    or ax, ax
    jns .x
    xor ax, ax
.x:
    or bx, bx
    jns .y
    xor bx, bx
.y:
    mov cx, [vx_x]
    sub cx, ax                  ; columns left of the right edge
    jle .none
    cmp cx, CUR_GW
    jbe .w
    mov cx, CUR_GW
.w:
    mov dx, [vx_y]
    sub dx, bx
    jle .none
    cmp dx, CUR_GH
    jbe .h
    mov dx, CUR_GH
.h:
    mov [vx_cx], ax             ; ...stored only now, the four together: they
    mov [vx_cy], bx             ; are ALSO the save-under's cell (vx_currest),
    mov [vx_cw], cx             ; which a cell wholly off the display leaves
    mov [vx_ch], dx             ; alone (size pass vsp1: vx_cursave copied the
    clc                         ; four into a second set of words)
    ret
.none:
    stc
    ret

vx_cursave:
    mov di, vx_cursave_b
    mov [vx_buf], di
    mov bx, [vx_cy]
    mov dx, [vx_ch]
.row:
    mov ax, [vx_cx]
    push dx                     ; (vx_addr keeps BX)
    call vx_addr                ; ES:DI = VRAM
    mov si, di
    push ds
    mov ax, es
    mov ds, ax                  ; DS:SI = VRAM
    VXOURS es, ax
    mov di, [es:vx_buf]         ; ES:DI = our buffer
    mov cx, [es:vx_cw]
    cmp byte [cs:vx_bpp], 8
    jne .w
.b:
    movsb
    VXWS
    loop .b
    jmp short .d
.w:
    movsw
    VXWS
    loop .w
.d:
    mov [es:vx_buf], di
    pop ds
    pop dx
    inc bx
    dec dx
    jnz .row
    mov byte [vx_cursaved], 1   ; (the cell stays in vx_cx..vx_ch, which only
    ret                         ; the next cell to go down overwrites)

vx_currest:
    mov si, vx_cursave_b
    mov bx, [vx_cy]
    mov dx, [vx_ch]
.row:
    mov ax, [vx_cx]
    push dx                     ; (vx_addr keeps BX)
    push si
    call vx_addr                ; ES:DI = VRAM
    pop si
    mov cx, [vx_cw]
    cmp byte [vx_bpp], 8
    jne .w
.b:
    movsb                       ; DS = CS: our buffer
    VXW
    loop .b
    jmp short .d
.w:
    movsw
    VXW
    loop .w
.d:
    pop dx
    inc bx
    dec dx
    jnz .row
    mov byte [vx_cursaved], 0
    ret

vx_curdraw:
    mov bx, [vx_cy]
    mov dx, [vx_ch]
    mov si, [vx_ctab]
    mov [vx_glyph], si
.row:
    mov ax, [vx_cx]
    push dx                     ; (vx_addr, vx_px and vx_skip keep BX)
    call vx_addr
    push ds
    mov ds, [vx_kseg]
    mov si, [cs:vx_glyph]
    mov dl, [si]                ; white
    mov dh, [si+CUR_TABSZ]      ; black
    pop ds
    inc word [vx_glyph]
    mov cx, [vx_cw]
.px:
    shl dh, 1
    jc .black
    shl dl, 1
    jnc .skip
    mov al, 15
    call vx_px
    jmp short .n
.black:
    shl dl, 1
    xor al, al
    call vx_px
    jmp short .n
.skip:
    call vx_skip
.n:
    loop .px
    pop dx
    inc bx
    dec dx
    jnz .row
    ret

; -----------------------------------------------------------------------------
; VX_SETMODE - vid_setmode's arm: enter the chosen mode and load the DAC's
;              first sixteen (8bpp). The kernel's spl_busy bracket is around
;              us; the caller owes the repaint
; -----------------------------------------------------------------------------
vxp_setmode:
    mov ax, VBE_SET
    mov bx, [vx_tab+VXS_MODE]
    call vx_int10
    mov word [vx_win], 0xFFFF
    mov byte [vx_cursaved], 0
%ifdef PKG_MEGA
    mov byte [vx_moded], 1
    call vx_bkchk               ; the new mode's GR0B (120.20): protected mode
                                ; only, and only on an identified Cirrus
%endif
                                ; ...and fall into VXV_DAC16's body

; -----------------------------------------------------------------------------
; vx_dac16v - VXV_DAC16 (SPEC.md 120.15): load DAC 0..15 with the desktop's
;             sixteen (vx_dac16) at 8bpp; nothing at 15/16bpp, which have no
;             DAC in their path. Force Color's live half had just loaded the
;             EGA table over them. Preserves every register; CF = 0 always.
;             Ports only - nothing is stored, so it is as good in kern_mega's
;             protected mode as in real mode
; -----------------------------------------------------------------------------
vx_dac16v:
    cmp byte [vx_depth], 8
    jne .out
    push ax
    push cx
    push dx
    push si
    pushf
    cld
    cli
    mov dx, 0x3C8
    xor al, al
    out dx, al
    inc dx
    mov si, vx_dac16
    mov cx, 48
.d:
    lodsb
    out dx, al
    loop .d
    popf
    pop si
    pop dx
    pop cx
    pop ax
.out:
    clc
    ret


; =============================================================================
; THE S2 BODIES: the blits, the scroll, the span list and the one-pass run
; =============================================================================

; -----------------------------------------------------------------------------
; VX_BLIT4 - gfx_blit4: BX = y, [gfx_blit_x]/[gfx_blit_w]/[gfx_blit_h]/
;            [gfx_blit_sv] through the block, ES = the source segment (the
;            frame's), BP = its stride (the caller's). Two pixels a byte, the
;            high nibble leftmost. Unclipped in both axes (SPEC.md 5.4)
; -----------------------------------------------------------------------------
vxp_blit4:
    push ds
    mov ds, [vx_kseg]
    mov si, [cs:vx_p_blit]
    mov ax, [si]                ; x
    mov cx, [si+2]              ; w
    mov dx, [si+4]              ; h
    mov di, [si+6]              ; sv
    pop ds
    mov [vx_bx0], ax
    mov [vx_bsrc], di
    mov di, [bp]                ; the CALLER's BP, the source stride (BP is
    mov [vx_bstride], di        ; our frame pointer here). NOT through AX,
    mov [vx_rows], dx           ; which is still x: loaded there once, the
                                ; stride became the row's left edge, 96 pixels
                                ; off, and the source phase it implied read
                                ; 16KB past the block - a window of noise
    ; --- the visible x range: [xs, xe) --------------------------------------
    mov di, ax
    add di, cx                  ; DI = x + w = xe
    cmp di, [vx_x]
    jle .xe
    mov di, [vx_x]
.xe:
    or ax, ax
    jns .xs
    xor ax, ax
.xs:
    cmp ax, di
    jge .out                    ; nothing of it on the display
    mov [vx_bxs], ax
    sub di, ax
    mov [vx_w], di              ; pixels a row
    ; --- the visible rows: skip those above the top --------------------------
    or bx, bx
    jns .ytop
    neg bx
    cmp bx, [vx_rows]
    jae .out
    sub [vx_rows], bx
    mov ax, bx
    mul word [vx_bstride]
    add [vx_bsrc], ax
    xor bx, bx
.ytop:
.row:
    cmp bx, [vx_y]
    jae .out                    ; off the bottom: the rest is too
    mov ax, [vx_bxs]
    call vx_addr                ; ES:DI = (xs, y) (BX kept)
    mov si, [vx_bxs]
    sub si, [vx_bx0]            ; SI = pixels into the block
    mov cx, si
    shr si, 1                   ; ...as bytes
    add si, [vx_bsrc]
    and cl, 1                   ; CL = 1 when the first pixel is a LOW nibble
    push ds
    mov ds, [bp+F_ES]           ; DS:SI = the source row
    mov dx, [cs:vx_w]
.px:
    lodsb
    mov ah, al
    or cl, cl
    jnz .low
    mov ch, al
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1                   ; the high nibble, leftmost
    call vx_px
    dec dx
    jz .rdone
    mov al, ch
.low:
    and al, 0x0F                ; the low nibble
    call vx_px
    xor cl, cl
    dec dx
    jnz .px
.rdone:
    pop ds
    mov ax, [vx_bstride]
    add [vx_bsrc], ax
    inc bx
    dec word [vx_rows]
    jnz .row
.out:
    clc
    ret

; -----------------------------------------------------------------------------
; VX_BLITD - OSAPI_GFX_BLITD (SPEC.md 120.7): the package's block AT THE
;            DEPTH - ES:SI = pixels as this mode packs them, BP (the
;            caller's) = the stride in bytes, AX/BX = x/y (signed), CX/DX =
;            w/h - clipped to the display in both axes, vxp_blit4's way, and
;            moved a row at a time with the window edge handled. CX = 0 is
;            the PALETTE FORM: DX triples at ES:SI into DAC entries AX..,
;            AX >= 16, AX + DX <= 256, 8bpp only. CF = 1 refused
; -----------------------------------------------------------------------------
vxp_blitd:
    or cx, cx
    jnz .blit
    jmp .pal                    ; (an 8086 has no near conditional jump)
.blit:
    mov [vx_bx0], ax
    mov [vx_bsrc], si
    mov [vx_rows], dx
    mov si, [bp]                ; the CALLER's BP: the source stride
    mov [vx_bstride], si
    or dx, dx
    jz .out                     ; no rows
    ; --- the visible x range: [xs, xe) --------------------------------------
    mov di, ax
    add di, cx                  ; DI = x + w = xe
    cmp di, [vx_x]
    jle .xe
    mov di, [vx_x]
.xe:
    or ax, ax
    jns .xs
    xor ax, ax
.xs:
    cmp ax, di
    jge .out                    ; nothing of it on the display
    mov [vx_bxs], ax
    sub di, ax
    mov [vx_w], di              ; pixels a row
    ; --- the visible rows: skip those above the top --------------------------
    or bx, bx
    jns .row
    neg bx
    cmp bx, [vx_rows]
    jae .out
    sub [vx_rows], bx
    mov ax, bx
    mul word [vx_bstride]
    add [vx_bsrc], ax
    xor bx, bx
.row:
    cmp bx, [vx_y]
    jae .out                    ; off the bottom: the rest is too
    mov ax, [vx_bxs]
    call vx_addr                ; ES:DI = (xs, y) (BX kept)
    mov si, [vx_bxs]
    sub si, [vx_bx0]            ; SI = pixels into the block...
    cmp byte [vx_bpp], 8
    je .s8
    add si, si                  ; ...as bytes
.s8:
    add si, [vx_bsrc]
    mov cx, [vx_w]
    cmp byte [vx_bpp], 8
    je .cb
    add cx, cx                  ; bytes a row
.cb:
    push ds
    mov ds, [bp+F_ES]           ; DS:SI = the source row
    cmp byte [cs:vx_depth], 15
    je .r15
    call vx_rowcopy             ; one rep to the edge, the next window, the rest
    jmp short .rdone
.r15:                           ; a 15bpp mode: the package's 565 -> 555 (120.11.3)
    shr cx, 1                   ; pixels
.p15:
    lodsw
    mov dx, ax
    shr ax, 1
    and ax, 0x7FE0              ; red and green one bit down...
    and dx, 0x001F              ; ...blue where it was
    or ax, dx
    stosw
    VXW
    loop .p15
.rdone:
    pop ds
    mov ax, [vx_bstride]
    add [vx_bsrc], ax
    inc bx
    dec word [vx_rows]
    jnz .row
.out:
    clc
    ret
.pal:                           ; --- the palette form ----------------------
    cmp byte [vx_bpp], 8
    jne .refuse                 ; no DAC behind a 16bpp pixel
    cmp ax, 16
    jb .refuse                  ; the desktop's sixteen are not for loading
    mov di, ax
    add di, dx
    cmp di, 256
    ja .refuse
    or dx, dx
    jz .out                     ; nothing to load
    mov cx, dx
    push ds
    mov ds, [bp+F_ES]           ; DS:SI = the triples
    mov dx, 0x3C8
    out dx, al                  ; the first entry (AX < 256: AL is it)
    inc dx                      ; 3C9h, auto-incrementing R, G, B
.t:
    lodsb
    shr al, 1
    shr al, 1                   ; 8 bits a gun to the DAC's 6
    out dx, al
    lodsb
    shr al, 1
    shr al, 1
    out dx, al
    lodsb
    shr al, 1
    shr al, 1
    out dx, al
    loop .t
    pop ds
    clc
    ret
.refuse:
    stc
    ret

; -----------------------------------------------------------------------------
; VX_BLITP - gfx_blitp (SPEC.md 120.11.2): a block of PLANES, drawn as packed
;            pixels. AX = x (any: a region piece's left edge is a mask), BX =
;            y (signed), CX = pixels a row, DX = rows, ES:SI = plane 0's byte
;            for the first row at the byte column x is in (bit 7 of it is
;            pixel x AND NOT 7), DI = the plane step, BP (the caller's) = the
;            row stride within a plane. The kernel has answered every guard
;            and the probe; the block is on the display in x, and a row whose
;            y is not is skipped. A pixel's colour index is p0 | p1<<1 |
;            p2<<2 | p3<<3, vx_px's own - the same index VX_BLIT4's nibble is
; -----------------------------------------------------------------------------
vxp_blitp:
    cld
    mov [vx_bx0], ax
    mov [vx_bpstep], di
    mov [vx_bsrc], si
    mov [vx_rows], dx
    mov [vx_w], cx
    mov [vx_by], bx
    and al, 7
    mov [vx_bph], al            ; the left mask: bits of the first byte to skip
    mov ax, [bp]                ; the CALLER's BP: the plane row stride
    mov [vx_bstride], ax
.row:
    mov bx, [vx_by]
    cmp bx, [vx_y]
    jae .next                   ; off the display (UNSIGNED: above it too)
    mov ax, [vx_bx0]
    call vx_addr                ; ES:DI = (x, y)
    mov si, [vx_bsrc]
    mov cx, [vx_w]
    push ds
    mov ds, [bp+F_ES]           ; DS:SI = plane 0, the row's first byte
    call .load
    mov ah, 8
    mov al, [cs:vx_bph]
    or al, al
    jz .px
    sub ah, al                  ; bits left of the first byte
.sh:
    shl dl, 1                   ; ...the masked ones shifted out unseen
    shl dh, 1
    shl bl, 1
    shl bh, 1
    dec al
    jnz .sh
.px:
    xor al, al
    shl bh, 1
    rcl al, 1
    shl bl, 1
    rcl al, 1
    shl dh, 1
    rcl al, 1
    shl dl, 1
    rcl al, 1                   ; AL = p3 p2 p1 p0
    call vx_px                  ; (AX kept)
    dec cx
    jz .rdone
    dec ah
    jnz .px
    call .load                  ; the next byte column
    mov ah, 8
    jmp short .px
.rdone:
    pop ds
.next:
    mov ax, [vx_bstride]
    add [vx_bsrc], ax
    inc word [vx_by]
    dec word [vx_rows]
    jnz .row
    clc
    ret
.load:                          ; DL, DH, BL, BH = the four planes' byte at
    push si                     ; DS:SI; SI on to the next column. Clobbers AL
    mov bx, [cs:vx_bpstep]
    mov dl, [si]
    add si, bx
    mov dh, [si]
    add si, bx
    mov al, [si]
    add si, bx
    mov bh, [si]
    mov bl, al
    pop si
    inc si
    ret

; -----------------------------------------------------------------------------
; VX_BLIT1 - gfx_blit1_x at .ybot: AX = x (on the byte grid), BX = y, CX =
;            width in pixels, DX = rows, ES:SI = the band's first byte, BP =
;            its stride - all clipped to the display by the kernel. The pen
;            through VXB_B1 (ink, paper, adp: 2 = a set bit is the PAPER), the
;            head column's mask through VXB_B1HM (nonzero: ONE byte column,
;            and only the mask's set positions are drawn - SPEC.md 5.4.2.8)
; -----------------------------------------------------------------------------
vxp_blit1:
    push es
    mov es, [vx_kseg]
    mov di, [vx_p_b1]
    mov di, [es:di]             ; DL = ink, DH = paper... in DI for a moment
    mov [vx_ink], di
    mov di, [vx_p_b1hm]
    mov di, [es:di]
    mov [vx_b1hm], di           ; (the low byte)
    pop es
    mov ax, [bp+F_AX]
    mov [vx_bx0], ax            ; x
    mov [vx_rows], dx
    mov ax, [bp]                ; the CALLER's BP: the band's stride
    mov [vx_bstride], ax
    mov [vx_bsrc], si
    mov di, cx
    shr di, 1
    shr di, 1
    shr di, 1
    mov [vx_bnb], di            ; whole bytes a row
    and cx, 7
    mov ch, 0FFh                ; the tail's mask: its top CL bits
    jz .nomask
    shr ch, cl
    not ch
    jmp short .maskok
.nomask:
    xor ch, ch
.maskok:
    cmp byte [vx_b1hm], 0
    je .mset
    mov ch, [vx_b1hm]           ; ...or the head column's exact mask
    mov word [vx_bnb], 0
.mset:
    mov [vx_bmask], ch
    cmp word [vx_rows], 0
    je .out
.row:
    mov ax, [vx_bx0]
    call vx_addr                ; ES:DI = (x, y) (BX kept)
    mov si, [vx_bsrc]
    mov cx, [vx_bnb]
    push ds
    mov ds, [bp+F_ES]           ; DS:SI = the band row
    jcxz .tail
.byte:
    lodsb
    mov dl, al
    mov dh, 8
.bit:
    shl dl, 1
    mov al, [cs:vx_ink+1]       ; paper
    jnc .put
    mov al, [cs:vx_ink]         ; ink
.put:
    call vx_px
    dec dh
    jnz .bit
    loop .byte
.tail:
    mov dh, [cs:vx_bmask]
    or dh, dh
    jz .rdone
    lodsb
    mov dl, al
.tbit:
    shl dh, 1
    jnc .tskip
    shl dl, 1
    mov al, [cs:vx_ink+1]
    jnc .tput
    mov al, [cs:vx_ink]
.tput:
    call vx_px
    jmp short .tnext
.tskip:
    shl dl, 1
    call vx_skip
.tnext:
    or dh, dh
    jnz .tbit
.rdone:
    pop ds
    mov ax, [vx_bstride]
    add [vx_bsrc], ax
    inc bx
    dec word [vx_rows]
    jnz .row
.out:
    clc
    ret

; -----------------------------------------------------------------------------
; VX_SCROLL - gfx_scroll: the six vgas_* words through VXB_SCROLL - the left
;             byte column, bytes a row, the signed dy (positive = content UP),
;             the first destination row, the step (+1 top-down, -1 bottom-up)
;             and the rows to move. Each row goes through a bounce buffer, so
;             a window edge inside either row is the helpers' business
; -----------------------------------------------------------------------------
vxp_scroll:
    push ds
    mov ds, [vx_kseg]
    mov si, [cs:vx_p_scroll]
    mov ax, [si]                ; col
    mov cx, [si+2]              ; nb
    mov dx, [si+4]              ; sdy
    mov bx, [si+6]              ; ydst
    mov di, [si+8]              ; step
    mov si, [si+10]             ; rows
    pop ds
    mov [vx_sstep], di
    mov [vx_rows], si
    mov [vx_sdy], dx
    mov dx, cx                  ; DX = nb, out of CX before CL is the shift:
    mov cl, 3                   ; reading nb back out of CX after this took
    shl ax, cl                  ; its low byte as 3, so every row moved 24
    mov [vx_bx0], ax            ; pixels and the rest of the band stayed put
    mov ax, dx
    shl ax, cl                  ; pixels a row = nb * 8
    mov [vx_w], ax
    cmp word [vx_rows], 0
    je .out
.row:
    push bx
    add bx, [vx_sdy]            ; the source row
    mov ax, [vx_bx0]
    call vx_addr                ; ES:DI = the source
    mov si, di
    push ds
    mov ax, es
    mov ds, ax                  ; DS:SI = VRAM
    VXOURS es, ax
    mov di, vx_rowbuf           ; ES:DI = the bounce
    mov cx, [cs:vx_w]
    cmp byte [cs:vx_bpp], 8
    je .rb
    add cx, cx                  ; bytes a row
.rb:
    call vx_rowread
    pop ds
    pop bx
    mov ax, [vx_bx0]
    call vx_addr                ; ES:DI = the destination (BX kept)
    mov si, vx_rowbuf           ; DS:SI = the bounce (DS = CS)
    mov cx, [vx_w]
    cmp byte [vx_bpp], 8
    je .wb
    add cx, cx                  ; bytes a row
.wb:
    call vx_rowcopy
    add bx, [vx_sstep]
    dec word [vx_rows]
    jnz .row
.out:
    clc
    ret

; -----------------------------------------------------------------------------
; VX_SPANS - gfx_spans: AX = the first row (clipped), [gfx_sp_seg]:[gfx_sp_si]
;            = [gfx_sp_n] records of x1, x2 (inclusive; x1 > x2 = an empty
;            row) through VXB_SPANS, [gfx_color] the ink
; -----------------------------------------------------------------------------
vxp_spans:
    mov bx, ax                  ; BX = y
    push ds
    mov ds, [vx_kseg]
    mov si, [cs:vx_p_spans]
    mov ax, [si]                ; the list's segment
    mov cx, [si+4]              ; rows
    mov si, [si+2]              ; ...and offset
    mov di, [cs:vx_p_color]
    mov dl, [di]
    pop ds
    mov [vx_bsrc], si
    mov [vx_bstride], ax        ; (the list's segment, banked here)
    mov [vx_rows], cx
    mov [vx_ink], dl
    jcxz .out
.row:
    push ds
    mov ds, [vx_bstride]
    mov si, [cs:vx_bsrc]
    lodsw
    mov cx, ax                  ; x1
    lodsw
    mov dx, ax                  ; x2
    pop ds
    mov [vx_bsrc], si
    cmp cx, dx
    jg .next                    ; empty
    or cx, cx
    jns .x1
    xor cx, cx
.x1:
    cmp dx, [vx_x]
    jl .x2
    mov dx, [vx_x]
    dec dx
.x2:
    cmp cx, dx
    jg .next
    sub dx, cx
    inc dx                      ; DX = pixels
    mov ax, cx
    mov cx, dx                  ; ...into CX BEFORE vx_addr, which spends DX
    call vx_addr                ; (on the window number: the width was that,
    mov al, [vx_ink]            ; until driver size pass 1) and keeps BX, CX
    call vx_rowfill
.next:
    inc bx
    dec word [vx_rows]
    jnz .row
.out:
    clc
    ret

; -----------------------------------------------------------------------------
; VX_FONTRUN - font_run's planar arm, no region armed and not disabled: CX =
;              x, DX = y, ES:SI the ASCIIZ string, [font_rn_fg]/[font_rn_bg]
;              through VXB_FONTFG; the glyphs at [font_seg]:[font_base] +
;              (c - 32) * 8 up to the LIVE [font_span] through VXB_FONTLIM
;              (94, or 223 while the CP850 face is bound - SPEC.md 6.7),
;              an unprintable cell painted blank. A cell off
;              the display's edges is skipped and the run goes on (SPEC.md
;              6.1); [gfx_color] is left at the foreground, the contract's
;              "pen spent"
; -----------------------------------------------------------------------------
vxp_fontrun:
    push es                     ; the string's ES is the frame's, F_ES
    mov es, [vx_kseg]
    mov di, [vx_p_fontfg]
    mov ax, [es:di]             ; AL = fg, AH = bg
    mov [vx_ink], ax
    mov di, [vx_p_color]
    mov [es:di], al             ; the pen, spent
    mov di, [vx_p_font]
    mov bx, [es:di]             ; font_seg
    mov [vx_fseg], bx
    mov bx, [es:di+2]           ; font_base
    mov [vx_fbase], bx
    mov di, [vx_p_fontlim]
    mov bl, [es:di+1]           ; font_span, read with the table it bounds
    mov [vx_fspan], bl
    pop es
    xor bh, bh                  ; the two colours as 16bpp words, for the
    mov bl, al                  ; rows put down in one pass (.w16): vx_px's
    add bx, bx                  ; own lookup, once a run
    mov di, [vx_pal16+bx]
    mov [vx_fw], di
    mov bl, ah                  ; (BH is still 0: AL is a colour, under 128)
    add bx, bx
    mov di, [vx_pal16+bx]
    mov [vx_bw], di
    mov ax, [vx_y]
    sub ax, 8
    cmp dx, ax
    ja .out                     ; the run's y does not fit (unsigned: < 0 too)
    mov [vx_bsrc], si           ; the string cursor
    mov bx, dx                  ; BX = y
    mov [vx_bx0], cx            ; ...and the cell's x, which the pixel loop's
                                ; count spends CX on
.cell:
    push ds
    mov ds, [bp+F_ES]
    mov si, [cs:vx_bsrc]
    lodsb                       ; AL = the character
    pop ds
    mov [vx_bsrc], si
    or al, al
    jz .out
    mov si, [vx_x]
    sub si, 8
    cmp cx, si
    ja .skip                    ; off either edge: the cell is not drawn
    sub al, VX_FONT_FIRST       ; ONE unsigned test for both ends, as the
    cmp al, [vx_fspan]          ; kernel's: a control wraps past the span
    jbe .glyph
    xor al, al                  ; unprintable: the blank cell, which is SPACE
.glyph:
    xor ah, ah
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, [vx_fbase]
    mov [vx_glyph], ax
    push cx
    mov dh, 8                   ; rows
.grow:
    mov ax, [vx_bx0]
    push dx                     ; (vx_addr keeps BX)
    call vx_addr
    pop dx
    push ds
    mov ds, [vx_fseg]
    mov si, [cs:vx_glyph]
    mov dl, [si]
    pop ds
    inc word [vx_glyph]
    mov cx, 8
    ; A ROW THE WINDOW HOLDS WHOLE goes down in one pass: its eight pixels
    ; end short of the window's last byte, so no VXW below would have fired
    ; (driver size pass 2: the same bytes as vx_px's, without its call, its
    ; depth test and its edge test a pixel). A row that reaches the edge
    ; takes .gpx, a pixel at a time and the window crossed where it falls
    mov ax, di
    cmp byte [vx_bpp], 8
    jne .w16
    add ax, cx                  ; 8 bytes
    jc .gpx
    mov si, [vx_ink]            ; SI: fg (low), bg (high)
.f8:
    mov ax, si
    shl dl, 1
    jc .f8p
    mov al, ah
.f8p:
    stosb
    loop .f8
    jmp short .gnext
.w16:
    add ax, 16                  ; 16 bytes
    jc .gpx
    push bp
    mov si, [vx_fw]
    mov bp, [vx_bw]
.f16:
    mov ax, si
    shl dl, 1
    jc .f16p
    mov ax, bp
.f16p:
    stosw
    loop .f16
    pop bp
    jmp short .gnext
.gpx:
    shl dl, 1
    mov al, [vx_ink+1]          ; bg
    jnc .gput
    mov al, [vx_ink]            ; fg
.gput:
    call vx_px
    loop .gpx
.gnext:
    inc bx
    dec dh
    jnz .grow
    sub bx, 8                   ; the run's y again
    pop cx
.skip:
    add cx, 8
    mov [vx_bx0], cx
    jmp .cell
.out:
    clc
    ret

; --- the DAC's first sixteen: the VGA's own sixteen colours, 6-bit guns ------
vx_dac16:
    db  0, 0, 0,   0, 0,42,   0,42, 0,   0,42,42
    db 42, 0, 0,  42, 0,42,  42,21, 0,  42,42,42
    db 21,21,21,  21,21,63,  21,63,21,  21,63,63
    db 63,21,21,  63,21,63,  63,63,21,  63,63,63

; =============================================================================
; STATE - zero-only at the end (OS88_STATE), the rest first
; =============================================================================
vx_tab:                         ; the attach answer (VXS_*)
    dw vx_prim                  ; VXS_ENT
vx_bpp:                         ; what the kernel is told: 8 or 16 - THE
    db 8                        ; VXS_BPP the attach answers with, one byte
    db 0
vx_x:                           ; the chosen mode's geometry - VXS_X and VXS_Y,
    dw 0                        ; the same words the attach answers with
vx_y:                           ; (vx_publish wrote both copies alike until
    dw 0                        ; size pass vsp1)
    dw 0                        ; VXS_MODE
%if $ - vx_tab != VXS_SIZE || vx_bpp - vx_tab != VXS_BPP || vx_x - vx_tab != VXS_X || vx_y - vx_tab != VXS_Y
  %error "vx_tab has drifted from vxabi.inc's VXS_* layout"
%endif

vx_win      dw 0xFFFF           ; the window 4F05h last set (none)
vx_wsel     dw VX_WSEG          ; window A as the CPU loads it: A000h, or the
                                ; selector kern_mega hands VXV_PM
vx_split    db 0                ; 1: a split-window card (120.11.1): every
                                ; switch sets window A, then window B
%ifdef PKG_MEGA
vx_dispi    db 0                ; 1: banked through the dispi port (vx_pm); 2: a
                                ; Cirrus's GR09 (vx_bkchk, 120.20); 0: 4F05h
vx_chip     db 0                ; the chip vx_ident named at attach: 1 Cirrus,
                                ; 2 Trident, 3 S3, 4 Tseng ET4000/W32, 5 Mach64
vx_bsh      db 0                ; the Cirrus's GR09 shift for a window (signed)
vx_bkw      dw 0                ; the proven chip's window writer and reader
vx_bkr      dw 0                ; (vx_bkchk, from vx_chtab)
vx_crtp     dw 0                ; the CRTC's index port: 3D4h, or 3B4h
vx_bkt      dw 0                ; vx_bkone's window
vx_moded    db 0                ; 1 once vxp_setmode has entered a VBE mode
%endif
vx_onstk    db 0                ; 1: an int 10h is out on our stack (vx_int10)
vx_stktop   dw vx_rowbuf + 2048 ; ...whose top: the bounce while attach
                                ; probes, vx_stkend after it

; =============================================================================
; vx_once - THE ATTACH-ONLY CODE, and the int 10h stack that replaces it
; (driver size pass 1; XMEM.DRV's xm_once and USBMOUSE.DRV's um_buf shape)
;
; vx_attach and vx_offer run once per image - vx_entry admits an ATTACH only
; while [vx_nmodes] is 0, a success leaves it 1 or more and a refusal frees
; the image - and then vx_attok, outside the region, zeroes VX_STK bytes from
; here and points [vx_stktop] at their end: the stack every later int 10h
; hops onto (vx_int10). VX_STK is the 768 bytes of the probe's two buffers
; that stack used to be plus the 130 of the mode list's copy below them,
; which it could run into before reaching anything live - the same depth,
; and nothing live under it.
;
; While attach runs, the VBE info block is the zeroed tail of the region and
; the mode-information block and the list's copy are the foot of the
; scroll's bounce, whose top is the stack the probe's int 10h calls hop onto
; (1,662 bytes of it): the bounce holds nothing until a mode is set.
; =============================================================================
VX_STK      equ 898             ; on both arms: the attach code alone is under
                                ; it, 4F00h's buffer below the bounce (size pass
                                ; vsp1 - kern_mega's arm was 898 + 230)
vx_once:
; -----------------------------------------------------------------------------
; vx_attach - DRVV_ATTACH: is there a VBE, and which of its modes is ours?
; out: CF = 0 and SI = vx_tab (the VXS_* answer, in this segment); CF = 1 and
;      AL = DRVE_HW when there is no VBE 1.2+, or no mode this image accepts
; clobbers: everything but the segment registers it does not own
;
; Nothing is hooked and no mode is set - the kernel switches after it has
; armed the far pointer, and a refusal frees this image with nothing to undo.
; -----------------------------------------------------------------------------
vx_attach:
    push es
    push bx                     ; PRESERVE BX: the kernel reads the row through
                                ; it on return (SPEC.md 51.2), and the probe
                                ; below spends it
    mov [vx_want], cl           ; the class SYSTEM.CFG asks for (120.2.3),
                                ; one byte, 0 = Auto
    push ds
    pop es                      ; ES = ours for the BIOS's buffers
    mov di, vx_vbe
    mov word [di], 'VB'         ; the pre-signature a VBE 2.0 BIOS answers
    mov word [di+2], 'E2'       ; with the 512-byte form
    mov ax, VBE_INFO
    call vx_int10               ; on our own stack (vx_int10)
    cmp ax, VBE_OK
    jne .nohw
    mov si, vx_vbe              ; (no register but AX is trusted across it)
    cmp word [si+VI_SIG], 'VE'
    jne .nohw
    cmp word [si+VI_SIG+2], 'SA'
    jne .nohw
    cmp word [si+VI_VER], 0x0102
    jb .nohw                    ; 1.0 and 1.1: no direct-colour fields, no
                                ; reliable window attributes (SPEC.md 120.2.1)
    mov ax, [si+VI_VER]         ; the card's facts for VXV_INFO outlive the
    mov [vx_vver], ax           ; zeroed buffer
    mov ax, [si+VI_MEM]
    mov [vx_vmem], ax
    cld                         ; (vx_ident's scan, and the copy below)
%ifdef PKG_MEGA
%ifndef VXNOBANK
    call vx_ident               ; which chip, if one whose bank register is
                                ; known (120.20); only protected mode uses it
%endif
%endif

    ; --- copy the mode list OUT before any 4F01h can overwrite it ------------
    ; (a 1.x BIOS may point it inside the very buffer just filled)
    push ds
    lds si, [si+VI_MODES]       ; DS:SI = the BIOS's list
    mov di, vx_list             ; ES:DI = our copy (ES = CS)
    mov cx, VX_LISTMAX
.lcopy:
    lodsw
    stosw
    cmp ax, 0xFFFF
    je .lend
    loop .lcopy
    mov ax, 0xFFFF              ; a list longer than we walk ends here
    stosw                       ; (the copy has VX_LISTMAX+1 words for this)
.lend:
    pop ds

    ; --- ask about each, and keep the ones this image can draw ---------------
    mov si, vx_list             ; ([vx_nmodes] is 0: vx_entry's guard)
.mode:
    lodsw
    cmp ax, 0xFFFF
    je .chosen
    mov cx, ax
    push si
    mov ax, VBE_MINFO
    mov di, vx_minfo
    call vx_int10
    cmp ax, VBE_OK
    jne .skip
    call vx_offer               ; CX = the mode: appended if acceptable
.skip:
    pop si                      ; (vx_offer spends SI on its copy)
    cmp byte [vx_nmodes], VX_NMODES
    jb .mode

    ; --- the class asked for, else Auto (SPEC.md 120.2.3) ------------------------
.chosen:
    cmp byte [vx_nmodes], 0
    jne vx_attok                ; out of the region, which it zeroes
.nohw:
    pop bx
    pop es
    mov al, DRVE_HW
    stc
    ret

; -----------------------------------------------------------------------------
; vx_offer - is the mode in vx_minfo one this image draws? Append it if so.
; in:  CX = the mode number, [vx_minfo] filled by 4F01h, ES = ours
; clobbers: ax, bx, cx, dx, si, di
; -----------------------------------------------------------------------------
vx_offer:
    mov ax, [vx_minfo+MI_ATTR]
    and al, 0x19                ; supported, colour, graphics
    cmp al, 0x19
    jne .no
    xor bx, bx                  ; BL = 1: the split pair (120.11.1)
    mov al, [vx_minfo+MI_WINA]
    and al, 0x07                ; window A exists, is READABLE and writable:
    cmp al, 0x07                ; every read body reads through it (SPEC.md
    je .wina                    ; 120.11.1) - or A writes and B, at the SAME
    cmp al, 0x05                ; segment, reads: both are banked together
    jne .no
    mov al, [vx_minfo+MI_WINB]
    and al, 0x03
    cmp al, 0x03
    jne .no
    mov ax, [vx_minfo+MI_SEGB]
    cmp ax, [vx_minfo+MI_SEGA]
    jne .no
    inc bx
.wina:
    cmp word [vx_minfo+MI_SEGA], VX_WSEG
    jne .no
    cmp word [vx_minfo+MI_WSIZE], 64
    jne .no
    ; the granularity: a power of two, 1..64 KB, as the window shift BH =
    ; 6 - log2(granularity KB) - a 64KB page is 64/gran windows. The lowest
    ; set bit is shifted out at BH's count; a bit above it (ZF clear) is not
    ; a power of two, and none by bit 6 (BH below 0) is 0 or past 64
    mov ax, [vx_minfo+MI_GRAN]
    mov bh, 6
.g:
    shr ax, 1
    jc .gbit
    dec bh
    jns .g
.no:
    ret
.gbit:
    jnz .no                     ; not a power of two
    ; the depth and the model: 8 with packed pixel (4), 15 or 16 with direct
    ; colour (6), as one word each
    mov al, [vx_minfo+MI_BPP]
    mov ah, [vx_minfo+MI_MODEL]
    cmp ax, 0x0408
    je .depthok
    cmp ax, 0x060F
    je .depthok
    cmp ax, 0x0610
    jne .no
.depthok:
    cmp al, 8                   ; (AL = the depth)
    mov ax, [vx_minfo+MI_XRES]
    mov dx, ax                  ; DX = the bytes a row needs
    je .bpsl8
    add dx, dx                  ; two bytes a pixel
.bpsl8:
    ; the geometry
    test al, 7
    jnz .no                     ; a multiple of 8 (SPEC.md 11.94)
    sub ax, VX_XMIN
    cmp ax, VX_XMAX - VX_XMIN
    ja .no                      ; (unsigned: below VX_XMIN wraps above it)
    mov ax, [vx_minfo+MI_YRES]
    sub ax, VX_YMIN
    cmp ax, VX_YMAX - VX_YMIN
    ja .no
    mov ax, [vx_minfo+MI_BPSL]
    cmp ax, VX_BPSLMAX
    ja .no
    cmp ax, dx
    jb .no                      ; a stride shorter than a row
    ; --- accept: append the record, the two runs vx_minfo has in our order --
    mov al, VM_SIZE
    mul byte [vx_nmodes]
    add ax, vx_modes
    xchg ax, di                 ; DI = the record
    xchg ax, cx                 ; AX = the mode number
    cld
    stosw                       ; VM_MODE
    mov si, vx_minfo+MI_BPSL
    movsw                       ; VM_BPSL
    movsw                       ; VM_X
    movsw                       ; VM_Y
    mov al, [vx_minfo+MI_BPP]
    mov ah, bh
    stosw                       ; VM_BPP, VM_WSH
    mov si, vx_minfo+MI_RSIZE
    movsw                       ; VM_RSIZE, VM_RPOS
    movsw                       ; VM_GSIZE, VM_GPOS
    movsw                       ; VM_BSIZE, VM_BPOS
    inc byte [vx_nmodes]
    or [vx_split], bl           ; (BL: the pair, above)
    ret

%ifdef PKG_MEGA
%ifndef VXNOBANK
; -----------------------------------------------------------------------------
; vx_ident - which chip is this? (SPEC.md 120.20) By the chip's own ID, in real
;            mode, before any mode is set, the families in this order and the
;            first to answer wins. Leaves [vx_chip]: 1 = Cirrus Logic
;            GD542x/543x (SR6 takes 12h, CRTC 27h's ID in 88h..BCh); 2 =
;            Trident TVGA 9000/8900CL-D, TGUI (SR0Bh reads 23h, 33h, 93h, D3h
;            or E3h); 3 = S3 86C801/805/928 (CRTC 30h, behind the 38h/39h
;            unlock, reads 90h..AFh); 4 = Tseng ET4000/W32 (3CDh takes every
;            value written and 3CBh's bits 0 and 4 do); 5 = ATI Mach64GX
;            (CONFIG_CHIP_ID, port 6EECh, reads D7h). Every register and
;            index it touched is put back as found
; clobbers: DI (vx_attach loads it after)
; -----------------------------------------------------------------------------
vx_ident:
    push ax
    push bx
    push cx
    push dx
    mov dx, VX_SR_IX
    in al, dx
    mov ch, al                  ; CH = SR's index
    mov al, 6
    out dx, al
    inc dx
    in al, dx
    mov cl, al                  ; CL = SR6 as found
    mov al, 0x12
    out dx, al
    in al, dx
    cmp al, 0x12                ; a Cirrus keeps the unlock; no other VGA does
    jne .notcl
    mov dx, 0x03CC
    in al, dx                   ; Miscellaneous Output: bit 0 = colour ports
    mov dx, 0x03D4
    test al, 1
    jnz .crt
    mov dl, 0xB4
.crt:
    in al, dx
    mov bh, al                  ; BH = the CRTC index as found
    mov al, VX_CRT_ID
    out dx, al
    inc dx
    in al, dx
    mov bl, al                  ; BL = the ID byte
    dec dx
    mov al, bh
    out dx, al
    and bl, 0xFC
    sub bl, 0x88
    cmp bl, 0xBC - 0x88 + 1     ; GD5420 (88h) .. GD5446 (B8h) and the gaps
    jae .notcl
    mov byte [vx_chip], 1
.notcl:
    mov dx, VX_SR_IX + 1
    mov al, cl
    out dx, al                  ; SR6 back (0Fh locks again)
    dec dx
    mov al, ch
    out dx, al
    cmp byte [vx_chip], 0
    jne .out
    mov al, VX_SR_VER           ; Trident: a write to 0Bh selects the old
    out dx, al                  ; definitions, a read gives the ID (and the new)
    inc dx
    xor al, al
    out dx, al
    in al, dx
    mov bl, al
    dec dx
    mov al, ch
    out dx, al
    mov al, bl                  ; the five Trident IDs (ES = ours: attach's)
    mov di, vx_tvids
    mov cx, 5
    repne scasb
    mov al, 2
    je .tv
    mov dx, 0x03CC              ; S3: unlock, read CRTC 30h, put 38h/39h back
    in al, dx
    mov dx, 0x03D4
    test al, 1
    jnz .s3
    mov dl, 0xB4
.s3:
    in al, dx
    mov ch, al                  ; CH = the CRTC index as found
    mov al, 0x38
    out dx, al
    inc dx
    in al, dx
    mov cl, al                  ; CL = CRTC 38h as found
    dec dx
    mov al, 0x39
    out dx, al
    inc dx
    in al, dx
    mov bh, al                  ; BH = CRTC 39h as found
    dec dx
    mov ax, 0x4838
    out dx, ax
    mov ax, 0xA539
    out dx, ax
    mov al, 0x30
    out dx, al
    inc dx
    in al, dx
    mov bl, al                  ; BL = the chip ID
    dec dx
    mov al, 0x39
    mov ah, bh
    out dx, ax
    mov al, 0x38
    mov ah, cl
    out dx, ax
    mov al, ch
    out dx, al
    mov al, 3
    cmp bl, 0x90
    jb .more
    cmp bl, 0xB0
    jae .more
.tv:
    mov [vx_chip], al
    jmp short .out
.more:                          ; Tseng ET4000/W32: the segment select registers
    mov dx, 0x03CD              ; are plain read/write bytes (3CDh, and 3CBh's
    in al, dx                   ; bits 0 and 4), which no other VGA here has
    mov bl, al                  ; BL = 3CDh as found
    mov dl, 0xCB
    in al, dx
    mov bh, al                  ; BH = 3CBh as found
    xor cx, cx                  ; CH accumulates every difference
    mov al, 0x11
    out dx, al
    in al, dx
    and al, 0x11
    xor al, 0x11
    or ch, al
    mov al, 0
    out dx, al
    in al, dx
    and al, 0x11
    or ch, al
    mov al, bh
    out dx, al                  ; 3CBh back
    mov dl, 0xCD
    mov al, 0x55
    out dx, al
    in al, dx
    xor al, 0x55
    or ch, al
    mov al, 0xAA
    out dx, al
    in al, dx
    xor al, 0xAA
    or ch, al
    mov al, bl
    out dx, al                  ; 3CDh back
    mov al, 4
    or ch, ch
    jz .tv
    mov dx, 0x6EEC              ; ATI Mach64: CONFIG_CHIP_ID's low byte, D7h on
    in al, dx                   ; the GX (I/O select 1Bh at the 2ECh base)
    cmp al, 0xD7
    jne .out
    mov al, 5
    jmp short .tv
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret
vx_tvids    db 0x23, 0x33, 0x93, 0xD3, 0xE3
%endif
%endif

vx_once_end:

    OS88_STATE
            times VX_STK - ($ - vx_once) db 0
vx_stkend:
%if vx_stkend - vx_once != VX_STK || (VX_STK & 1)
  %error "vx_once's code outgrew VX_STK"
%endif
vx_oss      dw 0                ; vx_int10's banked SS:SP and FLAGS
vx_osp      dw 0
vx_ofl      dw 0
%ifdef PKG_MEGA
vx_dsel     dw 0                ; OUR data segment, banked by vx_prim on every
                                ; entry: a body whose DS is the window or the
                                ; kernel stores through it, never through CS
%endif
vx_kseg     dw 0                ; the kernel's segment, from VXV_INIT
; the kernel's pointers, in VXB_* order from VXB_TABROW (vx_init copies them)
vx_p_tabrow dw 0
vx_p_ep     dw 0
vx_p_avail  dw 0
vx_p_color  dw 0
vx_p_xorm   dw 0
vx_p_pn     dw 0
vx_p_sub    dw 0
vx_p_font   dw 0
vx_p_clipr0 dw 0
vx_p_clipcm dw 0
vx_p_curtab dw 0
vx_p_curhot dw 0
vx_p_curpos dw 0
vx_p_icog   dw 0
vx_p_icop   dw 0
vx_p_icoxy  dw 0
vx_p_icoc   dw 0
vx_p_pat    dw 0
vx_p_blit   dw 0
vx_p_b1     dw 0
vx_p_b1hm   dw 0
vx_p_scroll dw 0
vx_p_spans  dw 0
vx_p_fontfg dw 0
vx_p_kret   dw 0                ; a kernel `ret`: where a tail hook goes back
vx_p_null   dw 0                ; ...and the kernel's draw-nothing entry
vx_p_fontlim dw 0               ; font_last, font_span: the LIVE glyph bounds
vx_p_org    dw 0                ; vid_ox, vid_oy: the current display's
                                ; origin (SPEC.md 120.22)
%if $ - vx_p_tabrow != VXB_SIZE - 2
  %error "the pointer bank has drifted from vxabi.inc's VXB_* layout"
%endif
vx_bpsl     dw 0                ; the chosen mode's stride (X and Y: vx_tab)
vx_depth    db 0                ; the mode's own depth: 8, 15 or 16 } ONE WORD:
vx_wsh      db 0                ; ...and the window shift          } vx_publish
%if vx_wsh != vx_depth + 1 || VM_WSH != VM_BPP + 1
  %error "vx_publish copies VM_BPP and VM_WSH into vx_depth and vx_wsh as one word"
%endif
vx_cur      dw 0                ; -> the chosen record
vx_want     db 0                ; the class byte asked for (0 = Auto)
vx_vver     dw 0                ; the VBE version word and total memory (64KB
vx_vmem     dw 0                ; units), kept from 4F00h for VXV_INFO
vx_nmodes_w:                    ; ...the count, as a word (the byte then a 0)
vx_nmodes   db 0
            db 0
vx_cursaved db 0
vx_one      db 0
vx_pcol     db 0
vx_tgt      dw 0
vx_ink      dw 0
vx_rows     dw 0
vx_w        dw 0
vx_buf      dw 0
vx_rs       dw 0
vx_sc1      dw 0
vx_fseg     dw 0
vx_glyph    dw 0
vx_iww      dw 0
vx_irows    dw 0
vx_ix       dw 0
vx_iy       dw 0
vx_ip       dw 0
vx_ip2      dw 0
%if vx_irows != vx_iww + 2 || vx_ix != vx_irows + 2 || vx_iy != vx_ix + 2 || vx_ip != vx_iy + 2 || vx_ip2 != vx_ip + 2
  %error "vxp_icon copies vx_iww..vx_ip2 with movsw, in this order"
%endif
vx_cx       dw 0
vx_cy       dw 0
vx_cw       dw 0
vx_ch       dw 0
vx_ctab     dw 0
vx_x1       dw 0
vx_bx0      dw 0                ; the S2 bodies' scratch
vx_bxs      dw 0
vx_bsrc     dw 0
vx_bstride  dw 0
vx_bnb      dw 0
vx_bpstep   dw 0                ; VX_BLITP's plane step,
vx_by       dw 0                ; its row's y
vx_bph      db 0                ; and its left mask: x AND 7
vx_bmask    db 0
vx_b1hm     db 0
vx_fspan    db 0                ; VX_FONTRUN's copy of [font_span]
vx_sstep    dw 0
vx_sdy      dw 0
vx_fbase    dw 0
vx_fw       dw 0                ; VX_FONTRUN's foreground and background as
vx_bw       dw 0                ; 16bpp words (vx_pal16's), once a run
vx_patbuf   times 8 db 0
vx_pal16    times 16 dw 0       ; the 16 desktop colours as RGB words (16bpp)
vx_cursave_b times CUR_GW * CUR_GH * 2 db 0
vx_modes    times VX_NMODES * VM_SIZE db 0
vx_rowbuf   times 2048 db 0     ; one row at the widest and deepest mode, the
                                ; scroll's bounce - and while attach runs,
vx_minfo    equ vx_rowbuf       ; 4F01h's 256 bytes at its foot,
vx_list     equ vx_rowbuf + 256 ; the mode list's copy over them (vx_once),
vx_vbe      equ vx_rowbuf - 488 ; and 4F00h's 512 bytes UNDER the bounce, over
                                ; the four buffers below it and the bounce's
                                ; first 24 (size pass vsp1). Each is written
                                ; before it is read and none is live while
                                ; 4F00h answers: vx_patbuf (VX_PAT), vx_pal16
                                ; (vx_mkpal, from vx_attok), vx_cursave_b (the
                                ; arrow), vx_modes (vx_offer, after the list is
                                ; copied out) and vx_minfo (4F01h, after it).
                                ; The 4F00h buffer was the once region's tail,
                                ; which kern_mega's arm then had to lengthen
                                ; by 230 bytes for vx_ident; 4F00h keeps the
                                ; bounce above vx_rowbuf + 24 for its stack
%if vx_vbe != vx_patbuf || vx_pal16 != vx_patbuf + 8 || vx_cursave_b != vx_pal16 + 32 || vx_modes != vx_cursave_b + CUR_GW * CUR_GH * 2 || vx_rowbuf != vx_modes + VX_NMODES * VM_SIZE
  %error "4F00h's buffer is vx_patbuf..vx_modes and the bounce's foot, in this order"
%endif
%if vx_vbe + 512 > vx_minfo + 256 || vx_vbe + 512 > vx_list
  %error "4F00h's buffer must end under the list's copy (its source may lie in the buffer)"
%endif
%if (vx_list + (VX_LISTMAX + 1) * 2) - vx_rowbuf > 2048 - 1024
  %error "the probe's buffers leave the attach's int 10h too little of the bounce"
%endif
    OS88_DRV_END
