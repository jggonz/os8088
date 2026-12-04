; =============================================================================
; os8088 - nic8390.inc: the 8390 family as an ETHER.DRV backend (SPEC.md 72.25)
;
; The NE1000 and NE2000 (ne2000.inc, SPEC.md 72.2) and the 3Com EtherLink II,
; the 3c503 (el2.inc, SPEC.md 72.26): one DP8390 core, two ways of moving bytes
; through it. The core's ring, transmit and overflow code is ne2000.inc's, and
; the EtherLink II replaces only the two movers (ne_dma_read, ne_dma_write)
; with its gate array's FIFO - so a 3c503 is a few hundred bytes here and not
; a driver.
;
; LAST in the store, and that is load-bearing: ne_probe reads the card's PROM
; into eth_rxb, which is where the store is (nicslot.inc).
; =============================================================================

    NIC_HEAD ne8

; --- the I/O bases a card is jumpered to, in the order they are tried --------
; **0x360 IS DELIBERATELY LAST AND 0x378 IS NOT HERE AT ALL.** The probe WRITES
; to the reset port of whatever answers, and 0x378 is a parallel port - which
; on this machine is NET.DRV's cable (SPEC.md 62). 0x360 overlaps LPT2 on some
; boards, so it is tried only after everything else has said no.
eth_bases:  dw 0x300, 0x320, 0x340, 0x280, 0x2C0, 0x240, 0x360, 0
%ifdef ETH_BASE
eth_fixed:  dw ETH_BASE
%endif

; -----------------------------------------------------------------------------
; ne8_find - the Ports page's pin first, then a fixed base, then the sweep
; (SPEC.md 51.9.2: a pinned card is probed at its one address and nothing
; else on the bus is so much as read)
; -----------------------------------------------------------------------------
ne8_find:
    call os88_pin
    or  al, al
    jz  .auto
    cmp al, DRVPIN_OFF          ; Off - which the page does not offer for a
    je  .none                   ; card - looks nowhere
    xor ah, ah
    shl ax, 1
    add ax, DRVPIN_BASE
    jmp short ne8_at            ; ...one address, and its answer is ours
.auto:
%ifdef ETH_BASE
    mov ax, [eth_fixed]         ; `make ETHBASE=0x320`: one address and no
    jmp short ne8_at            ; sweep
%else
    ; -----------------------------------------------------------------------
    ; **THE NE2000 SWEEP FIRST, THE ETHERLINK II's SECOND** (SPEC.md 72.26).
    ; el2_probe only READS until a 3Com PROM is proved, and that once looked
    ; like reason enough to run it first. It is not: its gate array lives at
    ; base + 400h, and an ISA clone that decodes ten address bits answers
    ; there as at base. An NE2000 clone at 300h reads 713h and 714h - the
    ; 3c503 probe at 310h - as 313h and 314h, ITS DATA PORT, and a data port
    ; read with no remote DMA set up holds the bus for ever on such a card:
    ; the owner's UMC UM9003 board froze the machine at "Loading drivers"
    ; (2026-12-04). ne_probe at a 3c503's base is harmless - CR, then a
    ; reset port and a data port the 3c503 does not decode (FFh, a multicast
    ; MAC, refused) - so the sweep that can find an NE2000 goes first, and a
    ; machine with one never runs the gate array reads at all.
    ; -----------------------------------------------------------------------
    mov bx, eth_bases
.try:
    mov ax, [bx]
    or  ax, ax
    jz  .el2
    mov [eth_base], ax
    add bx, 2
    call ne_probe
    jc  .try
    ret
.el2:
%ifdef NE_EL2
    jmp el2_sweep               ; ...and the EtherLink II's eight bases
%endif
%endif
.none:
    stc
    ret

; ne8_at - AX = the one base to ask: a 3c503 there, or an NE1000/NE2000
ne8_at:
    mov [eth_base], ax
%ifdef NE_EL2
    call el2_probe
    jnc .out
%endif
    call ne_probe
.out:
    ret

; ne8_wake - the card at the base attach found it at, and nowhere else: a
; card that moved is another card (SPEC.md 51.2.5)
ne8_wake:
%ifdef NE_EL2
    cmp byte [eth_el2], 0
    je  ne_probe
    jmp el2_probe
%else
    jmp ne_probe
%endif

; ne8_init - the core, and what its ring can absorb (tcp.inc's sk_cardcap)
NE2_CAP     equ (NE_PSTOP - NE_PSTART) * 256 - SK_RINGSLK
NE1_CAP     equ (NE1_PSTOP - NE1_PSTART) * 256 - SK_RINGSLK
%if SK_RXMAX > NE2_CAP
    %error "SK_RXMAX no longer fits an NE2000's receive ring"
%endif
%if SK_RXMID > NE1_CAP
    %error "SK_RXMID no longer fits an NE1000's receive ring"
%endif
ne8_init:
%ifdef NE_EL2
    call el2_init               ; the gate array first: nothing, on an NE
%endif
    ; --- WORDS, on a 16-bit card on a 16-bit bus (SPEC.md 72.2.3) -----------
    ; The PROM read doubled (ne_probe's [eth_dbl]) and the CPU can make a
    ; 16-bit I/O cycle: an 8088's `in ax, dx` is two byte cycles at one port,
    ; so it stays byte-wide there, as does the PicoMEM's 8-bit NE2000, whose
    ; PROM reads single.
    mov byte [eth_wide], 0
    cmp byte [eth_dbl], 0
    je  .nw
    push ax
    call OSAPI_CPU_INFO         ; AL = the CPU, every other register kept
    cmp al, CPU_286
    pop ax
    jb  .nw
    mov byte [eth_wide], 1
.nw:
    call ne_init
    mov word [eth_rcap], NE2_CAP
    cmp byte [eth_word], 0
    jne .r
    mov word [eth_rcap], NE1_CAP ; the NE1000's half - and the 3c503's, whose
.r:                             ; 8KB is mapped as an NE1000's is
    ret

ne8_rx      equ ne_rx
ne8_tx      equ ne_tx
ne8_stop    equ ne_stop
ne8_halt    equ ne_stop         ; the 8390 holds no memory of its own

; ne8_ui - the card's row: its name and its I/O base as four hex digits
ne8_ui:
    mov si, eu_s_ne1
    cmp byte [eth_word], 0
    je  .kind
    mov si, eu_s_ne2
.kind:
%ifdef NE_EL2
    cmp byte [eth_el2], 0
    je  .named
    mov si, eu_s_el2
.named:
%endif
    jmp eu_card                 ; ...and its I/O base (etherui.inc)

eu_s_ne1:   db 'Ne1000', 0
eu_s_ne2:   db 'Ne2000', 0
%ifdef NE_EL2
eu_s_el2:   db '3c503', 0
%endif

%include "ne2000.inc"
%ifdef NE_EL2
%include "el2.inc"
%endif

    NIC_TAIL ne8
