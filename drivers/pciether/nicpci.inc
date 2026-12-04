; =============================================================================
; os8088 - nicpci.inc: PCI cards as an ETHER.DRV backend (SPEC.md 72.25, 125)
;
; What was PCIETHER.DRV's own: the PCI BIOS (pci.inc), the family's table and
; dispatch, and the RTL8139 (rtl8139.inc). It was a whole driver - the stack
; again in front of ~800 bytes of card - and is a backend of ETHER.DRV now,
; FIRST in the slot because its probe is the least invasive there is: BIOS
; calls on a 386 or better, and nothing at all below one (pci_probe's head).
;
; The family stays a family: the next PCI card is a row in pce_tab and a
; <card>.inc beside rtl8139.inc, dispatched through pce_vt, exactly as before.
; =============================================================================

PCE_ROW     equ 8               ; a pce_tab row: vendor, device, name, vectors
PCEV_CLAIM  equ 0               ; ...the vectors, in order
PCEV_INIT   equ 2
PCEV_RX     equ 4
PCEV_TX     equ 6
PCEV_STOP   equ 8
PCEV_HALT   equ 10              ; stop's first half: the card silenced, its
                                ; memory kept - DRVV_SLEEP's (SPEC.md 51.2.5)

    NIC_HEAD pce

pce_tab:                        ; the backends, in the order they are tried
    dw 0x10EC, 0x8139, rt_name, rt_vtab
    dw 0

; --- the dispatch: one jmp through the chosen backend's vector ---------------
pce_rx:     jmp [pce_vt + PCEV_RX]
pce_tx:     jmp [pce_vt + PCEV_TX]
pce_stop:   jmp [pce_vt + PCEV_STOP]
pce_halt:   jmp [pce_vt + PCEV_HALT]

PCE_CAP     equ RT_RING - SK_RINGSLK
pce_init:
    call [pce_vt + PCEV_INIT]
    mov word [eth_rcap], PCE_CAP ; the 8KB ring less a frame: the middle
    ret                         ; rung, as for an NE1000 (SPEC.md 125.4)

; the card's row: its name, and no I/O base (SPEC.md 125.2)
pce_ui:
    mov si, [pce_name]
    jmp eu_val

; -----------------------------------------------------------------------------
; pce_find - probe the bus, take the first card pce_tab knows, load its
; vectors and let it claim what it needs (DRVV_ATTACH's half, and DRVV_WAKE's:
; the BAR may have moved across a POST and SLEEP kept the ring's claim, which
; rt_claim finds held)
; out: CF=0 and [eth_base] = its I/O base; CF=1 = no card, no memory for it,
; or a pinned machine (nicslot.inc: a pin is an ISA base and asks for the 8390)
; clobbers: AX, BX, CX, DI. SI and DX are kept
;
; A REFUSED CLAIM LEAVES [eth_base] SET, and that is the attach's own rule:
; the next backend's find writes its own, and a refused attach is handed
; straight back to the heap
; -----------------------------------------------------------------------------
pce_wake:
pce_find:
    push si
    call os88_pin
    or  al, al
    stc
    jnz .out
    call pci_probe              ; BX = bus/devfn, AX = base, SI = the row
    jc  .out
    mov [eth_base], ax
    mov ax, [si+4]
    mov [pce_name], ax
    mov si, [si+6]              ; the backend's vectors...
    mov di, pce_vt
    mov cx, PCEV_HALT + 2
    call mem_copy
    call [pce_vt + PCEV_CLAIM]  ; ...and its memory
.out:
    pop si
    ret

%include "pci.inc"
%include "rtl8139.inc"

    NIC_TAIL pce
