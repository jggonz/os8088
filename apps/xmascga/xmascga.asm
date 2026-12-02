; Christmas Tree Decorator, the colour-CGA screen: native C package
; (SPEC.md 140, docs/XMASTREE-SPEC.md section 14). A sibling of XMASTREE.O88
; built from the same scene, history, codec, save, pack and audio sources
; (#include, never a copy), with its own 2bpp compositor and 320 x 200
; interface, living its whole life inside one SPEC.md 53 bracket. The shim
; names the package, declares the callbacks the C defines, lays out the
; parts and includes the runtime, the compiled C and the shared assembly.
; Colour-CGA lane.
%define OS88UI_ARM                  ; xt_native.inc's xt_ask needs os88ui_ask
%define OS88UI_ALERT
%define OS88UI_NOGEST
%define CC_PKG_NAME 'XMASCGA'
%define CC_ICON "xmastree/icon.inc"
%define CC_STACK_CLASS OS88_HIGH | OS88_HIGHMEM
%define CC_HAS_ONWAKE               ; the first wake enters the bracket
%define CC_HAS_ONCLOSE
%define CC_HAS_ONMOVE
%define CC_HAS_ONTIMER              ; a refusal from the wake closes after it is read
%define CC_HAS_FSX                  ; os88_fsx_* (SPEC.md 53)
%define CC_HAS_PARTS
%define CC_ONMOVE_PARTS             ; the eager carve may move; onmove re-reads
%define CC_HAS_OVL
%define CC_OVL_PART                 ; the ovl_* module rides inside the .O88
%assign CC_PARTS_AFTER_OVL 1        ; the decoration bank, lazy, after it
%include "cc/crt0.asm"
    CC_PARTS_BEGIN 3
      OS88_PART OP_ASSET, OP_COMP   ; 0 XTSOUND.BIN: the windowed app's music
                                    ;   and effects banks (art IDs 256..)
      CC_OVL_ROW                    ; 1 the ovl_* module
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; 2 XTDEC4.BIN: every decoration
                                    ;   at depth 2 (XC_P_DEC4, XMASTREE-SPEC 14.2)
    CC_PARTS_END
%include "xmascga.gen.asm"
%include "os88ui.inc"
%define BX_CORE_ONLY                ; the band core: gkmus finds its banks
%define BX_ART2                     ;   through bx_art_at (IDs 256..)
%define BX_TXID 500
%include "breadxt/draw.inc"
%define GKM_V2                      ; the windowed app's player, as it is built
%define GKM_NV 8
%include "cc/gkmus.inc"
%include "xmastree/xt_native.inc"   ; APPDATA, other instance, DECOMP, stopwatch
%include "xmastree/xt_draw.inc"     ; xr_fletcher (the pack reader's check)
%include "xmastree/xt_cgaswap.inc"  ; OSAPI_PKG_START (14.5)
%include "xmascga/xc_draw.inc"      ; the 2bpp compositor
%include "xmascga/xc_native.inc"    ; palette, muldiv, shift state
CC_IMAGE_END
