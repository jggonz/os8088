; =============================================================================
; os8088 - el3.inc: the 3Com EtherLink III (3c509, 3c509B) as an ETHER.DRV
; backend (SPEC.md 72.27)
;
; Not an 8390 at all: a 3Com ASIC with a transmit FIFO and a receive FIFO
; behind sixteen ports, paged into eight WINDOWS by a command register that
; is the same port in every window (base + 0Eh). Polled, like every card here
; (SPEC.md 72.2.1): the interrupt enable mask is 0.
;
; --- FINDING IT: THE ID PORT, NOT A SWEEP -----------------------------------
; An ISA 3c509 decodes NOTHING at power-up. It listens on an ID port (any of
; 110h-1F0h) for a 255-byte LFSR sequence, then answers commands there: read
; an EEPROM word out bit by bit (several cards contend, the lowest wins), set
; a tag, and ACTIVATE at the I/O base the EEPROM names. So the find is:
;
;   a 3c509B in Plug and Play mode is returned to Wait for Key first (two
;     writes to 279h/A79h, the PnP address port - an LPT2 status register on
;     a machine without PnP, which ignores a write), because a PnP card that
;     is not waiting for its key ignores the ID sequence;
;   an ID port that reads FFh (nothing drives it) is chosen, 110h up;
;   the sequence, then D0h (every tag cleared), then EEPROM word 7, which
;     must be 6D50h - 3Com's EISA manufacturer code. Nothing on an empty
;     port reads as that: a floating bus is all ones, FFFFh;
;   words 0-2 are the station address (big-endian: "3Com got the byte order
;     backwards", Linux), word 8 the I/O base - 200h + 10h * its low five
;     bits, 1Fh being EISA, which an ISA slot never reaches;
;   activate there (E0h | those bits) and check window 0's manufacturer ID.
;
; The ID port is written to, and that is its whole purpose: no other card
; decodes 1x0h on these machines, and the port is taken only after it read
; back as nothing. A PINNED machine (SPEC.md 51.9.2) skips all of it.
;
; --- WHAT IT CAN ABSORB -----------------------------------------------------
; The receive FIFO less one frame (SPEC.md 72.13.3), read off the card: the
; 3c509B's 8KB is re-partitioned TX:RX 1:3 at init, so 6KB receives and the
; MIDDLE rung fits (~29 KB/s against the floor's ~7, 72.13). The 3c509's own
; 2KB, or a card that will not take the partition, gets the floor.
; =============================================================================

EL3_CMD     equ 0x0E            ; command (write) / status (read), every window
EL3_W0_ID   equ 0x00            ; window 0: 6D50h
EL3_W0_CC   equ 0x04            ; ...configuration control: bit 0 enables it
EL3_W0_AC   equ 0x06            ; ...address configuration: 15:14 transceiver
EL3_W1_FIFO equ 0x00            ; window 1: the transmit and receive FIFOs
EL3_W1_RXST equ 0x08            ; ...receive status
EL3_W1_TXST equ 0x0B            ; ...transmit status, a byte, a small stack
EL3_W1_FREE equ 0x0C            ; ...bytes free in the transmit FIFO
EL3_W4_MED  equ 0x0A            ; window 4: media type and status
EL3_W3_IC   equ 0x00            ; window 3: the internal configuration, a dword
EL3_W3_RXFREE equ 0x0A          ; ...bytes free in the receive FIFO
EL3_RXSANE  equ 0x8000          ; RxFree above this is not a FIFO: the floor

EC_SELWIN   equ 1 << 11         ; commands: the window in bits 2:0
EC_COAX     equ 2 << 11         ; start the BNC transceiver
EC_RXDIS    equ 3 << 11
EC_RXEN     equ 4 << 11
EC_RXRST    equ 5 << 11
EC_RXDISC   equ 8 << 11         ; drop the frame at the head of the FIFO
EC_TXEN     equ 9 << 11
EC_TXDIS    equ 10 << 11
EC_TXRST    equ 11 << 11
EC_ACK      equ 13 << 11
EC_INTEN    equ 14 << 11        ; the interrupt mask: 0, we poll
EC_STATEN   equ 15 << 11        ; which status bits are visible
EC_RXFILT   equ 16 << 11        ; 1 = ours, 4 = broadcast
ES_BUSY     equ 0x1000          ; status: a command still running

EL3_SIG     equ 0x6D50          ; 3Com's EISA manufacturer code
EL3_IDWAIT  equ 400             ; port reads: an EEPROM read wants 162 us
EL3_SPIN    equ 8000            ; a FIFO that never makes room: a card gone
EL3_MINFRM  equ 60
EL3_CAP     equ SK_RXCAP0       ; the floor rung (header)

    NIC_HEAD el3

el3_name:   db '3c509', 0

; -----------------------------------------------------------------------------
; el3_find - the ID port, the EEPROM, the activation (the header)
; out: CF=0, [eth_base] and eth_mac set; CF=1 = none. DX and SI are kept
; -----------------------------------------------------------------------------
el3_find:
    push dx
    push si
    call os88_pin               ; a pinned machine asks for the 8390 alone
    or  al, al
    jnz .none
    mov dx, 0x279               ; Plug and Play: back to Wait for Key
    mov al, 0x02
    out dx, al
    mov dx, 0xA79
    out dx, al
    mov dx, 0x110               ; an ID port nothing else drives
.port:
    in  al, dx
    inc al
    jz  .have                   ; FFh: free
    add dx, 0x10
    cmp dx, 0x200
    jb  .port
    jmp short .none
.have:
    mov [el3_idp], dx
    xor al, al                  ; the ID sequence: two zeros, then 255
    out dx, al                  ; bytes of the LFSR from FFh
    out dx, al
    mov al, 0xFF
    mov cx, 255
.seq:
    out dx, al
    shl al, 1
    jnc .nx
    xor al, 0xCF
.nx:
    loop .seq
    mov al, 0xD0                ; every card's tag cleared
    out dx, al
    mov al, 7
    call el3_idrd
    cmp ax, EL3_SIG
    jne .none
    mov si, eth_mac             ; words 0-2: the address, high byte first
    xor bx, bx
.mac:
    mov al, bl
    shr al, 1                   ; the word's index: BX is its byte offset
    call el3_idrd
    xchg al, ah
    mov [si+bx], ax
    inc bx
    inc bx
    cmp bl, 6
    jb  .mac
    mov al, 8                   ; the I/O base
    call el3_idrd
    and al, 0x1F
    cmp al, 0x1F                ; EISA's: not a base an ISA slot has
    je  .none
    mov ah, al
    or  al, 0xE0                ; ACTIVATE there
    out dx, al
    mov al, ah
    xor ah, ah
    add al, 0x20
    mov cl, 4
    shl ax, cl                  ; 200h + 10h * the bits
    mov [eth_base], ax
    call el3_win0
    in  ax, dx                  ; window 0's manufacturer ID
    cmp ax, EL3_SIG
    je  .out                    ; (CF = 0: equal)
.none:
    stc
.out:
    pop si
    pop dx
    ret

; el3_idrd - AL = an EEPROM word's index: AX = the word, read out of the ID
; port a bit at a time. DX = the ID port, kept; CX spent
el3_idrd:
    or  al, 0x80                ; EEPROM read
    out dx, al
    mov cx, EL3_IDWAIT          ; ...and 162 us at least for it to land: an
.w:                             ; ISA read is ~1 us whatever the CPU. NOT the
    in  al, 0x61                ; ID port: every read of that SHIFTS the word
    loop .w                     ; out a bit, so it is the PPI's port B, which
                                ; reading changes nothing on an XT or an AT
    push bx
    mov cx, 16
.bit:
    in  al, dx
    shr al, 1
    rcl bx, 1
    loop .bit
    xchg ax, bx
    pop bx
    ret

; el3_win0 / el3_win - select a window (AL for el3_win); out: DX = [eth_base]
el3_win0:
    xor al, al
el3_win:
    push ax
    mov ah, EC_SELWIN >> 8
    mov dx, [eth_base]
    add dx, EL3_CMD
    out dx, ax
    sub dx, EL3_CMD
    pop ax
    ret

; el3_cmd - AX = a command; AX spent, every other register kept
el3_cmd:
    push cx
    push dx
    mov dx, [eth_base]
    add dx, EL3_CMD
    out dx, ax
    mov cx, EL3_SPIN
.busy:
    in  ax, dx                  ; a reset or a discard runs on for a while,
    test ah, ES_BUSY >> 8       ; and the next command must wait for it -
    loopnz .busy                ; bounded: a card gone must not hang us
    pop dx
    pop cx
    ret

; -----------------------------------------------------------------------------
; el3_wake - the same card: still active at [eth_base] (a DOS trip), or found
; again by the ID port (a hibernate's power cycle forgot the activation)
; -----------------------------------------------------------------------------
el3_wake:
    push dx
    call el3_win0
    in  ax, dx
    pop dx
    cmp ax, EL3_SIG
    je  .out                    ; (CF = 0)
    push word [eth_base]
    call el3_find
    pop ax
    jc  .out
    cmp ax, [eth_base]          ; somewhere else is another card
    je  .out
    stc
.out:
    ret

; -----------------------------------------------------------------------------
; el3_init - up and receiving: ours and broadcast, no interrupt. DX is kept
; -----------------------------------------------------------------------------
el3_init:
    push dx
%ifdef ETHDIAG
    mov byte [eth_del3], 1
    mov ax, 21 << 11            ; StatsEnable: window 6 counts
    call el3_cmd
%endif
%ifndef EL3_NOSPLIT
    mov al, 3                   ; window 3: the RAM partition (17:16 of the
    call el3_win                ; internal configuration) to TX:RX 1:3, so a
    add dx, EL3_W3_IC + 2       ; 3c509B's 8KB gives the receive FIFO 6KB and
    in  ax, dx                  ; not 5 - room for the middle rung's window
    and al, 0xFC                ; and a frame. Written before the two resets,
    or  al, 1                   ; which is when it takes effect; activation
    out dx, ax                  ; select (19:18) is kept as read
%endif
    mov ax, EC_TXRST
    call el3_cmd
    mov ax, EC_RXRST
    call el3_cmd
    call el3_win0
    add dx, EL3_W0_CC
    mov ax, 1                   ; the adapter enabled
    out dx, ax
    add dx, EL3_W0_AC - EL3_W0_CC
    in  ax, dx
    mov bl, ah                  ; BL 7:6 = the transceiver: 00 twisted
                                ; pair, 01 AUI, 11 BNC
    mov al, 2
    call el3_win                ; window 2: the station address
    mov si, eth_mac
    mov cx, 6
.sa:
    lodsb
    out dx, al
    inc dx
    loop .sa
    and bl, 0xC0
    jz  .tp
    cmp bl, 0xC0
    jne .media
    mov ax, EC_COAX             ; BNC: its transceiver started
    call el3_cmd
    jmp short .media
.tp:
    mov al, 4                   ; twisted pair: link beat and jabber guard
    call el3_win
    add dx, EL3_W4_MED
    in  ax, dx
    or  al, 0xC0
    out dx, ax
.media:
    mov al, 1
    call el3_win                ; window 1, where it runs
    mov ax, EC_RXFILT | 1 | 4
    call el3_cmd
    mov ax, EC_INTEN            ; no interrupt, ever
    call el3_cmd
    mov ax, EC_STATEN | 0xFF
    call el3_cmd
    mov ax, EC_ACK | 0xFF
    call el3_cmd
    mov ax, EC_RXEN
    call el3_cmd
    mov ax, EC_TXEN
    call el3_cmd
    mov al, 3                   ; ...and what it can absorb is what the
    call el3_win                ; empty receive FIFO says it holds, less a
    add dx, EL3_W3_RXFREE       ; frame (SPEC.md 72.13.3): RxFree, read once
    in  ax, dx                  ; the reset has emptied it
    cmp ax, EL3_RXSANE          ; a figure no 3c509 has: the floor
    ja  .floor
    sub ax, SK_RINGSLK
    jb  .floor
    cmp ax, EL3_CAP
    jae .cap
.floor:
    mov ax, EL3_CAP             ; never below the floor: the 3c509's own
.cap:                           ; 2KB holds the floor's window and a frame
    mov [eth_rcap], ax
    mov al, 1
    call el3_win                ; back to window 1, where it runs
    pop dx
    ret

; -----------------------------------------------------------------------------
; el3_rx - one frame into eth_rxb: CF=0, CX = its length; CF=1 = none.
; Every register but CX kept. A frame in error, or longer than the stack
; takes, is dropped at the head of the FIFO and reads as none this call.
; -----------------------------------------------------------------------------
el3_rx:
    push ax
    push dx
    push di
    push es
    mov dx, [eth_base]
    add dx, EL3_W1_RXST
    in  ax, dx
    test ah, 0x80               ; incomplete: nothing whole yet
    jnz .empty
    test ah, 0x40
    jnz .drop                   ; in error
    and ax, 0x07FF
    cmp ax, NIC_FRAME
    ja  .drop
    mov cx, ax
    jcxz .drop                  ; 0 would be `loop` 65,536 times
    push cx
    inc cx
    shr cx, 1                   ; words, rounding up
    sub dx, EL3_W1_RXST - EL3_W1_FIFO
    push ds
    pop es
    mov di, eth_rxb
    cld
.rd:
    in  ax, dx
    stosw
    loop .rd
    pop cx
    call el3_disc
    clc
    jmp short .out
.drop:
    call el3_disc
    inc word [eth_ndrop]
.empty:
    stc
.out:
    pop es
    pop di
    pop dx
    pop ax
    ret

el3_disc:
    push ax
    mov ax, EC_RXDISC           ; the frame off the head of the FIFO
    call el3_cmd
    pop ax
    ret

; -----------------------------------------------------------------------------
; el3_tx - CX bytes of eth_txb, padded to 60. CF=1 = the FIFO never made
; room. Every register kept.
; -----------------------------------------------------------------------------
el3_tx:
    push ax
    push bx
    push cx
    push dx
    push si
    cmp cx, EL3_MINFRM
    jae .len
    mov si, cx                  ; pad with zeros, not with what was there
.pad:
    mov byte [eth_txb+si], 0
    inc si
    cmp si, EL3_MINFRM
    jb  .pad
    mov cx, si
.len:
    mov bx, cx
    add bx, 4 + 3               ; the preamble dword and the frame, rounded
    and bl, 0xFC                ; to a dword: what the FIFO must hold
    mov dx, [eth_base]
    add dx, EL3_W1_FREE
    mov si, EL3_SPIN
.room:
    in  ax, dx
    cmp ax, bx
    jae .go
    dec si
    jnz .room
    mov ax, EC_TXRST            ; no room in all that: a transmitter stopped
    call el3_cmd                ; with the FIFO full is never reached by the
    mov ax, EC_TXEN             ; status loop below, so recover it here
    call el3_cmd
    stc
    jmp short .out
.go:
    sub dx, EL3_W1_FREE - EL3_W1_FIFO
    mov ax, cx
    out dx, ax                  ; the preamble: the length...
    xor ax, ax
    out dx, ax                  ; ...and a reserved word
    add cx, 3
    shr cx, 1
    and cl, 0xFE                ; words, to a whole dword
    mov si, eth_txb
    cld
.wr:
    lodsw
    out dx, ax
    loop .wr
    add dx, EL3_W1_TXST
    mov cx, 4                   ; the status stack holds only errors (no
.st:                            ; completion was asked for): pop them
    in  al, dx
%ifdef ETHDIAG
    mov [eth_dtx], al
%endif
    or  al, al
    jz  .done
    test al, 0x30               ; jabber or underrun: the transmitter reset
    jz  .en
    push ax
    mov ax, EC_TXRST
    call el3_cmd
    pop ax
.en:
    test al, 0x3C               ; ...and any of those, or too many
    jz  .pop                    ; collisions, leaves it disabled
    push ax
    mov ax, EC_TXEN
    call el3_cmd
    pop ax
.pop:
    out dx, al                  ; (any write pops the stack)
    loop .st
.done:
    inc word [eth_ntx]
    clc
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; el3_stop / el3_halt - silenced: nothing received, nothing sent
el3_halt:
el3_stop:
    mov ax, EC_RXDIS
    call el3_cmd
    mov ax, EC_TXDIS
    jmp el3_cmd

; el3_ui - the card's row: its name and where it activated
el3_ui:
    mov si, el3_name
    jmp eu_card

    NIC_TAIL el3
