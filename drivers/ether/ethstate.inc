; =============================================================================
; os8088 - drivers/ether/ethstate.inc
;
; THE STACK'S STATE - the card, the addresses, the sockets and the frames.
;
; Cut out of ether.asm so os88net.com can host the same stack (ethsock.inc's
; header). In a DRIVER all of it ships inside the image, because a driver's
; bss does (SPEC.md 51); in a .COM it is ordinary uninitialised data.
;
; The ne2000 words at the top are the CARD's and a packet-driver host leaves
; them alone - they cost 14 bytes there and keep this file one file. (It was
; 46 while the 32-byte PROM image lived here; ne_probe reads that into
; eth_rxb now, which is free at the only moment it is wanted.)
; =============================================================================
; =============================================================================
; STATE - all of it in the image, because a driver's bss ships inside it
; =============================================================================
; --- where the addresses below CAME FROM ------------------------------------
; With [eth_mode], because they are one fact: it was ethcfg.inc's, and a
; program with no Control Panel page still has a mode.
ECM_DHCP    equ 0
ECM_MAN     equ 1

; --- THE CELLS THAT ARE NOT ZERO AT LOAD, FIRST ------------------------------
; ...so that everything after them is one run of zeros to the image's end:
; os88drv.py strips what it can of that run and LZ4 codes the rest as one
; match, where each zero run BETWEEN two of these cost the file a few bytes
; (driver size pass 2 - each cell moved here from beside its fellows, whose
; comments still say where it belongs)
eth_bcmac:                      ; the MAC every broadcast goes to, whose
ip_bcast:   times 6 db 0xFF     ; first four bytes are also the IP broadcast
                                ; address - the same six 0xFF bytes,
                                ; read-only to both of their readers
eth_ipid:   dw 1                ; (scratch, below: the next IP identification)
eth_lport:  dw 49152            ; (scratch, below: the next ephemeral port)
dns_sk:     db 0xFF             ; (DHCP and DNS, below: no socket resolving)
sk_rxcap:   dw SK_RXCAP0        ; (the sockets, below: the shape inside the
sk_txcap:   dw SK_TXCAP0        ; claim, and where the TX rings start - it
sk_txoff:   dw SK_RXCAP0 + SK_NLEAN * SK_LEANRX ; moves with the RX size, so it
                                ; is computed once at the claim and not
                                ; derived at each call)
%ifdef ETH_IP
eth_static: db ETH_IP           ; (`make ETHIP=`: the baked-in address)
            db ETH_MASK
            db ETH_GW
            db ETH_DNS
%endif
%ifndef ETH_NOEMIT
eth_cslot:  db 0xFF             ; the slot inside the current verb, which
                                ; sk_alloc stamps on a new socket
%endif
    NIC_STATE                   ; the backend's own words, LAST of the
                                ; non-zero ones because the 8390's are and
                                ; the RTL8139's are not (nicslot.inc)

eth_base:   dw 0                ; the card's I/O base, 0 = none
eth_up:     db 0                ; ne_init has run
eth_word:   db 0                ; 1 = a 16-bit card (NE2000): the 16KB map
eth_dbl:    db 0                ; 1 = its PROM read doubled - a 16-bit BUS card
                                ; (ne_probe stores the pair as ONE word: keep
                                ; it straight after eth_word)
eth_wide:   db 0                ; 1 = ...on a 286 or better: WORD transfers
                                ; (ne8_init decides, ne2000.inc's movers obey)
eth_mac:    times 6 db 0

; --- the addresses, four bytes each and always in WIRE order -----------------
; They are contiguous and eth_attach zeroes all sixteen in one call, so a
; second attach cannot inherit the first machine's network.
eth_ip:     times 4 db 0
eth_mask:   times 4 db 0
eth_gw:     times 4 db 0
eth_dns:    times 4 db 0
eth_mode:   db ECM_DHCP         ; ECM_*: where the four above came from

; --- scratch -----------------------------------------------------------------
eth_pr:     db 0                ; the protocol of the frame being built
eth_dip:    times 4 db 0        ; ...and where it is really going
%ifndef ETH_NORAW
eth_dport:  dw 0                ; ...and, NETV_UDPTX's, the port: the
                                ; package's six bytes land on these two
                                ; (ethsock.inc), where ip_start banks a
                                ; destination anyway
  %if eth_dport != eth_dip + 4
    %error "NETV_UDPTX reads the destination's six bytes into eth_dip and eth_dport"
  %endif
%endif
eth_ph2:    times 4 db 0        ; a 32-bit scratch for sequence arithmetic
eth_oflg:   db 0                ; the flags tcp_out is sending...
eth_flg:    db 0                ; ...and the ones tcp_seg received. TWO WORDS
                                ; AND NOT ONE: tcp_seg reads the received
                                ; flags after calling tcp_ack, and a shared
                                ; byte made a FIN look like whatever we last
                                ; sent
eth_adv:    db 0                ; did the last segment advance RCV.NXT?
eth_dlen:   dw 0
eth_doff:   dw 0                ; ...and where in the send ring it starts
eth_tlen:   dw 0                ; the TCP segment, header included
eth_thl:    dw 0                ; ...its header length, options included
eth_seglen: dw 0                ; ...and its data
eth_udplen: dw 0                ; a datagram's payload, from the UDP header
eth_lportr: dw 0                ; the ports the frame in eth_rxb names
eth_rport:  dw 0
eth_now:    dw 0
eth_dl:     dw 0
eth_hnd:    db 0
eth_useg:   dw 0                ; the calling package's segment (eth_pkg)
eth_busy:   db 0                ; THE CARD'S MUTEX (SPEC.md 72.2.2). One byte,
                                ; and the first thing in this driver that two
                                ; tasks touch: eth_useg above is one word for
                                ; whichever package is inside, eth_rxb is one
                                ; frame, and the 8390's register file is PAGED
eth_lasterr: db 0

; --- RAW MODE (SPEC.md 72.22) ------------------------------------------------
; Set by NETV_RAW while somebody else is the stack. It gates eth_pump rather
; than eth_frame, so our own stack cannot take a frame off the ring the raw
; consumer is waiting for - see eth_v_raw for why that is the safe end to gate.
eth_raw:    db 0                ; 1 = the wire belongs to the raw consumer
eth_nraw:   dw 0                ; frames handed to it, for the same reason
                                ; eth_ncall exists: "answered wrongly" and
                                ; "never asked" look identical from the guest
eth_nrawtx: dw 0

; --- counters, for the Control Panel page ------------------------------------
eth_nrx:    dw 0
eth_ntx:    dw 0
eth_ndrop:  dw 0
%ifdef ETHDIAG
eth_del3:   db 0                ; a 3c509 is in the slot (ETHDIAG=1, Makefile)
eth_dtx:    db 0                ; ...and its last transmit status byte
eth_dovr:   dw 0                ; ...and the receive overruns it counted
%endif
eth_novw:   dw 0
eth_nping:  dw 0
eth_nseg:   dw 0
eth_nretx:  dw 0
eth_ncall:  dw 0                ; package-door calls (eth_pkg)

; --- ARP ---------------------------------------------------------------------
arp_used:   times ARP_N db 0
arp_rr:     db 0
arp_ip:     times ARP_N * 4 db 0
arp_ha:     times ARP_N * 6 db 0

; --- DHCP and DNS ------------------------------------------------------------
dhcp_st:    db DH_IDLE
dhcp_try:   db 0
dhcp_tmo:   dw 0
dhcp_xid:   times 4 db 0
dhcp_off:   times 4 db 0
dhcp_srv:   times 4 db 0
dhcp_wk:    db 0                ; 1 = the REQUEST out is a wake's (72.5.3)
dns_try:    db 0
dns_id:     dw 0
dns_lport:  dw 0
dns_tmo:    dw 0
dns_cip:    times 4 db 0        ; the last name answered, and its address
dns_cnm:    times NET_HOSTMAX db 0  ; (dns_cached, SPEC.md 72.5.1)

; --- the sockets and the frames ---------------------------------------------
; **A DRIVER EMITS THESE AND A .COM RESERVES THEM.** A driver's bss ships
; inside its image (SPEC.md 51), so here they are 16,776 bytes of literal
; zeros and have to be; in a .COM they are 16,776 bytes of literal zeros ON A
; FLOPPY, which is 33 clusters of a 360KB disk spent saying nothing.
; ETH_NOEMIT is os88net.asm's, and it declares the same labels past the end of
; its image - where DOS has already given it the memory (SPEC.md 62.11.1).
;
; THE COST OF NOT EMITTING THEM IS THAT THEY ARRIVE DIRTY, and that is the
; caller's to pay: DOS zeroes nothing, which is PERFORMANCE.md's DIRTYRAM
; lesson in another place - a socket table full of rubbish is a table of
; sockets that are already open.
; -----------------------------------------------------------------------------
; THE RINGS ARE A CLAIM NOW, NOT BSS (SPEC.md 72.13)
;
; They were `times NET_SOCKS * SK_RXCAP db 0` here, which cost every machine
; that loads this driver 6KB whether it ever opens a socket or not, and could
; not be any other size. The receive ring IS the TCP window, and the window
; is what bounds throughput on a machine this slow - measured, 1024 bytes per
; 140ms turnaround is 7.1 KB/s and no buffer above it can help - so the size
; needs to be a decision the machine makes, not a constant somebody picked.
;
; [sk_seg] is the claim; the rings live at offset 0 in it, RX first. The caps
; are words because the code that walks them is the same code at every size.
; (The SHIFTS that used to live here are gone: a socket carries its own ring
; base and capacity in its record now, because the ring's address used to be
; the slot NUMBER and that is what welded the two together - SPEC.md 72.21.) TOTAL MUST STAY UNDER 64KB - the offsets into it are 16
; bits - which is what caps RX at 8192 with four sockets.
; -----------------------------------------------------------------------------
sk_seg:     dw 0                ; the claim, 0 = none (and every socket verb
                                ; refuses, because a ring is not optional)
sk_base:    dw 0                ; ...and the RX area's offset INSIDE it. The
                                ; driver claims a segment of its own so this
                                ; is 0; the DOS partner (SPEC.md 62.11.1) has
                                ; no claim heap and hosts the rings in its own
                                ; bss, where they are not at offset zero
sk_rused:   times SK_NRING db 0         ; which pool rings are handed out
                                        ; (SPEC.md 72.21) - one byte a ring,
                                        ; and the whole allocator's state
sk_want:    dw 0                ; the RX size the user ASKED for, 0 = auto
sk_lrun:    dw 0                ; the largest free run at the claim, in
                                ; PARAGRAPHS (OSAPI_MEM_P's MEMP_AVAIL):
                                ; no rung bigger than it is tried (sk_try)

%ifndef ETH_NOEMIT
eth_users:  dw 0                ; a bit per instance slot using the network:
                                ; the pool is held while any is set, or while
                                ; any ring is out (SPEC.md 72.13.4)
    align 2, db 0               ; **THE TABLE AND THE FRAMES ON A WORD.** On
                                ; an 8088 a word costs the same wherever it
                                ; is; on an 8086, a V30 and every 286 and up
                                ; one at an odd address is two bus cycles,
                                ; and these are the words of every record
                                ; tcp_match walks and the `lodsw` of every
                                ; checksum. Wire Arena's UDP state moved them
                                ; all odd; this holds them even whatever
                                ; moves next (driver size pass 2)
sk_tab:     times NET_SOCKS * SK_SZ db 0
%ifndef NIC_STORE                ; ETHER.DRV keeps these three at the END,
                                ; where the file carries the stored card
                                ; backends instead of their zeros (SPEC.md
                                ; 72.25, nicslot.inc's NIC_STORE_OPEN)
eth_rxh:    times 4 db 0        ; the card's own four-byte receive header
eth_rxb:    times NIC_FRAME + 4 db 0
eth_txb:    times NIC_FRAME + 4 db 0
%endif
%ifndef ETH_NORAW
; --- a package's UDP port and its queue (SPEC.md 72.24, ethsock.inc) ---------
; ALL ZERO AT LOAD, so they are the tail of the trailing zeros and not a run
; of them in mid-image (driver size pass 2: they were ethsock.inc's, and
; eth_uslot was 0xFF there - which nothing read: eth_v_gone tests it only
; to clear eth_uport, and that is 0 until a bind writes the two together)
eth_uport:  dw 0                ; the package's port, 0 = none
eth_uqe:    dw 0                ; where the queue ENDS, in bytes: UQ_SZ a
                                ; datagram queued, slot 0 the oldest
eth_uqdrop: dw 0                ; ...dropped, the queue full
eth_uq:     times UQ_N * UQ_SZ db 0
eth_uslot:  db 0                ; ...the port's instance
%endif
%endif

