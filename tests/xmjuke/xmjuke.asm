; xmjuke - the game kit's SECOND music player (GKM_V2, SPEC.md 133.8.6) as a
; jukebox: XMASTREE's Holiday Radio library on every route. A gate package
; (tests/), not shipped. Its one part holds the two banks (IDs 0 and 1),
; written by `tools/os88xmmus.py build`.
%define CC_PKG_NAME 'XMJUKE'
%define CC_HAS_ONKEY
%define CC_HAS_ONCLOSE
%define CC_HAS_ONTIMER
%define CC_HAS_PARTS                ; the banks, then the ovl_* module
%define CC_HAS_OVL                  ; xt_audio.c's cold half, as in the game
%define CC_OVL_PART
%assign CC_PARTS_AFTER_OVL 0
%include "cc/crt0.asm"
    CC_PARTS_BEGIN 2
      OS88_PART OP_ASSET, OP_COMP                  ; 0 XMJBANKS.BIN, the banks
      CC_OVL_ROW                                   ; 1 the ovl_* module
    CC_PARTS_END
%include "xmjuke.gen.asm"
%define BX_CORE_ONLY                ; the band core: its art lookup, bx_art_at
%include "breadxt/draw.inc"
%define GKM_V2                      ; the second player, eight voices
%define GKM_NV 8
%include "cc/gkmus.inc"
CC_IMAGE_END
