; =============================================================================
; os8088 - drivers/sound/mpu.inc
;
; THE MPU-401, in UART mode (SPEC.md 34.13). Prefix mpu_. Included by
; sound.asm, which is why it carries no state of its own outside this file's
; few bytes and no service-table cell: everything a package asks of it goes
; through DSV_PKGCALL (sndpkg.inc's SNDV_MID* verbs).
;
; WHAT IT IS FOR is the daughterboard's road: a Roland SC-55, an MT-32, a
; Waveblaster or a Dreamblaster on the MIDI connector, or an emulator's
; synthesiser behind its MPU (86Box's FluidSynth). The samples live on the
; card, and the machine sends three bytes a note - which an 8088 at 4.77 MHz
; does with nothing to spare and nothing to mix.
;
; UART MODE ONLY. The intelligent mode's sequencer is the MPU's own business
; and nothing here needs it; the clones that matter (the SB16's, the
; daughterboard headers, every emulator's) do UART and many do nothing else.
;
; THE PROBE IS CHEAP WHERE THERE IS NO CARD, which is nearly every machine
; this driver loads on. An empty port reads FFh - DSR and DRR both "not
; ready" - so the very first status read refuses, with no write and no
; timeout spent. Only a status byte that is NOT FFh earns the reset.
; =============================================================================

MPU_TRIES   equ 4096                ; status reads before a wait gives up
MPU_ACK     equ 0xFE
MPU_DRR     equ 0x40                ; status bit 6: 1 = cannot take a byte
MPU_DSR     equ 0x80                ; status bit 7: 1 = nothing to read


; --- MPU_ONCE: ATTACH-ONLY (SPEC.md 34.15.1) ------------------------------
; mpu_probe, mpu_alone, mpu_waitw and mpu_ack run inside the attach and never after.
; Defined as a macro and expanded HERE unless SND_SPLIT is set; SOUND.DRV
; sets it and expands MPU_ONCE past snd_keepmix, the end of what the driver
; keeps once its attach has answered, so these bytes leave the claim.
%macro MPU_ONCE 0
mpu_bases:  dw 0x330, 0x300           ; (attach-only, with the probe)
mpu_one:    dw 0                    ; ...or the ONE the Ports view pinned

; -----------------------------------------------------------------------------
; mpu_find - mpu_probe, and where it finds none an Avance ALS100+'s own MPU-401
; switched on and probed (SPEC.md 34.13.4). out: CF = mpu_probe's. AX, BX,
; CX, DX, SI clobbered
;
; That card's MPU is a Plug and Play device of its own, and a machine whose
; BIOS configured only the Sound Blaster half leaves it off. The card also has
; it in the mixer, where Avance's own A3INIT.EXE sets it: CAh bit 0 enables,
; CCh/CDh the base, high then low, CEh the IRQ. No bus-wide PnP sequence is
; sent, which would take every other card's configuration through a reset.
;
; Every gate comes before a write: a CT1745-class mixer that mix_probe
; verified, DFh's high nibble 2 (A3INIT's test), a port pin that is not Off,
; and a base where NOTHING answers - 330h is also an Adaptec's. A register
; that does not read back means another chip, and all are put back.
; -----------------------------------------------------------------------------
ALS_ID      equ 0xDF                ; mixer: the chip, in the high nibble
ALS_MPUEN   equ 0xCA                ; bit 0: the MPU-401 answers
ALS_MPUHI   equ 0xCC                ; its base...
ALS_MPULO   equ 0xCD
ALS_MPUIRQ  equ 0xCE                ; its IRQ, 0 = none: this driver polls
mpu_find:
    call mpu_probe
    jnc .ret
    cmp byte [mix_kind], 3
    jne .none
    mov ah, ALS_ID
    call mix_rd
    and al, 0xF0
    cmp al, 0x20
    jne .none
    call os88_pin
    cmp al, DRVPIN_OFF
    je .none                        ; Off: the user said no MPU at all
    mov ah, ALS_MPUEN
    call mix_rd
    mov cl, al                      ; CL = the enable as it was
    mov ah, ALS_MPUHI
    call mix_rd
    mov bh, al
    mov ah, ALS_MPULO
    call mix_rd
    mov bl, al                      ; BX = the base as it was
    call os88_pin
    or al, al
    jnz .pick                       ; pinned: that port or none
    test cl, 1
    jz .pick
    lea dx, [bx-0x100]              ; ON ALREADY, at a base the search does
    cmp dx, 0x2F0                   ; not try: PnP may give it any from 100h
    ja .pick                        ; to 3F0h
    test bl, 0x0F
    jnz .pick
    mov [mpu_one], bx
    mov si, mpu_one
    jmp short .ask
.pick:
    mov si, mpu_bases               ; Auto: 330h, then 300h
    mov ch, 2
    or al, al
    jz .try
    mov si, mpu_one                 ; (mpu_probe left the pinned port there)
    mov ch, 1
.try:
    mov dx, [si]
.free:
    in al, dx                       ; eight ports, all floating
    inc al
    jnz .used
    inc dx
    test dl, 7
    jnz .free
    mov dx, [si]
    call .put                       ; the base, then the enable
    jne .undo
    mov ax, ALS_MPUIRQ << 8         ; no IRQ
    call .wv
.ask:
    mov cx, 1
    jmp mpu_ask                     ; (its RET is ours)
.used:
    inc si
    inc si
    dec ch
    jnz .try
.none:
    stc                             ; (snd_upnm reads CF)
.ret:
    ret
.undo:                              ; not that chip: as it was
    mov dx, bx
    mov ah, ALS_MPUHI
    mov al, dh
    call .wv
    mov ah, ALS_MPULO
    mov al, dl
    call .wv
    mov ah, ALS_MPUEN
    mov al, cl
    call .wv
    jmp short .none
.put:                               ; DX = the base. ZF = 1: all read back
    mov ah, ALS_MPUHI
    mov al, dh
    call .wv
    jne .pr
    mov ah, ALS_MPULO
    mov al, dl
    call .wv
    jne .pr
    mov ax, (ALS_MPUEN << 8) | 1
    call .wv
.pr:
    ret
.wv:                                ; AH <- AL, read back. ZF = 1 it took
    push cx
    mov ch, al
    pushf
    cli
    call mix_wr
    call mix_rd
    popf
    cmp al, ch
    pop cx
    ret

; mpu_ask - mpu_probe's search over the CX bases at SI, with the frame its exit
; pops. CF as mpu_probe's
mpu_ask:
    push ax
    push cx
    push dx
    push si
    jmp short mpu_probe.base

; -----------------------------------------------------------------------------
; mpu_probe - is an MPU-401 at 330h or 300h? If so it is put in UART mode and
; [mpu_base] says where. out: CF=0 found; CF=1 none, and no port was written
; at a base whose status read FFh. Every register but the flags preserved
; -----------------------------------------------------------------------------
mpu_probe:
    push ax
    push cx
    push dx
    push si
    xor ax, ax                      ; (a reload asks again from nothing)
    mov [mpu_base], ax
    mov [mpu_own], ax
    mov si, mpu_bases
    mov cx, 2
    call os88_pin                   ; THE PORTS PAGE (SPEC.md 51.9.2): Auto
    or al, al                       ; is the two bases above; Off is none at
    jz .base                        ; all, with no port read; anything else is
    cmp al, DRVPIN_OFF              ; that one port alone - still asked
    je .none                        ; mpu_alone's question, because a pin that
    xor ah, ah                      ; names somebody else's register is a
    shl ax, 1                       ; mistake the bus should not pay for
    add ax, DRVPIN_BASE
    mov si, mpu_one
    mov [si], ax
    dec cx
.base:
    mov dx, [si]
    inc dx                          ; DX = the status / command port
    in al, dx
    cmp al, 0xFF
    je .next                        ; an empty port: nothing written
    call mpu_alone                  ; ...and a port that is somebody else's:
    jc .next                        ; nothing written either (SPEC.md 34.13.1)
    mov ah, 2                       ; two RESETs at most (AH: the waits and
.rst:                               ; the ACK spend AL alone)
    call mpu_waitw
    jc .next
    mov al, 0xFF                    ; RESET...
    out dx, al
    call mpu_ack                    ; ...answered by an ACK, or it is not one
    jnc .uart                       ; - UNLESS IT WAS IN UART MODE: a real
    dec ah                          ; MPU-401 leaves it on a RESET and does
    jnz .rst                        ; not ACK that one, so a second is sent.
                                    ; Anything that left it so - our own
                                    ; attach before a reload that DOS mode's
                                    ; suspend made (SPEC.md 51.11), a DOS
                                    ; program, a warm boot - lost the module
                                    ; until a second reload (34.13.3)
.next:
    add si, 2
    loop .base
.none:
    stc
.out:
    pop si
    pop dx
    pop cx
    pop ax
    ret
.uart:
    call mpu_waitw
    jc .next
    mov al, 0x3F                    ; UART mode. Some clones ACK it and some
    out dx, al                      ; do not, so the ACK is drained if it
    call mpu_ack                    ; comes and not required
    dec dx
    mov [mpu_base], dx
    clc
    jmp short .out

; -----------------------------------------------------------------------------
; mpu_alone - DX = a candidate's status port, AL = what it just read. CF=0
; when the ports around it look like an MPU-401's and nobody else's; CF=1
; when a wider device answers there. AL clobbered, nothing written.
;
; AN MPU-401 IS TWO PORTS, and both of its bases sit inside other cards'
; windows: 300h is an NE1000/NE2000's factory address and an XT-IDE's, whose
; base + 1 is a REGISTER - the RESET below would land in a live network
; card's ring set-up, which is how a Sound tick in the Control Panel took the
; network down. So base + 3, + 5 and + 7 are read first. A two-port device
; leaves them floating (FFh); a clone that decodes too few address lines
; answers its STATUS at every odd port, so those read what base + 1 did. An
; 8390's BNRY, NCR and ISR, or a disk's sector count, cylinder and status, are
; neither. DSR and DRR can change between reads, so the six undefined bits
; are what is compared.
; -----------------------------------------------------------------------------
mpu_alone:
    push cx
    push dx
    mov ah, al
    and ah, 0x3F                    ; AH = the status's constant bits
    mov cx, 3
.odd:
    inc dx
    inc dx
    in al, dx
    cmp al, 0xFF
    je .nx                          ; floating: nothing here
    and al, 0x3F
    cmp al, ah
    jne .other                      ; a register that is not our status
.nx:
    loop .odd
    CLC_OR_STC .other               ; (mpu_probe reads CF alone)
    pop dx
    pop cx
    ret

; mpu_waitw - DX = status: wait for DRR clear. CF=1 timed out. AL clobbered
mpu_waitw:
    push cx
    mov cx, MPU_TRIES
.w:
    in al, dx
    test al, MPU_DRR
    jz .ok                          ; (CF = 0: the TEST cleared it)
    loop .w
    stc
.ok:
    pop cx
    ret

; mpu_ack - DX = status: wait for the ACK, CF=0 when it came. Any other byte
; is read and passed over - MIDI IN, or what a program left in the input -
; so a stale byte cannot stand in for the answer and refuse a real MPU. AL
; clobbered
mpu_ack:
    push cx
    mov cx, MPU_TRIES
.w:
    in al, dx
    test al, MPU_DSR
    jnz .nx
    dec dx
    in al, dx
    inc dx
    cmp al, MPU_ACK
    je .ok                          ; (CF = 0: an EQUAL compare)
.nx:
    loop .w
    stc
.ok:
    pop cx
    ret

%endmacro
%ifndef SND_SPLIT
    MPU_ONCE
%endif

; --- MPU_RES: RESIDENT ONLY ON A MACHINE WITH AN MPU-401 (SPEC.md 34.15.1) ---
; mpu_put, mpu_hush and the four verbs. Expanded HERE unless SND_SPLIT is set;
; SOUND.DRV expands MPU_RES in its own run, between snd_keeppm and
; snd_keepmpu, which the attach keeps only when mpu_probe found an interface
; ([mpu_base]). snd_pkg refuses verbs 2..5 with SNDE_NOMIDI when there is
; none, so under SND_SPLIT the verbs do not ask again; mpu_detach stays
; resident and reaches mpu_leave only with [mpu_base] set.
%macro MPU_RES 0
; -----------------------------------------------------------------------------
; mpu_put - AL to the MIDI out. CF=1 the interface never became ready (and
; the byte is lost). Every register preserved but the flags.
;
; ANYTHING ARRIVING IS READ AND DROPPED on the way: a keyboard on MIDI IN, or
; a module's active sensing, fills the interface's input, and some clones stop
; taking output while their input is full. Nothing here wants MIDI IN
; -----------------------------------------------------------------------------
mpu_put:
    push ax
    push cx
    push dx
    mov ah, al
    mov dx, [mpu_base]
    inc dx
    mov cx, MPU_TRIES
.w:
    in al, dx
    test al, MPU_DSR
    jnz .ndr
    dec dx                          ; something came in: take it and drop it
    in al, dx
    inc dx
    jmp short .nx
.ndr:
    test al, MPU_DRR
    jz .go
.nx:
    loop .w
    stc
    jmp short .out
.go:                                ; (CF = 0: the TEST cleared it)
    dec dx
    mov al, ah
    out dx, al
.out:
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; mpu_hush - every channel's notes off and its controllers reset (CC 123 and
; CC 121, sixteen channels): what a release and a detach owe a module that was
; playing. Registers preserved
; -----------------------------------------------------------------------------
mpu_hush:
    push ax
    push cx
    xor cl, cl
.c:
    mov al, 0xB0
    or al, cl
    call mpu_put
    mov al, 123
    call mpu_put
    xor al, al
    call mpu_put
    mov al, 121                     ; (running status: the B0+n again)
    call mpu_put
    xor al, al
    call mpu_put
    inc cl
    cmp cl, 16
    jb .c
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; the package verbs (sndpkg.inc), reached from snd_pkg with BL = the verb,
; ES = the caller's segment. out: CF=0 / CF=1 with AX = SNDE_*
; -----------------------------------------------------------------------------
mpu_v_info:                         ; SNDV_MIDINFO: AX = the base
    mov ax, [mpu_base]
%ifndef SND_SPLIT
    or ax, ax
    jz mpu_nomidi
%endif
    clc                             ; (KEPT, though snd_pkg's dispatch enters
    ret                             ; at CF = 0: its byte is mpu_v_write's
                                    ; parity, driver size pass 1)
%ifndef SND_SPLIT
mpu_nomidi:
    mov ax, SNDE_NOMIDI
    stc
    ret
%endif

mpu_v_open:                         ; SNDV_MIDOPEN: the interface is ES's
%ifndef SND_SPLIT
    cmp word [mpu_base], 0
    je mpu_nomidi
%endif
    pushf
    cli
    mov ax, es
    cmp word [mpu_own], 0
    je .take
    cmp [mpu_own], ax
    je .take
    popf
    mov ax, SNDE_BUSY
    stc
    ret
.take:
    mov [mpu_own], ax
    popf
    xor ax, ax                  ; (CF = 0)
    ret

mpu_v_write:                        ; SNDV_MIDW: ES:SI, CX bytes
%ifndef SND_SPLIT
    cmp word [mpu_base], 0
    je mpu_nomidi
%endif
    mov ax, es                      ; (AX is the answer either way)
    cmp ax, [mpu_own]
    je .ok
    mov ax, SNDE_NOCLAIM
    stc
    ret
.ok:
    push cx
    push si
    push di
    xor di, di                      ; DI = bytes sent (and CF = 0)
    jcxz .done
.b:
    mov al, [es:si]
    call mpu_put
    jc .time
    inc si                          ; (INC and LOOP keep mpu_put's CF = 0)
    inc di
    loop .b
.done:
    xchg ax, di                     ; AX = the count (DI is popped)
.out:
    pop di
    pop si
    pop cx
    ret
.time:
    mov ax, SNDE_MIDTIME            ; (CF = 1: mpu_put's)
    jmp short .out

mpu_v_close:                        ; SNDV_MIDCLOSE: silenced and given back
%ifndef SND_SPLIT
    cmp word [mpu_base], 0
    je mpu_nomidi
%endif
    mov ax, es                      ; (AX is the answer either way)
    cmp ax, [mpu_own]
    jne .not
    call mpu_release                ; silenced and given back, still in UART
.not:                               ; mode for the next open
    xor ax, ax                  ; (CF = 0)
    ret

; -----------------------------------------------------------------------------
; mpu_release - a module that was playing is silenced and the interface is
; nobody's. Registers preserved
; -----------------------------------------------------------------------------
mpu_release:
    cmp word [mpu_own], 0
    je .r
    call mpu_hush
    mov word [mpu_own], 0
.r:
    ret

; -----------------------------------------------------------------------------
; mpu_leave - the driver going (mpu_detach): released, and then RESET, out of
; the UART mode mpu_probe put it in, so the next program to probe it - this
; driver reloaded after DOS mode, or the DOS program itself - finds what a
; power-on leaves and has its one RESET answered (SPEC.md 34.13.3). No ACK is
; waited for: in UART mode a real MPU sends none. Registers preserved
; -----------------------------------------------------------------------------
mpu_leave:
    call mpu_release
    push ax
    push cx
    push dx
    mov dx, [mpu_base]
    inc dx
    mov cx, MPU_TRIES
.w:
    in al, dx
    test al, MPU_DRR
    loopnz .w                       ; ZF = 0 while it cannot take a command
    jnz .out                        ; never ready: leave it as it is
    mov al, 0xFF
    out dx, al
.out:
    pop dx
    pop cx
    pop ax
    ret

%endmacro
%ifndef SND_SPLIT
    MPU_RES
%endif

; mpu_detach - the driver going: mpu_leave, wherever mpu_probe found an
; interface - and only there is it in the claim (SPEC.md 34.15.1)
mpu_detach:
    cmp word [mpu_base], 0
    je .r
    jmp mpu_leave
.r:
    ret

; state: expanded by sound.asm at the end of the image, with the rest of the
; driver's zeroed cells (they ship as bss there, not as file bytes)
%macro MPU_STATE 0
mpu_base:   dw 0                    ; the interface's data port, 0 = none
mpu_own:    dw 0                    ; the SEGMENT of the package holding it
%endmacro
