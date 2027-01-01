; =============================================================================
; os8088 - INPORT.DRV
;
; The Microsoft InPort bus mouse (SPEC.md 9.18): the 1986 card and chip whose
; four ports sit at 23Ch, and what SoftPC on a Macintosh shows its guest.
; Optional, off until the user ticks InPort Mouse on the Drivers page.
;
; The card interrupts and the handler feeds OSAPI_MOUSE_FEED from inside it,
; so there is no worker. No worker matters on kern_mega: mega_enterf refuses
; to switch to protected mode over a live one (SPEC.md 9.17).
; =============================================================================

%include "os88drv.inc"

    OS88_DRIVER 'InPort Mouse', DRVC_POINT, ip_entry

IP_CTL      equ 0x23C           ; index (bit 7 = reset the chip)
IP_DATA     equ 0x23D           ; the register the index names
IP_ID       equ 0x23E           ; reads alternate DEh and the chip's version
IPR_STAT    equ 0               ; bit 2 left, bit 1 middle, bit 0 right
IPR_X       equ 1               ; signed counts, right and DOWN positive
IPR_Y       equ 2
IPR_MODE    equ 7
IPM_HOLD    equ 0x20            ; freeze the counters while they are read
IPM_RUN     equ 0x11            ; interrupt at 30Hz, moved or not: a lost edge
                                ; costs one report and not the mouse
IPM_RAISE   equ 0x16            ; period 6 with the timer interrupt on: the
                                ; line goes up NOW, which is how it is found
IP_RAISES   equ 3               ; raises a line must answer, one for one

%if DRVV_ATTACH != 0 || DRVV_DETACH != 1 || DRVV_READY != 3
    %error "inport.asm assumes the published DRVV_* verb values"
%endif

ip_entry:
    cmp al, DRVV_DETACH
    jb ip_attach                ; (0: DRVV_ATTACH)
    je ip_detach
    cmp al, DRVV_READY
    je .ok                      ; nothing to do: reports the feed refused
.no:                            ; before the publication were only motion
    stc                         ; any other verb is REFUSED (SPEC.md 51.2.2)
    ret
.ok:
    clc
    ret

; -----------------------------------------------------------------------------
; ip_attach - is the chip there, and on which line?
; out: CF = 0 running; CF = 1, AL = DRVE_HW, nothing hooked and the chip reset
; The identity is READS only: nothing is written to 23Ch until it is proven.
; -----------------------------------------------------------------------------
ip_attach:
    push bx
    push cx
    push dx
    push si
    push es
    mov dx, IP_ID
    xor bx, bx                  ; BL = DEh, BH = the version, once read
    mov cx, 4
.id:
    in al, dx
    mov ah, al
    in al, dx                   ; the two halves, in either order
    cmp al, 0xDE
    je .sig
    xchg al, ah
    cmp al, 0xDE
    jne .refuse
.sig:
    cmp ah, al                  ; a bus stuck at DEh is no chip
    je .refuse
    or bx, bx
    jz .first
    cmp ax, bx
    jne .refuse
.first:
    mov bx, ax
    loop .id

    mov dx, IP_CTL
    mov al, 0x80
    out dx, al
    call OSAPI_CPU_INFO         ; an AT's bus line 2 IS IRQ 9
    cmp al, CPU_8086
    je .xt
    mov byte [ip_lines], 9
.xt:
    mov si, ip_lines
.line:
    lodsb
    or al, al
    jz .none
    mov [ip_irq], al
    call ip_try
    jc .line

    mov byte [ip_live], 1       ; the handler stays on the line it found
    mov ah, IPM_RUN
    call ip_mode
    clc
.out:
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    ret
.none:
    mov dx, IP_CTL
    mov al, 0x80
    out dx, al
.refuse:
    mov al, DRVE_HW
    stc
    jmp short .out

; -----------------------------------------------------------------------------
; ip_try - hook line [ip_irq] and raise the chip's IP_RAISES times
; out: CF = 0 it answered each one and no more: still hooked and open
;      CF = 1 not this line, or someone else's: as it was
; clobbers: AX BX CX DX ES
;
; SOMEONE ELSE'S is a line open at the 8259 whose vector is not the system
; BIOS's (segment below E000h): a serial port's mouse, a sound card, an XT's
; disk. An ISA line has one owner, so the mouse is not on it, and swapping the
; vector for even a moment would eat that owner's interrupt.
; -----------------------------------------------------------------------------
ip_try:
    call ip_cell                ; ES:BX = the vector, DX = the IMR, CL = bit
    in al, dx
    test al, cl
    jnz .free
    cmp word [es:bx+2], 0xE000
    jae .free
    stc
    ret
.free:
    call ip_hook
    call ip_settle              ; an edge latched while the line was shut
    mov byte [ip_hits], 0       ; arrives first, and is not an answer
    mov bl, 0
.raise:
    mov ah, IPM_RAISE
    call ip_mode
    inc bx
    call OSAPI_GET_TICKS
    mov cx, ax
.wait:
    cmp [ip_hits], bl
    je .got
    call OSAPI_GET_TICKS
    sub ax, cx
    cmp ax, 3                   ; 110ms at the least
    jb .wait
    jmp short .not
.got:
    mov ah, 0                   ; the line down again
    call ip_mode
    cmp bl, IP_RAISES
    jb .raise
    call ip_settle
    cmp byte [ip_hits], IP_RAISES
    jne .not
    clc
    ret
.not:
    mov ah, 0
    call ip_mode
    call ip_unhook
    stc
    ret

; ip_settle - one whole tick. Clobbers AX, CX
ip_settle:
    call OSAPI_GET_TICKS
    mov cx, ax
.w:
    call OSAPI_GET_TICKS
    sub ax, cx
    cmp ax, 2
    jb .w
    ret

; ip_mode - AH to the mode register. IF is 0 across the pair, or the handler
; could move the index between them. Clobbers AL, DX
ip_mode:
    pushf
    cli
    mov dx, IP_CTL
    mov al, IPR_MODE
    out dx, al
    inc dx
    mov al, ah
    out dx, al
    popf
    ret

; -----------------------------------------------------------------------------
; ip_cell - [ip_irq]'s ES:BX = its vector, DX = its 8259's mask port, CL = its
; mask bit. Clobbers AX
; -----------------------------------------------------------------------------
ip_cell:
    xor bx, bx
    mov es, bx
    mov cl, [ip_irq]
    mov bl, cl
    add bl, 8                   ; IRQ 0-7: int 08h
    mov dx, 0x21
    cmp cl, 8
    jb .m
    add bl, 0x70 - 0x10         ; IRQ 8-15: int 70h
    mov dl, 0xA1
    sub cl, 8
.m:
    shl bx, 1
    shl bx, 1
    mov al, 1
    shl al, cl
    mov cl, al
    ret

; ip_hook - ip_isr on [ip_irq] and the line open. Clobbers AX BX CX DX ES
ip_hook:
    call ip_cell
    pushf
    cli
    mov ax, ip_isr
    xchg ax, [es:bx]
    mov [ip_old], ax
    mov ax, cs
    xchg ax, [es:bx+2]
    mov [ip_old+2], ax
    in al, dx
    mov ah, al
    and ah, cl
    mov [ip_was], ah            ; its mask bit, for ip_unhook
    not cl
    and al, cl
    out dx, al
    cmp dl, 0xA1
    jne .done
    in al, 0x21                 ; ...and the cascade, on the slave
    and al, 0xFB
    out 0x21, al
.done:
    popf
    ret

; ip_unhook - the vector and the mask bit back. Clobbers AX BX CX DX ES
ip_unhook:
    call ip_cell
    pushf
    cli
    in al, dx
    or al, [ip_was]
    out dx, al
    mov ax, [ip_old]
    mov [es:bx], ax
    mov ax, [ip_old+2]
    mov [es:bx+2], ax
    popf
    ret

; -----------------------------------------------------------------------------
; ip_detach - the chip quiet, the line given back, a held button let go.
; Cannot fail (SPEC.md 51.6). BX is the caller's ROW and comes back
; -----------------------------------------------------------------------------
ip_detach:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    pushf                       ; ONE window to the unhook: the handler ends by
    cli                         ; setting the chip running, so one taken after
    mov dx, IP_CTL              ; the reset would leave it so with no driver
    mov al, 0x80
    out dx, al
    mov ah, 0
    call ip_mode
    call ip_unhook
    popf
    xor cx, cx
    cmp [ip_btn], cl
    je .up
    mov [ip_btn], cl
    xor ax, ax
    xor bx, bx
    call OSAPI_MOUSE_FEED
.up:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    clc
    ret

; -----------------------------------------------------------------------------
; ip_isr - the line. IF = 0 from the gate to the iret, like the serial mouse's
; (SPEC.md 9.10): the feed runs on the kernel's private mouse stack.
;
; DS is DERIVED from CS and never banked: the heap compactor may move this
; image and re-point the vector without a word (SPEC.md 66.6.3.1). In
; protected mode CS is the code half of a selector pair and DS is CS + 8; a
; claim's real segment is 512-aligned, so bit 2 tells them apart.
; -----------------------------------------------------------------------------
ip_isr:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push ds
    push es
    cld
    mov ax, cs
    test al, 4
    jz .ds
    add ax, 8
.ds:
    mov ds, ax
    cmp byte [ip_live], 0
    jne .report
    inc byte [ip_hits]          ; ip_try is asking, and counts
    jmp short .eoi

.report:
    mov ah, IPM_RUN | IPM_HOLD  ; the counters still, and the line dropped
    call ip_mode
    mov ah, IPR_STAT
    call ip_get
    xor cx, cx
    test al, 4                  ; left is bit 2 here and bit 0 in the kernel
    jz .nol
    inc cx
.nol:
    test al, 1                  ; right is bit 0 here and bit 1 there
    jz .nor
    or cl, 2
.nor:
    mov ah, IPR_Y
    call ip_get
    cbw
    mov bx, ax
    mov ah, IPR_X
    call ip_get
    cbw
    push ax
    mov ah, IPM_RUN             ; ...and counting again
    call ip_mode
    pop ax
    cmp cl, [ip_btn]
    jne .feed
    mov dx, ax
    or dx, bx
    jz .eoi                     ; still, and no button changed: most of them
.feed:
    push cx
    call OSAPI_MOUSE_FEED       ; CF = 1: not published yet. The button state
    pop cx                      ; stays unsaid, so the next report retries it
    jc .eoi
    mov [ip_btn], cl
.eoi:
    mov al, 0x20
    cmp byte [ip_irq], 8
    jb .master
    out 0xA0, al
.master:
    out 0x20, al
    pop es
    pop ds
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    iret

; ip_get - AL = register AH. Clobbers DX
ip_get:
    mov dx, IP_CTL
    mov al, ah
    out dx, al
    inc dx
    in al, dx
    ret

ip_lines:   db 2, 5, 3, 4, 0    ; the card's own four jumpers. Attach makes the
                                ; 2 a 9 on an AT
ip_irq:     db 0
ip_was:     db 0                ; its mask bit as attach found it
ip_live:    db 0                ; 0: attach is counting interrupts
ip_hits:    db 0
ip_btn:     db 0                ; the last buttons the kernel took
ip_old:     dw 0, 0

    OS88_DRV_END
