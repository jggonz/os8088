; =============================================================================
; os8088 - nicslot.inc: ONE ETHER.DRV, every card a backend in a SLOT
; (SPEC.md 72.25)
;
; The TCP/IP stack is ~16KB of image and ~10KB of floppy, and until this it was
; on the disk once per card family: ETHER.DRV carried it in front of the 8390,
; PCIETHER.DRV carried it again in front of the RTL8139, and the EtherLink II
; and III would have carried it twice more. A card's own code is ~0.6-1.4KB.
; So there is one driver and the cards are BACKENDS of it, and the trick that
; makes that cost nothing resident is where the spare backends live:
;
;   the SLOT      NIC_SLOTSZ bytes straight after the 32-byte header, at the
;                 fixed address NIC_SLOT. The first backend is assembled there
;                 in place. Every other backend is assembled AT THAT SAME
;                 ADDRESS (a NASM section with vstart=NIC_SLOT), so whichever
;                 one is copied in runs where it was assembled to run - no
;                 relocation, no position-independent code, nothing to fix up.
;   the STORE     ...and those other backends are stored in the FILE where the
;                 receive and transmit frames (eth_rxh/eth_rxb/eth_txb) are in
;                 MEMORY. Nothing reads a frame before a card is up, so until
;                 then those 3,040 bytes are free to carry code; attach tries
;                 the slot's backend, copies the next stored one over it,
;                 tries again, and once a card answers ZEROES THE STORE and the
;                 frames are frames. The backends nobody chose cost no RAM at
;                 all - not in the heap, not in the HMA, not above 1MB.
;
; A BACKEND is a block that starts with the jump table below. The stack calls
; nic_init, nic_rx and the rest as near calls to fixed addresses inside the
; slot (NIC_SLOT + NICJ_*), so the hot path is one extra `jmp` a frame (the
; RTL8139 already paid exactly that through pce_vt). Its state lives in
; ethstate.inc's NIC_STATE, every backend's at once: they are a few bytes
; each, and state inside the slot would be copied over by the next try.
;
; THE ORDER BACKENDS ARE TRIED IN is the order they are laid out, and it is a
; SAFETY order, least invasive first: PCI (BIOS calls only, and only on a 386),
; then the EtherLink III (its ID port, which nothing else decodes), then the
; 8390 family's sweep of jumpered I/O bases, which WRITES to whatever answers.
; The 8390 is also last for a second reason: its probe reads the PROM into
; eth_rxb, which is the store - so nothing may be stored after it.
;
; THE PORTS PAGE'S PIN (SPEC.md 51.9.2) is an ISA base, and a pinned machine
; asks for nothing but the 8390 family at that one address: the PCI and
; EtherLink III finds refuse at once when os88_pin answers, so a pinned
; machine still reads no port it was not told to.
; =============================================================================

NIC_SLOT    equ 32              ; straight after the header (os88drv.inc)
NIC_SLOTSZ  equ 1728            ; the largest backend; every one is checked
NIC_FRAME   equ 1514            ; the largest frame, without the FCS
SK_RINGSLK  equ 1536            ; one 1514-byte frame, rounded up: what a
                                ; receive buffer keeps spare (tcp.inc 72.13.3)

; --- the jump table every backend starts with --------------------------------
NICJ_FIND   equ 0               ; attach's find: CF=0 = a card, and the MAC is
                                ; in eth_mac; CF=1 = none (registers: any but
                                ; DX, which the attach's caller holds)
NICJ_WAKE   equ 3               ; DRVV_WAKE's find: the SAME card, or CF=1
NICJ_INIT   equ 6               ; up and receiving; sets [eth_rcap]
NICJ_RX     equ 9               ; one frame into eth_rxb: CF=0, CX = length
NICJ_TX     equ 12              ; CX bytes of eth_txb, padded to 60
NICJ_STOP   equ 15              ; silenced, its memory freed (detach)
NICJ_HALT   equ 18              ; silenced, its memory KEPT (DRVV_SLEEP)
NICJ_UI     equ 21              ; the card's row on the page: BX = its y, kept
NICJ_LEN    equ 24              ; dw: the backend's length, what a copy moves
NICJ_HEAD   equ 26

nic_find    equ NIC_SLOT + NICJ_FIND
nic_wake    equ NIC_SLOT + NICJ_WAKE
nic_init    equ NIC_SLOT + NICJ_INIT
nic_rx      equ NIC_SLOT + NICJ_RX
nic_tx      equ NIC_SLOT + NICJ_TX
nic_stop    equ NIC_SLOT + NICJ_STOP
nic_sleep   equ NIC_SLOT + NICJ_HALT
nic_ui      equ NIC_SLOT + NICJ_UI

; NIC_HEAD name - open a backend: its jump table, and its length word. The
; targets are <name>_find, _wake, _init, _rx, _tx, _stop, _halt and _ui. Each
; entry is labelled: the stack enters each one at its own address
%macro NIC_HEAD 1
%1_base:
    jmp near %1_find
%1_jwake:
    jmp near %1_wake
%1_jinit:
    jmp near %1_init
%1_jrx:
    jmp near %1_rx
%1_jtx:
    jmp near %1_tx
%1_jstop:
    jmp near %1_stop
%1_jhalt:
    jmp near %1_halt
%1_jui:
    jmp near %1_ui
    dw %1_end - %1_base
%endmacro

; NIC_TAIL name - close it, and prove it fits the slot
%macro NIC_TAIL 1
%1_end:
    times -((%1_end - %1_base) > NIC_SLOTSZ) db 0   ; "TIMES value -1": the
                                ; backend has outgrown NIC_SLOTSZ
%endmacro

; --- the store: where eth_rxh/rxb/txb are, and what the file carries there ---
NIC_STORESZ equ 4 + 2 * (NIC_FRAME + 4)

; -----------------------------------------------------------------------------
; eth_find - find a card: the slot's backend, then each stored one in turn
; out: CF=0 = a card, the store zeroed; CF=1 = none
; clobbers: AX, BX, CX, SI, DI (eth_attach banks them; DX is kept)
;
; A stored backend is recognised by its first byte, the jmp near of its table
; (E9h). The store is zero past the last one - os88drv.py strips that run and
; the loader zeroes it again - and it is zero everywhere once a card has
; answered, so a second DRVV_ATTACH into the same image tries the slot alone.
; -----------------------------------------------------------------------------
%macro NIC_FIND_CODE 0
eth_find:
    call nic_find
    jnc .found
    mov si, nic_store
.next:
    cmp byte [si], 0xE9
    jne .none
    push si
    mov cx, [si + NICJ_LEN]     ; ...its own length, so the copy never reads
    mov di, NIC_SLOT            ; past the image's end
    call mem_copy               ; forward: the slot is below the store
    pop si
    add si, cx
    push si
    call nic_find
    pop si
    jnc .found
    jmp short .next
.none:
    stc
    ret
.found:
    push es                     ; the frames are frames from here on
    push ds
    pop es
    mov di, nic_store
    mov cx, NIC_STORESZ
    xor al, al
    cld
    rep stosb
    pop es
    clc
    ret
%endmacro

; --- NIC_STORE_OPEN: the end of .text - the store's address and the frames ---
%macro NIC_STORE_OPEN 0
    align 16, db 0
nic_store:
eth_rxh     equ nic_store           ; the card's own four-byte receive header
eth_rxb     equ nic_store + 4
eth_txb     equ eth_rxb + NIC_FRAME + 4
os88_drv_end equ nic_store + NIC_STORESZ
OS88_DRV_SIZE equ os88_drv_end - $$
%endmacro

; --- the 32-byte header must end where the slot begins -----------------------
%macro NIC_SLOT_OPEN 0
    times -(($ - $$) != NIC_SLOT) db 0  ; "TIMES value -1": the slot must
                                ; start straight after the driver header
%endmacro

; --- NIC_STATE: every backend's words at once (ethstate.inc) ------------------
; The 8390's four are not zero at load, so they lead; the rest are.
%macro NIC_STATE 0
eth_txpg:   db NE_TXPAGE        ; the 8390's ring, as ne_init picked it
eth_pstart: db NE_PSTART
eth_pstop:  db NE_PSTOP
eth_next:   db NE_PSTART + 1    ; the page WE will read next
eth_rcap:   dw 0                ; what the card's receive buffer can absorb
                                ; past one frame: nic_init sets it, and
                                ; tcp.inc's sk_cardcap answers it
eth_el2:    db 0                ; 1 = the 8390 is a 3c503's (el2.inc)
el2_cntrl:  db 0                ; ...and its gate array's CNTRL at rest: the
                                ; transceiver bit, which el2_txcheck flips
el3_idp:    dw 0                ; the EtherLink III's ID port (el3.inc)
pce_name:   dw 0                ; the PCI card's name, for the page
pce_vt:     times PCEV_HALT/2+1 dw 0 ; the chosen PCI backend's vectors
rt_seg:     dw 0                ; the RTL8139 ring's claim, as OSAPI_MEM_P
rt_lin:     dw 0, 0             ; ...its linear (bus) base
rt_par:     dw 0                ; ...that as a paragraph (below 1MB)
rt_win:     dw 0                ; ...and rt_es's window over it, 0 = none
rt_off:     dw 0                ; the read offset in the ring
rt_txn:     db 0                ; the transmit slot to use next
%endmacro
