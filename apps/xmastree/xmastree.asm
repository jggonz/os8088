; Christmas Tree Decorator, native C package (SPEC.md 140, docs/XMASTREE-SPEC.md).
; The shim does what SPEC.md 73.1 allows and no more: names the package,
; declares the callbacks the C defines, lays out the parts, and includes the
; runtime, the compiled C and the shared assembly it calls. Modelled line for
; line on apps/boratype/boratype.asm and apps/byteopoly/byteoply.asm.
; Lead-owned.
%define OS88UI_ARM                  ; os88ui: buttons for the alert (xt_ask)
%define OS88UI_ALERT                ; os88ui_ask, bridged in xt_native.inc
%define OS88UI_ABOUT                ; the standard About card (SPEC.md 20.5.1.1)
%define OS88UI_NOGEST
%define CC_PKG_NAME 'XMASTREE'
%define CC_ICON "xmastree/icon.inc"
%define CC_STACK_CLASS OS88_HIGH | OS88_HIGHMEM
%define CC_HAS_FSX                  ; os88_fsx_caps: the Colour CGA Screen item greys by it
%define CC_HAS_ONKEY
%define CC_HAS_ONCLICK
%define CC_HAS_ONMOUSEUP
%define CC_HAS_ONRESIZE
%define CC_HAS_MENUS
%define CC_HAS_ABOUT
%define CC_HAS_ONCLOSE
%define CC_HAS_ONTIMER
%define CC_HAS_ONWAKE
%define CC_HAS_ONMOVE
%define CC_HAS_PARTS
%define CC_ONMOVE_PARTS             ; the eager carve may move; onmove re-reads
%define CC_HAS_OVL
%define CC_OVL_PART                 ; the ovl_* module rides inside the .O88
%assign CC_PARTS_AFTER_OVL 8        ; lazy rows follow the overlay: the
                                    ; decoration banks (XMASTREE-SPEC 4.3)
%include "cc/crt0.asm"
; Eager rows first, then the overlay (eager); lazy rows after it.
    CC_PARTS_BEGIN 11
      OS88_PART OP_ASSET, OP_COMP   ; 0 XTCORE.BIN: fonts + core UI art (IDs 0..)
      OS88_PART OP_ASSET, OP_COMP   ; 1 XTSOUND.BIN: music + effects banks (256..,
                                    ;   tools/os88xmmus.py)
      CC_OVL_ROW                    ; 2 the ovl_* module
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; 3 XTDECC.BIN colour bank (XT_P_DECC)
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; 4 XTDECR.BIN colour, room tab (XT_P_DECR)
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; 5 XTDECM.BIN mono bank (XT_P_DECM)
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; 6 XTTHR1.BIN rooms 1-8 thumbnails (4.7)
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; 7 XTTHR2.BIN rooms 9-16
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; 8 XTTHT1.BIN trees 1-8
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; 9 XTTHT2.BIN trees 9-16
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; 10 XTTHM.BIN every thumbnail, mono
    CC_PARTS_END
%include "xmastree.gen.asm"
%include "os88ui.inc"
%define BX_CORE_ONLY                ; the band core without BREADXT's own tail
%define BX_ART2                     ; art IDs 256.. in XTSOUND.BIN (bx_setart2)
%define BX_TXID 248                 ; the UI text records: IDs 248..255 in XTCORE.BIN (ui lane)
%include "breadxt/draw.inc"
%include "cc/gk.inc"                ; the game kit's 3D widgets (SPEC.md 133)
%define GKM_V2                      ; the second player: voices, routes, MIDI
%define GKM_NV 8                    ;   (SPEC.md 133.9, the music lane)
%include "cc/gkmus.inc"             ; the kit's music and effects (SPEC.md 133.8)
%include "xmastree/xt_native.inc"   ; APPDATA, other instance, DECOMP, alert
%include "xmastree/xt_draw.inc"     ; the room compositor (XR-API, draw lane)
%include "xmastree/xt_cgaswap.inc"  ; OSAPI_PKG_START by name, for the hand-off
CC_IMAGE_END
