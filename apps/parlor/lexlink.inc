; Lexical (§155.1). Private C bridge to the shared desktop lease (§115).
; C preserves BP, DS, SS:SP and direction. ES is always set explicitly
; for our own data. Deliver one frame per callback outside the framer's
; stack, so the game can validate a turn without nesting on lk_poll.
section .text
LK_NTYPES equ 2
lk_lens: db 0,27                  ; 10 header + 15 action + 2 CRC
%include "os88cable.inc"

lk_take:
    cmp byte [_lx_rx], 0          ; later frames can be retransmitted
    jne .out
    cmp word [si+1], 'LX'
    jne .out
    push es
    push ds
    pop es
    mov di, _lx_rx
    mov cx, 25
    rep movsb
    pop es
.out:
    ret

; int lx_start(int port). Automatic defers refusal decisions to lk_tick.
_lx_start:
    mov bx, sp
    mov ax, [ss:bx+2]
    or ax, ax
    jz .auto
    call lk_connect
    jc .fail
    xor ax, ax
    ret
.auto:
    mov byte [lk_blk+LK_WANT], 0
    call lk_auto
    xor ax, ax
    ret
.fail:
    mov ax, -1
    ret

; int lx_step(void). Returns port number, zero while searching, -1 on
; terminal refusal or -2/-3 on a retryable busy/mouse refusal. A port only stops moving on a recognized peer.
_lx_step:
    mov byte [_lx_rx], 0
    call lk_tick
    cmp byte [lk_blk+LK_MODE], 0
    je .fail
    xor ax, ax
    cmp byte [lk_blk+LK_OPEN], 0
    je .waiting
    mov cx, LK_RXTMAX
    call lk_poll
    xor ax, ax
    mov al, [lk_blk+LK_PORT]
    ret
.waiting:
    cmp word [lk_blk+LK_MSG], lk_m_busy
    jne .mouse
    mov ax, -2
    ret
.mouse:
    cmp word [lk_blk+LK_MSG], lk_m_mouse
    jne .out
    mov ax, -3
.out:
    ret
.fail:
    mov ax, -1
    ret

_lx_lock:
    mov byte [lk_blk+LK_HEARD], 1
    ret

; void lx_write(unsigned char *body). The sender keeps a copy until the
; peer advances. No space in the lease is handled by the same retry.
_lx_write:
    mov bx, sp
    mov si, [ss:bx+2]
    mov cl, 25
    jmp lk_send

_lx_stop:
    call lk_disconnect
    ; Restore the C runtime's relocation proc using the data selector
    ; after the cable library lets the pinned rings go (§73.14, §115).
    mov dx, ds
    mov ax, cc_regreloc
    call OSAPI_MEM_MOVABLE
    ret

section .bss
lk_blk:  resb LK_SIZE
lk_sbuf: resb SER_BUFFER_SIZE
lk_crct: resb 512
section .text
