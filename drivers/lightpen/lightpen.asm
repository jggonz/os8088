; Switched light pen on the CGA primary display, BIOS mode 6 (SPEC.md 9.17).
%include "os88drv.inc"

    OS88_DRIVER 'CGA Light Pen', DRVC_POINT, lp_entry

LP_CRTC     equ 0x3D4
LP_STATUS   equ 0x3DA
LP_CLEAR    equ 0x3DB
LP_SET      equ 0x3DC
LP_LATCH    equ 2
LP_UP       equ 4

lp_entry:
    cmp al, DRVV_READY
    je .ready
    cmp al, DRVV_DETACH
    je .detach
    cmp al, DRVV_ATTACH
    jne .refuse
    push bx                     ; the kernel retains its driver row in BX
    call OSAPI_VIDEO
    pop bx
    cmp dl, VID_CGA
    jne .absent
    ; VGA can display mode 6 too. Require an actual switchable CGA latch.
    mov dx, LP_CLEAR
    out dx, al
    dec dx
    in al, dx
    test al, LP_LATCH
    jnz .absent
    mov dx, LP_SET
    out dx, al
    mov dx, LP_STATUS
    in al, dx
    inc dx
    out dx, al                  ; discard our own test strobe
    test al, LP_LATCH
    jz .absent
    mov byte [lp_stop], 0
    mov byte [lp_down], 0
    clc
    ret
.absent:
    mov al, DRVE_HW
.refuse:
    stc
    ret
.ready:
    mov ax, lp_worker
    xor dx, dx
    call OSAPI_DRV_TASK
    jnc .out
    mov al, DRVE_MEM
.out:
    ret
.detach:
    mov byte [lp_stop], 1
    clc
    ret

lp_worker:
    call OSAPI_TASK_PARK
    pushf
    cli                         ; one CRTC transaction and one read/feed pair
    cmp byte [lp_stop], 0
    jne .exit
    call OSAPI_VIDEO
    cmp dl, VID_CGA
    jne .inactive
    mov dx, LP_STATUS
    in al, dx
    test al, LP_UP
    jnz .up
    test al, LP_LATCH
    jz .sleep                   ; still pressed, no fresh light
    mov dx, LP_CRTC
    mov al, 16
    out dx, al
    inc dx
    in al, dx
    mov ah, al
    and ah, 0x3F                ; R16 is six bits; a clone may not read 0 above
    dec dx
    mov al, 17
    out dx, al
    inc dx
    in al, dx
    mov dx, LP_CLEAR
    out dx, al
    ; IBM mode 6: three character clocks of latency, 40 cells per row
    ; pair. Bound before dividing so even an invalid latch cannot trap.
    sub ax, 3
    jnc .bounds
    xor ax, ax
.bounds:
    cmp ax, 40*100
    jae .sleep
    mov dl, 40
    div dl                      ; AL = pair, AH = column
    xor bh, bh
    mov bl, al
    shl bx, 1                   ; target y
    mov al, ah
    xor ah, ah
    mov cl, 4
    shl ax, cl                  ; target x
    cmp byte [lp_down], 0
    je .feed
    cmp ax, [lp_x]
    jne .feed
    cmp bx, [lp_y]
    je .sleep                   ; repeated beam hit on a stationary held pen
.feed:
    mov [lp_x], ax
    mov [lp_y], bx
    mov byte [lp_down], 1
    mov cl, 1                   ; AX,BX = the POSITION: the kernel makes the
    call OSAPI_MOUSE_FEED       ; delta (SPEC.md 9.17), so no OSAPI_MOUSE here
    jmp short .sleep
.up:
    test al, LP_LATCH
    jz .inactive
    inc dx
    out dx, al                  ; discard light seen while the switch was up
.inactive:
    call lp_release
.sleep:
    popf
    mov ax, 1
    call OSAPI_TASK_SLEEP
    jmp lp_worker
.exit:
    call lp_release             ; still published until this worker exits
    popf
    xor ax, ax
    call OSAPI_DRV_TASK

lp_release:
    cmp byte [lp_down], 0
    je .out
    mov byte [lp_down], 0
    call OSAPI_MOUSE            ; held, so [mou_ptr] is set: no keyboard poll
    and al, 2                   ; leave the other pointer's right button alone
    xchg ax, cx                 ; AX = x, CL = the buttons
    mov bx, dx                  ; release where the pointer is now
    call OSAPI_MOUSE_FEED
.out:
    ret

lp_stop db 0
lp_down db 0
lp_x    dw 0                    ; the position last fed while held
lp_y    dw 0

    OS88_DRV_END
