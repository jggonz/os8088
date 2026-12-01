; XMDRAW - the gate fixture of XMASTREE's room compositor (docs/XMASTREE-SPEC.md
; 3, 4, 7; apps/xmastree/xt_draw.inc). Not shipped; `make xmdraw` builds
; build/xmdraw.img. It composes tools/os88xmref.py's scenes into the band and
; writes each band to XDnn.BIN, times every primitive with pit_now into
; XDTIME.BIN, then shows a room through the real strip loop. The soak row
; tests/xmastreedraw.py reads the files back and compares them with the host
; model byte for byte. The compositor is the production source, %included.
%define CC_PKG_NAME 'XMDRAW'
%define CC_HAS_ONKEY
%include "cc/crt0.asm"
%include "xmdraw.gen.asm"
%define BX_CORE_ONLY
%include "breadxt/draw.inc"
%include "xmastree/xt_draw.inc"
%include "os88pit.inc"
section .text

; void xd_put(unsigned seg, unsigned off, const void *buf, unsigned n)
_xd_put:
    push bp
    mov bp,sp
    push es
    mov es,[bp+4]
    mov di,[bp+6]
    mov si,[bp+8]
    mov cx,[bp+10]
    cld
    rep movsb
    pop es
    pop bp
    ret

; void xd_now(unsigned *t) - t[0] = low, t[1] = high of pit_now (838 ns)
_xd_now:
    push bp
    mov bp,sp
    call pit_now
    mov bx,[bp+4]
    mov [bx],ax
    mov [bx+2],dx
    pop bp
    ret

; void xd_since(unsigned *t0, unsigned *acc) - acc += now - t0, 32 bits
_xd_since:
    push bp
    mov bp,sp
    call pit_now
    mov bx,[bp+4]
    sub ax,[bx]
    sbb dx,[bx+2]
    mov bx,[bp+6]
    add [bx],ax
    adc [bx+2],dx
    pop bp
    ret
CC_IMAGE_END
