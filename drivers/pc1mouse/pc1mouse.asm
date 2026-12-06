; =============================================================================
; os8088 - PC1MOUSE.DRV
;
; Two machines' built-in mice, one row (SPEC.md 9.15):
;
; - the Olivetti Prodest PC1's Yamaha V6335D mouse, based on the DOS
;   reference `pc1mouse.asm` supplied with the feature request, and
; - the Amstrad PC1512 / PC1640 mouse port (SPEC.md 9.15.1): two 8-bit
;   counters at ports 78h (X) and 7Ah (Y), cleared by a write, and the two
;   buttons as keyboard codes 7Eh (left) and 7Dh (right).
;
; Unlike the DOS TSRs, this driver leaves IRQ0/IRQ1/INT 33h and any hardware
; cursor alone. It polls the movement counters from a driver worker, observes
; the button scan codes through OSAPI_KEY_DOWN, and reports through the
; kernel's ordinary OSAPI_MOUSE_FEED path.
; =============================================================================

%include "os88drv.inc"

    OS88_DRIVER 'PC1 Mouse', DRVC_POINT, p1_entry


P1_KBCMD    equ 0x64
P1_KBDATA   equ 0x60
P1_REG10    equ 0x10
P1_REG11    equ 0x11
P1_LEFT     equ 0x77
P1_RIGHT    equ 0x79
AM_XPORT    equ 0x78            ; Amstrad PC1512/PC1640 mouse counters: read
AM_YPORT    equ 0x7A            ; the signed count, write anything to clear it
AM_RIGHT    equ 0x7D            ; ...and its buttons, as keyboard codes (the
AM_LEFT     equ 0x7E            ; ROS would queue them as FFFFh keys)
P1_EATOFF   equ 32              ; the kernel reads p1_eatlo HERE (mouse.inc's
                                ; KBM_P1EAT): the byte after the 32-byte header

; The DOS driver's default speed rule (Max_speed_D2 = 2): double either
; signed axis when its magnitude exceeds two mickeys in one sample.
%macro P1_ACCEL 1
    mov dx, %1
    or dx, dx                   ; the sign (driver size pass 2: was a test
    jns %%magnitude             ; against 8000h, two bytes longer)
    neg dx
%%magnitude:
    cmp dx, 2
    jbe %%done
    shl %1, 1
%%done:
%endmacro

%if DRVV_ATTACH != 0 || DRVV_DETACH != 1 || DRVV_READY != 3
    %error "pc1mouse.asm assumes the published DRVV_* verb values"
%endif

; THE FIRST OF THE THREE CONSECUTIVE SCANS THE KERNEL EATS while this row is
; loaded (SPEC.md 9.15.1, kernel/mouse.inc's KBM_SCAN): 77h-79h on the PC1,
; whose buttons are 77h/79h, and 7Dh-7Fh on an Amstrad, whose buttons are
; 7Dh/7Eh. One range per machine, because the Amstrad's JOYSTICK sends
; 77h-7Ch and its ROS turns the directions into arrow keys: a fixed 77h-79h
; filter would eat its fire buttons and one direction. A private contract
; with the kernel, at a fixed image offset, so no resident byte names it.
p1_eatlo:   db P1_LEFT
%if p1_eatlo - $$ != P1_EATOFF
  %error "pc1mouse: p1_eatlo must sit at image offset P1_EATOFF (mouse.inc's KBM_P1EAT)"
%endif

; Attach's probe and the PC1 key-code setup are written here, at their only
; caller (driver size pass 2: they were two near procs).
p1_entry:
    cmp al, DRVV_DETACH
    je p1_detach
    cmp al, DRVV_READY
    je p1_ready
    cmp al, DRVV_ATTACH
    jne .no                    ; any other verb is REFUSED: CF = 0 is "I did
                               ; it" (SPEC.md 51.2.2)
    ; A positive BIOS identity is required before any PC1-specific keyboard
    ; or counter access. The DOS reference recognizes the final ROM word
    ; FE44h (floppy), FE49h (unknown disk configuration) and FE4Ah (hard
    ; disk).
    call OSAPI_CPU_INFO         ; the PC1 is an 8086-class machine. Ask first:
    cmp al, CPU_8086            ; on kern_mega in protected mode F000h is no
    jne .refuse                 ; selector and the load below would #GP
    push ds
    mov ax, 0xF000
    mov ds, ax
    mov ax, [0xFFFD]
    pop ds
    cmp ax, 0xFE44
    je .pc1
    cmp ax, 0xFE49
    je .pc1
    cmp ax, 0xFE4A
    jne .amstrad
.pc1:
    mov al, P1_LEFT            ; arm the kernel's make/break map before PC1
    call OSAPI_KEY_DOWN        ; button scans can arrive (SPEC.md 9.7)
    ; Configure the PC1 keyboard interface to publish left and right button
    ; state as the make/break codes the reference driver documents. Bound
    ; every 8042 wait: a failed controller must refuse attach rather than
    ; hang boot. If the PC1 reports that these codes are already enabled,
    ; leave its state alone.
    push bx
    push cx
    ; Keep the keyboard ISR from consuming the controller's reply byte. The
    ; BIOS tick stays enabled; only IRQ1 is masked for this short transaction.
    pushf
    cli
    in al, 0x21
    mov bl, al
    and bl, 2                  ; remember only the bit we temporarily change
    or al, 2
    out 0x21, al
    mov [p1_imr], bl
    popf
    mov dx, P1_KBCMD
    mov al, 0x12
    call p1_kbout
    jc .unmask
    call p1_kbin
    jc .unmask
    test al, 1
    jnz .unmask                ; (CF = 0: the codes are already on)
    mov bx, p1_keyseq
    mov cx, 5
    mov dx, P1_KBDATA
.next:
    mov al, [bx]
    inc bx
    call p1_kbout
    jc .unmask
    loop .next                 ; (CF = 0 from the last write)
.unmask:                        ; CF = the setup's answer, kept by POPF
    pushf
    cli
    in al, 0x21                ; preserve other IRQ mask changes made while
    and al, 0xFD               ; the bounded controller wait ran
    or al, [p1_imr]
    out 0x21, al
    popf
    pop cx
    pop bx
    jc .refuse
.attached:
    mov byte [p1_stop], 0
    mov byte [p1_alive], 0
    clc
    ret
    ; Not a PC1: an Amstrad PC1512 or PC1640 (SPEC.md 9.15.1)? Its ROS
    ; answers INT 15h AH=06h with its version in BX; a BIOS without the call
    ; returns CF = 1 (AH = 80h or 86h) and leaves BX alone, so BX = 0 going
    ; in and non-zero coming out, with CF clear, is the identity. Nothing
    ; Amstrad-specific is touched before it.
.amstrad:
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    xor bx, bx
    mov ah, 0x06
    clc
    int 0x15
    jnc .rosver
    xor bx, bx                  ; refused: whatever BX says is not a version
.rosver:
    or bx, bx
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    jz .refuse
    mov byte [p1_kind], 1
    mov byte [p1_eatlo], AM_RIGHT ; the kernel eats 7Dh-7Fh, not 77h-79h
    mov word [p1_lbtn], AM_LEFT | (AM_RIGHT << 8)
    mov al, AM_LEFT             ; arm the key-state map (SPEC.md 9.7)
    call OSAPI_KEY_DOWN
    out AM_XPORT, al            ; start both counters from zero: what moved
    out AM_YPORT, al            ; before attach is not a movement
    jmp short .attached
.refuse:
    mov al, DRVE_HW            ; the Drivers page's reason (SPEC.md 51.2)
.no:
    stc
    ret

p1_ready:
    mov ax, p1_worker
    xor dx, dx
    call OSAPI_DRV_TASK
    jc .ready_fail
    inc byte [p1_alive]
    clc
    ret
.ready_fail:
    mov al, DRVE_MEM
    stc
    ret

p1_detach:
    inc byte [p1_stop]          ; the worker feeds any held button's release
    clc                         ; on its way out; with no worker (a READY
    ret                         ; refusal) nothing was ever fed. BX is the
                                ; caller's row and must survive (drv_unload_x)

; p1_kbout - bounded wait for input buffer empty, then write AL to DX.
p1_kbout:
    push ax
    push cx
    mov cx, 0xFFFF
.wait:
    in al, P1_KBCMD
    test al, 2
    jz .write                  ; (CF = 0 from the TEST)
    loop .wait
    stc                        ; timed out: nothing written
.write:
    pop cx
    pop ax
    jc .out
    out dx, al
.out:
    ret

; p1_kbin - bounded wait for output buffer full, then consume port 60h.
p1_kbin:
    push cx
    mov cx, 0xFFFF
.wait:
    in al, P1_KBCMD
    test al, 1
    jnz .read                  ; (CF = 0 from the TEST)
    loop .wait
    stc
    jmp short .out
.read:
    in al, P1_KBDATA
.out:
    pop cx
    ret

; The worker's exit: a release for any held button, then the end of the task.
p1_exit:
    cmp byte [p1_buttons], 0
    je .no_release
    xor ax, ax
    xor bx, bx
    xor cx, cx
    call OSAPI_MOUSE_FEED
    mov byte [p1_buttons], 0
.no_release:
    xor ax, ax
    call OSAPI_DRV_TASK         ; worker exit; never returns

; One sample a tick, written in the loop (driver size pass 2: it was a near
; proc with this one caller).
p1_worker:
    call OSAPI_TASK_PARK
    cmp byte [p1_stop], 0
    jne p1_exit
; Read/clear the two signed 8-bit hardware counters, and combine them with the
; PC1's button make/break states. The DOS reference's mapping, which the field
; PC1 confirmed once the right-button drift was fixed: register 10h, negated,
; is X and register 11h is Y (SPEC.md 9.15).
p1_sample:
    cmp byte [p1_kind], 0
    jne .amstrad
    mov dx, 0xD4
    mov al, P1_REG10
    out dx, al
    inc dx
    in al, dx
    cbw
    neg ax
    push ax                     ; X, negated

    mov dx, 0xD4
    mov al, P1_REG11
    out dx, al
    inc dx
    in al, dx
    cbw
    mov bx, ax                  ; Y
    pop ax                      ; OSAPI_MOUSE_FEED wants X in AX, Y in BX
    jmp short .moved
; The Amstrad's two counters (SPEC.md 9.15.1): signed counts since the last
; write, X growing to the right and Y growing UP, so Y is negated for the
; screen. Each is cleared straight after its read; a count that lands between
; the two instructions is lost, one mickey at most.
.amstrad:
    in al, AM_XPORT
    out AM_XPORT, al
    cbw
    push ax                     ; X
    in al, AM_YPORT
    out AM_YPORT, al
    cbw
    neg ax
    mov bx, ax                  ; Y, screen-down
    pop ax
.moved:
%ifndef PC1_SCALE8
    P1_ACCEL ax
    P1_ACCEL bx
%endif
%ifdef PC1_SCALE8
    ; Diagnostic sensitivity arm: one OS pixel per eight PC1 counts, with a
    ; signed remainder on each axis so slow movement is not lost.
    add ax, [p1_remx]
    cwd
    mov si, 8
    idiv si
    mov [p1_remx], dx
    push ax
    mov ax, bx
    add ax, [p1_remy]
    cwd
    mov si, 8
    idiv si
    mov [p1_remy], dx
    mov bx, ax
    pop ax
%endif

    push ax                     ; the key-query scan codes use AL; preserve dx
    xor cx, cx
    mov al, [p1_lbtn]           ; P1_LEFT, or AM_LEFT on an Amstrad
    call OSAPI_KEY_DOWN
    adc cl, 0                   ; CL = 1 while the left button is down
    mov al, [p1_rbtn]           ; P1_RIGHT, or AM_RIGHT
    call OSAPI_KEY_DOWN
    jnc .compare
    or cl, 2
.compare:
    pop ax                      ; restore the sampled/scaled horizontal delta
    cmp cl, [p1_buttons]
    jne .feed
    mov dx, ax
    or dx, bx
    jz .out
.feed:
    mov [p1_buttons], cl
    call OSAPI_MOUSE_FEED
.out:
    mov ax, 1
    call OSAPI_TASK_SLEEP
    jmp p1_worker

p1_keyseq: db 0x12, 0x77, 0x78, 0x79, 0x01
p1_stop:   db 0
p1_alive:  db 0
p1_buttons: db 0
p1_imr:    db 0
p1_kind:   db 0                 ; 0 = Olivetti PC1, 1 = Amstrad PC1512/PC1640
p1_lbtn:   db P1_LEFT           ; the left and right buttons' scan codes, in
p1_rbtn:   db P1_RIGHT          ; this order (attach writes them as one word)
%ifdef PC1_SCALE8
p1_remx:   dw 0
p1_remy:   dw 0
%endif

    OS88_DRV_END
