; PrintWorks XT parallel printer port (LPT1..LPT3) SPP hardware transport.
; Follows os8088 safety conventions (drivers/sound/covox.inc, drivers/net/lplink.inc):
;   - Reads ONLY the 3 BDA words at 0040:0008..000C (never 0040:000E EBDA).
;   - Safe latch probe preserves data & control registers with bit 5 cleared
;     and never pulses /INIT or /STROBE during probing.
;   - Byte transmit polls /BUSY, PE, SELECT, /ERROR with OSAPI_GET_TICKS timeout
;     and live Escape key cancellation (OSAPI_KEY_DOWN).
; Works in both real mode and kern_mega ring-0 (0x0040 is an identity selector).
section .text

PW_LPT_ESC_SCAN equ 01h             ; KSC_ESC

; unsigned pw_lpt_probe(int port_idx)  ; port_idx = 0 (LPT1), 1 (LPT2), 2 (LPT3)
; Returns I/O base address (e.g. 0x378, 0x3BC, 0x278) if present, else 0.
_pw_lpt_probe:
    push bp
    mov bp,sp
    push es
    mov bx,[bp+4]
    cmp bx,2
    ja .none
    shl bx,1
    mov ax,0040h
    mov es,ax
    mov dx,[es:bx+8]                ; BDA 0040:0008 / 000A / 000C
    test dx,dx
    jz .none
    cmp dx,0400h
    jae .none
    ; Safe latch read-back test (never pulse STROBE bit 0 or INIT bit 2)
    add dx,2                        ; control port
    in al,dx
    mov ah,al                       ; save original control
    and al,0DFh                     ; clear bit 5 (output direction)
    or al,04h                       ; keep /INIT high (inactive)
    and al,0FEh                     ; keep STROBE low (inactive)
    out dx,al
    sub dx,2                        ; data port
    in al,dx
    mov cl,al                       ; save original data
    mov al,0AAh
    out dx,al
    in al,dx
    cmp al,0AAh
    jne .fail
    mov al,55h
    out dx,al
    in al,dx
    cmp al,55h
    jne .fail
    ; Restore data and control (with bit 5 cleared)
    mov al,cl
    out dx,al
    add dx,2
    mov al,ah
    and al,0DFh
    out dx,al
    sub dx,2
    mov ax,dx
    pop es
    pop bp
    ret
.fail:
    mov al,cl
    out dx,al
    add dx,2
    mov al,ah
    and al,0DFh
    out dx,al
.none:
    xor ax,ax
    pop es
    pop bp
    ret

; int pw_lpt_status(unsigned base)
; Returns bitmask:
;   bit 0 = ready (!BUSY && SELECT && !PE && !ERROR)
;   bit 1 = busy  (bit 7 of status == 0)
;   bit 2 = paper out (bit 5 == 1)
;   bit 3 = offline (bit 4 == 0)
;   bit 4 = error (bit 3 == 0)
_pw_lpt_status:
    push bp
    mov bp,sp
    mov dx,[bp+4]
    test dx,dx
    jz .offline
    inc dx                          ; status port = base + 1
    in al,dx
    xor ah,ah
    xor bx,bx
    test al,80h                     ; bit 7: 1 = not busy
    jnz .not_busy
    or bx,02h
.not_busy:
    test al,20h                     ; bit 5: 1 = paper out
    jz .no_pe
    or bx,04h
.no_pe:
    test al,10h                     ; bit 4: 1 = selected (online)
    jnz .sel
    or bx,08h
.sel:
    test al,08h                     ; bit 3: 1 = no error
    jnz .no_err
    or bx,10h
.no_err:
    test bx,bx
    jnz .ret
    mov bx,1                        ; all clear -> ready
.ret:
    mov ax,bx
    pop bp
    ret
.offline:
    mov ax,08h
    pop bp
    ret

; int pw_lpt_send(unsigned base, const void *buf, unsigned len, int timeout_ticks)
; Returns: 0 OK, -1 timeout/busy, -2 paper out, -3 offline/error, -4 user ESC.
_pw_lpt_send:
    push bp
    mov bp,sp
    push si
    push di
    mov dx,[bp+4]
    test dx,dx
    jz .err_off_nopop
    mov si,[bp+6]
    mov cx,[bp+8]
    jcxz .ok
    mov di,[bp+10]                  ; timeout_ticks (default >= 18 if 0)
    test di,di
    jnz .loop
    mov di,54                       ; ~3 seconds
.loop:
    push cx
    call OSAPI_GET_TICKS
    mov [pw_lpt_t0],ax
.wait_rdy:
    ; Check Escape key for live cancellation
    mov al,PW_LPT_ESC_SCAN
    call OSAPI_KEY_DOWN
    jc .err_esc
    inc dx                          ; base + 1 (status)
    in al,dx
    dec dx
    test al,20h                     ; PE (paper out)
    jnz .err_pe
    test al,10h                     ; SELECT (online)
    jz .err_off
    test al,08h                     ; /ERROR (0 = fault)
    jz .err_off
    test al,80h                     ; /BUSY (1 = ready)
    jnz .ready
    ; Check tick timeout
    call OSAPI_GET_TICKS
    sub ax,[pw_lpt_t0]
    cmp ax,di
    jae .err_to
    call OSAPI_TASK_YIELD
    jmp short .wait_rdy
.ready:
    ; Write data byte to base + 0
    lodsb
    out dx,al
    ; Short settle delay
    jmp short $+2
    jmp short $+2
    ; Pulse STROBE (base + 2 bit 0 high then low)
    add dx,2
    in al,dx
    and al,0DFh                     ; output mode
    or al,05h                       ; /INIT=1, STROBE=1
    out dx,al
    jmp short $+2
    jmp short $+2
    jmp short $+2
    and al,0FEh                     ; STROBE=0
    out dx,al
    sub dx,2
    pop cx
    loop .loop
.ok:
    xor ax,ax
    pop di
    pop si
    pop bp
    ret
.err_to:
    pop cx
    mov ax,-1
    jmp short .fail
.err_pe:
    pop cx
    mov ax,-2
    jmp short .fail
.err_off:
    pop cx
.err_off_nopop:
    mov ax,-3
    jmp short .fail
.err_esc:
    pop cx
    mov ax,-4
.fail:
    pop di
    pop si
    pop bp
    ret

section .bss
pw_lpt_t0: resw 1
section .text
