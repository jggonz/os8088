; =============================================================================
; os8088 - tests/wdstk/wdstk.asm
;
; WDSTK, a TEST instrument (nothing under tests/ ships): a task that never
; yields and spends most of its time on a stack that is NOT LOW_SEG, for
; cooperative mode's watchdog (SPEC.md 8.2, 8.5). sch_switch will not switch
; on a foreign SS, so a watchdog tick that lands there is REFUSED - and the
; budget it refuses with must still be re-armed, or the down-counter wraps
; from 0 to 255 and the next attempt is 256 ticks (~14 s) away instead of
; SCH_WD_TICKS (~1 s). WIN16 programs (124.2) and DOS programs (96.4.1) run
; on a stack of their own in exactly this way.
;
; The window alternates, on the BIOS's own tick at 0040:006C (the ROM chain
; still runs, in place, on the foreign stack - SPEC.md 8.5):
;
;   WD_F ticks with SS:SP = this package's own segment, top of its bss
;   WD_L ticks back on the task's own LOW_SEG stack, still not yielding
;
; for WD_TICKS ticks in all, IF = 1 throughout. The harness (tests/wdss.py)
; puts the machine in cooperative mode first and watches every watchdog
; attempt (sch_isr.wd): how far apart they are, and which of them landed on
; LOW_SEG and so could switch.
;
; The handshake is the BIOS's intra-application area at 0040:00F0, as MSSTK's:
;
;   F0  'W' the window is open   'D' done
;
; Real mode only: SS = the package's own segment is a paragraph on kern_big
; and kern_small and a selector on kern_mega, where 0040h is LOW0's (see
; MSSTK). The scheduler path under test is the same source on all three.
; =============================================================================

%include "os88api.inc"

    OS88_HEADER 'WDSTK', wd_entry

WD_TICKS    equ 600                 ; ~33 s of guest time
WD_F        equ 6                   ; ticks on the foreign stack...
WD_L        equ 2                   ; ...then on LOW_SEG, never yielding
WD_STK      equ 512                 ; the foreign stack: the tick's full frame,
                                    ; the ROM chain in place, a key's ISR

wd_entry:
    push si
    push di
    push bp
    push es
    mov ax, 0x40
    mov es, ax
    mov ax, [es:0x6C]
    add ax, WD_TICKS
    mov [wd_end], ax
    mov byte [es:0xF0], 'W'
.outer:
    mov ax, [es:0x6C]               ; --- WD_F ticks on our own stack
    add ax, WD_F
    mov [wd_ph], ax
    cli                             ; IF is known to be 1 here: a test spin
    mov [wd_ss], ss
    mov [wd_sp], sp
    mov ax, ds
    mov ss, ax
    mov sp, os88_image_end + WD_STK
    sti
.f:
    mov ax, [es:0x6C]
    sub ax, [wd_ph]
    js .f
    cli
    mov ss, [wd_ss]
    mov sp, [wd_sp]
    sti
    mov ax, [es:0x6C]               ; --- WD_L ticks on LOW_SEG
    add ax, WD_L
    mov [wd_ph], ax
.l:
    mov ax, [es:0x6C]
    sub ax, [wd_ph]
    js .l
    mov ax, [es:0x6C]
    sub ax, [wd_end]
    js .outer
    mov byte [es:0xF0], 'D'
    pop es
    pop bp
    pop di
    pop si
    stc                             ; no window: the instance ends here
    ret

wd_end      dw 0
wd_ph       dw 0
wd_ss       dw 0
wd_sp       dw 0

    OS88_BSS WD_STK
    OS88_IMAGE_END
