; =============================================================================
; os8088 - apps/os88speak.inc
;
; SPEECH BANKS (SPEC.md 143): play a pre-rendered spoken line.
;
; Text-to-speech for an 8088 happens on the HOST. tools/os88speak.py renders a
; package's voice script (a TOML beside its source) with eSpeak NG, commits the
; clips, and packs them into a bank the package embeds - normally as a PARTS
; asset (SPEC.md 20.12), so the bank has a segment of its own. This file is the
; guest half: find clip N in the bank and hand it to os88pcm_play.
;
;   os88speak_say  AX = clip index (the SPK_* equates the pack step writes),
;                  DX = the bank's segment (0 = no bank: refused, nothing
;                  played), BX = 256 bytes of scratch in your own segment for
;                  os88pcm_play's rescale table. out AX = 0 played / 1..5 as
;                  os88pcm_play (busy, rate, disabled by the user, nothing can
;                  sound, skipped by a click) / 6 no bank, a bad bank or a bad
;                  clip; CF mirrors AX != 0. UI TASK ONLY - a window callback
;                  or W_ONWAKE - and it BLOCKS for the clip with the desktop
;                  frozen (PCM_EXCL, SPEC.md 34.4). Preserves every register
;                  but AX.
;
; A worker that wants a line said posts it: store the clip, OSAPI_WM_WAKE the
; window, and say it from W_ONWAKE (apps/roboches is the worked example).
;
; The bank (SPEC.md 143.2): db 'SPK1', dw rate, dw count, then count x
; { dw offset, dw length } and the 8-bit unsigned samples. It is checked
; before it is used: the magic, the index against the count, and the clip
; against the end of the segment.
;
; Include apps/os88pcm.inc too; this file calls os88pcm_play. ~70 bytes.
; =============================================================================

SPK_ENOBANK equ 6

os88speak_say:
    push cx
    push dx
    push si
    push es
    test dx, dx
    jz .bad
    mov es, dx
    cmp word [es:0], 'SP'
    jne .bad
    cmp word [es:2], 'K1'
    jne .bad
    cmp ax, [es:6]
    jae .bad
    mov si, ax
    shl si, 1
    shl si, 1
    mov cx, [es:si + 10]            ; length
    mov si, [es:si + 8]             ; offset
    mov dx, si
    add dx, cx
    jc .bad                         ; the clip runs off the segment
    jcxz .bad
    mov dx, [es:4]                  ; rate
    call os88pcm_play               ; AX, CF: its answer
    jmp short .out
.bad:
    mov ax, SPK_ENOBANK
    stc
.out:
    pop es
    pop si
    pop dx
    pop cx
    ret
