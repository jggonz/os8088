; =============================================================================
; os8088 - tests/dostrap/dwhead.asm - DWHEAD.EXE, a program that needs MORE
; than its header says (SPEC.md 96.54.2.2)
;
; WordPerfect 5.1's shape. Its header asks MINALLOC = 160 KB past a small
; image and MAXALLOC = FFFFh ("all of it"), and the program itself then reads
; the top-of-memory word at PSP:0002 and refuses unless its block holds
; NEEDKB more than that - WordPerfect 5.1's WP.EXE asks 1C25h paragraphs
; (112.6 KB) and refuses below about 139 KB, under a real MS-DOS 6.22 as under
; os8088 ("Insufficient memory to run WordPerfect", exit code 0).
;
; A real DOS hands an FFFFh header the largest free block, so the gap never
; shows there on a machine with the memory. A DOS WINDOW rations: an Automatic
; limit grows to what the header asks, rounded up to a 16 KB step - which
; leaves under 16 KB of slack, short of NEEDKB = 24, so this refuses. With
; DVW_HEADKB's 32 KB on top it runs.
;
; Run, it prints `DWHEAD READY nnnnn paragraphs` (PSP to the top of its block)
; and waits for a key, which is its exit code; short, it prints `DWHEAD
; INSUFFICIENT nnnnn paragraphs` and exits 0, as WordPerfect does. MINALLOC
; is past 128 KB on purpose: the window's default refuses it DER_FIT, which is
; the path that grows the window. It runs under a real DOS unchanged.
; =============================================================================

    cpu 8086
    bits 16

IMGSZ      equ 2048                 ; a small image: the size is in MINALLOC
IMGPARA    equ IMGSZ / 16
MINAL      equ 160 * 64             ; 160 KB past the image
NEEDKB     equ 24                   ; ...and what the program really wants on top
NEEDPARA   equ 16 + IMGPARA + MINAL + NEEDKB * 64   ; PSP to top, at least
MODSZ      equ 512 + IMGSZ

section .hdr start=0
    dw 0x5A4D                       ; e_magic
    dw MODSZ % 512                  ; e_cblp
    dw (MODSZ + 511) / 512          ; e_cp
    dw 0                            ; e_crlc
    dw 32                           ; e_cparhdr: 512 bytes of header
    dw MINAL                        ; e_minalloc
    dw 0xFFFF                       ; e_maxalloc: all of it
    dw IMGPARA                      ; e_ss: the MINALLOC region past the image
    dw 0x0FFE                       ; e_sp: 4 KB into it
    dw 0                            ; e_csum
    dw entry                        ; e_ip
    dw 0                            ; e_cs
    dw 0x001C                       ; e_lfarlc
    dw 0                            ; e_ovno
    times 512 - ($ - $$) db 0

section .img start=512 vstart=0
entry:
    mov ax, [es:2]                  ; ES = the PSP: the top of the block...
    mov bx, es
    sub ax, bx                      ; ...less the PSP is what it was given
    push cs
    pop ds
    mov si, ax
    call num                        ; the figure goes on both lines
    cmp si, NEEDPARA
    jb .short
    mov dx, s_ready
    mov ah, 0x09
    int 0x21
    xor ah, ah                      ; a key...
    int 0x16
    mov ah, 0x4C                    ; ...is the exit code
    int 0x21
.short:
    mov dx, s_short                 ; WordPerfect's way: say so, exit 0
    mov ah, 0x09
    int 0x21
    mov ax, 0x4C00
    int 0x21

; AX -> five decimal digits into both lines' slots
num:
    mov di, s_para + 4
    mov cx, 5
    mov bx, 10
.d:
    xor dx, dx
    div bx
    add dl, '0'
    mov [di], dl
    mov [di + (s_para2 - s_para)], dl
    dec di
    loop .d
    ret

s_ready: db 'DWHEAD READY '
s_para:  db '00000 paragraphs', 13, 10, '$'
s_short: db 'DWHEAD INSUFFICIENT '
s_para2: db '00000 paragraphs', 13, 10, '$'

    times IMGSZ - ($ - $$) db 0
