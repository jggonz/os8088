; bench.asm - LZSA PROOF: run lz_decomp_x (kernel/lz.inc + the proof's arms)
; over one payload on a bare 5150, for MartyPC's cycle counter.
;
; Loaded at HSEG:0 by the host, entered by `park` (a CPU reset: IF = 0). The
; host pokes the parameter block, breaks at bench_go and at bench_done, and
; reads the cycle counter at each.
    cpu 8086
    org 0
%define KHP_LZ
section .text
section .cold follows=.text
section .text

bench:
    cli
    mov ax, cs
    mov ss, ax
    mov sp, 0xFFFE
    mov ds, ax
    cld
    mov al, [p_fmt]
    or al, 0x80                 ; AH:CX, 24 bits
    mov ah, [p_plenh]
    mov cx, [p_plen]
    mov dx, [p_olen]
    mov bx, [p_olenh]
    mov es, [p_oseg]
    mov di, [p_odi]
    mov si, [p_pseg]
    mov ds, si
    xor si, si
bench_go:
    call lz_decomp_x
bench_done:
    push cs
    pop ds
    sbb ax, ax
    mov [p_res], ax
    mov [p_di], di
    mov [p_es], es
bench_hang:
    jmp short bench_hang

    align 2
p_fmt   db 0
p_plenh db 0
p_plen  dw 0
p_olen  dw 0
p_olenh dw 0
p_oseg  dw 0
p_odi   dw 0
p_pseg  dw 0
p_res   dw 0x5555
p_di    dw 0
p_es    dw 0

%include "lzx.inc"
