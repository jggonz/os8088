; =============================================================================
; os8088 - apps/midirack/mrclk.inc
;
; THE REAL-TIME CLOCK (SPEC.md 105.8.1), included by mrout.inc where it stood
; and by Music Wire (SPEC.md 147.12). The includer declares mr_pblo/hi.
; =============================================================================

; mro_clock0 - the FM/tone clock starts now
mro_clock0:
    push ax
    push dx
    call pit_now
    mov [mr_pblo], ax
    mov [mr_pbhi], dx
    xor ax, ax
    mov [mr_lclklo], ax
    mov [mr_lclkhi], ax
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; mrw_clock - DX:AX = units since the song started (PIT / 64), NEVER BACKWARDS.
;
; pit_now can read a tick EARLY: the counter has reloaded and IRQ0 is still
; pending, so the BIOS tick is the old one and the pair is 65,536 counts
; behind the truth. Read right after the start that is a NEGATIVE span, and
; a negative span as unsigned is every event of the song due at once - which
; is how the first Play of a session ended its song in a frame and moved on
; (seen on QEMU, and the same race is on every real machine). So a span is
; floored at 0 and the clock is held to the last value it answered
; -----------------------------------------------------------------------------
mrw_clock:
    push cx
    call pit_now
    sub ax, [mr_pblo]
    sbb dx, [mr_pbhi]
    jns .pos
    xor ax, ax                      ; before the start: the start
    xor dx, dx
.pos:
    mov cx, 6
.s:
    shr dx, 1
    rcr ax, 1
    loop .s
    cmp dx, [mr_lclkhi]             ; and never behind the last answer
    ja .new
    jb .old
    cmp ax, [mr_lclklo]
    jae .new
.old:
    mov ax, [mr_lclklo]
    mov dx, [mr_lclkhi]
.new:
    mov [mr_lclklo], ax
    mov [mr_lclkhi], dx
    pop cx
    ret

    MRW mr_lclklo                   ; the clock's last answer
    MRW mr_lclkhi
