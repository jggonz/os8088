; =============================================================================
; The 8390 - NE1000 and NE2000, one core (SPEC.md 72.2)
;
; National Semiconductor's DP8390 is the chip in both, and the difference
; between the cards is the width of the bus around it: an NE1000 is 8-bit with
; 8KB of buffer, an NE2000 is 16-bit with 16KB. **This driver drives both as
; 8-BIT**, and that is not a simplification to be improved on later - it is
; SPEC.md 52's rung-1 lesson in a second place. An 8088's `in ax, dx` is TWO
; 8-BIT BUS CYCLES AT THE SAME PORT: the high half of every word is lost, and
; it assembles, runs, and delivers a frame with every other byte wrong.
; Byte-wide transfers are what the target machine can do, so byte-wide is what
; this does, on every card and every CPU.
;
; --- THE REGISTER FILE IS PAGED, AND THAT IS THE COMMONEST BUG --------------
; Sixteen ports at the card's base select one of four pages through CR's top
; two bits. PSTART, RCR and ISR are page 0; PAR0..5 and CURR are page 1. A
; routine that leaves the card on page 1 and returns to one that expects page
; 0 reads CURR as BNRY and the ring walks backwards. **Every routine here
; leaves the card on PAGE 0**, and the two that need page 1 put it back before
; they return.
;
; --- READ AND WRITE ARE DIFFERENT REGISTERS AT ONE PORT ---------------------
; Page 0 offset 0x0C is RSR when you read it and RCR when you write it; 0x01
; is CLDA0 read and PSTART write. So the names below come in pairs and the
; write-side name is the one to reach for when emitting a value. Using the
; read-side name for a write assembles perfectly and configures nothing.
;
; --- THE RING IS THE CARD'S, AND WE ONLY HOLD ONE POINTER -------------------
; Received frames land in a circular buffer of 256-byte pages between PSTART
; and PSTOP. CURR is where the CARD will write next; BNRY is the last page WE
; have read. The ring is EMPTY when they meet, which is why BNRY trails
; [eth_next] by one page and never catches up: a BNRY that equals CURR is a
; ring the card believes is full, and it stops receiving without saying so.
;
; **AND A FRAME CAN STRADDLE PSTOP.** The card's LOCAL DMA wraps at the ring
; end; its REMOTE DMA - the window we read through - does not. A frame that
; began three pages below PSTOP is read as one linear run straight off the end
; of packet memory, which returns rubbish for the tail and says nothing. Every
; read here is split at PSTOP by ne_ring_read.
;
; --- NO INTERRUPT, AND THAT IS DELIBERATE (SPEC.md 72.2.1) ------------------
; The ring is drained by POLLING, from inside the socket verbs a package
; already calls every tick. An ISR would have to run at IF=0 on a machine
; whose kernel is not re-entrant, for a card that can hold ten frames while it
; waits; what it would buy is latency this application cannot use, and what it
; would cost is the one class of bug this tree has no way to reproduce.
; =============================================================================

; --- page 0, READ side -------------------------------------------------------
NE_CR       equ 0x00            ; command, on every page
NE_CLDA0    equ 0x01
NE_CLDA1    equ 0x02
NE_BNRY     equ 0x03            ; read AND write
NE_TSR      equ 0x04
NE_NCR      equ 0x05
NE_FIFO     equ 0x06
NE_ISR      equ 0x07            ; read AND write-1-to-clear
NE_CRDA0    equ 0x08
NE_CRDA1    equ 0x09
NE_RSR      equ 0x0C
NE_CNTR0    equ 0x0D
NE_CNTR1    equ 0x0E
NE_CNTR2    equ 0x0F

; --- page 0, WRITE side (same ports, different registers) --------------------
NE_PSTARTR  equ 0x01
NE_PSTOPR   equ 0x02
NE_TPSR     equ 0x04            ; transmit page start
NE_TBCR0    equ 0x05            ; transmit byte count
NE_TBCR1    equ 0x06
NE_RSAR0    equ 0x08            ; remote DMA start address
NE_RSAR1    equ 0x09
NE_RBCR0    equ 0x0A            ; remote DMA byte count (read AND write)
NE_RBCR1    equ 0x0B
NE_RCR      equ 0x0C            ; receive configuration
NE_TCR      equ 0x0D            ; transmit configuration
NE_DCR      equ 0x0E            ; data configuration
NE_IMR      equ 0x0F            ; interrupt mask

; --- page 1 ------------------------------------------------------------------
NE_PAR0     equ 0x01            ; ...our own address, six bytes
NE_CURR     equ 0x07
NE_MAR0     equ 0x08

; --- and the two ports outside the register file -----------------------------
NE_DATA     equ 0x10            ; the remote DMA window
NE_RESET    equ 0x1F
NE_DCRW     equ 0x49            ; DCR: word-wide, normal, FIFO 8 (eth_wide)

; --- CR bits -----------------------------------------------------------------
NE_STP      equ 0x01
NE_STA      equ 0x02
NE_TXP      equ 0x04
NE_RD_READ  equ 0x08            ; remote DMA: read from the card
NE_RD_WRITE equ 0x10            ; ...write to it
NE_RD_ABORT equ 0x20            ; ...abort/complete
NE_PAGE1    equ 0x40

; --- ISR bits ----------------------------------------------------------------
NE_PRX      equ 0x01
NE_PTX      equ 0x02
NE_RXE      equ 0x04
NE_TXE      equ 0x08
NE_OVW      equ 0x10            ; the ring overflowed: ne_overflow recovers
NE_CNT      equ 0x20
NE_RDC      equ 0x40            ; remote DMA complete
NE_RST      equ 0x80

; --- the buffer layout, in 256-byte pages ------------------------------------
; The NE2000's packet memory starts at 16KB (page 0x40) and runs to 32KB
; (0x80). Six pages of transmit is one full 1514-byte frame with room to
; spare; the rest is the receive ring - 58 pages, about ten frames, which is
; what makes polling at 18.2 Hz safe (SPEC.md 72.2.1).
;
; **AN NE1000 HAS HALF OF IT**, 8KB at page 0x20..0x40, so the layout is
; picked at probe time from what the PROM said the card was - and, when it
; says 8-bit, from what the MEMORY says too (ne_memok, SPEC.md 72.2: the
; PicoMEM's NE2000 has an 8-bit PROM and the 16KB map). Every constant
; below is therefore a variable in [eth_pstart]/[eth_pstop]/[eth_txpg] and the
; equs are the NE2000 case they are initialised to.
NE_TXPAGE   equ 0x40
NE_TXPAGES  equ 6
NE_PSTART   equ NE_TXPAGE + NE_TXPAGES
NE_PSTOP    equ 0x80
NE1_TXPAGE  equ 0x20
NE1_PSTART  equ NE1_TXPAGE + NE_TXPAGES
NE1_PSTOP   equ 0x40
NE_FRAME    equ 1514            ; the largest Ethernet frame without the FCS
NE_MINFRAME equ 60              ; ...and the smallest one may put on the wire

; --- and the two SPINS, sized from the 4.77MHz machine (PERFORMANCE.md rule 3)
; A spin is not "as large as the counter goes": one turn of either is a port
; read behind a near call+ret, ~23 us on an 8088, so the count IS the time.
; The 8390 finishes a remote DMA of a whole frame in well under a millisecond
; and a transmit of one in ~1.2 ms plus backoff, so these are 9 ms and 92 ms -
; two orders of headroom each, and a card that has gone away costs a tenth of
; a second per frame rather than the 1.6 SECONDS `mov cx, 0` bought.
NE_RDCSPIN  equ 400             ; remote DMA complete (ne_dma_write)
NE_TXSPIN   equ 4000            ; the previous transmit is done (ne_tx)

; -----------------------------------------------------------------------------
; ne_out / ne_in - one card register
; in:  AL = the register (base-relative); ne_out also AH = the byte
; out: ne_in: AL = the byte
; clobbers: flags (ne_in also AL, which is its answer)
; -----------------------------------------------------------------------------
ne_out:
    push dx
    mov dl, al
    xor dh, dh
    add dx, [eth_base]
    push ax
    mov al, ah
    out dx, al
    pop ax
    pop dx
    ret

ne_in:
    push dx
    mov dl, al
    xor dh, dh
    add dx, [eth_base]
    in  al, dx
    pop dx
    ret

; -----------------------------------------------------------------------------
; ne_dma_read - AX bytes from card address BX into DS:DI
; in:  AX = count, BX = the card's own address, DI = where to put them
; out: DI advanced past the bytes
; clobbers: flags
;
; A remote DMA read: point RSAR at the card address, RBCR at the count, then
; read the data window that many times. **BYTE AT A TIME**, per the header.
; -----------------------------------------------------------------------------
ne_dma_read:
%ifdef NE_EL2
    cmp byte [eth_el2], 0       ; a 3c503's remote DMA is not wired: its
    jne el2_read                ; gate array's FIFO instead (el2.inc)
%endif
    push ax
    push bx
    push cx
    push dx
    mov cx, ax
    cmp byte [eth_wide], 0      ; WORDS: the count rounded up to even for
    je  .bc                     ; RBCR, as Linux and Crynwr do (SPEC.md
    inc cx                      ; 72.2.3)
    and cl, 0xFE
.bc:
    ; --- THE CARD'S ADDRESS, HELD ONCE (SPEC.md 72.16.1) ---------------------
    ; This used to be six `call ne_out`, and each one recomputed base+register
    ; from scratch behind a push/pop pair. DX walks the register file instead:
    ; one load, then `add dx, delta` between neighbours, which is three bytes
    ; and four clocks against ne_out's ninety - and, on the stack, SIX BYTES
    ; LESS AT THE DEEPEST POINT IN THE DRIVER, because this is the bottom of
    ; the transmit chain (docs/KERNEL-MEMORY.md, "Task stacks"). The deltas are
    ; signed and NE's register file is sixteen bytes, so the walk never leaves
    ; the card whatever base it answered on.
    mov dx, [eth_base]              ; DX = base + NE_CR (which is 0)
    mov al, NE_STA | NE_RD_ABORT
    out dx, al
    add dx, NE_RBCR0 - NE_CR
    mov al, cl
    out dx, al
    inc dx                          ; NE_RBCR1
    mov al, ch
    out dx, al
    add dx, NE_RSAR0 - NE_RBCR1
    mov al, bl
    out dx, al
    inc dx                          ; NE_RSAR1
    mov al, bh
    out dx, al
    add dx, NE_CR - NE_RSAR1
    mov al, NE_STA | NE_RD_READ
    out dx, al
    add dx, NE_DATA - NE_CR
    jcxz .done
    push es                     ; `stosb` is the store AND the increment in one
    push ds                     ; byte, where `mov [di],al / inc di` is three -
    pop es                      ; and on an 8088 the instruction fetch is half
    cld                         ; the cost of a loop this tight (72.16)
    cmp byte [eth_wide], 0
    je  .bytes
    shr cx, 1                   ; a word per bus cycle (a 286 or better: an
.w:                             ; 8088 has no 16-bit I/O cycle, which is why
    in  ax, dx                  ; eth_wide is never set there)
    stosw
    loop .w
    mov bx, sp                  ; the caller's count (pushed AX, under BX,
    test byte [ss:bx+8], 1      ; CX, DX and ES) odd: a byte was read past
    jz  .rdone                  ; it, so DI back to one past the count
    dec di
    jmp short .rdone
.bytes:
    ; --- EIGHT AT A TIME (SPEC.md 72.16.5) ---------------------------------
    ; `loop` is SEVENTEEN CLOCKS against `in al,dx` + `stosb`'s nineteen, so
    ; the bookkeeping was very nearly half of this loop - and this loop is
    ; 12% of an upload (docs/plans/completed/FTP-PERF.md 4), the largest single line in the
    ; driver. Eight copies leave one `loop` per eight bytes instead of one
    ; per byte. The field's card is an 8-bit NE1000, so a word read is not
    ; the answer available here; the count is a frame length and is odd as
    ; often as not, so the REMAINDER goes first and the octets follow.
    mov bx, cx                  ; BX is free: it carried the card address into
    and cx, 7                   ; the RSAR pair above and is spent
    jz  .oct
.tail:
    in  al, dx
    stosb
    loop .tail
.oct:
    mov cl, 3
    shr bx, cl                  ; ...and how many whole eights are left
    mov cx, bx
    jcxz .rdone
.eight:
    in  al, dx
    stosb
    in  al, dx
    stosb
    in  al, dx
    stosb
    in  al, dx
    stosb
    in  al, dx
    stosb
    in  al, dx
    stosb
    in  al, dx
    stosb
    in  al, dx
    stosb
    loop .eight
.rdone:
    pop es
.done:
    add dx, NE_ISR - NE_DATA            ; the DMA is complete: say so, or the
                                        ; next one starts on a stale flag. DX
                                        ; is base+NE_DATA on every path here -
                                        ; the jcxz above and both copy loops -
                                        ; so one add replaces a seven-byte
                                        ; reload on the per-packet path
    mov al, NE_RDC
    out dx, al
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; ne_dma_write - AX bytes from DS:SI to card address BX
; clobbers: flags. SI advances.
; -----------------------------------------------------------------------------
ne_dma_write:
%ifdef NE_EL2
    cmp byte [eth_el2], 0       ; ...and the same for a write
    jne el2_write
%endif
    push ax
    push bx
    push cx
    push dx
    mov cx, ax
    cmp byte [eth_wide], 0      ; WORDS, the count rounded up to even: the
    je  .bc                     ; byte past it is the buffer's, and the card
    inc cx                      ; sends TBCR's length, not this one
    and cl, 0xFE
.bc:
    mov dx, [eth_base]              ; ne_dma_read's walk, and for its reasons
    mov al, NE_STA | NE_RD_ABORT    ; DX = base + NE_CR (0)
    out dx, al
    add dx, NE_ISR - NE_CR
    mov al, NE_RDC
    out dx, al
    add dx, NE_RBCR0 - NE_ISR
    mov al, cl
    out dx, al
    inc dx                          ; NE_RBCR1
    mov al, ch
    out dx, al
    add dx, NE_RSAR0 - NE_RBCR1
    mov al, bl
    out dx, al
    inc dx                          ; NE_RSAR1
    mov al, bh
    out dx, al
    add dx, NE_CR - NE_RSAR1
    mov al, NE_STA | NE_RD_WRITE
    out dx, al
    add dx, NE_DATA - NE_CR
    jcxz .wait
    cld                         ; `lodsb` for the same reason `stosb` is used
                                ; on the way in: one byte and twelve clocks
                                ; against `mov al,[si] / inc si`'s three and
                                ; fifteen, and DS:SI is what both address
    cmp byte [eth_wide], 0
    je  .wbytes
    shr cx, 1
.ww:
    lodsw
    out dx, ax
    loop .ww
    mov bx, sp                  ; the caller's count (pushed AX, three words
    test byte [ss:bx+6], 1      ; up) odd: SI back to one past it
    jz  .wait
    dec si
    jmp short .wait
.wbytes:
    mov bx, cx                  ; ...and the same unroll (SPEC.md 72.16.5):
    and cx, 7                   ; BX carried the card address above and is
    jz  .woct                   ; spent
.wtail:
    lodsb
    out dx, al
    loop .wtail
.woct:
    mov cl, 3
    shr bx, cl
    mov cx, bx
    jcxz .wait
.weight:
    lodsb
    out dx, al
    lodsb
    out dx, al
    lodsb
    out dx, al
    lodsb
    out dx, al
    lodsb
    out dx, al
    lodsb
    out dx, al
    lodsb
    out dx, al
    lodsb
    out dx, al
    loop .weight
.wait:
    add dx, NE_ISR - NE_DATA    ; ...and the completion poll, on ONE address
                                ; rather than through ne_in every spin: DX is
                                ; base+NE_DATA on every path here (the read's
                                ; own step, driver size pass 2 - it was a
                                ; seven-byte reload on every frame sent)
    mov cx, NE_RDCSPIN          ; bounded: a card that never raises RDC is one
.rdc:                           ; that has gone away, and this must not hang
    in  al, dx
    test al, NE_RDC
    jnz .done
    loop .rdc
.done:
    mov al, NE_RDC              ; clear RDC on the way out - DX still holds
    out dx, al                  ; base+NE_ISR from the poll above, on every
                                ; path here, so the reload it used to do was
                                ; six bytes of fetch per packet for nothing
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; ne_probe - is there an 8390 at [eth_base]?
; out: CF=0 and the MAC in eth_mac, [eth_word] set; CF=1 = nothing like one
;
; **A RESET AND THEN THE PROM**, and the test is that the PROM's first six
; bytes are a plausible station address rather than that any single register
; reads back. A dead ISA port floats to 0xFF and a populated one that is not
; an 8390 can still hold a byte, so `wrote 0x21 and read 0x21` is a test an
; empty slot passes about half the time on real hardware.
;
; The card's WIDTH comes out of the same read and costs nothing: an NE2000
; asked for 32 bytes in 8-bit mode answers with each PROM byte TWICE, because
; the card is putting a 16-bit word on an 8-bit bus. So if every adjacent pair
; agrees it is a 16-bit card and the address is bytes 0,2,4,..; if any pair
; differs it is an NE1000 and the address is bytes 0..5. That is Linux's
; ne.c's test and it needs no signature byte, which matters because the
; signature is the one thing the clones disagree about.
;
; **NO REGISTER IS WRITTEN UNTIL TWO READS SAY AN 8390 COULD BE HERE**
; (SPEC.md 72.9.1). The sweep walks seven 32-port windows, and other cards
; live in them: an MPU-401 at 330h is the DATA PORT of a card at 320h, a Sound
; Blaster at 240h is inside a card at 240h. So a window whose CR floats to FFh
; is empty and is left with no write at all - not even the reset's - and after
; the reset (whose port is the window's last, which nothing else of the period
; sits on, and the only write made before the second read) the ISR must
; show RST from a register that is THERE - FFh is a floating bus, which has
; RST set too and used to pass. Only then does ne_t_setup touch the register
; file.
; -----------------------------------------------------------------------------
ne_probe:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov dx, [eth_base]          ; CR: FFh is no 8390 (STA and STP both set,
    in  al, dx                  ; RD 7) and IS an empty window. Linux's
    cmp al, 0xFF                ; ne_probe1 asks this first for the same
    je  .none                   ; reason
    add dx, NE_RESET
    in  al, dx                  ; the reset port: reading it and writing the
    out dx, al                  ; value back is the documented reset
    mov cx, 8000
.settle:
    mov al, NE_ISR              ; ...bounded, because a port that never sets
    call ne_in                  ; RST is exactly what an empty slot looks like
    cmp al, 0xFF                ; ...and a FLOATING one reads FFh, RST and
    je  .float                  ; all, so it is not an answer. Kept polling
    test al, NE_RST             ; rather than refused outright: a card held
    jnz .up                     ; in reset may not drive the bus yet
.float:
    loop .settle
    jmp .none
.up:
    mov si, ne_t_setup                  ; stopped, byte-wide, monitoring
    call ne_outs                        ; and in loopback (ne_t_setup)

    ; --- CR READS BACK WHAT WAS WRITTEN, ON TWO PAGES (SPEC.md 72.2) ---------
    ; An EMPTY port on an 8088 does not float to FFh: it answers with the last
    ; byte the bus carried, which is an instruction byte the prefetcher just
    ; fetched - `stosb` (AAh) after the PROM loop's `in`, `ret` (C3h) after
    ; ne_in's. C3h has RST's bit set and AAh pairs with itself, so a slot with
    ; NOTHING in it passed both tests above as an NE2000 at AAAAAAAAAAAA (a
    ; 5150 with a PicoMEM 2.x, docs/FIELD-NOTES.md 66) - and, being first in
    ; eth_bases, hid the real card further down the list. The command
    ; register is the one an 8390 always reads back, and two DIFFERENT values
    ; through the same `ne_in` cannot both match one stale bus byte.
    mov al, NE_CR
    call ne_in
    cmp al, NE_STP | NE_RD_ABORT
    jne .nocr
    mov ax, ((NE_PAGE1 | NE_STP | NE_RD_ABORT) << 8) | NE_CR
    call ne_out
    mov al, NE_CR
    call ne_in
    mov bl, al
    mov ax, ((NE_STP | NE_RD_ABORT) << 8) | NE_CR
    call ne_out                         ; page 0 again, whatever came back
    cmp bl, NE_PAGE1 | NE_STP | NE_RD_ABORT
    je  .cr
.nocr:
    jmp .none
.cr:

    mov byte [eth_wide], 0              ; ...read BYTE-wide, as ne_t_setup just
                                        ; set the card: a WAKE re-probes with
                                        ; the picture's [eth_wide] still 1, and
                                        ; word cycles here read a doubled PROM
                                        ; as another MAC, so the wake refused
                                        ; and a fresh driver sat through DHCP
                                        ; (SPEC.md 72.5.3). ne8_init decides
                                        ; it again after
    mov ax, 32                          ; the PROM: 32 bytes at card address 0
    xor bx, bx
    mov di, eth_rxb             ; (the receive frame as SCRATCH: nothing is
                                ; received before the card is found, and the
                                ; PROM is wanted only long enough to read
                                ; the address out of it)
    call ne_dma_read

    mov bl, 1                           ; ...16-bit until a pair disagrees
    mov si, eth_rxb
    mov cx, 16
.pair:
    mov al, [si]
    cmp al, [si+1]
    je  .same
    mov bl, 0
.same:
    add si, 2
    loop .pair
    mov bh, bl                          ; DOUBLED IS A BUS FACT and the map
    mov [eth_word], bx                  ; below may change [eth_word] without
                                        ; it: ne8_init's word-mode question.
                                        ; ONE store for both: [eth_dbl] is
                                        ; the byte after [eth_word]
                                        ; (ethstate.inc), and the two paid
                                        ; for the [eth_wide] clear above

    mov si, eth_rxb                     ; the address, doubled or not
    mov di, eth_mac
    mov cx, 6
.mac:
    mov al, [si]
    mov [di], al
    inc si
    cmp byte [eth_word], 0
    je  .m1
    inc si
.m1:
    inc di
    loop .mac

    ; --- is it a plausible station address? ---------------------------------
    ; Bit 0 of the first byte is the MULTICAST bit - a card's own address
    ; never has it set, so a PROM that answers with one is not a PROM.
    ;
    ; **SIX EQUAL BYTES ARE A PORT, NOT A PROM.** All zero and all ones are a
    ; floating bus, and they are two cases of the rule rather than the rule:
    ; a device that answers ONE value on every read is the same lie. The one
    ; that was met is an MPU-401 at 330h - the DATA port of a card at 320h -
    ; which reads its last byte, FEh after its reset's ACK, every time it is
    ; asked: FE:FE:FE:FE:FE:FE, unicast, pairs agreeing, an "NE2000" at 320h
    ; that swallowed the real card's attach further down the sweep.
    test byte [eth_mac], 1
    jnz .none
    mov si, eth_mac
    mov cx, 5
    mov al, [si]
.chk:
    inc si
    cmp al, [si]
    loopz .chk
    je  .none                           ; all six the same: no address

    ; --- an 8-bit PROM is a claim about the BUS, not about the MEMORY --------
    ; (SPEC.md 72.2.) The PicoMEM's emulated NE2000 answers the PROM read
    ; un-doubled - its bytes 0..5 are the MAC and 6..11 are zero - so the pair
    ; test above calls it an NE1000 and the ring went at page 0x20. Its packet
    ; memory is the NE2000's, 16KB up: a write below that is DROPPED and a
    ; read answers FFh, so every frame we sent was a page of nothing and
    ; every frame it received was written outside its own buffer. So the
    ; NE1000 map is TESTED rather than assumed, and only a card whose 8KB at
    ; 0x2000 does not hold a pattern while 0x4000 does is moved to the NE2000
    ; map. A real NE1000 passes the first test and nothing about it changes;
    ; a card that fails both keeps the NE1000 map it always had. Everything
    ; stays BYTE-WIDE either way - [eth_word] decides the MAP from here on.
    cmp byte [eth_word], 0
    jne .ok
    mov bx, NE1_TXPAGE << 8
    call ne_memok
    jnc .ok                             ; the NE1000's 8KB is really there
    mov bx, NE_TXPAGE << 8
    call ne_memok
    jc  .ok                             ; neither holds: the NE1000 map, as ever
    inc byte [eth_word]                 ; 0 -> 1, 16KB at 0x4000: the
                                        ; NE2000's map
.ok:
    CLC_OR_STC .none
.out:
    jmp ep_di

; -----------------------------------------------------------------------------
; ne_memok - does the card's packet memory hold a pattern at address BX?
; in:  BX = the card address (a page boundary)
; out: CF = 0 the pattern read back; CF = 1 it did not
; clobbers: flags. Uses eth_rxb as scratch, as ne_probe's PROM read does -
; nothing is received before the card is found.
; -----------------------------------------------------------------------------
ne_memok:
    push ax
    push cx
    push si
    push di
    mov ax, NE_MEMPATN
    mov si, ne_mempat
    call ne_dma_write           ; SI and DI each come back advanced past the
    mov di, eth_rxb             ; AX bytes they moved, and AX comes back too,
    call ne_dma_read            ; so the compare walks DOWN from the ends
    mov cx, ax
.cmp:
    dec si
    dec di
    mov al, [si]
    cmp al, [di]
    loope .cmp                  ; ZF = 0 out of it is a byte that differed
    jne .no
    CLC_OR_STC .no
.out:
    pop di
    pop si
    pop cx
    pop ax
    ret

ne_mempat:  db 0x55, 0xAA, 0x0F, 0xF0, 0x3C, 0xC3, 0x01, 0x80
NE_MEMPATN  equ $ - ne_mempat

; -----------------------------------------------------------------------------
; ne_init - bring the card up and start receiving
; in:  [eth_mac] and [eth_word] as ne_probe left them
; out: nothing; the card is on page 0, started, IMR = 0 (we poll)
; -----------------------------------------------------------------------------
ne_init:
    push ax
    push cx
    push si

    mov ax, NE_PSTART << 8 | NE_TXPAGE  ; the ring is the card's SIZE, and an
    mov ch, NE_PSTOP                    ; NE1000 has half of it
    cmp byte [eth_word], 0
    jne .pages
    mov ax, NE1_PSTART << 8 | NE1_TXPAGE
    mov ch, NE1_PSTOP
.pages:
    mov [eth_txpg], al                  ; (three byte stores and not a word:
    mov [eth_pstart], ah                ; tests/picomem/nehx.asm declares these
    mov [eth_pstop], ch                 ; in an order of its own)

    mov si, ne_t_setup                  ; ne_probe's six: stopped, monitoring
    call ne_outs                        ; and in loopback while the ring is set
    cmp byte [eth_wide], 0              ; ...and a 16-bit card on a 16-bit
    je  .byte                           ; bus moves WORDS (WTS): byte-wide
    push ax                             ; through a real NE2000's data port
    mov ax, (NE_DCRW << 8) | NE_DCR     ; is not a mode the clones honour
    call ne_out                         ; (SPEC.md 72.2.3)
    pop ax
.byte:
    mov bx, ax                          ; (ne_outs and ne_out keep AX, BX and
    mov ah, bl                          ; CX: BL = the transmit page, BH =
    mov al, NE_TPSR                     ; PSTART and CH = PSTOP from here on,
    call ne_out                         ; held in registers rather than read
    mov ah, bh                          ; back out of the words just stored)
    mov al, NE_PSTARTR
    call ne_out
    mov ah, ch
    mov al, NE_PSTOPR
    call ne_out
    mov ah, bh
    mov al, NE_BNRY                     ; BNRY trails our read pointer by one
    call ne_out                         ; page, and our read pointer starts one
    inc bh                              ; page in - see the header
    mov [eth_next], bh
    mov si, ne_t_quiet                  ; every cause cleared, NO INTERRUPTS
    call ne_outs                        ; (SPEC.md 72.2.1), and page 1
    mov si, eth_mac                     ; our address, six registers - AL
    mov al, NE_PAR0                     ; walks them (ne_out keeps AX)
.par:
    mov ah, [si]
    call ne_out
    inc si
    inc ax
    cmp al, NE_PAR0 + 6
    jb  .par
    mov ax, NE_MAR0                     ; no multicast at all: the stack has
.mar:                                   ; no use for it and an open filter is
    call ne_out                         ; frames we would have to drop anyway -
    inc ax                              ; eight registers of AH = 0
    cmp al, NE_MAR0 + 8
    jb  .mar
    mov ah, bh
    mov al, NE_CURR
    call ne_out

    mov si, ne_t_go                     ; page 0 again, GO, out of loopback,
    call ne_outs                        ; ours and broadcast only
    pop si
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; ne_stop - silence the card (DRVV_DETACH's half, and it cannot fail)
; -----------------------------------------------------------------------------
ne_stop:
    push si
    mov si, ne_t_stop
    call ne_outs
    pop si
    ret

; -----------------------------------------------------------------------------
; ne_outs - a table of register writes: SI = a count byte, then that many
; (register, value) pairs, written in order on whatever page the card is on
; -----------------------------------------------------------------------------
ne_outs:
    push ax
    push cx
    push si
    mov cl, [si]
    xor ch, ch
.l:
    inc si
    mov ax, [si]                ; AL = the register, AH = the value: ne_out's
    inc si                      ; own two arguments, as one word
    call ne_out
    loop .l
    pop si
    pop cx
    pop ax
    ret

; the tables. Each pair is `db register, value`, which a word load hands to
; ne_out as AL and AH.
ne_t_setup: db 6
            db NE_CR,    NE_STP | NE_RD_ABORT   ; stopped
            db NE_DCR,   0x48                   ; BYTE-WIDE (see the header)
            db NE_RBCR0, 0x00
            db NE_RBCR1, 0x00
            db NE_RCR,   0x20                   ; monitor: accept nothing yet
            db NE_TCR,   0x02                   ; internal loopback
ne_t_quiet: db 3
            db NE_ISR,   0xFF
            db NE_IMR,   0x00                   ; NO INTERRUPTS: SPEC.md 72.2.1
            db NE_CR,    NE_PAGE1 | NE_STP | NE_RD_ABORT
ne_t_go:    db 4
            db NE_CR,    NE_STA | NE_RD_ABORT   ; page 0 again, and GO
            db NE_TCR,   0x00                   ; out of loopback
            db NE_RCR,   0x04                   ; ours and broadcast; no
                                                ; promiscuous, no multicast
            db NE_ISR,   0xFF
ne_t_stop:  db 3
            db NE_CR,    NE_STP | NE_RD_ABORT
            db NE_IMR,   0x00
            db NE_ISR,   0xFF
ne_t_ovw1:  db 4                                ; ne_overflow, once stopped:
            db NE_RBCR0, 0x00
            db NE_RBCR1, 0x00
            db NE_TCR,   0x02                   ; loopback while the ring moves
            db NE_CR,    NE_STA | NE_RD_ABORT
ne_t_ovw2:  db 3                                ; ...and once the ring has
            db NE_CR,    NE_STA | NE_RD_ABORT   ; moved: page 0, OVW cleared,
            db NE_ISR,   NE_OVW                 ; out of loopback
            db NE_TCR,   0x00

; (ne_curr - page 1's CURR - is written at its one call, the head of ne_rx:
; driver size pass 2)

; -----------------------------------------------------------------------------
; ne_ring_read - AX bytes from ring page BH offset BL into DS:DI, WRAPPING
; in:  AX = count, BH = page, BL = byte offset in it, DI = destination
; out: DI advanced
;
; This is the split the header names. The card's remote DMA walks straight
; past PSTOP; the frame it is carrying does not.
; -----------------------------------------------------------------------------
ne_ring_read:
    push ax
    push bx
    push cx
    push dx
    mov dx, bx                  ; DX = the card address
    mov cx, ax                  ; CX = what is left to read
    mov bh, [eth_pstop]         ; BX = the byte just past the ring
    xor bl, bl
    sub bx, dx                  ; BX = bytes to the end of the ring
    cmp cx, bx
    jbe .one
    push bx                     ; the head: up to PSTOP
    mov ax, bx
    mov bx, dx
    call ne_dma_read
    pop bx
    sub cx, bx                  ; ...and the tail, from PSTART
    mov ax, cx
    mov bh, [eth_pstart]
    xor bl, bl
    call ne_dma_read
    jmp short .out
.one:
    mov ax, cx
    mov bx, dx
    call ne_dma_read
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; ne_rx - take ONE frame off the ring
; out: CF=0 and CX = its length in eth_rxb; CF=1 = the ring is empty
;
; The four-byte header the card prepends is status / next page / length, and
; the length INCLUDES those four bytes. A length outside 64..1518 or a next
; page outside the ring means the ring has been corrupted - which happens for
; real when a receive overruns - and the answer is to reset it rather than to
; follow the pointer.
; -----------------------------------------------------------------------------
ne_rx:
    push ax
    push bx
    push dx
    push di

    ; --- THE PORTS DIRECT, ne_dma_read's walk (driver size pass 2) ----------
    ; This is the head of EVERY pump - every verb a package calls runs it,
    ; whether or not a frame is waiting - and it was ne_in, ne_out and
    ; ne_curr: three calls each rebuilding base + register behind a push/pop
    ; pair. DX walks ISR, CR and CURR instead, the same five port accesses in
    ; the same order with the same values. ISR and CURR are both register 7,
    ; on pages 0 and 1.
    mov dx, [eth_base]
    add dx, NE_ISR
    in  al, dx                  ; an overrun is recovered before anything else:
    test al, NE_OVW             ; the ring's pointers cannot be trusted after
    jz  .nov                    ; one, and every frame in it is lost anyway
    call ne_overflow
    jmp .empty
.nov:
    mov al, NE_PRX | NE_RXE     ; ISR: those two acknowledged
    out dx, al
    sub dx, NE_ISR - NE_CR      ; CURR is page 1's: CR there...
    mov al, NE_PAGE1 | NE_STA | NE_RD_ABORT
    out dx, al
    add dx, NE_CURR - NE_CR
    in  al, dx                  ; ...CURR...
    sub dx, NE_CURR - NE_CR
    mov ah, al
    mov al, NE_STA | NE_RD_ABORT
    out dx, al                  ; ...and page 0 again
    cmp ah, [eth_next]
    je  .empty

    mov bh, [eth_next]          ; the four-byte header
    xor bl, bl
    mov ax, 4
    mov di, eth_rxh
    call ne_ring_read

    mov al, [eth_rxh+1]         ; the next page must be inside the ring
    cmp al, [eth_pstart]
    jb  .bad
    cmp al, [eth_pstop]
    jae .bad
    mov dx, [eth_rxh+2]         ; the length, including the four
    cmp dx, 64
    jb  .bad
    cmp dx, NE_FRAME + 4
    ja  .bad

    sub dx, 4
    mov bh, [eth_next]          ; ...and the body, four bytes in
    mov bl, 4
    mov ax, dx
    mov di, eth_rxb
    call ne_ring_read

    mov al, [eth_rxh+1]         ; consume it: our pointer forward, and BNRY
    mov [eth_next], al          ; one page behind it
    dec al
    cmp al, [eth_pstart]
    jae .bnry
    mov al, [eth_pstop]
    dec al
.bnry:
    mov ah, al
    mov al, NE_BNRY
    call ne_out

    mov cx, dx
    clc
    jmp short .out
.bad:
    call ne_overflow            ; the same recovery: the ring is not coherent
.empty:
    stc
.out:
    pop di
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; ne_overflow - the documented ring-overflow recovery
;
; Everything in the ring is thrown away, which is the honest outcome: the
; frames are interleaved with the ones the card could not fit and there is no
; way to tell where one ends. TCP retransmits; ARP and DNS retry.
;
; The order is the datasheet's and none of it is optional: stop, wait for the
; stop to take, clear the remote byte count, put the card in loopback so
; nothing new arrives while the pointers move, restart, reset the ring, take
; it out of loopback.
; -----------------------------------------------------------------------------
ne_overflow:
    push ax
    push cx
    mov ax, (NE_STP | NE_RD_ABORT) << 8 | NE_CR
    call ne_out
    mov cx, 2000
.stopped:
    mov al, NE_ISR
    call ne_in
    test al, NE_RST
    jnz .go
    loop .stopped
.go:
    push si
    mov si, ne_t_ovw1
    call ne_outs
    mov ah, [eth_pstart]
    mov al, NE_BNRY
    call ne_out                 ; (AX kept)
    inc ah
    mov [eth_next], ah
    mov cl, ah                  ; ...and held: CX is spent since the stop
    mov ax, (NE_PAGE1 | NE_STA | NE_RD_ABORT) << 8 | NE_CR
    call ne_out
    mov ah, cl
    mov al, NE_CURR
    call ne_out
    mov si, ne_t_ovw2
    call ne_outs
    pop si
    inc word [eth_novw]
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; ne_tx - put CX bytes of eth_txb on the wire
; out: CF=1 = the card never finished (it has gone away)
;
; A frame shorter than 60 bytes is padded, because the card will not send a
; runt and the pad is what an ARP request needs. The wait is for the previous
; transmit rather than this one: nothing here needs the completion, and
; waiting for it costs a millisecond of a machine that has 209 of them a tick.
; -----------------------------------------------------------------------------
ne_tx:
    push ax
    push bx
    push cx
    push si
    cmp cx, NE_MINFRAME
    jae .len
    mov si, eth_txb             ; pad with zeros, not with what was there
    add si, cx
    mov ax, cx
    mov cx, NE_MINFRAME
    sub cx, ax
    xor al, al
.pad:
    mov [si], al
    inc si
    loop .pad
    mov cx, NE_MINFRAME
.len:
    push cx
    mov bx, NE_TXSPIN           ; the PREVIOUS transmit must be done first
.busy:
    mov al, NE_CR
    call ne_in
    test al, NE_TXP
    jz  .free
    dec bx
    jnz .busy
    pop cx
    stc
    jmp short .out
.free:
%ifdef NE_EL2
    call el2_txchk              ; a 3c503 whose last frame lost its carrier
%endif                          ; tries its other connector (el2.inc)
    mov si, eth_txb
    mov bh, [eth_txpg]
    xor bl, bl
    mov ax, cx
    call ne_dma_write
    pop cx
    push dx                     ; THE PORTS DIRECT, ne_dma_write's walk: four
    mov dx, [eth_base]          ; ne_out calls were four rebuilds of base +
    add dx, NE_TPSR             ; register on every frame sent (driver size
    mov al, bh                  ; pass 1). BH = [eth_txpg] still: ne_dma_write
    out dx, al                  ; keeps BX
    inc dx                      ; NE_TBCR0
    mov al, cl
    out dx, al
    inc dx                      ; NE_TBCR1
    mov al, ch
    out dx, al
    sub dx, NE_TBCR1 - NE_CR
    mov al, NE_STA | NE_TXP | NE_RD_ABORT
    out dx, al
    pop dx
    inc word [eth_ntx]
    clc
.out:
    pop si
    pop cx
    pop bx
    pop ax
    ret
