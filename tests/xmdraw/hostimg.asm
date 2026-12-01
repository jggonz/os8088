; hostimg.asm - the band core and the PRODUCTION xt_draw.inc as one flat
; image for tests/xmdraw/hostrun.py, which runs it under Unicorn's 16-bit
; x86 on the host (no OS: the four OSAPI calls the band core makes are
; stubs, and nothing here commits). Not shipped. Build:
;   nasm -f bin -w+error -I apps/ -o <out> tests/xmdraw/hostimg.asm
cpu 8086
bits 16
section .text vstart=0
section .data follows=.text
section .bss follows=.data nobits
section .text
xh_halt:
    hlt
OSAPI_FONT_GLYPHS:
    xor dx,dx
    xor si,si
    mov ax,0FF20h
    ret
OSAPI_GFX_BLITP:
OSAPI_GFX_BLIT1:
OSAPI_GFX_BLIT4:
    clc
    ret
%define BX_CORE_ONLY
%include "breadxt/draw.inc"
%include "xmastree/xt_draw.inc"
section .text
xh_end:
