; =============================================================================
; os8088 - ETHER.DRV
;
; An NE1000/NE2000 card and a TCP/IP stack, answering the SAME socket verbs
; NET.DRV answers over a parallel cable (SPEC.md 62.11, drivers/net/netpkg.inc).
; That is the whole claim of docs/plans/completed/NET-STACK-PLAN.md stage E and it is the test
; of whether stage A's boundary was drawn in the right place: the browser and
; Telnet are not rebuilt against a new interface here, they ask for a socket
; and get one from a card instead of a cable.
;
; What DID have to change is one line of that question, and it is worth saying
; plainly rather than claiming a clean pass. A package names a publication
; CLASS, and this driver is in DRVC_NET where NET.DRV is in DRVC_FILE - it
; serves no volume, so it has no business in the file redirector's slot, and
; a machine may have both attached at once. So `NET_CLASS` stopped being a
; constant and became `[net_cls]`, a byte apps/os88sock.inc's `net_find` sets
; by asking each candidate class for NETV_IDENT. Three lines in each package,
; none of them about Ethernet.
;
; --- WHAT IS IN HERE --------------------------------------------------------
;   nicslot.inc the card SLOT: one driver, every card a backend (72.25)
;   nicpci.inc  PCI: the PCI BIOS and the RTL8139        (SPEC.md 125)
;   el3.inc     the 3Com EtherLink III, the 3c509        (SPEC.md 72.27)
;   nic8390.inc the 8390: NE1000, NE2000 and the 3c503   (SPEC.md 72.2, 72.26)
;   inet.inc    ARP, IP, ICMP echo, UDP, checksums      (SPEC.md 72.3)
;   tcp.inc     TCP, windowed, NET_SOCKS connections    (SPEC.md 72.4)
;   dns.inc     DHCP for our address, DNS for theirs    (SPEC.md 72.5)
;   etherui.inc the Control Panel page                  (SPEC.md 72.6)
;
; --- IT POLLS, AND HOOKS NOTHING --------------------------------------------
; No interrupt vector, no IRQ line, no DMA channel. The card's receive ring
; holds about ten frames and is drained from inside the socket verbs a package
; already calls once a tick (SPEC.md 72.2.1). DRVV_ATTACH is therefore
; all-or-nothing for free: there is nothing to unhook, so the refusal path has
; nothing to undo.
;
; --- THE ONE BLOCKING THING IS DHCP, AT DRVV_READY --------------------------
; Every socket verb is non-blocking because netpkg.inc says so. Acquiring an
; address is not a socket verb: it happens once, at attach, where the machine
; is already waiting for a driver to load off a floppy - so it spins the pump
; for up to DHCP_WAIT ticks and gives up rather than making every later call
; carry a "not configured yet" state nothing would poll.
; =============================================================================

%define NETPKG_DRIVER           ; netpkg.inc's constants, not its client half
%define OS88_DRV_HICLAIM         ; ...and its socket pool there too (item 83:
                                ; sk_seg is only ever loaded, and sk_reloc
                                ; is the one store a move needs)
%define OS88_DRV_HIGHOK          ; kern_mega may run this image above 1MB
                                ; (KERN-MEGA-PLAN item 82: no paragraph
                                ; arithmetic on its own segment, no BIOS or
                                ; DMA buffer in it)
%define NIC_STORE                ; the frames at the END, over the stored
                                ; card backends (SPEC.md 72.25)
%define NE_EL2                   ; the 3Com EtherLink II in the 8390 backend
%define OS88_DRV_WAKES           ; SLEEP/WAKE: kept across a hibernate (51.2.5)
%include "os88drv.inc"
%include "netpkg.inc"
%include "nicslot.inc"

    OS88_DRIVER 'ether', DRVC_NET, eth_entry

; --- THE SLOT, and the backend assembled in it: PCI, tried first -------------
    NIC_SLOT_OPEN
%include "nicpci.inc"
    times NIC_SLOTSZ - ($ - pce_base) db 0

%include "ethdrv.inc"            ; ...the rest of the driver: the stack, its
                                ; state, and at its end NIC_STORE_OPEN

; --- THE STORE: the other backends, assembled at the slot, kept in the frames
; In the order they are tried (nicslot.inc): the 8390's sweep LAST.
section .nicel3 follows=.text vstart=NIC_SLOT align=1
%include "el3.inc"
section .nic8390 follows=.nicel3 vstart=NIC_SLOT align=1
%include "nic8390.inc"
NIC_STORED  equ (el3_end - el3_base) + (ne8_end - ne8_base)
section .nicpad follows=.nic8390 vstart=0 align=1
    times NIC_STORESZ - NIC_STORED db 0 ; "TIMES value negative": the stored
                                ; backends no longer fit the frames
%if SK_RXMID > RT_RING - SK_RINGSLK
    %error "SK_RXMID no longer fits the RTL8139's receive ring"
%endif
section .text                   ; (asmrules: every file ends in .text)
