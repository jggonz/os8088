; =============================================================================
; os8088 - el2.inc: the 3Com EtherLink II (3c503) in the 8390 backend
; (SPEC.md 72.26)
;
; A 3c503 is a DP8390 at its base - the same sixteen registers an NE2000 puts
; there, driven by the same ne2000.inc - and a 3Com GATE ARRAY sixteen
; registers further up, at base + 400h. The gate array is what is different,
; and only in two places:
;
;   finding it    the station address is in a PROM the gate array MAPS OVER
;                 the 8390's window (CNTRL's SAPROM bit), not one read out of
;                 card memory through remote DMA; and the gate array has two
;                 read-only jumper registers, BCFR (the I/O base, one bit set)
;                 and PCFR (the shared-memory base, one bit set or none),
;                 which are what make a probe safe: nothing is written to a
;                 port until both read as a 3c503's can.
;   moving bytes  the 8390's remote DMA is not wired to the bus. Card memory is
;                 reached either as 8KB of SHARED MEMORY at C8000h-DC000h, or
;                 through the gate array's 8-byte FIFO by programmed I/O. This
;                 uses the FIFO, ALWAYS: it is what a jumper set to "no shared
;                 memory" leaves, it needs no address in the first megabyte -
;                 which is a selector question on kern_mega and an EMS/UMB
;                 collision question everywhere else - and on an 8088 the
;                 port loop is no slower than a byte copy. So ne_dma_read and
;                 ne_dma_write hand off to el2_read and el2_write here, and
;                 every other line of the 8390 core runs unchanged.
;
; The card's 8KB is mapped as an NE1000's is (pages 20h-3Fh), so [eth_word]
; stays 0 and ne_init lays the ring out exactly as for an NE1000.
;
; --- BNC OR AUI --------------------------------------------------------------
; The 3c503 has two connectors and no way to say which is cabled: CNTRL bit 1
; enables the on-board thin-Ethernet transceiver (BNC) or leaves the AUI port
; to an external one. It starts on BNC - Linux's default, and the commoner
; cabling - and el2_txchk flips it whenever the 8390 reports the previous
; transmit lost its carrier (TSR.CRS), which is exactly what the unused port
; says. DHCP retries every couple of seconds, so a card cabled on AUI is on
; AUI by the second DISCOVER and stays there.
;
; --- NO INTERRUPT, NO DMA CHANNEL (SPEC.md 72.2.1) --------------------------
; IDCFR = 0 selects neither, and GACFR's top bit holds the IRQ line off.
; =============================================================================

E2_PSTR     equ 0x400           ; gate array: ring start page (the 8390's copy)
E2_PSPR     equ 0x401           ; ...ring stop page
E2_DQTR     equ 0x402           ; DRQ timer: the FIFO's burst, 8 bytes
E2_BCFR     equ 0x403           ; I/O base jumper, read only: one bit set
E2_PCFR     equ 0x404           ; memory base jumper, read only: one bit or 0
E2_GACFR    equ 0x405           ; gate array configuration
E2_CNTRL    equ 0x406           ; control
E2_STATUS   equ 0x407
E2_IDCFR    equ 0x408           ; IRQ and DMA channel select
E2_DAMSB    equ 0x409           ; the FIFO's card address, high...
E2_DALSB    equ 0x40A           ; ...and low
E2_VPTR2    equ 0x40B           ; the vector pointer (a boot ROM's)
E2_FIFO     equ 0x40E           ; the FIFO's data port

E2C_RESET   equ 0x01            ; CNTRL: reset the gate array and the 8390
E2C_THIN    equ 0x02            ; ...the on-board transceiver (BNC); 0 = AUI
E2C_SAPROM  equ 0x04            ; ...the station PROM over the 8390's window
E2C_OUTPUT  equ 0x40            ; ...FIFO direction: host to card
E2C_START   equ 0x80            ; ...the FIFO running
E2S_DPRDY   equ 0x80            ; STATUS: the FIFO has room or data
E2G_NOIRQ   equ 0xC8            ; GACFR: interrupts off, no shared memory
E2_SPIN     equ 4000            ; a FIFO that never readies is a card gone

; the eight bases its jumper offers, in BCFR's bit order (bit 7 first)
el2_bases:  dw 0x300, 0x310, 0x330, 0x350, 0x250, 0x280, 0x2A0, 0x2E0, 0

; -----------------------------------------------------------------------------
; el2_sweep - every base the jumper offers. CF=0 = a 3c503, [eth_base] set
; clobbers: AX, BX (ne8_find's caller, eth_find, banks them)
; -----------------------------------------------------------------------------
el2_sweep:
    mov bx, el2_bases
.try:
    mov ax, [bx]
    or  ax, ax
    stc
    jz  .out
    mov [eth_base], ax
    inc bx
    inc bx
    call el2_probe
    jc  .try
.out:
    ret

; -----------------------------------------------------------------------------
; el2_probe - is the card at [eth_base] a 3c503? (DRVV_WAKE's find too)
; out: CF=0, the MAC in eth_mac, [eth_el2] = 1, [eth_word] = 0; CF=1 = no.
; Every register is kept.
;
; READS ONLY until the gate array has answered as one: IDCFR is not FFh, BCFR
; has exactly one bit set and PCFR at most one - Linux's el2_probe1 asks the
; same. Only then is CNTRL written (reset, then the PROM mapped in), and a
; PROM that is not 3Com's - 02608Ch, or 0020AFh on later boards - puts CNTRL
; back as it was found.
; -----------------------------------------------------------------------------
el2_probe:
    push ax
    push bx
    push cx
    push dx
    push si
    mov dx, [eth_base]
    add dx, E2_IDCFR
    in  al, dx
    cmp al, 0xFF                ; nothing decodes it
    je  .none
    sub dx, E2_IDCFR - E2_BCFR
    in  al, dx
    or  al, al
    jz  .none                   ; BCFR: no bit is no 3c503
    mov ah, al
    dec ah
    test al, ah
    jnz .none                   ; ...and two bits is not one either
    inc dx                      ; E2_PCFR: none or one
    in  al, dx
    mov ah, al
    dec ah
    test al, ah
    jnz .none
    add dx, E2_CNTRL - E2_PCFR
    in  al, dx
    mov bl, al                  ; CNTRL as found, for a refusal to restore
    mov al, E2C_RESET | E2C_THIN
    out dx, al                  ; the gate array and the 8390 reset...
    call el2_pause
    mov al, E2C_THIN
    out dx, al                  ; ...released...
    call el2_pause
    mov al, E2C_SAPROM | E2C_THIN
    out dx, al                  ; ...and the station PROM over the window
    push dx
    mov dx, [eth_base]
    mov si, eth_mac
    mov cx, 6
.mac:
    in  al, dx
    mov [si], al
    inc si
    inc dx
    loop .mac
    pop dx
    mov al, E2C_THIN            ; the 8390 back in its window
    out dx, al
    mov ax, [eth_mac]           ; the OUI, its first two bytes as a word
    mov cl, [eth_mac+2]
    cmp ax, 0x6002              ; 02 60 8C: 3Com's first
    jne .new
    cmp cl, 0x8C
    je  .ours
.new:
    cmp ax, 0x2000              ; 00 20 AF: the later boards'
    jne .not
    cmp cl, 0xAF
    je  .ours
.not:
    mov al, bl                  ; not ours: CNTRL as it was
    out dx, al
.none:
    stc
    jmp short .out
.ours:
    mov byte [el2_cntrl], E2C_THIN
    mov byte [eth_el2], 1
    mov word [eth_word], 0      ; 8KB, mapped as an NE1000's - and eth_dbl
                                ; with it: a failed NE probe at this base read
                                ; the undecoded data port as a doubled PROM
    clc
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; el2_pause - a few bus cycles for a reset to take; keeps every register
el2_pause:
    push cx
    push ax
    mov cx, 64
.p:
    in  al, dx                  ; an ISA read is ~1 us whatever the CPU
    loop .p
    pop ax
    pop cx
    ret

; -----------------------------------------------------------------------------
; el2_init - the gate array, before ne_init programs the 8390 (nothing on an
; NE1000/NE2000). Its copy of the ring bounds must be the 8390's.
; clobbers: AX, CX, SI (DX is kept: nic_init's contract)
; -----------------------------------------------------------------------------
el2_init:
    cmp byte [eth_el2], 0
    je  .out
    push dx
    cld
    mov si, el2_t_init
    lodsb
    mov cl, al
    xor ch, ch
.l:
    lodsw                       ; AL = the register's offset past 400h,
    mov dx, [eth_base]          ; AH = its value
    add dh, E2_PSTR >> 8        ; (the gate array is base + 400h)
    add dl, al
    adc dh, 0
    mov al, ah
    out dx, al
    loop .l
    pop dx
.out:
    ret

el2_t_init: db 10
            db E2_CNTRL - E2_PSTR,  E2C_THIN        ; the FIFO stopped, BNC
            db E2_PSTR - E2_PSTR,   NE1_PSTART      ; the ring: the 8390's
            db E2_PSPR - E2_PSTR,   NE1_PSTOP
            db E2_DQTR - E2_PSTR,   8               ; bursts of 8
            db E2_GACFR - E2_PSTR,  E2G_NOIRQ
            db E2_IDCFR - E2_PSTR,  0               ; no IRQ, no DMA channel
            db E2_DAMSB - E2_PSTR,  NE1_TXPAGE      ; a valid card address
            db E2_DALSB - E2_PSTR,  0
            db E2_VPTR2 - E2_PSTR,  0xFF            ; the vector pointer at
            db E2_VPTR2+1 - E2_PSTR, 0xFF           ; FFFF0h, Linux's
                                                    ; "harmless" (VP0 resets 0)

; -----------------------------------------------------------------------------
; el2_read / el2_write - ne_dma_read's and ne_dma_write's contract, through
; the gate array's FIFO: AX bytes at card address BX into DS:DI / out of
; DS:SI, which come back advanced past them; every other register kept.
;
; The FIFO is eight bytes deep and STATUS.DPRDY says it may be read or
; written; it is asked once per eight, as Linux asks it, and a FIFO that never
; readies (a card gone) ends the move short rather than hanging.
; -----------------------------------------------------------------------------
el2_read:
    or  ax, ax
    jz  el2_none                ; nothing to move (ne_dma_read's jcxz)
    push ax
    push bx
    push cx
    push dx
    push es
    push ds
    pop es
    mov cl, E2C_START           ; card to host
    call el2_go                 ; DX = STATUS, CX = AX
.blk:
    call el2_rdy
    jc  .stop
    add dx, E2_FIFO - E2_STATUS
    mov bx, 8
.b:
    in  al, dx
    stosb
    dec cx
    jz  .stop
    dec bx
    jnz .b
    sub dx, E2_FIFO - E2_STATUS
    jmp short .blk
.stop:
    pop es
    jmp short el2_stop

el2_write:
    or  ax, ax
    jz  el2_none
    push ax
    push bx
    push cx
    push dx
    push es
    mov cl, E2C_START | E2C_OUTPUT  ; host to card
    call el2_go
.blk:
    call el2_rdy
    jc  .stop
    add dx, E2_FIFO - E2_STATUS
    mov bx, 8
.b:
    lodsb
    out dx, al
    dec cx
    jz  .last
    dec bx
    jnz .b
    sub dx, E2_FIFO - E2_STATUS
    jmp short .blk
.last:
    sub dx, E2_FIFO - E2_STATUS ; the last bytes out of the FIFO before it
    call el2_rdy                ; stops
.stop:
    pop es
    ; (falls into el2_stop)

; el2_stop - the FIFO stopped, and ne_dma_*'s registers back
el2_stop:
    mov dx, [eth_base]
    add dx, E2_CNTRL
    mov al, [el2_cntrl]
    out dx, al
    pop dx
    pop cx
    pop bx
    pop ax
    ret

el2_none:
    ret

; el2_go - CL = the CNTRL bits to start with, BX = the card address, AX = the
; count. out: DX = STATUS's port, CX = the count, AX spent. A count of 0 is
; never asked for (ne2000.inc moves 4 bytes or more)
el2_go:
    mov dx, [eth_base]
    add dx, E2_CNTRL
    mov ch, al                  ; (the count's low byte, banked)
    mov al, [el2_cntrl]
    out dx, al                  ; stopped first
    add dx, E2_DAMSB - E2_CNTRL
    mov al, bh
    out dx, al
    inc dx                      ; E2_DALSB
    mov al, bl
    out dx, al
    sub dx, E2_DALSB - E2_CNTRL
    mov al, [el2_cntrl]
    or  al, cl
    out dx, al                  ; ...and running
    inc dx                      ; E2_STATUS
    mov cl, ch
    mov ch, ah
    ret

; el2_rdy - wait, bounded, for DPRDY at DX (STATUS). CF=1 = it never came
el2_rdy:
    push cx
    mov cx, E2_SPIN
.w:
    in  al, dx
    test al, E2S_DPRDY
    jnz .ok                     ; (CF = 0: `test`)
    loop .w
    stc
.ok:
    pop cx
    ret

; -----------------------------------------------------------------------------
; el2_txchk - the previous transmit lost its carrier: try the other connector.
; Called by ne_tx once the 8390 says that transmit is done. Every register
; kept.
; -----------------------------------------------------------------------------
el2_txchk:
    cmp byte [eth_el2], 0
    je  .out
    push ax
    push dx
    mov dx, [eth_base]
    add dx, NE_TSR
    in  al, dx
    test al, 0x10               ; TSR.CRS: carrier sense lost
    jz  .done
    xor byte [el2_cntrl], E2C_THIN
    add dx, E2_CNTRL - NE_TSR
    mov al, [el2_cntrl]
    out dx, al
.done:
    pop dx
    pop ax
.out:
    ret
